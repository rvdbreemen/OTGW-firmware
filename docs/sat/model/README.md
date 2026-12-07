# SAT control-mode model (TASK-2978)

A TLA+ model of the firmware's SAT control-mode machine (OFF, CONTINUOUS, PWM, plus the cold-cutoff latch, the tolerance band, DHW and fault), checked with the TLC model checker. Each property is a rule from Sergeant D's register, cited by entry number only. A violation means the code and the register disagree, or the register does not cover the case. A violation leads to a question for Sergeant D, never to a direct code change (TASK-2978 AC3).

Files:
- `SatMode.tla`: the model.
- This README: tool choice, the transition table, the property list, the run and its results.

## Tool choice (AC1)

Primary sources (GitHub API and the projects' LICENSE files), read 2026-12-07:

| Tool | Licence | Maintenance | How timers are modelled | Verdict |
|---|---|---|---|---|
| TLC (tlaplus/tlaplus) | MIT | release v1.8.0 on 2026-12-06 | explicit state: timers become bounded counters | **chosen** |
| Apalache | Apache-2.0 | v0.63.0 on 2026-11-10 | symbolic (SMT/Z3), unbounded integers possible | not chosen |
| SPIN | BSD-3-Clause (LICENSE read; GitHub shows NOASSERTION) | last push 2026-11-03, no GitHub releases | Promela, bounded counters | not chosen |

Why TLC:
- One jar on Java 17, which is already installed; no C toolchain.
- The most active of the three.
- BFS gives the shortest counterexample, which is what a question for Sergeant D needs.

Why not the other two:
- Apalache adds unbounded integers. This finite machine with saturating counters does not need them, and Apalache needs type annotations and a larger install.
- SPIN generates C, so it needs gcc, and it has no releases.

The jar is not in the repository. Download `tla2tools.jar` from the official release https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0. Its sha256 is `28db9aefb82351b746c3d87cfab58a9c82ae704ebcc9ee7544b79e68462d6f1b`, equal to the digest of the release asset. TLC prints `TLC2 Version 2026.12.06.053005 (rev: ee917f6)`.

A lesson: the plan expected a tiny state space. Distinct states are indeed few: under 32k at depth 8. But each state has about 15k successors, because every input is chosen freely each step. So a full run of a rule that holds does not finish in 20 minutes; see "Results".

## Modelling choices

**One action.** A single `Step` action binds every input with `\E`: flame, DHW/fault, room band, flow band, request band, event and verdict. The state holds only what the firmware remembers, so the inputs do not multiply the stored states.

**Rules as assertions.** Each rule is an `Assert` inside the step, guarded by `Rule(name, cond, msg)`. The constant `Check` is the set of rules to check in a run. A run stops at the first violation and prints that trace.

**Timers.** Saturating counters in ticks:
- `flameAge` up to 10
- `offFor` up to 10 (10 = 600 s or more)
- `guard` up to 5
- `ovCnt`, `uhCnt` and `satCnt` up to their thresholds

**Constant `BandMinBurnHP`.** It is 3 (180 s, the code) or 10 (600 s): the band minimum burn for a heat pump, pending question Q-HPBAND1.

**Not modelled:** the PID, real temperatures, zones, the PWM duty calculation, the restart restore of the PWM flag, simulation mode and MQTT.

## Transition table

Code at wt-architect `0758b2330` (origin/dev of 2026-12-07 05:xx). Each row was drafted, checked by two refuting reviewers, then judged, and every disputed line was re-opened. Abbreviations: SC = SATcontrol.ino, SY = SATcycles.ino, CHE = SATchEnable.h, ST = SATtypes.h. Line numbers may have drifted since. The findings below were re-read at origin/dev fa7e4d5fe / fb61400a2.

| id | from | to | trigger | citations |
|---|---|---|---|---|
| R01 | (power-on) | OFF_INIT, then CONTINUOUS or (via CONTINUOUS) PWM(IDLE, entryPending) | initSAT() | SC:6404-6408, SC:6418-6420, SC:6429-6431, SC:4122-4127, SC:4088-4104, SC:1796-1814 |
| R02 | OFF_INIT / restored mode (SAT enabled) | same mode, gates open (control tick made due) | loop passes after boot | SC:4461-4478, SC:4454-4459, SC:4488-4505, SC:4515-4519, SC:4520-4531, SC:4545-4555, SC:8402-8407 |
| R03 | OFF (any variant) | CONTINUOUS | first due control tick with every gate passed | SC:8362-8380, SC:8392-8394, SC:8402-8407, SC:8469-8484, SC:4266-4273, SC:462, SC:8754 |
| R04 | any mode != OFF | (persist) saved PWM flag | every loop pass past the gates, and at a pause | SC:4134-4137, SC:4106-4114, SC:8413, SC:1832-1834 |
| R05 | CONTINUOUS | PWM (entryPending; the entry ON start R12 runs on the same tick) | sustained overshoot, control tick | SC:8803-8819, SY:1361-1402, SY:209-217, SY:221-225, SY:232-237, SY:36, ST:559, SC:1650-1657 |
| R06 | CONTINUOUS | PWM (entryPending) | end-of-cycle verdict at a flame-off edge: the loop edge detector (SC:8421-8425, after every gate) or, with bSimulation, satUpdateSimulation (SC:6542, called at SC:8388 before the trip, silence, OT-link and restart gates) | SC:8421-8425, SC:8388, SC:6490-6492, SC:6542, SY:1052-1056, SY:1119-1149, SY:1169, SY:1180-1185, SY:1236, SY:914-931, SY:957-961, SY:1026-1042 |
| R07 | PWM (any sub-state, paused included) | CONTINUOUS | at-max exit, control tick | SC:8741, SC:8750-8752, SC:8795-8801 |
| R08 | PWM ON (ON_WAIT or ON_LIT) | CONTINUOUS | sustained underheat, control tick (after the schedule) | SC:8832-8839, SY:1404-1449, SY:37, SY:41, SY:46 |
| R09 | PWM ON | CONTINUOUS | sustained saturation, control tick | SY:1451-1466, SY:47, SC:1586, SC:1616, SC:1780 |
| R10 | PWM (any sub-state, paused included) | CONTINUOUS | end-of-cycle verdict at a flame-off edge (same two sources as R06) | SY:1143, SY:1169, SY:914-947, SY:1043-1048, SC:1775, SC:6535, SC:6542 |
| R11 | PWM sub-state X | PWM.IDLE (entryPending kept, anchor = now) | schedule step with no flow temperature (control tick or DHW tick) | SC:1484-1494, SC:1769-1783, SC:1702-1704, SC:1689-1693, SC:8512 |
| R12 | PWM.IDLE or PWM.OFF (entry) | PWM.ON_LIT (flame burning) or PWM.ON_WAIT | first schedule step after entering PWM (entryPending) | SC:1469-1471, SC:1495-1504, SC:1643-1671, SC:1401-1420, SC:499-505, SY:192-197 |
| R13 | PWM.OFF (also PWM.IDLE, non-entry) | PWM.ON_WAIT / PWM.ON_LIT | schedule step (control tick, or a DHW tick in PWM, R26) | SC:1624, SC:1643-1671, SC:1589-1615, SY:440-447, SY:416-425, SC:490-497 |
| R14 | PWM (not ON) | PWM.ON_LIT or PWM.ON_WAIT (range 5: onTime = 2*period, offTime 0) | schedule step with duty >= dutyMax | SC:1559-1588, SC:1414-1418, SC:1549-1557, SC:507-513, SC:1264 |
| R15 | PWM.ON_WAIT | PWM.ON_LIT | schedule step sees the flame | SC:1549-1557, SC:1625-1627 |
| R16 | PWM.ON_WAIT | PWM.ON (timer running, no ignition anchor) | ignition wait expired (ranges 1-4 only) | SC:1249-1252, SC:1628-1641, SC:1532-1536 |
| R17 | PWM.ON_LIT (or ON without anchor) | PWM.OFF | schedule step, ON time over (ranges 1-4) | SC:1622-1642, SC:1456-1465, SC:1247-1248 |
| R18 | PWM (ON phase or OFF), not paused | PWM same sub-state + PAUSED (an ON phase becomes OFF, anchor = now) | heater OFF on a tick: cold cutoff (SC:8890), valves closed (SC:8648), summer simmer (SC:8630) | SC:1816-1857, SC:1471, SC:8626-8658, SC:8876-8892, SC:8927 |
| R19 | PWM + PAUSED | PWM (not paused) | first control tick that reaches SC:8827 with mode PWM and no cold cut | SC:8821-8830, SC:1859-1866, SC:1775, SC:1471 |
| R20 | CONTINUOUS | CONTINUOUS (PWM state reset) | heater OFF on a tick (cold, valves, summer) | SC:1851-1856, SC:8626-8658, SC:8887-8892 |
| R21 | coldCut=false | coldCut=true | control tick, after the clamp | SC:8753-8754, CHE:71-74, SC:141-143, SC:453-459, SC:473-487, SC:8815-8819, SC:8827, SC:8835-8839, SC:8876-8892 |
| R22 | coldCut=true | coldCut=false | control tick | CHE:71-74, SC:143, SC:480-487, CHE:93-99 |
| R23 | band demand on (tolDemand=true, CH allowed) | band stop pending (tolDemand=false, bandOff=false) or bandOff=true | control tick | SC:8721-8724, CHE:35-44, CHE:49-53, SC:8755-8781, SC:1422-1443, SC:1636, SC:8815-8819, SC:8927, CHE:96-98 |
| R24 | bandOff=true | bandOff=true (held) or bandOff=false (CH allowed) | control tick | CHE:49-53, SC:8763-8793, SC:1408-1411, SC:1414, SC:1445-1454, CHE:30 |
| R25 | band (any) | demand=true, bandOff=false, err=NaN | first tick after OFF (R03) | SC:8478-8484, SC:467-470, SC:8781 |
| R26 | any mode (no DHW), DHW bit off | same mode, DHW active | control tick with SlaveStatus bit 2 (or a simulated draw) | SC:8486-8530, SC:8415-8418, SY:269-287, SY:221-225, SC:1401-1411 |
| R27 | DHW active | normal tick, DHW guard running | first control tick with the bit clear | SC:8534-8538, SY:221-225, SY:1365, SY:1419 |
| R28 | any mode | same mode (frozen) | control tick with SlaveStatus bit 0 (boiler fault) and no DHW bit | SC:8580-8587, SC:1747, SC:1900 |
| R29 | any mode | same mode (thermal-safe CS) | control tick, room valid, MQTT takeover active, >= 2 h since the last known room temperature | SC:8591-8613, SC:168 |
| R30 | CONTINUOUS / PWM | OFF_DISABLED (switch-off) or OFF_HANDBACK (flash) | user switch-off (SATenabled 1->0, sat/enabled 0, control_mode 'off'), or the loop sees !satIsEnabled() or isFlashing() while bActive | settingStuff.ino:1227-1236, SC:3921-3929, SC:4593-4601, SC:8364-8379, SC:4288-4354 |
| R31 | CONTINUOUS / PWM | OFF_DISABLED (bSafetyTripped) | 5 main-path control ticks without an OT command interface | SC:8935-8944, SC:154, SC:8392-8394, SC:3910-3918, SC:6411, settingStuff.ino:1237-1240 |
| R32 | CONTINUOUS / PWM / restored mode (SAT enabled) | OFF_HANDBACK (bOtLinkLost) | no boiler reply (B frame) for 30 s | SC:4380-4432, SC:8404 |
| R33 | CONTINUOUS / PWM (SAT enabled, boot decided) | OFF_HANDBACK (bOutsideTempMissing) | no outside temperature younger than 1 h | SC:4520-4540, SC:2941 |
| R34 | OFF_INIT/OFF_DISABLED (setting off) | enabled via MQTT takeover, then R03 | MQTT lost > 5 min with the SAT MQTT fallback opted in | SC:8051-8084, SC:4266-4273, settingStuff.ino:1231-1232 |
| R35 | any | (no change) | control_mode pwm / continuous / auto (REST or MQTT) | SC:4593-4608 |
| R36 | any tick state | CH bit value sent | main control block, every tick | CHE:93-99, SC:1689-1693, SC:8843-8853, SC:8921-8927 |
| R37 | OFF (any variant) | OFF (verdict lost) | flame-off edge processed while the mode is OFF | SY:1026-1048, SC:8421-8425, SC:8469-8484 |

The guards per row (the full text) are kept with the TASK-2978 notes. The model encodes them as written in `SatMode.tla`, with the row id in the comments.

## Properties

Status:
- *current*: the rule holds today.
- *pending-question*: an open question to Sergeant D covers it; a violation is expected.
- *superseded*: kept for history, not checked.
- *unclear*: the register does not settle it.

The rules marked "checked" are in `SatMode.tla`.

| id | entries | status | checked as | rule |
|---|---|---|---|---|
| START-1 | 517, 518, 520, 521, 577 | current |  | A new heating start (CH request going from no demand to demand) always begins in continuous mode. There is no PWM-first start phase and no 60 s start gate in front of the exits. |
| START-2 | 121, 140, 462, 518, 594 | current |  | After a gateway reboot only the stored PWM-enabled flag may come back (plain restore). No PWM phase, phase timer or switch time is restored; any PWM clock starts from zero. |
| START-3 | 121, 126, 140, 395, 388, 129 | current |  | After a reboot SAT sends none of its own control commands (CS, CH, MM) for the first 60 s, and stays silent until it has both a valid boiler reply and an outside temperature younger than 1 h (a restored one counts). If NTP time is still missing a minute into the boot, SAT drops its stored state and sends the hand-back once. |
| START-4 | 426, 56, 57 | current | START_4 | When SAT takes control again after an outside-temperature hand-back while the burner is already lit, it keeps the mode it had before; this is not treated as a new heating start. |
| START-5 | 348, 577, 518 | pending-question |  | Open: does a continuous heating start still use the 348 sequence (CS = return + 18 while unlit, a 20 s hold after ignition, then CS follows flow minus 1.0, never below the request, up to 60 s after ignition), or plain continuous control? |
| START-6 | 392, 393 | current |  | The boiler's MsgID 3 reply (including HB bit 4) never blocks, delays or ends PWM; PWM may be entered from the first tick without waiting for a MsgID 3 answer. |
| C2P-1 | 517, 522, 523, 525, 131, 545, 410, 417, 86, 19 | current | C2P_1 | Continuous switches to PWM only when ALL hold for an unbroken 60 s: heating is allowed (heater on, request above the cold setpoint, no band pause), the flow temperature is known, the burner is lit, no hot-water draw is active and none ended within the last 300 s, and flow >= request + M, where M is the single user margin setting (default 3.0 C). |
| C2P-2 | 517, 518, 520, 13, 19 | current |  | Apart from the 60 s overshoot rule (C2P-1) and the end-of-cycle verdict (VERDICT-1), no other rule may move SAT from continuous into PWM: no flow-minus-CS fail-safe and no forced PWM. |
| C2P-3 | 517, 522, 131 | current |  | If the C2P-1 conditions hold without a break for 60 s, SAT is in PWM by the end of that tick. |
| P2C-1 | 448, 456, 523, 545, 599, 131, 86 | current | P2C_1 | Underheat exit: PWM ends for continuous when flow stays at or under (request - 3.0 C) for an unbroken 180 s, and that 180 s count may only begin once the current burn has been lit for at least 180 s (earliest exit about 6 min after ignition). The 3.0 C and 180 s are fixed, not user settings. |
| P2C-2 | 492, 517, 131, 86 | current |  | Saturation exit: PWM ends for continuous when the PWM mapper has had no OFF time left for an unbroken 300 s. This exit has no burner-age gate. |
| P2C-3 | 256, 463, 577, 539 | current |  | At-max exit: once the request hits the ceiling it is clamped to (lowest of user ceiling, boiler MaxTSet or its 75 fallback, hard ceiling), PWM ends for continuous. It has no burner-age gate. |
| P2C-4 | 599, 431 | current |  | PWM has no time limit: while none of the exits (P2C-1, P2C-2, P2C-3, VERDICT-1 underheat branch) or a heating-off/hand-back fires, PWM may last indefinitely. The model must not require PWM to end eventually without one of those enabling conditions. |
| P2C-5 | 134 | current |  | In the tick where PWM ends for continuous, the CS sent is already the continuous CS. |
| VERDICT-1 | 15, 18, 19, 36, 420, 416, 523, 525, 545 | current |  | When the burner goes off, the finished cycle gets a verdict. For a cycle run in continuous mode the verdict is OVERSHOOT if the 90th percentile of (tail flow minus that sample's own CS) reaches M (the same margin setting as C2P-1); that verdict switches PWM on. A PWM cycle judged UNDERHEAT switches PWM off. Hot water in the tail, a hot-water burn or a too-short PWM cycle gives UNCERTAIN, which changes nothing. A continuous burn stuck at the boiler minimum can still be judged OVERSHOOT. |
| PWM-1 | 43, 80, 431 | current |  | A freshly entered PWM begins with an ON phase (no initial OFF wait), and every move from OFF (or idle) to ON requires the mapped ON time to be at least 180 s. |
| PWM-2 | 80, 314, 197, 188, 545 | current |  | Once the burner lights during an ON phase, that phase lasts at least 180 s from ignition (heat pump: 600 s); ON time is measured from the ignition moment. |
| PWM-3 | 198, 188 | current |  | For a heat pump each PWM OFF phase lasts at least 600 s, also when the duty would ask for continuous ON. Gas boilers have no separate minimum OFF. |
| PWM-4 | 230, 596 | current |  | Each PWM OFF phase sends CS = 10 together with CH = 0, regardless of the overshoot-protection setting. |
| PWM-5 | 545, 496, 80 | current |  | During an ON phase the wait for ignition lasts up to 600 s; after that the ON timer runs anyway. A missing ignition never ends the ON phase early. |
| PWM-6 | 143, 242, 188, 99 | current |  | The PWM period is 3600 s divided by the cycles-per-hour setting (heat pump and hybrid: the heat-pump cycle of 1800 or 2400 s). At very low duty ON stays at 180 s and OFF grows; at very high duty OFF stays at 180 s and ON grows; in both cases a cycle lasts at most two periods. At the top duty range the ON phase is not cut every two periods: the burner keeps burning. |
| PWM-7 | 59, 127, 81, 89, 99, 398, 413, 188 | current |  | Gas boilers: PWM ON starts are capped by the cycles-per-hour setting (3 or 4, default 3) over a sliding hour. Only PWM's own ON starts count; a hot-water flame never counts; an ON start during a band pause counts only if heating is allowed again while that ON phase runs. The entry ON phase counts but is never blocked. A hybrid follows the gas cap; heat pumps have no hourly cap. |
| PWM-8 | 428, 89 | unclear |  | While one flame burns, the cycles-per-hour cap sees at most one PWM ON start; going back into PWM later in that same burn adds no start. |
| BAND-1 | 361, 377, 384, 401 | current |  | Tolerance band stop: when the room reaches target + 0.1 C, SAT sets CH = 0. If SAT is in PWM, PWM stays enabled (it is not reset) and keeps its schedule. The band only switches CH; the PID keeps running and the cold cutoff is unaffected. |
| BAND-2 | 376, 275 | current | BAND_2 | In continuous mode on a gas boiler, a band stop is held back until the current burn is 180 s old. |
| BAND-3 | 197, 376, 479 | pending-question | BAND_3 | Minimum burn before a band stop for a heat pump: 180 s or 600 s, and whether it counts from the real ignition across mode flips. |
| BAND-4 | 402, 403, 412, 406 | current | BAND_4 | After a band stop that really turned CH from 1 to 0, CH stays 0 for at least 600 s, timed from the real CH 1 to 0 edge. A band decision while CH was already 0 starts no pause. |
| BAND-5 | 401, 402, 403, 328 | current | BAND_5 | Restart after a band stop: once the 600 s pause is over, CH may return to 1 the moment room < target + 0.1 C (the same line as the stop; no gap). Liveness: pause over, room under target + 0.1 and heating otherwise allowed implies CH eventually 1. |
| BAND-6 | 411 | current |  | Losing the room temperature inside the 600 s band pause ends the pause at once; heating then follows the heating curve. |
| BAND-7 | 410, 417 | current | BAND_7 | During a band pause (heating not allowed) the continuous to PWM switch never fires. |
| COLD-1 | 7, 98, 273, 560, 199, 12, 24 | current |  | Cold cutoff: heating is off (CH = 0, CS to the minimum) whenever request <= cold setpoint (radiators 28.2 C, underfloor 22.0 C). For radiators heating returns only once the request exceeds 28.7 C (0.5 C hysteresis). |
| COLD-2 | 592 | current | COLD_2 | Underfloor has no cold-cutoff hysteresis: heating returns once the request exceeds 22.0 C. |
| COLD-3 | 519, 520, 521 | current | COLD_3 | The cold cutoff switches heating off at once; a lit burner gets no 180 s minimum burn through a cold cutoff. |
| COLD-4 | 593 | unclear |  | A full heating-off (cutoff on cold setpoint, every valve shut, or the summer cutoff) pauses PWM instead of ending it; when heating returns, PWM carries on after its OFF time is over, still within the starts-per-hour cap. Without PWM, heating returns in continuous. |
| COLD-4b | 12, 190, 260, 462 | unclear |  | Older variant still built: a full heating-off (cold cutoff, summer cutoff) disables and resets PWM and sends CS at the minimum; while the cutoff holds, no PWM phase is scheduled; heating then returns in continuous. |
| DHW-1 | 131, 517 | current | DHW_1 | While the boiler reports hot water active, and for 300 s after that bit drops, the overshoot (60 s), underheat (180 s) and saturation (300 s) timers are held at zero, so no mode switch can result from a condition seen in that window. |
| DHW-2 | 526, 519 | current |  | A hot-water flame does not delay a PWM OFF to ON start, and the PWM phase clock keeps running during a draw (no pause). |
| DHW-3 | 89, 416 | current |  | Hot-water burns are logged as cycles with a hot-water mark; they never count as PWM starts and never drive a mode switch or an overshoot verdict. |
| DHW-4 | 505, 508, 514, 113, 21, 188 | current |  | Max modulation follows the mode: in PWM on a gas boiler MM = 0, except during a hot-water draw where MM is at maximum; in continuous the configured maximum is sent; MM=T is sent only at hand-back. A heat pump always gets its configured maximum. |
| FAULT-1 | 221 | current |  | During a hot-water draw or a boiler fault SAT does not resend its regular CS/MM/CH commands. |
| FAULT-2 | 232 | current |  | The 30 s CS keepalive continues during a hot-water draw. |
| FAULT-3 | 221, 232 | pending-question |  | Whether the 30 s CS keepalive continues during a boiler fault. |
| HB-1 | 47, 514 | current |  | No valid OpenTherm link: SAT hands the boiler back (CS = 0, CH = 1, MM = T) and then sends nothing more of its own. |
| HB-2 | 472, 471 | current |  | A flow temperature that is invalid, or not refreshed within 60 s, ends SAT control; the thermostat takes over. One missed reply does not. |
| HB-3 | 56, 57, 126 | current |  | If no outside temperature under 1 h old exists (any source, a restored one included), SAT stops at once and hands back. |
| HB-4 | 240 | current |  | Switching SAT off sends CS = 0, CH = 1, MM = T, then puts SH and SW back to the boiler values seen before SAT was enabled, then clears TC; TP and MI are left as they are. |
| HB-5 | 485, 460, 461 | current |  | With SAT off and no thermostat detected, a frost guard asks for heat (30 C flow) at a room of 6 C or less, and stops at 7 C; no setting. |
| RET-1 | 532, 545, 263 | current |  | A return temperature reading of 0.0 counts as absent; the flame-off hold then uses the flow temperature instead. |
| RET-2 | 532, 545 | pending-question |  | Whether the 5 minute no-return window that keeps the previous CS (entry 263) still applies after the 0.0-is-missing change. |
| START-X1 | 385, 387, 389, 391, 394 | superseded |  | Every heating start ran in PWM first with a 60 s start gate. |
| C2P-X1 | 288, 289, 417, 429, 432 | superseded |  | Flow minus CS fail-safe (3.5 then 3.0 C for 30 s) back to PWM, and a cap of one PWM entry per burn. |
| PWM-X1 | 475, 476, 478, 479 | superseded |  | Frozen PWM ON clock kept across continuous/PWM flips inside one flame. |
| COLD-X1 | 275, 281, 283 | superseded |  | A lit burner keeps 180 s through a cold cutoff. |
| PWM-X2 | 496 | superseded |  | 180 s ignition wait. |
| P2C-X1 | 342, 435 | superseded |  | Old exit: with the burner lit and the request higher than the flow for an unbroken 60 s, PWM gave way to continuous (a 1.5 C margin was later proposed). |
| C2P-X2 | 407, 327, 379 | superseded |  | Continuous to PWM at flow at least 2 C (earlier 1.5 C for 30 s) above the request for 60 s. |
| PWM-X3 | 213, 214, 215 | superseded |  | MsgID 3 HB bit 4 or a missing MsgID 3 reply blocks or ends PWM. |
| DHW-X1 | 105, 106, 107, 234, 499, 500 | superseded |  | Old hot-water rules: an OFF to ON PWM step was held back during a hot-water flame, and when a draw happened during ON, the following OFF-phase duty used the flow frozen from before the draw. |
| MM-X1 | 242, 243, 436, 440 | superseded |  | MM = T at the maximum PWM cycle length or above duty 1.03 as the step into continuous. |
| BAND-X1 | 328, 402 | superseded |  | Restart after a band stop below target - 0.1 C; minimum CH-off after a band stop of 300 s. |

## How to run

One run per rule, so each counterexample is the shortest for that rule:

```sh
cat > cfg_BAND_7.cfg <<'CFG'
SPECIFICATION Spec
CONSTANTS Check = {"BAND_7"}
  BandMinBurnHP = 3
CFG
java -XX:+UseParallelGC -Xmx3g -cp tla2tools.jar tlc2.TLC -workers 6 \
     -config cfg_BAND_7.cfg -metadir meta_BAND_7 SatMode.tla
```

- `Check` is a set: put several rules in it to check them together.
- `BandMinBurnHP` is 3 (the code) or 10 (Q-HPBAND1).
- A rule that holds does not finish (see the lesson above). Bound such a run with `timeout`, and read the result as "no violation up to depth N", not as a proof.

## Results (2026-12-07)

Runs on the laptop: TLC v1.8.0, 6 workers, 3 GB heap, Java 17 (Temurin 17.0.19). A violation reports the depth of its counterexample. A timeout reports how far the search got, from the last Progress line.

| rule | BandMinBurnHP | result | states generated / distinct | meaning |
|---|---|---|---|---|
| BAND_7 | 3 | **violated**, 3-state trace | 259,228 / 416 | new: TASK-3311, question Q-VERDICT1 |
| START_4 | 3 | **violated**, 3-state trace | 839,824 / 747 | new: TASK-3312, question Q-START1 |
| COLD_2 | 3 | **violated**, 3-state trace | 578,700 / 579 | known: entry 592, TASK-3253 (ADR-322 Proposed) |
| BAND_3 | 10 | **violated** | 12,115,074 / 4,357 | known: pending Q-HPBAND1 |
| BAND_5 | 3 | **violated**, 3-state trace | 171,102 / 304 | candidate, low priority (Q-BAND5, not asked) |
| C2P_1 | 3 | no violation, stopped at 20 min | 212,334,511 / 31,501 (depth 8) | bounded only |
| COLD_3 | 3 | no violation, stopped at 20 min | 187,231,339 / 28,920 (depth 7) | bounded only |
| BAND_2 | 3 | no violation, stopped at 20 min | 192,824,941 / 29,626 (depth 7) | bounded only |
| BAND_3 | 3 | no violation, stopped at 10 min | 92,974,896 / 18,165 (depth 7) | bounded only |
| BAND_4 | 3 | no violation, stopped at 10 min | 90,870,026 / 17,922 (depth 7) | bounded only |
| DHW_1 | 3 | no violation, stopped at 10 min | 63,794,696 / 13,710 (depth 6) | bounded only |
| P2C_1 | 3 | no violation, stopped at 10 min | 85,608,432 / 17,354 (depth 6) | bounded only |

Every violation was traced back to the code, and the two new ones (BAND_7, START_4) were also read by a second reader with the task to refute them, against our firmware and Alex Wijn's SAT 5.1.0. That reader narrowed BAND_7:
- It needs about 18 s or more of flame after CH=0, because of the cycle-kind gate at SY:820.
- The band pause does not set the 10 C setpoint, so it is not part of the finding.

### Violations, short

**BAND_7.** The end-of-cycle OVERSHOOT verdict (SY:1037-1046) switches continuous to PWM with no heater-state gate.
- During a cold cutoff, summer mode or valves closed, the control setpoint is 10 C (SC:8887-8889, SC:8629, SC:8646). The tail sample reads that value (SY:983), so flame seconds after CH=0 look like overshoot.
- PWM then stays paused through the heating-off (TASK-3255), and SAT continues in PWM.
- Entries 410/417 gate only the live switch rules; the verdict is not covered. Seen twice in field logs.

**START_4.** The hand-back for a missing outside temperature (SC:4521-4524) calls satDisable, which sets the mode OFF (SC:4311). The takeover always writes CONTINUOUS (SC:8478-8479).
- Entry 426 settles "continue as before, no start", for an example that came back in continuous; the PWM case was not asked.
- The same code existed on the day of entry 426 (2f1b9f48a).

**COLD_2.** Known: entry 592, ADR-322 (Proposed), TASK-3253.

**BAND_3 (10).** Known: open question Q-HPBAND1.

**BAND_5.** The 180 s minimum-burn wait is re-evaluated on every tick (SC:8764), so a flame without DHW can end a band pause while the room is still above target + 0.1.
- After a stop that began with CH already off, the 600 s minimum counts as passed (SC:8776, our reading of entry 403).
- Physically rare. Not asked.

## What is not verified

- Rules without a violation were checked only up to the depth in the table; that is not a proof.
- The table and the guards come from reading code at 0758b2330, with second readers. No row was tested on a device.
- The model abstracts temperatures into bands and time into 60 s steps, so a rule that depends on exact numbers can be hidden by the abstraction.
- BAND_7: the likelihood argument (inflated tail error) and the claim that heating comes back in PWM on current dev come from reading code. They were not replayed and not benched. The field cases predate TASK-3255.
