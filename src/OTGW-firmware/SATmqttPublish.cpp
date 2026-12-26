/*
***************************************************************************
**  Program  : SATmqttPublish.cpp
**  Version  : v2.0.0-beta.1003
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
static inline bool     satHeartbeatDue(uint32_t nextRepublishMs);
static inline uint32_t satNextDeadline(bool wasFirstSeen);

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
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass
  shadow.last            = current;
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);
  char buf[16];
  dtostrf(current, 1, decimals, buf);
  sendMQTTData(topic, buf, retained);
  return true;
}

bool publishIfChangedI(const char* topic, int32_t current,
                       SATShadowI& shadow, bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (current != shadow.last);
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass
  shadow.last            = current;
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);
  char buf[16];
  snprintf_P(buf, sizeof(buf), PSTR("%ld"), (long)current);
  sendMQTTData(topic, buf, retained);
  return true;
}

bool publishIfChangedB(const char* topic, bool current,
                       SATShadowB& shadow, bool retained)
{
  const bool firstSeen    = (shadow.nextRepublishMs == 0);
  const bool valueDiff    = !firstSeen && (shadow.last != (int8_t)(current ? 1 : 0));
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass
  shadow.last            = (int8_t)(current ? 1 : 0);
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);
  sendMQTTData(topic, current ? "true" : "false", retained);
  return true;
}

bool publishIfChangedS(const char* topic, const char* current,
                       SATShadowS& shadow, bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (strncmp(current, shadow.last, sizeof(shadow.last)) != 0);
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass
  strlcpy(shadow.last, current, sizeof(shadow.last));
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);
  sendMQTTData(topic, current, retained);
  return true;
}

// ---------------------------------------------------------------------------
// Internal helpers
// ---------------------------------------------------------------------------

// True when the per-topic heartbeat deadline has elapsed. A deadline lies at most
// SAT_HEARTBEAT_MAX_MS ahead (satNextDeadline()); any other one has passed, also one
// of weeks ago, when SAT was off in between (TASK-3786).
static inline bool satHeartbeatDue(uint32_t nextRepublishMs) {
  const uint32_t ahead = nextRepublishMs - millis();
  return ahead == 0 || ahead > SAT_HEARTBEAT_MAX_MS;
}
static_assert(SAT_BOOT_SCATTER_MAX_MS <= SAT_HEARTBEAT_MAX_MS, "satHeartbeatDue() takes SAT_HEARTBEAT_MAX_MS for the longest deadline");

// Seed the next heartbeat deadline after a publish (boot-scatter on first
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
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);

  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass

  // Update shadow FIRST (re-entrancy safety — sendMQTTData may feedWatchDog/yield).
  shadow.last            = current;
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);

  // dtostrf matches the formatting convention used throughout satPublishMQTT().
  char buf[16];
  dtostrf(current, 1, decimals, buf);
  sendMQTTData(topic, buf, retained);
  return true;
}

// ---------------------------------------------------------------------------
// Int helper
// ---------------------------------------------------------------------------

bool publishIfChangedI(const __FlashStringHelper* topic, int32_t current,
                       SATShadowI& shadow, bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (current != shadow.last);
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);

  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass

  shadow.last            = current;
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);

  char buf[16];
  snprintf_P(buf, sizeof(buf), PSTR("%ld"), (long)current);
  sendMQTTData(topic, buf, retained);
  return true;
}

// ---------------------------------------------------------------------------
// Bool helper
//
// shadow.last carries an int8_t tri-state:
//   -1 = uninitialised (zero-init would give 0, so we treat shadow with
//        nextRepublishMs==0 AND last==0 as first-seen via a separate path
//        — see below).
//    0 = false published
//    1 = true published
//
// Because BSS zero-initialises last to 0, we can't distinguish "never
// published" from "published false" purely on last. We piggy-back on
// nextRepublishMs==0 to mean "never seen yet" (since the very first publish
// always sets it to now + scatter, which is non-zero).
// ---------------------------------------------------------------------------

bool publishIfChangedB(const __FlashStringHelper* topic, bool current,
                       SATShadowB& shadow, bool retained)
{
  const bool firstSeen    = (shadow.nextRepublishMs == 0);
  const bool valueDiff    = !firstSeen && (shadow.last != (int8_t)(current ? 1 : 0));
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);

  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass

  shadow.last            = (int8_t)(current ? 1 : 0);
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);

  sendMQTTData(topic, current ? "true" : "false", retained);
  return true;
}

// ---------------------------------------------------------------------------
// String helper
// ---------------------------------------------------------------------------

bool publishIfChangedS(const __FlashStringHelper* topic, const char* current,
                       SATShadowS& shadow, bool retained)
{
  const bool firstSeen    = !shadow.valid;
  const bool valueDiff    = !firstSeen && (strncmp(current, shadow.last, sizeof(shadow.last)) != 0);
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);

  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass

  strlcpy(shadow.last, current, sizeof(shadow.last));
  shadow.valid           = true;
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);

  sendMQTTData(topic, current, retained);
  return true;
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
  const bool firstSeen    = (shadow.nextRepublishMs == 0);
  const bool valueDiff    = !firstSeen && (shadow.last != (int8_t)(current ? 1 : 0));
  const bool heartbeatDue = !firstSeen && !valueDiff && satHeartbeatDue(shadow.nextRepublishMs);
  const bool stale = (shadow.epoch != g_satShadowEpoch);   // TASK-1603: HA came back online
  if (!firstSeen && !valueDiff && !heartbeatDue && !stale) return false;
  if (satOutboxFull()) return false;   // TASK-1339: shadow untouched, retried next pass
  shadow.last            = (int8_t)(current ? 1 : 0);
  shadow.epoch           = g_satShadowEpoch;
  shadow.nextRepublishMs = satNextDeadline(firstSeen);
  sendMQTTData(topic, current ? onLabel : offLabel, retained);
  return true;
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
  if (satOutboxFull()) {
    // TASK-1339: the caller's change signal is gone next pass (its source shadows are
    // already updated), so mark the blob due now; a first-seen blob stays first-seen.
    if (anyChanged && nextRepublishMs != 0) nextRepublishMs = millis();
    return false;
  }

  nextRepublishMs = satNextDeadline(firstSeen);
  sendMQTTData(topic, json, retained);
  return true;
}
