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
// doubles per failure up to 15 minutes while capture runs, and up to 60 minutes while capture is paused (blocked, uid
// clash, send queue full). Each wait is spread at random over 50-100 % of its base ("equal jitter"), so gateways that
// lost the collection point together come back spread out instead of all at once.
static const uint32_t BACKOFF_FIRST_MS     = 60UL * 1000UL;
static const uint32_t BACKOFF_MAX_MS       = 15UL * 60UL * 1000UL;   // while capturing
static const uint32_t BACKOFF_PAUSE_MAX_MS = 60UL * 60UL * 1000UL;   // while paused
static const uint8_t  BACKOFF_STEPS        = 6;    // 1, 2, 4, 8, 16, 32, 64 min before the cap

// Wait before the next attempt after failure number step + 1, capped at capMs. rnd is any 32-bit random value.
inline uint32_t backoffMs(uint8_t step, uint32_t rnd, uint32_t capMs = BACKOFF_MAX_MS) {
  uint64_t base = (uint64_t)BACKOFF_FIRST_MS << (step < BACKOFF_STEPS ? step : BACKOFF_STEPS);
  if (base > capMs) base = capMs;
  return (uint32_t)(base / 2 + base / 2 * (rnd % 10001u) / 10000u);   // 50.00 to 100.00 % of base
}

enum Outcome : uint8_t {
  OUT_OK,        // 200: stored
  OUT_REFUSED,   // 400: refused by a rule or the unique index (a resend of a stored seq)
  OUT_AUTH,      // 401/403: the token is no longer valid; log in again
  OUT_DOWN,      // no answer, a timeout, 404 from the tunnel, 429, 5xx: the service counts as unreachable
  OUT_BLOCKED,   // 403 whose body holds "otgw-blocked" (pb_hooks/blocked.pb.js): pause and back off; the collection point never turns the opt-in off
  OUT_DUPLICATE  // 400 whose body names a unique-index violation on seq (TASK-3199): the collection point already holds this batch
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
  return classify(status);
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

// The send queue (TASK-2905): one slot on every board, a second one in PSRAM where there is PSRAM. A closed record
// takes a free slot; the upload task always sends the oldest (lowest seq) first, so records arrive in order.
struct Slot {
  uint8_t *buf;          // nullptr: this slot does not exist on this board
  size_t len;
  int64_t t0;
  uint64_t seq;
  volatile bool busy;
  bool stored;           // TASK-2907: already written to the local ring
};

inline Slot *slotFree(Slot *s, int n) {
  for (int i = 0; i < n; i++) if (s[i].buf && !s[i].busy) return &s[i];
  return nullptr;
}

inline Slot *slotOldest(Slot *s, int n) {
  Slot *o = nullptr;
  for (int i = 0; i < n; i++) if (s[i].busy && (!o || s[i].seq < o->seq)) o = &s[i];
  return o;
}

// TASK-2901 (Robert 2026-11-20: "in pauze mode mag de ring vollopen, als hij vol is gooit hij het oudste record weg"):
// the slot for a newly closed record. A free slot when there is one; else the oldest queued record makes room
// (evicted = true, the caller counts it lost), except the one the upload is sending now (sendingSeq, 0 = none).
// nullptr only when no slot can be given up (one slot, and it is being sent).
inline Slot *slotForNew(Slot *s, int n, uint64_t sendingSeq, bool &evicted) {
  evicted = false;
  if (Slot *f = slotFree(s, n)) return f;
  Slot *o = nullptr;
  for (int i = 0; i < n; i++)
    if (s[i].buf && s[i].busy && s[i].seq != sendingSeq && (!o || s[i].seq < o->seq)) o = &s[i];
  if (o) { o->busy = false; evicted = true; }
  return o;
}

// ---------------------------------------------------------------- TASK-2906: telemetry mode set centrally
//
// The maintainer sets mode (default | full | full+trace | custom), flags (for custom) and mode_until in the
// gateway's device record; the gateway reads them from every login and token-refresh reply. The ten log flags of
// debugFlags.h can be switched this way, never the simulation switches. TASK-2901 (Robert 2026-11-20: "default is
// full mode", "ALLE SAT beslissingen"): default, an empty mode, a mode past mode_until, full and full+trace all mean
// every log flag, sattrace included; custom = the chosen flags only. The stream holds nothing twice: the decoded OT
// line of each frame and a SATTICK line stay out of the debug section (RemoteTelemetryDevice.h, remoteTelemetryMute).

static const char *const REMOTE_FLAGS[] = {"otmsg", "restapi", "mqtt", "sensors", "sat", "otdirect", "satble",
                                           "sattrace", "mqttgate", "ntp"};
static const int REMOTE_FLAG_COUNT = 10;
static const uint16_t REMOTE_ALL = (1u << REMOTE_FLAG_COUNT) - 1;

enum RemoteMode : uint8_t { RM_DEFAULT, RM_FULL, RM_FULL_TRACE, RM_CUSTOM };

struct RemoteCfg {
  RemoteMode mode;
  uint16_t flags;        // custom only, bit i = REMOTE_FLAGS[i]
  int64_t untilEpoch;    // 0 = no end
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
  RemoteCfg c{RM_DEFAULT, 0, 0};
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
  if (remoteStrField(rec, "mode_until", v, n) && n) {
    int64_t t;
    if (remoteParseDate(v, n, t)) c.untilEpoch = t;
  }
  return c;
}

// The log flags this mode switches on at nowEpoch.
inline uint16_t remoteEffective(const RemoteCfg &c, int64_t nowEpoch) {
  if (c.untilEpoch && nowEpoch >= c.untilEpoch) return REMOTE_ALL;   // back to default, which is full
  if (c.mode == RM_CUSTOM) return (uint16_t)(c.flags & REMOTE_ALL);
  return REMOTE_ALL;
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
