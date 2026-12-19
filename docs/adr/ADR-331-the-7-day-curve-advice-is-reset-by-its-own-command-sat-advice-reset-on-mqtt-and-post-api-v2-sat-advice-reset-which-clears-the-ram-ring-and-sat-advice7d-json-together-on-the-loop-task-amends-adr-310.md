---
id: "ADR-331"
title: "The 7-day curve advice is reset by its own command, sat/advice_reset on MQTT and POST /api/v2/sat/advice_reset, which clears the RAM ring and /sat_advice7d.json together on the loop task (amends ADR-310)"
status: "Superseded"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: "ADR-352"
related:
  - "ADR-340"
  - "ADR-352"
topics:
  - "sat"
  - "curve-advice"
  - "reset"
aliases:
  - "advice_reset"
  - "TASK-3173 AC12"
components:
  - "SAT 7-day curve advice (SATcontrol.ino)"
  - "REST /api/v2/sat"
  - "MQTT sat command table"
symbols:
  - "satAdviceClear"
  - "satAdviceRestore"
  - "SAT_ADV_FILE"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-331 The 7-day curve advice is reset by its own command, sat/advice_reset on MQTT and `POST /api/v2/sat/advice_reset`, which clears the RAM ring and /sat_advice7d.json together on the loop task (amends ADR-310)

## Status

Superseded by ADR-352, 2026-12-18.

Decision maker: Robert (accepted 2026-12-10, see Open Questions). TASK-3173 AC12 leaves the choice of surface to the implementer, recorded in ADR-310; the coordinator's note of 2026-12-02 says "the architect amends ADR-310 before commit (a)". Milestone 2.1.0 (Robert, answer A, DM 1577690394823491627). Acceptance is Robert's.

## Status History

```yaml
status_history:
  - date: 2026-12-07
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Coordinator order 2026-12-07 01:02: TASK-3173, amend ADR-310 with the advice reset path (AC12) before commit (a)"
    changed_via: adr-kit
  - date: 2026-12-10
    status: Accepted
    changed_by: Robert
    reason: "Robert accepted interactively at about 07:54 via the BlueFlame session, relayed by the coordinator: \"A: Accepteren voor 2.1.0 (Recommended)\"; milestone 2.1.0"
    changed_via: adr-kit lifecycle
  - date: 2026-12-18
    status: Superseded
    changed_by: Claude (otgw-architect)
    reason: Superseded by ADR-352, accepted by Robert 2026-12-18 (interactive, relayed)
    changed_via: adr-kit lifecycle
```

## Context

ADR-310 (Accepted) keeps the 7-day curve advice in a RAM ring of 7 daily slots and in its own file `/sat_advice7d.json` (`SAT_ADV_FILE`, `src/OTGW-firmware/SATcontrol.ino:7560`). It names no way to clear it. TASK-3173 AC12 asks for one command that clears the ring and the file together; AC13 asks for a host test that a reset clears both in one step, and that a restore from a missing or empty file leaves an empty ring.

FACT (origin/dev fbfb28f8b, opened 2026-12-07):

- SAT (Smart Autotune Thermostat) commands follow two parallel surfaces: `POST /api/v2/sat/<sub>` (`restAPI.ino`, e.g. `reset_integral` at `:1452-1456`) and an entry in the MQTT SAT command table (`MQTTstuff.ino:729` `{ "reset_integral", nullptr, _satResetIntegralCmd }`, ADR-078).
- The REST handler runs on the async_tcp task. For loop-task state the existing pattern only queues the work and loop() does it: `reset_water_total` (`restAPI.ino:900-909`, the TASK-1176 pattern, `queueDHWWaterMeterReset()`).
- `POST /api/v2/sat/flush` (`restAPI.ino:1457` ff.) clears short-lived SAT data (`satFlushShortLivedData()`, `SATcontrol.ino:4562`): the PID (proportional-integral-derivative) integral and the cycle window.
- `satAdviceRestore()` returns early when the file does not exist (`SATcontrol.ino:7623`, `if (!LittleFS.exists(...)) return;`) without clearing the ring; only a parse failure clears it and removes the file (`:7632`).
- A filesystem OTA (over-the-air) update keeps `/sat_advice7d.json` through the keep list (`OTGW-ModUpdateServer-esp32.h:989`).

## Decision

The advice store gets its own reset command, `advice_reset`, on both SAT surfaces; it clears the RAM ring and `/sat_advice7d.json` together, on the loop task.

1. **Surfaces.** `POST /api/v2/sat/advice_reset` and the MQTT command `sat/advice_reset` (one new row in the SAT command table, payload ignored, like `reset_integral`).
2. **Task.** The REST handler only queues the reset and answers 200 `{"status":"ok"}`; loop() runs it, as `reset_water_total` does. MQTT commands already run on the loop task.
3. **What it does, in one step.** `satAdviceClear()` on the ring, then `LittleFS.remove(SAT_ADV_FILE)`, then the next REST and MQTT advice output shows `state` `insufficient_samples` with `sample_count` 0. The 3 h coefficient-settle hold of AC10 is not restarted by a reset (the coefficient did not change).
4. **Restore.** A missing or empty file leaves an empty ring (`satAdviceRestore()` clears the ring before its early return), so a later save cannot write back days from before the reset.
5. **Not folded into other resets.** `reset_integral` and `flush` do not touch the advice: they clear short-lived control state, while the advice is a 7-day read-only record a user may want to keep across a PID reset.

## Decision Contract

### Must

- Clear the ring and the file in the same loop pass; never one without the other.
- Run the clear on the loop task; the REST handler queues only.
- Leave an empty ring after a restore from a missing or empty file.

### Must Not

- Clear the advice from `reset_integral`, `flush` or a settings save.
- Change any setting or control state (ADR-310: the advice is read-only).
- Add a Home Assistant discovery row for the command (TASK-3173 AC5: no HA discovery row).

### Exceptions

- None.

### Verification

- TASK-3173 AC13: a host test on the real `SATcontrol.ino` advice block, red on beta.504 source a8a598948 and green on the fix: (a) a reset clears ring and file in one step; (b) a restore from a missing or an empty file leaves an empty ring, and the next save writes no stale days.
- A source check that `reset_integral` and `flush` do not call the advice clear (grep in the same test).
- Bench (otgw-bench-tester, TASK-3173 AC6 run): `POST /api/v2/sat/advice_reset`, then `/api/v2/sat/status` shows `insufficient_samples` and sample count 0, and `/sat_advice7d.json` is gone.

## Alternatives Considered

- **Fold the clear into the existing SAT reset (`reset_integral`) or `flush`.** One command fewer, but a PID reset or flush (a control action users run when the room swings) would wipe 7 days of advice data. Rejected.
- **Only a file delete through FSexplorer.** No new code, but the RAM ring would write the old days back at the next save (the bug AC13 targets). Rejected.
- **A settings-style flag (`sat_advice_reset=1` in `POST /api/v2/settings`).** Fits the settings form, but a one-shot action in a settings store is misleading and needs a clear-after-use rule. Rejected.

## Consequences

**Positive:**

- A user or tester can start the 7-day advice fresh after a hardware change (new radiators, a moved sensor) without touching control state.
- The reset cannot leave the ring and the file out of step.

**Negative:**

- Two more command names on the SAT surfaces, documented in `docs/api/MQTT.md` and the REST docs (TASK-3173 AC5).
- A reset during the day loses that day's partial slot too (intended: a reset starts from zero).

## Open Questions

- [x] Robert: accept this ADR (milestone 2.1.0, with TASK-3173).
  Answered by Robert, 2026-12-10, interactive at about 07:54 (estimate, BlueFlame relay) in the BlueFlame session,
  relayed verbatim by the coordinator: "A: Accepteren voor 2.1.0 (Recommended)".

## Related Decisions

- **ADR-310** (Accepted): amended; adds the reset path for its RAM ring and file.
- **ADR-078** (Accepted): the MQTT sub-command dispatch table the new row goes into.
- **ADR-176** (Accepted): `reset_water_total`, the REST-queues-loop-runs precedent.

## References

- `src/OTGW-firmware/SATcontrol.ino:7184`, `:7560`, `:7623`, `:7632`, `:4562`; `src/OTGW-firmware/restAPI.ino:900-909`, `:1452-1460`; `src/OTGW-firmware/MQTTstuff.ino:675`, `:729`; `src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h:989` (origin/dev fbfb28f8b).
- TASK-3173 (AC5, AC6, AC10, AC12, AC13).
