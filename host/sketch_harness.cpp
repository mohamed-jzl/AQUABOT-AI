// Banc de test PC du sketch : horloge simulee, entrees scriptees, journal de sortie.
#include "Arduino.h"
uint32_t g_millis = 0; int g_adc[48]; int g_pin[48]; int g_duty[48];
HardwareSerial Serial, Serial2;
#include "../firmware/bench_sim/aquabot_sim.ino"
static void run_s(double seconds) {  // avance l'horloge de `seconds` (temps reel = temps de sim a x1)
  uint32_t end = g_millis + (uint32_t)(seconds * 1000);
  while (g_millis < end) { loop(); g_millis += 1; }
}
static void set_vbat(double v) { g_adc[PIN_VBAT] = (int)(v / VBAT_RATIO / 3.3 * 4095.0); }
static void inject(const char* s) { for (; *s; ++s) Serial.rx.push_back(*s); }
int main(int argc, char** argv) {
  std::string sc = argc > 1 ? argv[1] : "nominal";
  for (int i = 0; i < 48; ++i) { g_pin[i] = HIGH; g_adc[i] = 0; }
  set_vbat(12.0); g_adc[PIN_VPV] = (int)(18.0 / VPV_RATIO / 3.3 * 4095.0);
  setup();
  if (sc == "nominal" || sc == "direct") {
    if (sc == "direct") inject("g");
    inject("a"); run_s(400);
  } else if (sc == "securite") {
    inject("a"); run_s(30);                                      // AUTO 30 s
    g_pin[PIN_ESTOP] = LOW; run_s(1); g_pin[PIN_ESTOP] = HIGH;   // arret d'urgence (bouton)
    inject("a"); run_s(1);                                       // AUTO doit etre refuse
    g_pin[PIN_RESET] = LOW; run_s(0.5); g_pin[PIN_RESET] = HIGH; run_s(1);   // rearmement
    inject("a"); run_s(5);                                       // AUTO de nouveau
    g_pin[PIN_LINK] = LOW; run_s(3); g_pin[PIN_LINK] = HIGH;     // perte de liaison 3 s
    run_s(1); inject("a"); run_s(3);                             // reprise sans reset (comme V1)
    inject("o"); run_s(2);                                       // obstacle
    inject("r"); run_s(1);                                       // reset refuse (obstacle actif)
    inject("o"); inject("r"); run_s(1); inject("a"); run_s(3);   // obstacle leve, reset, AUTO
    set_vbat(10.4); run_s(3);                                    // batterie faible
    inject("r"); run_s(1);                                       // reset refuse (SoC < 20 %)
  }
  fwrite(Serial.out.data(), 1, Serial.out.size(), stdout);
  if (nCross > 0) fprintf(stderr, "RMS_CROSS=%.4f N=%ld\n", sqrt(sumCross2 / nCross), nCross);
  return 0;
}
