#include <Arduino.h>
#include <WiFi.h>
#include "receiver.h"
#include "radio.h"
#include "screen.h"
#include "driver/usb_serial_jtag.h"
#include <esp_http_server.h>
#include "state.h"
#include "portal.h"
#include "common18.h"
SET_LOOP_TASK_STACK_SIZE(32 * 1024);
extern "C" int setup_voice17();
extern "C" int classify17(const int16_t*,int,float*,int*);
extern "C" int capture17(int16_t*);
extern "C" bool thanks17();
extern "C" void diag17(int n){Serial.printf("BJA17 STEP %d stack=%u ram=%u ps=%u\n",n,(unsigned)uxTaskGetStackHighWaterMark(NULL),ESP.getFreeHeap(),ESP.getFreePsram());}
static int voiceStatus=0;
static int16_t* samples=nullptr;
static bool detached=false;
static bool played=false;
static bool standbyPC=false;
static uint8_t lastAlarm=0;
static uint32_t lastAlarmBoot=0;

static Screen panel;
extern "C" bool voice_begin(void);
extern "C" bool voice_ask(void);
extern "C" void voice_show(unsigned);
extern "C" bool pc_audio(bool,bool);
extern "C" void voice_idle(void);
extern "C" bool emit16(const void* bytes,size_t size){
 return Serial.write((const uint8_t*)bytes,size)==size;
}
static Receiver monitor16;
static QueueHandle_t inbox;
static bool ready=false;
static volatile uint32_t packetAt18=0,cloudAt18=0;
static void link18(void *unused){
 uint32_t lastHop=millis();unsigned idx=0;
 const uint8_t channels[]={1,6,11,2,3,4,5,7,8,9,10,12,13,11};
 while(true){
   delay(330);
   uint32_t now=millis(),last=packetAt18;
   if(last&&now-last<4800){
     portENTER_CRITICAL(&mux);
     Snapshot18 snap={magic18,id17,(uint8_t)state17.result,(uint8_t)source17,(uint8_t)state17.got,(uint8_t)(fresh17&&now-signal17<1900)};
     portEXIT_CRITICAL(&mux);
     esp_now_send(other,(uint8_t*)&snap,sizeof(snap));
   }else if(now-lastHop>650){
     lastHop=now;
     esp_wifi_set_channel(channels[idx++ % sizeof(channels)],WIFI_SECOND_CHAN_NONE);
   }
 }
}
static void incoming(const esp_now_recv_info_t *info,const uint8_t *raw,int n){
 if(!info||memcmp(info->src_addr,other,6)||memcmp(info->des_addr,localAddress,6))return;
 if(n==sizeof(Receipt18)){
   Receipt18 ack;memcpy(&ack,raw,n);
   if(ack.magic!=magic18||ack.online!=1)return;
   portENTER_CRITICAL(&mux);
   if(ack.id==id17){cloudAt18=millis();if(ack.got==1)state17.ack();}
   portEXIT_CRITICAL(&mux);
   return;
 }
 if(n!=sizeof(Packet))return;
 packetAt18=millis();
 Packet p;memcpy(&p,raw,n);
 portENTER_CRITICAL(&mux);
 if(p.reserved[0]&&(lastAlarm!=p.reserved[0]||lastAlarmBoot!=p.boot)){
  lastAlarm=p.reserved[0];lastAlarmBoot=p.boot;
  state17.finish(Help);source17=3;id17++;stamp17=millis();sos17=true;
 }
 if(p.good)signal17=millis();
 fresh17=p.good;
 portEXIT_CRITICAL(&mux);
 xQueueOverwrite(inbox,&p);
}
void setup(){
 Serial.begin(115200);delay(950);
 diag17(0);
 WiFi.persistent(false);
 inbox=xQueueCreate(1,sizeof(Packet));
 bool audio=voice_begin();voice_show(14);
 id17=esp_random();
 diag17(1);
 bool wifi=WiFi.mode(WIFI_AP_STA)&&WiFi.softAP("XiaoAn-Home",pass17,11,0,2);
 bool web=wifi&&startWeb();
 ready=audio&&inbox&&wifi&&esp_wifi_set_ps(WIFI_PS_NONE)==ESP_OK&&esp_wifi_set_channel(11,WIFI_SECOND_CHAN_NONE)==ESP_OK&&pairRadio()&&esp_now_register_recv_cb(incoming)==ESP_OK;
 diag17(2);
 samples=(int16_t*)heap_caps_calloc(96000,2,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
 diag17(3);
 voiceStatus=samples?setup_voice17():-9;
 detached=!usb_serial_jtag_is_connected();
 Serial.printf("BJA17 START %d web=%d voice=%d\n",ready,web,voiceStatus);
 if(!ready||voiceStatus<=0)setResult(Fault);
 if(ready)xTaskCreate(link18,"report",4096,NULL,1,NULL);
 voice_show(ready?0:8);diag17(14);
}
static void ask17(bool bench){
 if(sos17||played||voiceStatus<=0||!ready)return;
 played=true;monitor16.fired=true;
 setResult(Speaking,bench?2:1);
 Serial.println("BJA17 ASK");
 if(!voice_ask()){setResult(Fault);return;}
 if(sos17)return;
 setResult(Hearing);Serial.println("BJA17 LISTEN");
 int status=capture17(samples);
 voice_show(13);setResult(Processing);
 int peak=0,clipped=0,nonzero=0;long long sum=0;
 for(int i=0;i<96000;i++){
   int n=abs((int)samples[i]);
   if(n>peak)peak=n;
   if(n>32700)clipped++;
   if(n)nonzero++;
   sum+=(int64_t)n*n;
 }
 float prob=0;int conflict=0,cmd=0;
 if(!status && (nonzero<100 || clipped>4800))status=-5;
 if(!status&&!sos17&&peak>=150&&sum>96000LL*25*25)cmd=classify17(samples,96000,&prob,&conflict);
 memset(samples,0,192000);
 Outcome result=status?Fault:classify(cmd,prob,conflict);
 setResult(result);
 Serial.printf("BJA17 END result=%d score=%d peak=%d mic=%d conflict=%d\n",sos17?Help:result,(int)(prob*100),peak,status,conflict);
 if(result==Safe&&!sos17){
   if(!thanks17())Serial.println("BJA17 PLAYBACK FAULT");
   else Serial.println("BJA17 THANKED");
 }
}
static bool desktop=false;
static void command16(){
 static char line[36];
 static size_t used=0;
 static bool pending=false,thanks=false;
 while(Serial.available()){
  int ch=Serial.read();
  if(ch!='\n'){if(used<35)line[used++]=ch;continue;}
  line[used]=0;used=0;
  if(!strcmp(line,"BJA17 TEST")&&!desktop&&!played){ask17(true);continue;}
  if(!strcmp(line,"BJA17 RESET")&&!desktop&&!sos17){
    portENTER_CRITICAL(&mux);
    if(state17.result!=Help){played=false;state17.finish(Idle);id17++;stamp17=millis();source17=0;}
    portEXIT_CRITICAL(&mux);
    monitor16=Receiver{};continue;
  }
  if(!strcmp(line,"BJA17 INFO")){
    Serial.printf("BJA17 INFO voice=%d radio=%d net=%d clients=%d detached=%d\n",voiceStatus,ready,WiFi.getMode(),WiFi.softAPgetStationNum(),detached);continue;
  }
  if(!strcmp(line,"BJA16 REPLAY")){
    Serial.print("BJA16 REPLAYING\n");
    bool ok=voice_ask();
    Serial.print(ok?"BJA16 REPLAYED\n":"BJA16 AUDIO FAULT\n");
    voice_show(monitor16.screen);continue;
  }
  if(!strcmp(line,"BJA1 HELLO")){
    desktop=true;voice_idle();Serial.print("BJA1 READY\n");continue;
  }
  if(!desktop)continue;
  if(!strcmp(line,"BJA1 ASK")||!strcmp(line,"BJA1 SPEAK")){
    bool ask=!strcmp(line,"BJA1 ASK");
    thanks=false;pending=false;
    if(pc_audio(false,ask))pending=ask;
    else Serial.print("BJA1 FAULT\n");
  }else if(pending){
    pending=false;thanks=!strcmp(line,"BJA1 SAFE");
    voice_idle();Serial.print("BJA1 END\n");
  }else if(thanks&&!strcmp(line,"BJA1 THANK")){
    thanks=false;
    if(!pc_audio(true,false))Serial.print("BJA1 FAULT\n");
  }else if(!strcmp(line,"BJA16 RADIO")){
    desktop=false;monitor16=Receiver{};voice_show(0);
  }
 }
}
void loop(){

 command16();
 if(desktop){delay(5);return;}
 static int before=-1;
 static uint32_t nextReport;
 Packet p;
 if(inbox&&xQueueReceive(inbox,&p,pdMS_TO_TICKS(60))){
   if(ready&&detached&&!played&&!sos17&&voiceStatus>0){
     if(monitor16.sample(p,millis()))ask17(false);
   }else{
     monitor16.fired=played;
     monitor16.sample(p,millis());
   }
 }else delay(10);
 monitor16.tick(millis());
 portENTER_CRITICAL(&mux);
 State current=state17;
 portEXIT_CRITICAL(&mux);
 int visible=panel.view(monitor16.screen,millis());
 if(current.result==Help)visible=current.got?15:7;
 else if(current.result==Safe)visible=10;
 else if(current.result==Unclear)visible=current.got?15:11;
 else if(current.result==Fault)visible=12;
 if(before!=visible){before=visible;voice_show(before);}
 if((int32_t)(millis()-nextReport)>=0){
   nextReport=millis()+2000;
   Serial.printf("BJA18 LINK channel=%d cloud=%d\\n",WiFi.channel(),cloudAt18&&millis()-cloudAt18<18000);
   Serial.printf("BJA17 STATUS voice=%d frame=%lu mode=%d display=%d clients=%d result=%d got=%d\n",voiceStatus,(unsigned long)monitor16.seq,detached,visible,WiFi.softAPgetStationNum(),current.result,current.got);
 }
}
