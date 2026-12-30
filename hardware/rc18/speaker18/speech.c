#include <stdint.h>
#include "decision.h"
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_heap_caps.h"
#include "esp_mn_models.h"
#include "esp_mn_speech_commands.h"
#include "model_path.h"
#include "miniz.h"
#include "model.h"
extern void diag17(int);
static const esp_mn_iface_t *mn;
static model_iface_data_t *net;
static int chunk;
static int16_t *input;
int setup_voice17(void){
 uint8_t *data=heap_caps_malloc(MODEL_SIZE,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
 if(!data)return -1;
 diag17(4);
 if(tinfl_decompress_mem_to_mem(data,MODEL_SIZE,packed,sizeof(packed),TINFL_FLAG_PARSE_ZLIB_HEADER)!=MODEL_SIZE)return -2;
 diag17(5);
 srmodel_list_t *models=srmodel_load(data);
 if(!models)return -3;
 diag17(6);
 char *name=esp_srmodel_filter(models,"mn7_cn",NULL);
 if(!name||!(mn=esp_mn_handle_from_name(name)))return -4;
 diag17(7);
 net=mn->create(name,7400);
 if(!net)return -5;
 diag17(8);
 if(esp_mn_commands_alloc(mn,net)!=ESP_OK)return -6;
 diag17(9);
 const char *phrases[]={"wo mei shi","wo ting hao de","wo hen hao","wo hao zhe ne","wo hao zhe lei","an mei shi","wo mei shi er","wo mei shi ni fang xin","wo xu yao bang zhu","jiu ming","bang bang wo","kuai lai ren","wo bu shu fu","wo shuai dao le","jiao hai zi","gei wo jiao ren","wo you shi","wo bu hao","wo mei fa dong","wo bu tai hao","deng yi xia","ni shuo shen me","xiao an xiao an","wo bu shi mei shi","wo mei shi dan shi wo xu yao bang zhu","dan shi wo xu yao bang zhu","wo mei shi kuai lai ren"};
 for(int i=0;i<sizeof(phrases)/sizeof(*phrases);++i)
   if(esp_mn_commands_phoneme_add(i<8?1:(i<20||i>=24)?2:3,phrases[i],phrases[i])!=ESP_OK)return -100-i;
 diag17(10);
 esp_mn_error_t *err=esp_mn_commands_update();
 if(err&&err->num)return -200-err->num;
 diag17(11);
 chunk=mn->get_samp_chunksize(net);
 if(chunk<=0||chunk>2048||mn->get_samp_rate(net)!=16000)return -7;
 input=heap_caps_calloc(chunk,sizeof(int16_t),MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
 if(!input)return -8;
 diag17(12);
 mn->set_det_threshold(net,.83f);
 diag17(13);
 return chunk;
}
int classify17(const int16_t *samples,int count,float *prob,int *conflict){
 VoiceChoice choice={0};
 *prob=0;*conflict=0;
 mn->clean(net);
 for(int i=0;i<count+11200;i+=chunk){
  for(int j=0;j<chunk;j++)input[j]=(i+j<count)?samples[i+j]:0;
  esp_mn_state_t state=mn->detect(net,input);
  if(state==ESP_MN_STATE_DETECTED){
    esp_mn_results_t *r=mn->get_results(net);
    if(r&&r->num>0){
      for(int k=0;k<r->num;k++)consider17(&choice,r->command_id[k],r->prob[k],k==0);
      if(choice.id==2 && choice.score>=.83f)break;
    }
    mn->clean(net);
  }
  if(i%(chunk*10)==0)vTaskDelay(1);
 }
 mn->clean(net);memset(input,0,chunk*sizeof(int16_t));
 *prob=choice.score;*conflict=choice.conflict;
 return choice.id;
}
