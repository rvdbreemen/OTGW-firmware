---
id: TASK-3927
title: >-
  dream.py import: run incrementally on new transcripts only so the 900 s import
  timeout no longer leaves the wiki phase without raw-sessie stubs
status: To Do
assignee: []
created_date: '2026-12-29T04:29:36Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: medium
type: bug
ordinal: 3881000
workflow_history:
  - at: '2026-12-29T04:29:52Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
De importfase van de nightly dream (dream.py, stap 4, roept import-cc-history.py aan met --source 01-raw/transcripts) scant elke nacht alle ~2000 transcripten en liep op 2026-12-29 stuk op de timeout van 900 s (log: '01:15:31 import rc=124'). Daardoor bestonden er geen raw-sessie stubs voor de 43 nieuwe transcripten en wees de wiki-fase elke stem af met 'no raw-sessie stub for this transcript: provenance impossible'. Handmatig herstel in de wake: import-cc-history.py over alleen die 43 transcripten in ~3 s (43 stubs, source_path naar de vault), daarna 1 nieuw + 2 uitgebreide wiki-artikelen; ~38 van de 43 en 15 backlog-transcripten wachten nog op distillatie.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 De importfase van dream.py verwerkt alleen transcripten die nog geen raw-sessie stub hebben, zodat de looptijd niet met het totale archief groeit.
- [ ] #2 Een dry run toont aan dat alleen de nieuwe transcripten worden geimporteerd (geen bestaande stubs aangeraakt).
- [ ] #3 De importfase haalt de 900 s-timeout niet meer in een normale nacht (geen rc=124 in de dream-log).
- [ ] #4 De wiki-fase vindt voor elke nieuwe strip een raw-sessie stub en weigert niet meer met 'no raw-sessie stub for this transcript'.
- [ ] #5 Het dream-rapport noemt de tellingen: transcripten nieuw, stubs gemaakt, overgeslagen en nog openstaand.
<!-- AC:END -->
