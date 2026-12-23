#!/usr/bin/env python3
"""Thermal characterisation of a house from OpenTherm gateway data (TASK-3729.1).

Estimates per house: the heat-loss coefficient H (kW/K) from a daily energy signature, the cooling coefficient
k (1/h) from flame-off stretches at night, the heat capacity C = H / k (kWh/K), the time constant tau = 1 / k,
the holding power and cost, and the energy per burn. Checks which boiler power model matches the gas meter.
Design, formulas and quality gates: docs/field-tests/thermal-characterisation-protocol.md.

Inputs (one of the first two, the rest optional):
  --bundle DIR      a dl-remote-telemetry run folder (reads raw/batches.jsonl, decodes with tools/remote-telemetry/otrec.py)
  --otframes FILE   OpenTherm frames in the replay layout (export_batches.py / decode_all.py / synth_house.py)
  --satlog FILE     SATTICK lines (ISO time, tab, SATTICK text) for room= and out= when MsgID 24/27 are missing
  --gas FILE        gas-meter readings, CSV with header time,m3 (cumulative); time ISO with offset, or local in --tz
  --exclude FILE    days to leave out, one ISO date (local day start) per line, # comments allowed

    python tools/thermal/thermal_fit.py --bundle <run-dir> --gas gas.csv --out report.md --json result.json

Power models (protocol section 3):
  A  firmware today: P = rel% / 100 * capacity, 0 kW at rel 0 % (SATcontrol.ino:6399-6404)
  B  OpenTherm MsgID 17 definition: P = Pmin + rel% / 100 * (Pmax - Pmin), Pmin = minmod% * Pmax (MsgID 15)
  C  the best of A and B, scaled to the gas meter: heat = a * E * efficiency, with a from gas = a*E_CH + b*E_DHW + c

The data is pseudonymous consent data: write reports under OTGW-field-data, never into the repository.
numpy only (the TASK-1883 choice).
"""
import argparse
import base64
import datetime as dt
import json
import math
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MUTANT = os.environ.get("THERMAL_MUTANT", "")       # tests only: no_intercept | model_a

STATUS_MAX_AGE_MS = 300_000       # a status older than this makes the time unknown (a gap)
MIN_DELTA_K = 2.0                 # SAT_THERMAL_MIN_DELTA, SATcontrol.ino:161
OFF_MIN_S = 3600                  # a cool-down stretch is at least 60 min flame off
OFF_SKIP_S = 1800                 # and its first 30 min are skipped (heat still in the radiators)
WIN_S = 1200                      # rate windows of 20 min inside a stretch
NIGHT = (0.0, 6.0)                # local hours for the cool-downs (no sun)
BOOT_N = 2000
PLAUSIBLE_A = (0.95, 1.35)       # gas per delivered heat: 1 / efficiency of a working boiler, with margin
PLAUSIBLE_C_SHARE = 0.15         # constant term at most 15 % of the mean daily gas
BLOCK_DAYS = 3


# ---------------------------------------------------------------- input
def frame_fields(f):
    return (f >> 28) & 7, (f >> 16) & 0xFF, f & 0xFFFF


def s88(v):
    return (v - 0x10000 if v & 0x8000 else v) / 256.0


def read_otframes(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 4:
                continue
            t = dt.datetime.fromisoformat(parts[0]).timestamp() * 1000.0
            out.append((int(t), parts[2], int(parts[3], 16)))
    return out


def read_satlog(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if "SATTICK" not in line:
                continue
            ts, _, text = line.partition("\t")
            out.append((int(dt.datetime.fromisoformat(ts.strip()).timestamp() * 1000), text))
    return out


def read_bundle(run_dir):
    sys.path.insert(0, os.path.join(HERE, "..", "remote-telemetry"))
    import otrec  # noqa: E402
    frames, ticks = [], []
    with open(os.path.join(run_dir, "raw", "batches.jsonl"), encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("payload") is None or r.get("t0") is None:
                continue
            sec = otrec.unpack_mix(int(r["t0"]), otrec.record_payload(int(r["fmt"]), base64.b64decode(r["payload"])))
            for t, letter, f in sec.get(otrec.SEC_OT, []):
                frames.append((int(t), letter, int(f)))
            for t, _fi, text in otrec.sat_decode(int(r["t0"]), sec.get(otrec.SEC_SAT, b"")):
                ticks.append((int(t), text))
    frames.sort(key=lambda x: x[0])      # stable: frames within one millisecond keep their received order
    ticks.sort(key=lambda x: x[0])
    return frames, ticks


def tick_value(text, key):
    i = text.find(" " + key + "=")
    if i < 0:
        return None
    v = text[i + len(key) + 2:].split(" ", 1)[0].strip()
    try:
        x = float(v)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def read_gas(path, tz):
    rows = []
    with open(path, encoding="utf-8") as fh:
        header = fh.readline().strip().lower().split(",")
        it, im = header.index("time"), header.index("m3")
        for line in fh:
            p = line.strip().split(",")
            if len(p) <= max(it, im) or not p[it]:
                continue
            ts = dt.datetime.fromisoformat(p[it])
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=tz)
            rows.append((ts.timestamp() * 1000.0, float(p[im])))
    rows.sort()
    return np.array(rows) if rows else None


# ---------------------------------------------------------------- series from frames
class Series:
    """The boiler and room values the analysis needs, from frames and SAT ticks."""

    def __init__(self, frames, ticks):
        self.status = []                  # (t, burning, ch, dhw)
        self.rel = []                     # (t, rel %)
        self.id15 = []                    # (t, pmax kW, minmod %)
        room, out, room_t, out_t = [], [], [], []
        for t, letter, f in frames:
            mt, did, val = frame_fields(f)
            from_boiler = letter in ("B", "A") and mt in (4, 5)          # READ_ACK / WRITE_ACK carry the boiler's value
            if did == 0 and from_boiler:
                lo = val & 0xFF
                self.status.append((t, bool(lo & 8), bool(lo & 2), bool(lo & 4)))
            elif did == 17 and from_boiler:
                self.rel.append((t, s88(val)))
            elif did == 15 and from_boiler:
                self.id15.append((t, val >> 8, val & 0xFF))
            elif did == 24 and mt in (1, 4, 5):                          # thermostat WRITE_DATA or its acknowledgement
                room_t.append(t); room.append(s88(val))
            elif did == 27 and from_boiler:
                out_t.append(t); out.append(s88(val))
        self.room_src = "MsgID 24" if room_t else None
        self.out_src = "MsgID 27" if out_t else None
        if not room_t or not out_t:
            for t, text in ticks:
                if not room_t or self.room_src == "SATTICK room=":
                    v = tick_value(text, "room")
                    if v is not None:
                        room_t.append(t); room.append(v); self.room_src = "SATTICK room="
                if not out_t or self.out_src == "SATTICK out=":
                    v = tick_value(text, "out")
                    if v is not None:
                        out_t.append(t); out.append(v); self.out_src = "SATTICK out="
        self.room = (np.array(room_t, float), np.array(room, float))
        self.out = (np.array(out_t, float), np.array(out, float))
        self.status.sort(key=lambda x: x[0])
        self.rel.sort(key=lambda x: x[0])
        self.pmax_seen = max((p for _t, p, _m in self.id15), default=0)
        self.minmod_seen = max((m for _t, _p, m in self.id15), default=0)


def power(model, burning, dhw, rel, pmax, pmin, cap, dhw_cap):
    if not burning:
        return 0.0
    if model == "A":
        c = dhw_cap if (dhw and dhw_cap) else cap
        return rel / 100.0 * c if rel > 0 else 0.0
    if pmax <= 0:
        return float("nan")
    return pmin + rel / 100.0 * (pmax - pmin)


def integrate(s, day_edges, cap, dhw_cap, pmax_arg, minmod_arg):
    """Per day: CH and DHW energy (kWh) for models A and B, unknown time (h), burns. Splits at day edges."""
    nd = len(day_edges) - 1
    E = {m: {"ch": np.zeros(nd), "dhw": np.zeros(nd)} for m in ("A", "B")}
    unknown_h = np.zeros(nd)
    pmax = pmax_arg or s.pmax_seen or 0.0
    minmod = minmod_arg if minmod_arg is not None else s.minmod_seen
    pmin = pmax * minmod / 100.0 if (pmax and minmod) else 0.0
    model_b_ok = bool(pmax and minmod)
    # merged event stream: status and modulation updates
    ev = [(t, 0, (b, c, d)) for t, b, c, d in s.status] + [(t, 1, r) for t, r in s.rel]
    ev.sort(key=lambda e: (e[0], e[1]))
    st, st_t, rel = None, None, 0.0
    burns, cur = [], None            # flame-on runs for CH: (t_start, t_end, kWh_A, kWh_B)
    edges = day_edges

    def add(t_a, t_b, burning, dhw, r, known):
        # split [t_a, t_b) over the days it covers
        i = int(np.searchsorted(edges, t_a, side="right") - 1)
        while t_a < t_b and 0 <= i < nd:
            seg_end = min(t_b, edges[i + 1])
            h = (seg_end - t_a) / 3_600_000.0
            if not known:
                unknown_h[i] += h
            else:
                for m in ("A", "B"):
                    p = power(m, burning, dhw, r, pmax, pmin, cap, dhw_cap)
                    if m == "B" and not model_b_ok:
                        p = float("nan")
                    E[m]["dhw" if dhw else "ch"][i] += p * h
            t_a = seg_end
            i += 1

    t_prev = edges[0]
    for t, kind, val in ev:
        if t < edges[0]:
            if kind == 0:
                st, st_t = val, t
            else:
                rel = val
            continue
        if t > edges[-1]:
            break
        known = st is not None and (t_prev - st_t) <= STATUS_MAX_AGE_MS
        if st is not None:
            add(t_prev, t, st[0], st[2], rel, known)
            if known and st[0] and not st[2] and cur is not None:
                h = (t - t_prev) / 3_600_000.0
                cur[2] += power("A", True, False, rel, pmax, pmin, cap, dhw_cap) * h
                cur[3] += (power("B", True, False, rel, pmax, pmin, cap, dhw_cap) if model_b_ok else float("nan")) * h
        else:
            add(t_prev, t, False, False, 0.0, False)
        if kind == 0:
            new_ch_burn = val[0] and not val[2]
            old_ch_burn = st is not None and st[0] and not st[2]
            if new_ch_burn and not old_ch_burn:
                cur = [t, None, 0.0, 0.0]
            elif old_ch_burn and not new_ch_burn and cur is not None:
                cur[1] = t
                burns.append(tuple(cur))
                cur = None
            st, st_t = val, t
        else:
            rel = val
        t_prev = t
    if st is not None and t_prev < edges[-1]:
        add(t_prev, edges[-1], st[0], st[2], rel, (edges[-1] - st_t) <= STATUS_MAX_AGE_MS)
    return E, unknown_h, burns, {"pmax_kW": pmax, "minmod_pct": minmod, "pmin_kW": pmin, "model_b_ok": model_b_ok}


# ---------------------------------------------------------------- statistics
def ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    ss = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - float(np.sum(res ** 2)) / ss if ss > 0 else float("nan")
    return beta, res, r2


def block_bootstrap(n, rng, block=BLOCK_DAYS):
    nb = int(math.ceil(n / block))
    starts = rng.integers(0, max(1, n - block + 1), nb)
    idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
    return np.clip(idx, 0, n - 1)


def signature(x, y, rng):
    """E = H * x - G with x = 24 * dT (Kh). Returns H, G, R2 and bootstrap samples of H and G."""
    if MUTANT == "no_intercept":
        X = x[:, None]
    else:
        X = np.column_stack([x, -np.ones_like(x)])
    beta, res, r2 = ols(X, y)
    hs, gs = [], []
    for _ in range(BOOT_N):
        i = block_bootstrap(len(x), rng)
        b, *_ = np.linalg.lstsq(X[i], y[i], rcond=None)
        hs.append(b[0]); gs.append(b[1] if len(b) > 1 else 0.0)
    g = float(beta[1]) if len(beta) > 1 else 0.0
    return float(beta[0]), g, r2, float(np.std(res, ddof=1)), np.array(hs), np.array(gs)


def cooldowns(s, tz, t_lo, t_hi):
    """Rate windows inside flame-off night stretches: list of (night key, dT mean, rate K/h)."""
    rt, rv = s.room
    ot, ov = s.out
    if len(rt) < 10 or len(ot) < 10:
        return []
    off = []                                  # (start, end) of flame-off stretches with a known status
    prev = None
    for t, burning, _ch, _dhw in s.status:
        if prev is not None:
            pt, pb = prev
            if not pb and t - pt <= STATUS_MAX_AGE_MS:
                if off and off[-1][1] == pt and off[-1][2]:
                    off[-1] = (off[-1][0], t, True)
                else:
                    off.append((pt, t, True))
        prev = (t, burning)
    wins = []
    for a, b, _ in off:
        if b - a < OFF_MIN_S * 1000:
            continue
        w0 = a + OFF_SKIP_S * 1000
        while w0 + WIN_S * 1000 <= b:
            w1 = w0 + WIN_S * 1000
            mid = dt.datetime.fromtimestamp((w0 + w1) / 2000.0, tz)
            hod = mid.hour + mid.minute / 60.0
            if NIGHT[0] <= hod < NIGHT[1] and t_lo <= w0 and w1 <= t_hi:
                i0, i1 = np.searchsorted(rt, w0), np.searchsorted(rt, w1)
                j0, j1 = np.searchsorted(ot, w0), np.searchsorted(ot, w1)
                if i1 - i0 >= 5 and j1 - j0 >= 1:
                    tt = (rt[i0:i1] - w0) / 3_600_000.0
                    slope = np.polyfit(tt, rv[i0:i1], 1)[0]
                    dT = float(np.mean(rv[i0:i1]) - np.mean(ov[j0:j1]))
                    if dT >= MIN_DELTA_K:
                        night = (mid - dt.timedelta(hours=12)).date().isoformat()
                        wins.append((night, dT, float(slope)))
            w0 = w1
    return wins


def fit_k(wins, rng):
    """rate = -k * dT + g over all windows; bootstrap by night. Returns k, g, samples of k, nights."""
    if len(wins) < 3:
        return float("nan"), float("nan"), np.array([]), 0
    nights = sorted({w[0] for w in wins})
    by = {n: [w for w in wins if w[0] == n] for n in nights}

    def fit(ws):
        dT = np.array([w[1] for w in ws]); r = np.array([w[2] for w in ws])
        if MUTANT == "no_intercept":
            b, *_ = np.linalg.lstsq(-dT[:, None], r, rcond=None)
            return float(b[0]), 0.0
        b, *_ = np.linalg.lstsq(np.column_stack([-dT, np.ones_like(dT)]), r, rcond=None)
        return float(b[0]), float(b[1])

    k, g = fit(wins)
    ks = []
    for _ in range(BOOT_N):
        pick = rng.choice(len(nights), len(nights))
        ws = [w for p in pick for w in by[nights[p]]]
        ks.append(fit(ws)[0])
    return k, g, np.array(ks), len(nights)


def pct(a, q):
    a = a[np.isfinite(a)]
    return float(np.percentile(a, q)) if len(a) else float("nan")


# ---------------------------------------------------------------- analysis
def analyse(frames, ticks, gas, tz, args):
    s = Series(frames, ticks)
    if not s.status:
        raise SystemExit("no MsgID 0 status frames from the boiler: nothing to analyse")
    t_first, t_last = s.status[0][0], s.status[-1][0]
    first = dt.datetime.fromtimestamp(t_first / 1000.0, tz)
    d0 = first.replace(hour=args.day_start, minute=0, second=0, microsecond=0)
    if d0.timestamp() * 1000 < t_first:
        d0 += dt.timedelta(days=1)
    edges, d = [], d0
    while d.timestamp() * 1000 <= t_last:
        edges.append(d.timestamp() * 1000.0)
        d = (d + dt.timedelta(days=1, hours=2)).replace(hour=args.day_start)      # DST-safe local day start
    edges = np.array(edges)
    if len(edges) < 3:
        raise SystemExit("less than two whole days of data")
    nd = len(edges) - 1
    days = [dt.datetime.fromtimestamp(e / 1000.0, tz).date().isoformat() for e in edges[:-1]]

    E, unknown_h, burns, pm = integrate(s, edges, args.capacity, args.dhw_capacity, args.pmax, args.minmod)

    # daily mean dT from room and outside samples
    rt, rv = s.room
    ot, ov = s.out
    dTd = np.full(nd, np.nan)
    for i in range(nd):
        a, b = edges[i], edges[i + 1]
        r = rv[(rt >= a) & (rt < b)]
        o = ov[(ot >= a) & (ot < b)]
        if len(r) >= 100 and len(o) >= 20:
            dTd[i] = float(np.mean(r) - np.mean(o))

    gas_kwh = np.full(nd, np.nan)
    if gas is not None and len(gas) >= 2:
        m3 = np.interp(edges, gas[:, 0], gas[:, 1], left=np.nan, right=np.nan)
        inside = (edges >= gas[0, 0]) & (edges <= gas[-1, 0])
        m3[~inside] = np.nan
        gas_kwh = np.diff(m3) * args.kwh_per_m3

    excluded = set(args.exclude_days)
    valid = np.array([(unknown_h[i] < 2.0 and np.isfinite(dTd[i]) and days[i] not in excluded) for i in range(nd)])
    rng = np.random.default_rng(1)
    out = {"days_total": nd, "days": days, "room_source": s.room_src, "outside_source": s.out_src,
           "power": pm, "capacity_kW": args.capacity, "efficiency": args.efficiency,
           "kwh_per_m3": args.kwh_per_m3, "mutant": MUTANT or None}

    # power-model check against the gas meter (Q1)
    check = {}
    gv = valid & np.isfinite(gas_kwh)
    for m in ("A", "B"):
        ech, edhw = E[m]["ch"], E[m]["dhw"]
        ok = gv & np.isfinite(ech) & np.isfinite(edhw)
        if ok.sum() >= 5:
            X = np.column_stack([ech[ok], edhw[ok], np.ones(ok.sum())])
            beta, res, r2 = ols(X, gas_kwh[ok])
            ratio = gas_kwh[ok] / np.maximum(ech[ok] + edhw[ok], 1e-6)
            check[m] = {"n": int(ok.sum()), "a_gas_per_ch_heat": float(beta[0]), "b_gas_per_dhw_heat": float(beta[1]),
                        "c_kWh_per_day": float(beta[2]), "r2": r2, "resid_sd_kWh": float(np.std(res, ddof=3)),
                        "ratio_median": float(np.median(ratio)), "ratio_p10": pct(ratio, 10), "ratio_p90": pct(ratio, 90)}
            # A high R2 alone proves nothing: a model that is wrong by a load-dependent factor still correlates with
            # gas. Physical: gas per heat a near 1/efficiency and no large constant c.
            c_ = check[m]
            c_["plausible"] = bool(PLAUSIBLE_A[0] <= c_["a_gas_per_ch_heat"] <= PLAUSIBLE_A[1]
                                   and abs(c_["c_kWh_per_day"]) <= PLAUSIBLE_C_SHARE * float(np.mean(gas_kwh[ok])))
    out["power_check"] = check
    if check:
        best = max(check, key=lambda m: (check[m]["plausible"], check[m]["r2"], -check[m]["resid_sd_kWh"]))
        out["power_verdict"] = (f"model {best}" if check[best]["plausible"]
                                else f"no model is physically plausible; using {best} (best R2), treat H as suspect")
        if MUTANT == "model_a":
            best = "A"
        e_heat = E[best]["ch"] * check[best]["a_gas_per_ch_heat"] * args.efficiency
        if MUTANT == "model_a":
            e_heat = E["A"]["ch"]
        out["energy_model"] = f"C (model {best} calibrated to the gas meter, efficiency {args.efficiency})"
    else:
        best = "B" if pm["model_b_ok"] and MUTANT != "model_a" else "A"
        e_heat = E[best]["ch"]
        out["energy_model"] = f"{best} (not calibrated: no usable gas data)"
    out["daily"] = [{"day": days[i], "valid": bool(valid[i]), "unknown_h": round(float(unknown_h[i]), 2),
                     "dT": None if not np.isfinite(dTd[i]) else round(float(dTd[i]), 2),
                     "E_A_ch": round(float(E["A"]["ch"][i]), 2), "E_A_dhw": round(float(E["A"]["dhw"][i]), 2),
                     "E_B_ch": None if not np.isfinite(E["B"]["ch"][i]) else round(float(E["B"]["ch"][i]), 2),
                     "E_B_dhw": None if not np.isfinite(E["B"]["dhw"][i]) else round(float(E["B"]["dhw"][i]), 2),
                     "E_heat": None if not np.isfinite(e_heat[i]) else round(float(e_heat[i]), 2),
                     "gas_kWh": None if not np.isfinite(gas_kwh[i]) else round(float(gas_kwh[i]), 2)}
                    for i in range(nd)]

    # energy signature (Q2)
    sv = valid & np.isfinite(e_heat)
    x, y = 24.0 * dTd[sv], e_heat[sv]
    if len(x) >= 5:
        H, G, r2, sd, hs, gs = signature(x, y, rng)
        out["signature"] = {"n_days": int(len(x)), "H_kW_per_K": H, "H_W_per_K": H * 1000, "H_p2_5": pct(hs, 2.5),
                            "H_p97_5": pct(hs, 97.5), "G_kWh_per_day": G, "G_p2_5": pct(gs, 2.5), "G_p97_5": pct(gs, 97.5),
                            "r2": r2, "resid_sd_kWh": sd, "dT_sd_K": float(np.std(dTd[sv], ddof=1)),
                            "dT_mean_K": float(np.mean(dTd[sv]))}
    else:
        hs = np.array([])

    # cooling (Q3)
    wins = cooldowns(s, tz, edges[0], edges[-1])
    k, g, ks, nn = fit_k(wins, rng)
    out["cooling"] = {"windows": len(wins), "nights": nn, "k_per_h": k, "k_p2_5": pct(ks, 2.5), "k_p97_5": pct(ks, 97.5),
                      "g_K_per_h": g}
    weekly = {}
    for w in wins:
        wk = dt.date.fromisoformat(w[0]).isocalendar()[1]
        weekly.setdefault(wk, []).append(w)
    wk_k = {}
    for wk, ws in weekly.items():
        if len({w[0] for w in ws}) >= 2:
            kk, *_ = fit_k(ws, np.random.default_rng(2))
            wk_k[str(wk)] = kk
    out["cooling"]["k_per_week"] = wk_k

    # derived
    if "signature" in out and np.isfinite(k) and k > 0:
        H = out["signature"]["H_kW_per_K"]
        n = min(len(hs), len(ks))
        cs = hs[:n] / ks[:n]
        out["derived"] = {"C_kWh_per_K": H / k, "C_p2_5": pct(cs, 2.5), "C_p97_5": pct(cs, 97.5), "tau_h": 1.0 / k,
                          "tau_p2_5": pct(1.0 / ks, 2.5), "tau_p97_5": pct(1.0 / ks, 97.5)}
        G = out["signature"]["G_kWh_per_day"]
        p_hold = H * args.hold_dT - G / 24.0
        out["holding"] = {"dT_K": args.hold_dT, "P_hold_kW": p_hold, "heat_kWh_per_day": 24 * p_hold,
                          "gas_kWh_per_day": 24 * p_hold / args.efficiency,
                          "gas_m3_per_day": 24 * p_hold / args.efficiency / args.kwh_per_m3,
                          "cost_per_day": (24 * p_hold / args.efficiency / args.kwh_per_m3 * args.gas_price)
                          if args.gas_price else None}

    # energy per burn (Q4)
    bm = best if best in ("A", "B") else "B"
    col = 2 if bm == "A" else 3
    durs = np.array([(b[1] - b[0]) / 60000.0 for b in burns if b[1]])
    kwh = np.array([b[col] for b in burns if b[1]])
    if len(durs):
        out["burns"] = {"model": bm, "n": int(len(durs)), "per_day": len(durs) / nd,
                        "minutes_p10": pct(durs, 10), "minutes_p50": pct(durs, 50), "minutes_p90": pct(durs, 90),
                        "kWh_p10": pct(kwh, 10), "kWh_p50": pct(kwh, 50), "kWh_p90": pct(kwh, 90),
                        "share_under_10_min": float(np.mean(durs < 10.0))}

    # gates
    sig = out.get("signature", {})
    der = out.get("derived", {})
    kw = [v for v in wk_k.values() if np.isfinite(v)]
    gates = {
        "G1": (int(valid.sum()) >= 21, f"{int(valid.sum())} usable days (>= 21)"),
        "G2": (sig.get("dT_sd_K", 0) >= 3.0, f"dT spread {sig.get('dT_sd_K', float('nan')):.2f} K (>= 3)"),
        "G3": (sig.get("H_kW_per_K", -1) > 0 and 0 <= sig.get("G_kWh_per_day", -1) <= 0.5 * float(np.mean(y)) if len(y) else False,
               f"H {sig.get('H_kW_per_K', float('nan')):.3f} kW/K, G {sig.get('G_kWh_per_day', float('nan')):.1f} kWh/day"),
        "G4": (nn >= 10 and len(kw) >= 2 and (max(kw) - min(kw)) / max(1e-9, float(np.mean(kw))) < 0.25,
               f"{nn} nights, weekly k {', '.join(f'{v:.4f}' for v in kw) or 'none'}"),
        "G5": (2.0 <= der.get("C_kWh_per_K", -1) <= 40.0, f"C {der.get('C_kWh_per_K', float('nan')):.1f} kWh/K (2 to 40)"),
    }
    out["gates"] = {k_: {"pass": bool(v[0]), "detail": v[1]} for k_, v in gates.items()}
    return out


# ---------------------------------------------------------------- report
def fmt(x, nd=3):
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{nd}f}"


def report(o, label):
    L = [f"# Thermal characterisation: {label}", "",
         "Exploratory field-test output (TASK-3729). Local only: consent data, never commit or publish per unit.", ""]
    sig, der, coo, hol = o.get("signature"), o.get("derived"), o["cooling"], o.get("holding")
    L += ["## Result", "", "| Quantity | Value | 95 % interval | Limited by |", "|---|---|---|---|"]
    if sig:
        L.append(f"| H, heat loss | {fmt(sig['H_W_per_K'], 0)} W/K | {fmt(sig['H_p2_5'] * 1000, 0)} to "
                 f"{fmt(sig['H_p97_5'] * 1000, 0)} | {sig['n_days']} days, dT spread {fmt(sig['dT_sd_K'], 1)} K, "
                 f"energy model {o['energy_model']} |")
        L.append(f"| G, free heat | {fmt(sig['G_kWh_per_day'], 1)} kWh/day | {fmt(sig['G_p2_5'], 1)} to "
                 f"{fmt(sig['G_p97_5'], 1)} | same fit; sun and people vary per day |")
    L.append(f"| k, cooling | {fmt(coo['k_per_h'], 4)} 1/h | {fmt(coo['k_p2_5'], 4)} to {fmt(coo['k_p97_5'], 4)} | "
             f"{coo['nights']} nights, {coo['windows']} windows of {WIN_S // 60} min, room sensor {o['room_source']} |")
    if der:
        L.append(f"| C, heat capacity | {fmt(der['C_kWh_per_K'], 1)} kWh/K | {fmt(der['C_p2_5'], 1)} to "
                 f"{fmt(der['C_p97_5'], 1)} | H and k together |")
        L.append(f"| tau | {fmt(der['tau_h'], 0)} h | {fmt(der['tau_p2_5'], 0)} to {fmt(der['tau_p97_5'], 0)} | k |")
    if hol:
        cost = "" if hol["cost_per_day"] is None else f", cost {hol['cost_per_day']:.2f} per day"
        L.append(f"| Holding at dT {hol['dT_K']} K | {fmt(hol['P_hold_kW'], 2)} kW | | H and G; gas "
                 f"{fmt(hol['gas_m3_per_day'], 2)} m3/day{cost} |")
    L += ["", "## Power model check (gas meter)", ""]
    pm = o["power"]
    L.append(f"MsgID 15: Pmax {fmt(pm['pmax_kW'], 1)} kW, minimum {fmt(pm['minmod_pct'], 0)} % "
             f"(Pmin {fmt(pm['pmin_kW'], 2)} kW); model A capacity {o['capacity_kW']} kW.")
    L.append("")
    if o["power_check"]:
        L += ["| Model | n days | gas per CH heat (a) | gas per DHW heat (b) | c kWh/day | R2 | resid sd kWh | gas/heat median (p10 to p90) | plausible |",
              "|---|---|---|---|---|---|---|---|---|"]
        for m, c in o["power_check"].items():
            L.append(f"| {m} | {c['n']} | {fmt(c['a_gas_per_ch_heat'])} | {fmt(c['b_gas_per_dhw_heat'])} | "
                     f"{fmt(c['c_kWh_per_day'], 2)} | {fmt(c['r2'])} | {fmt(c['resid_sd_kWh'], 2)} | "
                     f"{fmt(c['ratio_median'])} ({fmt(c['ratio_p10'])} to {fmt(c['ratio_p90'])}) | {'yes' if c['plausible'] else 'NO'} |")
        L.append("")
        L.append(f"Verdict: {o['power_verdict']}. Plausible means a between {PLAUSIBLE_A[0]} and {PLAUSIBLE_A[1]} "
                 f"(1/efficiency) and |c| at most {PLAUSIBLE_C_SHARE:.0%} of the mean daily gas; R2 alone does not decide.")
    else:
        L.append("No usable gas data: the energy is not calibrated and H scales with the power model's error.")
    b = o.get("burns")
    if b:
        L += ["", "## Energy per burn (central heating)", "",
              f"{b['n']} burns, {b['per_day']:.1f} per day; duration p10/p50/p90 {fmt(b['minutes_p10'], 1)}/"
              f"{fmt(b['minutes_p50'], 1)}/{fmt(b['minutes_p90'], 1)} min; energy {fmt(b['kWh_p10'], 2)}/"
              f"{fmt(b['kWh_p50'], 2)}/{fmt(b['kWh_p90'], 2)} kWh (model {b['model']}); "
              f"{b['share_under_10_min'] * 100:.0f} % shorter than 10 min."]
    L += ["", "## Quality gates", "", "| Gate | Pass | Detail |", "|---|---|---|"]
    for g, v in o["gates"].items():
        L.append(f"| {g} | {'yes' if v['pass'] else 'NO'} | {v['detail']} |")
    L += ["", "## Not verified", "",
          "- The house is treated as one zone with one sensor; C is a lumped value.",
          "- The efficiency is assumed, not measured: H and C scale with it.",
          "- Wind is not in the model.",
          "- Daily storage is assumed to cancel at the day boundary; large setbacks break that.",
          f"- Room temperature from {o['room_source']}, outside from {o['outside_source']}."]
    if o.get("mutant"):
        L.append(f"- MUTANT RUN: {o['mutant']}")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--bundle")
    src.add_argument("--otframes")
    ap.add_argument("--satlog")
    ap.add_argument("--gas")
    ap.add_argument("--exclude")
    ap.add_argument("--tz", default="Europe/Amsterdam")
    ap.add_argument("--day-start", type=int, default=4, help="local hour where a day starts (default 4)")
    ap.add_argument("--capacity", type=float, default=24.0, help="model A capacity, kW (firmware SATboilercapacity)")
    ap.add_argument("--dhw-capacity", type=float, default=0.0, help="model A DHW capacity, kW (0 = capacity)")
    ap.add_argument("--pmax", type=float, default=0.0, help="override MsgID 15 maximum, kW")
    ap.add_argument("--minmod", type=float, default=None, help="override MsgID 15 minimum modulation, %%")
    ap.add_argument("--efficiency", type=float, default=0.90, help="heat / gas, for model C (default 0.90)")
    ap.add_argument("--kwh-per-m3", type=float, default=9.77, help="gas calorific value (default 9.77, estimate)")
    ap.add_argument("--gas-price", type=float, default=0.0, help="price per m3 for the holding cost")
    ap.add_argument("--hold-dT", type=float, default=15.0)
    ap.add_argument("--label", default="unit")
    ap.add_argument("--out")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    tz = ZoneInfo(a.tz)
    if a.bundle:
        frames, ticks = read_bundle(a.bundle)
    else:
        frames = read_otframes(a.otframes)
        ticks = read_satlog(a.satlog) if a.satlog else []
    gas = read_gas(a.gas, tz) if a.gas else None
    a.exclude_days = []
    if a.exclude:
        with open(a.exclude, encoding="utf-8") as fh:
            a.exclude_days = [ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")]
    o = analyse(frames, ticks, gas, tz, a)
    text = report(o, a.label)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(o, fh, indent=1, default=float)
    return 0


if __name__ == "__main__":
    sys.exit(main())
