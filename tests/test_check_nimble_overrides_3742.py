#!/usr/bin/env python3
"""TASK-3742 part (d), ADR-388: scripts/check_nimble_overrides.py guards the MYNEWT_VAL_* names in include/sdkconfig.h.

The real script runs on the real wrapper and on changed copies of it.
STUB: preprocess(). There is no compiler run here: the macros come from the text of the wrapper under test, on top of the
library defaults for the names the script derives. That the real compiler gives these values is checked by the script
itself after a build, with the compile database.

Run: python tests/test_check_nimble_overrides_3742.py      OTGW_CHECK_SCRIPT=<file> tests another copy of the script.
"""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = Path(os.environ.get("OTGW_CHECK_SCRIPT") or ROOT / "scripts" / "check_nimble_overrides.py")
DEFAULTS = {"MYNEWT_VAL_BLE_ATT_SVR_MAX_PREP_ENTRIES": "64", "MYNEWT_VAL_BLE_GATT_MAX_PROCS": "4"}   # of NimBLE-Arduino 2.5.1
LINES = {name: "#define %s 1\n" % name for name in DEFAULTS}

spec = importlib.util.spec_from_file_location("check_nimble_overrides", SCRIPT)
cno = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cno)


class CheckScript(unittest.TestCase):
    def setUp(self):
        self.wrapper = (ROOT / "include" / "sdkconfig.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        for line in LINES.values():
            self.assertEqual(self.wrapper.count(line), 1, line)

    def run_script(self, wrapper, compiled=None):
        """Exit status and output of the script; `compiled` is the wrapper text the compiler saw, if that is another one."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "include").mkdir()
            (tmp / "fw").mkdir()
            (tmp / "include" / "sdkconfig.h").write_text(wrapper, encoding="utf-8")
            defaults = {cfg: "1" for cfg in cno.DERIVED.values()}
            (tmp / "fw" / "sdkconfig.h").write_text("".join("#define %s %s\n" % kv for kv in defaults.items()), encoding="utf-8")
            db = [{"directory": str(tmp), "file": ".pio/libdeps/esp32-combo/NimBLE-Arduino/" + tu,
                   "arguments": ["gcc", "-Iinclude", "-Ifw", "-c", tu]} for tu in cno.DEFAULT_TUS]
            (tmp / "db.json").write_text(json.dumps(db), encoding="utf-8")

            def preprocess(entry, out_file):
                macros = {**defaults, **DEFAULTS,
                          **cno.parse_defines(wrapper if compiled is None else compiled, strip_comments=True)}
                macros.update({myn: cfg for myn, cfg in cno.DERIVED.items()})
                Path(out_file).write_text("".join("#define %s %s\n" % kv for kv in macros.items()), encoding="utf-8")
                return True, ""

            out = io.StringIO()
            argv = ["x", "--env", "esp32-combo", "--no-map", "--db", str(tmp / "db.json"),
                    "--overrides", str(tmp / "include" / "sdkconfig.h")]
            with mock.patch.object(cno, "preprocess", preprocess), mock.patch.object(sys, "argv", argv), \
                    contextlib.redirect_stdout(out):
                return cno.main(), out.getvalue()

    def refused(self, wrapper, text, **kw):
        rc, out = self.run_script(wrapper, **kw)
        self.assertEqual(rc, 1, out)
        self.assertIn(text, out)

    def test_our_wrapper_passes(self):
        rc, out = self.run_script(self.wrapper)
        self.assertEqual(rc, 0, out)

    def test_a_missing_value_is_refused(self):
        for name, line in LINES.items():
            self.refused(self.wrapper.replace(line, ""), "sets %s to nothing; ADR-388 says 1" % name)

    def test_another_value_is_refused(self):
        for name, line in LINES.items():
            self.refused(self.wrapper.replace(line, line.replace(" 1\n", " 8\n")), "sets %s to 8; ADR-388 says 1" % name)

    def test_a_name_outside_the_list_is_refused(self):
        self.refused(self.wrapper + "#define MYNEWT_VAL_BLE_L2CAP_MAX_CHANS 1\n", "wrapper defines MYNEWT_VAL_BLE_L2CAP_MAX_CHANS")

    def test_a_value_that_does_not_reach_the_compiler_is_refused(self):
        for name, line in LINES.items():
            rc, out = self.run_script(self.wrapper, compiled=self.wrapper.replace(line, ""))
            self.assertEqual(rc, 1, out)
            self.assertRegex(out, r"FAIL %s .*expected=1 +actual=%s\n" % (name, DEFAULTS[name]))


if __name__ == "__main__":
    unittest.main(verbosity=1)
