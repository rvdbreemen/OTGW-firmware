#pragma once
#include <atomic>
#include <stdint.h>

// Single firmware translation unit. The loop and async_tcp both accept commands.
// This is an invalidation token, not a count of physical changes or an owner ID.
static uint32_t controlBootId;
static std::atomic<uint32_t> controlRevisionValue{0};
static inline void controlBump() {
  controlRevisionValue.fetch_add(1u, std::memory_order_release);
}
static inline uint32_t controlRevision() {
  return controlRevisionValue.load(std::memory_order_acquire);
}

static inline void controlCommand(const char* cmd, int len, bool picBridge = false) {
  if (!cmd || len < 3 || cmd[2] != '=') return;
  if ((cmd[0] == 'T' && (cmd[1] == 'T' || cmd[1] == 'C')) ||
      (picBridge && cmd[0] == 'G' && cmd[1] == 'W')) controlBump();
}

// Loop only. Keep the baseline separate from MQTT's cache, which also sees replay.
static int8_t controlLastPicMode = -1;
// TASK-3852: the PIC does not say that the thermostat ended a TT=/TC=, so follow its own rule on the frames it reports
// (gateway.asm 6.8 MessageID9, MessageID16). The value comes from the PIC's answer to MsgID 9: it is what the PIC compares
// with, and nothing is judged before the thermostat was told.
static uint16_t controlPicOverride;    // f8.8, 0 = none
static uint8_t  controlPicMisses;      // 4 = the thermostat took it over: the next other setpoint ends it
static inline void controlPicAnswer9(uint16_t f88) {
  if (f88 != controlPicOverride) controlPicMisses = 0;
  if (!f88 && controlPicOverride) controlBump();   // back to "no override": also catches an end whose frame we missed
  controlPicOverride = f88;
}
static inline void controlPicSetpoint(uint16_t f88) {
  if (!controlPicOverride) return;
  const int32_t delta = (int32_t)(int16_t)f88 - (int16_t)controlPicOverride;
  if (delta >= -32 && delta < 32) { controlPicMisses = 4; return; }   // the same within 0.125 C
  if (controlPicMisses < 4 && ++controlPicMisses < 4) return;
  controlPicOverride = 0;
  controlBump();
}
// The PIC drops a TT=/TC= with the thermostat, also one that it had not passed on yet: count every loss.
static inline void controlPicThermostatGone() {
  controlPicOverride = 0;
  controlBump();
}
static inline void controlPicRestart() {
  controlLastPicMode = -1;
  controlPicOverride = 0;
  controlBump();
}
static inline void controlPicMode(bool gateway) {
  if (controlLastPicMode >= 0 && controlLastPicMode != gateway) controlBump();
  controlLastPicMode = gateway;
}
