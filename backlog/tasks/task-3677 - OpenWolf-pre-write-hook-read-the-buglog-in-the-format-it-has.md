---
id: TASK-3677
title: 'OpenWolf pre-write hook: read the buglog in the format it has'
status: To Do
assignee: []
created_date: '2026-12-21T23:25:30Z'
labels:
  - tooling
  - bug
  - agentic
milestone: 2.1.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3664000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
.wolf/hooks/pre-write.js reads .wolf/buglog.json as { version, bugs: [...] } and uses bugLog.bugs. The file is a plain list, so bugLog.bugs is undefined and the function that shows earlier bugs of the file being edited cannot work. The list had 259 entries with 250 unique ids on 2026-12-21. Whether the resulting error is caught silently or reaches the session is not checked.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F19) and chapter 14 (P10). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Reproduced first: the hook run on a file that has an entry in the buglog shows nothing or an error (output quoted)
- [ ] #2 The hook reads both the list and the { bugs: [...] } form and shows the entries of the same file
- [ ] #3 The other hooks and the OpenWolf tool that write the buglog are checked for the format they expect; the format is written down in one place
- [ ] #4 The nine double ids are renumbered or the notes say why they stay
- [ ] #5 A node test runs the hook on both formats: red on the old hook, green on the new one
<!-- AC:END -->
