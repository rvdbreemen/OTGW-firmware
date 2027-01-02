# Breaking Changes Log

This document is the cumulative log of breaking changes from **v1.0.0** onwards. Always check this file before upgrading your firmware if you skip versions, especially if you rely heavily on custom automations via MQTT or precise data structure parsing directly from the REST API endpoints.

---

## v1.8.2

**No breaking changes versus v1.8.1.** One fix only: one older admin route now makes the same request checks as the other admin routes.

## v1.8.1

**No breaking changes versus v1.8.0.** One fix only: the OpenTherm bus liveness in PS=1 summary mode (GH #753).

## v1.8.0

**No MQTT topic renames, no REST API removals and no change of existing settings versus v1.7.11.** One new setting, `MQTThaforceupdate`, is off by default. Some behaviour changes can affect your Home Assistant or your scripts.

### Behaviour changes

- **Home Assistant entities can disappear once after the update** (TASK-3577). The firmware removes the discovery messages of OpenTherm IDs it has not seen on your bus, except ID 0 and ID 27. This starts after 1 hour of uptime, or after 24 hours when the bus history file is missing. An ID that appears later is announced again.
- **With `PS=1`, an entity that does have a value can be away for a while** (TASK-3577). In that mode the firmware does not see separate OpenTherm messages. If the clean-up runs shortly after the daily discovery check or a longer MQTT outage, it can remove such an entity. The next `PS=1` summary announces it again.
- **The daily discovery check announces only IDs your bus carried** (TASK-3475). `POST /api/v2/discovery/republish` still announces every ID.
- **The four S0 entities exist only while the S0 counter is on** (TASK-3475, TASK-3577).
- **The firmware sends no `PR=` queries of its own while a client is connected to port 25238** (TASK-3444). In that time it does not refresh the gateway mode, the PIC temperature sensor and the PIC settings by itself. Answers to the client's own `PR=` queries are still used. Opening the PIC page or `GET /api/v2/pic/settings` still reads the PIC settings, at most once per 5 minutes; during such a readout, about 45 to 90 seconds, the client can see answers it did not ask for.
- **A client on port 25238 that accepts nothing for 10 seconds is disconnected** (TASK-3444). A slow client loses whole lines instead of parts of lines; a line longer than 128 characters can still be cut.
- **The flash tools take the newest stable 1.x release when they download** (TASK-3117), no longer the release that GitHub marks as "Latest". `flash_otgw.bat` and `flash_otgw.sh` ask for the port when they are not sure (TASK-3715).
- **Additions only**: `C2=` and `H2=` are accepted by the REST API, the boot commands and the command bar (TASK-3477, TASK-3706), and `POST /api/v2/discovery/cleanup` starts the clean-up by hand (TASK-3577).

---

## v1.7.11

**No breaking changes versus v1.7.10.** One fix in the OpenTherm log (line timestamps and order); no MQTT topic renames, no REST API removals, no settings-format changes, and no migration on upgrade.

---

## v1.7.10

**No breaking changes versus v1.7.9.** One fix in the web file handler; no MQTT topic renames, no REST API removals, no settings-format changes, and no migration on upgrade.

---

## v1.7.9

**No breaking changes versus v1.7.8.** One new setting (`wififorce11g`, force WiFi 802.11g) with a default that keeps today's behaviour; no MQTT topic renames, no REST API removals, and no migration on upgrade.

---

## v1.7.8

**No breaking changes versus v1.7.7.** No MQTT topic renames, no REST API removals, no settings-format changes, and no migration on upgrade.

### Behaviour changes

- **`TP=` commands are no longer replaced in the command queue** (TASK-1431). A new command still replaces a waiting one with the same two-letter code, except `TP=`: each `TP=` now waits its turn behind the others.
- **A command the PIC refuses counts as dropped** (TASK-1442). An answer such as `ZZ: NG` or `PR: BV` used to remove the command as if it were confirmed and set `command_retry_exceeded` back to `OFF`. It is now published on `otgw-firmware/command_dropped`, counted in `cmd_dropped`, turns `command_retry_exceeded` `ON`, and is not retried.
- **The WiFi radio stays on** (TASK-1261). Modem-sleep is switched off after every connect, which uses somewhat more power.
- **The ESP8266 automatic WiFi connect at power-up is switched off in flash** (TASK-1301). The firmware now connects once by itself, with its hostname set.
- **A WiFi link without traffic triggers a reconnect, then a restart** (TASK-1248). Only after the router answered a ping once, and never while MQTT, a REST client or a port 25238 tool shows the network works.
- **Additions only**: MQTT topics `otgw-firmware/command_dropped` and `otgw-firmware/command_retry_exceeded`, keys `wifi_*` and `cmd_dropped` in `/api/v2/device/info`, and `configuration_url` in the Home Assistant discovery device block. Lines in `reboot_log.txt` can carry a reason after the reset cause.

---

## v1.7.7

**No breaking changes versus v1.7.6.** No MQTT topic renames, no REST API removals, no settings-format changes, and no migration on upgrade. The new PIC Temperature Sensor setting starts off.

### Behaviour change: the two rate-limited endpoints allow a burst of 2 (ADR-098, TASK-1188)

`/api/v2/otgw/otmonitor` (with its alias `/api/v2/otgw/telegraf`) and `/api/v2/device/time` were limited to one request per window. They now allow a burst of 2 at the same sustained rate, so a client that polls as fast as it can still gets one request per window, plus the burst. A 429 answer also carries `retry_after` (seconds) in its `application/problem+json` body, with the same value as the `Retry-After` header, and `RateLimit-Policy` reports a quota of 2. A client that only counted on the header is unaffected.

---

## v1.7.6

### Breaking: port 25238 accepts two clients again, with one writer at a time (ADR-097, TASK-1167)

v1.7.5 limited the OTmonitor bridge on port 25238 to one client. v1.7.6 has two slots again, under a write floor that keeps the two clients' commands apart.

**What changes.** Two clients can connect at the same time, for example the Home Assistant OpenTherm Gateway integration and OTmonitor. Both receive everything the PIC sends. Only one client at a time can send to the PIC: it keeps that right until it has been quiet for 100 ms, and the other client's command waits and then goes through whole. Once a client sends a non-text byte, as during an OTmonitor PIC upgrade, it keeps the right until it has been quiet for 3 seconds. Every byte still reaches the PIC exactly as sent.

**Who is affected.** A tool that was refused on v1.7.5 because another client held the port now gets in. A command can be delayed by up to 100 ms after the other client's last byte. A third connection is refused, unless it comes from the address of an already connected client, which it then replaces.

**What to watch for.** Tools that assume they are alone on the line, such as the `pyotgw` library behind the Home Assistant integration, can be confused by answers to the other tool's commands, most visibly while they connect. `/api/v2/device/info` and the Device Info page show `otgwstream_clients`, `otgwstream_client_ip` and `otgwstream_last_refused_ip`.

---

## v1.7.5

### Breaking: port 25238 accepts one client instead of two (TASK-1115)

The OTmonitor bridge on port 25238 now has a single connection slot. Previously it had two.

The port is a bidirectional serial link, and the library underneath has no per-client stream identity: the read path serves whichever connected client happens to have data. Two clients writing at the same time spliced their bytes into a single command stream toward the PIC, so one client's partial line could concatenate with another's into a malformed command. Within one client the order always held; between clients it did not. A single slot removes that failure mode outright.

**Who is affected.** The second slot existed for the "Home Assistant plus one debug consumer" case, and the library cannot tell a reader from a writer, so a passive second consumer is refused as well. If you run the Home Assistant OpenTherm Gateway integration and OTmonitor (or any second tool) against port 25238 at the same time from different addresses, the second connection is now refused.

**What still works.** A reconnect from the same address takes the session over, so a client that crashed or was killed reclaims the port immediately instead of waiting for a timeout. A single client, which is the normal setup, is unaffected.

**If this affects you**, report it in `#beta-testing` on Discord. Serving one writer alongside several readers is possible, but it needs a per-client read API in the library and a change to every caller, and whether that work is justified depends on how many people are in this situation.

### Behaviour change: origin enforcement is now active on protected routes (TASK-1100, ADR-054, ADR-056)

`collectHeaders()` registered only `If-None-Match`, so the same-origin check could never read `Origin` or `Referer` and always passed. Both headers are now collected, which turns origin enforcement on for every route that calls `checkHttpAuth()`, and a `CORS` preflight no longer short-circuits authentication on those routes.

This only engages on a gateway that has an admin password set. A passwordless gateway, which is the default, is unaffected. Custom tooling that posts to a protected route from a different origin against a password-protected gateway will now receive HTTP 403.

### Behaviour change: configured boot commands are sent up to three seconds later (TASK-1121)

Boot commands used to be queued at the end of `setup()`. They are now queued once the PIC has identified itself, or after three seconds if it never does, so the firmware can tell a diagnose PIC (whose menu reads them as keystrokes) from a gateway. They were already queued rather than written directly to the serial port, and the queue only drains from the same one-second task, so the change to when the PIC actually sees them is smaller than the change to when they are queued.

### Data change: the bundled PIC images are now gateway 6.8 and diagnose 2.2 (TASK-1122)

The filesystem image shipped gateway 6.6 and diagnose 2.1 and now ships the current upstream versions. This changes only what a fresh flash starts with; it does not flash your PIC. Upgrading the PIC remains an explicit action in the web interface.

---

## v1.7.4

**No breaking changes versus v1.7.2.** No MQTT topic renames, no REST API removals, no settings-format changes, and no migration on upgrade. This is a Home Assistant integration and OpenTherm decoding fix release.

### Behaviour change: "MQTT Home Assistant Reboot Detection" is deprecated (ADR-088)

The setting is no longer shown in the web interface and no longer affects behaviour. Detecting a Home Assistant restart now always requires observing it go offline first, which is what this setting used to switch off. Requiring the full offline-to-online transition also means a retained Home Assistant birth message, which some setups publish and the broker then replays on every reconnect, cannot trigger a republish on an ordinary reconnect. The setting is still read from and written to `settings.ini`, so existing configurations load unchanged and no migration is needed.

### Behaviour change: OpenTherm message IDs 128 to 133 decode differently

Message ids 131, 132 and 133 (the Remeha vendor messages) previously produced `Unknown message` and no entity; they now decode and gain three Home Assistant sensors. Ids 128 to 130, which are unassigned OEM ids, previously produced label-less output because they were being decoded as if they were the Remeha messages; they no longer do. Automations that parsed the label-less 128 to 130 output are the only thing affected, and that output was never meaningful.

---

## v1.7.2

**No breaking changes versus v1.7.1.** No MQTT topic renames, no REST API removals, no settings-format changes, and no migration on upgrade.

### Behaviour change: two REST endpoints are rate-limited to 1 request per second (ADR-086)

`/api/v2/otgw/otmonitor` and `/api/v2/device/time` now enforce a 1 request per second budget per caller. A caller over budget receives HTTP `429` with an RFC 9457 `application/problem+json` body instead of the data. These are the two endpoints the web UI polls, and the UI was changed in the same release to stay well inside the budget.

Impact is limited to custom tooling: a script or a Home Assistant REST sensor polling either endpoint faster than once per second will start seeing `429`. Slow the poll to 1 second or handle the response. Every other REST endpoint is unaffected, and the Home Assistant integration path is MQTT, not REST polling, so standard HA setups see no change.

### Behaviour change: MQTT discovery-verify readback removed (ADR-087, supersedes ADR-062)

The automatic discovery-verify that subscribed to `homeassistant/+/<node>/#`, counted retained configs, and republished what it believed was missing, is removed. It leaked heap through a false-missing to republish loop that re-armed hourly. The daily auto-heal is now an unconditional, heap-gated drip republish of the retained discovery configs, and the hourly first-run retry is deleted.

No user-facing configuration changes and no topics change shape. The visible difference is that discovery self-healing is now time-based (a daily drip) rather than triggered by a verify result, so a manually cleared retained config heals on the next drip rather than within the hour.

---

## v1.7.1

**No breaking changes versus v1.7.0.**

A Home Assistant integration release. All new entities (unified off/heat/cool climate, `hvac_mode` / `hvac_action` sensors, gateway-mode and OTGW-connected binary-sensors, uptime / unsupported-message-id / fragskip sensors) are additive auto-discovery topics. No MQTT topic renames, REST API changes, or settings-format changes.

---

## v1.7.0

**No breaking changes versus v1.6.1.**

Several internal buffer-size constants were tightened during the RAM optimization pass (for example `OT_TOPIC_LEN` 50 to 40, `MQTT_ID_MAX_LEN` 96 to 48, `sTimezone` 65 to 48, the MQTT namespace and OpenTherm log buffers). Each was sized with verified headroom above the longest real value it holds, and persisted settings are read with bounded `strlcpy`, so no stored configuration is truncated on upgrade. No MQTT topic, REST API, or settings-format change.

---

## v1.6.1

### Behaviour change: MQTT on-change publishing is the default (ADR-081)

On-change publishing is now enabled by default. Fresh installs use `MQTTonChangePublishing=true` with `MQTTinterval=60`, so changed OpenTherm values still publish immediately while unchanged values refresh once per minute instead of on every repeated frame.

During the first settings load after upgrade, a config that still has `MQTTinterval=0` (the pre-1.6.1 publish-every-frame default) is migrated once to `60` and persisted; the new `MQTTonChangePublishing` key defaults to `true` when absent.

**Who is affected:** users or custom consumers that relied on every repeated OpenTherm frame being republished to MQTT.

**Migration:** none needed for the new default. To keep legacy every-message publishing, untick **Publish on change** in Settings > MQTT (or set `MQTTonChangePublishing=false`), which also sets the interval to `0`.

---

## v1.6.0

### Breaking: HA entity availability reflects MQTT link, not OT-bus liveness (ADR-074)

HA entity availability (`avty_t`) now reflects the ESP-to-MQTT link (birth/LWT) instead of OpenTherm-bus liveness. Entities like `DHW Control` and `Thermostat` will no longer go `unavailable` when the boiler stops responding on the OT bus; they only become `unavailable` when the MQTT connection itself drops.

OT-bus liveness is now reported exclusively on the dedicated `otgw_connected` binary sensor.

**Who is affected:** users with automations that trigger on HA sensor entities going `unavailable` as a proxy for "boiler is unreachable." These automations must be migrated to trigger on the `otgw_connected` sensor instead.

**Who is not affected:** users who monitor the dedicated `otgw_connected` sensor (already the recommended approach), or users who do not use OT-bus liveness as an automation trigger.

### Breaking: `resetgateway` MQTT command requires payload `"1"` (TASK-661)

The `resetgateway` MQTT command now requires payload `"1"`. Commands with any other payload are logged and ignored. The command is also rate-limited to one PIC reset per 5 seconds.

**Who is affected:** custom automations that send a `resetgateway` command with an empty payload or any value other than `"1"`. Update the automation payload to `"1"`.

**Who is not affected:** Home Assistant automations using the HA-discovery `button` entity for the PIC reset. The discovery config already specifies `payload_press: "1"` so these automations are unaffected.

---

## v1.5.0

### Breaking: MQTT source-topic shape changed to sibling-suffix (ADR-070, ADR-071)

When the `Separate Sources` setting (`bSeparateSources`) is enabled, the per-source variant topics for dual-source OpenTherm message IDs (for example `TSet`, which is written by the thermostat and echoed by the boiler) have changed shape.

**Old shape (v1.4.x, nested children):**

```
<topTopic>/value/<uniqueid>/TSet           (canonical)
<topTopic>/value/<uniqueid>/TSet/thermostat
<topTopic>/value/<uniqueid>/TSet/boiler
```

**New shape (v1.5.0, sibling-suffix):**

```
<topTopic>/value/<uniqueid>/TSet           (canonical, unchanged)
<topTopic>/value/<uniqueid>/TSet_thermostat
<topTopic>/value/<uniqueid>/TSet_boiler
```

The same suffix rule applies to the HA discovery topics:

```
homeassistant/sensor/<id>/TSet/config           (canonical, unchanged)
homeassistant/sensor/<id>/TSet_thermostat/config  (was TSet/thermostat/config)
homeassistant/sensor/<id>/TSet_boiler/config      (was TSet/boiler/config)
```

Note: the nested discovery topic shape (`TSet/thermostat/config`) was silently rejected by HA's `TOPIC_MATCHER` regex at all times, so `bSeparateSources` source-variant entities never registered in HA under v1.4.x. The sibling-suffix shape is what actually makes those entities appear in HA for the first time.

**What breaks:**

- Any manual HA YAML sensor configuration, Node-RED flow, or Grafana dashboard that subscribes to `<topTopic>/value/<uniqueid>/<msgid>/thermostat` or `<topTopic>/value/<uniqueid>/<msgid>/boiler` (the old nested state topics). These subscriptions will receive no new data after upgrading.
- Any MQTT wildcard subscription that relied on the nested child structure will need to be updated to match the new suffix pattern.

**Migration:**

1. If you use HA MQTT auto-discovery (`bSeparateSources=true`): no action required. HA's subscription logic picks up the new `state_topic` value from the updated discovery payload automatically on the next firmware boot (ADR-067 republishes discovery at boot). The source-variant entities will appear in HA for the first time as working entities.
2. If you have manually configured YAML sensors pointing at `<topTopic>/value/<uniqueid>/<msgid>/thermostat` or `<topTopic>/value/<uniqueid>/<msgid>/boiler`: update the `state_topic` values to use the underscore-suffix form (`<msgid>_thermostat`, `<msgid>_boiler`).
3. Clear zombie retained values left at the old nested state-topic paths. The firmware no longer publishes there. On mosquitto: `mosquitto_pub -t '<topTopic>/value/<uniqueid>/<msgid>/thermostat' -r -n` and the same for `/boiler`.
4. Clear zombie retained discovery configs at the old nested discovery paths. They were already invisible to HA (rejected before registration), but topic browsers display them. On mosquitto: `mosquitto_pub -t 'homeassistant/sensor/<id>/<msgid>/thermostat/config' -r -n` and the same for `/boiler/config`.

---

### Breaking: /gateway sub-topic removed (TASK-538)

The per-message-ID sub-topic `/gateway` has been removed.

**Old topic (v1.4.x):**

```
<topTopic>/value/<uniqueid>/<msgid>/gateway
```

**New equivalent (v1.5.0):**

```
<topTopic>/value/<uniqueid>/<msgid>
```

The canonical base topic now carries the value that was previously published on the `/gateway` sub-topic. There is no longer a `/gateway` child topic at all.

**What breaks:**

- Any automation, subscription, or integration that reads from `<topTopic>/value/<uniqueid>/<msgid>/gateway` will receive no new data after upgrading.

**Migration:**

Update every subscription and `state_topic` reference that ends in `/<msgid>/gateway` to use `/<msgid>` instead (drop the `/gateway` suffix). On mosquitto, clear the stale retained value: `mosquitto_pub -t '<topTopic>/value/<uniqueid>/<msgid>/gateway' -r -n`.

---

### Breaking: HA discovery entity names changed to human-readable Title Case (ADR-072, TASK-572, TASK-573)

The `name` field in all HA MQTT discovery payloads has changed format.

**Old format (v1.4.x):** underscore-separated identifier string with hostname prefix, for example:

```
OTGW_TdhwSet
OTGW_Status_Master_Memberid_Code
OTGW_ElectricalCurrentBurnerFlame
OTGW_CHPumpOperationHoursg
```

**New format (v1.5.0):** human-readable Title Case with spaces, no hostname prefix, acronyms in canonical caps, for example:

```
DHW Setpoint
Status Master MemberID Code
Electrical Current Burner Flame
CH Pump Operation Hours
```

The `unique_id` field in every discovery payload is unchanged. HA uses `unique_id` for entity identity tracking, so existing automations and entity-ID references are not broken by the name change alone.

**What breaks:**

- The user-visible entity display name in HA updates on the next discovery cycle after flashing v1.5.0. This is cosmetic: the entity_id and unique_id are stable. Dashboards built on entity_id (for example `sensor.otgw_tdhwset`) continue to work without change.
- HA derives an initial `entity_id` from the `name` on first discovery for brand-new entities. If a user has renamed an entity inside HA and pinned it to the old generated entity_id, the rename is sticky and unaffected.
- If a user has a custom dashboard card that displays the HA `friendly_name` as a label and relied on the exact old string (for example `OTGW_TdhwSet`), the displayed label will change.

**Migration:**

For most users: no action required. The entity display names update automatically on the next discovery cycle.

If you want to clean up stale HA entity entries that carry the old names: remove them from the HA entity registry (Settings, Devices and Services, MQTT, find the OTGW device, remove stale entities), then trigger a discovery republish from the OTGW web UI or wait for the next firmware boot.

---

## 🛑 v1.4.2

### Breaking: heap diagnostic MQTT topic split from one JSON blob into 17 individual retained topics

In v1.4.1 the hourly heap diagnostic was published as a single retained JSON blob on:

```
<topTopic>/value/<uniqueid>/otgw-firmware/stats/heap
```

That topic is **removed** in v1.4.2. The same 17 metrics are now published as individual retained topics under:

```
<topTopic>/value/<uniqueid>/otgw-firmware/stats/<metric>
```

Each topic carries a plain ASCII decimal number. Metrics: `ws_drops`, `mqtt_drops`, `enter_low`, `enter_warning`, `enter_critical`, `drip_burst_skip`, `drip_cooldown_skip`, `drip_slowmode`, `free_heap`, `max_block`, `frag_pct`, `disc_verify_runs`, `disc_republish_triggered`, `disc_last_missing`, `disc_last_orphan`, `disc_published_topics`, `disc_last_verify_epoch`.

**Action required when upgrading from v1.4.1:**

- If your Home Assistant or Grafana setup subscribed to `<topTopic>/value/<uniqueid>/otgw-firmware/stats/heap` and used a `value_template` / JSON path to extract a field, replace that with a direct subscription to the corresponding `<topTopic>/value/<uniqueid>/otgw-firmware/stats/<metric>` topic. No JSON parsing needed.
- The old `.../stats/heap` topic is no longer published. If it still sits on your broker as a retained message, clear it manually or wait for broker expiry: the firmware will not overwrite it.
- Subscribe to `<topTopic>/value/<uniqueid>/otgw-firmware/stats/+` to receive all 17 metrics in one wildcard subscription.

### Additive: retained hostname-to-uniqueid mapping topic

A new retained topic exposes the human-readable hostname for each device:

```
<topTopic>/value/<uniqueid>/otgw-firmware/hostname
```

Published on MQTT (re)connect. This lets broker-explorers, multi-device dashboards, and troubleshooting scripts map a cryptic `<uniqueid>` (e.g. `otgw-a1b2c3`) back to the user-visible hostname (e.g. `zolder-otgw`). Additive only: no existing topic changes behavior.

---

## 🛑 v1.4.1

v1.4.1 is the first public release in the 1.4.x series (v1.4.0 was an internal development milestone that was never published).

### Breaking: LittleFS partition size changed from 1 MB to 2 MB

The upgrade to Arduino Core 3.1.2 changes the LittleFS partition size from 1 MB to 2 MB. **You must flash both the firmware binary and the filesystem binary in the same session.**

**Upgrading from v1.3.x (Arduino Core 2.7.4):**

If you flash only the firmware binary without flashing the filesystem binary, the OTGW will detect a stale 1 MB filesystem at the wrong partition offset. It will spend approximately 5 to 10 minutes reformatting the new 2 MB partition on first boot. During this time the device is unresponsive: the web UI is unreachable and MQTT stays offline. After the reformat completes, all settings are gone — MQTT broker, credentials, hostname, and every other setting resets to factory defaults. You must re-enter all settings manually after the first boot.

**Upgrading from v1.4.x (already on Arduino Core 3.1.2):**

If you skip the filesystem flash, the OTGW can still read existing settings but any setting change will silently fail to persist across reboots. Recovering from this state requires flashing the filesystem image.

**Correct upgrade procedure (applies to all upgrades):**
1. Download both `OTGW-firmware-*.ino.bin` and `OTGW-firmware-*.littlefs.bin` from the release.
2. Flash the **filesystem binary first** via the Web UI update page. Doing this before the firmware flash preserves your existing settings and avoids the first-boot reformat.
3. Flash the **firmware binary second**, immediately after, via the same update page.
4. Hard-refresh the browser (Ctrl+F5) after flashing.

**Recovery: if you already flashed in the wrong order (firmware before filesystem):**
The device spends approximately 5 to 10 minutes reformatting the 2 MB partition on first boot. It is unresponsive during that time — the web UI is unreachable and MQTT stays offline. After the reformat, settings reset to factory defaults. Flash the filesystem binary once the device becomes responsive again, hard-refresh the browser, and re-enter your settings manually via the Web UI.

### No other breaking changes

All MQTT topics, REST API endpoints, and settings format remain identical to `v1.3.5`. New additions are purely additive:

- `<topTopic>/value/<uniqueid>/otgw-firmware/stats/heap` is a new retained topic (additive). The `<uniqueid>` segment is automatically inserted by the publish namespace so multiple OTGWs on one broker cannot overwrite each other.
- Three new REST endpoints (`GET /api/v2/discovery`, `POST /api/v2/discovery/verify`, `POST /api/v2/discovery/republish`) do not replace or alter any existing endpoint.
- `MQTTdiscoveryAutoVerify` is a new setting (default `true`). On shared brokers or brokers with tight wildcard ACLs, set it to `false`.

See [RELEASE_NOTES_1.4.1.md](../RELEASE_NOTES_1.4.1.md) for the complete changelog covering all changes since `v1.3.5`.

---

## 🛑 v1.3.5

There are **no breaking changes** in `v1.3.5`. This release fixes the WiFi reconnection regression from v1.3.0 and adds MQTT uptime/version publishing. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.4`.

---

## 🛑 v1.3.4

There are **no breaking changes** in `v1.3.4`. This release fixes MQTT throttle slot suppression, adds Debug Info tooltips, renames "OTGW Connected" to "OpenTherm Active", and adds thermostat-only MQTT support. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.3`.

---

## 🛑 v1.3.3

There are **no breaking changes** in `v1.3.3`. This release adds PIC-less OTGW support and fixes dashboard display of unsupported OT values. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.2`.

---

## 🛑 v1.3.2

There are **no breaking changes** in `v1.3.2`. This is a bugfix release for the file explorer. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.1`.

---

## 🛑 v1.3.1

There are **no breaking changes** in `v1.3.1`. This is a stability and bugfix release. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.0`.

---

## 🛑 v1.3.0

There are **no new breaking changes** in `v1.3.0` regarding external behaviors, MQTT topics, REST endpoints, or settings format.

What changed in `v1.3.0` without breaking existing `v1.2.0` setups:

1. **Optional protected admin endpoints:** HTTP Basic Auth can now protect settings and maintenance routes, but it is disabled by default until a password is configured.
2. **Manual JSON serialization:** ArduinoJson was removed from firmware-side JSON generation to reduce RAM pressure, but the external JSON contract remains the same for supported clients.
3. **Additive `PS=1` coverage:** More `PS=1` summary data is translated into the normal publish/discovery path, but no existing topic renames or API removals were introduced in this release.

> **Important:** The significant migration items still belong to `v1.2.0`. If you are upgrading from older than `v1.2.0`, review the v1.2.0 and v1.0.0 sections below before flashing `v1.3.0`.

## 🛑 v1.2.0

`v1.2.0` includes significant behavioral updates to MQTT and topics structure. It aligned the gateway firmware to **OpenTherm specification v4.2**, fixing historically incorrect data topics.

1. **MQTT Topics Renames:**
   - Typo `eletric_production` renamed to `electric_production`.
   - Typo `solar_storage_slave_fault_incidator` renamed to `solar_storage_slave_fault_indicator`.
   - Typo `CumulativElectricityProduction` renamed to `CumulativeElectricityProduction`.
   - Typo `vh_free_ventlation_mode` renamed to `vh_free_ventilation_mode`.
   - Typo `vh_ventlation_mode` renamed to `vh_ventilation_mode`.
   - Typo `vh_tramfer_enble_nominal_ventlation_value` renamed to `vh_transfer_enable_nominal_ventilation_value`.
   - Typo `vh_rw_nominal_ventlation_value` renamed to `vh_rw_nominal_ventilation_value`.
   - `RelativeHumidity_hb_u8` & `RelativeHumidity_lb_u8` (formerly ID 38 misdecoded as `u8/u8`) is now `RelativeHumidity` publishing a v4.2 standard `f8.8` value.
2. **Legacy IDs 50-55 and 58-63 (Auto Suppression):** For v4.x compliant systems (most common setups), OpenTherm IDs `50-55` and `58-63` are now strictly defined as reserved and suppressed by default in `AUTO` mode. IDs `56` (TdhwSet) and `57` (MaxTSet) are **not** suppressed — they are valid in OpenTherm v4.2.
3. **Advanced `FanSpeed` translation:** Standard HA discovery no longer parses `FanSpeed` natively in `rpm` — it creates the dual entities `FanSpeed_setpoint_hz` and `FanSpeed_actual_hz` (`Hz`).
4. **Device Info Payload (`GET /api/.../device/info`):** Keys in the custom JSON body have been renamed.
   - `mode` or `gatewaymode` is now explicitly **`otgwmode`** (`ON`, `OFF` or `detecting`).
   - `wifiqualitytldr` is explicitly renamed to **`wifiquality_text`**.
5. **REST API v0 and v1 API explicit deprecation warning:** Started returning `410 Gone`, moving all focus into `/api/v2/`.

> **Action required when upgrading**: Remove stale Home Assistant entities, clear retained MQTT topics in your broker for this device's specific prefix before re-triggering MQTT Discovery. Fix any custom NodeRed/HA automations relying on the old `otgwmode` map name inside generic REST sensors.

## 🛑 v1.1.0

There are **no breaking changes** in `v1.1.0`. All prior `v1.0.0` integrations remain valid.

## 🛑 v1.0.0

The `v1.0.0` milestone stabilized the core code of this custom firmware versus the historical versions. It includes fundamental architectural lock-ins.

1. **GPIO Defaults Adjustments (Dallas Sensors):** The default GPIO for the Dallas temperature sensors changed globally to GPIO 10 to officially match standard hardware specifications across devkit board revisions. Upgraders migrating from `<= v0.10.x` have to manually migrate their pin setups or allow `auto-migration` (which attempts it but explicitly suggests reviewing the setup page).
2. **Live log transport changed to WebSocket:** Legacy polling for live log frames over HTTP was removed. External solutions wanting real-time message-frame data must attach to the WebSocket endpoint instead of the old polling approach.
3. **Configuration should be re-verified after upgrade:** Settings preservation and migration behavior changed significantly in the v1.0.0 milestone. Existing users upgrading from pre-1.0 builds should review their configuration after flashing, especially Dallas-sensor-related settings.

---
