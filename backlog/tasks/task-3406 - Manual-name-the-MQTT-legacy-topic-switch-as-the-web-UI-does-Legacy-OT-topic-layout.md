---
id: TASK-3406
title: >-
  Manual: name the MQTT legacy topic switch as the web UI does (Legacy OT topic
  layout)
status: Done
assignee: []
created_date: '2026-12-11T10:20:55Z'
updated_date: '2026-12-11T10:21:30Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1340000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The web UI labels the setting mqttuselegacyottopics as "Legacy OT topic layout" (v2.js:1360 and :4751). The English and Dutch manual chapter 4 called it "Use Legacy OT Topics" in three places each. Found while checking the naming of the hot water entities for the beta notes (ADR-106).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The manual uses the web UI label "Legacy OT topic layout" in docs/manuals/en/ch04-home-assistant.md and docs/manuals/nl/h04-home-assistant.md (3 places each), docs/MANUAL.md regenerated, python scripts/build_manual.py --check green, no occurrence of the old label left under docs/.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Evidence from this session (2026-12-11, otgw-docs): the old label was replaced in 3 places in each of docs/manuals/en/ch04-home-assistant.md and docs/manuals/nl/h04-home-assistant.md (script count 3 and 3); python scripts/build_manual.py regenerated docs/MANUAL.md (5934 lines from 12 chapters) and python scripts/build_manual.py --check printed "docs/MANUAL.md matches the chapters"; grep -rn "Use Legacy OT Topics" docs --include=*.md returns 0 lines afterwards; git diff --stat: 3 files, 9 insertions, 9 deletions, 0 added em or en dashes. The identifiers MQTTuseLegacyOtTopics and mqttuselegacyottopics are unchanged. Not verified: the label in other languages of the web UI (v2.js holds only this English label at :1360 and :4751).
<!-- SECTION:FINAL_SUMMARY:END -->
