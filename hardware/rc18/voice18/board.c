#include <stdint.h>
#include "driver/i2c_master.h"
#include "driver/i2s_std.h"

static i2c_master_dev_handle_t oled;
static i2s_chan_handle_t tx, rx;

bool panel_begin(void) {
    i2c_master_bus_handle_t bus;
    i2c_master_bus_config_t cfg = {
        .i2c_port = 0, .sda_io_num = 41, .scl_io_num = 42,
        .clk_source = I2C_CLK_SRC_DEFAULT, .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = 1
    };
    if (i2c_new_master_bus(&cfg, &bus) != ESP_OK) return false;
    i2c_device_config_t dev = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = 0x3C,
        .scl_speed_hz = 400000
    };
    if (i2c_master_bus_add_device(bus, &dev, &oled) != ESP_OK) return false;
    const uint8_t init[] = {
        0,0xae,0xd5,0x80,0xa8,31,0xd3,0,0x40,0x8d,0x14,0x20,0,0xa1,0xc8,
        0xda,2,0x81,0x8f,0xd9,0xf1,0xdb,0x40,0xa4,0xa6,0xaf
    };
    return i2c_master_transmit(oled, init, sizeof(init), 80) == ESP_OK;
}

bool panel_write(const uint8_t* pixels) {
    const uint8_t address[] = {0,0x21,0,127,0x22,0,3};
    return oled && i2c_master_transmit(oled, address, sizeof address, 80) == ESP_OK &&
           i2c_master_transmit(oled, pixels, 513, 120) == ESP_OK;
}

// Separate controllers, same microphone and amplifier wiring as speaker18.
static bool open_channel(bool output) {
    i2s_chan_handle_t *channel = output ? &tx : &rx;
    i2s_chan_config_t cfg = I2S_CHANNEL_DEFAULT_CONFIG(output ? I2S_NUM_0 : I2S_NUM_1,
                                                        I2S_ROLE_MASTER);
    cfg.dma_frame_num = 128;
    cfg.dma_desc_num = 6;
    cfg.auto_clear_after_cb = output;
    if (i2s_new_channel(&cfg, output ? channel : NULL, output ? NULL : channel) != ESP_OK)
        return false;
    i2s_std_config_t mode = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(16000),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED, .bclk = output ? 15 : 5, .ws = output ? 16 : 4,
            .dout = output ? 7 : I2S_GPIO_UNUSED, .din = output ? I2S_GPIO_UNUSED : 6
        }
    };
    mode.slot_cfg.slot_mask = I2S_STD_SLOT_LEFT;
    if (i2s_channel_init_std_mode(*channel, &mode) != ESP_OK ||
        i2s_channel_enable(*channel) != ESP_OK) {
        i2s_del_channel(*channel);
        *channel = NULL;
        return false;
    }
    return true;
}

bool duplex_begin(void) { return open_channel(true) && open_channel(false); }

bool duplex_end(void) {
    bool ok = true;
    if (rx) {
        if (i2s_channel_disable(rx) != ESP_OK || i2s_del_channel(rx) != ESP_OK) ok = false;
        rx = NULL;
    }
    if (tx) {
        if (i2s_channel_disable(tx) != ESP_OK || i2s_del_channel(tx) != ESP_OK) ok = false;
        tx = NULL;
    }
    return ok;
}

bool duplex_read(int32_t* raw, size_t bytes) {
    size_t got = 0;
    return i2s_channel_read(rx, raw, bytes, &got, 35) == ESP_OK && got == bytes;
}

bool duplex_write(const int32_t* raw, size_t bytes) {
    size_t sent = 0;
    return i2s_channel_write(tx, raw, bytes, &sent, 20) == ESP_OK && sent == bytes;
}
