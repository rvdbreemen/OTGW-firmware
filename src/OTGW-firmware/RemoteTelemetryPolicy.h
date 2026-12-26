/*
***************************************************************************
**  Program  : RemoteTelemetryPolicy.h
**  TASK-2903 (branch research/cloud-recording only): when the remote telemetry recorder retries, and what an HTTP
**  status from the collection point means. No Arduino dependencies, so tests/test_remote_telemetry_policy.py
**  compiles this header as it is.
**
**  Backoff while the service is unreachable: 5 min after the first failure, doubling per failure, capped at
**  24 h; each wait is stretched by a random 0 to 20 % so that gateways that lost the service at the same
**  moment do not all come back in the same minute. Base waits: 5, 10, 20, 40, 80, 160, 320, 640, 1280 min,
**  then 24 h for every failure after that. Reset to step 0 on the first success.
***************************************************************************
*/
#pragma once

#include <stddef.h>
#include <stdint.h>

namespace rtel {

// TASK-2901 (Robert 2026-11-19): after a failed delivery the next attempt follows after about a minute, then the wait
// doubles per failure up to 15 minutes while capture runs, and also up to 15 minutes while capture is paused (blocked,
// uid clash, send queue full; was 60 minutes before TASK-3213 P6, ADR-317 part A, kept by ADR-353 rule 2). Each wait is spread at random over 50-100 % of its base ("equal jitter"), so gateways that
// lost the collection point together come back spread out instead of all at once.
static const uint32_t BACKOFF_FIRST_MS     = 60UL * 1000UL;
static const uint32_t BACKOFF_MAX_MS       = 15UL * 60UL * 1000UL;   // while capturing
static const uint32_t BACKOFF_PAUSE_MAX_MS = 15UL * 60UL * 1000UL;   // while paused: a block, pause or stop on the server is noticed within about 15 min
static const uint8_t  BACKOFF_STEPS        = 8;    // 1, 2, 4, ... 256 min before the cap (ADR-353 rule 1: the ladder reaches 240 min)

// Wait before the next attempt after failure number step + 1, capped at capMs. rnd is any 32-bit random value.
inline uint32_t backoffMs(uint8_t step, uint32_t rnd, uint32_t capMs = BACKOFF_MAX_MS) {
  uint64_t base = (uint64_t)BACKOFF_FIRST_MS << (step < BACKOFF_STEPS ? step : BACKOFF_STEPS);
  if (base > capMs) base = capMs;
  return (uint32_t)(base / 2 + base / 2 * (rnd % 10001u) / 10000u);   // 50.00 to 100.00 % of base
}

// TASK-3516, ADR-353 rule 5: the per-unit random source of every backoff wait. The seed mixes the factory MAC with one
// hardware random value (splitmix64 finaliser), so two units never start from the same seed even when the hardware RNG has
// little entropy (radio off on a wired unit) and one unit gets another schedule at every boot. The seed and the state are
// never stored, sent or printed, and are not the telemetry id. xorshift32 draws the values (never 0 from a non-zero state).
inline uint32_t prngSeed(const uint8_t mac[6], uint32_t hw) {
  uint64_t mac48 = 0;
  for (int i = 0; i < 6; i++) mac48 = (mac48 << 8) | mac[i];
  uint64_t x = mac48;
  x ^= (uint64_t)hw << 16;
  x += 0x9E3779B97F4A7C15ULL;
  x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL;
  x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL;
  x ^= x >> 31;
  const uint32_t s = (uint32_t)(x ^ (x >> 32));
  return s ? s : 0x6D2B79F5u;
}
inline uint32_t prngNext(uint32_t &s) {
  s ^= s << 13;
  s ^= s >> 17;
  s ^= s << 5;
  return s;
}

// TASK-3516, ADR-353 rule 1 (Robert 2026-12-17, "A: accepteer"): an unreachable service may hold a unit back for up to half
// of its own buffer time, at least 15 and at most 240 minutes. The buffer time is the ring size over the rate at which this
// unit appends to it (entry header included), averaged over about an hour. Before 10 minutes of rate data, for an empty ring
// or a zero rate, the cap is the floor. Every other outcome keeps BACKOFF_MAX_MS (ADR-353 rule 2).
static const uint32_t CAP_FLOOR_MS = 15UL * 60UL * 1000UL;
static const uint32_t CAP_CEIL_MS  = 240UL * 60UL * 1000UL;

inline uint32_t capFor(uint32_t ringBytes, uint32_t bytesPerMin, bool rateReady) {
  if (!rateReady || !ringBytes || !bytesPerMin) return CAP_FLOOR_MS;
  const uint64_t ms = (uint64_t)(ringBytes / 2) * 60000ULL / bytesPerMin;
  if (ms < CAP_FLOOR_MS) return CAP_FLOOR_MS;
  if (ms > CAP_CEIL_MS) return CAP_CEIL_MS;
  return (uint32_t)ms;
}

// The append rate in bytes a minute: a plain running mean over the first hour, then an average over about 60 minutes
// (each new minute weighs 1/60). Fed once a minute with the bytes appended to the ring in that minute.
struct RateAvg { uint32_t perMin = 0; uint16_t minutes = 0; };
static const uint16_t RATE_WINDOW_MIN = 60;
static const uint16_t RATE_READY_MIN  = 10;

inline void rateUpdate(RateAvg &a, uint32_t bytesThisMinute) {
  if (a.minutes < 0xFFFF) a.minutes++;
  const uint32_t n = a.minutes < RATE_WINDOW_MIN ? a.minutes : RATE_WINDOW_MIN;
  const int64_t d = (int64_t)bytesThisMinute - (int64_t)a.perMin;
  a.perMin = (uint32_t)((int64_t)a.perMin + d / (int64_t)n);
}
inline bool rateReady(const RateAvg &a) { return a.minutes >= RATE_READY_MIN; }

// TASK-3516, ADR-353 rule 7 (Robert 2026-12-17, "A: accepteer"; B read as "at most B back to back" by the architect
// 2026-12-19): the catch-up after an outage is a scheduled token bucket, the same for every unit. One token every
// TOKEN_GAP_MS (R = 24 a minute). A unit that was idle for BURST_B gaps (a full bucket) may send BURST_B records back to back,
// at least BURST_MIN_MS apart; run counts the records since that idle moment, and from the (B+1)th on every record waits for
// its scheduled due time tat. tat moves on by exactly one gap per record, also when the record went out late by less than a
// gap, so the 500 ms tick of the upload task and the upload time do not stretch the average.
static const uint32_t TOKEN_GAP_MS     = 2500;
static const uint8_t  BURST_B          = 5;
static const uint32_t BURST_MIN_MS     = 300;
struct TokenBucket { uint32_t tat = 0; uint32_t last = 0; uint8_t run = 0; bool any = false; };

inline bool tokenIdle(const TokenBucket &b, uint32_t now) {
  return !b.any || now - b.last >= (uint32_t)BURST_B * TOKEN_GAP_MS;   // never sent, or idle long enough to refill the bucket
}
inline bool tokenMay(const TokenBucket &b, uint32_t now) {
  if (tokenIdle(b, now)) return true;
  if (now - b.last < BURST_MIN_MS) return false;
  if (b.run >= BURST_B) return (int32_t)(now - b.tat) >= 0;
  return (int32_t)(now - (b.tat - (uint32_t)(BURST_B - 1) * TOKEN_GAP_MS)) >= 0;
}
inline void tokenSpend(TokenBucket &b, uint32_t now) {
  if (tokenIdle(b, now)) { b.tat = now; b.run = 0; }
  else if ((int32_t)(now - b.tat) > (int32_t)TOKEN_GAP_MS) b.tat = now;   // more than a gap late: the schedule starts from now
  b.tat += TOKEN_GAP_MS;
  if (b.run < 255) b.run++;
  b.last = now;
  b.any = true;
}

enum Outcome : uint8_t {
  OUT_OK,        // 200 (for a record: with the id of the stored record, batchOutcome)
  OUT_REFUSED,   // 400: refused by a rule or the unique index (a resend of a stored seq)
  OUT_AUTH,      // 401/403: the token is no longer valid; log in again
  OUT_DOWN,      // no answer, a timeout, 404 from the tunnel, 429, 5xx: the service counts as unreachable
  OUT_BLOCKED,   // 403 whose body holds "otgw-blocked" (pb_hooks/blocked.pb.js): pause and back off; the collection point never turns the opt-in off
  OUT_DUPLICATE, // 400 whose body names a unique-index violation on seq (TASK-3199): the collection point already holds this batch
  OUT_PAUSED     // 503 whose message starts with "otgw-": a deliberate answer of the ingest gate (OTGW-dashboard otgw_dash_lib.js:
                 // paused, stopped, disk guard, restart ramp; otgw_dash_gate.pb.js: gate error). The copy stays held and the wait
                 // keeps the 15 minute cap (TASK-3516, ADR-353 rule 2 as clarified 2026-12-19: an answer is not silence)
};

inline Outcome classify(int status) {
  if (status == 200) return OUT_OK;
  if (status == 400) return OUT_REFUSED;
  if (status == 401 || status == 403) return OUT_AUTH;
  return OUT_DOWN;
}

// classify() plus the reply body: the collection point marks a blocked gateway in its 403 message.
// A resent batch is a 400 with "seq":{"code":"validation_not_unique" in the body (real PocketBase 0.40.6 reply, the unique index
// idx_batches_dev_stream_seq); any other 400 stays OUT_REFUSED.
inline Outcome classifyReply(int status, const char *body) {
  if (status == 403 && body) {
    for (const char *p = body; *p; p++)
      if (p[0] == 'o' && !__builtin_strncmp(p, "otgw-blocked", 12)) return OUT_BLOCKED;
  }
  if (status == 400 && body && __builtin_strstr(body, "\"seq\":{\"code\":\"validation_not_unique\"")) return OUT_DUPLICATE;
  // PocketBase serialises an ApiError as {"data":{},"message":"...","status":503}; a proxy or tunnel page has no such field.
  if (status == 503 && body && __builtin_strstr(body, "\"message\":\"otgw-")) return OUT_PAUSED;
  return classify(status);
}

// TASK-3893, ADR-418: what the answer to a record says. Only a 200 that names the id of the stored record proves that it is stored
// (a duplicate proves it too); a 200 without an id, for instance from a page in between, counts as no answer.
inline Outcome batchOutcome(int status, const char *body) {
  if (status == 200) {
    const char *id = body ? __builtin_strstr(body, "\"id\":\"") : nullptr;
    return id && id[6] && id[6] != '"' ? OUT_OK : OUT_DOWN;
  }
  return classifyReply(status, body);
}

// ADR-418 decision 2: the wait after a refused record, run = refusals of it so far: 5 to 6 minutes, then 9 to 10. The place
// between those limits is random, so units do not come back at the same moment; never longer than 10 minutes.
inline uint32_t refusedWaitMs(uint8_t run, uint32_t rnd) {
  return (run <= 1 ? 5u : 9u) * 60000u + rnd % 60001u;
}

// TASK-3615, ADR-353 rule 7: the next record of a burst goes on the same TLS connection only when this one was stored (a
// failure ends the burst), the reply left the connection usable (a known length, no Connection: close) and the token run is
// still below BURST_B ("at most B records, then close"). The caller also checks the clock, the heap gate and a waiting REST request.
inline bool burstMore(Outcome o, bool reusable, uint8_t run) {
  return (o == OUT_OK || o == OUT_DUPLICATE) && reusable && run < BURST_B;
}

// TASK-3010 (Robert 2026-11-21, option B): the telemetry ID. The gateway hashes its MAC together with a 16-byte
// random secret it keeps in NVS (SHA-256), and the first 50 bits of that digest, in lowercase RFC 4648 base32, are the
// ID: 10 characters, the only identity in PocketBase and shown in the web UI. It cannot be traced back to the MAC
// without the secret; it stays the same over reboots, OTA and a filesystem flash; a full flash erase gives a new one.
static const size_t TELEMETRY_ID_LEN = 10;
inline void telemetryIdFromDigest(const uint8_t digest[32], char out[TELEMETRY_ID_LEN + 1]) {
  static const char A[] = "abcdefghijklmnopqrstuvwxyz234567";
  for (size_t i = 0; i < TELEMETRY_ID_LEN; i++) {
    const size_t bit = i * 5, byte = bit / 8, shift = bit % 8;
    const unsigned two = ((unsigned)digest[byte] << 8) | digest[byte + 1];
    out[i] = A[(two >> (11 - shift)) & 31];
  }
  out[TELEMETRY_ID_LEN] = 0;
}

// TASK-3001: may a TLS block that PSRAM could not take come from internal RAM? A small block (the WiFi supplicant's
// crypto, bignums) always may; a large one (record buffers, the parsed chain) only while internal RAM keeps
// TLS_INTERNAL_FLOOR free after it. Bench f1f9bf5 (2026-11-21): with PSRAM full the TLS buffers spilled into internal
// RAM and its minimum free fell to 772 B, far below ADR-030's 3072 B critical level. A refusal fails that one
// connection; the upload backs off and retries, the gateway keeps running.
static const size_t TLS_INTERNAL_BIG = 4096;
static const size_t TLS_INTERNAL_FLOOR = 8192;
inline bool tlsInternalOk(size_t want, size_t internalFree) {
  return want < TLS_INTERNAL_BIG || (internalFree > want && internalFree - want >= TLS_INTERNAL_FLOOR);
}

// One staged record (TASK-2905; since TASK-3217 only the hand-off from the capture path to the ring, ADR-315).
struct Slot {
  uint8_t *buf;          // nullptr: this slot does not exist on this board
  size_t len;
  int64_t t0;
  uint64_t seq;
  volatile bool busy;    // holds a closed record
  bool taken;            // ADR-417: the task that empties staging reads this slot now, without the recorder lock
  volatile bool discard; // ADR-417: given up by an Off or a Start while it was taken; that task frees it and does not store it
};

// The staging area (TASK-3217, ADR-315; ADR-417): a closed record waits in a slot until it is in the ring. A free slot is taken
// by the closing record; when none is free the record is lost and counted. Every change of a slot happens under the recorder lock.
inline Slot *stageFree(Slot *s, int n) {
  for (int i = 0; i < n; i++) if (s[i].buf && !s[i].busy) return &s[i];
  return nullptr;
}

// The staged record with the lowest seq, so the ring receives them in order.
inline Slot *stageOldest(Slot *s, int n) {
  Slot *o = nullptr;
  for (int i = 0; i < n; i++) if (s[i].busy && (!o || s[i].seq < o->seq)) o = &s[i];
  return o;
}

// TASK-3890, ADR-417: what became of one attempt to move a staged record into the ring.
enum StoreResult : uint8_t {
  STORE_DONE,            // it is in the ring
  STORE_RETRY,           // the ring was busy or refused it: the record stays in its slot, and no later record may pass it
  STORE_DISCARD          // nobody uses the ring, or the user gave up what was captured: gone on purpose
};

// Takes the oldest record for the emptying task; nullptr when staging is empty.
inline Slot *stageTake(Slot *s, int n) {
  Slot *o = stageOldest(s, n);
  if (o) o->taken = true;
  return o;
}
// Gives the slot back after the attempt. It is freed unless the record has to be tried again; an Off or a Start in between wins.
inline void stageGiveBack(Slot &q, StoreResult r) {
  q.taken = false;
  if (r == STORE_RETRY && !q.discard) return;
  q.discard = false;
  q.busy = false;
}
// Forgets every staged record. A slot that is being read is only marked: freed now, a new record could be written into it.
inline void stageDiscardAll(Slot *s, int n) {
  for (int i = 0; i < n; i++) {
    if (s[i].taken) s[i].discard = true;
    else s[i].busy = false;
  }
}

// ---------------------------------------------------------------- TASK-2906: telemetry mode set centrally
//
// The maintainer sets mode (default | full | full+trace | custom), flags (for custom) and mode_until in the
// gateway's device record; the gateway reads them from every login and token-refresh reply. The ten log flags of
// debugFlags.h can be switched this way, never the simulation switches. TASK-2901 (Robert 2026-11-20: "default is
// full mode", "ALLE SAT beslissingen"): full and full+trace mean every log flag, sattrace included; default, an empty mode
// and a mode past mode_until mean every log flag but mqttgate (TASK-3892); custom = the chosen flags only. The stream holds
// nothing twice: the decoded OT line of each frame and a SATTICK line stay out of the debug section (RemoteTelemetryDevice.h,
// remoteTelemetryMute).

static const char *const REMOTE_FLAGS[] = {"otmsg", "restapi", "mqtt", "sensors", "sat", "otdirect", "satble",
                                           "sattrace", "mqttgate", "ntp"};
static const int REMOTE_FLAG_COUNT = 10;
static const uint16_t REMOTE_ALL = (1u << REMOTE_FLAG_COUNT) - 1;
// TASK-3892 (Robert 2026-12-26: less debug text): the default mode records every category but mqttgate. Its lines, one per
// value for every publish or skip, were 89 % of the debug bytes of a record. full, full+trace and custom can still ask for them.
static const uint16_t REMOTE_MQTTGATE = 1u << 8;           // index of "mqttgate" in REMOTE_FLAGS
static const uint16_t REMOTE_DEFAULT = REMOTE_ALL & (uint16_t)~REMOTE_MQTTGATE;

enum RemoteMode : uint8_t { RM_DEFAULT, RM_FULL, RM_FULL_TRACE, RM_CUSTOM };

struct RemoteCfg {
  RemoteMode mode;
  uint16_t flags;        // custom only, bit i = REMOTE_FLAGS[i]
  int64_t untilEpoch;    // 0 = no end
  bool stopped;          // TASK-3213: the maintainer stopped this gateway (no capture, no upload) until the flag is cleared
};

inline bool remoteStrEq(const char *a, size_t n, const char *b) {
  size_t k = 0;
  while (k < n && b[k] && a[k] == b[k]) k++;
  return k == n && !b[k];
}

// Finds "key":" in json and returns the start of the value (after the quote) and its length; false if absent.
inline bool remoteStrField(const char *json, const char *key, const char *&val, size_t &len) {
  size_t kl = 0;
  while (key[kl]) kl++;
  for (const char *p = json; *p; p++) {
    if (p[0] != '"') continue;
    size_t i = 0;
    while (i < kl && p[1 + i] == key[i]) i++;
    if (i == kl && p[1 + kl] == '"' && p[2 + kl] == ':' && p[3 + kl] == '"') {
      val = p + 4 + kl;
      len = 0;
      while (val[len] && val[len] != '"') len++;
      return true;
    }
  }
  return false;
}

// Days since 1970-01-01 of a civil date (proleptic Gregorian).
inline int64_t remoteDays(int64_t y, int64_t m, int64_t d) {
  y -= m <= 2;
  int64_t era = (y >= 0 ? y : y - 399) / 400;
  int64_t yoe = y - era * 400;
  int64_t doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  int64_t doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + doe - 719468;
}

// "YYYY-MM-DD HH:MM:SS[.sss]Z" (PocketBase date) to epoch seconds; false when it is not that form.
inline bool remoteParseDate(const char *s, size_t n, int64_t &epoch) {
  if (n < 19) return false;
  int v[6];
  const int at[6] = {0, 5, 8, 11, 14, 17}, w[6] = {4, 2, 2, 2, 2, 2};
  for (int f = 0; f < 6; f++) {
    v[f] = 0;
    for (int k = 0; k < w[f]; k++) {
      char c = s[at[f] + k];
      if (c < '0' || c > '9') return false;
      v[f] = v[f] * 10 + (c - '0');
    }
  }
  if (s[4] != '-' || s[7] != '-' || (s[10] != ' ' && s[10] != 'T') || s[13] != ':' || s[16] != ':') return false;
  epoch = remoteDays(v[0], v[1], v[2]) * 86400 + v[3] * 3600 + v[4] * 60 + v[5];
  return true;
}

// Reads mode, flags and mode_until from the "record" object of a login or refresh reply.
inline RemoteCfg parseRemote(const char *reply) {
  RemoteCfg c{RM_DEFAULT, 0, 0, false};
  const char *rec = reply;
  for (const char *p = reply; *p; p++)
    if (!__builtin_strncmp(p, "\"record\"", 8)) { rec = p; break; }
  const char *v;
  size_t n;
  if (remoteStrField(rec, "mode", v, n)) {
    if (remoteStrEq(v, n, "full")) c.mode = RM_FULL;
    else if (remoteStrEq(v, n, "full+trace")) c.mode = RM_FULL_TRACE;
    else if (remoteStrEq(v, n, "custom")) c.mode = RM_CUSTOM;
  }
  for (const char *p = rec; *p; p++) {
    if (__builtin_strncmp(p, "\"flags\":[", 9)) continue;
    for (const char *q = p + 9; *q && *q != ']'; q++) {
      if (*q != '"') continue;
      const char *e = q + 1;
      while (*e && *e != '"') e++;
      for (int i = 0; i < REMOTE_FLAG_COUNT; i++)
        if (remoteStrEq(q + 1, (size_t)(e - q - 1), REMOTE_FLAGS[i])) c.flags |= (uint16_t)(1u << i);
      q = e;
      if (!*q) break;
    }
    break;
  }
  for (const char *p = rec; *p; p++)                      // a JSON boolean: quotes inside text are escaped, so a note cannot match
    if (!__builtin_strncmp(p, "\"stopped\":true", 14)) { c.stopped = true; break; }
  if (remoteStrField(rec, "mode_until", v, n) && n) {
    int64_t t;
    if (remoteParseDate(v, n, t)) c.untilEpoch = t;
  }
  return c;
}

// The log flags this mode switches on at nowEpoch.
inline uint16_t remoteEffective(const RemoteCfg &c, int64_t nowEpoch) {
  if (c.untilEpoch && nowEpoch >= c.untilEpoch) return REMOTE_DEFAULT;   // back to default
  if (c.mode == RM_CUSTOM) return (uint16_t)(c.flags & REMOTE_ALL);
  return c.mode == RM_DEFAULT ? REMOTE_DEFAULT : REMOTE_ALL;
}

// ---- askNow begin (TASK-3092, ADR-299) ----
// When the gateway asks the user about remote telemetry. A pure function of the stored state; the device computes it
// and the web UI only shows the dialog. "Release" is the version without the build suffix, so a developer build or a
// githash change never asks again.
static const size_t RELEASE_ID_MAX = 24;                   // 23 characters and the NUL
enum OptInState : uint8_t { OPTIN_OFF = 0, OPTIN_ON = 1, OPTIN_NEVER = 2 };
enum OffSource : uint8_t { OFFSRC_NONE = 0, OFFSRC_PROMPT = 1, OFFSRC_SETTINGS = 2 };

// "2.0.0-beta.433" from the core and the prerelease tag ("beta.433"); a stable build (empty tag) is just "2.0.0".
inline void releaseId(char out[RELEASE_ID_MAX], const char *core, const char *pre) {
  size_t n = 0;
  for (const char *p = core; p && *p && n < RELEASE_ID_MAX - 1; p++) out[n++] = *p;
  if (pre && *pre) {
    if (n < RELEASE_ID_MAX - 1) out[n++] = '-';
    for (const char *p = pre; *p && n < RELEASE_ID_MAX - 1; p++) out[n++] = *p;
  }
  out[n] = 0;
}

inline bool releaseEq(const char *a, const char *b) {
  while (*a && *a == *b) { a++; b++; }
  return *a == *b;
}

// TASK-3214 AC1 (Robert 2026-12-02: remote telemetry is off on a unit without PSRAM): the opt-in as it is reported. A stored
// 1 on a board without PSRAM (an older build, or NVS copied from another board) reads as 0, because nothing runs there
// (remoteTelemetryStart() refuses); 0 and "never asked" (2) are reported as stored, so the asked flag does not change.
inline uint8_t effectiveOptin(uint8_t stored, bool psram) { return (stored == 1 && !psram) ? 0 : stored; }

// never set: ask; off by a No in the dialog: never again; off in Settings: ask once when the release differs;
// on: no; a board without PSRAM: never.
inline bool askNow(bool psram, uint8_t optin, uint8_t offsrc, const char *offrel, const char *current) {
  if (!psram) return false;
  if (optin == OPTIN_NEVER) return true;
  if (optin != OPTIN_OFF || offsrc != OFFSRC_SETTINGS) return false;
  return !releaseEq(offrel ? offrel : "", current ? current : "");
}
// ---- askNow end ----

// ---- consent begin (TASK-3133, ADR-302 decision 1) ----
// The consent text has a version, an integer from 1. A Yes counts only for the version the user saw: when the text changes
// (a new category in the field list) every user who said Yes is asked again, once, and until they answer no record leaves.
// The current version is a firmware constant; the stored version lives in NVS (telemetry/consent_ver, 0 = never agreed).
static const uint8_t CONSENT_VER_CURRENT = 1;
inline bool consentCurrent(uint8_t stored) { return stored == CONSENT_VER_CURRENT; }
// Records may leave only on a board with PSRAM, while opted in AND under the current consent text.
inline bool mayUpload(bool psram, uint8_t optin, uint8_t storedConsent) {
  return psram && optin == OPTIN_ON && consentCurrent(storedConsent);
}
// Opted in under an older text (or under none, as a unit that said Yes before the version existed): the dialog opens again.
inline bool askAgainForConsent(bool psram, uint8_t optin, uint8_t storedConsent) {
  return psram && optin == OPTIN_ON && !consentCurrent(storedConsent);
}
// POST remotetelemetry=1 must carry the version of the text the user saw; an Off needs none. A missing version is -1.
inline bool consentPostOk(bool on, int32_t postedVersion) {
  return !on || postedVersion == (int32_t)CONSENT_VER_CURRENT;
}
// ---- consent end ----

}  // namespace rtel
