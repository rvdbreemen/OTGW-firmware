#!/usr/bin/env python3
"""Closed-loop model of the SAT heating-curve self-tune with thermal lag, the real phase logic and a Python PORT of the candidates (TASK-3236).

What is real and what is a port:
  * The compiled tuner block (SATcontrol.ino satCurveTune begin/end + SATcurveTune.h) only holds TODAY's rule (ADR-260: plain window of 12 counted
    hours, step 0.05, window empties, ADR-228 phase agreement). `Port` below re-implements that rule AND the candidate rules (day-part medians,
    sized step, shift / lag-scaled shift / wait after a step). Every table that uses Port says "PORT".
  * Two proofs tie the port to the compiled block on rule "now" (run them first, they must be green, and they must go RED on a mutant):
      P1  open loop: 10 recorded runs, the port sees the hour records the compiled block produced and must give the same decision and the same
          reason on every hour.
      P2  closed loop: the compiled block is driven hour by hour with synthetic 30 s ticks by the simulated plant (warm-up / floating split and
          per-phase means) and must give the same decision, reason and coefficient on every hour as the port on the same draws.
  * The plant is a MODEL: S = g_h * (c* - c_eff) + d, per phase. d is the recorded hour's residual (its signal minus g_h * c*, so the recorded run's
    own curve error is removed, TASK-3236 architect fix 1), plus a day offset AR(1). c_eff follows the coefficient through a thermal lag. Hours,
    counted-hour pattern (clustered), hour-of-day parts and gains g_h = shape/4 come from the run's own recorded hour sequence (tiled, random daily
    start offset). Field data is never used as closed-loop truth: the recorded room temperature was produced under the OLD coefficient.

Usage:
  python scripts/sat_selftune_closedloop.py proofs [--mutant band|step|floatmin]     P1 + P2, exit 1 on any mismatch
  python scripts/sat_selftune_closedloop.py grid --out DIR [--reps 300] [--lags L66,L2M] [--cells after|full|baselines] [--workers 4]
                                                [--profiles-out F | --profiles-in F]   (the grid itself is pure Python + numpy; below-normal priority by default)
"""
import argparse
import json
import math
import os
import random
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "tests"))
import sat_selftune_replay as R  # noqa: E402

FD = Path(os.environ.get("OTGW_FIELD_DATA", r"D:/Users/Robert/Documents/GitHub/RvdB/OTGW-field-data"))
BASE_COEFF = 2.3
CAPS = {   # house: (capture dir, coefficient at the start of the capture); the artifact's four cases
    "indigo b496": (FD / "indigo_light/2026-11-29_beta.496_clean/work", 2.3),
    "gruijter b451-452": (FD / "gruijter/2026-11-26_beta.451-452_run", 2.0),
    "indigo b474": (FD / "_replay_tools/poc_dev_window/windigo474", 2.3),
    "marcel b452 (fine)": (FD / "marceld91d/2026-11-28_beta.452_run", 2.3),
}
ALL_RUNS = dict(CAPS, **{
    "indigo b392": (FD / "indigo_light/2026-11-21_2.0.0-beta.392", 2.3),
    "indigo b410 a": (FD / "indigo_light/2026-11-22_2.0.0-beta.410/extracted", 2.3),
    "indigo b410 b": (FD / "indigo_light/2026-11-24_beta.410_capture/extracted", 2.3),
    "indigo b428": (FD / "_replay_tools/poc_dev_window/windigo428", 2.3),
    "indigo b451": (FD / "indigo_light/2026-11-27_beta.451_run/analysis/unpacked", 2.3),
    "marcel b428": (FD / "_replay_tools/poc_dev_window/wmarceld428", 2.3),
    "indigo b504 73h": (FD / "indigo_light/2026-12-02_beta.504_73h/work", 2.35),   # the only multi-day run: calibrates the between-day noise (F2)
})

# constants of the compiled block that the port repeats; --mutant changes one of them (the proofs must then go red)
K = dict(band=1.0, step_now=0.05, floatmin_ticks=120, veto=True)   # SAT_CT_BAND_C, SAT_CT_STEP, SAT_CT_FLOAT_MIN_MS / 30000 ms
PARTS = ("night", "morning", "afternoon", "evening")


def part_of(tod_s):
    h = int(tod_s % 86400) // 3600
    return 0 if (h >= 22 or h < 6) else 1 if h < 12 else 2 if h < 18 else 3


def shape_of(t, o):
    return 4 * (t - 20) + 0.03 * (o - 20) ** 2 - 0.4 * (o - 20)


def round2(x):
    return math.floor(x * 100.0 + 0.5) / 100.0


# ---------------------------------------------------------------- data
def gather_dirs(base):
    dirs = sorted({Path(dp) for dp, dn, fn in os.walk(base) if "sattick.csv" in fn and "sattuneh.csv" in fn})
    ticks, hours, frames = [], [], []
    ck_t, ck_h, ck_f = R.Clock(), R.Clock(), R.Clock()
    for d in dirs:
        for r in R.read_csv(d / "sattick.csv"):
            ticks.append((ck_t(r["time"]), r))
        for r in R.read_csv(d / "sattuneh.csv"):
            hours.append((ck_h(r["time"]), r))
        if (d / "otframes.csv").is_file():
            for r in R.read_csv(d / "otframes.csv"):
                if r["source"] == "B" and r["msgid"] in ("15", "17") and r["type"] == "READ-ACK":
                    frames.append((ck_f(r["device_time"]), r["msgid"], r))
    ticks.sort(key=lambda x: x[0]); hours.sort(key=lambda x: x[0]); frames.sort(key=lambda x: x[0])
    return dirs, ticks, hours, frames


def balanced(vals):
    by = {}
    for p, m in vals:
        by.setdefault(p, []).append(m)
    return statistics.mean(statistics.median(v) for v in by.values())


def build_profile(rows, hours, ticks):
    """rows: compiled-block hour rows (with the phase fields); hours: [(te, record)]; ticks for the per-hour shape."""
    shs = []
    for te, r in ticks:
        try:
            shs.append((te, shape_of(float(r["target"]), float(r["out"]))))
        except (KeyError, ValueError):
            pass
    shape_mean = statistics.mean(s for _, s in shs)
    recs, j = [], 0
    for (te, _), row in zip(hours, rows):
        while j < len(shs) and shs[j][0] < te - 3600:
            j += 1
        k = j
        acc = []
        while k < len(shs) and shs[k][0] < te:
            acc.append(shs[k][1]); k += 1
        sh = statistics.mean(acc) if acc else shape_mean
        counted = bool(row["counted"]) and row["mean"] is not None and row.get("pt0", 0) + row.get("pt1", 0) > 0
        recs.append(dict(te=te, counted=counted, ps=part_of(te - 3600), pm=part_of(te - 1800), g=max(sh, 4.0) / 4.0,
                         t0=row.get("pt0", 0), t1=row.get("pt1", 0), m0=row.get("pm0", 0.0), m1=row.get("pm1", 0.0), m=row["mean"]))
    cnt = [r for r in recs if r["counted"]]
    Mbal = balanced([(r["ps"], r["m"]) for r in cnt]) if cnt else 0.0   # part-balanced signal: a property of the house (its day-part imbalance), reported
    Mplain = statistics.mean(r["m"] for r in cnt) if cnt else 0.0       # what a plain window mean sees
    # F1 (architect, 4 Dec 00:43): c* is the coefficient at which the PLAIN long-run mean of the signal is zero (what a house at its true curve shows to
    # every rule); the residual d = recorded phase mean - g*c* is then zero-mean in the plain sense for all rules. The part-balanced mean of d is not
    # zero and is reported per house as its day-part bias (resid_bal), not removed.
    gmean = statistics.mean(r["g"] for r in cnt) if cnt else 1.0   # the plant is S = g_h (c* - c) + d, so the plain mean of d is zero when c* = mean(m) / mean(g_h)
    cstar = Mplain / gmean
    needy = abs(Mplain) > 1.0
    cplant = cstar if needy else 0.0   # a house inside the band is the fine house: its true c* is where it started (criteria file: 0.00); d stays centred on that
    for r in recs:
        r["d0"] = r["m0"] - r["g"] * cstar
        r["d1"] = r["m1"] - r["g"] * cstar
    resid = [(r["ps"], (r["t0"] * r["d0"] + r["t1"] * r["d1"]) / (r["t0"] + r["t1"])) for r in cnt]
    return dict(recs=recs, cstar=cstar, cplant=cplant, needy=needy, Mbal=Mbal, Mplain=Mplain, cstar_bal=Mbal / gmean, shape_mean=shape_mean, counted=len(cnt), hours=len(recs),
                resid_plain=statistics.mean(v for _, v in resid) if resid else 0.0, resid_bal=balanced(resid) if resid else 0.0)


_EXE = {}


def compiled_exe(td):
    if "exe" not in _EXE:
        _EXE["exe"] = R.compile_driver(R.REPO / "src/OTGW-firmware/SATcontrol.ino", R.REPO / "src/OTGW-firmware/SATcurveTune.h", "fw", td)
    return _EXE["exe"]


def load_profiles(names, td):
    exe = compiled_exe(td)
    out = {}
    for n in names:
        base, coeff = ALL_RUNS[n]
        dirs, ticks, hours, frames = gather_dirs(base)
        rows = R.run(exe, R.build_stream(ticks, hours, frames), coeff)
        p = build_profile(rows, hours, ticks)
        p["rows"], p["coeff"] = rows, coeff
        out[n] = p
    return out


# ---------------------------------------------------------------- lag
class Lag:
    """Effective coefficient seen by the house. none | one (tau h) | two (fast share, tau fast, tau slow). Hourly update."""
    def __init__(self, kind, c0, tau=0.0, frac=0.0, tf=1.0, ts=25.0):
        self.kind, self.frac = kind, frac
        self.a = 1.0 - math.exp(-1.0 / tau) if kind == "one" else 0.0
        self.af = 1.0 - math.exp(-1.0 / tf); self.as_ = 1.0 - math.exp(-1.0 / ts)
        self.x = self.y = self.v = c0

    def update(self, c):
        if self.kind == "none":
            self.v = c
        elif self.kind == "one":
            self.v += self.a * (c - self.v)
        else:
            self.x += self.af * (c - self.x); self.y += self.as_ * (c - self.y)
            self.v = self.frac * self.x + (1.0 - self.frac) * self.y
        return self.v


LAGS = {"L0": ("none", {}), "L22": ("one", dict(tau=22.0)), "L66": ("one", dict(tau=66.0)),
        "L2M": ("two", dict(frac=0.3, tf=1.0, ts=25.0))}


def make_lag(name, c0):
    kind, kw = LAGS[name]
    return Lag(kind, c0, **kw)


# ---------------------------------------------------------------- the port
def phase_verdict(win):
    """ADR-228 / ADR-230 / entry 313-315 as in satTuneCloseDay: tick-weighted per-phase means over the window, band, float votes with >=1 h."""
    pn0 = pn1 = 0; ps0 = ps1 = 0.0
    for e in win:
        pn0 += e[1]; pn1 += e[2]; ps0 += e[1] * e[3]; ps1 += e[2] * e[4]
    b = K["band"]
    def say(have, mean):
        return 0 if not have else (1 if mean > b else (-1 if mean < -b else 0))
    s0 = say(pn0 > 0, ps0 / pn0 if pn0 else 0.0)
    s1 = say(pn1 > 0, ps1 / pn1 if pn1 else 0.0)
    haveW = pn0 > 0
    haveF = pn1 > 0 and pn1 >= K["floatmin_ticks"]
    return haveW, haveF, (s0 if haveW else s1), (s1 if haveF else s0)


class Cfg:
    def __init__(self, name, rule="dp", W=6, keep=None, minh=None, after="empty", pend=0, veto=True, damp=0.8, cap=0.20, clock="start",
                 assumed=None, wait=0):
        self.name, self.rule, self.W, self.after, self.pend0, self.veto, self.damp, self.cap, self.clock = name, rule, W, after, pend, veto, damp, cap, clock
        self.keep = keep or W
        self.minh = minh or W
        self.assumed, self.wait = assumed, wait


class Port:
    """The tuner rules as a Python port. add() is called with one counted hour: [m, t0, t1, v0, v1, g, part_start, part_mid, chat]."""
    def __init__(self, cfg, c0):
        self.cfg, self.c = cfg, c0
        self.win, self.pend, self.blocked, self.steps = [], 0, -1, []
        self.n_eval = 0; self.reasons = {}; self.parts_ok = 0; self.parts_any = 0

    def _hold(self, why):
        self.reasons[why] = self.reasons.get(why, 0) + 1
        return 0, why

    def _view(self):
        cfg = self.cfg
        if cfg.after == "shift_lag":
            out = []
            for e in self.win:
                corr = e[5] * (self.c - e[8])
                out.append((e[0] - corr, e[1], e[2], e[3] - corr, e[4] - corr, e[5], e[6], e[7]))
            return out
        return self.win

    def add(self, k, e):
        """Returns (decision, reason) with the compiled block's reason names for rule 'now'."""
        cfg = self.cfg
        if k < self.blocked:
            return 0, "wait"
        if cfg.rule == "none":   # reported row, not a candidate: the coefficient stays at its start value (the L1 floor on the fine house, the cost on the needy ones)
            return self._hold("no_tuning")
        if cfg.rule == "now":
            if len(self.win) >= 12:
                self.win.pop(0)
            self.win.append(e)
            if len(self.win) < 12:
                return 0, "few_days"
            self.n_eval += 1
            haveW, haveF, w, f = phase_verdict(self.win)
            if not haveW and not haveF: return self._hold("no_phases")
            if w == 0 and f == 0: return self._hold("inside_band")
            if w != f: return self._hold("phases_disagree")
            new = round2(self.c + (K["step_now"] if w > 0 else -K["step_now"]))
            new = min(max(new, 0.1), 5.0)
            if new == self.c: return self._hold("at_limit")
            self.win = []
            return self._do(k, new, 1 if w > 0 else -1, "phases_agree")
        if cfg.rule == "plain":
            if len(self.win) >= 12:
                self.win.pop(0)
            self.win.append(e)
            if len(self.win) < 12: return 0, "few_days"
            self.n_eval += 1
            E = statistics.mean(x[0] for x in self.win)
            if abs(E) <= K["band"]: return self._hold("inside_band")
            sg = 1 if E > 0 else -1
            new = min(max(round2(self.c + sg * K["step_now"]), 0.1), 5.0)
            self.win = []
            return self._do(k, new, sg, "phases_agree")
        self.win.append(e)
        if len(self.win) > cfg.keep:
            self.win.pop(0)
        if self.pend > 0:
            self.pend -= 1
            if self.pend > 0:
                return 0, "pending"
        if len(self.win) < cfg.minh:
            return 0, "fill"
        self.n_eval += 1
        view = self._view()
        pi = 6 if cfg.clock == "start" else 7
        by = {}
        for e2 in view:
            by.setdefault(e2[pi], []).append(e2[0])
        self.parts_any += len(by); self.parts_ok += sum(1 for v in by.values() if len(v) >= 2)
        if len(by) < 2: return self._hold("few_parts")
        E = statistics.mean(statistics.median(v) for v in by.values())
        if abs(E) <= K["band"]:
            if cfg.veto:
                pass
            return self._hold("inside_band")
        sg = 1 if E > 0 else -1
        if any((statistics.mean(v) > 0) != (E > 0) for v in by.values() if len(v) >= 2): return self._hold("parts_disagree")
        if cfg.veto and K["veto"]:
            haveW, haveF, w, f = phase_verdict(view)
            if not haveW and not haveF: return self._hold("no_phases")
            if w == 0 and f == 0: return self._hold("phases_inside")
            if w != f: return self._hold("phases_disagree")
            if w != sg: return self._hold("phases_opposite")
        g = statistics.mean(e2[5] for e2 in view)
        step = min(max(cfg.damp * abs(E) / g, 0.05), cfg.cap)
        new = min(max(round2(self.c + sg * step), 0.1), 5.0)
        if new == self.c: return self._hold("at_limit")
        d = new - self.c
        if cfg.after == "shift":
            for e2 in self.win:
                dd = d * e2[5]; e2[0] -= dd; e2[3] -= dd; e2[4] -= dd
            self.pend = 2
        elif cfg.after == "shift_lag":
            self.pend = 2
        else:
            self.win = []
            if cfg.after == "wait":
                self.blocked = k + 1 + cfg.wait
        return self._do(k, new, sg, "phases_agree")

    def _do(self, k, new, sg, why):
        self.steps.append((k, new - self.c))
        self.c = new
        self.reasons[why] = self.reasons.get(why, 0) + 1
        return sg, why


# ---------------------------------------------------------------- the plant
def draw_sequence(prof, rng, days, sd, rho):
    N = len(prof["recs"])
    idx, off, a = [], [], 0.0
    for _ in range(days):
        o = rng.randrange(N)
        idx += [(o + j) % N for j in range(24)]
        a = rho * a + math.sqrt(1.0 - rho * rho) * sd * rng.gauss(0.0, 1.0)
        off.append(a)
    return idx, off


def hour_values(prof, rec, ceff, cstar, day_off):
    g = rec["g"]
    base = g * (cstar - ceff)
    v0 = base + rec["d0"] + day_off if rec["t0"] > 0 else 0.0
    v1 = base + rec["d1"] + day_off if rec["t1"] > 0 else 0.0
    n = rec["t0"] + rec["t1"]
    return (rec["t0"] * v0 + rec["t1"] * v1) / n, v0, v1


def simulate(prof, cfg, lag_name, draw, hours, base=BASE_COEFF):
    """One trajectory on a shared draw. Returns the metrics at each horizon in `hours` (list of hour counts) plus counters."""
    idx, off = draw
    cstar = base + prof["cplant"]
    plant = make_lag(lag_name, base)
    hat = make_lag(cfg.assumed or lag_name, base) if cfg.after == "shift_lag" else None
    tun = Port(cfg, base)
    skip = 0
    cs = []
    flips, last = [], 0
    log = []
    for k in range(max(hours)):
        ceff = plant.update(tun.c)
        chat = hat.update(tun.c) if hat else ceff
        rec = prof["recs"][idx[k]]
        counted = rec["counted"]
        if skip:
            skip -= 1; counted = False
        if counted:
            m, v0, v1 = hour_values(prof, rec, ceff, cstar, off[k // 24])
            dec, why = tun.add(k, [m, rec["t0"], rec["t1"], v0, v1, rec["g"], rec["ps"], rec["pm"], chat])
            log.append((k, why))
            if dec:
                skip = 1
                sgn = dec
                if last and sgn != last: flips.append(k)
                last = sgn
        cs.append(tun.c)
    out = {}
    for H in hours:
        c = cs[:H]
        needy = prof["needy"]
        ref = cstar if needy else base   # a house inside the band is measured against where it started: it should not move
        err = [ref - x for x in c]
        steps = [(t, d) for t, d in tun.steps if t < H]
        reach = next((t for t, e in enumerate(err) if abs(e) <= 0.1), None) if needy else None
        over = 0.0
        if needy:
            over = max(0.0, max((x - cstar) if prof["cplant"] > 0 else (cstar - x) for x in c))   # c beyond c* in the direction of the correction
        tail = err[-7 * 24:]
        gaps = [b[0] - a[0] for a, b in zip(steps, steps[1:])]
        out[H] = dict(reach=reach, over=over, exc=max(abs(x) for x in err), flips=sum(1 for f in flips if f < H), steps=len(steps), final=abs(err[-1]),
                      settled=statistics.mean(abs(x) for x in tail), moved_any=bool(steps), moved=bool(steps) and abs(err[-1]) > 0.05,
                      within66=sum(1 for gp in gaps if gp < 66), gaps=len(gaps))
    out["counters"] = dict(evals=tun.n_eval, reasons=dict(tun.reasons), parts_ok=tun.parts_ok, parts_any=tun.parts_any,
                           counted=len(log))
    out["steps"] = list(tun.steps)
    out["log"] = log
    out["c"] = cs
    return out


# ---------------------------------------------------------------- grid
def cell_name(c):
    return c.name


def make_cells(which):
    cells = [Cfg("NOW ADR-260 (compiled rule)", rule="now"), Cfg("NOW plain mean, no phase rule (artifact 'now')", rule="plain")]
    adr = Cfg("ADR-319 as accepted (W12 empty veto mid)", W=12, after="empty", veto=True, clock="mid")
    art = Cfg("ARTIFACT exact (min6/keep12 shift 2 new, veto)", W=6, keep=12, minh=6, after="shift", veto=True, clock="start")
    artnv = Cfg("ARTIFACT exact, no veto", W=6, keep=12, minh=6, after="shift", veto=False, clock="start")
    art4 = Cfg("ARTIFACT exact, no veto, cap 0.40 (reference)", W=6, keep=12, minh=6, after="shift", veto=False, clock="start", cap=0.40)
    cells += [adr, art, artnv, art4]
    afters = [("empty", "empty", 0), ("shift", "shift", 0), ("shift_lag", "shift_lag", 0), ("wait24", "wait", 24)]
    def nm(W, an, veto, clock, damp):
        return "W%d %s %s %s d%.1f" % (W, an, "veto" if veto else "noveto", clock, damp)
    if which == "notune":   # architect's reported row, a separate run so the numbers of the other cells never depend on it
        return [Cfg("NO TUNING (coefficient fixed at the start value)", rule="none")]
    if which == "baselines":
        return cells
    if which == "after":   # the after-step variants first: damping 0.8, start clock
        for W in (6, 12):
            for an, after, wait in afters:
                for veto in (True, False):
                    cells.append(Cfg(nm(W, an, veto, "start", 0.8), W=W, after=after, wait=wait, veto=veto, clock="start", damp=0.8))
        return cells
    if which == "subset":   # same as "after"
        return make_cells("after")
    # full 64 cells + wait48 + wrong tau
    for W in (6, 12):
        for an, after, wait in afters:
            for veto in (True, False):
                for clock in ("start", "mid"):
                    for damp in (0.8, 0.5):
                        cells.append(Cfg(nm(W, an, veto, clock, damp), W=W, after=after, wait=wait, veto=veto, clock=clock, damp=damp))
    for W in (6, 12):
        for veto in (True, False):
            cells.append(Cfg(nm(W, "wait48", veto, "start", 0.8), W=W, after="wait", wait=48, veto=veto, clock="start", damp=0.8))
    cells.append(Cfg("W6 shift_lag assumed-L22 veto start d0.8", W=6, after="shift_lag", veto=True, clock="start", damp=0.8, assumed="L22"))
    return cells


METRICS = ["reach14", "reach28", "over14", "over28", "exc14", "exc28", "flips14", "flips28", "steps14", "steps28", "moved14", "any14",
           "moved28", "any28", "settled14", "settled28", "within66", "gaps"]
H14, H28 = 14 * 24, 28 * 24
_G = {}


def lowprio():
    """Below-normal priority (the dev laptop runs at 100 % CPU; coordinator 00:18). No-op off Windows."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    elif hasattr(os, "nice"):
        os.nice(10)


def _init(profiles, low=True):
    if low:
        lowprio()
    _G["profiles"] = profiles


def run_chunk(job):
    house, reps, cell_specs, lag_names, sd, rho = job
    prof = _G["profiles"][house]
    import numpy as np
    res = {}
    cnt = {}
    for r in reps:
        rng = random.Random("%s|%d" % (house, r))
        draw = draw_sequence(prof, rng, 28, sd, rho)
        for cfg in cell_specs:
            for lag in lag_names[cfg.name] if isinstance(lag_names, dict) else lag_names:
                o = simulate(prof, cfg, lag, draw, [H14, H28])
                a, b = o[H14], o[H28]
                v = [np.nan if a["reach"] is None else a["reach"] / 24.0, np.nan if b["reach"] is None else b["reach"] / 24.0,
                     a["over"], b["over"], a["exc"], b["exc"], a["flips"], b["flips"], a["steps"], b["steps"],
                     a["moved"], a["moved_any"], b["moved"], b["moved_any"], a["settled"], b["settled"], b["within66"], b["gaps"]]
                key = (house, cfg.name, lag)
                res.setdefault(key, []).append(v)
                c = cnt.setdefault(key, dict(evals=0, counted=0, parts_ok=0, parts_any=0, reasons={}))
                ct = o["counters"]
                c["evals"] += ct["evals"]; c["counted"] += ct["counted"]; c["parts_ok"] += ct["parts_ok"]; c["parts_any"] += ct["parts_any"]
                for k2, n2 in ct["reasons"].items():
                    c["reasons"][k2] = c["reasons"].get(k2, 0) + n2
    return {k: np.array(v, dtype=np.float64) for k, v in res.items()}, cnt


def cmd_grid(a):
    import numpy as np
    from multiprocessing import Pool
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    houses = list(CAPS)
    if not a.normalprio:
        lowprio()
    if a.profiles_in:   # pure Python + numpy from here on: no compiler needed, so this can run on the NAS
        import pickle
        profs = pickle.loads(Path(a.profiles_in).read_bytes())
    else:
        with tempfile.TemporaryDirectory() as td:
            profs = load_profiles(houses, td)
        for p in profs.values():
            p.pop("rows", None)
        if a.profiles_out:
            import pickle
            Path(a.profiles_out).write_bytes(pickle.dumps(profs))
    cells = make_cells(a.cells)
    lag_names = a.lags.split(",")
    sub = {"L0": "subset", "L22": "subset"}
    jobs = []
    # cells per lag: the full set at the harsh lags, the 16-cell subset (damping 0.8, start clock) at L0 and L22
    plan = {}
    for lag in lag_names:
        cs = cells if (lag in ("L66", "L2M") or a.cells != "full") else [c for c in cells if (c.rule != "dp" or (c.damp == 0.8 and c.clock == "start" and c.assumed is None and c.after != "wait" or c.wait == 24 and c.damp == 0.8 and c.clock == "start"))]
        for c in cs:
            plan.setdefault(c.name, (c, []))[1].append(lag)
    cell_specs = [v[0] for v in plan.values()]
    per_cell_lags = {n: v[1] for n, v in plan.items()}
    chunks = [list(range(i, min(i + a.chunk, a.reps))) for i in range(0, a.reps, a.chunk)]
    for h in houses:
        for ch in chunks:
            jobs.append((h, ch, cell_specs, per_cell_lags, a.sd, 0.6))
    ntraj = sum(len(v[1]) for v in plan.values()) * len(houses) * a.reps
    print("cells %d, trajectories %d, workers %d" % (len(cell_specs), ntraj, a.workers), flush=True)
    allres, allcnt = {}, {}
    with Pool(a.workers, initializer=_init, initargs=(profs, not a.normalprio)) as pool:
        for i, (res, cnt) in enumerate(pool.imap_unordered(run_chunk, jobs)):
            for k, v in res.items():
                allres.setdefault(k, []).append(v)
            for k, c in cnt.items():
                d = allcnt.setdefault(k, dict(evals=0, counted=0, parts_ok=0, parts_any=0, reasons={}))
                for f in ("evals", "counted", "parts_ok", "parts_any"): d[f] += c[f]
                for k2, n2 in c["reasons"].items(): d["reasons"][k2] = d["reasons"].get(k2, 0) + n2
            print("chunk %d/%d done" % (i + 1, len(jobs)), flush=True)
    data = {k: np.concatenate(v) for k, v in allres.items()}
    np.save(out / ("raw_%s.npy" % a.tag), {"data": data, "cnt": allcnt, "profiles": {h: {k: v for k, v in p.items() if k != "recs"} for h, p in profs.items()}}, allow_pickle=True)
    write_report(out / ("REPORT_%s.md" % a.tag), data, allcnt, profs, a, plan)


def stats(x):
    x = x[~np.isnan(x)] if len(x) else x
    return (float(np.mean(x)), float(np.std(x, ddof=1)) if len(x) > 1 else 0.0, len(x))


def write_report(path, data, cnt, profs, a, plan):
    import numpy as np
    globals()["np"] = np
    needy = [h for h in CAPS if profs[h]["needy"]]
    fine = [h for h in CAPS if h not in needy]
    M = {m: i for i, m in enumerate(METRICS)}
    lines = ["# TASK-3236 closed-loop self-tune analysis (%s)" % a.tag, "",
             "PORT = Python port of the candidate rules; proven against the compiled block on rule NOW (proofs_*.log). Plant = MODEL. Runs per house %d, day offset sd %.1f rho 0.6. Criteria: criteria_fixed_before_run.txt." % (a.reps, a.sd), ""]
    lines.append("Houses: " + "; ".join("%s c*(plain) %+.2f, c*(part-balanced) %+.2f%s (counted %d of %d recorded hours)" % (h, profs[h]["cstar"], profs[h]["cstar_bal"], "" if profs[h]["needy"] else " (fine house: true c* = start, must not move)", profs[h]["counted"], profs[h]["hours"]) for h in CAPS))
    lines.append("Residual check (mean of d per house, plain / part-balanced; plain is 0 by construction, part-balanced is the house's day-part bias): " + "; ".join("%s %+.2f / %+.2f" % (h, profs[h]["resid_plain"], profs[h]["resid_bal"]) for h in CAPS))
    lines.append("")
    verdict = {}
    for lag in a.lags.split(","):
        lines += ["## Lag %s" % lag, "",
                  "| candidate | needy reach 14d % | reach 28d % | median days | overshoot 14d mean (sd) | flips 14d | steps 14d | settled err 28d | fine moved 14d % | fine any step % | fine excursion 14d | fine flips | decide rate | few_parts | phases_inside | parts_disagree | inside_band | steps <66h | parts>=2 | verdict |",
                  "|" + "---|" * 21]
        ref = None
        rows = []
        for name, (cfg, lgs) in plan.items():
            if lag not in lgs: continue
            ny = np.concatenate([data[(h, name, lag)] for h in needy]); fn = np.concatenate([data[(h, name, lag)] for h in fine])
            c = {f: sum(cnt[(h, name, lag)][f] for h in CAPS) for f in ("evals", "counted", "parts_ok", "parts_any")}
            reasons = {}
            for h in CAPS:
                for k2, n2 in cnt[(h, name, lag)]["reasons"].items(): reasons[k2] = reasons.get(k2, 0) + n2
            allm = np.concatenate([data[(h, name, lag)] for h in CAPS])
            ev = max(c["evals"], 1)
            decide = (reasons.get("phases_agree", 0)) / ev
            shr = lambda k2: reasons.get(k2, 0) / ev
            r14 = 100 * np.mean(~np.isnan(ny[:, M["reach14"]])); r28 = 100 * np.mean(~np.isnan(ny[:, M["reach28"]]))
            med = np.nanmedian(ny[:, M["reach28"]]) if r28 > 0 else float("nan")
            ov = stats(ny[:, M["over14"]]); fl = {h: float(np.mean(data[(h, name, lag)][:, M["flips14"]])) for h in CAPS}
            mv = 100 * float(np.mean(fn[:, M["moved14"]])); an = 100 * float(np.mean(fn[:, M["any14"]]))
            exc = float(np.mean(fn[:, M["exc14"]]))
            slow = any(100 * np.mean(np.isnan(data[(h, name, lag)][:, M["reach28"]])) > 10 for h in needy)
            lose = []
            if mv > 15: lose.append("L1")
            if ov[0] > 0.2 or exc > 0.2: lose.append("L2")
            if max(fl.values()) > 3: lose.append("L3")
            v = "LOSES " + "+".join(lose) if lose else "passes"
            if slow: v += " (SLOW)"
            w66 = np.sum(allm[:, M["within66"]]) / max(np.sum(allm[:, M["gaps"]]), 1)
            rows.append((name, cfg, med, "| %s | %.0f | %.0f | %.1f | %.2f (%.2f) | %.1f | %.1f | %.2f | %.0f | %.0f | %.2f | %.1f | %.2f | %.2f | %.2f | %.2f | %.2f | %.2f | %.1f | %s |" % (
                name, r14, r28, med, ov[0], ov[1], np.mean(ny[:, M["flips14"]]), np.mean(ny[:, M["steps14"]]), np.mean(ny[:, M["settled28"]]), mv, an, exc,
                np.mean(fn[:, M["flips14"]]), decide, shr("few_parts"), shr("phases_inside"), shr("parts_disagree"), shr("inside_band"), w66,
                c["parts_ok"] / ev, v)))
            verdict[(lag, name)] = (v, med)
        for r in rows: lines.append(r[3])
        # paired delta against ADR-319 as accepted
        refs = [n for n in plan if n.startswith("ADR-319")]
        refname = refs[0] if refs else None
        if refname and lag in plan[refname][1]:
            lines += ["", "Paired deltas against `%s` (same draws, needy houses pooled, mean +- se; reach = days, runs where both reached within 28 d):" % refname, "",
                      "| candidate | d overshoot 14d | d flips 14d | d reach days | n |", "|---|---|---|---|---|"]
            rf = np.concatenate([data[(h, refname, lag)] for h in needy])
            for name, (cfg, lgs) in plan.items():
                if lag not in lgs or name == refname: continue
                x = np.concatenate([data[(h, name, lag)] for h in needy])
                d1 = x[:, M["over14"]] - rf[:, M["over14"]]; d2 = x[:, M["flips14"]] - rf[:, M["flips14"]]
                both = ~np.isnan(x[:, M["reach28"]]) & ~np.isnan(rf[:, M["reach28"]])
                d3 = x[both, M["reach28"]] - rf[both, M["reach28"]]
                se = lambda d: float(np.std(d, ddof=1) / math.sqrt(len(d))) if len(d) > 1 else 0.0
                lines.append("| %s | %+.3f +- %.3f | %+.2f +- %.2f | %+.2f +- %.2f | %d |" % (name, d1.mean(), se(d1), d2.mean(), se(d2), d3.mean() if len(d3) else float("nan"), se(d3), int(both.sum())))
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    (path.with_suffix(".verdict.json")).write_text(json.dumps({"%s|%s" % k: v for k, v in verdict.items()}, indent=1), encoding="utf-8")
    print("report", path)


# ---------------------------------------------------------------- proofs
def profile_from_rows(rows, coeff, cplant=0.7):
    """A plant profile from the compiled block's own hour rows (for the repo test, which has only the anonymous fixtures): gain 4 C per unit,
    hour-of-day by row index, the rows' phase ticks and means as the disturbance."""
    recs = []
    for i, row in enumerate(rows):
        counted = bool(row["counted"]) and row["mean"] is not None and row.get("pt0", 0) + row.get("pt1", 0) > 0
        recs.append(dict(te=i * 3600.0, counted=counted, ps=part_of(i * 3600.0), pm=part_of(i * 3600.0 + 1800.0), g=4.0, t0=row.get("pt0", 0),
                         t1=row.get("pt1", 0), m0=row.get("pm0", 0.0), m1=row.get("pm1", 0.0), m=row["mean"]))
    for r in recs:
        r["d0"] = r["m0"] - r["g"] * cplant
        r["d1"] = r["m1"] - r["g"] * cplant
    return dict(recs=recs, cstar=cplant, cplant=cplant, needy=True, center=True, rows=rows, coeff=coeff)


def probe_profiles(prof):
    """Branches the recorded data never reaches (its floating phase has 0-16 ticks/h, never 1 h per 12 h window): floating with 8 ticks/h
    (96 in a 12 h window, below the 120 vote threshold; the floating phase reads 6 C lower so a wrongly voting one disagrees) and no floating ticks.
    Ticks move to the warm-up phase so every hour still counts."""
    out = []
    for tag, cap in (("floating 8 ticks/h (96 < 120)", 8), ("floating 0 ticks", 0)):
        recs = [dict(r, t0=r["t0"] + r["t1"] - cap, t1=cap, d1=r["d1"] - 6.0) if r["counted"] else r for r in prof["recs"]]
        out.append((tag, dict(prof, recs=recs)))
    return out


NOW = Cfg("NOW", rule="now")


def p1(profiles):
    """Open loop: the port gets the compiled block's own hour rows and must agree on decision and reason at every hour."""
    total = bad = 0
    seen = {}
    detail = []
    for name, p in profiles.items():
        tun = Port(NOW, p["coeff"])
        for i, row in enumerate(p["rows"]):
            if "decision" not in row:
                continue
            if row["counted"] and row["mean"] is not None:
                e = [row["mean"], row["pt0"], row["pt1"], row["pm0"], row["pm1"], 1.0, 0, 0, tun.c]
                dec, why = tun.add(i, e)
                if dec:   # the compiled block applied the step: the port's coefficient equals the compiled one
                    pass
            else:
                dec, why = 0, "day_not_counted"
            total += 1
            seen[row["dreason"]] = seen.get(row["dreason"], 0) + 1
            if (dec, why) != (row["decision"], row["dreason"]):
                bad += 1
                detail.append((name, i, (dec, why), (row["decision"], row["dreason"])))
    return total, bad, seen, detail


def compiled_closed_loop(prof, exe, draw, lag_name, days, base):
    """Drive the compiled block with synthetic ticks: every simulated hour is fed (a not-counted hour as a whole-hour marker), the block's own
    coeff_changed rule excludes the hour after a step. Returns [(hour, decision, reason, coeff)] per hour."""
    idx, off = draw
    cstar = base + prof["cplant"]
    plant = make_lag(lag_name, base)
    proc = subprocess.Popen([str(exe), str(base)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    coeff = base
    out = []
    try:
        for k in range(days * 24):
            ceff = plant.update(coeff)
            rec = prof["recs"][idx[k]]
            if rec["counted"]:
                m, v0, v1 = hour_values(prof, rec, ceff, cstar, off[k // 24])
                buf = []
                for n, v, er in ((rec["t0"], v0, 0.5), (rec["t1"], v1, 0.0)):
                    buf.append(("T 1 -10 0 0 1 1 0 0 0 50 20 %.5f %.3f 1\n" % (v, er)) * n)
                proc.stdin.write("".join(buf))
            else:
                proc.stdin.write("M 10\n")
            proc.stdin.write("E h%d\n" % k)
            proc.stdin.flush()
            f = proc.stdout.readline().strip().split("|")
            if len(f) > 8 and f[8] == "D":
                dec, reason, newc = int(f[9]), f[11], float(f[15])
            else:
                dec, reason, newc = 0, "?", coeff
            out.append((k, int(f[3]), dec, reason, newc))
            coeff = newc
    finally:
        proc.stdin.close(); proc.wait(timeout=20)
    return out


def p2(prof, exe, reps, days, lag_name, seed=11):
    rng = random.Random(seed)
    total = bad = steps_total = 0
    first = None
    for _ in range(reps):
        draw = draw_sequence(prof, rng, days, 1.0, 0.6)
        comp = compiled_closed_loop(prof, exe, draw, lag_name, days, BASE_COEFF)
        port = simulate(prof, NOW, lag_name, draw, [days * 24])
        portlog = {k: why for k, why in port["log"]}
        portsteps = {t: d for t, d in port["steps"]}
        c = BASE_COEFF
        for k, counted, dec, reason, newc in comp:
            total += 1
            pw = portlog.get(k, "day_not_counted")
            pdec = 1 if (k in portsteps and portsteps[k] > 0) else -1 if (k in portsteps) else 0
            if dec: steps_total += 1
            ok = (dec == pdec) and (reason == pw if k in portlog else reason == "day_not_counted") and abs(newc - (c + portsteps.get(k, 0.0))) < 1e-4
            c = newc
            if not ok:
                bad += 1
                if first is None: first = (k, (dec, reason, newc), (pdec, pw, c))
    return total, bad, steps_total, first


def cmd_proofs(a):
    if a.mutant:
        {"band": lambda: K.update(band=0.8), "step": lambda: K.update(step_now=0.06), "floatmin": lambda: K.update(floatmin_ticks=60),
         "veto": lambda: K.update(veto=False)}[a.mutant]()
    with tempfile.TemporaryDirectory() as td:
        exe = compiled_exe(td)
        profs = load_profiles(list(ALL_RUNS), td)
        t, b, seen, det = p1(profs)
        print("P1 open loop vs compiled block (rule now): %d hour rows, %d mismatches; reasons seen %s" % (t, b, dict(sorted(seen.items()))))
        for d in det[:5]: print("   mismatch", d)
        bad = b
        for lag in ("L0", "L66"):
            for name in ("indigo b496", "marcel b452 (fine)"):
                t2, b2, s2, first = p2(profs[name], exe, a.reps, a.days, lag)
                print("P2 closed loop %s %-20s: %d hours, %d compiled steps, %d mismatches %s" % (lag, name, t2, s2, b2, first or ""))
                bad += b2
        for tag, pr_base in (("", None),):
            pass
        for name in ("indigo b496", "marcel b452 (fine)"):
            for tag, pr in probe_profiles(profs[name]):
                t2, b2, s2, first = p2(pr, exe, a.reps, a.days, "L66")
                print("P2 closed loop L66 %-28s %-20s: %d hours, %d compiled steps, %d mismatches %s" % (tag, name, t2, s2, b2, first or ""))
                bad += b2
        print("RESULT", "GREEN" if bad == 0 else "RED (%d mismatches)" % bad, "mutant=%s" % a.mutant)
    return 1 if bad else 0


def cmd_plantcheck(a):
    """Plant check (architect F2): on the simulated FINE house the compiled rule must step about as often as the real fine-house runs did.
    Real: marcel b452 and marcel b428 (the two recorded fine houses): 13 + 15 = 28 counted hours, 0 tuner steps. The simulation runs the same
    number of counted hours (about 50 recorded-sequence hours) and counts steps per run."""
    with tempfile.TemporaryDirectory() as td:
        profs = load_profiles(["marcel b452 (fine)"], td)
    prof = profs["marcel b452 (fine)"]
    cfg = Cfg("NOW", rule="now")
    print("real fine-house runs: marcel b452 13 counted hours + marcel b428 15 counted hours = 28 counted hours, tuner steps 0")
    for sd in a.sds:
        zero = steps = counted = 0
        for r in range(a.reps):
            rng = random.Random("plantcheck|%d" % r)
            o = simulate(prof, cfg, "L0", draw_sequence(prof, rng, 28, sd, 0.6), [50])
            zero += (o[50]["steps"] == 0); steps += o[50]["steps"]
        print("sd %.2f: %d runs, P(no step in 50 h) = %.2f, mean steps = %.2f, counted hours per run %.1f"
              % (sd, a.reps, zero / a.reps, steps / a.reps, o["counters"]["counted"] if a.reps else 0))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pc = sub.add_parser("plantcheck")
    pc.add_argument("--reps", type=int, default=300)
    pc.add_argument("--sds", type=float, nargs="+", default=[0.0, 0.3, 0.6, 1.0])
    pr = sub.add_parser("proofs")
    pr.add_argument("--mutant", choices=["band", "step", "floatmin"])
    pr.add_argument("--reps", type=int, default=3)
    pr.add_argument("--days", type=int, default=14)
    gr = sub.add_parser("grid")
    gr.add_argument("--out", required=True)
    gr.add_argument("--tag", default="run")
    gr.add_argument("--reps", type=int, default=300)
    gr.add_argument("--lags", default="L66,L2M")
    gr.add_argument("--cells", choices=["baselines", "after", "full", "notune"], default="after")
    gr.add_argument("--sd", type=float, default=0.6)
    gr.add_argument("--workers", type=int, default=4)
    gr.add_argument("--normalprio", action="store_true", help="do not lower the priority (default: below normal)")
    gr.add_argument("--profiles-out", help="write the plant profiles to a pickle (needs the compiler and the field data)")
    gr.add_argument("--profiles-in", help="read the plant profiles from that pickle: no compiler, no field data needed")
    gr.add_argument("--chunk", type=int, default=25)
    a = ap.parse_args()
    if a.cmd == "proofs":
        sys.exit(cmd_proofs(a))
    if a.cmd == "plantcheck":
        sys.exit(cmd_plantcheck(a) or 0)
    cmd_grid(a)


if __name__ == "__main__":
    main()
