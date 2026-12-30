---
id: TASK-3927
title: >-
  dream.py import: run incrementally on new transcripts only so the 900 s import
  timeout no longer leaves the wiki phase without raw-sessie stubs
status: Done
assignee: []
created_date: '2026-12-29T04:29:36Z'
updated_date: '2026-12-29T22:02:19Z'
field_updated_at:
  status: '2026-12-29T21:53:21.325Z'
  content: '2026-12-29T22:02:19.474Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: medium
type: bug
ordinal: 3881000
workflow_history:
  - at: '2026-12-29T04:29:52Z'
    status: To Do
  - at: '2026-12-29T21:53:21Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
De importfase van de nightly dream (dream.py, stap 4, roept import-cc-history.py aan met --source 01-raw/transcripts) scant elke nacht alle ~2000 transcripten en liep op 2026-12-29 stuk op de timeout van 900 s (log: '01:15:31 import rc=124'). Daardoor bestonden er geen raw-sessie stubs voor de 43 nieuwe transcripten en wees de wiki-fase elke stem af met 'no raw-sessie stub for this transcript: provenance impossible'. Handmatig herstel in de wake: import-cc-history.py over alleen die 43 transcripten in ~3 s (43 stubs, source_path naar de vault), daarna 1 nieuw + 2 uitgebreide wiki-artikelen; ~38 van de 43 en 15 backlog-transcripten wachten nog op distillatie.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 De importfase van dream.py verwerkt alleen transcripten die nog geen raw-sessie stub hebben, zodat de looptijd niet met het totale archief groeit.
- [x] #2 Een dry run toont aan dat alleen de nieuwe transcripten worden geimporteerd (geen bestaande stubs aangeraakt).
- [x] #3 De importfase haalt de 900 s-timeout niet meer in een normale nacht (geen rc=124 in de dream-log).
- [x] #4 De wiki-fase vindt voor elke nieuwe strip een raw-sessie stub en weigert niet meer met 'no raw-sessie stub for this transcript'.
- [x] #5 Het dream-rapport noemt de tellingen: transcripten nieuw, stubs gemaakt, overgeslagen en nog openstaand.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: DONE, evidence from the implementation (2026-12-29 ~22:35-23:00 local). import-cc-history.py (vault .claude/scripts): new --incremental indexes existing raw-sessie stub heads via source_path <stem>.jsonl and skips those before parsing; new summary fields already_imported and pending; new Codex-rollout parser parse_codex_session (dispatch when the first record type=session_meta) so old Codex transcripts get stubs too. dream.py step 4 now calls import-cc-history.py --source <vault>/01-raw/transcripts --incremental --json, parses the JSON and records/logs: import rc=<rc> new=<imported+skipped+errors> stubs=<imported> skipped=<already_imported> pending=<pending> errors=<errors> in st['phases']['import'] and the dream log. dream_wiki.py find_stub now uses a cached one-scan index of 01-raw/sessies (was ~500 stems x 2000 file reads, ~117 s; now O(1)).

2026-12-29 otgw-docs: AC1-AC5 evidence. AC2 dry-run incremental: imported 0, skipped 95, already_imported 1224, pending 351, nothing written. AC1/AC3 real incremental after the Codex parser: rc=0, 27.8 s, imported 65 (new stubs written), skipped 95, already_imported 1224, pending 286 (no user turns); second run rc=0, 18.0 s, imported 0, already_imported 1289; no 900 s timeout, no rc=124. AC4 stub coverage: 507/507 dream work stems have a raw-sessie stub (was 485/507; 22 missing + 65 Codex stubs added; stub count 2069); the 22 missing stems were old Codex-format transcripts (type session_meta/response_item), not OMP (OMP transcripts are archived by dream as Claude-shaped jsonl and handled by the same import); OMP transcripts tonight 42 archived, 42/42 had stubs. AC5 the report/log line names new, stubs, skipped, pending and errors.

2026-12-29 otgw-docs: sweep-failure cause recorded. The nightly sweep phase failed with "memory-sweep: uitgeschakeld (memory_capture=false)" (dream 2026-12-29 pending_left=42 failed) because the RC5-era KennisBank memory_capture pause (27 dec 09:55) was still in place. The open ask in open_asks_robert.md is marked DONE 2026-12-29 ~23:15 local: _settings.py get memory_capture = 1 (kennisbank-settings.json memory_capture true); dream.py --preflight OK (ollama reachable).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29. import-cc-history.py --incremental (indexes existing stub heads, skips them; summary fields already_imported, pending; Codex-rollout parser parse_codex_session); dream.py step 4 records the import line with rc/new/stubs/skipped/pending/errors; dream_wiki.py find_stub uses a one-scan cached index (O(1)). Evidence: dry-run imported 0 / skipped 95 / pending 351; real run rc=0 27.8 s imported 65 pending 286; second run rc=0 18.0 s imported 0 already_imported 1289; 507/507 stems covered (2069 stubs); no 900 s timeout.
<!-- SECTION:FINAL_SUMMARY:END -->
