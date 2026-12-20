// Host harness for TASK-3341 AC4 (wire names, otrec decode): the REAL remoteTelemetryEvSetting() of RemoteTelemetryDevice.h with the REAL
// RemoteTelemetryEvN event encoder, the REAL rtel::locationWireName() (RemoteTelemetrySnapshot.h), the REAL localRecording.h redaction and the
// REAL rtel::Recorder (RemoteTelemetryCodec.h). Compiled by tests/test_location_otrec_3341.py, which cuts the pieces out of
// RemoteTelemetryDevice.h into real_pieces.inc next to the build. Everything around them is a stub (lock, scrub word list, clock, lost counter).
// NOT run: the recorder's lock and task context, the uploader. Every place in the sample data is made up.
//
// stdin, one command per line:
//   S <t_ms> <field hex> <value hex>   remoteTelemetryEvSetting(field, value)
//   E                                  close the open record
// stdout:
//   EV <type> <payload hex>            what the command appended (type 0 = nothing)
//   REC <t0_ms> <record hex>           a closed record
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "localRecording.h"
#include "RemoteTelemetryCodec.h"
#include "RemoteTelemetrySnapshot.h"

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
static std::string field(const char *tok) { return strcmp(tok, "-") == 0 ? std::string() : unhex(tok); }

int main() {
  char line[2048];
  while (fgets(line, sizeof line, stdin)) {
    char *tok[5] = {nullptr};
    int n = 0;
    for (char *p = strtok(line, " \r\n"); p && n < 5; p = strtok(nullptr, " \r\n")) tok[n++] = p;
    if (!n) continue;
    if (tok[0][0] == 'E') { emitRec(); continue; }
    if (n < 4 || tok[0][0] != 'S') continue;
    nowMs = atoll(tok[1]);
    const std::string f = field(tok[2]), v = field(tok[3]);
    remoteTelemetry.lastType = 0;
    remoteTelemetry.lastPayload.clear();
    remoteTelemetryEvSetting(f.c_str(), v.c_str());
    printf("EV %u ", (unsigned)remoteTelemetry.lastType);
    if (remoteTelemetry.lastPayload.empty()) printf("-");
    for (unsigned char c : remoteTelemetry.lastPayload) printf("%02x", c);
    printf("\n");
  }
  emitRec();
  return 0;
}
