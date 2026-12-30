---
id: "ADR-430"
title: "The names of the Dallas sensors stay in their own file, dallas_labels.ini, not in the settings file (amends ADR-020 and ADR-033)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-020"
  - "ADR-033"
topics:
  - "dallas-sensors"
  - "settings"
  - "backup"
aliases:
  - "dallas_labels.ini"
  - "sensor names"
components:
  - "Dallas sensors"
  - "Web UI sensor names"
symbols:
  - "loadDallasLabels"
  - "updateAllDallasLabels"
  - "saveDallasLabel"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-430 The names of the Dallas sensors stay in their own file, dallas_labels.ini, not in the settings file (amends ADR-020 and ADR-033)

## Status

Accepted, 2026-12-30.

## Status History

```yaml
status_history:
  - date: 2026-12-30
    status: Proposed
    changed_by: "Agent: Claude (otgw-docs)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-30
    status: Accepted
    changed_by: "Agent: Claude (otgw-docs)"
    reason: "Robert accepted it: direct message 1587821065151975565 (\"Accepteren\"), 2026-12-30 13:14:02 UTC, in reply to 1587820332461596755"
    changed_via: adr-kit lifecycle
```

## Context

A Dallas sensor is a temperature sensor on the 1-Wire bus. The user can give each sensor a name in the web page.

ADR-020 and ADR-033 say that these names are JSON (JavaScript Object Notation) text in the settings file, in a field `settingDallasLabels`. ADR-033 also rejected a file of their own: "Would require additional file I/O operations and complicate backup/restore."

The firmware does what ADR-033 rejected. Since commit 2c89a8d99 of 2026-02-15 the names are in `/dallas_labels.ini`, and `settingDallasLabels` is not in the firmware any more. That commit does not say why. So a reader of the two records looks for the names in the wrong file, for example for a backup.

This record writes down what the firmware does, and why that stays. It changes no code. The code places are those of commit 3f6dcf95f, all in `src/OTGW-firmware/`.

## Decision

The names of the Dallas sensors stay in `/dallas_labels.ini`, a file of their own on LittleFS (the file system in the flash of the gateway), and not in the settings file.

**Decision Maker:** Robert van den Breemen chose to record this in a new ADR, typed in the coordinator session, 2026-12-26 11:18: "Ja allebei". The reasons below were not in the old commit; Agent: Claude (otgw-docs) derived them from the code.

What the firmware does:

| What | Where |
|---|---|
| The file is one flat JSON object, sensor address to name, at most 2048 bytes | `sensors_ext.ino:46-47`, limit for a request in `restAPI.ino` (`updateAllDallasLabels()`) |
| The gateway reads the file at start into a copy in RAM (working memory) | `loadDallasLabels()` in `sensors_ext.ino`, called at `OTGW-firmware.ino:569` |
| `GET /api/v2/sensors/labels` answers from that copy, `POST` and `PUT` replace the whole copy | `restAPI.ino:666-671`, `getDallasLabels()`, `updateAllDallasLabels()` |
| The loop task writes the changed copy to a temporary file and renames it, so a power cut keeps the old file | `writeDallasLabelsFile()` in `sensors_ext.ino` |
| The web page reads all names, changes one and sends all back; a name has at most 16 characters | `saveDallasLabel()` and `maxLength = 16` in `data/v2.js` |
| A sensor without a name gets "Sensor 1", "Sensor 2" and so on in the file | `ensureSensorDefaultLabels()` in `sensors_ext.ino` |
| The names survive an update of the file system over the network | `KEEP_LIST` in `OTGW-ModUpdateServer-esp32.h` |

Why the file of its own stays:

1. **The names do not fit in one setting.** The reader of the settings file takes at most 200 characters per value and 255 per line (`settingStuff.ino:698-700`). Sixteen sensors with names of 16 characters need 609 characters.
2. **A new name rewrites only the names.** It does not rewrite the file with the WiFi, MQTT and heating settings.
3. **Users already have the file.** The manual tells them to save and put back both files when they go from 1.x to 2.x (`docs/MANUAL.md:499` and `:503`). Moving the names would need a migration and gives the user nothing.

## What this changes in the older records

- **ADR-033:** its decision to keep the names in the settings file, the field `settingDallasLabels`, the route `POST /api/v1/sensors/label` and its rejection of Alternative 2 no longer describe the firmware. The reason about backup was right: a backup now takes two files.
- **ADR-020:** the same for its section "Custom Labels Feature".

The rest of both records stays as it is, and so does their text.

## Decision Contract

### Must

- Keep the names in `/dallas_labels.ini`, and name that file wherever the documentation speaks about a backup of the names.
- Keep the file in `KEEP_LIST`, so that an update of the file system does not lose the names.

### Must Not

- Write the names to the settings file as well. Two places could then disagree.

### Exceptions

None.

### Verification

Guideline-level (ADR-080): no gate of its own.

## Alternatives Considered

- **Move the names to the settings file as one value, as ADR-033 says.** One file for a backup. Not chosen: the value does not fit in the reader of that file (reason 1).
- **Move them to the settings file as one key per sensor**, as the Bluetooth sensors do (`SATblelabel`, `settingStuff.ino:523-528`). That fits. Not chosen: it needs a migration for every user with sensors, and all it gives is one file less in a backup.
- **Leave the two records without a correction.** No work. Not chosen: they send a reader to the wrong file.

## Consequences

**Benefits**

- The records and the firmware agree again on where the names are.
- A failed write of the names cannot damage the settings.

**Trade-offs**

- A backup by hand takes two files. Who saves only `settings.ini` loses the names.
- The copy in RAM takes 2049 bytes, also on a gateway without sensors.
- Because `POST` replaces all names, two pages that save at the same moment can still lose one change.

**Risks and mitigations**

- *Risk:* another program sends only one name and so removes the others. *Mitigation:* `docs/api/DALLAS_SENSOR_LABELS_API.md` describes that a write replaces all names.

## Open Questions

None.

## Related Decisions

- **ADR-020** and **ADR-033**: amended, see above.
- **ADR-008**: LittleFS for what must survive a restart. Unchanged.
- **ADR-298**: its migration saves and restores this file too.

## References

- TASK-3887. TASK-1912 (copy in RAM), TASK-1913 (temporary file), TASK-1266 (kept over a file system update), TASK-3817 (a file that the user uploads).
- Commit 2c89a8d99, 2026-02-15 (pull request 402).

## Enforcement

Guideline-level (ADR-080): no gate of its own.
