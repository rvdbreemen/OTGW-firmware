---
id: "ADR-334"
title: "The frost guard also acts during a SAT hand-back when no thermostat is on the bus (amends ADR-294)"
status: "Proposed"
date: "2026-12-09"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-294"
  - "ADR-333"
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

Proposed, 2026-12-09.

## Status History

```yaml
status_history:
  - date: 2026-12-09
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert's B on ADR-333 OQ2 (DM 1580089705993605211); coordinator order 06:12"
    changed_via: adr-kit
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

The frost guard treats SAT as the owner of the setpoint only while SAT is enabled AND not in a hand-back; during an outside-temperature or flow hand-back with no thermostat on the bus, the ADR-294 rule acts unchanged (CS=30.0 + CH=1 at a measured room at or below 6.0 C, release at 7.0 C).

The change is in the frost guard's owner input only. `satOwnsControlSetpoint()` itself does not change: OT-Direct uses it to keep the CS override without expiry and to ignore thermostat writes of MsgID 1 while SAT is enabled (`OTDirect.ino:1288`, `:2983`, `:3672`), and those uses stay as they are.

## Decision Contract

### Must

- The owner input of `satFrostGuardService()` is "SAT enabled and not handed back", where handed back means `state.sat.bOutsideTempMissing` or `state.sat.bFlowTempMissing` (the latter once TASK-3036 lands), plus the existing user-CS term.
- All other ADR-294 rules stay: thresholds 6.0 / 7.0 C fixed (entry 485), measured room sources only, 60 s boot wait, no action in monitor mode, during a flash or while `_sat_releasePending`, a thermostat on the bus blocks the guard, commands marked satOwn and kept out of SAT's CS cache.
- The guard keeps sending through `addCommandToQueue(..., satOwn=true)` (`SATcontrol.ino:2849`, signature `OTGW-Core.ino:4000`), so on OT-Direct its CS= passes the ADR-179 refusal of an external CS= as a SAT command, and SAT stays the one owner of MsgID 1 under ADR-179.
- When the hand-back ends and SAT takes over, the guard ends without a CS=0 (the ADR-294 "SAT taking over ends the guard" rule); SAT's next tick sends its own CS, CH and MM.

### Must Not

- No change to `satOwnsControlSetpoint()` or its callers in OTDirect.ino.
- No new setting, MQTT topic or Home Assistant entity.
- No frost guard action during a hand-back on a board where a thermostat is seen.

### Exceptions

- The restart hand-back at boot (`_sat_quietHandedBack`, `SATcontrol.ino:4500-4505`) is covered by the 60 s boot wait of ADR-294 and by the outside-temperature flag once it is set; it gets no separate term.

### Verification

- Host test, extending `tests/test_sat_frost_guard.py` (compiles the real marked block and the real owner wiring):
  1. SAT enabled, outside hand-back, no thermostat, room 5.9 C: ENTER (red on origin/dev 6ed647e1e, where the owner check gives NONE).
  2. Same with the flow hand-back flag: ENTER.
  3. Same with a thermostat seen: NONE.
  4. SAT enabled and controlling (no hand-back), room 5.9 C: NONE.
  5. Guard active, hand-back ends: DROP, and no CS=0 is queued.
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

- [ ] OQ1: what the boiler does on its own during a hand-back with no thermostat (CS=0, no new setpoint): not traced, boiler behaviour outside our code. Field data from a board without a thermostat would answer it.
- [ ] OQ2 (Sergeant D, through BlueFlame, information): the guard now acts while SAT is enabled. Entries 460/461 are Robert's decisions and entry 485 is unchanged, so no register entry of Sergeant D is contradicted; he is told for information, and an objection from him becomes a new question.
- [ ] OQ4 (Robert): release 2.0.0 or 2.1.0? His "B" (register entry 608) names no release. Our advice: 2.0.0. The change is small (the owner input of one function, plus a host test) and the gap it closes exists in 2.0.0 already: the outside-temperature hand-back is shipped today, so without the change a house without a thermostat stays unprotected in 2.0.0 during that hand-back. Risk: one more code path in the frost guard close to the release; the host test and a bench on both boards limit it. With 2.1.0 the gap stays in 2.0.0 and is a known limit for the release notes.
- [ ] OQ3 (Robert): acceptance after the host test above, after TASK-3036 has landed (for the flow flag), and after OQ4. Robert's "B" is recorded as register entry 608.

## Related Decisions

- **ADR-294 (frost guard with SAT off and no thermostat)**: amended; its owner check is widened, all other rules stay.
- **ADR-179 (owner of the control setpoint while SAT is enabled)**: unchanged. SAT stays the owner of MsgID 1 through `satOwnsControlSetpoint()`; the frost guard acts as part of SAT (satOwn marker), it is not a second owner.
- **ADR-333 (flow hand-back)**: the second hand-back this ADR covers; settles its OQ2.

## References

- Robert, Discord DM 1580089705993605211 (2026-12-09 05:12:22 UTC), reply to DM 1580088832580386919.
- Register entries 460, 461, 485, 472, 608.
- `SATcontrol.ino:2853-2869`, `:4275-4278`, `:4520-4530`, `:8209-8210`; `OTDirect.ino:1288`, `:2983`, `:3672` (origin/dev 6ed647e1e).
- TASK-3036 (flow hand-back), TASK-3021 (frost guard).
