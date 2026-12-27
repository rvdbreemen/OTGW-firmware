---
id: TASK-3908
title: >-
  Port of f0b898d65 (1.x, GitHub #715): read the PIC settings on request while a
  port 25238 client is connected
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-27T08:23:59Z'
updated_date: '2026-12-27T08:57:37Z'
field_updated_at:
  status: '2026-12-27T08:25:26.997Z'
  assignee: '2026-12-27T08:25:26.997Z'
  content: '2026-12-27T08:57:37.912Z'
labels:
  - firmware
  - github
milestone: 2.0.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/issues/715
priority: high
ordinal: 3864000
workflow_history:
  - at: '2026-12-27T08:24:05Z'
    status: To Do
  - at: '2026-12-27T08:25:26Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On 2.x the PIC page and GET /api/v2/pic/settings keep old or empty values as long as a client is connected to port 25238. TASK-3584 brought the pause of our own PR= queries to 2.x, but not the later correction on the 1.x line: commit f0b898d65 (TASK-3444). There a readout that somebody asks for does run, at most once per 5 minutes while a client is connected, because the open PIC page repeats the request every 3 seconds. The automatic queries stay paused. Only on the Original OTGW; an OTGW32 has no PIC.

The client then sees up to 15 PR: answers that it did not ask for. That is the price of the same choice on 1.x.

https://github.com/rvdbreemen/OTGW-firmware/issues/715

Robert, interactive in the coordinator session, 2026-12-27, 09:21: "Ja, overzetten in RC5 (Recommended)". The option said that the size was not estimated yet, and that it comes back to him when it turns out to be large. By otgw-dev-2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With a port 25238 client connected, opening the PIC page or GET /api/v2/pic/settings starts a readout of all 15 PIC settings, at most once per 5 minutes
- [ ] #2 Automatic readouts stay paused while a client is connected, as TASK-3584 made them, and without a client nothing changes
- [ ] #3 Host test on the real code, red on the old code and green on the fix
- [ ] #4 CHANGELOG, docs/api/README.md and docs/BREAKING_CHANGES.md say what a client on port 25238 can see
- [ ] #5 Static RAM stays within the limit, python evaluate.py --quick shows no new FAIL
- [ ] #6 Bench on an Original OTGW with an ESP32-S3 module and a client on port 25238: the values on the PIC page are refreshed, and a second request within 5 minutes sends no PR= queries
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
From otgw-dev-2, 2026-12-27: the return water poll (PR=D and PR=E every 60 s, only with sensor function R) is not paused for a client. That is the decision of Robert of 2026-12-19 in TASK-3584 ("9. Nee"), and this task does not change it. If the client was already connected before the first readout, a readout on request can be the moment at which the gateway learns that function, and then that poll starts.

From otgw-dev-2, 2026-12-27: commit 92501ebc6 (beta.1024), local, not on dev yet. tests/test_pic_settings_on_request.py, 09:33: green on the new code; red on the old code (0 of 15 queries with a client connected); red on the new code without the line in fwupgradedone(). 13 more affected test files green at 09:43. evaluate.py --quick: 0 failed. Open: the build and the bench.
<!-- SECTION:NOTES:END -->
