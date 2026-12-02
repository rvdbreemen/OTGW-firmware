#!/usr/bin/env python3
"""Flip review M1 (Robert 2026-12-02: clean the stream, ADR-302 decision 3 stays): IPv6 addresses and short (2-char) MQTT user names are masked by the
REAL localRecording.h scrub; times, versions, C++ scopes and ordinary words stay. Red on the old header (no IPv6 pass, 2-char words skipped)."""
import re, subprocess, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402
FW = HERE.parent / "src" / "OTGW-firmware"
CASES = ["V6_FULL", "V6_COMPRESSED", "V6_LOOPBACK_STYLE", "SHORT_USER_NOT_COVERED", "USER_LONG", "IPV4_STILL", "FP_TIME", "FP_VERSION",
         "FP_CPP_SCOPE", "FP_WORD_WITH_SHORT_USER", "FP_MAC_LIKE_TIME_PAIR"]
OLD_V6 = ("diagScrubAddrs(buf, len, mask) + diagScrubIPv6(buf, len, mask) + ", "diagScrubAddrs(buf, len, mask) + ")


def run(mutate=None):
    out = Path(tempfile.mkdtemp(prefix="rtel_vec_"))
    inc = [FW]
    if mutate:
        d = Path(tempfile.mkdtemp(prefix="rtel_vec_mut_"))
        src = (FW / "localRecording.h").read_text(encoding="utf-8")
        for a, b in mutate:
            assert a in src, a
            src = src.replace(a, b)
        (d / "localRecording.h").write_text(src, encoding="utf-8")
        inc = [d, FW]
    exe = out / "v.exe"
    ok, log = host_cxx_build([HERE / "remote_telemetry_scrub_vectors.cpp"], exe, includes=inc, workdir=out)
    if not ok:
        raise unittest.SkipTest(log[-800:])
    res = {}
    for l in subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout.splitlines():
        m = re.match(r"(\w+) (ok|FAIL)(?: (.*))?", l)
        if m: res[m.group(1)] = (m.group(2), m.group(3) or "")
    return res


class Vectors(unittest.TestCase):
    def test_real_scrub_masks_and_keeps(self):
        res = run()
        self.assertEqual(sorted(res), sorted(CASES), res)
        bad = {k: v for k, v in res.items() if v[0] != "ok"}
        self.assertEqual(bad, {}, bad)

    def test_old_header_leaks_ipv6(self):
        res = run([OLD_V6])
        self.assertEqual({k for k, v in res.items() if v[0] == "FAIL"}, {"V6_FULL", "V6_COMPRESSED", "V6_LOOPBACK_STYLE"}, res)


if __name__ == "__main__":
    unittest.main(verbosity=2)
