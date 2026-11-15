/* Reference firmware: Arduino-ESP32 3.x, WROOM-32. NOT hardware validated.
 Libraries: TinyGPSPlus, Adafruit LIS3MDL, Adafruit Unified Sensor,
 Adafruit BusIO, OneWire, DallasTemperature. Calibrate before enabling AUTO.
 ESC reference: Blue Robotics Basic ESC, 50 Hz, 1500 us neutral.
*/
#include <WiFi.h>
#include <WebServer.h>
#include <Wire.h>
#include <TinyGPSPlus.h>
#include <Adafruit_LIS3MDL.h>
#include <Adafruit_Sensor.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <esp_task_wdt.h>
const char* SSID="AQUABOT-BENCH";
const char* PASSWORD="ChangeThisBeforeUse42";
const char* TOKEN="replace-with-your-private-token";
const bool CALIBRATED=false; // Must remain false until compass/site checks pass.
const int LG=25,RG=26,KILL=27,TEMP=4;
const float BAT_RATIO=6.6f; // 56k top / 10k bottom; measure actual ratio.
const float BAT_CUTOFF=10.8f; // EXAMPLE for a selected 3S pack, not universal.
const float BX=0,BY=0,SX=1,SY=1,HEADING_OFFSET=0;
// Replace site origin and ENU waypoints after a surveyed site definition.
const double LAT0=0,LON0=0;
const float WP[][2]={{10,0},{10,10},{0,10},{0,0}};
WebServer server(80);
TinyGPSPlus gps;
Adafruit_LIS3MDL mag;
OneWire oneWire(TEMP);
DallasTemperature temperature(&oneWire);
bool magOK=false,armed=false,estop=true,autoMode=false;
float leftCmd=0,rightCmd=0,x=0,y=0,psi=0,tempC=NAN,batV=0;
unsigned long heartbeat=0,controlAt=0,sensorAt=0;
int wi=0;
float clampf(float x,float a,float b){return fminf(b,fmaxf(a,x));}
float wrap(float x){while(x>PI)x-=2*PI;while(x< -PI)x+=2*PI;return x;}
void motor(int pin,float command){
  // Deliberately limited to +/-100 us until wet-bench characterization.
  float us=1500+100*clampf(command,-1,1);
  ledcWrite(pin,(uint32_t)(us/20000.0f*65535));
}
void neutral(){leftCmd=rightCmd=0;motor(LG,0);motor(RG,0);}
void latchStop(){estop=true;armed=false;autoMode=false;neutral();}
bool authorized(){return server.hasArg("token")&&server.arg("token")==TOKEN;}
void command(){
  if(!authorized()){server.send(403,"text/plain","Denied");return;}
  String a=server.arg("a"); heartbeat=millis();
  if(a=="stop")latchStop();
  else if(a=="arm"&&digitalRead(KILL)==LOW&&batV>BAT_CUTOFF){
    neutral();estop=false;armed=true;autoMode=false;
  }else if(a=="manual"&&armed&&!estop){
    autoMode=false;
    leftCmd=clampf(server.arg("l").toFloat(),-1,1);
    rightCmd=clampf(server.arg("r").toFloat(),-1,1);
  }else if(a=="auto"&&armed&&!estop&&CALIBRATED&&LAT0!=0&&magOK){
    autoMode=true;wi=0;
  }
  server.send(200,"text/plain","OK");
}
const char PAGE[] PROGMEM=R"HTML(
<!doctype html><meta name="viewport" content="width=device-width">
<h1>AQUABOT - prototype supervisé</h1>
<p>Mot de commande : <input id="token" type="password"></p>
<button onclick="send('arm')">Armer au neutre</button>
<button onclick="send('stop')">ARRET VERROUILLE</button>
<button onclick="move(.3,.3)">Avancer 0,3 s</button>
<button onclick="move(-.3,-.3)">Reculer</button>
<button onclick="move(-.2,.2)">Gauche</button>
<button onclick="move(.2,-.2)">Droite</button>
<button onclick="send('auto')">AUTO (calibration requise)</button>
<pre id="data"></pre>
<script>
function send(a,l=0,r=0){return fetch('/cmd',{method:'POST',
headers:{'Content-Type':'application/x-www-form-urlencoded'},
body:new URLSearchParams({token:document.getElementById('token').value,a,l,r})})}
function move(l,r){send('manual',l,r);setTimeout(()=>send('manual',0,0),300)}
setInterval(()=>{send('heartbeat');fetch('/state').then(r=>r.text()).then(t=>document.getElementById('data').textContent=t)},250);
window.addEventListener('blur',()=>send('stop'));
</script>)HTML";
void setup(){
  Serial.begin(115200);
  // Normally closed contact to GND; opening or broken cable triggers stop.
  pinMode(KILL,INPUT_PULLUP);
  ledcAttach(LG,50,16);ledcAttach(RG,50,16);neutral();
  analogReadResolution(12);analogSetAttenuation(ADC_11db);
  Wire.begin(21,22);Wire.setTimeOut(20);
  magOK=mag.begin_I2C(0x1C);
  Serial2.begin(9600,SERIAL_8N1,16,17);
  temperature.begin();temperature.setResolution(10);
  temperature.setWaitForConversion(false);temperature.requestTemperatures();
  WiFi.softAP(SSID,PASSWORD);
  server.on("/",[]{server.send_P(200,"text/html",PAGE);});
  server.on("/cmd",HTTP_POST,command);
  server.on("/state",[]{
    String s="armed="+String(armed)+" auto="+String(autoMode)+" stop="+String(estop);
    s+="\nx="+String(x)+" y="+String(y)+" heading="+String(psi);
    s+="\nT_C="+String(tempC)+" battery_V="+String(batV);
    // Raw millivolts until individual wet calibration is validated.
    s+="\npH_mV="+String(analogReadMilliVolts(34));
    s+=" DO_mV="+String(analogReadMilliVolts(35));
    s+=" turb_divided_mV="+String(analogReadMilliVolts(32));
    server.send(200,"text/plain",s);
  });server.begin();
  esp_task_wdt_config_t cfg={.timeout_ms=2000,.idle_core_mask=0,.trigger_panic=true};
  if(esp_task_wdt_init(&cfg)==ESP_ERR_INVALID_STATE)esp_task_wdt_reconfigure(&cfg);
  esp_task_wdt_add(NULL);
  Serial.println(WiFi.softAPIP());
}
void loop(){
  esp_task_wdt_reset();server.handleClient();
  while(Serial2.available())gps.encode(Serial2.read());
  unsigned long now=millis();
  if(now-sensorAt>=1000){
    sensorAt=now;tempC=temperature.getTempCByIndex(0);
    temperature.requestTemperatures();
    batV=analogReadMilliVolts(33)/1000.0f*BAT_RATIO;
  }
  if(now-controlAt<50)return;controlAt=now;
  if(digitalRead(KILL)==HIGH||now-heartbeat>700||batV<BAT_CUTOFF){latchStop();return;}
  if(!armed||estop){neutral();return;}
  if(autoMode){
    if(!CALIBRATED||!magOK||!gps.location.isValid()||gps.location.age()>1500||
       !gps.hdop.isValid()||gps.hdop.hdop()>2.5||gps.satellites.value()<6){latchStop();return;}
    sensors_event_t ev;
    if(!mag.getEvent(&ev)){latchStop();return;}
    // Flat-mounted compass only: orientation/sign MUST be verified on bench.
    float mx=(ev.magnetic.x-BX)*SX,my=(ev.magnetic.y-BY)*SY;
    psi=wrap(atan2f(my,mx)+HEADING_OFFSET);
    x=6371000*cos(LAT0*DEG_TO_RAD)*(gps.location.lng()-LON0)*DEG_TO_RAD;
    y=6371000*(gps.location.lat()-LAT0)*DEG_TO_RAD;
    if(fabs(x)>25||fabs(y)>25){latchStop();return;}
    float dx=WP[wi][0]-x,dy=WP[wi][1]-y;
    if(hypotf(dx,dy)<3){if(++wi>=4){latchStop();return;}dx=WP[wi][0]-x;dy=WP[wi][1]-y;}
    float e=wrap(atan2f(dy,dx)-psi);
    float turn=clampf(.4f*e,-.35f,.35f),forward=.25f*fmaxf(0,cosf(e));
    leftCmd=forward-turn;rightCmd=forward+turn;
  }
  motor(LG,leftCmd);motor(RG,rightCmd);
}
