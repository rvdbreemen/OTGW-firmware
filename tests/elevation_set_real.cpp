// Host harness for TASK-3430 (AC2, AC3): the REAL remoteTelemetryEvMqttPub() and remoteTelemetryEvMqttIn() of RemoteTelemetryDevice.h, with the
// REAL remoteTelemetryPrepareMqtt(), the REAL RemoteTelemetryEvN event encoder, the REAL localRecording.h redaction and the REAL rtel::Recorder
// (RemoteTelemetryCodec.h). Compiled by tests/test_elevation_set_real.py, which cuts the pieces out of RemoteTelemetryDevice.h into
// real_pieces.inc next to the build (so a copy of an older tree gives the red run). Everything around them is a stub: the platform lock,
// the word list of the scrub (no words: the address, e-mail and host patterns of the scrub still run), the clock, the lost-item counter.
// NOT run: the recorder's lock and task context, the uploader, the DEBUG macros. Every value in the sample data is made up.
//
// stdin, one command per line:
//   P <t_ms> <topic hex> <value hex>        remoteTelemetryEvMqttPub(topic, value)
//   I <t_ms> <topic hex> <value hex>        remoteTelemetryEvMqttIn(topic, value, strlen(value))
//   D <cap> <topic hex> <value hex>         diagPrepareMqtt() directly, in a buffer of 16 bytes with this capacity (not on a tree without it)
//   E                                       close the open record
// stdout:
//   EV <type> <payload hex> <cut> <lock> <full>   what the command appended (type 0 = nothing) and the lost-item reasons it counted
//   DP <len> <value hex>                          the result of a D command
//   REC <t0_ms> <record hex>                      a closed record
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "localRecording.h"
#include "RemoteTelemetryCodec.h"

using namespace rtel;

// ---- stubs -------------------------------------------------------------------------------------------------------------------
static bool remoteTelemetryActive = true;
static int remoteTelemetryLock;
static const int REMOTE_TELEMETRY_LOCK_WAIT_MS = 10;
static bool platformMutexLock(int &, int) { return true; }
static void platformMutexUnlock(int &) {}
#define strlcpy host_strlcpy   // glibc 2.38 declares strlcpy: rename the stub so it never clashes
static size_t strlcpy(char *dst, const char *src, size_t n) {
  const size_t l = strlen(src);
  if (n) { const size_t c = l < n - 1 ? l : n - 1; memcpy(dst, src, c); dst[c] = 0; }
  return l;
}
enum { LOSE_LOCK = 0, LOSE_FULL = 1, LOSE_CUT = 2 };
static int lostBy[3];
static void remoteTelemetryLoseItem(int why) { if (why >= 0 && why < 3) lostBy[why]++; }
static const size_t REMOTE_TELEMETRY_SCRUB_WORDS = 13;
static size_t remoteTelemetryScrubWords(const char **) { return 0; }   // no words; the patterns of diagScrubAll still run
static size_t remoteTelemetryScrubSensors(char *, size_t, bool) { return 0; }   // TASK-3820: no wired sensors

static int64_t nowMs = 0;
static int64_t remoteTelemetryNowUs() { return nowMs * 1000; }

static Recorder rec;
static uint8_t out[REC_MAX_BYTES];
static void emitRec() {
  if (!rec.open || rec.empty()) return;
  const size_t n = rec.close(out, sizeof out);
  printf("REC %lld ", (long long)rec.t0Ms);
  for (size_t i = 0; i < n; i++) printf("%02x", out[i]);
  printf("\n");
}
struct RtStub {
  uint8_t lastType = 0;
  std::string lastPayload;
  bool event(int64_t t, uint8_t type, const uint8_t *p, size_t n) {
    lastType = type;
    lastPayload.assign((const char *)p, n);
    return rec.event(t, type, p, n);
  }
} remoteTelemetry;
template <typename F> static void remoteTelemetryAppend(int64_t tMs, F f) {
  if (!rec.open) rec.begin(tMs);
  if (f()) return;
  emitRec();
  rec.begin(tMs);
  f();
}

// ---- the REAL pieces ---------------------------------------------------------------------------------------------------------
#include "real_pieces.inc"

// ---- driver ------------------------------------------------------------------------------------------------------------------
static std::string unhex(const char *h) {
  std::string s;
  for (; h[0] && h[1]; h += 2) { unsigned v; sscanf(h, "%2x", &v); s.push_back((char)v); }
  return s;
}
static void hexOut(const std::string &s) {
  if (s.empty()) { printf("-"); return; }
  for (unsigned char c : s) printf("%02x", c);
}
static std::string field(const char *tok) { return strcmp(tok, "-") == 0 ? std::string() : unhex(tok); }

int main() {
  char line[2048];
  while (fgets(line, sizeof line, stdin)) {
    char *tok[5] = {nullptr};
    int n = 0;
    for (char *p = strtok(line, " \r\n"); p && n < 5; p = strtok(nullptr, " \r\n")) tok[n++] = p;
    if (!n) continue;
    const char c = tok[0][0];
    if (c == 'E') { emitRec(); continue; }
    if (n < 4) continue;
    if (c == 'D') {
#ifdef NO_CAP_API
      printf("DP -1 -\n");
#else
      const size_t cap = (size_t)atoi(tok[1]);
      const std::string top = field(tok[2]), val = field(tok[3]);
      char t[300], v[16];
      snprintf(t, sizeof t, "%s", top.c_str());
      memset(v, 0, sizeof v);
      memcpy(v, val.data(), val.size() < 15 ? val.size() : 15);
      size_t len = val.size() < 15 ? val.size() : 15;
      diagPrepareMqtt(false, t, v, len, nullptr, 0, cap);
      printf("DP %zu ", len);
      hexOut(std::string(v, len));
      printf("\n");
#endif
      continue;
    }
    nowMs = atoll(tok[1]);
    const std::string top = field(tok[2]), val = field(tok[3]);
    lostBy[0] = lostBy[1] = lostBy[2] = 0;
    remoteTelemetry.lastType = 0;
    remoteTelemetry.lastPayload.clear();
    if (c == 'P') remoteTelemetryEvMqttPub(top.c_str(), val.c_str());
    else if (c == 'I') remoteTelemetryEvMqttIn(top.c_str(), val.c_str(), val.size());
    printf("EV %u ", (unsigned)remoteTelemetry.lastType);
    hexOut(remoteTelemetry.lastPayload);
    printf(" %d %d %d\n", lostBy[LOSE_CUT], lostBy[LOSE_LOCK], lostBy[LOSE_FULL]);
  }
  emitRec();
  return 0;
}
