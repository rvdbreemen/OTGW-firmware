#!/usr/bin/env python3
"""TASK-3386 P1: characterisation tests T1 to T9 of the boiler-fault stop (architect's table, packet TASK-3386_questions_for_sergeant_d.md,
section 5a). EVERY TEST HERE PINS TODAY, NOT A DECISION: each one records what the real code does on origin/dev for one open point of the
fault stop (AC1 to AC9) so that the change which follows an answer of Sergeant D starts from a test that goes red on the old code. A test
in this file that goes red later is not a defect by itself: it marks the place where an answer changed the behaviour on purpose, and that
change replaces the pin. No register entry is settled by anything in this file.

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino compiled from src/ on
a stub clock, a water model for the boiler, the PIC command queue). Nothing is re-implemented here and src/ is never written. Added by text
patch to a COPY of the shared driver (the driver file is not edited): the commands `fault 0|1` (bit 0 of the slave status), `statusbits <hex>`
(more bits in the slave status), `f5 <n>` (MsgID 5 application-specific fault flags, OTcurrentSystemState.ASFflags, and a boiler frame for
it), `extroom <C>` and `froststate` (the frost guard's room source and state), `interval <s>` (the SAT control interval, the same
CHANGE_INTERVAL_SEC call the settings handler makes) and `boilerst <tag>` (what the boiler model got from the PIC: CS, CH, the MM cap).
The save log and the OFFT event of tests/test_sat_pwm_pause_3255.py are reused; the boot restores PWM (SAT_PWMFLAG), so PWM runs from the
first control tick at 60 s.

AS FOUND means: the value the real code produced when this file was first run on origin/dev (the base is named in each test), quoted in the
test. Where a test and the architect's table disagree the difference was reported before the test was adapted.

Each test has a mutant: a text edit of an in-memory COPY of the real source that changes the pinned behaviour (mostly the change a later
answer would make); the same check must go red on it. Run: python tests/test_sat_fault_characterisation_3386.py
"""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

_TMP = tempfile.TemporaryDirectory()
_CACHE = {}
ENV = P.ENV    # SAT_PWMFLAG=1: the boot restores PWM, the ON phase starts at the first control tick (60 s)


def driver():
    d = P.driver()

    def once(old, new):
        nonlocal d
        assert d.count(old) == 1, "driver patch target must occur exactly once, found %d: %r" % (d.count(old), old)
        d = d.replace(old, new)

    once("static bool g_dhw = false;", "static bool g_dhw = false;\nstatic bool g_fault = false;\nstatic uint8_t g_statusExtra = 0;")
    once("| (g_dhw ? 0x04 : 0);\n", "| (g_dhw ? 0x04 : 0) | (g_fault ? 0x01 : 0) | g_statusExtra;\n")
    once("    else return 2;",
         '    else if (!strcmp(cmd, "fault")) g_fault = atoi(a) != 0;\n'
         '    else if (!strcmp(cmd, "statusbits")) g_statusExtra = (uint8_t)strtol(a, nullptr, 16);\n'
         '    else if (!strcmp(cmd, "f5")) { OTcurrentSystemState.ASFflags = (uint16_t)atoi(a); '
         'frame(5, OT_READ_ACK, 0, (OTcurrentSystemState.ASFflags >> 8) & 0xFF, OTcurrentSystemState.ASFflags & 0xFF); }\n'
         '    else if (!strcmp(cmd, "extroom")) { settings.sat.bUseExternalTemp = true; settings.sat.iSensorMaxAgeS = 1000000; '
         'state.sat.bExternalTempValid = true; state.sat.fExternalTemp = (float)v; state.sat.iExternalTempLastMs = g_ms ? g_ms : 1; }\n'
         '    else if (!strcmp(cmd, "froststate")) ev("FROST", "active=%d otLost=%d outMissing=%d", (int)_sat_frostActive, '
         '(int)state.sat.bOtLinkLost, (int)state.sat.bOutsideTempMissing);\n'
         '    else if (!strcmp(cmd, "interval")) { settings.sat.iControlInterval = (uint16_t)atoi(a); '
         'CHANGE_INTERVAL_SEC(timerSATControl, settings.sat.iControlInterval); }\n'
         '    else if (!strcmp(cmd, "boilerst")) ev("BOILERST", "%s cs=%.1f ch=%d mm=%d flame=%d asf=%u", a, bo.cs, (int)bo.ch, bo.mmCap, '
         '(int)bo.flame, (unsigned)OTcurrentSystemState.ASFflags);\n'
         '    else if (!strcmp(cmd, "pwmtrace")) { for (int i = 0; i < g_pwmTrN; i++) ev("PWMTR", "t=%lu on=%lu off=%lu elapsed=%lu duty=%.3f '
         'pid=%.2f base=%.2f eff=%.2f flow=%.2f lastOnFlow=%.2f phase=%d", (unsigned long)(g_pwmTr[i].t - g_t0), (unsigned long)g_pwmTr[i].on, '
         '(unsigned long)g_pwmTr[i].off, (unsigned long)g_pwmTr[i].el, (double)g_pwmTr[i].duty, (double)g_pwmTr[i].pid, (double)g_pwmTr[i].base, '
         '(double)g_pwmTr[i].eff, (double)g_pwmTr[i].flow, (double)g_pwmTr[i].lastOn, g_pwmTr[i].ph); }\n'
         "    else return 2;")
    return d


def build(name="base", edits=()):
    """Compile one variant (cached): the real SATcontrol.ino with the save log and the given (old, new) edits, each old exactly once."""
    if name in _CACHE:
        return _CACHE[name]
    src = B.rd(B.FW / "SATcontrol.ino")
    for old, new in ((P.SAVE_HOOK_OLD, P.SAVE_HOOK_NEW), (TRACE_DEF_OLD, TRACE_DEF_NEW), (TRACE_ROW_OLD, TRACE_ROW_NEW)) + tuple(edits):
        assert src.count(old) == 1, "edit target must occur exactly once, found %d: %r" % (src.count(old), old[:90])
        src = src.replace(old, new)
    d = Path(_TMP.name) / name
    d.mkdir()
    (d / "t.cpp").write_text(B.assemble(driver=driver(), overrides={"SATcontrol.ino": src}), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for variant %s:\n%s" % (name, out[-3000:]))
    _CACHE[name] = d / "t.exe"
    return _CACHE[name]


# ---- logging only (every variant): one row per PWM schedule tick with the ON time and the inputs it is computed from -------------------------
# satPwmSchedule() computes onTimeMs from the duty, (pid - base) / (flow - base), every tick (SATcontrol.ino:1530, 1578-1624). The row is
# appended after that computation and changes nothing else; the command `pwmtrace` prints the rows. Range 5 (duty >= dutyMax) returns
# earlier and writes no row.
TRACE_DEF_OLD = "static void satPwmSchedule(float pidOutput)\n{\n"
TRACE_DEF_NEW = ("struct PwmTr { uint32_t t, on, off, el; float duty, pid, base, eff, flow, lastOn; int ph; };\n"
                 "static PwmTr g_pwmTr[512]; static int g_pwmTrN = 0;   // test log, logging only: one row per schedule tick\n" + TRACE_DEF_OLD)
TRACE_ROW_OLD = "  _pwm_lastOnTimeMs  = onTimeMs;    // record for the cycle-classifier SHORT threshold (Python pwm on_time, TASK-891.4)\n"
TRACE_ROW_NEW = (TRACE_ROW_OLD + "  if (g_pwmTrN < 512) g_pwmTr[g_pwmTrN++] = { millis(), onTimeMs, offTimeMs, (uint32_t)(millis() - _pwm_lastUpdateMs), duty, pidOutput, "
                 "baseOffset, effectiveTemp, boilerTemp, _pwm_lastOnFlowTemp, (int)state.sat.bPwmFlameRequested };\n")

# ---- the mutants: one text edit of the real source each, quoted in the task notes ---------------------------------------------------------
FAULT_COND = "  if (OTcurrentSystemState.SlaveStatus & 0x01) { // Bit 0 = fault indication\n"
DHW_HEAD = "  if (state.sat.bDhwActive) {\n    // DHW has priority"
LOST_CALL = "    satDisable(persistPid);                // the one hand-back: CS=0, CH=1, MM=T, cache reset\n"
KEEPALIVE_CALL = "\n  satPicCSKeepalive();\n"
FROST_GLUE = "satFrostOwnerInput(satOwnsControlSetpoint(), state.sat.bOutsideTempMissing || state.sat.bFlowTempMissing,"

MUTANTS = {
    # AC4a answer B or C: another fault source stops the boiler too (the diagnostic bit; the MsgID 5 flags)
    "t4_diag": [(FAULT_COND, "  if (OTcurrentSystemState.SlaveStatus & 0x41) { // mutant: diagnostic event bit counts\n")],
    "t4_asf": [(FAULT_COND, "  if ((OTcurrentSystemState.SlaveStatus & 0x01) || OTcurrentSystemState.ASFflags) { // mutant: MsgID 5 counts\n")],
    # AC4b answer B: the fault stop comes before the hot-water branch
    "t5": [(DHW_HEAD, "  if (state.sat.bDhwActive && !(OTcurrentSystemState.SlaveStatus & 0x01)) {\n    // DHW has priority")],
    # AC6 answer B: no hand-back when the link is lost while the fault bit is set (here: no hand-back at all)
    "t6": [(LOST_CALL, "    if (!(OTcurrentSystemState.SlaveStatus & 0x01)) satDisable(persistPid);   // mutant\n")],
    # AC9: the loss hand-back does not run (the PWM mode then stays through the loss)
    "t9": [(LOST_CALL, "    // mutant: no hand-back\n")],
    # AC7 answer B family: no PIC keepalive
    "t7": [(KEEPALIVE_CALL, "\n  // mutant: satPicCSKeepalive() removed\n")],
    # AC7: the fault block does not send CS=10 itself (only the stale keepalive CS would reach the boiler)
    "t7_own": [("      satSendCS(10.0f);   // TASK-1370: sent every tick\n", "      // mutant: no own CS=10\n")],
    # AC8 answer B: a fault bit makes SAT stop counting as the owner of the setpoint for the frost guard
    "t8": [(FROST_GLUE, "satFrostOwnerInput(satOwnsControlSetpoint() && !(OTcurrentSystemState.SlaveStatus & 0x01), state.sat.bOutsideTempMissing || state.sat.bFlowTempMissing,")],
}


def real():
    return build("base")


def mutant(key):
    return build("m_" + key, MUTANTS[key])


def run(exe, script):
    return L.Run(exe, script, env=ENV)


# ---- small readers ---------------------------------------------------------------------------------------------------------------------
def cs(r, a, b):
    return [(t, float(x[3:])) for t, x in r.tx(a, b, "CS=")]


def vals(r, a, b, prefix):
    return [(t, x) for t, x in r.tx(a, b, prefix)]


def saves(r):
    return [(int(x.split()[0]), int(x.split()[-1])) for _, x in r.kind("SAVE")]


def phases(r):
    return [(t, x) for t, x in r.kind("PWMPHASE")]


def modes(r):
    return [(t, int(x)) for t, x in r.kind("MODE")]


def boilerst(r, tag):
    for t, k, x in r.ev:
        if k == "BOILERST" and x.startswith(tag + " "):
            return dict(p.split("=") for p in x.split()[1:]), t
    raise AssertionError("no boilerst %s" % tag)


PRE = ["outside 12", "run 100000"]     # PWM ON phase running from 60 s, steady request; every scenario acts at 100 s


# ======================================================================================================================================
# T1 (MM in a fault), T2 (PWM phase in a fault) and T3 (clear criterion) were pins of the code BEFORE ADR-347 (TASK-3386, Accepted 2026-12-12; entries
# 641, 642, 644). The fix changes exactly that behaviour on purpose, so those pins are replaced by tests/test_sat_fault_pause_3386.py (red on the old
# code, green on the fix, with mutants). Their last green run was on origin/dev 7745b93f0; the pins T4 to T9 below are unchanged.

# T4 (AC4a): which faults count. PINS TODAY, NOT A DECISION: as found on origin/dev 58763b1e3, pending Q-FAULTKIND1.
# Only the slave-status bit 0 stops the boiler. The diagnostic-event bit (0x40) and the MsgID 5 application-specific fault flags are ignored.
def s_t4(exe):
    return run(exe, PRE + ["statusbits 40", "f5 257", "run 400000", "boilerst end", "mark end"])


def check_t4(tc, r):
    end = r.mark("end")
    tc.assertEqual(vals(r, 100000, end, "CS=10"), [], "T4 as found: no CS=10 with the diagnostic bit and the MsgID 5 flags set\n" + r.dump(100000, end, 40))
    tc.assertEqual(vals(r, 100000, end, "CH=0"), [], "T4 as found: no CH=0 with the diagnostic bit and the MsgID 5 flags set")
    st, _ = boilerst(r, "end")
    tc.assertEqual(st["asf"], "257", "setup: the MsgID 5 flags reached the boiler-side state: %r" % st)


# T5 (AC4b): hot-water priority. PINS TODAY, NOT A DECISION: as found on origin/dev 58763b1e3, pending Q-FAULTDHW1.
# With a draw and a fault together the hot-water branch runs (MM to the maximum, no CH). The fault stop (CS=10, CH=0) is not sent while the
# draw lasts; the boiler gets the stale CONTROL setpoint instead: satPicCSKeepalive() (SATcontrol.ino:741-754, called at :8522 ahead of
# the DHW branch and the fault block) re-sends the last CS every 31 s. As found: CS=29.3 at 155, 186 and 217 s (fault from 130 s, draw
# 100 to 220 s). The fault stop follows within one interval after the draw ends (CS=10.0 at 240 s, CH=0 at 240.09 s).
def s_t5(exe):
    return run(exe, PRE + ["dhw 1", "run 130000", "fault 1", "run 220000", "mark drawend", "dhw 0", "run 320000", "mark end"])


def check_t5(tc, r):
    drawend, end = r.mark("drawend"), r.mark("end")
    tc.assertTrue(r.tx(100000, drawend, "MM=100"), "T5 as found: the draw sends MM=100\n" + r.dump(100000, drawend))
    sends = cs(r, 135000, drawend)
    tc.assertGreaterEqual(len(sends), 2, "T5 as found: the keepalive re-sends a CS during draw and fault: %r\n" % sends + r.dump(130000, drawend))
    tc.assertEqual([v for _, v in sends if v == 10.0], [], "T5 as found: no CS=10 (no fault stop) during draw and fault: %r" % sends)
    tc.assertEqual(sorted(set(v for _, v in sends)), [29.3], "T5 as found: only the stale control setpoint 29.3 is re-sent: %r" % sends)
    tc.assertEqual(sorted(set(b - a for (a, _), (b, _) in zip(sends, sends[1:]))), [31000], "T5 as found: 31 s apart (the keepalive age): %r" % sends)
    tc.assertEqual(vals(r, 105000, drawend, "CH="), [], "T5 as found: no CH= during draw and fault together")
    stop = [t for t, x in r.tx(drawend, end, "CS=10")]
    tc.assertTrue(stop and stop[0] - drawend <= 31000, "T5 as found: CS=10 within one interval of the end of the draw: %r\n" % stop + r.dump(drawend, end))
    ch0 = r.tx(drawend, end, "CH=0")
    tc.assertTrue(ch0 and ch0[0][0] - drawend <= 31000, "T5 as found: CH=0 within one interval of the end of the draw: %r" % ch0)


# T5b (AC4b, the other order): the fault is on first, the draw starts during it (fault from 100 s, draw 130 to 250 s). PINS TODAY, NOT A DECISION:
# as found on origin/dev 58763b1e3, pending Q-FAULTDHW1. What reaches the wire: the stop already sent (CS=10.0 and CH=0 at 120 s) stays: no CH=
# at all during the draw (the last sent CH is 0), and the PIC keepalive re-sends the last CS, which is 10.0, every 31 s (151, 182, 213 and 244 s).
# The DHW branch adds MM=100 (150 s, repeated at 210 s). After the draw the fault ticks continue: CH=0 at 270 s, CS=10.0 at 275 s.
# So the order decides what the boiler holds during a draw in a fault: fault first keeps CS=10/CH=0, draw first keeps the stale control CS (T5).
def s_t5b(exe):
    return run(exe, PRE + ["fault 1", "run 130000", "mark draw", "dhw 1", "run 250000", "mark drawend", "dhw 0", "run 340000", "mark end"])


def check_t5b(tc, r):
    draw, drawend, end = r.mark("draw"), r.mark("drawend"), r.mark("end")
    tc.assertTrue(r.tx(110000, 125000, "CS=10") and r.tx(110000, 125000, "CH=0"), "setup: the fault stop was sent before the draw\n" + r.dump(100000, 130000))
    mm = r.tx(draw, drawend, "MM=100")
    tc.assertTrue(mm, "T5b as found: the draw sends MM=100 although the fault is on\n" + r.dump(draw, drawend))
    sends = cs(r, draw, drawend)
    tc.assertGreaterEqual(len(sends), 3, "T5b as found: the keepalive re-sends CS during the draw: %r\n" % sends + r.dump(draw, drawend))
    tc.assertEqual(sorted(set(v for _, v in sends)), [10.0], "T5b as found: only CS=10.0 reaches the boiler during the draw: %r" % sends)
    tc.assertEqual(sorted(set(b - a for (a, _), (b, _) in zip(sends, sends[1:]))), [31000], "T5b as found: 31 s apart (the keepalive age): %r" % sends)
    tc.assertEqual(vals(r, draw, drawend, "CH="), [], "T5b as found: no CH= during the draw: the CH=0 already sent stays")
    after_ch = r.tx(drawend, end, "CH=0")
    tc.assertTrue(after_ch and after_ch[0][0] - drawend <= 31000, "T5b as found: the fault tick resumes after the draw (CH=0 at +20 s): %r" % after_ch)


# T6 (AC6): OpenTherm loss against a fault. PINS TODAY, NOT A DECISION: as found on origin/dev 58763b1e3, pending Q-FAULTOTLOSS1.
# fault, link lost for 60 s, link back: the hand-back (CS=0, CH=1, MM=T) goes out about 30 s into the silence; CS=10 and CH=0 return
# within one control interval of the link's return.
def s_t6(exe):
    return run(exe, PRE + ["fault 1", "run 160000", "mark down", "link 0", "run 220000", "mark up", "link 1", "run 300000", "mark end"])


def check_t6(tc, r):
    down, up, end = r.mark("down"), r.mark("up"), r.mark("end")
    cs0 = [t for t, v in cs(r, down, up) if v == 0.0]
    tc.assertTrue(cs0, "T6 as found: CS=0 (hand-back) during the silence\n" + r.dump(down, up))
    tc.assertTrue(25000 <= cs0[0] - down <= 40000, "T6 as found: the hand-back about 30 s into the silence: at +%d ms" % (cs0[0] - down))
    tc.assertTrue(r.tx(down, up, "CH=1") and r.tx(down, up, "MM=T"), "T6 as found: CH=1 and MM=T with the hand-back\n" + r.dump(down, up))
    back_cs = [t for t, v in cs(r, up, end) if v == 10.0]
    tc.assertTrue(back_cs and back_cs[0] - up <= 31000, "T6 as found: CS=10 within one interval of the link's return: %r\n" % back_cs + r.dump(up, end))
    back_ch = r.tx(up, end, "CH=0")
    tc.assertTrue(back_ch and back_ch[0][0] - up <= 31000, "T6 as found: CH=0 within one interval of the link's return: %r" % back_ch)


# T7 (AC7): CS keepalive in a fault (PIC board). PINS TODAY, NOT A DECISION: as found on origin/dev 58763b1e3, pending Q-FAULTKA1b.
# A fault of 10 minutes (from 100 s) on a PIC board, at a control interval of 30 s and of 300 s. The fault bit is read only in the control
# tick, so the first CS=10 goes out at the first tick after the fault; until then the keepalive re-sends the stale control CS.
# As found at the default interval (30 s, SATtypes.h:549): the fault is seen within one interval, first CS=10 at 120 s (20 s after the fault), every gap exactly 30 s (the tick itself; the keepalive never fires, its age is 31 s).
# As found, interval 300: first CS=10 at 360 s (260 s after the fault), the stale CS=29.3 re-sent in between, then every gap exactly 31 s
# (eleven sends up to 700 s): the keepalive. The wire is never silent for more than 31 s in either case.
def s_t7(exe, interval):
    # interval None: the product default (SATtypes.h:549, 30 s; settable 10 to 300 s, settingStuff.ino:1278): the harness does not change it
    return run(exe, (["interval %d" % interval] if interval else []) + PRE + ["fault 1", "run 700000", "mark end"])


def check_t7(tc, r, interval):
    if interval is None:
        import re
        default = int(re.search(r"iControlInterval\s*=\s*(\d+)", B.rd(B.FW / "SATtypes.h")).group(1))
        tc.assertEqual(default, 30, "T7: the control interval default in src is 30 s")
        interval = default
    end = r.mark("end")
    sends = [t for t, v in cs(r, 100000, end) if v == 10.0]
    tc.assertTrue(sends, "T7 interval %d: no CS=10 at all in the fault\n" % interval + r.dump(100000, 200000, 30))
    tc.assertLessEqual(sends[0] - 100000, interval * 1000 + 1000,
                       "T7 as found: first CS=10 at the first control tick after the fault: +%d ms at interval %d s" % (sends[0] - 100000, interval))
    any_cs = [t for t, v in cs(r, 100000, end)]
    tc.assertGreaterEqual(len(any_cs), 2, "T7 interval %d: fewer than two CS= sends in the fault: %r" % (interval, any_cs))
    tc.assertLessEqual(max(b - a for a, b in zip(any_cs, any_cs[1:])), 31200, "T7 as found: the wire is never silent for more than 31 s: %r" % any_cs)
    gaps = [b - a for a, b in zip(sends, sends[1:])]
    tc.assertTrue(gaps, "T7 interval %d: fewer than two CS=10 sends: %r" % (interval, sends))
    tc.assertLessEqual(max(gaps), 31200, "T7 as found: longest gap between CS=10 sends %d ms at interval %d s; %r" % (max(gaps), interval, gaps))
    tc.assertEqual(sorted(set(gaps)), [30000 if interval == 30 else 31000],
                   "T7 as found: every gap between CS=10 sends is the tick (30 s) or the keepalive age (31 s): %r" % gaps)


# T8 (AC8): frost guard against the fault stop (safety case). PINS TODAY, NOT A DECISION: as found on origin/dev 58763b1e3, pending Q-FAULTFROST1.
# SAT in control, no thermostat, room 5 C, boiler fault: CS=10 and CH=0 go out, the frost guard stays off (SAT counts as the owner).
def s_t8(exe):
    return run(exe, ["outside 12", "extroom 5", "run 100000", "fault 1", "run 400000", "froststate", "mark end"])


def check_t8(tc, r):
    end = r.mark("end")
    fr = r.kind("FROST")
    tc.assertTrue(fr and "active=0" in fr[-1][1], "T8 as found: the frost guard is not active during the fault: %r" % fr)
    tc.assertEqual([v for _, v in cs(r, 130000, end) if v != 10.0], [], "T8 as found: only CS=10 during the fault, no CS=30: %r" % cs(r, 130000, end))
    tc.assertTrue(r.tx(130000, end, "CH=0"), "T8 as found: CH=0 during the fault")
    tc.assertEqual(r.tx(130000, end, "CH=1"), [], "T8 as found: no CH=1 (no frost guard send) during the fault")


# T9 (AC9): resume mode after an OpenTherm loss. PINS TODAY, NOT A DECISION: as found on origin/dev 58763b1e3, pending Q-HANDBACK7.
# PWM, link lost at 100 s, link back at 190 s: SAT resumes in continuous, and re-enters PWM by the normal switch rule.
# As found: MODE 2 (PWM) at 0.01 s, MODE 0 (the hand-back) at 129.5 s, MODE 1 (continuous) at 190.01 s, 10 ms after the link returned,
# MODE 2 again at 400.01 s (210 s after the return). The saved PWM flag stays 1 through the loss, goes to 0 at 190.02 s (the resume)
# and back to 1 at 400.02 s.
# The saved PWM flag goes to 0 at the RESUME (190.02 s, 10 ms after the link returned), not at the hand-back (129.5 s): during the whole loss it stays 1.
def s_t9(exe):
    return run(exe, PRE + ["link 0", "run 190000", "mark back", "link 1", "run 500000", "mark end", "saves"])


def check_t9(tc, r):
    back = r.mark("back")
    m = modes(r)
    tc.assertEqual([x for _, x in m], [2, 0, 1, 2],
                   "T9 as found: PWM, off at the hand-back, continuous at the return, PWM again by the normal rule: %r\n" % m
                   + r.dump(back - 60000, back + 60000, 40))
    tc.assertTrue(25000 <= m[1][0] - 100000 <= 40000, "T9 as found: the hand-back about 30 s into the silence: %r" % m)
    tc.assertTrue(0 <= m[2][0] - back <= 1000, "T9 as found: continuous within 1 s of the link's return (10 ms as found): %r" % m)
    tc.assertTrue(100000 <= m[3][0] - back <= 400000, "T9 as found: PWM again 100 to 400 s after the return (210 s as found): %r" % m)
    tc.assertEqual([t for t, x in phases(r) if t > back and x == "ON"], [m[3][0]], "T9 as found: the one PWM ON edge after the return is the re-entry: %r" % phases(r))
    sv = saves(r)
    tc.assertEqual([v for v, _ in sv], [1, 0, 1], "T9 as found: PWM flag saved 1, 0 at the resume, 1 at the re-entry: %r" % sv)
    tc.assertTrue(0 <= sv[1][1] - back <= 1000, "T9 as found: the flag goes to 0 at the resume, not at the hand-back: %r" % sv)


# ---- wiring: one real test and one mutant test per behaviour ---------------------------------------------------------------------------
SCEN = {  # key -> (scenario, check, [mutant keys], extra args)
    "t4_only_status_bit0_stops": (s_t4, check_t4, ["t4_diag", "t4_asf"], ()),
    "t5_draw_first_then_fault_stale_cs_on_the_wire": (s_t5, check_t5, ["t5"], ()),
    "t5b_fault_first_then_draw_keeps_the_stop": (s_t5b, check_t5b, ["t5"], ()),
    "t6_hand_back_then_stop_on_return": (s_t6, check_t6, ["t6"], ()),
    "t7_cs_in_fault_default_interval_30": (s_t7, check_t7, ["t7_own"], (None,)),
    "t7_cs_in_fault_interval_300": (s_t7, check_t7, ["t7", "t7_own"], (300,)),
    "t8_frost_guard_off_in_fault": (s_t8, check_t8, ["t8"], ()),
    "t9_resume_in_continuous_after_loss": (s_t9, check_t9, ["t9"], ()),
}


class RealCodePinsTodayNotADecision(unittest.TestCase):
    """Each pin on the real source of origin/dev: green as found."""


class MutantsGoRed(unittest.TestCase):
    """The same pin on a mutant of the real source (the change a later answer would make): red, so the pin tests the behaviour."""


def _mk_real(key):
    def t(self):
        sc, ck, _, extra = SCEN[key]
        ck(self, sc(real(), *extra), *extra)
    t.__doc__ = "%s: pins today, not a decision" % key
    return t


def _mk_mut(key, mkey):
    def t(self):
        sc, ck, _, extra = SCEN[key]
        r = sc(mutant(mkey), *extra)
        with self.assertRaises(AssertionError, msg="%s stayed green on mutant %s" % (key, mkey)) as cm:
            ck(self, r, *extra)
        print("    red because: " + str(cm.exception).splitlines()[0][:170])
    t.__doc__ = "%s on mutant %s: red" % (key, mkey)
    return t


for _k, (_sc, _ck, _mks, _ex) in SCEN.items():
    setattr(RealCodePinsTodayNotADecision, "test_%s_pins_today_not_a_decision" % _k, _mk_real(_k))
    for _m in _mks:
        setattr(MutantsGoRed, "test_%s_mutant_%s_is_red__pins_today_not_a_decision" % (_k, _m), _mk_mut(_k, _m))


if __name__ == "__main__":
    unittest.main()
