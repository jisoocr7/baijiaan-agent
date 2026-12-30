#pragma once
#include "guard.h"
struct Receiver{
 bool fired=false,counting=false,seen=false;
 uint32_t since=0,last=0,boot=0,seq=0,epoch=0;
 uint8_t screen=0,confirmations=0;
 bool sample(const Packet& p,uint32_t now){
   if(seen&&p.boot==boot&&(int32_t)(p.seq-seq)<=0){
     if(!p.good||!p.closed||p.reserved[0]){counting=false;screen=p.reserved[0]?7:!p.good?6:1;}
     return false;
   }
   if(!seen||p.boot!=boot||p.epoch!=epoch||now-last>1800)counting=false;
   seen=true;boot=p.boot;epoch=p.epoch;last=now;seq=p.seq;
   screen=p.reserved[0]?7:!p.good?6:!p.closed?1:!p.target?2:
          fired?5:p.target==2&&p.quiet&&p.day!=2?4:3;
   if(screen!=4){counting=false;return false;}
   if(!counting){since=now;counting=true;confirmations=0;}
   if(confirmations<10)confirmations++;
   if(confirmations<3||now-since<1000||p.seconds<30)return false;
   fired=true;screen=5;counting=false;
   return true;
 }
 void tick(uint32_t now){
   if(!seen||now-last>1800){counting=false;screen=0;}
 }
};
