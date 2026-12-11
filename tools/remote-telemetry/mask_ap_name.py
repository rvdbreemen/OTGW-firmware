#!/usr/bin/env python3
"""Masks the fallback WiFi AP's own name in stored remote telemetry records (TASK-3413, cleanup after fix 378ad745c).

Before that fix the recorder logged the fallback AP name `OTGW-` + the last three MAC bytes in hex (six upper-case hex digits)
as clear text in the debug section (printf argument, raw line) and in text events. The fixed firmware writes eleven asterisks in its
place (localRecording.h diagScrubWord: `*` of the same length). This tool does the same to what is already stored in the
PocketBase collection `batches`: it decodes each record, replaces every match of the name by eleven asterisks, encodes the record
again (same format number, new CRC-32 for fmt 5) and writes back only the field `payload`.

    mask_ap_name.py scan    --device-uid UID --day YYYY-MM-DD --ids-out FILE     read only; counts on stdout
    mask_ap_name.py apply   --ids FILE --backup FILE --log FILE                   backup, patch, read back, one row at a time
    mask_ap_name.py restore --backup FILE --log FILE                              puts the original payloads back

Rules of the tool (the cleanup plan lives in OTGW-poc-dev-evidence, section 3 to 6):
 - It never holds a credential: the superuser address and password are typed at a prompt (a terminal is required), kept in memory,
   never written to a file, an argument or the log. The PocketBase address comes from --pb-url or OTGW_PB_URL, no default.
 - Every record is verified before it is written: the new payload decodes to the same sections, equals the old decoded data with
   only the name spans replaced by asterisks of the same length, holds no name any more and fits the 65,536-character field.
   A record that fails any check is never written; the run stops at the first error.
 - The backup of the original payload (JSON lines with sha256, mode 600) is written and flushed BEFORE the patch. The patch is read
   back and compared with the new payload by sha256. A second run finds nothing to do.
 - Log and stdout carry counts only: never a record id, a unit id, a name or a payload.
Standard library only, plus otrec.py next to this file.
"""
import argparse
import base64
import binascii
import datetime
import getpass
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import otrec  # noqa: E402

AP_RE = re.compile(rb"OTGW-[0-9A-F]{6}")
MASK = b"*" * 11                    # what the fixed firmware writes for the name (11 characters)
PAYLOAD_MAX_CHARS = 65536           # the batches.payload field limit (pb_migrations/1763100000_otgw_recorder.js)
RAW_MAX_BYTES = 8 << 20             # refuse a record that inflates to more than this (corrupt length fields)
TEXT_SECTIONS = (otrec.SEC_DBG, otrec.SEC_DBG_Z, otrec.SEC_EVT)   # sections that can hold printable text


class RecordError(ValueError):
    """A record (or a file) that the tool refuses to rewrite or accept."""


class PBError(RuntimeError):
    """The server did not do what the tool asked."""


class Result:
    def __init__(self, payload, matches):
        self.payload = payload
        self.matches = matches


# ---------------------------------------------------------------- records

def split_sections(raw):
    """[(type, data)] of a fmt 4 payload: `type u8, LEB128 length, data`, the sections cover all bytes."""
    out, i = [], 0
    try:
        while i < len(raw):
            typ = raw[i]
            n, used = otrec._unleb(raw[i + 1:])
            start = i + 1 + used
            if start + n > len(raw):
                raise RecordError("section runs past the end of the record")
            out.append((typ, raw[start:start + n]))
            i = start + n
    except ValueError as e:
        raise RecordError("bad section header: %s" % e)
    return out


def join_sections(sections):
    return b"".join(bytes([t]) + otrec._leb(len(d)) + d for t, d in sections)


def _inflate(data):
    d = zlib.decompressobj()
    try:
        out = d.decompress(data, RAW_MAX_BYTES + 1)
    except zlib.error as e:
        raise RecordError("debug section does not inflate: %s" % e)
    if len(out) > RAW_MAX_BYTES or d.unconsumed_tail:
        raise RecordError("debug section inflates to more than the limit")
    return out


def _decode(fmt, b64):
    """fmt 4 or 5 payload text -> [(type, data)] with zlib debug sections inflated, and the sections as stored."""
    try:
        body = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError) as e:
        raise RecordError("payload is not base64: %s" % e)
    if fmt == otrec.FMT_MIX_LZ:
        try:
            n, _ = otrec._unleb(body)
            if n > RAW_MAX_BYTES:
                raise RecordError("record raw length above the limit")
            body = otrec.lz_decode(body)
        except RecordError:
            raise
        except Exception as e:                      # LzCrcError, IndexError, ValueError on corrupt data
            raise RecordError("fmt 5 record does not decode: %s" % e.__class__.__name__)
    return split_sections(body)


def _inflated(sections):
    return [(t, _inflate(d) if t == otrec.SEC_DBG_Z else d) for t, d in sections]


def _encode(fmt, sections):
    raw = join_sections(sections)
    body = otrec.lz_encode(raw) if fmt == otrec.FMT_MIX_LZ else raw
    return base64.b64encode(body).decode("ascii")


def mask_payload(fmt, b64):
    """None when the record needs no change (not fmt 4 or 5, or no name in it). Otherwise Result(payload, matches).
    RecordError when the record cannot be decoded, holds the name in a section that is not text, or the rewrite fails a check."""
    if fmt not in (otrec.FMT_MIX_V1, otrec.FMT_MIX_LZ):
        return None
    stored = _decode(fmt, b64)
    old = _inflated(stored)
    matches = 0
    new = []
    for typ, data in old:
        found = len(AP_RE.findall(data))
        if found and typ not in TEXT_SECTIONS:
            raise RecordError("the name pattern sits in section type %d, which holds no text" % typ)
        matches += found
        new.append((typ, AP_RE.sub(MASK, data) if found else data))
    if not matches:
        return None
    out_sections = [(t, zlib.compress(d, 6) if t == otrec.SEC_DBG_Z else d) for t, d in new]
    payload = _encode(fmt, out_sections)
    if len(payload) > PAYLOAD_MAX_CHARS:
        raise RecordError("the rewritten payload is %d characters, the field takes %d" % (len(payload), PAYLOAD_MAX_CHARS))
    _verify(fmt, old, payload)
    return Result(payload, matches)


def _verify(fmt, old, payload):
    """The new payload, decoded again, equals the old data with only the name spans replaced by '*' of the same length."""
    again = _inflated(_decode(fmt, payload))
    if [t for t, _ in again] != [t for t, _ in old]:
        raise RecordError("verify: the sections changed")
    for (typ, was), (_, now) in zip(old, again):
        want = AP_RE.sub(lambda m: b"*" * len(m.group()), was)     # independent of MASK: the check must catch a wrong mask
        if now != want:
            raise RecordError("verify: section %d differs from the old data in more than the name" % typ)
        if AP_RE.search(now):
            raise RecordError("verify: the name is still in section %d" % typ)


# ---------------------------------------------------------------- files and log

def _private_new(path):
    """Create a new file, mode 600, refuse an existing one."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise RecordError("%s exists already; the tool never overwrites" % os.path.basename(path))
    return os.fdopen(fd, "w", encoding="utf-8", newline="\n")


def _log(path, text):
    line = "%s %s" % (datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), text)
    print(line)
    if path:
        fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")


def _sha(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


# ---------------------------------------------------------------- operations on a server object (PB, or a fake in the tests)

def scan(pb, since, until, per_page=50, ids_out=None, log_path=None, pause=0.0):
    """Read only. Counts rows, rows holding the name, matches, errors; the ids of matching rows go to a mode 600 file."""
    res = {"rows": 0, "rows_with_match": 0, "matches": 0, "errors": 0}
    ids_f = _private_new(ids_out) if ids_out else None
    err_f = _private_new(ids_out + ".errors") if ids_out else None
    try:
        page = 1
        while True:
            items, pages = pb.list_batches(since, until, page, per_page)
            for row in items:
                res["rows"] += 1
                try:
                    r = mask_payload(row["fmt"], row["payload"])
                except RecordError:
                    res["errors"] += 1
                    if err_f:
                        err_f.write(row["id"] + "\n")
                    continue
                if r:
                    res["rows_with_match"] += 1
                    res["matches"] += r.matches
                    if ids_f:
                        ids_f.write(row["id"] + "\n")
            if page >= pages:
                break
            page += 1
            if pause:
                time.sleep(pause)
    finally:
        for f in (ids_f, err_f):
            if f:
                f.close()
    _log(log_path, "scan: rows %d with name %d matches %d errors %d" %
         (res["rows"], res["rows_with_match"], res["matches"], res["errors"]))
    return res


def apply(pb, ids, backup_path, log_path, pause=0.0):
    """Backup first, patch, read back, one row at a time; stops at the first error."""
    res = {"changed": 0, "skipped": 0, "errors": 0}
    backup = _private_new(backup_path)
    try:
        for rid in ids:
            try:
                row = pb.get(rid)
                r = mask_payload(row["fmt"], row["payload"])
                if r is None:
                    res["skipped"] += 1
                    continue
                backup.write(json.dumps({"id": rid, "fmt": row["fmt"], "payload": row["payload"],
                                         "sha256": _sha(row["payload"])}) + "\n")
                backup.flush()
                os.fsync(backup.fileno())
                pb.patch_payload(rid, r.payload)
                back = pb.get(rid)["payload"]
                if _sha(back) != _sha(r.payload):
                    raise RecordError("read-back differs from what was written")
                res["changed"] += 1
            except (RecordError, PBError):
                res["errors"] += 1
                break
            if pause:
                time.sleep(pause)
    finally:
        backup.close()
    _log(log_path, "apply: changed %d skipped %d errors %d" % (res["changed"], res["skipped"], res["errors"]))
    return res


def restore(pb, backup_path, log_path):
    """Puts the original payloads back, each one checked against its sha256 first; stops at the first error."""
    res = {"restored": 0, "errors": 0}
    with open(backup_path, encoding="utf-8") as f:
        for line in f:
            try:
                rec = json.loads(line)
                if _sha(rec["payload"]) != rec["sha256"]:
                    raise RecordError("backup line fails its sha256")
                pb.patch_payload(rec["id"], rec["payload"])
                if _sha(pb.get(rec["id"])["payload"]) != rec["sha256"]:
                    raise RecordError("read-back differs from the backup")
                res["restored"] += 1
            except (RecordError, PBError, ValueError, KeyError):
                res["errors"] += 1
                break
    _log(log_path, "restore: restored %d errors %d" % (res["restored"], res["errors"]))
    return res


# ---------------------------------------------------------------- the real server

class PB:
    """The three calls of the tool against a PocketBase superuser session."""
    ID_RE = re.compile(r"^[a-z0-9]{15}$")
    UID_RE = re.compile(r"^(?:[a-z2-7]{10}|otgw-[0-9a-f]{12})$")

    def __init__(self, base, token, device=None):
        self.base, self.token, self.device = base.rstrip("/"), token, device

    @classmethod
    def login(cls, base, identity, password):
        body = cls._call(base.rstrip("/"), "POST", "/api/collections/_superusers/auth-with-password",
                         None, {"identity": identity, "password": password})
        return cls(base, body["token"])

    @staticmethod
    def _call(base, method, path, token, body=None):
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(5):
            req = urllib.request.Request(base + path, data=data, method=method)
            req.add_header("Content-Type", "application/json")
            req.add_header("User-Agent", "otgw-mask-ap-name/1.0")
            if token:
                req.add_header("Authorization", token)
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read() or b"{}")
            except urllib.error.HTTPError as e:
                if e.code in (429, 502, 503) and attempt < 4:
                    time.sleep(5 * (attempt + 1))
                    continue
                raise PBError("HTTP %d" % e.code)
            except (urllib.error.URLError, OSError, ValueError) as e:
                if attempt < 4:
                    time.sleep(5 * (attempt + 1))
                    continue
                raise PBError("request failed: %s" % e.__class__.__name__)
        raise PBError("request failed")

    def set_device_uid(self, uid):
        if not self.UID_RE.match(uid):
            raise RecordError("not a telemetry id")
        q = urllib.parse.urlencode({"filter": 'uid="%s"' % uid, "fields": "id"})
        items = self._call(self.base, "GET", "/api/collections/devices/records?" + q, self.token)["items"]
        if len(items) != 1 or not self.ID_RE.match(items[0]["id"]):
            raise RecordError("the unit is not in the devices collection")
        self.device = items[0]["id"]

    def list_batches(self, since, until, page, per_page):
        flt = "(fmt=4||fmt=5)"
        if self.device:
            flt += ' && device="%s"' % self.device
        if since is not None:
            flt += " && t0>=%d" % int(since)
        if until is not None:
            flt += " && t0<%d" % int(until)
        q = urllib.parse.urlencode({"filter": flt, "sort": "id", "perPage": per_page, "page": page,
                                    "fields": "id,fmt,payload"})
        body = self._call(self.base, "GET", "/api/collections/batches/records?" + q, self.token)
        return body["items"], max(1, int(body.get("totalPages", 1)))

    def _check_id(self, rid):
        if not self.ID_RE.match(rid):
            raise RecordError("not a record id")

    def get(self, rid):
        self._check_id(rid)
        return self._call(self.base, "GET", "/api/collections/batches/records/%s?fields=id,fmt,payload" % rid, self.token)

    def patch_payload(self, rid, payload):
        self._check_id(rid)
        self._call(self.base, "PATCH", "/api/collections/batches/records/%s?fields=id" % rid, self.token, {"payload": payload})


def _session(args):
    base = args.pb_url or os.environ.get("OTGW_PB_URL")
    if not base:
        sys.exit("refused: give --pb-url or set OTGW_PB_URL (no address is stored in the repo)")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("refused: the superuser login is typed at a prompt, a terminal is required")
    identity = input("superuser address: ")
    password = getpass.getpass("password: ")
    return PB.login(base, identity, password)


def _day_range(day):
    d = datetime.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
    return int(d.timestamp() * 1000), int((d + datetime.timedelta(days=1)).timestamp() * 1000)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("scan", "apply", "restore"):
        p = sub.add_parser(name)
        p.add_argument("--pb-url")
        p.add_argument("--log")
        p.add_argument("--pause", type=float, default=0.2, help="seconds between pages or rows (default 0.2)")
        if name == "scan":
            p.add_argument("--device-uid")
            p.add_argument("--day", help="UTC day YYYY-MM-DD (window on t0)")
            p.add_argument("--all", action="store_true", help="every unit and every day: only on purpose")
            p.add_argument("--ids-out")
            p.add_argument("--per-page", type=int, default=50)
        if name == "apply":
            p.add_argument("--ids", required=True)
            p.add_argument("--backup", required=True)
        if name == "restore":
            p.add_argument("--backup", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "scan":
            if not a.all and not (a.device_uid and a.day):
                sys.exit("refused: scan one unit and one UTC day (--device-uid and --day), or say --all")
            pb = _session(a)
            if a.device_uid:
                pb.set_device_uid(a.device_uid)
            since, until = _day_range(a.day) if a.day else (None, None)
            scan(pb, since, until, a.per_page, a.ids_out, a.log, a.pause)
        elif a.cmd == "apply":
            with open(a.ids, encoding="utf-8") as f:
                ids = [x.strip() for x in f if x.strip()]
            apply(_session(a), ids, a.backup, a.log, a.pause)
        else:
            restore(_session(a), a.backup, a.log)
    except (RecordError, PBError) as e:
        sys.exit("stopped: %s" % e)


if __name__ == "__main__":
    main()
