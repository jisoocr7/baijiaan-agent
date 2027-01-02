#pragma once
#define pdMS_TO_TICKS(v) (v)
struct usb_serial_jtag_driver_config_t { uint32_t tx_buffer_size, rx_buffer_size; };
static uint8_t input[8192], sent[65536];
static size_t bytesReady, sentCount;
static bool connected = true;
static int usb_serial_jtag_driver_install(usb_serial_jtag_driver_config_t*) { return ESP_OK; }
static bool usb_serial_jtag_is_connected() { return connected; }
static int usb_serial_jtag_read_bytes(void* p, uint32_t n, int) {
    if (n > bytesReady) n = bytesReady;
    if (n > 64) n = 64;
    memcpy(p, input, n);
    bytesReady -= n;
    memmove(input, input + n, bytesReady);
    return n;
}
static int usb_serial_jtag_write_bytes(const void* p, size_t n, int) {
    if (!connected) return 0;
    assert(sentCount + n <= sizeof(sent));
    memcpy(sent + sentCount, p, n);
    sentCount += n;
    return int(n);
}
