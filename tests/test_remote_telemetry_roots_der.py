#!/usr/bin/env python3
"""TASK-2980: the remote telemetry roots are DER byte arrays, and they are exactly the pinned roots.

RemoteTelemetryRoots.h held the four roots as PEM text (5,405 B); it now holds them as DER (3,830 B). esp-tls's
cacert_buf takes a single DER certificate only, so RemoteTelemetryDevice.h loads the four through crt_bundle_attach.
  a  RemoteTelemetryRoots.h has four DER arrays and no PEM text left
  b  the SHA-256 of each array equals the fingerprint listed for that root in RemoteTelemetryDevice.h (GTS Root R1,
     GTS Root R4, ISRG Root X1, ISRG Root X2, checked against the system store on 2026-11-15), in the same order
  c  each array is one well-formed DER SEQUENCE whose length field covers the whole array
  d  the connection uses crt_bundle_attach = remoteTelemetryAttachRoots, that function parses every root with
     mbedtls_x509_crt_parse_der, sets MBEDTLS_SSL_VERIFY_REQUIRED and the CA chain, and cacert_buf is gone

Before TASK-2980 a, b, c and d fail (PEM text, no arrays). The live TLS handshake (and a refused handshake against a
server outside these roots) is a bench check, not a host test.
Run: python tests/test_remote_telemetry_roots_der.py
"""
import hashlib
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"


def roots():
    h = (FW / "RemoteTelemetryRoots.h").read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"REMOTE_TELEMETRY_ROOT(\d)\[\] PROGMEM = \{(.*?)\};", h, re.S):
        out.append((int(m.group(1)), bytes(int(x, 16) for x in re.findall(r"0x([0-9a-fA-F]{2})", m.group(2)))))
    return h, out


def fingerprints():
    d = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
    return [(n.strip(), f.replace(":", "").lower())
            for n, f in re.findall(r"//\s+((?:GTS|ISRG) Root \w+)\s+((?:[0-9A-F]{2}:){31}[0-9A-F]{2})", d)]


class RootsDer(unittest.TestCase):
    def test_a_four_der_arrays_no_pem(self):
        h, rs = roots()
        self.assertEqual([i for i, _ in rs], [0, 1, 2, 3])
        self.assertNotIn("BEGIN CERTIFICATE", h)
        self.assertEqual(sum(len(b) for _, b in rs), 3830)

    def test_b_each_array_is_the_pinned_root(self):
        _, rs = roots()
        self.assertEqual(len(rs), 4, "four DER arrays expected")
        fps = fingerprints()
        self.assertEqual([n for n, _ in fps], ["GTS Root R1", "GTS Root R4", "ISRG Root X1", "ISRG Root X2"])
        for (i, der), (name, fp) in zip(rs, fps):
            self.assertEqual(hashlib.sha256(der).hexdigest(), fp, name)

    def test_c_well_formed_der(self):
        _, rs = roots()
        self.assertEqual(len(rs), 4, "four DER arrays expected")
        for i, der in rs:
            self.assertEqual(der[0], 0x30, i)                       # SEQUENCE
            self.assertEqual(der[1], 0x82, i)                       # two length bytes
            self.assertEqual(4 + (der[2] << 8 | der[3]), len(der), i)

    def test_d_connection_uses_the_attach_path_with_verification(self):
        d = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
        self.assertIn("cfg.crt_bundle_attach = remoteTelemetryAttachRoots;", d)
        self.assertNotIn("cfg.cacert_buf", d)
        i = d.index("static esp_err_t remoteTelemetryAttachRoots(void *conf) {")
        fn = d[i:d.index("\n}\n", i)]
        for need in ("mbedtls_x509_crt_parse_der(", "REMOTE_TELEMETRY_ROOT_COUNT", "MBEDTLS_SSL_VERIFY_REQUIRED",
                     "mbedtls_ssl_conf_ca_chain(", "return ESP_FAIL;"):
            self.assertIn(need, fn)

    def test_e_a_refused_handshake_says_why(self):
        # Bench 2026-11-21: "connect failed" alone cannot tell a refused certificate from a TCP error; the failure line
        # carries the mbedTLS code and the verify flags, and names MBEDTLS_X509_BADCERT_NOT_TRUSTED.
        d = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
        i = d.index("bool connect(const char *host, uint16_t port) {")
        c = d[i:d.index("\n  }\n", i)]
        self.assertIn("esp_tls_get_error_handle(t_, &eh)", c)
        self.assertIn("esp_tls_get_and_clear_last_error(eh, &remoteTelemetryTlsErr, &remoteTelemetryTlsFlags)", c)
        self.assertLess(c.index("esp_tls_get_and_clear_last_error"), c.index("esp_tls_conn_destroy(t_)"),
                        "the error is read before the connection is destroyed")
        self.assertRegex(d, r'connect to %s:%u failed \(heap %u, block %u, tls -0x%04x, cert flags 0x%x%s\)')
        self.assertIn('MBEDTLS_X509_BADCERT_NOT_TRUSTED) ? ": certificate not trusted"', d)
        # Bench 4bc2262: esp-tls gave the code positive (printed -0xffffd900) and no flags on this path.
        self.assertIn("remoteTelemetryTlsErr < 0 ? -remoteTelemetryTlsErr : remoteTelemetryTlsErr", d)
        self.assertIn("mbedtls_ssl_conf_verify(c, remoteTelemetryVerifyCb, nullptr);", d)
        cb = d[d.index("static int remoteTelemetryVerifyCb("):]
        cb = cb[:cb.index("\n}\n")]
        self.assertIn("remoteTelemetryVerifyFlags |= *flags;", cb)
        # The callback sits IN the verification path: a write to *flags could turn a refused certificate into OK.
        body = cb[cb.index("{") + 1:]
        self.assertEqual(re.findall(r"return\s+([^;]+);", body), ["0"], "the callback returns 0 and nothing else")
        self.assertIsNone(re.search(r"\*\s*flags\s*([-+*/%&|^]|<<|>>)?=(?!=)", body), "the callback never writes *flags")
        self.assertIsNone(re.search(r"\bflags\s*\[", body), "no indexed write through flags either")
        self.assertLess(c.index("remoteTelemetryVerifyFlags = 0;"), c.index("esp_tls_conn_new_sync("))
        self.assertIn("if (!remoteTelemetryTlsFlags) remoteTelemetryTlsFlags = (int)remoteTelemetryVerifyFlags;", c)


if __name__ == "__main__":
    unittest.main()
