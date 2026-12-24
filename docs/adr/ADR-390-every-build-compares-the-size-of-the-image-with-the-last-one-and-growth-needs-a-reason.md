---
id: "ADR-390"
title: "Every build compares the size of the image with a recorded size, and growth needs a reason"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-298"
  - "ADR-316"
  - "ADR-387"
  - "ADR-388"
topics:
  - "firmware size"
  - "build"
  - "process"
components:
  - "Build"
symbols:
  - "check_flash_growth.py"
  - "flash_growth_baseline.json"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-390 Every build compares the size of the image with a recorded size, and growth needs a reason

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Robert approved the work (see Context), not this text"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-24 02:16 in the coordinator session: 'ADR-390 (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

The build warns when the image takes more than 95 % of its place and fails above 98 % (`scripts/check_app_size.py`). It says nothing before that. Between beta.521 and beta.777 the image grew by 59.9 KB, in many small steps that nobody saw as a problem.

After RC2 a clean-up starts. Without a limit on growth the gained room fills up again.

Robert, interactive, 2026-12-24 02:05 (2026-12-24T01:05:36Z): "Ja, zo invoeren (Recommended)". The question said: every build compares with the previous one, growth over 1 KB needs the agreement of the coordinator, over 4 KB an equal saving or his own agreement, and after every clean-up the limit goes down.

## Decision

Every build of the normal image compares its size with a recorded size, the baseline, and fails when it grew without a recorded reason.

| Growth of one task | What is needed |
|---|---|
| up to 256 B | nothing |
| up to 1 KB (1024 B) | a file with the reason |
| over 1 KB | also the agreement of the coordinator |
| over 4 KB (4096 B) | also a saving of the same size, or Robert's agreement in his own words |

1. **The baseline** is one number in `scripts/flash_growth_baseline.json`: the size of the `.ino.bin` of a named build.
2. **The reason** is one small file per task, `scripts/flash_allowances/TASK-NNNN.json`, with the bytes, the reason and who agreed. One file per task, so that two lanes do not change the same file.
3. **At every public beta** the files are added to the baseline and removed. The commit shows how much the image may have grown.
4. **After every clean-up** the baseline goes down to the new size.
5. **Forbidden symbols.** The baseline file also lists the parts that were taken out (ADR-387 and ADR-388). The build fails when one comes back.
6. **The existing limits stay:** a warning at 95 %, a failure at 98 %.

The 256 B, the files per task and the list of forbidden symbols are choices by the architect. Robert saw them named as such when he accepted this text.

## Decision Contract

### Must

- Run the check after all artifacts are written, so that a measurement build can still be used.
- Print size, baseline and difference at every build, and write them in the ledger.
- Compare a lane with its own base commit. Two branches next to each other give a wrong number.

### Must Not

- Raise the baseline by hand. It goes up only by adding the files of point 3.
- Split a task to stay under a limit.

### Exceptions

- A measurement build that does not go to dev may exceed the limit.
- A stable image has less test code than a beta and is smaller. It uses the same baseline.

### Verification

- Tests that are red and green for each row of the table, for a baseline raised by hand and for a forbidden symbol.

## Alternatives Considered

- **A. Only lower the limit of 98 %.** Rejected: it stops the build at the end, and not the task that caused the growth.
- **B. One shared list of allowances.** Rejected: every lane changes the same lines.
- **C. A limit per part of the image.** More precise, but more to maintain. Can come later when one part keeps growing.

## Consequences

**Benefits**

- Each task sees its own cost while it can still be made smaller.
- What a clean-up gains stays gained.

**Trade-offs**

- One extra file for a task that needs room.
- The path of the build folder is in the image, so its size differs a little per folder until TASK-3749 is done. Two builds in different folders both held 54 such texts, with 4 B difference in total.

**Risks and mitigations**

- *Risk*: many tasks of just under 1 KB still add up. *Mitigation*: the sum is visible at every public beta, in the commit that raises the baseline.

## Open Questions

- [x] 1. Robert: accept this text, with the three choices of the architect? Answered interactive, 2026-12-24 01:16 UTC: "ADR-390 (Recommended)". The question named the three details of the architect.

## Related Decisions

- **ADR-298 and ADR-316**: the place for the image and the 98 % limit; unchanged.
- **ADR-387 and ADR-388**: fill the list of forbidden symbols.

## Enforcement

`scripts/check_flash_growth.py`, called by `build.py`, from TASK-3797 on. Until then guideline-level (ADR-080).

## References

- `OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md` (local), section 5.
- `scripts/check_static_ram.py`: the example for the baseline file.
- TASK-3797.
