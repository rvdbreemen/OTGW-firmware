---
id: "ADR-329"
title: "The SAT reference is the latest Alexwijn SAT 5.x release; the pinned thermo-nova 7beaaf5 copy and thermo-nova-spec.md are historical only (amends ADR-292)"
status: "Accepted"
date: "2026-12-07"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
topics:
  - "sat"
  - "ground-truth"
  - "reference-implementation"
aliases:
  - "thermo-nova pin retired"
  - "SAT 5.x reference"
  - "TASK-3040"
components:
  - "SAT reference snapshot other-projects/SAT-develop (UPSTREAM_COMMIT)"
symbols:
  - "check_sat_reference_snapshot"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-329 The SAT reference is the latest Alexwijn SAT 5.x release; the pinned thermo-nova 7beaaf5 copy and thermo-nova-spec.md are historical only (amends ADR-292)

## Status

Accepted, 2026-12-07. Guideline-level (ADR-080): the reference snapshot is checked by `check_sat_reference_snapshot` in evaluate.py and `tests/test_sat_reference_snapshot_3040.py`; the rest is a rule for authors and reviewers. Amends ADR-292 decision item 4; ADR-292 itself is not edited.

Decision maker: Robert van den Breemen (maintainer), interactive 2026-12-06 23:43, relayed by the coordinator, no DM id, verbatim: "Dit is een oude referentie verplaatst de referentie naar de nieuwe versie van het SAT component van Alex wijn". Earlier directive (2026-11-28, `docs/process/directive-changelog.md:18`): "From now on always compare to latest SAT component from Alexwijm 5.x."

## Status History

```yaml
status_history:
  - date: 2026-12-06
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Coordinator order 23:43: TASK-3040, Robert retires the pinned thermo-nova 7beaaf5 copy as the named reference (interactive 23:43)"
    changed_via: adr-kit
  - date: 2026-12-07
    status: Accepted
    changed_by: Robert van den Breemen
    reason: "Interactive 2026-12-07 00:02, relayed verbatim by the coordinator: 'Ja: ADR-329 accepteren + regels aanpassen (Aanbevolen)'"
    changed_via: adr-kit lifecycle
```

## Context

ADR-292 (Accepted 2026-11-21) ranks the SAT sources and puts Alex Wijn's SAT at rank 4, "Reference, not leading". Its decision item 4 names the reference as "Alex Wijn's SAT (`https://github.com/Alexwijn/SAT/tree/develop`, local snapshot `other-projects/SAT-develop/` at ba515c8, 2026-11-21) and `docs/sat/thermo-nova-spec.md` (written from 7beaaf5)" (FACT, ADR-292 decision item 4, opened 2026-12-06).

Since then:

- FACT: on 2026-11-28 Robert changed the reference to the latest 5.x release ("From now on always compare to latest SAT component from Alexwijm 5.x.", `docs/process/directive-changelog.md:18`). Commit 002b88b75 rewrote rank 4 of `.claude/rules/sat-ground-truth.md:15` and refreshed `other-projects/SAT-develop/` to release 5.1.0 = 9c2fad9. Its `UPSTREAM_COMMIT` reads "9c2fad9a7cdb0bf03b58fd0de4b873599e00b541  5.1.0 (tag, = master)  2026-11-25 ... 189 after the old pin 7beaaf5". No ADR recorded that change, so ADR-292 item 4 and the rule file disagree.
- FACT: rank 4 of the rule file still lists `docs/sat/thermo-nova-spec.md` (written from 7beaaf5) as a reference, next to the 5.x snapshot.
- FACT: TASK-3040 (In Progress) asked Robert how the pinned 7beaaf5 copy `other-projects/SAT-releases-thermo-nova/` is provided (AC1). That folder no longer exists in OTGW-other-projects (TASK-3040 notes, 2026-12-02). The check `check_sat_reference_snapshot` and `tests/test_sat_reference_snapshot_3040.py` (landed as 8e9d26b52) already check the 5.x snapshot, not the pin.
- FACT: `tests/test_thermo_nova_pin.py` and `tests/test_sat_classifier_parity.py` still read the gone pinned folder and skip (ADR-292 Consequences; ADR-292 Open Question 2, still open).
- Robert answered TASK-3040 AC1 on 2026-12-06 23:43 (Status): the old reference goes, the new reference is the new version of Alex Wijn's SAT component.

## Decision

Rank 4 of the SAT ground truth (ADR-292) is the latest released Alexwijn SAT 5.x, read from the snapshot `other-projects/SAT-develop/` at the commit its `UPSTREAM_COMMIT` names (today release 5.1.0 = 9c2fad9). The pinned thermo-nova copy at 7beaaf5 and `docs/sat/thermo-nova-spec.md` are historical only.

1. **The reference.** Comparisons with Alex Wijn's code cite the release in `UPSTREAM_COMMIT` as `custom_components/sat/<file>:<line>` at that commit. A newer 5.x release is taken on purpose, in one commit that updates `UPSTREAM_COMMIT` and the other-projects README (rule file, unchanged).
2. **The pin is retired as a reference.** `other-projects/SAT-releases-thermo-nova/` is not provided or restored. No rule, skill, guide or agent brief names 7beaaf5 or `thermo-nova-spec.md` as a reference to compare with.
3. **Old citations stay valid.** A citation at 7beaaf5 (or at develop ba515c8) in an ADR, task, register entry or spec is historical and is not rewritten. It is checked with `git -C ../OTGW-reference/SAT-git show <commit>:custom_components/sat/<file>`.
4. **`docs/sat/thermo-nova-spec.md` stays as written** and is read as a description of 7beaaf5, the code our port started from. It leaves rank 4.
5. **Ranks 1 to 3 of ADR-292 do not change.** Our implementation and the recorded decisions stay leading; this ADR only changes which Alex Wijn code rank 4 points at.

## Decision Contract

### Must

- Cite Alex Wijn's SAT at the commit in `other-projects/SAT-develop/UPSTREAM_COMMIT`, with the release name.
- Label a 7beaaf5 citation as historical when it is used in a new text.

### Must Not

- Restore or require `other-projects/SAT-releases-thermo-nova/`.
- Rewrite an old 7beaaf5 citation, or any decision-register entry.
- Name thermo-nova or `thermo-nova-spec.md` as the reference in a rule, skill or agent brief.

### Exceptions

- When Sergeant D refers to thermo-nova, the rule of ADR-292 stays: look at that code (through `OTGW-reference/SAT-git`), compare and recommend.

### Verification

- `check_sat_reference_snapshot` in evaluate.py and `tests/test_sat_reference_snapshot_3040.py`: the snapshot exists at the release commit the rule names (already on origin/dev, 8e9d26b52).
- Source check: `git grep -n -i "thermo-nova-spec\|SAT-releases-thermo-nova\|7beaaf5" -- .claude/rules .claude/skills AGENTS.md CLAUDE.md .github/copilot-instructions.md` finds no line that names them as the reference (history sentences allowed).

## Alternatives Considered

- **Keep ADR-292 item 4 as it is.** The record keeps naming develop ba515c8 and the 7beaaf5 spec while the rule file and the snapshot moved to 5.1.0 on 2026-11-28. Readers get two answers. Rejected.
- **Restore the pinned copy (TASK-3040's first idea).** Gives a reproducible 7beaaf5 folder in every checkout, for a reference Robert retired. The full upstream clone already serves historical citations. Rejected by Robert's decision of 23:43.
- **Supersede ADR-292 completely.** Its ranking, citation rules and Sergeant D rules stand; only item 4 changes. An amendment is smaller and keeps ADR-292 as the record of the ranking. Rejected.

## Consequences

**Positive:**

- One reference version, named in one place (`UPSTREAM_COMMIT`), checked by an existing gate.
- TASK-3040 AC1 is answered; no work is spent providing a folder nobody may cite as the reference.

**Negative:**

- About 20 ADRs and many SAT docs cite 7beaaf5 or the pinned folder path (for example `docs/sat/sat-comparison.md`, `docs/guides/MQTT_API_CONTRACT.md:488`, `docs/manuals/nl/h10-bijlagen.md:244`). They stay as history; a reader must know the path no longer exists. Mitigation: decision item 3 names the `SAT-git` command; the two docs that point readers at the gone folder (MQTT_API_CONTRACT.md:488, h10-bijlagen.md:244) are corrected by otgw-docs.
- `tests/test_thermo_nova_pin.py` and the thermo-nova oracle in `tests/test_sat_classifier_parity.py` keep skipping while reporting green. Mitigation: Open Question 1.

## Open Questions

- [x] Coordinator/otgw-dev: retire `tests/test_thermo_nova_pin.py`, and retire or repoint the thermo-nova oracle of `tests/test_sat_classifier_parity.py` (and `scripts/inspect_sat_reference.py`), so no test reports green while it checks nothing (ADR-292 Open Question 2). — **Answered 2026-12-07 by Agent: Claude (otgw-architect):** Handed to otgw-dev on 2026-12-07 by the coordinator's order of 00:03 ('tell otgw-dev about the two thermo-nova tests (retire or repoint, task for it)'); the follow-up task id is recorded in the TASK-3040 notes. Until then the tests skip while green, as before this ADR.
- [x] Robert: accept this ADR. — **Answered 2026-12-07 by Robert van den Breemen:** Robert van den Breemen, interactive 2026-12-07 00:02 (option label picked in the question dialog, relayed verbatim by the coordinator at 00:03): 'Ja: ADR-329 accepteren + regels aanpassen (Aanbevolen)'.

## Related Decisions

- **ADR-292** (Accepted): amended on decision item 4 (rank 4, the reference); its ranking and rules stand.
- **ADR-196** (Superseded by ADR-292): the pinned-thermo-nova ranking this line started from.

## References

- `docs/adr/ADR-292-...md`, decision item 4 and Open Question 2.
- `.claude/rules/sat-ground-truth.md:15` (rank 4 as of 002b88b75).
- `docs/process/directive-changelog.md:18` (directive 2026-11-28).
- `other-projects/SAT-develop/UPSTREAM_COMMIT` (5.1.0 = 9c2fad9).
- TASK-3040; commit 8e9d26b52 (`check_sat_reference_snapshot`, `tests/test_sat_reference_snapshot_3040.py`).
- Alexwijn SAT releases: https://github.com/Alexwijn/SAT/releases
