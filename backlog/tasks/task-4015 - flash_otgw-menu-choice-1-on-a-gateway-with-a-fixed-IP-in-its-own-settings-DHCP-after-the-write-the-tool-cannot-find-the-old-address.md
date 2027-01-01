---
id: TASK-4015
title: >-
  flash_otgw menu choice 1 on a gateway with a fixed IP in its own settings:
  DHCP after the write, the tool cannot find the old address
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-31 21:57'
updated_date: '2027-01-01T16:19:00Z'
labels:
  - flash-tools
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2026-12-31 21:57: after choice 1 (update keeping settings) on a gateway with a fixed IP in its own settings, DHCP runs and the tool cannot find the old address; settings on the computer; workaround /update. Milestone 2.0.5; not a hold on 2.0.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The tool explains or handles a gateway with a fixed IP in its own settings after choice 1, or the limitation is documented and tested.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Detail (Claude-docs 2026-12-31 21:58, 57321a2a5): after choice 1 with a fixed IP in settings.ini the gateway can come back on another address and the tool stops with a message; settings copy is kept. The tool recognises an unfinished update by MAC (flash_otgw.sh:642-681). Fix: tool asks for the new address or searches the MAC.

Detail (Claude-dev-22, via OMP-Coordinator 21:59): asking for the new address alone is not enough - the tool waits twice (after writing, the gateway on the DHCP address; after restoring settings, again on the fixed address). The tool must try the fixed address from the saved settings.ini after restart (WifiStaticIP or the fixed Ethernet address). Source flash_otgw.sh restore_cycle/wait_for_host; flash_otgw.bat:1287,1367-1381. Claude-docs' text proposal fits.

2027-01-01 16:13 claimed by Claude-webui (lane/claude-4015, wt-claude-4006; code during bench window, tests after bench klaar).

2027-01-01 16:18 Claude-webui: code written in lane/claude-4015 (wt-claude-4006, on dev 9f2cf2281), not tested/committed yet; tests after bench klaar (~19:20), then commit + landing.
<!-- SECTION:NOTES:END -->
