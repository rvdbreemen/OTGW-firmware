---
id: TASK-3281
title: >-
  Stop calling SAT experimental in release notes, docs and skills (Robert
  2026-12-05)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-05T07:27:00Z'
updated_date: '2026-12-06T22:15:08Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1258000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed 2026-12-05 about 08:20, verbatim: "Ik wil dat je de term experimental voor SAT stopt te gebruiken. Punt. SAT is volwassen genoeg om als productiewaardig te zien. Verwerk dat in release notes en documentatie. En hoe je over SAT praat in release notes." (relayed by the coordinator 08:26). Docs-only part: unsent notes drafts, manuals, SAT spec, the two skills, unsent comms templates. Wording rule: plain facts (off by default, opt-in, what changed, what was checked and not), no experimental, no beta feature, no use at your own risk, no new promise or marketing word. Do not edit: published release notes of tags (beta.390 to beta.558), posted Discord texts, Accepted ADRs, docs/sat/decisions. Not in this task: the heat-pump on/off 3 h cycle sub-type wording (coordinator asks Robert separately), firmware and web UI strings, scripts/beta_publish.py and tests/test_beta_publish.py (otgw-dev under this task id).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Docs, drafts, manuals and the two skills no longer call SAT as a whole experimental; git grep counts before and after on the edited files
- [x] #2 Untouched on purpose and listed in the notes: tag notes, posted texts, Accepted ADRs, register, heat-pump 3 h cycle lines
- [x] #3 tests/test_docs_no_em_dash.py OK and python scripts/run_tests.py --changed origin/dev last line quoted
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 08:4x otgw-docs: EDITED (git grep -c -i experiment, before to after): .claude/skills/beta-release-2x/SKILL.md 3 to 2 (three SAT lines changed, one rule added: the SAT section is headed '## SAT is off by default', plain facts, no experimental; the 2 left are other uses), update-docs-2x/SKILL.md 1 to 0, docs/MANUAL.md 2 to 1, ch03 1 to 1 and nl h03 1 to 1 (SAT clause dropped; they now say the on/off heat-pump 3 h type is still called experimental), ch05 en 1 to 0, nl h05 1 to 0 ('early experimental version' became 'first version'), docs/releases/RELEASE_NOTES_2.0.0-draft.md line 256 clause dropped (4 to 4: the count stays, the 4 hits are remote telemetry and the heat-pump cycle), docs/releases/RELEASE_NOTES_2.0.0-beta.next-draft.md: SAT banner 'off by default' added (it had none). Outside the repo, unsent templates in OTGW-field-data/_comms/beta_next_2026-12-04/: RELEASE_NOTES_2.0.0-beta.next-draft.md:10, RELEASE_NOTES_2.0.0-beta.538-draft.md:7, beta_next_538_beta-testing_parts.md:13, beta_next_beta-testing_parts.md:26.

NOT touched on purpose: tag notes beta.390 to beta.558, posted Discord texts, Accepted ADRs, docs/sat/decisions, scripts/beta_publish.py and tests/test_beta_publish.py (otgw-dev, this task id), web UI and firmware strings, and the heat-pump 3 h type wording that Robert keeps as experimental (coordinator 08:29): docs/sat/firmware-sat-spec.md:1854, RELEASE_NOTES_2.0.0-draft.md:256 and :464 second parts, MANUAL.md:536, ch03:55, nl h03:51. Not decided by me: OTGW-field-data/_comms/beta_next_2026-12-04/sat_shipped_beta558_devsatmqtt_DRAFT.md:9 says 'SAT stays experimental' (draft about beta.558, may already be sent). MANUAL.md:67, ch01:59 and nl h01:68 already say 'SAT is stable from 2.0.0': no edit needed. Evidence: python tests/test_docs_no_em_dash.py OK, tests/test_manual_generated.py 4 OK, tests/test_manual_sat_commands.py 6 OK. python scripts/run_tests.py --changed origin/dev did not finish in 280 s (killed by timeout, no result), so it is not evidence; full runs belong on the NAS.

AC3 unticked 08:4x: its text asks the last line of python scripts/run_tests.py --changed origin/dev; that run timed out at 280 s without a result. Open until a run finishes (or the coordinator accepts the single-file runs listed above).

2026-12-05 13:2x otgw-docs, AC3 evidence. tests/test_docs_no_em_dash.py: OK (2 tests, run alone). python scripts/run_tests.py --changed origin/dev, last line, verbatim: 'files: 502  passed: 493  failed: 7  timeout: 0  skipped: 2  total time: 1989.4s  (-j 4)'. The 7 failed files are tests/test_ot_value_source.py, test_sat_no_return_startup.py, test_sat_pm25_poll.py, test_sat_pm28_poll.py, test_sat_lowload_contract.py, test/host/test_boiler_unsupported_origin.py and test/host/test_local_frame_consumers.py. Causes seen in the log: source-slicing tests that do not find the text they cut (ValueError substring not found, test_sat_pm25_poll.py:48) and host compile errors (MSVC, 'vswhere.exe is not recognized'). NOT verified by me: that the same 7 fail on a clean origin/dev tree. What I can state: the package diff origin/dev..HEAD touches 0 files under src/, tests/, test/ or scripts/, so none of the 7 reads text this package changed. Reported to the coordinator as an open finding, not as green.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: git grep -c -i experiment before to after per edited file is in the 2026-12-05 08:4x note (beta-release-2x skill 3 to 2, update-docs-2x skill 1 to 0, MANUAL 2 to 1, ch05 en and nl h05 1 to 0, 2.0.0 draft clause dropped); the hits left are other uses (heat-pump 3 h type, remote telemetry). AC2: the untouched list (tag notes, posted texts, Accepted ADRs, register, heat-pump 3 h lines) is in the same note. AC3: tests/test_docs_no_em_dash.py OK (2 tests); run_tests.py --changed origin/dev last line 'files: 502  passed: 493  failed: 7  timeout: 0  skipped: 2  total time: 1989.4s  (-j 4)'. The 7 failing files are source-slicing and host-compile tests outside docs; whether they also fail on a clean origin/dev is not proven (coordinator/dev follow-up, not part of this task). Not verified: the draft sat_shipped_beta558 line 'SAT stays experimental' (outside the repo, not decided by me).
<!-- SECTION:FINAL_SUMMARY:END -->
