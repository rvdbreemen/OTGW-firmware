#!/usr/bin/env python3
"""TASK-3862: BS= (OT-Direct master mode) and TP= (both modes) when the queue to the boiler is full.

Before beta.920 the BS= branch kept the value first, then ignored that its MsgID 16 did not fit in the queue, and answered
"BS: 19.00". The value was in no list that is sent again, so the boiler did not get it, until the release of a later TT= put the
kept value on the boiler: much later, and unasked. Now a BS= that does not fit is refused in full, as CS= and TT= are: no answer,
"Dropped" for the caller, and the value of before stays what the gateway keeps and sends.
TP= (read or write one boiler parameter) dropped its frame as well and still answered "TP: 11:5=20" and "Sent". SAT sends TP= to
some boilers (satSendMM) and sends a dropped one again at its next step, so it has to hear about it.

REAL code: everything tests/test_otd_override_queue_3860.py cuts (the queue, the schedule, loopOTDirect(), the mode switch, the
TT=/TC= branches) plus the BS= and TP= branches of handleOTDirectCommand(). STUBBED: as in that test.
NOT covered: real bus timing, a command that waits in the text ring (Queued) and is refused later.

Old code:  OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_bs_full_queue_3862.py     (beta.919, for its TT=/TC= code)
Run:       python tests/test_otd_bs_full_queue_3862.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import otd_pic_decimal_block as opd  # noqa: E402  (TASK-3876: TP= reads its numbers with otdPicDecimalArg())
import test_otd_override_queue_3860 as q  # noqa: E402  (module import: its TestCase is not collected here)

BS_HEAD = "  else if (cmd0 == 'B' && cmd1 == 'S') {"
TP_HEAD = "  else if (cmd0 == 'T' && cmd1 == 'P') {"
LAST = '  else { fprintf(stderr, "unexpected command'
TP_GUARD = 'OTDDebugTf(PSTR("OTD: queue full, dropped frame %08lX\\r\\n"), tpFrame); otdWriteRefused = true; return false; }'
VALUE = "const char* value = buf + 3;"            # strchr() of the TP= branch gives a char* on the device, not in every host compiler
IDS = "(idOf(f) != 16 && idOf(f) != 100)"
GUARD = '      if (write && !enqueueWriteCommand(16, f88, "BS")) return false;\n'


def source(mutants=()):
    otd = Path(q.alt.OTD_INO).read_text(encoding="utf-8").replace("\r\n", "\n")
    for old, new in mutants:                    # q.source() checks that each anchor occurs once
        otd = otd.replace(old, new)
    s = q.source(mutants)
    if (s.count(LAST), s.count(VALUE), s.count(IDS)) != (1, 1, 2):
        raise RuntimeError("no place for the BS= and TP= branches")
    s = s.replace(VALUE, "char text[64]; snprintf(text, sizeof text, \"%s\", buf + 3); char* value = text;")
    s = s.replace(IDS, "(idOf(f) != 16 && idOf(f) != 100 && idOf(f) != 11)")
    return opd.with_block(s.replace(LAST, q.late.braced(otd, BS_HEAD) + "\n" + q.late.braced(otd, TP_HEAD) + "\n" + LAST))


class BsFullQueue(unittest.TestCase):
    setUpClass = classmethod(q.OverrideQueue.setUpClass.__func__)
    go = q.OverrideQueue.go

    @classmethod
    def build(cls, name, mutants=()):
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        cpp.write_text(q.REVISION_INC + source(mutants), encoding="utf-8-sig")
        exe = q.alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if exe is None:
            raise unittest.SkipTest("no C++ compiler")
        return exe

    # Each check takes the program, so that the wrong variants below run the same ones. 0x1200 = 18, 0x1300 = 19, 0x1500 = 21.
    # --- criterion 1: refused is refused -------------------------------------------------------------------------------
    def check_refused_without_an_answer(self, exe=None):
        c, st = self.go("boot:alone boiler run:5000 fill:11 cmd:BS=19 state mark run:40000 state", exe)
        self.assertEqual((c[0]["ok"], c[0]["answer"]), (0, ""), "a refused BS= must not be answered as done")
        self.assertEqual((st[0]["mode"], st[0]["ring"], st[0]["depth"]), ("3", [], "11"), st)
        self.assertEqual(st[1]["sent"], [], st)

    def test_1_a_bs_that_does_not_fit_is_not_confirmed(self):
        self.check_refused_without_an_answer()

    # --- criterion 2: what the gateway keeps is what it sends ----------------------------------------------------------
    def check_a_refused_value_does_not_come_back(self, exe=None):
        _, st = self.go("boot:alone boiler run:5000 fill:11 cmd:BS=19 run:20000 cmd:TT=21 run:5000 mark cmd:TT=0 run:40000 state", exe)
        self.assertNotIn("16:1300", st[0]["sent"], "the refused value must not reach the boiler after a TT=0")

    def check_a_refused_value_does_not_rewrite_the_thermostat(self, exe=None):
        _, st = self.go("boot:alone boiler run:5000 fill:11 cmd:BS=19 run:20000 cmd:TT=22 run:5000 thermostat mark run:20000 state", exe)
        self.assertEqual(st[0]["mode"], "1", "the scene: the thermostat is followed in gateway mode")
        self.assertEqual(set(st[0]["sent"]), {"16:1500"}, "the thermostat's own setpoint must pass without the refused value")

    def check_the_value_of_before_stays(self, exe=None):
        _, st = self.go("boot:alone boiler run:5000 cmd:BS=18 run:5000 fill:11 cmd:BS=19 mark run:40000 state "
                        "cmd:TT=21 run:5000 mark cmd:TT=0 run:40000 state", exe)
        self.assertEqual(set(st[0]["sent"]), {"16:1200"}, "the value of before is still sent")
        self.assertEqual({x for x in st[1]["sent"] if x.startswith("16:")} - {"16:1500"}, {"16:1200"}, "and it is the one that comes back after a TT=0")

    def test_2_a_refused_value_does_not_reach_the_boiler_later(self):
        self.check_a_refused_value_does_not_come_back()

    def test_2_a_refused_value_does_not_rewrite_a_thermostat_later(self):
        self.check_a_refused_value_does_not_rewrite_the_thermostat()

    def test_2_the_value_of_before_a_refused_one_stays(self):
        self.check_the_value_of_before_stays()

    # --- TP=: the same rule, in both modes. 0x0514 = parameter 5, value 20 ---------------------------------------------------
    def check_a_refused_tp_is_not_confirmed(self, exe=None):
        for boot, mode in (("boot:alone", "3"), ("boot:thermostat", "1")):
            for cmd in ("TP=11:5=20", "TP=11:5"):
                c, st = self.go("%s boiler run:5000 fill:11 cmd:%s state" % (boot, cmd), exe)
                self.assertEqual((st[0]["mode"], st[0]["depth"], st[0]["ring"]), (mode, "11", []), "the scene: a full queue, mode " + mode)
                self.assertEqual((c[0]["ok"], c[0]["answer"]), (0, ""), "a refused %s must not be answered as done" % cmd)

    def test_tp_that_does_not_fit_is_not_confirmed(self):
        self.check_a_refused_tp_is_not_confirmed()

    def test_tp_control_the_last_place_is_enough(self):
        c, st = self.go("boot:alone boiler run:5000 fill:10 cmd:TP=11:5=20 state mark run:40000 state")
        self.assertEqual((c[0]["ok"], c[0]["answer"], st[0]["ring"], st[0]["depth"]), (1, "TP: 11:5=20;", ["11:0514"], "11"), st)
        self.assertEqual(st[1]["sent"], ["11:0514"], "it goes to the boiler once")

    def test_tp_control_a_read_is_confirmed(self):
        c, st = self.go("boot:alone boiler run:5000 fill:10 cmd:TP=11:5 state")
        self.assertEqual((c[0]["ok"], c[0]["answer"], st[0]["depth"]), (1, "TP: 11:5;", "11"), st)

    # --- criterion 4: everything else as before ------------------------------------------------------------------------
    def test_4_control_a_bs_that_fits_goes_out_and_is_repeated(self):
        c, st = self.go("boot:alone boiler run:5000 cmd:BS=19 state mark run:40000 state")
        self.assertEqual((c[0]["ok"], c[0]["answer"], st[0]["ring"]), (1, "BS: 19.00;", ["16:1300"]), st)
        self.assertGreaterEqual(st[1]["sent"].count("16:1300"), 2, "once now, and again by the schedule")

    def test_4_control_the_last_place_is_enough(self):
        c, st = self.go("boot:alone boiler run:5000 fill:10 cmd:BS=19 state")
        self.assertEqual((c[0]["ok"], st[0]["ring"], st[0]["depth"]), (1, ["16:1300"], "11"), st)

    def test_4_control_a_waiting_value_is_replaced_in_a_full_queue(self):
        c, st = self.go("boot:alone boiler run:5000 cmd:BS=18 fill:11 cmd:BS=19 state")
        self.assertEqual((c[1]["ok"], c[1]["answer"], st[0]["ring"]), (1, "BS: 19.00;", ["16:1300"]), st)

    def test_4_control_bs_0_needs_no_place(self):
        c, st = self.go("boot:alone boiler run:5000 cmd:BS=19 run:5000 fill:11 cmd:BS=0 mark run:40000 state")
        self.assertEqual((c[1]["ok"], c[1]["answer"], st[0]["sent"]), (1, "BS: 0.00;", []), "BS=0 ends the writes")

    def check_bs_waits_for_a_running_tt(self, exe=None):
        c, st = self.go("boot:alone boiler run:5000 cmd:TT=21 run:5000 fill:11 cmd:BS=19 state mark run:40000 state mark cmd:TT=0 run:5000 state", exe)
        self.assertEqual((c[1]["ok"], c[1]["answer"], st[0]["ring"]), (1, "BS: 19.00;", []), "a running TT= keeps MsgID 16, so BS= needs no place")
        self.assertEqual({x for x in st[1]["sent"] if x.startswith("16:")}, {"16:1500"}, st)
        self.assertIn("16:1300", st[2]["sent"], "and goes out when the TT= ends")

    def check_gateway_mode_rewrites_the_thermostat(self, exe=None):
        c, st = self.go("boot:thermostat boiler run:5000 fill:11 cmd:BS=19 state mark run:20000 state", exe)
        self.assertEqual((st[0]["mode"], c[0]["ok"], c[0]["answer"], st[0]["ring"]), ("1", 1, "BS: 19.00;", []), "gateway mode sends nothing itself")
        self.assertEqual(set(st[1]["sent"]), {"16:1300"}, "the frame of the thermostat carries the BS= value")

    def test_4_control_bs_during_a_tt(self):
        self.check_bs_waits_for_a_running_tt()

    def test_4_control_gateway_mode(self):
        self.check_gateway_mode_rewrites_the_thermostat()

    # --- wrong variants: each part is needed ---------------------------------------------------------------------------
    WRONG = {
        "TP= answered although refused": ([(TP_GUARD, TP_GUARD.replace(" otdWriteRefused = true; return false;", ""))],
                                          "check_a_refused_tp_is_not_confirmed", "must not be answered as done"),
        "TP= refused only for the caller": ([(TP_GUARD, TP_GUARD.replace(" return false;", ""))],
                                            "check_a_refused_tp_is_not_confirmed", "must not be answered as done"),
        "TP= without an answer but as sent": ([(TP_GUARD, TP_GUARD.replace(" otdWriteRefused = true; return false;", " return true;"))],
                                              "check_a_refused_tp_is_not_confirmed", "must not be answered as done"),
        "answered although refused": ([(GUARD, '      if (write) enqueueWriteCommand(16, f88, "BS");\n')],
                                      "check_refused_without_an_answer", "must not be answered as done"),
        "written value kept although refused": ([(GUARD, GUARD.replace("return false;", "{ otdRoom16CacheSet = true;  otdRoom16CacheF88 = f88;  return false; }"))],
                                                "check_a_refused_value_does_not_come_back", "must not reach the boiler after a TT=0"),
        "rewrite value kept although refused": ([(GUARD, GUARD.replace("return false;", "{ otdRoom16OvrSet = true;  otdRoom16OvrF88 = f88;  return false; }"))],
                                                "check_a_refused_value_does_not_rewrite_the_thermostat", "without the refused value"),
        "the value of before is lost": ([(GUARD, GUARD.replace("return false;", "{ otdRoom16CacheSet = false;  clearWriteOverride(16);  return false; }"))],
                                        "check_the_value_of_before_stays", "the value of before is still sent"),
        "a place needed during a TT=": ([("      const bool write = master && !ttActive;", "      const bool write = master;")],
                                        "check_bs_waits_for_a_running_tt", "needs no place"),
        "a place needed in gateway mode": ([("      const bool write = master && !ttActive;", "      const bool write = !ttActive;")],
                                           "check_gateway_mode_rewrites_the_thermostat", "gateway mode sends nothing itself"),
    }

    def test_wrong_variants_are_seen(self):
        if GUARD not in Path(q.alt.OTD_INO).read_text(encoding="utf-8").replace("\r\n", "\n"):
            self.skipTest("code from before the repair")
        for n, (name, (mutants, check, reason)) in enumerate(self.WRONG.items()):
            with self.subTest(variant=name):
                exe = self.build("w%d" % n, mutants)
                with self.assertRaises(AssertionError) as red:
                    getattr(self, check)(exe)
                self.assertIn(reason, str(red.exception), "red for another reason")


if __name__ == "__main__":
    unittest.main(verbosity=2)
