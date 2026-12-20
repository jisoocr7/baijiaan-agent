// c++ -std=c++11 tests/c3_logic.cpp -o c3_test
#include "../hardware/esp32_c3_sensor_hub/sensor_logic.h"
#include <assert.h>
#include <initializer_list>
using namespace bja;
int main() {
  char key[33]; memset(key,'a',32); key[32]=0;
  assert(validKey(key) && !validKey(""));
  const char* http="http://example.org:8000/api/v1/events";
  const char* https="https://example.org/api/v1/events";
  assert(transport(http,"",false,false)==DEMO_HTTP);
  assert(transport(http,key,false,false)==DEMO_HTTP);
  assert(transport(http,key,false,true)==INVALID_CONFIG);
  assert(transport(http,"",true,false)==INVALID_CONFIG);
  assert(transport(https,key,false,true)==DEMO_HTTPS);
  assert(transport(https,key,false,false)==INVALID_CONFIG);
  assert(transport(https,"",false,true)==INVALID_CONFIG);
  assert(transport(https,"",true,true)==HOME_HTTPS);
  assert(transport(https,"",true,false)==INVALID_CONFIG);
  assert(transport(https,key,true,true)==INVALID_CONFIG);
  for (const char* url : {"ftp://example.org/api/v1/events", "https:///api/v1/events",
      "https://name@example.org/api/v1/events", "https://example.org/api/v1/events?bad=1"})
    assert(transport(url,key,false,true)==INVALID_CONFIG);
  key[1]='G'; assert(!validKey(key));
  assert(transport(https,key,false,true)==INVALID_CONFIG);
  assert(transport(http,key,false,false)==INVALID_CONFIG);
  Input door;
  assert(!door.sample(true,0,120));
  assert(!door.sample(false,11,120));
  assert(!door.sample(true,42,120));
  assert(!door.sample(true,161,120));
  assert(door.sample(true,162,120));
  assert(!door.sample(true,500,120));
  assert(!door.sample(false,520,120) && door.sample(false,640,120));
  Button test;
  for(uint32_t i=0;i<5000;++i) {
    Event result=test.poll(i<12 || (i>=50 && i<250) || (i>=400 && i<4700),i,true);
    assert(result==(i==285?SOS:i==2400?CO_TEST:NONE));
  }
  Button real;
  for(uint32_t i=0;i<4000;++i)
    assert(real.poll(i<3800,i,false)==(i==35?SOS:NONE));
  Button wrap;
  assert(wrap.poll(true,0xfffffff0,true)==NONE);
  assert(wrap.poll(true,40,true)==NONE);
  assert(wrap.poll(true,1984,true)==CO_TEST);
  Radar radar;
  uint8_t frame[]={0xf4,0xf3,0xf2,0xf1,13,0,2,0xaa,1,2,0,45,0,0,19,0,0,0x55,0,0xf8,0xf7,0xf6,0xf5};
  for(int i=0;i<128;++i) radar.feed(0,0);
  for(int pos : {4,7,8,11,14,17,22}) {
    frame[pos]^=0xff;
    for(auto b:frame) radar.feed(b,10);
    frame[pos]^=0xff;
    assert(!radar.valid);
  }
  for(auto b:frame) radar.feed(b,20);
  assert(radar.occupied && radar.moving==45 && radar.still==19);
  assert(radar.fresh(10019) && !radar.fresh(10020));
  for(Event e : {OPEN,CLOSED,PRESENCE,OFFLINE,SOS,CO_TEST}) {
    char out[420];
    Report r={e,20,true,45,19};
    assert(!eventBody(r,out,5));
    assert(eventBody(r,out,sizeof(out)));
    puts(out);
  }
}
