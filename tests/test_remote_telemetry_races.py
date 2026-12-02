#!/usr/bin/env python3
"""Flip review M7 + M8 (2026-12-02): the real RemoteTelemetrySnapshot.h and RemoteTelemetryClaim.h, called by tests/remote_telemetry_races.cpp.
Green: a long settings line never yields its tail as a key (value "(cut)"), the next line survives, and 8 threads never are inside the claim
together. Red on the first versions: mutants (the old line read with a cut that leaves the tail; a claim that always grants)."""
import re, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
CPP = HERE / "remote_telemetry_races.cpp"
CASES = ["LONG_TAIL_NOT_A_KEY", "NEXT_LINE_KEPT", "LONG_MARKED", "NORMAL", "CLAIM_EXCLUSIVE", "CLAIM_SECOND_REFUSED", "CLAIM_RELEASED", "MAILBOX_NOT_TORN", "MAILBOX_TAKE_ONCE"]
# first version of the reader: stop reading at the buffer size, the rest of the line becomes the next line
OLD_READ = ("    else cut = true;", "    else { cut = false; break; }")
OLD_CLAIM = ("got_(f.v.exchange(1, std::memory_order_acq_rel) == 0)", "got_(true)")


def run(mut=None):
    out = Path(tempfile.mkdtemp(prefix="rtel_races_"))
    inc = [FW]
    if mut:
        d = Path(tempfile.mkdtemp(prefix="rtel_races_mut_"))
        for name, (a, b) in mut.items():
            src = (FW / name).read_text(encoding="utf-8")
            assert a in src, f"mutation point moved in {name}"
            (d / name).write_text(src.replace(a, b), encoding="utf-8")
        inc = [d, FW]
    exe = out / ("r.exe" if sys.platform.startswith("win") else "r")
    ok, log = host_cxx_build([CPP], exe, includes=inc, workdir=out)
    if not ok:
        raise unittest.SkipTest("harness does not build:\n" + log[-800:])
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    res = {}
    for l in p.stdout.splitlines():
        m = re.match(r"(\w+) (ok|FAIL)", l)
        if m: res[m.group(1)] = m.group(2)
    return res

OLD_TAKE = ("v.exchange(-1, std::memory_order_acq_rel)", "v.load(std::memory_order_acquire)")


class Races(unittest.TestCase):
    def test_real_headers_green(self):
        res = run()
        self.assertEqual(sorted(res), sorted(CASES), res)
        self.assertTrue(all(v == "ok" for v in res.values()), res)

    def test_first_reader_leaks_the_tail_as_a_key(self):
        res = run({"RemoteTelemetrySnapshot.h": OLD_READ})
        self.assertEqual(res.get("LONG_TAIL_NOT_A_KEY"), "FAIL", res)

    def test_a_claim_that_always_grants_runs_two_tasks_at_once(self):
        res = run({"RemoteTelemetryClaim.h": OLD_CLAIM})
        self.assertEqual(res.get("CLAIM_EXCLUSIVE"), "FAIL", res)
        self.assertEqual(res.get("CLAIM_SECOND_REFUSED"), "FAIL", res)

    def test_a_take_that_does_not_clear_applies_a_request_twice(self):
        res = run({"RemoteTelemetryClaim.h": OLD_TAKE})
        self.assertEqual(res.get("MAILBOX_TAKE_ONCE"), "FAIL", res)


if __name__ == "__main__":
    unittest.main(verbosity=2)
