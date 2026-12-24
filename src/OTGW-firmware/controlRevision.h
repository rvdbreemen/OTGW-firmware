#pragma once
#include <stdint.h>

// Single firmware translation unit. The loop and async_tcp both accept commands.
// This is an invalidation token, not a count of physical changes or an owner ID.
static uint32_t controlBootId;
static uint32_t controlRevisionValue;
static inline void controlBump() {
  __atomic_fetch_add(&controlRevisionValue, 1u, __ATOMIC_RELAXED);
}
static inline uint32_t controlRevision() {
  return __atomic_load_n(&controlRevisionValue, __ATOMIC_RELAXED);
}

static inline void controlCommand(const char* cmd, int len, bool picBridge = false) {
  if (!cmd || len < 3 || cmd[2] != '=') return;
  if ((cmd[0] == 'T' && (cmd[1] == 'T' || cmd[1] == 'C')) ||
      (picBridge && cmd[0] == 'G' && cmd[1] == 'W')) controlBump();
}

// Loop only. Keep the baseline separate from MQTT's cache, which also sees replay.
static int8_t controlLastPicMode = -1;
static inline void controlPicRestart() {
  controlLastPicMode = -1;
  controlBump();
}
static inline void controlPicMode(bool gateway) {
  if (controlLastPicMode >= 0 && controlLastPicMode != gateway) controlBump();
  controlLastPicMode = gateway;
}
