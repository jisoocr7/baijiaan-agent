#pragma once
#include "pair.h"
#include <esp_wifi.h>
#include <esp_now.h>
static bool pairRadio(){
 esp_now_peer_info_t peer={};
 memcpy(peer.peer_addr,other,6);memcpy(peer.lmk,lmk,16);
 peer.channel=0;peer.ifidx=WIFI_IF_STA;peer.encrypt=true;
 uint8_t current[6];
 return esp_wifi_get_mac(WIFI_IF_STA,current)==ESP_OK&&!memcmp(current,localAddress,6)&&
   esp_now_init()==ESP_OK&&esp_now_set_pmk(pmk)==ESP_OK&&esp_now_add_peer(&peer)==ESP_OK;
}
