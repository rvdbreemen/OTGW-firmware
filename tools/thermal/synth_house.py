#!/usr/bin/env python3
"""Synthetic house for the thermal characterisation tool (TASK-3729.1).

A single-zone 1R1C house with a known heat-loss coefficient H and heat capacity C, heated by a modulating
OpenTherm boiler, written out in the same formats a real field test produces:

  otframes.log  OpenTherm frames in the replay layout of tools/remote-telemetry/export_batches.py
                (host_time ISO with offset, device_time, source letter, 8 hex digits), tab separated
  gas.csv       hourly cumulative gas-meter readings: time (ISO with offset), m3
  truth.json    the parameters the tool must recover

The boiler follows the OpenTherm definition of MsgID 17: relative modulation is the percentage between the
minimum and the maximum power (OpenTherm-Protocol-Specification-v4.2.md:1845), with MsgID 15 giving the
maximum in kW and the minimum in % (:2356). So the true heat is P = Pmin + rel/100 * (Pmax - Pmin).

    python tools/thermal/synth_house.py <out-dir> [--days 28] [--seed 7] [--H 0.15] [--C 6.0]

Deterministic for a given seed. No dependency beyond numpy.
"""
import argparse
import datetime as dt
import json
import math
import os

import numpy as np

STEP_S = 10                       # integration step
FRAME_EVERY_S = 30                # status, modulation, room and outside frames
ID15_EVERY_S = 300


def ot_frame(msg_type, data_id, value16):
    """32-bit OpenTherm frame with even parity in bit 31."""
    f = ((msg_type & 7) << 28) | ((data_id & 0xFF) << 16) | (value16 & 0xFFFF)
    if bin(f).count("1") % 2:
        f |= 1 << 31
    return f


def f88(x):
    return int(round(x * 256.0)) & 0xFFFF


READ_ACK, WRITE_DATA = 4, 1


def simulate(out_dir, days=28, seed=7, H=0.15, C=6.0, pmax=24.0, minmod=20.0, eff=0.92,
             kwh_per_m3=9.77, start="2027-01-04T04:00:00+00:00"):
    rng = np.random.default_rng(seed)
    t0 = dt.datetime.fromisoformat(start)
    n = int(days * 86400 / STEP_S)
    pmin = pmax * minmod / 100.0

    # Outdoor: daily means as an AR(1) walk around 4 C (spread of a few K), plus a diurnal swing.
    dmean = np.empty(days + 1)
    dmean[0] = 4.0
    for d in range(1, days + 1):
        dmean[d] = 4.0 + 0.7 * (dmean[d - 1] - 4.0) + rng.normal(0.0, 3.0)
    solar_peak = rng.uniform(0.0, 1.5, days + 1)          # kW, per day

    tin = 20.0
    flame = False
    integ = 0.0
    gas_kwh = 0.0
    os.makedirs(out_dir, exist_ok=True)
    fo = open(os.path.join(out_dir, "otframes.log"), "w", newline="\n")
    fg = open(os.path.join(out_dir, "gas.csv"), "w", newline="\n")
    fo.write("# synthetic house (tools/thermal/synth_house.py)\n")
    fg.write("time,m3\n")

    def emit(t, letter, frame):
        ts = t0 + dt.timedelta(seconds=t)
        fo.write(f"{ts.isoformat(timespec='milliseconds')}\t{ts.strftime('%H:%M:%S.%f')}\t{letter}\t{frame:08X}\n")

    last_state = None
    heat_ch = 0.0
    for i in range(n):
        t = i * STEP_S
        day = t // 86400
        hod = (t / 3600.0 + 4.0) % 24.0                   # start is 04:00
        tout = dmean[day] + 3.0 * math.sin((hod - 9.0) / 24.0 * 2 * math.pi)
        tset = 20.0 if 7.0 <= hod < 23.0 else 19.0
        gains = 0.35 + (0.30 if 18.0 <= hod < 23.0 else 0.0)
        if 9.0 <= hod < 16.0:
            gains += solar_peak[day] * math.sin((hod - 9.0) / 7.0 * math.pi)
        dhw = (7.5 <= hod < 7.5 + 8 / 60) or (19.5 <= hod < 19.5 + 8 / 60)

        # Room thermostat with modulation: on below tset - 0.2, off above tset + 0.2, PI above the minimum.
        if dhw:
            p_ch, p_boiler = 0.0, 18.0
        else:
            if not flame and tin < tset - 0.2:
                flame = True
            elif flame and tin > tset + 0.2:
                flame = False
                integ = 0.0
            if flame:
                integ += (tset - tin) * STEP_S / 3600.0
                p_ch = min(pmax, max(pmin, pmin + 6.0 * (tset + 0.2 - tin) + 2.0 * integ))
            else:
                p_ch = 0.0
            p_boiler = p_ch
        burning = dhw or flame
        rel = 0.0 if not burning else max(0.0, min(100.0, (p_boiler - pmin) / (pmax - pmin) * 100.0))

        tin += (p_ch + gains - H * (tin - tout)) / C * STEP_S / 3600.0
        heat_ch += p_ch * STEP_S / 3600.0
        if burning:
            gas_kwh += p_boiler / eff * STEP_S / 3600.0

        state = (burning, dhw)
        if t % FRAME_EVERY_S == 0 or state != last_state:
            status = (1 << 1 if (flame and not dhw) else 0) | (1 << 2 if dhw else 0) | (1 << 3 if burning else 0)
            emit(t, "B", ot_frame(READ_ACK, 0, status))
            emit(t, "B", ot_frame(READ_ACK, 17, f88(rel)))
        if t % FRAME_EVERY_S == 0:
            sensor = round(tin + rng.normal(0.0, 0.02), 2)
            emit(t, "T", ot_frame(WRITE_DATA, 24, f88(sensor)))
            emit(t, "B", ot_frame(READ_ACK, 27, f88(round(tout, 1))))
            emit(t, "B", ot_frame(READ_ACK, 25, f88(30.0 + 1.5 * p_boiler if burning else 25.0)))
        if t % ID15_EVERY_S == 0:
            emit(t, "B", ot_frame(READ_ACK, 15, (int(pmax) << 8) | int(minmod)))
        if t % 3600 == 0:
            ts = t0 + dt.timedelta(seconds=t)
            fg.write(f"{ts.isoformat()},{gas_kwh / kwh_per_m3:.3f}\n")
        last_state = state

    ts = t0 + dt.timedelta(seconds=n * STEP_S)
    fg.write(f"{ts.isoformat()},{gas_kwh / kwh_per_m3:.3f}\n")
    fo.close()
    fg.close()
    truth = {"H_kW_per_K": H, "C_kWh_per_K": C, "tau_h": C / H, "pmax_kW": pmax, "minmod_pct": minmod,
             "efficiency": eff, "kwh_per_m3": kwh_per_m3, "days": days, "seed": seed,
             "heat_ch_kWh": round(heat_ch, 2), "gas_kWh": round(gas_kwh, 2)}
    with open(os.path.join(out_dir, "truth.json"), "w") as f:
        json.dump(truth, f, indent=1)
    return truth


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir")
    ap.add_argument("--days", type=int, default=28)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--H", type=float, default=0.15, help="heat-loss coefficient, kW/K")
    ap.add_argument("--C", type=float, default=6.0, help="heat capacity, kWh/K")
    a = ap.parse_args()
    print(json.dumps(simulate(a.out_dir, a.days, a.seed, a.H, a.C), indent=1))


if __name__ == "__main__":
    main()
