// Host stub of the Arduino/ESP32 surface the OpenTherm library touches (TASK-3534.1, ADR-355).
// The library source under test is compiled UNCHANGED; only the platform is emulated here.
// The stub models the READING of the IDF in the spike note (pad source selected by the GPIO matrix, digitalWrite writes the
// GPIO output register). It proves library logic, not pad behaviour: the pad is measured on the bench.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <functional>

#define IRAM_ATTR
#define SOC_GPTIMER_SUPPORTED 1
#define SOC_RMT_SUPPORTED 1

typedef uint8_t byte;
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_FAIL -1

#define INPUT 0
#define OUTPUT 1
#define LOW 0
#define HIGH 1
#define CHANGE 3
#define bitRead(value, bit) (((value) >> (bit)) & 0x01)
#define digitalPinToInterrupt(p) (p)

unsigned long micros();
unsigned long millis();
void delay(unsigned long ms);
void delayMicroseconds(unsigned int us);
void yield();
void pinMode(int pin, int mode);
void digitalWrite(int pin, int level);
int digitalRead(int pin);
void attachInterrupt(int pin, void (*cb)(void), int mode);
void attachInterruptArg(int pin, void (*cb)(void *), void *arg, int mode);
void detachInterrupt(int pin);
void noInterrupts();
void interrupts();
