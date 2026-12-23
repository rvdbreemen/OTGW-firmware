---
id: TASK-3725
title: The WiFi radio stays on after the setup portal closes on a unit on the cable
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-23T07:20:30Z'
updated_date: '2026-12-23T15:30:12Z'
field_updated_at:
  content: '2026-12-23T15:30:12.779Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3688000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
switchToEthernet() switches WiFi off first; the next loopWifi() pass calls stopConfigPortal(), and WiFiManager then starts the access point again, waits 1000 ms and sets station mode (read, not run). A unit without stored WiFi takes this route at every start with a cable and then runs on the cable with the radio on. Source: OTGW-field-data/_comms/task-3723-no-mdns/switch-plan-v2.md unit B. It lands together with TASK-3711, which is in the same function. Robert approved the task and its gate on the first release candidate (DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real switchToEthernet() and loopWifiPortal() with a portal stub that behaves as the library: red on the old code (WiFi is not off at the end), green on the fix (off, and no wait)
- [ ] #2 Bench without a cable (bench-only image): after the switch the WiFi radio is stopped and the length of the longest loop pass is measured
- [ ] #3 A tester sees no WiFi network of the gateway while the unit runs on the cable
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Part B of _comms switch-plan-v2, in one commit with TASK-3711 because both change the end of the setup portal.
1. New closeWifiPortal() in networkStuff.ino: delete the portal object (that closes its web server and DNS server) and free the scan results. It does not touch the radio and does not wait.
2. wifiRadioOff() closes an open portal first, then ends mDNS, then switches WiFi off. switchToEthernet() calls it already. The branch in loopWifiPortal() that called stopConfigPortal() after the switch goes: it switched the access point on again, waited 1 s and left WiFi on.
3. Telnet key r does nothing on the cable: it could open WiFi or the portal next to the cable.
Affected callers (scripts/graph.py affected): loopWifiPortal() is called only by loopWifi(), wifiRadioOff() only by switchToEthernet(), the telnet key by handleDebugChar().
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23, otgw-dev, host test on the real switchToEthernet(), loopWifiPortal(), startWiFi() and loopWifi() with a portal model written from WiFiManager 2.0.17 (WiFiManager.cpp:697-1012), tests/test_net_switch_model.py, class SetupPortalAndTheCable.
AC1: RED on beta.753 (fadc0de8b): 60 s after the cable came in while the portal was open the radio is on, and the loop waited. GREEN on the fix: radio off, portal gone, no wait, also after a second outage.
FOUND, NOT CHANGED: GET /api/v2/network/scan (restAPI.ino, scanNetworks) switches the station on, also on the cable, and nothing switches it off again. The WiFi page of the web interface uses it. Needs its own task.
NOT TESTED: a real cable. AC2 needs a bench image, AC3 a tester.

2026-12-23, otgw-dev: in build beta.767+6b74042 (commit 6b7404298): build SUCCESS, evaluate.py --quick 120 checks, 0 failed, 0 warnings. The area tests of set 1 ran on this source (rc1_test.log, 45 files): all green after two repairs in tests only. OPEN: AC2, the radio is now stopped and the WiFi mode stays on station (TASK-3718), so the text "the WiFi mode is off" no longer fits; the coordinator asks Robert about a new text and the AC stays open until then. OPEN: AC3, a tester on a cable.

2026-12-23: text of AC2 changed, only the words "the WiFi mode is off" into "the WiFi radio is stopped". Robert approved it, interactive 11:35, relayed by the coordinator: his choice "Ja, tekst aanpassen (Recommended)". Reason: since TASK-3718 the switch stops the radio and the WiFi mode stays on station. AC1 and AC3 did not change. Not ticked: the bench-tester measures it on bench build 802.

2026-12-23 (bench-tester): AC2 not measured. The keys in bench build 802 call wifiRadioOff() directly, not switchToEthernet(), and do not measure the longest loop pass.

2026-12-23, otgw-heap, audit finding tasks-stacks-9: the async_udp task of the setup portal DNS server stays alive when the unit goes on without a restart, 4224 B internal heap until the next restart. AsyncUDP never stops that task (the stop function is commented out in the library). First confirm on a cabled unit without stored WiFi that the task is still there after the switch. Not part of the present acceptance criteria. Source: memory audit of build 767, OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Calculated, not measured.
<!-- SECTION:NOTES:END -->
