---
id: "ADR-352"
title: "SAT ships no 7-day curve advice: the advice of ADR-310 and the reset command of ADR-331 are removed (supersedes ADR-310 and ADR-331)"
status: "Accepted"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes:
  - "ADR-310"
  - "ADR-331"
superseded_by: null
related:
  - "ADR-310"
  - "ADR-319"
  - "ADR-320"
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

Accepted, 2026-12-18.

## Status History

```yaml
status_history:
  - date: 2026-12-16
    status: Proposed
    changed_by: Claude (otgw-architect)
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-18
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive in the coordinator CLI, relayed: 2026-12-18 10:01 \"Accepteren, na tweede lezer (Aanbevolen)\" and 2026-12-18 11:0x \"A: blijven (Aanbevolen)\" on the sat_curve_rec_* question. Second reader: Opus agent adr352-reviewer (2 blockers fixed in the text)."
    changed_via: adr-kit lifecycle
  - date: 2026-12-18
    status: Accepted
    changed_by: Claude (otgw-architect)
    reason: Superseded by ADR-352, accepted by Robert 2026-12-18 (interactive, relayed)
    changed_via: adr-kit lifecycle
  - date: 2026-12-18
    status: Accepted
    changed_by: Claude (otgw-architect)
    reason: Superseded by ADR-352, accepted by Robert 2026-12-18 (interactive, relayed)
    changed_via: adr-kit lifecycle
```

## Context

ADR-310 (Accepted) made the SAT (smart autotune thermostat) self-tune compute a read-only "7-day curve advice" next to its own decision: a ring of seven daily slots, the file `/sat_advice7d.json`, a REST object `curve_tune.advice_7d` and three MQTT (Message Queuing Telemetry Transport) topics `sat/curve_tune/advice_7d/state`, `days_with_data` and `coeff` (built in TASK-3163, shipped in beta.504; code at `SATcontrol.ino:5243` for the REST object, `:5860-5863` for the topics, `:7511-7606` and `:8077-8182` (except `:8108-8120`, see Decision) for the ring and the file, with the boot restore call at `:8034`; `OTGW-ModUpdateServer-esp32.h:989` keeps the file across a filesystem update; anchors re-read on origin/dev 594ee56d6; nothing was run, the searches below were run with `git grep`). ADR-310 decision 9 is an amendment draft that would rebuild the advice the way Alex Wijn's SAT 5.1.0 does (TASK-3173); it was never built on origin/dev (`git grep` for `satA5`, `SATADVS` and `SAT_A5_` over src, tests and scripts finds nothing). ADR-331 (Accepted) adds a reset command `advice_reset` on REST and MQTT; `git grep` for `advice_reset` and `advicereset` over src, data, scripts and tests finds no handler, so that command is documented but not shipped on origin/dev.

Robert (maintainer) decided twice, interactive in the coordinator's CLI on 2026-12-16 (private SAT decision register, entries 674 and 675, cited by number and not quoted; the times are as the coordinator relayed them, about 20:53 and 21:1x, not read back): first he dropped the 5.1.0 style advice and let ADR-340 lapse (ADR-340 is now Rejected); then, asked what to do with the advice that already shipped, he chose the option to remove it as well. The coordinator's description of that option, relayed: the built advice leaves 2.0.0 together with its REST object, MQTT topics and file. That description also named the web UI strings `sat_curve_rec_*`; entry 675 records that scope as the coordinator's text and not as Robert's words. Those strings belong to a different feature, `curve_recommendation` (the hourly mean room error against twice the PID (proportional integral derivative controller) deadband, TASK-1884, `v2.js:8358-8362`, `SATcontrol.ino:5286-5288`; their text starts with the words "Curve advice:", `v2.js:1791-1794`), so they are not part of this removal: Robert decided on 2026-12-18 that they stay (see Open Questions, answered).

Two things the removal must not break, found by a second reader and verified in the code at 594ee56d6. (1) The shape chain is labelled "the 7-day advice only" in its comments (TASK-3163, ADR-310) but feeds the tuner: `satCurveShape()` (`SATcontrol.ino:1002`) is called for each tick at `:9527` (`ti.shape`), summed per hour at `:7175`, stored per hour at `:7222-7224` (`out.shape`, `t.curShape`), kept in the window at `:7421` (`winShape`), and the tuner step size is `g = shapeSum / shapeN * 0.25`, `mag = SAT_CT_DAMP * |E| / g` (`:7356-7357`, ADR-320 P8, ADR-319 Decision 4); the shape is also stored in `/sat_tune.json` as field `h` (`:7455`). Without it `g` is 0 and every step becomes the fixed minimum `SAT_CT_STEP_MIN`. Today no test catches that: `tests/test_sat_tuner_convergence_clock_3517.py:53` patches the shape in itself and `tests/test_sat_curve_selftune.py:167` feeds it through tokens. (2) The range `:8077-8182` is not all advice: `satTuneLocalHourOfStart()` (`:8108-8120`) is the day-part clock of the tuner (ADR-320 P3), called at `:7971`.

## Decision

SAT ships no 7-day curve advice in any form from 2.0.0. The advice of ADR-310 (RAM ring, `/sat_advice7d.json`, REST `curve_tune.advice_7d`, MQTT `sat/curve_tune/advice_7d/*`) and decision 9 of ADR-310 are withdrawn, and the `advice_reset` command of ADR-331 is withdrawn with it. The self-tune itself, its decisions, its files, the shape chain it uses and `curve_recommendation` are not touched.

1. **What goes.** Every surface listed in the removal task (TASK-3483): the advice code and ring, the REST object, the three MQTT topics, the file and its keep-list entry, the docs and the openapi entries, the host test of the advice. A `git grep` at 594ee56d6 finds four places that the TASK-3483 list did not name (now added to it as AC12 and AC13): the keep lists of the flash scripts (`flash_otgw.bat:272`, `flash_otgw.sh:510`), the REST field table (`docs/api/README.md:1191`, the word `advice_7d` in the `curve_tune` row) and the telemetry download skill (`.claude/skills/dl-remote-telemetry/SKILL.md:180` and `:185`). The keep-list size tables are in two places that must move together: `KEEP_TOTAL_MAX = 13056` in `OTGW-ModUpdateServer-esp32.h:999` and `TOTAL_MAX` in `tests/test_fs_update_keep.py:99`, which asserts the two are equal (`:155`). `CHANGELOG.md:268` and `:276` and the release notes are history and stay.
2. **What stays.** The hourly self-tune, the shape chain of point 3 below, `satTuneLocalHourOfStart()` (`SATcontrol.ino:8108-8120`), `curve_recommendation`. The advice bytes in the tuner structures are not in the tuner file: `advState`, `advDays` and `advCoeff` (`SATcurveTune.h:224-226`) live in `SatTuneProgress`, a RAM copy for REST and MQTT, and `satTuneFormat()` (`SATcontrol.ino:7445-7458`) writes no advice field to `/sat_tune.json`. So removing them changes no file format: no version bump and no migration test. TASK-3237 AC2 (the advice slot bytes are unchanged across a tuner step) guards that the tuner leaves the advice alone; it is not evidence that advice sits inside the tuner file.
3. **The shape chain stays, with a new owner.** `satCurveShape()`, the per-tick `ti.shape` line, `cShapeSum` and `cShapeTicks`, `curShape` and `winShape`, and the `h` field of `/sat_tune.json` stay as they are. Their comments are rewritten from "the 7-day advice only" to the tuner (ADR-319 and ADR-320); `SATcurveTune.h:117`, `:141-142` and `:241-242` carry the same words. After ADR-310 is superseded the shape chain is anchored by ADR-319 Decision 4 and ADR-320 P8. ADR-320 P13 (the advice slots are never written by a tuner step) and ADR-319 Decision 8 (ADR-310 is untouched) lose their object; their text stays as history.
4. **Effects named.** No Home Assistant discovery row exists for the advice (ADR-310 added none) and its topics are published without retain (`SATcontrol.ino:5860-5863`, each call ends in `false`), so no entity and no retained message needs cleaning; a hand made MQTT sensor on these topics goes unavailable; the release note carries a BREAKING line. A leftover `/sat_advice7d.json` on flash (about 320 bytes by ADR-310's estimate, `SATcontrol.ino:8078`, not measured; the write buffer is 448 bytes) is either removed once at boot or left; the removal task states which. TASK-3239 (the field check of the tuner, at least 5 days "next to the 7-day advice", ADR-320) loses that side-by-side comparison; the removal task states how TASK-3239 is read without it.
5. **On acceptance.** ADR-310 and ADR-331 become Superseded by this ADR through `adr supersede`; the Accepted files are not edited by hand.

## Decision Contract

### Must

- Remove the advice surfaces listed in the removal task in one change, with a grep that finds no `satAdvice`, `SatAdvice`, `SATA_`, `SAT_CA_`, `advState`, `advDays`, `advCoeff`, `_sat_adv`, `s_ct_adv`, `SAT_ADV_`, `SATADV`, `SAT_TUNE_ADVICE`, `advice_7d`, `sat_advice7d` or `advice_reset` outside history (release notes, `CHANGELOG.md`, ADRs, the register). The grep covers src, data, docs, tests, scripts, the flash scripts and `.claude/skills`, and it is the same list in this ADR and in TASK-3483 AC1. Comments that become false (the shape comments, `OTGW-ModUpdateServer-esp32.h:981`) are corrected in the same change. `.wolf/cerebrum.md:24` ("already ported as advice_7d") is a note for the next session, not shipped.
- Keep the self-tune behaviour, its file and `curve_recommendation` unchanged, shown by the existing tuner tests passing unchanged. The one exception is the advice lines of `tests/test_sat_curve_selftune.py` (the stubs at `:104-108` and the strings in `test_advice_slots_are_not_touched_by_a_step`, `:1729-1735`), which TASK-3483 AC7 already adapts.
- Add a test that goes red when the shape feed is removed: it runs the real glue that sets `ti.shape` (`SATcontrol.ino:9527`) and shows that the tuner step is the sized step and not the fixed minimum.
- Lower `KEEP_TOTAL_MAX` and `TOTAL_MAX` together, or neither.
- Name the effect on units that already run the advice (topics gone, file leftover) in the release note.

### Must Not

- Rebuild the advice in the 5.1.0 form or any other form without a new decision of Robert.
- Remove the shape chain, `satTuneLocalHourOfStart()` or the `h` field of `/sat_tune.json`: they feed the tuner.
- Remove `curve_recommendation` or the `sat_curve_rec_*` strings under this ADR (Robert, 2026-12-18: they stay).
- Edit ADR-310 or ADR-331 by hand; they are superseded through adr-kit on acceptance.

### Exceptions

- None.

### Verification

- The host test of the advice (`tests/test_sat_curve_advice.py`) is removed or inverted into a test that the topics and the REST object are absent: red on the old source, green on the new. The shape test of the Must goes red on a mutant that deletes the `ti.shape` line and green on the real code.
- The grep above, quoted in the removal task; `python evaluate.py --quick` and the tests folder green; bench smoke on .63 (no advice topic, no crash, settings diff empty).

## Alternatives Considered

- **Keep the shipped 7-day advice, drop only the 5.1.0 rebuild.** The state after entry 674. Not chosen: Robert chose to remove it as well (entry 675). Its cost was about 550 B of static RAM (the ring of about 90 B, the 448 B write buffer `_sat_advBuf`, three publish shadows at `SATcontrol.ino:5857-5859`, and the three progress fields) plus code, a 448 B keep-list slot, a REST object and three topics that no UI consumes.
- **Rebuild it as 5.1.0 does (ADR-340, TASK-3173).** Rejected by Robert (entry 674).
- **Leave ADR-310 and ADR-331 Accepted and silent.** Not chosen: they would describe a feature that is gone and a command that never shipped; a reader could not tell which is in force.

## Consequences

**Positive:**

- Less RAM (about 550 B static by this reading, to be measured by the removal task from an old and a new build), flash and test surface; one fewer REST object and three fewer topics to document.
- The record matches the code: ADR-331's never shipped command stops being a documented promise.

**Negative:**

- A user who built a dashboard on `advice_7d/*` loses it (BREAKING line in the release note); no replacement exists.
- The advice data collected so far is dropped (about 320 B file); it was a read-only helper and never fed control.
- The tuner loses its side-by-side check against the advice in the field run of TASK-3239 (named under Decision 4).
- Risk: the shape chain looks like advice code and is labelled so; deleting it silently changes every tuner step to the fixed minimum. Mitigated by the Must Not, the rewritten comments and the shape test.

## Open Questions

- [x] Should the unbuilt `advice_reset` command (ADR-331) be treated as withdrawn only, or is its text to be kept as a historical note? Recommendation: withdrawn only; ADR-331 is superseded and stays readable. - **Answered 2026-12-18 by Claude (otgw-architect):** Withdrawn only; ADR-331 is superseded and stays readable. Architect's recommendation, stated in the Decision text that Robert accepted; no objection raised.
- [x] Do the web UI strings `sat_curve_rec_*` (the hourly `curve_recommendation`, a different feature from the 7-day advice) stay or go? The coordinator's description of the option Robert chose named them (entry 675, interpretation 2: that scope is the coordinator's text); the architect's recommendation is that they stay, because they are not fed by the advice (`v2.js:8358-8362`, `SATcontrol.ino:5286-5288`). Robert decides; until then the removal task keeps them (TASK-3483 AC3). - **Answered 2026-12-18 by User: Robert van den Breemen:** A: they stay (Robert, interactive in the coordinator CLI 2026-12-18 11:0x, relayed: "A: blijven (Aanbevolen)").
- [x] Is Sergeant D told as information? Entries 548 and 552 allowed the 7-day store. Recommendation: yes, a short notice after the acceptance, not a question. - **Answered 2026-12-18 by Claude (otgw-architect):** Yes, as information after acceptance, via the coordinator (coordinator's order 2026-12-18 11:02, not a question to him).

## Related Decisions

- **ADR-310 (SAT exposes a read-only 7-day curve advice)**: superseded by this ADR on acceptance.
- **ADR-331 (the advice reset command)**: superseded by this ADR on acceptance.
- **ADR-340 (the 5.1.0 curve advice as built)**: Rejected, 2026-12-16.
- **ADR-319 and ADR-320 (the curve self-tune and its sized step)**: not changed; they own the shape chain after this ADR. ADR-320 P13 and ADR-319 Decision 8 lose their object.

## References

- Register entries 674 and 675 (private; by number only, not quoted); their times are as the coordinator relayed them.
- TASK-3173 (dropped), TASK-3163 (shipped advice), TASK-3177 (void on removal), TASK-3239 (field check, loses its comparison), TASK-3237 (tuner); the removal task is TASK-3483 (milestone 2.0.0, medium).
- Code anchors re-read at origin/dev 594ee56d6 (the earlier text cited 1c848113e and 0e4777c24): `SATcontrol.ino:1002`, `:5243`, `:5286-5288`, `:5857-5863`, `:7175`, `:7222-7224`, `:7356-7357`, `:7421`, `:7445-7458`, `:7455`, `:7511-7606`, `:7724-7726`, `:7964`, `:7971`, `:8034`, `:8072`, `:8077-8182`, `:8108-8120`, `:9527`; `SATcurveTune.h:117`, `:141-142`, `:224-226`, `:241-263`; `OTGW-ModUpdateServer-esp32.h:981`, `:989`, `:999`; `docs/api/MQTT.md:569-571`; `docs/api/openapi.yaml:4862`, `:5182`; `flash_otgw.bat:272`; `flash_otgw.sh:510`; `docs/api/README.md:1191`; `.claude/skills/dl-remote-telemetry/SKILL.md:180`, `:185`; `tests/test_fs_update_keep.py:92`, `:99`, `:155`, `:165`; `tests/test_sat_curve_selftune.py:104-108`, `:1729-1735`; `tests/test_sat_tuner_convergence_clock_3517.py:53`; `v2.js:1791-1794`, `:8358-8362`.
