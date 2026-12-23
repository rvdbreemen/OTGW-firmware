# Thermal characterisation field test: protocol and analysis design (TASK-3729)

Status: draft for Robert's review, 2026-12-23. Nothing here changes firmware behaviour.

Goal: for each tester's house, determine from gateway data how much heat the house loses (H), how much
heat it stores (C), how fast it cools (tau), what it costs to hold it at temperature, and how much energy
goes into one burn. The gas meter is the ground truth.

Robert, interactive 08:44 UTC 2026-12-23: "Is er een manier om het thermisch vermogen te bepalen op basis
van het stookgedrag, het vermogen wat je in een stookbeurt stopt, wat het kost om het huis op temperatuur
te houden?" and "Ja, leuk, maar ik wil het uitgewerkt hebben, voor veld testen bij meerdere gebruikers."

## 1. Questions the test answers, and the decision each one changes

| # | Question | Result that changes a decision | Decision it feeds |
|---|---|---|---|
| Q1 | Which power model matches the gas meter: A (firmware today) or B (OpenTherm definition)? | Model A and model B differ from the gas meter by more than 10 % in opposite directions, on at least 3 of 5 houses | None left: Robert chose model B on 2026-12-23, and TASK-3730 changes `sat/power` and `sat/energy_total`. The field test checks that choice |
| Q2 | Can H be estimated to within ±15 % (95 %) from 4 to 6 weeks of gateway data? | Yes on at least 4 of 5 houses | TASK-3729.4: build the estimator, or stop |
| Q3 | Does C = H / k give plausible values (section 7, gate G5) with the cooling coefficient k the firmware already learns? | k is stable to within ±25 % from week to week | Whether k is good enough to use, or needs the offline fit |
| Q4 | What does the energy per burn look like at low load, per boiler? | Not a decision: a description for the SAT low-load work (TASK-1412) | Information only |

Noise floor: section 6 gives the expected interval for each duration. A difference between models that is
smaller than the 95 % interval of a house does not count for Q1.

## 2. Model

Single-zone, first-order (1R1C) house:

    C * dTin/dt = P_heat + G - H * (Tin - Tout)

- `H` is the heat-loss coefficient in W/K, through the building fabric and ventilation together.
- `C` is the effective heat capacity in kWh/K.
- `G` is the free heat (internal and solar).
- `P_heat` is the heat the boiler delivers to the space-heating circuit.

From this model:

- **Daily energy signature.** Integrated over one day, the stored heat cancels to first order, which gives
  `E_day = 24 * H * dT_day - G_day`. `dT_day` is the daily mean of `Tin - Tout`. Over N days, an OLS fit of
  `E_day` against `24 * dT_day` gives `H` as the slope and the mean daily free heat as minus the intercept.
  Use a 3-day moving-block bootstrap for the 95 % interval.
- **Cooling coefficient.** While the flame is off and the gains are small (at night): `k = (-dTin/dt) / (Tin - Tout) = H / C = 1 / tau`.
  The firmware already learns k as an EMA while SAT controls the boiler: `satUpdateThermalLearning()`,
  `src/OTGW-firmware/SATcontrol.ino:8280-8300`. It is published as `sat/thermal_coeff` and
  `sat/thermal_drop_rate` (`SATcontrol.ino:6038-6039`). For houses where SAT does not control, the tool
  computes k offline from the same flame-off stretches.
- **Derived values.**
  - `C = H / k`.
  - `tau = 1 / k`.
  - Holding power at a given dT: `P_hold = H * dT - G/24`.
  - Holding cost per day: `24 * P_hold / efficiency * gas price per kWh`.
- **Energy per burn.** The integral of `P_heat` from flame on to flame off (MsgID 0 slave status, flame bit).

The model is a simplification: one room sensor stands for the whole house, C is one lumped capacity, and
wind and ventilation make H vary. Sections 4 and 7 deal with that.

Earlier work: TASK-1883 tried VTherm's per-cycle model (`dT = g(Tout-Tin) + B u + q`) on 31.5 h of captures.
The full model failed its physical guard, and the 95 % interval was too wide to separate a coefficient of
1.12 from 1.8 (`docs/sat/research/heat-loss-identification-2026-11-13.md`). This test therefore uses weeks of
daily data and the gas meter instead of hours of cycle data.

## 3. Power models (the largest error source)

`P_heat` comes from the boiler's modulation, because OpenTherm carries no water flow rate.

| Model | Formula | Source |
|---|---|---|
| A, firmware today | `P = rel% / 100 * fBoilerCapacity`. Gives 0 kW while the flame burns at rel 0 %. | `SATcontrol.ino:6399-6404`; `fBoilerCapacity` is a user setting, default 24 kW (`SATtypes.h:605`) |
| B, OpenTherm definition | `P = Pmin + rel% / 100 * (Pmax - Pmin)`, with `Pmin = minmod% * Pmax` | MsgID 17 is "Percent modulation between min and max" (`docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1845`). MsgID 15 is "Maximum boiler capacity (kW) / Minimum boiler modulation level(%)" (`:2356`) |
| C, calibrated | model B times a per-house factor fitted to the gas meter: `gas_day = a * E_CH,day + b * E_DHW,day + c` | this test |

At low load, which is where SAT spends most of its time, the gap between A and B is largest. For a
24 kW boiler with a 20 % minimum, A gives 0 kW where B gives 4.8 kW.

Boilers are known to deviate from the specification: some report rel% against full capacity, and some do not
send MsgID 15 or send 0 in it. Q1 is therefore answered per boiler brand and model, not in general.

DHW: while the DHW bit of MsgID 0 is set, the energy counts as DHW, using `fDhwCapacity` if the user set it
(`SATcontrol.ino:6395-6397`). DHW gas also runs through the gas meter, so model C fits a separate coefficient
`b` for it instead of assuming a share.

## 4. Error sources and how the protocol controls them

| Source | Effect | Control in this protocol |
|---|---|---|
| Power model (section 3) | H off by 10 to 30 % or more | Calibrate against the gas meter (model C); answer Q1 |
| Free heat (sun, people, appliances) | Lowers E_day, so H comes out too low if ignored | Intercept in the fit; the event log marks unusual days (party, holiday) |
| Sun on the room sensor | k too low, false warming | Take k from night cool-downs only (00:00 to 06:00 local) |
| Heat still in the radiators after the flame goes off | Room still rises in the first minutes, so k too low | Start each cool-down 30 min after flame off; fall below `SAT_THERMAL_MIN_DROP` before a sample counts (the firmware does the same) |
| One room sensor | The room is not the house mean | Record the sensor location; report it next to the result |
| Stove, fireplace, second heat source | Free heat the model does not see | Event log; the firmware already stops learning in fireplace mode (`SATcontrol.ino`, TASK-1374); exclude those days |
| Setback and preheat | Stored heat does not cancel within one day | Daily balance runs from 04:00 to 04:00 local; days with a setpoint change larger than 2 K are flagged and tested with and without |
| Mild weather (small spread in dT) | Wide interval | Run in January and February; quality gate G2 (section 7) |
| Wind | H rises with wind | Report the daily mean wind from the weather events next to the residuals; no wind term in this test |
| Boiler efficiency | Gas is higher than heat | Model C fits the ratio; the efficiency does not need to be known |

## 5. Testers

- **Number.** At least 5 houses, at least 3 boiler brands. At least 1 house on SAT control and at least 1 on
  its own thermostat, because the tool works on the OpenTherm frames in both cases.
- **Hardware and firmware.** Firmware 2.x on an OTGW32 or an OTGW Classic with an ESP32-S3, with remote
  telemetry switched on (opt-in, `docs/telemetry/field-list.md`). Telemetry carries every OpenTherm frame,
  the SAT state and the weather events. That is enough for everything except the gas meter.
- **Boiler data, recorded once per tester:**
  - brand and model;
  - whether MsgID 15 arrives, and its value (shown in the web UI, OpenTherm monitor);
  - the `fBoilerCapacity`, `fDhwCapacity` and efficiency settings;
  - radiators or underfloor heating.
- **House data, recorded once, rough values are fine:**
  - house type and building year;
  - floor area;
  - energy label, if known;
  - where the room sensor hangs;
  - any second heat source.
- **Gas readings: a separate consent.** Gas-meter readings are not part of the telemetry consent ("What is
  sent", `docs/telemetry/field-list.md`; the S0 pulses are explicitly never written, `:42`). The tester sends
  them separately for this test, with their own short consent text that the coordinator approves. Two ways:
  - **Manual:** one reading per day at about the same time, in a CSV with date, time and m³.
  - **Automatic:** an export of the P1 or Home Assistant gas sensor at hourly resolution. This is preferred,
    because it allows a 04:00 boundary.
- **Event log:** a simple list with date, time and what happened: away, guests, stove lit, window open for a
  long time, setpoint changed, boiler service.

## 6. Duration and timing

4 to 6 weeks in January and February 2027. Monte Carlo of the daily fit:
- H = 150 W/K;
- dT_day normal around 13 K;
- free heat 8 kWh/day;
- 5 % energy noise;
- 4000 runs each.

The table gives the 95th percentile of the relative error in H:

| Days | dT spread 4 K, gains spread 3 kWh | dT spread 2 K (mild winter) | dT spread 4 K, gains spread 6 kWh (a lot of sun) |
|---|---|---|---|
| 7 | 26 % | 49 % | 41 % |
| 14 | 16 % | 29 % | 25 % |
| 21 | 12 % | 23 % | 20 % |
| 28 | 11 % | 20 % | 16 % |
| 42 | 8 % | 16 % | 14 % |

28 days reaches Q2's ±15 % only with a reasonable spread in dT. In a mild winter it takes 42 days, so the
test runs 4 weeks and extends to 6 weeks for houses that miss gate G2. The script is
`docs/field-tests/thermal-duration-mc.py` (fixed seed). Model assumptions: independent days, no setback, a linear house.

Telemetry logistics: one pull covers at most 8 days and the server keeps data for 30 days
(`.claude/skills/dl-remote-telemetry/SKILL.md`). Pull every unit weekly with an overlap of one day.

## 7. Analysis pipeline (TASK-3729.1)

The tool sits in `tools/thermal/` and uses numpy only, the library choice of TASK-1883. Per unit:

Usage: `python tools/thermal/thermal_fit.py --bundle <run-dir> --gas gas.csv --out report.md --json result.json` (or `--otframes` with `--satlog`). `tools/thermal/synth_house.py` writes a synthetic house with known H and C in the same formats; `tests/test_thermal_fit.py` checks that the tool recovers it. Reports go under OTGW-field-data, never into this repository.

1. **Decode** the telemetry bundle (`dl_telemetry.py`) or a capture into a time series:
   - MsgID 0 (flame, CH and DHW bits);
   - MsgID 15, 17 and 25 (flow);
   - MsgID 28 (return), when present;
   - MsgID 24 (room) or the SAT room temperature, and the outside temperature from MsgID 27 or the weather events;
   - the SAT ticks.
2. **Energy per day, from 04:00 to 04:00 local,** split into CH and DHW, under models A and B.
3. **Gas per day** from the readings, interpolated to 04:00.
4. **Power model check (Q1):**
   - the ratio of model energy to gas energy per day;
   - the fit `gas_day = a * E_CH + b * E_DHW + c` for models A and B;
   - per model: residual spread, R², n.
5. **Energy signature (Q2):** OLS of `E_CH,day` (model C) against `24 * dT_day`, giving H, G and a block-bootstrap 95 % interval.
6. **Cooling (Q3):**
   - night stretches with the flame off for at least 60 min and dT of at least `SAT_THERMAL_MIN_DELTA`;
   - the first 30 min skipped;
   - a log-linear fit of `Tin - Tout`, giving k per stretch, then the median and spread per week;
   - compared with the firmware's `sat/thermal_coeff` where SAT controls.
7. **Derived values:**
   - C = H / k and tau = 1 / k, with intervals propagated through the bootstrap;
   - P_hold and the daily cost at dT = 15 K (gas price as a parameter);
   - the energy-per-burn distribution split by flow temperature.
8. **Report:** one markdown file per unit under `OTGW-field-data/` (never committed), with a "limited by"
   line for each number (days, dT spread, gains, sensor, model) and a "not verified" section.

**Quality gates per unit.** A unit that fails a gate is reported, not dropped silently:

| Gate | Criterion |
|---|---|
| G1 | At least 21 usable days: telemetry gap under 2 h, gas readings present, no excluded event |
| G2 | Standard deviation of `dT_day` at least 3 K |
| G3 | `H > 0` and `G` between 0 and 50 % of the mean `E_day` |
| G4 | At least 10 night cool-downs, and week-to-week spread of k under 25 % |
| G5 | C between 2 and 40 kWh/K (plausibility band for a dwelling; an estimate, refined by the field data) |

**Red/green before any field data** (TASK-3729.1, AC 1): a synthetic 1R1C house with known H and C, driven
by a boiler model and a realistic weather series, goes through the same pipeline. The tool must recover H
and C to within 10 % on 28 days. A mutant with the sign of the gains term flipped must fail. A host test
that re-implements the code under test proves nothing about it: the pipeline under test is the real tool.

## 8. Privacy and data handling

- Telemetry is pseudonymous consent data: it stays local, is never committed, and no number or chart is
  published per unit (`.claude/skills/dl-remote-telemetry/SKILL.md`).
- Gas readings and house data are new personal data outside the telemetry consent. They need their own
  consent text and are stored together with the telemetry under `OTGW-field-data/`.
- The field report (TASK-3729.2) shows results per house under a number (house 1 to 5), without the
  telemetry id, location or anything else that identifies the household.
- A tester can leave at any time. Their local folder is then deleted.

## 9. Roles and order

1. Robert reviews this protocol (TASK-3729, AC 1).
2. TASK-3729.1: build the tool and pass the red/green test on the synthetic house, then run it once on one
   existing telemetry bundle.
3. Comms session: a call to testers in #alpha-testing, with text the coordinator approves, including the
   gas-reading consent.
4. TASK-3729.2: the test runs in January and February 2027, with weekly pulls; then the field report.
5. Robert decides TASK-3729.4 (estimator on the gateway or in Home Assistant). The power model is no longer
   open: Robert closed TASK-3729.3 on 2026-12-23, and TASK-3730 builds model B. If SAT is ever to use H or
   C, for example for morning preheat (TASK-2002), that is a question for Sergeant D first.

## 10. Open points for Robert

- Is a separate short consent for the gas readings acceptable, or should gas only come from testers who
  already run Home Assistant? Recommendation: both routes, the manual CSV as the fallback.
- Who recruits the testers, and is the alpha group large and varied enough for 3 boiler brands?
- Should the test also cover houses with a heat pump on OpenTherm? Recommendation: not in this round,
  because the power models differ.
