#include <Arduino.h>
#include <WiFi.h>
#include "sensor_logic.h"
static HardwareSerial radarPort(1);
static bja::Radar radar;
static bja::Input door;
static bja::RadarReporter reporter;
static bja::ExternalButton button;
static bja::Button boot;
#include "transmitter.h"
#include "uplink.h"
static uint32_t lastDoor;
static bool priorStill;
static void alarm(bja::Event ev){
 if(ev==bja::SOS||ev==bja::CO_TEST){
  Serial.println(ev==bja::SOS?"[采集] SOS":"[采集] CO模拟");
  alarmAt=millis();alarmId++;guard.clear();epochId++;
 }
}
void setup(){
 Serial.begin(115200);
 delay(500);
 pinMode(4,INPUT_PULLUP);pinMode(5,INPUT_PULLDOWN);pinMode(9,INPUT_PULLUP);
 radarPort.begin(256000,SERIAL_8N1,6,7);
 door.stable=door.candidate=digitalRead(4)==HIGH;
 WiFi.persistent(false);
 paired=WiFi.mode(WIFI_STA)&&esp_wifi_set_ps(WIFI_PS_NONE)==ESP_OK&&esp_wifi_set_channel(11,WIFI_SECOND_CHAN_NONE)==ESP_OK&&pairRadio();
 if(paired)start18();
 bootId=esp_random();reporter.started=millis();
 Serial.println("[百家安] C3 启动");
 Serial.println(paired?"BJA16 TX READY":"BJA16 TX FAULT");
 Serial.println(door.stable?"[采集] 门开":"[采集] 门关");
}
void loop(){
 uint32_t now=millis();
 alarm(button.poll(digitalRead(5)==HIGH,now,true,true));
 alarm(boot.poll(digitalRead(9)==LOW,now,false));
 if(door.sample(digitalRead(4)==HIGH,now,120)){
  guard.clear();epochId++;
  Serial.println(door.stable?"[采集] 门开":"[采集] 门关");
 }
 for(int i=0;i<256 && radarPort.available();i++){
  radar.feed(radarPort.read(),now);
  if(lastFrame!=radar.frameSeq){
   guard.frame(now,radar.target,!door.stable,radar.moving,radar.still);
   if(priorStill!=guard.still){++epochId;priorStill=guard.still;}
   lastFrame=radar.frameSeq;
  }
 }
 if(now-guard.last>750)guard.clear();
 auto ev=reporter.poll(radar,now,guard.still?5000:15000);
 if(ev==bja::PRESENCE){
  if(guard.still && radar.target==2)Serial.printf("[静候] 帧 %lu 秒 %lu\n",(unsigned long)radar.frameSeq,(unsigned long)guard.seconds(now));
  Serial.printf("[采集] 雷达%s 运动 %u 静止 %u 帧 %lu\n",radar.occupied?"有人":"无人",(unsigned)radar.moving,(unsigned)radar.still,(unsigned long)radar.frameSeq);
 }else if(ev==bja::OFFLINE)Serial.println("[采集] 雷达断流");
 updateGuard(now);
 delay(4);
}
