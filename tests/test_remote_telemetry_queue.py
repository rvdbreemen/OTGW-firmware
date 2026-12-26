#!/usr/bin/env python3
"""TASK-2901 poc.22: a transient upload failure or a skipped attempt costs no data.

09's poc.21 run on .63 (2026-11-19 21:08): the low-heap guard (16 KB free / 8 KB block) skipped an upload under replay
load; the skip counted as an upload failure, the upload backed off for 5 and then 11 minutes, and capture paused, so
the replayed frames of that time were never recorded. An upload had succeeded 11 s earlier at 14.4 KB free / 7.7 KB
block. poc.22: the guard is 12 KB / 4 KB, a skip is retried in 30 s without a backoff step, a 128-record PSRAM queue
holds the records meanwhile, and capture goes on before the first login and while the upload backs off.

Structural check on RemoteTelemetryDevice.h (the behaviour is proven on the bench, AC #6). Red on 047d0803d (poc.21).
poc.23: the task stack and the slot table in PSRAM, and no flash write from the task; red on 0c588f91e (poc.22).
poc.24: 'blocked' never turns the opt-in off; a full queue pauses capture (EV_PAUSE); red on c2623c057.
poc.27: a pause keeps the queue, 'blocked' and a uid clash keep capturing until the queue is full; red on b832b77df.
poc.34: a full queue drops its oldest record (never the one on the wire) and capture goes on; red on 18a955cbf.
Run: python tests/test_remote_telemetry_queue.py
"""
import re
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RemoteTelemetryDevice.h").read_text(
    encoding="utf-8").replace(chr(13) + chr(10), chr(10))


def body(signature):
    a = SRC.index(signature)
    return SRC[a:SRC.index("\n}\n", a)]


def const(name):
    m = re.search(r"static const \w+ %s\s*=\s*(\d+)\s*;" % name, SRC)
    return int(m.group(1)) if m else None


class Queue(unittest.TestCase):
    def test_queue_holds_many_records(self):
        # TASK-3217 (ADR-315): the PSRAM ring is the one outage buffer; the slot queue is gone, staging has 4 slots.
        self.assertEqual(const("REMOTE_TELEMETRY_STAGE"), 4)
        for gone in ("slotForNew", "slotOldest", "slotFree", "remoteTelemetrySlots", "remoteTelemetrySendingSeq",
                     "REMOTE_TELEMETRY_SLOTS", "remoteTelemetrySlotCount"):
            self.assertNotIn(gone, SRC, "ADR-315 decision 1: the send queue is removed")
        policy = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8")
        for gone in ("slotForNew", "slotOldest", "slotFree"):
            self.assertNotIn(gone, policy)
        self.assertIn("rtel::stageFree(remoteTelemetryStage, remoteTelemetryStageCount)", SRC)
        self.assertIn("remoteTelemetryRing.upLoad(remoteTelemetrySendBuf", SRC)
        # the capture path never takes the ring lock (ADR-302 decision 7)
        close = body("static void remoteTelemetryCloseLocked(int64_t reopenMs)")
        self.assertNotIn("remoteTelemetryRingLock", close)
        self.assertNotIn("remoteTelemetryRing.", close)

    def test_capture_goes_on_while_backing_off(self):
        b = body("static void remoteTelemetryUpdateActive()")
        want = b[:b.index("if (want")]
        self.assertIn("SVC_BACKOFF", want, "capture pauses while the upload backs off: records are lost")
        self.assertIn("remoteTelemetryRingPsram", want, "capture during backoff must depend on the PSRAM ring")

    def test_skip_is_retried_soon_without_a_backoff_step(self):
        b = body("static void remoteTelemetryBackoff(")
        self.assertIn("REMOTE_TELEMETRY_SKIP_RETRY_MS", b)
        self.assertRegex(b, r"if \(!skipped && !refusedWait && remoteTelemetryBackoffStep < 255\)")
        self.assertLessEqual(const("REMOTE_TELEMETRY_SKIP_RETRY_MS") or 10 ** 9, 60000)

    def test_task_stack_and_slot_table_in_psram(self):
        """poc.23 (Robert 2026-11-19: BLE and remote telemetry may run from PSRAM)."""
        init = body("static bool remoteTelemetryInitCore()")
        self.assertIn("platformTaskCreatePinnedPsramStack(remoteTelemetryTask", init)
        self.assertIn("platformPsramAllocOnce((size_t)REMOTE_TELEMETRY_STAGE * rtel::REC_MAX_BYTES)", init)   # staging in PSRAM
        ens = body("static bool remoteTelemetryRingEnsure() {")
        self.assertIn("heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM)", ens)   # the ring is sized to free PSRAM

    def test_ring_refusal_is_in_the_health_json(self):
        """ADR-315 decision 9: below the floor the upload and the PSRAM ring are refused 'with a reason in the health JSON'."""
        ens = body("static bool remoteTelemetryRingEnsure() {")
        self.assertIn("remoteTelemetryRingWhy = RING_WHY_FLOOR;", ens)
        self.assertIn("remoteTelemetryRingWhy = RING_WHY_ALLOC;", ens)
        health = body("void remoteTelemetryHealthRead(RemoteTelemetryHealth &h) {")
        self.assertIn("h.ringWhy = remoteTelemetryRingWhy;", health)
        rest = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "restAPI.ino").read_text(encoding="utf-8")
        self.assertIn('je.field(F("ring_refused"), (uint32_t)rt.ringWhy);', rest)

    def test_task_writes_no_flash(self):
        """A PSRAM-stack task must not write flash: the config write goes to remoteTelemetryLoop()."""
        task = body("static void remoteTelemetryTask(void *) {")
        blocked = body("static void remoteTelemetryBlocked()")
        for b in (task, blocked):
            self.assertNotIn("remoteTelemetryWriteConfig()", b)
            self.assertNotIn("LittleFS.open", b)
            self.assertNotIn("Preferences", b)
        self.assertIn("remoteTelemetryWriteConfig();", body("void remoteTelemetryLoop()"))

    def test_blocked_pauses_and_never_turns_the_opt_in_off(self):
        """poc.24 (Robert 2026-11-19): the collection point can never turn remote telemetry off; 'blocked' pauses."""
        b = body("static void remoteTelemetryBlocked()")
        self.assertNotIn("remoteTelemetryCfg.enabled = false", b)
        self.assertNotIn("remoteTelemetryCfgWritePending = true", b)
        self.assertNotIn("SVC_OFF", b)
        self.assertIn("remoteTelemetrySvc = SVC_BACKOFF;", b)   # poc.27: capture goes on into the queue until it is full
        self.assertNotIn("SVC_UID_TAKEN", b)
        self.assertIn("rtel::backoffMs(remoteTelemetryBackoffStep, remoteTelemetryRandom())", b)   # spread, at most 10 min (ADR-419), resumes once the block is lifted

    def test_full_queue_drops_the_oldest_and_capture_goes_on(self):
        """poc.34 (Robert 2026-11-20): "in pauze mode mag de ring vollopen, als hij vol is gooit hij het oudste record
        weg"; "als het unblocked gaat de ringbuffer leeglopen". Capture never stops for a full queue."""
        b = body("static void remoteTelemetryUpdateActive()")
        self.assertNotIn("freeSlots >= 2", b)
        self.assertNotIn("send queue full", b)
        close = body("static void remoteTelemetryCloseLocked(int64_t reopenMs)")
        self.assertIn("remoteTelemetryRecordLossPending", close)             # ring evictions are named in the next record
        self.assertIn("remoteTelemetry.lostRecords++;", close)
        store = body("static rtel::StoreResult remoteTelemetryRingStore(rtel::Slot &q) {")
        self.assertIn("remoteTelemetryRing.lostUnsent", store)               # unsent entries the ring gave up are counted
        # the record on the wire is a copy held in the send buffer: the ring cannot give it up
        # the upload state is signalled: paused (2) on a backoff, a block or a lost network, resumed (0) on a login
        self.assertIn('remoteTelemetryEvUploadPause(false, "upload resumed");', body("static void remoteTelemetryResume()"))
        self.assertIn("remoteTelemetryEvUploadPause(true, (const char *)why);", body("static void remoteTelemetryBackoff("))
        self.assertIn('remoteTelemetryEvUploadPause(true, "blocked by the collection point");', body("static void remoteTelemetryBlocked()"))

    def test_at_most_30_uploads_a_minute(self):
        """poc.27 (Robert): never more than 30 uploads a minute; a queue filled during a pause drips out.
        TASK-3516: a scheduled token bucket (tests/test_remote_telemetry_tokens.py runs it); any 60 s holds B - 1 + 60000/gap."""
        pol = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8")
        gap = int(re.search(r"TOKEN_GAP_MS\s*=\s*(\d+);", pol).group(1))
        burst = int(re.search(r"BURST_B\s*=\s*(\d+);", pol).group(1))
        self.assertLessEqual(burst - 1 + 60000 // gap, 30)
        task = body("static void remoteTelemetryTask(void *) {")
        self.assertIn("remoteTelemetryMayUpload(millis())", task)
        self.assertIn("remoteTelemetrySendBurst();", task)
        burst = body("static void remoteTelemetrySendBurst() {")   # TASK-3615: every record of a burst spends a token,
        self.assertIn("rtel::tokenSpend(remoteTelemetryTokens, millis());", burst)   # and the next one waits for tokenMay
        self.assertIn("rtel::tokenMay(remoteTelemetryTokens, now)", burst)
        task = task + burst
        self.assertNotRegex(task, r"upRelease\(\);\s*remoteTelemetryBackoff", "a failed upload must keep the held copy")

    def test_guard_limits(self):
        gate = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RemoteTelemetryHeapGate.h").read_text(encoding="utf-8")   # S6: one shared gate
        self.assertIn("HEAP_GATE_MIN_FREE = 12288;", gate)
        self.assertIn("HEAP_GATE_MIN_BLOCK = 4096;", gate)


if __name__ == "__main__":
    unittest.main(verbosity=2)
