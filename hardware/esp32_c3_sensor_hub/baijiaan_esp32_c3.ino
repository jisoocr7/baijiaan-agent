/*
 * 百家安（BaiJiaAn）— ESP32-C3 一板三用直连云端传感器节点固件
 * Apache-2.0 License | 百事可安队原创（零第三方依赖，仅用 ESP32 Arduino 官方内置库）
 *
 * 同时驱动 3 路实体传感器并直连 Wi-Fi 上报至杭州阿里云后端（省掉小米多模网关）：
 *   1. 海凌科 HLK-LD2410C 毫米波存在感应模块（UART 实时读取静止/运动能量值，支持防假在线自检）
 *   2. 有线磁控干簧管门磁开关（GPIO4 + GND，开门/关门实时上报）
 *   3. 红色大按键紧急测试开关（GPIO5 + GND，安全模拟 CO/燃气报警，绕过大模型秒级响应）
 *      * 同步支持 ESP32-C3 开发板自带 BOOT 按钮（GPIO9）作为备用紧急触发键。
 */

#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>

// ===================== 1. 只需修改下面 3 项配置 =====================
static const char* WIFI_SSID = "你的WiFi名称";
static const char* WIFI_PASS = "你的WiFi密码";
static const char* BACKEND_EVENTS_URL = "http://47.110.151.209:8000/api/v1/events";
static const char* USER_ID = "elder_001";
static const char* API_TOKEN = "";  // 仅限受保护的家庭接入
static const char* DEMO_KEY = "";  // 可选，前端与硬件临时配对，32 位小写十六进制
static String demoSession;

// ===================== 2. 杜邦线引脚定义（ESP32-C3 通用安全脚） =====================
// 门磁开关两根线不分正负：一根接 GPIO4，一根接 GND
static const int PIN_DOOR_SENSOR = 4;
// 大按键模块：GND 接 GND，VCC 接 3V3，OUT/S 接 GPIO5（默认按下低电平；若模块按下为高电平，改 BUTTON_PRESSED_STATE 为 HIGH）
static const int PIN_ALARM_BUTTON = 5;
static const int BUTTON_PRESSED_STATE = LOW;
// 备用：开发板自带 BOOT 键（通常为 GPIO9，按下为 LOW）
static const int PIN_BOOT_BUTTON = 9;

// 海凌科 HLK-LD2410C 毫米波模块（5V 供电！）：
//   LD2410C VCC -> ESP32-C3 5V
//   LD2410C GND -> ESP32-C3 GND
//   LD2410C TX  -> ESP32-C3 GPIO6 (RX)
//   LD2410C RX  -> ESP32-C3 GPIO7 (TX)
static const int PIN_RADAR_RX = 6;
static const int PIN_RADAR_TX = 7;

HardwareSerial RadarSerial(1);

// ===================== 3. 状态变量与防抖参数 =====================
static bool lastDoorOpen = false;
static unsigned long lastDoorChangeMs = 0;
static unsigned long lastAlarmTriggerMs = 0;
static unsigned long lastRadarReportMs = 0;

static const unsigned long DOOR_DEBOUNCE_MS = 120;
static const unsigned long ALARM_COOLDOWN_MS = 4000;
static const unsigned long RADAR_REPORT_INTERVAL_MS = 15000;

// 最新解析到的 HLK-LD2410C 实时帧数据
struct RadarReading {
  bool valid = false;
  bool occupied = false;
  uint8_t targetState = 0;   // 0=无人, 1=运动, 2=静止, 3=运动+静止
  uint8_t movingEnergy = 0;  // 0..100
  uint8_t staticEnergy = 0;  // 0..100
  unsigned long updatedMs = 0;
};
static RadarReading latestRadar;

// 帧接收缓冲：LD2410 报告帧以 F4 F3 F2 F1 开头，F8 F7 F6 F5 结尾
static uint8_t radarBuf[64];
static size_t radarBufLen = 0;

// ===================== 4. Wi-Fi 与 HTTP POST 上报 =====================
void ensureWiFi() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }
  Serial.printf("[WiFi] 正在连接 %s ...\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
    delay(300);
    Serial.print(".");
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("\n[WiFi] 已连接，本机 IP: %s\n", WiFi.localIP().toString().c_str());
  } else {
    Serial.println("\n[WiFi] 连接超时，稍后自动重试");
  }
}

bool postStandardEvent(const String& source, const String& type, const String& payloadJson, const char* sensitivity = "low") {
  ensureWiFi();
  if (WiFi.status() != WL_CONNECTED) {
    return false;
  }
  HTTPClient http;
  http.setTimeout(8000);
  if (!http.begin(BACKEND_EVENTS_URL)) {
    Serial.println("[HTTP] 无法初始化连接");
    return false;
  }
  http.addHeader("Content-Type", "application/json");
  if (strlen(API_TOKEN) > 0) {
    if (!String(BACKEND_EVENTS_URL).startsWith("https://")) {
      http.end();
      return false;
    }
    http.addHeader("X-BaiJiaAn-Token", API_TOKEN);
  } else {
    if (!demoSession.length()) {
      if (strlen(DEMO_KEY) > 0) {
        demoSession = DEMO_KEY;
      } else {
        char key[33];
        snprintf(key, sizeof(key), "%08lx%08lx%08lx%08lx",
                 (unsigned long)esp_random(), (unsigned long)esp_random(),
                 (unsigned long)esp_random(), (unsigned long)esp_random());
        demoSession = key;
      }
    }
    http.addHeader("X-BaiJiaAn-Demo", demoSession);
  }

  String body = "{";
  body += "\"user_id\":\"" + String(USER_ID) + "\",";
  body += "\"source\":\"" + source + "\",";
  body += "\"type\":\"" + type + "\",";
  body += "\"payload\":" + payloadJson + ",";
  body += "\"confidence\":0.98,";
  body += "\"sensitivity\":\"" + String(sensitivity) + "\"";
  body += "}";

  int code = http.POST(body);
  if (code > 0) {
    Serial.printf("[HTTP %d] %s/%s -> %s\n", code, source.c_str(), type.c_str(), http.getString().substring(0, 140).c_str());
  } else {
    Serial.printf("[HTTP ERR] %s\n", http.errorToString(code).c_str());
  }
  http.end();
  return code >= 200 && code < 300;
}

// ===================== 5. 解析海凌科 HLK-LD2410C 串口帧 =====================
void parseLd2410Frame(const uint8_t* frame, size_t len) {
  // 标准基本模式数据帧最小长度 23 字节：
  // [0..3]  F4 F3 F2 F1 (帧头)
  // [4..5]  数据长度 (小端，基本模式为 0x000D = 13)
  // [6]     数据类型 (0x02=基本目标数据, 0x01=工程模式)
  // [7]     0xAA (头标志)
  // [8]     目标状态 (0=无, 1=运动, 2=静止, 3=运动+静止)
  // [9..10] 运动目标距离 (cm)
  // [11]    运动目标能量值 (0..100)
  // [12..13] 静止目标距离 (cm)
  // [14]    静止目标能量值 (0..100)
  if (len < 23) return;
  if (frame[0] != 0xF4 || frame[1] != 0xF3 || frame[2] != 0xF2 || frame[3] != 0xF1) return;
  if (frame[7] != 0xAA) return;

  latestRadar.valid = true;
  latestRadar.targetState = frame[8];
  latestRadar.occupied = (frame[8] != 0);
  latestRadar.movingEnergy = frame[11];
  latestRadar.staticEnergy = frame[14];
  latestRadar.updatedMs = millis();
}

void pollRadarSerial() {
  while (RadarSerial.available() > 0) {
    uint8_t b = static_cast<uint8_t>(RadarSerial.read());
    if (radarBufLen >= sizeof(radarBuf)) {
      radarBufLen = 0;
    }
    radarBuf[radarBufLen++] = b;

    // 同步帧头 F4 F3 F2 F1
    if (radarBufLen >= 4) {
      if (radarBuf[radarBufLen - 4] == 0xF4 && radarBuf[radarBufLen - 3] == 0xF3 &&
          radarBuf[radarBufLen - 2] == 0xF2 && radarBuf[radarBufLen - 1] == 0xF1) {
        radarBuf[0] = 0xF4;
        radarBuf[1] = 0xF3;
        radarBuf[2] = 0xF2;
        radarBuf[3] = 0xF1;
        radarBufLen = 4;
        continue;
      }
    }

    // 匹配帧尾 F8 F7 F6 F5
    if (radarBufLen >= 23 &&
        radarBuf[radarBufLen - 4] == 0xF8 && radarBuf[radarBufLen - 3] == 0xF7 &&
        radarBuf[radarBufLen - 2] == 0xF6 && radarBuf[radarBufLen - 1] == 0xF5) {
      parseLd2410Frame(radarBuf, radarBufLen);
      radarBufLen = 0;
    }
  }
}

// ===================== 6. 初始化与主循环 =====================
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== 百家安 ESP32-C3 传感器直连节点启动 ===");

  pinMode(PIN_DOOR_SENSOR, INPUT_PULLUP);
  pinMode(PIN_ALARM_BUTTON, INPUT_PULLUP);
  pinMode(PIN_BOOT_BUTTON, INPUT_PULLUP);

  // 常闭磁控门磁：磁铁靠近时闭合接地(LOW=关门)，门打开离开磁铁时悬空拉高(HIGH=开门)
  lastDoorOpen = (digitalRead(PIN_DOOR_SENSOR) == HIGH);

  // 海凌科 HLK-LD2410C 出厂默认波特率为 256000
  RadarSerial.begin(256000, SERIAL_8N1, PIN_RADAR_RX, PIN_RADAR_TX);

  ensureWiFi();
  // 启动后发送一条当前门磁基线状态，让云端面板立即显示「真硬件在线」
  String initPayload = String("{\"device_id\":\"front_door_01\",\"is_open\":") +
                       (lastDoorOpen ? "true" : "false") +
                       ",\"location\":\"大门\",\"is_real_hardware\":true}";
  postStandardEvent("ha.door_sensor", "door_open", initPayload, "low");
}

void loop() {
  pollRadarSerial();
  unsigned long now = millis();

  // 1) 门磁状态变化监测（防抖 120ms）
  bool currentDoorOpen = (digitalRead(PIN_DOOR_SENSOR) == HIGH);
  if (currentDoorOpen != lastDoorOpen && (now - lastDoorChangeMs) > DOOR_DEBOUNCE_MS) {
    lastDoorOpen = currentDoorOpen;
    lastDoorChangeMs = now;
    Serial.printf("[门磁] 状态变化 -> %s\n", currentDoorOpen ? "打开" : "关闭");
    String payload = String("{\"device_id\":\"front_door_01\",\"is_open\":") +
                     (currentDoorOpen ? "true" : "false") +
                     ",\"location\":\"大门\",\"is_real_hardware\":true}";
    postStandardEvent("ha.door_sensor", "door_open", payload, "low");
  }

  // 2) 物理紧急报警按键监测（大按键 GPIO5 或 板载 BOOT 键 GPIO9）
  bool alarmPressed = (digitalRead(PIN_ALARM_BUTTON) == BUTTON_PRESSED_STATE) ||
                      (digitalRead(PIN_BOOT_BUTTON) == LOW);
  if (alarmPressed && (now - lastAlarmTriggerMs) > ALARM_COOLDOWN_MS) {
    lastAlarmTriggerMs = now;
    Serial.println("[紧急按键] 触发安全模拟 CO/燃气报警 -> 直达云端绕过大模型！");
    String payload = "{\"device_id\":\"emergency_btn_01\",\"room\":\"客厅/卧室\",\"level\":\"critical\",\"is_real_hardware\":true}";
    postStandardEvent("ha.safety_alarm", "co_alarm", payload, "high");
  }

  // 3) 毫米波雷达定时心跳上报（每 15 秒上报实时能量值，配合云端“防假在线自检”）
  if (now - lastRadarReportMs >= RADAR_REPORT_INTERVAL_MS) {
    lastRadarReportMs = now;
    if (latestRadar.valid && (now - latestRadar.updatedMs) < 10000) {
      int maxEnergy = max(static_cast<int>(latestRadar.movingEnergy), static_cast<int>(latestRadar.staticEnergy));
      String payload = String("{\"device_id\":\"bedroom_radar_01\",\"occupied\":") +
                       (latestRadar.occupied ? "true" : "false") +
                       ",\"energy\":" + String(maxEnergy) +
                       ",\"moving_energy\":" + String(latestRadar.movingEnergy) +
                       ",\"static_energy\":" + String(latestRadar.staticEnergy) +
                       ",\"is_real_hardware\":true}";
      postStandardEvent("ha.mmwave_radar", "presence", payload, "low");
    } else {
      Serial.println("[雷达] 暂未收到 HLK-LD2410C 串口帧，请检查 5V 供电与 TX/RX 交叉接线");
    }
  }

  delay(20);
}
