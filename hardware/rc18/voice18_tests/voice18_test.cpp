#ifdef NDEBUG
#undef NDEBUG
#endif
#include "../voice18/voice18.ino"
#include <stdio.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static bool taking = false;
static size_t captured = 0, played = 0;
static bool canDraw = true;
extern "C" bool panel_begin() { return true; }
extern "C" bool panel_write(const uint8_t*) { return canDraw; }
extern "C" bool duplex_begin() {
    assert(!taking);
    taking = true;
    return true;
}
extern "C" bool duplex_end() { taking = false; return true; }
extern "C" bool duplex_read(int32_t* raw, size_t n) {
    assert(taking && n == block * 4);
    captured += block;
    for (size_t i = 0; i < block; ++i) raw[i] = 4096 * 23;
    nowMs += 8;
    return true;
}
extern "C" bool duplex_write(const int32_t* raw, size_t n) {
    assert(taking && n == block * 4);
    for (size_t i = 0; i < block; ++i) {
        if (raw[i]) {
            assert(raw[i] == -81 * 24576);
            ++played;
        }
    }
    return true;
}

static void receive(const void* p, size_t n) {
    assert(!bytesReady && n <= sizeof(input));
    memcpy(input, p, n);
    bytesReady = n;
    while (bytesReady) loop();
}
static void send(const char* s) { receive(s, strlen(s)); }
static void expect(const char* s) {
    assert(sentCount == strlen(s) && !memcmp(sent, s, sentCount));
    sentCount = 0;
}
static void button(bool pressed) {
    pressedKey = pressed;
    loop();
    nowMs += 41;
    loop();
}

static void start() {
    send("BJA18 INFO\n");
    expect("BJA18 READY\n");
    assert(!taking);
    send("BJA18 START\n");
    expect("BJA18 LIVE\n");
    assert(taking && live);
}

static void cross(const char* source, const char* target) {
    uint8_t frame[bja::packet];
    FILE* in = fopen(source, "rb");
    assert(in && fread(frame, sizeof frame, 1, in) == 1);
    fclose(in);
    start();
    receive(frame, sizeof frame);
    assert(live && taking);
    while (captured < bja::samples * 2) loop();
    assert(played == bja::samples && sentCount == bja::packet * 2);
    send("STOP");
    FILE* out = fopen(target, "wbx");
    assert(out && fwrite(sent, sentCount, 1, out) == 1);
    fclose(out);
}

// Binary test pipe to the actual Python bridge. No physical peripherals.
static void streamTest() {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    for (;;) {
        int op = getchar();
        if (op == 'K') {
            nowMs += 650;
            button(true);
            button(false);
        } else if (op == 'W') {
            unsigned char size[2];
            assert(fread(size, 2, 1, stdin) == 1);
            size_t n = size[0] + size[1]*256;
            uint8_t packet[bja::packet];
            assert(n && n <= sizeof packet && fread(packet, n, 1, stdin) == 1);
            receive(packet, n);
        } else if (op == 'R') {
            assert(live);
            for (int i=0; i<8 && !sentCount; ++i) loop();
        } else if (op == 'Q') {
            assert(!live && !taking && help.state == bja::State::Seen);
            assert(played == 16 * bja::samples && captured >= 16 * bja::samples);
            return;
        } else {
            assert(false);
        }
        putchar(int(sentCount & 255));
        putchar(int(sentCount >> 8));
        fwrite(sent, 1, sentCount, stdout);
        fflush(stdout);
        sentCount = 0;
    }
}

int main(int argc, char** argv) {
    setup();
    assert(usable && !taking);
    if (argc == 2 && !strcmp(argv[1], "--stream-test")) {
        streamTest();
        return 0;
    }
    if (argc == 3) {
        cross(argv[1], argv[2]);
        return 0;
    }
    assert(argc == 1);
    assert(bja::checksum((const uint8_t*)"123456789", 9) == 0xcbf43926u);
    assert(bja::capture(INT32_MIN) == -32768 && bja::capture(INT32_MAX) == 32767);
    send("BJA18 START\n");
    expect("BJA18 END\n");
    send("BJA18 SEEN\n");
    assert(help.state == bja::State::Idle);
    button(true);
    button(false);
    expect("");
    assert(help.state == bja::State::Failed);
    nowMs += 650;
    send("BJA18 INFO\n");
    expect("BJA18 READY\n");
    button(true);
    expect("BJA18 SOS\n");
    nowMs += 650;
    loop();
    button(false);
    button(true);
    button(false);
    expect("");
    send("BJA18 FAIL\n");
    assert(help.state == bja::State::Failed);
    nowMs += 650;
    button(true);
    button(false);
    expect("BJA18 SOS\n");
    nowMs += 105000;
    loop();
    send("BJA18 SEEN\n");
    assert(help.state == bja::State::Failed);
    nowMs += 650;
    button(true);
    button(false);
    expect("BJA18 SOS\n");
    send("BJA18 INFO\n");
    expect("BJA18 READY\n");
    send("BJA18 SEEN\n");
    assert(help.state == bja::State::Seen);
    assert(!captured);
    uint8_t frame[bja::packet] = {};
    for (size_t i = 0; i < bja::samples; ++i) {
        frame[4 + 2*i] = 0xaf;
        frame[5 + 2*i] = 0xff;
    }
    bja::encode(frame);
    start();
    receive(frame, sizeof frame);
    while (captured < 2 * bja::samples) loop();
    assert(played == bja::samples && sentCount == 2 * sizeof(frame));
    for (int j = 0; j < 2; ++j) {
        uint8_t* p = sent + j * sizeof(frame);
        assert(!memcmp(p, "BJAU", 4));
        for (size_t i = 0; i < bja::samples; ++i)
            assert(p[4 + 2*i] == 23 && p[5 + 2*i] == 0);
        uint32_t crc;
        memcpy(&crc, p + 4 + bja::bytes, 4);
        assert(crc == bja::checksum(p + 4, bja::bytes));
    }
    sentCount = 0;
    send("STOP");
    expect("BJA18 END\n");
    assert(!taking && !live && !count && !filled);
    start();
    frame[100] ^= 1;
    receive(frame, sizeof frame);
    assert(!taking && !live);
    expect("BJA18 END\n");
    start();
    receive(frame, 110);
    nowMs += 2000;
    loop();
    expect("BJA18 END\n");
    assert(!taking);
    start();
    nowMs += 450;
    button(true);
    assert(!taking);
    expect("BJA18 END\n");
    button(false);
    send("STOP");
    start();
    connected = false;
    loop();
    assert(!taking && !live);
    connected = true;
    start();
    nowMs += bja::callMs;
    down.last = nowMs;
    loop();
    assert(!taking);
    expect("BJA18 END\n");
    down.begin(UINT32_MAX - 1000);
    assert(!down.expired(996) && down.expired(999));
    send("BJA18 INFO\n");
    expect("BJA18 READY\n");
    canDraw = false;
    send("BJA18 START\n");
    expect("BJA18 END\n");
    assert(!taking && !usable);
    puts("PASS: SOS, retry/receipt, consent gate, duplex PCM, CRC, hang-up, loss, timeouts, rollover, display fault");
}
