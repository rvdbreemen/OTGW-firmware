---
id: "ADR-333"
title: "SAT hands control back to the thermostat when the flow temperature (ID25) is Data-Invalid or older than 60 s, and resumes through its normal start path (replaces the keep-control flow-missing rule of entries 218 and 241)"
status: "Proposed"
date: "2026-12-07"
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

# ADR-333 SAT hands control back to the thermostat when the flow temperature (ID25) is Data-Invalid or older than 60 s, and resumes through its normal start path (replaces the keep-control flow-missing rule of entries 218 and 241)

## Status

Proposed, 2026-12-07. Guideline-level (ADR-080): to be checked by the host test of TASK-3036 AC1 and the bench of AC2. Decision on the hand-back: Sergeant D, register entries 471 (point 2) and 472 (Q-471a = A, 2026-11-22). The resume half is OUR INTERPRETATION (entry 472 "Open: return to SAT control after the flow comes back (assumed normal start)"), not a recorded decision. Acceptance waits for Robert's yes; the resume half stays marked as interpretation until Sergeant D confirms it.

## Status History

```yaml
status_history:
  - date: 2026-12-07
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "TASK-3036 AC6; coordinator order 20:41 after Robert's 'highest priority to SAT tasks' (19:52)"
    changed_via: adr-kit
```

## Terms

- SAT (Smart Autotune Thermostat): the firmware's own boiler controller.
- ID25: OpenTherm MsgID 25, the boiler flow water temperature.
- Data-Invalid: the OpenTherm reply type a slave sends when it knows the MsgID but has no valid value (OpenTherm v4.2 section 4.4.1).
- CS (control setpoint, MsgID 1), CH (central heating enable, MsgID 0 HB0), MM (max relative modulation, MsgID 14).
- Hand-back: SAT stops its own control and sends CS=0, CH=1, MM=T once, so the thermostat's own requests reach the boiler again (`satDisable()`, the entry-47 hand-back).
- PWM (pulse-width modulation): SAT's on/off burn mode.

## Context

Today (origin/dev `b33b8f5a4`) a flow temperature that is Data-Invalid, Unknown-DataID, never received, or older than 60 s counts as missing. This follows entry 218 (QD-6 = A) with the 60 s limit of entry 241 (QD-6b = A):
- `SAT_FLOW_VALID_MS = 60000` (`SATcontrol.ino:3062`); `satFlowFeedClass()` (`:3066-3070`); `satGetFlowTemp()` returns 0.0 when missing (`:3114-3119`).
- The consequence is "keep control": PWM goes idle and SAT sends the continuous setpoint (`satApplyPWM`, `:1702-1703`); the modulation suppression does nothing (`:1752`). The comment at `:3055-3057` names entries 218 and 241 and thermo-nova `pwm.py:122-128`, `heating_control.py:149-150`.
- No ADR records this rule. It lives in the code, in `docs/sat/firmware-sat-spec.md` (the PWM step 0 "Unknown flow temperature" and the "Flow and return temperature validity" paragraph) and in the register.

Sergeant D changed it:
- **Entry 471 point 2** (Q-470a, answer 1, 2026-11-22): when the boiler answers ID25 with Data-Invalid, SAT stops its control and hands back to the thermostat. His reason: "If there is a malfunction to the flow water sensor the boiler will stop working."
- **Entry 472** (Q-471a = A, 2026-11-22): an invalid flow, or one older than 60 s, makes SAT hand back. It replaces the keep-control consequence of entries 218 and 241; the 60 s limit of entry 241 stays, so one lost reply does not end SAT. Release 2.0.0 (our reading in entry 472, as the question stated).
- **Open in entry 472:** what happens when the flow comes back. The register reads it as SAT's normal start path, "to confirm when the rule is built".

The firmware already has a hand-back that pauses SAT while it stays enabled, for a missing outside temperature (entries 56, 57, 79; `satRestartStep()` step 4, `:4447-4448`; set at `:4521-4526`, cleared at `:4532-4533`). It sends the hand-back once, stays quiet, shows `sat/outside_temp_missing` (`:5187`) and the status field `outside_temp_missing` (`:4979`), and resumes on the first pass with a valid value. `satDisable()` treats that pause as "SAT still enabled": SH=, SW= and TC= are not restored (`:4303-4306`).

## Decision

While SAT is enabled and not in simulation, a flow temperature that `satFlowFeedClass()` does not class as fresh (Data-Invalid, Unknown-DataID, or no valid sample for 60 s) makes SAT hand control back to the thermostat once, through the same pause mechanism as the missing outside temperature: `satDisable()` with SAT still enabled, then quiet, with a narrate line, a status flag `flow_temp_missing` and the MQTT (Message Queuing Telemetry Transport) state `sat/flow_temp_missing`.

When `satFlowFeedClass()` is fresh again, the flag clears and SAT takes control back through its normal start path: the start in continuous of ADR-305, with the entry-348 start sequence. This resume rule is OUR INTERPRETATION of entry 472's open point and is marked so in the code comment.

This replaces the keep-control consequence of entries 218 and 241 (PWM idle, continuous setpoint). The 60 s limit and the definition of "missing" stay as they are.

## Decision Contract

### Must

- Use the existing classification: `satFlowFeedClass()` with `SAT_FLOW_VALID_MS` 60 s. Do not add a second timer. The class is already "no valid flow sample for 60 s": a Data-Invalid reply does not refresh the feed, so the class turns DataInvalid or Stale only once the last valid sample is 60 s old (`SATboilerFeed.h`, `satFeedFresh()` and `satFeedClassify()`). A second 60 s counter on top would make the limit 120 s, against entry 472.
- Hand back once per missing period (CS=0, CH=1, MM=T through `satDisable()`), as a pause with SAT still enabled: no restore of SH=, SW=, TC= (entry 240 applies only to a real stop).
- While the flag is set, SAT sends nothing of its own (the same gate position as the outside-temperature hand-back in `satRestartStep()`).
- Publish the state: status JSON field `flow_temp_missing`, retained MQTT `sat/flow_temp_missing`, and one narrate line on entry and one on resume.
- Cite entries 471 and 472 in the code comment, and mark the resume rule as our interpretation.
- Keep the simulation exempt (`satFlowFeedClass()` returns Valid in simulation, `:3067`).

### Must Not

- Keep control with PWM idle and the continuous setpoint while the flow is missing. That is the old rule.
- Hand back on a single lost reply: the 60 s limit stays.
- Restore PWM or a saved mode on resume. The start is the ADR-305 start in continuous. Q-START1 is about the same question for the outside-temperature hand-back. It was asked 2026-12-07 as Q-START1 (Discord 1579570026107641867, question 2 of 3 in one message); the answer is not unambiguous: "my answer is C" (1579608903195431033) and "my answer is A" (1579609158498525185) carry no question id (register entry 605). BlueFlame re-asks it as Q-START1b; if Sergeant D answers A there, the same answer applies here through a new ADR, not silently.

### Exceptions

- A boiler whose ID25 is Unknown-DataID (class Unsupported) is not fresh at once and for good, so SAT hands back and never takes over. That follows from entries 470/471 (ID25 is the input SAT relies on); it is listed here so nobody mistakes it for a bug.
- A boot where ID25 was never received: it counts as missing only 360 s after the boot (`SAT_FLOW_NEVER_GRACE_MS`, TASK-3036 fix at wt-sat 93f0a4080), the 300 s thermostat-quiet wait of SAT's own PM=25 plus 60 s for one answer. The first build used the end of the boot silence (entry 388) + 60 s = 120 s, which handed back before SAT could ask. This is OUR INTERPRETATION: entry 472 does not cover the boot. Open as OQ4.
- While SAT has handed back for a missing flow, it keeps its own PM=25 read of ID25 running (gate `bActive || bFlowTempMissing`, and a call in the flow-gate branch; TASK-3036 fix). A read only: no CS, CH or MM. OUR INTERPRETATION, open as OQ5.
- An OpenTherm loss (`bOtLinkLost`) already hands back through its own path. The flow gate does not send a second hand-back during a loss.

### Verification

- Host test on the real code (TASK-3036 AC1): a Data-Invalid ID25 reply held for 60 s gives the hand-back (CS=0, CH=1, MM=T) and the flag on the fix; on the old code it gives PWM idle and the continuous setpoint. A single Data-Invalid reply under 60 s gives no hand-back. A valid flow afterwards clears the flag and starts in continuous.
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

- **A board without a thermostat on the bus** (OT-Direct, or a Classic with no thermostat) has no one to hand back to. The frost guard of ADR-294 covers only "SAT off". Open Question 2.
- **A boiler with a flapping ID25** (Data-Invalid now and then for more than 60 s) toggles between SAT and the thermostat. Each resume starts in continuous with the entry-348 start sequence. The field capture of entry 241 showed gaps up to 40.8 s, under the 60 s limit; longer gaps were not seen.
- **Hand-back flapping on a PIC board with a sparse ID25 source.** When the flow only comes from SAT's own PM=25 and alternative slots are rare or a PM=25 goes unanswered (60 s slot timeout), one answer makes the flow fresh for 60 s, SAT resumes, and the next gap hands back again (CS=0, CH=1, MM=T each time). Not seen in the field or covered by the test. Mitigation: a count or narration per hand-back so a bench or field read shows it; hysteresis only on evidence, through Sergeant D.
- **Status surface grows** by one flag and one MQTT topic. MQTT.md, the REST docs and the web UI status need a line.
- **Not verified on a real boiler** with a real flow-sensor fault. The bench can only simulate a Data-Invalid reply.

## Open Questions

- [ ] OQ1 (Sergeant D, through BlueFlame): when the flow comes back, does SAT take control back through its normal start (continuous, ADR-305)? This ADR assumes yes (entry 472 "to confirm when the rule is built").
- [x] OQ2 (Robert): on a board with no thermostat on the bus, what happens during a flow hand-back? DECIDED: Robert "B" (Discord DM 1580089705993605211, 2026-12-09 05:12:22 UTC, reply to the coordinator's DM 1580088832580386919): the ADR-294 frost guard also acts during a SAT hand-back without a thermostat (outside-temperature and flow hand-back alike). Worked out in ADR-334 (Proposed); a register entry for his answer is still to be written.
- [ ] OQ4 (Sergeant D, through BlueFlame): when ID25 was never received since boot, when may the hand-back fire? Built at wt-sat 9e4607ab5: 120 s after boot (`SAT_BOOT_SILENCE_MS` + `SAT_FLOW_VALID_MS`, `SATcontrol.ino:4559-4560`). On a PIC board whose thermostat never reads ID25 the flow only comes from SAT's own PM=25 (entry 276, TASK-1653), which can fire 300 s after boot at the earliest (`SATpm25Poll.h:29`, thermostat-quiet counted from boot) and only while SAT is active (`SATcontrol.ino:2020`). Options: (a) as built, 120 s: those boards are handed back before SAT ever asked and never come back (OQ5); (b) at the first pass after the 60 s boot silence (entries 388, 395): the same, sooner; (c) a flow that was never received does not trigger the hand-back; only a flow that was received and then turned Data-Invalid or stale, or an Unknown-DataID answer, does. (d) 360 s from boot, as built in the TASK-3036 fix. Our advice: (d), 360 s from boot (the 300 s PM=25 thermostat-quiet wait + 60 s for one answer), as built in the TASK-3036 fix: it keeps entry 472 (a boiler that never answers ID25 is handed back) and gives SAT the time to ask first. (c) would keep SAT in control of a boiler that never answers. Drafted as Q-HANDBACK2 (option B), with Q-HANDBACK1 for OQ5; second read of both drafts by otgw-docs on 2026-12-07. Neither was ever posted (BlueFlame's REST scan of #dev-sat-mqtt back to 2026-11-28, relayed by the coordinator on 2026-12-10 08:00): not asked yet.
- [ ] OQ5 (Sergeant D, through BlueFlame): may SAT keep asking ID25 with PM=25 while it has handed the boiler back for a missing flow? As built it cannot: the flow gate returns inside `satRestartStep()` (`SATcontrol.ino:4571`, function `:4495-4596`) and `satPm25PollStep()` runs only after it (`:8479`, `:8483`) and only with SAT active (`:2020`). On a PIC board whose thermostat never reads ID25 no flow can then come back, so SAT never resumes. Our advice: yes; PM=25 is a read, not a control command, as the reads entry 395 allows during the boot silence. OUR INTERPRETATION; until answered this ADR is not ready for acceptance.
- [ ] OQ6 (Sergeant D, through BlueFlame; drafted as Q-FAULTSTOP3, never posted): which rule wins when a boiler fault (MsgID 0 bit 0) and a missing flow come together? Today the flow hand-back runs first: `satRestartStep()` is called at `SATcontrol.ino:8435`, the fault check is at `SATcontrol.ino:8609` (origin/dev 1c3b2ae9e), so SAT sends CS=0, CH=1, MM=T and the thermostat may ask for heat during the fault. Register entry 606 (his words: stop the boiler in a fault, CH=0 and CS=10 until the fault clears) points the other way. If he answers that the fault wins, this ADR gets one more exception: no flow hand-back while the fault bit is set. Pending the confirmation of entry 606 (TASK-3328); Q-FAULTSTOP3 was drafted but never posted (same scan).
- [ ] OQ3 (Robert): acceptance after the TASK-3036 host test, and after OQ4, OQ5 and OQ6.

## Related Decisions

- **ADR-305 (start in continuous)**: the resume path; unchanged.
- **ADR-294 (frost guard with SAT off and no thermostat)**: related through OQ2.
- **ADR-199 (cold state and CH-enable rule)**: unchanged; the cold cutoff is a different reason for CH=0.

## References

- Register entries 47, 56, 57, 79, 218, 240, 241, 388, 470, 471, 472 (private register, `docs/sat/decisions/`).
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `b33b8f5a4`:
  - `:1702-1703`, `:1752` (flow missing in PWM and suppression today);
  - `:3055-3070` (validity rule, `SAT_FLOW_VALID_MS`), `:3114-3119` (`satGetFlowTemp`);
  - `:4296-4310` (`satDisable` pause vs stop), `:4436-4448`, `:4521-4533` (outside-temperature hand-back), `:4979`, `:5187` (its status and MQTT).
- `docs/sat/firmware-sat-spec.md`: PWM step 0 "Unknown flow temperature", "Flow and return temperature validity".
- OpenTherm Protocol Specification v4.2, section 4.4.1 (Data-Invalid).
- TASK-3036 (implementation).
