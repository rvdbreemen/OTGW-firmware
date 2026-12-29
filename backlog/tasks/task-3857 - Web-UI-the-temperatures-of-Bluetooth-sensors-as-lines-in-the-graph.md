---
id: TASK-3857
title: 'Web UI: the temperatures of Bluetooth sensors as lines in the graph'
status: To Do
assignee: []
created_date: '2026-12-25T11:28:34Z'
updated_date: '2026-12-29T19:45:04Z'
field_updated_at:
  content: '2026-12-29T19:45:04.426Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
references:
  - TASK-3854
  - TASK-3855
  - TASK-2025
priority: high
ordinal: 3813000
workflow_history:
  - at: '2026-12-25T11:28:35Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The graph of the web page shows the temperatures of Dallas sensors, but not those of Bluetooth sensors. This task adds a line for each Bluetooth sensor.

Robert, interactive in the coordinator session, 2026-12-25 (asked 11:46, answered by 12:26): "Nu BLE-temperaturen", that is in 2.0.0, before RC3. Earlier that day, about 11:30: "Ook Dallas sensors en andere sensors uitlezen als die er zijn natuurlijk."

What there is today (code of dev 9ac8db879, read, not run):
- The gateway gives the list of sensors with their temperature in GET /api/v2/sat/ble/discovery. It knows at most 8 sensors (SAT_BLE_MAX_ROSTER).
- The page asks for that list when the sensor settings are open and to find new sensors. The values do not go to the graph.
- Bluetooth sensors need a board with PSRAM (TASK-2025).
- The history in the gateway holds no Bluetooth values. A line therefore starts when the page is opened; the store of TASK-3855 keeps it over a reload.

Made by otgw-webui; otgw-ux-designer advises on names, colours and the number of lines.

Limits: temperatures only. Humidity and battery are not part of this task. ADR-405 allows that the hardware address of a sensor is kept in the browser with its values.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Each Bluetooth sensor with a current temperature gets its own line in the graph, with the name that the user gave it; a page test is red on the old page and green on the new one
- [ ] #2 A sensor without a name gets a clear one that keeps two sensors apart
- [ ] #3 A sensor that is out of range leaves a gap: an old value is not drawn as current
- [ ] #4 With 8 Bluetooth sensors and several Dallas sensors the graph stays readable on a phone and on a desktop, in the light and the dark theme; otgw-ux-designer has looked at the screenshots
- [ ] #5 A line can be switched on and off like the other lines, and the CSV export has the same values
- [ ] #6 On a gateway without Bluetooth sensors, or on a board without PSRAM, there is no empty line and there are no extra requests
- [ ] #7 The page stays within the number of requests at the same time that the gateway allows, also in a hidden tab (TASK-3854)
- [ ] #8 The new texts are there in every language of the web page, and the manual names the lines
- [ ] #9 Shown on a real gateway with at least one Bluetooth sensor; the notes name the board and what was not tested
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 12:28, coordinator: implementer otgw-webui with otgw-ux-designer. Build number 907.

2026-12-25 14:11, Robert, interactive in the coordinator session: "Na RC3 (Recommended)". This replaces "Nu BLE-temperaturen" of the same day; the words "before RC3" in the description no longer hold. Reason (coordinator): it is more than lines. It needs its own panel, a view for the phone, a time axis and the export as PNG, and it comes after TASK-3854. The milestone stays 2.0.0. Build number 907 is not in use for it now.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
