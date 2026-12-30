#pragma once
#include <stdint.h>
struct Snapshot18 {uint32_t magic,id;uint8_t s,src,got,fresh;};
struct Receipt18 {uint32_t magic,id;uint8_t got,online;uint8_t pad[2];};
constexpr uint32_t magic18=0x31414a42;
