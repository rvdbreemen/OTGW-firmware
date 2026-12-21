// Host stub of soc/gpio_struct.h: the one field the library reads, GPIO.func_out_sel_cfg[pin].func_sel (the signal the pad shows).
#pragma once
#include "Arduino.h"
typedef struct { struct { uint32_t func_sel; } func_out_sel_cfg[64]; } gpio_dev_t;
extern gpio_dev_t GPIO;
