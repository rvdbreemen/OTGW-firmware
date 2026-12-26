---
id: "ADR-334"
title: "The frost guard also acts during a SAT hand-back when no thermostat is on the bus (amends ADR-294)"
status: "Accepted"
date: "2026-12-10"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-294"
  - "ADR-333"
  - "ADR-344"
  - "ADR-376"
  - "ADR-379"
  - "ADR-381"
  - "ADR-423"
topics:
  - "sat"
  - "frost-guard"
  - "hand-back"
  - "no-thermostat"
aliases:
  - "entry 460"
  - "entry 461"
  - "ADR-333 OQ2"
  - "frost guard during hand-back"
components:
  - "SAT frost guard owner check"
symbols:
  - "satFrostGuardService"
  - "satFrostGuardDecide"
  - "satOwnsControlSetpoint"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-334 The frost guard also acts during a SAT hand-back when no thermostat is on the bus (amends ADR-294)

## Status

Accepted, 2026-12-10. Guideline-level (ADR-080): checked by the host test in `tests/test_sat_frost_guard.py` (Verification), no `evaluate.py` gate.

Amended by ADR-423 (Proposed 2026-12-26): a safety stop of SAT counts as a hand-back too, so after it the guard acts as with SAT switched off.

## Status History

```yaml
status_history:
  - date: 2026-12-09
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert's B on ADR-333 OQ2 (DM 1580089705993605211); coordinator order 06:12"
    changed_via: adr-kit
  - date: 2026-12-10
    status: Accepted
    changed_by: Robert
    reason: "Robert accepted interactively 08:01 via the BlueFlame session, relayed by the coordinator: \"A: Nu accepteren (Recommended)\"; release 2.0.0 per register entry 609"
    changed_via: adr-kit lifecycle
```

## Terms

- SAT (Smart Autotune Thermostat): the firmware's own boiler controller.
- Hand-back: SAT stops its own control and sends CS=0, CH=1, MM=T once (`satDisable()`), so a thermostat's own requests reach the boiler again. SAT stays enabled and takes over again when the cause is gone.
- Frost guard: ADR-294. While SAT does not control the setpoint and no thermostat frame was seen for 30 s, a measured room at or below 6.0 C makes the gateway send CS=30.0 and CH=1, repeated every 30 s, until 7.0 C.
- CS (control setpoint, MsgID 1), CH (central heating enable, MsgID 0 HB0), MM (max relative modulation, MsgID 14).

## Context

ADR-294 lets the frost guard act only when nobody else owns the setpoint. Its owner check is `in.otherOwner = satOwnsControlSetpoint() || satFrostUserCsInForce(...)` (`SATcontrol.ino:2865-2866`, origin/dev 6ed647e1e), and `satOwnsControlSetpoint()` returns `satIsEnabled()` (`SATcontrol.ino:4275-4278`).

A hand-back keeps SAT enabled. Two hand-backs exist or are coming:

- the outside-temperature hand-back: no outside temperature younger than 1 h (`SATcontrol.ino:4520-4530`, sets `state.sat.bOutsideTempMissing`);
- the flow hand-back of ADR-333 (Proposed): ID25 Data-Invalid or older than 60 s (TASK-3036, sets `state.sat.bFlowTempMissing`).

On a board with a thermostat that is fine: the thermostat controls the boiler during the hand-back. On a board with no thermostat on the bus nobody controls the heating during a hand-back, and the frost guard stays off because SAT counts as the owner. A long outage of the outside temperature source or of the flow reading can then let the house cool down without protection.

What the boiler does on its own when it gets CS=0 and no new setpoint is not traced: it is boiler behaviour, outside our code (Open Questions).

Robert decided on ADR-333 OQ2: "B" (Discord DM 1580089705993605211, 2026-12-09 05:12:22 UTC, a direct reply to the coordinator's DM 1580088832580386919 that put this question with options A, B and C; read back via the Discord API by the coordinator). Option B as asked: "The frost guard (CS=30 + CH=1 at a room <= 6 C, off at 7 C) also works during a SAT hand-back without a thermostat."

Register: entries 460 and 461 (Robert, 2026-11-21) set the frost guard for "SAT off and no thermostat"; entry 485 (Sergeant D, 2026-11-25) fixed the 6 / 7 C thresholds. None of them speaks about a SAT hand-back. This ADR widens the scope of entries 460/461 from "SAT off" to "SAT off, or SAT enabled but handed back"; the thresholds of entry 485 do not change.

## Decision

The frost guard treats SAT as the owner of the setpoint only while SAT is enabled and not in a hand-back; during an outside-temperature or flow hand-back with no thermostat on the bus, the ADR-294 rule acts unchanged (CS=30.0 + CH=1 at a measured room at or below 6.0 C, release at 7.0 C).

The change is in the frost guard's owner input only. `satOwnsControlSetpoint()` itself does not change: OT-Direct uses it to keep the CS override without expiry and to ignore thermostat writes of MsgID 1 while SAT is enabled (`OTDirect.ino:1288`, `:2983`, `:3672`), and those uses stay as they are.

## Decision Contract

### Must

- The owner input of `satFrostGuardService()` is "SAT enabled and not handed back", where handed back means `state.sat.bOutsideTempMissing` or `state.sat.bFlowTempMissing` (the latter once TASK-3036 lands), plus the existing user-CS term.
- All other ADR-294 rules stay: thresholds 6.0 / 7.0 C fixed (entry 485), measured room sources only, 60 s boot wait, no action in monitor mode, during a flash or while `_sat_releasePending`, a thermostat on the bus blocks the guard, commands marked satOwn and kept out of SAT's CS cache.
- The guard keeps sending through `addCommandToQueue(..., satOwn=true)` (`SATcontrol.ino:2849`, signature `OTGW-Core.ino:4000`), so on OT-Direct its CS= passes the ADR-179 refusal of an external CS= as a SAT command, and SAT stays the one owner of MsgID 1 under ADR-179.
- When the hand-back ends and SAT takes over, the guard ends without a CS=0 (the ADR-294 "SAT taking over ends the guard" rule); SAT's next tick sends its own CS, CH and MM.

### Must Not

- No change to `satOwnsControlSetpoint()` or its callers in OTDirect.ino.
- No new setting, MQTT (Message Queuing Telemetry Transport) topic or Home Assistant entity.
- No frost guard action during a hand-back on a board where a thermostat is seen.

### Exceptions

- The restart hand-back at boot (`_sat_quietHandedBack`, `SATcontrol.ino:4500-4505`) is covered by the 60 s boot wait of ADR-294 and by the outside-temperature flag once it is set; it gets no separate term.

### Verification

- Host test, extending `tests/test_sat_frost_guard.py` (compiles the real marked block and the real owner wiring):
  1. SAT enabled, outside hand-back, no thermostat, room 5.9 C: `ENTER` (red on origin/dev 6ed647e1e, where the owner check gives `NONE`).
  2. Same with the flow hand-back flag: ENTER.
  3. Same with a thermostat seen: NONE.
  4. SAT enabled and controlling (no hand-back), room 5.9 C: NONE.
  5. Guard active, hand-back ends: `DROP`, and no CS=0 is queued.
  6. `_sat_releasePending` set: no action.
- Bench (otgw-bench-tester): OT-Direct master mode and Classic + S3, SAT enabled, no thermostat, outside temperature source removed, room fed over MQTT at 5.0 and 7.5 C; expect CS=30/CH=1 and the release.

## Alternatives Considered

- **A: keep ADR-294 as is (Robert's option A).** Nobody controls the heating during a hand-back without a thermostat. Rejected by Robert's "B".
- **C: no hand-back on a board without a thermostat; SAT keeps control on the last values.** SAT would control without a flow reading, against the reason of entry 472. Rejected by Robert's "B".
- **Change `satOwnsControlSetpoint()` to return false during a hand-back.** Simpler on paper, but it would also start the OT-Direct CS expiry and accept thermostat MsgID 1 writes during a hand-back (`OTDirect.ino:2983`, `:3672`), a wider behaviour change than decided. Rejected.

## Consequences

**Positive:**

- A house without a thermostat keeps the frost protection that ADR-294 chose, also during a hand-back.
- One owner check covers both hand-backs; no new threshold or setting.

**Negative:**

- A house without a measured room sensor (BLE or external MQTT) stays unprotected, as under ADR-294.
- Two senders can meet: if SAT resumes in the same pass in which the guard sends, the boiler can get CS=30 just before SAT's own CS. Mitigation: the guard runs after `satControlLoopRun()` (`SATcontrol.ino:8209-8210`) and sees the owner flag of that pass; host test 5 checks the hand-over.
- The guard may now run while SAT is enabled, so the web UI and status show `frost_guard_active` next to an enabled SAT. Mitigation: the existing enter and exit debug lines; no new UI.

## Open Questions

- [x] OQ1: what the boiler does on its own during a hand-back with no thermostat (CS=0, no new setpoint): not traced, boiler behaviour outside our code. Field data from a board without a thermostat would answer it.
  Closed for acceptance, not answered: the readiness summary of 2026-12-10 07:56 put it to Robert as information only. Robert accepted ADR-334 on 2026-12-10, interactive 08:01 in the BlueFlame session, relayed verbatim by the coordinator: "A: Nu accepteren (Recommended)". The field-data check stays a follow-up on TASK-3336.
- [x] OQ2 (Sergeant D, through BlueFlame, information): the guard now acts while SAT is enabled. Entries 460/461 are Robert's decisions and entry 485 is unchanged, so no register entry of Sergeant D is contradicted; he is told for information, and an objection from him becomes a new question.
  Closed for acceptance: this is information, not a question. Robert accepted ADR-334 on 2026-12-10, interactive 08:01 in the BlueFlame session, relayed verbatim by the coordinator: "A: Nu accepteren (Recommended)". BlueFlame still tells Sergeant D; an objection from him becomes a new question.
- [x] OQ4 (Robert): release 2.0.0 or 2.1.0? DECIDED: 2.0.0. Robert answered "A" (= 2.0.0) on 2026-12-09 11:33:39 UTC = 12:33 local (Discord DM 1580185659425951898, a reply to BlueFlame's DM 1580093626279665686 that held this one question; read back via the Discord REST API, not edited), recorded as register entry 609. The question as asked: A) 2.0.0, a small change plus 6 host tests and a bench on OTGW32 and Classic, closing a gap that ships in 2.0.0 today; B) 2.1.0, the gap stays as a known limit. The implementation task is TASK-3336 (milestone 2.0.0, depends on TASK-3036 for case 2).
- [x] OQ3 (Robert): acceptance after the 6 host tests above are green on the real code and TASK-3036 has landed (for the flow flag). OQ4 is decided (entry 609). Robert's "B" is recorded as register entry 608.
  Robert accepted ADR-334 on 2026-12-10, interactive 08:01 in the BlueFlame session, relayed verbatim by the coordinator: "A: Nu accepteren (Recommended)". He accepts the decision now; the 6 host tests and the bench stay acceptance criteria of TASK-3336, and the flow case becomes active only once TASK-3036 (ADR-333, still Proposed) lands.
- [x] OQ5: the OpenTherm-loss hand-back. `satDisable()` already has a wider "handed back" expression, `state.sat.bOtLinkLost || state.sat.bOutsideTempMissing` (`SATcontrol.ino:4303`, origin/dev 56548a581; `bOtLinkLost` is set at `:4422`). The owner input of this ADR is narrower on purpose: outside-temperature and flow hand-back only, as entries 608/609 decided. Without an OpenTherm link the guard's CS=30 cannot reach the boiler anyway, and no decision covers that case. The implementation must not reuse the `:4303` expression as is; whether the OpenTherm-loss case needs the guard is not asked.
  Closed for acceptance as out of scope: Robert accepted ADR-334 on 2026-12-10, interactive 08:01 in the BlueFlame session, relayed verbatim by the coordinator: "A: Nu accepteren (Recommended)". The OpenTherm-loss case stays outside this ADR.

## Related Decisions

- **ADR-294 (frost guard with SAT off and no thermostat)**: amended; its owner check is widened, all other rules stay.
- **ADR-179 (owner of the control setpoint while SAT is enabled)**: unchanged. SAT stays the owner of MsgID 1 through `satOwnsControlSetpoint()`; the frost guard acts as part of SAT (satOwn marker), it is not a second owner.
- **ADR-333 (flow hand-back)**: the second hand-back this ADR covers; settles its OQ2.

## References

- Robert, Discord DM 1580089705993605211 (2026-12-09 05:12:22 UTC), reply to DM 1580088832580386919.
- Robert, Discord DM 1580185659425951898 (2026-12-09 11:33:39 UTC), reply to DM 1580093626279665686: release 2.0.0.
- Register entries 460, 461, 485, 472, 608, 609.
- `SATcontrol.ino:2853-2869`, `:4275-4278`, `:4520-4530`, `:8209-8210`; `OTDirect.ino:1288`, `:2983`, `:3672` (origin/dev 6ed647e1e).
- TASK-3336 (implementation of this ADR), TASK-3036 (flow hand-back), TASK-3021 (frost guard).
