// Remote telemetry: the location in the device record (TASK-3341, ADR-337).
//
// The device record holds lat and lon at 0.1 degree (null = not set). Every location change reaches it through its own PATCH, and
// the PATCH counts as done only when its reply echoes the sent values. This file is the pure part: the generation pair, the PATCH
// body, the record parser, the echo check and the meaning of a reply. The calls (the PATCH itself, the login compare) are in
// RemoteTelemetryDevice.h. Host-compilable, tested by tests/test_location_devicerecord_3341.py.
//
// A generation pair instead of one flag: `gen` goes up on every location change and when telemetry is switched on, `synced` holds the
// generation the record is known to have; they differ at boot. The telemetry task reads `gen` first, then the coordinates, sends
// them, and on a confirmed reply sets `synced` to the generation it read. A change that lands during the PATCH leaves the two
// unequal, so it is sent next; a single flag set by the reply would lose it. A lost increment (two setters on two tasks) is harmless:
// the value still ends above the one the task read.
#pragma once
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace rtel {

struct LocSync {
  volatile uint32_t gen;      // bumped by every location change, and at telemetry switch-on
  volatile uint32_t synced;   // the generation the device record is known to have; unequal to gen at boot
  bool failed;                // telemetry task only: set by a refused PATCH, cleared by the next login or token refresh
  uint32_t failCount;         // loc_sync_fail in the telemetry status
  uint8_t laterRun;           // telemetry task only: PATCHes in a row that asked for a retry (locBound); a synced reply and every login reset it
};

inline void locBump(LocSync &s) { s.gen = s.gen + 1u; }

// Something to send: telemetry on, the record behind the current generation, and no refusal waiting for the next refresh.
inline bool locDue(const LocSync &s, bool on) {
  return on && s.gen != s.synced && !s.failed;
}

// The location as it goes out: the generation read first, then the coordinates (already rounded to 0.1 degree by the caller).
struct LocNow {
  uint32_t gen;
  bool wantNull;   // 0,0 (not set) or an opted-out gateway: the record gets null
  float lat, lon;
};

inline bool locWantNull(bool optedOut, float lat, float lon) {
  return optedOut || (lat == 0.0f && lon == 0.0f);
}

// {"lat":52.4,"lon":4.9} or {"lat":null,"lon":null}. A value on the 0.1 grid prints with one decimal; a minus zero was already dropped by the caller.
inline int locBody(char *out, size_t cap, const LocNow &now) {
  if (now.wantNull) return snprintf(out, cap, "{\"lat\":null,\"lon\":null}");
  return snprintf(out, cap, "{\"lat\":%.1f,\"lon\":%.1f}", (double)now.lat, (double)now.lon);
}

// What a reply (or the record in a login reply) says about lat and lon.
struct LocRec {
  bool has;     // both keys are there; false for a server without the fields, or a reply cut short
  bool unset;   // null or 0 on both axes: the record holds no location (a server that stores no null answers 0)
  float lat, lon;
};

// One axis: "key": followed by null or a number.
inline bool locAxis(const char *from, const char *key, float &v) {
  const char *p = strstr(from, key);
  if (!p) return false;
  p += strlen(key);
  while (*p == ' ') p++;
  if (!strncmp(p, "null", 4)) { v = 0.0f; return true; }
  char *end = nullptr;
  const double d = strtod(p, &end);
  if (end == p) return false;
  v = (float)d;
  return true;
}

// after: where to start looking (the login reply keeps the record behind "record"), or nullptr for a PATCH reply.
inline LocRec locParse(const char *json, const char *after) {
  LocRec r = {false, false, 0.0f, 0.0f};
  const char *from = after ? strstr(json, after) : json;
  if (!from) return r;
  if (!locAxis(from, "\"lat\":", r.lat) || !locAxis(from, "\"lon\":", r.lon)) return r;
  r.has = true;
  r.unset = fabsf(r.lat) < 0.05f && fabsf(r.lon) < 0.05f;
  return r;
}

// The record holds what is being sent: the same 0.1 degree values, or no location when null was sent.
inline bool locSame(const LocRec &rec, const LocNow &now) {
  if (!rec.has) return false;
  if (now.wantNull) return rec.unset;
  return fabsf(rec.lat - now.lat) < 0.05f && fabsf(rec.lon - now.lon) < 0.05f;
}

enum LocResult : uint8_t {
  LOC_SYNCED,   // 200 and the echo holds the sent values
  LOC_LATER,    // no answer, 5xx or 401: still unsynced, tried again with the next upload; locBound turns the fourth in a row into LOC_FAIL (ADR-337 decision 4)
  LOC_FAIL      // any other status, or a 200 without the values: counted, and not tried again before the next login or token refresh
};

inline LocResult locClassify(int status, const char *body, const LocNow &now) {
  if (status == 200) return locSame(locParse(body ? body : "", nullptr), now) ? LOC_SYNCED : LOC_FAIL;
  if (status <= 0 || status >= 500 || status == 401) return LOC_LATER;
  return LOC_FAIL;
}

// ADR-337 decision 4, bounded: a reply that asks for a retry (LOC_LATER) is retried with the next upload LOC_LATER_MAX times in a row, the next
// one counts as LOC_FAIL. A server that answers the batch but never the PATCH then costs three waits and is left alone until the next login
// or refresh, and shows in loc_sync_fail. The upload backoff does not see this PATCH: it follows the batch outcome only.
static const uint8_t LOC_LATER_MAX = 3;

inline LocResult locBound(LocSync &s, LocResult r) {
  if (r == LOC_SYNCED) { s.laterRun = 0; return r; }
  if (r != LOC_LATER) return r;
  if (s.laterRun >= LOC_LATER_MAX) return LOC_FAIL;
  s.laterRun++;
  return LOC_LATER;
}

// A login reply and every token refresh: equal values mark the generation that was read as synced without a PATCH, other values (or
// no fields) mark it unsynced, so a drift between gateway and record heals within one refresh interval. A refused sync may try
// again now: at most one try per refresh, so a server that cannot store the value sees four an hour.
inline void locOnAuth(LocSync &s, const LocNow &now, const LocRec &rec) {
  s.laterRun = 0;
  s.failed = false;
  s.synced = locSame(rec, now) ? now.gen : now.gen - 1u;
}

}  // namespace rtel
