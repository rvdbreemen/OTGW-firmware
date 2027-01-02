/*
***************************************************************************
**  Program  : SATmqttPublish.cpp
**  Version  : v2.1.0-beta.10
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Implementation of the on-change + jittered-heartbeat SAT MQTT publish
**  helpers declared in SATmqttPublish.h (ADR-111).
**
**  Re-entrancy contract (precautionary): every helper updates `shadow` BEFORE
**  calling sendMQTTData. On ESP32 (ADR-128 dropped ESP8266) feedWatchDog() does
**  not yield and doAutoConfigure runs async, so sendMQTTData no longer re-enters
**  doBackgroundTasks cooperatively; the shadow-before-publish ordering is kept so
**  any future yielding path still cannot observe a stale shadow and double-publish.
**  A publish that sendMQTTData() refuses puts the old shadow back (TASK-3705), so the
**  value stays due.
**
***************************************************************************
*/
#include "SATmqttPublish.h"

#include <Arduino.h>
#include <stdio.h>
#include <math.h>
#include <string.h>

// Forward-declare just the sendMQTTData overloads we need. We deliberately
// do NOT include OTGW-firmware.h here — that header carries global variable
// definitions (state, OTlookupitem, ...) intended for the main TU only and
// would cause multiple-definition link errors in this separate compilation
// unit.
bool sendMQTTData(const __FlashStringHelper* topic, const char* json, const bool retain);
bool sendMQTTData(const char* topic, const char* json, const bool retain);

// Forward-declare the internal helpers so the char* overloads (defined first
// in this file) can call them — the definitions live further down to keep
// related code grouped.
static inline bool     satRepeatDue(uint16_t nextRepublishS);
static inline uint16_t satNextRepeatS(bool wasFirstSeen);

// TASK-1339 outbox gate (see SATmqttPublish.h). Only reached when a helper has a
// publish due, so the outbox walk in mqttOutboxDepth() is not paid on quiet passes.
static bool s_satPublishDeferred = false;

// TASK-1603 (ADR-174): see SATmqttPublish.h.
uint8_t g_satShadowEpoch = 0;

// Loop task only (the statics are not atomic): every caller runs from loop(): satControlLoopRun() (SATcontrol.ino:8074-8075, 8265),
// satBLELoop() (OTGW-firmware.ino:1243) and the helpers called from them.
// ADR-265 cut 1 liveness, in time and not in passes (TASK-3103): the gate is also asked outside satPublishMQTT() (the climate
// bridge and the core state every SAT loop, SATcontrol.ino satPublishClimateBridge(); the BLE helpers), where no pass boundary
// ever re-armed an allowance, so after one forced publish those asks stayed refused for good. Now: s_satPaceWaitSinceMs is the
// first refusal of the current closed stretch; a stretch ends only when the pacer says yes (an asker that comes every 10 s must
// not restart the wait with each ask, or it would never be forced). Once the stretch is MQTT_PACE_MAX_WAIT_MS old, one ask goes
// through without a yes at most every SAT_PACE_FORCE_EVERY_MS (s_satPaceLastForcedMs): at most 2 forced publishes per second in
// total, whatever the number of askers and whether the refusal comes from the outbox or from the block.
static uint32_t s_satPaceWaitSinceMs = 0;
static uint32_t s_satPaceLastForcedMs = 0;
static constexpr uint32_t SAT_PACE_FORCE_EVERY_MS = 500;   // the old rate: one per 500 ms pass; a refusal caused by the outbox is never forced faster
// Per-producer counters since boot (/api/v2/device/info hd_pace_sat_no, hd_pace_sat_live): s_satPaceNo counts every refusal
// by the pacer, including the ones the liveness bound let through anyway; s_satPaceLive counts only those forced publishes.
static uint32_t s_satPaceNo = 0;
static uint32_t s_satPaceLive = 0;
uint32_t satPaceNoCount()   { return s_satPaceNo; }
uint32_t satPaceLiveCount() { return s_satPaceLive; }

bool satPublishDeferred()      { return s_satPublishDeferred; }
void satPublishDeferredClear() {
  s_satPublishDeferred = false;
}

static inline bool satOutboxFull() {
  // TASK-1757: right after a connect, wait until the outbox is shallow (MQTTstuff.ino mqttConnectPaceHold())
  const bool oldGateOpen = !mqttConnectPaceHold() && mqttOutboxDepth() <= SAT_MQTT_OUTBOX_LIMIT;
  // kMqttPaceOn: the compile-time default; mqttPaceSatEnabled(): the prerelease runtime flag (state.debug.bPaceSat, RAM only).
  const bool paced = kMqttPaceOn && mqttPaceSatEnabled();
  if (oldGateOpen && !paced) { s_satPaceWaitSinceMs = 0; return false; }
  if (oldGateOpen) {
    // ADR-265 cut 1, on top of the old conditions: the shared pacer. The old gate stays until the target; the pacer only
    // makes this one stricter. Past MQTT_PACE_MAX_WAIT_MS without a yes, one ask per SAT_PACE_FORCE_EVERY_MS goes through (also
    // outside a pass), so liveness cannot rebuild the burst and cannot stop either.
    if (mqttPaceAllows()) { s_satPaceWaitSinceMs = 0; return false; }
    ++s_satPaceNo;
    uint32_t now = millis();
    if (now == 0) now = 1;
    if (s_satPaceWaitSinceMs == 0) s_satPaceWaitSinceMs = now;
    if ((uint32_t)(now - s_satPaceWaitSinceMs) >= MQTT_PACE_MAX_WAIT_MS &&
        (s_satPaceLastForcedMs == 0 || (uint32_t)(now - s_satPaceLastForcedMs) >= SAT_PACE_FORCE_EVERY_MS)) {
      s_satPaceLastForcedMs = now;
      ++s_satPaceLive;
      return false;
    }
  }
  s_satPublishDeferred = true;
  return true;
}

// TASK-3705: sendMQTTData() can refuse a publish (low heap, link just lost). The value then stays due: the old shadow comes
// back and the pass is repeated. After a refusal no SAT publish is tried for SAT_REFUSED_PAUSE_MS, longer than the 500 ms retry
// pass, so low memory does not give a refused publish and a log line twice a second. After that pause the topics behind the
// refused one get the first turn: a large one that keeps being refused must not hold up the rest. Loop task only.
static constexpr uint16_t SAT_REFUSED_PAUSE_MS = 2000;
static const void* s_satRefusedShadow = nullptr;   // shadow of the last refused publish, nullptr = the last one was accepted
static uint16_t    s_satRefusedMs     = 0;         // low 16 bits of millis(): after the wrap at 65 s at most one more pause
static bool        s_satRefusedPassed = false;     // its turn was skipped after the pause: the ones behind it may go

static bool satRefusedWait(const void* shadow) {
  if (s_satRefusedShadow == nullptr) return false;
  const uint16_t age = (uint16_t)((uint16_t)millis() - s_satRefusedMs);
  if (age >= 2 * SAT_REFUSED_PAUSE_MS) return false;               // nothing behind it was due
  if (age >= SAT_REFUSED_PAUSE_MS) {
    if (shadow == s_satRefusedShadow) s_satRefusedPassed = true;
    else if (s_satRefusedPassed) return false;
  }
  s_satPublishDeferred = true;
  return true;
}

template <typename Shadow>
static bool satPublishSettle(bool sent, Shadow& shadow, const Shadow& before) {
  if (sent) { s_satRefusedShadow = nullptr; return true; }
  shadow = before;
  s_satRefusedShadow = &shadow;
  s_satRefusedMs     = (uint16_t)millis();
  s_satRefusedPassed = false;
  s_satPublishDeferred = true;
  return false;
}

// ---------------------------------------------------------------------------
// const char* topic overloads — body is identical to the F() overloads. We
// duplicate (rather than template) because PROGMEM topic strings should stay
// in flash on ESP8266; templating would force one shared body and either
// drag F() topics into RAM or PSTR()-decode at every call.
// ---------------------------------------------------------------------------

bool publishIfChangedF(const char* topic, float current,
                       SATShadowF& shadow, float tolerance, uint8_t decimals,
                       bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (fabsf(current - shadow.last) >= tolerance);
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowF before = shadow;
  shadow.last            = current;
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);
  char buf[16];
  dtostrf(current, 1, decimals, buf);
  return satPublishSettle(sendMQTTData(topic, buf, retained), shadow, before);
}

bool publishIfChangedI(const char* topic, int32_t current,
                       SATShadowI& shadow, bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (current != shadow.last);
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowI before = shadow;
  shadow.last            = current;
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);
  char buf[16];
  snprintf_P(buf, sizeof(buf), PSTR("%ld"), (long)current);
  return satPublishSettle(sendMQTTData(topic, buf, retained), shadow, before);
}

bool publishIfChangedB(const char* topic, bool current,
                       SATShadowB& shadow, bool retained)
{
  const bool firstSeen    = (shadow.nextRepublishS == 0);
  const bool valueDiff    = !firstSeen && (shadow.last != (int8_t)(current ? 1 : 0));
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowB before = shadow;
  shadow.last            = (int8_t)(current ? 1 : 0);
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);
  return satPublishSettle(sendMQTTData(topic, current ? "true" : "false", retained), shadow, before);
}

bool publishIfChangedS(const char* topic, const char* current,
                       SATShadowS& shadow, bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (strncmp(current, shadow.last, sizeof(shadow.last)) != 0);
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowS before = shadow;
  strlcpy(shadow.last, current, sizeof(shadow.last));
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);
  return satPublishSettle(sendMQTTData(topic, current, retained), shadow, before);
}

// ---------------------------------------------------------------------------
// Internal helpers
// ---------------------------------------------------------------------------

// ADR-384: the four records keep the time of their next repeat as the low 16 bits of the uptime
// in whole seconds, which wrap every 18.2 hours. satNextRepeatS() plans at most
// SAT_REPEAT_LONGEST_S ahead, so a time further ahead than that has passed. This stays right
// when nobody looked at the record for hours (SAT off, MQTT down); a signed difference does not:
// after 9.1 hours it says "not due" for up to 9.1 hours more.
static constexpr uint16_t SAT_REPEAT_LONGEST_S = SAT_HEARTBEAT_MAX_MS / 1000UL + 1;   // + 1: a planned time of 0 becomes 1
static_assert(SAT_BOOT_SCATTER_MAX_MS <= SAT_HEARTBEAT_MAX_MS, "SAT_REPEAT_LONGEST_S and satHeartbeatDue() take SAT_HEARTBEAT_MAX_MS for the longest wait");

static inline bool satRepeatDue(uint16_t nextRepublishS) {
  const uint16_t left = (uint16_t)(nextRepublishS - platformUptimeSeconds());
  return left == 0 || left > SAT_REPEAT_LONGEST_S;
}

// The next repeat after a publish: boot scatter after the first publish, normal jitter after
// every later one. Never 0, because that means "never published" in SATShadowB.
static inline uint16_t satNextRepeatS(bool wasFirstSeen) {
  const uint32_t waitMs = wasFirstSeen ? satRandomBootScatterMs() : satRandomHeartbeatMs();
  const uint16_t at = (uint16_t)(platformUptimeSeconds() + waitMs / 1000UL);
  return at != 0 ? at : 1;
}

// The two below are for the JSON blobs only, which keep 32 bits in milliseconds (ADR-384 point 5).
// True when the heartbeat deadline of a blob has elapsed. A deadline lies at most
// SAT_HEARTBEAT_MAX_MS ahead (satNextDeadline()); any other one has passed, also one
// of weeks ago, when SAT was off in between (TASK-3786).
static inline bool satHeartbeatDue(uint32_t nextRepublishMs) {
  const uint32_t ahead = nextRepublishMs - millis();
  return ahead == 0 || ahead > SAT_HEARTBEAT_MAX_MS;
}

// Seed the next heartbeat deadline of a blob after a publish (boot-scatter on first
// publish, normal jitter on every subsequent publish).
static inline uint32_t satNextDeadline(bool wasFirstSeen) {
  return millis() + (wasFirstSeen ? satRandomBootScatterMs()
                                  : satRandomHeartbeatMs());
}

// ---------------------------------------------------------------------------
// Float helper
// ---------------------------------------------------------------------------

bool publishIfChangedF(const __FlashStringHelper* topic, float current,
                       SATShadowF& shadow, float tolerance, uint8_t decimals,
                       bool retained)
{
  const bool firstSeen   = !shadow.valid;
  const bool valueDiff   = !firstSeen && (fabsf(current - shadow.last) >= tolerance);
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);

  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowF before = shadow;

  // Update shadow FIRST (re-entrancy safety — sendMQTTData may feedWatchDog/yield).
  shadow.last            = current;
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);

  // dtostrf matches the formatting convention used throughout satPublishMQTT().
  char buf[16];
  dtostrf(current, 1, decimals, buf);
  return satPublishSettle(sendMQTTData(topic, buf, retained), shadow, before);
}

// ---------------------------------------------------------------------------
// Int helper
// ---------------------------------------------------------------------------

bool publishIfChangedI(const __FlashStringHelper* topic, int32_t current,
                       SATShadowI& shadow, bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (current != shadow.last);
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);

  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowI before = shadow;

  shadow.last            = current;
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);

  char buf[16];
  snprintf_P(buf, sizeof(buf), PSTR("%ld"), (long)current);
  return satPublishSettle(sendMQTTData(topic, buf, retained), shadow, before);
}

// ---------------------------------------------------------------------------
// Bool helper
//
// shadow.last is 0 (false published) or 1 (true published). BSS zero-init also
// gives 0, so last alone cannot tell "never published" from "published false":
// nextRepublishS == 0 means "never published". satNextRepeatS() never returns 0.
// ---------------------------------------------------------------------------

bool publishIfChangedB(const __FlashStringHelper* topic, bool current,
                       SATShadowB& shadow, bool retained)
{
  const bool firstSeen    = (shadow.nextRepublishS == 0);
  const bool valueDiff    = !firstSeen && (shadow.last != (int8_t)(current ? 1 : 0));
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);

  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowB before = shadow;

  shadow.last            = (int8_t)(current ? 1 : 0);
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);

  return satPublishSettle(sendMQTTData(topic, current ? "true" : "false", retained), shadow, before);
}

// ---------------------------------------------------------------------------
// String helper
// ---------------------------------------------------------------------------

bool publishIfChangedS(const __FlashStringHelper* topic, const char* current,
                       SATShadowS& shadow, bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (strncmp(current, shadow.last, sizeof(shadow.last)) != 0);
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);

  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowS before = shadow;

  strlcpy(shadow.last, current, sizeof(shadow.last));
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);

  return satPublishSettle(sendMQTTData(topic, current, retained), shadow, before);
}

// ---------------------------------------------------------------------------
// Bool helper with custom labels (ADR-111). Behaves like publishIfChangedB
// but emits caller-supplied on/off labels — for HA binary_sensor entities
// that expect "ON"/"OFF" or "1"/"0" instead of "true"/"false".
// ---------------------------------------------------------------------------

bool publishIfChangedBStr(const __FlashStringHelper* topic, bool current,
                          SATShadowB& shadow, const char* onLabel,
                          const char* offLabel, bool retained)
{
  const bool firstSeen    = (shadow.nextRepublishS == 0);
  const bool valueDiff    = !firstSeen && (shadow.last != (int8_t)(current ? 1 : 0));
  const bool heartbeatDue = !firstSeen && !valueDiff && satRepeatDue(shadow.nextRepublishS);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satRefusedWait(&shadow) || satOutboxFull()) return false;   // TASK-1339, TASK-3705: shadow untouched, retried next pass
  const SATShadowB before = shadow;
  shadow.last            = (int8_t)(current ? 1 : 0);
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishS  = satNextRepeatS(firstSeen);
  return satPublishSettle(sendMQTTData(topic, current ? onLabel : offLabel, retained), shadow, before);
}

// ---------------------------------------------------------------------------
// JSON attributes blob helper. Source-change signal comes from the caller
// (typically `anyChanged |= publishIfChangedF(...)` over the blob's source
// fields); the blob itself doesn't need a value-shadow because we never want
// to publish identical JSON. `nextRepublishMs == 0` doubles as the
// "uninitialised" marker (BSS zero-init).
// ---------------------------------------------------------------------------

bool publishJsonAttrIfChanged(const __FlashStringHelper* topic, const char* json,
                              uint32_t& nextRepublishMs, bool anyChanged,
                              bool retained)
{
  const bool firstSeen    = (nextRepublishMs == 0);
  const bool heartbeatDue = !firstSeen && satHeartbeatDue(nextRepublishMs);

  if (!firstSeen && !anyChanged && !heartbeatDue) return false;
  if (satRefusedWait(&nextRepublishMs) || satOutboxFull()) {
    // TASK-1339: the caller's change signal is gone next pass (its source shadows are
    // already updated), so mark the blob due now; a first-seen blob stays first-seen.
    if (anyChanged && nextRepublishMs != 0) nextRepublishMs = millis();
    return false;
  }

  // TASK-3705: a refused blob is due again at once (a first-seen one stays first-seen), like in the branch above.
  const uint32_t before = (anyChanged && !firstSeen) ? millis() : nextRepublishMs;
  nextRepublishMs = satNextDeadline(firstSeen);
  return satPublishSettle(sendMQTTData(topic, json, retained), nextRepublishMs, before);
}
