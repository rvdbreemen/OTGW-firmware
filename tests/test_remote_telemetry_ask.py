#!/usr/bin/env python3
"""TASK-3092 (ADR-299): when the gateway asks the user about remote telemetry.

Compiles the REAL block between "askNow begin" and "askNow end" of src/OTGW-firmware/RemoteTelemetryPolicy.h (the rest of
that header uses a GCC builtin that MSVC does not know, so the block is cut out like tests/test_remote_telemetry_id.py
does) and checks the decision table of ADR-299:

  A1  never set, board with PSRAM                          -> ask
  A2  never set, board without PSRAM                       -> never ask
  A3  on                                                   -> no
  A4  off by a No in the dialog (offsrc prompt)            -> no, in any release
  A5  off in Settings, same release                        -> no
  A6  off in Settings, a different release (up or down)    -> yes, once per release string
  A7  off with no recorded source (older firmware)         -> no (ADR-299 open question 1: A = treat as a No)
  A8  off in Settings on a board without PSRAM             -> never
  R1  releaseId("2.0.0", "beta.433") is "2.0.0-beta.433", a stable ("2.0.0", "") is "2.0.0", never a githash or build
      number, always NUL terminated and cut at 23 characters
Red on the header before this change: the block does not exist. Mutants (each must turn a row red): the PSRAM check
removed, offsrc ignored, the release compare removed, the never-set rule removed, the release compare reduced to its first
character.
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

HEADER = Path(os.environ.get("OTGW_POLICY_H") or HERE.parent / "src" / "OTGW-firmware" / "RemoteTelemetryPolicy.h")   # OTGW_POLICY_H: red run on another copy

MAIN = r"""
int main() {
  const char *cur = "2.0.0-beta.433", *old = "2.0.0-beta.430";
  struct Row { const char *tag; bool psram; uint8_t optin, offsrc; const char *offrel; } rows[] = {
    {"A1", true,  rtel::OPTIN_NEVER, rtel::OFFSRC_NONE, ""},
    {"A2", false, rtel::OPTIN_NEVER, rtel::OFFSRC_NONE, ""},
    {"A3", true,  rtel::OPTIN_ON,    rtel::OFFSRC_NONE, ""},
    {"A4a", true, rtel::OPTIN_OFF,   rtel::OFFSRC_PROMPT, old},
    {"A4b", true, rtel::OPTIN_OFF,   rtel::OFFSRC_PROMPT, cur},
    {"A5", true,  rtel::OPTIN_OFF,   rtel::OFFSRC_SETTINGS, cur},
    {"A6a", true, rtel::OPTIN_OFF,   rtel::OFFSRC_SETTINGS, old},
    {"A6b", true, rtel::OPTIN_OFF,   rtel::OFFSRC_SETTINGS, "2.0.0-beta.999"},
    {"A6c", true, rtel::OPTIN_OFF,   rtel::OFFSRC_SETTINGS, "2.0.0"},
    {"A7", true,  rtel::OPTIN_OFF,   rtel::OFFSRC_NONE, ""},
    {"A8", false, rtel::OPTIN_OFF,   rtel::OFFSRC_SETTINGS, old},
  };
  for (const Row &r : rows) printf("%s %d\n", r.tag, (int)rtel::askNow(r.psram, r.optin, r.offsrc, r.offrel, cur));
  char b[rtel::RELEASE_ID_MAX];
  rtel::releaseId(b, "2.0.0", "beta.433"); printf("R1a %s\n", b);
  rtel::releaseId(b, "2.0.0", "");         printf("R1b %s\n", b);
  rtel::releaseId(b, "2.0.0", nullptr);    printf("R1c %s\n", b);
  rtel::releaseId(b, "2.0.0", "beta.1234567890123456789012345"); printf("R1d %zu %s\n", strlen(b), b);
  return 0;
}
"""

WANT = {"A1": "1", "A2": "0", "A3": "0", "A4a": "0", "A4b": "0", "A5": "0", "A6a": "1", "A6b": "1", "A6c": "1", "A7": "0",
        "A8": "0"}


def block():
    text = HEADER.read_text(encoding="utf-8").replace("\r\n", "\n")
    a = text.find("// ---- askNow begin")
    b = text.find("// ---- askNow end ----")
    if a < 0 or b < 0:
        return None
    return text[a:b]


def run(code, tag):
    src = ("#include <cstddef>\n#include <cstdint>\n#include <cstdio>\n#include <cstring>\nnamespace rtel {\n" + code +
           "}\n" + MAIN)
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp) / f"ask_{tag}.cpp"
        cpp.write_text(src, encoding="utf-8")
        exe = compile_cpp(cpp, Path(tmp) / (f"ask_{tag}.exe" if os.name == "nt" else f"ask_{tag}"))
        if exe is None:
            return None
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    return {ln.split(" ", 1)[0]: ln.split(" ", 1)[1] for ln in out.splitlines()}


def table_ok(res):
    return all(res.get(k) == v for k, v in WANT.items()) and res.get("R1a") == "2.0.0-beta.433" and \
        res.get("R1b") == "2.0.0" and res.get("R1c") == "2.0.0" and res["R1d"].split(" ")[0] == "23"


class AskNow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = block()
        cls.res = run(cls.code, "real") if cls.code else None

    def need(self):
        self.assertIsNotNone(self.code, "RemoteTelemetryPolicy.h has no askNow block")
        if self.res is None:
            self.skipTest("no host C++ compiler")

    def test_decision_table(self):
        self.need()
        for k, v in WANT.items():
            self.assertEqual(self.res[k], v, k)

    def test_release_id_is_version_without_build_suffix(self):
        self.need()
        self.assertEqual(self.res["R1a"], "2.0.0-beta.433")
        self.assertEqual(self.res["R1b"], "2.0.0")
        self.assertEqual(self.res["R1c"], "2.0.0")
        self.assertNotIn("+", self.res["R1a"])

    def test_release_id_is_cut_and_terminated(self):
        self.need()
        n, text = self.res["R1d"].split(" ", 1)
        self.assertEqual(n, "23")
        self.assertEqual(len(text), 23)

    def mutant(self, name, old, new):
        self.need()
        self.assertIn(old, self.code, f"mutant {name}: pattern not found")
        res = run(self.code.replace(old, new, 1), name)
        self.assertFalse(table_ok(res), f"mutant {name} still passes")

    def test_mutant_psram_check_removed(self):
        self.mutant("psram", "if (!psram) return false;", "")

    def test_mutant_offsrc_ignored(self):
        self.mutant("offsrc", "offsrc != OFFSRC_SETTINGS", "false")

    def test_mutant_release_compare_removed(self):
        self.mutant("cmp", "return !releaseEq(offrel ? offrel : \"\", current ? current : \"\");", "return false;")

    def test_mutant_never_set_rule_removed(self):
        self.mutant("never", "if (optin == OPTIN_NEVER) return true;", "")

    def test_mutant_release_compare_first_char_only(self):
        self.mutant("first", "while (*a && *a == *b) { a++; b++; }", "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
