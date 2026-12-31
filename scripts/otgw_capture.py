#!/usr/bin/env python3
"""OTGW diagnostic capture: telnet debug, MQTT, browser devtools, crash log and
HTTP probes, merged into one transcript file (ADR-202, TASK-1475). A raw
OpenTherm frame recorder writes otframes.log and otgw_simulation.log next to it
(TASK-1503).

This is the one implementation behind the launchers capture-mqtt-debug.bat
(Windows), capture-mqtt-debug.sh (Linux/macOS) and capture-mqtt-debug-macos.sh.
Standard library only, Python 3.9+. MQTT uses paho-mqtt, imported straight from
the vendored wheel in vendor/ next to this file; without it the MQTT stream is
skipped and every other source still runs.

Long runs (TASK-1523): --long-run (or any --duration above 2 hours) writes one segment per
wall-clock hour and packs every finished hour into hours/YYYYMMDD-HH.zip, plus index.csv.

Run with --help for the options. Both spellings work: --device / -DeviceHost.
"""

import argparse
import base64
import csv
import ctypes
import json
import os
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import queue
import threading
import time
import urllib.error
import urllib.request
import zipfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAHO_WHEEL = "paho_mqtt-2.1.0-py3-none-any.whl"
PAHO_WHEEL_SHA256 = "6db9ba9b34ed5bc6b6e3812718c7e06e2fd7444540df2455d2c51bd58808feee"

SECTION_RULE = "=" * 60
TRANSCRIPT_SECTIONS = (
    ("SUMMARY (summary.txt)", "summary.txt"),
    ("TOOL ERRORS (error.txt)", "error.txt"),
    ("OTGW TELNET DEBUG (telnet.log)", "telnet.log"),
    ("MQTT BROKER STREAM (mqtt.log)", "mqtt.log"),
    ("BROWSER DEVTOOLS (browser.log)", "browser.log"),
    ("DEVICE CRASH LOG (crashlog.log)", "crashlog.log"),
    ("HTTP PROBES (curl-probes.log)", "curl-probes.log"),
)
ERROR_SECTIONS = (
    ("SCRIPT / CAPTURE ERRORS (script.error.log)", "script.error.log"),
    ("MQTT STDERR (mqtt.stderr.log)", "mqtt.stderr.log"),
    ("BROWSER STDERR (browser.stderr.log)", "browser.stderr.log"),
)
INTERMEDIATE_FILES = (
    "summary.txt", "telnet.log", "mqtt.log", "mqtt.stderr.log", "browser.log",
    "browser.stderr.log", "crashlog.log", "curl-probes.log", "script.error.log",
    "error.txt", ".stop", "gaps.log",
)
# Long-run transcript (TASK-1523): short on purpose. The data lives in hours/*.zip.
HOURLY_SECTIONS = (
    ("SUMMARY (summary.txt)", "summary.txt"),
    ("TOOL ERRORS (error.txt)", "error.txt"),
    ("GAP MARKERS (gaps.log)", "gaps.log"),
    ("HOUR INDEX (index.csv)", "index.csv"),
    ("HTTP PROBES (curl-probes.log)", "curl-probes.log"),
)
PROBE_PATHS = (
    "/", "/index.html", "/FSexplorer.html", "/api/v2/health", "/api/v2/device/info",
    "/api/v2/device/time", "/api/v2/flash/status", "/api/v2/sat/status",
)
# TASK-1396: these probe bodies are kept whole (up to the cap), so fields such as
# hd_min_free_heap / hd_min_max_block in device/info reach the transcript.
PROBE_FULL_BODY = {"/api/v2/health", "/api/v2/device/info"}
PROBE_FULL_BODY_CAP = 8192
PROBE_SNIPPET = 200

REDACT_PATTERNS = (
    re.compile(r"(?i)((?:password|passwd|mqttpasswd|mqtt_password|mqtpassword|token|secret|api[_-]?key)\s*[:=]\s*)('([^']*)'|\"([^\"]*)\"|[^,\s}]+)"),
    re.compile(r"(?i)((?:-P|--password)\s+)(\S+)"),
)

SIMULATOR_LABELS = {"SensorSim", "OTGW-Sim"}
# High-volume traces stay off unless asked for (TASK-1523/1521: key 8 'SATtrace' adds ~10 lines/s in SAT simulation).
HIGH_VOLUME_LABELS = {"SATtrace"}
DEBUG_TOGGLE = re.compile(
    r"(?:^|\s)(?P<key>\S)\s+"
    r"(?P<label>[A-Za-z][A-Za-z0-9 /]*?)\s*"
    r"\[(?P<state>[01])\]",
    re.MULTILINE,
)
BANNER_FOOTER = re.compile(r"Press 'h' for command menu|\bOTGW-Sim\b", re.MULTILINE)
REBOOT_MARKER = re.compile(r"ESP\.restart\(\)")
SETUP_FINISHED = "Setup finished!"
UPTIME = re.compile(r"(\d+)\(d\)-(\d+):(\d+)\(H:m\)")

# TASK-1503: raw OpenTherm frame recorder. Source: the device's /ws (the OT log
# WebSocket of the web UI), which is on by default on PIC and OT-Direct boards.
FRAMES_LOG = "otframes.log"
SIM_LOG = "otgw_simulation.log"
FRAMES_HEADER = ("# OTGW raw frame log (TASK-1503). Columns, tab separated: "
                 "host_time (receive time on this computer, ISO-8601, ms, local time with UTC offset) | "
                 "device_time (HH:MM:SS.uuuuuu, device local time as printed in its OT log; the device logs a "
                 "frame one frame late, so both times belong to the NEXT frame's arrival: the difference "
                 "between consecutive lines is the frame gap, shifted by one frame) | "
                 "source letter (T B R A E) | 8 hex digits. Lines starting with # are notes (connects, disconnects).")
# One line of the device OT log: "HH:MM:SS.uuuuuu <direction label> <L><8 hex> <id> ..." (OTGW-Core.ino processOT()).
OT_LOG_LINE = re.compile(
    r"^(\d{2}:\d{2}:\d{2}\.\d{6}) (?:Boiler|Thermostat|Request Boiler|Answer Thermostat|Parity Error|Unknown)\s+"
    r"([A-Z])([0-9A-F]{8})\s+\d+(?:\s|$)")
WS_RECONNECT_MIN = 3.0
WS_RECONNECT_MAX = 30.0

KEEPALIVE_IDLE = 10
KEEPALIVE_INTERVAL = 5
KEEPALIVE_COUNT = 3

# TASK-1523: long-run mode.
LONG_RUN_AUTO_SECONDS = 2 * 3600          # --duration above this switches to hourly segments
SNAPSHOT_SECONDS_DEFAULT = 300
SNAPSHOT_TIMEOUT = 10
SNAPSHOT_BODY_CAP = 262144
SNAPSHOT_PATHS = ("/api/v2/device/info", "/api/v2/sat?detail=full")
SNAPSHOTS_LOG = "snapshots.log"
SNAPSHOTS_HEADER = ("# OTGW device snapshots (TASK-1523). Columns, tab separated: host_time (ISO-8601, ms, local time) | "
                    "request path | HTTP status or ERROR | body on one line (secrets redacted) or the error text.\n")
GAPS_LOG = "gaps.log"
STREAM_WATCH_CHECK_SECONDS = 30   # TASK-3006: how often the stream watch looks
INDEX_CSV = "index.csv"
INDEX_COLUMNS = ("hour", "stream", "lines", "bytes", "first_ts", "last_ts", "gaps")
MQTT_HOURLY_HEADER = ("# OTGW MQTT stream (TASK-1523). Columns, tab separated: host_time (ISO-8601, ms, local time) | "
                      "retain flag (0 or 1) | topic | payload (CR and LF escaped as \\r and \\n).\n")
TAIL_LINES = 300
DISK_FLOOR_GB_DEFAULT = 1.0
DISK_CHECK_SECONDS = 300
# Rough size model for the printed estimate: one 45 min field capture (12 MB merged transcript, TASK-1523)
# scaled to a day; zip ratio assumed 7:1 for text. Neither number is measured over a long run.
EST_RAW_MB_PER_DAY = 400
EST_ZIP_RATIO = 7
RETRY_PACK_SECONDS = 60
IO_TIMEOUT_SECONDS = 10      # TASK-3006: a file operation on the run folder that takes longer is treated as a hung share
IO_COOLDOWN_SECONDS = 30     # ... and the run folder is then left alone for this long (lines go to the memory buffer)
PENDING_MAX_BYTES = 8 * 1024 * 1024   # TASK-3006: lines a stream could not write are kept in memory up to this size
UPLOAD_SUFFIX = "-upload.zip"
PARTIAL_LINE_CAP = 65536     # a telnet chunk without a newline is written anyway beyond this many characters
OT_MSG_TYPES = ("READ-DATA", "WRITE-DATA", "INVALID-DATA", "RESERVED", "READ-ACK", "WRITE-ACK",
                "DATA-INVALID", "UNKNOWN-DATAID")
OTFRAMES_CSV_COLUMNS = ("host_time", "device_time", "source", "frame", "msgid", "type", "value_hb", "value_lb", "f88", "u16")
MQTT_CSV_COLUMNS = ("host_time", "retain", "topic", "payload")
# Device identity lines of the telnet stream (banner and settings dump). Kept in memory while the run goes on,
# so a long run still knows them at stop, when the first hour is long gone from disk.
METADATA_PATTERNS = {
    "hostname": re.compile(r"^\s*hostname:\s*(.+?)\s*$", re.IGNORECASE),
    "firmware_version": re.compile(r"^\s*version:\s*(.+?)\s*$", re.IGNORECASE),
    "unique_id": re.compile(r"^\s*unique_id:\s*(.+?)\s*$", re.IGNORECASE),
    "pic_device_id": re.compile(r"^\s*device_id:\s*(.+?)\s*$", re.IGNORECASE),
}
METADATA_KEEP_FIRST = {"hostname", "firmware_version"}
# The periodic pollers (device snapshots, crash log) share one slot: never more than one in flight (ADR-165).
HTTP_SLOT = threading.Semaphore(1)

# Streams and the file settings each one needs: header written when a file is created, newline mode.
DEFAULT_STREAMS = {
    "telnet.log": {"header": None, "newline": None},
    "mqtt.log": {"header": None, "newline": None},
    "browser.log": {"header": None, "newline": None},
    "crashlog.log": {"header": None, "newline": None},
    SNAPSHOTS_LOG: {"header": SNAPSHOTS_HEADER, "newline": "\n"},
    "otframes.log": {"header": FRAMES_HEADER + "\n", "newline": "\n"},
    "otgw_simulation.log": {"header": None, "newline": "\n"},
}


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def clock():
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def redact(text):
    for pattern in REDACT_PATTERNS:
        text = pattern.sub(r"\1[REDACTED]", text)
    return text


# --------------------------------------------------------------------------- #
# CSV conversion of an hour (TASK-1523) and verified zip writing
# --------------------------------------------------------------------------- #

def decode_ot_frame(frame):
    """8 hex digits -> (msgid, type name, value_hb, value_lb, f8.8 as signed number, u16), or None."""
    if not re.fullmatch(r"[0-9A-Fa-f]{8}", frame or ""):
        return None
    word = int(frame, 16)
    u16 = word & 0xFFFF
    signed = u16 - 0x10000 if u16 & 0x8000 else u16
    return ((word >> 16) & 0xFF, OT_MSG_TYPES[(word >> 28) & 7], u16 >> 8, u16 & 0xFF, signed / 256.0, u16)


def convert_otframes_csv(src, dst):
    """otframes.log -> otframes.csv. Notes (#) and gap lines are skipped. Returns the row count."""
    rows = 0
    with open(src, "r", encoding="utf-8", errors="replace") as f, \
            open(dst, "w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(OTFRAMES_CSV_COLUMNS)
        for line in f:
            if line.startswith("#"):
                continue
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != 4:
                continue
            decoded = decode_ot_frame(parts[3])
            if decoded is None:
                continue
            msgid, mtype, hb, lb, f88, u16 = decoded
            writer.writerow([parts[0], parts[1], parts[2], parts[3], msgid, mtype, hb, lb, repr(f88), u16])
            rows += 1
    return rows


def convert_mqtt_csv(src, dst):
    """mqtt.log -> mqtt.csv. Returns the row count. Long-run lines are host_time TAB retain TAB topic TAB payload;
    short-run lines are "topic payload" (TASK-3006: they gave 0 rows and the csv was dropped from the upload), and
    become rows with an empty host_time and retain."""
    rows = 0
    with open(src, "r", encoding="utf-8", errors="replace") as f, \
            open(dst, "w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(MQTT_CSV_COLUMNS)
        for line in f:
            if line.startswith("#"):
                continue
            text = line.rstrip("\r\n")
            parts = text.split("\t", 3)
            if len(parts) == 4 and parts[1] in ("0", "1"):
                writer.writerow(parts)
                rows += 1
                continue
            topic, sep, payload = text.partition(" ")
            if sep and topic and "\t" not in topic:
                writer.writerow(("", "", topic, payload))
                rows += 1
    return rows


def convert_sat_csv(src, out_dir):
    """telnet.log -> sattick.csv, satboot.csv, ... via scripts/sat_log_to_csv.py. Empty kinds are skipped.
    Returns the list of files written."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import sat_log_to_csv
    with open(src, "r", encoding="utf-8", errors="replace") as f:
        records = sat_log_to_csv.parse(f)
    written = []
    for kind, rows in records.items():
        if rows:
            path = Path(out_dir) / f"{kind.lower()}.csv"
            sat_log_to_csv.write_csv(rows, path)
            written.append(path)
    return written


def convert_logs_to_csv(directory, out_dir, on_error):
    """Convert the logs found in `directory` into CSV files in `out_dir`. Each conversion stands alone: an error is
    reported through on_error and never stops the others, nor the zip. Returns the CSV paths written."""
    directory, out_dir = Path(directory), Path(out_dir)
    written = []

    def run(name, work):
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            written.extend(work())
        except Exception as exc:
            on_error(f"csv conversion of {name} failed, the raw log is zipped anyway: {type(exc).__name__}: {exc}")

    def one(convert, source, target):
        def work():
            dst = out_dir / target
            if convert(directory / source, dst):
                return [dst]
            dst.unlink()
            return []
        return work

    if (directory / "telnet.log").is_file():
        run("telnet.log", lambda: convert_sat_csv(directory / "telnet.log", out_dir))
    if (directory / FRAMES_LOG).is_file():
        run(FRAMES_LOG, one(convert_otframes_csv, FRAMES_LOG, "otframes.csv"))
    if (directory / "mqtt.log").is_file():
        run("mqtt.log", one(convert_mqtt_csv, "mqtt.log", "mqtt.csv"))
    return written


def write_zip_verified(target, items):
    """Write a zip of (path, arcname) items next to `target`, read it back, flush it to disk and move it into
    place. Raises on any problem and leaves no half-written target. A .zip item is stored, not compressed again."""
    target = Path(target)
    tmp = target.with_name(target.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for path, arcname in items:
                z.write(path, arcname=arcname,
                        compress_type=zipfile.ZIP_STORED if str(arcname).endswith(".zip") else zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(tmp) as z:
            bad = z.testzip()
            if bad is not None:
                raise RuntimeError(f"zip verification failed at {bad}")
            for path, arcname in items:
                if z.getinfo(arcname).file_size != Path(path).stat().st_size:
                    raise RuntimeError(f"zip size mismatch for {arcname}")
        with open(tmp, "r+b") as f:   # on disk before the plain files are deleted
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


# --------------------------------------------------------------------------- #
# Segment store: plain files, or one directory per wall-clock hour packed into a zip
# --------------------------------------------------------------------------- #

def _lines_of(text):
    """Lines in a chunk of text; a last line without a newline counts as one."""
    n = text.count("\n")
    return n + (1 if text and not text.endswith("\n") else 0)


class _IoTimeout(TimeoutError):
    """A file operation did not finish in time; the thread that runs it is abandoned, not killed."""


class SegmentStore:
    """Every stream writes through here (TASK-1523).

    hourly=False: one plain file per stream in the run folder (the behaviour of short runs).
    hourly=True:  files go to live/YYYYMMDD-HH/. When the wall clock enters a new hour, the
    handles are closed under the lock (a line in flight lands in either hour, never in none)
    and the finished hour is packed into hours/YYYYMMDD-HH.zip. The plain files are deleted
    only after the zip was written and read back with testzip(); a failed pack keeps them
    and is retried. index.csv gets one row per stream and hour."""

    def __init__(self, run_path, hourly=False, now_fn=None, background=True, on_error=None, retry_seconds=RETRY_PACK_SECONDS):
        self.run_path = Path(run_path)
        self.hourly = hourly
        self.now_fn = now_fn or datetime.now
        self.background = background
        self.on_error = on_error or (lambda line: None)
        self.retry_seconds = retry_seconds
        self.live_root = self.run_path / "live"
        self.hours_root = self.run_path / "hours"
        self.index_path = self.run_path / INDEX_CSV
        self._lock = threading.Lock()
        self._pack_lock = threading.Lock()
        self._streams = {name: dict(spec) for name, spec in DEFAULT_STREAMS.items()}
        self._handles = {}
        self._key = None
        self._stats = {}
        self._closed_stats = {}
        self._jobs = []
        self._packers = []
        self._retry_at = None
        self._write_errors = 0
        self._last_ok = {}     # TASK-3006: stream -> aware datetime of its last successful write
        self._closed = False
        self._packed = set()   # hours whose zip exists: never packed again, only their leftover directory is deleted
        # TASK-3006: when the run folder cannot be written (a NAS share that is gone) the lines wait here, bounded,
        # and go out in order on the next write that works; at stop what is left goes to a local fallback folder.
        self.pending_max_bytes = PENDING_MAX_BYTES
        # A write to a share that hangs blocks for minutes and, with the store lock held, stops every stream. File
        # operations on the run folder therefore run in a worker thread with a deadline; after a timeout the folder is
        # not touched for io_cooldown seconds. io_timeout = 0 or None runs them inline (as before).
        self.io_timeout = IO_TIMEOUT_SECONDS
        self.io_cooldown = IO_COOLDOWN_SECONDS
        self._stuck_until = 0.0     # time.monotonic() until which the run folder is left alone
        self._io_worker = None      # (thread, queue) of the current worker
        self.fallback_root = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / ".local" / "share")) / "OTGW-capture" / "fallback"
        self._pending = {}          # stream -> list of text chunks
        self._pending_bytes = 0
        self._outage = set()        # streams in an outage (the one-time message was given)
        self._overflow = set()      # streams that already dropped their oldest lines
        self._count = {}            # stream -> received / saved / fallback / lost, in lines
        self._fallback_paths = {}

    # -- configuration ---------------------------------------------------------
    def register(self, stream, header=None, newline=None):
        with self._lock:
            self._streams[stream] = {"header": header, "newline": newline}

    # -- hour bookkeeping (call with the lock held) ---------------------------
    @staticmethod
    def _key_of(now):
        return now.strftime("%Y%m%d-%H")

    def _dir_locked(self):
        return self.live_root / self._key if self.hourly else self.run_path

    @staticmethod
    def _io_loop(jobs):
        while True:
            job = jobs.get()
            if job is None:
                return
            try:
                job["res"] = job["fn"]()
            except BaseException as exc:   # handed back to the caller
                job["exc"] = exc
            job["done"].set()

    def _timed_io(self, fn):
        """Run fn() with a deadline. Raises _IoTimeout when it does not finish; the worker that is stuck in it is left
        to finish (or not) on its own and a fresh worker serves the next call."""
        if not self.io_timeout:
            return fn()
        if self._io_worker is None:
            jobs = queue.Queue()
            thread = threading.Thread(target=self._io_loop, args=(jobs,), name="store-io", daemon=True)
            thread.start()
            self._io_worker = (thread, jobs)
        jobs = self._io_worker[1]
        job = {"fn": fn, "done": threading.Event(), "res": None, "exc": None}
        jobs.put(job)
        if not job["done"].wait(self.io_timeout):
            jobs.put(None)            # the stuck worker stops after the call that hangs finally returns
            self._io_worker = None
            raise _IoTimeout(f"no answer from the run folder within {self.io_timeout:g} s")
        if job["exc"] is not None:
            raise job["exc"]
        return job["res"]

    def _write_chunk(self, stream, blob):
        handle = self._handle_locked(stream)
        handle.write(blob)
        handle.flush()

    def _close_handles_locked(self):
        if time.monotonic() < self._stuck_until:
            self._handles = {}        # the folder hangs: closing would hang the same way; the OS closes them at exit
            return
        for handle in self._handles.values():
            try:
                self._timed_io(handle.close)
            except (OSError, ValueError):
                pass
        self._handles = {}

    def _drop_handle_locked(self, stream):
        handle = self._handles.pop(stream, None)
        if handle is not None:
            try:
                self._timed_io(handle.close)
            except (OSError, ValueError):
                pass

    def _count_locked(self, stream):
        return self._count.setdefault(stream, {"received": 0, "saved": 0, "fallback": 0, "lost": 0})

    def fallback_dir(self):
        return self.fallback_root / self.run_path.name

    def _buffer_locked(self, stream, text):
        parts = self._pending.setdefault(stream, [])
        parts.append(text)
        self._pending_bytes += len(text.encode("utf-8", "replace"))
        if stream not in self._outage:
            self._outage.add(stream)
            self.on_error(f"segment store: cannot write {stream}; keeping its lines in memory (up to "
                          f"{self.pending_max_bytes // (1024 * 1024)} MiB) and retrying on every write; if the run folder "
                          f"stays unwritable they go to {self.fallback_dir()} at stop")
        while self._pending_bytes > self.pending_max_bytes and parts:
            dropped = parts.pop(0)
            self._pending_bytes -= len(dropped.encode("utf-8", "replace"))
            self._count_locked(stream)["lost"] += _lines_of(dropped)
            if stream not in self._overflow:
                self._overflow.add(stream)
                self.on_error(f"segment store: the memory buffer of {stream} is full, the oldest lines are dropped")

    def _take_pending_locked(self, stream):
        parts = self._pending.pop(stream, [])
        blob = "".join(parts)
        self._pending_bytes -= len(blob.encode("utf-8", "replace"))
        if not self._pending:
            self._pending_bytes = 0
        return blob, _lines_of(blob)

    def _flush_pending_final_locked(self):
        """At stop: one last try in the run folder, else a local fallback folder, else the lines are lost (counted)."""
        hung = False
        for stream in list(self._pending):
            blob, n = self._take_pending_locked(stream)
            counts = self._count_locked(stream)
            if not hung:
                try:
                    self._timed_io(lambda s=stream, b=blob: self._write_chunk(s, b))
                    counts["saved"] += n
                    self.on_error(f"segment store: {stream} writable again at stop, {n} buffered line(s) written")
                    continue
                except _IoTimeout:
                    hung = True               # one wait is enough: the other streams go straight to the fallback folder
                    self._handles.pop(stream, None)
                except (OSError, ValueError):
                    self._drop_handle_locked(stream)
            path = self.fallback_dir() / stream
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with open(path, "a", encoding="utf-8", errors="replace", newline="") as f:
                    f.write(blob)
                counts["fallback"] += n
                self._fallback_paths[stream] = path
                self.on_error(f"segment store: the run folder is not writable; {n} line(s) of {stream} are saved only in {path}")
            except OSError as exc:
                counts["lost"] += n
                self.on_error(f"segment store: {n} line(s) of {stream} could not be saved anywhere: {type(exc).__name__}: {exc}")

    def fallback_append(self, name, line):
        """Append one line to a file in the fallback folder (summary and error lines when the run folder is gone)."""
        path = self.fallback_dir() / name
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8", errors="replace") as f:
                f.write(line + "\n")
            return path
        except OSError:
            return None

    def integrity_lines(self):
        """One line per stream: lines received by the store against lines that are in the run folder."""
        with self._lock:
            rows = {name: dict(c) for name, c in self._count.items()}
            waiting = {name: sum(_lines_of(t) for t in parts) for name, parts in self._pending.items()}
            where = dict(self._fallback_paths)
        out = []
        for name in sorted(rows):
            c = rows[name]
            mem = waiting.get(name, 0)
            line = (f"STREAM INTEGRITY {name}: received {c['received']} line(s), saved {c['saved']}, in memory {mem}, "
                    f"in fallback {c['fallback']}, lost {c['lost']}")
            if c["received"] != c["saved"]:
                line += f". WARNING: {c['received'] - c['saved']} line(s) are not in the run folder"
                if name in where:
                    line += f"; the fallback copy is {where[name]}"
            out.append(line)
        return out

    def _roll_locked(self, now):
        if not self.hourly:
            return
        key = self._key_of(now)
        if self._key is not None and key < self._key:
            # The clock jumped back (NTP step, manual change). Hours that are queued or packed are never reopened:
            # writes stay in the newest open hour until the clock passes it again.
            key = self._key
        if self._key is None:
            self._key = key
        elif key != self._key:
            self._close_handles_locked()
            self._closed_stats[self._key] = self._stats
            self._jobs.append(self._key)
            self._key = key
            self._stats = {}

    def _take_jobs_locked(self):
        jobs, self._jobs = self._jobs, []
        return jobs

    def _handle_locked(self, stream):
        handle = self._handles.get(stream)
        if handle is not None:
            return handle
        spec = self._streams.get(stream) or {"header": None, "newline": None}
        directory = self._dir_locked()
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / stream
        fresh = not path.exists() or path.stat().st_size == 0
        handle = open(path, "a", encoding="utf-8", errors="replace", newline=spec["newline"])
        if fresh and spec["header"]:
            handle.write(spec["header"])
            handle.flush()
        self._handles[stream] = handle
        return handle

    def _stat_locked(self, stream):
        return self._stats.setdefault(stream, {"lines": 0, "bytes": 0, "first": None, "last": None, "gaps": 0})

    # -- public API ------------------------------------------------------------
    def stream_path(self, stream):
        with self._lock:
            if not self.hourly:
                return self.run_path / stream
            key = self._key or self._key_of(self.now_fn())
            return self.live_root / key / stream

    def touch(self, stream):
        """Create the file of the current hour now (writes its header)."""
        with self._lock:
            if self._closed:
                return
            self._roll_locked(self.now_fn())
            try:
                self._handle_locked(stream)
            except OSError as exc:
                self._write_failed(exc)

    def write(self, stream, text):
        return self.write_many(((stream, text),))

    def write_many(self, items):
        """Write several (stream, text) pairs into the same hour. True when all were written."""
        ok = True
        with self._lock:
            if self._closed:
                return False
            now = self.now_fn()
            self._roll_locked(now)
            jobs = self._take_jobs_locked()
            stamp = now.astimezone().isoformat(timespec="milliseconds")
            for stream, text in items:
                # TASK-3006: one item at a time. A failed write closes and drops that stream's handle, so the next
                # write reopens the file; before, the broken handle stayed cached and every later write of the
                # stream failed (will_85903, run folder on a NAS share: 10,000+ errors, streams silent for 29 h).
                lines = _lines_of(text)
                self._count_locked(stream)["received"] += lines
                waiting = self._pending.get(stream)
                blob = ("".join(waiting) + text) if waiting else text
                if time.monotonic() < self._stuck_until:
                    ok = False                # the run folder hung a moment ago: do not wait for it again
                    self._buffer_locked(stream, text)
                    continue
                try:
                    self._timed_io(lambda s=stream, b=blob: self._write_chunk(s, b))
                except _IoTimeout as exc:
                    ok = False
                    self._write_failed(exc)
                    self._stuck_until = time.monotonic() + self.io_cooldown
                    self._handles.pop(stream, None)   # abandoned: closing it would hang the same way
                    self.on_error(f"segment store: writing {stream} did not finish within {self.io_timeout:g} s (a share "
                                  f"that hangs?); the run folder is left alone for {self.io_cooldown:g} s, lines are kept in memory")
                    self._buffer_locked(stream, text)
                    continue
                except (OSError, ValueError) as exc:
                    ok = False
                    self._write_failed(exc)
                    self._drop_handle_locked(stream)
                    self._buffer_locked(stream, text)
                    continue
                if waiting:
                    # the buffered lines were part of `blob`: they went out first, in order, ahead of this text
                    older, n_old = self._take_pending_locked(stream)
                    self._count_locked(stream)["saved"] += n_old
                    self._outage.discard(stream)
                    self._overflow.discard(stream)
                    self.on_error(f"segment store: {stream} is writable again, {n_old} buffered line(s) written in order")
                self._count_locked(stream)["saved"] += lines
                text = blob
                self._last_ok[stream] = now if now.tzinfo else now.astimezone()   # aware, as StreamWatch compares
                if self.hourly:
                    stat = self._stat_locked(stream)
                    stat["lines"] += text.count("\n")
                    stat["bytes"] += len(text.encode("utf-8", "replace"))
                    stat["first"] = stat["first"] or stamp
                    stat["last"] = stamp
        if jobs:
            self._dispatch(jobs)
        return ok

    def last_ok(self, stream):
        """When `stream` was last written successfully (None: never)."""
        with self._lock:
            return self._last_ok.get(stream)

    def note_gap(self, stream):
        if not self.hourly:
            return
        with self._lock:
            if self._closed:
                return
            self._roll_locked(self.now_fn())
            jobs = self._take_jobs_locked()
            self._stat_locked(stream)["gaps"] += 1
        if jobs:
            self._dispatch(jobs)

    def tick(self):
        """Roll to a new hour even when nothing is written, and retry a failed pack.
        Returns True when an hour was finished."""
        if not self.hourly:
            return False
        with self._lock:
            if self._closed:
                return False
            self._roll_locked(self.now_fn())
            jobs = self._take_jobs_locked()
            retry = (not jobs and self._retry_at is not None and time.monotonic() >= self._retry_at)
        if retry:
            jobs = [None]
        if jobs:
            self._dispatch(jobs)
        return bool(jobs)

    def tail_text(self, lines=TAIL_LINES):
        """The last `lines` lines of every file of the current hour, redacted (long-run transcript)."""
        if not self.hourly:
            return ""
        with self._lock:
            if self._key is None or not (self.live_root / self._key).is_dir():
                return ""
            key = self._key
            files = sorted(p for p in (self.live_root / key).iterdir() if p.is_file())
        parts = []
        for path in files:
            tail = deque(maxlen=lines)
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        tail.append(line.rstrip("\r\n"))
            except OSError:
                continue
            parts.append(f"--- {path.name} (last {len(tail)} lines of hour {key}) ---\n")
            parts.extend(redact(line) + "\n" for line in tail)
            parts.append("\n")
        return "".join(parts)

    def close(self):
        """Close the handles, pack the last (partial) hour and wait for running packers."""
        with self._lock:
            if self._closed:
                return
            self._flush_pending_final_locked()
            self._close_handles_locked()
            if self.hourly and self._key is not None:
                self._closed_stats[self._key] = self._stats
                self._jobs.append(self._key)
            self._key = None
            self._stats = {}
            self._closed = True
            jobs = self._take_jobs_locked()
        for packer in list(self._packers):
            packer.join(timeout=300)
        for key in jobs:
            self._pack_job(key)
        if self.hourly:
            self._pack_job(None)   # leftovers of an earlier failed pack

    # -- packing ---------------------------------------------------------------
    def _write_failed(self, exc):
        self._write_errors += 1
        if self._write_errors in (1, 10, 100, 1000, 10000):
            self.on_error(f"segment store: write failed ({self._write_errors} so far): {type(exc).__name__}: {exc}")

    def _dispatch(self, jobs):
        for key in jobs:
            if self.background:
                packer = threading.Thread(target=self._pack_job, args=(key,), name="pack", daemon=True)
                self._packers = [p for p in self._packers if p.is_alive()] + [packer]
                packer.start()
            else:
                self._pack_job(key)

    def _pack_job(self, key):
        with self._pack_lock:
            self._retry_at = None
            try:
                if key is not None:
                    self._pack_dir(key)
                with self._lock:
                    current = self._key
                if self.live_root.is_dir():
                    for directory in sorted(p for p in self.live_root.iterdir() if p.is_dir()):
                        if directory.name != current:
                            self._pack_dir(directory.name)
            except Exception as exc:
                self.on_error(f"segment store: pack failed: {type(exc).__name__}: {exc}")
                self._retry_at = time.monotonic() + self.retry_seconds

    def _zip_target(self, name):
        target = self.hours_root / f"{name}.zip"
        n = 2
        while target.exists():   # the repeated hour of a DST change must not overwrite the first
            target = self.hours_root / f"{name}-{n}.zip"
            n += 1
        return target

    def _remove_packed_dir(self, directory):
        """Delete the plain files of an hour whose zip is safe. The directory is renamed to <hour>.packed first, so
        a half-failed delete is recognisable; a later pass retries the delete and never packs the hour again."""
        if not directory.name.endswith(".packed"):
            renamed = directory.with_name(directory.name + ".packed")
            try:
                os.replace(directory, renamed)
                directory = renamed
            except OSError:
                pass   # stays under its own name; the packed set still prevents a second zip
        shutil.rmtree(directory, ignore_errors=True)
        if directory.exists():
            self.on_error(f"segment store: could not delete {directory.name} after packing; retrying later")
            self._retry_at = time.monotonic() + self.retry_seconds

    def _pack_dir(self, name):
        directory = self.live_root / name
        if not directory.is_dir():
            return
        if name.endswith(".packed") or name in self._packed:
            self._remove_packed_dir(directory)
            return
        with self._lock:
            stats = self._closed_stats.pop(name, None)
        files = sorted(p for p in directory.iterdir() if p.is_file())
        if not files:
            shutil.rmtree(directory, ignore_errors=True)
            return
        self.hours_root.mkdir(parents=True, exist_ok=True)
        target = self._zip_target(name)
        csv_dir = self.run_path / f"csv-{name}.tmp"
        try:
            # The CSVs of the hour go into the same zip; a conversion error is reported and the raw logs are zipped anyway.
            csv_files = convert_logs_to_csv(directory, csv_dir, self.on_error)
            write_zip_verified(target, [(p, p.name) for p in files] + [(p, p.name) for p in csv_files])
        except Exception as exc:
            with self._lock:
                if stats is not None:
                    self._closed_stats[name] = stats
            self.on_error(f"segment store: could not pack hour {name}, plain files kept: {type(exc).__name__}: {exc}")
            self._retry_at = time.monotonic() + self.retry_seconds
            return
        finally:
            shutil.rmtree(csv_dir, ignore_errors=True)
        self._packed.add(name)
        self._append_index(name, files, stats)
        self._remove_packed_dir(directory)

    def _append_index(self, name, files, stats):
        try:
            fresh = not self.index_path.exists()
            with open(self.index_path, "a", encoding="utf-8", newline="") as f:
                writer = csv.writer(f, lineterminator="\n")
                if fresh:
                    writer.writerow(INDEX_COLUMNS)
                for path in files:
                    stat = (stats or {}).get(path.name)
                    if stat is None:   # no live counters (a leftover of an earlier run): read the file
                        data = path.read_bytes()
                        stat = {"lines": data.count(b"\n"), "bytes": len(data), "first": "", "last": "", "gaps": 0}
                    writer.writerow([name, path.name, stat["lines"], stat["bytes"], stat["first"] or "",
                                     stat["last"] or "", stat["gaps"]])
        except OSError as exc:
            self.on_error(f"segment store: could not update {INDEX_CSV}: {exc}")


class StreamWriter:
    """File-like adapter (write/flush) over one stream of the store, for the worker threads."""

    def __init__(self, store, stream):
        self.store = store
        self.stream = stream
        self.failed = 0     # TASK-3006: writes the store could not complete

    def write(self, text):
        ok = self.store.write(self.stream, text)
        if not ok:
            self.failed += 1
        return ok

    def flush(self):
        pass


def silent_reconnect_seconds(args):
    """TASK-3009: a telnet or /ws stream silent for this long while the health probe answers is reconnected.
    Same N as the StreamWatch report (--stream-silent-minutes); 0 = off."""
    return args.stream_silent_minutes * 60


def describe_silence(seconds):
    return f"{int(seconds // 60)} min" if seconds >= 60 and seconds % 60 == 0 else f"{int(seconds)} s"


class StreamWatch:
    """TASK-3006: report a stream that has written nothing for `silent_seconds`.

    will_85903's 31 h run: telnet.log and otframes.log stopped at 08:04 on day one while the run went on for 30 more
    hours and the summary said nothing. A watched stream that wrote at least once and then stays silent (the source
    sends nothing, or every write fails) is reported once in the TOOL ERRORS when it goes silent; when it writes
    again, or at stop, the silence goes into gaps.log (long run) and a WARNING line into summary.txt."""

    def __init__(self, cap, streams, silent_seconds, now_fn=None):
        self.cap = cap
        self.streams = list(streams)
        self.silent = silent_seconds
        self.now_fn = now_fn or (lambda: datetime.now().astimezone())
        self._since = {}   # stream -> last write before the silence

    def check(self):
        if self.silent <= 0:
            return
        try:
            self._check()
        except Exception as exc:   # the watch reports; it never stops the capture
            self.cap.script_error(f"stream watch: check failed: {type(exc).__name__}: {exc}")

    def _check(self):
        now = self.now_fn()
        for stream in self.streams:
            last = self.cap.store.last_ok(stream)
            if last is None:
                continue
            since = self._since.get(stream)
            if since is None:
                if (now - last).total_seconds() >= self.silent:
                    self._since[stream] = last
                    self.cap.script_error(f"stream watch: {stream} has written nothing since "
                                          f"{last.isoformat(timespec='seconds')} ({int(self.silent // 60)} min)")
            elif last > since:
                self._report(stream, since, last, "recovered")
                del self._since[stream]

    def close(self):
        now = self.now_fn()
        for stream, since in list(self._since.items()):
            self._report(stream, since, now, "still silent at stop")
        self._since = {}

    def _report(self, stream, start, end, how):
        minutes = int((end - start).total_seconds() // 60)
        self.cap.gap(stream, start, end, f"silent: nothing written ({how})")
        self.cap.summary(f"WARNING: {stream} wrote nothing from {start.isoformat(timespec='seconds')} to "
                         f"{end.isoformat(timespec='seconds')} ({minutes} min, {how}).")


class DiskGuard:
    """Stops the run cleanly when the free space of the output drive falls below the floor."""

    def __init__(self, path, floor_bytes, free_fn=None):
        self.path = path
        self.floor = floor_bytes
        self.free_fn = free_fn or (lambda p: shutil.disk_usage(p).free)

    def check(self, cap):
        try:
            free = self.free_fn(self.path)
        except OSError as exc:
            cap.script_error(f"disk guard: cannot read free space: {exc}")
            return True
        if free < self.floor:
            gb = 1024 ** 3
            cap.summary(f"Stopping: free disk space {free / gb:.2f} GB is below the floor of {self.floor / gb:.2f} GB. "
                        f"Everything captured so far is kept and packed.")
            cap.request_stop(f"free disk space below {self.floor / gb:.1f} GB")
            return False
        return True


def disk_estimate_line(duration_seconds, floor_bytes):
    gb = 1024 ** 3
    zipped_day = EST_RAW_MB_PER_DAY / EST_ZIP_RATIO
    floor = f"the run stops cleanly when free space drops below {floor_bytes / gb:.1f} GB"
    if duration_seconds:
        hours = duration_seconds / 3600
        total = zipped_day * hours / 24 / 1024
        span = f"{hours:g} h run: about {total:.2f} GB zipped plus one live hour of about {EST_RAW_MB_PER_DAY / 24:.0f} MB"
    else:
        span = f"until stopped: about {zipped_day:.0f} MB per day zipped plus one live hour of about {EST_RAW_MB_PER_DAY / 24:.0f} MB"
    return (f"Disk budget (estimate, not measured over a long run): {span}; plain text is about "
            f"{EST_RAW_MB_PER_DAY} MB per day before zipping. {floor[0].upper() + floor[1:]}.")


# --------------------------------------------------------------------------- #
# Run context: paths, summary, stop signal
# --------------------------------------------------------------------------- #

class Capture:
    """Shared state of one capture run. Every worker writes through this object."""

    def __init__(self, run_path, echo=True, hourly=False, store=None):
        self.run_path = Path(run_path)
        self.stop_event = threading.Event()
        self.stop_reason = None
        self.echo = echo
        self._lock = threading.Lock()
        self.metadata_seen = {}   # first telnet banner / settings dump values, kept for resolve_metadata at stop
        self.store = store or SegmentStore(self.run_path, hourly=hourly, on_error=self.script_error)

    def note_metadata(self, text):
        """Remember the device identity lines (hostname, version, unique_id, device_id) of the telnet stream."""
        if len(self.metadata_seen) >= len(METADATA_PATTERNS):
            return
        for line in text.splitlines():
            for name, pattern in METADATA_PATTERNS.items():
                if name not in self.metadata_seen:
                    match = pattern.match(line)
                    if match:
                        self.metadata_seen[name] = match.group(1)

    def path(self, name):
        return self.run_path / name

    def summary(self, line, echo=None):
        with self._lock:
            try:
                with open(self.path("summary.txt"), "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except OSError:
                # TASK-3006: the run folder is gone: keep the line in the fallback folder and show it, never drop it silently
                saved = self.store.fallback_append("summary.txt", line)
                print(f"(summary.txt is not writable{'; also saved in ' + str(saved) if saved else ''}) {line}", file=sys.stderr, flush=True)
        if self.echo if echo is None else echo:
            print(line, flush=True)

    def script_error(self, line):
        with self._lock:
            try:
                with open(self.path("script.error.log"), "a", encoding="utf-8") as f:
                    f.write(f"{now_iso()}  {line}\n")
            except OSError:
                self.store.fallback_append("script.error.log", f"{now_iso()}  {line}")   # TASK-3006: not dropped silently

    def gap(self, stream, start, end, reason):
        """A stream was down from `start` to `end` (aware datetimes): counted in index.csv and,
        in long-run mode, listed in gaps.log."""
        self.store.note_gap(stream)
        if not self.store.hourly:
            return
        secs = int(round(end.timestamp() - start.timestamp()))
        with self._lock:
            try:
                with open(self.path(GAPS_LOG), "a", encoding="utf-8") as f:
                    f.write(f"{start.isoformat(timespec='seconds')}\t{end.isoformat(timespec='seconds')}\t{secs}\t{stream}\t{reason}\n")
            except OSError:
                pass

    def request_stop(self, reason):
        if self.stop_reason is None:
            self.stop_reason = reason
        self.stop_event.set()

    def stopping(self):
        if not self.stop_event.is_set() and self.path(".stop").exists():
            self.request_stop("stop file")
        return self.stop_event.is_set()

    def wait(self, seconds):
        """Sleep up to `seconds`, returning early when the capture stops."""
        end = time.monotonic() + seconds
        while not self.stopping():
            left = end - time.monotonic()
            if left <= 0:
                return
            self.stop_event.wait(min(0.1, left))


def http_get(url, timeout, max_bytes=None):
    """Returns (status or None, body bytes, error text or None, content type)."""
    request = urllib.request.Request(url, headers={"User-Agent": "OTGW-capture/2"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read() if max_bytes is None else response.read(max_bytes)
            return response.status, body, None, response.headers.get("content-type", "-")
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read()
        except Exception:
            body = b""
        ctype = exc.headers.get("content-type", "-") if exc.headers else "-"
        return exc.code, body, str(exc), ctype
    except Exception as exc:
        return None, b"", f"{type(exc).__name__}: {exc}", "-"


# --------------------------------------------------------------------------- #
# Telnet debug stream (TASK-1299 reconnect/keepalive/watchdog, TASK-1396, TASK-1453)
# --------------------------------------------------------------------------- #

def parse_toggles(banner):
    """label -> (key, state) for every debug toggle listed in a telnet banner."""
    found = {}
    for match in DEBUG_TOGGLE.finditer(banner):
        label = match.group("label").strip()
        if label and label not in found:
            found[label] = (match.group("key"), match.group("state"))
    return found


def parse_uptime_minutes(text):
    m = UPTIME.search(text)
    if not m:
        return None
    return int(m.group(1)) * 1440 + int(m.group(2)) * 60 + int(m.group(3))


def apply_keepalive(sock):
    """Probe an idle connection so a device that rebooted without a FIN is noticed."""
    applied = []
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        applied.append("SO_KEEPALIVE")
    except Exception as exc:
        return f"not applied: {exc}"
    if os.name == "nt" and hasattr(socket, "SIO_KEEPALIVE_VALS"):
        try:
            sock.ioctl(socket.SIO_KEEPALIVE_VALS, (1, KEEPALIVE_IDLE * 1000, KEEPALIVE_INTERVAL * 1000))
            applied.append("SIO_KEEPALIVE_VALS")
        except Exception:
            pass
    have_idle = False
    for name, value in (("TCP_KEEPIDLE", KEEPALIVE_IDLE), ("TCP_KEEPINTVL", KEEPALIVE_INTERVAL), ("TCP_KEEPCNT", KEEPALIVE_COUNT)):
        if hasattr(socket, name):
            try:
                sock.setsockopt(socket.IPPROTO_TCP, getattr(socket, name), value)
                applied.append(name)
                have_idle = have_idle or name == "TCP_KEEPIDLE"
            except Exception:
                pass
    if not have_idle and hasattr(socket, "TCP_KEEPALIVE"):
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPALIVE, KEEPALIVE_IDLE)
            applied.append("TCP_KEEPALIVE")
        except Exception:
            pass
    return ", ".join(applied)


class TelnetCapture(threading.Thread):
    include_trace = False   # --sat-trace: also switch on the HIGH_VOLUME_LABELS toggles
    silent_reconnect = 0    # TASK-3009: seconds of no telnet bytes, with a healthy device, before a reconnect (0 = off)
    def __init__(self, cap, host, port, http_base, base_timeout, reconnect_delay,
                 post_disconnect_delay, idle_check):
        super().__init__(name="telnet", daemon=True)
        self.cap = cap
        self.host = host
        self.port = port
        self.http_base = http_base
        self.base_timeout = base_timeout
        self.reconnect_delay = reconnect_delay
        self.post_disconnect_delay = post_disconnect_delay
        self.idle_check = idle_check
        self.writer = None
        self.partial = ""   # long-run mode: the unfinished last line of the stream, written once its newline arrives
        self.sock = None
        self.last_byte_mono = time.monotonic()
        self.last_byte_wall = datetime.now(timezone.utc).astimezone()
        self.keepalive_reported = False
        self.gap = None
        self.gap_count = 0
        self.gap_total = 0.0
        self.totals_written = False
        # TASK-1453: toggle states from the first banner, and the states now.
        self.initial_toggles = None
        self.current_toggles = {}
        # TASK-1396: the D dump waits until setup() has finished.
        self.dump_pending = False
        self.dump_waiting_reported = False
        self.setup_seen = False
        self.last_setup_probe = 0.0

    # -- helpers -------------------------------------------------------------
    def effective_timeout(self, attempt):
        return min(self.base_timeout + min(max(attempt - 1, 0), 6), 20)

    def read_available(self):
        chunks = []
        while not self.cap.stopping():
            ready, _, _ = select.select([self.sock], [], [], 0)
            if not ready:
                break
            data = self.sock.recv(4096)
            if not data:
                raise ConnectionError("remote closed connection")
            self.last_byte_mono = time.monotonic()
            self.last_byte_wall = datetime.now(timezone.utc).astimezone()
            text = data.decode("ascii", "replace")
            self.emit(text)
            chunks.append(text)
        return "".join(chunks)

    def emit(self, text):
        """Write received telnet text. In long-run mode only whole lines are written, so a line is never split over
        two hours; the unfinished tail waits for its newline (flush_partial at a disconnect and at stop)."""
        if self.cap.store.hourly:
            text = self.partial + text
            cut = text.rfind("\n")
            if cut < 0 and len(text) >= PARTIAL_LINE_CAP:
                cut = len(text) - 1
            self.partial = text[cut + 1:]
            text = text[:cut + 1]
        if text:
            self.cap.note_metadata(text)
            self.writer.write(text)
            self.writer.flush()

    def flush_partial(self):
        """Write the unfinished last line (the link ended inside it), closed with a newline."""
        if self.partial and self.writer is not None:
            tail, self.partial = self.partial, ""
            self.writer.write(tail + "\n")
            self.writer.flush()

    def read_banner(self, timeout):
        chunks = []
        end = time.monotonic() + timeout
        while not self.cap.stopping() and time.monotonic() < end:
            try:
                text = self.read_available()
            except BlockingIOError:
                text = ""
            if text:
                chunks.append(text)
                if BANNER_FOOTER.search("".join(chunks)):
                    break
            self.cap.wait(0.1)
        return "".join(chunks)

    def send_key_and_drain(self, key, timeout=5.0, idle_seconds=0.8):
        self.sock.sendall(key.encode("ascii"))
        deadline = time.monotonic() + timeout
        last_data = time.monotonic()
        while not self.cap.stopping() and time.monotonic() < deadline:
            try:
                text = self.read_available()
            except BlockingIOError:
                text = ""
            if text:
                last_data = time.monotonic()
                if SETUP_FINISHED in text:
                    self.setup_seen = True
            elif time.monotonic() - last_data >= idle_seconds:
                break
            self.cap.wait(0.1)

    def health_probe(self):
        """(alive, uptime minutes or None). Any HTTP answer (503 from the request
        gate, 429) means the device is alive; only connection errors and
        timeouts count as a failed probe."""
        status, body, _err, _ctype = http_get(self.http_base + "/api/v2/health", 5, 4096)
        if status is None:
            return False, None
        if status != 200:
            return True, None
        return True, parse_uptime_minutes(body.decode("utf-8", "replace"))

    # -- debug toggles (enable on connect, restore at stop) -------------------
    def enable_debug_toggles(self, banner):
        toggles = parse_toggles(banner)
        if toggles:
            self.current_toggles = dict(toggles)
            if self.initial_toggles is None:
                self.initial_toggles = dict(toggles)
        results = []
        for label, (key, state) in toggles.items():
            if label in SIMULATOR_LABELS:
                results.append(f"{label}=skipped (simulator)")
            elif label in HIGH_VOLUME_LABELS and not self.include_trace and state == "0":
                results.append(f"{label}=left off (high volume; --sat-trace turns it on)")
            elif state == "0":
                self.sock.sendall(key.encode("ascii"))
                self.current_toggles[label] = (key, "1")
                self.cap.wait(0.3)
                try:
                    self.read_available()
                except BlockingIOError:
                    pass
                results.append(f"{label}=on (sent '{key}')")
            else:
                results.append(f"{label}=already-on")
        return "; ".join(results) if results else "no debug toggles found in banner"

    def toggles_to_restore(self):
        return [(label, key) for label, (key, state) in self.initial_toggles.items()
                if label not in SIMULATOR_LABELS
                and label in self.current_toggles
                and self.current_toggles[label][1] != state]

    def restore_debug_toggles(self):
        """TASK-1453: put every non-simulator toggle back in the state of the first
        banner. Bounded, and never changes the capture outcome."""
        if self.initial_toggles is None:
            self.cap.summary("Debug toggles: no toggle banner seen, nothing to restore.")
            return
        todo = self.toggles_to_restore()
        if not todo:
            self.cap.summary("Debug toggles: as found at capture start, nothing to restore.")
            return
        labels = ", ".join(label for label, _ in todo)
        if self.sock is None:
            # Reconnect once to read the real states; the device may have rebooted.
            try:
                self.sock = socket.create_connection((self.host, self.port), timeout=3)
                self.sock.setblocking(False)
                banner = self.read_banner_unstoppable(3)
                fresh = parse_toggles(banner)
                if not fresh:
                    raise ConnectionError("no toggle banner after reconnect")
                self.current_toggles = fresh
                todo = self.toggles_to_restore()
                if not todo:
                    self.cap.summary("Debug toggles: as found at capture start, nothing to restore.")
                    return
                labels = ", ".join(label for label, _ in todo)
            except Exception as exc:
                self.cap.summary(f"Debug toggles restore failed (device likely gone): {labels} ({exc})")
                self.close_socket()
                return
        done = []
        for label, key in todo:
            try:
                self.sock.sendall(key.encode("ascii"))
                time.sleep(0.3)
                try:
                    self.drain_unstoppable()
                except Exception:
                    pass
                done.append(label)
            except Exception as exc:
                failed = ", ".join(label for label, _ in todo if label not in done)
                if done:
                    self.cap.summary(f"Debug toggles restore: partial ({len(done)} of {len(todo)}): restored {', '.join(done)}; failed {failed} ({exc})")
                else:
                    self.cap.summary(f"Debug toggles restore failed (device likely gone): {failed} ({exc})")
                return
        self.cap.summary(f"Debug toggles restored to their state at capture start: {', '.join(done)}")

    def read_banner_unstoppable(self, timeout):
        """read_banner for the stop path: the stop event is already set."""
        chunks = []
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            ready, _, _ = select.select([self.sock], [], [], 0.1)
            if ready:
                data = self.sock.recv(4096)
                if not data:
                    break
                text = data.decode("ascii", "replace")
                self.writer.write(text)
                chunks.append(text)
                if BANNER_FOOTER.search("".join(chunks)):
                    break
        self.writer.flush()
        return "".join(chunks)

    def drain_unstoppable(self):
        while True:
            ready, _, _ = select.select([self.sock], [], [], 0)
            if not ready:
                break
            data = self.sock.recv(4096)
            if not data:
                break
            self.writer.write(data.decode("ascii", "replace"))
        self.writer.flush()

    # -- settings dump (TASK-1396) ---------------------------------------------
    def maybe_send_dump(self):
        """Send D once setup() is done: 'Setup finished!' was seen on this
        connection, or the health endpoint reports an uptime above 0 minutes."""
        if not self.dump_pending:
            return
        ready = self.setup_seen
        if not ready and time.monotonic() - self.last_setup_probe >= 5:
            self.last_setup_probe = time.monotonic()
            ok, up = self.health_probe()
            ready = ok and up is not None and up > 0
        if not ready:
            if not self.dump_waiting_reported:
                self.dump_waiting_reported = True
                self.cap.summary("Settings dump: waiting for 'Setup finished!' (or uptime > 0) before sending D.")
            return
        self.dump_pending = False
        # TASK-2013: never 'q'. It runs readSettings(true) on the device (handleDebug.ino) and re-applies
        # settings.ini over live state (an active preset dropped to none). A capture only reads.
        self.send_key_and_drain("D")
        self.cap.summary("Settings dump: sent 'D' (dump settings/state)")

    # -- connection management -----------------------------------------------
    def open_gap(self, why, start=None):
        if self.gap is None:
            self.gap = {"start_wall": start or self.last_byte_wall, "reason": why, "tries": 0, "failed": 0}

    def connect(self, attempt):
        timeout = self.effective_timeout(attempt)
        if not (self.gap is not None and self.gap["tries"] > 1):
            self.cap.summary(f"Telnet connect started: {self.host}:{self.port} (timeout {timeout}s)")
        self.sock = socket.create_connection((self.host, self.port), timeout=timeout)
        ka = apply_keepalive(self.sock)
        self.sock.setblocking(False)
        self.cap.summary(f"Telnet connected: {now_iso()}")
        if not self.keepalive_reported:
            self.keepalive_reported = True
            count = "fixed by Windows (10)" if os.name == "nt" else str(KEEPALIVE_COUNT)
            self.cap.summary(f"Telnet keepalive: idle {KEEPALIVE_IDLE}s interval {KEEPALIVE_INTERVAL}s count {count} (applied: {ka})")
        if self.gap is not None:
            self.gap["end_wall"] = datetime.now(timezone.utc).astimezone()
            self.gap["secs"] = int(round(self.gap["end_wall"].timestamp() - self.gap["start_wall"].timestamp()))
            g = self.gap
            self.writer.write(f"\n### capture: telnet reconnected after {g['secs']} s gap ({g['reason']}); "
                              f"gap start={g['start_wall'].isoformat(timespec='seconds')} "
                              f"end={g['end_wall'].isoformat(timespec='seconds')}\n")
            self.writer.flush()
            self.cap.gap("telnet.log", g["start_wall"], g["end_wall"], g["reason"])

    def after_connect(self):
        """Banner, toggles and the settings dump. Runs once the link is up, so a
        drop in here counts as a read failure, not as a failed connect."""
        banner = self.read_banner(self.base_timeout)
        self.setup_seen = SETUP_FINISHED in banner
        self.cap.summary(f"Debug toggle actions: {self.enable_debug_toggles(banner)}")
        self.dump_pending = True
        self.dump_waiting_reported = False
        self.last_setup_probe = 0.0
        self.maybe_send_dump()

    def close_socket(self):
        self.flush_partial()
        if self.sock is not None:
            try:
                self.sock.close()
            except Exception:
                pass
        self.sock = None

    def write_totals(self):
        if self.totals_written:
            return
        self.totals_written = True
        if self.gap is not None:
            self.gap_count += 1
            self.gap_total += int(round(time.time() - self.gap["start_wall"].timestamp()))
        self.cap.summary(f"Telnet gaps: {self.gap_count}, total {int(round(self.gap_total))} s")
        if self.gap is not None:
            self.cap.summary(f"Telnet gap still open at stop: since {self.gap['start_wall'].isoformat(timespec='seconds')} ({self.gap['reason']})")

    def run(self):
        try:
            self.writer = StreamWriter(self.cap.store, "telnet.log")
            self.cap.store.touch("telnet.log")
            self.loop()
            try:
                self.restore_debug_toggles()
            except Exception as exc:
                self.cap.summary(f"Debug toggles restore failed (device likely gone): {exc}")
            self.close_socket()
        except Exception as exc:
            self.cap.summary(f"Telnet capture: error - {exc}")
            self.cap.script_error(f"Telnet worker error: {type(exc).__name__}: {exc}")
        finally:
            self.close_socket()
            self.write_totals()

    def loop(self):
        state = {"attempts": 0, "next_connect": 0.0, "reason": None, "scan": ""}
        has_connected = False
        last_probe_mono = time.monotonic()
        last_uptime_min = None
        last_ok_probe_wall = self.last_byte_wall
        silent_probe_mono = time.monotonic()
        silent_done_at = None   # last_byte_mono of the silence already answered with a reconnect

        def drop(why, line, start=None):
            state["reason"] = why
            state["attempts"] = 0
            state["next_connect"] = time.monotonic() + self.post_disconnect_delay
            state["scan"] = ""
            self.dump_pending = False
            self.open_gap(why, start)
            self.cap.summary(line)
            self.close_socket()

        while not self.cap.stopping():
            if self.sock is None:
                if time.monotonic() < state["next_connect"]:
                    self.cap.wait(min(0.25, state["next_connect"] - time.monotonic()))
                    continue
                try:
                    state["attempts"] += 1
                    attempts = state["attempts"]
                    if self.gap is not None:
                        self.gap["tries"] += 1
                    if has_connected and (self.gap is None or self.gap["tries"] == 1):
                        suffix = f" after {state['reason']}" if state["reason"] else ""
                        self.cap.summary(f"Telnet reconnect attempt #{attempts} started{suffix} (timeout {self.effective_timeout(attempts)}s).")
                    self.connect(attempts)
                    state["scan"] = ""
                    if has_connected:
                        self.cap.summary(f"Telnet reconnected after {attempts} attempt(s): {now_iso()}")
                    if self.gap is not None:
                        g = self.gap
                        self.cap.summary(f"Telnet gap: {g['start_wall'].isoformat(timespec='seconds')} -> {g['end_wall'].isoformat(timespec='seconds')} ({g['secs']} s, {g['failed']} failed connect attempts, {g['reason']})")
                        self.gap_count += 1
                        self.gap_total += g["secs"]
                        self.gap = None
                    has_connected = True
                    state["attempts"] = 0
                    state["reason"] = None
                    last_probe_mono = time.monotonic()
                    last_uptime_min = None
                except Exception as exc:
                    state["next_connect"] = time.monotonic() + self.reconnect_delay
                    attempts = state["attempts"]
                    if self.gap is not None:
                        self.gap["failed"] += 1
                    if self.gap is None or self.gap["failed"] == 1:
                        self.cap.summary(f"Telnet connect attempt #{attempts} failed (timeout {self.effective_timeout(attempts)}s): {exc} Retrying in {self.reconnect_delay:g}s (further failed attempts of this gap are counted, not listed).")
                    self.close_socket()
                    continue
                try:
                    self.after_connect()
                except Exception as exc:
                    drop("read failed", f"Telnet read failed: {exc}; waiting {self.post_disconnect_delay:g}s before reconnect attempts.")
                continue

            try:
                text = self.read_available()
                if text:
                    state["scan"] = (state["scan"] + text)[-512:]
                    if SETUP_FINISHED in state["scan"]:
                        self.setup_seen = True
                    if REBOOT_MARKER.search(state["scan"]):
                        drop("ESP.restart() marker captured",
                             f"Telnet captured ESP.restart(); waiting {self.post_disconnect_delay:g}s before reconnect attempts.")
                        continue
                ready, _, _ = select.select([self.sock], [], [], 0)
                if ready and not self.sock.recv(1, socket.MSG_PEEK):
                    drop("connection closed",
                         f"Telnet disconnected; waiting {self.post_disconnect_delay:g}s before reconnect attempts.")
                    continue
                self.maybe_send_dump()
            except BlockingIOError:
                pass
            except Exception as exc:
                drop("read failed", f"Telnet read failed: {exc}; waiting {self.post_disconnect_delay:g}s before reconnect attempts.")
                continue

            # Silence watchdog: a quiet device is only disconnected when it fails the
            # health probe or its uptime went down (it rebooted).
            if self.idle_check > 0 and self.sock is not None:
                quiet_for = time.monotonic() - max(self.last_byte_mono, last_probe_mono)
                if quiet_for >= self.idle_check:
                    ok, up = self.health_probe()
                    last_probe_mono = time.monotonic()
                    # The device was last known alive at the later of the last telnet
                    # byte and the last successful probe: a watchdog gap starts there.
                    known_alive = max(self.last_byte_wall, last_ok_probe_wall)
                    if not ok:
                        drop("health probe failed",
                             f"Telnet silent for {self.idle_check}s and the health probe failed; reconnecting.",
                             known_alive)
                        continue
                    if up is not None and last_uptime_min is not None and up < last_uptime_min:
                        drop("device rebooted (uptime reset)",
                             f"Telnet silent for {self.idle_check}s and the uptime went down ({last_uptime_min} -> {up} min); reconnecting.",
                             known_alive)
                        continue
                    last_ok_probe_wall = datetime.now(timezone.utc).astimezone()
                    if up is not None:
                        last_uptime_min = up

            # TASK-3009: open socket, healthy device, but no byte for N: the stream is dead on the way (will_85903:
            # five hours of silence). Reconnect once per silence; the gap starts at the last byte.
            if (self.silent_reconnect > 0 and self.sock is not None and self.last_byte_mono != silent_done_at
                    and time.monotonic() - self.last_byte_mono >= self.silent_reconnect
                    and time.monotonic() - silent_probe_mono >= self.silent_reconnect):
                ok, _up = self.health_probe()
                silent_probe_mono = time.monotonic()
                if ok:
                    silent_done_at = self.last_byte_mono
                    quiet = describe_silence(self.silent_reconnect)
                    drop(f"stream silent {quiet}, health probe OK",
                         f"Telnet silent for {quiet} while the health probe answers; reconnecting.",
                         self.last_byte_wall)
                    continue

            self.cap.wait(0.1)


# --------------------------------------------------------------------------- #
# MQTT (paho-mqtt from the vendored wheel)
# --------------------------------------------------------------------------- #

def load_paho():
    """Import paho-mqtt from the vendored wheel (zipimport), else from site-packages. The wheel is looked up in vendor/ next to this
    file (the flash zip) and then next to this file itself (the loose release assets are one flat folder); vendor/ wins."""
    for wheel in (HERE / "vendor" / PAHO_WHEEL, HERE / PAHO_WHEEL):
        if wheel.is_file():
            if str(wheel) not in sys.path:
                sys.path.insert(0, str(wheel))
            break
    import paho.mqtt.client as mqtt  # noqa: E402
    return mqtt


class MqttCapture:
    """Subscribes like `mosquitto_sub -v`: one 'topic payload' line per message."""

    def __init__(self, cap, host, port, topics, username, password, keep=None):
        self.cap = cap
        self.host = host
        self.port = port
        self.topics = [topics] if isinstance(topics, str) else list(topics)   # TASK-1988: one or more filters
        self.topic = ", ".join(self.topics)
        self.keep = keep            # TASK-1988: per-message check before a line is written (None: keep all)
        self.dropped = 0
        self.username = username
        self.password = password
        self.client = None
        self.log = None
        self.err = None
        self.messages = 0
        self.written = 0            # TASK-3006: messages that reached mqtt.log
        self.connected_once = False
        self.gap_start = None
        self.gap_reason = None

    def errline(self, line):
        try:
            self.err.write(f"{now_iso()}  {line}\n")
            self.err.flush()
        except Exception:
            pass

    def start(self):
        mqtt = load_paho()
        self.log = StreamWriter(self.cap.store, "mqtt.log")
        self.cap.store.touch("mqtt.log")
        self.err = open(self.cap.path("mqtt.stderr.log"), "a", encoding="utf-8", errors="replace")
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                             client_id=f"otgw-capture-{os.getpid()}", protocol=mqtt.MQTTv311)
        if self.username:
            client.username_pw_set(self.username, self.password or None)

        def on_connect(c, userdata, flags, reason_code, properties):
            if reason_code.is_failure:
                self.errline(f"Connection refused: {reason_code}")
                return
            c.subscribe([(t, 0) for t in self.topics])
            if not self.connected_once:
                self.connected_once = True
                self.cap.summary(f"MQTT connected: {self.host}:{self.port}, subscribed to '{self.topic}'")
            else:
                self.cap.summary(f"MQTT reconnected: {now_iso()}")
                if self.gap_start is not None:
                    end = datetime.now().astimezone()
                    secs = int(round(end.timestamp() - self.gap_start.timestamp()))
                    self.log.write(f"### capture: mqtt reconnected after {secs} s gap ({self.gap_reason}); "
                                   f"gap start={self.gap_start.isoformat(timespec='seconds')} "
                                   f"end={end.isoformat(timespec='seconds')}\n")
                    self.cap.gap("mqtt.log", self.gap_start, end, self.gap_reason)
                    self.gap_start = None

        def on_disconnect(c, userdata, flags, reason_code, properties):
            if not self.cap.stopping():
                self.errline(f"Disconnected: {reason_code}; paho reconnects")
                if self.connected_once and self.gap_start is None:
                    self.gap_start = datetime.now().astimezone()
                    self.gap_reason = f"disconnected: {reason_code}"

        def on_connect_fail(c, userdata):
            self.errline(f"Connect to {self.host}:{self.port} failed; retrying")

        def on_message(c, userdata, msg):
            self.handle(msg.topic, msg.payload, msg.retain)

        client.on_connect = on_connect
        client.on_disconnect = on_disconnect
        client.on_connect_fail = on_connect_fail
        client.on_message = on_message
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        client.connect_async(self.host, self.port, keepalive=60)
        client.loop_start()
        self.client = client

    def handle(self, topic, payload_bytes, retain=False):
        """One received message: written to mqtt.log unless keep() says it is another device's (TASK-1988)."""
        if self.keep is not None and not self.keep(topic):
            self.dropped += 1
            return
        self.messages += 1                          # received
        try:
            payload = payload_bytes.decode("utf-8", "replace")
            if self.cap.store.hourly:
                payload = payload.replace("\r", "\\r").replace("\n", "\\n")
                stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
                ok = self.log.write(f"{stamp}\t{int(bool(retain))}\t{topic}\t{payload}\n")
            else:
                ok = self.log.write(f"{topic} {payload}\n")
        except Exception:
            ok = False
        if ok:
            self.written += 1                        # TASK-3006: only what reached mqtt.log

    def stop(self):
        if self.client is not None:
            try:
                self.client.disconnect()
            except Exception:
                pass
            try:
                self.client.loop_stop()
            except Exception:
                pass
        try:
            if self.err:
                self.err.close()
        except Exception:
            pass
        if self.gap_start is not None:
            self.cap.summary(f"MQTT gap still open at stop: since {self.gap_start.isoformat(timespec='seconds')} ({self.gap_reason})")
        # TASK-3006: received and written are reported apart; will_85903's summary said 143483 "written" while the
        # store had failed on every write for hours.
        lost = self.messages - self.written
        self.cap.summary(f"MQTT capture: {self.messages} message(s) received, {self.written} written to mqtt.log."
                         + (f" WARNING: {lost} message(s) NOT written (write errors, see TOOL ERRORS)." if lost > 0 else "")
                         + (f" {self.dropped} message(s) of other devices on the broker not recorded."
                            if self.keep is not None else ""))


# --------------------------------------------------------------------------- #
# Browser devtools over CDP (headless Edge/Chrome/Chromium)
# --------------------------------------------------------------------------- #

def find_browser(explicit):
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    candidates = []
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")):
            if base:
                candidates += [os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                               os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    elif sys.platform == "darwin":
        for base in ("/Applications", os.path.expanduser("~/Applications")):
            candidates += [f"{base}/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                           f"{base}/Google Chrome.app/Contents/MacOS/Google Chrome",
                           f"{base}/Chromium.app/Contents/MacOS/Chromium"]
    for path in candidates:
        if os.path.isfile(path):
            return path
    import shutil
    for name in ("msedge", "microsoft-edge", "microsoft-edge-stable", "chrome", "google-chrome",
                 "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def port_is_free(port):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def select_debug_port(preferred):
    for port in range(preferred, min(preferred + 12, 65536)):
        if port_is_free(port):
            return port
    return preferred


def windows_kill_on_close_job(proc):
    """Put the browser in a job that Windows kills when this process ends, also
    when it is killed hard or its console window is closed. Returns the handle,
    which must stay open for the life of the capture."""
    if os.name != "nt":
        return None
    try:
        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", ctypes.c_uint32), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", ctypes.c_uint32),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", ctypes.c_uint32),
                        ("SchedulingClass", ctypes.c_uint32)]

        class EXTENDED(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = ctypes.c_void_p
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return None
        info = EXTENDED()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            kernel32.CloseHandle(job)
            return None
        handle = kernel32.OpenProcess(0x0001 | 0x0100, False, proc.pid)  # TERMINATE | SET_QUOTA
        if not handle:
            kernel32.CloseHandle(job)
            return None
        ok = kernel32.AssignProcessToJobObject(job, handle)
        kernel32.CloseHandle(handle)
        if not ok:
            kernel32.CloseHandle(job)
            return None
        return job
    except Exception:
        return None


def _linux_die_with_parent():
    """preexec_fn: Linux sends SIGTERM to the browser when the capture dies."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    except Exception:
        pass


class WebSocket:
    """Minimal RFC 6455 client: enough for the local CDP endpoint."""

    def __init__(self, url):
        rest = url.split("://", 1)[1]
        host_port, path = rest.split("/", 1)
        host, port = host_port, 80
        if ":" in host_port:
            host, port_text = host_port.rsplit(":", 1)
            port = int(port_text)
        self.sock = socket.create_connection((host, port), timeout=10)
        self.sock.settimeout(1)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (f"GET /{path} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\n"
                   f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(request.encode("ascii"))
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("websocket closed during upgrade")
            response += chunk
        if b" 101 " not in response.split(b"\r\n", 1)[0]:
            raise RuntimeError("websocket upgrade failed")
        # TASK-1922: frames the server sent right after the 101 can arrive in the same recv() as the
        # header (a loaded host, or a device that logs at once). Keep them for the frame reader.
        self._pending = response.split(b"\r\n\r\n", 1)[1]

    def send_json(self, payload):
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        length = len(data)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        self.sock.sendall(bytes(header) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def send_pong(self, payload=b""):
        mask = os.urandom(4)
        self.sock.sendall(bytes([0x8A, 0x80 | len(payload)]) + mask +
                          bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def recv_text(self):
        chunks = []
        while True:
            self._in_frame = False
            first = self._read_exact(2)
            self._in_frame = True
            fin, opcode = first[0] & 0x80, first[0] & 0x0F
            masked, length = first[1] & 0x80, first[1] & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else b""
            data = self._read_exact(length) if length else b""
            if masked:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if opcode == 8:
                return None
            if opcode == 9:
                self.send_pong(data[:125])
                continue
            if opcode in (1, 0):
                chunks.append(data)
            if fin:
                return b"".join(chunks).decode("utf-8", "replace")

    def _read_exact(self, count):
        data = self._pending[:count]
        self._pending = self._pending[count:]
        started = time.monotonic()
        while len(data) < count:
            try:
                chunk = self.sock.recv(count - len(data))
            except socket.timeout:
                # A timeout between frames is the caller's idle tick. Inside a frame it must not
                # lose the bytes already read (TASK-1503), so keep reading for up to 10 s.
                if (data or getattr(self, "_in_frame", False)) and time.monotonic() - started < 10:
                    continue
                raise
            if not chunk:
                raise ConnectionError("websocket closed")
            data += chunk
        return data

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


class BrowserCapture(threading.Thread):
    def __init__(self, cap, browser_path, device_url, debug_port, profile_dir):
        super().__init__(name="browser", daemon=True)
        self.cap = cap
        self.browser_path = browser_path
        self.device_url = device_url
        self.debug_port = debug_port
        self.profile_dir = profile_dir
        self.proc = None
        self.job = None
        self.result = "Browser capture: completed normally."

    def log(self, line):
        self.cap.store.write("browser.log", f"{clock()}  {line}\n")

    def run(self):
        ws = None
        stderr_handle = None
        requests = {}
        cdp_id = [0]
        reconnects = 0

        def send(method, params=None):
            cdp_id[0] += 1
            payload = {"id": cdp_id[0], "method": method}
            if params:
                payload["params"] = params
            ws.send_json(payload)

        try:
            stderr_handle = open(self.cap.path("browser.stderr.log"), "ab")
            attached_once = False
            failures = 0
            while not self.cap.stopping():
                try:
                    if self.proc is None or self.proc.poll() is not None:
                        if attached_once:
                            self.log("browser process is gone; starting it again")
                        self.launch_browser(stderr_handle)
                    ws_url = self.find_page_target()
                    if ws_url is None:
                        if attached_once:
                            break
                        self.result = "Browser capture: stopped before CDP page target was ready."
                        self.log("stop requested before cdp page target was ready")
                        return
                    self.log(f"cdp websocket: {ws_url}")
                    ws = WebSocket(ws_url)
                    self.log("cdp connected")
                    for method in ("Network.enable", "Runtime.enable", "Log.enable", "Page.enable"):
                        send(method)
                    send("Page.navigate", {"url": self.device_url})
                    self.log(f"domains enabled; navigating to {self.device_url}")
                    if attached_once:
                        reconnects += 1
                        self.log("reconnected")
                        self.cap.summary(f"Browser capture: reconnected {now_iso()} (re-attached to the page target, "
                                         f"reconnect #{reconnects})")
                    attached_once = True
                    failures = 0
                    self.pump(ws, requests)
                    if self.cap.stopping():
                        break
                    raise ConnectionError("websocket closed by the browser")
                except Exception as exc:
                    # TASK-2979: before the first attach a failure ends the capture as before; once the page was
                    # attached, a CDP error (websocket closed, browser gone) is retried with a back-off until the
                    # run stops. The telnet and MQTT recorders reconnect the same way.
                    if not attached_once:
                        raise
                    failures += 1
                    self.flush_pending(requests)
                    if ws is not None:
                        ws.close()
                        ws = None
                    delay = min(2 ** min(failures - 1, 5), 30)
                    if failures == 1 or failures % 10 == 0:
                        self.cap.script_error(f"browser capture: {type(exc).__name__}: {exc}; re-attaching "
                                              f"(attempt {failures}, next try in {delay}s)")
                    self.log(f"[worker-error] {exc}; re-attaching in {delay}s (attempt {failures})")
                    self.cap.wait(delay)

            self.flush_pending(requests)
            self.log("stop requested; closing capture")
            if reconnects:
                self.result = f"Browser capture: completed normally ({reconnects} reconnect(s) after a CDP error)."
        except Exception as exc:
            self.result = f"Browser capture: error - {exc}"
            try:
                self.log(f"[worker-error] {exc}")
            except Exception:
                pass
        finally:
            if ws:
                ws.close()
            self.stop_browser()
            if stderr_handle:
                try:
                    stderr_handle.close()
                except Exception:
                    pass
            self.cap.summary(self.result)

    def launch_browser(self, stderr_handle):
        self.log(f"browser executable: {self.browser_path}")
        self.log(f"device url: {self.device_url}   cdp port: {self.debug_port}")
        args = [self.browser_path, "--headless=new", "--disable-gpu", "--no-first-run",
                "--no-default-browser-check", "--disable-extensions", "--disable-background-networking",
                "--mute-audio",
                # Quiet Chromium's own stderr sink (task-manager fallback, USB
                # device_event_log, SmartScreen DNS timeout); browser.log is unaffected.
                "--disable-logging", "--log-level=3", "--disable-features=msSmartScreenProtection",
                "--remote-allow-origins=*", f"--remote-debugging-port={self.debug_port}",
                f"--user-data-dir={self.profile_dir}", "about:blank"]
        popen_kwargs = {"stdout": subprocess.DEVNULL, "stderr": stderr_handle, "stdin": subprocess.DEVNULL}
        if sys.platform.startswith("linux"):
            popen_kwargs["preexec_fn"] = _linux_die_with_parent
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(args, **popen_kwargs)
        self.job = windows_kill_on_close_job(self.proc)

    def find_page_target(self):
        """The CDP websocket URL of the page target; None when a stop came first."""
        ws_url = None
        deadline = time.monotonic() + 15
        while not self.cap.stopping() and time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.debug_port}/json", timeout=1) as response:
                    targets = json.loads(response.read().decode("utf-8"))
                for target in targets:
                    if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                        ws_url = target["webSocketDebuggerUrl"]
                        break
                if ws_url:
                    break
            except Exception:
                self.cap.wait(0.3)
            self.cap.wait(0.2)
        if not ws_url:
            if self.cap.stopping():
                return None
            raise RuntimeError(f"CDP page target not found on port {self.debug_port} within 15s")
        return ws_url

    def flush_pending(self, requests):
        for record in requests.values():
            status = record["status"] or "no-response"
            self.log(f"[net] PENDING     {status:>3}  {record['url']}  (started, never finished)")
        requests.clear()

    def pump(self, ws, requests):
        """Read CDP events until a stop request (returns) or the websocket ends (returns or raises)."""
        while not self.cap.stopping():
            try:
                text = ws.recv_text()
            except socket.timeout:
                continue
            if text is None:
                return
            try:
                evt = json.loads(text)
            except Exception:
                continue
            method = evt.get("method")
            params = evt.get("params", {})
            if method == "Runtime.consoleAPICalled":
                parts = []
                for arg in params.get("args", []):
                    if "value" in arg:
                        parts.append(str(arg["value"]))
                    elif arg.get("description"):
                        parts.append(str(arg["description"]))
                    elif arg.get("unserializableValue"):
                        parts.append(str(arg["unserializableValue"]))
                    else:
                        parts.append(f"[{arg.get('type', 'unknown')}]")
                self.log(f"[console.{params.get('type', 'log')}] " + " ".join(parts))
            elif method == "Runtime.exceptionThrown":
                details = params.get("exceptionDetails", {})
                exc = details.get("exception", {})
                self.log("[exception] " + str(exc.get("description") or details.get("text") or "unknown exception"))
            elif method == "Log.entryAdded":
                entry = params.get("entry", {})
                where = f" ({entry.get('url')})" if entry.get("url") else ""
                self.log(f"[log.{entry.get('level')}] {entry.get('text')}{where}")
            elif method == "Network.requestWillBeSent":
                rid = params.get("requestId")
                if rid:
                    requests[rid] = {"url": params.get("request", {}).get("url", ""),
                                     "start": float(params.get("timestamp", 0)), "status": ""}
            elif method == "Network.responseReceived":
                rid = params.get("requestId")
                if rid in requests:
                    requests[rid]["status"] = str(params.get("response", {}).get("status", ""))
            elif method == "Network.loadingFinished":
                record = requests.pop(params.get("requestId"), None)
                if record:
                    ms = int((float(params.get("timestamp", 0)) - record["start"]) * 1000)
                    self.log(f"[net] {ms:6d} ms  {record['status']:>3}  {record['url']}")
            elif method == "Network.loadingFailed":
                record = requests.pop(params.get("requestId"), None)
                if record:
                    self.log(f"[net] FAILED      {params.get('errorText')}  {record['url']}")

    def stop_browser(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=3)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass


# --------------------------------------------------------------------------- #
# Browser capture through Safari (macOS): safaridriver, W3C WebDriver
# --------------------------------------------------------------------------- #

SAFARIDRIVER = "/usr/bin/safaridriver"

# Installed in the page with WebDriver execute/sync once the page has loaded,
# and again after every reload (classic WebDriver has no script that runs
# before the page's own scripts). It queues console output, uncaught errors,
# fetch/XHR timings and WebSocket open/close/error events in window.__otgwCap.
# Requests made before the hook (the page load itself, the first WebSocket)
# show up through the Resource Timing entries that SAFARI_POLL_JS reports.
SAFARI_HOOK_JS = r"""
if (window.__otgwCap) { return 'present'; }
var C = window.__otgwCap = {q: [], ri: 0, hookT: performance.now(), dropped: 0};
try { performance.setResourceTimingBufferSize(2000); } catch (e) {}
function push(k, m) { if (C.q.length < 5000) { C.q.push([Date.now(), k, String(m)]); } else { C.dropped++; } }
function fmt(a) {
  try {
    return Array.prototype.map.call(a, function (x) {
      if (x instanceof Error) { return x.stack || String(x); }
      if (x !== null && typeof x === 'object') { try { return JSON.stringify(x); } catch (e) { return String(x); } }
      return String(x);
    }).join(' ');
  } catch (e) { return '[unprintable]'; }
}
['log', 'info', 'warn', 'error', 'debug'].forEach(function (l) {
  var o = console[l];
  console[l] = function () { push('console.' + l, fmt(arguments)); return o.apply(console, arguments); };
});
window.addEventListener('error', function (e) {
  var t = e.target;
  if (t && t !== window && (t.src || t.href)) { push('resource-error', (t.tagName || '') + ' ' + (t.src || t.href)); }
  else { push('exception', (e.error && e.error.stack ? e.error.stack : (e.message || 'error')) + ' at ' + (e.filename || '') + ':' + (e.lineno || '') + ':' + (e.colno || '')); }
}, true);
window.addEventListener('unhandledrejection', function (e) {
  var r = e.reason; push('unhandledrejection', r && r.stack ? r.stack : String(r));
});
var of = window.fetch;
if (of) {
  window.fetch = function (input, init) {
    var url = (typeof input === 'string') ? input : ((input && input.url) || String(input));
    var m = (init && init.method) || (input && input.method) || 'GET';
    var t = performance.now();
    return of.apply(this, arguments).then(function (r) {
      push('net', Math.round(performance.now() - t) + '|' + r.status + '|' + m + ' ' + url); return r;
    }, function (err) {
      push('net-fail', Math.round(performance.now() - t) + '|' + m + ' ' + url + '|' + err); throw err;
    });
  };
}
var XO = XMLHttpRequest.prototype.open, XS = XMLHttpRequest.prototype.send;
XMLHttpRequest.prototype.open = function (m, u) { this.__otgw = [m, u]; return XO.apply(this, arguments); };
XMLHttpRequest.prototype.send = function () {
  var x = this, t = performance.now(), d = x.__otgw || ['?', '?'];
  x.addEventListener('loadend', function () {
    push(x.status ? 'net' : 'net-fail', Math.round(performance.now() - t) + '|' + x.status + '|' + d[0] + ' ' + d[1]);
  });
  return XS.apply(this, arguments);
};
var OW = window.WebSocket;
if (OW) {
  var W = function (u, p) {
    var s = (p === undefined) ? new OW(u) : new OW(u, p);
    push('ws', 'new ' + u);
    s.addEventListener('open', function () { push('ws', 'open ' + u); });
    s.addEventListener('close', function (e) { push('ws', 'close ' + u + ' code=' + e.code + ' clean=' + e.wasClean); });
    s.addEventListener('error', function () { push('ws', 'error ' + u); });
    return s;
  };
  W.prototype = OW.prototype;
  ['CONNECTING', 'OPEN', 'CLOSING', 'CLOSED'].forEach(function (k) { W[k] = OW[k]; });
  window.WebSocket = W;
}
return 'installed';
"""

# Drains the queue and reports Resource Timing entries not reported yet. A
# fetch/XHR entry that started after the hook is skipped: the hook logged it.
# Only requests to the gateway itself are listed; requests to other sites (the
# user's Safari extensions run in this session) are only counted.
SAFARI_POLL_JS = r"""
var C = window.__otgwCap;
if (!C) { return null; }
var q = C.q.splice(0, C.q.length), res = [], nav = null;
var e = performance.getEntriesByType('resource');
var other = 0;
for (var i = C.ri; i < e.length; i++) {
  var x = e[i];
  if ((x.initiatorType === 'fetch' || x.initiatorType === 'xmlhttprequest') && x.startTime >= C.hookT) { continue; }
  if (x.name.indexOf(location.origin + '/') !== 0) { other++; continue; }
  res.push([Math.round(performance.timeOrigin + x.startTime), Math.round(x.duration), x.responseStatus || 0,
            x.initiatorType || '', x.name, x.transferSize || 0]);
}
C.ri = e.length;
if (!C.navDone) {
  C.navDone = true;
  var n = performance.getEntriesByType('navigation')[0];
  if (n) { nav = [Math.round(performance.timeOrigin), Math.round(n.duration), n.responseStatus || 0, n.type || '',
                  Math.round(n.domContentLoadedEventEnd), Math.round(n.loadEventEnd)]; }
}
var d = C.dropped; C.dropped = 0;
return {q: q, res: res, nav: nav, href: location.href, dropped: d, other: other};
"""


def find_safaridriver(explicit=None):
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    if sys.platform == "darwin" and os.path.isfile(SAFARIDRIVER) and os.access(SAFARIDRIVER, os.X_OK):
        return SAFARIDRIVER
    return None


def _ms_clock(epoch_ms):
    try:
        return datetime.fromtimestamp(epoch_ms / 1000.0).strftime("%H:%M:%S.%f")[:-3]
    except Exception:
        return clock()


class SafariCapture(threading.Thread):
    """Browser capture for macOS without Chromium: drives Safari through
    safaridriver (W3C WebDriver, stdlib HTTP only). Safari has no headless
    mode, so a separate automation window opens for the length of the capture.
    Needs 'Allow Remote Automation' (Safari, Develop menu) or a one-time
    `safaridriver --enable`."""

    POLL_SECONDS = 1.0

    def __init__(self, cap, driver_path, device_url, port):
        super().__init__(name="browser", daemon=True)
        self.cap = cap
        self.driver_path = driver_path
        self.device_url = device_url
        self.port = port
        self.proc = None
        self.session = None
        self.profile_dir = None   # main() removes it for the Chromium capture; nothing to remove here
        self.result = "Browser capture (Safari): completed normally."

    def log(self, line, stamp=None):
        self.cap.store.write("browser.log", f"{stamp or clock()}  {line}\n")

    def _wd(self, method, path, body=None, timeout=10):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            try:
                payload = json.loads(exc.read().decode("utf-8") or "{}")
            except Exception:
                payload = {}
            value = payload.get("value") if isinstance(payload, dict) else None
            if isinstance(value, dict) and value.get("message"):
                raise RuntimeError(f"{value.get('error', 'webdriver error')}: {value['message']}") from None
            raise RuntimeError(f"webdriver HTTP {exc.code} on {method} {path}") from None
        return payload.get("value") if isinstance(payload, dict) else None

    def _exec(self, script):
        return self._wd("POST", f"/session/{self.session}/execute/sync", {"script": script, "args": []}, timeout=15)

    def _emit(self, data):
        if data.get("nav"):
            t, dur, status, kind, dcl, load = data["nav"]
            self.log(f"[nav] {kind or 'navigate'} status {status or '?'}  load {load} ms  DOMContentLoaded {dcl} ms  "
                     f"total {dur} ms  {data.get('href', '')}", _ms_clock(t))
        for t, dur, status, kind, url, size in data.get("res") or []:
            self.log(f"[res] {dur:6d} ms  {status or '---':>3}  {kind:<14} {size:>7} B  {url}", _ms_clock(t))
        for t, kind, msg in data.get("q") or []:
            stamp = _ms_clock(t)
            if kind == "net":
                ms, status, what = (msg.split("|", 2) + ["", ""])[:3]
                self.log(f"[net] {int(ms):6d} ms  {status:>3}  {what}", stamp)
            elif kind == "net-fail":
                ms, what, err = (msg.split("|", 2) + ["", ""])[:3]
                self.log(f"[net] FAILED {int(ms):6d} ms  {err}  {what}", stamp)
            elif kind.startswith("console."):
                self.log(f"[{kind}] {msg}", stamp)
            else:
                self.log(f"[{kind}] {msg}", stamp)
        if data.get("other"):
            self.log(f"[res] {data['other']} request(s) to other sites not logged (browser extensions, CDNs)")
        if data.get("dropped"):
            self.log(f"[capture] {data['dropped']} event(s) dropped: page queue full")

    def run(self):
        stderr_handle = None
        try:
            self.log(f"browser: Safari via {self.driver_path}")
            self.log(f"device url: {self.device_url}   webdriver port: {self.port}")
            stderr_handle = open(self.cap.path("browser.stderr.log"), "ab")
            self.proc = subprocess.Popen([self.driver_path, "--port", str(self.port)], stdout=subprocess.DEVNULL,
                                         stderr=stderr_handle, stdin=subprocess.DEVNULL)
            deadline = time.monotonic() + 15
            ready = False
            while not self.cap.stopping() and time.monotonic() < deadline:
                if self.proc.poll() is not None:
                    raise RuntimeError(f"safaridriver exited with code {self.proc.returncode} (see browser.stderr.log)")
                try:
                    status = self._wd("GET", "/status", timeout=2) or {}
                    if status.get("ready", True):
                        ready = True
                        break
                except Exception:
                    pass
                self.cap.wait(0.3)
            if not ready:
                if self.cap.stopping():
                    self.result = "Browser capture (Safari): stopped before safaridriver was ready."
                    return
                raise RuntimeError(f"safaridriver did not answer on port {self.port} within 15s")
            try:
                value = self._wd("POST", "/session", {"capabilities": {"alwaysMatch": {"browserName": "safari"}}},
                                 timeout=60)
            except RuntimeError as exc:
                if "remote automation" in str(exc).lower():
                    raise RuntimeError("Safari refused the session: switch on Safari > Settings > Advanced > "
                                       "'Show features for web developers', then Develop > 'Allow Remote Automation' "
                                       f"(or run `safaridriver --enable` once). Detail: {exc}") from None
                raise
            self.session = (value or {}).get("sessionId")
            if not self.session:
                raise RuntimeError(f"safaridriver returned no session id: {value}")
            caps = (value or {}).get("capabilities", {})
            self.log(f"webdriver session {self.session}: {caps.get('browserName', 'safari')} "
                     f"{caps.get('browserVersion', '')} on {caps.get('platformName', '')}")
            self._wd("POST", f"/session/{self.session}/url", {"url": self.device_url}, timeout=60)
            self.log(f"navigated to {self.device_url}")
            self.log(f"hook: {self._exec(SAFARI_HOOK_JS)} (console, errors, fetch/XHR, WebSocket; "
                     "earlier requests come from Resource Timing as [res])")

            while not self.cap.stopping():
                try:
                    data = self._exec(SAFARI_POLL_JS)
                    if data is None:
                        self.log("[nav] page reloaded or navigated; hook re-installed")
                        self._exec(SAFARI_HOOK_JS)
                        data = self._exec(SAFARI_POLL_JS)
                    if data:
                        self._emit(data)
                except Exception as exc:
                    self.log(f"[capture] poll failed: {exc}")
                    if self.proc.poll() is not None:
                        raise RuntimeError("safaridriver stopped during the capture") from None
                    self.cap.wait(2)
                self.cap.wait(self.POLL_SECONDS)
            try:
                data = self._exec(SAFARI_POLL_JS)
                if data:
                    self._emit(data)
            except Exception:
                pass
            self.log("stop requested; closing capture")
        except Exception as exc:
            self.result = f"Browser capture (Safari): error - {exc}"
            try:
                self.log(f"[worker-error] {exc}")
            except Exception:
                pass
        finally:
            self.stop_browser()
            if stderr_handle:
                try:
                    stderr_handle.close()
                except Exception:
                    pass
            self.cap.summary(self.result)

    def stop_browser(self):
        if self.session:
            session, self.session = self.session, None
            try:
                self._wd("DELETE", f"/session/{session}", timeout=10)
            except Exception:
                pass
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=3)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass


# --------------------------------------------------------------------------- #
# Crash log + reboot_log.txt polling
# --------------------------------------------------------------------------- #

def find_bootcount(obj):
    """The device bootcount from a parsed device/info answer (it sits in a nested object), or None."""
    if isinstance(obj, dict):
        v = obj.get("bootcount")
        if isinstance(v, int) and not isinstance(v, bool):
            return v
        for child in obj.values():
            r = find_bootcount(child)
            if r is not None:
                return r
    return None


class CrashlogCapture(threading.Thread):
    """TASK-3169 (mitigation for TASK-3168): the crash log and /reboot_log.txt are flash reads on the device. gruijter's beta.474 task
    watchdog hit the crashlog route while this tool polled it every 30 s (2 x 2,880 flash reads in 24 h). A new crash can only appear
    after a restart, and a restart moves bootcount (device/info, a RAM answer), so both are read at the start, whenever bootcount
    changed since the last poll, and once more at the stop; the poll itself only reads device/info. always=True (--crashlog-always)
    restores the old poll of both on every interval."""

    def __init__(self, cap, crashlog_url, reboot_log_url, poll_seconds, info_url=None, always=False):
        super().__init__(name="crashlog", daemon=True)
        self.cap = cap
        self.crashlog_url = crashlog_url
        self.reboot_log_url = reboot_log_url
        self.poll_seconds = poll_seconds
        self.always = always
        if info_url is None and "/device/crashlog" in crashlog_url:
            info_url = crashlog_url.replace("/device/crashlog", "/device/info")
        self.info_url = info_url
        self.last_crash = None
        self.last_reboot = None
        self.reads = 0

    def log(self, line):
        self.cap.store.write("crashlog.log", f"{clock()}  {line}\n")

    def get(self, url):
        result = None
        for attempt in range(2):
            with HTTP_SLOT:
                status, body, err, _ctype = http_get(url, 10)
            result = (status, body.decode("utf-8", "replace"), err)
            if status is not None:
                return result
            if attempt == 0 and not self.cap.stopping():
                self.cap.wait(1.5)
        return result

    def read_bootcount(self):
        """bootcount from device/info (RAM on the device), or None when it cannot be read."""
        if not self.info_url:
            return None
        status, body, _error = self.get(self.info_url)
        if status != 200 or not body:
            return None
        try:
            return find_bootcount(json.loads(body))
        except ValueError:
            return None

    def read_logs(self, tag):
        """The two flash reads: the crash-log route and /reboot_log.txt. Logs only what changed."""
        self.reads += 1
        status, body, error = self.get(self.crashlog_url)
        if status == 200 and body:
            trimmed = body.strip()
            if trimmed != self.last_crash:
                self.log(f"[crashlog {tag} CHANGED] {trimmed}")
                self.last_crash = trimmed
        elif status is not None:
            marker = f"status-{status}"
            if marker != self.last_crash:
                self.log(f"[crashlog {tag}] HTTP {status} (endpoint unavailable on this firmware?)")
                self.last_crash = marker
        else:
            self.log(f"[crashlog {tag}] request failed after retry: {error}")

        status, body, error = self.get(self.reboot_log_url)
        if status == 200 and body:
            trimmed = body.strip()
            if trimmed and trimmed != self.last_reboot:
                self.log(f"[reboot_log.txt {tag} CHANGED]")
                for line in trimmed.splitlines():
                    if line.strip():
                        self.log(f"  | {line}")
                self.last_reboot = trimmed
        elif status is None:
            self.log(f"[reboot_log.txt {tag}] request failed after retry: {error}")

    def run(self):
        result = "Crash-log capture: completed normally."
        polls = 0
        last_boot = None
        try:
            self.log(f"crashlog endpoint: {self.crashlog_url}")
            self.log(f"reboot-log file:   {self.reboot_log_url}")
            if self.always:
                self.log(f"poll interval:     {self.poll_seconds}s (--crashlog-always: both read on every poll)")
            else:
                self.log(f"poll interval:     {self.poll_seconds}s of device/info; the crash log and reboot_log.txt are read at the "
                         "start, when bootcount changes and at the stop (TASK-3169)")
            while not self.cap.stopping():
                polls += 1
                if self.always:
                    self.read_logs(f"#{polls}")
                else:
                    boot = self.read_bootcount()
                    if polls == 1:
                        self.read_logs("start")
                        last_boot = boot
                    elif boot is None:
                        pass                      # device/info not readable (restarting?): the next answer shows a changed bootcount
                    elif boot != last_boot:
                        self.log(f"[bootcount {last_boot} -> {boot}] the unit restarted: reading the crash log")
                        self.read_logs(f"#{polls}")
                        last_boot = boot
                self.cap.wait(self.poll_seconds)
            if not self.always:
                self.read_logs("stop")
            self.log(f"stop requested; closing crash-log capture ({polls} polls, {self.reads} crash-log reads)")
        except Exception as exc:
            result = f"Crash-log capture: error - {exc}"
            try:
                self.log(f"[worker-error] {exc}")
            except Exception:
                pass
        finally:
            self.cap.summary(result)


# --------------------------------------------------------------------------- #
# Raw OpenTherm frames (TASK-1503)
# --------------------------------------------------------------------------- #

def parse_ot_log_line(text):
    """One device OT log line -> (device_time, source letter, 8 hex digits), or None
    for event lines (> < ! *), keepalives and anything else."""
    match = OT_LOG_LINE.match(text.strip("\r\n"))
    return match.groups() if match else None


class FrameLogWriter:
    """Writes otframes.log (timed) and otgw_simulation.log (bare frames, the format the
    firmware replay reads). Both are LF-terminated on every platform."""

    def __init__(self, frames_path, sim_path, store=None):
        self.count = 0          # frames written (TASK-3006: a failed write is not counted)
        self.received = 0       # frames handed to write()
        self._lock = threading.Lock()
        self._store = store
        if store is not None:   # TASK-1523: both files follow the store's hour segments
            store.touch(FRAMES_LOG)
            store.touch(SIM_LOG)
            return
        self._frames = open(frames_path, "w", encoding="utf-8", newline="\n", buffering=1)
        self._sim = open(sim_path, "w", encoding="ascii", newline="\n", buffering=1)
        self._frames.write(FRAMES_HEADER + "\n")

    def write(self, host_time, device_time, letter, frame):
        host = host_time.astimezone().isoformat(timespec="milliseconds")
        with self._lock:
            self.received += 1
            if self._store is not None:
                ok = self._store.write_many(((FRAMES_LOG, f"{host}\t{device_time}\t{letter}\t{frame}\n"),
                                             (SIM_LOG, f"{letter}{frame}\n")))
            else:
                self._frames.write(f"{host}\t{device_time}\t{letter}\t{frame}\n")
                self._sim.write(f"{letter}{frame}\n")
                ok = True
            if ok:
                self.count += 1

    def comment(self, text):
        with self._lock:
            if self._store is not None:
                self._store.write(FRAMES_LOG, f"# {now_iso()} {text}\n")
            else:
                self._frames.write(f"# {now_iso()} {text}\n")

    def close(self):
        if self._store is not None:
            return   # the store owns the files
        with self._lock:
            for f in (self._frames, self._sim):
                try:
                    f.close()
                except OSError:
                    pass


class FrameCapture(threading.Thread):
    """Reads the device's /ws (the web UI's OT log stream) and records every frame.
    One extra WebSocket client; the device allows 3. Reconnects with a growing delay."""

    silent_reconnect = 0    # TASK-3009: seconds without a frame, with a healthy device, before a reconnect (0 = off)

    def __init__(self, cap, host, port=80):
        super().__init__(name="otframes", daemon=True)
        self.cap = cap
        self.host = host
        self.port = port
        self.health_url = f"http://{host}:{port}/api/v2/health"
        self.writer = None
        self._silence_answered = False   # a reconnect for the current silence is done; a received frame clears it

    def run(self):
        result = "Frame recorder: completed normally."
        try:
            self.writer = FrameLogWriter(self.cap.path(FRAMES_LOG), self.cap.path(SIM_LOG), store=self.cap.store)
        except OSError as exc:
            self.cap.script_error(f"otframes: cannot create {FRAMES_LOG}/{SIM_LOG}: {exc}")
            self.cap.summary(f"Frame recorder: error - {exc}")
            return
        delay = WS_RECONNECT_MIN
        last_error = None
        started = datetime.now().astimezone()
        ever_connected = False
        gap_start = None
        gap_reason = None
        try:
            while not self.cap.stopping():
                ws = None
                try:
                    ws = WebSocket(f"ws://{self.host}:{self.port}/ws")
                    ws.sock.settimeout(1)
                    try:
                        apply_keepalive(ws.sock)   # a /ws that died without a FIN is noticed in ~25 s
                    except Exception:
                        pass
                    ever_connected = True
                    if gap_start is not None:
                        self._close_gap(gap_start, gap_reason)
                        gap_start = None
                    self.writer.comment("connected to /ws")
                    last_error = None
                    delay = WS_RECONNECT_MIN
                    silent_since = self._read(ws)
                    self.writer.comment("disconnected from /ws" + (" (silent)" if silent_since else ""))
                    if not self.cap.stopping():
                        if silent_since:
                            gap_start = silent_since
                            gap_reason = f"/ws silent {describe_silence(self.silent_reconnect)}, health probe OK"
                            self.cap.summary(f"Frame recorder: no frame for {describe_silence(self.silent_reconnect)} while "
                                             f"the health probe answers; reconnecting /ws ({now_iso()}).")
                        else:
                            gap_start = datetime.now().astimezone()
                            gap_reason = "/ws closed by the device"
                except Exception as exc:
                    text = f"{type(exc).__name__}: {exc}"
                    if gap_start is None:
                        gap_start = datetime.now().astimezone() if ever_connected else started
                    gap_reason = text
                    if text != last_error:   # one line per distinct failure, not one per retry
                        self.cap.script_error(f"otframes: /ws on {self.host}:{self.port} - {text}")
                        last_error = text
                finally:
                    if ws is not None:
                        ws.close()
                self.cap.wait(delay)
                delay = min(delay * 2, WS_RECONNECT_MAX)
        except Exception as exc:
            result = f"Frame recorder: error - {exc}"
            self.cap.script_error(f"otframes: worker error {type(exc).__name__}: {exc}")
        finally:
            if gap_start is not None:
                self.writer.comment(f"GAP still open at stop: start={gap_start.isoformat(timespec='seconds')} reason={gap_reason}")
            count, received = self.writer.count, self.writer.received
            self.writer.close()
            self.cap.summary(f"{result} {count} frame(s) -> {FRAMES_LOG}, {SIM_LOG}"
                             + (f" WARNING: {received - count} of {received} received frame(s) NOT written "
                                f"(write errors, see TOOL ERRORS)." if received > count else ""))

    def _close_gap(self, start, reason):
        end = datetime.now().astimezone()
        secs = int(round(end.timestamp() - start.timestamp()))
        self.writer.comment(f"GAP start={start.isoformat(timespec='seconds')} end={end.isoformat(timespec='seconds')} "
                            f"secs={secs} reason={reason}")
        self.cap.gap(FRAMES_LOG, start, end, reason)

    def _read(self, ws):
        """Record frames until the stream ends (returns None) or goes silent while the device is healthy
        (returns the time of the last frame, TASK-3009)."""
        last_data_mono = time.monotonic()
        last_data_wall = datetime.now().astimezone()
        last_probe_mono = last_data_mono
        while not self.cap.stopping():
            try:
                text = ws.recv_text()
            except socket.timeout:
                now = time.monotonic()
                if (self.silent_reconnect > 0 and not self._silence_answered
                        and now - last_data_mono >= self.silent_reconnect
                        and now - last_probe_mono >= self.silent_reconnect):
                    status, _body, _err, _ctype = http_get(self.health_url, 5, 4096)
                    last_probe_mono = time.monotonic()
                    if status is not None:   # any HTTP answer: the device is alive, the stream is not
                        self._silence_answered = True
                        return last_data_wall
                continue
            if text is None:
                return None
            received = datetime.now().astimezone()
            last_data_mono = time.monotonic()
            last_data_wall = received
            self._silence_answered = False
            for line in text.splitlines():
                parsed = parse_ot_log_line(line)
                if parsed:
                    self.writer.write(received, *parsed)


# --------------------------------------------------------------------------- #
# Periodic device snapshots (TASK-1523)
# --------------------------------------------------------------------------- #

class SnapshotCapture(threading.Thread):
    """Every `interval` seconds: GET each of SNAPSHOT_PATHS, one request at a time, one line each
    into snapshots.log. Heap and loop-gap counters are inside device/info. A failed request is
    one ERROR line; the thread never stops before the capture does."""

    def __init__(self, cap, http_base, interval, paths=SNAPSHOT_PATHS):
        super().__init__(name="snapshots", daemon=True)
        self.cap = cap
        self.http_base = http_base
        self.interval = interval
        self.paths = paths
        self.rounds = 0

    def snapshot_once(self):
        for path in self.paths:
            if self.cap.stopping():
                return
            with HTTP_SLOT:
                status, body, err, _ctype = http_get(self.http_base + path, SNAPSHOT_TIMEOUT, SNAPSHOT_BODY_CAP + 1)
            stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
            if status is None:
                self.cap.store.write(SNAPSHOTS_LOG, f"{stamp}\t{path}\tERROR\t{err}\n")
                continue
            cut = len(body) > SNAPSHOT_BODY_CAP
            text = " ".join(body[:SNAPSHOT_BODY_CAP].decode("utf-8", "replace").split())
            self.cap.store.write(SNAPSHOTS_LOG, f"{stamp}\t{path}\t{status}\t{redact(text)}{' ...[truncated]' if cut else ''}\n")

    def run(self):
        try:
            self.cap.store.touch(SNAPSHOTS_LOG)
            while not self.cap.stopping():
                try:
                    self.snapshot_once()
                    self.rounds += 1
                except Exception as exc:
                    self.cap.script_error(f"snapshots: {type(exc).__name__}: {exc}")
                self.cap.wait(self.interval)
        finally:
            self.cap.summary(f"Device snapshots: {self.rounds} round(s) every {self.interval} s -> {SNAPSHOTS_LOG}")


SLEEP_JUMP_SECONDS = 30   # wall clock ahead of the run clock by more than this = the capture machine slept
SLEEP_POLL_SECONDS = 1.0


class KeepAwake:
    """TASK-3006 (will_85903, 20 Nov: the recording stopped, probably when the laptop lid closed): ask the OS not to
    sleep while the capture runs, and let go at stop. Windows: SetThreadExecutionState(ES_CONTINUOUS |
    ES_SYSTEM_REQUIRED) on the main thread. macOS: caffeinate -i -w <pid>. Linux: systemd-inhibit around a sleep
    that ends with this process. Elsewhere, or when that fails, the run says so. A closed laptop lid can still sleep
    the machine by the power settings; the notice says that too."""

    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001

    def __init__(self, platform_name=None, popen=None, which=None, kernel32=None):
        self.platform = platform_name or sys.platform
        self.popen = popen or subprocess.Popen
        self.which = which or shutil.which
        self.kernel32 = kernel32
        self.proc = None
        self.held = False
        self.how = ""

    def acquire(self):
        try:
            if self.platform.startswith("win"):
                k32 = self.kernel32 or ctypes.windll.kernel32
                self.held = bool(k32.SetThreadExecutionState(self.ES_CONTINUOUS | self.ES_SYSTEM_REQUIRED))
                self.how = "Windows SetThreadExecutionState"
            elif self.platform == "darwin" and self.which("caffeinate"):
                self.proc = self.popen(["caffeinate", "-i", "-w", str(os.getpid())],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.held, self.how = True, "caffeinate"
            elif self.platform.startswith("linux") and self.which("systemd-inhibit"):
                self.proc = self.popen(["systemd-inhibit", "--what=sleep:idle", "--who=otgw_capture",
                                        "--why=recording an OTGW capture", "--mode=block", "sleep", "infinity"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.held, self.how = True, "systemd-inhibit"
        except Exception as exc:
            self.held, self.how = False, f"failed: {type(exc).__name__}: {exc}"
        if self.held:
            return (f"Keep awake: on ({self.how}) while recording. A closed laptop lid can still put the machine "
                    "to sleep; keep the lid open or set the lid action to 'do nothing' for the run.")
        return ("Keep awake: NOT available on this machine" + (f" ({self.how})" if self.how else "")
                + ". Make sure it does not sleep during the run (power settings, lid open).")

    def release(self):
        try:
            if self.platform.startswith("win") and self.held:
                (self.kernel32 or ctypes.windll.kernel32).SetThreadExecutionState(self.ES_CONTINUOUS)
            if self.proc is not None:
                self.proc.terminate()
        except Exception:
            pass
        self.held, self.proc = False, None


class SleepWatch(threading.Thread):
    """TASK-2922: while the capture machine sleeps no code runs, so no stream can notice the outage itself;
    afterwards the wall clock has moved further than the run clock (time.monotonic; on macOS it stops during
    sleep). Once a second this compares both and writes a jump above SLEEP_JUMP_SECONDS as one gap of the
    pseudo stream capture-host (gaps.log, index count, transcript). A wall clock step backwards is ignored."""

    STREAM = "capture-host"

    def __init__(self, cap, wall_fn=None, mono_fn=None, poll=SLEEP_POLL_SECONDS, limit=SLEEP_JUMP_SECONDS):
        super().__init__(name="sleepwatch", daemon=True)
        self.cap = cap
        self.wall_fn = wall_fn or (lambda: datetime.now(timezone.utc).astimezone())
        self.mono_fn = mono_fn or time.monotonic
        self.poll = poll
        self.limit = limit
        self.last_wall = self.wall_fn()
        self.last_mono = self.mono_fn()
        self.count = 0

    def check(self):
        """Compare the clocks once; returns the seconds of a recorded gap, else 0.

        TASK-3006: two signs of a sleep. On macOS time.monotonic stops, so the wall clock runs ahead of it. Where the
        run clock keeps counting through a suspend (Windows may), both clocks jump together; then this loop, which
        should run every `poll` seconds, simply did not run for that long. Either one above `limit` is a sleep."""
        wall, mono = self.wall_fn(), self.mono_fn()
        ran = mono - self.last_mono
        ahead = (wall - self.last_wall).total_seconds() - ran      # run clock stopped (macOS)
        stalled = ran - self.poll                                  # run clock went on, this loop did not run
        if ahead >= stalled:
            lost, start = ahead, self.last_wall + timedelta(seconds=ran)
        else:
            lost, start = stalled, self.last_wall + timedelta(seconds=self.poll)
        self.last_wall, self.last_mono = wall, mono
        if lost <= self.limit:
            return 0
        self.count += 1
        secs = int(round(lost))
        self.cap.gap(self.STREAM, start, wall,
                     f"capture machine asleep or suspended: the wall clock moved {secs} s further than the run clock")
        self.cap.summary(f"Capture machine was asleep for about {secs} s "
                         f"({start.isoformat(timespec='seconds')} - {wall.isoformat(timespec='seconds')}): "
                         "nothing was recorded in that time.")
        return secs

    def run(self):
        while not self.cap.stopping():
            try:
                self.check()
            except Exception as exc:
                self.cap.script_error(f"sleepwatch: {type(exc).__name__}: {exc}")
            self.cap.wait(self.poll)


# --------------------------------------------------------------------------- #
# End of run: HTTP probes, metadata, merged transcript
# --------------------------------------------------------------------------- #

def run_http_probes(cap, http_base, timeout):
    def collapse(text):
        return " ".join(text.split())

    with open(cap.path("curl-probes.log"), "w", encoding="utf-8") as log:
        log.write("HTTP probes via Python urllib\n")
        log.write(f"Target host : {http_base}\n")
        log.write(f"Per-request timeout: {timeout}s\n")
        log.write(f"Started: {now_iso()}\n")
        log.write("Columns: <time>  <result>  <http_code> <time_total> <size> <content_type>  <url>\n\n")
        for path in PROBE_PATHS:
            url = http_base + path
            started = time.monotonic()
            status, body, err, ctype = http_get(url, timeout)
            elapsed = time.monotonic() - started
            if status is None:
                label = "TIMEOUT " if "timed out" in (err or "").lower() else "ERROR   "
                log.write(f"{clock()}  {label} {err} after {elapsed:.3f}s  {url}\n")
                continue
            label = "OK      " if 200 <= status < 400 else "HTTP    "
            log.write(f"{clock()}  {label} {status} {elapsed:.3f}s {len(body)}B {ctype}  {url}\n")
            if path in PROBE_FULL_BODY:
                snippet = collapse(body[:PROBE_FULL_BODY_CAP].decode("utf-8", "replace"))
                cut = len(body) > PROBE_FULL_BODY_CAP
            else:
                snippet = collapse(body[:PROBE_SNIPPET * 2].decode("utf-8", "replace"))
                cut = len(snippet) > PROBE_SNIPPET
                snippet = snippet[:PROBE_SNIPPET]
            if snippet:
                log.write(f"              body: {snippet}{'...' if cut else ''}\n")
        log.write(f"\nFinished: {now_iso()}\n")


COREDUMP_PATH = "/api/v2/device/coredump"
COREDUMP_MAX_BYTES = 1024 * 1024   # the partition is 64 KB; anything larger is not a core dump


CRASHLOG_PATH = "/api/v2/device/crashlog"
DEVICE_INFO_PATH = "/api/v2/device/info"


def dump_build(dump_sha, running_sha):
    """TASK-1983: 'this build' when the running firmware's ELF sha256 (device/info appelfsha256) starts with the dump's
    stored prefix (X-Coredump-App-Sha256, 9 characters by IDF default), 'an earlier build' when it does not, '' when either
    is unknown (firmware before TASK-1983 has no appelfsha256)."""
    dump_sha = (dump_sha or "").lower()
    running_sha = (running_sha or "").lower()
    if not dump_sha or not running_sha:
        return ""
    return "this build" if running_sha.startswith(dump_sha) else "an earlier build"


def coredump_age(dump_sha, crashlog, info):
    """TASK-1972: say whether a stored core dump belongs to the latest crash in the reboot log or is older.

    The firmware never erases the core-dump partition: a dump stays until the next crash overwrites it. When it
    boots after a crash it writes the dump into /reboot_log.txt once, as a 'Core dump: <task> pc=... elf=<8 hex> bt=...'
    detail line under the reboot-cause line (platform_esp32.h platformResetRegisterDump()), and device/crashlog
    returns the newest such pair (helperStuff.ino readLatestCrashLog()). The log keeps 20 lines, so after enough
    reboots, or a filesystem reset, the pair is gone while the dump remains: device/crashlog says available:false
    and the dump is from an earlier crash (09 on .63, 2026-11-15).

    dump_sha: the X-Coredump-App-Sha256 the dump carries ('' when unknown); crashlog / info: the parsed
    device/crashlog and device/info answers, or None. Returns (tag, sentence): tag 'latest' when the newest crash in
    the reboot log names this dump's ELF, 'old' when the log holds no crash or a crash of another ELF, 'unknown'
    when there is not enough to tell."""
    log = (crashlog or {}).get("crashlog") or {}
    dev = (info or {}).get("device") or {}
    running = dev.get("fwversion") or "?"
    reset = dev.get("lastreset") or "?"
    build = dump_build(dump_sha, dev.get("appelfsha256"))
    tail = f"running firmware {running}, last reset '{reset}'" + (f"; dump of {build}" if build else "")
    if not dump_sha:
        return "unknown", f"age unknown: the dump carries no app ELF hash ({tail})"
    if crashlog is None:
        return "unknown", f"age unknown: device/crashlog not read ({tail})"
    details = log.get("details") or ""
    match = re.search(r"\belf=([0-9a-fA-F]{8})", details)
    if log.get("available") and match and dump_sha.lower().startswith(match.group(1).lower()):
        return "latest", (f"the latest crash in the reboot log ('{log.get('summary', '')}') names this dump's ELF "
                          f"({tail})")
    if log.get("available") and match:
        return "old", (f"OLD: the latest crash in the reboot log names ELF {match.group(1)}, not this dump's "
                       f"{dump_sha[:8]}; the dump is from an earlier crash ({tail})")
    return "old", (f"OLD: the reboot log holds no crash, so this dump is from an earlier crash that has rolled out "
                   f"of the 20-line log or a filesystem reset; the partition keeps a dump until the next crash ({tail})")


def _get_json(http_base, path, timeout):
    """GET a small JSON answer; None on any failure (the capture never stops for it)."""
    try:
        request = urllib.request.Request(http_base + path, headers={"User-Agent": "OTGW-capture/2"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read(256 * 1024).decode("utf-8", errors="replace"))
    except Exception:
        return None


def fetch_coredump(cap, http_base, timeout):
    """One GET of the stored core dump at the end of a capture (TASK-1560, ADR-210). 200: the body is kept in the
    run folder (and goes into the upload zip) as coredump-<run>-app-<first 9 hex of its ELF sha256>-<latest|old|
    unknown>.bin, and the summary says whether it belongs to the latest crash in the reboot log (TASK-1972,
    coredump_age()); 404: no dump stored, one line; 401/403: the admin password is set, one line, and no
    credentials are asked for or sent. Returns the summary line it logged."""
    url = http_base + COREDUMP_PATH
    request = urllib.request.Request(url, headers={"User-Agent": "OTGW-capture/2"})
    status, body, sha, err = None, b"", "", None
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            sha = response.headers.get("X-Coredump-App-Sha256", "") or ""
            body = response.read(COREDUMP_MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        status = exc.code
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
    if status == 200 and 0 < len(body) <= COREDUMP_MAX_BYTES:
        tag, age = coredump_age(sha, _get_json(http_base, CRASHLOG_PATH, timeout),
                                _get_json(http_base, DEVICE_INFO_PATH, timeout))
        app = f"-app-{sha[:9].lower()}" if re.fullmatch(r"[0-9a-fA-F]{9,64}", sha or "") else ""
        target = cap.path(f"coredump-{cap.run_path.name}{app}-{tag}.bin")
        target.write_bytes(body)
        line = (f"Core dump: {len(body)} bytes -> {target.name}"
                + (f" (app ELF sha256 {sha}: decode with the .elf whose sha256sum starts with it)" if sha else "")
                + f"; {age}")
    elif status == 200:
        line = f"Core dump: answer of {len(body)} bytes is empty or too large, not kept"
    elif status == 404:
        line = "Core dump: none stored on the device (404)"
    elif status in (401, 403):
        line = f"Core dump: admin password needed (HTTP {status}), not fetched"
    elif status is None:
        line = f"Core dump: request failed ({err})"
    else:
        line = f"Core dump: HTTP {status}, not fetched"
    cap.summary(line)
    return line


# --------------------------------------------------------------------------- #
# Device graph history and diagnostic recording (TASK-1964)
# --------------------------------------------------------------------------- #
# GET /api/v2/graph/history (ADR-193, graphHistoryStuff.h graphHistEmitJson): interval_s, newest_age_ms,
# count, scale and one array per column, oldest slot first. Temperatures are value*scale or null, mod is
# 0..100 or null, the flags are 0/1. The CSV mirrors the web UI export (v2.js exportCsv over the records
# mergeGraphHistory builds): slot i of n is stamped x = now - newest_age_ms - (n - i) * interval, snapped
# down to the 5 s GSLOT; a slot without any value or flag is dropped; null is an empty cell.
GRAPH_HISTORY_PATH = "/api/v2/graph/history"
GRAPH_HISTORY_VARIANTS = (("24h", ""), ("7d", "?hours=168"))   # 7d: ADR-245 firmware; older firmware ignores it
GRAPH_TEMP_COLUMNS = ("flow", "ret", "chSet", "roomSet", "room", "outside")
GRAPH_JSON_COLUMNS = GRAPH_TEMP_COLUMNS + ("mod", "flame", "dhw_on", "ch")   # what /api/v2/graph/history sends
# The web UI CSV follows v2.js GSER, which also has the live-only DHW temperature (TASK-1776, MsgID 26): the device
# history has no such column, so its cell is empty in every history row, as in the web UI export.
# TASK-2018 (ADR-256), TASK-3007 (ADR-291): satTarget and satRoom are sent only when the window holds a SAT value; the web UI CSV has them after roomSet.
GRAPH_OPTIONAL_TEMP_COLUMNS = ("satTarget", "satRoom")
GRAPH_CSV_COLUMNS = ("flow", "ret", "chSet", "roomSet", "satTarget", "satRoom", "room", "outside", "dhw", "mod", "flame", "dhw_on", "ch")
GRAPH_GSLOT_MS = 5000
GRAPH_HISTORY_BODY_CAP = 2 * 1024 * 1024
GRAPH_HISTORY_SECONDS = 3600   # long run: one fetch per hour besides start and stop
GRAPH_HISTORY_TIMEOUT = 20     # the web UI's GHIST_TIMEOUT_MS
DIAG_STATUS_PATH = "/api/v2/diag/recording/status"
DIAG_DOWNLOAD_PATH = "/api/v2/diag/recording"
DIAG_BODY_CAP = 16 * 1024 * 1024


def _js_number(v):
    """The text JavaScript's String(v) gives for the numbers the export holds."""
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            return ""
        if v.is_integer():
            return str(int(v))
        return repr(v)
    return str(v)


def graph_history_rows(j, now_ms):
    """The records the web UI's mergeGraphHistory() makes from one response, as (t_ms, {column: value}).
    Returns None when the response is not usable (the same checks as the web UI)."""
    if not isinstance(j, dict):
        return None
    n, iv, age, sc = j.get("count"), j.get("interval_s"), j.get("newest_age_ms"), j.get("scale")
    nums = (int, float)
    if not all(isinstance(x, nums) and not isinstance(x, bool) for x in (n, iv, age, sc)):
        return None
    if not (n > 0 and iv > 0 and sc > 0 and age >= 0):
        return None
    for c in GRAPH_JSON_COLUMNS:
        if not isinstance(j.get(c), list) or len(j[c]) != n:
            return None
    iv_ms = iv * 1000
    rows = []
    for i in range(int(n)):
        x = now_ms - age - (n - i) * iv_ms
        t = x - x % GRAPH_GSLOT_MS
        rec, any_value = {}, False
        for c in GRAPH_TEMP_COLUMNS:
            v = j[c][i]
            rec[c] = v / sc if isinstance(v, nums) and not isinstance(v, bool) else None
            any_value = any_value or rec[c] is not None
        for c in GRAPH_OPTIONAL_TEMP_COLUMNS:   # absent, or of the wrong length, is an empty column (as the web UI)
            col = j.get(c)
            v = col[i] if isinstance(col, list) and len(col) == n else None
            rec[c] = v / sc if isinstance(v, nums) and not isinstance(v, bool) else None
            any_value = any_value or rec[c] is not None
        rec["dhw"] = None   # live-only in the web UI, never in the device history
        m = j["mod"][i]
        rec["mod"] = m if isinstance(m, nums) and not isinstance(m, bool) else None
        for c in ("flame", "dhw_on", "ch"):
            rec[c] = 1 if j[c][i] else 0
        if not any_value and rec["mod"] is None and not (rec["flame"] or rec["dhw_on"] or rec["ch"]):
            continue   # a pure gap slot: the web UI drops it too
        if rows and rows[-1][0] == t:
            rows[-1] = (t, rec)
        else:
            rows.append((t, rec))
    return rows


def graph_history_csv(j, now_ms):
    """The web UI export (epoch_ms plus the fixed columns, LF, no final newline), or None."""
    rows = graph_history_rows(j, now_ms)
    if rows is None:
        return None
    lines = ["epoch_ms," + ",".join(GRAPH_CSV_COLUMNS)]
    for t, rec in rows:
        lines.append(_js_number(int(t)) + "," + ",".join("" if rec[c] is None else _js_number(rec[c])
                                                           for c in GRAPH_CSV_COLUMNS))
    return "\n".join(lines)


def _timed_get(url, timeout, max_bytes):
    """GET that also returns the host time in ms at which the response headers arrived (the web UI's
    tHead, the moment newest_age_ms refers to). Returns (status or None, body, headers_ms, error)."""
    request = urllib.request.Request(url, headers={"User-Agent": "OTGW-capture/2"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            head_ms = int(time.time() * 1000)
            return response.status, response.read(max_bytes + 1), head_ms, None
    except urllib.error.HTTPError as exc:
        return exc.code, b"", None, str(exc)
    except Exception as exc:
        return None, b"", None, f"{type(exc).__name__}: {exc}"


def fetch_graph_history(cap, http_base, label, timeout=GRAPH_HISTORY_TIMEOUT):
    """GET both graph history variants once and keep each as graph-history-<variant>-<label>-<time>.json
    (the body as served) and .csv (the web UI export of it). The 7 d variant is kept only when the firmware
    answers it with a coarser interval than the 24 h one; an older firmware ignores ?hours=168 and answers
    the 24 h ring, which is then not stored twice. Every outcome is one summary line; nothing raises."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    lines, base_interval = [], None
    for variant, query in GRAPH_HISTORY_VARIANTS:
        with HTTP_SLOT:
            status, body, head_ms, err = _timed_get(http_base + GRAPH_HISTORY_PATH + query, timeout, GRAPH_HISTORY_BODY_CAP)
        if status != 200:
            what = f"HTTP {status}" if status is not None else f"request failed ({err})"
            lines.append(f"Graph history {variant} ({label}): {what}, not kept")
            continue
        if len(body) > GRAPH_HISTORY_BODY_CAP:
            lines.append(f"Graph history {variant} ({label}): answer above {GRAPH_HISTORY_BODY_CAP} bytes, not kept")
            continue
        try:
            j = json.loads(body.decode("utf-8"))
        except Exception as exc:
            lines.append(f"Graph history {variant} ({label}): not JSON ({type(exc).__name__}), not kept")
            continue
        interval = j.get("interval_s") if isinstance(j, dict) else None
        if variant == "24h":
            base_interval = interval
        elif base_interval is not None and (not isinstance(interval, (int, float)) or interval <= base_interval):
            lines.append(f"Graph history {variant} ({label}): not supported by this firmware (interval_s {interval}), not kept")
            continue
        csv_text = graph_history_csv(j, head_ms)
        name = f"graph-history-{variant}-{label}-{stamp}"
        cap.path(name + ".json").write_bytes(body)
        if csv_text is None:
            lines.append(f"Graph history {variant} ({label}): {len(body)} bytes kept as {name}.json, no usable slots for a CSV")
            continue
        # open() instead of Path.write_text(newline=...): that keyword needs Python 3.10, the tool supports 3.9+
        # (macOS ships 3.9.6). newline="" keeps the CSV's own line endings.
        with open(cap.path(name + ".csv"), "w", encoding="utf-8", newline="") as f:
            f.write(csv_text)
        lines.append(f"Graph history {variant} ({label}): {csv_text.count(chr(10))} rows, interval {interval} s -> {name}.csv")
    for line in lines:
        cap.summary(line, echo=False)
    return lines


class DeviceDataCapture(threading.Thread):
    """The start reads (device state, graph history, a diagnostic recording) off the main thread, so the
    other streams start at once; in a long run (hourly=True) then once per `interval` seconds the changing
    device state, the graph history and the new recording blocks. main() reads the stop round itself after
    joining this thread. `diag_since` carries the newest block number already downloaded, so the downloads
    together hold the whole recording without overlap."""

    def __init__(self, cap, http_base, graph=True, diag=True, state=True, hourly=False, interval=GRAPH_HISTORY_SECONDS):
        super().__init__(name="device-data", daemon=True)
        self.cap = cap
        self.http_base = http_base
        self.state = state
        self.graph = graph
        self.diag = diag
        self.hourly = hourly
        self.diag_since = None
        self.interval = interval
        self.rounds = 0

    def start_round(self):
        for enabled, what, call in ((self.state, "Device state", lambda: sweep_device(self.cap, self.http_base, "start")),
                                    (self.graph, "Graph history", lambda: fetch_graph_history(self.cap, self.http_base, "start")),
                                    (self.diag, "Diag recording", lambda: fetch_diag_recording(self.cap, self.http_base, "start"))):
            if not enabled or self.cap.stopping():
                continue
            try:
                result = call()
                if what == "Diag recording":
                    self.diag_since = result[1]
            except Exception as exc:
                self.cap.script_error(f"{what} at start failed: {type(exc).__name__}: {exc}")

    def run(self):
        self.start_round()
        while self.hourly and not self.cap.stopping():
            self.cap.wait(self.interval)
            if self.cap.stopping():
                break
            try:
                if self.state:
                    sweep_device(self.cap, self.http_base, "hourly", hourly_only=True)
                if self.graph:
                    fetch_graph_history(self.cap, self.http_base, "hourly")
                if self.diag:
                    _line, newest = fetch_diag_recording(self.cap, self.http_base, "hourly", since=self.diag_since)
                    if newest is not None and (self.diag_since is None or newest > self.diag_since):
                        self.diag_since = newest
                self.rounds += 1
            except Exception as exc:
                self.cap.script_error(f"device data: {type(exc).__name__}: {exc}")


def fetch_diag_recording(cap, http_base, label, since=None, timeout=60):
    """When the device holds a diagnostic recording (status active or has_data), download it as
    diag-recording-<label>-<time>.bin. Only GETs: the recording is never started or stopped (a stop frees a
    heap ring; a stopped PSRAM ring stays readable, TASK-1960). since= asks only for what came after that sequence number.
    Two formats (TASK-2984, ADR-268): status "format":"otgwmix1" is the remote telemetry recorder's ring (seq per
    record, sent as text because it is 64 bit; ?since= starts AT that seq), without "format" it is the ADR-213 recorder
    of older firmware (seq per block, ?since= starts AFTER it). A 404 (a build without a recorder) is skipped.
    Returns (summary line, newest_seq or None)."""
    with HTTP_SLOT:
        status, body, _err, _ctype = http_get(http_base + DIAG_STATUS_PATH, 10, 65536)
    if status == 404:
        line = f"Diag recording ({label}): not on this firmware (404), skipped"
        cap.summary(line, echo=False)
        return line, None
    if status != 200:
        line = f"Diag recording ({label}): status HTTP {status}" if status is not None else f"Diag recording ({label}): status request failed"
        cap.summary(line, echo=False)
        return line, None
    try:
        rec = json.loads(body.decode("utf-8")).get("recording", {})
    except Exception:
        rec = {}
    mix = rec.get("format") == "otgwmix1"
    raw_newest = rec.get("newest_seq")
    if isinstance(raw_newest, int):
        newest = raw_newest
    elif isinstance(raw_newest, str) and raw_newest.isdigit():
        newest = int(raw_newest)
    else:
        newest = None
    if not (rec.get("active") or rec.get("has_data")):
        line = f"Diag recording ({label}): none on the device (state {rec.get('state', '?')}), nothing fetched"
        cap.summary(line, echo=False)
        return line, newest
    if since is not None and newest is not None and newest <= since:
        line = f"Diag recording ({label}): no new blocks since {since}"
        cap.summary(line, echo=False)
        return line, newest
    query = f"?since={since + 1 if mix else since}" if since is not None else ""
    with HTTP_SLOT:
        status, data, err, _ctype = http_get(http_base + DIAG_DOWNLOAD_PATH + query, timeout, DIAG_BODY_CAP + 1)
    if status != 200 or not data or len(data) > DIAG_BODY_CAP:
        what = f"HTTP {status}" if status is not None else f"request failed ({err})"
        line = f"Diag recording ({label}): download {what} ({len(data)} bytes), not kept"
        cap.summary(line, echo=False)
        return line, newest
    name = f"diag-recording-{label}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.bin"
    cap.path(name).write_bytes(data)
    line = (f"Diag recording ({label}): {len(data)} bytes (state {rec.get('state', '?')}, blocks "
            f"{rec.get('oldest_seq', '?')}-{newest}{', since ' + str(since) if since is not None else ''}) -> {name}; "
            f"decode with {'tools/remote-telemetry/decode_all.py --file' if mix else 'scripts/diag_decode.py'}")
    cap.summary(line, echo=False)
    return line, newest


# Device state sweep (TASK-1964, Robert DM 1571452141237968907: "collect ALL possible data"). Every GET here
# was checked in the route table (restAPI.ino processAPI and the handlers) to be read-only. The task notes
# hold the full in/out list with the reasons; tests/test_capture_device_data.py fails when a GET route of
# restAPI.ino is in neither list. "hourly" marks the ones that change during a run.
SWEEP_ENDPOINTS = (
    ("/api/v2/health", True),
    ("/api/v2/device/info", True),
    ("/api/v2/device/time", False),
    ("/api/v2/device/crashlog", False),
    ("/api/v2/flash/status", False),
    ("/api/v2/settings", False),
    ("/api/v2/debug", True),
    ("/api/v2/debug/flags", False),
    ("/api/v2/sensors/status", True),
    ("/api/v2/sensors/labels", False),
    ("/api/v2/simulate", False),
    ("/api/v2/discovery", False),
    ("/api/v2/filesystem/files", False),
    ("/api/v2/filesystem/hash-check", False),
    ("/api/v2/pic/flash-status", False),
    ("/api/v2/pic/settings", False),
    ("/api/v2/otgw/otmonitor", True),
    ("/api/v2/otgw/overrides", True),
    ("/api/v2/otgw/boiler-support", True),
    ("/api/v2/otgw/ot-support", True),
    ("/api/v2/otdirect/status", True),
    ("/api/v2/otdirect/settings", False),
    ("/api/v2/otdirect/overrides", True),
    ("/api/v2/sat/status?detail=full", True),
    ("/api/v2/sat/markers", False),
    ("/api/v2/sat/sensor-areas", False),
    ("/api/v2/sat/ble/roster", False),
    ("/api/v2/sat/ble/discovery", True),
    ("/api/v2/sat/weather", True),
    ("/api/v2/diag/recording/status", True),
)
# LittleFS files the firmware writes, served by handleFile() as plain GETs. /settings.ini is not here: it
# holds the passwords in plain text. Fetched at start and stop only.
SWEEP_FILES = (
    "/reboot_log.txt", "/reboot_count.txt", "/bootdetect.log", "/dallas_labels.ini", "/ot-boiler.json",
    "/ot-thermo.json", "/dhw_water.json", "/sat_pid_state.json", "/sat_pwm_state.json", "/sat_tune.json",
    "/sat_markers.json", "/sat_energy.json", "/sat_energy_estimate.json", "/sat_hcr.json",
)
# Routes left out on purpose, with the reason (the task notes carry the same list).
SWEEP_EXCLUDED = {
    "/api/v2/pic/update-check": "queues an outbound request to otgw.tclcode.com",
    "/api/v2/firmware/files": "can write .ver files to LittleFS",
    "/api/v2/network/scan": "starts a WiFi scan and consumes its result",
    "/api/v2/otgw/messages/<id>": "one value per request (134 IDs); otmonitor and ot-support hold the same data",
    "/api/v2/otgw/id/<id>": "alias of otgw/messages/<id>",
    "/api/v2/otgw/label/<label>": "one value per request; otmonitor holds the same data",
    "/api/v2/otgw/telegraf": "same body as otgw/otmonitor",
    "/api/v2/graph/history": "fetched separately (fetch_graph_history)",
    "/api/v2/diag/recording": "fetched separately (fetch_diag_recording), never start or stop",
    "/api/v2/device/coredump": "fetched separately at the end (fetch_coredump)",
    "/api/v2/sat": "same body as sat/status",
    "/api/v2/sensors": "same body as sensors/status",
    "/api/v2/webhook": "no GET route",
    "/api/v2/mqtt": "no GET route (republish command)",
    "/settings.ini": "passwords in plain text",
    "/ReBoot": "reboots the gateway",
    "/ResetWireless": "erases the WiFi settings and reboots",
    "/pic": "can start a PIC flash, a download or a file delete",
}
SWEEP_BODY_CAP = 262144
# TASK-2012: restAPI.ino answers the routes of hardware the board lacks with sendApiError(503, ...): "No PIC
# detected - PIC functions disabled" on an OT-Direct board, "No OT-Direct hardware: ..." on a PIC board. Such a
# 503 is "not on this board", not a failure; any other 503 (queue full, busy) still counts as failed.
SWEEP_ABSENT_HW = (b"No PIC detected", b"No OT-Direct hardware")
SWEEP_TIMEOUT = 15
# Keys whose values never leave the device in a capture, at any depth of a JSON body: passwords, tokens,
# webhook URLs and payloads (they can carry tokens), BLE bind keys, and the home location of the weather source.
SWEEP_SECRET_KEY = re.compile(r"(?i)(passw|token|secret|api_?key|bindkey|webhook(url|payload)|latitude|longitude|^lat$|^lon$)")


def redact_json(value):
    """A copy of a parsed JSON body with every value under a secret key replaced by "[REDACTED]"."""
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if SWEEP_SECRET_KEY.search(str(k)) else redact_json(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_json(v) for v in value]
    return value


def sweep_device(cap, http_base, label, hourly_only=False):
    """GET every SWEEP_ENDPOINTS route (only the hourly ones when hourly_only) and, unless hourly_only, every
    SWEEP_FILES file, one request at a time, into device-state-<label>-<time>.txt: one section per request with
    the status and the body (JSON redacted with redact_json, text with redact). Returns the summary line."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    paths = [p for p, changes in SWEEP_ENDPOINTS if changes or not hourly_only]
    if not hourly_only:
        paths += list(SWEEP_FILES)
    name = f"device-state-{label}-{stamp}.txt"
    ok = missing = absent = failed = 0
    with open(cap.path(name), "w", encoding="utf-8", newline="\n") as out:
        out.write(f"# OTGW device state ({label}), {now_iso()}, {http_base}. Secrets redacted (TASK-1964).\n")
        for path in paths:
            if cap.stopping() and hourly_only:
                break
            with HTTP_SLOT:
                status, body, err, ctype = http_get(http_base + path, SWEEP_TIMEOUT, SWEEP_BODY_CAP + 1)
            if status is None:
                failed += 1
                out.write(f"\n### GET {path} -> ERROR {err}\n")
                continue
            if status == 200:
                ok += 1
            elif status == 404:
                missing += 1
            elif status == 503 and any(m in body[:512] for m in SWEEP_ABSENT_HW):
                absent += 1
            else:
                failed += 1
            cut = len(body) > SWEEP_BODY_CAP
            text = body[:SWEEP_BODY_CAP].decode("utf-8", "replace")
            try:
                shown = json.dumps(redact_json(json.loads(text)), indent=1, ensure_ascii=False)
            except Exception:
                shown = redact(text)
            out.write(f"\n### GET {path} -> {status} ({len(body)} bytes, {ctype}){' [truncated]' if cut else ''}\n{shown}\n")
    line = f"Device state ({label}): {ok} answered, {missing} not on this firmware (404), {absent} not on this board (503), {failed} failed -> {name}"
    cap.summary(line, echo=False)
    return line


def resolve_metadata(cap, device_host, http_base, run_name):
    metadata = {"hostname": "", "firmware_version": "", "unique_id": "", "pic_device_id": ""}
    sources = []

    def usable(value):
        text = "" if value is None else str(value).strip()
        return text.lower() not in {"", "null", "unknown", "(not set)"}

    def add(name, value, source, prefer_existing=False):
        if not usable(value) or (prefer_existing and usable(metadata[name])):
            return
        metadata[name] = str(value).strip()
        sources.append(f"{name}={source}")

    def prop(value, name):
        return value.get(name) if isinstance(value, dict) else None

    def setting(settings, name):
        entry = prop(settings, name)
        return entry["value"] if isinstance(entry, dict) and "value" in entry else entry

    def fetch_json(path):
        status, body, err, _ctype = http_get(http_base + path, 2)
        if status != 200:
            raise RuntimeError(err or f"HTTP {status}")
        return json.loads(body.decode("utf-8"))

    for name, value in cap.metadata_seen.items():   # seen on the first connection, also when that hour is long gone
        add(name, value, "telnet (kept in memory)", prefer_existing=name in METADATA_KEEP_FIRST)
    patterns = METADATA_PATTERNS
    try:
        with open(cap.store.stream_path("telnet.log"), "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                for name, pattern in patterns.items():
                    match = pattern.match(line)
                    if match:
                        add(name, match.group(1), "telnet.log", prefer_existing=name in METADATA_KEEP_FIRST)
    except OSError:
        pass

    needs_api = not all(usable(metadata[n]) for n in ("hostname", "firmware_version", "unique_id"))
    warnings = 0
    if needs_api:
        try:
            debug = prop(fetch_json("/api/v2/debug"), "debug")
            add("hostname", prop(debug, "settings.hostname"), "/api/v2/debug", prefer_existing=True)
            add("firmware_version", prop(debug, "build.version"), "/api/v2/debug", prefer_existing=True)
            add("unique_id", prop(debug, "settings.mqtt.unique_id"), "/api/v2/debug")
        except Exception as exc:
            warnings += 1
            cap.script_error(f"Metadata lookup /api/v2/debug failed: {exc}")
    if needs_api and not usable(metadata["unique_id"]):
        try:
            settings = prop(fetch_json("/api/v2/settings"), "settings")
            add("hostname", setting(settings, "hostname"), "/api/v2/settings", prefer_existing=True)
            add("unique_id", setting(settings, "mqttuniqueid"), "/api/v2/settings")
        except Exception as exc:
            warnings += 1
            cap.script_error(f"Metadata lookup /api/v2/settings failed: {exc}")
    if needs_api:
        try:
            device = prop(fetch_json("/api/v2/device/info"), "device")
            add("hostname", prop(device, "hostname"), "/api/v2/device/info", prefer_existing=True)
            add("firmware_version", prop(device, "fwversion"), "/api/v2/device/info", prefer_existing=True)
            if not usable(metadata["unique_id"]):
                mac = re.sub(r"[^0-9A-Fa-f]", "", str(prop(device, "macaddress") or ""))
                if mac:
                    add("unique_id", f"otgw-{mac.upper()}", "/api/v2/device/info macaddress")
        except Exception as exc:
            warnings += 1
            cap.script_error(f"Metadata lookup /api/v2/device/info failed: {exc}")

    def safe_part(value, fallback, max_length=64):
        part = str(value).strip() if usable(value) else fallback
        part = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", part)
        part = re.sub(r"\s+", "-", part)
        part = re.sub(r"-+", "-", part).strip(".-") or fallback
        return part[:max_length].strip(".-") or fallback

    hostname = metadata["hostname"] if usable(metadata["hostname"]) else device_host
    version = metadata["firmware_version"] if usable(metadata["firmware_version"]) else "unknown-version"
    device_id = metadata["unique_id"] if usable(metadata["unique_id"]) else metadata["pic_device_id"]
    if not usable(device_id):
        device_id = "unknown-id"
    filename = "transcript-{}-{}-{}-{}.txt".format(
        run_name, safe_part(version, "unknown-version"), safe_part(hostname, device_host), safe_part(device_id, "unknown-id"))
    cap.summary(f"ResolvedHostname: {hostname}", echo=False)
    cap.summary(f"ResolvedFirmwareVersion: {version}", echo=False)
    cap.summary(f"ResolvedUniqueId: {metadata['unique_id'] if usable(metadata['unique_id']) else '(unknown)'}", echo=False)
    cap.summary(f"ResolvedPicDeviceId: {metadata['pic_device_id'] if usable(metadata['pic_device_id']) else '(unknown)'}", echo=False)
    cap.summary(f"ResolvedDeviceIdForFilename: {device_id}", echo=False)
    cap.summary(f"Metadata sources: {', '.join(sources) if sources else '(none)'}", echo=False)
    if warnings:
        cap.summary(f"Metadata lookup warnings: {warnings} (see error.txt)", echo=False)
    return filename


def read_redacted(path):
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            text = f.read()
    except FileNotFoundError:
        return None
    except OSError as exc:
        return f"(could not read: {exc})\n"
    text = "".join(redact(line) for line in text.splitlines(keepends=True))
    if text and not text.endswith("\n"):
        text += "\n"
    return text


def write_sections(out, cap, sections, empty_marker=None):
    for title, name in sections:
        out.write(f"{SECTION_RULE}\n=== {title}\n{SECTION_RULE}\n")
        text = read_redacted(cap.path(name))
        if text is None:
            out.write("(not present)\n")
        elif not text.strip() and empty_marker:
            out.write(f"{empty_marker}\n")
        else:
            out.write(text)
        out.write("\n")


def build_tool_error_log(cap):
    with open(cap.path("error.txt"), "w", encoding="utf-8") as out:
        out.write("OTGW capture - tool stderr and script errors\n")
        out.write(f"Generated: {now_iso()}\n")
        out.write(f"Run folder: {cap.run_path}\n\n")
        write_sections(out, cap, ERROR_SECTIONS, empty_marker="(empty)")


def merge_transcript(cap, transcript, tail=None):
    """Short runs: every log merged. Long runs (tail is the last hour's text): summary, errors, gap
    markers, hour index and that tail only; the data stays in hours/*.zip."""
    tmp = transcript.with_name(transcript.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as out:
        out.write("OTGW capture - merged transcript\n")
        out.write(f"Generated: {now_iso()}\n")
        out.write(f"Run folder: {cap.run_path}\n")
        if tail is None:
            out.write("This transcript holds every capture log below; it is also inside the upload zip next to the run folder.\n\n")
            write_sections(out, cap, TRANSCRIPT_SECTIONS)
        else:
            out.write("Long-run capture: the data is in hours/*.zip (with CSV files per hour) in the run folder. This file holds the\n")
            out.write("summary, errors, gap markers, the hour index and the tail of the last hour. The upload zip next to the run\n")
            out.write("folder holds this file, the hour zips, index.csv and gaps.log: that one file is what you upload.\n\n")
            write_sections(out, cap, HOURLY_SECTIONS)
            out.write(f"{SECTION_RULE}\n=== LAST HOUR TAIL (the final {TAIL_LINES} lines per stream, redacted)\n{SECTION_RULE}\n")
            out.write(tail or "(none)\n")
    os.replace(tmp, transcript)


def upload_zip_path(run_path):
    run_path = Path(run_path)
    return run_path.parent / (run_path.name + UPLOAD_SUFFIX)


# TASK-1986: what one Discord attachment may be (the limit testers met; gruijter packed by hand when the zip was too
# big). A little under 25 MB, so the upload is not refused on a rounding difference.
UPLOAD_LIMIT_BYTES = 24 * 1000 * 1000


def _tar_entries(items, expand_hours):
    """(arcname, size, opener) per file that goes into the tar. With expand_hours every hours/<hour>.zip becomes
    hours/<hour>/<member> entries, read straight out of the zip (no temporary files): the hour zips are already
    deflated, so xz can only shrink their text when it is stored raw (TASK-3166)."""
    for path, arcname in items:
        if expand_hours and str(arcname).startswith("hours/") and str(arcname).endswith(".zip"):
            stem = str(arcname)[:-len(".zip")]
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    if not info.is_dir():
                        yield (f"{stem}/{info.filename}", info.file_size,
                               (lambda zp=path, n=info.filename: _zip_member(zp, n)))
        else:
            yield (str(arcname), Path(path).stat().st_size, (lambda pp=path: open(pp, "rb")))


class _zip_member:
    """A file-like read of one zip member that closes its zip with it."""
    def __init__(self, zip_path, name):
        self._z = zipfile.ZipFile(zip_path)
        self._f = self._z.open(name)

    def read(self, n=-1):
        return self._f.read(n)

    def close(self):
        self._f.close()
        self._z.close()


def write_tar_xz_verified(target, items, expand_hours=False):
    """A .tar.xz of (path, arcname) items, read back and flushed before it is moved into place (as write_zip_verified).
    xz packs a long telnet transcript several times smaller than the zip's deflate. expand_hours (TASK-3166): every
    hours/<hour>.zip is stored as hours/<hour>/<files> instead, byte for byte, so xz sees the raw text."""
    import tarfile
    target = Path(target)
    tmp = target.with_name(target.name + ".tmp")
    expected = {}
    try:
        with tarfile.open(tmp, "w:xz", preset=6) as t:
            for arcname, size, opener in _tar_entries(items, expand_hours):
                info = tarfile.TarInfo(arcname)
                info.size = size
                info.mtime = int(time.time())
                info.mode = 0o644
                f = opener()
                try:
                    t.addfile(info, f)
                finally:
                    f.close()
                expected[arcname] = size
        with tarfile.open(tmp, "r:xz") as t:
            sizes = {m.name: m.size for m in t.getmembers()}
        for arcname, size in expected.items():
            if sizes.get(arcname) != size:
                raise RuntimeError(f"tar size mismatch for {arcname}")
        with open(tmp, "r+b") as f:
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def upload_part2_path(run_path):
    return run_path.parent / (run_path.name + "-upload-part2.tar.xz")


def build_upload_zip(cap, transcript, hourly, limit=UPLOAD_LIMIT_BYTES, zip_only=False):
    """The file a tester uploads, next to the run folder. Long run: the transcript, summary, gaps.log, index.csv and
    every hours/*.zip (these already hold the CSVs). Short run: the transcript, summary, the raw frame files and the
    CSVs converted from the logs. Written with the same verify-and-flush rules as the hour zips.

    TASK-1986: the upload has to fit one Discord attachment (`limit`). A zip that is too big is packed as .tar.xz
    instead; when that is still too big, the transcript, summary.txt, crashlog.log, the core dump and the device state
    go into the first file and everything else into <run>-upload-part2.tar.xz. Every step is said on the console
    and in summary.txt. Returns the path of the (first) file to upload."""
    items, must = [], set()

    def add(path, arcname, required=False):
        if Path(path).is_file():
            items.append((path, arcname))
            if required:
                must.add(arcname)

    add(transcript, Path(transcript).name, required=True)
    add(cap.path("summary.txt"), "summary.txt", required=True)
    add(cap.path("crashlog.log"), "crashlog.log", required=True)
    for pattern, required in (("coredump-*.bin", True), ("device-state-*.txt", True), ("graph-history-*.json", False),
                              ("graph-history-*.csv", False), ("diag-recording-*.bin", False)):
        for path in sorted(cap.run_path.glob(pattern)):
            add(path, path.name, required)
    csv_dir = cap.run_path / "csv-run.tmp"

    def say(line):
        cap.summary(line)

    try:
        if hourly:
            for name in (GAPS_LOG, INDEX_CSV):
                add(cap.path(name), name)
            for path in sorted(cap.store.hours_root.glob("*.zip")):
                add(path, f"hours/{path.name}")
        else:
            for name in (FRAMES_LOG, SIM_LOG):
                add(cap.path(name), name)
            for path in convert_logs_to_csv(cap.run_path, csv_dir, cap.script_error):
                add(path, f"csv/{path.name}")
            # TASK-3006: say where the MQTT messages are; a short-run upload carries them in the transcript and in
            # csv/mqtt.csv, not as a separate mqtt.log.
            if cap.path("mqtt.log").is_file():
                if any(a == "csv/mqtt.csv" for _, a in items):
                    say("Upload: MQTT messages are in the transcript (MQTT BROKER STREAM) and in csv/mqtt.csv; "
                        "mqtt.log itself is not added on a short run.")
                else:
                    say("Upload: WARNING: mqtt.log held no MQTT line, so there is no csv/mqtt.csv; see the MQTT "
                        "capture line above for how many messages were received and written.")
        target = upload_zip_path(cap.run_path)
        write_zip_verified(target, items)
        size = target.stat().st_size
        if size <= limit:
            return target
        xz = target.with_name(target.name[:-len(".zip")] + ".tar.xz")
        # TASK-3166: a long run packs the raw hour files, not the already deflated hour zips, so one tar.xz fits. --zip
        # (zip_only) keeps the earlier build: the zips go in as they are.
        expand = bool(hourly) and not zip_only
        say(f"Upload: the zip is {size / 1e6:.1f} MB, more than one Discord attachment ({limit / 1e6:.0f} MB); "
            f"packing a .tar.xz now. This xz step takes about 2-3 minutes on a 24 h run, up to about 10 minutes on a slow or busy PC: it is not hanging.")
        print("Packing the upload as .tar.xz: this takes about 2-3 minutes on a 24 h run, up to about 10 minutes on a "
              "slow or busy PC, please wait.", flush=True)
        write_tar_xz_verified(xz, items, expand_hours=expand)
        xz_size = xz.stat().st_size
        target.unlink()
        if xz_size <= limit:
            say(f"Upload: one file, packed as {xz.name} ({xz_size / 1e6:.1f} MB), with every file"
                f"{' (the hour zips unpacked into hours/<hour>/)' if expand else ''}.")
            return xz
        first = [it for it in items if it[1] in must]
        rest = [it for it in items if it[1] not in must]
        write_tar_xz_verified(xz, first)
        part2 = upload_part2_path(cap.run_path)
        write_tar_xz_verified(part2, rest, expand_hours=expand)
        say(f"Upload: one archive would be {xz_size / 1e6:.1f} MB, more than one Discord attachment "
            f"({limit / 1e6:.0f} MB). {xz.name} ({xz.stat().st_size / 1e6:.1f} MB) holds the transcript, summary, "
            f"crash log, core dump and device state; {part2.name} ({part2.stat().st_size / 1e6:.1f} MB) holds "
            f"the rest: {', '.join(a for _, a in rest) or 'nothing'}. Upload both.")
        for p in (xz, part2):
            if p.stat().st_size > limit:
                say(f"Upload: {p.name} is still {p.stat().st_size / 1e6:.1f} MB; share it another way "
                    "(a cloud link) or ask in the channel.")
        return xz
    finally:
        shutil.rmtree(csv_dir, ignore_errors=True)


# --------------------------------------------------------------------------- #
# Gateway discovery (TASK-1690)
# --------------------------------------------------------------------------- #
# The firmware announces _http._tcp on port 80 over mDNS (startMDNS() in
# networkStuff.ino, 1.x and 2.x alike) under its hostname, which users rename,
# and printers and smart plugs announce the same service. So the tool asks for
# every _http._tcp responder and keeps those whose /api/v2/device/info answers
# like an OTGW. The query goes out from an ephemeral port with the
# unicast-response bit set, so responders answer straight to that port
# (RFC 6762 section 6.7) and the tool never has to bind 5353, which the
# operating system's own mDNS service usually holds. It is sent once per IPv4
# interface: with WSL, Hyper-V or a VPN adapter present, the default multicast
# route is often not the LAN.

MDNS_GROUP = ("224.0.0.251", 5353)
MDNS_SERVICE = "_http._tcp.local"
DISCOVER_SECONDS_DEFAULT = 3


def _dns_name(name):
    return b"".join(bytes([len(part)]) + part.encode("ascii", "replace") for part in name.split(".") if part) + b"\0"


def mdns_query(service=MDNS_SERVICE):
    """One DNS-SD question: PTR <service>, class IN with the unicast-response (QU) bit."""
    return struct.pack("!6H", 0, 0, 1, 0, 0, 0) + _dns_name(service) + struct.pack("!HH", 12, 0x8001)


def _read_dns_name(buf, offset):
    labels, end, hops = [], None, 0
    while True:
        if offset >= len(buf):
            raise ValueError("name runs past the packet")
        length = buf[offset]
        if length & 0xC0 == 0xC0:
            if offset + 1 >= len(buf) or hops > 32:
                raise ValueError("bad compression pointer")
            if end is None:
                end = offset + 2
            offset = ((length & 0x3F) << 8) | buf[offset + 1]
            hops += 1
            continue
        offset += 1
        if length == 0:
            return ".".join(labels), (end if end is not None else offset)
        labels.append(buf[offset:offset + length].decode("utf-8", "replace"))
        offset += length


def parse_mdns_records(buf):
    """Returns [(name, type, value)] of every record in a DNS message; value is the target
    name for PTR, the address for A and None otherwise. Raises ValueError on a broken packet."""
    if len(buf) < 12:
        raise ValueError("shorter than a DNS header")
    _, _, qdcount, ancount, nscount, arcount = struct.unpack("!6H", buf[:12])
    offset = 12
    for _ in range(qdcount):
        _, offset = _read_dns_name(buf, offset)
        offset += 4
    records = []
    for _ in range(ancount + nscount + arcount):
        name, offset = _read_dns_name(buf, offset)
        if offset + 10 > len(buf):
            raise ValueError("record header runs past the packet")
        rtype, _, _, rdlength = struct.unpack("!HHIH", buf[offset:offset + 10])
        offset += 10
        if offset + rdlength > len(buf):
            raise ValueError("record data runs past the packet")
        if rtype == 12:
            value = _read_dns_name(buf, offset)[0]
        elif rtype == 1 and rdlength == 4:
            value = socket.inet_ntoa(buf[offset:offset + 4])
        else:
            value = None
        records.append((name, rtype, value))
        offset += rdlength
    return records


def local_ipv4_addresses():
    """The IPv4 addresses of this computer, without loopback and link-local ones."""
    found = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.append(info[4][0])
    except OSError:
        pass
    try:  # the address of the default route; no packet is sent by a UDP connect
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))
            found.append(probe.getsockname()[0])
    except OSError:
        pass
    usable = []
    for address in found:
        if address not in usable and not address.startswith(("127.", "169.254.", "0.")):
            usable.append(address)
    return usable


def mdns_browse(interfaces, wait=DISCOVER_SECONDS_DEFAULT, target=MDNS_GROUP, service=MDNS_SERVICE):
    """Sends the query on every interface and collects the answers for `wait` seconds.
    Returns [{"host": source address, "instance": instance label}] in arrival order."""
    query = mdns_query(service)
    sockets = []
    for address in interfaces:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(address))
            sock.bind((address, 0))
            sock.sendto(query, target)
            sockets.append(sock)
        except OSError:
            continue
    found = {}
    suffix = "." + service.lower()
    deadline = time.monotonic() + wait
    try:
        while sockets:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            ready, _, _ = select.select(sockets, [], [], min(remaining, 0.25))
            for sock in ready:
                try:
                    data, (source, _) = sock.recvfrom(9000)
                except OSError:
                    continue
                if len(data) < 12 or not data[2] & 0x80:   # a query, not an answer
                    continue
                try:
                    records = parse_mdns_records(data)
                except ValueError:
                    continue
                for name, rtype, value in records:
                    if rtype == 12 and name.lower() == service.lower() and value:
                        instance = value[:-len(suffix)] if value.lower().endswith(suffix) else value
                        found.setdefault(source, instance)
    finally:
        for sock in sockets:
            sock.close()
    return [{"host": host, "instance": instance} for host, instance in found.items()]


def probe_gateway(host, http_port=80, timeout=3):
    """Returns {"host", "hostname", "firmware", "kind"} when host answers like an OTGW,
    else None. Only /api/v2/device/info is read, which 1.x and 2.x both serve. "kind" tells
    gateways apart in the list: the 2.x combo image reports one board name for the OTGW32 and
    the Classic S3, so it is hardware_type plus hardwaremode; 1.x has neither and shows its PIC."""
    base = f"http://{host}" + ("" if http_port == 80 else f":{http_port}")
    status, body, _, _ = http_get(base + "/api/v2/device/info", timeout, max_bytes=65536)
    if status != 200:
        return None
    try:
        device = json.loads(body.decode("utf-8", "replace")).get("device")
    except (ValueError, AttributeError):
        return None
    if not isinstance(device, dict):
        return None
    firmware, hostname = device.get("fwversion"), device.get("hostname")
    if not isinstance(firmware, str) or not firmware or not isinstance(hostname, str):
        return None
    kind = " ".join(str(device[k]) for k in ("hardware_type", "hardwaremode") if device.get(k))
    if not kind and device.get("picdeviceid"):
        kind = f"PIC {device['picdeviceid']}"
    return {"host": host, "hostname": hostname, "firmware": firmware, "kind": kind}


def _ip_sort_key(gateway):
    try:
        return (0, socket.inet_aton(gateway["host"]))
    except OSError:
        return (1, gateway["host"].encode())


def discover_gateways(wait=DISCOVER_SECONDS_DEFAULT, http_port=80, interfaces=None, target=MDNS_GROUP):
    """The OTGW gateways that answer mDNS on this network, sorted by address."""
    candidates = mdns_browse(local_ipv4_addresses() if interfaces is None else interfaces, wait, target)
    if not candidates:
        return []
    with ThreadPoolExecutor(max_workers=min(16, len(candidates))) as pool:
        probed = list(pool.map(lambda c: probe_gateway(c["host"], http_port), candidates))
    return sorted((gw for gw in probed if gw), key=_ip_sort_key)


def format_gateway(gateway):
    kind = f"  {gateway['kind']}" if gateway.get("kind") else ""
    return f"{gateway['hostname']:<22} {gateway['host']:<15} {gateway['firmware']:<26}{kind}"


def _same_host(gateway, saved):
    saved = (saved or "").strip().lower()
    if saved.endswith(".local"):
        saved = saved[:-6]
    return bool(saved) and saved in (gateway["host"].lower(), gateway["hostname"].lower())


def choose_gateway(gateways, saved_host, ask_fn):
    """Lets the user pick one of the discovered gateways. Returns the host to capture, or
    None when nothing was found (the caller then asks for a host as before)."""
    if not gateways:
        return None
    if len(gateways) == 1:
        # Robert 2026-11-07: the only gateway on the LAN is the one to capture; --device picks another.
        print(f"Using the only OTGW found on the network: {format_gateway(gateways[0])}")
        return gateways[0]["host"]
    print(f"Found {len(gateways)} OTGW gateways on the network:")
    for number, gateway in enumerate(gateways, 1):
        print(f"  {number}) {format_gateway(gateway)}")
    default = next((n for n, gw in enumerate(gateways, 1) if _same_host(gw, saved_host)), 1)
    while True:
        answer = ask_fn(f"Capture which gateway (1..{len(gateways)}, or type a host)", str(default)).strip()
        if answer.isdigit():
            if 1 <= int(answer) <= len(gateways):
                return gateways[int(answer) - 1]["host"]
            print(f"Choose a number 1..{len(gateways)}, or type a host or IP address.")
            continue
        return answer


def _mdns_target(args):
    text = getattr(args, "mdns_target", None)
    if not text:
        return MDNS_GROUP
    host, _, port = text.rpartition(":")
    return (host, int(port))


def run_discovery(args):
    interfaces = [args.mdns_interface] if getattr(args, "mdns_interface", None) else None
    print(f"Looking for OTGW gateways on the network ({args.discover_seconds} s)...")
    query = lambda: discover_gateways(args.discover_seconds, getattr(args, "http_port", 80), interfaces,
                                      _mdns_target(args))
    found = query()
    if len(found) <= 1:
        # One mDNS round can miss a responder (bench, 2026-11-07: 2 of 10 three-second rounds found
        # 3 or 1 of the 4 gateways). One hit is used without a prompt, so a miss would silently pick
        # the wrong gateway: ask once more and merge before trusting a single (or no) answer.
        print("Asking once more to be sure no gateway was missed...")
        known = {gw["host"] for gw in found}
        found = sorted(found + [gw for gw in query() if gw["host"] not in known], key=_ip_sort_key)
    return found


# --------------------------------------------------------------------------- #
# Settings, prompts, command line
# --------------------------------------------------------------------------- #

def settings_path():
    override = os.environ.get("OTGW_CAPTURE_SETTINGS")
    if override:
        return Path(override)
    base = os.environ.get("LOCALAPPDATA") or (os.environ.get("TEMP") if os.name == "nt" else None)
    if base:
        return Path(base) / "OTGW-capture" / "capture-settings.json"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "otgw-capture" / "capture-settings.json"


def load_settings():
    try:
        with open(settings_path(), encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_settings(args, persist_password):
    """Remember the last-used values to pre-fill the next run's prompts. The MQTT
    password is written only with -SaveSecrets and a non-empty password; a stored
    one is otherwise kept as it was (TASK-833, TASK-879). A run without a broker
    leaves the saved MQTT values alone, so the next run still pre-fills them
    (TASK-1453)."""
    path = settings_path()
    try:
        previous = load_settings()
        data = dict(previous)  # keep keys other tools added (WifiSsid, Hardware, ...)
        data["DeviceHost"] = args.device
        if args.broker:
            data.update({"BrokerHost": args.broker, "BrokerPort": args.broker_port,
                         "Username": args.username or ""})
            data.pop("Topic", None)   # TASK-1988: the topic filter is never kept; each run derives it from the gateway
        if persist_password and args.password:
            data["MqttPassword"] = args.password
        if getattr(args, "duration_choice", None):
            data["DurationChoice"] = args.duration_choice   # TASK-2965: the next run offers the same length first
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        if os.name != "nt":
            os.chmod(path, 0o600)
        return path
    except Exception:
        return None


def interactive():
    try:
        return sys.stdin is not None and sys.stdin.isatty()
    except Exception:
        return False


# TASK-2965: the interactive run asks how long to capture, so a tester who double-clicks the
# launcher can start the long run the field-run recipe asks for. Choice -> (long_run, duration).
DURATION_CHOICES = {"1": (False, None), "2": (True, 86400), "3": (True, 259200)}


def ask_duration(args, saved, ask_fn):
    """Ask the capture length when neither --duration nor --long-run was given. Sets args.long_run,
    args.duration and args.duration_choice (saved as the next default)."""
    default = str(saved.get("DurationChoice") or "1")
    if default not in DURATION_CHOICES:
        default = "1"
    print("How long?")
    print("  1) Until you press Q")
    print("  2) 24 hours (long run, recommended for SAT field data)")
    print("  3) 3 days")
    for _ in range(3):
        answer = ask_fn("Choice 1, 2 or 3", default).strip()
        if answer in DURATION_CHOICES:
            break
        print(f"Please type 1, 2 or 3 (not '{answer}').")
    else:
        answer = default
        print(f"Using choice {default}.")
    long_run, duration = DURATION_CHOICES[answer]
    if long_run:
        args.long_run = True
        args.duration = duration
    args.duration_choice = answer
    return answer


def ask(prompt, default=""):
    shown = f"{prompt} [{default}]: " if default else f"{prompt}: "
    try:
        answer = input(shown).strip()
    except EOFError:
        answer = ""
    return answer or default


def upload_folder_command(upload, platform=None):
    """TASK-2967: the command that shows the upload file in the file manager; None when there is no desktop to show it on."""
    platform = platform or sys.platform
    path = Path(upload).resolve()
    if platform == "win32":
        # The full path: for a bare name Windows also looks in the current folder, often the one with the downloads.
        # One string: explorer does not understand the quoting of an argument list.
        windows = os.environ.get("SystemRoot") or r"C:\Windows"
        return f'"{windows}\\explorer.exe" /select,"{path}"'
    if platform == "darwin":
        return ["/usr/bin/open", "-R", str(path)]
    opener = shutil.which("xdg-open")
    if opener and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return [opener, str(path.parent)]
    return None


def offer_upload_folder(upload, no_prompt):
    """TASK-2967 (CLI review C7): after an interactive run, offer to open the folder with the upload file selected.
    Not through ask(): there a closed input means the default, and here it must mean no."""
    # stdout too: on Windows isatty() is true for NUL, and a script that reads our output expects the upload path as the last line
    if no_prompt or not interactive() or not sys.stdout.isatty():
        return
    command = upload_folder_command(upload)
    if command is None:
        return
    previous = signal.getsignal(signal.SIGINT)
    try:
        signal.signal(signal.SIGINT, signal.default_int_handler)   # the capture's own handler only sets a flag: Ctrl+C has to end this question
        answer = input("Open the folder with the upload file? [Y/n]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return
    finally:
        signal.signal(signal.SIGINT, previous if previous is not None else signal.SIG_DFL)
    if answer not in ("", "y", "yes"):
        return
    try:
        # The exit code says nothing: explorer returns 1 after a success too.
        subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        print(f"Could not open the folder ({exc}). The file is here: {upload}")


ALIASES = {
    "-DeviceHost": "--device", "-BrokerHost": "--broker", "-BrokerPort": "--broker-port",
    "-Topic": "--topic", "-MqttAllTopics": "--mqtt-all-topics", "-Username": "--username", "-Password": "--password",
    "-SaveSecrets": "--save-secrets", "-OutputRoot": "--output-root", "-DurationSeconds": "--duration",
    "-TelnetConnectTimeoutSeconds": "--telnet-connect-timeout-seconds",
    "-TelnetReconnectDelayMilliseconds": "--telnet-reconnect-delay-ms",
    "-TelnetPostDisconnectDelayMilliseconds": "--telnet-post-disconnect-delay-ms",
    "-TelnetIdleCheckSeconds": "--telnet-idle-check-seconds",
    "-StreamSilentMinutes": "--stream-silent-minutes",
    "-SkipBrowserCapture": "--skip-browser-capture", "-BrowserUrl": "--browser-url",
    "-BrowserDebugPort": "--browser-debug-port", "-BrowserPath": "--browser-path", "-Browser": "--browser",
    "-SkipDeviceState": "--skip-device-state", "-SkipGraphHistory": "--skip-graph-history", "-SkipDiagRecording": "--skip-diag-recording",
    "-SkipHttpProbes": "--skip-http-probes", "-HttpProbeTimeoutSeconds": "--http-probe-timeout-seconds",
    "-SkipCrashlogCapture": "--skip-crashlog-capture", "-CrashlogUrl": "--crashlog-url",
    "-CrashlogPollSeconds": "--crashlog-poll-seconds", "-NoPrompt": "--no-prompt",
    "-LongRun": "--long-run", "-Hourly": "--long-run", "-SnapshotSeconds": "--snapshot-seconds",
    "-MinFreeGb": "--min-free-gb", "-Discover": "--discover", "-DiscoverSeconds": "--discover-seconds",
    "-Help": "--help", "-?": "--help", "/?": "--help",
    "--user": "--username", "--duration-seconds": "--duration",
    "--telnet-reconnect-delay-milliseconds": "--telnet-reconnect-delay-ms",
    "--telnet-post-disconnect-delay-milliseconds": "--telnet-post-disconnect-delay-ms",
    # Accepted and ignored: there is no mosquitto_sub any more (ADR-202).
    "-MosquittoSubPath": "--mosquitto-sub-path", "-SkipToolInstall": "--skip-tool-install",
}


def normalize_argv(argv):
    lowered = {k.lower(): v for k, v in ALIASES.items()}
    out = []
    for arg in argv:
        name, eq, value = arg.partition("=")
        mapped = lowered.get(name.lower())
        if mapped and (not eq or name.startswith("--")):
            out.append(mapped + (eq + value if eq else ""))
        else:
            out.append(arg)
    return out


def ranged(lo, hi, allow_zero=False):
    def check(text):
        value = int(text)
        if (allow_zero and value == 0) or lo <= value <= hi:
            return value
        raise argparse.ArgumentTypeError(f"must be {'0 or ' if allow_zero else ''}{lo}..{hi}")
    return check


def build_parser():
    p = argparse.ArgumentParser(
        prog="capture-mqtt-debug",
        description="OTGW diagnostic capture: telnet debug, MQTT, browser devtools, crash log and HTTP "
                    "probes, merged into ONE transcript file to upload. Press Q or Ctrl+C to stop.",
        epilog="3-day capture: add --long-run --duration 259200 (also switched on by any --duration above 2 h). "
               "Every stream then writes one segment per wall-clock hour, each finished hour is packed into "
               "hours/YYYYMMDD-HH.zip, index.csv lists lines, bytes, first/last time and gaps per hour and stream, "
               "the device is snapshotted every 5 min and the run stops cleanly when free disk space drops below "
               "--min-free-gb. "
               "PowerShell-style names work too: -DeviceHost, -BrokerHost, -DurationSeconds, -SaveSecrets, -LongRun, ...",
        allow_abbrev=False)
    p.add_argument("--device", metavar="HOST",
                   help="OTGW device host or IP; when missing, the gateways on the network are listed to pick from")
    p.add_argument("--discover", action="store_true",
                   help="list the OTGW gateways found on the network (mDNS) and exit without a capture")
    p.add_argument("--discover-seconds", type=ranged(1, 30), default=DISCOVER_SECONDS_DEFAULT,
                   help=f"how long to wait for mDNS answers (default {DISCOVER_SECONDS_DEFAULT})")
    p.add_argument("--broker", metavar="HOST", help="MQTT broker host; empty = skip the MQTT stream")
    p.add_argument("--broker-port", type=ranged(1, 65535), default=None,
                   help="MQTT broker port (default: the gateway's own setting, else 1883)")
    p.add_argument("--mqtt-all-topics", action="store_true",
                   help="record EVERY topic on the broker ('#'), other devices included; without it the capture "
                        "records only what this gateway publishes (TASK-1988)")
    p.add_argument("--topic", default=None,
                   help="MQTT topic filter, only together with --mqtt-all-topics (default with it: '#')")
    p.add_argument("--username", help="MQTT username (blank = anonymous)")
    p.add_argument("--password", help="MQTT password (prompted when a username is given)")
    p.add_argument("--save-secrets", action="store_true",
                   help="also store the MQTT password in the local settings file, for unattended runs")
    p.add_argument("--output-root", default="logs/mqtt-diagnostics")
    p.add_argument("--duration", type=ranged(1, 2147483647),
                   help="stop after N seconds (default: until Q/Ctrl+C); 259200 = 3 days. Above 7200 s the long-run mode starts by itself")
    p.add_argument("--long-run", "--hourly", action="store_true", dest="long_run",
                   help="long-run mode (TASK-1523): one segment per wall-clock hour, each finished hour zipped into "
                        "hours/YYYYMMDD-HH.zip, index.csv instead of one merged transcript, device snapshots, disk guard")
    p.add_argument("--snapshot-seconds", type=ranged(1, 86400, allow_zero=True), default=None,
                   help="device snapshot interval in seconds: /api/v2/device/info and /api/v2/sat?detail=full into "
                        "snapshots.log, one request at a time (default 300 in long-run mode, off otherwise; 0 = off)")
    p.add_argument("--min-free-gb", type=float, default=DISK_FLOOR_GB_DEFAULT,
                   help="long-run mode: stop cleanly when free disk space drops below this many GB (default 1.0)")
    p.add_argument("--no-prompt", action="store_true", help="never prompt; fail when the device host is missing")
    p.add_argument("--telnet-connect-timeout-seconds", type=ranged(2, 60), default=6)
    p.add_argument("--telnet-reconnect-delay-ms", type=ranged(250, 60000), default=500)
    p.add_argument("--telnet-post-disconnect-delay-ms", type=ranged(250, 60000), default=1000)
    p.add_argument("--telnet-idle-check-seconds", type=ranged(1, 3600, allow_zero=True), default=60,
                   help="health-probe a silent telnet link after N s (0 = off)")
    p.add_argument("--stream-silent-minutes", type=ranged(1, 1440, allow_zero=True), default=10,
                   help="report telnet.log, otframes.log or mqtt.log when it wrote nothing for N min; a silent telnet or /ws "
                        "stream is also reconnected once while the device answers its health probe (0 = off)")
    p.add_argument("--zip", action="store_true", dest="zip_only",
                   help="long run: keep the earlier upload build (hour zips stored as they are, so a big run needs two "
                        "parts) instead of one .tar.xz with the hours unpacked (TASK-3166)")
    p.add_argument("--skip-browser-capture", action="store_true")
    p.add_argument("--browser-url")
    p.add_argument("--browser-debug-port", type=ranged(1, 65535), default=9222)
    p.add_argument("--browser-path")
    p.add_argument("--browser", choices=("auto", "chromium", "safari"), default="auto",
                   help="browser for the devtools capture: auto = Edge/Chrome/Chromium, else Safari on macOS; "
                        "safari needs Develop > Allow Remote Automation (default auto)")
    p.add_argument("--skip-http-probes", action="store_true")
    p.add_argument("--skip-coredump", action="store_true",
                   help="do not fetch the stored core dump (GET /api/v2/device/coredump) at the end of the capture")
    p.add_argument("--skip-graph-history", action="store_true",
                   help="do not fetch the device graph history (GET /api/v2/graph/history, kept as JSON and as the "
                        "web UI CSV) at start, stop and every hour of a long run")
    p.add_argument("--skip-device-state", action="store_true",
                   help="do not read the device state (every read-only diagnostic REST GET and the state files the "
                        "firmware keeps, secrets redacted) at start, stop and, for the changing ones, every hour")
    p.add_argument("--skip-diag-recording", action="store_true",
                   help="do not download a diagnostic recording the device holds (GET /api/v2/diag/recording); "
                        "the tool never starts or stops a recording")
    p.add_argument("--http-probe-timeout-seconds", type=ranged(1, 60), default=10)
    p.add_argument("--skip-frame-capture", action="store_true",
                   help="do not record otframes.log / otgw_simulation.log (raw OpenTherm frames)")
    p.add_argument("--sat-trace", action="store_true",
                   help="also switch on the high-volume SAT trace (telnet key 8, off by default)")
    p.add_argument("--skip-crashlog-capture", action="store_true")
    p.add_argument("--crashlog-url")
    p.add_argument("--crashlog-poll-seconds", type=ranged(5, 3600), default=30)
    p.add_argument("--crashlog-always", action="store_true",
                   help="read the crash log and reboot_log.txt on every poll (the old behaviour); by default they are read at the start, "
                        "when device/info bootcount changes and at the stop (TASK-3169)")
    # Test and bench hooks; not needed for a normal capture.
    p.add_argument("--telnet-port", type=ranged(1, 65535), default=23, help=argparse.SUPPRESS)
    p.add_argument("--http-port", type=ranged(1, 65535), default=80, help=argparse.SUPPRESS)
    p.add_argument("--mdns-target", help=argparse.SUPPRESS)      # HOST:PORT instead of 224.0.0.251:5353
    p.add_argument("--mdns-interface", help=argparse.SUPPRESS)   # one interface address instead of all
    p.add_argument("--safaridriver-path", help=argparse.SUPPRESS)
    p.add_argument("--idle-check-floor", type=int, default=15, help=argparse.SUPPRESS)
    p.add_argument("--mosquitto-sub-path", help=argparse.SUPPRESS)
    p.add_argument("--skip-tool-install", action="store_true", help=argparse.SUPPRESS)
    return p


MQTT_ALL_TOPICS_WARNING = ("WARNING: --mqtt-all-topics records EVERY topic on the broker, so messages of other "
                           "devices on it (and of other gateways) are in this capture. Check before you share it.")


def own_mqtt_topic(topic, gateway):
    """TASK-1988: True when the firmware of this gateway publishes `topic`. Every publish funnels through
    mqttPublishRaw() (MQTTstuff.ino); its topics are, checked against the source on 2026-11-15:
      - <toptopic>/value/<uniqueid> itself (the retained LWT online/offline) and everything below it: values, state,
        SAT and the SAT BLE state topics (sendMQTTData() prefixes MQTTPubNamespace; the v2 migration clears retained
        topics under the same namespace);
      - <haprefix>/<component>/<uniqueid>/.../config: every HA discovery config (MQTTHaDiscovery.cpp, MQTTstuff.ino);
      - <haprefix>/sensor/<uniqueid>_ble_<mac>_<kind>/config: the SAT BLE sensor configs (MQTTstuff.ino), the one
        format where the unique id is a prefix inside a level.
    Never the command topics <toptopic>/set/<uniqueid>/...: other clients publish those."""
    top, uid, ha = gateway["toptopic"], gateway["uniqueid"], gateway.get("haprefix") or ""
    ns = f"{top}/value/{uid}"
    if topic == ns or topic.startswith(ns + "/"):
        return True
    if ha and topic.startswith(ha + "/"):
        rest = topic[len(ha) + 1:].split("/")
        if len(rest) >= 3 and rest[-1] == "config":
            return rest[1] == uid or (rest[0] == "sensor" and len(rest) == 3 and rest[1].startswith(uid + "_ble_"))
    return False


def mqtt_topic_filters(gateway, all_topics, topic):
    """TASK-1988 (Robert, 2026-11-15): by default the capture records only what this gateway publishes
    (own_mqtt_topic()). Not other devices, not other gateways, not the command topics others publish.
    --mqtt-all-topics is the deliberate opt-in for '#' (or --topic with it).

    gateway: read_gateway_mqtt()'s dict or None. Returns (filters, keep, warning, note): filters is the list to
    subscribe to (empty: record no MQTT), keep the per-message check before a line is written (None: keep all),
    warning is set for the opt-in, note says why the list is empty. Raises ValueError for --topic without
    --mqtt-all-topics."""
    if topic and not all_topics:
        raise ValueError("--topic only works together with --mqtt-all-topics; without it the capture records "
                         "this gateway's own topics")
    if all_topics:
        return [topic or "#"], None, MQTT_ALL_TOPICS_WARNING, None
    top = (gateway or {}).get("toptopic") or ""
    uid = (gateway or {}).get("uniqueid") or ""
    ha = (gateway or {}).get("haprefix") or ""
    if not top or not uid or any(c in top + uid + ha for c in "#+"):
        return [], None, None, ("this gateway's MQTT topic prefix or unique id could not be read, so no MQTT is "
                                "recorded (the capture never falls back to every topic; --mqtt-all-topics does that "
                                "on purpose)")
    filters = [f"{top}/value/{uid}/#"]
    if ha:
        # the BLE configs carry the unique id inside a level, which no MQTT filter can express: subscribe to the
        # sensor configs and let own_mqtt_topic() drop every other device's before anything is written
        filters += [f"{ha}/+/{uid}/#", f"{ha}/sensor/+/config"]
    gw = {"toptopic": top, "uniqueid": uid, "haprefix": ha}
    return filters, (lambda t: own_mqtt_topic(t, gw)), None, None


def read_gateway_mqtt(device, http_port, timeout=5):
    """Reads the MQTT settings the gateway itself uses from GET /api/v2/settings (TASK-1677), so the
    capture listens on the same broker instead of a typed address. Returns (dict or None, reason).
    The dict holds enable, broker, port, user and password_length: the firmware never returns the
    password itself, only its length as "password=N" (restAPI.ino), or None when that is missing."""
    base = f"http://{device}" + ("" if http_port == 80 else f":{http_port}")
    status, body, error, _ = http_get(base + "/api/v2/settings", timeout)
    if status != 200:
        if status == 401:
            return None, "HTTP 401 (the gateway has an admin password)"
        return None, f"HTTP {status}" if status else (error or "no answer")
    try:
        settings = json.loads(body.decode("utf-8", "replace")).get("settings", {})
        value = lambda name: (settings.get(name) or {}).get("value")
        found = {"enable": bool(value("mqttenable")), "broker": str(value("mqttbroker") or "").strip(),
                 "port": value("mqttbrokerport"), "user": str(value("mqttuser") or "").strip(),
                 # TASK-1988: what this gateway publishes under (MQTTstuff.ino: <toptopic>/value/<uniqueid>,
                 # HA discovery <haprefix>/<component>/<uniqueid>/.../config)
                 "toptopic": str(value("mqtttoptopic") or "").strip(),
                 "haprefix": str(value("mqtthaprefix") or "").strip(),
                 "uniqueid": str(value("mqttuniqueid") or "").strip()}
        length = re.fullmatch(r"password=(\d+)", str(value("mqttpasswd") or ""))
        found["password_length"] = int(length.group(1)) if length else None
    except Exception as exc:
        return None, f"unreadable answer ({type(exc).__name__})"
    if not isinstance(found["port"], int) or not 1 <= found["port"] <= 65535:
        found["port"] = None
    return found, None


def read_gateway_mqtt_password(device, http_port, timeout=5):
    """Reads the MQTT password from the gateway's own /settings.ini (TASK-1690). The REST API only
    reports its length, but the settings file holds it in clear text and the firmware serves it
    behind the admin password (ADR-056, FSexplorer.ino). Returns (password or None, reason). The
    value is kept in memory only: it is never printed, logged or written to the capture."""
    base = f"http://{device}" + ("" if http_port == 80 else f":{http_port}")
    status, body, error, _ = http_get(base + "/settings.ini", timeout)
    if status != 200:
        if status in (401, 403):
            return None, f"HTTP {status} (the gateway has an admin password)"
        return None, f"HTTP {status}" if status else (error or "no answer")
    try:
        data = json.loads(body.decode("utf-8", "replace"))
        value = next((v for k, v in data.items() if k.lower() == "mqttpasswd"), None)
    except Exception as exc:
        return None, f"unreadable settings file ({type(exc).__name__})"
    if not isinstance(value, str):
        return None, "no MQTT password in the settings file"
    return value, None


def resolve_inputs(args, parser):
    saved = load_settings()
    can_prompt = interactive() and not args.no_prompt
    broker_given = args.broker is not None
    port_given = args.broker_port is not None
    if not args.device and can_prompt:
        # TASK-1690: offer the gateways that answer on the network before asking for a host.
        saved_host = str(saved.get("DeviceHost") or "")
        args.device = choose_gateway(run_discovery(args), saved_host, ask)
        if args.device is None:
            print("No OTGW answered on the network (mDNS); enter its host or IP address.")
            args.device = ask("OTGW device host", saved_host)
    if not args.device:
        parser.error("Device host is required (--device / -DeviceHost).")

    # TASK-1677: take the broker from the gateway, so a typo cannot leave the MQTT stream empty.
    gateway, reason = read_gateway_mqtt(args.device, getattr(args, "http_port", 80))
    # TASK-1988: subscribe only to what this gateway publishes, unless --mqtt-all-topics asks for everything.
    try:
        args.mqtt_filters, args.mqtt_keep, args.mqtt_warning, args.mqtt_note = mqtt_topic_filters(
            gateway, getattr(args, "mqtt_all_topics", False), getattr(args, "topic", None))
    except ValueError as exc:
        parser.error(str(exc))
    if args.mqtt_warning:
        print(args.mqtt_warning)
    if gateway is not None and gateway["enable"] and gateway["broker"]:
        gw_port = gateway["port"] or 1883
        if broker_given and args.broker.strip() and (args.broker.strip(), args.broker_port or gw_port) != (gateway["broker"], gw_port):
            print(f"WARNING: --broker {args.broker.strip()}:{args.broker_port or gw_port} differs from the gateway's "
                  f"own MQTT broker {gateway['broker']}:{gw_port}. Using yours; leave --broker out to use the gateway's.")
        elif not broker_given:
            args.broker = gateway["broker"]
            if not port_given:
                args.broker_port = gw_port
            if args.username is None:
                args.username = gateway["user"]
            print(f"MQTT broker read from the gateway: {args.broker}:{args.broker_port or gw_port}"
                  + (f", user {args.username}" if args.username else ", anonymous"))
    elif gateway is not None and not broker_given:
        if not gateway["enable"]:
            print("MQTT is off on the gateway: the MQTT stream is skipped (telnet, frames and probes still run).")
        else:
            print("The gateway has no MQTT broker set: the MQTT stream is skipped.")
        args.broker = ""
    elif gateway is None:
        print(f"Note: could not read the MQTT settings from the gateway ({reason}); "
              "enter the broker exactly as set in the gateway (Settings, MQTT).")

    if not broker_given and args.broker is None and can_prompt:
        args.broker = ask("MQTT broker host (Enter = skip MQTT)", str(saved.get("BrokerHost") or ""))
    args.broker = (args.broker or "").strip()
    if args.broker_port is None:
        same_as_gateway = gateway is not None and args.broker == gateway["broker"]
        args.broker_port = (gateway["port"] or 1883) if same_as_gateway else 1883
    if args.broker and args.username is None and can_prompt and not broker_given:
        args.username = ask("MQTT username (blank for anonymous)", str(saved.get("Username") or ""))
    if args.broker and args.username and not args.password:
        # TASK-1690: the REST API reports only the length of the gateway's MQTT password. 0 means the
        # gateway logs in without one, so the capture does too. N > 0: read it from the gateway's
        # /settings.ini (length must match), else a saved password of that length, else ask.
        gw_length = None
        if gateway is not None and args.broker == gateway["broker"] and args.username == gateway["user"]:
            gw_length = gateway.get("password_length")
        stored = saved.get("MqttPassword")
        stored = str(stored) if stored and args.username == saved.get("Username") else None
        fetched, reason = None, None
        if gw_length:
            fetched, reason = read_gateway_mqtt_password(args.device, getattr(args, "http_port", 80))
            if fetched is not None and len(fetched) != gw_length:
                fetched, reason = None, "the settings file and the API disagree on its length"
        if gw_length == 0:
            print("The gateway logs in to the broker without a password: none is asked.")
        elif fetched:
            args.password = fetched
            print("MQTT password read from the gateway (/settings.ini).")
        elif stored is not None and (gw_length is None or len(stored) == gw_length):
            args.password = stored
        elif can_prompt:
            if gw_length:
                print(f"Could not read the gateway's {gw_length}-character MQTT password ({reason}).")
            import getpass
            args.password = getpass.getpass(f"MQTT password for {args.username}: ")
    if args.password and not args.username:
        parser.error("Username is required when a password is supplied.")
    if can_prompt and args.duration is None and not args.long_run:
        ask_duration(args, saved, ask)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

class KeyReader:
    """Non-blocking single-key reader for the Q stop key; inert without a console."""

    def __init__(self):
        self.enabled = interactive()
        self.saved = None
        if self.enabled and os.name != "nt":
            try:
                import termios
                import tty
                self.saved = termios.tcgetattr(sys.stdin.fileno())
                tty.setcbreak(sys.stdin.fileno())
            except Exception:
                self.enabled = False

    def key(self):
        if not self.enabled:
            return None
        try:
            if os.name == "nt":
                import msvcrt
                return msvcrt.getwch() if msvcrt.kbhit() else None
            ready, _, _ = select.select([sys.stdin], [], [], 0)
            return sys.stdin.read(1) if ready else None
        except Exception:
            return None

    def close(self):
        if self.saved is not None:
            try:
                import termios
                termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self.saved)
            except Exception:
                pass


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(normalize_argv(sys.argv[1:] if argv is None else argv))
    if 0 < args.telnet_idle_check_seconds < args.idle_check_floor:
        parser.error(f"--telnet-idle-check-seconds must be 0 or >= {args.idle_check_floor}")
    if args.discover:
        gateways = run_discovery(args)
        if not gateways:
            print("No OTGW answered on the network (mDNS).")
            return 1
        print(f"Found {len(gateways)} OTGW gateway(s):")
        for number, gateway in enumerate(gateways, 1):
            print(f"  {number}) {format_gateway(gateway)}")
        return 0
    resolve_inputs(args, parser)
    saved_path = save_settings(args, args.save_secrets)

    http_base = f"http://{args.device}" + ("" if args.http_port == 80 else f":{args.http_port}")
    run_name = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_path = Path(args.output_root).resolve() / run_name
    run_path.mkdir(parents=True, exist_ok=True)
    long_run = bool(args.long_run or (args.duration and args.duration > LONG_RUN_AUTO_SECONDS))
    cap = Capture(run_path, hourly=long_run)
    flat_files = ("summary.txt", "mqtt.stderr.log", "browser.stderr.log", "script.error.log")
    if not long_run:
        flat_files = ("summary.txt", "telnet.log", "mqtt.log", "mqtt.stderr.log", "browser.log",
                      "browser.stderr.log", "crashlog.log", "script.error.log")
    for name in flat_files:
        cap.path(name).touch()

    def on_signal(reason):
        def handler(signum, frame):
            cap.request_stop(reason)
        return handler

    signal.signal(signal.SIGINT, on_signal("Ctrl+C/Ctrl+Break"))
    for sig_name, reason in (("SIGTERM", "terminated (SIGTERM)"), ("SIGHUP", "terminal closed (SIGHUP)"),
                             ("SIGBREAK", "Ctrl+C/Ctrl+Break")):
        if hasattr(signal, sig_name):
            try:
                signal.signal(getattr(signal, sig_name), on_signal(reason))
            except Exception:
                pass

    s = cap.summary
    s("OTGW MQTT diagnostic capture", echo=False)
    s(f"Run folder: {run_path}", echo=False)
    s(f"Started: {now_iso()}", echo=False)
    s(f"DeviceHost: {args.device}", echo=False)
    s(f"TelnetPort: {args.telnet_port}", echo=False)
    s(f"TelnetConnectTimeoutSeconds: {args.telnet_connect_timeout_seconds}", echo=False)
    s(f"TelnetPostDisconnectDelayMilliseconds: {args.telnet_post_disconnect_delay_ms}", echo=False)
    s(f"TelnetReconnectDelayMilliseconds: {args.telnet_reconnect_delay_ms}", echo=False)
    s(f"TelnetIdleCheckSeconds: {args.telnet_idle_check_seconds}", echo=False)
    s(f"BrokerHost: {args.broker or '(none)'}", echo=False)
    s(f"BrokerPort: {args.broker_port}", echo=False)
    s(f"Topic: {', '.join(getattr(args, 'mqtt_filters', None) or []) or 'none'}"
      + (" (--mqtt-all-topics)" if getattr(args, "mqtt_all_topics", False) else ""), echo=False)
    s(f"Username supplied: {bool(args.username)}", echo=False)
    s(f"DurationSeconds: {args.duration or 'until manual stop'}", echo=False)
    s(f"SkipBrowserCapture: {args.skip_browser_capture}", echo=False)
    s(f"SkipCrashlogCapture: {args.skip_crashlog_capture}", echo=False)
    s(f"SkipFrameCapture: {args.skip_frame_capture}", echo=False)
    s(f"SkipHttpProbes: {args.skip_http_probes}", echo=False)
    s(f"SkipCoredump: {args.skip_coredump}", echo=False)
    s(f"SkipDeviceState: {args.skip_device_state}", echo=False)
    s(f"SkipGraphHistory: {args.skip_graph_history}", echo=False)
    s(f"SkipDiagRecording: {args.skip_diag_recording}", echo=False)
    s(f"HttpProbeTimeoutSeconds: {args.http_probe_timeout_seconds}", echo=False)
    s(f"CrashlogPollSeconds: {args.crashlog_poll_seconds}", echo=False)
    snapshot_seconds = args.snapshot_seconds if args.snapshot_seconds is not None else (SNAPSHOT_SECONDS_DEFAULT if long_run else 0)
    s(f"LongRun: {long_run}", echo=False)
    s(f"SnapshotSeconds: {snapshot_seconds or 'off'}", echo=False)
    disk_guard = None
    if long_run:
        why = "--long-run" if args.long_run else f"--duration {args.duration} s is above {LONG_RUN_AUTO_SECONDS} s"
        s(f"LONG-RUN MODE IS ACTIVE ({why}): one segment per hour, every finished hour zipped with its CSV files. "
          f"When the capture ends, ONE file is made for you to upload: {upload_zip_path(run_path)}")
        cap.store.register("mqtt.log", header=MQTT_HOURLY_HEADER)
        disk_guard = DiskGuard(run_path, int(args.min_free_gb * 1024 ** 3))
        s(f"Long-run mode: one segment per wall-clock hour in live/, each finished hour zipped into hours/YYYYMMDD-HH.zip, "
          f"index.csv in {run_path}")
        s(disk_estimate_line(args.duration, disk_guard.floor))
        disk_guard.check(cap)
    s(f"Tool stderr log: {cap.path('error.txt')}", echo=False)
    if saved_path:
        s(f"Settings prefill saved: {saved_path}", echo=False)
    s("Telnet timeout strategy: adaptive (base + retry backoff, capped at 20s)", echo=False)
    s(f"Telnet idle check: {str(args.telnet_idle_check_seconds) + 's (health probe gated)' if args.telnet_idle_check_seconds else 'disabled'}", echo=False)
    s(f"Python: {sys.version.split()[0]} ({sys.executable})", echo=False)
    s(f"Platform: {sys.platform}", echo=False)

    workers = []
    browser = None
    if args.skip_browser_capture:
        s("Browser capture: disabled (--skip-browser-capture).")
    else:
        browser_path = None if args.browser == "safari" else find_browser(args.browser_path)
        safari_path = find_safaridriver(args.safaridriver_path) if args.browser == "safari" or (args.browser == "auto" and not browser_path) else None
        if args.browser == "safari" and not safari_path:
            s("Browser capture: skipped - --browser safari needs macOS with /usr/bin/safaridriver.")
        elif safari_path:
            port = select_debug_port(args.browser_debug_port)
            url = args.browser_url or f"{http_base}/"
            s(f"Browser capture: Safari ({safari_path})", echo=False)
            s(f"Browser url: {url}", echo=False)
            s(f"Browser WebDriver port: {port}", echo=False)
            browser = SafariCapture(cap, safari_path, url, port)
            browser.start()
            workers.append((browser, 15))
            s("Browser capture started (Safari automation window, writing browser.log; leave that window alone).")
        elif browser_path:
            port = select_debug_port(args.browser_debug_port)
            profile = Path(os.environ.get("TEMP") or os.environ.get("TMPDIR") or "/tmp") / f"otgw-browser-{run_name}-{os.getpid()}"
            profile.mkdir(parents=True, exist_ok=True)
            url = args.browser_url or f"{http_base}/"
            s(f"Browser capture: {browser_path}", echo=False)
            s(f"Browser url: {url}", echo=False)
            s(f"Browser CDP port: {port}", echo=False)
            browser = BrowserCapture(cap, browser_path, url, port, profile)
            browser.start()
            workers.append((browser, 12))
            s("Browser capture started (headless, writing browser.log; stderr in browser.stderr.log).")
        else:
            s("Browser capture: skipped - no Edge/Chrome/Chromium found and no Safari driver "
              "(pass --browser-path or --skip-browser-capture).")

    if args.skip_crashlog_capture:
        s("Crash-log capture: disabled (--skip-crashlog-capture).")
    else:
        crash_url = args.crashlog_url or f"{http_base}/api/v2/device/crashlog"
        s(f"Crash-log endpoint: {crash_url}", echo=False)
        s(f"Crash-log reboot-log file: {http_base}/reboot_log.txt", echo=False)
        s(f"Crash-log poll interval: {args.crashlog_poll_seconds}s", echo=False)
        crash = CrashlogCapture(cap, crash_url, f"{http_base}/reboot_log.txt", args.crashlog_poll_seconds,
                                info_url=f"{http_base}/api/v2/device/info", always=args.crashlog_always)
        crash.start()
        workers.append((crash, 25))
        s("Crash-log capture started (polling, writing crashlog.log).")

    if args.skip_frame_capture:
        s("Frame recorder: disabled (--skip-frame-capture).")
    else:
        frames = FrameCapture(cap, args.device, args.http_port)
        frames.silent_reconnect = silent_reconnect_seconds(args)
        frames.start()
        workers.append((frames, 10))
        s(f"Frame recorder started: ws://{args.device}:{args.http_port}/ws -> {FRAMES_LOG}, {SIM_LOG} (kept next to the transcript).")

    device_data = None
    if not (args.skip_graph_history and args.skip_diag_recording and args.skip_device_state):
        device_data = DeviceDataCapture(cap, http_base, graph=not args.skip_graph_history,
                                        diag=not args.skip_diag_recording, state=not args.skip_device_state,
                                        hourly=long_run)
        device_data.start()
        workers.append((device_data, GRAPH_HISTORY_TIMEOUT + 65))
        s("Device data: device state, graph history and diag recording at start and stop"
          + (", and every hour." if long_run else "."))

    if snapshot_seconds:
        snapshots = SnapshotCapture(cap, http_base, snapshot_seconds)
        snapshots.start()
        workers.append((snapshots, SNAPSHOT_TIMEOUT + 5))
        s(f"Device snapshots started: every {snapshot_seconds} s, {', '.join(SNAPSHOT_PATHS)} -> {SNAPSHOTS_LOG}")

    keep_awake = KeepAwake()        # TASK-3006
    s(keep_awake.acquire())
    sleep_watch = SleepWatch(cap)   # TASK-2922
    sleep_watch.start()
    workers.append((sleep_watch, 5))

    mqtt_capture = None
    mqtt_filters = getattr(args, "mqtt_filters", None) or []
    if not args.broker:
        s("MQTT capture skipped: no BrokerHost given (telnet, probe and crash log still run).")
    elif not mqtt_filters:
        s(f"MQTT capture skipped: {getattr(args, 'mqtt_note', None) or 'no topics to record'}.")
    else:
        if getattr(args, "mqtt_warning", None):
            s(args.mqtt_warning)   # TASK-1988: console and summary.txt say other devices are in this capture
        try:
            mqtt_capture = MqttCapture(cap, args.broker, args.broker_port, mqtt_filters, args.username, args.password,
                                       keep=getattr(args, "mqtt_keep", None))
            mqtt_capture.start()
            s(f"MQTT capture started: paho-mqtt, broker {args.broker}:{args.broker_port}, "
              f"topics {', '.join(mqtt_filters)}"
              + (" (only what this gateway publishes; the sensor-config subscription also brings other devices' "
                 "configs to the tool, dropped before writing)" if getattr(args, "mqtt_keep", None) else "")
              + " (writing mqtt.log).")
        except Exception as exc:
            mqtt_capture = None
            s(f"MQTT capture disabled: {type(exc).__name__}: {exc}")
            cap.script_error(f"MQTT capture disabled: {type(exc).__name__}: {exc}")

    telnet = TelnetCapture(cap, args.device, args.telnet_port, http_base, args.telnet_connect_timeout_seconds,
                           args.telnet_reconnect_delay_ms / 1000.0, args.telnet_post_disconnect_delay_ms / 1000.0,
                           args.telnet_idle_check_seconds)
    telnet.include_trace = args.sat_trace
    telnet.silent_reconnect = silent_reconnect_seconds(args)
    telnet.start()
    s(f"Capture started: {now_iso()}", echo=False)
    print(f"Capturing into {run_path}")
    print("Press Q to stop cleanly (Ctrl+C also stops).", flush=True)

    watched = ["telnet.log"] + ([] if args.skip_frame_capture else [FRAMES_LOG]) + (["mqtt.log"] if mqtt_capture else [])
    stream_watch = StreamWatch(cap, watched, args.stream_silent_minutes * 60)
    keys = KeyReader()
    started = time.monotonic()
    next_disk_check = started + DISK_CHECK_SECONDS
    next_watch = started + STREAM_WATCH_CHECK_SECONDS
    try:
        while not cap.stopping():
            if args.duration and time.monotonic() - started >= args.duration:
                cap.request_stop("duration elapsed")
                break
            if long_run:
                cap.store.tick()
                if time.monotonic() >= next_disk_check:
                    next_disk_check = time.monotonic() + DISK_CHECK_SECONDS
                    if not disk_guard.check(cap):
                        break
            if time.monotonic() >= next_watch:
                next_watch = time.monotonic() + STREAM_WATCH_CHECK_SECONDS
                stream_watch.check()
            key = keys.key()
            if key in ("q", "Q"):
                cap.request_stop("Q key")
                break
            cap.stop_event.wait(0.2)
    except KeyboardInterrupt:
        cap.request_stop("Ctrl+C/Ctrl+Break")
    finally:
        keys.close()
        cap.request_stop("capture shutdown")

    print()
    keep_awake.release()
    stream_watch.check()
    stream_watch.close()
    s(f"Capture stop reason: {cap.stop_reason}")
    s(f"Stopping: {now_iso()}", echo=False)
    if mqtt_capture:
        mqtt_capture.stop()
    telnet.join(timeout=20)
    if telnet.is_alive():
        s("Telnet capture worker did not stop within 20s.")
    for worker, grace in workers:
        worker.join(timeout=grace)
        if worker.is_alive():
            s(f"{worker.name} capture worker did not stop within {grace}s.")
    if browser is not None:
        browser.stop_browser()

    if args.skip_http_probes:
        s("HTTP probes: disabled (--skip-http-probes).", echo=False)
    else:
        print("Running post-capture HTTP probes -> curl-probes.log", flush=True)
        try:
            run_http_probes(cap, http_base, args.http_probe_timeout_seconds)
            s(f"HTTP probes: ran {len(PROBE_PATHS)} request(s) -> curl-probes.log", echo=False)
        except Exception as exc:
            s("HTTP probes: failed (see error.txt)", echo=False)
            cap.script_error(f"HTTP probes failed: {type(exc).__name__}: {exc}")

    diag_since = device_data.diag_since if device_data is not None else None
    if not args.skip_device_state:
        try:
            sweep_device(cap, http_base, "stop")
        except Exception as exc:
            cap.script_error(f"Device state at stop failed: {type(exc).__name__}: {exc}")
    if not args.skip_graph_history:
        try:
            fetch_graph_history(cap, http_base, "stop")
        except Exception as exc:
            cap.script_error(f"Graph history at stop failed: {type(exc).__name__}: {exc}")
    if not args.skip_diag_recording:
        try:
            fetch_diag_recording(cap, http_base, "stop", since=diag_since)
        except Exception as exc:
            cap.script_error(f"Diag recording at stop failed: {type(exc).__name__}: {exc}")

    if args.skip_coredump:
        s("Core dump: not fetched (--skip-coredump).", echo=False)
    else:
        try:
            fetch_coredump(cap, http_base, args.http_probe_timeout_seconds)
        except Exception as exc:
            s("Core dump: failed (see error.txt)", echo=False)
            cap.script_error(f"Core dump fetch failed: {type(exc).__name__}: {exc}")

    try:
        filename = resolve_metadata(cap, args.device, http_base, run_name)
    except Exception as exc:
        cap.script_error(f"Metadata resolution failed: {exc}")
        filename = f"transcript-{run_name}-unknown-version-{args.device}-unknown-id.txt"
    transcript = run_path / filename
    s(f"Transcript filename: {filename}", echo=False)
    s(f"Finished: {now_iso()}", echo=False)

    tail = cap.store.tail_text(TAIL_LINES) if long_run else None
    cap.store.close()   # long run: packs the last partial hour into hours/ and finishes index.csv
    for integrity_line in cap.store.integrity_lines():   # TASK-3006: received against saved, per stream
        s(integrity_line, echo=("WARNING" in integrity_line))

    try:
        build_tool_error_log(cap)
        merge_transcript(cap, transcript, tail)
    except Exception as exc:
        print(f"Could not build the merged transcript ({exc}); intermediate capture files were kept.", file=sys.stderr)
        print(f"Diagnostic capture folder: {run_path}")
        return 1
    upload = None
    try:
        upload = build_upload_zip(cap, transcript, long_run, zip_only=bool(getattr(args, "zip_only", False)))   # before the intermediate files are removed
    except Exception as exc:
        print(f"Could not build the upload zip ({exc}); the transcript and the run folder were kept.", file=sys.stderr)
    for name in INTERMEDIATE_FILES:
        try:
            cap.path(name).unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass
    if browser is not None and browser.profile_dir:
        import shutil
        shutil.rmtree(browser.profile_dir, ignore_errors=True)
    for name in (FRAMES_LOG, SIM_LOG):
        if cap.path(name).exists():
            print(f"Raw OpenTherm frames (kept, for replays): {cap.path(name)}")
    if long_run:
        print(f"Hour archives: {cap.store.hours_root} (one zip per hour, CSV files inside), index: {cap.store.index_path}")
    print(f"Diagnostic capture folder: {run_path}")
    print(f"Merged transcript: {transcript}")
    if upload is not None:
        part2 = upload_part2_path(run_path)
        if part2.exists():   # TASK-1986: too big for one Discord attachment
            print(f"Upload these two files: {upload} and {part2}", flush=True)
        else:
            print(f"Upload this one file: {upload}", flush=True)
    signalled = cap.stop_reason in ("Ctrl+C/Ctrl+Break", "terminated (SIGTERM)", "terminal closed (SIGHUP)")
    if upload is None:
        return 1
    if cap.stop_reason not in ("terminated (SIGTERM)", "terminal closed (SIGHUP)"):   # nobody is there to answer
        offer_upload_folder(upload, args.no_prompt)
    return 130 if signalled else 0


if __name__ == "__main__":
    sys.exit(main())
