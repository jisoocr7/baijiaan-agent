#pragma once
enum Outcome {Idle=0,Speaking=1,Hearing=2,Safe=3,Help=4,Unclear=5,Fault=6,Processing=7};
inline Outcome classify(int id,float prob,bool conflict){
 if(id==2&&prob>=.83f)return Help;
 if(id==1&&prob>=.93f&&!conflict)return Safe;
 return Unclear;
}
struct State{
 Outcome result=Idle;
 bool got=false;
 void start(){if(result!=Help){result=Speaking;got=false;}}
 void finish(Outcome next){
   if(result==Help)return;
   result=next;got=false;
 }
 void ack(){if(result==Help||result==Unclear)got=true;}
};
