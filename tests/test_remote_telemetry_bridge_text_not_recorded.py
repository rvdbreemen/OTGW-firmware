#!/usr/bin/env python3
"""ADR-302 decision 8 (the port 25238 bridge is not recorded) for the DEBUG TEXT of an OT-Direct bridge command.

A command typed into port 25238 on an OT-Direct board prints these debug lines (telnet shows them, that is wanted):
  A  "OTDirect bridge: Sending [PR=A] (4)"   handleOTDirectBridgeStream()  (OTDDebugTf = DEBUG_GATED, DBGREC_OTDIRECT)
  B  "> PR=A"                                  otDirectBridgeEvent(): Debug(ot_log_buffer), no category gate at all
  E  the note of satNoteExternalRefused()      handleOTDirectCommand(), when SAT refuses the command (TASK-3210)
  C  "OTD: cmd \"PR=A\" (len=4)"              handleOTDirectCommand(), same gate as A, for a line carrying otdBridgeLine
On a telemetry build Debug() is remoteTelemetryTee.print (debugStuff.h), which feeds telnet AND the recorder; only the per-task
remoteTelemetryMute() keeps a line out of the recorder (RemoteTelemetryDevice.h). remoteTelemetryEvBridge() is a no-op, so the EVENT
EV_BRIDGE_IN is never written.
State of the flip tip 4bf290c67 (read 2026-12-02): A and C are muted (dd78ec58b), a bridge line that waits in otdCmdTextRing keeps its flag
(c201a5e87, tests/test_otd_ring_bridge_flag_3135.py); B was not muted. This test pins them all and that the helper behind B has no other caller,
so muting it cannot hide a line that is not a bridge line.

What this test is, said plainly: a SOURCE check. The firmware cannot be compiled on the host (GNU statement expressions in DEBUG_GATED,
FreeRTOS in the recorder), so it cannot call the code; it reads the real files, like tests/test_remote_telemetry_record_only.py. It checks
that each site sits inside a remoteTelemetryMute(true) ... remoteTelemetryMute(false) scope (C and E: the scope guarded by
otdBridgeLine, the flag that already keeps a bridge line out of EV_OTD_CMD). The checker is validated on a site that is known muted
(OTGW-Core.ino "Sending to Serial [") and on mutants. It does not see what a callee does to the one-slot mute: the real proof that no line
reaches the stream is the bench, a command through 25238 with the stream on, then a decode of the download (bench-tester).
Also run on the host, compiled: the REAL diagScrubAll over these lines. It leaves command text and numeric values alone (it only knows
addresses, e-mail, host names and the run-time words), so the lines are not harmless once recorded.
Run: python tests/test_remote_telemetry_bridge_text_not_recorded.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
CPP = HERE / "remote_telemetry_bridge_scrub.cpp"
MUTE_ON, MUTE_OFF = "remoteTelemetryMute(true);", "remoteTelemetryMute(false);"


def read(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def fn_body(src, sig):
    i = src.index(sig)
    return src[i:src.index("\n}\n", i)]


def muted(body, stmt, on=MUTE_ON, off=MUTE_OFF):
    """True when `stmt` lies after an `on` that no `off` has closed, and an `off` follows it within 700 characters."""
    i = body.index(stmt)
    t, f = body.rfind(on, 0, i), body.rfind(off, 0, i)
    return t != -1 and t > f and off in body[i:i + 700]


STREAM_SIG = "void handleOTDirectBridgeStream() {"
ECHO_SIG = "static void otDirectBridgeEvent(char prefix, const char* msg, size_t len) {"
CMD_SIG = "bool handleOTDirectCommand(const char* buf, int len, bool satOwn) {"
SITE_A = 'OTDDebugTf(PSTR("OTDirect bridge: Sending [%s] (%d)\\r\\n")'
SITE_B = "Debug(ot_log_buffer);"
SITE_C = 'OTDDebugTf(PSTR("OTD: cmd \\"%s\\" (len=%d)\\r\\n")'
C_ON = "if (otdBridgeLine) remoteTelemetryMute(true);"      # a bridge line only: a REST, SAT or MQTT command stays recorded
C_OFF = "if (otdBridgeLine) remoteTelemetryMute(false);"
PIC_SIG = "bool sendPICSerial(const char* buf, int len)"
SITE_D = 'OTDebugTf(PSTR("sendPICSerial: OT-Direct command [%.*s] dropped, text ring full\\r\\n")'   # ring full: the command text is printed


SITE_E = "satNoteExternalRefused(buf, len);"   # SAT refuses the command: the note prints and records up to 12 typed characters (TASK-3210)


def nth(src, old, new, n):
    """`src` with only the n-th (from 0) `old` replaced."""
    parts = src.split(old)
    assert len(parts) > n + 1, f"occurrence {n} of {old!r} not found"
    return old.join(parts[:n + 1]) + new + old.join(parts[n + 1:])


def sites(ot_src, core_src=None):
    core = core_src if core_src is not None else read("OTGW-Core.ino")
    return {"A Sending line": muted(fn_body(ot_src, STREAM_SIG), SITE_A),
            "B > echo": muted(fn_body(ot_src, ECHO_SIG), SITE_B),
            "C OTD: cmd line": muted(fn_body(ot_src, CMD_SIG), SITE_C, C_ON, C_OFF),
            "E SAT refusal": muted(fn_body(ot_src, CMD_SIG), SITE_E, C_ON, C_OFF),
            "D ring-full line": muted(fn_body(core, PIC_SIG), SITE_D, C_ON, C_OFF)}


class BridgeTextNotRecorded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ot = read("OTDirect.ino")

    def test_the_checker_sees_a_site_that_is_known_muted(self):
        core = read("OTGW-Core.ino")
        body = fn_body(core, "bool sendPICSerial(const char* buf, int len)")
        self.assertTrue(muted(body, 'OTDebugT(F("Sending to Serial ["));'), "the checker must accept the existing event-duplicate mute")
        self.assertFalse(muted(body, "remoteTelemetryEvPicCmd(buf, (size_t)n);"), "and refuse a statement outside the scope")

    def test_the_five_bridge_lines_are_kept_out_of_the_recorder(self):
        got = sites(self.ot)
        self.assertEqual({k: v for k, v in got.items() if not v}, {}, f"reach the recorder: {sorted(k for k, v in got.items() if not v)}")

    def test_the_gate_of_a_bridge_line_is_the_flag_that_already_keeps_it_out_of_ev_otd_cmd(self):
        cmd = fn_body(self.ot, CMD_SIG)
        self.assertIn("if (!otdBridgeLine) remoteTelemetryEvOtdCmd(buf, (size_t)len);", cmd)

    def test_the_echo_helper_has_one_caller_the_bridge_stream(self):
        # muting inside otDirectBridgeEvent() is only right while every line it prints is a bridge line
        calls = [m.start() for m in re.finditer(r"otDirectBridgeEvent\(", self.ot)]
        self.assertEqual(len(calls), 2, "one definition and one call; a second caller needs its own decision on the mute")
        self.assertIn("otDirectBridgeEvent('>', sWrite, bytes_write);", fn_body(self.ot, STREAM_SIG))

    def test_mutants_of_the_fix_are_caught(self):
        # every mutant of a fixed tree must lose exactly its own site; skipped while the tree is not fixed (then the main test is red)
        if not all(sites(self.ot).values()):
            self.skipTest("tree not fixed yet")
        b_i = self.ot.index(ECHO_SIG)
        no_b = self.ot[:b_i] + self.ot[b_i:].replace(MUTE_ON, "", 1)
        got = sites(no_b)
        self.assertFalse(got["B > echo"])
        self.assertTrue(got["A Sending line"] and got["C OTD: cmd line"], "dropping B's mute loses only B")
        a_i = self.ot.index(STREAM_SIG)
        no_a = self.ot[:a_i] + self.ot[a_i:].replace(MUTE_ON, "", 1)
        got = sites(no_a)
        self.assertFalse(got["A Sending line"])
        self.assertTrue(got["B > echo"] and got["C OTD: cmd line"], "dropping A's mute loses only A")
        # C and E use the same guarded text in handleOTDirectCommand: every occurrence is mutated on its own, and a new one needs a site here
        self.assertEqual(self.ot.count(C_ON), 2, "a third guarded mute needs its own site in this test")
        self.assertEqual(self.ot.count(C_OFF), 2)
        for n, (own, other) in enumerate((("C OTD: cmd line", "E SAT refusal"), ("E SAT refusal", "C OTD: cmd line"))):
            for what, mutant in (("mute dropped", nth(self.ot, C_ON, "", n)),
                                 ("mute not closed", nth(self.ot, C_OFF, "", n)),
                                 # unguarded: every command, REST and SAT too, would vanish from the recording
                                 ("guard dropped", nth(nth(self.ot, C_ON, MUTE_ON, n), C_OFF, MUTE_OFF, n))):
                with self.subTest(site=own, mutant=what):
                    got = sites(mutant)
                    self.assertFalse(got[own])
                    self.assertTrue(got["A Sending line"] and got["B > echo"] and got[other], "loses only its own site")
        core = read("OTGW-Core.ino")
        no_d = core.replace(C_ON, "", 1)
        got = sites(self.ot, no_d)
        self.assertFalse(got["D ring-full line"])
        self.assertTrue(got["A Sending line"] and got["B > echo"] and got["C OTD: cmd line"], "dropping D's mute loses only D")
        d_always = core.replace(C_ON, MUTE_ON, 1).replace(C_OFF, MUTE_OFF, 1)   # unguarded: a REST or SAT command that finds the ring full would vanish too
        self.assertNotIn(C_ON, fn_body(d_always, PIC_SIG))
        early_off = self.ot[:b_i] + self.ot[b_i:].replace(SITE_B, MUTE_OFF + " " + SITE_B, 1)   # scope closed before the print
        self.assertFalse(sites(early_off)["B > echo"])
        no_off = self.ot[:b_i] + self.ot[b_i:].replace(MUTE_OFF, "", 1)
        self.assertFalse(sites(no_off)["B > echo"], "a scope that is never closed is not a scope")

    def test_the_real_scrub_leaves_command_text_and_values_alone(self):
        out_dir = Path(tempfile.mkdtemp(prefix="rtel_bridge_"))
        exe = out_dir / ("scrub.exe" if sys.platform.startswith("win") else "scrub")
        ok, log = host_cxx_build([CPP], exe, includes=[FW], workdir=out_dir)
        if not ok:
            self.skipTest("no host C++ compiler or the harness does not build:\n" + log[-800:])
        p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        rows = dict(l.split(" => ", 1) for l in p.stdout.splitlines() if " => " in l)
        for line in ('OTDirect bridge: Sending [PR=A] (4)', '> PR=A', 'OTD: cmd "PR=A" (len=4)',
                     'OTDirect bridge: Sending [CS=45.5] (7)', 'OTD: cmd "SW=61.0" (len=7)', 'OTD: cmd "CS=45.5" (len=7)'):
            self.assertEqual(rows[line], line, "the scrub leaves it as typed")
        self.assertNotIn("HomeNet-5G", rows["control: ssid HomeNet-5G and 192.168.1.20"])   # control: it masks what it knows
        self.assertNotIn("192.168.1.20", rows["control: ssid HomeNet-5G and 192.168.1.20"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
