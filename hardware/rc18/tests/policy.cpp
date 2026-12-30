#include <assert.h>
#include "state.h"
#include "decision.h"
int main(){
 VoiceChoice choice={};
 consider17(&choice,1,.97f,1);
 consider17(&choice,2,.88f,0);
 consider17(&choice,1,.99f,1);
 assert(classify(choice.id,choice.score,choice.conflict)==Help);
 VoiceChoice mixed={};
 consider17(&mixed,1,.98f,1);
 consider17(&mixed,2,.64f,0);
 assert(classify(mixed.id,mixed.score,mixed.conflict)==Unclear);
 consider17(&mixed,2,.86f,1);
 assert(classify(mixed.id,mixed.score,mixed.conflict)==Help);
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
