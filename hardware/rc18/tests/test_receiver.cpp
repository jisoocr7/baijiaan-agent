#include <assert.h>
#include "receiver.h"
int main(){
 Receiver recovered;
 Packet v={7,1,1,30,1,1,2,1,0,{}};
 assert(!recovered.sample(v,0));
 recovered.tick(3000);assert(recovered.screen==0);
 for(int i=1;i<=4;i++){v.seq++;v.seconds++;assert(!recovered.sample(v,3000+i*250));}
 v.seq++;assert(recovered.sample(v,4250));
 Packet p={1,1,1,0,1,1,2,1,0,{}};
 Receiver r;
 for(int i=0;i<120;i++){p.seq++;p.seconds=i/4;assert(!r.sample(p,250*i));}
 ++p.seq;p.seconds=30;assert(r.sample(p,30000));
 ++p.seq;assert(!r.sample(p,31000));
 Receiver r2;
 p.seq=5;
 for(int i=0;i<=160;i++){p.seconds=i/4;assert(!r2.sample(p,250*i));}
 for(int n=0;n<6;n++){
  Receiver w;
  for(int i=0;i<125;i++){
   Packet q={2,(uint32_t)i+1,1,(uint32_t)i/4,1,1,2,1,0,{}};
   if(i>80){q.epoch=3;q.seconds=(i-81)/4;}
   if(i==80){
     if(n==0)q.closed=0;
     if(n==1)q.target=0;
     if(n==2)q.target=3;
     if(n==3)q.epoch++;
     if(n==4)q.good=0;
     if(n==5)q.reserved[0]=1;
   }
   assert(!w.sample(q,250*i));
  }
 }
}
