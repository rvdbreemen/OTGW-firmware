"""flash_esp.py prints the partition-table refusal on stdout as well as stderr (TASK-3145).

Seen 2026-11-27 on the ADR-298 guard test: the refusal text went to stderr only, after the stdout header, so a log that
captured stdout alone (or a merged log that lost the unbuffered stderr order) ended at the header with exit 1 and no
reason. The tool is run by the bench-tester only; this test calls flash_device() on the host, never esptool, never a port.
"""
import contextlib
import importlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def load():
    sys.modules.pop("flash_esp", None)
    return importlib.import_module("flash_esp")


class RefusalOnStdout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fe = load()

    def run_refusal(self, artifacts):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(self.fe.subprocess, "run") as run:
            ok = self.fe.flash_device("esp32", "COM1", artifacts)
        run.assert_not_called()                      # nothing is written, no esptool
        self.assertFalse(ok)
        return out.getvalue(), err.getvalue()

    def test_refusal_text_is_on_stdout_after_the_header(self):
        out, _ = self.run_refusal({"firmware": Path(__file__)})
        self.assertIn("Refusing to write the firmware or filesystem image without a partition table", out)
        self.assertLess(out.index("Flashing"), out.index("Refusing"))

    def test_refusal_text_stays_on_stderr(self):
        _, err = self.run_refusal({"firmware": Path(__file__)})
        self.assertIn("Refusing to write the firmware or filesystem image without a partition table", err)

    def test_partition_table_only_refusal_is_on_stdout_too(self):
        out, err = self.run_refusal({"partitions": Path(__file__)})
        self.assertIn("Refusing to write a partition table without both", out)
        self.assertIn("Refusing to write a partition table without both", err)

    def test_wording_names_the_one_time_migration_like_flash_otgw(self):
        out, _ = self.run_refusal({"filesystem": Path(__file__)})
        self.assertIn("--migrate", out)

    def test_merged_log_ends_with_the_reason(self):
        # one stream for both, as 2>&1 into a file: the last non-empty line is the refusal, not the header
        both = io.StringIO()
        with contextlib.redirect_stdout(both), contextlib.redirect_stderr(both), \
                mock.patch.object(self.fe.subprocess, "run"):
            self.fe.flash_device("esp32", "COM1", {"firmware": Path(__file__)})
        last = [l for l in both.getvalue().splitlines() if l.strip()][-1]
        self.assertIn("Refusing", last)


if __name__ == "__main__":
    unittest.main()
