#!/usr/bin/env python3
"""TASK-3217 step 1, the gate of ADR-315: RecRing.h with two readers, compiled as it is.

The ring is the one remote telemetry outage buffer. The uploader reads it through its own cursor (upSeq) and sends a
COPY; a local download reads it through a RingCursor and only sees the seq window of the last local recording.
Cases (numbers are the Verification list of ADR-315):
  1  a copied-out entry equals its source, also after the ring has wrapped over the source
  2  upload cursor and download cursor move independently; a download pin does not block the copy-out
  3  entries that wrap around the ring end, payload 1 and 4144, and the exact fit, are copied out intact
  4  evictions of unsent entries are counted, sent ones and the held copy are not
  5  an entry begun but not committed is invisible to both readers
  6  pinned oldest entry on a full ring: begin() refuses and counts; after PIN_MS it succeeds
  7  consent Yes: find(upSeq) returns nothing older, the ring content is untouched
  8  200 and 400 release (cursor advances), 409, 503 and 401/403 keep the cursor; a retry resends the held copy
  9  source check on the wiring (slot queue gone, route filters on the window): the wiring is step 2 of TASK-3217
 10  local window: upload writes 1..100, local recording covers 40..45 -> the download returns exactly 40..45
 11  held copy and consent: Yes, failed send (copy held), Off, Yes -> the first send has seq >= the second Yes
Every case also runs against a mutant of the header (one substitution each) and must FAIL there, so a case that
cannot see its defect shows up.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_sat_pwm_override import compile_cpp  # noqa: E402  (g++/clang++ or MSVC through vcvars)
import subprocess  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FW = ROOT / "src" / "OTGW-firmware"

DRIVER = r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <string.h>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "RecRing.h"
#include "RemoteTelemetryPolicy.h"
using namespace rtel;

static int fails = 0;
static void check(const char *tag, bool ok, long a = 0, long b = 0) {
  if (!ok) { fails++; printf("FAIL %s (%ld, %ld)\n", tag, a, b); }
}
static std::vector<uint8_t> payloadOf(uint64_t seq, uint32_t len) {
  std::vector<uint8_t> v(len);
  for (uint32_t i = 0; i < len; i++) v[i] = (uint8_t)(seq * 31 + i * 7 + (i >> 8));
  return v;
}
static bool put(RecRing &r, uint64_t seq, uint32_t len, bool commit = true, uint32_t now = 0) {
  if (!r.begin(4, len, seq, (int64_t)seq * 1000, now)) return false;
  std::vector<uint8_t> p = payloadOf(seq, len);
  for (uint32_t i = 0; i < len; i++) r.byte(p[i]);
  if (commit) r.commit();
  return true;
}
static std::vector<uint64_t> download(RecRing &r, uint32_t chunk) {
  std::vector<uint8_t> blob;
  RingCursor c;
  uint8_t buf[512];
  for (;;) {
    size_t n = ringFill(r, c, buf, chunk < sizeof(buf) ? chunk : sizeof(buf), 0);
    if (!n) break;
    blob.insert(blob.end(), buf, buf + n);
  }
  std::vector<uint64_t> seqs;
  for (size_t i = 0; i + RING_HDR <= blob.size();) {
    uint32_t len = blob[i + 2] | (blob[i + 3] << 8);
    uint64_t s = 0;
    for (int k = 0; k < 8; k++) s |= (uint64_t)blob[i + 4 + k] << (8 * k);
    seqs.push_back(s);
    i += RING_HDR + len;
  }
  return seqs;
}

int main(int, char **argv) {
  int which = atoi(argv[1]);
  std::vector<uint8_t> mem(30000);
  RecRing r;
  uint8_t dst[4144 + 8];

  if (which == 1) {
    r.init(mem.data(), 2000);
    r.upStart(1);
    int wrapped = 0;
    uint64_t next = 1;
    for (int i = 0; i < 60; i++) {
      const uint64_t s = next++;
      uint32_t len = 50 + (uint32_t)(s * 37 % 250);
      put(r, s, len);
      uint32_t off;
      r.find(s, off);
      if (off + RING_HDR + len > r.cap) wrapped++;
      memset(dst, 0, sizeof(dst));
      check("c1 load", r.upLoad(dst, sizeof(dst)) && r.up.seq == s && r.up.len == len, (long)r.up.seq, (long)s);
      std::vector<uint8_t> want = payloadOf(s, len);
      check("c1 equal", memcmp(dst, want.data(), len) == 0, (long)s);
      for (int f = 0; f < 12; f++) put(r, next++, 120);                  // overwrite the source in the ring
      check("c1 copy intact", memcmp(dst, want.data(), len) == 0, (long)s);
      r.upRelease();
      r.upSeq = next;                                                    // the fillers are not the test's business
    }
    check("c1 wrapped", wrapped > 0, wrapped);
  }

  if (which == 2) {
    r.init(mem.data(), 3000);
    r.localStart(1);
    for (uint64_t s = 1; s <= 10; s++) put(r, s, 60 + (uint32_t)s);
    r.upStart(1);
    RingCursor c;
    uint8_t buf[512];
    size_t n1 = ringFill(r, c, buf, 10, 0);                              // a download stands inside entry 1
    check("c2 partial", n1 == 10 && r.pinned && r.pinSeq == 1, (long)n1);
    for (uint64_t s = 1; s <= 4; s++) {                                  // the uploader goes on regardless
      check("c2 load", r.upLoad(dst, sizeof(dst)) && r.up.seq == s, (long)r.up.seq, (long)s);
      r.upRelease();
    }
    check("c2 up cursor", r.upSeq == 5, (long)r.upSeq);
    check("c2 pin kept", r.pinned && r.pinSeq == 1);
    std::vector<uint8_t> blob(buf, buf + n1);
    for (;;) {
      size_t n = ringFill(r, c, buf, 100, 0);
      if (!n) break;
      blob.insert(blob.end(), buf, buf + n);
    }
    size_t want = 0;
    for (uint64_t s = 1; s <= 10; s++) want += RING_HDR + 60 + s;
    check("c2 download whole", blob.size() == want, (long)blob.size(), (long)want);
  }

  if (which == 3) {
    const uint32_t cap = 4400;
    int wraps = 0;
    for (uint32_t filler = 1; filler <= 400; filler++) {
      for (uint32_t big : {1u, 4144u}) {
        r.init(mem.data(), cap);
        put(r, 1, filler);
        put(r, 2, 1000);
        put(r, 3, big);                                                  // evicts, lands wherever head moved
        r.upStart(3);
        uint32_t off;
        r.find(3, off);
        if (off + RING_HDR + big > cap) wraps++;
        check("c3 load", r.upLoad(dst, sizeof(dst)) && r.up.seq == 3 && r.up.len == big, (long)filler, (long)big);
        std::vector<uint8_t> want = payloadOf(3, big);
        check("c3 equal", memcmp(dst, want.data(), big) == 0, (long)filler, (long)big);
      }
    }
    check("c3 wraps seen", wraps > 50, wraps);
    r.init(mem.data(), RING_HDR + 4144);                                 // exact fit
    check("c3 exact begin", put(r, 9, 4144), 0);
    r.upStart(9);
    check("c3 exact load", r.upLoad(dst, sizeof(dst)) && r.up.len == 4144 && r.used == r.cap);
    std::vector<uint8_t> want = payloadOf(9, 4144);
    check("c3 exact equal", memcmp(dst, want.data(), 4144) == 0);
    r.init(mem.data(), 2 * (RING_HDR + 100));                            // two entries that fill the ring exactly: nothing is evicted
    check("c3 fill 1", put(r, 20, 100), 0);
    check("c3 fill 2", put(r, 21, 100), 0);
    check("c3 exact two", r.entries == 2 && r.evicted == 0 && r.used == r.cap, (long)r.entries, (long)r.evicted);
    check("c3 third evicts one", put(r, 22, 100) && r.entries == 2 && r.evicted == 1, (long)r.entries, (long)r.evicted);
  }

  if (which == 12) {                                                   // TASK-3213 P4/P5 (Robert 2026-12-03 Q1 A, Q3 A): stop and resume
    // Records captured before the stop and not yet sent are sent after the resume; records captured during the stop (a local
    // recording) are never sent. The skip window is [stop seq, resume seq).
    r.init(mem.data(), 3000);
    r.upStart(1);
    for (uint64_t q = 1; q <= 3; q++) put(r, q, 100);                    // before the stop, unsent
    for (uint64_t q = 4; q <= 6; q++) put(r, q, 100);                    // during the stop
    r.upSkip(4, 7);                                                      // the resume: the next seq is 7
    for (uint64_t q = 7; q <= 8; q++) put(r, q, 100);                    // after the resume
    check("c12 unsent count", r.unsentCount() == 5, (long)r.unsentCount());
    std::vector<uint64_t> sent;
    while (r.upLoad(dst, sizeof(dst))) { sent.push_back(r.up.seq); r.upRelease(); }
    check("c12 sent", sent == std::vector<uint64_t>({1, 2, 3, 7, 8}), (long)sent.size());
    check("c12 none left", r.unsentCount() == 0 && r.lostUnsent == 0, (long)r.unsentCount(), (long)r.lostUnsent);
    // A full ring: it holds five entries. Evicting pre-stop unsent entries is a loss; evicting a skipped one is not.
    r.init(mem.data(), 5 * (RING_HDR + 100));
    r.upStart(1);
    put(r, 1, 100); put(r, 2, 100);                                      // before the stop
    put(r, 3, 100); put(r, 4, 100); put(r, 5, 100);                      // during the stop
    r.upSkip(3, 6);
    put(r, 6, 100); put(r, 7, 100); put(r, 8, 100);                      // after the resume: evicts 1, 2 (lost) and 3 (skipped)
    check("c12 full lost", r.lostUnsent == 2, (long)r.lostUnsent);
    sent.clear();
    while (r.upLoad(dst, sizeof(dst))) { sent.push_back(r.up.seq); r.upRelease(); }
    check("c12 full sent", sent == std::vector<uint64_t>({6, 7, 8}), (long)sent.size());
    // Two stops before the first window was passed: both windows hold.
    r.init(mem.data(), 3000);
    r.upStart(1);
    put(r, 1, 100); put(r, 2, 100); r.upSkip(2, 3);                      // stop 1 covers seq 2
    put(r, 3, 100); put(r, 4, 100); r.upSkip(4, 5);                      // stop 2 covers seq 4
    put(r, 5, 100);
    sent.clear();
    while (r.upLoad(dst, sizeof(dst))) { sent.push_back(r.up.seq); r.upRelease(); }
    check("c12 two windows", sent == std::vector<uint64_t>({1, 3, 5}), (long)sent.size());
    // More windows than slots: the oldest two merge (fail closed: never send what was captured during a stop).
    r.init(mem.data(), 6000);
    r.upStart(1);
    for (uint64_t q = 1; q <= 12; q++) { put(r, q, 50); if (q % 2 == 0) r.upSkip(q, q + 1); }   // 6 stops, each covers an even seq
    sent.clear();
    while (r.upLoad(dst, sizeof(dst))) { sent.push_back(r.up.seq); r.upRelease(); }
    bool noEven = true;
    for (uint64_t q : sent) if (q % 2 == 0) noEven = false;
    check("c12 no stopped record is ever sent", noEven && !sent.empty() && sent.back() == 11, (long)sent.size());
  }

  if (which == 4) {
    r.init(mem.data(), 500);                                             // four entries of 20 + 100 bytes
    r.upStart(1);
    for (uint64_t s = 1; s <= 4; s++) put(r, s, 100);
    check("c4 none yet", r.lostUnsent == 0, (long)r.lostUnsent);
    put(r, 5, 100);                                                      // drops 1, unsent
    check("c4 unsent counted", r.lostUnsent == 1, (long)r.lostUnsent);
    check("c4 load", r.upLoad(dst, sizeof(dst)) && r.up.seq == 2);       // find(1) lands on 2
    r.upRelease();                                                       // cursor 3
    put(r, 6, 100);                                                      // drops 2, sent
    check("c4 sent silent", r.lostUnsent == 1, (long)r.lostUnsent);
    check("c4 hold 3", r.upLoad(dst, sizeof(dst)) && r.up.seq == 3);
    put(r, 7, 100);                                                      // drops 3, the held copy
    check("c4 held silent", r.lostUnsent == 1, (long)r.lostUnsent);
    check("c4 retry same", r.upLoad(dst, sizeof(dst)) && r.up.seq == 3);
    r.upRelease();                                                       // cursor 4
    put(r, 8, 100);                                                      // drops 4, unsent
    check("c4 second unsent", r.lostUnsent == 2, (long)r.lostUnsent);
    check("c4 evicted total", r.evicted == 4, (long)r.evicted);
  }

  if (which == 5) {
    r.init(mem.data(), 3000);
    r.localStart(1);
    put(r, 1, 80);
    put(r, 2, 80, false);                                                // begun, bytes written, never committed
    r.upStart(1);
    check("c5 up sees 1", r.upLoad(dst, sizeof(dst)) && r.up.seq == 1);
    r.upRelease();
    check("c5 up not 2", !r.upLoad(dst, sizeof(dst)));
    std::vector<uint64_t> got = download(r, 64);
    check("c5 download only 1", got.size() == 1 && got[0] == 1, (long)got.size());
    check("c5 count", r.entries == 1, (long)r.entries);
  }

  if (which == 6) {
    r.init(mem.data(), 500);
    r.localStart(1);
    for (uint64_t s = 1; s <= 4; s++) put(r, s, 100);
    RingCursor c;
    uint8_t buf[64];
    check("c6 pinned", ringFill(r, c, buf, 10, 0) == 10 && r.pinned && r.pinSeq == 1);
    check("c6 refused", !put(r, 5, 100, true, 100));
    check("c6 counted", r.pinRefused == 1, (long)r.pinRefused);
    check("c6 ring unchanged", r.entries == 4 && r.evicted == 0, (long)r.entries, (long)r.evicted);
    check("c6 after pin ms", put(r, 5, 100, true, RecRing::PIN_MS + 101));
    check("c6 evicted one", r.evicted == 1, (long)r.evicted);
  }

  if (which == 7) {
    r.init(mem.data(), 4000);
    for (uint64_t s = 1; s <= 10; s++) put(r, s, 90);
    uint32_t ent = r.entries, used = r.used, head = r.head, ev = r.evicted;
    r.upStart(11);                                                       // consent Yes: the next seq
    check("c7 nothing older", !r.upLoad(dst, sizeof(dst)));
    check("c7 ring untouched", r.entries == ent && r.used == used && r.head == head && r.evicted == ev);
    put(r, 11, 90);
    check("c7 first new", r.upLoad(dst, sizeof(dst)) && r.up.seq == 11, (long)r.up.seq);
  }

  if (which == 8) {
    r.init(mem.data(), 3000);
    for (uint64_t s = 1; s <= 3; s++) put(r, s, 70);
    r.upStart(1);
    check("c8 load 1", r.upLoad(dst, sizeof(dst)) && r.up.seq == 1);
    uint8_t first[80];
    memcpy(first, dst, 70);
    // the uploader's verdict per attempt: remoteTelemetryOutcomeKeeps() decides it (tests/test_remote_telemetry_upload_outcome.py)
    bool release[] = {false, false, true, false, true, true};
    uint64_t expect[] = {1, 1, 1, 2, 2, 3};                              // the seq tried before each outcome
    for (int i = 0; i < 6; i++) {
      check("c8 try seq", r.upLoad(dst, sizeof(dst)) && r.up.seq == expect[i], (long)r.up.seq, (long)expect[i]);
      if (i < 2) check("c8 same copy", memcmp(dst, first, 70) == 0);
      if (release[i]) r.upRelease();
    }
    check("c8 cursor", r.upSeq == 4, (long)r.upSeq);
    check("c8 drained", !r.upLoad(dst, sizeof(dst)));
  }

  if (which == 10) {
    r.init(mem.data(), 20000);
    for (uint64_t s = 1; s <= 100; s++) {
      if (s == 40) r.localStart(s);
      put(r, s, 30);
      if (s == 45) r.localStop(s);
    }
    std::vector<uint64_t> got = download(r, 77);
    check("c10 six entries", got.size() == 6, (long)got.size());
    for (size_t i = 0; i < got.size(); i++) check("c10 seq", got[i] == 40 + i, (long)got[i], (long)(40 + i));
    uint32_t n = 0, bytes = 0;
    r.windowStats(n, bytes);
    check("c10 stats", n == 6 && bytes == 6 * (RING_HDR + 30), (long)n, (long)bytes);

    r.init(mem.data(), 20000);                                           // no local recording this boot
    for (uint64_t s = 1; s <= 20; s++) put(r, s, 30);
    check("c10 no window no data", download(r, 77).empty());

    r.init(mem.data(), 20000);                                           // recording still running: open window
    for (uint64_t s = 1; s <= 20; s++) { if (s == 15) r.localStart(s); put(r, s, 30); }
    std::vector<uint64_t> run = download(r, 77);
    check("c10 open window", run.size() == 6 && run.front() == 15 && run.back() == 20, (long)run.size());
  }

  if (which == 11) {
    r.init(mem.data(), 5000);
    for (uint64_t s = 1; s <= 3; s++) put(r, s, 60);
    r.upStart(1);                                                        // first Yes
    check("c11 load", r.upLoad(dst, sizeof(dst)) && r.up.seq == 1);      // the send fails: the copy stays held
    r.upStop();                                                          // user's Off
    check("c11 off no send", !r.upLoad(dst, sizeof(dst)));
    put(r, 4, 60);
    r.upStart(5);                                                        // second Yes: the next seq
    check("c11 nothing before yes", !r.upLoad(dst, sizeof(dst)));
    put(r, 5, 60);
    bool ok = r.upLoad(dst, sizeof(dst));
    check("c11 first send", ok && r.up.seq >= 5, (long)r.up.seq);
  }

  printf(fails ? "RESULT FAIL %d\n" : "RESULT PASS\n", fails);
  return 0;
}
'''

CASES = [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12]

# One substitution per case: (file, old, new, expected count). The case must FAIL on the mutant.
MUTANTS = {
    1: ("RecRing.h", "for (uint32_t i = 0; i < n; i++) dst[i] = get(off + RING_HDR + i);", "", 1),     # send in place: no copy
    2: ("RecRing.h", "upSeq = up.seq + 1;", "upSeq = up.seq;", 1),                                       # a release does not move the cursor
    3: ("RecRing.h", "while (cap - used < RING_HDR + len && entries) {", "while (cap - used <= RING_HDR + len && entries) {", 1),   # an exact fit evicts
    4: ("RecRing.h", "dropSeq >= upSeq &&", "true &&", 1),                                                  # the floor is ignored
    5: ("RecRing.h", "    wLen = len;" + chr(10) + "    return true;", "    wLen = len; used += RING_HDR + len; entries++;" + chr(10) + "    return true;", 1),   # an uncommitted entry is visible
    6: ("RecRing.h", "if (nowMs - pinMs <= PIN_MS) {", "if (false) {", 1),                                  # a pinned oldest entry is evicted
    7: ("RecRing.h", "upSeq = nextSeq;", "upSeq = 0;", 1),                                              # Yes does not skip older
    8: ("RecRing.h", "upSeq = up.seq + 1;", "upSeq = up.seq;", 1),                                       # a release does not move the cursor
    12: ("RecRing.h", "if (upSkipped(entrySeq(off), jump)) {", "if (false) {", 1),                                  # records captured during a stop are sent
    10: ("RecRing.h", "want < r.winFrom", "false", 1),                                                    # since-boot: no window floor
    11: ("RecRing.h", "up.held = false;", "", 3),                                                       # the copy survives Off/Yes
}


def build_and_run(case, mutant=None):
    d = Path(tempfile.mkdtemp(prefix="ringup-"))
    try:
        for name in ("RecRing.h", "RemoteTelemetryPolicy.h"):
            text = (FW / name).read_text(encoding="utf-8")
            if mutant and mutant[0] == name:
                assert text.count(mutant[1]) == mutant[3], f"mutant text {mutant[1]!r} occurs {text.count(mutant[1])}x in {name}"
                text = text.replace(mutant[1], mutant[2])
            (d / name).write_text(text, encoding="utf-8")
        cpp = d / "drv.cpp"
        cpp.write_text(DRIVER, encoding="utf-8")
        exe = compile_cpp(cpp, d / "drv.exe")
        if exe is None:
            return None
        out = subprocess.run([str(exe), str(case)], capture_output=True, text=True, check=True).stdout
        return out
    finally:
        shutil.rmtree(d, ignore_errors=True)


class RecRingUploadCursor(unittest.TestCase):
    def _case(self, n):
        out = build_and_run(n)
        if out is None:
            self.skipTest("no C++ compiler")
        self.assertIn("RESULT PASS", out, out)
        if n in MUTANTS:
            mut = build_and_run(n, MUTANTS[n])
            self.assertIn("RESULT FAIL", mut, f"case {n} did not notice its mutant:\n{mut}")

    def test_case_01_copy_out_survives_overwrite(self): self._case(1)
    def test_case_02_cursors_independent_of_pin(self): self._case(2)
    def test_case_03_wrap_and_exact_fit(self): self._case(3)
    def test_case_04_unsent_evictions_counted(self): self._case(4)
    def test_case_05_uncommitted_invisible(self): self._case(5)
    def test_case_06_pinned_oldest_refuses(self): self._case(6)
    def test_case_07_consent_yes_skips_older(self): self._case(7)
    def test_case_08_outcomes_release_or_keep(self): self._case(8)
    def test_case_10_local_window(self): self._case(10)
    def test_case_11_held_copy_and_consent(self): self._case(11)
    def test_case_12_stop_resume_skip_window(self): self._case(12)

    def test_case_09_wiring_source_check(self):
        # TASK-3217 AC3: the separate send queue is gone from the firmware sources; only the small staging hand-off keeps rtel::Slot.
        import pathlib, re
        src = pathlib.Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
        gone = re.compile(r"slotForNew|slotOldest|slotFree|remoteTelemetrySendingSeq|remoteTelemetrySlots\b|remoteTelemetrySlotCount")
        hits = []
        for name in ("RemoteTelemetryDevice.h", "RemoteTelemetryPolicy.h", "RemoteTelemetry.h", "restAPI.ino", "localRecording.ino"):
            for n, line in enumerate((src / name).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if gone.search(line): hits.append((name, n))
        self.assertEqual(hits, [], "slot queue symbols still in the sources: " + repr(hits))


if __name__ == "__main__":
    unittest.main(verbosity=2)
