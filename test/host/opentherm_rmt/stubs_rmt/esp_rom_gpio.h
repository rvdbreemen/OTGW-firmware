// Host stub of esp_rom_gpio.h (the ROM matrix call the pad hand-back uses).
#pragma once
#include "Arduino.h"
void esp_rom_gpio_connect_out_signal(uint32_t gpio_num, uint32_t signal_idx, bool out_inv, bool oen_inv);
