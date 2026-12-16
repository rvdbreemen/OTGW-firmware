---
id: TASK-3465
title: >-
  Release train: three cut times per day for the public beta, plus an urgent
  train on request
status: To Do
assignee: []
created_date: '2026-12-16T12:22:51Z'
updated_date: '2026-12-16T12:49:22Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1375000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided on 2026-12-16, interactive, relayed by the coordinator, his words: "Ja, trein met 3 snijtijden per dag (Recommended)". Today the beta rule is: one public beta per 3 hours, published 07:00 to 22:00, only with a candidate that finished its 60 min soak (Robert 2026-11-27, quoted in .claude/skills/beta-release-2x/SKILL.md lines 50-54). Pipeline analysis 2026-12-16 step 8 calls the beta publish mostly template. The cut times below are the coordinator's proposal, NOT Robert's words: 09:00, 12:00 and 15:00, plus an urgent train on request. They stay inside the existing window 07:00 to 22:00 and the maximum of one public beta per 3 hours. This task creates no code and changes no skill text by itself; it is the plan with evidence rules.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The three cut times are confirmed or changed by Robert, with his own words quoted in the Final Summary and the date; until then 09:00, 12:00 and 15:00 are a proposal. The urgent train is defined: who may call it, with what evidence, and that it still obeys the window 07:00 to 22:00 and the 3 hour spacing.
- [ ] #2 The task lists every document that changes, with the lines read first: the beta-release-2x skill (.claude/skills/beta-release-2x/SKILL.md, CHECKPOINT 1), the coordinator runbook (the file is named in the evidence; not found by this task, the coordinator names it), and docs/guides/agent-build-and-bench.md. Any text of Robert's that is quoted today (for example 2026-11-27 for the 3 hour rule) stays quoted and is not rewritten.
- [ ] #3 How a missed cut waits is written down as one rule: a candidate that is not soaked at the cut time waits for the next cut or the urgent train, and the skill text says so in the same place as the 3 hour rule. Evidence: the rule text and one worked example with real clock times from the laptop clock.
- [ ] #4 Red then green on the rule: the publish script or the skill checklist refuses a publish outside a cut time, and the same publish at a cut time passes, without the cut-time check being a new place that can disagree with the 3 hour check (one source of the times). Evidence: both runs.
- [ ] #5 The interplay with the soak rule is stated: the cut time is the moment the candidate is composed or published, and the soak end must be earlier. This task does not change the soak length; that is the sibling task for the 15 min soak for small changes.
- [ ] #6 The Final Summary states what was NOT verified and names the follow-up task id or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16, answer of the coordinator to AC 2: the coordinator runbook is the file coordinator-runbook.md. It lives OUTSIDE the repository, with the agent-restart files (C:/Users/rvdbr/.claude/agent-restart/), not under docs. This task names it as an external file; the coordinator updates it himself and it is not part of any commit of this task. In AC 2 the words 'the file is named in the evidence; not found by this task, the coordinator names it' are therefore settled: the name is coordinator-runbook.md and its location is the one above. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-16, Robert's answer on the cut times, interactive in the coordinator session (no clock time), his words verbatim: "08:00, 13:00, 18:00". These replace the coordinator's proposal 09:00, 12:00, 15:00 in AC 1; the three times are 5 hours apart and inside the window 07:00 to 22:00, so the 3 hour rule is not loosened. Still open and still a proposal: the definition of the urgent train (who calls it, with what evidence). The draft text is in the beta-release-2x skill (CHECKPOINT 1) and in docs/guides/agent-build-and-bench.md on lane/arch-process, local, not pushed. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-16, Robert's answer on the urgent train, interactive in the coordinator session (no clock time), his words verbatim: "Ja (Recommended)", on the option as put to him: an urgent train outside the cut times 08:00, 13:00 and 18:00, called by Robert, or by the coordinator for a defect that hurts users with the evidence named in the notes file; same window 07:00 to 22:00 and the same 3 hour spacing. This settles the urgent-train part of AC 1. The text is in the beta-release-2x skill (CHECKPOINT 1) on lane/arch-process, local. Agent: Claude (otgw-architect), 2026-12-16.
<!-- SECTION:NOTES:END -->
