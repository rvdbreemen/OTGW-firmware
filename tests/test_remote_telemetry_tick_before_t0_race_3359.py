#!/usr/bin/env python3
"""TASK-3359 AC4: how a SAT tick gets a time before the t0 of its record (mechanism, not the field proof).

remoteTelemetrySatTickf() reads the clock first (`int64_t tMs = remoteTelemetryNowUs() / 1000;`, RemoteTelemetryDevice.h)
and only then calls remoteTelemetryAppend(tMs, ...), which waits for remoteTelemetryLock. A task that holds the lock in
between can fill the record, close it and reopen the next one with ITS later time as t0 (remoteTelemetryCloseLocked(tMs)
-> begin(tMs)). The waiting SAT task then appends a tick that is older than the new t0.

This test compiles the REAL remoteTelemetryAppend() (sliced from RemoteTelemetryDevice.h) and the REAL rtel::Recorder
(RemoteTelemetryCodec.h). Only the lock, the loss counters and remoteTelemetryCloseLocked() are stubs: the stub closes the
record and reopens at the given time, the same two calls the real function makes on the recorder. The lock stub lets a
second task run inside the first lock wait, which is the interleaving above, made deterministic.

  a  the interleaving gives a tick older than the t0 of the record it lands in (the precondition, checked on the
     recorder, independent of the encoder)
  b  the decoded tick time stays inside [t0, ...] and never turns into ~2^64 (red on the encoder before TASK-3359)

Not proven here: that this is what happened on the field unit (label qtoe, batch 2026-12-09 23:05:12Z). The same
symptom would come from a clock step back (SNTP) between two ticks; the clamp covers both.
RTEL_SRC=<dir> runs against another copy of src/OTGW-firmware.
Run: python tests/test_remote_telemetry_tick_before_t0_race_3359.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools" / "remote-telemetry"))
sys.path.insert(0, str(HERE))
import otrec  # noqa: E402
from test_remote_telemetry_codec import f32  # noqa: E402

SRC = Path(os.environ.get("RTEL_SRC", ROOT / "src" / "OTGW-firmware"))
T0 = 1763103600000

CPP = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>
#include "@CODEC@"

typedef void *PlatformMutex;
static int g_m;
static PlatformMutex remoteTelemetryLock = &g_m;
static const uint32_t REMOTE_TELEMETRY_LOCK_WAIT_MS = 50;
static bool remoteTelemetryActive = true;
enum { LOSE_LOCK = 0, LOSE_FULL = 1, LOSE_CUT = 2 };
static int lost[3];
static void remoteTelemetryLoseItem(uint8_t why) { lost[why]++; }

static rtel::Recorder remoteTelemetry;
static std::vector<std::pair<int64_t, std::string>> closed;      // (t0, payload hex) of every closed record
static void remoteTelemetryCloseLocked(int64_t reopenMs) {       // stub: close and reopen, as the real one does on the recorder
  static uint8_t buf[rtel::REC_MAX_BYTES];
  size_t n = remoteTelemetry.close(buf, sizeof(buf));
  std::string h;
  char b[3];
  for (size_t i = 0; i < n; i++) { snprintf(b, sizeof(b), "%02x", buf[i]); h += b; }
  closed.emplace_back(remoteTelemetry.t0Ms, h);
  remoteTelemetry.begin(reopenMs);
}

static int lockCalls = 0;
static void otherTask();
static bool platformMutexLock(PlatformMutex, uint32_t) {
  if (lockCalls++ == 0) otherTask();      // the SAT task waits; the other task holds the lock meanwhile
  return true;
}
static void platformMutexUnlock(PlatformMutex) {}

@APPEND@

static int64_t OTHER_MS, SAT_MS;
static const char *SAT_TEXT;
static void otherTask() {
  bool firstTry = true;
  remoteTelemetryAppend(OTHER_MS, [&] {
    if (firstTry) { firstTry = false; return false; }               // the record is full: close it, reopen at OTHER_MS
    return remoteTelemetry.otFrame(OTHER_MS, 'B', 0x00000001u, 1);
  });
}

int main(int argc, char **argv) {
  int64_t t0 = atoll(argv[1]);
  SAT_MS = atoll(argv[2]);                // the SAT task read this time before it waited for the lock
  OTHER_MS = atoll(argv[3]);              // the other task closed the record at this later time
  SAT_TEXT = argv[4];
  remoteTelemetry.begin(t0);
  remoteTelemetryAppend(SAT_MS, [&] { return remoteTelemetry.satTick(SAT_MS, 0, SAT_TEXT); });
  printf("T0NOW %lld\n", (long long)remoteTelemetry.t0Ms);
  static uint8_t buf[rtel::REC_MAX_BYTES];
  size_t n = remoteTelemetry.close(buf, sizeof(buf));
  std::string h;
  char b[3];
  for (size_t i = 0; i < n; i++) { snprintf(b, sizeof(b), "%02x", buf[i]); h += b; }
  closed.emplace_back(remoteTelemetry.t0Ms, h);
  for (auto &r : closed) printf("REC %lld %s\n", (long long)r.first, r.second.c_str());
  printf("LOST %d %d %d\n", lost[0], lost[1], lost[2]);
  return 0;
}
"""


def sliced_append():
    src = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
    m = re.search(r"template <typename F> static void remoteTelemetryAppend\(int64_t tMs, F f\) \{.*?\n\}\n", src, re.S)
    if not m:
        raise AssertionError("remoteTelemetryAppend() not found in RemoteTelemetryDevice.h (moved or renamed)")
    return m.group(0)


def build():
    cxx = shutil.which("g++") or shutil.which("c++") or shutil.which("clang++")
    d = tempfile.mkdtemp(prefix="tick-before-t0-")
    cpp = os.path.join(d, "race.cpp")
    code = CPP.replace("@CODEC@", (SRC / "RemoteTelemetryCodec.h").as_posix()).replace("@APPEND@", sliced_append())
    with open(cpp, "w", encoding="utf-8") as f:
        f.write(code)
    exe = os.path.join(d, "race.exe")
    if cxx:
        r = subprocess.run([cxx, "-std=c++17", "-o", exe, cpp], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError("host compile failed:\n" + r.stderr[-3000:])
        return exe
    sys.path.insert(0, str(ROOT / "test" / "host"))
    try:
        from test_ot_reserved_range import host_cxx_build
        ok, out = host_cxx_build([cpp], exe, workdir=d)
    except (ImportError, SystemExit):
        return None
    if not ok:
        raise AssertionError("host compile failed:\n" + str(out)[-3000:])
    return exe


class TickBeforeT0(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = build()
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def run_case(self, t0, sat_ms, other_ms):
        fmt = otrec.SAT_FORMATS[0]
        args = [f32(20.0) if c == "f" else (1 if c in "diu" else (ord("V") if c == "c" else "OT"))
                for c in otrec.conversions(fmt)]
        text = otrec.py_printf(fmt, args)
        out = subprocess.run([self.exe, str(t0), str(sat_ms), str(other_ms), text], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        t0_now, recs = None, []
        for line in out.stdout.splitlines():
            p = line.split()
            if p[0] == "T0NOW":
                t0_now = int(p[1])
            elif p[0] == "REC":
                recs.append((int(p[1]), bytes.fromhex(p[2]) if len(p) > 2 else b""))
        return t0_now, recs

    def test_waiting_task_lands_before_the_reopened_t0(self):
        sat_ms, other_ms = T0 + 100, T0 + 500
        t0_now, recs = self.run_case(T0, sat_ms, other_ms)
        # a: the other task closed the first record and reopened at its own, later time; the SAT tick is older than that t0
        self.assertEqual(t0_now, other_ms)
        self.assertLess(sat_ms, t0_now)
        # b: the tick sits in the record that was reopened at other_ms (the last one); its decoded time stays sane
        t0, payload = recs[-1]
        self.assertEqual(t0, other_ms)
        sat = otrec.unpack_mix(t0, payload).get(otrec.SEC_SAT, b"")
        # on the wire: one tick, whose delta from t0 is 0 (clamped); the code before TASK-3359 wrote 2^64 - 400 here
        self.assertEqual(sat[1], 0, "the delta of a tick older than t0 is not 0: " + sat[1:11].hex())
        ticks = otrec.sat_decode(t0, sat)
        self.assertEqual([t for t, _, _ in ticks], [t0])

if __name__ == "__main__":
    unittest.main(verbosity=2)
