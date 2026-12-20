#!/usr/bin/env python3
"""TASK-3341 AC4: the location change leaves the unit as an EV_SETTING item under the OLD wire names SATweatherlat / SATweatherlon, at the
0.1 degree rule, and tools/remote-telemetry/otrec.py (the reference decoder the dashboard shares) reads it back.

HOST evidence, said plainly. What runs: the REAL remoteTelemetryEvSetting() and the REAL RemoteTelemetryEvN event encoder cut from
RemoteTelemetryDevice.h, the REAL rtel::locationWireName() (RemoteTelemetrySnapshot.h), the REAL redaction of localRecording.h and the REAL
rtel::Recorder (RemoteTelemetryCodec.h), compiled by tests/location_otrec_real.cpp. The closed record is decoded with otrec.unpack_mix and
otrec.evt_decode. NOT run: the recorder's lock and task, the uploader, the path from updateSetting() to remoteTelemetryEvSetting() (that
call is pinned in tests/test_location_setting_3341.py, and covered chained in tests/test_location_chain_3341.py). All places are made up.

Mutant (must fail): remoteTelemetryEvSetting() without the translation, so the new name goes out as it is.
Run: python tests/test_location_otrec_3341.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
sys.path.insert(0, str(HERE.parent / "tools" / "remote-telemetry"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402
import otrec  # noqa: E402

FW = Path(os.environ.get("OTGW_FW_DIR", HERE.parent / "src" / "OTGW-firmware"))
CPP = HERE / "location_otrec_real.cpp"
TRANSLATION = "  field = rtel::locationWireName(field);"


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, start, end_marker="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end_marker, i) + len(end_marker)]


def pieces(device):
    parts = []
    m = re.search(r"static const size_t REMOTE_TELEMETRY_MQTT_VAL_CAP = \d+;\n", device)
    if m:
        parts.append(m.group(0))
    i = device.index("static const size_t REMOTE_TELEMETRY_EV_TEXT_MAX = 256;")
    end = "typedef RemoteTelemetryEvN<REMOTE_TELEMETRY_EV_SMALL> RemoteTelemetryEvS;\n"
    parts.append(device[i:device.index(end, i) + len(end)])
    parts.append(cut(device, "void remoteTelemetryEvSetting(const char *field, const char *value) {"))
    return "\n".join(parts)


def hx(s):
    b = s.encode()
    return b.hex() if b else "-"


class Run:
    def __init__(self, device_text):
        self.out = Path(tempfile.mkdtemp(prefix="locotrec_"))
        (self.out / "real_pieces.inc").write_text(pieces(device_text), encoding="utf-8")
        self.exe = self.out / ("loc.exe" if sys.platform.startswith("win") else "loc")
        ok, log = host_cxx_build([CPP], self.exe, includes=[self.out, FW], workdir=self.out)
        if not ok:
            raise AssertionError("the harness does not build (a failure, not a skip):\n" + log[-1800:])

    def go(self, lines):
        p = subprocess.run([str(self.exe)], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=120)
        if p.returncode != 0 or p.stderr:
            raise AssertionError("harness failed rc=%s %s" % (p.returncode, p.stderr[-300:]))
        return p.stdout.splitlines()

    def settings(self, items, t0=1000):
        """Feeds (field, value) pairs, closes the record, and returns what otrec decodes: [(t_ms, type, {field: value})]."""
        lines = ["S %d %s %s" % (t0 + 10 * i, hx(f), hx(v)) for i, (f, v) in enumerate(items)] + ["E"]
        out = self.go(lines)
        rec = [l.split(" ") for l in out if l.startswith("REC ")]
        self.assertion = None
        decoded = []
        for r in rec:
            t0r, payload = int(r[1]), bytes.fromhex(r[2])
            sec = otrec.unpack_mix(t0r, payload)
            decoded += otrec.evt_decode(t0r, sec.get(otrec.SEC_EVT, b""))
        return decoded


class WireNames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_ = Run(read(FW / "RemoteTelemetryDevice.h"))

    def decode(self, items):
        return [(typ, f) for _t, typ, f in self.run_.settings(items)]

    def test_every_spelling_of_the_place_goes_out_under_the_old_name_and_otrec_reads_it(self):
        for field, wire in (("locationlat", "SATweatherlat"), ("locationlon", "SATweatherlon"), ("satweatherlat", "SATweatherlat"),
                            ("SATweatherlon", "SATweatherlon"), ("LocationLat", "SATweatherlat"), ("SATWEATHERLON", "SATweatherlon")):
            got = self.decode([(field, "52.4")])
            self.assertEqual(len(got), 1, field)
            typ, f = got[0]
            self.assertEqual(typ, 20, field)   # EV_SETTING
            self.assertEqual(f["field"], wire, field)

    def test_the_value_is_the_tenth_of_a_degree_rule_not_the_raw_text(self):
        got = self.decode([("locationlat", "52.37"), ("locationlon", "4.89")])
        self.assertEqual([(f["field"], f["value"]) for _t, f in got], [("SATweatherlat", "52.4"), ("SATweatherlon", "4.9")])

    def test_zero_zero_is_a_zero_with_one_decimal(self):
        got = self.decode([("locationlat", "0"), ("locationlon", "0")])
        self.assertEqual([(f["field"], f["value"]) for _t, f in got], [("SATweatherlat", "0.0"), ("SATweatherlon", "0.0")])

    def test_another_setting_keeps_its_name(self):
        got = self.decode([("SATsomething", "1"), ("ui_locationoptout", "true")])
        self.assertEqual([f["field"] for _t, f in got], ["SATsomething", "ui_locationoptout"])

    def test_the_new_names_never_reach_the_record_bytes(self):
        out = self.run_.go(["S 1000 %s %s" % (hx("locationlat"), hx("52.4")), "S 1010 %s %s" % (hx("locationlon"), hx("4.9")), "E"])
        rec = bytes.fromhex([l.split(" ")[2] for l in out if l.startswith("REC ")][0])
        self.assertIn(b"SATweatherlat", rec)
        self.assertIn(b"SATweatherlon", rec)
        self.assertNotIn(b"locationlat", rec)
        self.assertNotIn(b"locationlon", rec)


class Mutant(unittest.TestCase):
    def test_a_device_without_the_translation_is_caught(self):
        dev = read(FW / "RemoteTelemetryDevice.h")
        self.assertEqual(dev.count(TRANSLATION), 1)
        run = Run(dev.replace(TRANSLATION, "  // mutant: no translation"))
        got = run.settings([("locationlat", "52.4")])
        self.assertEqual(got[0][2]["field"], "locationlat")   # the new name goes out: what the real code must not do


if __name__ == "__main__":
    unittest.main(verbosity=2)
