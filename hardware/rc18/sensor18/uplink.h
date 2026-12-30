#pragma once
#include <WiFiClientSecure.h>
#include "common18.h"
#include "credentials.h"
static QueueHandle_t reports18;
static volatile uint32_t last18=0;
static void rx18(const esp_now_recv_info_t *info,const uint8_t *raw,int n){
 if(!info||n!=sizeof(Snapshot18)||memcmp(info->src_addr,other,6)||memcmp(info->des_addr,localAddress,6))return;
 Snapshot18 s;memcpy(&s,raw,n);
 if(s.magic!=magic18||s.s>7||s.src>3||s.got>1||s.fresh>1)return;
 last18=millis();xQueueOverwrite(reports18,&s);
}
static int post18(Snapshot18 s,bool live){
 WiFiClientSecure client;
 client.setCACert(root18);client.setHandshakeTimeout(7);client.setTimeout(5500);
 if(!client.connect("47.110.151.209",8000,5000))return -1;
 char data[112];
 int n=snprintf(data,sizeof(data),"{\"id\":%lu,\"s\":%u,\"src\":%u,\"got\":%u,\"fresh\":%u,\"live\":%u}",(unsigned long)s.id,s.s,s.src,s.got,s.fresh,live);
 client.printf("POST /link18/send HTTP/1.1\r\nHost: 47.110.151.209:8000\r\nAuthorization: Bearer %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s",auth18,n,data);
 uint32_t waiting=millis();
 while(!client.available()&&millis()-waiting<5200)delay(12);
 if(!client.available())return -5;
 String line=client.readStringUntil('\n');
 if(!line.startsWith("HTTP/1.1 200 ")){int code=line.substring(9,12).toInt();return code>=100&&code<600?-code:-2;}
 for(int i=0;i<32;i++){
  line=client.readStringUntil('\n');
  if(line=="\r")break;
  if(!line.length())return -3;
 }
 String result=client.readStringUntil('\n'); result.trim();
 if(result=="0")return 0;
 if(result=="1")return 1;
 return -4;
}
static void cloud18(void*){
 WiFi.setAutoReconnect(false);
 WiFi.begin(net18,pwd18);
 uint32_t attempt=millis(),next=0,report=0;
 bool clockSet=false;
 Snapshot18 prev={},s={};
 while(true){
  delay(150);
  uint32_t now=millis();
  bool up=WiFi.status()==WL_CONNECTED;
  if((int32_t)(now-report)>=0){
    report=now+6000;
    Serial.printf("BJA18 NET up=%u channel=%d clock=%u radio=%u heap=%u\n",up,WiFi.channel(),time(nullptr)>1750000000,last18&&now-last18<5000,ESP.getFreeHeap());
  }
  if(!up){
   if(now-attempt>26000){attempt=now;WiFi.reconnect();}
   continue;
  }
  if(!clockSet){configTime(0,0,"ntp.aliyun.com","ntp.tencent.com","pool.ntp.org");clockSet=true;}
  if(time(nullptr)<1750000000||!xQueuePeek(reports18,&s,0))continue;
  if((int32_t)(now-next)<0&&!memcmp(&s,&prev,sizeof(s)))continue;
  prev=s;
  bool live=last18&&millis()-last18<4400;
  int got=post18(s,live);
  Serial.printf("BJA18 SYNC state=%u source=%u seen=%u reply=%d live=%u\n",s.s,s.src,s.got,got,live);
  if(got>=0){
   Receipt18 ack={magic18,s.id,(uint8_t)got,1,{}};
   for(int i=0;i<3;i++){esp_now_send(other,(uint8_t*)&ack,sizeof(ack));delay(45);}
  }
  next=millis()+((got<0||((s.s==4||s.s==5)&&!s.got))?1550:6500);
 }
}
static void start18(){
 reports18=xQueueCreate(1,sizeof(Snapshot18));
 if(reports18&&esp_now_register_recv_cb(rx18)==ESP_OK)
   xTaskCreate(cloud18,"family18",11776,NULL,1,NULL);
}
