// Host stub of esp_idf_version.h: the library only asks whether the GPTimer config has intr_priority (IDF 5.1 and later).
#pragma once
#define ESP_IDF_VERSION_VAL(a, b, c) (((a) << 16) | ((b) << 8) | (c))
#define ESP_IDF_VERSION ESP_IDF_VERSION_VAL(5, 5, 1)
