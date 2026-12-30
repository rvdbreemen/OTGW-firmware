#!/usr/bin/env python3
"""Flash a 2.0.0 ESP32-S3 unit over WiFi OTA (ADR-191), keeping its settings.

Order: app first, then filesystem (TASK-1372). The app goes through the safeboot updater
(POST /safeboot, wait for the updater, POST /update); once the new app answers, the
filesystem follows on the main firmware (POST /update?cmd=100&size=<n>; the firmware keeps
settings.ini and its other kept files across the new image). A newer filesystem therefore
never lands on an older running app; the other way round (new app, old filesystem) only
shows the "Flash your littleFS with matching version" warning. The script ends by waiting
until the main firmware answers and reports its version and whether the settings survived.
The filesystem restart is a planned restart, which also confirms the new app (ADR-191).

The device can close the connection without an HTTP response after the filesystem write
(during the remount). The script then does not abort: it polls GET /version.hash until it
shows the new image's githash (the "+<githash>" in the .littlefs.bin name; without one, any
hash other than the one before the write). If the hash does not change within
FS_VERIFY_TIMEOUT it stops with an error.

A new /version.hash does not prove the whole image arrived: it sits in the first blocks, and
an interrupted upload leaves the later blocks of large files old, so they read back short
(seen on .63: v2.js cut at 64 KB of 251 KB, the v2 UI does not start; a clean re-upload
served it whole). After the hash the script therefore stops with an error when
device/info reports fsupdateincomplete (firmware with TASK-1495; an absent field is not
checked) or when GET / (the gzipped web UI, v2.html.gz) returns fewer bytes than its
Content-Length or none at all. Then upload the filesystem again: rerun with --no-app.

--webui (TASK-1640, debugging): build the gzipped web pages from src/OTGW-firmware/data/
(scripts/webui_pages.py, the same inlining as the filesystem build, without minifying)
and upload them to the running unit through /upload, without flashing an image. The
filesystem hash, and so the page ETag, does not change: reload with the cache bypassed.

Usage:
  python scripts/ota_flash.py --host 192.168.88.61 [--app build/...ino.bin] [--fs build/...littlefs.bin]
                              [--password <admin pw>]
  python scripts/ota_flash.py --host 192.168.88.61 --webui [--password <admin pw>]
--no-fs flashes the app only, --no-app the filesystem only.
Exit codes: 0 done and settings unchanged, 2 done but settings changed, 3 the unit answers
only from the safeboot updater (nothing flashed; the recovery steps are printed, TASK-1774),
1 any other error.
Without --app/--fs it picks the newest esp32-combo .ino.bin and .littlefs.bin in build/.
Stdlib only.
"""
import argparse
import base64
import glob
import gzip
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zlib

BOUNDARY = "----otgwota7MA4YWxkTrZu0gW"
FS_VERIFY_TIMEOUT = 120
# ADR-191: a new app confirms itself 30 s after boot (OTGW-firmware.ino, millis() > 30000). A reset
# before that rolls it back to safeboot, so the filesystem write waits until the app has confirmed
# itself (TASK-1774). Counted from the first answer of the new app, which comes after its boot.
APP_CONFIRM_WAIT = 35


def _headers(host, password, extra=None):
    h = {"Origin": f"http://{host}"}
    if password:
        h["Authorization"] = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()
    if extra:
        h.update(extra)
    return h


def _get_json(host, path, timeout=5, password=""):
    req = urllib.request.Request(f"http://{host}{path}", headers=_headers(host, password))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _post(host, path, password, body=b"", ctype=None, timeout=30):
    extra = {"Content-Type": ctype} if ctype else {}
    req = urllib.request.Request(f"http://{host}{path}", data=body, method="POST",
                                 headers=_headers(host, password, extra))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def _multipart(path, field="update", data=None):
    name = os.path.basename(path)
    if data is None:
        with open(path, "rb") as f:
            data = f.read()
    head = (f"--{BOUNDARY}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{name}\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n").encode()
    tail = f"\r\n--{BOUNDARY}--\r\n".encode()
    return head + data + tail, len(data)


def _wait(fn, what, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        time.sleep(2)
    raise SystemExit(f"timeout waiting for {what}")


def _main_up(host):
    d = _get_json(host, "/api/v2/device/info")["device"]
    return d.get("fwversion")


def _safeboot_up(host, password=""):
    # The safeboot updater serves /info; the main firmware does not. With an admin password
    # set the updater asks for it on every route (safeboot/src/main.cpp authorized()).
    req = urllib.request.Request(f"http://{host}/info", headers=_headers(host, password))
    with urllib.request.urlopen(req, timeout=4) as r:
        return r.status == 200 and b"safeboot" in r.read().lower()


# The updater's upload form (safeboot/src/main.cpp) names its file field "firmware" and the page title says
# "OTGW safeboot". The upload route accepts any field name, the script uses the page's own.
SAFEBOOT_FIELD = "firmware"
# TASK-3141: seconds to wait before upload try 1, 2, 3 ...; a try that fails ("Empty reply" on a BLE unit) waits for
# the updater to answer its page again before the next one.
UPLOAD_BACKOFF = (3, 5, 8, 12, 20)


def _safeboot_page_up(host, password=""):
    """The upload page (GET /) is served by the updater: the same server that takes the POST to /update."""
    req = urllib.request.Request(f"http://{host}/", headers=_headers(host, password))
    with urllib.request.urlopen(req, timeout=4) as r:
        return r.status == 200 and b"OTGW safeboot" in r.read()


def _main_alive(host):
    """True when the main firmware answers device/info (the updater serves a redirect to its page there)."""
    try:
        return bool(_main_up(host))
    except Exception:
        return False


def _updater_or_main(host, password, timeout=60):
    """After a failed upload try: poll until the updater serves its page again ("updater") or the main firmware answers
    ("main"); None when neither does within `timeout` seconds. The updater restarts into the new app right after its 200,
    so a cut reply means the app is booting: the page never comes back, and the app needs seconds to answer."""
    t0 = time.time()
    while True:
        if _main_alive(host):
            return "main"
        try:
            if _safeboot_page_up(host, password):
                return "updater"
        except Exception:
            pass
        if time.time() - t0 >= timeout:
            return None
        time.sleep(2)


def _upload_command(host, password, app):
    cmd = ["curl", "-sS", "-m", "300", "-H", f"Origin: http://{host}",
           "-F", f"{SAFEBOOT_FIELD}=@{os.path.abspath(app)};filename={os.path.basename(app)}",
           # TASK-3379: bytes and seconds tell a stall of 5 s or more in the middle (the updater then closes without an
           # answer, "Empty reply") from a try that never got going.
           "-w", " | HTTP %{http_code} sent %{size_upload} B in %{time_total} s", f"http://{host}/update"]
    if password:
        cmd[1:1] = ["-u", f"admin:{password}"]
    return cmd


def _require_main_firmware(host, password):
    """Stop with exit code 3 when only the safeboot updater answers (TASK-1774).

    The safeboot updater (safeboot/src/main.cpp) redirects every path it does not know,
    /api/v2/... included, to its HTML upload page, so a JSON read fails there; with an
    admin password set that page asks for Basic Auth first (401). The main firmware serves
    /api/v2/device/info as JSON without a password. Either failure is checked against the
    updater's own GET /info before reporting.
    """
    try:
        _main_up(host)
        return
    except (ValueError, urllib.error.HTTPError) as e:  # JSONDecodeError is a ValueError
        first = f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else type(e).__name__
    req = urllib.request.Request(f"http://{host}/info", headers=_headers(host, password))
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            info = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code != 401:
            raise
        print(f"unit is probably in safeboot: /api/v2/device/info gave {first} and /info asks for "
              "the admin password (HTTP 401); the main firmware serves device/info without one. "
              "Check --password.")
        raise SystemExit(3)
    if "safeboot" not in info:
        raise SystemExit(f"/api/v2/device/info gave {first} and /info is not the safeboot updater: {info}")
    print(f"unit is in safeboot (updater {info.get('safeboot')}): app_valid="
          f"{str(info.get('app_valid')).lower()} app_rolled_back={str(info.get('app_rolled_back')).lower()}. "
          "The main firmware is not running, so its settings cannot be read or kept by this script.")
    print(f"Recovery: upload a working app to the updater (curl -F {SAFEBOOT_FIELD}=@<app>.ino.bin "
          f"http://{host}/update, with -H 'Origin: http://{host}' and -u admin:<pw> if a password is "
          "set), then once the main firmware answers: ota_flash.py --host "
          f"{host} --no-app --fs <image>.littlefs.bin. Check the settings afterwards: a rollback can "
          "have reset them.")
    raise SystemExit(3)


# ADR-298: the LittleFS partition of each table (a mklittlefs image spans the whole partition). A unit whose table is not
# the one these images are built for must be migrated over USB first; an image written over WiFi into a partition of
# another size does not mount (littlefs checks the block count), and the web files and settings.ini are unreadable.
FS_PARTITION_BY_LAYOUT = {"safeboot": 0xC0000, "safeboot2": 0xB0000, "safeboot3": 0xA0000}
MIB = 1024 * 1024


LAYOUT_MARKER = re.compile(rb"otgw-layout=([a-z0-9]+)")


def app_image_layout(path):
    """The partition table an app image is built for (the otgw-layout= marker), or None for an image without one."""
    if not path:
        return None
    with open(path, "rb") as f:
        m = LAYOUT_MARKER.search(f.read())
    return m.group(1).decode("ascii") if m else None


def unit_layout(d):
    """The unit's table: partition_layout from device/info, else told from LittleFSsize of an older firmware."""
    if d.get("partition_layout"):
        return d["partition_layout"]
    t = d.get("LittleFSsize")
    if isinstance(t, (int, float)) and t > 0:
        for name, part in FS_PARTITION_BY_LAYOUT.items():
            if abs(t * MIB - part) <= 32 * 1024:
                return name
    return None


def check_layout(host, fs, password="", app=None):
    """Refuse before anything is sent when the filesystem image does not fit the unit's partition table.

    Firmware with ADR-298 reports partition_layout and partition_layout_expected in device/info: a unit on another
    table than the firmware expects is refused (the whole run, app and filesystem), and the image size must equal the
    LittleFS partition of the unit's table. An older firmware has neither field: its LittleFSsize (the total bytes
    of the mounted filesystem, in MiB) is compared with the image instead (not verified on a unit: the bench run
    checks what an old firmware reports). Without any of these fields nothing can be told and the run goes on."""
    try:
        d = _get_json(host, "/api/v2/device/info", password=password)["device"]
    except Exception:
        return
    layout, want = d.get("partition_layout"), d.get("partition_layout_expected")
    hint = ("Migrate the unit once over USB first: flash_otgw.bat --migrate --host <ip> (flash_otgw.sh on Linux and "
            "macOS). Over WiFi the new filesystem image would not mount and settings.ini would be unreadable.")
    if layout and want and layout != want:
        raise SystemExit(f"{host} has the '{layout}' partition layout, this firmware needs '{want}'. {hint}")
    want_img = app_image_layout(app)
    have = unit_layout(d)
    if want_img and have and want_img != have:
        raise SystemExit(f"the app image is built for the '{want_img}' partition layout but {host} has '{have}'. {hint}")
    if not fs:
        return
    size = os.path.getsize(fs)
    part = FS_PARTITION_BY_LAYOUT.get(layout) if layout else None
    if part is None and not layout and isinstance(d.get("LittleFSsize"), (int, float)) and d["LittleFSsize"] > 0:
        part = int(round(d["LittleFSsize"] * MIB))
        if abs(size - part) <= 32 * 1024:   # half a 64K step: the totals of the two tables are 64K apart
            part = size
    if part is not None and size != part:
        raise SystemExit(f"the filesystem image is {size} bytes but the LittleFS partition of {host} is about {part} "
                         f"bytes: the image was built for another partition table. {hint}")


def _version_hash(host):
    with urllib.request.urlopen(f"http://{host}/version.hash", timeout=4) as r:
        return r.read().decode("ascii", "replace").strip()


def _image_githash(path):
    m = re.search(r"\+([0-9a-f]{7,40})\.littlefs\.bin$", os.path.basename(path))
    return m.group(1) if m else None


def _app_identity(path):
    """(version, githash) from an app image name like OTGW-firmware-esp32-combo-2.0.0-beta.504+629c6b9.ino.bin, else None."""
    m = re.search(r"-(\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?)\+([0-9a-f]{7,40})\.ino\.bin$", os.path.basename(path))
    return (m.group(1), m.group(2)) if m else None


def _check_running_image(app, running):
    """Success must prove THIS image runs: compare the version (and githash when the unit reports one) with the file name."""
    ident = _app_identity(app)
    if ident is None:
        print("  note: the app file name carries no version+githash, so the running version is not compared with the image")
        return
    want_ver, want_hash = ident
    got_ver, _, got_hash = str(running).partition("+")
    if got_ver != want_ver or (got_hash and not (got_hash.startswith(want_hash) or want_hash.startswith(got_hash))):
        raise SystemExit("the main firmware answers, but it runs %s and the uploaded image is %s+%s: the new image is not "
                         "the one running (rolled back, or the upload did not take)" % (running, want_ver, want_hash))
    print(f"  running version matches the uploaded image ({want_ver}+{want_hash})")


def flash_fs(host, password, fs):
    """Filesystem OTA, then wait until /version.hash shows the new image."""
    want = _image_githash(fs)
    try:
        old = _version_hash(host)
    except Exception:
        old = None
    body, n = _multipart(fs)
    print(f"filesystem OTA: {os.path.basename(fs)} ({n} bytes)")
    try:
        st, out = _post(host, f"/update?cmd=100&size={n}", password, body,
                        f"multipart/form-data; boundary={BOUNDARY}", timeout=180)
        print("  ->", st, f"({len(out)} bytes)")  # the success page is gzipped (TASK-1640)
    except urllib.error.HTTPError:
        raise
    except (http.client.HTTPException, OSError) as e:
        # The write can complete and the device drop the connection while it remounts.
        print(f"  -> no response ({type(e).__name__}: {e}); checking /version.hash")
    time.sleep(5)

    def _new_fs():
        h = _version_hash(host)
        return h if (h == want if want else (h and h != old)) else None

    try:
        h = _wait(_new_fs, "the new filesystem", FS_VERIFY_TIMEOUT)
    except SystemExit:
        raise SystemExit(f"filesystem update not confirmed: /version.hash did not change to "
                         f"{want or 'a new hash'} (was {old})")
    print(f"  filesystem confirmed: /version.hash {old} -> {h}")
    _wait(lambda: _main_up(host), "main firmware after filesystem update", 120)
    _check_fs_complete(host, password)


def _get_raw(host, path, password, timeout=60):
    """GET path as sent (the gzipped pages stay gzipped); returns (body, response headers)."""
    req = urllib.request.Request(f"http://{host}{path}", headers=_headers(host, password))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers


def _check_fs_complete(host, password=""):
    """/version.hash is in the first blocks; the largest file shows whether the rest arrived."""
    try:
        dev = _get_json(host, "/api/v2/device/info")["device"]
    except Exception:
        dev = {}
    if dev.get("fsupdateincomplete") is True:
        raise SystemExit("device reports fsupdateincomplete: the filesystem update did not finish; "
                         "upload the filesystem again")
    for attempt in range(1, 4):
        try:
            body, headers = _get_raw(host, "/", password)
            n = len(body)
            break
        except http.client.IncompleteRead as e:
            got = len(e.partial)
            raise SystemExit(f"/ (v2.html.gz) served short ({got} of {got + (e.expected or 0)} bytes): the "
                             "filesystem image is incomplete; upload the filesystem again")
        except urllib.error.HTTPError as e:
            # the file-serve gate (ADR-147) answers 503 under load: try again
            if attempt == 3:
                raise SystemExit(f"/ (v2.html.gz) could not be checked (HTTP {e.code})")
            time.sleep(3)
    if n == 0:
        raise SystemExit("/ (v2.html.gz) is empty: the filesystem image is incomplete; upload the "
                         "filesystem again")
    # A missing or stale v2.html.gz makes the firmware answer with a plain page (the old
    # v2.html) or with the gzipped FSexplorer recovery page (sendIndex() in FSexplorer.ino).
    # Both can be non-empty and even valid gzip, so require the gzipped UI by its ETag
    # ("<githash>-/v2.html.gz", webSendGzipPage/serveGzipPage) as PR #698 does (TASK-1687),
    # then a gzip body that decompresses.
    encoding = headers.get("Content-Encoding") or ""
    etag = headers.get("ETag") or ""
    if encoding.lower() != "gzip":
        raise SystemExit("/ was not served as v2.html.gz (no Content-Encoding: gzip): the filesystem "
                         "image is incomplete or stale; upload the filesystem again")
    if "-/v2.html.gz" not in etag:
        raise SystemExit(f"/ does not serve the gzipped web UI (ETag {etag or 'missing'}; v2.html.gz is "
                         "missing from the filesystem image): upload the filesystem again")
    try:
        html = gzip.decompress(body)
    # zlib.error is not an OSError: damaged deflate data needs its own catch (TASK-1687).
    except (OSError, EOFError, zlib.error) as e:
        raise SystemExit(f"/ (v2.html.gz) is not valid gzip ({e}): the filesystem image is incomplete; "
                         "upload the filesystem again")
    length = headers.get("Content-Length")
    print(f"  / (v2.html.gz) complete: {n} bytes, {len(html)} bytes unpacked, ETag {etag}"
          + (f" (Content-Length {length})" if length else ""))


# Where each gzipped page is served, to read it back after a --webui push.
WEBUI_ROUTES = {"v2.html.gz": "/", "FSexplorer.html.gz": "/FSexplorer.html"}


def _refuse_power_cut_board(host):
    """Stop before anything is sent to a board that hangs after a software restart (TASK-3709, GitHub #738)."""
    if _get_json(host, "/api/v2/device/info")["device"].get("restart_needs_power_cut") is True:
        raise SystemExit("this board cannot be updated over Wi-Fi: it only comes back after a power cut. Update it over "
                         "USB with flash_otgw. Nothing was sent to the unit")


def push_webui(host, password):
    """Build the gzipped pages from data/ and upload them through /upload (TASK-1640)."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(root, "scripts"))
    import webui_pages
    pages, _ = webui_pages.build_pages(os.path.join(root, "src", "OTGW-firmware", "data"))
    for name, data in pages.items():
        body, n = _multipart(name, field="upload", data=data)
        st, _ = _post(host, "/upload?path=/", password, body, f"multipart/form-data; boundary={BOUNDARY}",
                      timeout=120)
        served, _ = _get_raw(host, WEBUI_ROUTES[name], password)
        if served != data:
            raise SystemExit(f"{name}: uploaded {n} bytes, but {WEBUI_ROUTES[name]} serves {len(served)} "
                             "different bytes")
        print(f"  {name}: {n} bytes uploaded, served at {WEBUI_ROUTES[name]}")
    print("web pages pushed; reload with the cache bypassed (the ETag did not change)")


def flash_app(host, password, app):
    """App OTA through the safeboot updater; returns once the main firmware answers again."""
    print("handover to safeboot")
    _post(host, "/safeboot", password)
    _wait(lambda: _safeboot_up(host, password), "safeboot updater", 120)
    _wait(lambda: _safeboot_page_up(host, password), "safeboot upload page", 60)
    # The safeboot updater runs the synchronous WebServer; a urllib upload of the
    # whole body gets the connection closed without a response, curl's -F upload
    # (as a browser form) goes through.
    print(f"app OTA: {os.path.basename(app)} ({os.path.getsize(app)} bytes)")
    cmd = _upload_command(host, password, app)
    # The updater can answer /info a moment before its upload handler accepts a body, and a try can end with
    # "Empty reply from server" (TASK-3141, seen on a BLE unit): back off and retry, and before each retry wait
    # until the updater answers its page again.
    last_seen = None
    for attempt, pause in enumerate(UPLOAD_BACKOFF, start=1):
        time.sleep(pause)
        r = subprocess.run(cmd, capture_output=True, text=True)
        out = (r.stdout + " " + r.stderr).strip()
        print(f"  -> try {attempt}: {out}")
        if "HTTP 200" in out:
            break
        if "HTTP 401" in out or "HTTP 403" in out:
            # A wrong password (401) or a refused Origin (403) does not get better with a retry.
            raise SystemExit("the safeboot updater refused the upload (%s): check the admin password (--password) and "
                             "that the Origin header names this host. The unit stays in safeboot."
                             % ("HTTP 401" if "HTTP 401" in out else "HTTP 403"))
        # The updater answers 200 and then restarts at once (safeboot/src/main.cpp); when that restart cuts the reply
        # ("Empty reply from server") the new app is booting: the updater page never comes back and the app answers
        # after a few seconds. So wait for EITHER, also after the last try. No second flash when the app answers.
        last_seen = _updater_or_main(host, password)
        if last_seen == "main":
            print("  the main firmware answers after this try: the upload went through (the updater restarts right "
                  "after its 200)")
            break
    else:
        state = ("the updater still answers: the unit stays in safeboot" if last_seen == "updater"
                 else "the updater and the main firmware did not answer")
        raise SystemExit("app upload to safeboot failed after %d tries; %s. Upload by hand: "
                         "curl -F %s=@<app>.ino.bin -H 'Origin: http://%s' http://%s/update (add -u admin:<pw> when a "
                         "password is set)" % (len(UPLOAD_BACKOFF), state, SAFEBOOT_FIELD, host, host))
    time.sleep(5)
    ver = _wait(lambda: _main_up(host), "main firmware after app update", 180)
    print("  app running:", ver)
    _check_running_image(app, ver)
    return time.time()


def newest(pattern):
    files = sorted(glob.glob(pattern), key=os.path.getmtime)
    return files[-1] if files else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", required=True)
    ap.add_argument("--app")
    ap.add_argument("--fs")
    ap.add_argument("--password", default="")
    ap.add_argument("--no-app", action="store_true")
    ap.add_argument("--no-fs", action="store_true")
    ap.add_argument("--webui", action="store_true", help="push the gzipped web pages only (debugging)")
    a = ap.parse_args(argv)
    _require_main_firmware(a.host, a.password)
    if a.webui:
        print("running:", _main_up(a.host))
        push_webui(a.host, a.password)
        return 0
    app = None if a.no_app else (a.app or newest("build/*esp32-combo*.ino.bin"))
    fs = None if a.no_fs else (a.fs or newest("build/*esp32-combo*.littlefs.bin"))
    if not app and not fs:
        raise SystemExit("nothing to flash")
    # Before anything touches the unit: a missing image used to crash after the handover and left the unit in
    # safeboot (09 on .63, 2026-11-14).
    for what, path in (("app", app), ("filesystem", fs)):
        if path and (not os.path.isfile(path) or os.path.getsize(path) == 0):
            raise SystemExit(f"{what} image not found or empty: {path}; nothing was sent to the unit")

    _refuse_power_cut_board(a.host)
    check_layout(a.host, fs, a.password, app)

    # GET /api/v2/settings needs the admin password when one is set (restAPI.ino handleSettings).
    before = _get_json(a.host, "/api/v2/settings", password=a.password)["settings"]
    print("running:", _main_up(a.host))

    app_up_at = flash_app(a.host, a.password, app) if app else None

    if fs and app_up_at is not None:
        left = APP_CONFIRM_WAIT - (time.time() - app_up_at)
        if left > 0:
            print(f"waiting {left:.0f} s until the new app has confirmed itself (ADR-191) before the filesystem write")
            time.sleep(left)
    if fs:
        flash_fs(a.host, a.password, fs)

    ver = _wait(lambda: _main_up(a.host), "main firmware", 180)
    print("running:", ver)
    after = _get_json(a.host, "/api/v2/settings", password=a.password)["settings"]
    diff = sorted(k for k in set(before) | set(after)
                  if before.get(k, {}).get("value") != after.get(k, {}).get("value"))
    print(f"settings: {len(after)} keys, changed: {diff if diff else 'none'}")
    return 0 if not diff else 2


if __name__ == "__main__":
    sys.exit(main())
