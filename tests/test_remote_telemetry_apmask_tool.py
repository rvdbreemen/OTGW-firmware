#!/usr/bin/env python3
"""Tests of tools/remote-telemetry/mask_ap_name.py (TASK-3413 follow-up: clean up stored fallback AP names).

The tool rewrites stored `batches.payload` values so that the fallback AP's own name (`OTGW-` plus six upper-case hex digits,
logged before the fix 378ad745c) is replaced by eleven asterisks, the same length and the same character the fixed firmware writes
(localRecording.h diagScrubWord). Records are the real formats of tools/remote-telemetry/otrec.py: fmt 4 (sections), debug section
plain (type 3) or zlib (type 4), events (type 8), and fmt 5 (the whole record LZ coded with a CRC-32).

All data here is synthetic: the name below is made up, no stored record is read.
Run: python tests/test_remote_telemetry_apmask_tool.py
"""
import base64
import hashlib
import json
import os
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..", "tools", "remote-telemetry")
sys.path.insert(0, TOOLS)
import otrec  # noqa: E402
import mask_ap_name as M  # noqa: E402

NAME = b"OTGW-C0FFEE"                   # synthetic
STARS = b"*" * len(NAME)
T0 = 1_800_000_000_000
DROM = otrec.DROM_BASE


def _dbg_items(with_name=True):
    name = NAME.decode() if with_name else "somewhere"
    return [
        ("heap", 123456, 98765),
        ("printf", T0 * 1000 + 10, DROM + 0x100, DROM + 0x200, 521, [name], "WiFi AP: fallback started SSID=[%s]"),
        ("printf", T0 * 1000 + 20, DROM + 0x110, DROM + 0x210, 77, [5, 3], "boot %d of %d"),
        ("raw", (b"AP-Fallback active: " + (NAME if with_name else b"nothing") + b"\r\n")),
    ]


def _event_section(with_name=True):
    typ = next(t for t, lay in otrec.EV_LAYOUT.items() if "t" in lay and set(lay) <= set("tbuz"))
    values = [(NAME if with_name else b"other text") if k == "t" else 1 for k in otrec.EV_LAYOUT[typ]]
    data = otrec.evt_encode_item(T0 + 5, T0, typ, values)
    return bytes([otrec.SEC_EVT]) + otrec._leb(len(data)) + data


def rd(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def wr(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def make_raw(compressed=False, with_name=True, events=True, sat=b"\x01\x02\x03\x04"):
    dbg = otrec.dbg_encode(T0, _dbg_items(with_name))
    if compressed:
        dbg = zlib.compress(dbg, 6)
    raw = otrec.pack_mix(T0, ot_frames=[(T0 + 10, "T", 0x12345678), (T0 + 900, "B", 0x0001F000)], sat=sat,
                         dbg=dbg, dbg_compressed=compressed)
    if events:
        raw += _event_section(with_name)
    return raw


def make_payload(fmt, **kw):
    raw = make_raw(**kw)
    body = otrec.lz_encode(raw) if fmt == 5 else raw
    return base64.b64encode(body).decode()


def sections_of(fmt, b64):
    body = base64.b64decode(b64)
    raw = otrec.lz_decode(body) if fmt == 5 else body
    out = []
    for typ, data in M.split_sections(raw):
        out.append((typ, zlib.decompress(data) if typ == otrec.SEC_DBG_Z else data))
    return out


class MaskRecord(unittest.TestCase):
    def check_masked(self, fmt, **kw):
        old = make_payload(fmt, **kw)
        res = M.mask_payload(fmt, old)
        self.assertIsNotNone(res, "a record that holds the name must be rewritten")
        self.assertGreaterEqual(res.matches, 2)
        a, b = sections_of(fmt, old), sections_of(fmt, res.payload)
        self.assertEqual([t for t, _ in a], [t for t, _ in b], "same sections in the same order")
        for (ta, da), (tb, db) in zip(a, b):
            self.assertEqual(len(da), len(db), "section %d keeps its length" % ta)
            self.assertEqual(da.replace(NAME, STARS), db, "section %d differs only in the name spans" % ta)
            self.assertNotIn(NAME, db)
        self.assertLessEqual(len(res.payload), M.PAYLOAD_MAX_CHARS)
        return old, res

    def test_fmt4_plain_debug_section(self):
        self.check_masked(4, compressed=False)

    def test_fmt4_zlib_debug_section(self):
        self.check_masked(4, compressed=True)

    def test_fmt5_lz_record(self):
        old, res = self.check_masked(5, compressed=True)
        body = base64.b64decode(res.payload)
        otrec.lz_decode(body)          # the new CRC-32 is right (raises LzCrcError otherwise)

    def test_event_text_is_masked_too(self):
        old, res = self.check_masked(4, compressed=False, events=True)
        types = [t for t, _ in sections_of(4, res.payload)]
        self.assertIn(otrec.SEC_EVT, types)

    def test_record_without_name_is_left_alone(self):
        for fmt in (4, 5):
            self.assertIsNone(M.mask_payload(fmt, make_payload(fmt, compressed=True, with_name=False)))

    def test_idempotent(self):
        for fmt in (4, 5):
            res = M.mask_payload(fmt, make_payload(fmt, compressed=True))
            self.assertIsNone(M.mask_payload(fmt, res.payload), "a second run finds nothing")

    def test_ot_only_record_is_skipped(self):
        frames = [(T0 + 10, "T", 0x12345678)]
        first, data = otrec.pack_ot(frames)
        self.assertIsNone(M.mask_payload(1, base64.b64encode(data).decode()))

    def test_name_in_an_unexpected_section_refuses_the_row(self):
        raw = make_raw(compressed=False, with_name=False, sat=b"xx" + NAME + b"yy")
        with self.assertRaises(M.RecordError):
            M.mask_payload(4, base64.b64encode(raw).decode())

    def test_lz_crc_error_refuses_the_row(self):
        body = bytearray(otrec.lz_encode(make_raw(compressed=True)))
        body[3] ^= 0xFF                 # inside the CRC-32 field
        with self.assertRaises(M.RecordError):
            M.mask_payload(5, base64.b64encode(bytes(body)).decode())

    def test_bad_base64_and_bad_zlib_refuse_the_row(self):
        with self.assertRaises(M.RecordError):
            M.mask_payload(4, "not base64 !!!")
        raw = otrec.pack_mix(T0, dbg=b"\x78\x9cgarbage", dbg_compressed=True)
        with self.assertRaises(M.RecordError):
            M.mask_payload(4, base64.b64encode(raw).decode())

    def test_output_over_the_field_limit_refuses_the_row(self):
        old = M.PAYLOAD_MAX_CHARS
        try:
            M.PAYLOAD_MAX_CHARS = 10
            with self.assertRaises(M.RecordError):
                M.mask_payload(4, make_payload(4, compressed=False))
        finally:
            M.PAYLOAD_MAX_CHARS = old

    def test_verify_rejects_a_wrong_length_mask(self):
        """The check that runs before every write must catch a broken mask (the mutant of the red run)."""
        old_mask = M.MASK
        try:
            M.MASK = b"*" * (len(NAME) - 1)
            with self.assertRaises(M.RecordError):
                M.mask_payload(4, make_payload(4, compressed=False))
        finally:
            M.MASK = old_mask

    def test_verify_rejects_a_mask_that_leaves_the_name(self):
        old_mask = M.MASK
        try:
            M.MASK = NAME
            with self.assertRaises(M.RecordError):
                M.mask_payload(4, make_payload(4, compressed=False))
        finally:
            M.MASK = old_mask


class FakePB:
    """The three calls of the tool on a dict of rows; patch can be told to fail or to store something else."""

    def __init__(self, rows):
        self.rows = {r["id"]: dict(r) for r in rows}
        self.fail_patch_on = None
        self.corrupt_store = False
        self.patches = []

    def list_batches(self, since, until, page, per_page):
        ids = sorted(self.rows)
        chunk = ids[(page - 1) * per_page: page * per_page]
        pages = max(1, -(-len(ids) // per_page))
        return [dict(self.rows[i]) for i in chunk], pages

    def get(self, rid):
        return dict(self.rows[rid])

    def patch_payload(self, rid, payload):
        if rid == self.fail_patch_on:
            raise M.PBError("patch refused")
        self.patches.append(rid)
        self.rows[rid]["payload"] = payload + ("AAAA" if self.corrupt_store else "")


def rows_for_store():
    rows = []
    for n, (fmt, with_name) in enumerate([(4, True), (5, True), (5, False), (4, True), (4, False)]):
        rows.append({"id": "r%02d" % n, "fmt": fmt, "payload": make_payload(fmt, compressed=True, with_name=with_name)})
    return rows


class ScanApplyRestore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.backup = os.path.join(self.tmp.name, "backup.jsonl")
        self.log = os.path.join(self.tmp.name, "run.log")
        self.ids = os.path.join(self.tmp.name, "ids.txt")

    def test_scan_counts_only_and_collects_ids(self):
        pb = FakePB(rows_for_store())
        res = M.scan(pb, None, None, per_page=2, ids_out=self.ids)
        self.assertEqual((res["rows"], res["rows_with_match"], res["errors"]), (5, 3, 0))
        self.assertGreaterEqual(res["matches"], 6)
        self.assertEqual(rd(self.ids).split(), ["r00", "r01", "r03"])
        self.assertEqual(pb.patches, [], "a scan never writes")
        if os.name == "posix":
            self.assertEqual(os.stat(self.ids).st_mode & 0o777, 0o600)

    def test_apply_backs_up_first_then_writes_then_verifies(self):
        pb = FakePB(rows_for_store())
        before = {r: pb.rows[r]["payload"] for r in pb.rows}
        res = M.apply(pb, ["r00", "r01", "r03"], self.backup, self.log)
        self.assertEqual((res["changed"], res["skipped"], res["errors"]), (3, 0, 0))
        saved = [json.loads(x) for x in rd(self.backup).splitlines()]
        self.assertEqual([s["id"] for s in saved], ["r00", "r01", "r03"])
        for s in saved:
            self.assertEqual(s["payload"], before[s["id"]])
            self.assertEqual(s["sha256"], hashlib.sha256(before[s["id"]].encode()).hexdigest())
        for rid in ("r00", "r01", "r03"):
            fmt = pb.rows[rid]["fmt"]
            for _, data in sections_of(fmt, pb.rows[rid]["payload"]):
                self.assertNotIn(NAME, data)
        for rid in ("r02", "r04"):
            self.assertEqual(pb.rows[rid]["payload"], before[rid], "rows without the name are not touched")
        again = M.apply(pb, ["r00", "r01", "r03"], self.backup + "2", self.log)
        self.assertEqual((again["changed"], again["skipped"]), (0, 3), "idempotent")

    def test_log_holds_counts_and_no_values(self):
        pb = FakePB(rows_for_store())
        M.apply(pb, ["r00", "r01", "r03"], self.backup, self.log)
        text = rd(self.log)
        self.assertNotIn(NAME.decode(), text)
        for rid in ("r00", "r01", "r03"):
            self.assertNotIn(rid, text, "no record id in the log")
        self.assertIn("changed 3", text)

    def test_first_error_stops_the_run_and_the_backup_covers_what_was_written(self):
        pb = FakePB(rows_for_store())
        pb.fail_patch_on = "r01"
        res = M.apply(pb, ["r00", "r01", "r03"], self.backup, self.log)
        self.assertEqual(res["changed"], 1)
        self.assertEqual(res["errors"], 1)
        self.assertEqual(pb.patches, ["r00"], "stopped at the first error, r03 untouched")
        self.assertEqual([json.loads(x)["id"] for x in rd(self.backup).splitlines()], ["r00", "r01"])

    def test_read_back_mismatch_stops_the_run(self):
        pb = FakePB(rows_for_store())
        pb.corrupt_store = True
        res = M.apply(pb, ["r00", "r01"], self.backup, self.log)
        self.assertEqual((res["changed"], res["errors"]), (0, 1))
        self.assertEqual(len(pb.patches), 1)

    def test_restore_puts_the_original_payloads_back(self):
        pb = FakePB(rows_for_store())
        before = {r: pb.rows[r]["payload"] for r in pb.rows}
        M.apply(pb, ["r00", "r01", "r03"], self.backup, self.log)
        self.assertNotEqual(pb.rows["r00"]["payload"], before["r00"])
        res = M.restore(pb, self.backup, self.log)
        self.assertEqual((res["restored"], res["errors"]), (3, 0))
        self.assertEqual({r: pb.rows[r]["payload"] for r in pb.rows}, before)

    def test_restore_refuses_an_edited_backup_line(self):
        pb = FakePB(rows_for_store())
        M.apply(pb, ["r00"], self.backup, self.log)
        lines = rd(self.backup).splitlines()
        rec = json.loads(lines[0])
        rec["payload"] = rec["payload"][:-4] + "AAAA"
        wr(self.backup, json.dumps(rec) + "\n")
        written = len(pb.patches)
        res = M.restore(pb, self.backup, self.log)
        self.assertEqual((res["restored"], res["errors"]), (0, 1))
        self.assertEqual(len(pb.patches), written, "an edited backup line is refused before anything is written")

    def test_backup_file_is_private(self):
        pb = FakePB(rows_for_store())
        M.apply(pb, ["r00"], self.backup, self.log)
        if os.name == "posix":
            self.assertEqual(os.stat(self.backup).st_mode & 0o777, 0o600)

    def test_apply_refuses_an_existing_backup_file(self):
        wr(self.backup, "x")
        with self.assertRaises(M.RecordError):
            M.apply(FakePB(rows_for_store()), ["r00"], self.backup, self.log)


if __name__ == "__main__":
    unittest.main(verbosity=2)
