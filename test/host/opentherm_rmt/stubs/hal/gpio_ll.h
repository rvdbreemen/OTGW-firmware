// Host stub of hal/gpio_ll.h: the register write of the TX edge lands in the same fake output register as digitalWrite().
#pragma once
#include "Arduino.h"
#include "soc/gpio_struct.h"
inline void gpio_ll_set_level(gpio_dev_t *, uint32_t pin, uint32_t level) { digitalWrite((int)pin, (int)level); }
