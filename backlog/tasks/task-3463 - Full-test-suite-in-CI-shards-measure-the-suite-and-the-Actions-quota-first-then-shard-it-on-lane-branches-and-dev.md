---
id: TASK-3463
title: >-
  Full test suite in CI shards: measure the suite and the Actions quota first,
  then shard it on lane branches and dev
status: To Do
assignee: []
created_date: '2026-12-16T12:20:47Z'
updated_date: '2026-12-22T12:03:50Z'
labels:
  - ci
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 1373000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The full suite (522 test files; run with -j 2 at BelowNormal priority and CPU pauses at 93 percent, per poc-dev) runs only on the laptop, cannot run beside a build, and occupies the machine (pipeline analysis 2026-12-16, step 5 and 'Offloading'). GitHub today: build.yml runs pio run -e esp32-combo on dev pushes and PRs, evaluate.yml runs evaluate.py --quick; the full build.py build is proven on a throwaway branch (TASK-3435) but not landed. Robert approved this on 2026-12-16 as proposal D with a measurement first, interactive, relayed by the coordinator. Not known today (analysis 'Not verified'): the total suite duration, the Actions minutes quota and the artifact quota. This task creates no code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 FIRST, a measurement before any workflow is written: (a) the full-suite duration on the laptop, taken from poc-dev's sweep record with its run count and spread; (b) the Actions minutes and the artifact quota of the public repository, read from GitHub (settings or API), with the date read; (c) the flaky browser tests listed separately with their failure counts. Evidence: the numbers with their source; none of them may come from memory.
- [ ] #2 Decision point on the measurement: if the shards do not fit the Actions quota, the task stops and puts the options to Robert as one DM question with consequences and a recommendation; no workflow is built on a guess.
- [ ] #3 If the quota fits: a workflow shards the suite on lane/** pushes and on dev (shard rule and shard count stated, one test file in exactly one shard, a check that no file is missing or doubled), runs the browser tests in their own job, and reports per shard. Evidence: one run URL with all shards green and the shard totals equal to the 522-file count of the day.
- [ ] #4 Red then green: a deliberately failing test on a throwaway branch fails exactly its shard and the run is red; removed, the run is green. Evidence: both run URLs.
- [ ] #5 The wall-clock time of the sharded run is stated next to the laptop number from the first AC, with the Actions minutes it used, so the effect is a measurement, not an estimate.
- [ ] #6 The Final Summary states what was NOT verified (for example tests that need a bench unit or a Chrome profile that CI cannot give) and names the follow-up task id or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22: finding F12 (binding ADRs and drift tests not in CI) has a small task of its own, TASK-3669, that does not have to wait for the measurement here. See docs/process/agentic-setup-reference-2026-12-21.md, chapter 13.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
