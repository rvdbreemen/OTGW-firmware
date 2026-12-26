---
id: "ADR-333"
title: "SAT hands control back to the thermostat when the flow temperature (ID25) is Data-Invalid or older than 60 s, and resumes in the mode it had before (replaces the keep-control flow-missing rule of entries 218 and 241)"
status: "Accepted"
date: "2026-12-11"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-294"
  - "ADR-305"
  - "ADR-334"
  - "ADR-338"
  - "ADR-344"
  - "ADR-376"
  - "ADR-378"
  - "ADR-383"
  - "ADR-422"
topics:
  - "sat"
  - "flow-temperature"
  - "hand-back"
  - "data-invalid"
aliases:
  - "entry 471"
  - "entry 472"
  - "Q-471a"
  - "flow missing hand-back"
  - "ID25 hand-back"
components:
  - "SAT flow-missing hand-back"
symbols:
  - "SAT_FLOW_VALID_MS"
  - "satFlowFeedClass"
  - "satGetFlowTemp"
  - "satDisable"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-333 SAT hands control back to the thermostat when the flow temperature (ID25) is Data-Invalid or older than 60 s, and resumes in the mode it had before (replaces the keep-control flow-missing rule of entries 218 and 241)

## Status

Accepted, 2026-12-11. Guideline-level (ADR-080): to be checked by the host test of TASK-3036 AC1 and the bench of AC2.

## Status History

```yaml
status_history:
  - date: 2026-12-07
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "TASK-3036 AC6; coordinator order 20:41 after Robert's 'highest priority to SAT tasks' (19:52)"
    changed_via: adr-kit
  - date: 2026-12-11
    status: Accepted
    changed_by: "Robert van den Breemen (DM 1580815844823531613 'A', 2026-12-11 05:17:47 UTC; relayed by the coordinator), recorded by Agent: Claude (otgw-architect)"
    reason: "Option A of the acceptance DM 1580736034805649491: accept now after the architect's text update (register entry 635). Four gates checked on the updated text: Completeness PASS (OQ3 answered, every named risk has a mitigation), Evidence PASS (code lines pinned to their commit), Clarity PASS (terms defined), Consistency PASS (ADR-334 Accepted cited; the PWM-resume mechanism deferred to ADR-338, which stays Proposed until Sergeant D answers its OQ6; ADR-305 rule 1 stands until then; restart exception of entry 628 in the Contract). adr-readiness ready-for-confirmation, strict lint passes for this ADR, adr-quality 0.92."
    changed_via: adr-kit lifecycle
```

## Terms

- SAT (Smart Autotune Thermostat): the firmware's own boiler controller.
- ID25: OpenTherm MsgID 25, the boiler flow water temperature.
- Data-Invalid: the OpenTherm reply type a slave sends when it knows the MsgID but has no valid value (OpenTherm v4.2 section 4.4.1).
- CS (control setpoint, MsgID 1), CH (central heating enable, MsgID 0 HB0), MM (max relative modulation, MsgID 14).
- Hand-back: SAT stops its own control and sends CS=0, CH=1, MM=T once, so the thermostat's own requests reach the boiler again (`satDisable()`, the entry-47 hand-back).
- PWM (pulse-width modulation): SAT's on/off burn mode.
- PIC (peripheral interface controller): the Microchip microcontroller that runs the gateway's OpenTherm firmware on a Classic board. PM=25 asks it to read ID25 from the boiler itself.
- SH=, SW=, TC=: gateway commands for the maximum CH setpoint, the hot-water setpoint and the remote thermostat override (`docs/guides/MQTT_API_CONTRACT.md:310-314`).
- OT-Direct: the OTGW32 board, which talks OpenTherm itself without a PIC.
- OQ: open question (section Open Questions). DM: a Discord direct message to the maintainer.

## Context

Today (origin/dev `b33b8f5a4`) a flow temperature that is Data-Invalid, Unknown-DataID, never received, or older than 60 s counts as missing. This follows entry 218 (QD-6 = A) with the 60 s limit of entry 241 (QD-6b = A):
- `SAT_FLOW_VALID_MS = 60000` (`SATcontrol.ino:3062`); `satFlowFeedClass()` (`:3066-3070`); `satGetFlowTemp()` returns 0.0 when missing (`:3114-3119`).
- The consequence is "keep control": PWM goes idle and SAT sends the continuous setpoint (`satApplyPWM`, `:1702-1703`); the modulation suppression does nothing (`:1752`). The comment at `:3055-3057` names entries 218 and 241 and thermo-nova `pwm.py:122-128`, `heating_control.py:149-150`.
- No ADR records this rule. It lives in the code, in `docs/sat/firmware-sat-spec.md` (the PWM step 0 "Unknown flow temperature" and the "Flow and return temperature validity" paragraph) and in the register.

Sergeant D changed it:
- **Entry 471 point 2** (Q-470a, answer 1, 2026-11-22): when the boiler answers ID25 with Data-Invalid, SAT stops its control and hands back to the thermostat. His reason: "If there is a malfunction to the flow water sensor the boiler will stop working."
- **Entry 472** (Q-471a = A, 2026-11-22): an invalid flow, or one older than 60 s, makes SAT hand back. It replaces the keep-control consequence of entries 218 and 241; the 60 s limit of entry 241 stays, so one lost reply does not end SAT. Release 2.0.0 (our reading in entry 472, as the question stated).
- **Left open in entry 472, settled by entry 624:** what happens when the flow comes back. Entry 472 assumed SAT's normal start path (continuous), still to be confirmed. Sergeant D's answer to Q-HANDBACK1 (entry 624) settled it differently: SAT goes back to the mode it had before, PWM if it was in PWM (Decision). This ADR follows entry 624.

The firmware already has a hand-back that pauses SAT while it stays enabled, for a missing outside temperature (entries 56, 57, 79; `satRestartStep()` step 4, `:4447-4448`; set at `:4521-4526`, cleared at `:4532-4533`). It sends the hand-back once, stays quiet, shows `sat/outside_temp_missing` (`:5187`) and the status field `outside_temp_missing` (`:4979`), and resumes on the first pass with a valid value. `satDisable()` treats that pause as "SAT still enabled": SH=, SW= and TC= are not restored (`:4303-4306`).

## Decision

While SAT is enabled and not in simulation, a flow temperature that `satFlowFeedClass()` does not class as fresh (Data-Invalid, Unknown-DataID, or no valid sample for 60 s) makes SAT hand control back to the thermostat once, through the same pause mechanism as the missing outside temperature: `satDisable()` with SAT still enabled, then quiet, with a narrate line, a status flag `flow_temp_missing` and the MQTT (Message Queuing Telemetry Transport) state `sat/flow_temp_missing`.

When `satFlowFeedClass()` is fresh again, the flag clears and SAT takes control back in the mode it had before the hand-back (entry 624, Q-HANDBACK1 = A). From continuous that is the start in continuous of ADR-305, with the entry-348 start sequence. From PWM, SAT continues the PWM that the hand-back paused, in the way ADR-338 settles it (ADR-338 amends ADR-305 for this; see Ordering). The rule covers both hand-backs, outside temperature and flow (entry 626), and ships in 2.0.0 (entry 627). A gateway restart during a hand-back from PWM comes back in continuous (entry 628, ADR-338 point 4).

While the boiler fault bit is set (MsgID 0 slave status bit 0), a missing flow does not hand back: the fault rule wins (entry 623, Q-FAULTSTOP1 = A). SAT then sends CH=0 and CS=10 until the fault clears (entries 606 and 623). That fault stop is built (TASK-3328, origin/dev `125783046` and `53ed6bcd3`; at `2ec6873be` the fault block is at `SATcontrol.ino:8652`, and the outside-temperature hand-back already lets a set fault bit through at `:4561`). It has no ADR of its own. This exception depends on it.

This replaces the keep-control consequence of entries 218 and 241 (PWM idle, continuous setpoint). The 60 s limit and the definition of "missing" stay as they are.

## Decision Contract

### Must

- Use the existing classification: `satFlowFeedClass()` with `SAT_FLOW_VALID_MS` 60 s. Do not add a second timer. The class is already "no valid flow sample for 60 s": a Data-Invalid reply does not refresh the feed, so the class turns DataInvalid or Stale only once the last valid sample is 60 s old (`SATboilerFeed.h`, `satFeedFresh()` and `satFeedClassify()`). A second 60 s counter on top would make the limit 120 s, against entry 472.
- Hand back once per missing period (CS=0, CH=1, MM=T through `satDisable()`), as a pause with SAT still enabled: no restore of SH=, SW=, TC= (entry 240 applies only to a real stop).
- While the flag is set, SAT sends nothing of its own (the same gate position as the outside-temperature hand-back in `satRestartStep()`).
- Publish the state: status JSON field `flow_temp_missing`, retained MQTT `sat/flow_temp_missing`, and one narrate line on entry and one on resume.
- Cite entries 471, 472, 620, 621, 623, 624, 626 and 628 in the code comment.
- Check the boiler fault bit before the flow hand-back: while it is set, no flow hand-back (entry 623).
- Keep the simulation exempt (`satFlowFeedClass()` returns Valid in simulation, `:3067`).

### Must Not

- Keep control with PWM idle and the continuous setpoint while the flow is missing. That is the old rule.
- Hand back on a single lost reply: the 60 s limit stays.
- Start a resume from PWM in continuous, or bring PWM back through `satSetControlMode()` or `satRestoreControlMode()`: both reset the phase. The resume from PWM follows ADR-338 (entry 624; entry 622 gives the same answer for the outside-temperature hand-back and supersedes the ambiguous entry 605 there).
- Hand back for a missing flow while the boiler fault bit is set (entry 623).

### Exceptions

- A boiler whose ID25 is Unknown-DataID (class Unsupported) is not fresh at once and for good, so SAT hands back and never takes over. That follows from entries 470/471 (ID25 is the input SAT relies on); it is listed here so nobody mistakes it for a bug.
- A boot where ID25 was never received: it counts as missing only 360 s after the boot, the 300 s thermostat-quiet wait of SAT's own PM=25 plus 60 s for one answer. Decided by Sergeant D, entry 620 (Q-HANDBACK2 = A). Built on `lane/sat-close` `f8427bcb0`: `SAT_FLOW_NEVER_GRACE_MS = 360000UL` (`SATcontrol.ino:3078`), `bootGrace` (`:4566-4567`). The first build used the end of the boot silence (entry 388) + 60 s = 120 s, which handed back before SAT could ask.
- While SAT has handed back for a missing flow, it keeps its own PM=25 read of ID25 running. A read only: no CS, CH or MM. Decided by Sergeant D, entry 621 (Q-HANDBACK3 = A). Built on `lane/sat-close` `f8427bcb0`: the gate `bActive || bFlowTempMissing` (`SATcontrol.ino:2022`) and a call in the flow-gate branch (`:4579`).
- An OpenTherm loss (`bOtLinkLost`) already hands back through its own path. The flow gate does not send a second hand-back during a loss.
- A gateway restart during a hand-back from PWM is not a resume: the saved PWM flag is off, so SAT comes back in continuous and then switches to PWM by the usual rules (entry 628, ADR-338 point 4). The Must Not on resuming from PWM in continuous does not apply to it.

### Verification

Guideline-level (ADR-080): no gate in `evaluate.py`; the host test and the bench below check it.

- Host test on the real code (TASK-3036 AC1): a Data-Invalid ID25 reply held for 60 s gives the hand-back (CS=0, CH=1, MM=T) and the flag on the fix; on the old code it gives PWM idle and the continuous setpoint. A single Data-Invalid reply under 60 s gives no hand-back. A valid flow afterwards clears the flag and resumes in the mode SAT had: continuous with the start sequence, or the paused PWM as ADR-338 settles it. With the boiler fault bit set and the flow stale, no hand-back goes out and the fault stop acts (entry 623; needs TASK-3328).
- Bench (TASK-3036 AC2) with the SAT simulator, through otgw-bench-tester.

## Alternatives Considered

- **Alternative A: keep control (entries 218/241 as they are).** Rejected by Sergeant D in entry 472 (Q-471a = A).
- **Alternative B: hold the last valid flow value a few minutes, then hand back.** This was our recommendation (option 2 of Q-470a). Rejected by Sergeant D in entry 471 ("answer is 1").
- **Alternative C: a separate hand-back path with its own timer and its own status topic name scheme.** Rejected: the outside-temperature pause already does the same thing (hand back once, quiet, flag, resume on the first valid pass). Reusing it keeps one pause mechanism and one set of tests.

## Consequences

**Positive:**

- SAT no longer steers a boiler it cannot measure. The thermostat's own control runs during a flow-sensor fault, as Sergeant D asked.
- One pause mechanism for both missing inputs (outside temperature and flow), so the narration, status and MQTT look the same to a user.

**Negative:**

- **A board without a thermostat on the bus** (OT-Direct, or a Classic with no thermostat) has no one to hand back to. Mitigation: ADR-334 (Accepted) lets the ADR-294 frost guard act during a hand-back with no thermostat (Open Question 2, entry 608). A house without a room temperature then has only that frost guard.
- **A boiler with a flapping ID25** (Data-Invalid now and then for more than 60 s) toggles between SAT and the thermostat. Each resume continues in the mode SAT had: a paused PWM as ADR-338 settles it, a continuous resume with the entry-348 start sequence. The field capture of entry 241 showed gaps up to 40.8 s, under the 60 s limit; longer gaps were not seen. Mitigation: the narrate line and the flag on every hand-back and resume make it visible in a capture; the same count as for the PIC-board case below.
- **Hand-back flapping on a PIC board with a sparse ID25 source.** When the flow only comes from SAT's own PM=25 and alternative slots are rare or a PM=25 goes unanswered (60 s slot timeout), one answer makes the flow fresh for 60 s, SAT resumes, and the next gap hands back again (CS=0, CH=1, MM=T each time). Not seen in the field or covered by the test. Mitigation: a count or narration per hand-back so a bench or field read shows it; hysteresis only on evidence, through Sergeant D.
- **Status surface grows** by one flag and one MQTT topic. MQTT.md, the REST docs and the web UI status need a line.
- **Not verified on a real boiler** with a real flow-sensor fault. The bench can only simulate a Data-Invalid reply. Mitigation: the flag `flow_temp_missing` and the narrate lines show the first field case in a capture; it is checked against this ADR when it comes in.

**Ordering:**

- A boiler fault is evaluated before the flow hand-back of this ADR; the fault stop (TASK-3328) lands first, or in the same build with an explicit fault-first check (delivery order set by the coordinator, 2026-12-10). Reason: the loop calls `satRestartStep()` and returns before its fault check (`SATcontrol.ino:8444` and `:8618` on origin/dev `034f45d48`; `:8488` and `:8662` on `lane/sat-close` `f8427bcb0`), and no hand-back branch in `satRestartStep()` reads the fault bit (outside temperature `:4529-4535` on `034f45d48`; flow `:4566-4580` on `f8427bcb0`). Shipped alone, this hand-back would hand the boiler back on a fault with a missing flow instead of stopping it, against entry 623.
- The order of a fault against the outside-temperature hand-back is settled by entry 629 (Q-FAULTORDER1 = A: the fault wins). The order against the OpenTherm-loss hand-back, and a fault that starts during a hand-back (Q-FAULTORDER2), stay open and are carried by TASK-3386 (OQ8).
- The resume from PWM rests on ADR-338 (Proposed). That ADR records the mechanism and the amendment of ADR-305 (Accepted), whose rule 1 otherwise starts every heating start in continuous. Until ADR-338 is Accepted, ADR-305 rule 1 stands, so code that resumes PWM after a flow hand-back lands no earlier than ADR-338's acceptance. ADR-338 is accepted after Sergeant D's answer to its OQ6 (Robert's choice, entry 633, Discord DM 1580814774982156431). The flow part (TASK-3036) and the outside-temperature part (TASK-3312) share `satDisable()` and the PWM pause, so they are built and benched together. In the meantime: this ADR's Must Not forbids resuming from PWM in continuous, so TASK-3036 as a whole lands no earlier than ADR-338's acceptance. If that misses the stable 2.0.0, the release notes name it as a known deviation (Robert's option A, entry 635).

## Open Questions

- [x] OQ1 (Sergeant D, through BlueFlame): when the flow comes back, does SAT take control back through its normal start (continuous, ADR-305)? This ADR assumed yes (entry 472 left it to be confirmed once the rule was built). Answered 2026-12-10 by Sergeant D, entry 624 (Q-HANDBACK1 = A, Discord 1580511504816537734, a reply to 1580484147737010219): no; SAT goes back to the mode it had before, PWM if it was in PWM. Worked out in ADR-338.
- [x] OQ2 (Robert): on a board with no thermostat on the bus, what happens during a flow hand-back? DECIDED: Robert "B" (Discord DM 1580089705993605211, 2026-12-09 05:12:22 UTC, reply to the coordinator's DM 1580088832580386919): the ADR-294 frost guard also acts during a SAT hand-back without a thermostat (outside-temperature and flow hand-back alike). Worked out in ADR-334 (Accepted 2026-12-10); his answer is register entry 608.
- [x] OQ4 (Sergeant D, through BlueFlame): when ID25 was never received since boot, when may the hand-back fire? Built at wt-sat 9e4607ab5: 120 s after boot (`SAT_BOOT_SILENCE_MS` + `SAT_FLOW_VALID_MS`, `SATcontrol.ino:4559-4560`). On a PIC board whose thermostat never reads ID25 the flow only comes from SAT's own PM=25 (entry 276, TASK-1653), which can fire 300 s after boot at the earliest (`SATpm25Poll.h:29`, thermostat-quiet counted from boot) and only while SAT is active (`SATcontrol.ino:2020`). Options: (a) as built, 120 s: those boards are handed back before SAT ever asked and never come back (OQ5); (b) at the first pass after the 60 s boot silence (entries 388, 395): the same, sooner; (c) a flow that was never received does not trigger the hand-back; only a flow that was received and then turned Data-Invalid or stale, or an Unknown-DataID answer, does. (d) 360 s from boot, as built in the TASK-3036 fix. Our advice: (d), 360 s from boot (the 300 s PM=25 thermostat-quiet wait + 60 s for one answer), as built in the TASK-3036 fix: it keeps entry 472 (a boiler that never answers ID25 is handed back) and gives SAT the time to ask first. (c) would keep SAT in control of a boiler that never answers. Drafted as Q-HANDBACK2 (option B), with Q-HANDBACK1 for OQ5; second read of both drafts by otgw-docs on 2026-12-07. Neither was ever posted (BlueFlame's REST scan of #dev-sat-mqtt back to 2026-11-28, relayed by the coordinator on 2026-12-10 08:00): not asked yet. Asked 2026-12-10 as Q-HANDBACK2 (Discord 1580483914038780108). Answered 2026-12-10 by Sergeant D, entry 620 (Q-HANDBACK2 = A, Discord 1580510625363394632): (d), 360 s from boot.
- [x] OQ5 (Sergeant D, through BlueFlame): may SAT keep asking ID25 with PM=25 while it has handed the boiler back for a missing flow? As built it cannot: the flow gate returns inside `satRestartStep()` (`SATcontrol.ino:4571`, function `:4495-4596`) and `satPm25PollStep()` runs only after it (`:8479`, `:8483`) and only with SAT active (`:2020`). On a PIC board whose thermostat never reads ID25 no flow can then come back, so SAT never resumes. Our advice: yes; PM=25 is a read, not a control command, as the reads entry 395 allows during the boot silence. our interpretation; until answered this ADR is not ready for acceptance. Asked 2026-12-10 as Q-HANDBACK3 (Discord 1580483922477981921). Answered 2026-12-10 by Sergeant D, entry 621 (Q-HANDBACK3 = A, Discord 1580510758800724111): yes.
- [x] OQ6 (Sergeant D, through BlueFlame): which rule wins when a boiler fault (MsgID 0 bit 0) and a missing flow come together? Answered 2026-12-10 by Sergeant D, entry 623 (Q-FAULTSTOP1 = A, Discord 1580511224838496387): the fault wins; no flow hand-back while the fault bit is set; SAT sends CH=0 and CS=10 until the fault clears. Added as a Must, a Must Not and a Decision paragraph. Question history: first drafted as Q-FAULTSTOP3, which was never posted; the question was posted on 2026-12-10 as Q-FAULTSTOP1 (Discord 1580483939296878656). When it was drafted (origin/dev 1c3b2ae9e) the flow hand-back ran before the fault check, so SAT would have sent CS=0, CH=1, MM=T during a fault; entry 606 pointed the other way. Code at origin/dev `2ec6873be`: the fault stop of entry 606 is built (TASK-3328), in the fault block at `SATcontrol.ino:8652`, which the loop reaches after the `satRestartStep()` call at `:8475`; the outside-temperature hand-back already lets a set fault bit through to it (`:4561`, entry 629). The flow hand-back is not on origin/dev. On `lane/sat-close` `f8427bcb0` (not rebased onto `2ec6873be`) it sits in `satRestartStep()` at `SATcontrol.ino:4564-4581` without a fault test, before the fault check at `:8662`: TASK-3036 needs the fault test of `:4561` in that branch before it lands.
- [x] OQ7 (Sergeant D, through BlueFlame): release of entry 623 (Q-FAULTSTOP1), 2.0.0 or 2.1.0. Asked again by BlueFlame on 2026-12-10 (Discord 1580511797969162301). Entry 625 records the release as 2.0.0, read from an unlinked message of Sergeant D and settled by Robert's confirmation (the maintainer decides releases); Sergeant D has not confirmed it himself. Entry 625 covers the fault stop of entry 623 only, not the flow hand-back of this ADR.
- [x] OQ8 (Robert or Sergeant D; with TASK-3328): the fault stop itself is not specified beyond entries 606 and 623 (CH=0 and CS=10 while the fault bit is set). Entry 623 lists the gaps: (a) the order of the fault check against the outside-temperature and OpenTherm-loss hand-backs, which also run in `satRestartStep()` before the fault check; (b) sending CH=0 and CS=10 on every tick while the bit is set: built by TASK-3328 (origin/dev `2ec6873be`, fault block `SATcontrol.ino:8652-8661`: `satSendCS(10.0f)` at `:8656` and `satSendCH(0)` at `:8657` on every tick while the bit is set, the resend disarmed at `:8659`); (c) the resume after the fault (normal start in continuous, or other); (d) MM during the stop (configured value as in the summer-simmer and valves-closed paths, or other); (e) the CS keepalive during the stop (Q-FAULTKA1, not answered by entry 623); (f) the frost guard of entry 608 and ADR-334 in a fault with a missing flow. This ADR needs only "no flow hand-back while the fault bit is set"; the rest belongs to the fault-stop decision. — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** Deferred, outside this ADR: the fault-stop gaps a to f of entry 623, and Q-FAULTORDER2 (a fault that starts while the boiler is already handed back; asked 2026-12-10, no answer recorded; entry 630), are carried by TASK-3386 (milestone 2.1.0). This ADR needs only 'no flow hand-back while the fault bit is set' (entry 623). Coordinator decision 2026-12-11. Correction, same day (second read): TASK-3386 carries gap c (its AC3), gap d (AC1), the OpenTherm-loss part of gap a (AC6) and Q-FAULTORDER2 (AC5); the outside-temperature part of gap a is settled by entry 629 and gap b is built. Gaps e (the CS keepalive, Q-FAULTKA1) and f (the frost guard in a fault with a missing flow) are in no task yet; that is reported to the coordinator. None of them changes this ADR.
- [x] OQ3 (Robert): acceptance after the TASK-3036 host test, which has to cover the fault test of OQ6 in the flow hand-back. OQ7 is settled by entry 625, and the fault stop of TASK-3328 is built on origin/dev `2ec6873be` (`SATcontrol.ino:8652-8661`), so neither holds acceptance back any more. — **Answered 2026-12-11 by Robert van den Breemen (DM 1580815844823531613), recorded by Agent: Claude (otgw-architect):** Option A of the acceptance DM 1580736034805649491: accept now after the architect's text update, without waiting for the TASK-3036 host test; TASK-3036 builds against the fixed text, and if it misses the stable 2.0.0 it becomes a known deviation in the release notes. Robert's reply 'A', Discord DM 1580815844823531613 (2026-12-11 05:17:47 UTC), relayed by the coordinator; register entry 635.

### Question drafts for BlueFlame (OQ8, gap a: Q-FAULTORDER1 and Q-FAULTORDER2)

Drafts only, in plain English for Sergeant D, one decision each (split on the coordinator's request, 2026-12-10); the coordinator adds the release line and decides when BlueFlame posts them. The flow case while SAT is in control is settled by entry 623.

Where they stand (2026-12-11): both were posted on 2026-12-10. Q-FAULTORDER1 is answered A (entry 629). Q-FAULTORDER2 has no recorded answer and is carried by TASK-3386 (AC5). The drafts stay for the record.

Facts behind the drafts, opened at origin/dev `034f45d48`: the outside-temperature hand-back sends CS=0, CH=1, MM=T and lasts until an outside temperature younger than 1 hour is back, with no time limit (`SATcontrol.ino:4529-4540`, resume `:4541-4546`); during any hand-back SAT sends nothing of its own (`:4447`, the loop returns at `:8444`); the loop reaches the fault check only after that (`:8618`). The OpenTherm-loss hand-back is left out, as our reading: it starts after 30 s without any boiler reply (`:4389`, `:4398-4401`, `:4424-4431`), so SAT has no fresh fault status (the last one stays in `OTcurrentSystemState.SlaveStatus`, whose only writer is `OTGW-Core.ino:2664`, and `satOtLinkStep()` returns at `:8441` before any fault check) and cannot reach the boiler. Q-FAULTORDER2 is new behaviour: no entry asks for it, entry 623 included.

```text
Q-FAULTORDER1: when the outside temperature goes missing while the boiler reports a fault, which rule wins?

Answer first: we propose that the fault wins, as you chose for the missing flow in Q-FAULTSTOP1.

Context: you asked to stop the boiler on a fault, CH=0 and CS=10 until the fault clears, because some boilers try to ignite again and again and wear the gas valve (our record: entries 606 and 623). SAT also hands the boiler back to the thermostat when it has no outside temperature younger than 1 hour (CS=0, CH=1, MM=T). Today that hand-back comes before the fault check, so the hand-back wins. This question is about SAT still being in control when both happen. When the boiler gives no reply at all for 30 s, SAT gets no fresh fault status and cannot reach the boiler; our reading is that this hand-back stays as it is. Tell us if you see it differently.

A) The fault wins. While the fault bit is set, SAT does not hand back for the missing outside temperature; it sends CH=0 and CS=10. When the fault clears and the outside temperature is still missing, SAT hands back. Consequence: the same rule as for the missing flow; the stop needs no outside temperature; during the fault the thermostat cannot ask for heat.

B) The hand-back wins, as today. SAT hands back and does not stop the boiler. Consequence: whenever the outside temperature goes missing during a fault, the thermostat takes over, and a boiler that keeps trying to ignite is not stopped.

Our recommendation: A, because it is the rule you chose for the missing flow, and the stop protects the gas valve whichever input is missing.

Please answer with the reply function on this message. Your choice, please: A or B?
```

```text
Q-FAULTORDER2: if SAT has already handed the boiler back to the thermostat and a fault appears later, does SAT take control again to stop the boiler?

Answer first: we propose yes. This is new behaviour, and it applies to the missing flow too.

Context: SAT hands the boiler back to the thermostat when the outside temperature is missing (no value younger than 1 hour) and, as planned, when the flow temperature is missing (our record: entry 472). During a hand-back SAT sends nothing of its own. The outside-temperature hand-back has no time limit: it lasts until a fresh outside temperature is back, which can take hours, so a fault can easily start during it. You asked to stop the boiler on a fault, CH=0 and CS=10 until the fault clears, because some boilers try to ignite again and again and wear the gas valve (our record: entries 606 and 623). No earlier answer says what happens when the fault starts during a hand-back.

A) Yes. When the fault bit is set during a hand-back, SAT takes control again and sends CH=0 and CS=10 until the fault clears. If the outside temperature or the flow is still missing then, SAT hands back again. Consequence: the stop also works during a long hand-back; the thermostat loses control for the length of the fault; this is new, as today SAT never acts during a hand-back.

B) No. The thermostat keeps control during the hand-back, also during a fault. Consequence: the fault stop only works while SAT is in control; a boiler that keeps trying to ignite during a hand-back is not stopped.

Our recommendation: A, because a hand-back can last hours, and the stop needs neither the outside temperature nor the flow.

Please answer with the reply function on this message. Your choice, please: A or B?
```

## Related Decisions

- **ADR-305 (start in continuous)**: the resume path from continuous; unchanged.
- **ADR-338 (paused PWM after a hand-back, Proposed)**: the resume path from PWM (entry 624); amends ADR-305.
- **ADR-294 (frost guard with SAT off and no thermostat)**: related through OQ2.
- **ADR-334 (frost guard during a hand-back with no thermostat, Accepted 2026-12-10)**: amends ADR-294 so the frost guard acts during this hand-back too (OQ2, entry 608).
- **ADR-199 (cold state and CH-enable rule)**: unchanged; the cold cutoff is a different reason for CH=0.

## References

- Register entries 47, 56, 57, 79, 218, 240, 241, 388, 470, 471, 472, 606, 608, 620, 621, 622, 623, 624, 625, 626, 627, 628, 629, 630, 633, 635 (private register, `docs/sat/decisions/`).
- TASK-3312 (outside-temperature PWM resume, ADR-338), TASK-3386 (fault-stop open points, 2.1.0).
- `src/OTGW-firmware/SATcontrol.ino` at `lane/sat-close` `f8427bcb0` (unpushed, TASK-3036): `:2022`, `:3078`, `:4566-4567`, `:4579`, `:8488`, `:8662`; `:4585` is the lane's resume through the normal start, against entry 624, to be changed in TASK-3036.
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `b33b8f5a4`:
  - `:1702-1703`, `:1752` (flow missing in PWM and suppression today);
  - `:3055-3070` (validity rule, `SAT_FLOW_VALID_MS`), `:3114-3119` (`satGetFlowTemp`);
  - `:4296-4310` (`satDisable` pause vs stop), `:4436-4448`, `:4521-4533` (outside-temperature hand-back), `:4979`, `:5187` (its status and MQTT).
- `docs/sat/firmware-sat-spec.md`: PWM step 0 "Unknown flow temperature", "Flow and return temperature validity".
- OpenTherm Protocol Specification v4.2, section 4.4.1 (Data-Invalid).
- TASK-3036 (implementation).
