---
id: "ADR-337"
title: "The remote telemetry device record carries the location at 0.1 degree and every location change reaches it (amends ADR-302 and ADR-318)"
status: "Accepted"
date: "2026-12-10"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-302"
  - "ADR-318"
  - "ADR-336"
  - "ADR-401"
topics:
  - "remote-telemetry"
  - "location"
  - "device-record"
  - "retention"
aliases:
  - "devices.lat"
  - "device record location"
  - "location resync"
components:
  - "Location field of the remote telemetry device record and its resync"
symbols:
  - "remoteTelemetryLocSynced"
  - "remoteTelemetryFwSynced"
  - "remoteTelemetryLogin"
  - "remoteTelemetryUpload"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-337 The remote telemetry device record carries the location at 0.1 degree and every location change reaches it (amends ADR-302 and ADR-318)

## Status

Accepted, 2026-12-10. Guideline-level (ADR-080): to be checked by the host tests and the PocketBase test named under Verification, no `evaluate.py` gate.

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
    reason: "Robert accepted interactively 07:45 via the BlueFlame session, relayed by the coordinator: \"Accepteren (Recommended)\"; Decision 5 (30-day null) agreed at about 07:51: \"Akkoord, 30 dagen (Recommended)\""
    changed_via: adr-kit lifecycle
```

## Context

The remote telemetry device record (`devices` in PocketBase) does not hold a location, and the gateway only keeps
its label, firmware and board current.

- **Schema.** `uid`, `label`, `fw`, `board`, `blocked`, `mode`, `flags`, `mode_until`, `mode_note`, `updated`; no
  location (`tools/remote-telemetry/pocketbase/pb_migrations/1763100000_otgw_recorder.js:28-40`). The gateway may
  update its own record (`updateRule`, `:21-22`).
- **Sync today.** After a login the gateway PATCHes `label` (empty), `fw` and `board` once per boot
  (`RemoteTelemetryDevice.h:1054-1061`, flag `remoteTelemetryFwSynced` at `:243`). The login reply already counts
  as synced when the record holds the running firmware (`:1023-1024`). The token refresh every 15 minutes does not
  PATCH (`:1070-1084`).
- **Upload loop.** A record closes every 60 s (`REMOTE_TELEMETRY_INTERVAL_MS`, `:226`) and is sent at most every 2 s
  (`:1838`) on the TLS connection of `remoteTelemetryUpload()` (`:1869`). With the upload off the task does not
  connect at all (`:1889`), and `remoteTelemetryEvSetting()` records nothing while capture is inactive (`:752-753`).
- **Retention.** The hourly hook deletes batches older than 30 days and nothing else (`pb_hooks/retention.pb.js:2-8`).
  The consent text promises: "Data that was already sent stays on the server until it is deleted after 30 days"
  (`data/v2.js:220`). ADR-302 Decision 3 rounds the location to 0.1 degree; Decision 2 raises `consent_ver` only for
  a new category. ADR-318 Decision 7 says that ADR "adds no field".

Robert's requirements (2026-12-09, relayed verbatim by the coordinator):

- 23:34: "Als de locatie veranderd wordt, moet dat altijd doorgegeven worden aan de device registratie van remote
  telemetry."
- 23:38: "Make sure to refresh device location when it comes in through the API."
- His choice C1 in the coordinator's interactive question: "Ja, velden in het devices-record" (0.1 degree, null =
  not set, resynced on every change). He accepted that this value may live longer than the batches.
- After approving the compatibility proposal (interactive; relayed at 23:59 by the laptop clock, the relay time, not
  his own time): "Als de locatie van een unit aangepast wordt, moet dit altijd
  doorgegeven worden aan remote telemetry als dat aanstaat."

## Decision

The device record gets `lat` and `lon` at 0.1 degree, and every location change on a gateway with remote telemetry
on reaches that record through its own PATCH, retried until it succeeds.

1. **Schema.** `devices.lat` and `devices.lon`: number, nullable, 0.1 degree, null = not set. An additive
   migration, deployed before the firmware (ADR-336 rollout order). Existing records start at null.
2. **A generation counter, bumped on every path.** `remoteTelemetryLocGen` goes up on every location change through
   any path (web UI, REST including the alias keys, MQTT (Message Queuing Telemetry Transport) command, opt-out) and when remote telemetry is switched on.
   `remoteTelemetryLocSyncedGen` holds the generation the device record is known to have; at boot the two differ.
   The telemetry task reads the generation first, then the coordinates, sends them, and on a confirmed reply sets
   the synced generation to the one it read. A change that lands during a running PATCH (the setter runs on the loop
   task or async_tcp, the PATCH on the telemetry task) leaves the two unequal, so the new value is sent too; a single
   bool flag would lose it. A settings.ini upload applies only after a reboot (`settingStuff.ino:27-51`), so it is
   covered by the boot.
3. **Its own PATCH, confirmed by its echo.** While the generations differ, the gateway sends `{"lat":x,"lon":y}`
   with 1 decimal, or `{"lat":null,"lon":null}` when the location is 0,0 or opted out, as a separate PATCH with
   `?fields=id,lat,lon` on the upload connection after the batch. It counts as synced only when the reply echoes the
   sent values: a server that ignores unknown fields answers 200 without them and stays unsynced. The PATCH is never
   merged into the label/firmware/board PATCH, so a server without the new fields cannot break that sync. The login
   reply and every token refresh (both run `remoteTelemetryTakeAuth()`, `:1019-1026`, called at `:1050` and `:1080`)
   compare the record's `lat`/`lon` with the current values: equal marks the current generation synced without a
   PATCH, as for the firmware (`:1023-1024`); different marks it unsynced. Any drift between gateway and record
   therefore heals within one refresh interval (15 minutes, `:997`).
4. **What "always" means.**
   - Telemetry on and the collection point reachable: the PATCH goes out with the next upload, within 120 s of the
     change (one 60 s record plus the 2 s upload gap, with margin).
   - No answer, 5xx or 401: the flag stays false and the PATCH rides on the next upload, under the existing upload
     backoff.
   - Unit offline or collection point down: the change waits in the flag; the first successful upload after the
     return sends it.
   - Reboot: the generations start unequal, so the first upload after boot sends the current value unless the login
     reply already holds it. Nothing is written to NVS (non-volatile storage, the flash key-value store) for this; the boot itself restores the pending state.
   - Any other 4xx, or a 200 whose echo lacks the values (for example a schema without the fields): no retry until
     the next token refresh, a counter `loc_sync_fail` in the telemetry status, and a debug line. A server that
     cannot store the value gets at most four tries an hour, not one a minute.
   - Telemetry off: nothing leaves the unit (no connection at `:1889`). When telemetry is switched on later, the first
     sync sends the current location, also when it changed while telemetry was off; the session-start snapshot
     (`:894`) carries it under the old wire names of ADR-336.
5. **Retention keeps the 30-day promise.** The hourly retention job also sets `lat` and `lon` to null for every
   device whose newest batch is older than 30 days, and a deletion on request (ADR-302) nulls them too. While a
   gateway is active the same location is in its batches anyway (the snapshot), so the record holds nothing the
   batches do not. `consent_ver` stays as it is.
6. **The dashboard** reads `devices.lat`/`lon` next to the old wire names (EV_SETTING `SATweatherlat` in any case and
   `mqtt_pub` `weather_lat|lon`); the newest value wins, 0,0 counts as null, and a missing field counts as null.
7. **Field list.** `docs/telemetry/field-list.md` lists `devices.lat`/`lon`; its version line moves, `consent_ver`
   does not (same category, same rounding).

## Decision Contract

### Must

- Send the location in its own PATCH, with 1 decimal, or null for 0,0 and for an opted-out gateway.
- Bump the location generation on every location change and at telemetry switch-on; record as synced only the
  generation that was read before the send.
- Count a PATCH as synced only when the reply echoes the sent values.
- Compare the record's values at every login and token refresh.
- Keep retrying after a network failure, 5xx or 401, under the existing backoff.
- Null `devices.lat`/`lon` 30 days after a device's newest batch, and on a deletion request.

### Must Not

- Merge the location into the label/firmware/board PATCH.
- Track the sync state in a single bool that the reply can set after a newer change.
- Send anything while remote telemetry is off.
- Raise `consent_ver` for this field.
- Retry a non-auth 4xx every minute.

### Exceptions

- None.

### Verification

- Host test calling the real `updateSetting()`, snapshot and sync code, for every path (web UI POST (the HTTP write method), REST with the
  alias keys, MQTT command, settings.ini upload plus reboot, opt-out, boot with a changed ini): with telemetry on it
  yields the EV_SETTING item under the old name and a PATCH body with 1 decimal or null; with telemetry off it yields
  neither; red on origin/dev e737f1596 for the device-record part.
- Host test of the failure cases: no answer and 5xx keep the state unsynced; a non-auth 4xx and a 200 without the
  echoed values count `loc_sync_fail` and wait for the next refresh; a login or refresh reply with equal values sends
  no PATCH; a reply with other values triggers one; a change during a running PATCH is sent afterwards.
- PocketBase test of the retention rule and of the migration on a copy of the schema.
- Bench: a change through the web UI, REST and MQTT shows in the device record within 120 s.
- Tasks: TASK-3341 (firmware), TASK-3343 (PocketBase and dashboard).

## Alternatives Considered

- **Location in the label/firmware/board PATCH.** Fewer requests. Rejected: a 400 from a server without the fields
  would also stop the firmware and board sync.
- **A single bool sync flag**, like `remoteTelemetryFwSynced`. Simpler. Rejected: a reply that arrives after a
  newer change would mark the newer value as sent; the firmware value never changes within a boot, the location does.
- **Persist the flag in NVS.** Rejected: the boot-time comparison with the login reply gives the same result without
  a flash write per change.
- **No device field, location only in the batches.** Rejected: Robert chose C1, and a gateway whose snapshot fell
  outside the window would have no map position.
- **Keep the device value without a time limit**, which Robert accepted. Not chosen: the consent text promises 30
  days (`data/v2.js:220`), so it would need a new text and a higher `consent_ver`, which asks every user again. The
  30-day null keeps the promise at the cost of one more UPDATE in the hourly job. Robert agreed to the 30-day null on
  2026-12-10 (see Open Questions).

## Consequences

**Positive:**

- The map shows every active gateway with a location, independent of SAT.
- A location change reaches the collection point within 120 s when telemetry is on, and after any outage or reboot.
- Old firmware and old dashboards are not affected: the field is additive.

**Negative:**

- One more PATCH per location change and per boot where the values differ.
- The retention job gains an UPDATE on `devices`; the deletion procedure gains a step.
- The dashboard reads two sources and must order them by time.
- Until the schema is live a new gateway counts `loc_sync_fail` once per login. The rollout order avoids it.

## Open Questions

- [x] Robert: accept this ADR once the host tests of the firmware and dashboard tasks are green and the bench has
  passed. Note: it narrows the retention he accepted to 30 days after the newest batch, so the consent text stays
  true.
  Answered by Robert, 2026-12-10, interactive in the BlueFlame session, relayed verbatim by the coordinator: 07:45
  "Accepteren (Recommended)", and at about 07:51 (estimate, BlueFlame relay), with the full text of Decision 5 shown
  (the device location emptied 30 days after the newest batch, also on a deletion request): "Akkoord, 30 dagen
  (Recommended)". He accepts the decision now, before the implementation; the host tests and the bench stay
  acceptance criteria of TASK-3341 and TASK-3343.

## Related Decisions

- ADR-302: amended. A new field `devices.lat`/`lon` in the same location category, rounded to 0.1 degree, under the
  30-day promise; `consent_ver` stays.
- ADR-318: amended. Decision 7 ("adds no field") no longer holds: the location now has a device-record field.
- ADR-336: the location as a general setting and its unchanged wire names.
- ADR-317: the upload backoff this sync rides on.

## References

- Robert's words and choices: coordinator relay 2026-12-09 23:34, 23:38, C1, and the sixth requirement after the
  approval.
- `src/OTGW-firmware/RemoteTelemetryDevice.h:226`, `:243`, `:752-753`, `:894`, `:1023-1024`, `:1054-1061`,
  `:997`, `:1018-1026`, `:1050`, `:1070-1084`, `:1838`, `:1869`, `:1889`; `settingStuff.ino:27-51`; `data/v2.js:220` (origin/dev e737f1596).
- `tools/remote-telemetry/pocketbase/pb_migrations/1763100000_otgw_recorder.js:21-40`;
  `tools/remote-telemetry/pocketbase/pb_hooks/retention.pb.js:2-8`.
- Tasks: TASK-3341 (firmware), TASK-3342 (web UI), TASK-3343 (PocketBase and dashboard).
