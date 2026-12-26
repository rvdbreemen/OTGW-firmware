#!/usr/bin/env python3
"""TASK-3217 AC8, the part a host can prove: a full ring evicts unsent records, and every loss is accounted for.

One chain, from the closed record to the uploaded one. Cut out of src/OTGW-firmware/RemoteTelemetryDevice.h and compiled:
remoteTelemetryCloseLocked, remoteTelemetryRingStore, remoteTelemetryDrainStage, remoteTelemetryOutcomeKeeps,
remoteTelemetryUploadDone and remoteTelemetryHealthRead, with the real RecRing.h, RemoteTelemetryCodec.h and
RemoteTelemetryPolicy.h. The ring is 16 KB instead of the 1.5 MB of a unit. Stubs: locks (checked for recursion), clock, the
backoff, and the collection point: the harness calls upLoad() and passes a scripted outcome to remoteTelemetryUploadDone().
The uploaded records are decoded here with tools/remote-telemetry/otrec.py, not with firmware code.

  A  10 records online, 60 while the server is away, then the server is back: counted in health evicted and ring_unsent,
     named in SEC_LOST, one gap in the uploaded seq that is exactly as long as evicted, every uploaded record intact
  B  the same, but the first send of the outage failed: the held copy survives the eviction of its ring entry, is sent
     first, and is not counted as lost
  mutants: the same checks go red when the eviction, the counting, the naming or the cursor is broken

NOT proven here: that a real unit keeps running (no restart, heap and PSRAM level), and the uploader and the capture on
two cores at the same time. The harness is one thread.
Run: python tests/test_rtel_ring_eviction_chain_3217.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools" / "remote-telemetry"))
import otrec  # noqa: E402
from test_remote_telemetry_local_start_leak import extract  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = HERE.parent / "src" / "OTGW-firmware"
ONLINE, AWAY = 10, 60

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "RemoteTelemetryCodec.h"
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#define __ATOMIC_RELAXED 0
template <class T, class V> static T __atomic_fetch_add(T *p, V v, int) { T o = *p; *p += v; return o; }
template <class T, class V> static T __atomic_exchange_n(T *p, V v, int) { T o = *p; *p = v; return o; }
template <class T> static T __atomic_load_n(T *p, int) { return *p; }
#endif
#include "RemoteTelemetryPolicy.h"
#include "RecRing.h"
#define F(x) x
static void die(const char *why) { printf("DIE %s\n", why); exit(3); }
struct Mutex { bool held; };
typedef Mutex *PlatformMutex;
static bool platformMutexLock(PlatformMutex m, uint32_t) { if (m->held) die("lock taken twice"); m->held = true; return true; }
static bool platformMutexTryLock(PlatformMutex m) { return platformMutexLock(m, 0); }
static void platformMutexUnlock(PlatformMutex m) { if (!m->held) die("unlock without lock"); m->held = false; }
static Mutex g_recLock, g_ringLock;
static PlatformMutex remoteTelemetryLock = &g_recLock, remoteTelemetryRingLock = &g_ringLock;
static uint32_t g_now = 1000;
static uint32_t millis() { return g_now; }
static uint32_t micros() { return g_now * 1000; }
static bool platformHasPsram() { return true; }
static int32_t platformIpcStackHighWater(const char *) { return 1234; }
static void copyText(char *d, const char *s, size_t n) { snprintf(d, n, "%s", s); }
#define strlcpy copyText

enum { SVC_PROBE, SVC_UP, SVC_BACKOFF, SVC_UID_TAKEN, SVC_OFF };
static int remoteTelemetrySvc = SVC_UP;
static bool remoteTelemetryActive = true, remoteTelemetryWanted = true, remoteTelemetryLocalOn = false;
static bool remoteTelemetryStopped = false, remoteTelemetryBlockedNow = false;
static uint32_t remoteTelemetryConnects, remoteTelemetryConnectFails, remoteTelemetryHeapSkips, remoteTelemetrySent, remoteTelemetryFailed,
  remoteTelemetryDuplicates, remoteTelemetryLastStatus, remoteTelemetryConnHeap, remoteTelemetryConnBlock, remoteTelemetryConnPsram,
  remoteTelemetryFailHeap, remoteTelemetryFailBlock, remoteTelemetryTlsRefused, remoteTelemetryLocalLost, remoteTelemetryAppendBytes,
  remoteTelemetryDroppedRecords, remoteTelemetryEvictedRecords, remoteTelemetryRecordLossPending, remoteTelemetryLostPending,
  remoteTelemetryLostRecordsPending, remoteTelemetryRefusedLost;
static uint64_t remoteTelemetrySeqNext = 0;
static uint8_t remoteTelemetryBackoffStep = 0, remoteTelemetryRingWhy = 0;
static char remoteTelemetryUid[18] = "";
static const uint32_t REMOTE_TELEMETRY_REFRESH_MS = 900000;
enum { LOSE_LOCK = 0, LOSE_FULL = 1, LOSE_CUT = 2, LOSE_REASONS = 3 };
static uint32_t remoteTelemetryLostBy[LOSE_REASONS];
static struct { uint32_t failCount; } remoteTelemetryLoc;
static uint8_t remoteTelemetryOptIn() { return 1; }
static bool remoteTelemetryAsk() { return false; }
static uint8_t remoteTelemetryConsentVersion() { return 1; }
static uint32_t remoteTelemetryConsentEpoch() { return 0; }
static int g_backoffs = 0;
static void remoteTelemetryBackoff(const char *, bool, rtel::Outcome, uint32_t = 0) { g_backoffs++; }
static uint32_t remoteTelemetryRandom() { return 0; }
static void remoteTelemetryBlocked() { die("blocked"); }

static rtel::RecRing remoteTelemetryRing;
static const int REMOTE_TELEMETRY_STAGE = 4;
static rtel::Slot remoteTelemetryStage[REMOTE_TELEMETRY_STAGE] = {};
static int remoteTelemetryStageCount = REMOTE_TELEMETRY_STAGE;
"""

MAIN = r"""
static const uint32_t RING = 16384, GUARD = 64;
static uint8_t g_ring[GUARD + RING + GUARD];
static uint8_t g_stage[REMOTE_TELEMETRY_STAGE][rtel::REC_MAX_BYTES];
static uint32_t g_rnd = 1;

static void hex(const uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) printf("%02x", p[i]); printf("\n"); }

// One record of about the size a unit makes, closed by the capture side and moved to the ring by the telemetry task.
static void capture() {
  static int k = 0;
  uint8_t pay[1200];
  const size_t n = 550 + (size_t)(k++ * 137) % 500;
  for (size_t i = 0; i < n; i++) { g_rnd = g_rnd * 1103515245u + 12345u; pay[i] = (uint8_t)(g_rnd >> 16); }
  g_now += 5000;
  platformMutexLock(remoteTelemetryLock, 0);
  if (!remoteTelemetry.event(g_now, 13, pay, n)) die("the event does not fit");
  remoteTelemetryCloseLocked(g_now);
  platformMutexUnlock(remoteTelemetryLock);
  const rtel::Slot *q = rtel::stageOldest(remoteTelemetryStage, remoteTelemetryStageCount);
  if (!q) die("nothing staged");
  printf("C %u ", (unsigned)q->seq); hex(q->buf, q->len);
  remoteTelemetryDrainStage();
}
// One upload attempt, the way remoteTelemetrySendBurst() takes the copy. False when nothing waits.
static bool send(rtel::Outcome o) {
  platformMutexLock(remoteTelemetryRingLock, 0);
  const bool have = remoteTelemetryRing.upLoad(remoteTelemetrySendBuf, rtel::REC_MAX_BYTES);
  const rtel::RecRing::UpCopy c = remoteTelemetryRing.up;
  platformMutexUnlock(remoteTelemetryRingLock);
  if (!have) return false;
  if (o == rtel::OUT_OK) { printf("U %u %u ", (unsigned)c.seq, c.fmt); hex(remoteTelemetrySendBuf, c.len); }
  remoteTelemetryUploadDone(c.seq, o, false);
  return true;
}
static void health(const char *when) {
  RemoteTelemetryHealth h;
  memset(&h, 0, sizeof h);
  remoteTelemetryHealthRead(h);
  printf("H %s evicted=%u unsent=%u entries=%u dropped=%u refused=%u pending=%u ringevicted=%u held=%d backoffs=%d\n", when, h.evicted, h.ringUnsent,
         h.ringEntries, h.dropped, h.refusedLost, remoteTelemetryRecordLossPending, remoteTelemetryRing.evicted, (int)remoteTelemetryRing.up.held, g_backoffs);
}

int main(int argc, char **argv) {
  const bool failFirst = argc > 1 && argv[1][0] == 'B';
  static RemoteTelemetryBufs bufs;
  remoteTelemetryBufs = &bufs;
  memset(g_ring, 0xC3, sizeof g_ring);
  remoteTelemetryRing.init(g_ring + GUARD, RING);
  for (int i = 0; i < REMOTE_TELEMETRY_STAGE; i++) remoteTelemetryStage[i].buf = g_stage[i];
  remoteTelemetry.begin(g_now);
  remoteTelemetryRing.upStart(0);
  for (int i = 0; i < @ONLINE@; i++) { capture(); send(rtel::OUT_OK); }
  health("online");
  for (int i = 0; i < @AWAY@; i++) { capture(); if (failFirst) send(rtel::OUT_DOWN); }
  health("away");
  for (int i = 0; i < 40; i++) { for (int k = 0; k < 3; k++) send(rtel::OUT_OK); capture(); }
  for (int k = 0; k < 200 && send(rtel::OUT_OK); k++) {}
  health("back");
  for (uint32_t i = 0; i < GUARD; i++) if (g_ring[i] != 0xC3 || g_ring[GUARD + RING + i] != 0xC3) die("wrote outside the ring");
  printf("END\n");
  return 0;
}
"""

# name: (file, old text, new text). Each must turn the checks red.
MUTANTS = {
    "eviction_off_new_record_refused": ("ring", "while (cap - used < RING_HDR + len && entries) {",
                                        "if (cap - used < RING_HDR + len) return false;\n    while (false) {"),
    "eviction_not_counted": ("ring", "!upSkipped(dropSeq, jump)) lostUnsent++;", "!upSkipped(dropSeq, jump)) {}"),
    "eviction_drops_one_too_many": ("ring", "while (cap - used < RING_HDR + len && entries) {",
                                    "const bool full = cap - used < RING_HDR + len;\n"
                                    "    for (bool more = full; (cap - used < RING_HDR + len || more) && entries;) {\n"
                                    "      if (cap - used >= RING_HDR + len) { more = false; uint32_t x = entryBytes(head); head = (head + x) % cap; used -= x; entries--; break; }"),
    "count_not_cleared": ("dev", "      remoteTelemetryRing.lostUnsent = 0;\n", ""),
    "loss_not_named": ("dev", "      __atomic_fetch_add(&remoteTelemetryRecordLossPending, lost, __ATOMIC_RELAXED);\n", ""),
    "loss_named_again_and_again": ("dev", "__atomic_exchange_n(&remoteTelemetryRecordLossPending, 0u, __ATOMIC_RELAXED)",
                                   "remoteTelemetryRecordLossPending"),
    "health_counts_sent_records_too": ("dev", "h.evicted = remoteTelemetryEvictedRecords;", "h.evicted = remoteTelemetryRing.evicted;"),
    "cursor_skips_a_record": ("ring", "upSeq = up.seq + 1;", "upSeq = up.seq + 2;"),
    "held_copy_counted_as_lost": ("ring", "!(up.held && dropSeq == up.seq) && ", ""),
}


def read(name):
    return (SRC / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def build(tmp, name, mutant=None):
    dev, ring = read("RemoteTelemetryDevice.h"), read("RecRing.h")
    if mutant:
        where, old, new = mutant
        text = ring if where == "ring" else dev
        if text.count(old) != 1:
            raise AssertionError(f"{name}: the text to change is there {text.count(old)} times")
        text = text.replace(old, new)
        dev, ring = (dev, text) if where == "ring" else (text, ring)
    d = Path(tmp) / name
    d.mkdir()
    (d / "RecRing.h").write_text(ring, encoding="utf-8")
    for h in ("RemoteTelemetryCodec.h", "RemoteTelemetryPolicy.h"):
        (d / h).write_text(read(h), encoding="utf-8")
    bufs = dev[dev.index("struct RemoteTelemetryBufs {"):dev.index("// TASK-3217 (ADR-315): the PSRAM ring")]
    keeps = dev[dev.index("static const uint8_t REMOTE_TELEMETRY_REFUSE_MAX"):dev.index("// ---- upload outcome end ----")]
    top = read("RemoteTelemetry.h")
    hs = top[top.index("struct RemoteTelemetryHealth {"):]
    puts = "".join(line + "\n" for line in dev.split("\n")
                   if line.startswith(("static void remoteTelemetryCountPut(", "static void remoteTelemetryRingPut(")))
    code = (PRE + hs[:hs.index("\n};\n") + 4] + bufs + puts
            + extract(dev, "static void remoteTelemetryCloseLocked(int64_t reopenMs) {")
            + extract(dev, "static rtel::StoreResult remoteTelemetryRingStore(rtel::Slot &q) {")
            + extract(dev, "static bool remoteTelemetryDrainStage() {") + keeps
            + extract(dev, "static void remoteTelemetryUploadDone(")
            + extract(dev, "void remoteTelemetryHealthRead(")
            + MAIN.replace("@ONLINE@", str(ONLINE)).replace("@AWAY@", str(AWAY)))
    cpp = d / "chain.cpp"
    cpp.write_text(code, encoding="utf-8")
    return compile_cpp(cpp, d / ("chain.exe" if os.name == "nt" else "chain"))


def run(exe, case):
    p = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=60)
    closed, sent, health, end = {}, [], {}, False
    for line in p.stdout.splitlines():
        w = line.split()
        if w[0] == "C":
            closed[int(w[1])] = bytes.fromhex(w[2])
        elif w[0] == "U":
            sent.append((int(w[1]), int(w[2]), bytes.fromhex(w[3])))
        elif w[0] == "H":
            health[w[1]] = {k: int(v) for k, v in (x.split("=") for x in w[2:])}
        elif w[0] == "END":
            end = True
        else:
            raise AssertionError(line)
    if p.returncode or not end:
        raise AssertionError(f"exit code {p.returncode}, {p.stdout[-200:]}")
    return closed, sent, health


def lost_named(t0, raw):
    """Records lost, as SEC_LOST of this raw record names them."""
    return otrec.lost_counts(otrec.unpack_mix(t0, raw))[1]


def check(exe, case):
    """All claims about one run; raises AssertionError at the first that does not hold. Returns the numbers."""
    def want(ok, what):
        if not ok:
            raise AssertionError(f"case {case}: {what}")
    closed, sent, h = run(exe, case)
    held = 1 if case == "B" else 0
    total = len(closed)
    want(sorted(closed) == list(range(total)), "the seq of the closed records has no hole")
    want(h["online"]["evicted"] == 0 and h["online"]["unsent"] == 0, "nothing lost while the server answers")

    away = h["away"]
    want(away["evicted"] > 0, "the outage evicts unsent records")
    want(away["held"] == held, "a failed send keeps its copy")
    want(away["evicted"] + away["unsent"] + held == AWAY, f"every record of the outage is evicted, waiting or held: {away}")
    want(away["ringevicted"] >= away["evicted"] + ONLINE, "the records that were already sent were evicted too, and are not in evicted")

    back = h["back"]
    want(back["unsent"] == 0 and back["dropped"] == 0 and back["refused"] == 0, f"all sent, no other loss: {back}")
    seqs = [s for s, _, _ in sent]
    want(len(set(seqs)) == len(seqs), "no record is sent twice")
    want(seqs == sorted(seqs), "oldest first")
    want(len(seqs) + back["evicted"] == total, f"sent {len(seqs)} + evicted {back['evicted']} = closed {total}")
    first = ONLINE + held
    gap = list(range(first, first + back["evicted"]))
    want(sorted(set(range(total)) - set(seqs)) == gap, "one gap, right after the last record sent, as long as evicted; no hole after it")

    for seq, fmt, data in sent:
        want(otrec.record_payload(fmt, data) == closed[seq], f"record {seq} arrives as it was closed")
    named = sum(lost_named(0, raw) for raw in closed.values())
    want(named + back["pending"] == back["evicted"], f"named {named} + still to name {back['pending']} = evicted {back['evicted']}")
    arrived = sum(lost_named(0, closed[s]) for s in seqs)
    want(arrived > 0, "the records that arrive name a loss")
    return {"closed": total, "sent": len(seqs), "evicted": back["evicted"], "gap": (gap[0], gap[-1]), "named": named, "named_in_arrived": arrived}


class EvictionChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(cls.tmp.name, "real")
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_outage_longer_than_the_ring(self):
        print("  A:", check(self.exe, "A"))

    def test_b_a_held_copy_survives_the_eviction(self):
        print("  B:", check(self.exe, "B"))

    def test_mutants_go_red(self):
        for name, mutant in MUTANTS.items():
            with self.subTest(name):
                exe = build(self.tmp.name, name, mutant)
                self.assertIsNotNone(exe, "the mutant must compile, or its red proves nothing")
                reds = []
                for case in "AB":
                    try:
                        check(exe, case)
                    except AssertionError as e:
                        reds.append(str(e))
                self.assertTrue(reds, "no check saw this defect")
                print(f"  red {name}: {reds[0][:170]}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
