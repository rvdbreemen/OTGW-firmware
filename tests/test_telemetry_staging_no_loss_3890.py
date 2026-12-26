#!/usr/bin/env python3
"""TASK-3890, ADR-417: a hanging upload costs no telemetry records, and a staging slot is freed only when its record is stored.

Cut out of src/OTGW-firmware/RemoteTelemetryDevice.h and compiled: remoteTelemetryCloseLocked, remoteTelemetryRingStore,
remoteTelemetryDrainStage, remoteTelemetryStoreTask, remoteTelemetryDropCaptured and remoteTelemetryInitCore, with the real
RecRing.h, RemoteTelemetryCodec.h and RemoteTelemetryPolicy.h. Stubs: locks, clock, memory and the creation of a task.

  hang     the upload hangs for 30 s, a new record every 3.1 s (19 a minute): no record lost
  busy     the ring lock is taken three times by another task: the slot stays, the next one is not touched, all arrive in order
  pinned   a download holds the oldest entry of a full ring: the same
  off      the user's Off while a slot is being stored, then a Yes and new records: nothing from before, the new ones intact
  nopsram  no room for the stack in PSRAM: no store task, the telemetry task empties staging, health can say so
  full     nobody empties staging: the loss is counted once per record

The code before ADR-417: OTGW_SRC_DIR=<old src/OTGW-firmware> runs the same cases on it; hang, busy, pinned and off are red.
NOT proven here: two cores at the same time, the stack use and the time per record on a unit.
Run: python tests/test_telemetry_staging_no_loss_3890.py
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
from test_rtel_ring_eviction_chain_3217 import PRE  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", HERE.parent / "src" / "OTGW-firmware")).resolve()

LOCK_OLD = "static bool platformMutexLock(PlatformMutex m, uint32_t) { if (m->held)"
LOCK_NEW = """static int g_ringBusy = 0;                 // so many times the ring lock is not free
static void (*g_onRingLock)() = nullptr;   // runs once, on "another task", when the ring lock is asked for
static Mutex g_recLock, g_ringLock;
static bool platformMutexLock(PlatformMutex m, uint32_t) {
  if (m == &g_ringLock && g_onRingLock) { void (*f)() = g_onRingLock; g_onRingLock = nullptr; f(); }
  if (m == &g_ringLock && g_ringBusy > 0) { g_ringBusy--; return false; }
  if (m->held)"""

STUBS = r"""
#define PSTR(x) x
#define DebugTln(x) ((void)0)
#define DebugTf(...) ((void)0)
#define MALLOC_CAP_INTERNAL 0
#define MALLOC_CAP_8BIT 0
static void *heap_caps_malloc(size_t n, int) { return malloc(n); }
static void *platformPsramAllocOnce(size_t n) { return malloc(n); }
static PlatformMutex platformMutexCreate() { return new Mutex(); }
static int64_t remoteTelemetryNowUs() { return (int64_t)g_now * 1000; }
static void remoteTelemetryIdentity() {}
static void remoteTelemetryTask(void *) {}
static bool remoteTelemetryTaskStarted = false;
static const uint32_t REMOTE_TELEMETRY_TASK_STACK = 10240;
static bool g_storeFits = true;            // the stack of the store task fits in PSRAM
static int g_storeTasks = 0, g_mainTasks = 0;
static bool platformTaskCreatePinnedPsramStack(void (*)(void *), const char *, uint32_t, void *, unsigned) { g_mainTasks++; return true; }
static bool platformTaskCreatePinnedPsramStackOnly(void (*)(void *), const char *, uint32_t, void *, unsigned) {
  if (g_mainTasks) die("the telemetry task runs before the store task is decided");
  if (g_storeFits) g_storeTasks++;
  return g_storeFits;
}
struct TimeUp {};
static uint32_t g_hangEnd = 0, g_nextRecord = 0;
static void capture();
// The store task sleeps: the clock runs on and the capture side goes on making records, until the upload stops hanging.
static void platformTaskDelay(uint32_t ms) {
  for (; ms; ms--) {
    if (++g_now >= g_hangEnd) throw TimeUp();
    if (g_now >= g_nextRecord) { g_nextRecord += 3100; capture(); }
  }
}
"""

MAIN = r"""
static uint8_t g_ring[65536];
static void hex(const uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) printf("%02x", p[i]); printf("\n"); }
static uint32_t g_made = 0;

static void capture() {
  static uint32_t rnd = 1;
  uint8_t pay[1000];
  const size_t n = 400 + (size_t)(g_made * 137) % 500;       // every record has its own length: a mixed up slot shows
  for (size_t i = 0; i < n; i++) { rnd = rnd * 1103515245u + 12345u; pay[i] = (uint8_t)(rnd >> 16); }
  platformMutexLock(remoteTelemetryLock, 0);
  if (!remoteTelemetry.event(g_now, 13, pay, n)) die("the event does not fit");
  const uint32_t lost = remoteTelemetryDroppedRecords;
  remoteTelemetryCloseLocked(g_now);
  if (remoteTelemetryDroppedRecords == lost) {
    const rtel::Slot *q = nullptr;                           // the slot that was filled just now has the highest seq
    for (int i = 0; i < remoteTelemetryStageCount; i++)
      if (remoteTelemetryStage[i].busy && (!q || remoteTelemetryStage[i].seq > q->seq)) q = &remoteTelemetryStage[i];
    printf("C %u ", (unsigned)q->seq); hex(q->buf, q->len);
  }
  platformMutexUnlock(remoteTelemetryLock);
  g_made++;
}
static int waiting() { int n = 0; for (int i = 0; i < remoteTelemetryStageCount; i++) n += remoteTelemetryStage[i].busy; return n; }
static void report(const char *when) {
  printf("%s made=%u waiting=%d dropped=%u pending=%u ring=", when, g_made, waiting(), remoteTelemetryDroppedRecords, remoteTelemetryRecordLossPending);
  uint32_t o = remoteTelemetryRing.head;
  for (uint32_t i = 0; i < remoteTelemetryRing.entries; i++) {
    printf("%s%u", i ? "," : "", (unsigned)remoteTelemetryRing.entrySeq(o));
    o = (o + remoteTelemetryRing.entryBytes(o)) % remoteTelemetryRing.cap;
  }
  printf("\n");
}
// Every entry of the ring, as it would be sent.
static void contents() {
  uint32_t o = remoteTelemetryRing.head;
  for (uint32_t i = 0; i < remoteTelemetryRing.entries; i++) {
    printf("E %u %u ", (unsigned)remoteTelemetryRing.entrySeq(o), remoteTelemetryRing.get(o + 1));
    const uint32_t n = remoteTelemetryRing.entryBytes(o);
    for (uint32_t k = rtel::RING_HDR; k < n; k++) printf("%02x", remoteTelemetryRing.get(o + k));
    printf("\n");
    o = (o + n) % remoteTelemetryRing.cap;
  }
}
// "Off" and a new "Yes" on the loop task, exactly while the emptying task holds a slot; then the capture side makes a record.
static void offAndOn() {
  remoteTelemetryWanted = false;
  remoteTelemetryDropCaptured();
  remoteTelemetryWanted = true;
  capture(); capture(); capture(); capture();
}

int main(int, char **argv) {
  const char *c = argv[1];
  if (!strcmp(c, "nopsram")) g_storeFits = false;
  remoteTelemetryLock = nullptr;
  if (!remoteTelemetryInitCore()) die("init");
  remoteTelemetryRingLock = &g_ringLock;
  remoteTelemetryRing.init(g_ring, sizeof g_ring);
  remoteTelemetryRing.upStart(0);
  if (!strcmp(c, "hang")) {
    g_hangEnd = g_now + 30000;
    g_nextRecord = g_now + 1;
    try { @HANG@ } catch (const TimeUp &) {}
    report("hang");
    remoteTelemetryDrainStage();                             // the upload is over
    report("after");
  } else if (!strcmp(c, "busy")) {
    capture(); capture();
    g_ringBusy = 3;
    remoteTelemetryDrainStage();
    report("busy");
    for (int i = 0; i < 3; i++) remoteTelemetryDrainStage();
    report("after");
  } else if (!strcmp(c, "pinned")) {
    while (!remoteTelemetryRing.evicted) { capture(); remoteTelemetryDrainStage(); }
    remoteTelemetryRing.oldestSeq(remoteTelemetryRing.pinSeq);
    remoteTelemetryRing.pinned = true; remoteTelemetryRing.pinMs = g_now;
    const uint32_t before = g_made;
    capture(); capture(); capture();
    for (int i = 0; i < 3; i++) remoteTelemetryDrainStage();
    printf("first=%u\n", before);
    report("pinned");
    remoteTelemetryRing.pinned = false;
    remoteTelemetryDrainStage();
    report("after");
  } else if (!strcmp(c, "off")) {
    capture();
    g_onRingLock = offAndOn;
    remoteTelemetryDrainStage();
    report("off");
    remoteTelemetryDrainStage();
    report("after");
  } else if (!strcmp(c, "nopsram") || !strcmp(c, "psram")) {
    printf("store=%d main=%d flag=%d\n", g_storeTasks, g_mainTasks, @FLAG@);
  } else if (!strcmp(c, "full")) {
    for (int i = 0; i < 7; i++) capture();
    report("full");
  } else die("case");
  contents();
  printf("END\n");
  return 0;
}
"""

MUTANTS = {   # name: (file, old, new, the case that must go red)
    "freed on a failed attempt": ("RemoteTelemetryPolicy.h", "  if (r == STORE_RETRY && !q.discard) return;\n", "", "busy"),
    "a refused write is a loss": ("RemoteTelemetryDevice.h", "download's pin\n      r = rtel::STORE_RETRY;", "download's pin\n      r = rtel::STORE_DISCARD;", "pinned"),
    "a slot in use is freed": ("RemoteTelemetryPolicy.h", "    if (s[i].taken) s[i].discard = true;\n    else s[i].busy = false;", "    s[i].busy = false;", "off"),
    "a given up slot is stored": ("RemoteTelemetryDevice.h", " && !q.discard) {", ") {", "off"),
    "the store task sleeps too long": ("RemoteTelemetryDevice.h", "remoteTelemetryDrainStage() ? 100 : 500", "remoteTelemetryDrainStage() ? 15000 : 15000", "hang"),
}


def read(name):
    return (SRC / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def build(tmp, name, mutant=None):
    text = {f: read(f) for f in ("RemoteTelemetryDevice.h", "RecRing.h", "RemoteTelemetryCodec.h", "RemoteTelemetryPolicy.h")}
    if mutant:
        f, old, new = mutant[:3]
        if text[f].count(old) != 1:
            raise AssertionError(f"{name}: the text to change is there {text[f].count(old)} times")
        text[f] = text[f].replace(old, new)
    d = Path(tmp) / name.replace(" ", "_")
    d.mkdir()
    dev = text["RemoteTelemetryDevice.h"]
    for f, t in text.items():
        if f != "RemoteTelemetryDevice.h":
            (d / f).write_text(t, encoding="utf-8")
    new = "static void remoteTelemetryStoreTask(void *) {" in dev
    pre = PRE.replace("static Mutex g_recLock, g_ringLock;\n", "")
    pre = "#include <new>\n" + pre                        # RemoteTelemetryBufs is made with placement new
    if pre.count(LOCK_OLD) != 1:
        raise AssertionError("the lock stub of test_rtel_ring_eviction_chain_3217.py changed")
    pre = pre.replace(LOCK_OLD, LOCK_NEW).replace("remoteTelemetryStageCount = REMOTE_TELEMETRY_STAGE;", "remoteTelemetryStageCount = 0;")
    bufs = dev[dev.index("struct RemoteTelemetryBufs {"):dev.index("// TASK-3217 (ADR-315): the PSRAM ring")]
    puts = "".join(line + "\n" for line in dev.split("\n")
                   if line.startswith(("static void remoteTelemetryCountPut(", "static void remoteTelemetryRingPut(", "static const uint32_t REMOTE_TELEMETRY_STORE_STACK")))
    if not new:                                      # the code before ADR-417 also measured how fast the ring fills (gone with ADR-419)
        pre += "static uint32_t remoteTelemetryAppendBytes = 0;\n"
    result = "static rtel::StoreResult" if new else "static void"
    drain = "static bool" if new else "static void"
    code = (pre + STUBS + bufs + puts
            + extract(dev, "static void remoteTelemetryCloseLocked(int64_t reopenMs) {")
            + extract(dev, result + " remoteTelemetryRingStore(rtel::Slot &q) {")
            + extract(dev, drain + " remoteTelemetryDrainStage() {")
            + (extract(dev, "static void remoteTelemetryStoreTask(void *) {") if new else "")
            + extract(dev, "static bool remoteTelemetryInitCore() {")
            + extract(dev, "static void remoteTelemetryDropCaptured() {")
            # before ADR-417 the only task that emptied staging was the one that hangs in the upload
            + MAIN.replace("@HANG@", "remoteTelemetryStoreTask(nullptr);" if new else "for (;;) platformTaskDelay(100);")
                  .replace("@FLAG@", "(int)remoteTelemetryBufs->storeTask" if new else "-1"))
    cpp = d / "stage.cpp"
    cpp.write_text(code, encoding="utf-8")
    return compile_cpp(cpp, d / ("stage.exe" if os.name == "nt" else "stage"))


def run(exe, case):
    p = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=60)
    lines = p.stdout.splitlines()
    if p.returncode or not lines or lines[-1] != "END":
        raise AssertionError(f"{case}: exit code {p.returncode}, {p.stdout[-200:]}")
    out, closed, stored = {}, {}, {}
    for line in lines[:-1]:
        w = line.split()
        if w[0] == "C":
            closed[int(w[1])] = bytes.fromhex(w[2])
            continue
        if w[0] == "E":
            stored[int(w[1])] = (int(w[2]), bytes.fromhex(w[3]))
            continue
        if "=" in w[0]:
            out.update({k: int(v) for k, v in (x.split("=") for x in w)})
            continue
        r = dict(x.split("=") for x in w[1:])
        ring = [int(s) for s in r.pop("ring").split(",") if s]
        out[w[0]] = {**{k: int(v) for k, v in r.items()}, "ring": ring}
    for seq, (fmt, data) in stored.items():
        try:
            whole = otrec.record_payload(fmt, data) == closed[seq]
        except Exception as e:  # noqa: BLE001  a damaged record may fail to decode in any way
            raise AssertionError(f"{case}: record {seq} in the ring is damaged: {e!r}") from e
        want(whole, f"{case}: record {seq} in the ring is damaged")
    return out


def want(ok, what):
    if not ok:
        raise AssertionError(what)


def check_hang(exe):
    o = run(exe, "hang")
    want(o["hang"]["made"] == 10, f"ten records in 30 s: {o}")
    want(o["hang"]["dropped"] == 0 and o["after"]["pending"] == 0, f"no record is lost while the upload hangs: {o}")
    want(o["after"]["ring"] == list(range(10)), f"all in the ring, in order: {o}")


def check_busy(exe):
    o = run(exe, "busy")
    want(o["busy"]["waiting"] == 2 and o["busy"]["ring"] == [], f"a busy ring lock keeps both records: {o}")
    want(o["after"]["ring"] == [0, 1] and o["after"]["waiting"] == 0, f"later both are stored in order: {o}")
    want(o["after"]["dropped"] == 0 and o["after"]["pending"] == 0, f"a failed attempt is not a loss: {o}")


def check_pinned(exe):
    o = run(exe, "pinned")
    f = o["first"]
    want(o["pinned"]["waiting"] == 3 and o["pinned"]["ring"][-1] == f - 1, f"the download keeps its entry, the three records wait: {o}")
    want(o["after"]["ring"][-3:] == [f, f + 1, f + 2] and o["after"]["waiting"] == 0, f"after the download all three are stored: {o}")
    want(o["after"]["dropped"] == 0, f"nothing lost: {o}")


def check_off(exe):
    o = run(exe, "off")
    # record 0 is from before the Off. Of the four after the Yes, three find a slot (one is being read) and one is counted lost.
    want(0 not in o["after"]["ring"], f"nothing from before the Off: {o}")
    want(o["after"]["ring"] == [1, 2, 3] and o["after"]["dropped"] == 1, f"the new records are whole and in order: {o}")
    want(o["after"]["waiting"] == 0, f"every slot is free again: {o}")


CHECKS = {"hang": check_hang, "busy": check_busy, "pinned": check_pinned, "off": check_off}


class StagingNoLoss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(cls.tmp.name, "real")
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_hanging_upload_costs_no_record(self):
        check_hang(self.exe)

    def test_busy_ring_lock_keeps_the_record(self):
        check_busy(self.exe)

    def test_pinned_full_ring_keeps_the_record(self):
        check_pinned(self.exe)

    def test_off_while_a_slot_is_stored(self):
        check_off(self.exe)

    def test_without_psram_for_the_stack_there_is_no_store_task(self):
        o = run(self.exe, "psram")
        self.assertEqual((o["store"], o["main"], o["flag"]), (1, 1, 1))
        o = run(self.exe, "nopsram")
        self.assertEqual((o["store"], o["main"], o["flag"]), (0, 1, 0))

    def test_only_one_task_empties_staging(self):
        dev = read("RemoteTelemetryDevice.h")
        task = extract(dev, "static void remoteTelemetryTask(void *) {")
        self.assertIn("if (!remoteTelemetryBufs->storeTask) remoteTelemetryDrainStage();", task)
        self.assertEqual(dev.count("remoteTelemetryDrainStage()"), 3, "the function, the store task and the fallback")

    def test_a_full_staging_counts_every_loss_once(self):
        o = run(self.exe, "full")["full"]
        self.assertEqual((o["waiting"], o["dropped"]), (4, 3))

    def test_mutants_go_red(self):
        for name, mutant in MUTANTS.items():
            with self.subTest(name):
                exe = build(self.tmp.name, name, mutant)
                self.assertIsNotNone(exe, "the mutant must compile, or its red proves nothing")
                with self.assertRaises(AssertionError) as e:
                    CHECKS[mutant[3]](exe)
                print(f"  red {name}: {str(e.exception)[:170]}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
