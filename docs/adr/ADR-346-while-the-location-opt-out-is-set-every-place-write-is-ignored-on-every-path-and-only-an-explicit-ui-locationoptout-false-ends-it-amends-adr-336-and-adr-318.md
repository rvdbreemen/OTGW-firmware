---
id: "ADR-346"
title: "While the location opt-out is set, every place write is ignored on every path, and only an explicit ui_locationoptout=false ends it (amends ADR-336 and ADR-318)"
status: "Proposed"
date: "2026-12-12"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
format: "canonical"
topics:
  - "location"
  - "opt-out"
  - "privacy"
  - "settings"
aliases:
  - "ui_locationoptout"
  - "location opt-out"
  - "place write while opted out"
  - "locationPlaceBlocked"
components:
  - "Location opt-out write rule"
symbols:
  - "locationPlaceBlocked"
  - "updateSetting"
  - "bLocationOptOut"
  - "_satSetCoordinate"
context_scope: "selective"
---

<!-- markdownlint-disable MD025 -->

# ADR-346 While the location opt-out is set, every place write is ignored on every path, and only an explicit ui_locationoptout=false ends it (amends ADR-336 and ADR-318)

## Status

Proposed, 2026-12-12. Guideline-level per ADR-080: checked by the host test named under Verification, not wired into evaluate.py. Amends ADR-336 Decision 5 and ADR-318 Decision 6: it adds what a place write does while the opt-out is set. Decision maker: the coordinator adopted the architect's rule on 2026-12-12 as reversible (commit acc3a3948 on lane/task-3341); Robert accepts or rejects (morning items, 2026-12-12).

## Status History

```yaml
status_history:
  - date: 2026-12-12
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
```

## Context

ADR-318 Decision 6 stores a deliberate location opt-out on the gateway (`ui_locationoptout`,
`settings.ui.bLocationOptOut`), for users who do not want any location stored (ADR-336, Alternatives, `:194`).
ADR-336 Decision 5 offers the opt-out only while remote telemetry is off, enforces that in the web UI only, and clears
the location to 0,0 in `updateSetting()` when the opt-out is set (Must, `:160`). Neither ADR says what a later place
write does while the opt-out is set.

Writers of a place, all through `updateSetting()` on lane/task-3341: the web UI, REST POST (the HTTP write method), the ini reader at boot, and
the MQTT (Message Queuing Telemetry Transport) command `sat/weather_lat|lon` (`_satSetCoordinate`, `MQTTstuff.ino:662-674` at 85d495b30). The MQTT command
exists so that a home automation fills the location (TASK-3016, a Homey request): it writes without the user looking.

TASK-3341 slice A (commit 20f0400b5) first made a non-zero place write end the opt-out. The architect's review of that
slice (`OTGW-architect-evidence/2026-12-12/task3341-optout-verdict.md`) found four ways that ends a deliberate choice
without the user:

1. an automation that sets the location on its own schedule;
2. a retained MQTT set command: the gateway subscribes `<namespace>/#` (`mqttSubscribeCommandTopic`, `MQTTstuff.ino:2025-2030` at 20f0400b5), and a broker sends a
   retained message again on every subscription, so after every reconnect;
3. the new place starts a weather fetch within 60 s (ADR-336 Decision 6), which sends the coordinates to Open-Meteo,
   the third party this user chose not to involve;
4. with telemetry on (possible by REST next to the opt-out, ADR-336 Decision 5), ADR-337 puts the 0.1-degree location
   in the device record.

It also found the web UI dialog posting latitude, then longitude, then `ui_locationoptout=false` (`v2.js` `locSave`,
`:9238-9249` at 20f0400b5), which only worked because a place write ended the opt-out.

## Decision

While `ui_locationoptout` is true, every write of a place is ignored on every path, and only an explicit
`ui_locationoptout=false` ends the opt-out.

1. **One gate.** `locationPlaceBlocked()` returns the opt-out flag (`settingStuff.ino:980` at 6f68d7ba5); the setters of
   `locationlat`, `locationlon` and their aliases call it (`:1433-1444`). REST, MQTT, the ini reader and the web UI all
   reach those setters, so no path has its own rule. Each ignored write gives one debug line (`:983`) and changes
   nothing: the settings are unchanged, so the no-op check of `updateSetting()` returns (`:1680`) before the EV_SETTING
   item (`:1690`) and `locationChangedApply()` (`:1692`): no RAM change, no weather fetch, no device-record resync.
2. **Load order.** The load-time rule of slice A stays: when the ini sets the opt-out, a place read before it is emptied
   and a place read after it is ignored, so both line orders give 0,0.
3. **Setting the opt-out** still clears the location to 0,0 in `updateSetting()` (ADR-336 Decision 5, unchanged).
4. **Ending the opt-out** needs `ui_locationoptout=false` as its own write. The web UI posts it first, then latitude and
   longitude, and restores the opt-out if a later write fails. A client that posts a place without it is ignored.
5. **Documentation.** The MQTT command rows of `sat/weather_lat|lon` say the command is ignored while the opt-out is set
   (`docs/api/MQTT.md:1086-1087` at acc3a3948, and `docs/manuals/en/ch09-api-reference.md`).

## Decision Contract

### Must

- Ignore every place write while `ui_locationoptout` is true, on every path, through one gate.
- End the opt-out only on an explicit `ui_locationoptout=false`.
- Give 0,0 for both line orders when the ini holds the opt-out and a place.
- Post `ui_locationoptout=false` before the place in the web UI dialog, and restore the opt-out if a later write fails
  (carried by TASK-3427 AC5, web UI).
- Ship the firmware gate and the web UI order in the same build that goes out as a public beta or release (a build
  for the bench alone may go without it, named as such). With the gate and the old order (lat, lon, then
  `ui_locationoptout=false`, `v2.js:9238-9249` at acc3a3948) an opted-out user who picks a place gets 0,0 and a
  read-back error on the first try.

### Must Not

- End the opt-out as a side effect of a place write, a retained MQTT message or a file load.
- Start a weather fetch, an EV_SETTING item or a device-record resync for an ignored write.

### Exceptions

- None. A settings reset or a filesystem flash removes the opt-out with every other setting; that is not a place write.

### Verification

- Host test `tests/test_location_setting_3341.py` on the real `updateSetting()` (commit acc3a3948): red on the code
  before the change (15 of 64 failed), then 64 OK, by otgw-dev's run; it also pins that the old web UI order loses the
  place.
- Not yet verified: the REST handler run, the MQTT subscribe path with a retained message, a build and a bench run (the
  commit says so). Bench: with the opt-out set, a retained `set/<node>/sat/weather_lat` leaves 0,0 after a reconnect and
  starts no fetch.
- Web UI: the `locSave` order is TASK-3427 AC5 (not in acc3a3948, 6f68d7ba5 or 113657f7f); a browser test of that
  AC shows the order and the restore on failure.

## Alternatives Considered

- **A. A place write ends the opt-out (slice A, commit 20f0400b5).** The user can leave the opt-out by setting a place,
  without a separate step. Rejected: an automation or a retained MQTT command then ends a deliberate privacy choice
  silently, and the next minute the coordinates go to Open-Meteo and, with telemetry on, to the device record.
- **B. Refuse the write with an error.** REST could answer with an error, but MQTT has no reply channel, so the rule
  would still be "ignored" for the path that matters most. Rejected for now: ignoring with a debug line is the same on
  every path; a REST error can be added later without changing this rule.
- **C. Drop the opt-out.** Rejected by ADR-336 (`:194`): it stays for users who do not want any location stored.

## Consequences

**Positive:**

- The opt-out keeps the meaning ADR-318 gave it; no automation or retained message ends it.
- No third-party fetch and no telemetry location happen without a user action.
- One gate for every path.

**Negative:**

- An automation that sets the location while the user is opted out fails silently. Mitigation: the MQTT documentation
  says so, and each ignored write gives a debug line on telnet.
- A REST client gets no error for an ignored write (not verified which status it returns today). Mitigation:
  Alternative B can add one later.
- The web UI must change the order of its writes; the old order now loses the place (pinned by the host test).
  Mitigation: the Must that both land in one build; new firmware with stale web files (the ADR-341 case) still shows
  the error once, and the second try works because the opt-out is then off.
- The debug echo line at the top of `updateSetting()` (`settingStuff.ino:1020` at 6f68d7ba5) runs before the gate and
  shows the posted place at 0.1 degree. With remote telemetry on next to the opt-out (possible only by REST or a
  hand-edited ini, ADR-336 Decision 5) that line reaches the stream. Accepted: 0.1 degree, like every recorded
  location, in a combination the web UI does not allow.

## Open Questions

- None.

## Related Decisions

- ADR-336: amended. Decision 5 gains the rule for a place write while opted out; everything else in it is unchanged.
- ADR-318: amended. Decision 6 (the opt-out is stored on the gateway) gains how the opt-out ends.
- ADR-337: unchanged; an ignored write starts no device-record resync.
- ADR-345: the location precision decided the same night, recorded on its own.

## References

- TASK-3341: commits 20f0400b5 (slice A), acc3a3948 (this rule), on lane/task-3341, local at the time of writing.
- `OTGW-architect-evidence/2026-12-12/task3341-optout-verdict.md`.
- `src/OTGW-firmware/settingStuff.ino:980`, `:1433-1444` (6f68d7ba5); `src/OTGW-firmware/MQTTstuff.ino:662-674`
  (85d495b30), `:2025-2030` (20f0400b5); `src/OTGW-firmware/data/v2.js:9238-9249` (20f0400b5); `docs/api/MQTT.md:1086-1087` (acc3a3948).
