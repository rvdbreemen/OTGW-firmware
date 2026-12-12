#!/usr/bin/env python3
"""TASK-3423 P1: the DNS failure line of netConnectUrl() prints the host of the URL only, never its path or query.

The weather request URL carries the exact location (latitude=%.4f&longitude=%.4f, SATweather.ino). netConnectUrl() printed the whole
URL when the lookup failed, on every retry; the debug text goes into the remote telemetry stream (ADR-302: a precise location is never
collected). HOST evidence, not bench evidence.

What runs, said plainly: the REAL text of netUrlHostSpan(), netResolveUrlHost() and netConnectUrl() is cut out of networkStuff.ino and
compiled with small stubs (resolver that fails, TCP connect, IPAddress, WiFiClient, the debug sink). NOT run here: the real DebugTf macro
chain and the recorder behind it, WiFi, the platform resolver. The line is therefore checked as printed text; the recorder side (token or
raw branch) is covered by the codec and privacy-sample tests.
Red/green: OTGW_NETWORK_INO points at an older copy of networkStuff.ino; the old tree (before this task) must show the query in the line.
Run: python tests/test_net_connecturl_dns_line.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
CPP = HERE / "net_connecturl_dns_line.cpp"
NETWORK = Path(os.environ.get("OTGW_NETWORK_INO", FW / "networkStuff.ino"))


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, start, end_marker="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end_marker, i) + len(end_marker)]


def pieces(net):
    parts = ["static const size_t NET_HOST_MAX = 64;\n"]
    if "static const char* netUrlHostSpan(" in net:
        parts.append(cut(net, "static const char* netUrlHostSpan("))
    parts.append(cut(net, "bool netResolveUrlHost("))
    parts.append(cut(net, "bool netConnectUrl("))
    return "\n".join(parts)


def run_harness(net):
    out = Path(tempfile.mkdtemp(prefix="net_dns_line_"))
    (out / "real_pieces.inc").write_text(pieces(net), encoding="utf-8")
    exe = out / ("dns.exe" if sys.platform.startswith("win") else "dns")
    ok, log = host_cxx_build([CPP], exe, includes=[out], workdir=out)
    if not ok:
        return None, log
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    rows = {}
    for line in p.stdout.splitlines():
        name, _, rest = line.partition(" ")
        rows[name] = rest
    return rows, p.stdout


class DnsFailureLinePrintsHostOnly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness(read(NETWORK))
        if cls.rows is None:
            raise AssertionError("the harness does not build (a failure, not a skip):\n" + cls.log[-1500:])

    def check(self, name):
        self.assertEqual(self.rows[name], "ok", "%s: %s\n%s" % (name, self.rows[name], self.log))

    def test_control_the_harness_sees_the_line(self):
        self.check("CONTROL_LINE_NAMES_THE_HOST")

    def test_the_weather_url_coordinates_are_not_in_the_line(self):
        for n in ("NO_LATITUDE_VALUE", "NO_LONGITUDE_VALUE", "NO_QUERY_KEYS", "NO_PATH"):
            self.check(n)

    def test_a_url_with_a_port_a_path_and_a_token_shows_the_host_only(self):
        self.check("PORT_URL_HOST_ONLY")

    def test_urls_that_do_not_resolve_a_host_never_print_their_query(self):
        for n in ("NOT_HTTP_NO_VALUE", "EMPTY_HOST_NO_VALUE", "LONG_HOST_NO_VALUE"):
            self.check(n)


class Mutants(unittest.TestCase):
    """A copy of the real text with the fix undone must go red."""

    def test_printing_the_url_again_is_caught(self):
        net = read(NETWORK)
        i = net.index("bool netConnectUrl(")
        head, tail = net[:i], net[i:]
        j = tail.index('DebugTf(PSTR("Net: DNS lookup failed for host [%s]\\r\\n"), hostBuf);')
        bad = head + tail[:j] + 'DebugTf(PSTR("Net: DNS lookup failed for %s\\r\\n"), url);' + tail[j + len('DebugTf(PSTR("Net: DNS lookup failed for host [%s]\\r\\n"), hostBuf);'):]
        rows, log = run_harness(bad)
        self.assertIsNotNone(rows, log)
        self.assertNotEqual(rows["NO_LATITUDE_VALUE"], "ok")


if __name__ == "__main__":
    unittest.main(verbosity=2)
