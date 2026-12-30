#include <assert.h>
#include <stdio.h>
#include "guard.h"
int main(){
 Guard g;
 for(int i=0;i<500;i++)g.frame(i*100,2,true);
 assert(!g.still);
 g.frame(50000,1,true);
 for(int i=1;i<=304;i++)g.frame(50000+i*100,2,true);
 assert(g.still && g.seconds(80400)==30);
 g.frame(80500,1,true);
 assert(!g.still);
 g.frame(80600,2,true);g.frame(80700,0,true);assert(!g.still);
 g.frame(80800,2,true);assert(!g.still);
 g.frame(80900,1,true);g.frame(81000,2,true);g.frame(84000,2,true);
 assert(!g.still);
 g.frame(84100,1,true);g.frame(84200,2,false);assert(!g.still);
 g.clear();
 g.frame(90000,1,true);
 for(int i=1;i<330;i++)g.frame(90000+i*100,i%50==0?3:2,true);
 assert(g.still && g.seconds(122900)>=30);
 for(int i=330;i<359;i++)g.frame(90000+i*100,3,true);
 assert(!g.still);
 g.clear();
 g.frame(130000,1,true);
 for(int i=1;i<=321;i++)g.frame(130000+i*100,i%40<15?3:2,true,i%40<15?23:0,100);
 assert(g.still&&g.seconds(162100)>=30);
 for(int i=322;i<360;i++)g.frame(130000+i*100,3,true,98,95);
 assert(!g.still);
 g.clear();g.frame(200000,1,true);
 for(int i=1;i<=320;i++)g.frame(200000+i*100,i%40<20?3:2,true,90,100);
 assert(!g.still||g.seconds(232000)<30);
 g.clear();
 g.frame(240000,1,true);
 for(int i=1;i<300;i++)g.frame(240000+i*100,2,true,0,99);
 g.frame(270000,0,true);
 assert(!g.still);
 for(int i=1;i<340;i++)g.frame(270000+i*100,2,true,0,99);
 assert(!g.still);
 puts("PASS target flags, walk then sit, door, departure, gap");
}
