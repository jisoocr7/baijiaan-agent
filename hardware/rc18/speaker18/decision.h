#pragma once
// Keep every reliable help hypothesis, including a later clause or runner-up.
typedef struct { int id, conflict; float score; } VoiceChoice;
static inline void consider17(VoiceChoice *c,int id,float p,int top) {
 if (id==2 && p>=.83f) {
   if(c->id!=2 || p>c->score){c->id=2;c->score=p;}
   return;
 }
 if(c->id==2 && c->score>=.83f)return;
 if(c->id && c->id!=id && p>.35f)c->conflict=1;
 if(top && (!c->id || p>c->score)){c->id=id;c->score=p;}
}
