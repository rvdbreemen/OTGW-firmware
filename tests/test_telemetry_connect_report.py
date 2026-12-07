#!/usr/bin/env python3
"""TASK-3325: scripts/telemetry_connect_report.py counts connects, failed handshakes and WiFi outages against a built-in truth.

Synthetic telnet logs (three hour folders, as a long-run capture has them) with known numbers; no tester data.
A naive count (every line that says 'telemetry:') is shown to be wrong against the same truth.

    python tests/test_telemetry_connect_report.py
"""
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import telemetry_connect_report as tcr  # noqa: E402


def stamp(hh, mm, ss):
    return f"{hh:02d}:{mm:02d}:{ss:02d}.123456 (  26472|  7668) remoteTeleme(1222): "


def ok(hh, mm, ss, seq, resumed, full, st=200):
    return f"{stamp(hh, mm, ss)}telemetry: seq {seq} 2646 B (1067 B sent) HTTP {st} in 2670 ms; TLS resumed {resumed} full {full}, low 13836/7668, min 3928; conn heap 24328/7668 psram 3\n"


def fail(hh, mm, ss, code):
    return f"{stamp(hh, mm, ss)}telemetry: connect to example.invalid:443 failed (heap 31000, block 16000, tls -0x{code}, cert flags 0x0)\n"


def lost(hh, mm, ss, n, name):
    return f"{stamp(hh, mm, ss)}WiFi: link lost, reason {n} {name}, AP AA:BB:CC:00:11:22 ch 6\n"


def joined(hh, mm, ss):
    return f"{stamp(hh, mm, ss)}WiFi: joined AP AA:BB:CC:00:11:22 ch 6 after 15 s, 3 disconnect event(s), last reason 200 BEACON_TIMEOUT\n"


NOISE = [f"{stamp(10, 0, 5)}telemetry: logging as aaaaaaaaaa\n", f"{stamp(10, 0, 6)}telemetry: capture paused (heap)\n",
         f"{stamp(10, 0, 7)}telemetry: WARNING send queue 3 of 4 slots\n", f"{stamp(10, 0, 8)}telemetry: seq 5 refused, HTTP 403: nope\n",
         f"{stamp(10, 0, 9)}telemetry: heap too low to connect (heap 1, block 1); skipped\n"]


class Truth:
    # hour 10: 120 connects, 2/min, counters 0 -> 119 resumed, 1 full
    # hour 11: 116 steady (minutes :20 and :45 hold the bursts instead) + a burst of 8 in minute :20 right after a WiFi drop (:19:40, reason 200) + 5 failed handshakes
    #          (3 x 2700, 2 x 7280) + a second burst of 7 in minute :45 with no WiFi event near
    # hour 12: counters restart (reboot) -> reset flag; one WiFi drop reason 8; 60 connects
    CONNECTS = {10: 120, 11: 116 + 8 + 7 + 5, 12: 60}
    FAILS = {10: 0, 11: 5, 12: 0}


def build(root):
    seq = 100
    for hh in (10, 11, 12):
        d = root / "hours" / f"20261207-{hh:02d}"
        d.mkdir(parents=True)
        out = []
        if hh == 10:
            out += NOISE
        if hh == 12:
            out.append(lost(12, 30, 0, 8, "ASSOC_LEAVE"))
        n = 0
        steady = 60 if hh == 12 else 120
        for i in range(steady):
            mm, ss = divmod(i * 30, 60) if hh != 12 else (i, 5)
            if hh == 11 and (mm in (20, 45)):
                continue                        # these minutes carry the bursts instead
            seq += 1
            n += 1
            out.append(ok(hh, mm % 60, ss, seq, (n if hh != 12 else n), 1 if hh != 12 else 0))
        if hh == 11:
            out.append(lost(11, 19, 40, 200, "BEACON_TIMEOUT"))
            out.append(joined(11, 19, 55))
            for s in range(8):
                seq += 1
                out.append(ok(11, 20, s * 5, seq, 200 + s, 1))
            for s in range(7):
                seq += 1
                out.append(ok(11, 45, s * 5, seq, 300 + s, 1))
            for i in range(3):
                out.append(fail(11, 50, i, "2700"))
            for i in range(2):
                out.append(fail(11, 51, i, "7280"))
        (d / "telnet.log").write_text("".join(sorted(out, key=lambda l: l[:8])), encoding="utf-8")
    return root


def naive_count(root):
    return sum(l.count("telemetry:") for f in root.rglob("telnet.log") for l in open(f, encoding="utf-8"))


class ConnectReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = build(Path(self.tmp.name))
        logs = tcr.find_logs([self.root])
        self.res = tcr.analyse(tcr.parse_events(logs), peak=6, window=60)
        self.hours = {h["hour_index"] % 24: h for h in self.res["hours"]}

    def test_connects_per_hour_match_the_truth_and_the_naive_count_does_not(self):
        for hh, n in Truth.CONNECTS.items():
            self.assertEqual(self.hours[hh]["connects"], n, f"hour {hh}")
        total = sum(Truth.CONNECTS.values())
        self.assertEqual(self.res["total_connects"], total)
        self.assertNotEqual(naive_count(self.root), total, "the naive 'telemetry:' line count must be off, or the test proves nothing")

    def test_failed_handshakes_and_their_reasons(self):
        self.assertEqual(self.hours[11]["failed_handshakes"], 5)
        self.assertEqual(self.hours[11]["tls_error_spread"], {"-0x2700": 3, "-0x7280": 2})
        self.assertEqual(self.hours[10]["failed_handshakes"], 0)

    def test_noise_lines_are_not_connects(self):
        # logging as / capture paused / WARNING / refused / heap-too-low in hour 10 add nothing
        self.assertEqual(self.hours[10]["connects"], 120)

    def test_wifi_outages_with_reasons(self):
        self.assertEqual(self.hours[11]["wifi_lost_reasons"], {"200 BEACON_TIMEOUT": 1})
        self.assertEqual(self.hours[12]["wifi_lost_reasons"], {"8 ASSOC_LEAVE": 1})
        self.assertEqual(self.hours[10]["wifi_link_lost"], 0)

    def test_h4_peak_beside_a_wifi_drop_versus_peak_without(self):
        self.assertEqual(self.res["peak_minutes"], 2)                    # minutes :20 (8) and :45 (7) of hour 11
        self.assertEqual(self.res["peak_minutes_with_wifi_event"], 1)    # only the one after the :19:40 drop
        self.assertLess(self.res["chance_share_of_minutes_with_wifi_event"], 0.1)

    def test_counter_growth_and_reset(self):
        self.assertFalse(self.hours[10]["counter_reset"])
        self.assertEqual(self.hours[10]["resumed_growth"], 119)
        self.assertEqual(self.hours[10]["full_growth"], 0)

    def test_rssi_from_device_state_snapshots(self):
        d = Path(self.tmp.name) / "state"
        d.mkdir()
        for i, v in enumerate((-60, -72, -69)):
            (d / f"device-state-hourly-{i}.txt").write_text(
                f"# OTGW device state (hourly), 2026-12-07T1{i}:51:10+00:00, http://x. Secrets redacted\n\n{{\n \"wifirssi\": {v}\n}}\n", encoding="utf-8")
        got = tcr.read_rssi([d])
        self.assertEqual([v for _, v in got], [-60, -72, -69])

    def test_main_prints_counts_and_no_host(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = tcr.main([str(self.root)])
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("failed handshakes 5", out)
        self.assertNotIn("example.invalid", out)
        self.assertNotIn("AA:BB", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
