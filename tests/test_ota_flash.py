"""TASK-1372: ota_flash.py flashes the app first, then the filesystem (OtaFlashOrder).
TASK-1494: ota_flash.py must survive a dropped response after the filesystem write.

A fake device (http.server on 127.0.0.1) accepts the filesystem POST, flips
/version.hash to the new image's githash and closes the connection without a
response, as bench .63 did on 2026-10-30. The script under test is the real
scripts/ota_flash.py (imported, main() called), filesystem step only (--no-app).

Run: python tests/test_ota_flash.py
"""
import gzip
import http.server
import importlib.util
import io
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.environ.get("OTGW_OTA_FLASH_PY", os.path.join(REPO, "scripts", "ota_flash.py"))

# The page at / as the device serves it: a real gzip stream (ota_flash gunzips it).
PAGE_GZ = gzip.compress(random.Random(1).randbytes(49000), mtime=0)
PAGE_LEN = len(PAGE_GZ)
OLD_HASH = "aaaaaaa"
NEW_HASH = "c00c5f0"


def load_script():
    spec = importlib.util.spec_from_file_location("ota_flash_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.time.sleep = lambda s: None  # no real waiting; _wait still bounds on time.time()
    return mod


class FakeDevice(http.server.BaseHTTPRequestHandler):
    # Class attributes set per test: whether the POST answers, whether the write lands.
    respond = False
    write_lands = True
    fs_hash = OLD_HASH
    # TASK-1497: how the page at / (v2.html.gz) comes back ("whole", "short": Content-Length
    # PAGE_LEN but the connection closes after 16384 bytes, as on .63, "empty") and the
    # device/info flag (None = the field is absent, as on firmware before TASK-1495).
    page = "whole"
    fs_incomplete = None
    dev_extra = {}   # ADR-298: extra device/info fields (partition_layout, LittleFSsize ...)
    events = []  # TASK-1372: order of the OTA steps the device saw
    in_safeboot = False   # TASK-3141: after POST /safeboot the page at / is the updater's, until the app upload
    # TASK-1640: --webui. Pages the device received through /upload (file name -> bytes);
    # tamper makes it serve something else than it stored.
    uploads = {}
    tamper = False

    def log_message(self, *args):
        pass

    def _send(self, body, ctype="application/json"):
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/version.hash":
            self._send(type(self).fs_hash + "\n", "text/plain")
        elif self.path == "/info":
            self._send("safeboot updater", "text/plain")
        elif self.path == "/api/v2/settings":
            self._send(json.dumps({"settings": {"hostname": {"value": "otgw"}}}))
        elif self.path == "/api/v2/device/info":
            dev = {"fwversion": "2.0.0-alpha.542"}
            if type(self).fs_incomplete is not None:
                dev["fsupdateincomplete"] = type(self).fs_incomplete
            dev.update(type(self).dev_extra)
            self._send(json.dumps({"device": dev}))
        elif self.path == "/" and type(self).in_safeboot:
            self._send("<html><head><title>OTGW safeboot</title></head><body><form></form></body></html>", "text/html")
        elif self.path == "/" and not type(self).uploads:
            mode = type(self).page
            if mode == "busy_once":  # the file-serve gate answers 503 once, then serves it
                type(self).page = "whole"
                self.send_error(503)
                return
            # TASK-1687 (PR #698 head 7bcae1b97): "fsexplorer" is the gzipped recovery page the
            # firmware serves at / when v2.html.gz is missing, "corrupt" a v2.html.gz whose gzip
            # trailer (CRC and size) is damaged, "noetag" a valid v2.html.gz without its ETag.
            body = {"whole": PAGE_GZ, "short": PAGE_GZ, "empty": b"", "plain": b"<html>old v2.html</html>",
                    "badgzip": b"x" * 5000, "fsexplorer": gzip.compress(b"<html>FSexplorer</html>", mtime=0),
                    "corrupt": PAGE_GZ[:-8] + bytes(8), "noetag": PAGE_GZ,
                    "deflate": PAGE_GZ[:10] + b"\xff" * 40 + PAGE_GZ[50:]}[mode]
            sent = 16384 if mode == "short" else len(body)
            name = "FSexplorer.html.gz" if mode == "fsexplorer" else "v2.html.gz"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            if mode != "plain":  # "plain": the pre-gzip v2.html fallback, no Content-Encoding
                self.send_header("Content-Encoding", "gzip")
            if mode not in ("plain", "noetag"):  # as webSendGzipPage(): "<githash>-/<file>"
                self.send_header("ETag", f'"{type(self).fs_hash}-/{name}"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body[:sent])
            self.close_connection = True
        elif self.path in ("/", "/FSexplorer.html") and type(self).uploads:
            name = "v2.html.gz" if self.path == "/" else "FSexplorer.html.gz"
            data = type(self).uploads.get(name, b"")
            if type(self).tamper:
                data = data[:-1] + b"!"
            self.send_response(200)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        if self.path == "/upload?path=/":
            m = re.search(rb'filename="([^"]+)"\r\nContent-Type: [^\r]*\r\n\r\n(.*)\r\n--[^\r]*--\r\n$', body, re.S)
            type(self).uploads[m.group(1).decode()] = m.group(2)
            self._send("OK", "text/plain")
            return
        if self.path == "/safeboot":
            type(self).in_safeboot = True
            type(self).events.append("safeboot")
            self._send("OK", "text/plain")
            return
        type(self).events.append("fs")
        if type(self).write_lands:
            type(self).fs_hash = NEW_HASH
        if type(self).respond:
            self._send("OK", "text/plain")
        else:
            self.close_connection = True  # drop: no status line, socket closed


class OtaFlashDroppedResponse(unittest.TestCase):
    def setUp(self):
        FakeDevice.respond = False
        FakeDevice.write_lands = True
        FakeDevice.fs_hash = OLD_HASH
        FakeDevice.page = "whole"
        FakeDevice.fs_incomplete = None
        FakeDevice.dev_extra = {}
        FakeDevice.events = []
        FakeDevice.in_safeboot = False
        FakeDevice.uploads = {}
        FakeDevice.tamper = False
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeDevice)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.host = f"127.0.0.1:{self.srv.server_address[1]}"
        self.tmp = tempfile.TemporaryDirectory()
        self.fs = os.path.join(self.tmp.name,
                               f"OTGW-firmware-esp32-combo-2.0.0-alpha.542+{NEW_HASH}.littlefs.bin")
        with open(self.fs, "wb") as f:
            f.write(b"\xff" * 4096)
        self.mod = load_script()
        if hasattr(self.mod, "FS_VERIFY_TIMEOUT"):
            self.mod.FS_VERIFY_TIMEOUT = 2

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def set_fs_size(self, n):
        with open(self.fs, "wb") as f:
            f.write(b"\xff" * n)

    # ADR-298: the unit's partition table decides whether a filesystem image may go over WiFi.
    def test_a_unit_on_another_table_than_the_firmware_expects_is_refused_before_any_write(self):
        FakeDevice.dev_extra = {"partition_layout": "safeboot", "partition_layout_expected": "safeboot3"}
        self.set_fs_size(0xA0000)
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("--migrate", str(cm.exception.code))
        self.assertEqual(FakeDevice.events, [], "something was sent to the unit")

    def test_an_image_of_another_size_than_the_partition_of_the_unit_is_refused(self):
        FakeDevice.dev_extra = {"partition_layout": "safeboot", "partition_layout_expected": "safeboot"}
        self.set_fs_size(0xA0000)
        with self.assertRaises(SystemExit):
            self.run_main()
        self.assertEqual(FakeDevice.events, [])

    def test_an_old_firmware_without_the_layout_fields_is_checked_by_its_filesystem_size(self):
        FakeDevice.dev_extra = {"LittleFSsize": 0.75}   # 768K
        self.set_fs_size(0xA0000)                       # the image of the 640K table
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("another partition table", str(cm.exception.code))
        self.assertEqual(FakeDevice.events, [])

    def test_a_board_that_needs_a_power_cut_is_refused_before_any_write(self):   # TASK-3709
        FakeDevice.dev_extra = {"restart_needs_power_cut": True}
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("over USB", str(cm.exception.code))
        self.assertEqual(FakeDevice.events, [], "something was sent to the unit")
        for extra in ({"restart_needs_power_cut": False}, {}):   # another board, older firmware
            FakeDevice.dev_extra = extra
            self.mod._refuse_power_cut_board(self.host)

    def test_a_matching_image_goes_through(self):
        FakeDevice.dev_extra = {"partition_layout": "safeboot3", "partition_layout_expected": "safeboot3"}
        self.set_fs_size(0xA0000)
        rc, out = self.run_main()
        self.assertEqual(rc, 0, out)
        self.assertEqual(FakeDevice.events, ["fs"])

    def test_a_firmware_that_reports_nothing_about_its_table_is_not_blocked(self):
        rc, out = self.run_main()   # the 4 KB image of the other tests, no layout fields, no LittleFSsize
        self.assertEqual(rc, 0, out)

    def set_app(self, marker):
        self.app = os.path.join(self.tmp.name, f"OTGW-firmware-esp32-combo-2.0.0-alpha.542+{NEW_HASH}.ino.bin")
        with open(self.app, "wb") as f:
            f.write(b"\xe9" + b"OTGW-firmware " + (marker or b"") + b"\x00" * 64)

    def run_with_app(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.mod.main(["--host", self.host, "--app", self.app, "--no-fs"])
        return out.getvalue()

    # ADR-298 review F1: the image being sent says which table it is built for.
    def test_an_app_image_for_another_table_than_the_unit_has_is_refused(self):
        FakeDevice.dev_extra = {"partition_layout": "safeboot", "partition_layout_expected": "safeboot"}
        self.set_app(b"otgw-layout=safeboot3")
        with self.assertRaises(SystemExit) as cm:
            self.run_with_app()
        self.assertIn("built for the 'safeboot3'", str(cm.exception.code))
        self.assertEqual(FakeDevice.events, [])

    def test_an_app_image_for_the_new_table_on_an_old_firmware_is_refused_by_its_filesystem_size(self):
        FakeDevice.dev_extra = {"LittleFSsize": 0.75}   # an old app: no partition_layout, 768K filesystem
        self.set_app(b"otgw-layout=safeboot3")
        with self.assertRaises(SystemExit):
            self.run_with_app()
        self.assertEqual(FakeDevice.events, [])

    def test_an_app_image_without_a_marker_is_not_blocked_by_the_layout_check(self):
        FakeDevice.dev_extra = {"partition_layout": "safeboot", "partition_layout_expected": "safeboot"}
        self.set_app(None)
        self.assertIsNone(self.mod.app_image_layout(self.app))
        self.mod.check_layout(self.host, None, "", self.app)   # no exception

    def run_main(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = self.mod.main(["--host", self.host, "--fs", self.fs, "--no-app"]) \
                if self.mod.main.__code__.co_argcount else self._legacy_main()
        return rc, out.getvalue()

    def _legacy_main(self):
        sys.argv = ["ota_flash.py", "--host", self.host, "--fs", self.fs, "--no-app"]
        return self.mod.main()

    def test_dropped_response_continues_when_new_hash_is_served(self):
        rc, out = self.run_main()
        self.assertEqual(rc, 0, out)
        self.assertIn(f"/version.hash {OLD_HASH} -> {NEW_HASH}", out)

    def test_dropped_response_without_new_hash_fails_clearly(self):
        FakeDevice.write_lands = False
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("filesystem update not confirmed", str(cm.exception.code))
        
    def test_normal_response_still_checks_the_hash(self):
        FakeDevice.respond = True
        rc, out = self.run_main()
        self.assertEqual(rc, 0, out)
        self.assertIn(f"filesystem confirmed: /version.hash {OLD_HASH} -> {NEW_HASH}", out)

    def test_githash_is_taken_from_the_image_name(self):
        if not hasattr(self.mod, "_image_githash"):
            self.fail("ota_flash.py has no _image_githash()")
        self.assertEqual(self.mod._image_githash(self.fs), NEW_HASH)
        self.assertIsNone(self.mod._image_githash("my.littlefs.bin"))

    # TASK-1497: a new /version.hash is not proof that the whole image arrived.
    def test_short_page_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.page = "short"
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        msg = str(cm.exception.code)
        self.assertIn(f"/ (v2.html.gz) served short (16384 of {PAGE_LEN} bytes)", msg)

    def test_empty_page_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.page = "empty"
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("/ (v2.html.gz) is empty", str(cm.exception.code))

    # A missing or stale v2.html.gz: the device answers / with the plain old page.
    def test_plain_page_without_gzip_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.page = "plain"
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("no Content-Encoding: gzip", str(cm.exception.code))

    def test_corrupt_gzip_page_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.page = "badgzip"
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("not valid gzip", str(cm.exception.code))

    # TASK-1687 (PR #698 head 7bcae1b97): a gzipped, decodable answer on / is not enough.
    # With v2.html.gz missing the firmware serves the gzipped FSexplorer recovery page at /
    # (FSexplorer.ino sendIndex()); only the ETag names the file that was served.
    def test_fsexplorer_fallback_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.page = "fsexplorer"
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("does not serve the gzipped web UI", str(cm.exception.code))
        self.assertIn("FSexplorer.html.gz", str(cm.exception.code))

    def test_page_without_etag_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.page = "noetag"
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("does not serve the gzipped web UI", str(cm.exception.code))

    # PR #698's corrupt-page case: the gzip trailer (CRC32 and size) is damaged.
    def test_corrupt_gzip_trailer_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.page = "corrupt"
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("is not valid gzip", str(cm.exception.code))

    # Kept from dev on purpose (Robert 2026-11-07): damaged deflate data raises zlib.error,
    # which is not an OSError, so the check must catch it to stop with a clear message.
    def test_damaged_deflate_data_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.page = "deflate"
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("is not valid gzip", str(cm.exception.code))

    def test_device_flag_stops_with_an_error(self):
        FakeDevice.respond = True
        FakeDevice.fs_incomplete = True
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("fsupdateincomplete", str(cm.exception.code))

    def test_busy_page_is_retried(self):
        FakeDevice.respond = True
        FakeDevice.page = "busy_once"
        rc, out = self.run_main()
        self.assertEqual(rc, 0, out)
        self.assertIn(f"/ (v2.html.gz) complete: {PAGE_LEN} bytes", out)

    def test_whole_page_and_clear_flag_continue(self):
        FakeDevice.respond = True
        FakeDevice.fs_incomplete = False
        rc, out = self.run_main()
        self.assertEqual(rc, 0, out)
        self.assertIn(f"/ (v2.html.gz) complete: {PAGE_LEN} bytes", out)

    # TASK-1640: --webui pushes the gzipped pages through /upload and reads them back.
    def _run_webui(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = self.mod.main(["--host", self.host, "--webui"])
        return rc, out.getvalue()

    def test_webui_uploads_both_pages_and_verifies_them(self):
        rc, out = self._run_webui()
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(FakeDevice.uploads), ["FSexplorer.html.gz", "v2.html.gz"])
        for data in FakeDevice.uploads.values():
            self.assertIn(b"<style>", gzip.decompress(data))
        self.assertEqual(FakeDevice.events, [])

    def test_webui_fails_when_the_device_serves_other_bytes(self):
        FakeDevice.tamper = True
        with self.assertRaises(SystemExit) as cm:
            self._run_webui()
        self.assertIn("serves", str(cm.exception.code))

    # TASK-1372: the app goes first, so a newer filesystem never lands on an older app.
    def _run_both(self, extra=()):
        app = os.path.join(self.tmp.name, "OTGW-firmware-esp32-combo-2.0.0-alpha.542+c00c5f0.ino.bin")
        with open(app, "wb") as f:
            f.write(bytes(1024))

        class Done:
            returncode = 0
            stdout = " | HTTP 200"
            stderr = ""

        def fake_run(cmd, **kw):
            FakeDevice.events.append("app")
            FakeDevice.in_safeboot = False   # the new app runs after the upload
            return Done()

        # mod.subprocess is the global module: restore it, or later test modules get the fake.
        self.addCleanup(setattr, self.mod.subprocess, "run", self.mod.subprocess.run)
        self.mod.subprocess.run = fake_run
        FakeDevice.respond = True
        out = io.StringIO()
        with redirect_stdout(out):
            rc = self.mod.main(["--host", self.host, "--fs", self.fs, "--app", app, *extra])
        return rc, out.getvalue()

    def test_app_is_flashed_before_the_filesystem(self):
        rc, out = self._run_both()
        self.assertEqual(rc, 0, out)
        self.assertEqual(FakeDevice.events, ["safeboot", "app", "fs"], out)

    # TASK-1774 (C): the new app confirms itself 30 s after boot (ADR-191); a reset during a
    # filesystem write before that rolls it back to safeboot. The script must wait between the
    # app coming up and the filesystem POST.
    def test_filesystem_waits_until_the_new_app_confirmed_itself(self):
        def record_sleep(s):
            FakeDevice.events.append(("sleep", s))
        self.mod.time.sleep = record_sleep
        rc, out = self._run_both()
        self.assertEqual(rc, 0, out)
        ev = FakeDevice.events
        between = ev[ev.index("app") + 1:ev.index("fs")]
        waited = sum(s for e, s in (x for x in between if isinstance(x, tuple)))
        self.assertGreaterEqual(waited, 30, f"slept {waited} s between app and fs: {ev}")

    # 09 on .63, 2026-11-14: an --app path that no longer existed crashed after the safeboot handover and left
    # the unit in safeboot. The script must refuse before it sends anything.
    def test_missing_app_image_is_refused_before_the_handover(self):
        missing = os.path.join(self.tmp.name, "gone.ino.bin")
        with self.assertRaises(SystemExit) as cm:
            with redirect_stdout(io.StringIO()):
                self.mod.main(["--host", self.host, "--app", missing, "--no-fs"])
        self.assertIn("app image not found", str(cm.exception.code))
        self.assertEqual(FakeDevice.events, [], "nothing may reach the unit")

    def test_no_fs_flashes_the_app_only(self):
        rc, out = self._run_both(["--no-fs"])
        self.assertEqual(rc, 0, out)
        self.assertEqual(FakeDevice.events, ["safeboot", "app"], out)

    def test_no_app_flashes_the_filesystem_only(self):
        rc, out = self._run_both(["--no-app"])
        self.assertEqual(rc, 0, out)
        self.assertEqual(FakeDevice.events, ["fs"], out)


class SafebootOnlyDevice(http.server.BaseHTTPRequestHandler):
    """TASK-1774: a unit that answers only from the safeboot updater (safeboot/src/main.cpp).

    Routes as the real updater: GET / and GET /update serve the HTML upload page, GET /info
    the JSON status, and every other path (so /api/v2/settings and /api/v2/device/info)
    gets a 302 to / (onNotFound), which urllib follows to the HTML page. With an admin
    password set, every route asks for Basic Auth first (authorized()).
    """
    rolled_back = True
    password = ""
    posts = []
    gets = []   # TASK-3141: the paths asked, in order
    page_title = "OTGW safeboot"   # the updater page's <title> (safeboot/src/main.cpp)

    def log_message(self, *args):
        pass

    def _authorized(self):
        pw = type(self).password
        if not pw:
            return True
        want = "Basic " + __import__("base64").b64encode(f"admin:{pw}".encode()).decode()
        if self.headers.get("Authorization") == want:
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Login Required"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def _send(self, code, body, ctype):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        type(self).gets.append(self.path)
        if self.path in ("/", "/update"):
            if self._authorized():
                note = "The firmware failed to start and was rolled back." if type(self).rolled_back else ""
                self._send(200, f"<!DOCTYPE html><html><head><title>{type(self).page_title}</title></head>"
                                f"<body>{note}<form></form></body></html>", "text/html")
        elif self.path == "/info":
            if self._authorized():
                rb = "true" if type(self).rolled_back else "false"
                self._send(200, '{"safeboot":"1.2.0","hostname":"otgw","ip":"127.0.0.1","ap_mode":false,'
                                f'"app_valid":false,"app_rolled_back":{rb},"auth":false,"heap":200000}}',
                           "application/json")
        else:
            self.send_response(302)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        self.rfile.read(n)
        type(self).posts.append(self.path)
        self.send_response(302)
        self.send_header("Location", "/")
        self.send_header("Content-Length", "0")
        self.end_headers()


class OtaFlashUnitInSafeboot(unittest.TestCase):
    """TASK-1774 AC4: a unit that answers only from safeboot is reported as such.

    Before the fix main() died in _get_json() with a JSONDecodeError traceback (the 302
    leads to the HTML page), or with an HTTPError 401 when a password is set.
    """

    def setUp(self):
        SafebootOnlyDevice.rolled_back = True
        SafebootOnlyDevice.password = ""
        SafebootOnlyDevice.posts = []
        SafebootOnlyDevice.gets = []
        SafebootOnlyDevice.page_title = "OTGW safeboot"
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SafebootOnlyDevice)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.host = f"127.0.0.1:{self.srv.server_address[1]}"
        self.tmp = tempfile.TemporaryDirectory()
        self.fs = os.path.join(self.tmp.name,
                               f"OTGW-firmware-esp32-combo-2.0.0-alpha.542+{NEW_HASH}.littlefs.bin")
        with open(self.fs, "wb") as f:
            f.write(b"\xff" * 4096)
        self.mod = load_script()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def _run(self, *extra):
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                rc = self.mod.main(["--host", self.host, "--fs", self.fs, "--no-app", *extra])
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue()

    def _assert_safeboot_report(self, rc, out):
        self.assertEqual(rc, 3, out)
        self.assertIn("unit is in safeboot", out)
        self.assertIn("app_rolled_back=true", out)
        self.assertIn("--no-app --fs", out)  # the recovery hint names the second step
        self.assertEqual(SafebootOnlyDevice.posts, [], "nothing may be flashed")

    def test_safeboot_unit_is_reported_not_a_traceback(self):
        rc, out = self._run()
        self._assert_safeboot_report(rc, out)

    def test_safeboot_unit_with_password_is_reported(self):
        SafebootOnlyDevice.password = "s3cret"
        rc, out = self._run("--password", "s3cret")
        self._assert_safeboot_report(rc, out)

    def test_safeboot_unit_with_wrong_password_says_auth_failed(self):
        SafebootOnlyDevice.password = "s3cret"
        rc, out = self._run("--password", "wrong")
        self.assertEqual(rc, 3, out)
        self.assertIn("probably in safeboot", out)
        self.assertIn("401", out)
        self.assertEqual(SafebootOnlyDevice.posts, [], "nothing may be flashed")

    # TASK-1774: flash_app() waits for the updater's /info after POST /safeboot. With a
    # password set the updater answers 401 without credentials, so the old script polled
    # until "timeout waiting for safeboot updater" and never uploaded the app.
    def test_app_ota_waits_for_safeboot_with_password(self):
        SafebootOnlyDevice.password = "s3cret"
        app = os.path.join(self.tmp.name, "OTGW-firmware-esp32-combo-2.0.0-alpha.542+c00c5f0.ino.bin")
        with open(app, "wb") as f:
            f.write(bytes(1024))
        uploads = []

        class Done:
            returncode = 0
            stdout = " | HTTP 200"
            stderr = ""

        def fake_run(cmd, **kw):
            uploads.append(cmd)
            return Done()

        self.addCleanup(setattr, self.mod.subprocess, "run", self.mod.subprocess.run)
        self.mod.subprocess.run = fake_run
        orig_wait = self.mod._wait
        self.mod._wait = lambda fn, what, timeout: orig_wait(fn, what, 2)  # keep the old timeout short
        self.mod._main_up = lambda host: "2.0.0-alpha.542"  # the new app answers after the upload
        out = io.StringIO()
        with redirect_stdout(out):
            self.mod.flash_app(self.host, "s3cret", app)
        self.assertEqual(SafebootOnlyDevice.posts, ["/safeboot"], out.getvalue())
        self.assertEqual(len(uploads), 1, out.getvalue())
        self.assertIn("app running: 2.0.0-alpha.542", out.getvalue())

    # TASK-3141: seen on a BLE unit (beta.479/480), the first upload tries after the handover end in curl (52)
    # "Empty reply from server". The script waits for the updater's upload page, backs off between tries, waits for
    # the page again before every retry and names the form field of the page ("firmware") in the upload and the hint.
    def _app(self, name="OTGW-firmware-esp32-combo-2.0.0-alpha.542+c00c5f0.ino.bin"):
        app = os.path.join(self.tmp.name, name)
        with open(app, "wb") as f:
            f.write(bytes(1024))
        return app

    def _flash_with_curl_results(self, results, password="", up_after=None, silent_polls=0, polls=None, page_gone=False,
                                 running="2.0.0-alpha.542", app_name=None):
        """Run flash_app() with a fake curl that answers `results` in turn; returns (commands, sleeps, output, error).

        The main firmware answers device/info once a try said HTTP 200, or from try `up_after` on (the updater sent its
        200 and restarted, the reply was cut)."""
        SafebootOnlyDevice.password = password
        cmds, sleeps = [], []
        state = {"up": False}

        class Res:
            returncode = 0
            stderr = ""

            def __init__(self, text):
                self.stdout = text

        def fake_run(cmd, **kw):
            cmds.append(cmd)
            text = results[min(len(cmds), len(results)) - 1]
            if page_gone:   # the updater restarted into the new app: its page is gone from now on
                SafebootOnlyDevice.page_title = "not the updater any more"
            if "HTTP 200" in text or (up_after and len(cmds) >= up_after):
                state["up"] = True
            return Res(text)

        def main_up(host):
            if polls is not None:
                polls["n"] += 1
            if not state["up"] or (polls is not None and polls["n"] <= silent_polls):
                raise OSError("the updater serves no device/info")
            return running

        self.addCleanup(setattr, self.mod.subprocess, "run", self.mod.subprocess.run)
        self.addCleanup(setattr, self.mod.time, "sleep", self.mod.time.sleep)
        self.mod.subprocess.run = fake_run
        self.mod.time.sleep = lambda s: sleeps.append(s)
        orig_wait = self.mod._wait
        self.mod._wait = lambda fn, what, timeout: orig_wait(fn, what, 2)
        self.mod._main_up = main_up
        out, err = io.StringIO(), None
        with redirect_stdout(out):
            try:
                self.mod.flash_app(self.host, password, self._app(app_name) if app_name else self._app())
            except SystemExit as e:
                err = str(e.code)
        return cmds, sleeps, out.getvalue(), err

    def test_upload_retries_with_backoff_after_empty_replies(self):
        empty = "curl: (52) Empty reply from server | HTTP 000"
        cmds, sleeps, out, err = self._flash_with_curl_results([empty, empty, " | HTTP 200"])
        self.assertIsNone(err, out)
        self.assertEqual(len(cmds), 3, out)
        self.assertEqual(sleeps[:3], list(self.mod.UPLOAD_BACKOFF[:3]), "the pause grows with every try")
        self.assertLess(sleeps[0], sleeps[1])
        self.assertIn("app running: 2.0.0-alpha.542", out)

    def test_upload_waits_for_the_updater_page_before_every_retry(self):
        SafebootOnlyDevice.gets = []
        empty = "curl: (52) Empty reply from server | HTTP 000"
        cmds, _s, out, err = self._flash_with_curl_results([empty, empty, " | HTTP 200"])
        self.assertIsNone(err, out)
        # POST /safeboot is answered with a 302 to / (urllib follows it); after the /info poll the script asks the page
        # once before the first try and once after each of the two failed tries
        after = SafebootOnlyDevice.gets[SafebootOnlyDevice.gets.index("/info"):]
        self.assertEqual(after.count("/"), 3, SafebootOnlyDevice.gets)

    def test_upload_uses_the_form_field_of_the_safeboot_page_and_the_origin_header(self):
        cmds, _s, out, err = self._flash_with_curl_results([" | HTTP 200"], password="s3cret")
        self.assertIsNone(err, out)
        form = cmds[0][cmds[0].index("-F") + 1]
        self.assertTrue(form.startswith("firmware=@"), form)
        self.assertIn(f"Origin: http://{self.host}", cmds[0])
        self.assertIn("admin:s3cret", cmds[0])

    @unittest.skipUnless(shutil.which("curl"), "curl not found")
    def test_a_failed_try_says_how_much_was_sent_and_how_long_it_took(self):
        # TASK-3379: the real curl against a server that reads the upload and closes without an answer, as the updater does
        # after 5 s without data. The bytes and the time tell a stall in the middle from a connection that never started.
        srv = socket.create_server(("127.0.0.1", 0))

        def serve():
            c, _ = srv.accept()
            with c:
                c.settimeout(10)
                got = b""
                while not got.endswith(b"--\r\n"):
                    got += c.recv(65536)
                c.shutdown(socket.SHUT_WR)
                c.recv(1)
        t = threading.Thread(target=serve, daemon=True)
        t.start()
        try:
            cmd = self.mod._upload_command("127.0.0.1:%d" % srv.getsockname()[1], "", self._app())
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            t.join(10)
        finally:
            srv.close()
        self.assertEqual(r.returncode, 52, r.stderr)   # Empty reply from server
        m = re.search(r"HTTP 000 sent (\d+) B in (\d+\.\d+) s", r.stdout)
        self.assertIsNotNone(m, r.stdout)
        self.assertGreater(int(m.group(1)), 1024)

    def test_when_every_try_fails_the_message_names_the_manual_recovery_with_the_page_field(self):
        empty = "curl: (52) Empty reply from server | HTTP 000"
        cmds, sleeps, out, err = self._flash_with_curl_results([empty])
        self.assertEqual(len(cmds), len(self.mod.UPLOAD_BACKOFF))
        self.assertIn("stays in safeboot", err)
        self.assertIn("-F firmware=@", err)
        self.assertIn(f"Origin: http://{self.host}", err)

    # Architect read of TASK-3141: the updater answers 200 and restarts at once; when the restart cuts that reply curl says
    # "Empty reply" but the new app is already booting. That is a success, not a reason to wait for the updater page.
    def test_an_empty_reply_with_the_main_firmware_answering_is_a_success_not_a_retry(self):
        empty = "curl: (52) Empty reply from server | HTTP 000"
        cmds, sleeps, out, err = self._flash_with_curl_results([empty], up_after=1)
        self.assertIsNone(err, out)
        self.assertEqual(len(cmds), 1, "no second upload (no double flash)")
        self.assertIn("the upload went through", out)
        self.assertIn("app running: 2.0.0-alpha.542", out)

    def test_the_app_that_answers_only_after_some_silence_is_still_a_success(self):
        # The updater restarted into the new app: its page never comes back and the app needs a few polls to answer.
        polls = {"n": 0}
        empty = "curl: (52) Empty reply from server | HTTP 000"
        cmds, sleeps, out, err = self._flash_with_curl_results([empty], up_after=1, silent_polls=2, polls=polls,
                                                               page_gone=True)
        self.assertIsNone(err, out)
        self.assertEqual(len(cmds), 1, "no second upload")
        self.assertGreaterEqual(polls["n"], 3, "the first polls found nothing")
        self.assertIn("the upload went through", out)

    # Architect/coordinator: "the main firmware answers" proves A firmware runs, not THIS one.
    def test_success_with_the_old_version_running_fails_with_both_values(self):
        SafebootOnlyDevice.password = ""
        cmds, sleeps, out, err = self._flash_with_curl_results([" | HTTP 200"], running="2.0.0-alpha.541+deadbee")
        self.assertIsNotNone(err, out)
        self.assertIn("2.0.0-alpha.541+deadbee", err)
        self.assertIn("2.0.0-alpha.542+c00c5f0", err)

    def test_a_running_version_equal_to_the_image_is_reported_as_a_match(self):
        cmds, sleeps, out, err = self._flash_with_curl_results([" | HTTP 200"], running="2.0.0-alpha.542+c00c5f0")
        self.assertIsNone(err, out)
        self.assertIn("matches the uploaded image", out)

    def test_another_githash_with_the_same_version_fails(self):
        cmds, sleeps, out, err = self._flash_with_curl_results([" | HTTP 200"], running="2.0.0-alpha.542+0123456")
        self.assertIsNotNone(err, out)
        self.assertIn("0123456", err)

    def test_a_file_name_without_a_version_skips_the_compare_with_a_note(self):
        cmds, sleeps, out, err = self._flash_with_curl_results([" | HTTP 200"], app_name="custom.ino.bin")
        self.assertIsNone(err, out)
        self.assertIn("not compared with the image", out)

    def test_the_final_message_does_not_claim_safeboot_when_nothing_answers(self):
        # every try fails and neither the updater page nor the main firmware answers any more
        empty = "curl: (52) Empty reply from server | HTTP 000"
        orig = self.mod._updater_or_main
        self.mod._updater_or_main = lambda host, password, timeout=60: None
        self.addCleanup(setattr, self.mod, "_updater_or_main", orig)
        cmds, sleeps, out, err = self._flash_with_curl_results([empty], page_gone=True)
        self.assertIn("did not answer", err)
        self.assertNotIn("stays in safeboot", err)

    def test_a_real_server_error_is_still_retried_and_reported(self):
        cmds, sleeps, out, err = self._flash_with_curl_results([" | HTTP 500"])
        self.assertEqual(len(cmds), len(self.mod.UPLOAD_BACKOFF))
        self.assertIn("stays in safeboot", err)

    def test_a_wrong_password_or_origin_stops_at_once_with_that_cause(self):
        for code in ("401", "403"):
            cmds, sleeps, out, err = self._flash_with_curl_results([f" | HTTP {code}"])
            self.assertEqual(len(cmds), 1, f"HTTP {code} is not retried")
            self.assertIn(f"HTTP {code}", err)
            self.assertIn("password", err)
            self.assertIn("Origin", err)

    def test_the_updater_page_check_needs_the_safeboot_title(self):
        self.assertTrue(self.mod._safeboot_page_up(self.host))
        SafebootOnlyDevice.page_title = "Something else"
        self.addCleanup(setattr, SafebootOnlyDevice, "page_title", "OTGW safeboot")
        self.assertFalse(self.mod._safeboot_page_up(self.host))

    def test_the_recovery_hint_of_a_unit_in_safeboot_uses_the_page_field(self):
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            self.mod.main(["--host", self.host, "--fs", self.fs])
        self.assertIn("curl -F firmware=@<app>.ino.bin", out.getvalue())
        self.assertIn("Origin: http://", out.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
