---
id: "ADR-307"
title: "SAT PWM and mode switching follow Alexwijn SAT 5.1.0 for the underheat flame gate, the ignition wait, the flame condition on enable, short-cycle verdicts and a 0.0 return; our rules stay elsewhere (amends ADR-305)"
status: "Proposed"
date: "2026-11-28"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-323"
topics:
  - "sat"
  - "pwm"
  - "control-mode"
  - "alexwijn-sat-5.1.0"
aliases:
  - "follow SAT 5.1.0"
  - "underheat flame gate"
  - "enable needs flame"
  - "ignition wait 600 s"
  - "decision table 5.1.0"
components:
  - "SAT control mode switching"
symbols:
  - "satCycleCheckPwmExits"
  - "satCycleCheckOvershootSwitch"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-307 SAT PWM and mode switching follow Alexwijn SAT 5.1.0 for the underheat flame gate, the ignition wait, the flame condition on enable, short-cycle verdicts and a 0.0 return; our rules stay elsewhere (amends ADR-305)

## Status

Proposed, 2026-11-28.

## Status History

```yaml
status_history:
  - date: 2026-11-28
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Part 1 only (items a, d1, g); the items with a register conflict are Open Questions. Coordinator order 2026-11-28 14:58 after Robert's option B (DM 1576215050258219349, register entry 539)."
    changed_via: adr-kit
```

## Context

Terms used below: SAT (Smart Autotune Thermostat, the thermostat logic in the firmware); PWM (pulse-width modulation, SAT's on/off burn cycle mode); continuous (SAT's modulating mode); request (the flow setpoint the PID (proportional-integral-derivative) controller asks for); flame-on edge (the moment the boiler reports the flame on).

ADR-305 (Accepted 2026-11-28) makes the switching between continuous and PWM follow Alex Wijn's SAT at 7beaaf5 (March 2026). ADR-306 (Proposed) keeps the margin as the setting `satpwmswitchmargin`, default 3.0. Since then, Robert has given five orders. The first four are recorded in the register; the DM ids were read back by otgw-architect.
- **Entries 536 and 537:** compare with Alex's latest 5.x release. The snapshot `other-projects/SAT-develop/` is now tag 5.1.0, `9c2fad9`, 2026-11-25.
- **Entry 540:** DM 1576235189657669763, "C". The benched build 313c4ba ships as the next beta, and 5.1.0 follows after it.
- **Entry 541:** DM 1576247783747231919, "A". Point (c) is not adopted: the live-flow duty stays.
- **Entry 542:** coordinator chat, 16:11 laptop time. This quote was relayed by the coordinator and not seen by otgw-architect: "Just update and align to 5.1.0. Only where you think we have a solution better in this firmware we use ours. Analysis 5.1.0 and our and you do what thinks best."
- **Approval of the deviation list, 2026-11-28.**
  - In his chat with the coordinator, Robert wrote: "Keep going your next beta should be on par with 5.1.0". This quote was relayed by the coordinator and not seen by otgw-architect.
  - BlueFlame then sent him the list of what is adopted and what deliberately stays ours (DM 1576317899331608577, 19:24:33 UTC).
  - Robert answered "Akkoord" (DM 1576318201535402077, 19:25:45 UTC). Both DMs were read back by otgw-architect.
  - The list: adopt (h), (a), (d1), (k) and the 0.0 part of (i). Keep ours for (c) and (e) (entry 541), (d2) (the replay), (b) and (f) (revisited with captures), and the 5 min wait of (i) (entry 263).
  - Register entry: not yet assigned.

The differences between 7beaaf5 and 5.1.0 are listed in `docs/sat/alex-sat-5.1.0-delta.md` section 1. otgw-architect and otgw-poc-dev analysed them in `OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md`. The rule was: adopt 5.1.0 unless there is evidence that ours is better. The coordinator decided the open rows at 16:40.

Entry 542 outranks the per-point questions of entry 540. A Sergeant D entry that a decision below overrides is named in that decision, and Sergeant D is informed afterwards, not asked.

All 5.1.0 citations are `custom_components/sat/<file>:<line>` at `9c2fad9`, opened by otgw-architect on 2026-11-28. Firmware lines are otgw-poc-dev's, read at lane tip 313c4ba.

## Decision

SAT takes over five 5.1.0 rules for PWM and mode switching, and keeps its own rule on the other points. One more point (the overshoot reference) was checked by a replay and stays ours.

Robert approved this split for the next beta ("Akkoord", DM 1576318201535402077, to the list in DM 1576317899331608577). That approval covers the content of the next beta. It is not the formal acceptance of this ADR: the ADR stays Proposed until Robert accepts it.

**Adopted (step 1, in this order):**

1. **(a) The underheat exit waits for an established flame.** The PWM-to-continuous underheat count (flow at or below request - 3.0 C, held 180 s) only runs once the flame has burned at least 180 s since the current flame-on edge. A flame-off resets the count.
   - Source: 5.1.0 `heating_control.py:446`, `:481-486`.
   - Reason: at the start of each PWM burn the water is still warming up, so a low flow is not evidence of a weak boiler.
   - It brings back entry 456 (Sergeant D, 2026-11-21), which ADR-305 removed under entry 517.
   - The cold-start order of entry 492 holds again: saturation at about 300 s, then underheat at about 360 s.
2. **(h) Wait up to 600 s for ignition.** The one 180 s constant is split in two:
   - an ignition wait of 600 s (5.1.0 `pwm.py:262`, `const.py:18`);
   - a minimum burn and band wait of 180 s, unchanged (entry 376).

   In the code at origin/dev `6759d7d0d` (2026-12-04, opened by otgw-architect): `PWM_HEATER_STARTUP_MS` 180 s at `SATcontrol.ino:1247`, used for the minimum burn at `:1634-1635`; `PWM_IGNITION_WAIT_MS` 600 s at `:1251`, used at `:1629`.

   The `no_ignition` alarm keeps its own threshold of 180 s (`SAT_NO_IGNITION_MS`, `SATcontrol.ino:8244`). It is diagnostic only and has no effect on PWM: a slow ignition between 180 s and 600 s raises one alarm, which clears on the flame.

   Reason: our 180 s wait starts the ON timer without a flame, so a slow or second ignition gets its burn cut short.

   This only works together with (a). While a phase waits for its flame, the underheat count already runs and would end PWM after 180 s. So (a) and (h) ship as one pair.

   Overrides entries 496 (Q-456d A) and 80 (Q35 A).
3. **(d1) Enable PWM only while the flame burns.** The overshoot count resets on every tick with the flame off.
   - Source: 5.1.0 `heating_control.py:380-382`.
   - Reason: an overshoot with the flame off is a cooling boiler, not one that cannot modulate low enough.
4. **(k) A PWM cycle shorter than 180 s that looked too cold is classified "uncertain".**
   - Source: 5.1.0 `cycles/classifier.py:39-49`, PWM branch only.
   - Reason: before this ADR our firmware had no duration test here, so such a cycle ended PWM at flame-off (`SATcycles.ino:933-937`, `:1034-1039` at 313c4ba). At `6759d7d0d` the test is `SATcycles.ino:942-943` and the PWM exit on `SAT_CYCLE_UNDERHEAT_PWM` is `:1043-1047`.
5. **(i) A return temperature of exactly 0.0 counts as missing**, so the flame-off hold uses the flow. This implements entry 532.

**Kept as ours** (evidence or a recorded reason that ours is better or safer):

6. **(i, rest) The 5 min wait after boot keeps the previous setpoint** until the boiler is confirmed to have no return (entry 263). 5.1.0 uses the flow at once (`heating_control.py:605-613`). Reason: until the first return answer, "flow + 18" is a guess, and the previous setpoint is not.
7. **(g) The hourly start limit:** no change. It already works as 5.1.0 (`pwm.py:226`, `:102-112`). Three recorded choices stay:
   - heat pumps have no limit (entry 81);
   - a burn already going at PWM entry is never cut (entry 89);
   - the count is kept over a PWM reset (TASK-1401).
8. **(b) A heater-off stop ends PWM.** Three paths end PWM and set continuous: the cold cutoff, all valves closed and summer simmer. All three call `satPwmDisableOnHeaterOff()`, `SATcontrol.ino:1825-1830`, from `:8895`, `:8649` and `:8631` at `7cc3c92bc`. Paths that switch SAT off also end it. Two stops keep PWM:
   - the tolerance-band pause (ADR-250, ADR-253) sends CH 0 and leaves PWM active (`:8766-8800`);
   - a hot-water draw keeps PWM and keeps scheduling its phases (`:8505-8540`).

   Not checked: the open-window path.

   5.1.0 suspends PWM instead of ending it. It does so in the heater-not-ON branch (`heating_control.py:302`) and when SAT releases the boiler (`:258`). Its `suspend()` (`pwm.py:132-143`) keeps the OFF-phase timing and has no time limit. At the next heating start, the ON phase only starts once the OFF time since the suspend has passed (`pwm.py:222-225`), and only within the hourly cycle limit. Second reader: otgw-poc-dev, 2026-12-04, confirmed the 5.1.0 side and narrowed ours to these three paths.
   - Reason: pausing would make the first heating after a pause continue in PWM, and would keep the PWM flag over a restart in the pause. That reverses ADR-305's "a heating start runs in continuous", which Robert accepted this morning.
   - It is also the highest-risk change: three code paths.
   - Revisit with a capture count (below).
9. **(f) After a restart, plain restore** (ADR-305 Decision 7 and the ADR-306 clarification). 5.1.0 resumes in the off phase from the last switch (`pwm.py:167-190`).
   - Reason: it needs a wall-clock switch time saved in flash, at about 3 to 4 writes per hour (otgw-poc-dev's estimate, not measured), and a valid time at boot. 5.1.0 keeps the time in Home Assistant state, without flash wear.
   - The gain is one burn per restart, and restarts are rare (entry 462).
   - Revisit together with (b).
10. **(c) The live-flow duty, and the plain 300 s saturation (e):** Robert, entry 541.
11. **Earlier deviations:**
    - the margin setting (entries 522 and 525, ADR-306);
    - the per-system cold setpoint (ADR-199);
    - the tolerance band (ADR-250, ADR-253, entry 402);
    - the OFF state (entry 519, rule 4b);
    - the maximum-modulation rules (entries 505 and 514).

**Decided by a replay (step 2): kept as ours.**

12. **(d2) The overshoot reference stays this tick's request (ours, entry 497), not the highest request of the last 300 s (5.1.0, `heating_control.py:388`, `:407-415`).**
    - The criterion, set before the replay: the look-back is adopted only if every entry it removes later ended through underheat or saturation.
    - The count (otgw-poc-dev, `OTGW-field-data/_replay_tools/poc_dev_step1/out/D2_count.md`, read by otgw-architect): gruijter 30.8 h, marceld91d, indigo 22 and 24 Nov, margin 3.0.
      - 88 recorded PWM entries; 38 had a request drop of at least 0.5 C in the 300 s before; the current rule fires on 31 of them.
      - The look-back would not fire on 24 of those (flow below the highest request of 300 s + 3.0).
      - Of the 24: 2 end in an exit to continuous within 30 min with CH asked, 12 stay in PWM, 10 end with heating off.
    - 2 of 24 does not meet the criterion. Coordinator decision, 2026-11-28 19:53 laptop time: (d2) is not adopted; entry 497 stays.
    - Caveats: the replay is open loop (recorded flow and request are fed in; nothing reacts to the decision). The recordings come from other builds (beta.451/452 and beta.410) with other rules, some with margin 2.0, so an "entry" is what the recorded unit did. An "exit" is any return to continuous within 30 min with CH asked; its reason is not separated. The 0.5 C drop threshold is otgw-poc-dev's choice.

**What this changes in ADR-305:**
- Decision 2: enable only with a burning flame. The overshoot reference is unchanged ((d2) not adopted).
- Decision 3: the underheat flame gate.

Decisions 7 and 8 stay. Nothing in ADR-306 changes.

## Decision Contract

### Must

- Start the underheat count only when the flame has burned at least 180 s since the current flame-on edge; reset it on flame-off.
- Ship (a) and (h) together: an ignition wait of 600 s, and a minimum burn and band wait of 180 s.
- Reset the continuous-to-PWM overshoot count on every tick with the flame off.
- Classify a PWM underheat cycle shorter than 180 s as uncertain.
- Treat a return temperature of exactly 0.0 as missing.
- Keep: the 5 min boot wait with the previous setpoint, the hourly-limit choices, leaving PWM on a demand stop, the plain restore, and the live-flow duty.

### Must Not

- Pause PWM on a demand stop, or restore the PWM phase after a restart, before the coordinator decides on the capture count.
- Change the overshoot reference: (d2) is not adopted, entry 497 stays.
- Raise the 180 s minimum burn or band wait together with the ignition wait.
- Change the margin setting, its default or its migration (ADR-306).

### Exceptions

- None.

### Verification

- **Host tests, red on the code before this ADR and green after:**
  - underheat from ignition does not exit before 360 s, and does exit at 360 s;
  - an ON phase that waits 400 s for its flame stays in PWM and then times its burn from the real ignition;
  - an overshoot with the flame off does not enable PWM;
  - a 120 s PWM underheat cycle is uncertain;
  - a 0.0 return gives the flow-based hold.
- **Unchanged:** the band still waits 180 s (entry 376 test unchanged). The `no_ignition` alarm still fires at 180 s (`tests/test_sat_diag_events.py:162-166`); no test yet runs the alarm and the 600 s wait together.
- **Replays** (open loop, otgw-poc-dev, `OTGW-field-data/_replay_tools/poc_dev_step1/out/TABLE_current_vs_new.md`, read by otgw-architect):
  - (a): the 180 s flame gate removes 4 of 5 underheat triggers on gruijter (5 to 1) and 2 of 2 on marceld91d (2 to 0); the saturation exit takes over (gruijter 9 to 11, marceld91d 2 to 4), so the entry-492 order (saturation before underheat at a cold start) holds again. Indigo: 0 and 0.
  - (d1): no change in these data.
  - (d2): the count above.
  - Not covered by the replay: (h), (i) and (k).
- **Capture count for (b) and (f)** (otgw-poc-dev, read-only, `OTGW-field-data/_comms/adr307_bf_capture_count_2026-12-04.md`; scripts and `result.json` in `OTGW-field-data/_comms/adr307_bf_scan/`). otgw-architect recomputed the figures below from `result.json`. The data are captures with the ADR-305 continuous start: beta.496 and later, 10 captures, 4 testers, 185.8 h of ticks.
  - 52 heating restarts after a pause. In 44 of them (85 %) SAT switched from continuous to PWM within 10 min.
  - Time to PWM: 90 s minimum, 330 s median, 450 s maximum. That is about 5.7 events per day.
  - 12 of the pauses include hot water. Without those: 37 of 40.
  - The mode before the pause was PWM in 50 of 52 restarts. In 5.1.0, PWM would resume there once its OFF time had passed (`heating_control.py:302`, `pwm.py:132-143`, `:222-225`). Our firmware ends PWM there (`SATcontrol.ino:1825-1830`).
  - What the count counts: a pause is a run of ticks with CH 0 and mode off or continuous. A tolerance-band pause keeps mode PWM with CH 0, so the count leaves it out (otgw-poc-dev's definition, read in the count file). So the 52 pauses come from the paths that end PWM: the cold cutoff, valves closed, summer simmer, or SAT off. The count does not split them by path.
  - Pauses over 60 min: 9 restarts, 5 events.
  - Limits stated by the count:
    - 3 testers carry 43 of the 44 events;
    - 17 archives had no ticks;
    - unit reboots are not counted, so there is no evidence for (f);
    - no window other than 10 min was run;
    - the first ADR-305 build between beta.474 and beta.496 was not checked;
    - each event is the recorded mode switch, not re-derived from the 3.0 C / 60 s rule.
  - The count does not decide whether (b) is worth its three code paths, or (f) its flash wear. Sergeant D's entry 462 (PWM starts fresh after a restart or a full heating-off) covers both. The questions go to him: Q-PWMPAUSE1a for (b) and Q-PWMBOOT1a for (f), drafted in `OTGW-field-data/_comms/adr307_bf_questions_draft_2026-12-04.md`.
- **Bench run** by otgw-bench-tester after the build slot, not before 18:55. Nothing from this ADR is in the 313c4ba beta.

## Alternatives Considered

- **Adopt every 5.1.0 point.** Rejected per point above:
  - (b) and (f) would reverse ADR-305's continuous start and add flash wear;
  - the rest of (i) would drop a safer default;
  - (c) was rejected by Robert.
- **Ask Sergeant D first on every point (entry 540).** Replaced by entry 542: the team decides, and Sergeant D is informed.
- **Adopt (d2).** Rejected after the replay: the look-back would have removed 24 PWM entries, and only 2 of them later ended in an exit to continuous (see item 12).
- **Raise the shared 180 s constant to 600 s.** Rejected: it would also make the band wait 600 s (entry 376).

## Consequences

**Positive:**

- A burn in PWM is no longer cut short during warm-up or during a slow ignition.
- An overshoot can only enable PWM while the boiler really burns.
- A very short cycle no longer ends PWM on noise.
- Boilers that report a return of 0.0 get a sensible flame-off hold.
- Five rules match the latest reference. Each kept rule states its reason, and the open ones have a measurement attached.

**Negative:**

- A boiler that really cannot keep up stays in PWM up to about 3 min longer after ignition. Mitigation: saturation (300 s) still ends it first (entry 492).
- A boiler that does not ignite is timed out after 600 s instead of 180 s. Mitigation: the `no_ignition` alarm keeps its own 180 s threshold (`SATcontrol.ino:8244`) and does not use this constant.
- A slow but successful ignition between 180 s and 600 s raises one `no_ignition` alarm: the counter goes up, the narration line is logged and the Home Assistant problem sensor turns on until the flame. The hour is also left out of the self-tune (`SATcontrol.ino:8966`, entry 358). The alarm has no effect on PWM (`OTGW-field-data/_comms/adr307_item_h_check_2026-12-04.md`, otgw-poc-dev). Not measured: how often this happens on real boilers.
- The rules are partly aligned. Mitigation: (b) and (f) have a named measurement and an owner; (d2) was measured and kept.
- Sergeant D's entries 80, 263 (partly), 456 (revived) and 496 are overridden or revived without asking him first. Mitigation: BlueFlame informs him per step ("what we do and why, tell us if you see a reason"), and a reason he gives goes to the coordinator.

## Open Questions

- [x] (d2) The replay on the indigo and gruijter recordings decides: the 300 s look-back is adopted only if it removes only entries that later end through underheat or saturation. **Answered 2026-11-28 by the coordinator (decision, 19:53 laptop time, on otgw-poc-dev's count), recorded by Agent: Claude (otgw-architect):** not adopted; 2 of the 24 removed entries later ended in an exit. Entry 497 stays. See item 12.
- [x] (b) and (f) are revisited after steps 1 and 2 — **Answered 2026-12-04 by Sergeant D (entries 593 and 594):** (b) B, see ADR-323; (f) A, no change. The input is a capture count of heating restarts after a pause that overshoot into PWM within 10 min. Owner: the coordinator. Count done 2026-12-04: 44 of 52 (see Verification). Still open: Sergeant D's answer to Q-PWMPAUSE1a (b) and Q-PWMBOOT1a (f), both queued and asked one at a time; entry 462 is the decision they revisit. Update 2026-12-04: (b) answered B by Sergeant D (entry 593, Q-PWMPAUSE1a): PWM pauses through a full heating-off; drafted as ADR-323 (Proposed, amends ADR-305). (f) answered A by Sergeant D (entry 594, Q-PWMBOOT1a, 2026-12-04 13:48 UTC): PWM starts fresh after a restart, the plain restore stays; nothing to build for (f).
- [x] (h) The `no_ignition` alarm threshold is checked, so that a 600 s wait and the alarm do not contradict each other. Owner: otgw-poc-dev. — **Answered 2026-12-04 by Robert van den Breemen (interactive, 11:5x laptop time, relayed by the OTGW coordinator at 11:52), recorded by Agent: Claude (otgw-architect):** "A: alarm blijft 180 s (Recommended)". The alarm keeps its own 180 s threshold (`SATcontrol.ino:8244`), may fire inside the 600 s wait and clears on the flame. Check: `OTGW-field-data/_comms/adr307_item_h_check_2026-12-04.md` (otgw-poc-dev). This answer does not accept the ADR.
- [x] (c) PWM duty: the held boiler floor as 5.1.0, or the live flow as now. **Answered 2026-11-28 by Robert van den Breemen (decision, DM 1576247783747231919), recorded by Agent: Claude (otgw-architect):** "A" (14:45:56 UTC, to BlueFlame's question 1576215743375351899): "(c) niet overnemen: onze live-aanvoerduty blijft; de rest van 5.1.0 wel." Register entry 541.
- [x] (e) The saturation exit with a learned floor. **Answered 2026-11-28 by Robert van den Breemen (decision, DM 1576247783747231919), recorded by Agent: Claude (otgw-architect):** not applicable after (c). The plain 300 s exit stays (entry 492).

## Related Decisions

- **ADR-305**: amended in Decision 2 (flame condition only; (d2) not adopted) and Decision 3 (underheat flame gate). Decisions 7 and 8 stay.
- **ADR-306**: unchanged; the margin setting is a kept deviation.
- **ADR-292**: governs the ranking; the reference now follows the latest 5.x release (entries 536 and 537).
- **ADR-236**, **ADR-297**: their 180 s underheat flame gate returns in this form (entry 456).
- **ADR-199**, **ADR-250**, **ADR-253**: kept deviations.

## References

- Register `docs/sat/decisions` at main 8e3d57e: entries 80, 81, 89, 263, 376, 402, 456, 462, 492, 496, 497, 505, 514, 519, 522, 525, 532, 536, 537, 540, 541, 542.
- Robert's DMs 1576235189657669763 ("C") and 1576247783747231919 ("A"), both read back by otgw-architect. The 16:11 chat order is quoted as relayed (entry 542).
- Alex Wijn's SAT tag 5.1.0, `9c2fad9a7cdb0bf03b58fd0de4b873599e00b541` (https://github.com/Alexwijn/SAT/releases/tag/5.1.0), local `other-projects/SAT-develop/`:
  - `heating_control.py:302`, `:380-382`, `:388`, `:407-415`, `:446`, `:481-486`, `:605-613`;
  - `pwm.py:102-112`, `:132-143`, `:167-190`, `:226`, `:262`;
  - `cycles/classifier.py:39-49`; `const.py:18`.
- Firmware at lane tip 313c4ba (otgw-poc-dev's reading, before the change): `SATcontrol.ino:1411`, `:1421`, `:1609`, `:1614`; `SATcycles.ino:933-937`, `:1034-1039`.
- Firmware at origin/dev `6759d7d0d` (2026-12-04, opened by otgw-architect): `SATcontrol.ino:1247`, `:1251`, `:1629`, `:1634-1635`, `:8244`, `:8290`, `:8966`; `SATcycles.ino:942-943`, `:1043-1047`.
- `docs/sat/alex-sat-5.1.0-delta.md` (origin/dev 2a337e39f); `OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md`.
