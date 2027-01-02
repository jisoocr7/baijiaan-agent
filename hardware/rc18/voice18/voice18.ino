// Bench-only firmware for a separate S3. No Wi-Fi, cloud credentials or flash state.
#include <Arduino.h>
#include "driver/usb_serial_jtag.h"
#include "transport.h"
#include "text.h"

#if !CONFIG_IDF_TARGET_ESP32S3 || ARDUINO_USB_CDC_ON_BOOT || !ARDUINO_USB_MODE
#error Use ESP32-S3 Hardware CDC and JTAG, USB CDC On Boot Disabled (IDF owns CDC).
#endif

#ifndef BJA_VOICE_KEY
#define BJA_VOICE_KEY 0
#endif

extern "C" {
bool panel_begin();
bool panel_write(const uint8_t*);
bool duplex_begin();
bool duplex_end();
bool duplex_read(int32_t*, size_t);
bool duplex_write(const int32_t*, size_t);
}

static bja::Help help;
static bja::Button key;
static bja::Downlink down;
static bool armed = false, live = false, usable = false;
static uint32_t offered = 0;
static constexpr size_t block = 128;
static uint8_t up[bja::packet];
static size_t filled = 0;
static int16_t output[bja::samples * 3];
static size_t offset = 0, count = 0;
static char line[32];
static size_t used = 0;
static bool invalid = false;

static bool writeBytes(const void* data, size_t size) {
    return usb_serial_jtag_write_bytes(data, size, pdMS_TO_TICKS(40)) == int(size);
}
static bool sendLine(const char* s) { return writeBytes(s, strlen(s)); }

static bool show(int first, int second = -1) {
    uint8_t page[513] = {0x40};
    for (int row = 0; row < 2; ++row) {
        int index = row ? second : first;
        if (index < 0) continue;
        const uint8_t* word = bja::words[index];
        int x = (8 - word[0]) * 8;
        for (int i = 0; i < word[0]; ++i, x += 16) {
            const uint8_t* glyph = bja::font[word[i+1]];
            for (int half = 0; half < 2; ++half)
                memcpy(page + 1 + row * 256 + half * 128 + x, glyph + half * 16, 16);
        }
    }
    return panel_write(page);
}
static bool showIdle() {
    switch (help.state) {
        case bja::State::Pending: return show(1,11);
        case bja::State::Seen: return show(2,9);
        case bja::State::Failed: return show(3,7);
        default: return show(0);
    }
}

static void endCall() {
    live = armed = false;
    // If the peripheral cannot be stopped, reset rather than leave a live microphone.
    if (!duplex_end()) ESP.restart();
    used = filled = offset = count = 0;
    invalid = false;
    memset(up, 0, sizeof up);
    memset(down.frame, 0, sizeof down.frame);
    memset(output, 0, sizeof output);
    sendLine("BJA18 END\n");
    usable = showIdle();
}

static void command() {
    if (!strcmp(line, "BJA18 INFO")) {
        armed = usable && sendLine("BJA18 READY\n");
        offered = millis();
    } else if (!strcmp(line, "BJA18 START")) {
        if (!armed || !usable || millis() - offered >= 300000) {
            sendLine("BJA18 END\n");
            return;
        }
        armed = false;
        if (!show(4,5) || !duplex_begin() || !sendLine("BJA18 LIVE\n")) {
            endCall();
            return;
        }
        down.begin(millis());
        live = true;
    } else if (!strcmp(line, "BJA18 SEEN")) {
        if (help.receipt(true)) usable = showIdle();
    } else if (!strcmp(line, "BJA18 FAIL")) {
        if (help.receipt(false)) usable = showIdle();
    }
}

static void acceptAudio() {
    // Drop the oldest audio on bursts. Never delay local hang-up behind playback.
    const size_t capacity = sizeof(output) / sizeof(*output);
    if (count + bja::samples > capacity) {
        offset = (offset + count + bja::samples - capacity) % capacity;
        count = capacity - bja::samples;
    }
    for (size_t i = 0; i < bja::samples; ++i) {
        int16_t sample;
        memcpy(&sample, down.frame + 4 + 2*i, sizeof sample);
        output[(offset + count++) % capacity] = sample;
    }
}

static bool pump() {
    if (down.expired(millis()) || !usb_serial_jtag_is_connected()) return false;
    for (int i = 0; i < 8; ++i) {
        int n = usb_serial_jtag_read_bytes(down.frame + down.used, down.needed(), 0);
        if (n < 0) return false;
        if (!n) break;
        auto event = down.received(size_t(n), millis());
        if (event == bja::Stop || event == bja::Invalid) return false;
        if (event == bja::Play) acceptAudio();
    }
    int32_t raw[block];
    if (!duplex_read(raw, sizeof raw)) return false;
    for (size_t i = 0; i < block; ++i) {
        int16_t value = bja::capture(raw[i]);
        memcpy(up + 4 + 2*filled++, &value, sizeof value);
        raw[i] = 0;
        if (count) {
            raw[i] = bja::playback(output[offset]);
            offset = (offset + 1) % (sizeof(output) / sizeof(*output));
            --count;
        }
    }
    if (!duplex_write(raw, sizeof raw)) return false;
    if (filled == bja::samples) {
        bja::encode(up);
        filled = 0;
        if (!writeBytes(up, sizeof up)) return false;
    }
    return true;
}

void setup() {
    pinMode(BJA_VOICE_KEY, INPUT_PULLUP);
    usb_serial_jtag_driver_config_t usb = {};
    usb.tx_buffer_size = 8192;
    usb.rx_buffer_size = 8192;
    if (!panel_begin()) return;
    if (usb_serial_jtag_driver_install(&usb) != ESP_OK) {
        show(6,7);
        return;
    }
    usable = showIdle();
}

void loop() {
    if (!usable) { delay(100); return; }
    bool pressed = key.press(digitalRead(BJA_VOICE_KEY) == LOW, millis());
    if (live) {
        if (pressed || !pump()) endCall();
        return;
    }
    if (!usb_serial_jtag_is_connected()) {
        armed = false;
        used = 0;
        invalid = false;
        if (help.receipt(false)) usable = showIdle();
    }
    // A plugged-in cable does not prove the desktop process is still running.
    // Allow its 90 s delivery wait plus grace for the final request and receipt.
    if (help.state == bja::State::Pending && millis() - help.since >= 105000) {
        help.receipt(false);
        usable = showIdle();
        return;
    }
    if (pressed && help.request(millis())) {
        if (!armed || millis() - offered >= 300000 || !usb_serial_jtag_is_connected() ||
            !sendLine("BJA18 SOS\n")) help.receipt(false);
        usable = showIdle();
        return;
    }
    for (int i = 0; i < 128; ++i) {
        uint8_t ch = 0;
        if (usb_serial_jtag_read_bytes(&ch, 1, 0) != 1) break;
        if (ch == '\n') {
            line[used] = 0;
            if (!invalid) command();
            used = 0;
            invalid = false;
            if (live || !usable) return;
        } else if (used < sizeof(line)-1 && ch >= 32 && ch <= 126) {
            line[used++] = char(ch);
            // A desktop peer can also send STOP after a local button hang-up.
            if (used == 4 && !memcmp(line, "STOP", 4)) used = 0;
        } else invalid = true;
    }
    delay(2);
}
