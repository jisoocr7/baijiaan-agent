// 百家安 ESP32-C3 传感器盒 | Arduino-ESP32
#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <esp_system.h>
#include <time.h>
#include "sensor_logic.h"

// 只在本地副本填写。单测门磁时可把 ENABLE_RADAR 改为 false。
static const char WIFI_SSID[] = "你的WiFi名称";
static const char WIFI_PASS[] = "你的WiFi密码";
static const char DEMO_KEY[] = ""; // 留空每次启动独立配对，或与页面共用临时演示值
static const bool ENABLE_RADAR = true;
static const bool ENABLE_DOOR = true;
static const bool ENABLE_BUTTON = true;
static const bool DEMO_LONG_PRESS_CO = true;
static const char EVENTS_URL[] = "http://47.110.151.209:8000/api/v1/events";
// API_TOKEN 仅用于独立家庭部署。比赛配对只填新 DEMO_KEY、HTTPS 地址和 PEM 根证书。
static const char API_TOKEN[] = "";
static const char ROOT_CA[] = "";
static const bja::Transport MODE = bja::transport(EVENTS_URL, DEMO_KEY, sizeof(API_TOKEN)>1, sizeof(ROOT_CA)>1);
static const bool HOME_MODE = MODE == bja::HOME_HTTPS;
static const bool USE_TLS = HOME_MODE || MODE == bja::DEMO_HTTPS;
static const int DOOR_PIN=4, BUTTON_PIN=5, BJA_BOOT_PIN=9, RADAR_RX=6, RADAR_TX=7;
static const int DOOR_OPEN_STATE=HIGH, BUTTON_PRESSED_STATE=HIGH;
static HardwareSerial radarPort(1);
static bja::Radar radar;
static bja::RadarReporter radarReporter;
static bja::Input door;
static bja::ExternalButton button;
static bja::Button boot;
static String session;
static bool enabled=false;
using bja::Report;
static QueueHandle_t urgent, doorBox, radarBox;

static void enqueue(bja::Event ev) {
  if (ev == bja::NONE) return;
  Report r = {ev, ev==bja::PRESENCE ? radar.updated : millis(),
              radar.occupied, radar.moving, radar.still, radar.frameSeq};
  if (ev == bja::SOS || ev == bja::CO_TEST) {
    if (!xQueueSend(urgent, &r, 0)) Serial.println("[队列已满] 紧急事件未送达");
  } else {
    xQueueOverwrite((ev==bja::OPEN || ev==bja::CLOSED) ? doorBox : radarBox, &r);
  }
  if (ev == bja::PRESENCE) {
    Serial.printf("[采集] 雷达%s 运动 %u 静止 %u 帧 %lu\n",
                  r.occupied ? "有人" : "无人", (unsigned)r.moving, (unsigned)r.still,
                  (unsigned long)r.frameSeq);
    return;
  }
  Serial.printf("[采集] %s\n", ev==bja::SOS ? "SOS" : ev==bja::CO_TEST ? "CO模拟" :
    ev==bja::OPEN ? "门开" : ev==bja::CLOSED ? "门关" : ev==bja::OFFLINE ? "雷达断流" : "雷达采样");
}

// 网络任务与采集分开，慢请求不会阻塞 GPIO 采样。超时后不盲重发可能已送达的告警。
static void sendReport(const Report& r) {
  WiFiClient plain;
  WiFiClientSecure tls;
  HTTPClient http;
  if (USE_TLS) tls.setCACert(ROOT_CA);
  WiFiClient& client = USE_TLS ? static_cast<WiFiClient&>(tls) : plain;
  if (!http.begin(client, EVENTS_URL)) {
    Serial.println("[HTTP] 初始化失败"); return;
  }
  http.setConnectTimeout(5500);
  http.setTimeout(3000);
  http.setFollowRedirects(HTTPC_DISABLE_FOLLOW_REDIRECTS);
  http.addHeader("Content-Type","application/json");
  if (HOME_MODE) http.addHeader("X-BaiJiaAn-Token",API_TOKEN);
  else http.addHeader("X-BaiJiaAn-Demo",session);
  char body[420];
  if (!bja::eventBody(r,body,sizeof(body))) { http.end(); return; }
  int code=http.POST(String(body));
  bool ok=false;
  if (code==200) {
    String response=http.getString();
    ok=response.startsWith("{\"ok\":true,") || response.startsWith("{\"ok\": true,");
  }
  Serial.printf("[HTTP %d] %s\n",code,ok?"已接收":"未确认，请检查网络与鉴权");
  http.end();
}

static void networkTask(void*) {
  uint32_t reconnect=millis();
  bool syncing=false;
  for (;;) {
    if (WiFi.status()!=WL_CONNECTED) {
      if (millis()-reconnect>=12000) {
        reconnect=millis();
        Serial.println("[WiFi] 未连接，重试中");
        WiFi.reconnect();
      }
      delay(100); continue;
    }
    if (USE_TLS && time(nullptr) < 1704067200) { // 首次校时完成前不发 TLS 请求
      if (!syncing) {
        configTime(0,0,"ntp.aliyun.com","pool.ntp.org");
        Serial.println("[HTTPS] 等待网络校时");
        syncing=true;
      }
      delay(100); continue;
    }
    Report r;
    if (xQueueReceive(urgent,&r,0) || xQueueReceive(doorBox,&r,0) || xQueueReceive(radarBox,&r,0)) {
      uint32_t ttl=(r.event==bja::PRESENCE ? 10000 : 60000);
      if (millis()-r.at < ttl) sendReport(r);
      else Serial.println("[队列] 过期数据未上报");
    }
    delay(10);
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("[百家安] C3 启动");
  if (MODE == bja::INVALID_CONFIG) {
    Serial.println("[配置错误] 检查上报地址、配对值、根证书和家庭模式"); return;
  }
  pinMode(DOOR_PIN, INPUT_PULLUP);
  if (ENABLE_BUTTON) pinMode(BUTTON_PIN, BUTTON_PRESSED_STATE==LOW ? INPUT_PULLUP : INPUT_PULLDOWN);
  pinMode(BJA_BOOT_PIN, INPUT_PULLUP);
  if (ENABLE_RADAR) {
    radarPort.begin(256000,SERIAL_8N1,RADAR_RX,RADAR_TX);
    radarReporter.started=millis();
  }
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID,WIFI_PASS);
  if (!HOME_MODE) {
    session=DEMO_KEY;
    if (!session.length()) {
      char key[33];
      for (int i=0;i<4;i++) snprintf(key+8*i,9,"%08lx",(unsigned long)esp_random());
      session=key;
    }
    Serial.println(USE_TLS ? "[演示] HTTPS 配对，通知状态以后台授权为准" : "[演示] HTTP 静默调试");
  }
  urgent=xQueueCreate(8,sizeof(Report));
  doorBox=xQueueCreate(1,sizeof(Report));
  radarBox=xQueueCreate(1,sizeof(Report));
  if (!urgent || !doorBox || !radarBox || xTaskCreate(networkTask,"bja_net",12288,nullptr,1,nullptr)!=pdPASS) {
    Serial.println("[启动失败] 任务资源不足"); return;
  }
  enabled=true;
  if (ENABLE_DOOR) {
    door.stable=door.candidate=(digitalRead(DOOR_PIN)==DOOR_OPEN_STATE);
    enqueue(door.stable?bja::OPEN:bja::CLOSED);
  }
}

void loop() {
  if (!enabled) { delay(500); return; }
  uint32_t now=millis();
  if (ENABLE_BUTTON) {
    bool wasArmed=button.armed;
    enqueue(button.poll(digitalRead(BUTTON_PIN)==BUTTON_PRESSED_STATE,now,!HOME_MODE,DEMO_LONG_PRESS_CO));
    if (!wasArmed && button.armed) Serial.println("[采集] 外接红键已就绪");
  }
  enqueue(boot.poll(digitalRead(BJA_BOOT_PIN)==LOW,now,false));
  if (ENABLE_DOOR && door.sample(digitalRead(DOOR_PIN)==DOOR_OPEN_STATE,now,120)) {
    if (ENABLE_RADAR) {
      // Discard only bytes already queued at close; don't drain the live UART indefinitely.
      if (!door.stable) {
        for (int pending=radarPort.available();pending>0;--pending) radarPort.read();
      }
      radarReporter.doorChanged(radar,door.stable);
    }
    enqueue(door.stable?bja::OPEN:bja::CLOSED);
  }
  if (ENABLE_RADAR) {
    for (int i=0;i<256 && radarPort.available();++i) {
      radar.feed(radarPort.read(),now);
      if (radarReporter.hasPostCloseFrame(radar)) break;
    }
    enqueue(radarReporter.poll(radar,now));
  }
  delay(5);
}
