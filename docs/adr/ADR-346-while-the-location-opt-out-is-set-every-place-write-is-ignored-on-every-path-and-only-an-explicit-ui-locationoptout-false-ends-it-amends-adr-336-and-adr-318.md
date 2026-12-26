---
id: "ADR-346"
title: "While the location opt-out is set, every place write is ignored on every path, and only an explicit ui_locationoptout=false ends it (amends ADR-336 and ADR-318)"
status: "Accepted"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-414"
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
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-346 While the location opt-out is set, every place write is ignored on every path, and only an explicit ui_locationoptout=false ends it (amends ADR-336 and ADR-318)

## Status

Accepted, 2026-12-18.

## Status History

```yaml
status_history:
  - date: 2026-12-12
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-18
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive in the coordinator CLI 2026-12-18 10:01 (relayed): \"Accepteren, na tweede lezer (Aanbevolen)\". Second reader: Opus agent adr346-reviewer, no gap in the gate found, evidence claims and exceptions corrected in the text."
    changed_via: adr-kit lifecycle
```

## Context

ADR-318 Decision 6 stores a deliberate location opt-out on the gateway (`ui_locationoptout`,
`settings.ui.bLocationOptOut`), for users who do not want any location stored (ADR-336, Alternatives, `:194`).
ADR-336 Decision 5 offers the opt-out only while remote telemetry is off, enforces that in the web UI only, and clears
the location to 0,0 in `updateSetting()` when the opt-out is set (Must, `:160`). Neither ADR says what a later place
write does while the opt-out is set.

Writers of a place, all through `updateSetting()` (origin/dev 557eb6853): the web UI, REST POST (the HTTP write method), the ini reader at boot, and
the MQTT (Message Queuing Telemetry Transport) command `sat/weather_lat|lon` (`_satSetCoordinate`, `MQTTstuff.ino:662-674`). The MQTT command
exists so that a home automation fills the location (TASK-3016, a Homey request): it writes without the user looking.

TASK-3341 slice A (commit 20f0400b5) first made a non-zero place write end the opt-out. The architect's review of that
slice (`OTGW-architect-evidence/2026-12-12/task3341-optout-verdict.md`) found four ways that ends a deliberate choice
without the user:

1. an automation that sets the location on its own schedule;
2. a retained MQTT set command: the gateway subscribes `<namespace>/#` (`mqttSubscribeCommandTopic`, `MQTTstuff.ino:2039-2045` on origin/dev; `:2025-2030` at 20f0400b5), and a broker sends a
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

1. **One gate.** `locationPlaceBlocked()` returns the opt-out flag (`settingStuff.ino:984-989` on origin/dev); the setters of
   `locationlat`, `locationlon` and their aliases `SATweatherlat` and `SATweatherlon` call it (`:1439`, `:1443`, `:1447`, `:1450`). REST, MQTT, the ini reader and the web UI all
   reach those setters, so no path has its own rule. An ignored write gives up to three debug lines (the echo of `updateSetting()` `:1025`, the gate `:987`, the no-op notice `:1687`; REST adds `restAPI.ino:5168`) and changes
   nothing (the flags `g_sawLocationLat` and `g_sawLocationLon`, `:1440` and `:1444`, are set but only read during a file load and reset at `:659-660`): the settings are unchanged, so the no-op check of `updateSetting()` returns (`:1680-1688`) before the EV_SETTING
   item (`remoteTelemetryEvSetting`, `:1697`) and `locationChangedApply()` (`:1698`): no change in memory, no weather fetch, no device-record resync.
2. **Load order.** The load-time rule of slice A stays: when the ini sets the opt-out, a place read before it is emptied
   and a place read after it is ignored, so both line orders give 0,0.
3. **Setting the opt-out** still clears the location to 0,0 in `updateSetting()` (ADR-336 Decision 5, unchanged).
4. **Ending the opt-out** needs `ui_locationoptout=false` as its own write. The web UI posts it first when its cached settings say opted out (`locSave`, `v2.js:9302`), then latitude and
   longitude, and restores the opt-out if a later write fails. A page that loaded before another client set the opt-out posts the place without the flag; the read-back fails (`:9313-9314`), the dialog shows its error, and the read-back refreshes the cache, so the second try works. A client that posts a place without it is ignored.
5. **Documentation.** The MQTT command rows of `sat/weather_lat|lon` say the command is ignored while the opt-out is set
   (`docs/api/MQTT.md:1093-1094` and `docs/manuals/en/ch09-api-reference.md:1297-1298` on origin/dev; both rows already say so).

## Decision Contract

### Must

- Ignore every place write while `ui_locationoptout` is true, on every path, through one gate.
- End the opt-out only on an explicit `ui_locationoptout=false`.
- Give 0,0 for both line orders when the ini holds the opt-out and a place.
- Post `ui_locationoptout=false` before the place in the web UI dialog, and restore the opt-out if a later write fails
  (TASK-3427 AC5; landed in 45a0926c9, `v2.js:9300-9317` `locSave`).
- Ship the firmware gate and the web UI order in the same build that goes out as a public beta or release (a build
  for the bench alone may go without it, named as such). With the gate and the old order (lat, lon, then
  `ui_locationoptout=false`, `v2.js:9238-9249` at acc3a3948) an opted-out user who picks a place gets 0,0 and a
  read-back error on the first try.

### Must Not

- End the opt-out as a side effect of a place write, a retained MQTT message or a file load.
- Start a weather fetch, an EV_SETTING item or a device-record resync for an ignored write.

### Exceptions

- A new `settings.ini` that is loaded (an upload followed by a reboot, `settingsFileReplaced` `settingStuff.ino:36`, or a restore over the cable) sets the opt-out to the value in that file, because `readSettings()` applies the file over RAM (`:648-714`) and the struct default is false (`UItypes.h:31`). That is the file's own `ui_locationoptout` value, not a place line, and it is allowed. A filesystem flash over the cable resets the settings the same way. A filesystem update over the air keeps them: `fsOtaRtcRestoreAtBoot` takes `settings.ini` from the snapshot in the real-time-clock memory (`OTGW-ModUpdateServer-esp32.h:406-410`, called before `readSettings()` at `OTGW-firmware.ino:390-392`).

### Verification

- Host test `tests/test_location_setting_3341.py`: it pastes the real setter lines, `locationPlaceBlocked()` and `locationChangedApply()` into its own wrapper `updateLocation()` (`:122-130`, built in `build_p1` `:184-202`), which has no fingerprint no-op check and no `remoteTelemetryEvSetting()`. So it proves the gate and the load order, and that `locationChangedApply()` is not reached by a blocked write only as text order (`:616-628`); that an ignored write gives no EV_SETTING item is read from the code (`settingStuff.ino:1686-1698`), not tested. Red on the code before the change (15 of 64 failed in the commit message of acc3a3948, by otgw-dev's run, not re-run red here); on origin/dev 557eb6853 the file ended in `OK` in my run of 2026-12-18 (test count not read back; the reviewer's run was killed by a 60 s timeout during the C++ compile, so that is one unrepeated run); it also pins that the old web UI order loses the place.
- Not yet verified: the REST handler run, the MQTT subscribe path with a retained message, a build and a bench run (the
  commit says so). Bench: with the opt-out set, a retained `set/<node>/sat/weather_lat` leaves 0,0 after a reconnect and
  starts no fetch.
- Web UI: `tests/webui/location-save-order-3427.test.mjs` runs the real `locSave()` against a fake device that models this rule and shows the order and the restore on failure; run on origin/dev 557eb6853 on 2026-12-18: 13 tests, 13 pass, 0 fail (not run red here; the file documents a red run against an older v2.js).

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
- No third-party fetch and no device-record location happen without a user action. One exception, named under Negative: with telemetry on next to the opt-out, an ignored MQTT `sat/weather_lat` message still enters the telemetry stream as an incoming MQTT item (`MQTTstuff.ino:869`, `RemoteTelemetryDevice.h:681-697`) with the location rounded to 0.1 degree.
- One gate for every path.

**Negative:**

- An automation that sets the location while the user is opted out fails silently. Mitigation: the MQTT documentation
  says so, and each ignored write gives a debug line on telnet.
- A REST client gets no error for an ignored write: `postSettings()` calls `updateSetting()` (`restAPI.ino:5207`) and then always answers 200 with the posted value echoed (`:5221`), so the client sees its own place confirmed. Mitigation: the read-back of the web UI catches it; Alternative B can add an error later.
- The `updateSetting()` path takes no lock (no settings mutex found). If another task changes a different field between the fingerprint (`:1035`) and the no-op check (`:1686`), an ignored write sees a changed fingerprint and sends `remoteTelemetryEvSetting("locationlat", ...)` for a place the device does not hold. Reading of the code only, not reproduced; the chance is small and the item carries no location the device has.
- The web UI must change the order of its writes; the old order now loses the place (pinned by the host test).
  Mitigation: the Must that both land in one build; new firmware with stale web files (the ADR-341 case) still shows
  the error once, and the second try works because the opt-out is then off.
- The debug echo line at the top of `updateSetting()` (`settingStuff.ino:1019-1026` on origin/dev, through `diagRedactSetting`) runs before the gate and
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

- TASK-3341: commits 20f0400b5 (slice A) and acc3a3948 (this rule) on lane/task-3341, which are not on dev; on origin/dev 557eb6853 the firmware rule is 82548e1b9 and the web UI order is 45a0926c9 (TASK-3427).
- `OTGW-architect-evidence/2026-12-12/task3341-optout-verdict.md`.
- `src/OTGW-firmware/settingStuff.ino:984-989`, `:1019-1026`, `:1439-1450`, `:1680-1698`; `src/OTGW-firmware/MQTTstuff.ino:662-674`, `:2039-2045`; `src/OTGW-firmware/data/v2.js:9300-9317`; `docs/api/MQTT.md:1093-1094`; `docs/manuals/en/ch09-api-reference.md:1297-1298` (all origin/dev 557eb6853); `tests/test_location_setting_3341.py`, `tests/webui/location-save-order-3427.test.mjs`. Older anchors named in Context (`v2.js:9238-9249` at 20f0400b5) describe the slice A code that this ADR replaces.
