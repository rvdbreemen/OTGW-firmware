---
id: TASK-3891
title: >-
  sat_corrections_index.py also reads from a heading that an entry replaces an
  earlier one
status: In Progress
assignee:
  - '@claude-docs'
created_date: '2026-12-26T10:52:39Z'
updated_date: '2026-12-30T12:22:00Z'
labels:
  - tooling
  - sat
  - docs
milestone: m-4
dependencies: []
priority: low
ordinal: 3847000
field_updated_at:
  content: '2026-12-29T20:14:48.532Z'
workflow_history:
  - at: '2026-12-26T10:52:43Z'
    status: To Do
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The index of the SAT decision register marks an entry that a later entry replaces or corrects. The script reads that only from the text of an entry, not from its heading. The builder of TASK-3889 counted 19 replacements that are only in a heading and are missing in the index (register of 705 entries; not counted again by otgw-docs).

scripts/register_search.py already reads both. Some marks are conditional, for example "for this case only"; the index has to show that such an entry is replaced in part.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:46: "SAT-index ja voor 201."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Test with synthetic entries, first red on the old script: a replacement that is only in the heading is in the index
- [ ] #2 A replacement for one case only is marked as partial, so that the older entry does not look withdrawn as a whole. Test with synthetic entries
- [ ] #3 On the real register the notes list the entry numbers that got a mark, and each was compared with the text of the later entry
- [ ] #4 A date in a heading is never read as an entry number. Test
- [ ] #5 The new index is in the register repository, pushed after a yes of Robert
- [ ] #6 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29): needs the register/index push approval; not a minor item.
<!-- SECTION:NOTES:END -->
