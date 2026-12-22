#!/usr/bin/env python3
"""TASK-1412.18.1 (1412.18 AC2): ONE host program runs the real SAT control loop, the real PIC command queue and the real boiler-frame feed
hooks together, on a stub clock, with sensor loss and recovery.

REAL CODE (compiled from src/, nothing re-implemented):
  - SATcontrol.ino, SATcycles.ino, SATpid.ino WHOLE (all of satControlLoop() -> satControlLoopRun() with its 148 callees: boot/restart gate,
    OT-link gate, PID, heating curve, PWM schedule and ON/OFF phases, flood and MI=500, command senders and cache, ownership rule), with
    Arduino-style auto prototypes generated for them (tests/sat_loop_build.py);
  - the component type headers and the OTGWState / OTGWSettings aggregates (SATtypes.h, OTBustypes.h, SATboilerFeed.h, ...);
  - safeTimers.h (the firmware's own DUE()/timer implementation, driven by the stub millis());
  - the PIC command queue of OTGW-Core.ino (addCommandToQueue, handleCommandQueue, checkCommandResponse, the PM chain, the ownership
    refusal) and satBlocksExternalCommand() of OTGW-firmware.h;
  - the processOT() text for a boiler frame: the B-frame head (iBoilerLastSeenMs stamp), the MsgID 3 -> satNoteSlaveConfig() branch, the
    PM-chain acknowledgement line, and the MsgID 25/28 feed hook (satFeedNote).
STUBBED (tests/sat_loop_stubs.h, tests/sat_loop_stubs/, QUEUE_STUBS in tests/sat_loop_build.py; each says what it does not model):
  Arduino core/millis (a stub clock), FreeRTOS critical sections, JsonEmit/REST, MQTT publish (counted only), SATble/SATweather/SATpressure
  (not compiled; weather = a fixed outside temperature refreshed every pass), LittleFS (every open fails: the PID/state load finds nothing,
  so every run boots "not valid" and starts with the restart hand-back), settings persistence, the OT support map (two flags), the
  PR=E board return sensor (absent), the diagnostic recorder, OT-Direct (the PIC transport is the one exercised), the PIC UART (sendPICSerial
  records the line; the PIC echoes it 25 ms later).
BOILER MODEL (tests/sat_loop_driver.inc): thermostat polls of MsgID 25/28/0/17/3/24 as B frames through the real hooks, the PIC answering SAT's
  PM= commands with the matching frame 300 ms later, and a first-order water model (burner with a minimum output, hysteresis cut-off, minimum
  off time). The constants are a plausible combi boiler, not a measurement; the dynamics are a model, so absolute times are the model's.
LIMITS: SATble/SATweather/SATpressure/SATmqttPublish are not compiled; the OT-Direct ring (ADR-242) and OT-Direct transport are not exercised
  (scenario 4 covers the PIC queue only); the OT value store of processOT() (print_*) is replaced by direct writes to OTcurrentSystemState;
  the one-frame delay of delayedOTdata is not run; the alternative-slot detection (satPm25NoteFrame) is not fed, so SAT's own PM=25 poll
  never fires (the start-up flood's PM=25 does); no DHW draw, no fault flag, no real wall-clock time. It proves the real loop, queue and
  feed together under the model; it does not prove the physical boiler (that stays a bench item).

Mutants: each scenario has a mutant, a text edit of an in-memory COPY of the real source (src/ is never written); the scenario assertions
must fail on it and pass on the real source.

Run: python tests/test_sat_loop_integration.py
"""
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402

_CACHE = {}
_TMP = tempfile.TemporaryDirectory()


def driver_with_burn():
    """The shared driver plus one command, `burn`: the burner is lit at the start of the run with CH on (a boiler that was already burning
    when SAT came on). Added here by text patch; the shared driver file is not edited."""
    d = B.rd(HERE / "sat_loop_driver.inc")
    old = "    else return 2;"
    assert d.count(old) == 1
    d = d.replace(old, '    else if (!strcmp(cmd, "burn")) { bo.flame = true; bo.ch = true; bo.cs = 60.0f; bo.flameChangeMs = g_ms; statusFrame(); }\n' + old)
    # TASK-3151.2: LittleFS is not mounted here, so the saved PWM flag (/sat_pwm_state.json) cannot be written. The environment variable
    # SAT_PWMFLAG=1 stands in for "PWM was enabled before the restart": it sets the flag cache that satLoadPwmEnabled() reads, before initSAT().
    assert d.count("  initSAT();\n") == 1
    return d.replace("  initSAT();\n", '  if (getenv("SAT_PWMFLAG")) _sat_pwmSavedFlag = 1;   // see the restore scenario\n  initSAT();\n')


def driver_with_tuner():
    """driver_with_burn() plus the self-tune commands. Only for build() below: `clock` needs the declarations of with_tuner_environment().
    Other test files build their own program from driver_with_burn(), so nothing that needs that environment may go in there."""
    d = driver_with_burn()
    old = "    else return 2;"
    assert d.count(old) == 1
    # TASK-3483 AC14: `target` sets the room target, `sun` hands an external sun elevation to the REAL satHandleSunElevation() (valid for 1 h),
    # `coeff` the curve coefficient, `clock` starts the wall clock of with_tuner_environment() at a Unix time; `tune` reports what the self-tune
    # holds: the newest hour of the window, the last decision, and why hours did not count (excl = reason number:hours).
    return d.replace(old, """    else if (!strcmp(cmd, "target")) settings.sat.fTargetTemp = (float)v;
    else if (!strcmp(cmd, "coeff")) settings.sat.fHeatingCurveCoeff = (float)v;
    else if (!strcmp(cmd, "clock")) { g_wallBase = (time_t)atoll(a); g_wallBaseMs = g_ms; }
    else if (!strcmp(cmd, "sun")) satHandleSunElevation(a);
    else if (!strcmp(cmd, "tune")) {
      const int w = _sat_tune.winDays; char ex[160] = "-"; int k = 0;
      for (int i = 0; i < SATT_COUNT; i++) if (_sat_tune.exclHours[i]) k += snprintf(ex + k, sizeof ex - k, "%d:%u,", i, (unsigned)_sat_tune.exclHours[i]);
      ev("TUNE", "running=%d hours=%d clean=%d shape=%.3f dec=%d reason=%s excl=%s", (int)_sat_tuneRunning, w, w ? (int)_sat_tune.winClean[w - 1] : 0, w ? _sat_tune.winShape[w - 1] : -1.0f,
         (int)_sat_tune.lastDecision, _sat_tune.lastReason, ex);
    }
""" + old)


def with_tuner_environment(cpp):
    """TASK-3483 AC14: two edits of the assembled program's ENVIRONMENT; no SAT source line changes.
    1. time() as the SAT sources call it: after the `clock` command it is that Unix time plus the elapsed stub milliseconds, before it the host
       clock as always. The real satTuneLocalHourOfStart() still derives the part of the day from it.
    2. the updateSetting() stub also records the name and value it receives (EV SETTING). It still changes nothing."""
    old = "static void updateSetting(const char*, const char*) {}"
    assert cpp.count(old) == 1
    cpp = cpp.replace(old, 'static void ev(const char* kind, const char* fmt, ...);\n'
                           'static void updateSetting(const char* k, const char* v) { ev("SETTING", "%s %s", k, v); }')
    old = "\n// ===== SATcontrol.ino =====\n"
    assert cpp.count(old) == 1
    return cpp.replace(old, """
static time_t g_wallBase = 0; static uint32_t g_wallBaseMs = 0;
static time_t harnessTime(time_t* t) { return g_wallBase ? g_wallBase + (time_t)((g_ms - g_wallBaseMs) / 1000u) : ::time(t); }
#define time(t) harnessTime(t)
""" + old)


def build(name="base", overrides=None):
    """Compile one variant (cached). Returns the exe path; a compile error raises RuntimeError (never a silent skip)."""
    if name in _CACHE:
        return _CACHE[name]
    d = Path(_TMP.name) / name
    d.mkdir()
    (d / "t.cpp").write_text(with_tuner_environment(B.assemble(driver=driver_with_tuner(), overrides=overrides)), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for variant %s:\n%s" % (name, out[-3000:]))
    _CACHE[name] = d / "t.exe"
    return _CACHE[name]


def mutant(file, old, new):
    """overrides dict for assemble(): the real source with exactly one occurrence of `old` replaced."""
    src = B.rd(B.FW / file)
    assert src.count(old) == 1, "mutant target must occur exactly once in %s, found %d: %r" % (file, src.count(old), old)
    return {file: src.replace(old, new)}


class Run:
    def __init__(self, exe, script, env=None):
        out = subprocess.run([str(exe)], input="\n".join(script) + "\n", capture_output=True, text=True, check=True,
                             env=dict(os.environ, **env) if env else None).stdout
        self.ev = []
        for l in out.splitlines():
            m = re.match(r"EV (\d+) (\w+) ?(.*)", l)
            if m:
                self.ev.append((int(m.group(1)), m.group(2), m.group(3)))

    def tx(self, a=0, b=10 ** 12, prefix=""):
        return [(t, x) for t, k, x in self.ev if k == "TX" and a <= t < b and x.startswith(prefix)]

    def kind(self, kind, a=0, b=10 ** 12):
        return [(t, x) for t, k, x in self.ev if k == kind and a <= t < b]

    def snap(self, tag):
        for t, k, x in self.ev:
            if k == "STATE" and x.startswith(tag + " "):
                return dict(p.split("=") for p in x.split()[1:]), t
        raise AssertionError("no snapshot %s" % tag)

    def mark(self, tag):
        for t, k, x in self.ev:
            if k == "MARK" and x == tag:
                return t
        raise AssertionError("no mark %s" % tag)

    def dump(self, a=0, b=10 ** 12, limit=60):
        return "\n".join("  %d %s %s" % e for e in self.ev if a <= e[0] < b and e[1] != "PIC_ECHO")[:limit * 60]


# ---- scenario 1: steady low load -> PWM, ON and OFF phases and their CS on the wire -------------------------------------------------
S1 = ["run 2400000", "snap end"]


def check_s1(tc, r):
    modes = r.kind("MODE")
    tc.assertIn("2", [x for _, x in modes], "PWM (mode 2) was never reached:\n" + r.dump(limit=25))
    phases = [(t, x) for t, x in r.kind("PWMPHASE")]
    ons = [t for t, x in phases if x == "ON"]
    offs = [t for t, x in phases if x == "OFF"]
    tc.assertTrue(ons, "no PWM ON phase\n" + r.dump(limit=25))
    first_on = ons[0]
    off_after = [t for t in offs if t > first_on]
    tc.assertTrue(off_after, "the PWM ON phase never ended (no ON->OFF transition); phases=%r" % phases)
    t_off = off_after[0]
    # the CS of the ON phase reached the wire through the real queue: heating setpoints above the 10 C release value, CH=1 present
    on_cs = [float(x[3:]) for t, x in r.tx(first_on, t_off, "CS=")]
    tc.assertTrue(on_cs and max(on_cs) > 20.0, "no ON-phase CS on the wire: %r" % on_cs)
    tc.assertTrue(r.tx(first_on, t_off + 1, "CH=1"), "no CH=1 during the ON phase")
    # the OFF phase: CS=10.0 and CH=0 on the wire
    tc.assertTrue(r.tx(t_off - 1000, t_off + 35000, "CS=10.0"), "OFF phase CS=10.0 never on the wire after %d" % t_off)
    tc.assertTrue(r.tx(t_off - 1000, t_off + 65000, "CH=0"), "OFF phase CH=0 never on the wire after %d" % t_off)
    # and a later ON start (the cycle repeats)
    tc.assertTrue([t for t in ons if t > t_off], "no second ON phase after the first OFF phase")


# ---- scenario 2: MsgID 25 lost -------------------------------------------------------------------------------------------------------
# The scenario starts at 540 s: the PWM ON phase that SAT opened at 60 s is still running there (it ends at 660 s). Since the
# underheat exit is thermo-nova's (entry 448, TASK-3008: flow 3.0 C under the request for 180 s after 180 s of flame) the
# 60 s rule no longer flips this run to continuous at 150 s, so the old start at 700 s now falls in an OFF phase.
S2_T = 540000


def s2_script(gap_s):
    return ["run %d" % S2_T, "snap before", "mute25 1", "run %d" % (S2_T + gap_s * 1000 - 1000), "snap during", "mute25 0", "run %d" % (S2_T + gap_s * 1000 + 120000), "snap after"]


def cont_cs(r):
    """The continuous setpoint SAT sends before PWM is entered (last CS= before the mode change)."""
    t_pwm = r.kind("MODE")[-1][0] if len(r.kind("MODE")) > 1 else 10 ** 9
    return [float(x[3:]) for t, x in r.tx(60000, t_pwm, "CS=")][-1]


def check_s2_loss(tc, r):
    """Entries 471 (point 2) and 472 (Q-471a = A), ADR-333: a flow temperature without a valid sample for 60 s hands the boiler back once
    (CS=0, CH=1, MM=T) and SAT sends nothing until the flow is fresh again; it replaces the keep-control rule of entries 218 and 241
    (PWM idle, the continuous setpoint) that this scenario used to pin. Entries 622, 624 and 626 (ADR-338): from PWM the hand-back pauses PWM
    (mode stays PWM, SAT inactive) and the first fresh pass continues the paused PWM after its off time (the OFF phase holds CS=10, CH=0);
    the resume path itself is pinned in tests/test_sat_flow_resume_3036.py."""
    b, _ = r.snap("before")
    tc.assertEqual((b["mode"], b["idle"], b["pwmOn"]), ("2", "0", "1"), "not in a running PWM ON phase before the loss: %r" % b)
    zero = [(t, x) for t, x in r.tx(S2_T, S2_T + 90000, "CS=") if float(x[3:]) == 0.0]
    tc.assertEqual(len(zero), 1, "expected exactly one hand-back CS=0 during the 90 s loss: %r" % zero)
    tc.assertTrue(S2_T + 55000 <= zero[0][0] <= S2_T + 70000, "hand-back at %d ms, not near 60 s after the last flow sample" % zero[0][0])
    tc.assertTrue(r.tx(zero[0][0], zero[0][0] + 5000, "CH=1"), "no CH=1 with the hand-back")
    tc.assertTrue(r.tx(zero[0][0], zero[0][0] + 5000, "MM=T"), "no MM=T with the hand-back")
    d, _ = r.snap("during")
    tc.assertEqual((d["mode"], d["bActive"]), ("2", "0"), "PWM was not paused (mode kept, SAT inactive) after the hand-back: %r" % d)
    own = [(t, x) for t, x in r.tx(zero[0][0] + 1000, S2_T + 90000, "CS=")]
    tc.assertEqual(own, [], "SAT sent CS= of its own during the flow loss: %r" % own)
    a, _ = r.snap("after")
    tc.assertEqual((a["mode"], a["bActive"]), ("2", "1"), "SAT did not take control back in PWM after the flow temperature came back: %r" % a)
    tc.assertTrue(r.tx(S2_T + 90000, 10 ** 12, "CS="), "no SAT setpoint after the flow came back")


def check_s2_short(tc, r):
    d, _ = r.snap("during")
    tc.assertEqual((d["idle"], d["pwmOn"], d["mode"]), ("0", "1", "2"), "a 50 s MsgID 25 gap idled PWM (validity window is 60 s): %r" % d)
    cs = [float(x[3:]) for t, x in r.tx(S2_T, S2_T + 52000, "CS=")]
    tc.assertTrue(cs and all(v > 30.0 for v in cs), "CS on the wire during a 50 s gap left the ON-phase values: %r" % cs)


# ---- scenario 3: return temperature lost -> flood and MI=500 --------------------------------------------------------------------------
S3A = ["ret28unknown 1", "run 700000", "snap end"]
S3B = ["run 100000", "mark ret_ok", "cool 28", "run 160000", "mark retlost", "muteret 1", "run 720000", "snap before", "cool 28", "run 800000", "snap end"]


def check_s3a(tc, r):
    fl = [t for t, x in r.kind("FLOOD") if x == "1"]
    tc.assertTrue(fl, "no start-up flood although MsgID 28 is Unknown-DataID:\n" + r.dump(limit=30))
    t0 = fl[0]
    pm = r.tx(t0, t0 + 20000, "PM=25")
    tc.assertGreaterEqual(len(pm), 8, "flood PM=25 count in 20 s: %d" % len(pm))
    tc.assertTrue(len(r.tx(t0, t0 + 20000, "CS=")) >= 8, "flood CS= count too low")
    tc.assertTrue(r.tx(0, 10 ** 9, "MI=500"), "MI=500 never sent for a boiler without a return temperature")


def check_s3b(tc, r):
    ok = r.mark("ret_ok")
    pre = [t for t, x in r.kind("FLOOD", ok, ok + 70000) if x == "1"]
    tc.assertFalse(pre, "control: a flood ran while the return temperature was valid")
    lost = r.mark("retlost")
    # the second `cool` is after the return was lost for > 5 minutes
    tc.assertTrue(r.snap("before")[1] - lost > 300000)
    fl = [t for t, x in r.kind("FLOOD", lost + 300000) if x == "1"]
    tc.assertTrue(fl, "no flood on the ignition after the return temperature was lost for > 5 minutes:\n" + r.dump(lost + 300000, lost + 600000, 40))
    tc.assertTrue(r.tx(fl[0], fl[0] + 20000, "PM=25"), "flood without PM=25")
    tc.assertTrue(r.tx(0, 10 ** 9, "MI=500"), "MI=500 not sent after 5 minutes without a return temperature")


# ---- scenario 4: queue full: a refused CS= is not cached as delivered and is retried --------------------------------------------------
# Entry 385: a heating start now runs in PWM and leaves it at about 120 s, which moves the CS inside this window. The case is about the queue
# (a refused CS is not cached and is retried with the same value), not the mode, so SAT comes on while the burner already burns: that is
# no heating start (the rule tests/test_sat_pwm_first_start.py pins as (g)) and the run stays in continuous, as before entry 385.
S4 = (["burn", "flow 31", "run 100000", "snap old", "outside 0", "echomute 1"] +
      [x for k in range(1, 31) for x in ("fill 20", "run %d" % (100000 + 2000 * k))] +     # the queue is topped up every 2 s for 60 s
      ["snap full", "echomute 0", "run 330000", "snap drained"])


def check_s4(tc, r):
    old, _ = r.snap("old")
    old_cs = float(old["lastCS"])
    dropped = [float(x.split()[0][3:]) for t, x in r.kind("ENQ", 100000, 160500) if x.startswith("CS=") and x.endswith("Dropped")]
    changed = [v for v in dropped if abs(v - old_cs) > 0.05]
    tc.assertTrue(changed, "no refused CS= with a NEW value while the queue was full (refused values %r): %s" % (sorted(set(dropped)), r.dump(100000, 160500, 30)))
    full, _ = r.snap("full")
    tc.assertAlmostEqual(float(full["lastCS"]), old_cs, 1, "a refused CS= was cached as delivered: last-sent CS %s (was %.1f)" % (full["lastCS"], old_cs))
    new = [float(x[3:]) for t, x in r.tx(160500, 330000, "CS=") if abs(float(x[3:]) - old_cs) > 0.05]
    tc.assertTrue(new, "the refused CS= was not retried after the queue drained: " + r.dump(160500, 330000, 40))
    # the retry carries what SAT wants now: the LAST refused value (the CS still moves inside the 60 s full window since the start
    # comes after the entry 388 boot silence; the first refused value can be an earlier step of that move)
    tc.assertAlmostEqual(new[0], changed[-1], 1, "the retry carried %.1f, the last refused value was %.1f" % (new[0], changed[-1]))


def check_ownership(tc, r):
    u = r.kind("USER")
    tc.assertTrue(u and u[0][1] == "CS=40.0 Dropped", "a user CS= was accepted while SAT controls: %r" % u)
    s, _ = r.snap("own")
    tc.assertEqual(s["extRefused"], "1")


# ---- scenario 5: OT link lost -> one hand-back, then nothing ------------------------------------------------------------------------------
S5 = ["run 200000", "mark linkdown", "link 0", "run 500000", "snap lost", "mark linkup", "link 1", "run 600000", "snap back"]


def check_s5(tc, r):
    a, b = r.mark("linkdown"), r.mark("linkup")
    sent = [x for t, x in r.tx(a, b)]
    tc.assertEqual(sent.count("CS=0"), 1, "hand-back CS=0 count %d in the loss window: %r" % (sent.count("CS=0"), sent[:20]))
    tc.assertEqual(sent.count("CH=1"), 1, "hand-back CH=1 count %d: %r" % (sent.count("CH=1"), sent[:20]))
    tc.assertEqual(sent.count("MM=T"), 1, "hand-back MM=T count %d: %r" % (sent.count("MM=T"), sent[:20]))
    # after the hand-back (30 s of silence + pass) nothing of SAT reaches the wire until a boiler reply returns
    t_hb = r.tx(a, b, "CS=0")[0][0]
    tc.assertEqual([x for t, x in r.tx(t_hb + 2000, b)], [], "SAT sent more after the hand-back: %r" % r.tx(t_hb + 2000, b)[:10])
    s, _ = r.snap("lost")
    tc.assertEqual(s["otLost"], "1")
    tc.assertTrue(r.tx(b, 10 ** 9, "CS="), "SAT did not resume after the boiler replied again")


# ---- scenario 6: PWM ON suppression follows the latest flow (TASK-1990, Sergeant D entry 383) --------------------------------------
HOLD_MS = 20000      # fModSupDelay default (SATtypes.h)
OFFSET = 1.0         # fModSupOffset default (entry 347)


def check_s6(tc, r):
    """In every PWM ON phase, after the 20 s hold and outside the start-up flood, each CS= on the wire is the latest MsgID 25 flow fed to
    SAT minus fModSupOffset (rounded to 0.1), as thermo-nova heating_control.py:435-441; no 2 minute average (entry 383)."""
    phases = r.kind("PWMPHASE")
    flood = r.kind("FLOOD")
    flows = [(t, float(x)) for t, x in r.kind("F25")]

    def flood_on(t):
        st = [x for tt, x in flood if tt <= t]
        return bool(st) and st[-1] == "1"

    def flows_before(t):
        return [v for tt, v in flows if tt <= t][-2:]

    checked, bad = 0, []
    for i, (t_on, x) in enumerate(phases):
        if x != "ON":
            continue
        t_end = next((t for t, y in phases[i + 1:] if y != "ON"), None)
        if t_end is None:
            continue
        for t, cmd in r.tx(t_on + HOLD_MS + 3000, t_end, "CS="):
            if flood_on(t):
                continue
            cs = float(cmd[3:])
            fl = flows_before(t)
            if not fl or cs <= 10.05:
                continue
            checked += 1
            if not any(abs(cs - round(f - OFFSET, 1)) <= 0.15 for f in fl):
                bad.append((t, cs, fl))
    tc.assertGreaterEqual(checked, 5, "too few suppression CS= in PWM ON phases to judge: %d" % checked)
    tc.assertEqual(bad, [], "CS= in PWM ON not equal to the latest flow - %.1f: %r" % (OFFSET, bad[:6]))


# ---- scenario 7: no SAT command in the first 60 s after a boot (TASK-1866/1874, Sergeant D entry 388) -------------------------------
S7 = ["run 120000", "snap end"]
BOOT_SILENCE_MS = 60000
SAT_CMDS = ("CS=", "CH=", "MM=", "TC=", "SH=", "MI=", "SW=", "TP=")   # SAT's own commands; the boot PM= chain of initSAT() is the gateway's


def check_s7(tc, r):
    early = [(t, x) for t, x in r.tx(0, BOOT_SILENCE_MS) if x.startswith(SAT_CMDS)]
    tc.assertEqual(early, [], "SAT command(s) in the first 60 s after the boot (entry 388): %r" % early[:8])
    late = [(t, x) for t, x in r.tx(BOOT_SILENCE_MS, BOOT_SILENCE_MS + 5000) if x.startswith("CS=")]
    tc.assertTrue(late, "SAT did not take over within 5 s after the 60 s boot silence")
    # the not-valid hand-back is queued in the same pass as SAT's takeover: on the wire only SAT's own values appear,
    # no release frame (CS=0, MM=T) is left between the silence and the takeover
    after = [x for t, x in r.tx(BOOT_SILENCE_MS, BOOT_SILENCE_MS + 5000) if x.startswith(SAT_CMDS)]
    # MM=T is also SAT's own value in a PWM ON phase at the maximum duty (TASK-1581, SATcontrol.ino satSendMM), which a cold
    # PWM-first start reaches at once (TASK-1942, entries 385/389): it is a release only before SAT's first own CS
    first_cs = next((i for i, x in enumerate(after) if x.startswith("CS=") and float(x[3:]) > 10.05), len(after))
    release = [x for x in after if x in ("CS=0", "CS=0.0")] + [x for x in after[:first_cs] if x == "MM=T"]
    tc.assertEqual(release, [], "a hand-back frame reached the wire right after the silence: %r" % after)
    tc.assertTrue(all(float(x[3:]) > 10.05 for x in after if x.startswith("CS=")), "a CS after the silence is not SAT's setpoint: %r" % after)
    pwm_early = [t for t, x in r.kind("MODE", 0, BOOT_SILENCE_MS) if x == "2"]
    tc.assertEqual(pwm_early, [], "PWM entered during the boot silence (d3's PWM-first start comes after it)")


# ---- scenario 8: curve only until the first room temperature, marked as such (TASK-1866, entries 115 and 388 option B) ---------------
S8 = ["mutetr 1", "run 180000", "snap curve", "mutetr 0", "run 260000", "snap room"]


def check_s8(tc, r):
    c, _ = r.snap("curve")
    tc.assertEqual(c["curveOnly"], "1", "no room temperature yet, but pid_curve_only is not set: %r" % c)
    tc.assertAlmostEqual(float(c["pidOut"]), float(c["curve"]), places=2, msg="curve-only output is not the heating curve: %r" % c)
    w, _ = r.snap("room")
    tc.assertEqual(w["curveOnly"], "0", "a room temperature arrived, but pid_curve_only stays set: %r" % w)


class SharedDriver(unittest.TestCase):
    def test_the_shared_driver_needs_no_tuner_environment(self):
        """Twelve other files compile driver_with_burn() without with_tuner_environment(); on 2026-12-22 they all stopped compiling."""
        self.assertNotIn("g_wallBase", driver_with_burn())
        self.assertIn("g_wallBase", driver_with_tuner())


# ---- scenario 9: the control loop feeds the curve shape to the self-tune (TASK-3483 AC14, ADR-319/320) -------------------------------
# Tuner hour 1 holds the 60 s boot silence and does not count (not_sat); hour 2 is the counted one. The sun value is refreshed every 30 minutes
# because an external one is valid for 1 h. The target is 21, not the reference 20, so the target term of the shape is not zero.
S9_TARGET, S9_OUTSIDE = 21.0, 8.0
S9 = (["target %g" % S9_TARGET, "room 20.5", "outside %g" % S9_OUTSIDE] +
      [x for k in range(1, 5) for x in ("sun -5", "run %d" % (1800000 * k))] + ["sun -5", "run 7260000", "tune"])


def s9_counted_hour(tc, r):
    """The control: the tuner ran and one hour counted. True with and without the shape feed. Returns the fields of the TUNE line."""
    ev = r.kind("TUNE")
    tc.assertEqual(len(ev), 1, "no TUNE line")
    f = dict(p.split("=") for p in ev[0][1].split())
    tc.assertEqual((f["running"], f["hours"], f["clean"]), ("1", "1", "1"), "not exactly one counted tuner hour: %r" % f)
    return f


def check_s9(tc, r):
    f = s9_counted_hour(tc, r)
    diff = S9_OUTSIDE - 20.0
    want = 4.0 * (S9_TARGET - 20.0) + 0.03 * diff * diff - 0.4 * diff   # the unscaled heating curve (thermo-nova heating_curve.py:70-72)
    tc.assertAlmostEqual(float(f["shape"]), want, delta=0.01, msg="the shape the tuner stored with the counted hour is not the curve shape: %r" % f)


# ---- scenario 10: one real decision with the sized step (TASK-3483 AC14) ---------------------------------------------------------------
# 13 tuner hours: hour 1 (boot silence) does not count, hours 2-13 are the 12 counted hours the decision needs (SAT_CT_MIN_HOURS). The wall
# clock starts at 17:00 UTC (TZ=UTC0 for the program), so their midpoints lie in the evening and the night (SAT_CT_MIN_PARTS 2).
# Coefficient 1.0, outside -20 and a room error of 0.115 C put the sized step (0.16) well between SAT_CT_STEP_MIN and SAT_CT_STEP_CAP. A milder
# day would hit the cap. The error stays just outside the 0.1 C deadband, so the integral stays 0 and every hour has the same offset.
S10_TARGET, S10_ROOM, S10_OUTSIDE, S10_COEFF = 21.0, 20.885, -20.0, 1.0
S10_ENV = {"TZ": "UTC0"}
STEP_MIN, STEP_CAP, DAMP = 0.05, 0.20, 0.8        # SATcurveTune.h:76-78
S10 = (["clock 1800032400",                       # 2027-01-15 17:00:00 UTC
        "target %g" % S10_TARGET, "room %g" % S10_ROOM, "outside %g" % S10_OUTSIDE, "coeff %g" % S10_COEFF] +
       [x for k in range(1, 27) for x in ("sun -5", "run %d" % (1800000 * k))] + ["sun -5", "run 46860000", "tune"])


def s10_sized_coeff():
    """The new coefficient from the source formulas (line numbers at c0e1f5017), from the scenario inputs only, nothing read from the run."""
    diff = S10_OUTSIDE - 20.0
    shape = 4.0 * (S10_TARGET - 20.0) + 0.03 * diff * diff - 0.4 * diff              # satCurveShape(), SATcontrol.ino:1002-1008
    curve = round(27.2 + S10_COEFF / 4.0 * shape, 1)                                  # satCalcHeatingCurve(), SATcontrol.ino:1010-1031, radiators
    kp = round(2.0 * curve / 3.0, 6)                                                  # SATpid.ino:267, SAT_PID_KP_FACTOR 2 (SATtypes.h:500)
    praw = round(curve + round(kp * round(S10_TARGET - S10_ROOM, 3), 3), 1)           # satPidOutput(), SATpid.ino:466; I = D = 0
    offset = praw - curve                                                             # ti.signal, SATcontrol.ino:9384; the same every hour, so E
    step = min(max(DAMP * abs(offset) / (shape * 0.25), STEP_MIN), STEP_CAP)          # satTuneDecideClock(), SATcontrol.ino:7412-7415
    return math.floor((S10_COEFF + step) * 100.0 + 0.5) / 100.0                       # SATcontrol.ino:7416


def s10_decision(tc, r):
    """The control, true with and without the shape feed: exactly one raise, on the clock path, handed to updateSetting() when hour 13 closed.
    Returns the coefficient the tuner wrote."""
    ev = r.kind("TUNE")
    tc.assertEqual(len(ev), 1, "no TUNE line")
    f = dict(p.split("=") for p in ev[0][1].split())
    tc.assertEqual((f["running"], f["dec"], f["reason"]), ("1", "1", "phases_agree"), "no raise on the clock path: %r" % f)
    sets = [(t, x.split()[1]) for t, x in r.kind("SETTING") if x.split()[0] == "SATcoefficient"]
    tc.assertEqual(len(sets), 1, "not exactly one coefficient write: %r %r" % (sets, f))
    tc.assertTrue(13 * 3600000 <= sets[0][0] <= 13 * 3600000 + 60000, "the write is not at the close of tuner hour 13: %r" % sets)
    return float(sets[0][1])


def check_s10(tc, r):
    got, want = s10_decision(tc, r), s10_sized_coeff()
    tc.assertGreater(want - S10_COEFF, STEP_MIN + 0.05, "scenario: the sized step is too close to the minimum step")
    tc.assertLess(want - S10_COEFF, STEP_CAP - 0.02, "scenario: the sized step is too close to the cap")
    tc.assertAlmostEqual(got, want, delta=0.001, msg="the tuner step %+.2f is not the sized step %+.2f" % (got - S10_COEFF, want - S10_COEFF))


class SatLoopIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = build("base")

    def test_s1_steady_low_load_pwm(self):
        check_s1(self, Run(self.exe, S1))

    def test_s1_pwm_reached_when_boiler_reports_low_off_not_allowed(self):
        # TASK-2000, entries 392/393: the same boiler with MsgID 3 HB bit 4 = 1 (master low-off not allowed, as the Vitodens 100-W
        # of indigo_light reports) still gets PWM, with its ON and OFF phases on the wire (was: never PWM, entry 213)
        check_s1(self, Run(self.exe, ["lowoff 1"] + S1))

    def test_s6_pwm_on_suppression_follows_the_latest_flow(self):
        check_s6(self, Run(self.exe, S1))

    def test_s7_no_sat_command_in_the_first_60_s_after_boot(self):
        check_s7(self, Run(self.exe, S7))

    def test_s8_curve_only_until_the_first_room_temperature_is_marked(self):
        check_s8(self, Run(self.exe, S8))

    def test_s1_jittered_loop_period(self):
        # loop period 10 ms + a seeded 0-40 ms jitter (average ~30 ms); the real DUE() timers must still produce the same behaviour
        check_s1(self, Run(self.exe, ["seed 7", "jitter 40"] + S1))

    def test_s2_flow_lost_90s_hands_back_once_and_resumes(self):
        check_s2_loss(self, Run(self.exe, s2_script(90)))

    def test_s2_flow_gap_50s_does_not_idle(self):
        check_s2_short(self, Run(self.exe, s2_script(50)))

    def test_s3a_unknown_dataid_on_return_floods_and_sends_mi(self):
        check_s3a(self, Run(self.exe, S3A))

    def test_s3b_return_lost_over_5_minutes_floods_on_next_ignition(self):
        check_s3b(self, Run(self.exe, S3B))

    def test_s4_queue_full_refused_cs_not_cached_and_retried(self):
        check_s4(self, Run(self.exe, S4))

    def test_s4_user_cs_refused_while_sat_controls(self):
        check_ownership(self, Run(self.exe, ["run 100000", "user CS=40.0", "snap own"]))

    def test_s5_ot_link_lost_one_handback(self):
        check_s5(self, Run(self.exe, S5))

    def test_s9_curve_shape_reaches_the_self_tune(self):
        """TASK-3483 AC14: satControlLoopRun() itself fills ti.shape, and the real tuner stores it with the counted hour (winShape), the value
        satTuneDecideClock() divides by 4 to size the step. Mutant m9 is the same run without the glue line.
        The smaller case: it points at the feed itself when s10 (the step that follows from it) is red. Limits: see s10."""
        check_s9(self, Run(self.exe, S9))

    def test_s10_tuner_step_is_the_sized_step(self):
        """TASK-3483 AC14: 13 simulated hours through the real satControlLoopRun(), its ti.shape glue and the real tuner end in one decision, and
        the coefficient handed to updateSetting() is the sized step (0.8 x E / (shape / 4), here +0.16), not SAT_CT_STEP_MIN (0.05). Mutant
        m10 deletes the glue line: the same decision is taken, with the step +0.05.
        Harness only: time() follows the stub clock and updateSetting() is a recorder (with_tuner_environment()).
        NOT proven here: that the settings path stores and applies the new coefficient (the recorder changes nothing); that the target is the
        effective one (no PV boost runs, so it equals the set target); a changing room or outside temperature; the step cap; a real boiler."""
        r = Run(self.exe, S10, env=S10_ENV)
        check_s10(self, r)
        print("\nREAL s10: %r | %r | expected %.2f" % (r.kind("SETTING"), r.kind("TUNE"), s10_sized_coeff()))


class RestoreSavedPwmFlag(unittest.TestCase):
    """TASK-3151.2, ADR-305 rule 7 (entries 518 step 3b, 121, 462): a restart with the saved PWM flag is a plain restore, as thermo-nova
    pwm.restore() (pwm.py:111-115, climate.py:169-176). The flag sets PWM at once, with no wait for a running heater, a known flow or a
    MsgID 3 reply. Entry 388 stays: no SAT command in the first 60 s. The first control tick with heating demand starts the PWM ON phase
    on the plain request; a first tick with the heater OFF ends PWM like pwm.disable() (heating_control.py:229-231). The driver sets the
    flag through SAT_PWMFLAG (no LittleFS here). On the code before ADR-305 the restore was deferred (satRestoreDeferredStep()): the mode
    stayed continuous at boot, so the first assertion of the cases r1 to r3 is red there."""

    @classmethod
    def setUpClass(cls):
        cls.exe = build("base")

    ENV = {"SAT_PWMFLAG": "1"}

    def modes(self, r):
        return [(t, int(x)) for t, x in r.kind("MODE")]

    def test_r1_flag_restores_pwm_at_once_and_sends_nothing_in_the_boot_silence(self):
        r = Run(self.exe, ["run 59000"], env=self.ENV)
        self.assertEqual(self.modes(r)[:1], [(10, 2)], "the saved flag did not put the mode on PWM at boot:\n" + r.dump(limit=25))
        self.assertEqual(r.tx(0, 60000, "CS="), [], "a CS= went out inside the 60 s boot silence (entry 388):\n" + r.dump(limit=25))
        self.assertEqual(r.tx(0, 60000, "CH="), [], "a CH= went out inside the 60 s boot silence (entry 388):\n" + r.dump(limit=25))

    def test_r2_first_tick_with_heating_demand_starts_the_on_phase_on_the_plain_request(self):
        r = Run(self.exe, ["run 130000", "snap s"], env=self.ENV)
        self.assertEqual(self.modes(r), [(10, 2)], "mode events differ, the restore must be the only one:\n" + r.dump(limit=25))
        ons = [t for t, x in r.kind("PWMPHASE") if x == "ON"]
        self.assertTrue(ons and ons[0] <= 60000 + 1000, "no PWM ON phase on the first tick after the boot silence: %r\n%s" % (ons, r.dump(limit=25)))
        cs = r.tx(60000, 61000, "CS=")
        self.assertTrue(cs and float(cs[0][1][3:]) > 20.0, "no heating CS on the first tick: %r" % cs)
        w, _ = r.snap("s")
        self.assertEqual(w["mode"], "2", w)

    def test_r3_first_tick_with_the_heater_off_pauses_pwm(self):
        # TASK-3255 (entry 593): the first tick with the heater OFF pauses the restored PWM, the mode stays PWM (before: ended it)
        r = Run(self.exe, ["room 25", "run 130000", "snap s"], env=self.ENV)
        self.assertEqual(self.modes(r), [(10, 2)], "PWM must be restored at boot and paused, not ended, by the first tick with the heater OFF: " + r.dump(limit=25))
        self.assertTrue(r.tx(60000, 61000, "CS=10.0"), "no CS=10.0 (heater off) on the first tick: " + r.dump(limit=25))
        w, _ = r.snap("s")
        self.assertEqual(w["mode"], "2", w)

    def test_r4_without_the_flag_the_boot_is_continuous(self):
        r = Run(self.exe, ["run 130000"])
        self.assertEqual(self.modes(r)[:1], [(10, 1)], r.dump(limit=25))

    def test_r5_mutant_without_the_restore_is_caught(self):
        exe = build("r5", mutant("SATcontrol.ino", "  if (pwm) satSetControlMode(SAT_MODE_PWM);\n", ""))
        r = Run(exe, ["run 59000"], env=self.ENV)
        with self.assertRaises(AssertionError) as cm:
            self.assertEqual(self.modes(r)[:1], [(10, 2)], "the saved flag did not put the mode on PWM at boot")
        print("\nMUTANT r5 RED: " + " ".join(str(cm.exception).split())[:200])


M9_LINE = "    ti.shape = satCurveShape(effectiveTarget, outsideTemp);"


class Mutants(unittest.TestCase):
    """Each mutant is the real source with one edit; the scenario assertion that passes on the real source must fail on it."""

    def red(self, name, overrides, script, check):
        exe = build(name, overrides)
        r = Run(exe, script)
        with self.assertRaises(AssertionError) as cm:
            check(self, r)
        print("\nMUTANT %s RED: %s" % (name, " ".join(str(cm.exception).split())[:420]))

    def test_m1_pwm_on_phase_never_ends(self):
        self.red("m1", mutant("SATcontrol.ino", "    if (elapsedMs >= onTimeMs) {\n      // ON time expired", "    if (false && elapsedMs >= onTimeMs) {\n      // ON time expired"), S1, check_s1)

    def test_m2_pwm_ignores_stale_flow(self):
        self.red("m2", mutant("SATcontrol.ino", "static const uint32_t SAT_FLOW_VALID_MS   = 60000UL;", "static const uint32_t SAT_FLOW_VALID_MS   = 4000000000UL;"),
                 s2_script(90), check_s2_loss)

    def test_m3_flood_disabled(self):
        self.red("m3", mutant("SATcontrol.ino", "  _flood_active   = true;\n  _flood_startMs  = millis();", "  _flood_active   = false;\n  _flood_startMs  = millis();"), S3A, check_s3a)

    def test_m4_refused_cs_cached_on_enqueue(self):
        self.red("m4", mutant("SATcontrol.ino", "  const CmdQueueResult r = addCommandToQueue(cmd, strlen(cmd), false, 0, true);\n  return r != CmdQueueResult::Dropped;",
                              "  const CmdQueueResult r = addCommandToQueue(cmd, strlen(cmd), false, 0, true);\n  (void)r; return true;"), S4, check_s4)

    def test_m6_suppression_not_the_latest_flow(self):
        # TASK-1990: a CS that is not the latest flow minus the offset (here the offset twice) must fail scenario 6
        self.red("m6", mutant("SATcontrol.ino", "  float cs = satGetFlowTemp() - settings.sat.fModSupOffset;", "  float cs = satGetFlowTemp() - 2.0f * settings.sat.fModSupOffset;"), S1, check_s6)

    def test_m7_boot_silence_removed(self):
        # TASK-1866/1874: without the 60 s silence SAT hands back / takes over at boot and scenario 7 must fail
        self.red("m7", mutant("SATcontrol.ino", "static const uint32_t SAT_BOOT_SILENCE_MS = 60000UL;", "static const uint32_t SAT_BOOT_SILENCE_MS = 0UL;"), S7, check_s7)

    def test_m8_curve_only_not_marked(self):
        # TASK-1866: without the marker in satPidCurveOnly() scenario 8 must fail
        self.red("m8", mutant("SATpid.ino", "bool satPidCurveOnlyActive() { return isnan(_pid_lastError); }", "bool satPidCurveOnlyActive() { return false; }"), S8, check_s8)

    def test_m5_handback_every_pass(self):
        self.red("m5", mutant("SATcontrol.ino", "    state.sat.bOtLinkLost = true;          // after satDisable(), which clears it", "    state.sat.bOtLinkLost = false;         // MUTANT"),
                 S5, check_s5)

    def test_m9_shape_not_fed_to_the_self_tune(self):
        # TASK-3483 AC14: the glue line deleted. The hour must still count on the mutant (checked outside red(), so an hour that did not
        # count cannot pass for a caught mutant); only the stored shape may differ.
        ov = mutant("SATcontrol.ino", M9_LINE, "    ")
        f = s9_counted_hour(self, Run(build("m9", ov), S9))
        self.assertEqual(float(f["shape"]), 0.0, "without the feed the tuner stores no shape: %r" % f)
        self.red("m9", ov, S9, check_s9)

    def test_m10_without_the_shape_the_step_is_the_minimum(self):
        # TASK-3483 AC14: the same deleted line as m9. The mutant must still decide (s10_decision outside assertRaises) and step by the minimum.
        r = Run(build("m9", mutant("SATcontrol.ino", M9_LINE, "    ")), S10, env=S10_ENV)
        self.assertAlmostEqual(s10_decision(self, r) - S10_COEFF, STEP_MIN, delta=0.001, msg="the step without a shape is not SAT_CT_STEP_MIN")
        with self.assertRaises(AssertionError) as cm:
            check_s10(self, r)
        print("\nMUTANT m10 RED: %s | %r | %r" % (" ".join(str(cm.exception).split()), r.kind("SETTING"), r.kind("TUNE")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
