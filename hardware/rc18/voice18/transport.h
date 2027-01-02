#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>

namespace bja {
constexpr size_t samples = 1024;
constexpr size_t bytes = 2 * samples;
constexpr size_t packet = 4 + bytes + 4;
constexpr uint32_t heartbeatMs = 2000;
constexpr uint32_t callMs = 300000;

inline uint32_t checksum(const uint8_t* data, size_t size) {
    uint32_t crc = 0xffffffffu;
    while (size--) {
        crc ^= *data++;
        for (int i = 0; i < 8; ++i)
            crc = (crc >> 1) ^ (crc & 1 ? 0xedb88320u : 0u);
    }
    return ~crc;
}

inline void encode(uint8_t* frame) {
    memcpy(frame, "BJAU", 4);
    uint32_t crc = checksum(frame + 4, bytes);
    for (size_t i = 0; i < 4; ++i)
        frame[4 + bytes + i] = uint8_t(crc >> (8 * i));
}

enum Action { Wait, Play, Stop, Invalid };

struct Downlink {
    uint8_t frame[packet]{};
    size_t used = 0;
    uint32_t started = 0, last = 0;

    void begin(uint32_t now) {
        used = 0;
        started = last = now;
    }
    bool expired(uint32_t now) const {
        return now - started >= callMs || now - last >= heartbeatMs;
    }
    size_t needed() const { return used < 4 ? 4 - used : packet - used; }
    Action received(size_t count, uint32_t now) {
        if (count > needed() || expired(now)) return Invalid;
        used += count;
        if (used < 4) return Wait;
        if (!memcmp(frame, "STOP", 4)) return Stop;
        if (memcmp(frame, "BJAU", 4)) return Invalid;
        if (used < packet) return Wait;
        uint32_t check = checksum(frame + 4, bytes);
        for (size_t i = 0; i < 4; ++i)
            if (frame[4 + bytes + i] != uint8_t(check >> (8 * i))) return Invalid;
        used = 0;
        last = now;
        return Play;
    }
};

enum class State { Idle, Pending, Seen, Failed };
struct Help {
    State state = State::Idle;
    uint32_t since = 0;
    bool request(uint32_t now) {
        if (state == State::Pending) return false;
        state = State::Pending;
        since = now;
        return true;
    }
    bool receipt(bool seen) {
        if (state != State::Pending) return false;
        state = seen ? State::Seen : State::Failed;
        return true;
    }
};

struct Button {
    bool raw = false, down = false, ready = true;
    uint32_t changed = 0, fired = 0;
    bool press(bool pressed, uint32_t now) {
        if (pressed != raw) { raw = pressed; changed = now; }
        if (now - changed < 40 || down == raw) return false;
        down = raw;
        if (!down || (!ready && now - fired < 400)) return false;
        fired = now;
        ready = false;
        return true;
    }
};

inline int16_t capture(int32_t raw) {
    const int32_t shifted = raw >> 12;
    return shifted < -32768 ? -32768 : shifted > 32767 ? 32767 : int16_t(shifted);
}
inline int32_t playback(int16_t sample) { return int32_t(sample) * 24576; }
}  // namespace bja
