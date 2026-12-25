---
id: "ADR-102"
title: "Announce and keep Home Assistant discovery only for OpenTherm IDs this bus carried (amends ADR-087)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: true
verified_in:
  - "tests/test_discovery_daily_heal_seen.py"
  - "tests/test_orphan_discovery_cleanup.py"
supersedes: []
superseded_by: null
related:
  - "ADR-087"
topics:
  - "mqtt"
  - "home-assistant-discovery"
  - "retained-config"
aliases:
  - "unknown entities in Home Assistant"
  - "orphan cleanup"
  - "daily discovery heal"
components:
  - "Daily discovery heal and the one-time removal of discovery configs"
symbols:
  - "markSeenMQTTConfigPending"
  - "isOrphanCleanupCandidate"
  - "startOrphanDiscoveryCleanup"
context_scope: "selective"
format: "madr"
---

<!-- markdownlint-disable MD025 -->

# ADR-102 Announce and keep Home Assistant discovery only for OpenTherm IDs this bus carried (amends ADR-087)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (lane-1x)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive, 2026-12-25 about 09:36, passed on by The Boss: 'Ja, na de architect (Recommended)'; otgw-architect read e411c54d3 and advised to accept"
    changed_via: adr-kit lifecycle
```

## Context and Problem Statement

Home Assistant creates an entity for every retained discovery config on the MQTT
broker. The firmware announces an OpenTherm ID when it first carries a value
(ADR-041, later ADR-073). ADR-087 then decided that a daily repair announces all
configs again, without a condition on the ID.

That repair undid the first rule. After one day the broker held a config for every
ID the firmware knows. The reporter of GH #711 counted 313 retained configs and
about 186 entities that stay "unknown".

## Decision Drivers

* An entity should exist only when it can get a value.
* A config that got lost on the broker must still come back by itself.
* Users who already have the empty entities should not have to remove them by
  hand.

## Considered Options

* **Option A: repair only IDs this bus carried, and remove the others once.**
* **Option B: repair only IDs this bus carried, and leave old configs alone.**
* **Option C: keep the repair of all IDs** (ADR-087 as written).

## Decision Outcome

Chosen option: **Option A**, because Option B leaves the empty entities of every
existing installation in place. Robert chose it on 2026-12-18: "4. Ja" (20:17
UTC, the filter) and "1. A / 2. A" (20:48 UTC, the removal once after the upgrade,
and the filter for the manual check too).

This amends ADR-087:

1. The daily repair, and a manual check that finds configs missing, announce a
   real OpenTherm ID only when it carried a value on this bus: the boiler
   acknowledged a read or a write, or the thermostat wrote a value. This is kept
   in files, so it survives a restart. ID 0 and ID 27 are always announced.
2. `POST /api/v2/discovery/republish` still announces every ID.
3. Once per installation the firmware removes the configs of IDs that never
   carried a value, with an empty retained message, one ID at a time and only when
   no other discovery work waits. It starts after 1 hour of uptime, or after 24
   hours when the file with the seen IDs was missing at boot. The file
   `/disc-cleanup.done` marks that it ran. `POST /api/v2/discovery/cleanup` starts
   it by hand.
4. An ID that appears later is announced again by the normal rule.
5. The four entities of the S0 pulse counter exist only while the counter is on.

The other conditions of ADR-087 for the daily repair stand: the setting is on,
MQTT is connected, no discovery work waits, and the largest free memory block is
at least 8000 bytes. There is still no automatic check that reads back.

### Confirmation

`tests/test_discovery_daily_heal_seen.py` and
`tests/test_orphan_discovery_cleanup.py`. The removal ran on one gateway for 102
IDs, by the gateway's own counters. That the configs are gone from the broker was
not checked on a gateway.

## Decision Contract

### Must

* Use `markSeenMQTTConfigPending()` for the daily repair and the manual check.
* Keep ID 0 and ID 27 out of the removal.

### Must Not

* Announce every ID from an automatic path.
* Remove the config of an ID that carried a value, is announced or is waiting.

### Exceptions

* The republish that a user asks for announces every ID.

### Verification

* The two tests above and the Enforcement block below.

## Consequences

### Positive

* No new entities that stay "unknown", and the old ones disappear by themselves.
* Fewer messages in the daily repair.

### Negative

* An entity can disappear that a dashboard or automation names. The release notes
  say so.
* With `PS=1` the firmware sees no separate OpenTherm messages, so the removal can
  take an entity that does have a value. The next `PS=1` summary announces it
  again.
* The removal skips IDs that are announced at that moment. So
  `POST /api/v2/discovery/cleanup` directly after `POST /api/v2/discovery/republish`
  leaves the empty entities that the republish made. They can be removed once the
  list of announced IDs is cleared: at the next daily repair, a restart of the
  gateway, or a restart of MQTT.
* A filesystem flash removes the marker file, so the removal runs again.

## Pros and Cons of the Options

### Option A

* Good, because old and new installations end in the same state.
* Bad, because the firmware removes something on the user's broker by itself.

### Option B

* Good, because nothing is removed.
* Bad, because existing users keep the empty entities.

### Option C

* Good, because every config is repaired without conditions.
* Bad, because it creates the empty entities of GH #711.

## Open Questions

None.

## Related Decisions

* ADR-087: daily republish in place of the automatic check. Amended.
* ADR-075: which answers count as an answer of the boiler. Not changed.
* ADR-052: when a value is published. Not changed.

## References

* TASK-3475, TASK-3577, GH #711.
* `src/OTGW-firmware/MQTTstuff.ino:1703` (`markMQTTConfigPendingImpl`), `:1774`
  (`isOrphanCleanupCandidate`), `:1826` (`checkOrphanCleanupAutoStart`).
* `src/OTGW-firmware/OTGW-firmware.ino:416`.

## Enforcement

```json
{
  "forbid_pattern": [],
  "forbid_import": [],
  "require_pattern": [
    {
      "pattern": "markSeenMQTTConfigPending",
      "path_glob": "src/OTGW-firmware/OTGW-firmware.ino",
      "message": "The daily repair announces only IDs this bus carried (ADR-102)."
    }
  ],
  "llm_judge": false,
  "llm_judge_reason": "The named symbol is the whole gate; the semantic pass is off in this project (docs/adr/.adr-kit.json)."
}
```
