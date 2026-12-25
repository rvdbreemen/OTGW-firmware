---
id: "ADR-408"
title: "SAT gains, rounding and the restore of the PID state as decided since ADR-197 (amends ADR-197 and ADR-198)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-197"
  - "ADR-198"
topics:
  - "sat"
  - "pid"
  - "gains"
  - "rounding"
aliases:
  - "Kp fixed factor 2"
  - "Kd factor 0.04"
components:
  - "SATpid"
  - "SATcontrol"
symbols:
  - "SAT_PID_KP_FACTOR"
  - "SAT_PID_KD_FACTOR"
  - "_pidCalculateGains"
  - "satZoneKp"
  - "satLoadPidState"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-408 SAT gains, rounding and the restore of the PID state as decided since ADR-197 (amends ADR-197 and ADR-198)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "ADR-197 no longer matches the decisions taken after it; this record writes them down and decides nothing new"
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They did not read this text; the coordinator read it in full at 0cb659e8b and approved it, 2026-12-25 22:18; after that only abbreviations were written out. The decisions themselves are older: the register entries named in the text."
    changed_via: adr-kit lifecycle
```

## Context

SAT (Smart Autotune Thermostat) corrects the heating curve with a PID (Proportional Integral Derivative) controller. ADR-197 describes that controller. After it was accepted, Sergeant D and Robert changed the gains and the rounding. The code follows those decisions, but ADR-197 and point 6 of ADR-198 still state the old values. A correction note in ADR-197 of 2026-11-03 also says that the restore after a restart does not wait for the clock, and it does.

A draft about Kp with number 351 was written on 2026-12-12 and never published. This record replaces it.

## Decision

This record decides nothing new. It states what was decided after ADR-197, by entry number of the private SAT decision register.

1. **Kp.** `Kp = 2 x curve value / divisor`, with divisor 4 for underfloor heating and 3 otherwise. The fixed 2 (`SAT_PID_KP_FACTOR`) replaces the heating curve coefficient of the user. The curve value itself still contains that coefficient. This holds for the main PID (Sergeant D, entry 666) and for every extra room, called a zone (Robert, entry 668).
2. **Ki.** `Ki = Kp / 8400`, from the rounded Kp. Unchanged, apart from the rounding.
3. **Kd.** `Kd = 0.04 x 8400 x Kp`, from the rounded Kp. The factor was 0.07 in ADR-197 (Sergeant D, entries 477 and 480). Zones have no Kd.
4. **Rounding.** Not everything to 3 decimals, as ADR-197 says, but as thermo-nova does (Sergeant D, entries 482 and 490):

   | Value | Decimals |
   |---|---|
   | Kp, Ki, Kd | 6 |
   | P, I, D and the raw derivative | 3 |
   | Output of the PID | 1 |

   A value exactly halfway goes to the even digit, as in Python. For zones, Kp and Ki are rounded to 6 decimals too (Robert, entries 670 and 671).
5. **Restore after a restart waits for the clock.** The time of the last derivative step is stored as clock time, so it means nothing while the clock is not set by NTP (Network Time Protocol). SAT therefore restores the state only when the clock is set. When the clock is still unknown 60 s after the start, the state counts as not valid and SAT hands the boiler back once (Sergeant D, entry 140). A stored state has no maximum age (entry 74).

**Decision Maker:** Sergeant D for points 1, 3, 4 and 5; Robert van den Breemen for the zones in points 1 and 4. The text is by Agent: Claude (otgw-architect).

How often the state is stored is not part of this record.

## Decision Contract

### Must

- Use `SAT_PID_KP_FACTOR` and `SAT_PID_KD_FACTOR`, and the same Kp formula for the main PID and every zone.
- Calculate Ki and Kd from the rounded Kp.
- Round as in the table of point 4, halfway to even.
- Restore the PID state only with a set clock.

### Must Not

- Multiply Kp by the heating curve coefficient.
- Add a setting, REST key or MQTT (Message Queuing Telemetry Transport) topic for the two factors.
- Discard a stored state because of its age.

### Exceptions

- None.

### Verification

- `tests/test_sat_pid_kp_factor.py`: Kp, Ki and Kd at three coefficients, and the Kp of a zone with its rounding.
- `tests/test_sat_autogains_removed.py`: the gains over a grid of curve values.
- `tests/test_sat_pid_persist.py`: `test_no_clock_waits_for_ntp` and `test_file_older_than_30_minutes_is_still_restored`.

These tests exist on `dev`. They were not run for this record: it changes no code. The formulas and the rounding were compared with the code at `dev` 799f4751e.

## Alternatives Considered

- **Leave ADR-197 as it is and rely on the code comments.** Not chosen: somebody who reads ADR-197 finds a Kd that is 75 % too high and a Kp that depends on the coefficient.
- **Replace ADR-197 as a whole.** Not chosen: most of it still holds, and ADR-204 and ADR-259 already amend it in the same way.
- **One record per change.** Not chosen: these are values of the same controller, and no new decision is taken.

## Consequences

**Benefits**

- The record of the PID matches the code and the decisions again on these points.

**Trade-offs**

- To know the whole controller a reader needs ADR-197, ADR-204, ADR-259 and this record.
- The gains differ from thermo-nova on purpose: Kp by the fixed 2, and Kd by the factor 0.04.
- At a coefficient other than 2.0 the gains differ from firmware before the change of Kp, by the factor 2 / coefficient at the same curve value.

**Risks and mitigations**

- *Risk:* the record and the code drift apart again. *Mitigation:* the tests above fail when a factor or the rounding of a gain changes; whoever changes them updates the record.

## Open Questions

None.

## Related Decisions

- ADR-197: amended. Decision 1 (rounding), decision 2 (Kp and Kd) and the words "no NTP gate" in decision 7 and in the correction note no longer hold.
- ADR-198: amended. Point 6 (the coefficient in Kp, and no rounding) no longer holds.
- ADR-204 and ADR-259: the resets and the halving of the integral. Unchanged.

## References

- `src/OTGW-firmware/SATpid.ino`: the constants, `satRoundHalfEvenDecimals()`, `_pidCalculateGains()` and the output step.
- `src/OTGW-firmware/SATcontrol.ino`: `satZoneKp()`, `satZonePidAdvance()`, `satLoadPidState()`, `satRestartStep()`.
- TASK-1415 (restore), TASK-3041 (Kd), TASK-3050 (rounding), TASK-3438 (Kp).
