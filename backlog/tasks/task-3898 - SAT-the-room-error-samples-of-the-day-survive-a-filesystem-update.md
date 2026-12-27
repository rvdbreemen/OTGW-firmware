---
id: TASK-3898
title: 'SAT: the room error samples of the day survive a filesystem update'
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T18:31:25Z'
updated_date: '2026-12-27T04:27:04Z'
field_updated_at:
  status: '2026-12-27T04:27:04.853Z'
  content: '2026-12-27T04:27:04.854Z'
labels:
  - sat
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3854000
workflow_history:
  - at: '2026-12-26T18:35:32Z'
    status: In Progress
  - at: '2026-12-27T04:27:04Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
initSAT() loads /sat/sat_hcr.json with satHCRLoadState() and then calls satCycleInit(), which sets _hcr_sHead and _hcr_sCount back to 0. So the samples of the day that a filesystem update wrote to the file are read and wiped again. The daily values stay. The order is older than TASK-3754.

The samples are only written at a filesystem update (at the day change the list is empty), so a normal restart loses them in any case; this task does not change that. They are only used for the text of the heating curve recommendation on MQTT and REST; SAT does not control with them.

Found by otgw-bench-tester on .76 on 2026-12-26 (OTGW-field-data/bench-76/2026-12-26/999b/last/hcr_ram.out).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real code, first red on the old code: after the start steps in the order of initSAT() the samples from the file are still there, with the same values
- [x] #2 Without a file, and with a file without samples, the list is empty after the start, as before
- [x] #3 No change in the control behaviour of SAT; no extra static RAM
- [x] #4 Bench: with a file of 3 days and 40 samples, after a restart and a filesystem update, the file still holds 3 days and 40 samples
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, tests/test_sat_hcr_samples_kept_at_start.py on the real code. Old code (beta.1007, 4a81107b8): 2 of 4 red on behaviour, the start leaves 0 samples where the file has 40 ("samples=0" instead of "samples=40"). Fix (beta.1008, 7eaafbd0f): 4 of 4 green. The two cases of #2 (no file, a file without samples) are green on both, so that behaviour is unchanged. #3: the change is only the order of the start steps; static RAM +0 B for this task. #4: bench on the OTGW32 without PSRAM with beta.1014+f07e579, 1 run: 3 days and 40 samples in the file, restart and filesystem update, and the file that the unit wrote afterwards holds 3 days and the same 40 samples. The old fault was not shown again on the unit.

On origin/dev in cb46d74c6 (RC4, beta.1017), 2026-12-27. The bench ran on beta.1014+f07e579; the firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9).

Evidence: OTGW-field-data/_evidence/rc4-stack/redgreen (run.log, 3898-old.log, 3898-new.log); ledger _builds/2.0.0-beta.1014+f07e579.md, line of 01:09.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The room error samples of the day survive a filesystem update (2.0.0-beta.1008, 7eaafbd0f; on dev in cb46d74c6). #1: tests/test_sat_hcr_samples_kept_at_start.py on the real code, old code 2 of 4 red (0 samples left where the file has 40), new code 4 of 4 green; also green in the full round on f07e5796e. #2: the two cases without samples are green on both. #3: only the order of the start steps changed; static RAM +0 B for this task. #4: bench on an OTGW32 without PSRAM, beta.1014+f07e579, 1 run: 3 days and 40 samples are still in the file after a restart and a filesystem update. Limits: the fault of the old code was not shown on the unit in this run; no run on an Original OTGW; no signal from the field. Checked by otgw-docs in the logs. Follow-up: none. Waivers: none.
<!-- SECTION:FINAL_SUMMARY:END -->
