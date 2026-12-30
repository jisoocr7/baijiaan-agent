#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
#include <string.h>

namespace bja {
inline bool validKey(const char* k) {
  if (strlen(k) != 32) return false;
  for (; *k; ++k)
    if (!((*k >= '0' && *k <= '9') || (*k >= 'a' && *k <= 'f'))) return false;
  return true;
}

enum Transport { INVALID_CONFIG, DEMO_HTTP, DEMO_HTTPS, HOME_HTTPS };

inline Transport transport(const char* url, const char* demo, bool home, bool hasCA) {
  const bool tls = !strncmp(url, "https://", 8);
  if ((!tls && strncmp(url, "http://", 7)) || tls != hasCA) return INVALID_CONFIG;
  const char* host = url + (tls ? 8 : 7);
  const char* path = strchr(host, '/');
  if (!path || host == path || strcmp(path, "/api/v1/events") ||
      strpbrk(host, "@?#\\ \r\n\t")) return INVALID_CONFIG;
  if (home) return tls && !*demo ? HOME_HTTPS : INVALID_CONFIG;
  if (tls) return validKey(demo) ? DEMO_HTTPS : INVALID_CONFIG;
  return !*demo || validKey(demo) ? DEMO_HTTP : INVALID_CONFIG;
}

struct Input {
  bool stable = false, candidate = false;
  uint32_t changed = 0;
  bool sample(bool value, uint32_t now, uint32_t debounce) {
    if (candidate != value) {
      candidate = value;
      changed = now;
    }
    if (stable == candidate || now - changed < debounce) return false;
    stable = candidate;
    return true;
  }
};

enum Event { NONE, SOS, CO_TEST, OPEN, CLOSED, PRESENCE, OFFLINE };

struct Button {
  Input level;
  uint32_t start = 0;
  bool pending = false;
  Event poll(bool pressed, uint32_t now, bool allowTest) {
    if (level.sample(pressed, now, 35)) {
      if (level.stable) {
        start = level.changed;
        pending = allowTest;
        if (!allowTest) return SOS;
      } else if (pending) {
        pending = false;
        return level.changed - start >= 2000 ? CO_TEST : SOS;
      }
    }
    if (pending && pressed && now - start >= 2000) {
      pending = false;
      return CO_TEST;
    }
    return NONE;
  }
};

// An already-high external input during demo boot is not a new press. Require a
// stable release first. Physical home SOS and the board's BOOT button stay direct.
struct ExternalButton {
  Button button;
  Input released;
  bool armed = false;
  Event poll(bool pressed, uint32_t now, bool demo, bool longPressTest) {
    if (demo && !armed) {
      if (released.sample(!pressed, now, 100) && released.stable) armed = true;
      return NONE;
    }
    return button.poll(pressed, now, demo && longPressTest);
  }
};

struct Radar {
  uint8_t buf[64] = {};
  size_t used = 0;
  bool valid = false, occupied = false;
  uint8_t moving = 0, still = 0;
  uint32_t updated = 0, frameSeq = 0;
  bool fresh(uint32_t now) const { return valid && now - updated < 10000; }

  void feed(uint8_t b, uint32_t now) {
    static const uint8_t header[] = {0xf4,0xf3,0xf2,0xf1};
    static const uint8_t tail[] = {0xf8,0xf7,0xf6,0xf5};
    buf[used++] = b;
    if (used >= 4 && !memcmp(buf + used - 4, header, 4)) {
      memcpy(buf, header, 4);
      used = 4;
    }
    if (used >= 6) {
      size_t size = (buf[4] | (buf[5] << 8)) + 10;
      if (size == used && used >= 23 && !memcmp(buf, header, 4)
          && ((buf[6] == 2 && size == 23) || buf[6] == 1)
          && buf[7] == 0xaa && buf[8] <= 3 && buf[11] <= 100 && buf[14] <= 100
          && buf[used-6] == 0x55 && buf[used-5] == 0 && !memcmp(buf+used-4, tail, 4)) {
        occupied = buf[8] != 0;
        moving = buf[11];
        still = buf[14];
        updated = now;
        ++frameSeq;  // Count only complete, validated frames, never upload attempts.
        valid = true;
        used = 0;
      }
    }
    if (used == sizeof(buf)) {
      memmove(buf, buf+used-3, 3);
      used = 3;
    }
  }
};

// Occupancy comes from the target flag, not the motion score. Bound a flapping
// target to one update per second, keep a heartbeat and report signal loss once.
struct RadarReporter {
  bool sent = false, offline = false, occupied = false;
  uint32_t started = 0, lastReport = 0;
  bool waitingAfterClose = false;
  uint32_t closeSeq = 0;

  void doorChanged(Radar& radar, bool open) {
    waitingAfterClose = !open;
    if (!open) {
      closeSeq = radar.frameSeq;
      radar.used = 0;  // Reject a partial frame that started before the closing edge.
    }
  }

  bool hasPostCloseFrame(const Radar& radar) const {
    return waitingAfterClose && radar.frameSeq != closeSeq;  // Includes UINT32_MAX -> 0.
  }

  Event poll(Radar& radar, uint32_t now, uint32_t heartbeat = 15000) {
    if (!radar.fresh(now)) {
      radar.valid = false;
      if (offline || (!sent && now - started < 10000)) return NONE;
      waitingAfterClose = false;
      offline = true;
      return OFFLINE;
    }
    // Suppress pre-close data even if a deferred change or heartbeat is due.
    if (waitingAfterClose && !hasPostCloseFrame(radar)) return NONE;
    const uint32_t elapsed = now - lastReport;
    if (!waitingAfterClose && sent && !offline && elapsed < heartbeat &&
        (occupied == radar.occupied || elapsed < 1000)) return NONE;
    waitingAfterClose = false;
    sent = true;
    offline = false;
    occupied = radar.occupied;
    lastReport = now;
    return PRESENCE;
  }
};

struct Report {
  bja::Event event;
  uint32_t at;
  bool occupied;
  uint8_t moving, still;
  uint32_t frameSeq;
};

inline bool eventBody(const Report& r, char* out, size_t capacity) {
  const char *source, *type;
  char payload[210];
  int n;
  bool alarm = false;
  switch (r.event) {
    case SOS:
      source="ha.safety_alarm"; type="sos_button"; alarm=true;
      n=snprintf(payload,sizeof(payload),R"({"device_id":"emergency_btn_01","is_real_hardware":true})");
      break;
    case CO_TEST:
      source="ha.safety_alarm"; type="co_alarm"; alarm=true;
      n=snprintf(payload,sizeof(payload),R"({"device_id":"co_demo","room":"模拟演示","is_real_hardware":false})");
      break;
    case OPEN: case CLOSED:
      source="ha.door_sensor"; type="door_open";
      n=snprintf(payload,sizeof(payload),R"({"device_id":"front_door_01","is_open":%s,"is_real_hardware":true})",
        r.event==OPEN?"true":"false");
      break;
    case PRESENCE: case OFFLINE:
      source="ha.mmwave_radar"; type="presence";
      if (r.event==OFFLINE)
        n=snprintf(payload,sizeof(payload),R"({"device_id":"bedroom_radar_01","is_real_hardware":true,"online":false,"state":"unavailable"})");
      else n=snprintf(payload,sizeof(payload),
        R"({"device_id":"bedroom_radar_01","is_real_hardware":true,"occupied":%s,"energy":%d,"moving_energy":%d,"static_energy":%d,"frame_seq":%lu})",
        r.occupied?"true":"false",r.moving>r.still?r.moving:r.still,r.moving,r.still,
        (unsigned long)r.frameSeq);
      break;
    default: return false;
  }
  if (n<0 || size_t(n)>=sizeof(payload)) return false;
  n=snprintf(out,capacity,
    R"({"user_id":"elder_001","source":"%s","type":"%s","payload":%s,"confidence":0.98,"sensitivity":"%s"})",
    source,type,payload,alarm?"high":"low");
  return n>0 && size_t(n)<capacity;
}
}
