#include "family.h"
static portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
static State state17;
static uint32_t id17,stamp17,signal17;
static int source17;
static bool fresh17;
static volatile bool sos17=false;
static void setResult(Outcome what,int src=0){
 portENTER_CRITICAL(&mux);
 if(state17.result!=Help){
  if(src){source17=src;id17++;stamp17=millis();}
  state17.finish(what);
 }
 portEXIT_CRITICAL(&mux);
}
static esp_err_t respond(httpd_req_t* req){
 httpd_resp_set_hdr(req,"Cache-Control","no-store");
 httpd_resp_set_hdr(req,"X-Frame-Options","DENY");
 httpd_resp_set_hdr(req,"X-Content-Type-Options","nosniff");
 if(!strcmp(req->uri,"/")){
   httpd_resp_set_type(req,"text/html; charset=utf-8");
   return httpd_resp_send(req,page,sizeof(page)-1);
 }
 char value[20]={0},txt[190];
 bool ack=req->method==HTTP_POST;
 if(ack&&httpd_req_get_hdr_value_str(req,"X-BJA",value,sizeof(value))!=ESP_OK)return httpd_resp_send_err(req,HTTPD_403_FORBIDDEN,"missing");
 uint32_t seenId=strtoul(value,nullptr,10);
 uint32_t now=millis();
 portENTER_CRITICAL(&mux);
 if(ack&&seenId==id17)state17.ack();
 State st=state17;int src=source17;
 uint32_t id=id17,age=(now-stamp17)/1000;bool ok=fresh17&&now-signal17<1900;
 portEXIT_CRITICAL(&mux);
 httpd_resp_set_type(req,"application/json");
 snprintf(txt,sizeof(txt),"{\"id\":%lu,\"age\":%lu,\"s\":%d,\"src\":%d,\"got\":%d,\"fresh\":%d}",(unsigned long)id,(unsigned long)age,(int)st.result,src,st.got,ok);
 return httpd_resp_sendstr(req,txt);
}
static bool startWeb(){
 httpd_config_t cfg=HTTPD_DEFAULT_CONFIG();cfg.lru_purge_enable=true;cfg.stack_size=6144;
 httpd_handle_t srv=nullptr;
 if(httpd_start(&srv,&cfg)!=ESP_OK)return false;
 const char* routes[]={"/","/state","/seen"};
 for(int i=0;i<3;i++){
  httpd_uri_t route={};route.uri=routes[i];route.method=i==2?HTTP_POST:HTTP_GET;route.handler=respond;
  if(httpd_register_uri_handler(srv,&route)!=ESP_OK)return false;
 }
 return true;
}
