#!/usr/bin/env python3
"""TASK-3363: a queued record the collection point did not store is never freed silently.

Field case (2026-12-10, PocketBase stopped for the dashboard update): a unit lost 8 queued records, seq +13 to +19 and
+21, and its SEC_LOST stayed 0. The queue was never full (43 later records stayed queued), so no eviction; the only code
that frees a queued record after an upload is remoteTelemetryOutcomeKeeps(), and before this task it freed the slot for a
plain 400 (rtel::OUT_REFUSED) with no count. The INCIDENT CAUSE IS NOT ESTABLISHED: which answer the unit read is not
in its stream and the PocketBase request log was not available. This test proves the defect in the code (a plain 400
frees a record uncounted) and pins the fix; it does not prove that a 400 happened in the field.

Decision B (coordinator, 2026-12-10 12:29, behaviour decision under the bug-fix mandate): a plain 400 keeps the record
queued and backs off like a failure; after REMOTE_TELEMETRY_REFUSE_MAX refusals of the same seq the record is given up
and counted lost (SEC_LOST of the next record and /api/v2/health refused_lost).

  U1  the REAL block "upload outcome" of RemoteTelemetryDevice.h and the REAL classifyReply of RemoteTelemetryPolicy.h,
      compiled on the host, for every answer the collection point or the path can give (200, 400 duplicate, four plain
      400 bodies, 401, 403, 403 blocked, 404, 429, 500, 502, 503, 504, a closed connection / timeout = status 0):
      the record is stored (200, duplicate), or it stays queued, or it is counted lost. Never none of the three.
  U2  the refusal run: three plain 400 for one seq keep it twice and give it up on the third, counted once; a 200 after
      two refusals frees it with no count; another seq starts its own run.
  U3  text pins on the device code, which cannot be compiled on the host: the task loop moves the ring cursor through the
      block only, the pending count goes into the next record's lostRecords, health and REST carry refused_lost.
Mutants: no count on give-up; the run never ends; DOWN freed; the run not keyed by seq.
Run: python tests/test_remote_telemetry_upload_outcome.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = HERE.parent / "src" / "OTGW-firmware"
DEV = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
POLICY = (SRC / "RemoteTelemetryPolicy.h").as_posix()

OK, REFUSED, AUTH, DOWN, BLOCKED, DUPLICATE = 0, 1, 2, 3, 4, 5   # rtel::Outcome

# Real PocketBase 0.40.6 bodies (see test_remote_telemetry_duplicate_reply.py).
DUP = ('{"data":{"device":{"code":"validation_not_unique","message":"Value must be unique."},'
       '"seq":{"code":"validation_not_unique","message":"Value must be unique."}},'
       '"message":"Failed to create record.","status":400}')
TOOBIG = ('{"data":{"payload":{"code":"validation_max_text_constraint","message":"Must be no more than 65536 '
          'character(s).","params":{"max":65536}}},"message":"Failed to create record.","status":400}')
MISSING = '{"data":{"payload":{"code":"validation_required","message":"Cannot be blank."}},"message":"Failed to create record.","status":400}'
EMPTY = '{"data":{},"message":"Failed to create record.","status":400}'

CASES = [
    ("ok200", 200, '{"id":"x"}'),
    ("dup400", 400, DUP),
    ("plain400_missing", 400, MISSING),
    ("plain400_toobig", 400, TOOBIG),
    ("plain400_empty", 400, EMPTY),
    ("plain400_nobody", 400, ""),
    ("auth401", 401, ""),
    ("auth403", 403, '{"message":"The request requires valid record authorization token."}'),
    ("blocked403", 403, '{"message":"Gateway blocked (otgw-blocked)"}'),
    ("down404", 404, ""),
    ("down429", 429, ""),
    ("down500", 500, ""),
    ("down502", 502, ""),
    ("down503", 503, ""),
    ("down504", 504, ""),
    ("closed0", 0, ""),                       # no status line: a closed connection or a timeout reads as status 0
    # Answers the tunnel path can give instead of PocketBase (Cloudflare edge or cloudflared), as the unit would read them.
    ("tunnel400_html", 400, "<html><head><title>400 Bad Request</title></head><body><center><h1>400 Bad Request</h1></center><hr><center>cloudflare</center></body></html>"),
    ("tunnel502_html", 502, "<html><head><title>502 Bad Gateway</title></head><body><center><h1>502 Bad Gateway</h1></center></body></html>"),
    ("tunnel502_empty", 502, ""),
    ("tunnel520", 520, "error code: 520"),
    ("tunnel522", 522, "error code: 522"),
    ("tunnel524", 524, "error code: 524"),
    ("tunnel530_1033", 530, "error code: 1033"),
    ("tunnel_redirect302", 302, ""),
    ("tunnel_timeout408", 408, ""),
    ("other2xx_201", 201, ""),
]

# The classification the unit applies to what it reads (RemoteTelemetryPolicy.h classify and classifyReply). Only a 400
# without the duplicate marker is REFUSED; a tunnel or edge answer other than 400 is DOWN or AUTH, which keeps the record.
EXPECT = {
    "ok200": OK, "dup400": DUPLICATE,
    "plain400_missing": REFUSED, "plain400_toobig": REFUSED, "plain400_empty": REFUSED, "plain400_nobody": REFUSED,
    "auth401": AUTH, "auth403": AUTH, "blocked403": BLOCKED,
    "down404": DOWN, "down429": DOWN, "down500": DOWN, "down502": DOWN, "down503": DOWN, "down504": DOWN, "closed0": DOWN,
    "tunnel400_html": REFUSED,
    "tunnel502_html": DOWN, "tunnel502_empty": DOWN, "tunnel520": DOWN, "tunnel522": DOWN, "tunnel524": DOWN,
    "tunnel530_1033": DOWN, "tunnel_redirect302": DOWN, "tunnel_timeout408": DOWN, "other2xx_201": DOWN,
}


def cstr(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def block():
    a = DEV.find("// ---- upload outcome begin")
    b = DEV.find("// ---- upload outcome end ----")
    return DEV[a:b] if a >= 0 and b > a else None


def program(code):
    rows = "\n".join(f'  one({cstr(n)}, {st}, {cstr(body)});' for n, st, body in CASES)
    return r'''
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstring>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#define __ATOMIC_RELAXED 0
#define __atomic_fetch_add(p, v, o) ((*(p)) += (v))
#endif
#include "''' + POLICY + r'''"
static uint32_t remoteTelemetryLostRecordsPending = 0, remoteTelemetryRefusedLost = 0;   // declared by the device header, outside the block
''' + code + r'''
static uint64_t nextSeq = 100;
static void one(const char *name, int st, const char *body) {
  uint64_t seq = nextSeq++;
  uint32_t p0 = remoteTelemetryLostRecordsPending, l0 = remoteTelemetryRefusedLost;
  rtel::Outcome o = rtel::classifyReply(st, body);
  bool keeps = remoteTelemetryOutcomeKeeps(seq, o);
  printf("C %s o=%d keeps=%d dp=%u dl=%u\n", name, (int)o, (int)keeps,
         (unsigned)(remoteTelemetryLostRecordsPending - p0), (unsigned)(remoteTelemetryRefusedLost - l0));
}
static void refuse(const char *tag, int step, uint64_t seq, rtel::Outcome o) {
  bool keeps = remoteTelemetryOutcomeKeeps(seq, o);
  printf("S %s %d keeps=%d pend=%u lost=%u\n", tag, step, (int)keeps,
         (unsigned)remoteTelemetryLostRecordsPending, (unsigned)remoteTelemetryRefusedLost);
}
int main() {
''' + rows + r'''
  remoteTelemetryLostRecordsPending = remoteTelemetryRefusedLost = 0;
  { uint64_t a = 900;                                                   // three refusals of one seq
    refuse("poison", 1, a, rtel::OUT_REFUSED); refuse("poison", 2, a, rtel::OUT_REFUSED); refuse("poison", 3, a, rtel::OUT_REFUSED); }
  remoteTelemetryLostRecordsPending = remoteTelemetryRefusedLost = 0;
  { uint64_t b = 901;                                                   // two refusals, then it is taken
    refuse("healed", 1, b, rtel::OUT_REFUSED); refuse("healed", 2, b, rtel::OUT_REFUSED); refuse("healed", 3, b, rtel::OUT_OK); }
  remoteTelemetryLostRecordsPending = remoteTelemetryRefusedLost = 0;
  { uint64_t c = 902, d = 903;                                          // another seq starts its own run
    refuse("reseq", 1, c, rtel::OUT_REFUSED); refuse("reseq", 2, c, rtel::OUT_REFUSED);
    refuse("reseq", 3, d, rtel::OUT_REFUSED); }
  return 0;
}
'''


def run(code, tag):
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp) / f"outcome_{tag}.cpp"
        cpp.write_text(program(code), encoding="utf-8")
        exe = compile_cpp(cpp, Path(tmp) / (f"outcome_{tag}.exe" if os.name == "nt" else f"outcome_{tag}"))
        if exe is None:
            return None
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()


def parse(lines):
    cases, steps = {}, {}
    for ln in lines:
        m = re.match(r"C (\S+) o=(\d+) keeps=(\d) dp=(\d+) dl=(\d+)", ln)
        if m:
            cases[m.group(1)] = tuple(int(x) for x in m.groups()[1:])
            continue
        m = re.match(r"S (\S+) (\d) keeps=(\d) pend=(\d+) lost=(\d+)", ln)
        if m:
            steps[(m.group(1), int(m.group(2)))] = tuple(int(x) for x in m.groups()[2:])
    return cases, steps


def violations(lines):
    """Every way the output breaks U1 or U2; an empty list means the block does what the task requires."""
    cases, steps = parse(lines)
    bad = []
    for name, st, _ in CASES:
        if name not in cases:
            bad.append(f"{name}: no result")
            continue
        o, keeps, dp, dl = cases[name]
        stored = o in (OK, DUPLICATE)
        if not (stored or keeps or dp >= 1):
            bad.append(f"{name} (HTTP {st}): released with no count (outcome {o}, keeps={keeps}, counted={dp})")
        if stored and keeps:
            bad.append(f"{name}: stored but the copy is still held")
        if o in (AUTH, DOWN, BLOCKED) and not (keeps and dp == 0):
            bad.append(f"{name}: an unreachable or unauthorised answer must keep the record, uncounted")
        if o == REFUSED and not (keeps and dp == 0):
            bad.append(f"{name}: the first plain 400 must keep the record held, uncounted (keeps={keeps}, counted={dp})")
    want = {("poison", 1): (1, 0, 0), ("poison", 2): (1, 0, 0), ("poison", 3): (0, 1, 1),
            ("healed", 1): (1, 0, 0), ("healed", 2): (1, 0, 0), ("healed", 3): (0, 0, 0),
            ("reseq", 1): (1, 0, 0), ("reseq", 2): (1, 0, 0), ("reseq", 3): (1, 0, 0)}
    for key, w in want.items():
        if steps.get(key) != w:
            bad.append(f"{key[0]} step {key[1]}: got (keeps, pending, lost) {steps.get(key)}, want {w}")
    return bad


class UploadOutcome(unittest.TestCase):
    def test_u1_u2_real_block(self):
        code = block()
        self.assertIsNotNone(code, 'no "upload outcome" block in RemoteTelemetryDevice.h')
        out = run(code, "real")
        if out is None:
            self.skipTest("no host C++ compiler")
        self.assertEqual(violations(out), [], "\n".join(out))

    def test_u1b_classification_of_tunnel_and_server_answers(self):
        code = block()
        self.assertIsNotNone(code)
        out = run(code, "classes")
        if out is None:
            self.skipTest("no host C++ compiler")
        cases, _ = parse(out)
        self.assertEqual({n: cases[n][0] for n, _, _ in CASES}, EXPECT)

    def mutant(self, name, old, new):
        code = block()
        self.assertIsNotNone(code)
        self.assertIn(old, code, f"mutant {name}: text to change is gone")
        out = run(code.replace(old, new, 1), name)
        if out is None:
            self.skipTest("no host C++ compiler")
        self.assertNotEqual(violations(out), [], f"mutant {name} still passes")

    def test_mutant_give_up_not_counted(self):
        self.mutant("nocount", "__atomic_fetch_add(&remoteTelemetryLostRecordsPending, 1u, __ATOMIC_RELAXED);", "")

    def test_mutant_refusal_run_never_ends(self):
        self.mutant("forever", "REMOTE_TELEMETRY_REFUSE_MAX = 3", "REMOTE_TELEMETRY_REFUSE_MAX = 250")

    def test_mutant_down_is_freed(self):
        self.mutant("downfree", "if (o == rtel::OUT_DOWN || o == rtel::OUT_AUTH || o == rtel::OUT_BLOCKED || o == rtel::OUT_PAUSED) return true;",
                    "if (o == rtel::OUT_AUTH || o == rtel::OUT_BLOCKED) return true;")

    def test_mutant_run_not_keyed_by_seq(self):
        self.mutant("noseq", "if (remoteTelemetryRefusedSeq != seq) {", "if (false) {")

    # ---- U3: text pins on the code that cannot be compiled on the host

    def task_body(self):
        a = DEV.find("static void remoteTelemetryTask(void *)")
        b = DEV.find("// ---------------------------------------------------------------- setup", a)
        self.assertTrue(a >= 0 and b > a, "task body not found")
        return DEV[a:b]

    def test_u3_the_task_moves_the_cursor_through_the_block_only(self):
        # TASK-3516: the verdict moved into remoteTelemetryUploadDone(), which the task calls after every attempt.
        t = self.task_body()
        self.assertIn("remoteTelemetryUploadDone(copy.seq, o, blocked);", t)
        d = re.search(r"static void remoteTelemetryUploadDone\(.*?\n}\n", DEV, re.S)
        self.assertIsNotNone(d)
        self.assertIn("remoteTelemetryOutcomeKeeps(seq, o)", d.group(0))
        self.assertEqual(d.group(0).count("remoteTelemetryRing.upRelease();"), 1, "the cursor moves only on the block's verdict")
        self.assertEqual(DEV.count("remoteTelemetryRing.upRelease();"), 1, "and nowhere else")

    def test_u3_pending_count_goes_into_the_next_record(self):
        m = re.search(r"static void remoteTelemetryCloseLocked\(.*?\n}\n", DEV, re.S)
        self.assertIsNotNone(m)
        self.assertIn("remoteTelemetry.lostRecords += __atomic_exchange_n(&remoteTelemetryLostRecordsPending, 0u, __ATOMIC_RELAXED);", m.group(0))

    def test_u3_health_and_rest_carry_the_counter(self):
        hdr = (SRC / "RemoteTelemetry.h").read_text(encoding="utf-8")
        self.assertIn("refusedLost", hdr)
        self.assertIn("h.refusedLost = remoteTelemetryRefusedLost;", DEV)
        rest = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        self.assertIn('je.field(F("refused_lost"), rt.refusedLost);', rest)


if __name__ == "__main__":
    unittest.main(verbosity=2)
