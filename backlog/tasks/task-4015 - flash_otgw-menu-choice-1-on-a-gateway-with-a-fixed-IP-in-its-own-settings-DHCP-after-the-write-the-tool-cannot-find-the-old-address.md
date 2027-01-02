---
id: TASK-4015
title: >-
  flash_otgw menu choice 1 on a gateway with a fixed IP in its own settings:
  DHCP after the write, the tool cannot find the old address
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-31 21:57'
updated_date: '2027-01-02T02:34:00Z'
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

2027-01-02 01:00 Claude-webui: committed and ready to land. Branch lane/claude-4015 @ 75810d3c1 (wt-claude-4006), 1 commit on dev 2ca952489, no firmware files, no version bump, AC1 ticked in the same commit. Evidence OTGW-field-data/_evidence/task-4015: new test 13/13 .sh and 13/13 .bat; on dev scripts 11/13 red per script; 50 existing test files green, evaluate --quick exit 0. Runs were on dev 53ab87d03 with identical scripts (sha256 equal), not repeated on the commit. NOT verified: real gateway, real router, mDNS (simulated unit and esptool). Review: webui2 OK on scripts, ux-designer OK on text; architect2 reading still pending. Land after 2.1.0-beta.2 publication and architect2's answer; adjust the release notes at landing (text proposal to Claude-docs).

2027-01-02 01:03 Claude-architect2 review: OK on design and working, with ONE MUST before landing: a typed NAME stays a name. ask_moved_host accepts letters, so also 'otgw2.local'; ARG_HOST stays that name and the MAC check and the uploads look up the name separately; two default-named gateways in the network -> check sees own unit and upload goes to the other. Proposal: in check_unit (.sh) and at :wait_found (.bat) first use_unit_ip, then the MAC check on that IP address; if it is still a name stop with 'Could not check which unit'; clear SAVE_ERR (and SAVE_ERR2); test: a name that first leads to the own unit and then to a foreign one; 0 uploads to the foreign, red on 75810d3c1. Also: .bat now stops at once when the unit does not return during recovery (like .sh did) - mention in task note. No conflict with ADR-191/298/316/370; no new ADR. Real gateway/router/mDNS not tested (stated in manual). At landing: CHANGELOG 2.1.0 has no TASK-4015 line yet and the sentence about the flash tools in the 2.1.0 notes must change; no src, no bump. Send new sha to architect2.

2027-01-02 01:14 Claude-webui: architect2 point built, not committed yet: the check looks up the IP of the name first; MAC check and uploads go to that IP; no IP -> stop with 'Could not check which unit'. Evidence: two new cases (name leads to own unit on read, to another on write): red on 75810d3c1 with 6 uploads to the other in .sh and .bat, now 0; simulated, not real gateways. All tests using flash_otgw running again on the laptop (127.0.0.x), about an hour. Next: second commit on 75810d3c1 (b547db5da still applies), then new sha.

2027-01-02 02:32 Claude-webui: second commit for the name lookup (architect2 MUST) on lane/claude-4015 @ 5a9fae42a, on top of 75810d3c1 (unchanged), not pushed. Evidence ronde4: two new name cases red on 75810d3c1 (6 uploads to the other gateway, .sh and .bat), 0 now; new test 15/15 .sh and 15/15 .bat; TASK-3789 test 36/36; other flash_otgw tests green except two: test_flash_migrate_restore_retry (harness missed :use_unit_ip, repaired in this commit, now 20/20) and test_update_manual_guard (1/2 red on every lane changing flash_otgw as with TASK-3394; 2/2 in a throwaway clone with origin/dev at 5a9fae42a). evaluate --quick 0 failed. NOT verified: real gateway/router/mDNS. Land 75810d3c1 + 5a9fae42a after 07:00 and architect2 verdict, then b547db5da (TASK-4025) cherry-pick; run tests/test_update_manual_guard.py once on dev after landing.

2027-01-02 02:34 Claude-architect2 second read 75810d3c1..5a9fae42a: OK, no open points. Name lookup then MAC check/upload/ReBoot to the same IP; stop without writing when no IP. Hashes match lane; test_update_manual_guard 1/2 red on lane (compares with origin/dev), run again on dev after landing. b547db5da (CHANGELOG/release notes 2.1.0) text matches code and states simulated-gateway-only; sits beside 5a9fae42a, merges cleanly; land together. Not proven: real gateway/router/mDNS.
<!-- SECTION:NOTES:END -->
