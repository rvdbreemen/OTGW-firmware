#!/usr/bin/env python3
"""otgw_capture.py finds the vendored paho wheel next to itself, not only in vendor/ (Robert, 2026-12-10: the capture tools are loose
assets of every beta).

The flash zip keeps the wheel in vendor/ next to the script. The loose release assets are flat: the script, the launchers,
sat_log_to_csv.py and the wheel in one folder. Measured on beta.584 with python -I -S (no site-packages) and only 127.0.0.1:
without vendor/ the capture printed "MQTT capture disabled: ModuleNotFoundError: No module named 'paho'"; with the zip layout it
printed "MQTT capture started: paho-mqtt".

Each case copies the real scripts/otgw_capture.py and the real wheel into an empty folder and runs load_paho() there under
python -I -S, so an installed paho cannot mask a missing wheel:

  1. flat folder (script and wheel side by side)       -> paho is imported from that wheel
  2. vendor/ next to the script (the flash zip)        -> still works
  3. both, the flat file is an unusable decoy           -> vendor/ wins
  4. neither                                            -> ModuleNotFoundError, never a silent success
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"
WHEEL = SCRIPTS / "vendor" / "paho_mqtt-2.1.0-py3-none-any.whl"

PROBE = (
    "import sys; sys.path.insert(0, sys.argv[1]); import otgw_capture as oc; m = oc.load_paho(); "
    "print('LOADED', m.__name__, sys.path[0])"
)


class LoadPaho(unittest.TestCase):
    def folder(self):
        d = Path(tempfile.mkdtemp(prefix="paho-next-to-script-"))
        self.addCleanup(shutil.rmtree, d, True)
        shutil.copy2(SCRIPTS / "otgw_capture.py", d / "otgw_capture.py")
        return d

    def probe(self, d):
        p = subprocess.run([sys.executable, "-I", "-S", "-c", PROBE, str(d)], capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout + p.stderr

    def test_the_wheel_in_the_repo_is_the_one_the_script_names(self):
        import re
        name = re.search(r'^PAHO_WHEEL = "([^"]+)"', (SCRIPTS / "otgw_capture.py").read_text(encoding="utf-8"), re.M).group(1)
        self.assertEqual(WHEEL.name, name)
        self.assertTrue(WHEEL.is_file())

    def test_flat_folder_with_the_wheel_next_to_the_script(self):
        d = self.folder()
        shutil.copy2(WHEEL, d / WHEEL.name)
        rc, out = self.probe(d)
        self.assertEqual(rc, 0, out)
        self.assertIn("LOADED paho.mqtt.client", out)
        self.assertIn(WHEEL.name, out)
        self.assertNotIn("vendor", out)

    def test_vendor_folder_next_to_the_script_still_works(self):
        d = self.folder()
        (d / "vendor").mkdir()
        shutil.copy2(WHEEL, d / "vendor" / WHEEL.name)
        rc, out = self.probe(d)
        self.assertEqual(rc, 0, out)
        self.assertIn("LOADED paho.mqtt.client", out)
        self.assertIn("vendor", out)

    def test_vendor_wins_when_both_exist(self):
        d = self.folder()
        (d / "vendor").mkdir()
        shutil.copy2(WHEEL, d / "vendor" / WHEEL.name)
        (d / WHEEL.name).write_bytes(b"not a wheel")            # a decoy next to the script
        rc, out = self.probe(d)
        self.assertEqual(rc, 0, out)
        self.assertIn("vendor", out)

    def test_without_a_wheel_the_import_fails_loudly(self):
        d = self.folder()
        rc, out = self.probe(d)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("ModuleNotFoundError", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
