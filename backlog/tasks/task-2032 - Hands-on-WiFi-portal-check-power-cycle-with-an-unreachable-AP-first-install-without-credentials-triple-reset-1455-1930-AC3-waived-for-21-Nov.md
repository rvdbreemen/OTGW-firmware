---
id: TASK-2032
title: >-
  Hands-on WiFi portal check: power cycle with an unreachable AP, first install
  without credentials, triple reset (1455/1930 AC3, waived for 21 Nov)
status: To Do
assignee: []
created_date: '2026-11-18T15:40:00Z'
updated_date: '2026-12-24T01:23:54Z'
field_updated_at:
  content: '2026-12-24T01:23:54.612Z'
labels:
  - needs-maintainer-ok
  - wifi
  - bench
milestone: 2.0.0
dependencies:
  - TASK-1455
  - TASK-1930
priority: low
ordinal: 1043000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-1455 AC3 and TASK-1930 AC3, waived by Robert for the 21 Nov stable only ("B", Discord DM 1572636126211080274). Not bench-testable by the bench-tester: a USB reset reports ESP_RST_USB and no USB route presses the reset button (TASK-1930), and a REST /ReBoot inside a WiFi outage cannot be placed (TASK-1455). Robert's own hands-on session, about 10 minutes, on a Classic with an S3 Mini.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A power cycle with the saved AP unreachable starts the fallback access point, not the setup portal; the saved WiFi settings stay.
- [ ] #2 A first install without saved credentials opens the config portal (TASK-1455 AC3)
- [ ] #3 Three reset-button presses or plug pulls, each within 10 s of boot, open the config portal; a single power cut does not (TASK-1930 AC3, ADR-238)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-docs: milestone 2.1.0 to 2.0.0. Robert answered "A" (DM 1584865538147090517, 2026-12-22 09:29:49 UTC, reply to 1584865090946211951) on the advice to move TASK-2032, TASK-3379 and TASK-3420. Stays To Do until no task is In Progress.

2026-12-22 otgw-docs, steps for Robert (about 10 minutes). Classic with S3 Mini on the current public beta, WiFi saved and working. Power it from one source and note what you see per step. Read from code on origin/dev 9ff40aad4 (networkStuff.ino:436-466), not run.

Step 1 (AC1): switch the router or access point off, then cut the power of the gateway once and restore it. Wait 2 minutes. Expected now: NO setup portal; the gateway opens its fallback access point (name starts with OTGW, password otgw1234, page http://the default portal address/). This also covers the single power cut of AC3: the WiFi settings must still be there. Switch the router on again and check that the gateway comes back.

Step 2 (AC3): reset 3 times in a row (reset button or pull the plug), each within 10 seconds of the board coming back up. Expected: the WiFi settings are cleared and the setup portal opens.

Step 3 (AC2): without entering anything, pull the plug, wait 10 seconds, power up. Expected: the setup portal opens again (no saved credentials). This is the same code path as a first install; a real first install would need a full flash erase, which also wipes all settings. Then enter the WiFi details in the portal.

AC1 as written says a power cycle with the saved AP unreachable opens the config portal. Since TASK-3618 (Robert, 2026-12-20) a saved network never opens the portal at boot; the fallback access point is the designed behaviour. The AC text needs Robert's decision before it can be ticked.

2026-12-22 otgw-docs, correction of the steps (coordinator): before step 1, save the settings (Settings page), because step 2 clears the WiFi settings. Step 1 must take away only the gateway's WiFi, not the router: first connect the unit to a guest network or a second access point that can be switched off on its own, and switch that one off.

2026-12-24: AC1 follows TASK-3618. Robert, interactive in the otgw-docs session, answer read 02:18 on 2026-12-24: "Ja, tekst volgen (Recommended)". Old text of AC1: A power cycle with the saved AP unreachable opens the WiFi config portal (TASK-1455 AC3)
<!-- SECTION:NOTES:END -->
