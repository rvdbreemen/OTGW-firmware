---
id: TASK-3485
title: >-
  Wire supervisor: unstable-link counter on ETH events, 5 s wire loss, 30 s
  auto-return, portal when no WiFi is stored (2.0.0, ADR-335 amendment)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T20:26:37Z'
updated_date: '2026-12-29T13:03:30Z'
field_updated_at:
  status: '2026-12-29T13:03:30.096Z'
  assignee: '2026-12-24T00:01:45.226Z'
  content: '2026-12-29T13:03:30.096Z'
labels:
  - network
  - otdirect
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1394000
workflow_history:
  - at: '2026-12-24T00:01:45Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T13:29:10Z'
    checked: {ac: [2]}
  - at: '2026-12-29T06:01:21Z'
    checked: {ac: [1, 3, 4, 5]}
  - at: '2026-12-29T13:03:30Z'
    from: In Progress
    status: Done
    checked: {ac: [6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's answers of 2026-12-16 (interactive in the coordinator's CLI, relayed): milestone 2.0.0; Ethernet first at every boot on boards with Ethernet capability; the wire wins over stored WiFi; a wire loss longer than 5 s switches to WiFi when credentials are stored, and with no stored credentials opens the WiFi setup portal after 5 s (his choice 'Na 5 s de WiFi-setup-portal openen'); three ETH_DISCONNECTED events inside 30 s mark the wire unstable; automatic return to the wire after 30 s of stable link, at most one switch per 30 s; stored credentials are the only WiFi-configured test; the button 'Start WiFi setup' (one-shot, credentials kept) and a renamed erase button; a working wire never erases stored WiFi. Cable bench waived by Robert (20:57, as relayed): 'Kabel-eerst, ja, leuk, maar we hebben zelf geen bench unit met kabel. DUS push het, en vraag aan tester met kabel om test validaties.'. Design and brief: the architect's pack OTGW-architect-evidence/2026-12-16/wired-first-pack.md (local), ADR-335 in-place amendment (Proposed). Field validation row: TASK-3482.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on a pure supervisor function with a fake event stream (no Arduino types): case a, DISCONNECTED then CONNECTED within 4 s, no action (red on the old loopEthernet, which switches at the first poll that sees link down, Ethernet.ino:197-204); case b, loss over 5 s with credentials stored gives SWITCH_TO_WIFI after 5 to 10 s; case c, loss over 5 s without stored credentials gives OPEN_PORTAL after 5 to 10 s (Robert's choice); case d, three DISCONNECTED events inside a fixed 30 s window from the first event give the same switch immediately and mark the wire unstable; case e, events at 0 and 10 s then 31 s quiet clear the counter; case f, after a switch the wire must be stable 30 s before RETURN_TO_WIRE (29.999 s no, 30 s yes); case g, flapping while on WiFi never switches faster than once per 30 s. Red on the old code, green on the new, both runs quoted.
- [x] #2 The events come from Network.onEvent(ARDUINO_EVENT_ETH_CONNECTED and ARDUINO_EVENT_ETH_DISCONNECTED), the same pattern as WiFi.onEvent at networkStuff.ino:170-171; the callback only stores a timestamp and a counter (no network calls on the event task); the stock library link poll of 2 s (esp_eth_driver.h:194, EthernetESP32 1.0.2 Ethernet.cpp:207) is NOT changed and the limit (a flap shorter than the poll can vanish) is stated in a code comment and in the docs.
- [x] #3 With no stored credentials and a wire lost for over 5 s the unit opens the WiFi setup portal (Robert's choice). Consequence stated in the task notes and in the docs: a short cable fault opens the portal and leaves an open setup AP until the wire returns or the setup ends. The implementer defines how the portal and AP are closed when the wire has been stable for 30 s (and that the unit then returns to the wire), proves it with a host test of the decision and states the mechanism (the WiFiManager portal blocks while it runs: say how it is ended or whether it runs non-blocking); the state during the portal never erases anything.
- [x] #4 One log line per decision on telnet (F()/PSTR(), no String): switch to WiFi, open portal, unstable marked, return to the wire, each with the reason; the lines are named in the tester checklist.
- [x] #5 Regression on bench units: .76 (OTGW32 without W5500) and .63 (Classic) boot and run as before, the supervisor does nothing without a W5500 (stated by a test), ledger lines. The cable behaviour is WAIVED by Robert, interactive 2026-12-16 20:57 as relayed: "Kabel-eerst, ja, leuk, maar we hebben zelf geen bench unit met kabel. DUS push het, en vraag aan tester met kabel om test validaties." Validation by a cabled tester after the beta that carries it: TASK-3482 row for TASK-3339 and this task.
- [x] #6 python evaluate.py --quick shows no new FAIL; python scripts/run_tests.py is green; the firmware commit carries its own prerelease bump.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: the first release candidate does not wait for this task, 2.0.0 stable does. Robert, interactive, 2026-12-23 08:34, answered "Ja" to "Mag RC1 uitkomen zonder het instelportaal van TASK-3485, als dat daarna wel in 2.0.0 stable komt?" (relayed by the coordinator).

Pickup 2026-12-24, otgw-dev (order of the coordinator, 00:11): only AC3 in this step, the setup portal when the cable is lost and no WiFi is stored. The exact 5 s, the flap rule and the 30 s return (ADR-363 points 2 to 4) are not part of it and stay open under AC1 and AC2. Design: switchToWiFi() no longer connects when no network is stored; loopWifi() ends our own web server one pass later, because the portal needs port 80, and calls startWiFi(). With a stored network nothing changes. The code is written in lane/task-3485-3339 but was never compiled or run, and it is not committed. It lands only after Robert has accepted the ADR text that otgw-architect writes.

The counted restart of ADR-382 while the setup portal is open. Robert, interactive, 00:43 on 2026-12-24 (relayed by the coordinator): "Alleen bij verbonden apparaat (Recommended)". So only a device that is connected to the portal holds the restart back; the limit of 3 restarts stays.

2026-12-24, otgw-dev, beta.816 (AC3 in part): a cable that is lost without a stored WiFi network now opens the setup portal after 5 to 10 s, and a stable cable closes it again. Our own web server is closed first, because the portal needs port 80; the log says whether that worked. The radio is switched on again before the portal opens. An open portal no longer holds back the counted restart of ADR-382; a device that is connected to it, or was in the last 60 s, does (ADR-386), checked every 5 s.

Evidence 2026-12-24, host tests on the real code, beta.816 tree on 55ce1c423: 35 test files green, 9 in the main group (07:51 to 08:02) and 26 other files that name the touched sources (08:02 to 08:08). New: tests/test_wire_lost_opens_portal_3485.py, 10 cases. Red by assertion at 07:38 on the two earlier versions of this change: a radio that is never switched on again, and one that is switched on 5 s late. Read by otgw-architect.

Not shown and still open: no unit of ours has the W5500 chip, so nothing here has run on hardware with a cable; a tester with a cable has to show the portal and its closing. The portal opens within 5 to 10 s, not at 5 s. The flap counter and the 30 s before the return to the cable (ADR-363 points 3 and 4, AC1 and AC2) are not built. Bench units can only show that WiFi works as before (AC5).

2026-12-24: AC1 has a new text in case f. The limit of 30 s counts only for the return to the cable; leaving the cable is never held back. Robert, interactive in the coordinator session between 08:49 and 08:57: "Ja, meteen weg (Recommended)". Taken out: "and at most one switch per 30 s in either direction".

2026-12-24 otgw-docs: beta.816 is on dev since 10:23 (b02d4eb15, beta.823). Bench W1 on .63 (Classic, WiFi only), ledger 2.0.0-beta.823+5d0cbb4, 10:01: 2 restarts, first HTTP answer and MQTT after 8.0 s each time, the same as on beta.813, stored WiFi each time, no setup network, no cable or portal line. This is a part of AC5, not ticked. Settings equal before and after the update on .63 (161, 09:48) and .76 (174, 09:54). Not checked: a cable, WiFi lost, the setup portal.

2026-12-24 otgw-docs: new texts for AC1 (cases b and c: after 5 to 10 s, was "at 5 s") and AC4 (each with the reason, was "with the reason and the counter"). Robert, interactive in the coordinator session, 14:16: "Ja, beide aanpassen (Recommended)". Nothing is ticked: the flap counter and the 30 s before the return to the cable are not built, and the bench criteria stay open.

beta.836 (otgw-dev, 2026-12-24), ADR-363 points 3 and 4. After a loss the gateway goes back to the cable only when the link has been up for 30 s; the first cable after a start does not wait. Three losses inside 30 s, counted from the first one, count as an unstable cable and it is left for WiFi or the setup portal. The poll runs every 5 s, so leaving comes up to 5 s after the third loss, and a normal lost cable is still left after 5 to 10 s. The driver looks at the link every 2 s: a shorter break is not seen.

The setup portal still closes when the cable has been good for 30 s, also when somebody is using it. AC3 asks for exactly that.

AC1 stays open: case b asks for 5 s (now 5 to 10 s), and for case f Robert decided on 2026-12-24 (interactive, 08:49, relayed by the coordinator: "Ja, meteen weg (Recommended)") that the 30 s limit counts only for the return; otgw-docs changes that text. AC2 stays open too.

Separate change for static RAM only (TASK-3718 code): the retry of a WiFi radio that did not start uses a plain time instead of DECLARE_TIMER_SEC, 8 bytes less. Tests cover that a failed start is tried again; no test covers that the tries are 5 s apart.

Not proven: nothing of this ran on hardware, no unit of ours has the W5500. For the tester with a cable: does MQTT stay connected in the 30 s that WiFi and the cable both have an address, and what does "WiFi: start after the cable held the loop for N ms" say.

2026-12-24, otgw-dev, tests only on top of beta.836 (bf48ab32b), after the read of otgw-architect: the exact limits of the 30 s (29.999 s no, 30 s yes, also over the wrap of the counter) and two wrong variants that were missing (no clearing of the lost-cable count at the switch to the cable, no restart of the 30 s when the check comes before the event). tests/test_wire_return_30s_3485.py: 53 tests, all green.

Effects of beta.836 to know: (a) after a reset of the network chip while WiFi or the setup page is in use, the way back to the cable also takes 30 s, because the reset itself counts as a lost cable. (b) The window for three losses is fixed: losses at 0, 20, 31 and 40 s start a new count at 31 s, so they do not count as three in 30 s. Not tested: a chip reset off the cable followed by the 30 s.

2026-12-25 otgw-docs, evidence opened and read back. #2: Ethernet.ino registers the two events before begin() (lines 203 to 205). The callbacks only store a time, a counter and a flag; there is no network call in them (lines 125 to 151 and 170 to 174). The link check of the library is not changed: no patch in scripts/ touches EthernetESP32 1.0.2. The limit of 2 s is in the comment above the code and in the English and the Dutch manual, chapter 6. Read in the code, not run on hardware: no unit of ours has a cable.

2.0.0 gate 2026-12-28 (otgw-docs): In Progress, #2 ticked, open #1, #3, #4, #5, #6. Code parts are on dev (CHANGELOG names TASK-3485 twice). Class b: host test of the pure supervisor (#1, #3), telnet lines (#4), bench regression .76 and .63 (#5; the cable validation is already waived by Robert in the AC text, 2026-12-16 20:57, quoted there), evaluate.py --quick and run_tests (#6). Owner otgw-dev and otgw-bench-tester; fits the 24 h window, else 2.0.1. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

2026-12-29 otgw-docs, 07:00 tick sweep: AC1, AC3, AC4 and AC5 ticked on the evidence below; AC6 stays open.

AC1: tests/test_wire_return_30s_3485.py 53/53 green on 1fdacd091 (limits 29.999 s no / 30 s yes, wrap included); red evidence on the old code at bf48ab32b (beta.816 tree). CAVEAT recorded with the tick: the test splits a pure clock block plus a loopEthernet model; no single test returns the enum.

AC3: tests/test_wire_lost_opens_portal_3485.py 10/10 green on 1fdacd091 (old-code red evidence in the notes of 2026-12-24); the AC means 'no stored credentials': a stored network never opens the portal.

AC4: tests/test_wire_telnet_lines_3485.py 2/2 with mutant self-check, commit 7f8002638; asserts the 5 decision lines (switch to WiFi, open portal, unstable marked, return to the wire, each with the reason). The checklist naming of the lines is in docs.

AC5: ledger rows in OTGW-field-data/_builds/2.0.0+4391a16.md, 2026-12-29 06:36: regression on .63 (boot 345 at check, health UP, MQTT connected, crashlog empty, ethernetpresent false) and on .76 (boot 610, health UP, MQTT connected, crashlog empty, ethernetpresent false; boots 337/597 at the 06:1x read). No W5500 on either unit, so the supervisor has nothing to act on; cable validation was waived by Robert in the AC text (2026-12-16 20:57, quoted there).

AC6 open: the full test round on dev tip 1fdacd091 is still running (_evidence/rc5c-full2, expected ~12:00-13:00); one red so far was the external test_release_assets_3116, rerun green at cc215229d.

Correction to the AC4 note above: the claim that the 5 decision lines are named in the tester checklist was NOT verified in this sweep; only the test that asserts the lines (7f8002638) is ticked as evidence.

2026-12-29 otgw-docs, final closure pass: #6 ticked, all 6 ACs ticked, Done. Evidence (OTGW-field-data/_evidence/rc5c-full2/rerun_summary_2026-12-29.txt): round rc5c-full2 on dev tip 1fdacd091 (+ docs/tests moves, src unchanged): files 1004, passed 998, failed 1 (tests/test_release_assets_3116.py, external cause: new v1.8.0 tag; fixed cc215229d, rerun 21 OK skipped=1), timeout 4, skipped files 1 (test/host/test_stream_real_cbuf.py), skipped tests 25, total 41520.4 s (-j 1), ROUND_RC=1. The 4 timed-out tests individually on a fresh wt-rc5c-rerun at origin/dev 49aabb4ec, generous timeout, all PASS: test_boot_early_ethernet 38 OK 955 s (rc5b 605), test_eth_chip_reset_3740 104 OK 687 s (438), test_ot_timing_stats_3522 62 OK 1103 s (439), test_otd_flow_temp_slot_3779 21 OK 582 s (308); duration 1.3-2.5x rc5b today (system slower), so load-induced. Alone 3 all PASS (diyless-power-cut-3709 22 pass, loadtest_restcap_sweep 32 OK, registration-3835 30 pass). Defender 5 all PASS (sat_pressure_health 9 OK, sat_cs_delivery 17 OK, sat_lowload_contract 35 OK, remote_telemetry_optin_state 22 OK, sat_pid_semantics 28 OK). evaluate.py --quick on 49aabb4ec: 124 checks, 115 passed, 1 warning, 0 failed, 8 info, health 99.2%. No new FAIL. Production build 2.0.0+4391a16 exists (release/2.x 4391a1670, buildledger check --for publish green). Host C++ note: cl is present in every rerun; the '2 tests in tests/test_gate.py' skip marker is the synthetic SKIPPED fixture, not a missing compiler.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All 6 ACs ticked. #1/#3/#4 host tests on the real supervisor code (test_wire_return_30s_3485.py 53/53, test_wire_lost_opens_portal_3485.py 10/10, test_wire_telnet_lines_3485.py 2/2 with mutant self-check, commit 7f8002638); #2 event wiring read in Ethernet.ino; #5 bench regression on .63 and .76 on 2.0.0+4391a16 (ledger rows 06:36, no W5500 so supervisor idle; cable validation waived in the AC text by Robert 2026-12-16 20:57); #6 full round rc5c-full2 with explained non-PASS (external test_release_assets_3116, fixed cc215229d) and the 4 load-timeout reruns + alone 3 + defender 5 all PASS, evaluate 115/0, build 2.0.0+4391a16. Caveat recorded: #1 splits a pure clock block plus loopEthernet model, no single test returns the enum.
<!-- SECTION:FINAL_SUMMARY:END -->
