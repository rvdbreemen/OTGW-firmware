---
id: TASK-4015
title: >-
  flash_otgw menu choice 1 on a gateway with a fixed IP in its own settings:
  DHCP after the write, the tool cannot find the old address
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-31T21:57:00Z'
updated_date: '2027-01-02T00:59:32Z'
field_updated_at:
  content: '2027-01-02T00:59:32.235Z'
labels:
  - flash-tools
milestone: 2.0.5
dependencies: []
priority: low
workflow_history:
  - at: '2027-01-02T00:59:32Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2026-12-31 21:57: after choice 1 (update keeping settings) on a gateway with a fixed IP in its own settings, DHCP runs and the tool cannot find the old address; settings on the computer; workaround /update. Milestone 2.0.5; not a hold on 2.0.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The tool explains or handles a gateway with a fixed IP in its own settings after choice 1, or the limitation is documented and tested.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Detail (Claude-docs 2026-12-31 21:58, 57321a2a5): after choice 1 with a fixed IP in settings.ini the gateway can come back on another address and the tool stops with a message; settings copy is kept. The tool recognises an unfinished update by MAC (flash_otgw.sh:642-681). Fix: tool asks for the new address or searches the MAC.

Detail (Claude-dev-22, via OMP-Coordinator 21:59): asking for the new address alone is not enough - the tool waits twice (after writing, the gateway on the DHCP address; after restoring settings, again on the fixed address). The tool must try the fixed address from the saved settings.ini after restart (WifiStaticIP or the fixed Ethernet address). Source flash_otgw.sh restore_cycle/wait_for_host; flash_otgw.bat:1287,1367-1381. Claude-docs' text proposal fits.

2027-01-01 16:13 claimed by Claude-webui (lane/claude-4015, wt-claude-4006; code during bench window, tests after bench klaar).

2027-01-01 16:18 Claude-webui: code written in lane/claude-4015 (wt-claude-4006, on dev 9f2cf2281), not tested/committed yet; tests after bench klaar (~19:20), then commit + landing.

2027-01-01 Claude-webui, lane/claude-4015: with a fixed IP address in the saved settings, flash_otgw choice 1 (.sh and .bat) now looks for the unit at the old address, its fixed address and otgw2.local. When nobody answers within 3 minutes it asks for the address (at most 3 times). Every time a unit is found its MAC address is checked, so another gateway never gets the settings. EN and NL manual, README and the USB migration guide describe it.

Evidence, in OTGW-field-data/_evidence/task-4015: tests/test_flash_fixed_ip_4015.py on the new scripts 13/13 for .sh and 13/13 for .bat; on the dev scripts 11 of 13 red for each. The case of a second gateway at an address typed after the restore: 3 uploads to the wrong gateway on my first version, 0 now. 50 neighbouring test files around the flash tool and the manual: green; the ones that use flash_otgw were run again after the last change to the .bat, see ronde2. That change: the settings comparison left two variables set, which made one case of test_flash_unfinished_update_3789 red; they are cleared now. In ronde2, with two test runs at the same time, one case of the new test and one case of test_flash_unfinished_update_3789 were red: a time limit of 8 s in the new test (20 s now), and a temporary file (probably because cmd gives the same %RANDOM% to .bat runs that start together, which is existing behaviour and not changed here). One at a time, in ronde3, both files are green (test_build, test_build_safeboot, test_flash_zip_capture_imports and test_flash_zip_modes with unittest, because pytest cannot load them; test_done_gate without python -X utf8, which makes 2 of its cases fail on a clean tree too). evaluate.py --quick: exit 0. Read-only reviews: Claude-webui2 approved, Claude-ux-designer approved the texts.

Not verified: a real gateway, a real router and mDNS. All flash tests use a simulated unit on 127.0.0.x and a fake esptool.
<!-- SECTION:NOTES:END -->
