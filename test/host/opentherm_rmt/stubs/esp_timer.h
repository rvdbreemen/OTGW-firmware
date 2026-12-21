// Host stub of esp_timer.h: the same fake clock as micros().
#pragma once
#include "Arduino.h"
inline int64_t esp_timer_get_time() { return (int64_t)micros(); }
