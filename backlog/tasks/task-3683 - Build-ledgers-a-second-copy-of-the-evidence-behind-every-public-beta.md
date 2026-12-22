---
id: TASK-3683
title: 'Build ledgers: a second copy of the evidence behind every public beta'
status: In Progress
assignee: []
created_date: '2026-12-21T23:25:53Z'
updated_date: '2026-12-22T00:00:41Z'
labels:
  - release
  - process
  - agentic
milestone: 2.0.0
dependencies:
  - TASK-3472
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3670000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
"A fact that is not in the ledger is not evidence" (AGENT-CORE block). The ledgers are in OTGW-field-data/_builds/ on one workstation, outside the repository; 7 days after the publish they move to a local archive. No backup was found in the repository; whether the disk itself is backed up is not known here. With that disk the proof behind every public beta is lost, and no reader or CI can check it. beta_publish.py also looks for another file name than buildledger.py makes, so the gate reads a hand-made copy (TASK-3472).

Robert decides. Options:
A. The NAS, next to the archive tags. Private, no cleaning needed, still in one house.
B. A private repository. Off site and with history; addresses and unit ids are then on GitHub, though private.
C. As an asset of the public release, cleaned. Everybody can check it; every ledger needs a privacy check.

Recommendation: A now, B when off site matters.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F34) and chapter 14 (P29). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's choice of the place is quoted in the notes
- [x] #2 After each publish the ledger of that beta is copied to the second place by a script, and the copy is compared by sha256
- [ ] #3 The ledgers of the published betas that still exist are copied once; the ones that are missing are listed
- [ ] #4 A restore is tried once: a ledger is read back from the second place and buildledger.py check passes on it
- [x] #5 TASK-3472 is Done first, so that the copied file is the one the gate read
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC2: scripts/ledger_backup.py, run by beta_publish.py after a publish, sha256 compared. AC5: TASK-3472 is Done. AC3 and AC4: see the notes for the first copy and the restore.

Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." He answered a table that named this choice: F34 A, the NAS.
<!-- SECTION:NOTES:END -->
