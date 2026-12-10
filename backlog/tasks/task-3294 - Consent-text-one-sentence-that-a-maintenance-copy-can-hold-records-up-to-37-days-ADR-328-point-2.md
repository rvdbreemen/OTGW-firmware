---
id: TASK-3294
title: >-
  Consent text: one sentence that a maintenance copy can hold records up to 37
  days (ADR-328 point 2)
status: To Do
assignee: []
created_date: '2026-12-06T18:55:00Z'
updated_date: '2026-12-10T22:13:34Z'
labels:
  - remote-telemetry
  - privacy
  - consent
milestone: 2.1.0
dependencies: []
ordinal: 1269000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-328 point 2 (Robert, 2026-12-06 interactive: '7 dagen (Recommended)'): a full pb_data copy with telemetry lives at most 7 days, so a record can exist in a copy for up to 37 days after its upload, while the consent text promises 30-day deletion. Proposed sentence: 'Copies made for maintenance of the collection point are deleted within 7 days, so a record can exist for up to 37 days.' Consent version: ADR-302 decision 1 says 'A new text version asks again, once, also when the user said yes before', so any change of the approved text needs consent_ver 2 (today CONSENT_VER_CURRENT = 1, RemoteTelemetryPolicy.h:275): every user who said yes is asked once more and nothing is sent until they answer. That bump is a firmware change and needs its own task when this text is approved. Robert decides: the wording, and whether it ships alone or bundled with the next consent text change. Translations stay English per ADR-302 decision 9. Owner open; this task itself is text only, no code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert's approval of the sentence quoted with DM id or 'interactive, HH:MM'
- [ ] #2 Robert's choice recorded: consent_ver 2 now, or bundled with the next consent text change (named)
- [ ] #3 If consent_ver 2: a firmware task created for the CONSENT_VER_CURRENT bump and the web UI text
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 Robert, interactive (AskUserQuestion), relayed by the coordinator 20:03, verbatim: "Bundelen met de volgende toestemmingswijziging (Recommended)". The sentence stays ready as written in the description; no consent_ver bump now; it ships with the next consent text change. Stays To Do. ADR-328 Accepted the same evening ("Accepteren (Recommended)"). Agent: Claude (otgw-architect)

Robert 2026-12-10, interactive 23:06 (relayed by the coordinator): 'Uitstellen tot 2.1.0'. Milestone changed from 2.0.0 to 2.1.0; deferred, not a gate for the 2.0.0 stable (TASK-1740 plan).
<!-- SECTION:NOTES:END -->
