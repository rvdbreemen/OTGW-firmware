---
id: TASK-3648
title: >-
  SAT publishes outside_src none while it uses an outside temperature restored
  after a restart
status: To Do
assignee: []
created_date: '2026-12-21T16:47:41Z'
updated_date: '2026-12-25T20:15:26Z'
field_updated_at:
  content: '2026-12-25T20:15:26.114Z'
labels:
  - bug
  - sat
  - mqtt
  - api
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3638000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field report beta.702, a tester in #alpha-testing (his clock, reported via the coordinator 2026-12-21): between 17:35 and 17:39 MQTT sat/outside_src read 'none' while SAT already used the outside temperature 7.6 restored from saved state; at the weather fetch (17:39:23) it became 'weather'. Read at adf36e195, nothing run: this is the designed contract of TASK-3254, not a slip. satResolveOutsideTemp (src/OTGW-firmware/SATcontrol.ino:3163-3185) returns the restored value with source 'R' (:3178-3181) until a fresher source wins (weather at :3176); satOutsideSourceName maps 'R' to 'none' (:3197-3204), and the comment says so on purpose (:3193-3196: its original source is not kept). The publisher sends sat/outside_temp and sat/outside_src from the same resolve pass (:5803-5805, publishIfChangedS retained), and the REST status takes it from the snapshot (:5101, :5168). The contract lists only sensor, weather, none (docs/api/openapi.yaml:4659-4662, 'a value restored after a restart reports none'). The problem: 'none' also means 'no source valid' (:3183, :3195), so a consumer cannot tell 'SAT runs on a restored 7.6' from 'SAT has no outside temperature'. Candidate fix: a fourth value, for example 'restored', in the firmware, the OpenAPI enum and the docs; the web UI only tests for 'weather' (data/v2.js:3477-3481) and is unaffected. SAT behaviour does not change (only the label of the source), so no SAT decision entry is touched; entry 126 (the restore itself, comment at SATcontrol.ino:3213) stays as is. A contract change: check with the API owner whether it needs an ADR.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A restored outside temperature is published with a source value that differs from the no-source value, in MQTT sat/outside_src and in /api/v2/sat/status, proven by a host test that fails on the old code
- [ ] #2 The OpenAPI enum and description of outside_src list the new value, and the web UI Outside tile still credits Open-Meteo only for weather
- [ ] #3 SAT control output is unchanged by the fix (same resolve order and values), shown by test
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Question to the architect (coordinator 2026-12-21: keep the task, no code yet): a fourth value for outside_src (for example 'restored') changes the published contract of MQTT sat/outside_src and /api/v2/sat/status (docs/api/openapi.yaml:4659-4662, enum [sensor, weather, none]). Does that need an ADR, or is an enum extension with an OpenAPI and changelog entry enough? Points for the answer: Home Assistant or other consumers that test for 'none' would read 'restored' as a new state; the web UI tests only for 'weather' (data/v2.js:3477-3481); the alternative without a contract change is to keep 'none' and document it better, which leaves the ambiguity the tester hit.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
