#!/usr/bin/env python3
"""TASK-3945 (GH 709): SAT option A on a PIC gateway where the setpoint does not reach the boiler.

Sergeant D chose option A (register entry 708; Robert 2026-12-29; entries 5 and 230 are amended for this one case): on a PIC gateway
where SAT's control setpoint did not reach the boiler before (the TASK-3601 delivery watch fired: no MsgID 1 frame to or from the
boiler for 120 s while SAT held CH=1 and CS 8 C or more), the PWM pause (OFF phase) sends CH=0 with the calculated setpoint instead
of CS=10. The stop at a boiler fault stays CS=10 and CH=0 (entry 606). Everywhere else the pause stays CS=10 and CH=0 (entries 5, 230).

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a
stub clock, a water model for the boiler) with the driver of tests/test_sat_loop_integration.py. Added here by text patch, never in
src/: the driver commands `gateway`, `csframe` (a MsgID 1 write with its answer on the bus: the real satOnBoilerCsFrame(), and the CS the PIC
holds as the setpoint the boiler reports), `fault` (slave status bit 0), `osp` (overshoot protection) and `sat` (the switch: the real
satDisable() at off), an EDGE event with the requested setpoint and the two delivery flags, a BSTAT and a MISM event per change of the
boiler status and of the setpoint warning, and `csnd` and `seen` in the snapshot.

TASK-3979: the frost guard goes off or on in the middle of such a pause (class FrostEdge). SAT then sends its values at once, not at its next
tick (satFrostSatEdge()), so that send must follow the same rule. The driver also gets `extroom`, `target`, `coeff`, `iface` (0: no command
interface, which ends in the safety stop) and `probe` (the state that decides what the edge sends).

Only what SAT sends differs in such a pause. Its own values keep the 10 of a pause, as with the frost guard (ADR-381), so the next ON phase
and the boiler status are as on every other gateway.

RED AND GREEN. OTGW_SAT_INO points at another SATcontrol.ino, e.g. `git show 3f6dcf95f:src/OTGW-firmware/SATcontrol.ino`. On that old
code five of the six tests of class PwmPauseOptionA are red (10.0 on the wire, 31.8 calculated). The sixth, no false setpoint warning,
and class Unchanged hold on the old code too: they pin what must NOT change, and class Mutants shows which checks go red on the defect
they are for. For class FrostEdge the old code is f30a40938: a guard that goes off in a pause sends 10.0 there, 35.4 is calculated.
NOT COVERED: the PIC bus itself (the wire commands SAT queues are what is checked), a real boiler, the web UI.
Run: python tests/test_sat_pwm_pause_cs_3945.py
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402

SAT_INO = Path(os.environ.get("OTGW_SAT_INO", B.FW / "SATcontrol.ino"))
_TMP = tempfile.TemporaryDirectory()
_CACHE = {}
_RUNS = {}


def patch(text, old, new):
    assert text.count(old) == 1, "driver anchor must occur exactly once, found %d: %r" % (text.count(old), old)
    return text.replace(old, new)


def driver():
    d = L.driver_with_burn()
    # a boiler fault: slave status bit 0
    d = patch(d, "  OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0);\n",
              "  OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0) | (g_fault ? 0x01 : 0);\n")
    d = patch(d, "static bool g_muteTr = false;", "static bool g_fault = false;\nstatic bool g_muteTr = false;")
    # the requested setpoint and the delivery flags of the tick that made a PWM phase edge; the boiler status at each change
    d = patch(d, '    if (ph != pp) { pp = ph; ev("PWMPHASE", "%s", ph < 0 ? "none" : (ph ? "ON" : "OFF")); }\n',
              '    if (ph != pp) { pp = ph; ev("PWMPHASE", "%s", ph < 0 ? "none" : (ph ? "ON" : "OFF"));\n'
              '      ev("EDGE", "%s req=%.3f final=%.3f csnd=%d seen=%d", ph < 0 ? "none" : (ph ? "ON" : "OFF"), _sat_requestedSetpoint, '
              'state.sat.fFinalSetpoint, (int)state.sat.bCsNotDelivered, (int)state.sat.bCsNotDeliveredSeen); }\n'
              '    static int bs = -1; if ((int)state.sat.eBoilerStatus != bs) { bs = (int)state.sat.eBoilerStatus; ev("BSTAT", "%d", bs); }\n'
              '    static int mm = -1; if ((int)state.sat.bSetpointMismatch != mm) { mm = (int)state.sat.bSetpointMismatch; ev("MISM", "%d", mm); }\n')
    # TASK-3979: an external room sensor that repeats its value, as in tests/test_sat_frost_flow_handback_3336.py
    d = patch(d, "static bool g_fault = false;", "static bool g_fault = false;\nstatic float g_extRoom = NAN;")
    d = patch(d, "  g_sent[0] = 0;\n  handleCommandQueue();\n",
              '  if (!isnan(g_extRoom)) { char b[16]; snprintf(b, sizeof b, "%.2f", g_extRoom); satHandleExternalTemp(b); }\n'
              "  g_sent[0] = 0;\n  handleCommandQueue();\n")
    # the snapshot also reports the delivery watch and its latch
    d = patch(d, ' curveOnly=%d pidI=%.3f pidOut=%.3f curve=%.3f",', ' curveOnly=%d pidI=%.3f pidOut=%.3f curve=%.3f csnd=%d seen=%d",')
    d = patch(d, "(int)satPidCurveOnlyActive(), state.sat.fPidI, state.sat.fPidOutput, state.sat.fHeatingCurveValue);",
              "(int)satPidCurveOnlyActive(), state.sat.fPidI, state.sat.fPidOutput, state.sat.fHeatingCurveValue, "
              "(int)state.sat.bCsNotDelivered, (int)state.sat.bCsNotDeliveredSeen);")
    return patch(d, "    else return 2;",
                 '    else if (!strcmp(cmd, "gateway")) { const bool on = atoi(a) != 0; state.otBus.bGatewayModeKnown = on; state.otBus.bGatewayMode = on; state.otBus.bPSmode = false; }\n'
                 '    else if (!strcmp(cmd, "csframe")) { satOnBoilerCsFrame(); OTcurrentSystemState.TSet = bo.cs; }\n'
                 '    else if (!strcmp(cmd, "fault")) g_fault = atoi(a) != 0;\n'
                 '    else if (!strcmp(cmd, "osp")) settings.sat.bOvershootProtection = atoi(a) != 0;\n'
                 '    else if (!strcmp(cmd, "sat")) { settings.sat.bEnabled = atoi(a) != 0; if (!settings.sat.bEnabled) satDisable(); }\n'
                 '    else if (!strcmp(cmd, "extroom")) { settings.sat.bUseExternalTemp = true; g_extRoom = (float)atof(a); }\n'
                 '    else if (!strcmp(cmd, "target")) settings.sat.fTargetTemp = (float)atof(a);\n'
                 '    else if (!strcmp(cmd, "coeff")) settings.sat.fHeatingCurveCoeff = (float)atof(a);\n'
                 '    else if (!strcmp(cmd, "iface")) g_noInterface = atoi(a) == 0;\n'
                 '    else if (!strcmp(cmd, "probe")) ev("PROBE", "%s guard=%d noheat=%d cold=%d band=%d pwm=%d pwmOn=%d seen=%d trip=%d bActive=%d req=%.3f final=%.1f", a,\n'
                 '      (int)state.sat.bFrostGuardActive, (int)state.sat.bNoHeatAsked, (int)state.sat.bHeatingOff, (int)_sat_tolBandOff,\n'
                 '      (int)(state.sat.eControlMode == SAT_MODE_PWM), (int)state.sat.bPwmFlameRequested, (int)state.sat.bCsNotDeliveredSeen,\n'
                 '      (int)state.sat.bSafetyTripped, (int)state.sat.bActive, _sat_requestedSetpoint, state.sat.fFinalSetpoint);\n'
                 "    else return 2;")


INTERFACE_OLD = "static bool hasOTCommandInterface() { return true; }"
INTERFACE_NEW = "static bool g_noInterface = false;\nstatic bool hasOTCommandInterface() { return !g_noInterface; }"

SEND = "      satSendCS(fminf(fmaxf(pidOutput, SAT_MIN_SETPOINT), maxSetpoint));"
# One defect per number, for class Mutants: (the start of the source line, the same line with the defect).
MUTANTS = {
    1: ("      satSendCS(10.0f);   // TASK-1370, TASK-1924: called every tick",
        "      satSendCS(_sat_requestedSetpoint);   // the boiler-fault stop sends the calculated setpoint"),
    2: ("  if (restore) state.sat.bCsNotDeliveredSeen = false;", "  state.sat.bCsNotDeliveredSeen = false;   // every hand-back clears the mark"),
    3: ("  if (state.sat.bCsNotDeliveredSeen && state.sat.bLastSentValid && state.sat.fFinalSetpoint > 0.0f) return state.sat.fLastSentCS;",
        "  ;   // the setpoint warning compares the bus with the 10 SAT keeps for itself"),
    4: (SEND, SEND + "\n      state.sat.fFinalSetpoint = _sat_lastControlCS = pidOutput;   // SAT's own values take the setpoint of the pause"),
    5: ("      satSendCH(0);   // before the CS", "      ;   // the setpoint of the pause goes out before CH=0"),
    8: ("    satSendCH(0);   // TASK-3979: before the CS", "    ;   // the frost edge sends the calculated setpoint before CH=0"),
}
EDGE = "  if (satOptionAPause(_sat_requestedSetpoint)) {"
RESTORE = "  const bool restore = !satIsEnabled() || state.sat.bSafetyTripped;"
# Defects in a line that cannot stand in an if/else of its own: (the line, the same line that reads g_mutant itself).
INLINE = {
    # 6: the frost edge sends the last CS= that went out; 7: it sends the calculated setpoint in every state without a request
    EDGE: "  if (g_mutant == 6 && state.sat.bCsNotDeliveredSeen) { satSendCS(satAskedCS()); satSendCH(0); return; }\n"
          "  if (g_mutant == 7 ? state.sat.bCsNotDeliveredSeen && !satFrostLifts() : satOptionAPause(_sat_requestedSetpoint)) {",
    # 9: a safety stop keeps the mark
    RESTORE: "  const bool restore = !satIsEnabled() || (state.sat.bSafetyTripped && g_mutant != 9);",
}


def with_mutants(src):
    """SATcontrol.ino with every defect behind a switch: SAT_MUTANT=<n> in the environment picks one, 0 or absent none. One compile for all."""
    for n, (start, new) in MUTANTS.items():
        assert src.count(start) == 1, "mutant line must occur exactly once, found %d: %r" % (src.count(start), start)
        old = next(l for l in src.split("\n") if l.startswith(start))      # the whole line, with the rest of its comment
        src = patch(src, old, "  if (g_mutant == %d) {\n%s\n  } else {\n%s\n  }" % (n, new, old))
    for old, new in INLINE.items():
        src = patch(src, old, new)
    return 'static const int g_mutant = getenv("SAT_MUTANT") ? atoi(getenv("SAT_MUTANT")) : 0;\n' + src


def exe(mutants=False):
    """The program with SATcontrol.ino as it is, or with the switchable defects of with_mutants()."""
    if mutants in _CACHE:
        return _CACHE[mutants]
    src = B.rd(SAT_INO)
    d = Path(_TMP.name) / ("mutants" if mutants else "base")
    d.mkdir()
    cpp = B.assemble(driver=driver(), overrides={"SATcontrol.ino": with_mutants(src) if mutants else src})
    (d / "t.cpp").write_text(patch(cpp, INTERFACE_OLD, INTERFACE_NEW), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for %s:\n%s" % (d.name, out[-3000:]))
    _CACHE[mutants] = (d / "t.exe", 0)
    return _CACHE[mutants]


def run(program, script):
    """One simulated run of (exe, mutant number); the same program and script give the same events, so they run once."""
    key = (program, tuple(script))
    if key not in _RUNS:
        _RUNS[key] = L.Run(program[0], script, env={"SAT_MUTANT": str(program[1])})
    return _RUNS[key]


def frames(start, end, step=30000):
    """A thermostat that sends MsgID 1 every 30 s from start to end (`run` is an absolute time since the start of the run)."""
    out = []
    for t in range(start, end + 1, step):
        out += ["run %d" % t, "csframe"]
    return out


def edges(r, kind):
    """(time, fields) of every PWM phase edge of one kind (ON, OFF)."""
    return [(t, dict(p.split("=") for p in x.split()[1:])) for t, x in r.kind("EDGE") if x.split()[0] == kind]


def first_pause(tc, r, after=0):
    """The first OFF edge that follows an ON edge."""
    on = [t for t, _ in edges(r, "ON") if t >= after]
    tc.assertTrue(on, "no PWM ON phase after %d ms" % after)
    off = [(t, e) for t, e in edges(r, "OFF") if t > on[0]]
    tc.assertTrue(off, "no PWM pause after the ON phase at %d ms" % on[0])
    return off[0]


# The common start: a PIC in gateway mode without any MsgID 1 frame. PWM starts, the watch fires in the first ON phase, which ends at about
# 960 s of simulated time; that pause ends after its off time.
SILENT = ["gateway 1", "run 2400000"]


def check_pause_is_calculated(tc, r, t_off, e):
    """The pause that starts at t_off carries the calculated setpoint on the wire, with CH=0, and never a 10."""
    req = float(e["req"])
    tc.assertGreater(req, 15.0, "setup: the calculated setpoint is not above the 10 C minimum: %r" % e)
    cs = r.tx(t_off, t_off + 10000, "CS=")
    tc.assertTrue(cs, "no CS= on the wire at the pause at %d ms:\n%s" % (t_off, r.dump(t_off - 2000, t_off + 12000, 30)))
    tc.assertAlmostEqual(float(cs[0][1][3:]), req, delta=0.15, msg="the pause at %d ms sent %s, the calculated setpoint is %.3f" % (t_off, cs[0][1], req))
    on = [t for t, _ in edges(r, "ON") if t > t_off]
    end = on[0] if on else t_off + 300000
    tc.assertEqual(r.tx(t_off, end, "CS=10.0"), [], "the pause still sent CS=10.0")
    first = [x for t, x in r.tx(t_off, t_off + 10000) if x[:3] in ("CS=", "CH=")][:1]
    tc.assertEqual(first, ["CH=0"], "the pause at %d ms does not start with CH=0" % t_off)
    tc.assertEqual(r.tx(t_off, end, "CH=1"), [], "CH=1 inside the pause")


def check_fault_in_on_phase(tc, exe_):
    r = run(exe_, ["gateway 1", "run 600000", "snap before", "mark fault", "fault 1", "run 660000", "fault 0"])
    b, _ = r.snap("before")
    tc.assertEqual((b["pwmOn"], b["csnd"]), ("1", "1"), "setup: no ON phase with an undelivered setpoint before the fault: %r" % b)
    check_fault_stop(tc, r, r.mark("fault"))


def check_fault_in_pause(tc, exe_):
    r = run(exe_, ["gateway 1", "run 1000000", "snap before", "mark fault", "fault 1", "run 1060000", "fault 0"])
    b, _ = r.snap("before")
    tc.assertEqual((b["mode"], b["pwmOn"], b["lastCH"]), ("2", "0", "0"), "setup: no PWM pause before the fault: %r" % b)
    f = r.mark("fault")
    tc.assertEqual(r.tx(f, f + 60000, "CH=1"), [], "the boiler-fault stop sent CH=1")
    last = [x for t, x in r.tx(0, f + 60000, "CS=")][-1]
    tc.assertEqual(last, "CS=10.0", "the last setpoint of the boiler-fault stop is not 10")


def check_fault_stop(tc, r, f):
    cs = r.tx(f + 1500, f + 60000, "CS=")
    tc.assertTrue(cs, "no CS= in the boiler-fault stop:\n" + r.dump(f, f + 60000, 30))
    late = r.tx(f + 31000, f + 60000, "CS=") or cs[-1:]
    tc.assertEqual({x for t, x in late}, {"CS=10.0"}, "the boiler-fault stop did not hold CS=10.0: %r" % cs)
    tc.assertTrue(r.tx(f, f + 32000, "CH=0"), "the boiler-fault stop did not send CH=0")
    tc.assertEqual(r.tx(f + 31000, f + 60000, "CH=1"), [], "the boiler-fault stop sent CH=1")


def check_first_pause(tc, exe_):
    r = run(exe_, SILENT)
    check_pause_is_calculated(tc, r, *first_pause(tc, r))


# A flow temperature that stays away for 90 s in the ON phase: SAT hands the boiler back and takes it again by itself (ADR-333, ADR-338). From
# the hand-back on MsgID 1 arrives every 30 s, so the watch cannot fire a second time: what the next pause does rests on the latch alone.
HANDBACK = ["gateway 1", "run 540000", "snap before", "mute25 1"] + frames(560000, 620000) + ["snap during", "mute25 0"] + frames(650000, 2400000) + ["snap after"]


def check_latch_survives_handback(tc, exe_):
    r = run(exe_, HANDBACK)
    b, _ = r.snap("before")
    tc.assertEqual((b["pwmOn"], b["csnd"]), ("1", "1"), "setup: no ON phase with an undelivered setpoint before the flow loss: %r" % b)
    d, t_during = r.snap("during")
    tc.assertEqual(d["bActive"], "0", "setup: SAT did not hand the boiler back: %r" % d)
    a, t_after = r.snap("after")
    tc.assertEqual((a["bActive"], a["csnd"]), ("1", "0"), "setup: SAT is not back, or the setpoint still does not arrive: %r" % a)
    tc.assertEqual(r.tx(t_during, t_after, "CS=10.0"), [], "a pause after the hand-back sent CS=10.0 again: the gateway forgot that its setpoint did not arrive before")
    t_off, e = first_pause(tc, r, t_during)
    check_pause_is_calculated(tc, r, t_off, e)


def check_on_phase_starts_on_its_own_request(tc, exe_):
    """Without overshoot protection the ON phase keeps the setpoint of its first tick. It must be the request of that tick, not the setpoint
    the pause sent one tick earlier. The outside temperature drops 5 s before the ON tick, so the two differ."""
    head = ["osp 0", "gateway 1"]
    r = run(exe_, head + ["run 2400000"])
    t_off, _ = first_pause(tc, r)
    on = [t for t, _ in edges(r, "ON") if t > t_off]
    tc.assertTrue(on, "setup: no second ON phase")
    r = run(exe_, head + ["run %d" % (on[0] - 5000), "snap pause", "outside 0", "run %d" % (on[0] + 5000)])
    p, _ = r.snap("pause")
    tc.assertEqual((p["pwmOn"], p["seen"]), ("0", "1"), "setup: not in a pause of a gateway with an undelivered setpoint: %r" % p)
    t, e = edges(r, "ON")[-1]
    tc.assertEqual(t, on[0], "setup: the ON tick moved")
    tc.assertGreater(float(e["req"]), float(p["lastCS"]) + 1.0, "setup: the request did not change between the pause and the ON tick")
    tc.assertAlmostEqual(float(e["final"]), float(e["req"]), places=2, msg="the ON phase started on the setpoint of the pause (%s)" % p["lastCS"])


def boiler_status(name):
    """The number of a SATBoilerStatus in SATtypes.h: the enum counts up from SAT_BS_OFF = 0."""
    body = B.rd(B.FW / "SATtypes.h").split("enum SATBoilerStatus : uint8_t {", 1)[1].split("};", 1)[0]
    names = [n.strip() for n in body.split(",") if n.strip()]
    assert names[0] == "SAT_BS_OFF = 0" and not any("=" in n for n in names[1:]), names
    return names.index(name)


def check_pause_is_no_demand_in_the_boiler_status(tc, exe_):
    # cold water comes back 40 s into the pause: the boiler at 24 C stands below the calculated setpoint for the rest of it
    r = run(exe_, ["gateway 1", "run 1000000", "cool 24", "run 1800000"])
    t_off, _ = first_pause(tc, r)
    tc.assertLess(t_off, 1000000, "setup: the pause did not start before the cold water")
    on = [t for t, _ in edges(r, "ON") if t > t_off]
    tc.assertTrue(on, "setup: no second ON phase")
    # the flow falls below the calculated setpoint inside this pause, else the check says nothing
    low = [x for t, x in r.kind("F25", t_off, on[0]) if float(x) < float(edges(r, "OFF")[0][1]["req"]) - 1.0]
    tc.assertTrue(low, "setup: the flow never fell below the calculated setpoint in the pause")
    demand = {boiler_status(n): n for n in ("SAT_BS_STALLED_IGNITION", "SAT_BS_WAITING_FLAME", "SAT_BS_ANTI_CYCLING")}
    # from the second tick of the pause on: the status is computed at the start of a tick, before that tick sends CH=0
    seen = [(t, demand[int(x)]) for t, x in r.kind("BSTAT", t_off + 31000, on[0]) if int(x) in demand]
    tc.assertEqual(seen, [], "the boiler status says that SAT waits for a flame in a pause with CH=0")


# MsgID 1 is back from 600 s on, before the first pause: the watch says "delivered" there, the mark stays.
BACK = ["gateway 1", "run 540000"] + frames(600000, 2400000)


def check_no_false_setpoint_warning(tc, exe_):
    """The boiler gets and reports the setpoint of the pause: no warning that it differs from what SAT asks."""
    r = run(exe_, BACK)
    t_off, e = first_pause(tc, r)
    on = [t for t, _ in edges(r, "ON") if t > t_off]
    tc.assertTrue(on and on[0] - t_off > 200000, "setup: no pause that is long enough for a warning")
    tc.assertEqual(r.kind("MISM", 0, t_off)[-1][1], "0", "setup: a setpoint warning before the pause")
    tc.assertEqual(r.kind("MISM", t_off, on[0]), [], "a setpoint warning in a pause in which the boiler got what SAT sent")


# TASK-3979: a cold house with a target of 5 C. The room is above that target, so the tolerance band keeps CH off, and at 5.9 C the frost guard is on.
# PWM stays in its pause and the request is above the cold setpoint from 1140 s to 1200 s; from 1260 s on it is below, the cold cutoff. The
# control ticks are at 1140, 1170, 1200, 1230, 1260 and 1290 s: each edge below falls between two of them, so no tick can hide what it sent.
COLD_HOUSE = ["run 1000000", "outside -10", "coeff 2.5", "target 5", "extroom 5.9"]


def probe(r, tag):
    rest = [x.split(" ", 1)[1] for _, x in r.kind("PROBE") if x.startswith(tag + " ")]
    return dict(p.split("=") for p in rest[-1].split())


def check_edge(tc, exe_, head, t, room, state, want):
    """The room goes to `room` at t ms: the guard goes on or off. state: what must hold just before. want(before): the CS= and CH= of the edge, in order."""
    r = run(exe_, head + ["run %d" % t, "probe before", "mark edge", "extroom %s" % room, "run %d" % (t + 14000), "probe after"])
    b, a = probe(r, "before"), probe(r, "after")
    tc.assertEqual({k: b[k] for k in state}, state, "setup: %r" % b)
    tc.assertEqual({b["guard"], a["guard"]}, {"0", "1"}, "setup: the guard did not change: %r %r" % (b, a))
    tc.assertEqual(b["final"], "10.0", "setup: SAT's own setpoint is not the 10 of a stop: %r" % b)
    sent = [x for _, x in r.tx(r.mark("edge")) if x[:3] in ("CS=", "CH=")]
    tc.assertEqual(sent, want(b), "sent when the guard went %s: %r" % ("on" if a["guard"] == "1" else "off", b))


PAUSE = {"noheat": "1", "cold": "0", "band": "1", "pwm": "1", "pwmOn": "0", "seen": "1"}
CUTOFF = {"noheat": "1", "cold": "1", "seen": "1"}


def check_guard_off_in_a_pause(tc, exe_):
    def want(b):
        tc.assertGreater(abs(float(b["req"]) - 30.0), 3.0, "setup: the calculated setpoint is too close to the 30 of the guard: %r" % b)
        return ["CH=0", "CS=%.1f" % float(b["req"])]
    check_edge(tc, exe_, ["gateway 1"] + COLD_HOUSE, 1150000, "7.1", dict(PAUSE, guard="1"), want)


def check_guard_on_in_a_pause(tc, exe_):
    # the pause sends the calculated setpoint with CH=0; the guard asks for 30, not for that setpoint (ADR-381)
    check_edge(tc, exe_, ["gateway 1"] + COLD_HOUSE + ["run 1150000", "extroom 7.1"], 1175000, "5.9", dict(PAUSE, guard="0"), lambda b: ["CS=30.0", "CH=1"])


def check_guard_off_in_a_cold_cutoff(tc, exe_):
    check_edge(tc, exe_, ["gateway 1"] + COLD_HOUSE, 1265000, "7.1", dict(CUTOFF, guard="1"), lambda b: ["CS=10.0", "CH=0"])


def check_guard_off_without_the_mark(tc, exe_):
    check_edge(tc, exe_, COLD_HOUSE, 1150000, "7.1", dict(PAUSE, guard="1", seen="0"), lambda b: ["CS=10.0", "CH=0"])


def check_safety_stop_clears_the_mark(tc, exe_):
    # no command interface for five control ticks: SAT stops until it is switched on again
    r = run(exe_, ["gateway 1", "run 400000", "probe on", "iface 0", "run 700000", "probe stop"])
    on, stop = probe(r, "on"), probe(r, "stop")
    tc.assertEqual((on["seen"], on["trip"], on["bActive"]), ("1", "0", "1"), "setup: no marked gateway before the stop: %r" % on)
    tc.assertEqual((stop["trip"], stop["bActive"]), ("1", "0"), "setup: no safety stop: %r" % stop)
    tc.assertEqual(stop["seen"], "0", "the mark is still there after a safety stop")


class PwmPauseOptionA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def test_pwm_pause_sends_calculated_setpoint_when_not_delivered(self):
        # AC1: PIC in gateway mode, MsgID 1 missing: the watch fires during the ON phase, the pause sends CH=0 with the calculated setpoint
        check_first_pause(self, self.exe)

    def test_every_later_pause_too_when_msgid_1_is_back(self):
        r = run(self.exe, BACK)
        t_off, e = first_pause(self, r)
        self.assertEqual(e["csnd"], "0", "setup: the watch still says that the setpoint does not arrive")
        check_pause_is_calculated(self, r, t_off, e)
        offs = [(t, f) for t, f in edges(r, "OFF") if t > t_off]
        self.assertTrue(offs, "setup: no second pause")
        check_pause_is_calculated(self, r, *offs[0])

    def test_the_mark_survives_a_hand_back_that_sat_resumes_from(self):
        check_latch_survives_handback(self, self.exe)

    def test_switching_sat_off_clears_the_mark(self):
        r = run(self.exe, ["gateway 1", "run 400000", "snap on", "sat 0", "run 405000", "snap off", "sat 1"] + frames(410000, 500000) + ["snap again"])
        self.assertEqual(r.snap("on")[0]["seen"], "1", "setup: the watch did not fire")
        self.assertEqual((r.snap("off")[0]["bActive"], r.snap("off")[0]["seen"]), ("0", "0"))
        self.assertEqual((r.snap("again")[0]["bActive"], r.snap("again")[0]["seen"]), ("1", "0"))

    def test_a_safety_stop_clears_the_mark(self):   # TASK-3979 AC2
        check_safety_stop_clears_the_mark(self, self.exe)

    def test_the_on_phase_after_the_pause_starts_on_its_own_request(self):
        check_on_phase_starts_on_its_own_request(self, self.exe)

    def test_no_false_setpoint_warning_in_the_pause(self):
        check_no_false_setpoint_warning(self, self.exe)


class FrostEdge(unittest.TestCase):
    """TASK-3979 AC1. Red on f30a40938: the first one. The others hold there too: they pin what must not change."""

    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def test_guard_off_in_a_pause_sends_ch0_and_then_the_calculated_setpoint(self):
        check_guard_off_in_a_pause(self, self.exe)

    def test_guard_on_in_a_pause_sends_30(self):
        check_guard_on_in_a_pause(self, self.exe)

    def test_guard_off_in_a_cold_cutoff_sends_10(self):
        check_guard_off_in_a_cold_cutoff(self, self.exe)

    def test_guard_off_in_a_pause_without_the_mark_sends_10(self):
        check_guard_off_without_the_mark(self, self.exe)


class Unchanged(unittest.TestCase):
    """AC2: green on the old code and on the fix."""

    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def test_boiler_fault_stop_in_the_on_phase_stays_cs10_ch0(self):
        check_fault_in_on_phase(self, self.exe)

    def test_boiler_fault_stop_in_a_pause_stays_cs10_ch0(self):
        check_fault_in_pause(self, self.exe)

    def test_the_pause_is_no_demand_in_the_boiler_status(self):
        check_pause_is_no_demand_in_the_boiler_status(self, self.exe)

    def test_cold_cutoff_stays_cs10_ch0(self):
        # 25 C outside: the request falls to the cold setpoint and SAT switches heating off, on a gateway that is marked. Option A is only the PWM pause.
        r = run(self.exe, ["gateway 1", "run 1000000", "outside 25", "run 1100000", "mark cold", "run 1200000", "snap end"])
        e, _ = r.snap("end")
        self.assertLess(float(e["pidOut"]), 28.2, "setup: the request is above the cold setpoint of radiators")
        self.assertEqual((e["lastCS"], e["lastCH"]), ("10.0", "0"))
        self.assertEqual({x for t, x in r.tx(r.mark("cold"), 10 ** 12, "CS=")}, {"CS=10.0"})

    def test_pause_stays_cs10_without_an_undelivered_setpoint(self):
        cases = {
            "gateway mode not known": ["run 1000000"],
            "gateway with MsgID 1 every 30 s": ["gateway 1"] + frames(30000, 1000000) + ["run 1000000"],
        }
        for name, script in cases.items():
            with self.subTest(name):
                r = run(self.exe, script)
                t_off, e = first_pause(self, r)
                self.assertEqual(e["seen"], "0", "%s: the latch was set: %r" % (name, e))
                self.assertEqual([x for t, x in r.tx(t_off, t_off + 35000, "CS=")][:1], ["CS=10.0"], name)
                self.assertTrue(r.tx(t_off, t_off + 10000, "CH=0"), "%s: no CH=0 with the pause" % name)


@unittest.skipIf("OTGW_SAT_INO" in os.environ, "the mutants are made from the SATcontrol.ino of this tree")
class Mutants(unittest.TestCase):
    """Each check goes red on the defect it is for, and is green in the same program with the defect switched off."""

    CHECKS = [(1, check_fault_in_on_phase), (1, check_fault_in_pause), (2, check_latch_survives_handback),
              (3, check_no_false_setpoint_warning), (4, check_on_phase_starts_on_its_own_request),
              (4, check_pause_is_no_demand_in_the_boiler_status), (5, check_first_pause),
              (6, check_guard_off_in_a_pause), (6, check_guard_on_in_a_pause), (6, check_guard_off_in_a_cold_cutoff),
              (7, check_guard_off_in_a_cold_cutoff), (8, check_guard_off_in_a_pause), (9, check_safety_stop_clears_the_mark)]

    def test_each_defect_turns_its_check_red(self):
        program, _ = exe(mutants=True)
        for n, check in self.CHECKS:
            with self.subTest(mutant=n, check=check.__name__):
                check(self, (program, 0))
                with self.assertRaises(AssertionError) as cm:
                    check(self, (program, n))
                self.assertNotIn("setup:", str(cm.exception), "red for the wrong reason")


if __name__ == "__main__":
    unittest.main(verbosity=2)
