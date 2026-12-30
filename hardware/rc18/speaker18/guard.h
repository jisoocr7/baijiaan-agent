#pragma once
#include <stdint.h>
struct Guard {
 bool active=false,still=false;
 uint32_t last=0,start=0;
 uint8_t moving[300]={};uint16_t pos=0,total=0,continuous=0;
 void clear(){active=still=false;pos=total=continuous=0;for(auto &v:moving)v=0;}
 void frame(uint32_t now,uint8_t target,bool closed,uint8_t motion=100,uint8_t fixed=0){
   if(now-last>750)clear();
   last=now;
   if(!closed || target==0 || target>3){clear();return;}
   if(target==1){clear();active=true;return;}
   if(!active){active=target==3;return;}
   if(!still){if(target==2){still=true;start=now;}return;}
   // 10 Hz. Mixed frames with dominant static energy also occur during breathing.
   const bool large=(target==3 && (motion>=55 || fixed<40));
   total-=moving[pos];moving[pos]=large;total+=moving[pos];pos=(pos+1)%300;
   continuous=large?continuous+1:0;
   if(continuous>=25 || total>90){clear();active=true;}
 }
 uint32_t seconds(uint32_t now)const{return still?(now-start)/1000:0;}
};
struct Packet{
 uint32_t boot,seq,epoch,seconds;
 uint8_t good,closed,target,quiet,day; // day 0 unknown, 1 daytime, 2 quiet hours
 uint8_t reserved[3];
};
static_assert(sizeof(Packet)==24,"wire format");
