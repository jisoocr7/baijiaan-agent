#pragma once
#include <stdint.h>
// Visual filter only. Never delay loss of signal, door status, alarms or speech.
struct Screen {
 uint8_t shown=0,pending=0;
 uint32_t since=0;
 uint8_t view(uint8_t raw,uint32_t now) {
   if((shown!=3 && shown!=4)||(raw!=3 && raw!=4)||raw==shown){
     shown=pending=raw;since=now;
   }else if(raw!=pending){
     pending=raw;since=now;
   }else if(now-since>=2000)shown=raw;
   return shown;
 }
};
