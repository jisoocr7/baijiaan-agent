// c++ -std=c++11 tests/three_sensors.cpp -o three_sensors && ./three_sensors
#include "../sensor_logic.h"
#include <assert.h>

using namespace bja;

static void emit(Report r) {
  char out[420];
  assert(!eventBody(r,out,10));
  assert(eventBody(r,out,sizeof(out)));
  puts(out);
}

static void frame(Radar &r, uint32_t now, uint8_t status, uint8_t motion, uint8_t still) {
  uint8_t data[]={0xf4,0xf3,0xf2,0xf1,13,0,2,0xaa,status,2,0,motion,0,0,still,0,0,0x55,0,0xf8,0xf7,0xf6,0xf5};
  for (auto b : data) r.feed(b,now);
}

static void verifyPress(unsigned width) {
  ExternalButton key;
  unsigned sos=0, test=0;
  for (unsigned t=0;t<8500;++t) {
    Event e=key.poll(t>=3000 && t<3000+width,t,true,true);
    sos+=e==SOS;
    test+=e==CO_TEST;
  }
  assert(key.armed && sos==(width>=35 && width<2000) && test==(width>=2000));
}

int main() {
  const unsigned widths[]={0,10,193,196,258,269,1999,2000,3683,3716,4560,4910};
  for (auto w : widths) verifyPress(w);
  ExternalButton held;
  for (unsigned t=0;t<4000;t+=5) assert(held.poll(t<3800,t,true,true)==NONE);
  assert(held.armed);
  assert(held.poll(true,4000,true,true)==NONE && held.poll(true,4040,true,true)==NONE);
  assert(held.poll(false,4200,true,true)==NONE && held.poll(false,4240,true,true)==SOS);
  ExternalButton home;
  assert(home.poll(true,0,false,true)==NONE && home.poll(true,35,false,true)==SOS);
  assert(home.poll(true,2500,false,true)==NONE);
  ExternalButton noTest;
  noTest.poll(false,0,true,false);
  noTest.poll(false,100,true,false);
  assert(noTest.poll(true,300,true,false)==NONE && noTest.poll(true,335,true,false)==SOS);
  assert(noTest.poll(true,2500,true,false)==NONE);

  Input door;
  assert(!door.sample(true,0,120) && door.sample(true,120,120));
  assert(!door.sample(false,150,120) && door.sample(false,270,120));
  emit({OPEN,120,false,0,0,0});
  emit({CLOSED,270,false,0,0,0});
  Radar r;
  RadarReporter gate;
  assert(gate.poll(r,0)==NONE && gate.poll(r,9999)==NONE && gate.poll(r,10000)==OFFLINE);
  assert(gate.poll(r,11000)==NONE);
  frame(r,11100,4,5,5);
  frame(r,11200,1,101,5);
  assert(r.frameSeq==0 && !r.valid);
  const uint8_t motion[]={100,74,0,100,0,0,0,0};
  uint32_t t=12000;
  for (unsigned i=0;i<sizeof(motion);++i) {
    if (i==4) t+=1200;
    else if (i) t+=15000;
    frame(r,t,i<4?2:0,motion[i],i<4?100:0);
    assert(r.frameSeq==i+1 && r.occupied==(i<4) && r.fresh(t));
    assert(gate.poll(r,t)==PRESENCE);
    assert(gate.poll(r,t+5)==NONE && r.frameSeq==i+1);
    emit({PRESENCE,t,r.occupied,r.moving,r.still,r.frameSeq});
  }
  assert(gate.poll(r,t+9999)==NONE);
  assert(gate.poll(r,t+10000)==OFFLINE && !r.valid && r.frameSeq==8);
  emit({OFFLINE,t+10000,true,100,100,r.frameSeq});
  assert(gate.poll(r,t+12500)==NONE);
  frame(r,t+13000,0,0,0);
  assert(gate.poll(r,t+13000)==PRESENCE && !r.occupied);
  emit({PRESENCE,t+13000,r.occupied,r.moving,r.still,r.frameSeq});
  frame(r,t+13100,1,22,10);
  assert(gate.poll(r,t+13100)==NONE && gate.poll(r,t+14000)==PRESENCE);
  r.frameSeq=0xffffffffu;
  frame(r,0xfffffff0u,2,0,100);
  assert(r.frameSeq==0 && r.fresh(40));
  emit({PRESENCE,0xfffffff0u,true,100,100,0xffffffffu});
  emit({SOS,0,false,0,0,0});
  emit({CO_TEST,0,false,0,0,0});
  return 0;
}
