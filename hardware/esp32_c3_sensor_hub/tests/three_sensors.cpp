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

static void verifyDoorRadar() {
  Radar r;
  RadarReporter gate;
  frame(r,100,1,80,0);
  assert(gate.poll(r,100)==PRESENCE);
  gate.doorChanged(r,true);
  frame(r,300,1,74,20);
  assert(gate.poll(r,300)==NONE);
  // A frame spanning the closing edge is not new evidence.
  const uint8_t split[]={0xf4,0xf3,0xf2,0xf1,13,0,2,0xaa,1,2,0,44,0,0,0,0,0,0x55,0,0xf8,0xf7,0xf6,0xf5};
  for (unsigned i=0;i<12;++i) r.feed(split[i],310);
  gate.doorChanged(r,false);
  for (unsigned i=12;i<sizeof(split);++i) r.feed(split[i],320);
  assert(!gate.hasPostCloseFrame(r) && gate.poll(r,320)==NONE);
  frame(r,330,4,2,0);
  frame(r,340,1,101,0);
  assert(!gate.hasPostCloseFrame(r) && gate.poll(r,340)==NONE);
  frame(r,350,1,29,0);
  assert(gate.hasPostCloseFrame(r) && gate.poll(r,350)==PRESENCE);
  assert(!gate.hasPostCloseFrame(r) && gate.poll(r,355)==NONE);
  frame(r,400,1,21,0);
  assert(gate.poll(r,400)==NONE);
  // Normal change throttling and the 15 s heartbeat are still relative to the last report.
  frame(r,500,0,0,0);
  assert(gate.poll(r,1349)==NONE && gate.poll(r,1350)==PRESENCE);
  frame(r,16349,0,0,0);
  assert(gate.poll(r,16349)==NONE && gate.poll(r,16350)==PRESENCE);

  // A reopen cancels the pending one-shot. The next close takes its own snapshot.
  gate.doorChanged(r,false);
  gate.doorChanged(r,true);
  frame(r,16400,0,0,0);
  assert(gate.poll(r,16400)==NONE);
  gate.doorChanged(r,false);
  frame(r,16500,0,0,0);
  assert(gate.poll(r,16500)==PRESENCE);
  // No deferred edge or due heartbeat may release a pre-close frame.
  frame(r,16700,2,60,5);
  assert(gate.poll(r,16700)==NONE);
  gate.doorChanged(r,false);
  assert(gate.poll(r,17500)==NONE);
  assert(gate.poll(r,26700)==OFFLINE && gate.poll(r,26705)==NONE);
  frame(r,26800,2,55,3);
  assert(!gate.hasPostCloseFrame(r) && gate.poll(r,26800)==PRESENCE);
  frame(r,41799,2,22,4);
  gate.doorChanged(r,false);
  assert(gate.poll(r,41800)==NONE);
  frame(r,41801,2,24,5);
  assert(gate.poll(r,41801)==PRESENCE);

  // Sequence and millis counters both wrap. Equality, not absolute order, tests freshness.
  r.frameSeq=0xfffffffeu;
  frame(r,0xfffffff0u,2,25,5);
  assert(gate.poll(r,0xfffffff0u)==PRESENCE);
  gate.doorChanged(r,false);
  assert(gate.poll(r,0xfffffff1u)==NONE);
  frame(r,8,2,26,5);
  assert(r.frameSeq==0 && gate.hasPostCloseFrame(r) && gate.poll(r,8)==PRESENCE);
  assert(gate.poll(r,9)==NONE);
}

int main() {
  verifyDoorRadar();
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
