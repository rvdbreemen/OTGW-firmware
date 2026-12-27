---
id: TASK-3231
title: >-
  Land ADR-301 static recursive mutex patch for ESPAsyncWebServer and the wsgate
  switch on dev (lane/ws-mutex-static)
status: Done
assignee:
  - '@otgw-dev'
created_date: '2026-12-03T19:10:00Z'
updated_date: '2026-12-27T15:31:50Z'
field_updated_at:
  status: '2026-12-27T15:31:50.994Z'
  assignee: '2026-12-26T09:39:33.906Z'
  content: '2026-12-27T15:31:50.994Z'
labels:
  - firmware
  - websocket
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1232000
workflow_history:
  - at: '2026-12-26T09:39:33Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T04:27:15Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3]}
  - at: '2026-12-27T15:30:39Z'
    checked: {ac: [4]}
  - at: '2026-12-27T15:31:50Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert: keep lane. ADR-301 (Accepted 2026-11-27) is not implemented on origin/dev: no scripts/espasyncws_patch.py, no scripts/patches/espasyncwebserver-3.11.2-static-mutex.patch, no tests/test_espasyncws_mutex_patch.py, no wsgate/bWsGate in src or tests; dev has only the AsyncTCP patch (scripts/asynctcp_patch.py, scripts/patch_pio_libs.py, ADR-232). Nothing replaced it. Work is on lane/ws-mutex-static (wt-d3-wsmx): b56fd1291 ADR-301 static recursive mutex build-time patch for ESPAsyncWebServer 3.11.2 (TASK-3119, beta.457), a9ee051af wsgate prerelease RAM switch (beta.456), merge fe4c746d2. Merge dry run against origin/dev: the only conflict outside version banners is the TASK-3119 task file. Plan: cherry-pick the two commits on origin/dev, version banners per hunk, one bump, host test red on origin/dev and green after, evaluate --quick, build slot, bench request. Sibling of the ADR-300 REST landing task (TASK-3230): separate cause, separate build and bench. Lane A (abort of a refused /ws handshake) is already on dev in gated form (2ff191c2e); not part of this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 b56fd1291 and a9ee051af land on origin/dev as a clean series; scripts/espasyncws_patch.py and the .patch are applied by patch_pio_libs.py
- [x] #2 tests/test_espasyncws_mutex_patch.py red on origin/dev and green after; python evaluate.py --quick no new FAIL; one prerelease bump via bin/bump-prerelease.sh
- [x] #3 Host test on the real class from the patched library header: the mutex is created and can be locked while every heap request fails. The build log shows that the patch was applied.
- [x] #4 Bench with one named image on an Original OTGW with an ESP32-S3 module (with PSRAM) and on an OTGW32 (without PSRAM): 20 times on each board the free heap is held under 3 KB for 60 seconds while two /ws connections keep reconnecting, with the gate at its default. No restart and no crash log. A restart with an unknown cause counts as a failure. Githash reported.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: criterion 3 has a new text and criterion 4 is new. Robert, DM 1586316853909917758 (10:36): "A", on the question in DM 1586315280081223701 with the exact text of criterion 4 in DM 1586315972086599711. Option A as posted: "ja, aanpassen. De 20 keer zonder herstart blijft een harde eis; lukt dat niet, dan blijft de taak open." Old text of criterion 3: esp32-combo build from the pushed HEAD and a bench run by the bench-tester: the /ws client mutex cannot fail to be created under a floor heap (wsgate arm vs patched), githash reported

Why: the old text asks for a crash on the old code. The bench of 2026-12-07 did not get one: 0 restarts in 40 valid tries with the old code. The new code gave 0 restarts in 24 tries with the gate off, each with a WiFi outage in it, and 2 restarts without crash data in 15 tries with the gate on, cause unknown.

What this leaves open: (1) the check in ADR-301 that the old build must crash at least once in the same run is dropped with this answer; the rules of the ADR itself stay. (2) The crash of 2026-11-27 was seen once and never again, so it is not proven that this patch ends it.

2026-12-26 otgw-docs: criterion 4 says "on each board". The posted text left open whether the 20 times are per board or together; the coordinator took the strictest reading (10:39) and tells Robert.

beta.1014 (note of otgw-dev, 2026-12-26). What it is. A port of 244e1d1a2 and 2ca944649 of lane/task-3231 to the present dev, in one commit. scripts/patch_pio_libs.py applies scripts/patches/espasyncwebserver-3.11.2-static-mutex.patch as patch 7, through scripts/espasyncws_patch.py. It checks the sha256 of the header: plain 3.11.2 is patched, a patched one is left alone, anything else stops the build.

Cause. std::recursive_mutex of this toolchain takes its semaphore from the heap at the first use, and a failure is ignored. The next lock() follows a word that was never written. The replacement holds the semaphore inside the object, so nothing can fail when it is made (ADR-301).

Bench switch. telnet key e, or flags.wsgate in /api/v2/debug/flags, lets every /ws handshake through in a beta build. Default on (the heap is checked), back on after a restart. A release build has no switch.

Size. Static RAM +96 B and the image 272 B smaller, measured on two images of beta.578 that differ only by the patch. Robert 2026-12-26 19:15: "Ja, 120 B erbij (Recommended)" (this task and TASK-3575).

Evidence. tests/test_espasyncws_mutex_patch.py. 8 tests green. On the tree without the patch the test is red because the patch is not there; that the old lock fails without memory is shown with a model of it, not with the old class itself. 14 more test files for the live log connection, the debug flags and the web limits are green as well, on the code of beta.1012. evaluate.py --quick: 114 checks passed, 1 warning (as before), 0 failed.

Not proven. That the crash of 2026-11-27 is gone: the bench of 2026-12-07 could not repeat it with the old code. Open: the line in the build log that shows the patch (criterion 3) and the run of 20 holds on two boards (criterion 4).

On origin/dev in cb46d74c6 (RC4, beta.1017), 2026-12-27. The bench ran on beta.1014+f07e579; the firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9).

#1: the content of both commits is in one commit, f07e5796e (beta.1014), brought to the present code; the two old hashes themselves do not land. scripts/patch_pio_libs.py applies the patch. #2: tests/test_espasyncws_mutex_patch.py 8 of 8 green on f07e5796e; with the scripts of the commit before it 2 failures and 2 classes that cannot start, because the patch is not there. So that run shows that the patch is missing, not that the old lock fails. evaluate.py --quick: 115 passed, 0 failed, 1 warning. One bump. #3: the test runs the real class from the patched header while every heap request fails; that the old lock fails without memory is shown with a model of it. Build log: "ESPAsyncWebServer static mutex (ADR-301): applied".

Static RAM +92 B (204360 B in total, limit 204376 B); the image does not grow.

#4 stays open. Bench 2026-12-27 on an Original OTGW with an S3 module (PSRAM), beta.1014+f07e579: 7 holds, 0 valid by the text of the criterion. The free heap was back at 6 to 7 KB after about 10 ms, because the heap recovery gives 3 KB back. No restart, crash log empty; in 3 of the 7 holds the unit lost WiFi and was back about 3 to 3.5 minutes after the release. Free heap at rest afterwards 70400 B, 104 B less than before the first hold and not falling further. otgw-dev then withdrew the test; it did not run on the OTGW32 (ledger of beta.1014+f07e579, 01:27, 01:32, 01:49 and 01:50).

Criterion 4, Robert, interactive 08:47 on 2026-12-27. RC4 (beta.1017) may go out while it is open: "Ja, RC4 nu (Recommended)". Reading of "while two /ws connections keep reconnecting": two programs that keep trying count, also when nothing arrives at the gateway: "Ja, proberen telt (Recommended)". The question said that this takes 20 holds, about 2 hours per board.

Bench 2026-12-27 on an OTGW32 without PSRAM, bench build beta.1018+4f4c2d2 (the source of beta.1017 with a repaired test key), 3 holds: under 3072 B for 60 s each time, with one gap of 14 to 16 ms at the start of each; lowest 1804 B. Two programs kept trying, none of their tries reached the gateway. No restart, crash log empty; it worked again afterwards, in one of the three after a WiFi outage. #4 stays open: 3 of 20 holds on this board, and none on an Original OTGW with this test key. Open point: free memory at rest fell from 121120 B before the first hold to 115828 B after the second, and was 120644 B after the third; the cause is not known. Evidence: OTGW-field-data/bench-unit2/3231/h1 and the ledger of beta.1018+4f4c2d2.

Order of the holds for criterion 4, Robert, interactive 08:49 on 2026-12-27: those on the Original OTGW only "Als jij thuis bent (Recommended)", because only Robert can bring that board back when it hangs and it now does the stable run. The OTGW32 part goes on on the second OTGW32. Risk named in the question about RC4: on 2026-12-07 the repaired code restarted in 2 of 15 tries, cause unknown (note above). RC4 went on with that risk.

Robert, interactive in the coordinator session, 2026-12-27, 09:41, on #4: "Ja, tot 2u35 (Recommended)". The question: about 2 hours is exactly 20 holds; doing failed holds without a restart again can take up to 25 holds, about 2 hours 35 minutes. So the run may have up to 25 holds on that unit to get 20 that count.

2026-12-27, bench on an OTGW32 without PSRAM, bench-only image 2.0.0-beta.1029+6782b45 (never published), 11:10 to 13:19. This is the OTGW32 half of criterion 4 ("Bench with one named image on an Original OTGW ..."). 20 valid holds in 21 tries: in each valid hold the free heap stayed under 3 KB for 60,000 to 60,005 ms without a break, while two WebSocket clients kept trying to connect (at least 4 tries each per hold; none got through, which counts, Robert 2026-12-27 08:47: "Ja, proberen telt (Recommended)"). No restart: the boot count is the same before and after all 21 tries. The crash log is empty.

Try 1 does not count: 47,593 ms at most, then the 120 s timer released it.

WiFi was lost in 6 of the 21 tries (the access point ended the connection: GROUP_KEY_UPDATE_TIMEOUT) and came back by itself each time, 6 to 179 s after the release. After try 6 the gateway did not answer for 179 s, while it recorded an outage of only 2 s near the end of that time: until then it took itself for connected, but no ping got an answer. The cause is not known.

Still open for criterion 4: the same 20 holds on an Original OTGW with an ESP32-S3 module. Robert, 2026-12-27 08:49: "Als jij thuis bent (Recommended)".

Evidence: OTGW-field-data/bench-unit2/1029/h/holds.jsonl and holds.out, and the ledger of beta.1029+6782b45 (13:23).

2026-12-27, bench on an Original OTGW with an ESP32-S3 module (PSRAM), bench-only image 2.0.0-beta.1029+6782b45: 20 valid holds in 21 tries. In a valid hold the free internal memory stayed under 3 KB for 60,000 to 60,003 ms, apart from gaps of at most 15 ms. The one hold that does not count reached 55,368 ms. Boot count 261 from begin to end, no restart, crash log empty. Both /ws clients kept trying in every hold (4 to 11 times each), but no try reached the gateway: WiFi was gone in 20 of the 21 holds. It came back by itself each time, at most 252 s after the release. Same image on an OTGW32 without PSRAM, earlier that day: 20 valid holds in 21 tries, no restart, crash log empty, WiFi gone in 6 holds. Reading of the criterion by Robert, 2026-12-27: two programs that keep trying count, also when nothing arrives ("Ja, proberen telt (Recommended)"). Not proven: a hold with an open /ws connection. Evidence: OTGW-field-data/bench-63/1029/h0/holds.jsonl and h/holds.jsonl, OTGW-field-data/bench-unit2/1029/, ledger of beta.1029+6782b45 (13:23 and 16:20). Criterion 4 is not ticked: that waits for the word of Robert.

Criterion 4 ticked with a limit. Robert, interactive in the coordinator session, answer read back from the session log of 2026-12-27 15:28 UTC: "Ja, met beperking (Recommended)". The question named the limit: no connection attempt reached the gateway, and on the Original OTGW WiFi went away in 20 of the 21 holds and came back each time, so a hold with an open /ws connection is not shown. This replaces the sentence above that the criterion waits for his word.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The lock of a live log connection (/ws) now holds its semaphore inside itself, so it can no longer fail to be made when memory is short (ADR-301). It is a patch of ESPAsyncWebServer 3.11.2 at build time.

#1: on dev in cb46d74c6 as one commit, f07e5796e (beta.1014), with the content of both old commits; in the public beta.1017. #2: tests/test_espasyncws_mutex_patch.py 8 of 8 green, red on the commit before it because the patch is not there; evaluate.py --quick 115 passed, 0 failed. #3: the same test runs the real class from the patched header while every heap request fails; the build log names the patch. #4: bench-only image 2.0.0-beta.1029+6782b45 on both boards, 20 valid holds in 21 tries on an OTGW32 without PSRAM and 20 in 21 on an Original OTGW with an ESP32-S3 module (PSRAM); no restart, crash log empty.

Limits. Robert accepted #4 with a limit (interactive, 2026-12-27 15:28 UTC: "Ja, met beperking (Recommended)"): two programs kept trying, but no try reached the gateway, so a hold with an open /ws connection is not shown. The crash of 2026-11-27 was seen once and never repeated, so it is not proven that this patch ends it. On 2026-12-07 an earlier version of the repair restarted in 2 of 15 tries without crash data; the cause was never found, and the 42 tries of 2026-12-27 gave no restart. WiFi goes away for up to about 4 minutes after such a memory shortage and comes back by itself: TASK-3918.
<!-- SECTION:FINAL_SUMMARY:END -->
