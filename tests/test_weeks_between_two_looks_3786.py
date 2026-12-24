#!/usr/bin/env python3
"""TASK-3786: three hand-written time checks outside safeTimers.h that failed after weeks, or over the wrap of millis().

Runs the real code, cut out of the firmware source, on a test clock:
 - satUpdatePvBoost() from SATcontrol.ino: the 30 minute cooldown after the longest boost;
 - satCsNotDeliveredDecide() from SATcontrol.ino: "the control setpoint does not reach the boiler";
 - from RemoteTelemetryDevice.h, the part of the upload task that decides when to log in again (network down, no valid clock).
STUB: millis(), the state and settings structs (only the fields used), the room temperature, debug output, and the
telemetry functions that part calls (a login attempt always fails or always succeeds). The rest of that task does not run.

Run: python tests/test_weeks_between_two_looks_3786.py
OTGW_FW_DIR=<folder> takes the source files from another copy of the firmware.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402

FW = Path(os.environ.get("OTGW_FW_DIR") or HERE.parent / "src" / "OTGW-firmware")


def cut(src, start, end, keep_end=True):
    a = src.index(start)
    b = src.index(end, a)
    return src[a:b + (len(end) if keep_end else 0)]


PROGRAM = r"""
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
static uint32_t g_ms = 0;
static uint32_t millis() { return g_ms; }
#define F(x) x
#define PSTR(x) x
#define SATDebugTln(x) ((void)0)
#define SATDebugTf(...) ((void)0)
struct Sat { bool bPvBoostActive = false, bExternalPvSurplusValid = true, bSafetyTripped = false, bWindowOpen = false, bDhwActive = false;
  float fPvBoostAppliedC = 0, fExternalPvSurplusW = 5000; uint32_t iPvBoostStartedMs = 0, iPvBoostCooldownMs = 0, iExternalPvSurplusLastMs = 0; };
static struct { Sat sat; } state;
static struct { struct { bool bPvBoostEnabled = true; uint32_t iPvSurplusMaxAgeS = 21600; uint16_t iPvBoostThresholdW = 1500, iPvBoostHoldS = 120,
  iPvBoostMaxDurationMin = 240; float fPvBoostDeltaC = 1.5f, fPvBoostMaxIndoorC = 23.0f; } sat; } settings;
static float satGetRoomTemp() { return 20.0f; }
static bool satRoomTempUsable(float) { return true; }
@PV@
@CS@
static const uint32_t MIN = 60000u, HOUR = 3600000u;
enum { SVC_OFF, SVC_PROBE, SVC_BACKOFF, SVC_UP };
static int remoteTelemetrySvc = SVC_PROBE; static uint32_t remoteTelemetryNextProbe = 0; static bool g_net = true;
static bool isNetworkUp() { return g_net; }
static void remoteTelemetryPause(bool) {}
static void remoteTelemetryUpdateActive() {}
static void remoteTelemetryEvUploadPause(bool, const char *) {}
static long g_time = 0;                        // the wall clock; 0 = no valid time (NTP blocked)
#define time(x) g_time
static char remoteTelemetrySecret[4] = "x"; static uint32_t g_probes = 0;
static void remoteTelemetryApplyStop() {}
static int remoteTelemetryProbe(bool &blocked) { blocked = false; g_probes++; return 200; }
static void remoteTelemetryBlocked() {}
static void remoteTelemetryResume() { remoteTelemetrySvc = SVC_UP; }
static void remoteTelemetryBackoff(const char *, bool, int = 0) {}
namespace rtel { static int classify(int) { return 0; } }
static void pass() { do {
@NET@
  } while (0); }
// No network or no valid clock for `hours`, from state `svc` (PROBE = first login since the start, BACKOFF = after a failure, UP = was uploading),
// with the next login planned `ahead` ms after the start; then all is well: ms until the login, 0xFFFFFFFF = not within 4 hours
static uint32_t msToLogin(int svc, bool noNet, uint32_t hours, uint32_t ahead, uint32_t t0) {
  remoteTelemetrySvc = svc; g_probes = 0; g_ms = t0; remoteTelemetryNextProbe = t0 + ahead;
  g_net = !noNet; g_time = noNet ? 1800000000 : 0;
  pass();
  for (uint32_t h = 0; h < hours; h++) { g_ms += HOUR; pass(); }
  if (g_probes) return 0xFFFFFFFEu;            // a login without a network or a clock
  g_net = true; g_time = 1800000000;
  for (uint32_t w = 0; w <= 4 * HOUR; w += 500) { g_ms += 500; pass(); if (g_probes) return w; }
  return 0xFFFFFFFFu;
}

static void look() { state.sat.iExternalPvSurplusLastMs = g_ms; satUpdatePvBoost(); }   // a fresh surplus value at every look
// boost from `t0` until the longest duration ends it; returns with the cooldown running
static void armCooldown(uint32_t t0) {
  state.sat = Sat(); g_ms = t0;
  for (uint32_t i = 0; i < 300 && state.sat.iPvBoostCooldownMs == 0; i++) { look(); g_ms += MIN; }
  g_ms -= MIN;
}
// after `gap` ms without a look: how many minutes of looks until the boost is on (at most 600)
static uint32_t minutesToBoost(uint32_t gap) {
  g_ms += gap;
  for (uint32_t m = 0; m < 600; m++) { look(); if (state.sat.bPvBoostActive) return m; g_ms += MIN; }
  return 9999;
}

int main() {
  // PV boost: hold time is 2 minutes. Right after the end the cooldown takes 30 minutes; after a long gap only the hold time counts.
  const uint32_t starts[] = {1000u, 0x7FF00000u, 0x80000000u, 0xFF000000u, 0xFFFFFFFFu - 241u * MIN, 0xFFFFFFFFu - 250u * MIN, 0xFFFFFFFFu - 265u * MIN};
  uint32_t minNow = 9999, maxNow = 0, maxGap = 0;
  for (uint32_t t0 : starts) {
    armCooldown(t0); uint32_t m = minutesToBoost(MIN); if (m < minNow) minNow = m; if (m > maxNow) maxNow = m;
    for (uint32_t d : {1u, 2u, 10u, 24u, 25u, 30u, 40u, 49u, 60u}) { armCooldown(t0); m = minutesToBoost(d * 24u * HOUR); if (m > maxGap) maxGap = m; }
  }
  printf("pvmin=%u pvmax=%u pvgap=%u\n", minNow, maxNow, maxGap);

  // Setpoint delivery: a frame every 10 s for 60 days of watching is never "not delivered"; a real silence still is, after 120 s.
  uint32_t since = 0, watch = 0, wrong = 0, missed = 0; uint32_t last = 0;
  uint64_t t = 1000;
  for (; t < 60ull * 24 * HOUR; t += 10000) {
    g_ms = (uint32_t)t; last = g_ms ? g_ms : 1;
    wrong += satCsNotDeliveredDecide(true, g_ms + 5000u, last, watch, since);
    if (t > HOUR && t % (24ull * HOUR) < 10000) missed += !satCsNotDeliveredDecide(true, last + 120000u, last, watch, since) || satCsNotDeliveredDecide(true, last + 119999u, last, watch, since);
  }
  watch = 0; satCsNotDeliveredDecide(true, 500000u, 1000u, watch, since);   // a frame from before the watch does not count
  missed += satCsNotDeliveredDecide(true, 619999u, 1000u, watch, since) || !satCsNotDeliveredDecide(true, 620000u, 1000u, watch, since);
  printf("cswrong=%u csmissed=%u\n", wrong, missed);

  // Telemetry: no network, or no valid clock, for 1 to 60 days; the next login was due or 15 minutes away at the start.
  uint32_t stuck[2] = {0, 0}, early = 0;
  for (int noNet = 0; noNet < 2; noNet++) for (uint32_t t0 : {12345u, 0x7FFFFF00u, 0xFFFFFF00u}) {
    for (uint32_t d = 1; d <= 60; d++) {
      stuck[noNet] += msToLogin(SVC_PROBE, noNet, d * 24u, 0, t0) != 0;
      for (uint32_t ahead : {0u, 15u * MIN, 240u * MIN}) stuck[noNet] += msToLogin(SVC_BACKOFF, noNet, d * 24u, ahead, t0) != 0;
      if (noNet) stuck[1] += msToLogin(SVC_UP, true, d * 24u, 0, t0) != 0;      // the time in NextProbe is written when the network goes
    }
    // a login planned 90 or 240 minutes ahead (240 is the longest wait of ADR-353) comes at its own time when all is well again after 1 hour
    for (uint32_t m : {90u, 240u}) early += msToLogin(SVC_BACKOFF, noNet, 1, m * MIN, t0) != (m - 60u) * MIN - 500u;
  }
  printf("nonet=%u noclock=%u early=%u\n", stuck[1], stuck[0], early);
  return 0;
}
"""


class WeeksBetweenTwoLooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sat = (FW / "SATcontrol.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        rt = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        text = (PROGRAM.replace("@PV@", cut(sat, "static void satUpdatePvBoost()\n{", "\n}\n"))
                .replace("@CS@", cut(sat, "// --- satCsNotDeliveredDecide begin", "// --- satCsNotDeliveredDecide end"))
                .replace("@NET@", cut(rt, "    if (remoteTelemetrySvc == SVC_OFF) continue;", "    remoteTelemetryApplyRemote();  ", keep_end=False)))
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "t.cpp"
            cpp.write_text(text, encoding="utf-8")
            exe = hostcc.compile_cpp(cpp, Path(tmp) / "t.exe")
            out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120, check=True).stdout
        cls.out = dict(p.split("=") for p in out.split())
        print(cls.out)

    def val(self, name):
        return int(self.out[name])

    def test_pv_boost_cooldown_is_30_minutes_from_every_start_time(self):
        """The first look is 1 minute after the end; then 29 to 30 minutes of cooldown and 2 minutes of hold time."""
        self.assertGreaterEqual(self.val("pvmin"), 30)
        self.assertLessEqual(self.val("pvmax"), 32)

    def test_pv_boost_is_not_blocked_after_a_long_gap(self):
        self.assertLessEqual(self.val("pvgap"), 2)

    def test_a_delivered_setpoint_is_never_reported_as_missing(self):
        self.assertEqual(self.val("cswrong"), 0)

    def test_a_missing_setpoint_is_still_reported(self):
        self.assertEqual(self.val("csmissed"), 0)

    def test_telemetry_logs_in_after_weeks_without_a_network(self):
        self.assertEqual(self.val("nonet"), 0)

    def test_telemetry_logs_in_after_weeks_without_a_valid_clock(self):
        self.assertEqual(self.val("noclock"), 0)

    def test_a_planned_login_keeps_its_own_time(self):
        self.assertEqual(self.val("early"), 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
