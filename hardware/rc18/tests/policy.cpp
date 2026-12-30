#include <assert.h>
#include "state.h"
int main(){
 State s;
 assert(classify(1,.99f,false)==Safe);
 assert(classify(2,.95f,false)==Help);
 assert(classify(1,.7f,false)==Unclear);
 assert(classify(1,.99f,true)==Unclear);
 assert(classify(3,.99f,false)==Unclear);
 assert(classify(0,0,false)==Unclear);
 s.start();s.finish(Help);s.finish(Safe);assert(s.result==Help);
 s.start();assert(s.result==Help);
 State a;a.start();a.finish(Fault);assert(a.result==Fault);
 assert(!a.got);a.ack();assert(!a.got);
 State b;b.start();b.finish(Unclear);b.ack();assert(b.got&&b.result==Unclear);
}
