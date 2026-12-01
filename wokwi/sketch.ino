/* AQUABOT AI V2 - firmware de SIMULATION pour Wokwi (ESP32 DevKit C).
 * Chaine : capteurs (ADC/DS18B20) + GNSS (NMEA en boucle UART2) -> supervision (MANUAL/AUTO/SAFE)
 *          -> guidage LOS+PD -> sorties ESC (PWM 50 Hz) ; un "jumeau numerique" du bateau tourne
 *          dans l'ESP32 pour fermer la boucle. Telemetrie CSV sur le moniteur serie.
 * AVERTISSEMENT : simulation. Rien ici n'a ete teste sur carte reelle. Les coefficients du
 * jumeau et du modele moteur sont des hypotheses (voir le guide PDF).
 * Fichiers du projet Wokwi : sketch.ino (ce fichier), aquabot_control.h, diagram.json, libraries.txt */
#include <OneWire.h>
#include <DallasTemperature.h>
#include "aquabot_control.h"

using namespace aq;

// ------------------------------------------------------------------ broches
const int PIN_DO = 34, PIN_PH = 35, PIN_TURB = 32, PIN_VBAT = 33, PIN_VPV = 36;  // ADC1 uniquement
const int PIN_ESTOP = 27, PIN_RESET = 14, PIN_LINK = 13, PIN_ONEWIRE = 21;
const int PIN_ESC_L = 18, PIN_ESC_R = 19;
const int PIN_LED_AUTO = 25, PIN_LED_SAFE = 26, PIN_LED_CHG = 4;
const int PIN_GPS_RX = 16, PIN_GPS_TX = 17;                       // fil TX2 -> RX2 (boucle)

// ------------------------------------------------------------------ constantes systeme
const double DT = 0.1;                  // pas de commande (s de simulation) = 10 Hz
const int    ESC_NEUTRAL_US = 1500;
const int    ESC_SPAN_US = 400;         // simulation : +-400 us pour voir les servos bouger
                                        // (prototype reel : commencer a +-100 us)
const double VBAT_RATIO = 6.6;          // pont diviseur 56k/10k : Vbat = 6,6 x Vadc (milieu du potentiometre = 10,9 V)
const double VPV_RATIO = 7.0;           // pont diviseur : Vpv = 7 x Vadc (max 23 V)
const double P5_W = 22.0;               // HYPOTHESE : puissance electrique par moteur a 5 N
const double P_LOGIC_W = 1.48;          // electronique vue de la batterie (1,3 W / 0,88)
const double LAT0 = 31.6295, LON0 = -7.9811;   // origine du bassin (hypothese)
const int    GNSS_HZ = 5;

// ------------------------------------------------------------------ etat
Boat twin;                  // jumeau numerique du bateau (meme modele que core.py)
Guidance guid;
Supervisor sup;
OneWire oneWire(PIN_ONEWIRE);
DallasTemperature ds18(&oneWire);

double simT = 0;            // temps de simulation (s)
int    speedScale = 1;      // 1, 2 ou 4 : accelere le jumeau (pas la securite)
bool   twinSensors = true;  // true : capteurs issus du champ synthetique ; false : potentiometres
bool   useNmea = true;      // true : position issue du GNSS NMEA en boucle
double energyWh = 0;
uint32_t nextTickMs = 0;
long   tickCount = 0;
double manualUntil = 0;
bool   lastResetBtn = true;
double vbatF = 12.0;        // tension batterie filtree
double nmeaX = 5, nmeaY = 5;
uint32_t nmeaLastMs = 0;
bool   nmeaWarned = false;
bool   alertShown = false;
int    doLowCount = 0;
double meas[4] = {7, 7.5, 24, 12};   // DO, pH, T, turbidite (derniere mesure)
double filt[4] = {7, 7.5, 24, 12};
bool   filtInit = false;
double tempC = 24.0;
double lastCross = 0, sumCross2 = 0; long nCross = 0;
bool   missionDone = false;
uint32_t rngState = 2463534242u;

// ------------------------------------------------------------------ utilitaires
double rngUniform() {            // xorshift32 : deterministe et portable
  rngState ^= rngState << 13; rngState ^= rngState >> 17; rngState ^= rngState << 5;
  return (rngState & 0xFFFFFF) / 16777216.0;
}
double rngNormal() {             // Box-Muller
  double u1 = rngUniform() + 1e-9, u2 = rngUniform();
  return sqrt(-2.0 * log(u1)) * cos(2.0 * M_PI * u2);
}

// OCV d'une cellule Li-ion -> SoC (table du modele Python)
const double SOC_PTS[12] = {0, .05, .10, .20, .30, .40, .50, .60, .70, .80, .90, 1.0};
const double OCV_PTS[12] = {3.00, 3.30, 3.45, 3.55, 3.62, 3.68, 3.74, 3.82, 3.92, 4.02, 4.12, 4.20};
double socFromCellV(double v) {
  if (v <= OCV_PTS[0]) return 0.0;
  if (v >= OCV_PTS[11]) return 1.0;
  for (int i = 0; i < 11; ++i)
    if (v <= OCV_PTS[i + 1])
      return SOC_PTS[i] + (v - OCV_PTS[i]) / (OCV_PTS[i + 1] - OCV_PTS[i]) * (SOC_PTS[i + 1] - SOC_PTS[i]);
  return 1.0;
}

double adcVolts(int pin) { return analogRead(pin) * 3.3 / 4095.0; }

// ------------------------------------------------------------------ sorties ESC (PWM 50 Hz, 16 bits)
void escAttach(int pin, int ch) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(pin, 50, 16);
#else
  ledcSetup(ch, 50, 16);
  ledcAttachPin(pin, ch);
#endif
}
void escWriteUs(int pin, int ch, int us) {
  uint32_t duty = (uint32_t)(((uint64_t)us * 65535ULL) / 20000ULL);
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(pin, duty);
#else
  ledcWrite(ch, duty);
#endif
}
int thrustToUs(double thrust) {
  double t = clip(thrust, -5, 5);
  return ESC_NEUTRAL_US + (int)lround(ESC_SPAN_US * t / 5.0);
}

// ------------------------------------------------------------------ champ synthetique (identique a core.water)
void fieldAt(double x, double y, double t, double out[4]) {
  double dx = x - 40.0, dy = y - 25.0;
  double g = exp(-(dx * dx + dy * dy) / (2.0 * 36.0));
  double growth = clip((t - 60.0) / 120.0, 0, 1);
  out[0] = 7.0 + 0.15 * sin(t / 300.0) - 4.0 * growth * g;
  out[1] = 7.5 + 0.15 * sin(x / 12.0) + 0.5 * growth * g;
  out[2] = 24.0 + 0.8 * y / 40.0 + 0.5 * growth * g;
  out[3] = 12.0 + x / 60.0 + 9.0 * growth * g;
}

// ------------------------------------------------------------------ GNSS : generation et analyse NMEA
uint8_t nmeaChecksum(const char* s) {            // XOR des caracteres entre '$' et '*'
  uint8_t c = 0;
  for (++s; *s && *s != '*'; ++s) c ^= (uint8_t)*s;
  return c;
}
void sendGga(double x, double y) {
  double lat = LAT0 + y / 111320.0;
  double lon = LON0 + x / (111320.0 * cos(LAT0 * M_PI / 180.0));
  double alat = fabs(lat), alon = fabs(lon);
  int dlat = (int)alat, dlon = (int)alon;
  double mlat = (alat - dlat) * 60.0, mlon = (alon - dlon) * 60.0;
  int hh = (int)(simT / 3600) % 24, mm = (int)(simT / 60) % 60, ss = (int)simT % 60;
  char body[96], line[112];
  snprintf(body, sizeof(body), "$GPGGA,%02d%02d%02d.00,%02d%07.4f,%c,%03d%07.4f,%c,1,08,0.9,100.0,M,0.0,M,,*",
           hh, mm, ss, dlat, mlat, lat >= 0 ? 'N' : 'S', dlon, mlon, lon >= 0 ? 'E' : 'W');
  snprintf(line, sizeof(line), "%s%02X\r\n", body, nmeaChecksum(body));
  Serial2.print(line);
}
char rxLine[120];
int rxLen = 0;
bool parseGga(const char* s) {
  if (strncmp(s, "$GPGGA", 6) != 0) return false;
  const char* star = strchr(s, '*');
  if (!star) return false;
  if ((uint8_t)strtol(star + 1, NULL, 16) != nmeaChecksum(s)) return false;   // controle d'integrite
  char tmp[120]; strncpy(tmp, s, sizeof(tmp) - 1); tmp[sizeof(tmp) - 1] = 0;
  char* f[10]; int n = 0; char* p = tmp;
  while (n < 10) { f[n++] = p; p = strchr(p, ','); if (!p) break; *p++ = 0; }
  if (n < 7 || f[2][0] == 0 || f[4][0] == 0 || f[6][0] == '0') return false;  // pas de fix
  double latv = atof(f[2]), lonv = atof(f[4]);
  double lat = (int)(latv / 100) + fmod(latv, 100.0) / 60.0;
  double lon = (int)(lonv / 100) + fmod(lonv, 100.0) / 60.0;
  if (f[3][0] == 'S') lat = -lat;
  if (f[5][0] == 'W') lon = -lon;
  nmeaY = (lat - LAT0) * 111320.0;
  nmeaX = (lon - LON0) * 111320.0 * cos(LAT0 * M_PI / 180.0);
  return true;
}
void pollGnss() {
  while (Serial2.available()) {
    char c = (char)Serial2.read();
    if (c == '\n') {
      rxLine[rxLen] = 0;
      if (parseGga(rxLine)) nmeaLastMs = millis();
      rxLen = 0;
    } else if (c != '\r' && rxLen < (int)sizeof(rxLine) - 1) {
      rxLine[rxLen++] = c;
    }
  }
}

// ------------------------------------------------------------------ mesures et energie
double motorPowerW(double thrust) { return P5_W * pow(fabs(thrust) / 5.0, 1.5) + 0.3; }

void readSensors() {                // appelee a 1 Hz (temps de simulation)
  double raw[4];
  if (twinSensors) {
    fieldAt(twin.x, twin.y, simT, raw);
  } else {
    raw[0] = adcVolts(PIN_DO) / 3.3 * 14.0;     // 0-3,3 V -> 0-14 mg/L
    raw[1] = adcVolts(PIN_PH) / 3.3 * 14.0;     // 0-3,3 V -> pH 0-14
    raw[2] = tempC;                             // DS18B20
    raw[3] = adcVolts(PIN_TURB) / 3.3 * 100.0;  // 0-3,3 V -> 0-100 NTU
  }
  const double sigma[4] = {0.12, 0.04, 0.12, 0.8};
  double a = 1.0 - exp(-1.0 / 2.0);             // retard 1er ordre, tau = 2 s
  for (int i = 0; i < 4; ++i) {
    if (!filtInit) filt[i] = raw[i];
    filt[i] += a * (raw[i] - filt[i]);
    meas[i] = filt[i] + (twinSensors ? rngNormal() * sigma[i] : 0.0);
  }
  filtInit = true;
}

// ------------------------------------------------------------------ pas de commande 10 Hz
void controlStep() {
  double wall = millis() / 1000.0;

  // entrees numeriques
  if (digitalRead(PIN_ESTOP) == LOW) sup.press_estop();
  bool rst = digitalRead(PIN_RESET);
  if (!rst && lastResetBtn) sup.command(MANUAL, true);
  lastResetBtn = rst;
  sup.link_ok = (digitalRead(PIN_LINK) == HIGH);   // HIGH = liaison OK

  // batterie : tension filtree -> SoC (3 cellules)
  double vb = adcVolts(PIN_VBAT) * VBAT_RATIO;
  vbatF += 0.1 * (vb - vbatF);
  sup.soc = socFromCellV(vbatF / 3.0);
  double vpv = adcVolts(PIN_VPV) * VPV_RATIO;
  digitalWrite(PIN_LED_CHG, vpv > vbatF + 1.0 ? HIGH : LOW);

  // position : GNSS NMEA si disponible, sinon position directe du jumeau
  pollGnss();
  double px = twin.x, py = twin.y;
  if (useNmea) {
    if (millis() - nmeaLastMs < 2000) { px = nmeaX; py = nmeaY; }
    else if (!nmeaWarned && millis() > 3000) {
      nmeaWarned = true;
      Serial.println("AVERT,GNSS NMEA absent : verifier le fil TX2(17) -> RX2(16). Position directe utilisee.");
    }
  }

  // supervision et commande
  bool unsafe = sup.evaluate(wall, twin.x, twin.y);
  double l = 0, r = 0;
  if (!unsafe) {
    if (sup.mode == AUTO) {
      guid.compute(px, py, twin.psi, twin.r, twin.u, &l, &r);
      if (guid.finished() && !missionDone) {
        missionDone = true;
        char b[96];
        snprintf(b, sizeof(b), "EVT,mission terminee,t=%.1f s,energie=%.2f Wh", simT, energyWh);
        Serial.println(b);
      }
    } else if (sup.mode == MANUAL) {
      if (simT < manualUntil) { l = sup.manual_l; r = sup.manual_r; }
    }
  }
  escWriteUs(PIN_ESC_L, 0, thrustToUs(l));
  escWriteUs(PIN_ESC_R, 1, thrustToUs(r));
  digitalWrite(PIN_LED_AUTO, sup.mode == AUTO ? HIGH : LOW);
  digitalWrite(PIN_LED_SAFE, sup.mode == SAFE ? HIGH : LOW);

  // jumeau numerique + energie
  twin.step(l, r, DT);
  simT += DT;
  double pw = motorPowerW(l) + motorPowerW(r) + P_LOGIC_W;
  energyWh += pw * DT / 3600.0;
  if (sup.mode == AUTO && !guid.finished()) { sumCross2 += guid.cross * guid.cross; nCross++; }

  // GNSS 5 Hz (temps de simulation)
  ++tickCount;
  if (useNmea && tickCount % (int)(10 / GNSS_HZ) == 0) sendGga(twin.x, twin.y);

  // mesures 1 Hz
  if (tickCount % 10 == 0) {
    readSensors();
    if (!twinSensors) {
      static int step = 0;
      if (step++ % 2 == 0) ds18.requestTemperatures();
      else { float t = ds18.getTempCByIndex(0); if (t > -100) tempC = t; }
    }
    // alerte DO < 5 mg/L (2 mesures consecutives pour eviter une fausse alerte de bruit)
    doLowCount = (meas[0] < 5.0) ? doLowCount + 1 : 0;
    if (doLowCount >= 2 && !alertShown) {
      alertShown = true;
      char b[96];
      snprintf(b, sizeof(b), "ALERTE,DO<5 mg/L,t=%.0f s,x=%.1f,y=%.1f,DO=%.2f", simT, twin.x, twin.y, meas[0]);
      Serial.println(b);
    }
    char line[220];
    snprintf(line, sizeof(line),
             "T,%.0f,%.2f,%.2f,%.1f,%s,%s,%d,%.2f,%.2f,%.2f,%.2f,%.1f,%.1f,%.2f,%.0f,%.1f,%.1f,%.3f",
             simT, twin.x, twin.y, twin.psi * 180.0 / M_PI, modeName(sup.mode), reasonName(sup.reason),
             guid.index, l, r, meas[0], meas[1], meas[2], meas[3], vbatF, sup.soc * 100.0, vpv,
             motorPowerW(l) + motorPowerW(r), energyWh);
    Serial.println(line);
  }
}

// ------------------------------------------------------------------ commandes serie
void resetMission() {
  twin = Boat(); guid = Guidance(); simT = 0; energyWh = 0; tickCount = 0;
  missionDone = false; alertShown = false; doLowCount = 0; sumCross2 = 0; nCross = 0; filtInit = false;
  Serial.println("EVT,nouvelle mission");
}
void handleSerial() {
  while (Serial.available()) {
    char c = (char)Serial.read();
    switch (c) {
      case 'a': sup.command(AUTO); Serial.println("EVT,commande AUTO"); break;
      case 'm': sup.command(MANUAL); Serial.println("EVT,commande MANUAL"); break;
      case 'r': sup.command(MANUAL, true); Serial.println("EVT,rearmement demande"); break;
      case 'e': sup.press_estop(); Serial.println("EVT,ARRET D'URGENCE logiciel"); break;
      case 'o': sup.obstacle = !sup.obstacle; Serial.println(sup.obstacle ? "EVT,obstacle ON" : "EVT,obstacle OFF"); break;
      case 'p': twinSensors = !twinSensors; Serial.println(twinSensors ? "EVT,capteurs : jumeau" : "EVT,capteurs : potentiometres"); break;
      case 'g': useNmea = !useNmea; Serial.println(useNmea ? "EVT,position : GNSS NMEA" : "EVT,position : directe"); break;
      case 'n': resetMission(); break;
      case '1': speedScale = 1; Serial.println("EVT,vitesse x1"); break;
      case '2': speedScale = 2; Serial.println("EVT,vitesse x2"); break;
      case '4': speedScale = 4; Serial.println("EVT,vitesse x4"); break;
      case 'f': sup.manual_l = 2; sup.manual_r = 2; manualUntil = simT + 0.5; break;
      case 'b': sup.manual_l = -2; sup.manual_r = -2; manualUntil = simT + 0.5; break;
      case 'l': sup.manual_l = -1; sup.manual_r = 1; manualUntil = simT + 0.5; break;
      case 'd': sup.manual_l = 1; sup.manual_r = -1; manualUntil = simT + 0.5; break;
      default: break;
    }
  }
}

// ------------------------------------------------------------------ setup / loop
void setup() {
  Serial.begin(115200);
  Serial2.begin(38400, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
  pinMode(PIN_ESTOP, INPUT_PULLUP); pinMode(PIN_RESET, INPUT_PULLUP); pinMode(PIN_LINK, INPUT_PULLUP);
  pinMode(PIN_LED_AUTO, OUTPUT); pinMode(PIN_LED_SAFE, OUTPUT); pinMode(PIN_LED_CHG, OUTPUT);
  escAttach(PIN_ESC_L, 0); escAttach(PIN_ESC_R, 1);
  escWriteUs(PIN_ESC_L, 0, ESC_NEUTRAL_US); escWriteUs(PIN_ESC_R, 1, ESC_NEUTRAL_US);  // armement au neutre
  ds18.begin(); ds18.setWaitForConversion(false);
  vbatF = adcVolts(PIN_VBAT) * VBAT_RATIO;
  Serial.println("AQUABOT AI V2 - simulation Wokwi (SIMULATION, materiel non construit)");
  Serial.println("Commandes : a=AUTO m=MANUAL r=rearmer e=arret urgence o=obstacle p=capteurs jumeau/pots");
  Serial.println("            g=GNSS NMEA/direct n=nouvelle mission 1/2/4=vitesse f/b/l/d=impulsion manuelle");
  Serial.println("T,t,x,y,cap_deg,mode,raison,point,poussee_G,poussee_D,DO,pH,T,NTU,Vbat,SoC_pct,Vpv,P_prop_W,E_Wh");
  delay(2000);                       // delai d'armement des ESC
  nextTickMs = millis();
}

void loop() {
  handleSerial();
  uint32_t now = millis();
  if ((int32_t)(now - nextTickMs) >= 0) {
    uint32_t period = (uint32_t)(DT * 1000.0 / speedScale);
    nextTickMs += period;
    if ((int32_t)(now - nextTickMs) > 1000) nextTickMs = now + period;   // rattrapage si retard
    controlStep();
  }
}
