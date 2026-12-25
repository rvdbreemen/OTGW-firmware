---
id: TASK-2937
title: >-
  Remote telemetry as a product feature: opt-in in onboarding and settings,
  status badge, privacy-safe stream (2.1.0)
status: In Progress
assignee: []
created_date: '2026-11-20T00:33:00Z'
updated_date: '2026-12-25T13:29:06Z'
field_updated_at:
  status: '2026-12-24T13:02:58.850Z'
  content: '2026-12-25T13:29:06.356Z'
labels:
  - telemetry
  - privacy
  - webui
  - needs-maintainer-ok
milestone: 2.0.0
dependencies:
  - TASK-3001
priority: medium
ordinal: 1061000
workflow_history:
  - at: '2026-12-24T13:02:58Z'
    from: To Do
    status: In Progress
    checked: {ac: [4, 5, 7]}
  - at: '2026-12-24T14:31:19Z'
    unchecked: {ac: [4]}
  - at: '2026-12-24T18:36:26Z'
    checked: {ac: [4]}
  - at: '2026-12-25T13:29:06Z'
    checked: {ac: [3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-20: build remote telemetry into the firmware for real, after the TASK-2901 PoC (proof: poc.31 on .63, byte-identical, report OTGW-field-data/bench-63/2026-11-20_poc.31_remote-telemetry/report.html). Onboarding asks for opt-in, default OFF: the user must really opt in. The question explains in short what remote telemetry is: stored locally in the Netherlands for debugging; deleted after 30 days (retention policy); no personal information; meant to improve and validate the firmware; sent encrypted to the NAS of the firmware's maker. The setting is also in Settings under General, is stored and survives a reset. Without a stored answer the question is asked on its own; otherwise it is always the last onboarding question. A badge shows the telemetry mode: online green, paused yellow, offline red. Precondition found 2026-11-20 in the poc.31 stream: it does carry personal data today (weather lat/lon, hostname, MAC-derived device id, local IPs, indoor behaviour), so the privacy sentence is not true yet; the stream must be cleaned first, or the wording changed (Robert decides). Builds on TASK-1473, 2903-2907, ADR-218 (Proposed), ADR-213/214; ADR-053 (static buffers) needs a superseding ADR for the PSRAM buffers.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Onboarding asks for remote telemetry, default off; it is switched on only by an explicit choice of the user. The text is the text that Robert approved (telemetry_optin_text.md, draft 2 of 2026-11-26 and its later approved versions).
- [ ] #2 No stored answer: the question is asked on its own (also on an already onboarded device); with a stored answer it is the last question of the first setup. The SAT setup, when chosen, comes after it.
- [x] #3 Settings > System has the same switch; the value is stored and survives a reboot, a settings reset and a filesystem flash (where it lives is decided in the plan, e.g. NVS like the enrollment secret)
- [x] #4 A status badge shows the telemetry mode: online = green, paused = yellow, offline = grey, fed by /api/v2/health remote_telemetry
- [x] #5 Server side: 30-day retention verified on the PocketBase collection (TASK-2903), not only configured
- [ ] #6 Telemetry off = no connection, no enrollment, no capture cost; PSRAM-only: without PSRAM the settings page shows no telemetry card and asks nothing
- [x] #7 ADRs: ADR-218 accepted or superseded for the product, a superseding ADR for ADR-053 (PSRAM buffers), the consent/retention contract written down
- [ ] #8 Evidence: web UI screenshots of the onboarding question, the settings switch and the three badge states; bench run on a PSRAM unit
- [ ] #9 Release prep: the PoC and bench data in PocketBase is wiped before the release (Robert 2026-11-21: only real data at release; Robert 'B' 2026-11-22, DM 1573973554545037363: the .63/464a188 records with MAC and hostname stay until this wipe): every batch and device record from before the release cutoff, incl. the .63 bench device, deleted by Robert (admin); afterwards a check over all remaining records (device uid, label and decoded batch payloads) shows 0 hits for any MAC12 (both cases, with and without colons), the old otgw-<MAC12> uid form and any known bench hostname
- [ ] #10 The stream carries no passwords, tokens, IP addresses, MAC (any form), WiFi SSID/BSSID, e-mail and no gateway name (hostname); only the weather location goes along, rounded to 0.1 degree; checked on a real decoded download from a unit, and guarded by tests/test_remote_telemetry_no_mac_hostname.py (TASK-3030). Replaces the former AC #9 (hostname on purpose)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-20 Robert's decisions: (1) B = the stream stays as it is and the onboarding text becomes honest about it (pseudonymous device id, heating and indoor data, settings incl. weather location and hostname; no passwords or tokens), instead of cleaning the stream; AC #5 changes accordingly. (2) The opt-in choice lives in NVS (survives reboot, settings reset and a filesystem flash; only a full flash erase clears it, then the question is asked again). (3) 'Accepteer ADR-218 en ADR-053': ADR-218 prepared for acceptance (open question answered, PoC evidence added); ADR-053 is already Accepted, so the PSRAM rule became ADR-263 (Proposed, partly supersedes ADR-053) for Robert to accept. Commit d6cdbe3e2 on lane-5e-adr (dev). Fact for the text: TLS ends at Cloudflare's edge (certificate CN=vandenbreemen.net from Google Trust Services WE1, checked 2026-11-20), Cloudflare sees the plaintext before the tunnel carries it to the NAS; the text must say 'via Cloudflare'.

2026-11-21 OFF log line: an off by the user logged 'capture paused (upload off); the send queue is kept' and then 'off by the user; queue dropped' (bench .63, 2026-11-20). remoteTelemetryUpdateActive() now adds '; the send queue is kept' only while the service is not SVC_OFF. tests/test_remote_telemetry_optin.py test_off_log_does_not_claim_the_queue_is_kept: old code FAILED (failures=1), fix OK.

2026-11-21 Robert chose A (opt-in stays, the question gets more weight; not opt-out, because a preselected yes is no valid consent, Planet49 2019). lane-5e-trim: the onboarding telemetry step has two equal-width choice buttons instead of a toggle: 'Yes, help out' in the accent style and 'No, keep it off' as a bordered button; nothing preselected for a user never asked (st.tel null), Finish disabled and saving nothing until a choice is made; a user who answered before sees the answer. The header question's Yes button gets class primary. Label change: rtel.yes 'Turn on' -> 'Yes, help out' (nl 'Ja, help mee', de 'Ja, mithelfen', el 'Ναι, θα βοηθήσω'; el wording not reviewed by a native speaker). tests/webui/remote-telemetry-optin.test.mjs: old v2.js 2 failures (no choice buttons), change 10/10 pass; i18n-followups 4, i18n-lang 6, i18n-no-hardcoded 3, v2-nested-helper-scope 2, v2-undefined-names 2 pass; tests/test_webui_pages.py OK. Not yet on a device: a screenshot of the step on .63 with the trim image.

KNOWN LIMIT (2026-11-21): the Greek onboarding label rtel.yes 'Ναι, θα βοηθήσω' is not reviewed by a native speaker; review with the next Greek pack pass (translate_webui_otgw-firmware skill, el refresh) or by a Greek tester before the 2.0.0 stable. The onboarding step also gets a UX review by otgw-ux-designer (impeccable); findings come back to this task.

2026-11-21 Robert's decision (DM 1573608896529047634, via the coordinator): Yes and No look THE SAME in the telemetry step; this REPLACES the 'Yes highlighted' version of 0b59ae8c6. Built: telCard() copies choiceCard() of the appliance step (same card, same radio mark on the chosen one, nothing faded), order No then Yes in the wizard and in the header question, the header question's Yes no longer class primary. UX follow-ups (otgw-ux-designer, impeccable) done in the same commit: role=radiogroup/radio/aria-checked, the check mark is decoration (aria-hidden), focus returns to the chosen option after render(), Finish disabled with aria-describedby to a visible hint (new key rtel.choose_hint, en/nl/de/el), commit() reports a failed POST (every key still posted in order) and the Done screen shows the telemetry choice and 'Save failed', the header question shows a failed save (bleToast) instead of swallowing it.

Evidence: tests/webui/remote-telemetry-optin.test.mjs against 0b59ae8c6's v2.js (OTGW_V2_JS): 5 failures (equal style + order in wizard and header question, mirrored chosen style, failed save in wizard and header question); on the change 13/13 pass. i18n-followups, i18n-lang, i18n-no-hardcoded, v2-nested-helper-scope, v2-undefined-names: 0 fail; tests/test_webui_pages.py OK. OPEN (to Robert, approved copy): rtel.what says 'recognisable by a device ID, not by your name' but the stream carries the gateway name (settings.sHostname, free text, RemoteTelemetryDevice.h:923) and the weather location rounded to 0.1 degree (~11 km, diagRedactSetting); wording proposal pending. Known limit: the Greek strings rtel.yes and rtel.choose_hint are not native-reviewed. #04222c-on-accent inline colours: otgw-webui fixes them on dev, this lane rebases onto that.

DECIDED (Robert C, 2026-11-21, DM 1573610205730836605): the privacy text rtel.what is deliberately unchanged, and the stream stays as it is. Known fact for later reviewers: the stream carries the gateway name (settings.sHostname as the 'label' of the device register, RemoteTelemetryDevice.h:923, as the hostname setting, in the retained MQTT topic otgw-firmware/hostname and in debug lines) and the weather location rounded to 0.1 degree (diagRedactSetting). Options A (honest text) and B (scrub the name) were offered and not chosen; do not raise this again without a new decision.

POINT OF CONCERN (coordinator 2026-11-21, for Robert): the esp32-combo app partition is 98.6 % full with remote telemetry (beta.413+c106c63: 2,261,248 of 2,293,760 B, 32,512 B free; below the temporary 99.5 % gate of TASK-2983, above the 98 % it returns to on 2026-11-30). Not a blocker, but every further 2.0.0 feature competes for these 32 KB, and TASK-2980 must bring the image to <= 98 % (2,247,884 B, i.e. ~13.4 KB more off) before 2026-11-29; DER roots gave -1.4 KB.

2026-11-21 Robert 'Akkoord' (in the otgw-poc-dev session): AC 'no personal data (weather location, hostname, IP, SSID redacted)' replaced to match his decision C. The old AC #5 is removed; the new wording is now the LAST AC (#9). Renumbering: old #6 retention -> #5, old #7 off/PSRAM -> #6, old #8 ADRs -> #7, old #9 evidence/screenshots -> #8, new privacy AC -> #9.

2026-11-21 AC #9 check on a real download (bench .63 beta.408+810fac8, step4/step5 decoded): NO WiFi SSID; but IP addresses (settings ETHipaddress/ETHgateway/ETHsubnet/ETHdns, debug 'MQTT server is [IP], IP[IP]', 'WiFi: gateway IP answers ping') and the AP BSSID ('WiFi: joined AP xx:xx:xx:xx:xx:xx') were in the stream -> AC #9 failed. Fix (lane-5e-trim): localRecording.h diagScrubAddrs() masks dotted IPv4 and MAC/BSSID with '*' (same length), called at the end of diagRedactBody (so setting values, MQTT in, REST bodies) and in the recorder for raw debug lines, for MQTT publishes, and a printf whose output holds an address takes the masked raw path instead of the token path. Evidence: test/host/test_local_recording_redaction.py 25/25 with mutants (no-addr-scrub fails exactly A1,A2,A4,A6; no-addr-in-body fails A4); tests/test_remote_telemetry_no_addresses.py old FAILED (3F+1E), new OK; affected groups 22 passed 0 failed. Needs: build + a download from .63 checked for IPs/MAC again.

2026-11-21 13:xx bench c70c678 (09, OTGW-field-data/bench-63/2026-11-21_privacy-c70c678): IPv4 0, MAC 0, ETH* masked = PASS; but (a) SSID in plain text in the status banner, (b) only 33 of 214 snapshot settings (hostname, lat/lon missing). Root cause (b): the surviving fields are exactly the last 33 (and the last 98 in the 810fac8 step4 download) keys of settings.ini, so whole records were lost; .63 psram_size 2,097,152, the 1.5 MB ring is allocated first, the 127-slot queue (526,288 B) did not fit and silently stayed at 1 slot; a 214-entry snapshot fills ~5 records in < 1 s. Also found by reading the task loop: with local recording on, a record was released before upload when the 2 s gap had not passed or the service was in probe/backoff. Fix (lane-5e-trim): queue sized to the PSRAM largest block minus 64 KB (max 127, min 8 else 1), WARNING log + health queue_slots_planned/queue_slots/dropped; record kept until uploaded while the upload is on (full queue evicts oldest, counted: tests/test_remote_telemetry_queue_evict.py); SSID (cached every 10 s) and the AP default password masked by known value on debug lines, printf token fallback and MQTT publishes (localRecording.h diagScrubWord). Evidence: host test 30/30 with mutants (no-word-scrub fails W1,W3; no-location now also L1), test_remote_telemetry_no_addresses old 6 failures / new OK, groups 35 passed 0 failed, evaluate --quick 103 checks 0 FAIL. Needs build + 09 check.

2026-11-21 bench f1f9bf5 (09, OTGW-field-data/bench-63/2026-11-21_privacy-f1f9bf5): privacy PASS (snapshot 214/214 incl. hostname + lat/lon at 0.1 degree, IPv4/MAC/SSID/otgw1234 0, 69 send slots, evicted 0, dropped 0, 0 records lost, uploads 200) but heap FAIL: psram_free 24 B, internal min free 2664 B (< ADR-030 3072), maxblk 16372. The 64 KB PSRAM spare left ~68 KB; one TLS connection takes ~65 KB PSRAM (conn_psram 3396 B), the rest spilled into internal RAM. Fix: spare 160 KB (~45 slots). Source test asserts spare >= 160 KB: fails on f1f9bf5, passes now; groups 19 passed 0 failed.

2026-11-21 why a fixed 160 KB spare (coordinator Q1). Measured on .63 (OTGW-field-data/bench-63): without the queue (5b2d64b, 4bc2262, c106c63) steady psram_free 329,528-339,904 B; with the 282 KB queue (f1f9bf5) psram_free max 40,576 B and min 24 B; conn_psram (PSRAM free right after a connect) 3,140-3,396 B, so one TLS connection takes about 37 KB of PSRAM (correction: I wrote ~65 KB to the coordinator earlier, that was wrong); internal_free fell from 32,504 to 24,452 B, so at least 8 KB spilled into internal. Peak PSRAM demand after the queue is therefore at least ~48 KB (lower bound, the spill peak is not measured). 160 KB leaves at least ~112 KB margin over that bound. A fixed constant with the measurement written next to it is simpler to review than a runtime estimate of a peak that only shows on the bench; the b68fddcfe bench (conn_psram, internal min_free during uploads) checks it.

2026-11-21 coordinator: TASK-3001 (TLS allocator floor) is a precondition before remote telemetry goes into a PUBLIC beta, not only before stable. Dependency set.

2026-11-21 f1f9bf5 step (4) (09): upload lossless with local recording on: sent == ring_blocks at every 2-min sample (47/47, 55/55, 63/63, 71/71), evicted 0, dropped 0, last 200 (proves the keep-until-uploaded fix). Heap worse over time: min_free 2664 -> 772 B at 13:28:33 (psram_free 408, internal_free 24748); no crash, bootcount 355 stable. Confirms the PSRAM-spare fix in b68fddc is required.

2026-11-21 b68fddc on .63 (09, OTGW-field-data/bench-63/2026-11-21_privacy-b68fddc): privacy PASS (snapshot 214/214 with hostname and lat/lon at 0.1 degree, ETH* masked, IPv4/MAC/known SSID/otgw1234 0 in debug/events/otframes); PSRAM PASS (45 send slots planned = allocated, psram_free 143,716, conn_psram 105,204, hd_min_free_heap 20,676 flat, evicted 0, dropped 0, 65 records 0 gaps, 0 lost; sent 63 = connects 64 - 1, failed 0, last 200). NOT verified on the bench: the bounded eviction during an upload outage (step 5): /telemetry.cfg is read at boot only and a reboot empties the RAM queue, so only a router firewall rule could test it (needs Robert); covered only by the host test tests/test_remote_telemetry_queue_evict.py. OPEN, blocker for Monday's push (coordinator), not for the soak: internal maxblk 14,324 flat (dev ea0f5ea idle 26,612; 5b2d64b sample 21,492, but a different sequence without reboot): below 16,000 restEffectiveInflightCap() (restAPI.ino:81) gives REST cap 1, so the web UI with 2 calls in flight gets 503s. A/B on 5b2d64b with the same boot sequence requested from 09. Meanwhile: WiFi.SSID() (String, internal heap, every 10 s) replaced by esp_wifi_sta_get_ap_info() in the working tree, not yet committed.

2026-11-21 maxblock hypotheses (not proven, A/B on .63 after the beta.410 release, ~16:00): H1 boot sequence (5b2d64b was measured without a reboot, b68fddc after a reboot with recording + opt-in ON). H2 the periodic WiFi.SSID() String (since f1f9bf5): removed in 464a1885e (beta.421, committed, not built). H3 connection churn: remoteTelemetryUpload() opens a new TLS connection per record (local RemoteTelemetryTls, connects 64 for 63 sent), so lwIP/esp-tls blocks on the internal heap every few seconds; this was already true in 5b2d64b, so H3 only explains a difference if the A/B shows it; connection reuse (keep-alive is already sent in the request header) would be a design change for a follow-up, not before the soak.

2026-11-21 A/B (09, OTGW-field-data/bench-63/2026-11-21_ab-5b2d64b-bootseq): 5b2d64b with the SAME boot sequence as b68fddc (recording on, opt-in ON, reboot, one info poller every 10 s, 58 samples): internal maxblk 17,396 flat, hd_min_free_heap 24,280, freeheap 30,208-33,592. So H1 (boot with recording resumed in setup) explains most of the drop: 5b2d64b runtime-start 21,492-23,540 -> boot-start 17,396. b68fddc 14,324 / hd_min 20,676 was measured with two pollers, so the remaining ~3 KB is not yet attributable (pollers, or f1f9bf5..b68fddc: SSID String now removed in 464a1885e, mutex in EvMqttPub, 45-slot queue keeping records busy). Next after the beta.410 release: build 464a1885e, same sequence, ONE poller. Candidate fix for H1 if needed: resume the boot recording from the loop a few seconds after setup instead of inside setup(), measured as its own A/B. Push gate (coordinator): maxblk >= 16,000 with opt-in ON so the REST cap stays 2.

2026-11-21 464a188 (beta.421) on .63 PASS (09, OTGW-field-data/bench-63/2026-11-21_ab-464a188-bootseq): same boot sequence as the 5b2d64b A/B (recording on, opt-in ON, reboot, one info poller every 10 s, 61 samples): internal maxblk 21,492 in 59 samples, min 19,444 (gate >= 16,000 PASS, REST cap stays 2); hd_min_free_heap 23,284; freeheap 30,140-33,528. Side by side: 5b2d64b 17,396 / 24,280; b68fddc 14,324 / 20,676 (extra poller); 464a188 21,492 / 23,284. Health: 45 slots planned = allocated, evicted 0, dropped 0, sent 57, failed 0, last 200, conn_psram 105,252. Privacy: 59 records, 0 gaps, snapshot end 214 = 214 fields with hostname + lat/lon at 0.1 degree, ETH* masked, IPv4/MAC/SSID/otgw1234 0. Reading (not proven separately): removing the periodic WiFi.SSID() String closed the extra drop; the boot-sequence variant a704f3f7a (lane-5e-trim-defer) is not needed. 464a188 = soak image for Sun 09:00. First upload of this image: 2026-11-21 14:26:46 UTC = cutoff for Robert's PocketBase cleanup B.

2026-11-21 PocketBase cleanup B done (Robert in chat: 'Token staat er', 'mag je verder opruimen naar eigen inzicht', 'als we de release doen dan wil ik dat er geen testdata in staat, maar alleen echte data'). Device otgw-ac276ece45d8 (.63, the only device record). Exported first: OTGW-field-data/pocketbase-cleanup-2026-11-21/batches-to-delete.json (1,711 records, all with payload, created 2026-11-19 19:58:05Z .. 2026-11-21 13:04:07Z, sha256 in SHA256SUMS.txt), script OTGW-field-data/_pocketbase_tools/pb_cleanup.py. Deleted exactly those 1,711: device batches 1,957 -> 253; filter (created < 2026-11-21 14:26:46 UTC) now matches 0. Left: 253 soak batches of 464a188 (+ growing); TODO before the release: delete the soak batches and the test device record too, so only real data remains.

2026-11-21: deferred to 2026-11-25 (token budget, Robert via coordinator). Commits stay as they are, no builds, no new work until then. The .63 25 h soak of 464a188 runs unattended; 09 reads only the end result.

2026-11-22 (otgw-poc-dev): CONFLICT to settle by Robert, not changed here: AC #9 says the hostname goes along on purpose (Robert C, 2026-11-21), but Robert's later message of 2026-11-21 asks for no personal data at all: 'geen persoonlijke data in pocketbase, dus IP, Mac, SSID, BSSID, Name, Email. Niks van dat alles. Alleen locatie'. The PoC lane (TASK-3010, TASK-3030) reads 'Name' as the gateway hostname and scrubs it from every record. AC #9 needs Robert's confirmation of which reading holds.

2026-11-22 hostname decision. Former AC #9 read: 'the gateway name (hostname) and the weather location rounded to 0.1 degree go along on purpose (Robert C, 2026-11-21)' (Robert's C note quoted as recorded in that AC; its own text is not in this task). Robert's later note, 2026-11-21: 'Ik wil echt strak aan geen persoonlijke data in pocketbase, dus IP, Mac, SSID, BSSID, Name, Email. Niks van dat alles. Alleen locatie zou ik graag wel krijgen. Anoniemiseer dit genoeg dat het geen precieze locatie is, zeg binnen 10km ofzo.' Question (coordinator, 2026-11-22): A) hostname stays out, B) hostname goes along. Robert's answer: 'A' (DM 1573975272397733991, 3.5 min after the question). That 'A' carries no reference; it is the coordinator's reading that it answers this question, the only open one at that time. Result: the hostname stays out; AC #9 removed and replaced by the AC above (the numbers after it shifted by one).

2026-12-05 08:5x otgw-docs: milestone set to 2.0.0 (was none or 2.1.0). Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that remote telemetry is IN 2.0.0.

2026-12-24 otgw-docs: state from To Do to In Progress, the code is in the public betas. AC4 is met: tests/webui/remote-telemetry-optin.test.mjs, 17 of 17 on eab86695c (RC2), runs the real badge function: green when connected, yellow while it waits and still records, red otherwise, hidden without opt-in or without PSRAM; it uses the health poll. Screenshots of the three states belong to AC8 and are not there.

AC5 is met: on the collection server itself, 2026-11-18 (notes of TASK-1938): a batch with an old date was deleted by the retention job, 3 before and 2 after, and the log shows the hourly run with a cutoff of exactly 30 days. The oldest record of today was not read.

AC7 is met: ADR-218, ADR-263 (partly supersedes ADR-053) and ADR-302 (consent with a version, 30 days) are Accepted.

Open. AC1, AC3, AC6 and AC9 no longer match later decisions of Robert; new texts are proposed to the coordinator. AC2: the questions are tested, but with SAT chosen the SAT setup comes after the telemetry step, so "the last question" does not hold there (v2.js, finish-tel). AC3 also needs a bench run: a settings reset and a filesystem flash, then the choice read back. AC6 needs a run on a unit with telemetry off: no connection. AC8 needs the pictures. AC10: a real download holds no IP address, MAC, Wi-Fi name, hostname or e-mail address (ledgers 2.0.0-beta.508 and 2.0.0-beta.574+46af8c8); passwords and tokens were not searched there.

2026-12-24 otgw-docs: AC1, AC2, AC3 and AC6 have a new text, because later decisions and the present screens differ from the old one. Robert, interactive in the coordinator session, read back 14:24 on 2026-12-24: "Ja, tekst bijwerken (Recommended)". Nothing is ticked by this.

AC9 lapses: Robert, interactive in the coordinator session, read back 14:24 on 2026-12-24: "Ja, laten vervallen (Recommended)". The PoC data is kept; records are deleted 30 days after they arrive. Risk that stays: nobody checked on the server that the records of November are gone.

Old text of AC1: Onboarding has a remote telemetry opt-in question, default off; enabling needs an explicit user action; text: what it is, stored in the Netherlands, 30-day retention, no personal data, firmware improvement and validation, encrypted to the maker's NAS

Old text of AC2: No stored answer: the question is asked on its own (also on an already onboarded device); with a stored answer it is the last onboarding question

Old text of AC3: Settings > General has the same switch; the value is stored and survives a reboot, a settings reset and a filesystem flash (where it lives is decided in the plan, e.g. NVS like the enrollment secret)

Old text of AC6: Telemetry off = no connection, no enrollment, no capture cost; PSRAM-only (no PSRAM: the switch is shown disabled with a reason)

Waiver AC9 (Robert, interactive 14:24): "Ja, laten vervallen (Recommended)" for "Release prep: the PoC and bench data in PocketBase is wiped before the release (Robert 2026-11-21: only real data at release; Robert 'B' 2026-11-22, DM 1573973554545037363: the .63/464a188 records with MAC and hostname stay until this wipe): every batch and device record from before the release cutoff, incl. the .63 bench device, deleted by Robert (admin); afterwards a check over all remaining records (device uid, label and decoded batch payloads) shows 0 hits for any MAC12 (both cases, with and without colons), the old otgw-<MAC12> uid form and any known bench hostname"

Correction, 2026-12-24 15:31 otgw-docs: AC4 is open again. I ticked it this afternoon on remote-telemetry-optin.test.mjs, which checks the class of the badge and not its colour. The picture shows that "Telemetry offline" is grey, not red. It is grey since aae28b8f6 (2026-11-27), on advice of the UX review: telemetry is optional, so offline is no alarm. No words of Robert about this colour were found. A new text (offline = grey) is proposed to him. Online = green and paused = yellow are right.

AC8, the pictures: the question and the three badge states with the settings switch, made with the real page of RC2 in headless Chrome, a stand-in gateway and made-up data, no page errors: OTGW-field-data/_comms/evidence-20261224/2937_question.png, 2937_green.png, 2937_yellow.png and 2937_red.png (the last one is the offline state, drawn grey). AC8 stays open for the bench run on a unit with PSRAM.

AC4 has a new text and is met. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24: "Ja, grijs (Recommended)". Old text: A status badge shows the telemetry mode: online = green, paused = yellow, offline = red, fed by /api/v2/health remote_telemetry. Evidence: tests/webui/remote-telemetry-optin.test.mjs, 17 of 17 on eab86695c (RC2), for the three states and the health poll; the colours on the real page of RC2 with a simulated gateway: OTGW-field-data/_comms/evidence-20261224/2937_green.png (online), 2937_yellow.png (paused) and 2937_red.png (offline, drawn grey). Not seen on a real gateway; that is part of AC8.

Bench 2026-12-24, otgw-bench-63, unit .63 (Classic, PSRAM), 2.0.0-beta.855+3ede088:
AC3, stored choice: PASS. optin, consent version, time of consent and telemetry ID stayed the same after an ordinary restart, after the file system was written over USB (unit then on default settings, NVS not touched) and after settings.ini was put back. The image was the 855 file system plus a settings.ini that only switches MQTT off, so that the unit did not look for the default broker.
AC10, passwords and tokens only, in a local recording: PASS. 0 hits for the real MQTT password, a made-up web password and a made-up token in the webhook address; control words were found.
Limits of AC10: no new MQTT connection was made during the recording, so that path is not tested. A local recording is not the upload itself; the upload is not tested. IP address, MAC, Wi-Fi name, hostname and e-mail address were not searched in this run.
AC6 and TASK-3341 AC8: not run, wait for Robert's answer about sending a made-up place to the server.

Bench 2026-12-24 20:08-20:15, otgw-bench-63, unit .63, 2.0.0-beta.855+3ede088, PASS: remote telemetry off for 4 min 52 s. In 276 s of it no counter changed (connections, failed connections, uploads), nothing was captured, and 1194 telnet lines held none about telemetry traffic, also after a made-up place was stored. After switching on again, 6 uploads got HTTP 200 and the counter of refused places stayed 0. The unit counts a place as received only when the server's reply holds it. The real place was put back; settings, settings.ini and telemetry ID equal, telemetry on.
Limits: the record on the server itself was not read. No new enrolment and no board without PSRAM in this run.

Judgement of otgw-bench-63 on AC6: the part with telemetry off is proven on a unit; the disabled switch on a board without PSRAM was not checked here. This replaces "AC6 not run" in the note above. Permission for a made-up place: Robert, interactive 20:06, 2026-12-24: "Ja, verzonnen plaats (Recommended)".

2026-12-25 otgw-docs, evidence opened and read back. #3, the switch: tests/webui/remote-telemetry-optin.test.mjs ("the switch lives in its own card in System") and remote-telemetry-ui.test.mjs, 17 of 17 and 11 of 11 in the full test run on 240132f1c, the code of 2.0.0-beta.883 (OTGW-field-data/_evidence/cand-883/result.txt). #3, stored: build ledger 2.0.0-beta.855+3ede088, line of 2026-12-24 19:48, PASS on an Original OTGW with S3 module. The choice, the consent version, the time of consent and the telemetry ID stayed the same after a restart, after the file system was written over USB, and while the unit ran on its default settings, which is what a settings reset gives. The firmware has no other action that resets the settings: only the WiFi settings can be reset (networkStuff.ino:511).
<!-- SECTION:NOTES:END -->
