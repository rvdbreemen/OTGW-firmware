#!/usr/bin/env python3
"""TASK-2984 host harness: the redaction of the local recording (ADR-268), compiled from the REAL header.

    python test/host/test_local_recording_redaction.py

src/OTGW-firmware/localRecording.h is included as is (no copy of its logic). The remote telemetry recorder
calls diagRedactSetting() and diagRedactBody() before a setting or a body enters its ring; ADR-268 keeps that
redaction as a Must because the download is open. The cases are the redaction checks of the retired ADR-213
harness (test_diag_recorder.cpp F10).

Each run also builds three broken copies of the header (in the generated include directory only); each must
fail exactly its cases and pass the rest, so the cases can go red:
  no-pass-word      "pass" removed from the secret words   -> S1, S2, B1, B2
  no-body-in-value  a setting value is not body-redacted    -> P1, P2
  no-location       the 0.1 degree location rounding is off -> S8-S12
Compiler: MSVC through vswhere. Exit: 0 PASS, 1 FAIL, 2 error.
"""
import re
import subprocess
import sys

from test_ot_reserved_range import GEN, HERE, REPO, find_vcvars

HEADER = REPO / "src" / "OTGW-firmware" / "localRecording.h"
MUTANTS = [
    ("no-pass-word", '{ "pass", "key", "token"', '{ "key", "token"', ["B1", "B2"]),   # TASK-3010: S1/S2 are text, so set/empty anyway
    ("no-strict-values", "  if (!diagIsPlainValue(value)) {", "  if (false) {", ["S14", "S17", "P1", "P2", "A4"]),
    ("no-location", "if (diagNameIsLocation(field, fl) && value) {", "if (false && value) {",
     ["S8", "S9", "S10", "S11", "L1"]),   # TASK-3010: S12 (text) is "set" by the strict rule too
    ("no-addr-scrub", "      if (mask) memset(buf + i, '*', end - i);", "      (void)mask;", ["A1", "A2", "A6", "B4"]),
    ("no-addr-in-body", "  diagScrubAddrs(buf, len, true);   // TASK-2937", "  (void)0;   // TASK-2937", ["B4"]),
    ("no-word-scrub", "      if (mask) memset(buf + i, '*', wl);", "      (void)mask;", ["W1", "W3"]),
    ("no-email-scrub", "    if (mask) memset(buf + s, '*', e - s);", "    (void)mask;", ["B4", "E1"]),
    # telemetry privacy review 2026-11-27
    ("no-hostname-scrub", "    if (j == n) return true;", "    if (j == n) return false;", ["H1", "H2", "H4"]),
    ("no-topic-location", "  if (diagTopicIsLocation(topic)) diagRoundLocationPad(val, len);",
     "  (void)topic; (void)val; (void)len;", ["M1", "M2", "M4"]),
    ("no-body-location", "const bool isLocation = !isSecret && diagNameIsLocation(buf + ks, ke - ks);",
     "const bool isLocation = false;", ["B5", "B6"]),
    ("net-ip-leaks", "  return kind == 0 ? 0u : value;", "  return value;", ["N1"]),
    ("no-bare-hex", "      if (mask) memset(buf + i, '*', n);", "      (void)mask;", ["X1", "X2"]),
]


def build_and_run(label, inc_dir, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    exe = out_dir / "test_local_recording_redaction.exe"
    if exe.exists():
        exe.unlink()
    bat = out_dir / "_compile.bat"
    fwd = str(out_dir).replace("\\", "/")
    bat.write_text("@echo off\r\n"
                   f"call \"{find_vcvars()}\" >nul 2>nul\r\n"
                   f"cl /nologo /EHsc /W3 /std:c++17 /utf-8 /D_CRT_SECURE_NO_WARNINGS "
                   f"/Fo:\"{fwd}/\" /Fe:\"{exe}\" \"{HERE / 'test_local_recording_redaction.cpp'}\" /I\"{inc_dir}\"\r\n",
                   encoding="ascii")
    c = subprocess.run(["cmd.exe", "/c", str(bat)], capture_output=True, text=True, errors="replace")
    if c.returncode != 0 or not exe.exists():
        print(c.stdout[-4000:], c.stderr[-2000:])
        print(f"COMPILATION FAILED ({label})")
        sys.exit(2)
    r = subprocess.run([str(exe)], capture_output=True, text=True, errors="replace")
    print(f"== {label} ==")
    print(r.stdout, end="")
    return r.returncode, dict(re.findall(r"^CASE (\S+) (pass|FAIL)\b", r.stdout, re.M))


def main():
    base = GEN / "local_recording_redaction"
    rc, cases = build_and_run("REAL header (working tree)", HEADER.parent, base / "real")
    checks = [("REAL passes every case (51)", rc == 0 and len(cases) == 51 and all(v == "pass" for v in cases.values()))]
    text = HEADER.read_text(encoding="utf-8")
    for name, old, new, red in MUTANTS:
        if text.count(old) != 1:
            print(f"MUTANT {name}: pattern must match exactly once, got {text.count(old)}: {old}")
            return 2
        inc = base / ("mutant_inc_" + name)
        inc.mkdir(parents=True, exist_ok=True)
        (inc / HEADER.name).write_text(text.replace(old, new), encoding="utf-8", newline="")
        mrc, mcases = build_and_run(f"MUTANT {name}", inc, base / ("mutant_" + name))
        failed = sorted(k for k, v in mcases.items() if v == "FAIL")
        checks.append((f"MUTANT {name} fails exactly {','.join(red)} (failed: {','.join(failed) or 'none'})",
                       mrc == 1 and failed == sorted(red) and len(mcases) == 51))
    print("== real-vs-mutant verdict ==")
    for what, ok in checks:
        print(f"  {what}: {'yes' if ok else 'NO'}")
    ok = all(ok for _, ok in checks)
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
