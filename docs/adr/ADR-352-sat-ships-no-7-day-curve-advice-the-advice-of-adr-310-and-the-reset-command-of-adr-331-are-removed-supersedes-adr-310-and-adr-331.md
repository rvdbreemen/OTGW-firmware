---
id: "ADR-352"
title: "SAT ships no 7-day curve advice: the advice of ADR-310 and the reset command of ADR-331 are removed (supersedes ADR-310 and ADR-331)"
status: "Proposed"
date: "2026-12-16"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-310"
  - "ADR-331"
  - "ADR-340"
topics:
  - "sat"
  - "curve-advice"
  - "removal"
  - "mqtt"
  - "rest"
aliases:
  - "7-day advice removal"
  - "advice_7d"
  - "advice_reset"
  - "sat_advice7d.json"
components:
  - "SAT 7-day curve advice store, REST object and MQTT topics (SATcontrol.ino)"
symbols:
  - "satAdviceToday"
  - "satAdviceFillProgress"
  - "SatAdvice"
  - "SatAdviceOut"
  - "advice_7d"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-352 SAT ships no 7-day curve advice: the advice of ADR-310 and the reset command of ADR-331 are removed (supersedes ADR-310 and ADR-331)

## Status

Proposed, 2026-12-16.

## Status History

```yaml
status_history:
  - date: 2026-12-16
    status: Proposed
    changed_by: Claude (otgw-architect)
    reason: Initial proposal
    changed_via: adr-kit
```

## Context

ADR-310 (Accepted) made the self-tune compute a read-only "7-day curve advice" next to its own decision: a ring of seven daily slots, the file `/sat_advice7d.json`, a REST object `curve_tune.advice_7d` and three MQTT topics `sat/curve_tune/advice_7d/state`, `days_with_data` and `coeff` (built in TASK-3163, shipped in beta.504; code at `SATcontrol.ino:5188` for the REST object, `:5779-5782` for the topics, `:7778-7885` for the ring and the file; `OTGW-ModUpdateServer-esp32.h:989` keeps the file across a filesystem update; read on origin/dev 1c848113e, nothing run). ADR-310 decision 9 is an amendment draft that would rebuild the advice the way Alex Wijn's SAT 5.1.0 does (TASK-3173); it was never built on origin/dev (a search for `satA5`, `SATADVS` and `SAT_A5_` over src, tests and scripts finds nothing). ADR-331 (Accepted) adds a reset command `advice_reset` on REST and MQTT; a search for `advice_reset` and `advicereset` over src at 1c848113e finds no handler, so that command is documented but not shipped on origin/dev.

Robert (maintainer), interactive in the coordinator's CLI on 2026-12-16 (private SAT decision register, entries 674 and 675, referred to by number only): first he dropped the 5.1.0 style advice, "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." (ADR-340 is now Rejected); then, asked what to do with the advice that already shipped, he chose the option "Ook verwijderen" (remove it as well). The coordinator's description of the option, relayed: the built advice leaves 2.0.0 together with its REST object, MQTT topics and file. Related, not part of this decision: the web UI strings `sat_curve_rec_*` belong to `curve_recommendation` (TASK-1884, `v2.js:8326-8331`, `SATcontrol.ino:5208`), a different feature that stays.

## Decision

SAT ships no 7-day curve advice in any form from 2.0.0. The advice of ADR-310 (RAM ring, `/sat_advice7d.json`, REST `curve_tune.advice_7d`, MQTT `sat/curve_tune/advice_7d/*`) and decision 9 of ADR-310 are withdrawn, and the `advice_reset` command of ADR-331 is withdrawn with it. The self-tune itself, its decisions, its files and `curve_recommendation` are not touched.

1. **What goes.** Every surface listed in the removal task (TASK-3483): the advice code and ring, the REST object, the three MQTT topics, the file and its keep-list entry, the docs and the openapi entries, the host test of the advice.
2. **What stays.** The hourly self-tune, `curve_recommendation`, the `sat_curve_rec_*` strings. Whether the advice bytes inside the tuner structures are removed (file version bump) or left zero is decided in the removal task with a migration test.
3. **Effects named.** No Home Assistant discovery row exists for the advice (ADR-310 added none) and its topics are published without retain (`SATcontrol.ino:5779-5782`), so no entity and no retained message needs cleaning; a hand made MQTT sensor on these topics goes unavailable; the release note carries a BREAKING line. A leftover `/sat_advice7d.json` of about 320 bytes on flash is either removed once at boot or left; the removal task states which.
4. **On acceptance.** ADR-310 and ADR-331 become Superseded by this ADR through `adr supersede`; the Accepted files are not edited by hand.

## Decision Contract

### Must

- Remove the advice surfaces listed in the removal task in one change, with a grep that finds no `satAdvice`, `SatAdvice`, `advice_7d`, `sat_advice7d` or `advice_reset` outside history (release notes, ADRs, the register).
- Keep the self-tune behaviour, its file and `curve_recommendation` unchanged, shown by the existing tuner tests passing unchanged.
- Name the effect on units that already run the advice (topics gone, file leftover) in the release note.

### Must Not

- Rebuild the advice in the 5.1.0 form or any other form without a new decision of Robert.
- Remove `curve_recommendation` or the `sat_curve_rec_*` strings under this ADR.
- Edit ADR-310 or ADR-331 by hand; they are superseded through adr-kit on acceptance.

### Exceptions

- None.

### Verification

- The host test of the advice (`tests/test_sat_curve_advice.py`) is removed or inverted into a test that the topics and the REST object are absent: red on the old source, green on the new.
- The grep above, quoted in the removal task; `python evaluate.py --quick` and the tests folder green; bench smoke on .63 (no advice topic, no crash, settings diff empty).

## Alternatives Considered

- **Keep the shipped 7-day advice, drop only the 5.1.0 rebuild.** The state after entry 674. Not chosen: Robert chose "Ook verwijderen" (entry 675). Its cost was about 100 B of RAM for the ring, a 448 B keep-list slot, a REST object and three topics that no UI consumes.
- **Rebuild it as 5.1.0 does (ADR-340, TASK-3173).** Rejected by Robert (entry 674).
- **Leave ADR-310 and ADR-331 Accepted and silent.** Not chosen: they would describe a feature that is gone and a command that never shipped; a reader could not tell which is in force.

## Consequences

**Positive:**

- Less RAM, flash and test surface; one fewer REST object and three fewer topics to document.
- The record matches the code: ADR-331's never shipped command stops being a documented promise.

**Negative:**

- A user who built a dashboard on `advice_7d/*` loses it (BREAKING line in the release note); no replacement exists.
- The advice data collected so far is dropped (about 320 B file); it was a read-only helper and never fed control.
- Risk: the advice bytes sit inside the tuner structures (TASK-3237 AC2); removing them wrongly could change the tuner file; mitigated by the migration test and the unchanged tuner tests (Must).

## Open Questions

- [ ] Should the unbuilt `advice_reset` command (ADR-331) be treated as withdrawn only, or is its text to be kept as a historical note? Recommendation: withdrawn only; ADR-331 is superseded and stays readable.

## Related Decisions

- **ADR-310 (SAT exposes a read-only 7-day curve advice)**: superseded by this ADR on acceptance.
- **ADR-331 (the advice reset command)**: superseded by this ADR on acceptance.
- **ADR-340 (the 5.1.0 curve advice as built)**: Rejected, 2026-12-16.

## References

- Register entries 674 and 675 (private; by number only); Robert's words are quoted above.
- TASK-3173 (dropped), TASK-3163 (shipped advice), TASK-3177 (void on removal); the removal task is TASK-3483 (milestone 2.0.0, medium).
- Code anchors at origin/dev 1c848113e: `SATcontrol.ino:5188`, `:5779-5782`, `:7778-7885`; `SATcurveTune.h:182`, `:210-218`; `OTGW-ModUpdateServer-esp32.h:981`, `:989`; `docs/api/MQTT.md:568-570`; `docs/api/openapi.yaml:4835`, `:5116`.
