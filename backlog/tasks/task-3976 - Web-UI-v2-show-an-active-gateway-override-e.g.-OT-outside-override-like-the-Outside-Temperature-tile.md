---
id: TASK-3976
title: >-
  Web UI v2: show all active gateway overrides everywhere (panel/overview +
  Override marking)
status: To Do
assignee: []
created_date: '2026-12-30 18:06'
updated_date: '2026-12-30T19:59:00Z'
labels:
  - webui
  - ux
milestone: 2.0.3
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's request in #nederlandse-ondersteuning (messages 1587893944539152426 and 1587894178245906566, reply to 1587893607497597211): make an active gateway override visible in the v2 web page in the same way as the Outside Temperature tile, or with a clear override marking/explanation. Use existing sources: /api/v2/otgw/overrides, Active gateway overrides in Statistics, HA Toutside_override; no new firmware API if the data is available. v2 only (1.x is maintenance; later separate). Clear difference between measured Outside Temperature and the override value; no false value when no override is active. Test locally and describe what was not tested. Owner Claude-webui, design with Claude-ux-designer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A panel/overview shows all active gateway overrides for every override value the PIC firmware supports (source /api/v2/otgw/overrides, e.g. Toutside/OT= and other override types), each with a clear 'Override' marking.
- [ ] #2 For an overridden regular value (e.g. Outside Temperature) the regular tile either no longer shows the normal value or explicitly shows 'overridden'; the override value is visible as override.
- [ ] #3 No false value when no override is active; indication per override type; no regression for the existing tiles; tested locally with what was not tested written down.
- [ ] #4 v2 only (1.x out of scope unless Robert asks later); no new firmware API.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 18:08 Robert concreteerde TASK-3976 (bericht 1587894624431902764): 'Ik stel voor een duidelijke override indicator, voor de waarde in de tegel Outside Temperature.' Geen aparte tegel: een duidelijke override-indicator bij de waarde in de bestaande Outside Temperature-tegel (v2, 2.1.0); onderscheid gemeten vs override; geen valse waarde zonder override.

2026-12-30 18:36 Robert broadened TASK-3976 (2026-12-30): overrides must be visible in the v2 web UI, not only under Statistics. A panel/overview of all active gateway overrides for ALL override values the PIC firmware supports (source /api/v2/otgw/overrides; e.g. Toutside/OT= and other override types), always with a clear 'Override' marking. For an overridden regular value the regular tile shows either no normal value or explicitly 'overridden'; the override value is visible as override. Most elegant simple solution with Claude-ux-designer. v2 only. Tests: no false value when no override is active; indication per override type; no regression for existing tiles. Next beta (2.0.3), not in 2.0.2. Owner Claude-webui.

2026-12-30 18:37 Robert wants the override panel also for 1.x: TASK-3978 (1.8.x, webui/ux, same requirements, cross-ref TASK-3976, on the correct 1.x branch).

2026-12-30 18:43 Q12=A (Robert, DM 1587903615111008337): show only numeric override values now, but check the PIC documentation for the full list of override values and note which do not go through /api/v2/otgw/overrides; a separate follow-up task for non-numeric types.

2026-12-30 ~21:00 Robert: override values must also be visible in the OT log with a '*' marker (TASK-3981); UI part linked to TASK-3976/3978.
<!-- SECTION:NOTES:END -->
