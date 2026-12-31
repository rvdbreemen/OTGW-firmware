"""TASK-3866: flash_esp.py flashes a release that has only a merged-full image, and says first what is lost.

A 2.x release has one loose image, *-merged-full.bin. main() looked for "firmware" and "merged" only, in four places
(--download, --build and both menu choices), so it downloaded the image and stopped with "No esp32 firmware found in
release". The image is written from 0x0 and holds FF in the NVS area, so it also clears the WiFi login; the script said
in a comment that a normal flash keeps it, and told the user nothing.

The real main() runs here. Replaced: the release answer and the download (no network), the build, the port search and
subprocess.run, so esptool is never started and no unit is written.
Old-vs-fix: OTGW_FLASH_ESP=<old flash_esp.py> python tests/test_flash_esp_download_3866.py
"""
import contextlib
import hashlib
import importlib.util
import io
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
SCRIPT = Path(os.environ.get("OTGW_FLASH_ESP", REPO / "flash_esp.py"))
STEM = "OTGW-firmware-esp32-combo-2.0.0-beta.895+ede7828"
FULL = STEM + "-merged-full.bin"
FW = STEM + "-merged.bin"
LOST_BOTH = "The WiFi login and all settings of the gateway will be lost."
LOST_WIFI = "The WiFi login of the gateway will be lost; the settings stay."
LOST_SETTINGS = "The settings of the gateway will be lost; the WiFi login stays."


def load():
    spec = importlib.util.spec_from_file_location("flash_esp_under_test", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Run(unittest.TestCase):
    def setUp(self):
        self.fe = load()
        t = tempfile.TemporaryDirectory(prefix="flash3866_")
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        self.build = self.tmp / "build"
        self.build.mkdir()

    def go(self, *argv, assets=(), menu=()):
        """Run main(); returns exit code, stdout + stderr in one stream, and the esptool write commands."""
        fe, writes, out = self.fe, [], io.StringIO()
        files = {n: b"image " + n.encode() for n in assets}
        files["SHA256SUMS"] = "".join("%s  %s\n" % (hashlib.sha256(d).hexdigest(), n) for n, d in files.items()).encode()
        release = {"tag_name": "v2.0.0-beta.895", "name": "test release",
                   "assets": [{"name": n, "size": len(d), "browser_download_url": n} for n, d in files.items()]}

        def run(cmd, **kw):
            if isinstance(cmd, str):   # platform.machine() asks "ver" through subprocess when WMI does not answer: no esptool
                raise OSError("no shell in this test")
            if "read_mac" in cmd:   # TASK-3708: --erase names the board first; this reads, it writes nothing
                return mock.Mock(returncode=0, stdout="MAC: 02:00:00:00:00:01\n", stderr="")
            out.write("ESPTOOL\n")
            writes.append([str(c) for c in cmd])
            return mock.Mock(returncode=0, stdout="esptool v5.0", stderr="")

        dl = self.tmp / "dl"
        dl.mkdir(exist_ok=True)
        with mock.patch.object(fe, "get_latest_release_info", lambda: release), \
                mock.patch.object(fe.urllib.request, "urlretrieve", lambda url, p: Path(p).write_bytes(files[url])), \
                mock.patch.object(fe.tempfile, "mkdtemp", lambda **k: str(dl)), \
                mock.patch.object(fe, "check_esptool", lambda: True), \
                mock.patch.object(fe, "esptool_subcmd", lambda n: n), \
                mock.patch.object(fe, "build_firmware", lambda: True), \
                mock.patch.object(fe, "PIO_BUILD_DIR", self.tmp / "none"), \
                mock.patch.object(fe.config, "BUILD_DIR", self.build), \
                mock.patch.object(fe.subprocess, "run", run), \
                mock.patch.object(sys, "stdin", mock.Mock(isatty=lambda: True)), \
                mock.patch("builtins.input", mock.Mock(side_effect=list(menu))), \
                mock.patch.object(sys, "argv", ["flash_esp.py", "--port", "COM_TEST", *argv]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            with self.assertRaises(SystemExit) as e:
                fe.main()
        return e.exception.code, out.getvalue(), writes

    def wrote(self, result, name):
        code, text, writes = result
        self.assertEqual(code, 0, text)
        self.assertEqual(len(writes), 1, text)
        self.assertEqual(writes[0][-2], "0x0")
        self.assertEqual(Path(writes[0][-1]).name, name)

    def stopped(self, result, message):
        code, text, writes = result
        self.assertEqual((code, writes), (1, []), text)
        self.assertIn(message, text)


class MergedFullOnly(Run):
    def test_download(self):
        self.wrote(self.go("--board", "esp32", "--download", "--yes", assets=[FULL, STEM + ".elf"]), FULL)

    def test_build(self):
        (self.build / FULL).write_bytes(b"x")
        self.wrote(self.go("--board", "esp32", "--build", "--yes"), FULL)

    def test_menu_download(self):
        self.wrote(self.go("--board", "esp32", assets=[FULL], menu=["2", "RESET", "y"]), FULL)

    def test_menu_build(self):
        (self.build / FULL).write_bytes(b"x")
        self.wrote(self.go("--board", "esp32", menu=["2", "RESET", "y"]), FULL)


class NothingToFlash(Run):
    def test_download(self):
        r = self.go("--board", "esp32", "--download", "--yes", assets=[STEM + ".elf", "OTGW-firmware-1.7.11.ino.bin"])
        self.stopped(r, "No esp32 firmware found in release")

    def test_build(self):
        self.stopped(self.go("--board", "esp32", "--build", "--yes"), "Build succeeded but no firmware binary found")

    def test_menu_download(self):
        self.stopped(self.go("--board", "esp32", assets=[STEM + ".elf"], menu=["2"]), "No esp32 firmware found in release")

    def test_menu_build(self):
        self.stopped(self.go("--board", "esp32", menu=["1"]), "Build succeeded but no firmware binary found")

    def test_a_filesystem_alone_is_no_firmware(self):
        self.stopped(self.go("--board", "esp32", "--download", "--yes", assets=[STEM + ".littlefs.bin"]),
                     "No esp32 firmware found in release")


class SaysWhatIsLost(Run):
    def lost(self, result, want):
        text = result[1]
        self.assertEqual([t for t in (LOST_BOTH, LOST_WIFI, LOST_SETTINGS) if t in text], [want] if want else [], text)
        if want:
            self.assertLess(text.index(want), text.index("ESPTOOL"), "said before anything is written")

    def test_merged_full_with_yes(self):
        self.lost(self.go("--board", "esp32", "--download", "--yes", assets=[FULL]), LOST_BOTH)

    def test_merged_full_before_the_question(self):
        fe = self.fe
        with mock.patch.object(fe, "flash_device") as flash:
            _, text, _ = self.go("--board", "esp32", assets=[FULL], menu=["2", "RESET", "n"])
        flash.assert_not_called()
        self.assertIn(LOST_BOTH, text)

    def test_the_image_without_a_filesystem_clears_the_login_only(self):
        self.lost(self.go("--board", "esp32", "--download", "--yes", assets=[FW]), LOST_WIFI)

    def test_both_images_writes_the_full_one(self):
        r = self.go("--board", "esp32", "--download", "--yes", assets=[FW, FULL])
        self.wrote(r, FULL)
        self.lost(r, LOST_BOTH)

    def test_a_filesystem_image_replaces_the_settings_only(self):
        r = self.go("--board", "esp8266", "--download", "--yes",
                    assets=["OTGW-esp8266-1.ino.bin", "OTGW-esp8266-1.littlefs.bin"])
        self.lost(r, LOST_SETTINGS)

    def test_firmware_alone_on_an_esp8266_loses_nothing(self):
        self.lost(self.go("--board", "esp8266", "--download", "--yes", assets=["OTGW-esp8266-1.ino.bin"]), None)

    def test_erase_loses_both(self):
        r = self.go("--board", "esp8266", "--download", "--yes", "--erase", assets=["OTGW-esp8266-1.ino.bin"])
        self.lost(r, LOST_BOTH)


class Texts(unittest.TestCase):
    def test_the_old_promise_is_gone(self):
        src = SCRIPT.read_text(encoding="utf-8")
        self.assertNotRegex(re.sub(r"\n\s*#", "", src), r"normal flash PRESERVES NVS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
