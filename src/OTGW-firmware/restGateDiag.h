/*
***************************************************************************
**  Program  : restGateDiag.h
**
**  TASK-3104 (REST concurrency study), parts A to C: the prerelease-only
**  instrumentation and switches of the REST admission gate. Everything in
**  this file exists only when _VERSION_PRERELEASE is defined, except the three
**  constants and the verdict function of the admission rule (ADR-300), which every build needs
**  (host tests tests/test_rest_gate_diag.py, tests/test_rest_admission_rule.py).
**
**  Pure helpers only (no globals of the firmware): the statistics rows, the
**  percentile, the endpoint row choice and the admission rule. They are
**  sliced into the host test unchanged.
***************************************************************************
*/
#pragma once

#include <stdint.h>

// TASK-3104, ADR-300: the REST admission rule exists in EVERY build, so its constants sit outside the prerelease guard below. A request
// beyond the first is admitted only when the largest free block holds the biggest single allocation (4096 B) plus the same again as
// headroom (REST_PRESIZE_HEADROOM, webServerCompat.h), and the free heap holds that plus the measured transient need of one request
// (REST_RMAX, series 4 of the TASK-3104 sweep). restRuleVerdict() below states the rule, restEffectiveInflightCap() (restAPI.ino) applies it.
static const uint32_t REST_RULE_BNEED       = 8192;
static const uint32_t REST_RULE_FNEED_BASE  = 8192;
static const uint32_t REST_RMAX             = 14336;

// TASK-3652: the floor of /api/v2/device/info, from what that handler really allocates. Two allocations must fit, and on a boot
// whose largest block is the 7668 B region (bench .63, 3 of 7 boots of beta.705) they must fit in that one block: the snapshot
// std::make_shared<DeviceInfoSnap> (restAPI.ino sendDeviceInfoV2; it throws on failure, so it must never be tried without room) and
// the response's send buffer (ESPAsyncWebServer WebResponses.cpp, new (std::nothrow) std::array<ASYNC_RESPONCE_BUFF_SIZE>).
// DEVICE_INFO_FLOOR_MARGIN covers the shared_ptr control blocks, the emit closure, the AsyncChunkedResponse (152 B) and the
// allocator headers. Replaces the 8192 B constant that predated the chunked emit (TASK-883).
static const uint32_t DEVICE_INFO_FLOOR_MARGIN = 1024;
static constexpr uint32_t deviceInfoFloor(uint32_t snapBytes, uint32_t sendBufBytes) {
  return snapBytes + sendBufBytes + DEVICE_INFO_FLOOR_MARGIN;
}
static inline bool deviceInfoAdmit(uint32_t maxBlock, uint32_t floorBytes) { return maxBlock >= floorBytes; }

enum RestGateReason : uint8_t { RGR_NONE = 0, RGR_FLOOR, RGR_BLOCK, RGR_FREE, RGR_CAP, RGR_TX, RGR_LOWHEAP, RGR_COUNT };

// Why the requirement rule refuses a NEW request while one is in flight, or RGR_NONE when it admits up to the base cap. The 16000 B
// floor of the shipped rule does NOT apply under the requirement rule (architect, 2026-11-26: it rests on the same old premise);
// rule off (0) never reaches this function. With nothing in flight one request is always admitted (restEffectiveInflightCap()).
static inline RestGateReason restRuleVerdict(uint32_t maxBlock, uint32_t freeHeap, uint32_t rmaxCfg)
{
  if (maxBlock < REST_RULE_BNEED) return RGR_BLOCK;
  if (freeHeap < REST_RULE_FNEED_BASE + rmaxCfg) return RGR_FREE;
  return RGR_NONE;
}

#if defined(_VERSION_PRERELEASE)

#include <string.h>

// Part A, the requirement rule: the prerelease switches around the rule above (restrule, restrmax).
static const uint16_t REST_RMAX_DEFAULT     = (uint16_t)REST_RMAX;
static const uint16_t REST_RMAX_MIN         = 4096;
static const uint16_t REST_RMAX_MAX         = 20480;
static const uint16_t REST_TXCAP_DEFAULT    = 4;     // = WEB_MAX_TX_CONNECTIONS (ADR-188)
static const uint16_t REST_TXCAP_MIN        = 4;
static const uint16_t REST_TXCAP_MAX        = 10;

// The statistics rows: one per endpoint (resource and its first sub-word), 8 rows, the last one collects the rest.
static const uint8_t REST_ROWS     = 8;
static const uint8_t REST_RRING    = 32;   // Rmax samples kept per row (N=1 arm only)
static const uint8_t REST_DRING    = 64;   // handler durations kept per row

struct RestGateRow {
  char     name[18];
  uint16_t n;          // requests seen
  uint16_t rn;         // Rmax samples taken (requests that ran alone)
  uint16_t rmaxMax;
  uint16_t durMax;
  uint16_t lifeMax;    // admission until the slot was released: includes the chunked windows that run after the handler returned
  uint8_t  rpos, dpos, rcount, dcount, lpos, lcount;
  uint16_t rring[REST_RRING];
  uint16_t dring[REST_DRING];
  uint16_t lring[REST_DRING];
};

// The row for "words[3]/words[4]" (e.g. "otgw/otmonitor"); an unknown endpoint after the 7th row goes to the shared last row.
static inline uint8_t restRowFor(RestGateRow* rows, const char* w3, const char* w4)
{
  char key[sizeof(rows[0].name)];
  key[0] = '\0';
  strncat(key, (w3 != nullptr) ? w3 : "", sizeof(key) - 1);
  if (w4 != nullptr && w4[0] != '\0') {
    strncat(key, "/", sizeof(key) - strlen(key) - 1);
    strncat(key, w4, sizeof(key) - strlen(key) - 1);
  }
  uint8_t freeRow = REST_ROWS - 1;
  for (uint8_t i = 0; i < REST_ROWS - 1; i++) {
    if (rows[i].name[0] == '\0') { freeRow = i; break; }
    if (strncmp(rows[i].name, key, sizeof(rows[i].name)) == 0) return i;
  }
  if (freeRow < REST_ROWS - 1) { strncpy(rows[freeRow].name, key, sizeof(rows[freeRow].name) - 1); return freeRow; }
  if (rows[REST_ROWS - 1].name[0] == '\0') strncpy(rows[REST_ROWS - 1].name, "other", sizeof(rows[0].name) - 1);
  return REST_ROWS - 1;
}

static inline uint16_t restClamp16(uint32_t v) { return (uint16_t)(v > 65535u ? 65535u : v); }

// The routed handler returned: count the request and its handler duration (the chunked windows run later, see life below).
static inline void restRowRecordHandler(RestGateRow& r, uint32_t durMs)
{
  if (r.n < 65535) r.n++;
  const uint16_t d = restClamp16(durMs);
  if (d > r.durMax) r.durMax = d;
  r.dring[r.dpos] = d;
  r.dpos = (uint8_t)((r.dpos + 1) % REST_DRING);
  if (r.dcount < REST_DRING) r.dcount++;
}

// The slot was released (disconnect): the whole life of a request that ran alone. rmax is the free internal heap at admission minus
// the lowest free internal heap the heap monitor saw until now (the send buffer and the lwIP pbufs of a chunked response are only
// allocated after the handler returned); lifeMs is admission until release.
static inline void restRowRecordSample(RestGateRow& r, uint32_t rmax, uint32_t lifeMs)
{
  const uint16_t m = restClamp16(rmax);
  if (r.rn < 65535) r.rn++;
  if (m > r.rmaxMax) r.rmaxMax = m;
  r.rring[r.rpos] = m;
  r.rpos = (uint8_t)((r.rpos + 1) % REST_RRING);
  if (r.rcount < REST_RRING) r.rcount++;
  const uint16_t l = restClamp16(lifeMs);
  if (l > r.lifeMax) r.lifeMax = l;
  r.lring[r.lpos] = l;
  r.lpos = (uint8_t)((r.lpos + 1) % REST_DRING);
  if (r.lcount < REST_DRING) r.lcount++;
}

// The pct-th percentile (nearest rank) of the last 'count' samples of a ring; 0 without samples.
static inline uint16_t restPercentile(const uint16_t* ring, uint8_t count, uint8_t pct)
{
  if (count == 0) return 0;
  uint16_t tmp[REST_DRING];
  const uint8_t n = (count > REST_DRING) ? REST_DRING : count;
  for (uint8_t i = 0; i < n; i++) tmp[i] = ring[i];
  for (uint8_t i = 1; i < n; i++) {            // insertion sort, n <= 64
    const uint16_t v = tmp[i];
    int8_t j = (int8_t)i - 1;
    while (j >= 0 && tmp[j] > v) { tmp[j + 1] = tmp[j]; j--; }
    tmp[j + 1] = v;
  }
  uint16_t rank = (uint16_t)(((uint32_t)pct * n + 99u) / 100u);
  if (rank < 1) rank = 1;
  if (rank > n) rank = n;
  return tmp[rank - 1];
}

// The integer knobs of parts A and B, set over REST (debug/flags), RAM only, prerelease only. Returns 0 when the name is not one of
// them, 1 when set, -1 when the value is refused. restcap (TASK-3091) stays in debugFlags.h.
struct RestGateKnobs {
  uint8_t  rule  = 1;                  // restrule: 1 = the requirement rule (ADR-300, default), 0 = the old 16000/24000 rule (A/B arm)
  uint8_t  log   = 0;                  // restlog: 1 = one telnet line per second
  uint16_t rmax  = REST_RMAX_DEFAULT;  // restrmax
  uint8_t  txcap = REST_TXCAP_DEFAULT; // txcap
  uint8_t  wsnagle = 0;                // wsnagle: 1 = Nagle on for /ws connections opened from now on (TASK-2999 A/B arm)
  uint16_t cut     = 0;                // restcut: N = the next answer above N bytes outside /debug/ is treated as if memory ran out there, once (TASK-3710)
};
static_assert(sizeof(RestGateKnobs) == 8, "RestGateKnobs: static RAM, 0/1 and small values are uint8_t");

static inline bool restKnobEq(const char* a, const char* b)
{
  for (;; a++, b++) {
    char x = *a, y = *b;
    if (x >= 'A' && x <= 'Z') x = (char)(x - 'A' + 'a');
    if (y >= 'A' && y <= 'Z') y = (char)(y - 'A' + 'a');
    if (x != y) return false;
    if (x == '\0') return true;
  }
}

static inline int restKnobParse(const char* v, uint16_t lo, uint16_t hi, uint16_t* out)
{
  if (v == nullptr || v[0] == '\0') return -1;
  uint32_t n = 0;
  for (const char* p = v; *p; p++) {
    if (*p < '0' || *p > '9') return -1;
    n = n * 10 + (uint32_t)(*p - '0');
    if (n > 65535u) return -1;
  }
  if (n < lo || n > hi) return -1;
  *out = (uint16_t)n;
  return 1;
}

static inline int restKnobSet(RestGateKnobs& k, const char* name, const char* value)
{
  uint16_t n = 0;
  if (restKnobEq(name, "restrule")) { if (restKnobParse(value, 0, 1, &n) < 0) return -1; k.rule = (uint8_t)n; return 1; }
  if (restKnobEq(name, "restlog"))  { if (restKnobParse(value, 0, 1, &n) < 0) return -1; k.log = (uint8_t)n; return 1; }
  if (restKnobEq(name, "restrmax")) { if (restKnobParse(value, REST_RMAX_MIN, REST_RMAX_MAX, &n) < 0) return -1; k.rmax = n; return 1; }
  if (restKnobEq(name, "txcap"))    { if (restKnobParse(value, REST_TXCAP_MIN, REST_TXCAP_MAX, &n) < 0) return -1; k.txcap = (uint8_t)n; return 1; }
  if (restKnobEq(name, "wsnagle"))  { if (restKnobParse(value, 0, 1, &n) < 0) return -1; k.wsnagle = (uint8_t)n; return 1; }
  if (restKnobEq(name, "restcut"))  { if (restKnobParse(value, 0, 20000, &n) < 0) return -1; k.cut = n; return 1; }
  return 0;
}

#endif  // _VERSION_PRERELEASE
