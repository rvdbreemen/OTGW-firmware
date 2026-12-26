---
id: TASK-3893
title: >-
  Remote telemetry: a record goes off the list only when it is shown to be
  stored
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T10:55:34Z'
updated_date: '2026-12-26T22:55:54Z'
field_updated_at:
  status: '2026-12-26T22:55:54.713Z'
  content: '2026-12-26T22:55:54.713Z'
labels:
  - firmware
  - bug
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3849000
workflow_history:
  - at: '2026-12-26T10:55:37Z'
    status: To Do
  - at: '2026-12-26T12:58:32Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T13:16:11Z'
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 9]}
  - at: '2026-12-26T13:37:51Z'
    from: In Progress
    status: In Review
  - at: '2026-12-26T22:23:54Z'
    checked: {ac: [8]}
  - at: '2026-12-26T22:55:54Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two things let a gateway take a record off the list too early.

1. After the third HTTP 400 for the same record remoteTelemetryOutcomeKeeps() (RemoteTelemetryDevice.h) gives it up and counts it as lost (ADR-315 decision 4, which Robert confirmed on 2026-12-11). Nothing makes sure that those three refusals are far enough apart, so a short failure of the server can cost a record.
2. An HTTP 200 without the id of the stored record counts as stored.

What it becomes: after a refusal the gateway waits, and longer after each next refusal. Then it goes on with the same record. Only a record that is refused three times is skipped and counted as lost.

Decisions of Robert, typed in the coordinator session, 2026-12-26:
- 11:53, on the question whether this goes before RC3: "Ja, ik wil het tweede deel ook in RC3." and "Onder voorwaarde dat die weigeringen voldoende in de tijd uit elkaar liggen."
- 12:11, on the question whether newer records may go first: "Bij weigering moet je simpelweg pauzeren/backoff doen en dat mag oplopen. En dan doorgaan waar je was. Alleen als het drie keer geweigerd wordt skip je het probleem record." This replaces the plan of 11:42 to keep a refused record.

- 12:14, on the question whether a skipped record is kept for later: "Nee met skippen bedoel ik dat je het record laat vervallen en doorgaat met het volgende. Maximale wachttijd is 10min. Anders kan het teveel oplopen."

The waiting times are 5 minutes after the first refusal and 10 minutes after the second. The 5 minutes are the choice of the coordinator, the limit of 10 minutes is Robert's. So newer records wait about 15 minutes for one record that is refused every time.

This part was in TASK-3882 for a short time; the rest of that task stays in 2.0.1. Build number: beta.985.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An ADR that amends ADR-315 decision 4 is accepted by Robert. It names the waiting time after each refusal and says that the third refusal skips the record and counts it as lost
- [x] #2 A record that is refused three times, at least 5 and 10 minutes apart, is skipped and counted once as lost; the next record follows. Host test on the real code, first red on the old code
- [x] #3 No waiting time after a refusal is longer than 10 minutes. Host test
- [x] #4 Refusals close together do not mark a record as refused; only refusals with at least the time of the ADR between them count. Host test with a server that answers HTTP 400 for a short time: afterwards every record is stored
- [x] #5 Newer records wait in the ring during the waiting time and are sent in order afterwards. Host test
- [x] #6 Host test, first red on the old code: an HTTP 200 without the id of the stored record does not release the record
- [x] #7 A resend of a record that the server already has is still released and does not count as a loss. Host test
- [x] #8 Bench: a server that refuses one record and takes the others; the numbers of the records at the collection point and in the gateway agree
- [x] #9 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. ADR-418. 2. Release a record only on HTTP 200 with an id or on the answer that it was stored before. 3. A refused record waits 5 to 6 and then 9 to 10 minutes; the third refusal drops it and counts the loss. 4. Host test, red on the old code. 5. Bench with a stand-in collection point that refuses one record.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision: ADR-418, accepted by Robert on 2026-12-26. His words of 12:11 and 12:14 are in the ADR.

Commit 2a465ef4a, beta.984. Criterion 1: ADR-418, Accepted. Criteria 2 to 7: tests/test_telemetry_refused_record_waits_3893.py runs the real functions, 11 of 11 green, every mutant red, and it is red on beta.944.

Not shown on a unit: the trial with a stand-in collection point was called off on 2026-12-26 13:09, because the only bench unit with PSRAM takes part in remote telemetry with a setting that is Robert's. Criterion 8 stays open.

Size of the build of beta.985 (862f2dc02) against beta.981, the four telemetry tasks together: image 2366928 B, 784 B more; static RAM 221004 B, 8 B less (limit 221020 B). evaluate.py --quick: 0 FAIL.

Test results: OTGW-field-data/_evidence/telemetry-rc3/tests.log

Bench on the unit with PSRAM, 2.0.0-beta.985+862f2dc, 15.5 minutes with the built-in replay, against beta.949 under the same load: 37 records stored, none missing, 38 uploads all HTTP 200, median 2.27 s (before 2.28 s), dropped, evicted, failed and refused_lost 0, no restart, 165 settings equal. The answers of the real collection point are recognised: no wait for an answer without a length. No refusal happened. Field signal still needed: a named public beta that carries this code, and its remote telemetry read back.

Bench by otgw-bench-63 on an Original OTGW with an ESP32-S3 module and PSRAM, 2026-12-26 22:03 to 23:18, on trial build 2.0.0-beta.9899+05e860d (app sha256 7315a35749ebe24989e8ddaecfb6d473d81a6cc6389767d340bda545ed49d4fe). Its firmware code is that of RC3 (2.0.0-beta.999+e3f3b88); the differences are the version number, the switch that lets /telemetry.cfg set host and port, and one extra test certificate. The collection point was a stand-in server on the laptop, not the real one. The coordinator accepted this trial build as proof for this criterion (23:22). Criterion 8: one record was refused every time and the others were taken. It was offered three times, 5.4 and 9.8 minutes apart; then refused_lost was 1 in the gateway and exactly one number was missing at the server, the others in order. A record that was refused once was stored 6.0 minutes later. Evidence: ledger of 2.0.0-beta.999+e3f3b88 (23:21) and OTGW-field-data/bench-63/389x-part2 (steps.out, report.txt, health.jsonl). otgw-docs counted the log of the stand-in server again: 179 records stored, none twice, one number missing in the whole run, and that is the record that was refused on purpose.  Limits: not the RC3 binary itself, not the real server, and about 2.4 records a minute stored over the run, so a unit with heavy traffic is not covered (TASK-3516 #6 and #10). The counter lost_cut (text cut inside a record) went up by about one in 8 minutes, before the trial on RC3 as well; it is no lost record and was not examined.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A record leaves the gateway only when the server shows that it is stored. A refused record waits 5 to 6 and then 9 to 10 minutes; only the third refusal drops it, and the loss is counted. Commit 2a465ef4a (beta.984), public in RC3 (v2.0.0-beta.999). #1: ADR-418, Accepted by Robert on 2026-12-26. #2 to #7: tests/test_telemetry_refused_record_waits_3893.py, 11 of 11 green on dev 38fa0b5e7 and eight wrong variants red; red on the code of beta.944 (_evidence/telemetry-rc3/tests.log). #8: bench on an Original OTGW with an ESP32-S3 module and PSRAM: one record refused three times, 5.4 and 9.8 minutes apart, refused_lost 1 and exactly that one number missing of 180 at the server (bench-63/389x-part2). #9: evaluate.py --quick on dev 38fa0b5e7: 0 failed; image size and static RAM are in the notes. Limits of the bench: a trial build with the code of RC3, not the RC3 binary; a stand-in server, not the real collection point; one unit with about 2.4 records a minute, no heavy traffic (TASK-3516 #6 and #10 stay open for that). No refusal by the real server was seen. Evidence of the runs on dev: OTGW-field-data/_evidence/docs-done-38fa0b5e7.
<!-- SECTION:FINAL_SUMMARY:END -->
