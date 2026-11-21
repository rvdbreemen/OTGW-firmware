---
id: TASK-2937
title: >-
  Remote telemetry as a product feature: opt-in in onboarding and settings,
  status badge, privacy-safe stream (2.1.0)
status: To Do
assignee: []
created_date: '2026-11-20T00:33:00Z'
updated_date: '2026-11-21T12:26:00Z'
labels:
  - telemetry
  - privacy
  - webui
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1061000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-20: build remote telemetry into the firmware for real, after the TASK-2901 PoC (proof: poc.31 on .63, byte-identical, report OTGW-field-data/bench-63/2026-11-20_poc.31_remote-telemetry/report.html). Onboarding asks for opt-in, default OFF: the user must really opt in. The question explains in short what remote telemetry is: stored locally in the Netherlands for debugging; deleted after 30 days (retention policy); no personal information; meant to improve and validate the firmware; sent encrypted to the NAS of the firmware's maker. The setting is also in Settings under General, is stored and survives a reset. Without a stored answer the question is asked on its own; otherwise it is always the last onboarding question. A badge shows the telemetry mode: online green, paused yellow, offline red. Precondition found 2026-11-20 in the poc.31 stream: it does carry personal data today (weather lat/lon, hostname, MAC-derived device id, local IPs, indoor behaviour), so the privacy sentence is not true yet; the stream must be cleaned first, or the wording changed (Robert decides). Builds on TASK-1473, 2903-2907, ADR-218 (Proposed), ADR-213/214; ADR-053 (static buffers) needs a superseding ADR for the PSRAM buffers.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Onboarding has a remote telemetry opt-in question, default off; enabling needs an explicit user action; text: what it is, stored in the Netherlands, 30-day retention, no personal data, firmware improvement and validation, encrypted to the maker's NAS
- [ ] #2 No stored answer: the question is asked on its own (also on an already onboarded device); with a stored answer it is the last onboarding question
- [ ] #3 Settings > General has the same switch; the value is stored and survives a reboot, a settings reset and a filesystem flash (where it lives is decided in the plan, e.g. NVS like the enrollment secret)
- [ ] #4 A status badge shows the telemetry mode: online = green, paused = yellow, offline = red, fed by /api/v2/health remote_telemetry
- [ ] #5 Server side: 30-day retention verified on the PocketBase collection (TASK-2903), not only configured
- [ ] #6 Telemetry off = no connection, no enrollment, no capture cost; PSRAM-only (no PSRAM: the switch is shown disabled with a reason)
- [ ] #7 ADRs: ADR-218 accepted or superseded for the product, a superseding ADR for ADR-053 (PSRAM buffers), the consent/retention contract written down
- [ ] #8 Evidence: web UI screenshots of the onboarding question, the settings switch and the three badge states; bench run on a PSRAM unit
- [ ] #9 The stream carries no passwords, tokens, IP addresses or WiFi SSID; the gateway name (hostname) and the weather location rounded to 0.1 degree go along on purpose (Robert C, 2026-11-21); checked on a real download from a unit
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
<!-- SECTION:NOTES:END -->
