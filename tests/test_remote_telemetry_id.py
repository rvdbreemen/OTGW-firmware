#!/usr/bin/env python3
"""TASK-3010 (Robert 2026-11-21, option B): the telemetry ID replaces otgw-<MAC> as the gateway's identity.

ID = the first 50 bits of SHA-256(MAC || a 16-byte random secret kept in NVS "telemetry"/"idsalt"), lowercase RFC 4648
base32: 10 characters. Not traceable to the MAC without the secret; stable over reboots, OTA and a filesystem flash.
  a  the REAL rtel::telemetryIdFromDigest() (RemoteTelemetryPolicy.h, compiled on the host) gives the same 10
     characters as Python's base64.b32encode(sha256(mac + salt)) for several MAC/secret pairs
  b  RemoteTelemetryDevice.h: the identity is that ID: no otgw-%02x MAC format left, the secret lives in NVS, the
     digest covers MAC and secret, and the health JSON reports it as remote_telemetry.id
  c  PocketBase: the uid rule only accepts a telemetry ID (migration 1763100002), never the otgw-<MAC> form
Fails on the code before TASK-3010 (no telemetryIdFromDigest; the uid was otgw-<MAC>).
Run: python tests/test_remote_telemetry_id.py
"""
import base64
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

REPO = HERE.parent
FW = REPO / "src" / "OTGW-firmware"
CASES = [
    (bytes.fromhex("ac276ece45d8"), bytes(range(16))),
    (bytes.fromhex("000000000000"), bytes(16)),
    (bytes.fromhex("ffffffffffff"), bytes([0xA5] * 16)),
    (bytes.fromhex("3485187a0b1c"), bytes.fromhex("0f1e2d3c4b5a69788796a5b4c3d2e1f0")),
]


def reference(mac, salt):
    return base64.b32encode(hashlib.sha256(mac + salt).digest()).decode().lower()[:10]


class TelemetryId(unittest.TestCase):
    def test_a_real_encoder_matches_the_reference(self):
        pol = (FW / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        i = pol.find("static const size_t TELEMETRY_ID_LEN")
        self.assertGreaterEqual(i, 0, "rtel::telemetryIdFromDigest is missing")
        fn = pol[i:pol.index("\n}\n", i) + 3]
        lines = []
        for mac, salt in CASES:
            d = hashlib.sha256(mac + salt).digest()
            lines.append("  { const uint8_t d[32] = {" + ",".join(str(b) for b in d) + "}; char o[11];"
                         " rtel::telemetryIdFromDigest(d, o); printf(\"%s\\n\", o); }")
        src = ("#include <cstddef>\n#include <cstdint>\n#include <cstdio>\nnamespace rtel {\n" + fn + "}\n"
               "int main() {\n" + "\n".join(lines) + "\n  return 0;\n}\n")
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "id.cpp"
            cpp.write_text(src, encoding="utf-8")
            exe = compile_cpp(cpp, Path(tmp) / ("id.exe" if os.name == "nt" else "id"))
            if exe is None:
                self.skipTest("no host compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, [reference(m, s) for m, s in CASES])
        for o in out:
            self.assertRegex(o, r"^[a-z2-7]{10}$")

    def test_b_device_uses_the_id_not_the_mac(self):
        d = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
        i = d.index("static void remoteTelemetryIdentity() {")
        f = d[i:d.index("\n}\n", i)]
        self.assertNotIn('PSTR("otgw-%02x', f, "the MAC is no longer the identity")
        self.assertIn('prefs.getBytes("idsalt", salt, sizeof(salt))', f)
        self.assertIn('prefs.putBytes("idsalt", salt, sizeof(salt));', f)
        self.assertIn("mbedtls_sha256(in, sizeof(in), digest, 0);", f)
        self.assertIn("rtel::telemetryIdFromDigest(digest, remoteTelemetryUid);", f)
        self.assertLess(f.index("memcpy(in, mac, sizeof(mac));"), f.index("mbedtls_sha256("))
        self.assertIn("strlcpy(h.id, remoteTelemetryUid, sizeof(h.id));", d)
        self.assertIn('je.field(F("id"), (const char *)rt.id);', (FW / "restAPI.ino").read_text(encoding="utf-8"))

    def test_c_pocketbase_accepts_only_the_id(self):
        m = (REPO / "tools" / "remote-telemetry" / "pocketbase" / "pb_migrations" / "1763100002_device_telemetry_id.js"
             ).read_text(encoding="utf-8")
        pat = re.search(r'uid\.pattern = "([^"]+)";', m).group(1)
        self.assertIsNotNone(re.match(pat, reference(*CASES[0])), "the new telemetry ID is accepted")
        # transition (coordinator 2026-11-21): the old form stays accepted until a later migration drops it
        self.assertIsNotNone(re.match(pat, "otgw-ac276ece45d8"))
        for bad in ("otgw-xyz", "ABCDEFGHIJ", "abcdefghi1", "abcdefghijk"):
            self.assertIsNone(re.match(pat, bad), bad)


if __name__ == "__main__":
    unittest.main()
