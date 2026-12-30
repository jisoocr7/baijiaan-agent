#pragma once
#include "guard.h"
#include "radio.h"
static Guard guard; static uint32_t alarmAt;static uint8_t alarmId;
static bool paired=false;
static uint32_t bootId,epochId,lastSend,lastFrame;
static void updateGuard(uint32_t now){
 if(!paired || now-lastSend<240)return;
 lastSend=now;
 bool good=radar.valid && now-radar.updated<=750;
 if(!good)guard.clear();
 const time_t t=time(nullptr);
 unsigned hour=((uint64_t)t/3600+8)%24;
 Packet p={};
 p.boot=bootId;p.seq=radar.frameSeq;p.epoch=epochId;p.seconds=guard.seconds(now);
 p.good=good;p.closed=!door.stable;p.target=good?radar.target:0;p.quiet=guard.still;
 p.day=t<1704067200?0:((hour>=7&&hour<21)?1:2);
 if(alarmId && now-alarmAt<3000)p.reserved[0]=alarmId;
 esp_now_send(other,(uint8_t*)&p,sizeof(p));
}
