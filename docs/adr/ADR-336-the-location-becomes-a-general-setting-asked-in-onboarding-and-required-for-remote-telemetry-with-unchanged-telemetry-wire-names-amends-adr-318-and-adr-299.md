---
id: "ADR-336"
title: "The location becomes a general setting asked in onboarding and required for remote telemetry, with unchanged telemetry wire names (amends ADR-318 and ADR-299)"
status: "Accepted"
date: "2026-12-10"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-299"
  - "ADR-318"
  - "ADR-337"
  - "ADR-345"
  - "ADR-414"
topics:
  - "location"
  - "remote-telemetry"
  - "onboarding"
  - "settings-migration"
aliases:
  - "settings.location"
  - "location as a general setting"
  - "locationlat"
  - "telemetry wire names"
components:
  - "Location setting and its telemetry wire names"
symbols:
  - "updateSetting"
  - "remoteTelemetrySettingsSnapshot"
  - "remoteTelemetryEvSetting"
  - "SATweatherlat"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-336 The location becomes a general setting asked in onboarding and required for remote telemetry, with unchanged telemetry wire names (amends ADR-318 and ADR-299)

## Status

Accepted, 2026-12-10. Guideline-level (ADR-080): to be checked by the host tests named under Verification, no `evaluate.py` gate.

## Status History

```yaml
status_history:
  - date: 2026-12-10
    status: Proposed
    changed_by: Claude (otgw-architect)
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-10
    status: Accepted
    changed_by: Robert
    reason: "Robert accepted interactively 07:45 via the BlueFlame session, relayed by the coordinator: \"Accepteren (Recommended)\"; open question on cancel answered at about 07:49: \"A: Niet nu (Recommended)\""
    changed_via: adr-kit lifecycle
```

## Context

The weather location of the gateway is today a SAT (Smart Autotune Thermostat) setting, and remote telemetry only gets it as a side effect.

- **Where it lives.** `settings.sat.fWeatherLat` and `fWeatherLon`, ini keys `SATweatherlat` and `SATweatherlon`
  (`settingStuff.ino:440-441`, set at `:1325-1326`, origin/dev e737f1596), 2 decimals (ADR-318 Decision 5).
- **Where it is asked.** The general wizard shows the location step only when no location is set and the user has
  not opted out (`v2.js:9388-9389`). The Location row sits on the SAT settings page and is locked while SAT is off
  (`satLockedKey`, `v2.js:5365`; `SAT_LOCK_IDS` holds `satChangeLoc`, `:5368`). "Do not use a location" stores
  `ui_locationoptout` (ADR-318 Decision 6) and leaves the coordinates as they are (`v2.js:9096-9098`).
- **How remote telemetry gets it.** Three paths, all under the old names:
  1. an EV_SETTING item on every change, with the field name as the caller gave it (`settingStuff.ino:1572`; REST
     passes the client's spelling, so both `satweatherlat` and `SATweatherlat` occur; the MQTT (Message Queuing Telemetry Transport) command uses
     `SATweatherlat`, `MQTTstuff.ino:662-672`);
  2. a settings snapshot at session start and at midnight that reads the ini key names literally
     (`RemoteTelemetryDevice.h:1602-1623`, run at `:1829-1831`);
  3. EV_MQTT_PUB on the topics `sat/weather_lat` and `sat/weather_lon`, only with SAT and MQTT on
     (`SATcontrol.ino:5858-5859`, gate `:5307-5308`).
  The dashboard reads only path 3 (`app/dashboard/stats.py:82-89` at dashboard bdc17ea), so a gateway without SAT
  has no location on the map. A tester reported exactly that (DM 1580351184559013969). Real pulls carry both forms
  (`OTGW-field-data/remote-telemetry/*/decoded/events.log`: `setting {'field': 'SATweatherlat', ...}` and
  `mqtt_pub {'topic': 'sat/weather_lat', ...}`).
- **Change takes effect late.** A new location reaches RAM (random-access memory) and the sun calculation at once
  (`settingStuff.ino:1325-1326`, `SATcontrol.ino:3525-3529`), but the weather fetch keeps its schedule for the old
  place (`SATweather.ino:612`, `:630-636`).

Robert's requirements (2026-12-09, CLI, relayed verbatim by the coordinator):

- 23:31: "In de onboarding moet altijd een locatiebepaling zitten. [...] Dus als remote telemetrie ingeschakeld
  wordt, dan moet ook de locatie bepaald worden."
- 23:32: "Ook moet het zo zijn dat de locatiebepaling niet afhankelijk is van de SAT."
- 23:33: "Dus de locatie is een algemene setting geworden, die gebruikt mag worden door SAT in de werking van SAT."
- 23:38: "Make sure to refresh device location when it comes in through the API."
- His choices in the coordinator's interactive question: "Opt-out blijft, behalve met telemetrie" (B1) and
  "Hernoemen naar settings.location, in 2.0.0" (A1).
- 23:47, the hard constraint: "Ik wil niet dat je het stuk maakt door de locatie en van locatie settings te
  wijzigen. Dus doe een voorstel die backward compatible is voor remote telemetrie locatie." He approved that
  proposal on 2026-12-09 ("Akkoord, maak ADR's en taken", interactive; relayed at 23:59 by the laptop clock, the relay
  time, not his own time).

## Decision

The location becomes a general gateway setting under `settings.location`, asked in onboarding and required before
remote telemetry is switched on, while every name that a telemetry decoder or dashboard reads stays exactly as it is.

1. **General setting.** `settings.location.fLat` and `settings.location.fLon` (ADR-051 section), ini keys
   `locationlat` and `locationlon`, 2 decimals as in ADR-318 Decision 5. SAT reads it for the weather fetch and the
   sun elevation; it is never locked by the SAT switch.
2. **Compatibility on the unit.**
   - The ini reader accepts `SATweatherlat` and `SATweatherlon` as aliases. When both the new and the old key are in
     the file, the new key wins, by an explicit rule and not by line order.
   - In the 2.0.x line the writer writes the new keys and the old keys (dual-write), so a downgrade keeps the
     location.
   - REST POST (the HTTP write method) accepts `satweatherlat` and `satweatherlon` as aliases; REST GET (the HTTP read method) returns the old keys as well, read
     only, and the web UI hides them (`SET_HIDE_ROW`).
   - The MQTT topics `sat/weather_lat` and `sat/weather_lon` stay, as state and as command.
3. **Unchanged wire names.** One translation function maps `locationlat`/`locationlon` and
   `satweatherlat`/`satweatherlon` (case-insensitive) to `SATweatherlat`/`SATweatherlon` at both EV_SETTING emit
   points (`settingStuff.ino:1572` and the snapshot, `RemoteTelemetryDevice.h:1617`). The snapshot skips an old ini
   key when the new key is present, so dual-write never gives two pairs. The debug lines that print the field name
   as received (`restAPI.ino:5010-5014`, `settingStuff.ino:952`) stay as they are: no decoder or dashboard parses
   them. Rounding to 0.1 degree works on the name ending (`diagNameIsLocation`, `localRecording.h:75-80`) and
   covers every spelling.
4. **Onboarding and place.** The general wizard always has a location step (confirm the current location or change
   it), with or without SAT. The location gets its own card in the existing Settings category `system`, with no new
   rail item, outside the SAT lock. The SAT Weather topic keeps its weather toggle and the "Set up a source" path, and
   gets a pointer row "Open in Settings" to that card, through the existing scroll-and-focus seam
   (`selectSettingsCat`/`consumeReveal`, `data/v2.js:5224-5247` at origin/dev b27911888; the BLE (Bluetooth Low Energy) card uses it the same
   way). The card lands before the SAT page drops its Location row, so no state exists without a place to set the
   location. Source: otgw-ux-designer's recommendation (2026-12-10, `OTGW-field-data/ux-satnav-2026-12-09/PROPOSAL.md`
   section 13), taken over here; the copy of the step and of the "telemetry needs a location" dialog follows from the
   web UI task.
5. **Opt-out only while remote telemetry is off (B1).**
   - "Do not use a location" is offered only while remote telemetry is off.
   - Switching remote telemetry on asks for a location first: the location dialog comes before the ADR-299 consent
     dialog, and without a location telemetry stays off.
   - Cancelling the location dialog on the way to the consent dialog means "not now": telemetry stays off and it does
     not count as the final "No" of ADR-299, because the consent dialog was never reached. Robert chose this on
     2026-12-10 (see Open Questions).
   - A unit that already runs telemetry without a location gets the location dialog at the next web UI visit;
     telemetry keeps running meanwhile.
   - This is enforced in the web UI only. A REST client or a hand-edited ini can still combine the opt-out with
     telemetry on; the API documentation says so.
   - Setting the opt-out clears the location to 0,0 in `updateSetting()`, so every path behaves the same; ADR-337
     then sends null to the device record.
6. **A change applies at once**, on every path: RAM, the sun calculation, a new weather fetch for the new place
   within 60 s, an EV_SETTING item under the old wire name, and the device-record resync of ADR-337. A change to 0,0
   (cleared, or the opt-out) starts no fetch: the existing guard stays (`SATweather.ino:480-483`, `:634`), now
   reading `settings.location`. The cached weather of the old place then ages out as it does today; boiler control
   does not change.
7. **Rollout order.** PocketBase schema first, dashboard second, firmware third; each in-between state works.

## Decision Contract

### Must

- Keep `SATweatherlat` and `SATweatherlon` as the EV_SETTING field names, and `sat/weather_lat|lon` as MQTT topics.
- Translate the field name at both EV_SETTING emit points with one shared function.
- Read the old ini keys as aliases, let the new key win explicitly, and dual-write both in 2.0.x.
- Clear the location to 0,0 in `updateSetting()` when the opt-out is set.
- Reschedule the weather fetch within 60 s of a location change.

### Must Not

- Emit `locationlat` or `locationlon` in an EV_SETTING item or as an MQTT topic.
- Raise `consent_ver` for this change (same category, same rounding; ADR-302 Decision 2).
- Lock the location behind the SAT switch.

### Exceptions

- None.

### Verification

- Host tests on the real `updateSetting()` and snapshot code: via the new key, the REST alias in lower case and the
  MQTT command, the EV_SETTING field is exactly `SATweatherlat`/`SATweatherlon` at 0.1 degree and decodes with
  `tools/remote-telemetry/otrec.py`; a mutant that emits `locationlat` goes red; an ini with both keys gives one pair.
- Host test: an ini written by the new firmware, read by the parser at origin/dev e737f1596, gives the same location.
- Host test: a location change reschedules the weather fetch within 60 s (red on e737f1596); a change to 0,0
  starts no fetch.
- `tests/remote_telemetry_privacy_sample.cpp`, `tests/test_sat_weather_location_mqtt_3016.py`,
  `tests/test_sat_static_echo_3129.py`, `tests/test_location_optout_setting.py` and
  `tests/test_sat_sun_elevation.py` stay green.
- Tasks: TASK-3341, TASK-3342, TASK-3343.

## Alternatives Considered

- **Keep the SAT keys and only move the UI.** The smallest change and no migration. Not chosen: Robert chose the
  rename to `settings.location` in 2.0.0 (A1). With the wire mapping the rename stays internal, so its cost is the
  alias and dual-write code.
- **Rename on the wire too** (`locationlat` in EV_SETTING, new MQTT topics). Rejected: old dashboards, the 30-day
  series and Home Assistant automations would lose the location; this is what Robert's 23:47 constraint forbids.
- **Opt-out also with telemetry on.** Not chosen: Robert chose B1.
- **No opt-out at all.** Rejected: ADR-318 keeps the opt-out for users who do not want any location stored.

## Consequences

**Positive:**

- A gateway without SAT has a location in remote telemetry and on the map (the tester's case).
- One place for the location, used by SAT and telemetry alike.
- Every existing decoder, dashboard and Home Assistant automation keeps working unchanged.

**Negative:**

- Alias, dual-write and name-translation code, and two key pairs in settings.ini during 2.0.x. The dual-write stays
  until a later ADR removes it.
- Enforcement in the web UI only: a REST client can switch telemetry on without a location. Documented, not
  blocked.
- A unit that runs telemetry without a location keeps doing so until its user opens the web UI.

## Open Questions

- [x] Robert: does cancelling the location dialog on the way to switching telemetry on count as "not now" (telemetry
  stays off, no final ADR-299 "No"; the architect's reading), or as the ADR-299 "No"?
  Answered by Robert, 2026-12-10, interactive at about 07:49 (estimate, BlueFlame relay) in the BlueFlame session,
  relayed verbatim by the coordinator: "A: Niet nu (Recommended)". Cancelling means "not now": no ADR-299 "No" and
  no extra web UI code.
- [x] Robert: accept this ADR once the host tests of the firmware task are green and the bench has passed.
  Answered by Robert, 2026-12-10, interactive 07:45 in the BlueFlame session, relayed verbatim by the coordinator:
  "Accepteren (Recommended)". He accepts the decision now, before the implementation; the host tests and the bench
  stay acceptance criteria of TASK-3341, TASK-3342 and TASK-3343.

## Related Decisions

- ADR-318: amended. Decision 5 (keys) gets the new key names with the old ones as aliases; Decision 6 (opt-out)
  becomes "only while telemetry is off" and clears the location; the wizard step is no longer conditional.
- ADR-299: amended. The location dialog comes before the consent dialog.
- ADR-302: unchanged; `consent_ver` stays.
- ADR-051: the new `location` section follows its two-level settings structure.
- ADR-337: the device record carries the location and every change reaches it.

## References

- Robert's words and choices: coordinator relay 2026-12-09 23:31-23:47 (CLI, interactive), approval "Akkoord, maak
  ADR's en taken".
- `src/OTGW-firmware/settingStuff.ino:440-441`, `:952`, `:1325-1326`, `:1572`; `RemoteTelemetryDevice.h:752-760`,
  `:1602-1623`, `:1829-1831`; `SATcontrol.ino:3525-3529`, `:5307-5308`, `:5858-5859`; `SATweather.ino:480-483`,
  `:612`, `:630-636`; `MQTTstuff.ino:662-672`; `restAPI.ino:5010-5014`; `localRecording.h:75-80`; `data/v2.js:5365`,
  `:5368`, `:9096-9098`, `:9388-9389` (origin/dev e737f1596).
- Dashboard `app/dashboard/stats.py:82-89`, `jobs.py:371-379` (OTGW-dashboard bdc17ea).
- Tasks: TASK-3341 (firmware), TASK-3342 (web UI), TASK-3343 (PocketBase and dashboard); T0, the dashboard reading
  EV_SETTING, is with the dashboard-builder.
