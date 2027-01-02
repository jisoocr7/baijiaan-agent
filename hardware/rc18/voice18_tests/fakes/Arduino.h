#pragma once
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <string.h>
#define CONFIG_IDF_TARGET_ESP32S3 1
#define ARDUINO_USB_CDC_ON_BOOT 0
#define ARDUINO_USB_MODE 1
enum { INPUT_PULLUP = 2, LOW = 0, ESP_OK = 0 };
static uint32_t nowMs;
static bool pressedKey;
static uint32_t millis() { return nowMs; }
static int digitalRead(int) { return !pressedKey; }
static void pinMode(int, int) {}
static void delay(uint32_t ms) { nowMs += ms; }
struct { void restart() { assert(false); } } ESP;
