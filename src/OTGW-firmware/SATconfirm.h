/*
***************************************************************************
*  Program  : SATconfirm.h
*  Purpose  : pure decision of ADR-439: SAT stops when an outside controller no longer confirms it.
*             No Arduino, no globals: the host test (tests/test_sat_confirm_3986.py) compiles this file as it is.
***************************************************************************
*/
#pragma once
#include <stdint.h>

#define SAT_CONFIRM_MIN_MINUTES 2
#define SAT_CONFIRM_MAX_MINUTES 240

// The setting SATconfirmtimeout: 0 = off (the default), else 2 to 240 minutes. 1 becomes 2.
static inline uint8_t satConfirmClampMinutes(long minutes)
{
  if (minutes <= 0) return 0;
  if (minutes < SAT_CONFIRM_MIN_MINUTES) return SAT_CONFIRM_MIN_MINUTES;
  return minutes > SAT_CONFIRM_MAX_MINUTES ? SAT_CONFIRM_MAX_MINUTES : (uint8_t)minutes;
}

// Both in ms of the clock that starts with the gateway. The defaults are right for a restart: the period runs from 0 and nobody
// has confirmed yet. volatile: a REST or MQTT handler writes confirmedMs on another task than the one that decides.
struct SatConfirmTimes {
  volatile uint32_t startMs = 0;       // start of the period: the gateway starts, SAT is switched on, the setting leaves 0
  volatile uint32_t confirmedMs = 0;   // the last confirmation since then, 0 = none
};

static inline void satConfirmNote(SatConfirmTimes& t, uint32_t nowMs)
{
  t.confirmedMs = nowMs ? nowMs : 1;   // 0 means "none"
}

enum SatConfirmState : uint8_t {
  SAT_CONFIRM_OFF = 0,        // the setting is 0
  SAT_CONFIRM_INACTIVE = 1,   // SATenabled is off: no period, also during the takeover of SATmqttfallback
  SAT_CONFIRM_OK = 2,
  SAT_CONFIRM_WAITING = 3,    // after a restart, no confirmation yet
  SAT_CONFIRM_EXPIRED = 4     // the period is over: switch SAT off
};

static inline const char* satConfirmStateName(SatConfirmState s)   // in the REST status and in MQTT
{
  switch (s) {
    case SAT_CONFIRM_INACTIVE: return "inactive";
    case SAT_CONFIRM_OK:       return "ok";
    case SAT_CONFIRM_WAITING:  return "waiting";
    case SAT_CONFIRM_EXPIRED:  return "expired";
    default:                   return "off";
  }
}

struct SatConfirmView {
  SatConfirmState state;
  uint32_t        remainingS;   // whole seconds left, rounded up; 0 without a period
};

// waits: SAT was on when the gateway started and still waits for its first confirmation.
// The function reads the clock itself, after the two times. In the other order a confirmation that lands in between lies after "now":
// its age is then almost 49.7 days, and SAT stops because of a confirmation.
static inline SatConfirmView satConfirmDecide(uint8_t timeoutMin, bool satEnabled, bool waits, const SatConfirmTimes& t, unsigned long (*clock)())
{
  if (timeoutMin == 0) return { SAT_CONFIRM_OFF, 0 };
  if (!satEnabled) return { SAT_CONFIRM_INACTIVE, 0 };
  const uint32_t startMs = t.startMs;
  const uint32_t confirmedMs = t.confirmedMs;
  const uint32_t nowMs = (uint32_t)clock();
  // The start counts only until the first confirmation. The youngest of the two is wrong: 49.7 days after the start its age begins at 0 again.
  const uint32_t ageMs = nowMs - (confirmedMs != 0 ? confirmedMs : startMs);     // unsigned: right across the wrap of the clock
  const uint32_t limitMs = timeoutMin * 60000UL;
  if (ageMs >= limitMs) return { SAT_CONFIRM_EXPIRED, 0 };
  return { waits && confirmedMs == 0 ? SAT_CONFIRM_WAITING : SAT_CONFIRM_OK, (limitMs - ageMs + 999) / 1000 };
}
