---
id: TASK-3387
title: >-
  Field-proof pilot: facts.json signals, a proof-spec evaluator and one field
  line per build in the build ledger (TASK-3277 AC2 and TASK-3010 AC5 only)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T22:03:55Z'
updated_date: '2026-12-10T23:05:14Z'
labels:
  - tooling
  - telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1321000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided interactively on 2026-12-10 at 23:00: field AC 'A: ja, na een pilot'. A field AC can be ticked by a ledger line only for NEW tasks written as field ACs, and only after this pilot works. This task is the pilot: (1) put the daily generator that makes facts.json into the repo (today it lives only in a session scratchpad) and add the numeric signals the pilot needs plus a schema_version; (2) a machine-readable proof spec per task AC (signal, operator, threshold, units, window, minimum units and unit-hours, consecutive days, trigger count, fixed-in githash list, fallback date, noise floor and sample size per signal); (3) a read-only evaluator with no network that writes one PASS, FAIL or INSUFFICIENT line per build into the existing build ledger OTGW-field-data/_builds/<build>.md through scripts/buildledger.py (new type field, atomic append, 4-char unit ids only). Pilot on TASK-3277 AC2 and TASK-3010 AC5 only. The evaluator ticks nothing and reports what, never why. Source: coordinator plan opt_plan.md sections B3, B4 and 4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 facts.json is produced by a generator that lives in the repo (.claude/skills/dl-remote-telemetry/scripts/), carries schema_version, and holds the pilot signals: largest free heap block minimum, count of heap lines and unit-hours below 8192, REST 503 per route index and per route name from the build's route table at its githash ('unknown' when absent), privacy scan counts for IPv4, MAC, .local and e-mail patterns; a test shows facts.json equals the numbers in the generated facts.md
- [ ] #2 A proof spec file (one entry per task AC) states signal, operator, threshold, units, window, minimum units, minimum unit-hours (8), consecutive days, trigger count, fixed-in githash list (git merge-base --is-ancestor), the fallback rule (fewer than N units on the build by date D = INSUFFICIENT and the bench AC applies), and per signal the noise floor and the sample size (explain-the-number)
- [ ] #3 The evaluator is read-only and offline, prints one PASS, FAIL or INSUFFICIENT line per build, never prints PASS below the unit, unit-hour or trigger minimums, counts a unit that goes silent right after a build change as FAIL, lists word hits as REVIEW, and states what it measured, never why
- [ ] #4 scripts/buildledger.py accepts the type field (TYPES plus tests): atomic append, rejects a line that carries a full telemetry id, only 4-char unit ids in a ledger
- [ ] #5 Test red on a fixture that should FAIL and green on one that should PASS, plus an INSUFFICIENT fixture, run against the real evaluator; the red run is shown on a version without the check
- [ ] #6 Pilot run on the 10 Dec 2026 field data for TASK-3277 AC2 and TASK-3010 AC5 writes its lines into the ledger of the builds present; the verdict and what limits it are stated (route names decoded or not)
- [ ] #7 Nothing is ticked by the evaluator; the limits (6 units, bench units excluded, opt-in bias, 30 d retention, blind to UI, flash assets, PIC behaviour and the browser /ws client, a quiet day proves absence only if the trigger occurred, boot-time and flash-time defects keep the bench OTA githash check) are written into the spec document
- [ ] #8 python evaluate.py --quick shows no new FAIL and python scripts/run_tests.py is green for the new tests; no full telemetry id or dashboard address appears in any committed file
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision, Robert, interactive 2026-12-10 23:00 (relayed by the coordinator at 23:01): field AC 'A: ja, na een pilot'. Rule: a field AC may be ticked by the evaluator's ledger line only for NEW tasks written as field ACs, and only after this pilot works. Pilot scope: TASK-3277 AC2 and TASK-3010 AC5 only. Lane: lane/poc-fieldproof (worktree wt-poc-fieldproof). Plan source: coordinator opt_plan.md sections B3, B4 and 4.

Unit 1 (2026-12-10 23:25): scripts/buildledger.py knows the row type 'field' (never a build, bench or soak leg for the publish gate). Test tests/test_buildledger.py test_a_field_line_is_a_valid_type_and_never_satisfies_the_publish_gate: RED on the old code (argparse rejects type 'field', SystemExit 2), GREEN after the change; whole file 24 tests OK in 57.8 s. Findings that shape units 2 to 4: records carry build_id (sha256 of the app image) in raw/batches.jsonl, so every health/rest event can be attributed to a build by record t0; health events carry max_block once a minute (no firmware image needed); the REST route byte is the index into kV2Routes (restAPI.ino:3176,3183) so route names must come from the build's own table at its githash. Real data: rexa 48 h run, 26 x 503 on route 12 (sat) in a 30 s burst on 8 Dec 21:12 UTC, all on build c1adadda (2.0.0-beta.558+23d7cb5, which does not contain 5a5ab7d7d), max_block 7668 at each; none in 46 h on c604be13 (574+46af8c8, contains it). Pre/post on one unit, not proof.

Unit 2 (2026-12-10 23:30): buildledger.add for type 'field' refuses a whole telemetry id (names of the folders under remote-telemetry/ next to the ledger dir or under OTGW_FIELD_DATA, plus the legacy otgw-<12 hex> form; no shape rule because [a-z2-7]{10} matches ordinary words); the CLI answers exit 4. Real defect found and fixed on the way: appends were not safe for concurrent writers. RED on the old code: 8 threads x 25 rows gave 186 of 200 rows (and 177 of 200 with a single os.write on an O_APPEND handle: on Windows the CRT seeks to the end and writes as two steps). Fix: ledger_lock (<ledger>.lock made with O_EXCL, stale after 30 s, 5 s timeout). GREEN: test_concurrent_adds_never_interleave_rows 5 of 5 runs, whole tests/test_buildledger.py 26 tests OK in 37 s. Red for the id refusal: 'ValueError not raised' on the old code.

Units 3 and 4 (23:49, 2026-12-10): .claude/skills/dl-remote-telemetry/scripts/field_facts.py (generator of the pilot signals, schema_version 1: per unit and build the health histogram and time per UTC day in 1024 B buckets, REST per route index and route name from the build's own kV2Routes at its githash, 503 and GET-minute counts paired with the largest block before and after, privacy counts over every decoded text), proof-specs.json (TASK-3277-AC2, TASK-3010-AC5, BUILD-SILENT: noise floor and sample size per signal, limits list, unconfirmed values marked) and scripts/field_proof.py (read-only evaluator, PASS/FAIL/INSUFFICIENT/REVIEW/SKIP, dry run by default, --write adds each line once to an existing ledger only). Tests: tests/test_field_facts.py 9 tests, tests/test_field_proof.py 15 tests, synthetic data only. RED run: 9 of 9 mutants of field_proof.py (minimums removed, FAIL removed, band ignored, fixed-in check always true, debug text not needed, silent rule off, duplicate write allowed, hard hits ignored, one unit passes) and 6 of 6 mutants of field_facts.py (no dedup between runs, dedup inside one run, records not merged, no 90 s limit, direct-OT row ignored, hole counted in full) each turn at least one test red. GREEN: python scripts/run_tests.py --no-host buildledger field_facts field_proof dl_remote_telemetry = 4 files passed (26 + 9 + 15 + 31 tests); python evaluate.py --quick = 111 checks, 0 failed. Deviation from AC1 as written: only the pilot signals are generated in the repo; the other keys of the scratchpad daily generator (ch_starts, dhw_starts, flame_ch_min, derived_intervals, ...) are not ported, that is a follow-up. Unconfirmed spec values waiting for the coordinator: min_get200_samples_in_band 30, fallback_days 7, min_scanned_lines 1000, silence 2 h and gap 6 h.

Coordinator answers (2026-12-11 00:03 and 00:05): the unit-level minimums that the plan did not give (30 GET 200 samples in the band, fallback 7 days, 1000 scanned lines, silence 2 h on the build and 6 h gap) are confirmed as PILOT defaults, written in the evaluator header and the spec as 'pilot proposal, tune after the first run'; a verdict line now names the unit-days the 8 h rule left out. lbtd = bench unit .63 (confirmed by the bench-tester, read-only GET /api/v2/health, 2026-12-11 00:04); its short runs over builds 581, 584 and 586 are bench flashes and are excluded from the pilot with --exclude-unit lbtd; .76 has telemetry off. The port of the other facts.json keys (ch_starts, dhw_starts, flame_ch_min, derived_intervals) is a separate follow-up task, not part of 3387 (coordinator). Added field_proof.py --exclude-unit, field_facts.py --scan-debug (split from --images-dir, which now only names builds), FIELD-PROOF.md (rules, limits, noise floor and sample size per signal) and a pointer section in the skill's SKILL.md.
<!-- SECTION:NOTES:END -->
