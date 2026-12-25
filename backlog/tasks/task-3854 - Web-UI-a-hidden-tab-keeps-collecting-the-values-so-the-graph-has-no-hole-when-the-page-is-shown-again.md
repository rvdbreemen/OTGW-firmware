---
id: TASK-3854
title: >-
  Web UI: a hidden tab keeps collecting the values, so the graph has no hole
  when the page is shown again
status: To Do
assignee: []
created_date: '2026-12-25T09:48:00Z'
updated_date: '2026-12-25T11:28:43Z'
field_updated_at:
  labels: '2026-12-25T10:21:47.638Z'
  content: '2026-12-25T11:28:43.419Z'
labels:
  - webui
  - sat
milestone: 2.0.0
dependencies: []
references:
  - TASK-3321
  - TASK-3277
priority: high
ordinal: 3810000
workflow_history:
  - at: '2026-12-25T09:48:02Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester reports it three times, on an Original OTGW with a LOLIN S3 Mini and a real gas boiler:
- 2.0.0-beta.629, 2026-12-18: seen by the tester in an export of the graph (#beta-testing, message 1585959636681625611).
- 2.0.0-beta.642, 2026-12-21: the SAT status values were missing in the graph for almost two hours. The history also had a gap of 11 minutes, shortly before that (#beta-testing, message 1584689171304546305).
- 2.0.0-beta.750, 2026-12-25: the web page missed the SAT values for about 35 minutes, with the graph page open. SAT kept running, Home Assistant had the values all the time, and there was no restart in 49 hours (#beta-testing, message 1585956809385058456).

Only the lines of the SAT target and the SAT room were missing. The other lines went on. The SAT lines came back without a reload of the page. After the page was loaded again, the hole of 21 December was filled from the history of the gateway.

The tester now runs 2.0.0-beta.861 and tests it there with a hidden and with a visible tab.

Request of the tester: load the history again when the page becomes visible again. Background: TASK-1741 (a hidden tab does not ask) and TASK-3321 (no old SAT values in the graph).

The cause is not proven. The notes say what the gateway did on 21 and 25 December and what the page does when its tab is hidden.

Order of Robert (2026-12-25 11:20, typed in the coordinator session, quoted as he typed it by speech; "SHT" is SAT): "Laat op de achtergrond, als een pagina hidden is, SHT toch de data ophalen, zodat het in de browser beschikbaar blijft. Het geldt voor andere waarden ook. Als de pagina's hidden zijn, zorg ervoor dat data wel opgehaald blijft worden. Zodat je wel op het moment dat je het weer zichtbaar maakt, de grafiek kan redrawen met alle data daarin. SHT houdt zelf geen, of de firmware houdt zelf geen historie bij. Dus dat is niet handig."

Addition of Robert, 2026-12-25 about 11:30, typed in the coordinator session: "Ook Dallas sensors en andere sensors uitlezen als die er zijn natuurlijk."

What to build: a hidden tab keeps asking for the values. When the tab is shown again, the graph is drawn with the whole period. When the browser stopped the page (sleep, a frozen tab), the history of the gateway fills the hole.

For the record: the firmware does keep a history for the graph, with the SAT target and the SAT room in it (ADR-193, ADR-245, ADR-256, ADR-291).

This replaces the "pause hidden" half of the choice of 2026-11-09 in TASK-1741 ("Spread + pause hidden"). The other half stays: the requests of the tabs are spread in time. The reason for that choice still counts: two open tabs gave about 16 refused requests (503) per minute.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A hidden tab keeps collecting the values that the graph and the pages show, on all views; a test with a hidden page is red on the old code and green on the new code
- [ ] #2 When the page becomes visible again, the graph is drawn again at once with the whole period, the SAT target and the SAT room included; shown by the test and by a screenshot of a real gateway
- [ ] #3 After sleep or a frozen tab the history of the gateway fills the hole, also in points that the page already has with empty SAT values, and values that the page does have are not overwritten; a test is red on the old code and green on the new code
- [ ] #4 Two open tabs, one hidden and one visible, give no visible "could not load" message; the refused requests (503) per minute are measured on a gateway before and after the change, and both numbers are in the notes
- [ ] #5 The tests of TASK-1741, TASK-3321 and TASK-3731 are green, or changed with the reason in the notes; the web UI tests and evaluate.py --quick show no new failure
- [ ] #6 Every sensor that is present is read in a hidden tab too: Dallas, Bluetooth, S0 and others; a sensor that is not there gives no extra requests
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, what the gateway did (measured by otgw-architect from the remote telemetry of the unit; the report stays local). In both periods the gateway kept running: SAT ticked every 30 seconds without a gap, there was no restart and the free memory was normal. In the gap of 25 December not one API request from a page reached the gateway, no refusal was seen, and the live link stayed connected. In the gap of 21 December no SAT request from a page was answered; whether requests were refused then is not known, because the debug text of beta.642 was not decoded.

2026-12-25, what the page does (read in the code; otgw-architect read beta.750, otgw-docs read v2.js on dev, not run). A hidden tab does not ask for health, SAT status and weather (fetchConn, fetchSatStatus, fetchWeather return on document.hidden). After 150 seconds without an answer the SAT lines get empty values (SAT_STALE_MS, satFresh). The live link goes on, so the page still records points, only without the SAT values (pushGraphSlot). When the tab is shown again, new SAT values come, but the hole stays: mergeGraphHistory skips a slot of the history of the gateway when the page already has a live point there, also when the SAT values of that point are empty. Only a full reload of the page fills it. TASK-3731 (beta.772) repairs the live link when the tab is shown again, not this.

Likely, NOT proven: the tab was hidden during the gaps. This fits the missing requests, but the telemetry does not show whether a tab is hidden, which browser it was, or whether the computer slept. The gap of 11 minutes in the history of 21 December is not explained by it. No repair and no release is decided.

2026-12-25, answer of the tester (#beta-testing, message 1585959636681625611): the page was most likely in a background tab each time. That fits the reading of the code above. It is what the tester remembers, not a measurement: the test with a hidden and a visible tab on beta.861 is still to come. For the request (from reading, not run): loading the history again is not enough by itself, because mergeGraphHistory skips the points that the page already has, also when their SAT values are empty. A repair must also let the history fill those empty SAT values. No repair and no release is decided.

2026-12-25 11:21, coordinator: put the order of Robert in this task, no maintainer approval needed any more, priority high. Milestone 2.0.0 is an assumption of the coordinator: Robert named no version. Implementer: otgw-webui.

Points for the implementer (otgw-docs, from reading, not run). (1) tests/webui/poll-spread-hidden.test.mjs demands today that a hidden tab asks nothing; that part must change with this order. (2) On hide the page also drops the values of the Dallas sensors and the weather (gDallas, dropWeatherOutside in the visibilitychange listener); with a tab that keeps asking, that reason is gone. (3) Browsers slow down the timers of a hidden tab, and can stop the page. How much differs per browser and is not checked here: the filling of the hole from the history stays needed. (4) mergeGraphHistory skips the points that the page already has, so loading the history again is not enough by itself. (5) loadGraphHistory does not load again within 10 minutes after a good load (GHIST_RELOAD_MS).

The history of the gateway does not hold the Dallas sensors or the hot water temperature. A hole in those lines after sleep or a frozen tab therefore cannot be filled from the gateway. TASK-3855 keeps the values that the page did receive, over a reload; it does not fill such a hole either.

2026-12-25 12:28: lines for the temperatures of Bluetooth sensors are a task of their own, TASK-3857.
<!-- SECTION:NOTES:END -->
