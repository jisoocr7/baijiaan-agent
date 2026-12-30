#include <assert.h>
#include <stdint.h>
#include "screen.h"
int main(){
 Screen s;
 assert(s.view(3,0)==3);
 for(unsigned i=1;i<=40;i++)assert(s.view(i%2?4:3,i*240)==3);
 assert(s.view(4,10000)==3);
 assert(s.view(4,11999)==3);
 assert(s.view(4,12001)==4);
 assert(s.view(3,12500)==4);
 assert(s.view(0,12600)==0);
 assert(s.view(4,12700)==4);
 assert(s.view(5,12900)==5);
 assert(s.view(7,13000)==7);
 assert(s.view(1,13100)==1);
}
