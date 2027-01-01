## Chapter 9: API Reference

This chapter documents all programmatic interfaces exposed by the OTGW-firmware: the REST API, the WebSocket stream, the MQTT integration, and the Telnet debug console. These are the interfaces used by Home Assistant, Node-RED flows, automation scripts, and custom integrations.

This chapter is a user-facing narrative. For the exhaustive machine-readable specification (request/response schemas, status codes, examples), consult the OpenAPI 3.1 document in the repository:

- `docs/api/openapi.yaml` : complete REST API specification, authoritative source
- `docs/api/MQTT.md` : full MQTT topic reference and payload examples
- `docs/api/WEBSOCKET_FLOW.md` : WebSocket connection lifecycle and message framing

When this chapter and the OpenAPI document disagree, the OpenAPI document wins. Raise an issue so the chapter can be corrected.

---

### REST API Overview

#### Base URL and Versioning

Three API version prefixes are reserved. Only one is active:

| Version | Path | Status |
|---------|------|--------|
| v0 | `/api/v0/` | Legacy, removed. Returns HTTP 410 Gone. |
| v1 | `/api/v1/` | Standard (removed in 2.x). Returns HTTP 410 Gone. |
| v2 | `/api/v2/` | Current preferred. All new integrations must use this prefix. |

New code must always use `/api/v2/`:

```
http://{device-ip}/api/v2/
```

The device hostname defaults to `otgw2.local` (mDNS / LLMNR). Alternatively, use the IP address assigned by your DHCP server.

#### Route Dispatch (ADR-050)

Internally, `/api/v2/` requests are dispatched by a static route table `kV2Routes[]` defined in `src/OTGW-firmware/restAPI.ino`. Each top-level resource segment maps to a single handler function:

`health`, `settings`, `sensors`, `device`, `flash`, `pic`, `otdirect` (OT-Direct mode only), `firmware`, `filesystem`, `simulate`, `otgw`, `webhook`, `sat`, `discovery`, `debug`, `network`.

Adding a new endpoint is a two-line change: register a handler and add one entry to `kV2Routes[]`. This is why the API is stable across builds: the dispatch surface is small, explicit, and reviewed.

Pre-flight `OPTIONS` requests on any `/api/v2/...` path are handled centrally and return HTTP 204 with the CORS headers required by browser clients.

#### Transport

- HTTP only, no HTTPS (ADR-003). The device operates on a trusted local network. For remote access, place it behind a reverse proxy or VPN.
- Content-Type for all responses: `application/json`
- All JSON responses are UTF-8

#### Authentication

All POST and PUT requests require HTTP Basic Authentication when an HTTP password is configured in Settings. The username is the device hostname (default `OTGW`). Authentication is checked centrally before any mutation handler runs (ADR-056).

GET endpoints for sensitive data (`/api/v2/settings`, `/api/v2/sat/*`, `/api/v2/debug`) also require authentication. Unauthenticated GET endpoints (health, sensor data, OT values, device info) are intentionally public.

CSRF same-origin validation is enforced for authenticated browser requests: the `Origin`/`Referer` header must match the `Host` header (ADR-054). The same-origin check is paired with HTTP Basic Auth; both must succeed for the mutation to be executed.

#### Error Response Format

All errors are produced by the helper `sendApiError(httpCode, F("message"))` and use a consistent JSON envelope:

```json
{
  "error": {
    "status": 404,
    "message": "Resource not found"
  }
}
```

HTTP status codes follow RFC 7231. Common error codes:

| Code | Meaning |
|------|---------|
| 400 | Bad Request: malformed JSON or missing required field |
| 401 | Unauthorized: authentication required |
| 403 | Forbidden: CSRF check failed |
| 404 | Not Found: unknown endpoint or resource |
| 405 | Method Not Allowed |
| 409 | Conflict: action refused due to state (verification already active, marker quota reached, SAT simulation while a boiler answers, BLE on a board without PSRAM) |
| 410 | Gone: deprecated API version (v0, v1) |
| 413 | Request Entity Too Large: command string too long |
| 414 | URI Too Long: request URI exceeds the 50-byte parser buffer |
| 429 | Too Many Requests: cooldown active (e.g. `/api/v2/discovery/republish`) |
| 500 | Internal Server Error: low heap (< 4 KB), filesystem write failure |
| 503 | Service Unavailable: MQTT not connected, no OT command interface, PIC flash in progress, or transient pressure (too many concurrent requests, low heap) |

A 503 caused by transient pressure carries `Retry-After: 1`. A 503 for missing hardware, a disconnected MQTT or a running PIC flash does not. When the largest free heap block is below 4096 bytes the gateway cannot even build that answer: it closes the connection without any response, so the client sees a connection reset instead of a 503. Treat a reset like a 503 and retry after a short pause. The v2 web UI does this for its API calls: up to 3 attempts, 400 ms and then 800 ms apart.

---

### REST API Endpoints

The sections below describe the most commonly used endpoints with usage notes and examples. This is not an exhaustive list. For the complete set of endpoints, including every field, enum value, and error shape, see `docs/api/openapi.yaml`. You can render that file as interactive documentation with Swagger UI, Redoc, or any OpenAPI-compatible tool.

#### Health

##### GET /api/v2/health

Returns system health metrics. No authentication required.

**No filesystem access:** the call only reports state the firmware already holds; it reads and writes nothing on LittleFS (TASK-2020 removed the old `/.health` write probe). Poll at 30-60 second intervals.

**Request:** None

**Response:**

```json
{
  "health": {
    "status": "UP",
    "uptime": "2d 3h 45m",
    "heap": 25600,
    "networkmode": "wifi",
    "wifirssi": -65,
    "mqttconnected": "true",
    "otgwconnected": "true",
    "picavailable": "true",
    "littlefsMounted": "true"
  }
}
```

| Field | Type | Description |
|-------|------|-------------|
| `status` | string | `"UP"`, or `"DEGRADED"` when LittleFS is not mounted or the last file written by the file-writer task did not read back as written |
| `uptime` | string | Human-readable uptime |
| `heap` | integer | Free heap in bytes |
| `rest_max_inflight` | integer | How many API requests the web page may keep in flight right now (up to 4). It is what the memory rule admits at that moment and can change between two answers; the web page follows every answer (TASK-3230, ADR-300, ADR-325) |
| `networkmode` | string | `"wifi"`, `"ethernet"`, or `"ap"` |
| `wifirssi` | integer | WiFi signal strength in dBm (0 in AP or Ethernet mode) |
| `mqttconnected` | string | MQTT broker connection status |
| `otgwconnected` | string | PIC or OTDirect link active |
| `picavailable` | string | PIC co-processor detected and responding |
| `simulation_active` | boolean | Simulation mode (OT frame replay) is running |
| `simulation_source` | string | `file` (`/otgw_simulation.log`) or `builtin`: what the next replay reads |
| `littlefsMounted` | string | LittleFS is mounted (read check about every 60 s) |

**`remote_telemetry` object** (only in builds with remote telemetry; `sendHealth()` in `restAPI.ino`, fields read from `RemoteTelemetryHealth` in `RemoteTelemetry.h:43-61`). It rides on this poll because this poll still answers when telnet and `device/info` do not. All counters count since boot.

| Field | Type | Description |
|-------|------|-------------|
| `enabled` | boolean | The upload is configured and started |
| `state` | string | `off`, `connecting`, `connected` or `error` (derived from `enabled` and `svc`) |
| `svc` | integer | Upload service: 0 probe, 1 up, 2 backoff, 3 telemetry ID already taken, 4 off |
| `capturing` | boolean | The recorder captures now (false = paused) |
| `optin` | integer | The choice stored on the unit: 0 off, 1 on, 2 never asked |
| `ask` | boolean | The web UI should show the consent dialog |
| `consent_ver` | integer | Version of the consent text the user agreed to, 0 = never |
| `consent_at` | integer | Unix seconds of that Yes, 0 = unknown |
| `psram` | boolean | The board has PSRAM; without it no recording is sent |
| `id` | string | The telemetry ID shown in the web UI (at most 15 characters) |
| `connects`, `connect_fails`, `heap_skips` | integer | Connections made, connections that failed, attempts skipped for lack of free heap |
| `sent`, `failed`, `last_status` | integer | Uploads accepted, uploads that failed, the last HTTP status of an upload |
| `conn_heap`, `conn_block`, `conn_psram` | integer | Free heap, largest free block and free PSRAM in bytes right after the last successful connect |
| `fail_heap`, `fail_block` | integer | Free heap and largest free block in bytes at the last failed connect |
| `evicted`, `dropped` | integer | Unsent ring records given up for room (oldest first), records lost at the hand-off (no free staging slot, or the ring refused them) |
| `refused_lost` | integer | Queued records given up after the collection point refused them 3 times in a row (a plain 400); the next record's lost section counts them too |
| `tls_refused` | integer | Large TLS blocks refused from internal RAM because free memory was below the floor |
| `ring_bytes`, `ring_entries`, `ring_unsent` | integer | The one outage buffer in PSRAM (ADR-315): capacity in bytes, records held, records not yet sent |
| `ring_refused` | integer | Why there is no ring: 0 none, 1 below the 256 KB floor, 2 allocation failed |
| `lost_lock`, `lost_full`, `lost_cut` | integer | Items lost by reason: waited too long for the lock, buffer full, text cut |
| `loc_sync_fail` | integer | Location updates for the device record that the collection point refused (another 4xx, or a 200 without the values); not tried again before the next login or token refresh |
| `maxblock`, `min_free` | integer | Largest free heap block now, lowest free heap since boot (bytes) |

This endpoint is safe to poll at 30-60 second intervals. Typical use: OTA update completion detection, watchdog integration, Home Assistant availability sensor.

---

#### Settings

##### GET /api/v2/settings

Returns all device settings. Authentication required.

**Request:** None

**Response:** A JSON object containing all configurable settings fields. Example subset:

```json
{
  "hostname": "OTGW2",
  "httppassword": "****",
  "mqttenable": true,
  "mqttbroker": "192.168.1.10",
  "mqttport": 1883,
  "mqttuser": "otgw",
  "mqtttoptopic": "OTGW",
  "mqttuniqueid": "otgw-AABBCCDDEEFF",
  "mqtthaprefix": "homeassistant",
  "mqtthadiscovery": true,
  "ntptimezone": "Europe/Amsterdam",
  "ntphost": "pool.ntp.org",
  "ssid": "MyHomeNetwork",
  "satenable": false,
  "nightlyrestart": false,
  "nightlyrestarthour": 4
}
```

The `ssid` field is read-only and returns the currently connected WiFi SSID. On Ethernet, `ssid` is not present; check `/api/v2/device/info` for `"ssid": "Wired"`. The `httppassword` field returns a masked placeholder, never the actual password.

**Nightly restart settings:** The `nightlyrestart` boolean enables a scheduled daily reboot. The `nightlyrestarthour` integer (0-23) controls the hour at which the restart occurs.

##### POST /api/v2/settings

Update one or more settings. Authentication required.

**Request body:** JSON object with setting name and value.

```json
{
  "name": "mqttbroker",
  "value": "192.168.1.20"
}
```

**Response:**

```json
{
  "status": "ok",
  "saved": true
}
```

Settings are validated server-side. Invalid values are silently ignored or constrained to safe ranges. Side effects (MQTT reconnect, NTP resync, mDNS restart) are applied within 2 seconds via a deferred-write timer.

**Settings whitelist:** Only known setting names are accepted. The full list includes: `hostname`, `httppasswd`, `ledblink`, `nightlyrestart`, `nightlyrestarthour`, `mqttenable`, `mqttbroker`, `mqttbrokerport`, `mqttuser`, `mqttpasswd`, `mqtttoptopic`, `mqtthaprefix`, `mqttharebootdetection`, `mqttuniqueid`, `mqttotmessage`, `mqttinterval`, `mqttseparatesources`, `ntpenable`, `ntptimezone`, `ntphostname`, `ntpsendtime`, `darktheme`, `gpiosensorsenabled`, `gpiosensorspin`, `gpiosensorsinterval`, `s0counterenabled`, `s0counterpin`, `s0counterpulsekw`, `s0counterinterval`, `gpiooutputsenabled`, `gpiooutputspin`, `gpiooutputstriggerbit`, `otgwcommandenable`, `otgwcommands`, `pictempsensor`, `webhookenable`, `webhookurlon`, `webhookurloff`, `webhooktriggerbit`, `webhookpayload`, `webhookcontenttype`, `satenabled`, `satsystem`, `sattargettemp`, `satcoefficient`, `satinterval`, `updatecheck`, `updatecheckbeta`, `updatecheckasked`, and many more SAT-related settings.

**Update check (TASK-2023):** `updatecheck`, `updatecheckbeta` and `updatecheckasked` are booleans that belong to the web UI's "new version available" notice. With `updatecheck` on, the browser (not the gateway) asks the GitHub releases API at most every 6 hours; the gateway makes no outbound request. `updatecheckbeta` lets a stable firmware also be told about betas. `updatecheckasked` records that the UI's one-time question was answered. The shipped defaults are `updatecheck` off, `updatecheckbeta` off and `updatecheckasked` off, so the web UI asks once.

**Remote telemetry settings** (builds with remote telemetry only): the opt-in is stored in the unit's NVS, never in `settings.ini`, and it is off by default. `GET /api/v2/settings` returns three booleans: `remotetelemetry` (opted in), `remotetelemetryasked` (the user has answered the question once) and `remotetelemetrypsram` (the board can upload; without PSRAM it cannot). A `remotetelemetry` key in a hand-edited `settings.ini` is ignored (`settingStuff.ino`, `updateSetting`). A POST of `remotetelemetry` with value `true` on a board without PSRAM is refused with HTTP 409 and the body `{"error":"remote telemetry needs PSRAM: not available on this board"}`; nothing is stored. This check comes before the `consentVersion` check; switching it off is not affected (TASK-3350, beta.582 and later).

`POST /api/v2/settings` with `{"name":"remotetelemetry","value":true,"consentVersion":1}` switches it on. An On must carry `consentVersion` equal to the version of the consent text the unit expects (now `1`, `CONSENT_VER_CURRENT` in `RemoteTelemetryPolicy.h:275`); a missing or other version is refused with `400` and `{"error":"consentVersion must be the current consent text version"}`. An Off needs no version. The optional key `"source":"prompt"` marks an answer given in the consent dialog; without it the change counts as made in Settings. A `200` echoes the request body. The handler is in `postSettings()` in `restAPI.ino`.

`POST /api/v2/settings` with `{"name":"remotetelemetryresetid","value":true}` makes a new telemetry ID. It works only while remote telemetry is off: otherwise the answer is `409` with `{"error":"switch remote telemetry off first"}`; on success it is `200` with `{"ok":true,"note":"..."}`. The note says the old device record stays on the server until the 30-day retention deletes it. That retention is a promise of the server side; the firmware does not enforce it. A registration under the old ID stays too, until 24 months after its last report or until you ask for its removal.

**Registration settings** (TASK-3835, ADR-401, from v2.0.0-beta.895): the web page, not the gateway, sends the registration. The gateway keeps the switch and the release that was registered last, in NVS and never in `settings.ini`. `GET /api/v2/settings` returns `statistics` (boolean, true only after a yes), `statisticsasked` (boolean, read only: the user answered the question) and `statisticsreported` (the release without the part after `+`, empty when none). An answer from before v2.0.2 does not count: `statistics` and `statisticsasked` are then both false (TASK-3955). All three are absent while NVS cannot be read. A POST of `statistics` or `statisticsreported` needs `"source"` with `wizard`, `card` or `settings`; without it, or with a value for `statistics` other than true or false, the answer is `400`. A `statisticsreported` that is not the release that runs now gets `409`. A `200` means accepted: read the value back.

**Location settings (TASK-3341, ADR-336):** `locationlat` (number, -90 to 90) and `locationlon` (number, -180 to 180) are the place of your home, returned with 4 decimals and written the same way; 0 and 0 mean no location. The old names `satweatherlat` and `satweatherlon` are still returned, with the same values, and a POST under either name sets the same place. `ui_locationoptout` (boolean) is "do not use a location": setting it true empties the place to 0,0, and while it is true a place write is ignored on every path (REST, MQTT, `settings.ini`, web UI) until `ui_locationoptout` is explicitly posted as false; turning it off does not bring the old place back. A changed place applies at once: a new weather fetch for it starts within 60 seconds, none for 0,0. The web UI offers the opt-out only while remote telemetry is off; the API does not enforce that, so a client can combine both.

**BLE needs PSRAM (TASK-2025):** a POST of `SATbleenable` with value `true` on a board without PSRAM is refused with HTTP 409 and the body `{"error":"BLE needs PSRAM: not available on this board"}`. Nothing is stored; a stored `true` on such a board is cleared when the settings load.

---

#### Device Information

##### GET /api/v2/device/info

Returns hardware and platform information. No authentication required.

**Response:**

```json
{
  "device": {
    "author": "Robert van den Breemen",
    "fwversion": "2.0.0",
    "hostname": "OTGW2",
    "board": "Nodoshop OTGW Combo (ESP32-S3)",
    "hardware_type": "otgw-original",
    "hardwaremode": "pic",
    "networkmode": "wifi",
    "ipaddress": "192.168.1.50",
    "macaddress": "AA:BB:CC:DD:EE:FF",
    "ssid": "MyHomeNetwork",
    "cpufreq": 80,
    "freeheap": 25600,
    "maxfreeblock": 20480,
    "psram_found": 1,
    "psram_size": 2097152,
    "psram_free": 2000000,
    "flash_size": 8388608,
    "internal_free": 180000,
    "internal_maxblk": 110000,
    "chip_model_est": "ESP32-S3FH4R2",
    "chipid": "AABBCC",
    "picavailable": true,
    "picfwversion": "5.4",
    "bootcount": 42,
    "lastreset": "Software/System restart",
    "mqttconnected": true,
    "otgwconnected": true,
    "otcommandinterface": true,
    "otdirectavailable": false
  }
}
```

The ESP32-S3 chip and memory fields feed the Debug screen (all integers, bytes unless noted): `psram_found` (`1` when PSRAM is present, `0` when absent), `status_pixel_gpio` (GPIO of the LOLIN on-board RGB status pixel the firmware drives, `47` on an S3 Mini or `8` on an S3 Mini Pro, `0` when none; `esp32-combo` and `esp32-classic` builds only), `psram_size` (total PSRAM, 0 when absent), `psram_free` (free PSRAM), `flash_size` (flash chip size), `internal_free` (free internal, non-PSRAM heap), `internal_maxblk` (largest free internal heap block), and `chip_model_est` (string; best-effort ESP32-S3 package part number extrapolated from flash + PSRAM, for example `"ESP32-S3FH4R2"`, or `"ESP32-S3FN8"` when no PSRAM).

`board` is the display name of the firmware image (`"Nodoshop OTGW Combo (ESP32-S3)"` for the esp32-combo build). `hardware_type` is the machine-readable hardware slug: `"otgw-original"` on an Original OTGW, where the firmware runs in PIC gateway mode.

In OT-Direct mode (only on hardware without a PIC): the `otdirectavailable` field is `true`, and additional `otd*` fields are included (`otdmode`, `otdbypass`, `otdmonitor`, `otdmaster`, `otdstepup`, `otdthermostat`, `otdsetback`, `otdschedtotal`, `otdschedactive`, `otdscheddisabled`, `otdoverrides`). In PIC gateway mode, only `otdirectavailable: false` is present.

The `otcommandinterface` field is a string identifying the active OT interface: `"PIC"`, `"OT-Direct"`, or `"None"` (compatibility note: earlier releases returned a boolean).

Two fields surface the wired-link state, only meaningful with Ethernet hardware: `ethernetpresent` (PHY detected), `ethernetlink` (cable plugged in and link up). The Original OTGW has no Ethernet. When the active network mode is `ethernet`, the `ssid` field returns the literal string `"Wired"` and `wifirssi` is reported as `0`. The runtime can fail over between WiFi and Ethernet without a reboot (TASK-581); `networkmode` reflects the currently active transport.

When the device is running in AP-fallback mode (the safety net for unreachable WiFi; in all builds from beta.401, before that prerelease only), `apfallback: true` is included and `ssid` carries the AP SSID.

Additional fields surface MQTT discovery telemetry (`disc_published_topics`, `disc_pending_ids`, `disc_verify_runs`, `disc_republish_triggered`, `disc_last_missing`, `disc_last_orphan`, `disc_last_outcome`) and REST handler timing (`perf_device_info_total_ms`, `perf_settings_total_ms`, `perf_sat_status_total_ms`, …) for ADR-062 and TASK-361 observability.

##### GET /api/v2/device/time

Returns current device time.

**Response:**

```json
{
  "devtime": {
    "dateTime": "2026-04-12T10:00:00+02:00",
    "epoch": 1712870400,
    "message": "OpenTherm Gateway",
    "psmode": false,
    "otgwsimulation": false,
    "freeheap": 25600,
    "maxfreeblock": 20480,
    "networkmode": "wifi",
    "wifiquality": 80
  }
}
```

##### GET /api/v2/device/crashlog

Returns the most recent crash log summary from LittleFS. Returns empty object if no crash log exists. No authentication required.

---

#### OpenTherm Gateway

##### GET /api/v2/otgw/otmonitor

Returns all current OpenTherm values in a structured key-value format. Each field includes its value, unit, and last-updated timestamp. Compatible with Telegraf and OTmonitor.

Alias: `GET /api/v2/otgw/telegraf`

##### GET /api/v2/otgw/messages/{id}

Returns the current value for a specific OpenTherm message ID.

**Parameters:** `{id}` is the numeric message ID (0-127).

**Response:**

```json
{
  "label": "boilertemperature",
  "value": 62.31,
  "unit": "C"
}
```

Alias: `GET /api/v2/otgw/id/{id}`

##### GET /api/v2/otgw/label/{label}

Returns the current value for a specific OpenTherm label string.

**Parameters:** `{label}` is the label name (case-insensitive), e.g., `boilertemperature`, `roomtemperature`, `relmodlvl`.

##### POST /api/v2/otgw/commands

Send a raw command to the OTGW PIC (or OTDirect on ESP32). Authentication required.

**Request body (JSON):**

```json
{
  "command": "TT=21.50"
}
```

Alternatively, the command string can be sent as a plain text body without JSON wrapping.

**Response (HTTP 202 Accepted):**

```json
{
  "status": "queued"
}
```

**Error (HTTP 503):** Returned when no OT command interface (PIC or OTDirect) is detected.

Common PIC command codes:

| Command | Description |
|---------|-------------|
| `TT=xx.xx` | Temporary room setpoint override |
| `TC=xx.xx` | Constant room setpoint override |
| `CS=xx.xx` | Control setpoint (CH flow temperature) |
| `SH=xx` | Max CH water setpoint |
| `HW=1` / `HW=0` | Hot water on / off |
| `GW=1` / `GW=0` | Gateway mode / monitor mode |
| `PS=1` / `PS=0` | Print Summary mode on / off |
| `PR=A` | Query PIC banner string |

On hardware without a PIC (OT-Direct) the firmware answers these commands itself, with the text of PIC firmware 6.8, so tools written for the PIC read the same replies:

| Command | Reply on OT-Direct |
|---------|--------------------|
| `PR=P` | `PR: P=Low power`, `Medium power` or `High power`: the Smart Power level towards the thermostat |
| `PR=R` | `PR: R=D` (auto-detect, the default), or `S`, `C`, `I` after `FT=` |
| `PR=O` | `PR: O=N` without a room setpoint override; `T`/`C` and the setpoint for a `TT=`/`TC=` override, lowercase `t`/`c` until the thermostat accepts it, `n` while a clear is pending. A `CS=` override alone answers `N`, as on the PIC |
| `PR=C` | `PR: C=240 MHz` |
| `PR=B` | `PR: B=HH:MM DD-MM-YYYY`, the firmware build time |
| `PR=L` | `PR: L=FXOMPC` until `LA=`..`LF=` change it |
| `PR=T` | `PR: T=11`: ignore transitions (`IT=`) and override high byte (`OH=`), both 1 by default as on the PIC |
| `SC=9:05/3` | `SC: 09:05/3` (two-digit hours) |
| `SR=18:1,230` | `SR: 18:1/230`: the stored response as `<id>:<high byte>/<low byte>`, whatever form the argument had |
| `FT=X` | `FT: D`: the selected model (`C`, `I`, `S` or `D`), not the argument |

While SAT is enabled the gateway refuses the heating commands `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=` from MQTT, the REST API (answer 409), the stored boot commands and port 25238. The MQTT topic `otgw32/room_setpoint` is refused too. Turn SAT off to send them. Hot water (`HW=`, `SW=`, `BW=`, `MW=`) and all other commands stay free. A room setpoint from `BS=` or `otgw32/room_setpoint` that was set before SAT was turned on is cleared when SAT is turned on. The other values from before stay in force until SAT is off (TASK-3781).

On OT-Direct the numbers in these commands are read as PIC firmware 6.8 reads them, so the boiler gets the same bytes and a wrong value gets the same answer:

- Two decimals count and the third rounds (`CS=49.72` sends 49.72, `OT=9.999` sends 10.00); one decimal is tenths (`RT=25.4` is 25.40). The reply prints the stored value with two decimals.
- `CS=`, `C2=`, `BS=`, `CL=`, `CC=` and `RT=` take 0 to 100: above 100 is `OR`, a minus sign, an empty value or text is `SE`. `CL=` with text clears the cooling level instead (`CL: -`).
- On the OTGW32, `CL=` also switches cooling on and `C2=` the second heating circuit, with and without a thermostat, until `CE=0` or `H2=0`.
- `TT=`, `TC=` and `SB=` refuse a minus sign (`SE`); `SB=0` is `SE`. `SB=` is kept between 1 and 30.
- `SW=` and `SH=` answer `BV` outside the bounds the boiler reports in MsgID 48 and 49, or 20-80 and 10-90 before it has; 0 resets them.
- `OT=` clears the outside temperature (`OT: -`) for text, `OT=-`, a value from 64 up to 128 (use `OT=99`) and a value above 255. A value from 128 to 255 does not clear: it is stored as a negative temperature (`OT=200` is -56 °C).
- `MM=` takes a whole number: text, `MM=-` or a minus sign clears it (`MM: -`), above 100 is `OR`.
- `PM=` takes a Data-ID of 0 to 255. For a table size (10, 12, 88, 90, 105, 107) it then reads every entry of the next ID, and for a string (93, 94, 95) every character, as the PIC does.
- Unknown-DataID answers never switch off MsgID 0, 1, 3, 14, 17 and 25, as on the PIC.
- A command without a value (`CS=`, `TT=`, `SW=` ...) answers `SE`; `OT=`, `MM=` and `CL=` without a value clear (`OT: -`), as on the PIC (TASK-1957).
- `OT=`, `SW=` and `SH=` reach the boiler also when the thermostat leaves no free slot: with an `OT=` value the thermostat's own READ or WRITE of MsgID 27 goes out as WRITE 27 with that value, and after `SW=` / `SH=` its next READ of MsgID 56 / 57 goes out once as the WRITE, when MsgID 6 allows that write (TASK-1803).
- `RR=` takes a request code of 0 to 255: text or a minus sign is `SE`, above 255 is `OR`. It is sent again when the boiler does not answer, three times in all; the log then says that there was no answer. A new `RR=` takes its place, and a mode change or `GW=R` ends it.
- While an `MW=`, `MH=`, `M2=` or `HW=P` write is pending, the thermostat's own MsgID 99 is handled as on the PIC (its READ becomes the gateway's WRITE) (TASK-1906).
- `TT=` answers the thermostat's MsgID 100 read with `0x03` and `TC=` with `0x01`; `OH=1`, the default since TASK-1961 as on the PIC, copies that into the high byte. Every OT-Direct board switches to `OH=1` once on its first boot with this version (marker `OTDohpicdefault` in `settings.ini`); an `OH=0` sent afterwards stays.
- Master mode: `TT=0` puts a `BS=` or MQTT `room_setpoint` value back on MsgID 16 (TASK-1751).
- `SC=` takes `HH:MM/D` exactly: hours above 23 and minutes above 59 are `OR`, a missing `:` or `/` or anything after the day is `SE`, a day other than 1-7 is `BV`; a refused value changes nothing (TASK-1908).

Commands are validated and queued. Responses are processed asynchronously and published to MQTT. The REST endpoint returns `"queued"` immediately without waiting for the PIC response.

Alias: `POST /api/v2/otgw/command` (backward compatibility)

##### POST /api/v2/otgw/discovery

Force a full Home Assistant MQTT auto-discovery republish. Authentication required.

**Request:** No body required.

**Response (HTTP 202 Accepted):**

```json
{
  "status": "accepted"
}
```

Discovery uses an async bitmap-driven drip publisher: all message IDs are marked pending, then published one at a time from the main loop at a controlled pace (see "MQTT Discovery Drip Publisher" below). This avoids a burst of 200+ messages that could exhaust heap or overwhelm the broker.

Alias: `POST /api/v2/otgw/autoconfigure`

##### POST /api/v2/otgw/reset_water_total

Reset the DHW water total (`dhw_water_total`, the Energy dashboard water counter) to 0. Authentication required. POST only; any other method answers 405.

Only the boiler's MsgID 19 replies add to the total. A PIC gateway in PS=1 mode adds no water, because the PIC's summary line repeats stored values without their age (ADR-181); see [MQTT.md](../../api/MQTT.md) for what counts.

**Request:** No body required.

**Response (HTTP 200 OK):**

```json
{
  "status": "ok",
  "dhw_water_total": 0
}
```

The response comes before the reset runs: the request is queued, and the main loop then sets the total to 0 in RAM and in `/dhw_water.json` and publishes `0.0`, before it decodes the next OpenTherm frame. While a firmware, filesystem or PIC upgrade runs, or LittleFS is unavailable, the reset waits until the file can be written. The `0.0` is published only if MQTT can publish at that moment. Home Assistant reads the drop to 0 as a meter reset. The MQTT equivalent is `otgw/reset_water_total` (see "Gateway Command Topics" below).

---

#### Sensors

##### GET /api/v2/sensors

Returns all Dallas DS18B20 sensor data and S0 pulse counter status. No authentication required.

##### GET /api/v2/sensors/status

Alias of `GET /api/v2/sensors`. Added in 2.x so external monitoring tools can poll a predictable `/status` path per the convention used by `/health` and `/sat/status`. Both paths return the identical payload:

**Response:**

```json
{
  "sensors": {
    "dallas_enabled": true,
    "dallas_detected": true,
    "dallas_count": 2,
    "dallas_gpio": 4,
    "dallas_poll_sec": 30,
    "simulated": false,
    "devices": {
      "28FF64D1841703F1": {"temp": 21.5, "epoch": 1774548600},
      "28FF9A3B71120502": {"temp": 18.3, "epoch": 1774548600}
    },
    "s0": {
      "enabled": false,
      "gpio": 0,
      "poll_sec": 10,
      "pulses": 0,
      "total": 0,
      "power_kw": 0.000,
      "epoch": 0
    }
  }
}
```

##### GET /api/v2/sensors/labels

Returns all sensor address-to-label mappings.

##### POST /api/v2/sensors/labels

Update sensor labels. Authentication required.

**Request body:**

```json
{
  "28FF64D1841703F1": "Attic",
  "28FF9A3B71120502": "Living Room"
}
```

Labels are saved in `/dallas_labels.ini` on LittleFS. They are not published to MQTT.

---

#### Flash and Firmware

##### GET /api/v2/flash/status

Returns ESP flash memory usage and OTA partition status.

##### GET /api/v2/firmware/files

Returns available firmware files on the filesystem. Used by the web UI OTA update page.

---

#### PIC Firmware

##### GET /api/v2/pic/flash-status

Returns PIC firmware flash operation status.

##### GET /api/v2/pic/update-check

Checks whether a newer PIC firmware is available (makes outbound HTTP request to otgw.tclcode.com).

##### GET /api/v2/pic/settings

Returns current PIC settings (queried via PR= commands). Only available when a PIC or OTDirect interface is detected. While a client is connected to port 25238, the settings are read again at most once per 5 minutes.

---

#### SAT (Smart Autotune Thermostat)

All SAT endpoints require authentication.

##### GET /api/v2/sat

Returns full SAT status. Alias: `GET /api/v2/sat/status`. It includes a `zones` array with one object per extra room (`index` from 1, `room_temp`, `setpoint`, `active`; `room_temp` and `setpoint` are `null` until the room has received data), up to `satzonecount` rooms; the array is empty when `satzonecount` is 0.

Add `?detail=full` for extended diagnostics including synchronization health, pressure metrics, cycle diagnostics, and PID error statistics.

**Response (abbreviated):**

```json
{
  "enabled": true,
  "active": true,
  "control_mode": 1,
  "target_temp": 21.0,
  "room_temp": 20.5,
  "outside_temp": 8.0,
  "heating_curve": 42.3,
  "pid_output": 43.1,
  "final_setpoint": 43.1,
  "boiler_status": 3,
  "flame_status": "healthy",
  "cycle_class": "good",
  "safety_tripped": false,
  "pressure": 1.5,
  "pressure_alarm": false
}
```

The status also holds a `curve_tune` object with the progress of the heating curve self-tune: `running`, `window_hours`, `window_hours_needed`, `last_decision` (`raise`, `lower`, `hold` or `none`), `last_reason` and `excluded_hours` (hours kept out of the window, per reason).

**BREAKING for REST clients (TASK-1889, ADR-260):** the self-tune now decides every counted hour on a window of `window_hours_needed` (12) hours. The fields `days`, `days_needed`, `clean_hours_today`, `clean_hours_needed` and `hours_today` are removed from `curve_tune`; `window_hours` and `window_hours_needed` replace them. A client that reads the removed fields gets nothing. The matching MQTT topics `sat/curve_tune/days` and `sat/curve_tune/clean_hours_today` are replaced by `sat/curve_tune/window_hours`.

##### POST /api/v2/sat/target

Set the target room temperature.

**Request body:** Plain numeric string or JSON `{"value": "21.0"}`.

Valid range: 5.0 to 30.0 degrees C.

##### POST /api/v2/sat/externaltemp

Push an indoor temperature reading to the SAT PID controller. Used when the room temperature sensor is an external source (Node-RED, HA automation, BLE sensor). Expires after 5 minutes if not refreshed.

**Request body:** Plain numeric string, e.g., `"20.8"`.

##### POST /api/v2/sat/externaloutdoor

Push an outdoor temperature reading. Overrides the OT MsgID 27 value and the Open-Meteo weather source. Expires after 1 hour if not refreshed, so send it again also when it did not change.

**Request body:** Plain numeric string, e.g., `"7.5"`.

##### POST /api/v2/sat/preset

Apply a named comfort preset.

**Request body:** One of: `comfort`, `eco`, `away`, `sleep`, `activity`, `home`.

##### POST /api/v2/sat/enable

Enable or disable the SAT controller.

**Request body:** `"true"` / `"false"` or `"1"` / `"0"`.

##### POST /api/v2/sat/mode

Switch SAT off with `"off"`, the same as `sat/enable` with `"false"`. Every other value is ignored: SAT chooses between continuous and PWM by itself. The answer is `200` in both cases, so existing clients do not break. This endpoint cannot switch SAT on; use `sat/enable`.

**Request body:** `"off"`.

##### POST /api/v2/sat/window

Set window-open state. When open, SAT suppresses heating.

**Request body:** `"open"` / `"closed"`, `"1"` / `"0"`, or `"ON"`.

##### POST /api/v2/sat/flush

Flush SAT short-lived data: resets the PID integral and cycle window. Useful after system disturbances (burner technician visit, manual boiler test).

##### POST /api/v2/sat/reset_integral

Reset only the PID integral accumulator.

##### POST /api/v2/sat/area/{index}

Push a temperature reading for a specific area (multi-area mode). Index range: 0-3.

**Request body:** Plain numeric string, e.g., `"20.5"`.

##### GET /api/v2/sat/weather

Returns the current weather data used by the SAT heating curve (outside temperature source, forecast, etc.).

##### POST /api/v2/sat/settings/{name}

Update a named SAT setting. Authentication required.

**Parameters:** `{name}` is the setting name. The handler accepts the full SAT setting vocabulary, including:

`heating_curve`, `boiler_capacity`, `max_modulation`, `dhw_setpoint`, `max_setpoint`, `min_start_setpoint`, `dhw_enabled`, `dhw_enable`, `interval`, `push_setpoint`, `follow_thermostat`, `curve_self_tune`, `flame_off_offset`, `overshoot_protection`, `flow_offset`, `summer_simmer`, `summer_threshold`, `summer_min_hours`, `simulation`, `ble_enable`, `ble_mac`, `ble_interval`, `preset_sync`, `preset_sync_topic`, `multi_area`, `multi_area_count`, `mod_sup_delay`, `mod_sup_offset`, `target_temp_step`, `min_pressure`, `max_pressure`, `max_pressure_drop`, `preset_comfort`, `preset_eco`, `preset_away`, `preset_sleep`, `preset_activity`, `preset_home`, `solar_gain`, `solar_freeze_integral`, `window_detection`, `sensor_max_age`, `error_monitoring`, `cycles_per_hour`, `after_stop`, `valve_offset`, `heating_mode`, `heating_system`, `manufacturer`, `control_mode`, `preset`, `reset_integral`.
`heating_curve`, `boiler_capacity`, `max_modulation`, `dhw_setpoint`, `max_setpoint`, `min_start_setpoint`, `dhw_enabled`, `dhw_enable`, `interval`, `push_setpoint`, `follow_thermostat`, `fireplace_mode`, `flame_off_offset`, `overshoot_protection`, `flow_offset`, `summer_simmer`, `summer_threshold`, `summer_min_hours`, `simulation`, `ble_enable`, `ble_mac`, `ble_interval`, `preset_sync`, `preset_sync_topic`, `multi_area`, `multi_area_count`, `mod_sup_delay`, `mod_sup_offset`, `target_temp_step`, `min_pressure`, `max_pressure`, `max_pressure_drop`, `preset_comfort`, `preset_eco`, `preset_away`, `preset_sleep`, `preset_activity`, `preset_home`, `solar_gain`, `solar_freeze_integral`, `window_detection`, `sensor_max_age`, `error_monitoring`, `cycles_per_hour`, `after_stop`, `valve_offset`, `heating_mode`, `heating_system`, `manufacturer`, `control_mode`, `preset`, `reset_integral`.

**Request body:** New value as plain string or JSON `{"value": "..."}`. The `reset_integral` setting name takes no value (the action is implicit).

**Response (HTTP 200):**

```json
{"status": "ok", "setting": "heating_curve", "value": "1.8"}
```

Unknown setting names return HTTP 404. Setting `simulation` to `true` while a real boiler answers on the bus is refused with HTTP 409 and the body `{"error":{"status":409,"message":"simulation unavailable: boiler hardware detected"}}` (TASK-795); the SAT simulation is a bench mode for a unit without a boiler. This endpoint mirrors the full MQTT `sat/<setting>` command vocabulary, providing parity between REST and MQTT configuration.

##### GET / POST / DELETE /api/v2/sat/markers

Manage user-placed heating-curve calibration markers (TASK-586). Markers are persisted in `/sat_markers.json` on LittleFS. The web UI renders them as anchor points on the heating-curve graph.

- **GET** returns the marker array (or `[]` when no markers exist).
- **POST** appends a marker. Body: `{"outside_temp": 5.0, "flow_temp": 55.0, "label": "optional text"}`. `outside_temp` must lie in -15..25, `flow_temp` in 10..90. Returns HTTP 201 with `{"id": N}`. Maximum 20 markers; further `POST` returns HTTP 409.
- **DELETE** `/api/v2/sat/markers/{id}` removes the marker with the given integer id.

##### GET / PATCH /api/v2/sat/sensor-areas

Manage the DS18B20-to-SAT-area mapping for multi-area mode (TASK-587). Each of four areas (`0..3`) can be bound to a Dallas sensor by its 16-character ROM address.

- **GET** returns the current mapping:
  ```json
  {"areas":[{"index":0,"sensor":"28FF64D1841703F1"},{"index":1,"sensor":""},{"index":2,"sensor":""},{"index":3,"sensor":""}]}
  ```
- **PATCH** (or POST / PUT) updates one mapping. Body: `{"area": 0, "sensor": "28FF64D1841703F1"}`. An empty `sensor` string clears the slot. The 16-character ROM address must be hex; non-hex returns HTTP 400.

##### GET /api/v2/sat/weather

Returns the current weather data used by the SAT heating curve (Open-Meteo source).

##### GET /api/v2/sat/weather/needs-setup

Reports whether the SAT weather onboarding wizard should be shown. Returns `{"needs_setup": true|false, "has_key": true|false}`. The flag becomes `true` after the 5-minute startup grace window if neither OT MsgID 27 (outside temperature) nor a valid weather record is available (TASK-511).

##### SAT BLE roster (ESP32 only)

The BLE roster surfaces nearby BLE temperature sensors discovered by the ESP32-S3 radio and lets the user promote one to the active room-temperature source (TASK-508).

| Method | Path | Description |
|---|---|---|
| GET | `/api/v2/sat/ble/discovery` | Stream the current roster as JSON (MAC, RSSI, label, last seen). |
| POST | `/api/v2/sat/ble/select` | Body `{"mac": "AA:BB:CC:DD:EE:FF"}`: promote the roster entry to the active SAT BLE sensor. |
| POST | `/api/v2/sat/ble/label` | Body `{"mac": "AA:BB:CC:DD:EE:FF", "label": "Living room"}`: set the persistent label for a roster slot. |
| POST or DELETE | `/api/v2/sat/ble/forget` | Body `{"mac": "AA:BB:CC:DD:EE:FF"}`: drop the slot and clean up its HA discovery entries. |
| POST or PUT | `/api/v2/sat/ble/bindkey` | Body `{"mac": "AA:BB:CC:DD:EE:FF", "key": "<32 hex>"}`: set the per-sensor encrypted-MiBeacon bindkey. If the MAC is new a roster slot is allocated for it; an empty `key` clears the stored bindkey. Returns HTTP 507 when the roster is full. |
| POST or PUT | `/api/v2/sat/ble/rescan` | No body: search for sensors. Starts the scanner until the next restart when no sensor was chosen. |

`select`, `label`, and `forget` return HTTP 404 when the supplied MAC is not in the roster. The `bindkey` value is a **write-only secret** (validated as empty or exactly 32 hex chars, else 400; never logged, never echoed back; the roster/discovery responses expose only a `has_bindkey` / `has_key` boolean). These endpoints are not present on builds without BLE support (route returns 404).

---

#### OTDirect (OT-Direct mode only)

These endpoints are only available in OT-Direct mode, on hardware without a PIC. In PIC gateway mode, all endpoints return 503 Service Unavailable.

##### GET /api/v2/otdirect/status

Returns OTDirect operating mode, schedule counts, thermostat connection status, bypass relay state, and boiler connection state.

**Response:**

```json
{
  "otdirect_status": {
    "mode": "gateway",
    "bypass": false,
    "stepup": true,
    "monitor_mode": false,
    "master_mode": false,
    "thermostat_connected": true,
    "schedule_total": 12,
    "schedule_active": 11,
    "schedule_disabled": 1,
    "overrides_active": 2,
    "ot_online": true,
    "thermostat": true,
    "boiler": true
  }
}
```

##### POST /api/v2/otdirect/mode

Set OTDirect operating mode.

**Query parameter:** `mode=gateway|monitor|bypass|master|loopback`

| Mode | PIC code | Description |
|------|----------|-------------|
| `gateway` | `GW=1` | Full gateway: scheduler + thermostat forwarding + overrides (default) |
| `monitor` | `GW=0` | Transparent pass-through: all frames forwarded unmodified (PIC parity, TASK-438) |
| `bypass` | `GW=P` | Thermostat wired directly to boiler via relay; OTDirect inactive. **Not available in this release:** no relay support; the mode falls back to gateway and `GW=P` answers `NG`. |
| `master` | `GW=S` | Standalone OT master: scheduler only, no thermostat expected |
| `loopback` | `GW=L` | Internal test: simulated boiler responses, no hardware needed |

Note (TASK-438): `monitor` is now mapped to `GW=0` for parity with PIC firmware conventions. The pre-2.0 mapping that used `GW=0` for bypass has been moved to the `GW=P` alias.

##### GET /api/v2/otdirect/settings

Returns the persisted OT-direct configuration settings: mode, the setback temperature and ventilation. SAT is the only temperature controller on OT-Direct; the former heating curve and PI room compensation parameters are removed. On a thermostat loss OT-Direct no longer sends a setback flow setpoint (TASK-1806, like the PIC): after about 3 s without thermostat frames (TASK-1802) the gateway sends its own frames with CH off, unless a CS= is in force. `setback_temp` and the FS= fail-safe flag are still stored and accepted, but no longer used.

**Response:**

```json
{
  "otdirect_settings": {
    "mode": 1,
    "setback_temp": 15.0,
    "vent_enable": false,
    "open_bypass": false,
    "auto_bypass": false,
    "free_vent_enable": false,
    "vent_setpoint": 0
  }
}
```

##### POST /api/v2/otdirect/settings

Update OT-direct settings. Only provided parameters are updated. Accepts form parameters: `setbacktemp`, `ventenable`, `openbypass`, `autobypass`, `freeventenable`, `ventsetpoint`. Unknown parameters are ignored.

The gateway sends `ventenable`, `openbypass`, `autobypass` and `freeventenable` to the ventilation unit in its own MsgID 70 message; a changed setting goes out with the next one. It does not change a MsgID 70 message of the thermostat, and a thermostat that sends MsgID 70 itself decides alone.

On the OTGW32 the gateway does not ask for the solar storage status (MsgID 101) by itself, because that request also sets the solar mode. `PM=101` still asks for it, with solar mode 0: completely off.

##### GET /api/v2/otdirect/overrides

Returns all active stored response overrides and response modifiers. Uses chunked JSON streaming transfer for potentially large override lists.

##### POST /api/v2/otdirect/overrides

Manage per-message-ID overrides.

**Query parameters:**
- `action=sr&msgid=X&value=HHHH` : set stored response for message ID X to a hex value of 1 to 4 digits
- `action=cr&msgid=X` : clear stored response for message ID X
- `action=rm&msgid=X&value=HHHH` : set response modifier (mask applied to boiler response)
- `action=cm&msgid=X` : clear response modifier
- `action=ui&msgid=X` : mark message ID as unknown (gateway returns UNKNOWN_DATA_ID)
- `action=ki&msgid=X` : mark message ID as known again

`msgid` is a number of 1 to 3 digits, from 0 to 127. Anything else gives `400` and changes nothing. `action=ui` never marks the message IDs that every boiler must know: 0, 1, 3, 14, 17 and 25.

---

#### Webhook

##### POST /api/v2/webhook/test

Trigger a test webhook delivery. Sends the configured webhook URL an HTTP POST with a test payload. Authentication required.

**Query parameter:** `state=on|off|1|0` : payload state to simulate.

On a board without PSRAM the sender runs only when the webhook or the weather fetch is on. Without a sender the answer is `409` when the webhook is off or has no URL, and `503` when the sender could not start yet for lack of memory.

---

#### Simulation

##### GET /api/v2/simulate

Returns current simulation mode status.

##### POST /api/v2/simulate/start

Enable OpenTherm message simulation mode. In this mode, fake OT frames are injected into the processing pipeline without hardware, allowing full MQTT and HA integration testing on a desk.

##### POST /api/v2/simulate/stop

Disable simulation mode.

---

#### Filesystem

##### GET /api/v2/filesystem/files

Returns a listing of all files in LittleFS with sizes.

##### GET /api/v2/filesystem/hash-check

Returns the filesystem content hash compared to the firmware hash. Used to detect mismatches after a firmware-only OTA update.

---

#### MQTT Discovery Verification (ADR-062)

These endpoints expose the bitmap-driven discovery publisher and its verification window. They are the runtime contract used by the web UI Maintenance page and by Home Assistant integration scripts.

##### GET /api/v2/discovery

Returns the current discovery state and counters.

```json
{
  "verification": {
    "active": false,
    "last_epoch": 1774548600,
    "last_missing": 0,
    "last_orphan": 0,
    "last_outcome": "clean"
  },
  "counters": {
    "published_topics": 217,
    "pending_ids": 0,
    "verify_runs": 4,
    "republish_triggered": 1
  },
  "settings": {
    "auto_verify": true
  }
}
```

`last_outcome` is one of `clean`, `missing`, `aborted_heap`, `aborted_disconnect`, `unknown`.

##### POST /api/v2/discovery/verify

Starts a verification window. The firmware subscribes to its own discovery prefix, counts retained config topics, and reports `missing` and `orphan` totals. Authentication required.

Refused with HTTP 503 when MQTT is disconnected or free heap is below the verification threshold. Refused with HTTP 409 when a verification window is already active or when the drip publisher still has pending IDs. Returns HTTP 202 on success with `{"status":"verification_started","expected":N,"window_ms":15000}`.

##### POST /api/v2/discovery/republish

Marks every discovery topic pending for the drip publisher. Authentication required.

Subject to a 60-second cooldown to prevent the drip queue being held permanently non-empty (TASK-356). Successive invocations within the cooldown return HTTP 429 with the remaining seconds. Returns HTTP 200 with `{"status":"marked_pending","count":N}` on success.

#### Debug Dump

##### GET /api/v2/debug

Returns a single flat JSON object summarising build identity, runtime state, settings, MQTT state, OT bus state, heap and discovery counters, SAT runtime, and OTDirect runtime where applicable. Authentication required.

This is the primary diagnostic snapshot used when filing issues; the field set is intentionally broad and not part of the public contract; fields may be added in any release. Sensitive values (`http_passwd`, `mqtt.passwd`, `sat.weather_key`) are masked to `"***"` when set.

#### Monitor graph history

##### GET /api/v2/graph/history

Returns the device-side history of the Monitor > Graph series (TASK-1296): oldest first, as JSON columns `flow`, `ret`, `chSet`, `roomSet`, `room`, `outside`, `mod`, `flame`, `dhw_on` and `ch`, plus `interval_s`, `newest_age_ms`, `count` and `scale`. A board without PSRAM serves up to 120 slots of 30 s (1 hour). A board with PSRAM keeps 7 days (5040 slots of 120 s) and serves 24 hours (720 slots) by default; `?hours=N` (1 to 168; a missing or invalid value means 24) asks for another window, capped at what the ring holds. A response holds at most 1008 slots, so a longer window comes back thinned to longer slots (`?hours=168` gives 1008 slots of 600 s), each with the newest value of its group and the flags of any slot in it (TASK-1963, ADR-245). `interval_s` says the slot length. While SAT is enabled the history also has a `satTarget` column, the SAT target (`target_temp` of the SAT status; TASK-2018, ADR-256); the column is left out when no slot of the window holds a SAT target, so a client must treat it as optional. Temperatures are integers, the value times `scale` (10); `null` means there is no sample for that slot. `newest_age_ms` is the age of the END of the newest slot; slot `i` starts at `now - newest_age_ms - (count - i) * interval_s * 1000`. The web UI loads it when the Graph tab opens (again after 10 minutes) and merges it by time into the samples it collects itself, stamping each slot with its start. Dallas sensors are not recorded. The history is held in RAM (2 KB internal RAM without PSRAM, 79 KB PSRAM with PSRAM) and starts empty after a reboot. No authentication is needed. HTTP 503 with `Retry-After: 1` when the heap is low; below 4096 bytes of largest free block the connection is closed without a response (see the error codes above).

#### Network

##### GET /api/v2/network/scan

Initiates and polls an asynchronous WiFi scan (TASK-585). The v2 web UI does not call it.

- First call: starts the scan and returns `{"status":"scanning"}`.
- Subsequent calls while the scan is in progress: returns `{"status":"scanning"}`.
- After the scan completes: returns `{"status":"ready","count":N,"networks":[...]}` once. Each `networks` entry is `{"ssid":"...", "rssi":-60, "channel":6, "secured":true, "connected":true}`.

Refused with HTTP 503 while a PIC flash operation is in progress (the radio cannot share CPU). The scan buffer is released after the result is served.

---

### WebSocket API

The firmware runs a WebSocket server that streams live OpenTherm log frames to connected browsers. This is the data source for the live OT log viewer and the real-time temperature graphs in the web UI.

For the full connection lifecycle, broadcast gating rules, and heap-backpressure state machine, see `docs/api/WEBSOCKET_FLOW.md`.

#### Connection

```
ws://{device-ip}:81/
```

The WebSocket server listens on **port 81** (separate from the HTTP server on port 80). No authentication is required. Maximum 3 simultaneous connections.

From JavaScript:

```javascript
const ws = new WebSocket("ws://otgw2.local:81/");
ws.onopen  = () => console.log("connected");
ws.onclose = () => setTimeout(reconnect, 3000);  // auto-reconnect
ws.onmessage = (event) => handleFrame(event.data);
```

#### Message Format

Each WebSocket message is a JSON object on a single line. The `type` field discriminates the message kind.

**OpenTherm log frame:**

```json
{
  "type": "otlog",
  "frame": "B4001FF04",
  "msgid": 0,
  "msgtype": "READ_ACK",
  "source": "boiler",
  "decoded": {
    "flamestatus": true,
    "chmodus": true,
    "dhwmode": false,
    "faultindicator": false
  },
  "timestamp": 1712345678
}
```

| Field | Description |
|-------|-------------|
| `type` | Always `"otlog"` for OT frames |
| `frame` | Raw 9-character OT frame string as received from PIC |
| `msgid` | OpenTherm message ID (0-127) |
| `msgtype` | Frame type: `READ_DATA`, `WRITE_DATA`, `READ_ACK`, `WRITE_ACK`, `DATA_INVALID`, `UNKNOWN_DATA_ID` |
| `source` | Frame origin: `thermostat`, `boiler`, `gateway`, `answer` |
| `decoded` | Key-value pairs of decoded fields for this message ID (structure varies by ID) |
| `timestamp` | Unix timestamp at frame receipt |

**Keepalive ping:**

The server sends a ping frame every 15 seconds. The WebSocket library handles ping/pong automatically. If two consecutive pings go unanswered, the server closes the connection.

**Flash progress event:**

During OTA firmware updates, progress events are broadcast:

```json
{
  "type": "flash",
  "progress": 42,
  "total": 100,
  "phase": "writing"
}
```

**SAT status event:**

When SAT is active, state change events are broadcast on significant transitions:

```json
{
  "type": "sat",
  "event": "flame_on",
  "setpoint": 43.1,
  "mode": "continuous"
}
```

#### Reconnection Behavior

The browser SPA implements automatic reconnection with a 3-second delay after disconnection. If the device reboots, the browser detects the close event and reconnects when the device comes back online. There is no message history; the stream is live-only.

The SPA hardens the reconnect against re-entry of `initOTLogWebSocket()` so a fast page reload cannot leak duplicate WebSocket clients on the firmware (TASK-563).

#### Heap Backpressure

When free heap falls below the warning threshold, the server stops sending WebSocket messages (`canSendWebSocket()` returns false). This protects against heap exhaustion under heavy MQTT + HTTP + WebSocket concurrent load. Messages dropped during this period are lost; the stream resumes when heap recovers.

---

### MQTT API

The MQTT interface is the primary integration method for Home Assistant and other home automation platforms.

For the complete topic inventory (every published value, every accepted command, retained/non-retained flags, and payload examples), see `docs/api/MQTT.md`. The tables in this chapter are a quick reference covering the most commonly used topics. Incoming command topics are dispatched by `handleMQTTcallback()` in `MQTTstuff.ino`, which parses the trailing topic segment and routes it to the corresponding handler.

#### Broker Configuration

Configure in Settings (web UI or REST API):

| Setting | Default | Description |
|---------|---------|-------------|
| `mqttbroker` | (empty) | Broker hostname or IP |
| `mqttport` | 1883 | Broker TCP port |
| `mqttuser` | (empty) | Username (optional) |
| `mqttpassword` | (empty) | Password (optional) |
| `mqttenable` | false | Enable MQTT client |
| `mqtttoptopic` | `OTGW` | Top-level topic namespace |
| `mqttuniqueid` | `otgw-{MAC}` | Unique device ID in topics |

#### Topic Namespace

All topics follow this structure:

```
{TopTopic}/value/{UniqueId}/{subtopic}      <-- published by firmware
{TopTopic}/set/{UniqueId}/{command}         <-- subscribed by firmware
```

Default example (with `TopTopic=OTGW`, `UniqueId=otgw-AABBCCDDEEFF`):

```
OTGW/value/otgw-AABBCCDDEEFF/boilertemperature    <-- "62.31"
OTGW/set/otgw-AABBCCDDEEFF/setpoint               <-- "21.5"
```

#### Connection Lifecycle

On connect:
1. Publishes `"online"` to `{TopTopic}/value/{UniqueId}` (retained). This is the birth message.
2. Configures Last Will to publish `"offline"` to the same topic on disconnect (retained).
3. Subscribes to `{TopTopic}/set/{UniqueId}/#` for incoming commands.
4. Subscribes to `homeassistant/status` for Home Assistant lifecycle detection.
5. Requests republish of all OT values so HA gets current state after reconnect.
6. Publishes firmware version, PIC status, and device info.

Note: Discovery state is intentionally not cleared on reconnect. MQTT retained messages survive an ESP reconnect on the broker. Discovery is only re-triggered on (a) firmware boot or MQTT settings change, and (b) Home Assistant restart (detected via `homeassistant/status` going offline then online).

#### Published Topics

All topics under the publish namespace are retained by default unless noted otherwise.

##### Firmware and Device Information

Published at startup, on reconnect, and every 5 minutes.

| Topic suffix | Value | Description |
|-------------|-------|-------------|
| `otgw-firmware/version` | `"2.0.0"` | Firmware version string |
| `otgw-firmware/reboot_count` | `"7"` | Total reboots since first flash |
| `otgw-firmware/reboot_reason` | `"Software/System restart"` | Last reboot cause |
| `otgw-firmware/uptime` | `"86400"` | Uptime in seconds (not retained) |
| `otgw-firmware/hardware_type` | `"otgw-original"` | Hardware-type slug (`otgw-original` on the Original OTGW) |
| `otgw-firmware/hardware_mode` | `"pic"` | Active hardware mode (`pic` or `otdirect`) |
| `otgw-firmware/network_mode` | `"wifi"` | Network mode (`wifi`, `ethernet`, or `ap`) |
| `otgw-firmware/boiler/unsupported_msgids` | `"14W,24R,26R"` | MsgIDs the boiler answered with Unknown-DataID: `<id>R` for a read, `<id>W` for a write (retained; republished at every connect, also empty) |
| `otgw-firmware/boiler/supported_msgids` | `"0R,3R,5R,25R,1W,16W"` | MsgIDs the boiler acknowledged (read ack `<id>R`, write ack `<id>W`); the `blAR`/`blAW` columns of `GET /api/v2/otgw/ot-support`. Retained, updated within a minute of a new MsgID and republished at every MQTT connect; published once at least one MsgID is known, never as an empty list |
| `otgw-firmware/thermostat/sent_msgids` | `"0R,3R,17R,1W,16W,24W"` | MsgIDs the thermostat sent as read (`<id>R`) or write (`<id>W`); the `tsR`/`tsW` columns of `GET /api/v2/otgw/ot-support`. Retained, same update rule as `supported_msgids` |

##### PIC Gateway Status

Published at startup, on reconnect, and every 5 minutes.

| Topic suffix | Value | Description |
|-------------|-------|-------------|
| `otgw-pic/version` | `"6.6"` | PIC firmware version |
| `otgw-pic/picavailable` | `"ON"` / `"OFF"` | PIC detected and responding |
| `otgw-pic/gateway_mode` | `"ON"` / `"OFF"` | Gateway mode active |
| `otgw-pic/boiler_connected` | `"ON"` / `"OFF"` | Boiler OT traffic seen |
| `otgw-pic/thermostat_connected` | `"ON"` / `"OFF"` | Thermostat OT traffic seen |
| `otgw-pic/otgw_connected` | `"ON"` / `"OFF"` | Serial link to PIC alive |

##### OT Direct Status (OT-Direct mode only)

Published only in OT-Direct mode, on hardware without a PIC. In PIC gateway mode, only `otgw-otdirect/available` is published with value `"OFF"`.

| Topic suffix | Value | Description |
|-------------|-------|-------------|
| `otgw-otdirect/available` | `"ON"` / `"OFF"` | OT-direct hardware present |
| `otgw-otdirect/mode` | `"gateway"` | Current operating mode |
| `otgw-otdirect/bypass` | `"ON"` / `"OFF"` | Bypass relay active |
| `otgw-otdirect/thermostat_connected` | `"ON"` / `"OFF"` | Thermostat frame received within timeout |
| `otgw-otdirect/schedule_active` | `"11"` | Active schedule entry count |
| `otgw-otdirect/overrides_active` | `"2"` | Active write-override count |
| `otgw-otdirect/boiler_connected` | `"ON"` / `"OFF"` | Boiler OT bus active |
| `otgw-otdirect/ot_online` | `"ON"` / `"OFF"` | OT serial bus alive |

##### OpenTherm Status Flags (Message ID 0)

Published when flag values change.

| Topic suffix | Value | Description |
|-------------|-------|-------------|
| `chenable` | `"ON"` / `"OFF"` | Central heating enable (thermostat to boiler) |
| `dhwenable` | `"ON"` / `"OFF"` | DHW (hot water) enable |
| `flamestatus` | `"ON"` / `"OFF"` | Burner flame active |
| `chmodus` | `"ON"` / `"OFF"` | Central heating mode active (boiler to thermostat) |
| `dhwmode` | `"ON"` / `"OFF"` | DHW mode active |
| `faultindicator` | `"ON"` / `"OFF"` | Boiler fault indicator |
| `diagnosticindicator` | `"ON"` / `"OFF"` | Diagnostic indicator |
| `status_master` | text | Full master status word as text |
| `status_slave` | text | Full slave status word as text |

##### OpenTherm Numeric Values

Published when the corresponding message ID is received from the boiler or thermostat. Values are decimal strings. All temperatures in degrees Celsius, pressure in bar, modulation in percent.

| Topic suffix | Unit | OpenTherm Message ID |
|-------------|------|---------------------|
| `controlsetpoint` | C | 1 |
| `roomsetpoint` | C | 16 |
| `roomtemperature` | C | 24 |
| `boilertemperature` | C | 25 |
| `dhwtemperature` | C | 26 |
| `outsidetemperature` | C | 27 |
| `returnwatertemperature` | C | 28 |
| `dhwsetpoint` | C | 56 |
| `maxchwatersetpoint` | C | 57 |
| `chwaterpressure` | bar | 18 |
| `relmodlvl` | % | 17 |
| `maxrelmodlvl` | % | 14 |
| `dhw_flowrate` | l/min | 13 |
| `exhaust_temperature` | C | 33 |
| `boiler_fan_speed` | rpm | 35 |
| `electrical_current_burner_flame` | uA | 36 |

The exact set of published topics depends on which message IDs your boiler and thermostat exchange. Any message ID with a defined label generates a corresponding topic.

##### Source-Separated Topics (Optional)

When `mqttseparatesources` is enabled, OpenTherm values are additionally published with a sibling-suffix shape (ADR-097):

```
{TopTopic}/value/{UniqueId}/{label}_thermostat   <-- what the thermostat sent or received
{TopTopic}/value/{UniqueId}/{label}_boiler       <-- what the boiler received or sent
```

Sibling-suffix names (`<label>_<source>`) replace the older subtopic shape so HA-discovery `state_topic` regex stays anchored to a single segment. There is no `_gateway` or `_answer` topic. A gateway-substituted write (R-prefix) goes to `_boiler`; a gateway answer (A-prefix) goes to `_thermostat`, and also to `_boiler` when it is a proxy answer with no boiler response behind it (ADR-103). A gateway override therefore shows as a difference between `_thermostat` and `_boiler`.

This allows Home Assistant automations to distinguish between what the thermostat requested and what the boiler received.

##### Self-Describing Topic Names (ADR-106, default in 2.0.0)

Released 2.0.0 firmware publishes OpenTherm values under self-describing topic names: each label conveys its OT semantic role and unit in the topic itself (for example, `tboiler_c`, `controlsetpoint_c`, `chmodus`, `flame_status`). The legacy short names from the 1.4.x line (`boilertemperature`, `controlsetpoint`, …) remain available via the toggle `settings.mqtt.bUseLegacyOtTopics = true` for users who cannot migrate dashboards or automations. This is a breaking change for fresh installs; the toggle is the supported downgrade path.

##### HA-Core Alias Topics (ADR-105, opt-in)

When `settings.mqtt.bHaCoreAliasEnable` is `true`, 37 additional topic aliases are published under names that match the Home Assistant Core `opentherm_gw` integration. This gives users migrating from the HA-Core integration drop-in compatibility for existing automations. The aliases are pure mirrors; firmware-side semantics remain unchanged.

##### S0 Pulse Counter

Published when S0 counting is enabled.

| Topic suffix | Unit | Description |
|-------------|------|-------------|
| `s0pulsecount` | pulses | Pulse count in current interval |
| `s0pulsecounttot` | pulses | Total pulse count since boot |
| `s0powerkw` | kW | Calculated instantaneous power |

##### Dallas Temperature Sensors

Published when sensors are enabled. The topic suffix is the 1-Wire address (e.g., `28FF64D1841703F1`) or the assigned label if `gpiosensorslegacyformat` is off.

##### SAT Topics

Published every SAT control loop interval (default 30 seconds) when SAT is enabled.

| Topic suffix | Retained | Description |
|-------------|---------|-------------|
| `sat/mode` | yes | `"off"`, `"continuous"`, `"pwm"` |
| `sat/active` | yes | `"true"` when SAT is actively controlling |
| `sat/setpoint` | yes | Final flow temperature setpoint sent to boiler (C) |
| `sat/target` | yes | Target room temperature (C) |
| `sat/climate_target` | yes | Target on the Home Assistant thermostat card: SAT's target while SAT is enabled, the thermostat setpoint (TrSet) while SAT is off (°C). Also published while SAT is off (TASK-1979) |
| `sat/climate_current` | yes | Room temperature on the thermostat card: the temperature SAT regulates on while SAT is enabled, the thermostat room temperature (Tr) while SAT is off (°C). Also published while SAT is off (TASK-1979) |
| `sat/heating_curve` | yes | Heating curve calculated value (C) |
| `sat/pid_output` | yes | PID controller output = curve + P + I + D |
| `sat/error` | no | PID error = target - room temperature (C) |
| `sat/pid_p` | no | Proportional term |
| `sat/pid_i` | no | Integral term |
| `sat/pid_d` | no | Derivative term |
| `sat/room_temp` | no | Room temperature used by PID (C) |
| `sat/outside_temp` | no | Outside temperature used by heating curve (C) |
| `sat/boiler_status` | no | Boiler state code (0=Off ... 14=Cooling) |
| `sat/flame_status` | no | `"healthy"`, `"stuck_on"`, `"short_cycling"`, etc. |
| `sat/cycle_class` | no | `"good"`, `"overshoot"`, `"underheat"`, `"short"` |
| `sat/safety_tripped` | yes | `"true"` when safety shutdown is active |
| `sat/ot_link_lost` | yes | `"true"` while SAT has seen no boiler reply for 30 s (TASK-1365) |
| `sat/no_ignition` | yes | `"true"` while CH is asked for 180 s without flame (TASK-1882, diagnostic only) |
| `sat/heating_failure` | yes | `"true"` after 15 min at the maximum with a room rise < 0.5 C (TASK-1882, diagnostic only) |
| `sat/outside_src` | yes | Where SAT's outside temperature came from: `sensor` (a value someone or a sensor supplied), `weather` (the Open-Meteo fetch) or `none`; also `outside_src` in `GET /api/v2/sat/status` (TASK-3254) |
| `sat/outside_temp_missing` | yes | `"true"` while SAT has no outside temperature younger than 1 hour (TASK-1390) |
| `sat/flow_temp_missing` | yes | `"true"` while the boiler's flow temperature (MsgID 25) is Data-Invalid or older than 60 s (ADR-333) |
| `sat/confirm_state` | yes | State of the confirmation timeout: `"off"`, `"inactive"`, `"waiting"`, `"ok"` or `"expired"`. At `"expired"` SAT switched itself off because the outside controller no longer confirmed (ADR-439) |
| `sat/stop_reason` | yes | `"confirmation_missing"` after such a stop, else `"none"` |
| `sat/pressure` | no | Smoothed system water pressure (bar) |
| `sat/pressure_alarm` | no | `"true"` when pressure alarm is active |
| `sat/power` | no | Estimated boiler power (kW) |
| `sat/energy_total` | yes | Cumulative energy usage (kWh, for HA energy dashboard) |
| `sat/curve_recommendation` | no | `"increase"`, `"decrease"`, `"hold"`, `"insufficient"` |
| `sat/preset_comfort` | yes | Comfort preset temperature (C) |
| `sat/preset_eco` | yes | Eco preset temperature (C) |
| `sat/preset_away` | yes | Away preset temperature (C) |
| `sat/preset_sleep` | yes | Sleep preset temperature (C) |
| `sat/thermal_coeff` | yes | Learned thermal drop coefficient |
| `sat/window_open` | no | Window-open detection state |
| `sat/solar_gain` | no | Solar gain compensation active |
| `sat/summer_active` | no | Summer simmer suppression active |

Additional settings echo topics, BLE sensor topics, and multi-zone topics are documented in `docs/api/MQTT.md`, section "SAT (Smart Autotune Thermostat)".

##### Raw OpenTherm Message (Optional)

When `mqttotmessage` is enabled:

| Topic suffix | Value | Description |
|-------------|-------|-------------|
| `otmessage` | `"T80000200"` | Raw OpenTherm frame string as received from PIC |

#### Subscribed Topics (Commands)

The firmware subscribes to `{TopTopic}/set/{UniqueId}/#`. The trailing segment after `set/{UniqueId}/` selects the command; `handleMQTTcallback()` routes each match to the matching OTGW PIC command or internal handler.

##### Direct Control Commands (Quick Reference)

Publish a plain text payload to these topics. This table is a quick reference for the most commonly used command topics; the authoritative list lives in `docs/api/MQTT.md`.

| Topic suffix | Payload | OTGW command | Description |
|-------------|---------|-------------|-------------|
| `setpoint` | `"21.5"` | `TT=21.50` | Temporary room temperature setpoint |
| `constant` | `"21.5"` | `TC=21.50` | Constant room temperature setpoint (persists over thermostat cycles) |
| `outside` | `"8.0"` | `OT=8.0` | Outside temperature override |
| `hotwater` | `"1"` / `"0"` / `"P"` | `HW=1` / `HW=0` / `HW=P` | Hot water on / off / one-time push |
| `gatewaymode` | `"1"` / `"0"` | `GW=1` / `GW=0` | Gateway mode / monitor mode |
| `maxchsetpt` | `"80"` | `SH=80` | Max CH water setpoint (C) |
| `maxdhwsetpt` | `"60"` | `SW=60` | Max DHW setpoint (C) |
| `maxmodulation` | `"100"` | `MM=100` | Max relative modulation level (%) |
| `ctrlsetpt` | `"55.0"` | `CS=55.0` | Direct control setpoint (bypasses thermostat) |
| `chenable` | `"1"` / `"0"` | `CH=1` / `CH=0` | Central heating enable bit |
| `coolingenable` | `"1"` / `"0"` | `CE=1` / `CE=0` | Cooling enable bit |
| `summermode` | `"1"` / `"0"` | `SM=1` / `SM=0` | Summer mode (persisted to flash) |
| `outside_temp` | `"8.0"` | `OT=8.0` | Outside temperature override (alias of `outside`) |
| `setback` | `"15.0"` | `SB=15.0` | Setback temperature override |
| `ventsetpt` | `"50"` | `VS=50` | Ventilation setpoint |
| `temperaturesensor` | `"O"` / `"R"` | `TS=O` / `TS=R` | Temperature sensor function (outside / return) |
| `addalternative` | `"34"` | `AA=34` | Add OT MsgID to alternative-request rotation |
| `delalternative` | `"34"` | `DA=34` | Remove OT MsgID from alternative-request rotation |
| `unknownid` / `knownid` | `"34"` | `UI=34` / `KI=34` | Mark MsgID as unknown / known |
| `priomsg` | `"5"` | `PM=5` | Set priority message |
| `setresponse` | `"18:1,230"` | `SR=18:1,230` | Set stored response |
| `clearrespons` | `"34"` | `CR=34` | Clear stored response |
| `resetcounter` | `"HBS"` | `RS=HBS` | Reset a boiler counter (`HBS`, `HBH`, `HPS`, `HPH`, `WBS`, `WBH`, `WPS`, `WPH`); any other value is refused |
| `gpioa` / `gpiob` | `"0".."7"` | `GA=…` / `GB=…` | Set GPIO A / B function |
| `leda`..`ledf` | letter | `LA=…`..`LF=…` | Set LED A..F function (B/C/E/F/H/M/O/P/R/T/W/X) |
| `resetgateway` | (ignored) | hardware reset | Hardware-reset the PIC (payload ignored) |
| `command` | `"TT=21.50"` | (raw) | Raw OTGW command passthrough |

Note: Commands are only processed when an OT command interface (PIC or OTDirect) is detected. If no interface is available, MQTT commands are surfaced in the default debug stream and discarded (no longer silently dropped, per change set commit 5571d9b7).

##### SAT Command Topics

Topic: `{TopTopic}/set/{UniqueId}/sat/<command>`. Command names are matched case-insensitively; an unknown command is ignored.

| Topic suffix | Payload | Description |
|-------------|---------|-------------|
| `sat/target` | `"21.0"` (5 to 30) | Set target room temperature (°C) |
| `sat/climate_target` | `"21.5"` (5 to 30) | The Home Assistant thermostat card's target (°C). While SAT is enabled it sets SAT's target like `sat/target` (and selects a preset with the same temperature); while SAT is off it sends `TT=<value>` as before (TASK-1979) |
| `sat/indoor_temp` | `"20.8"` | Push external room temperature (°C); valid for 5 minutes, so repeat it |
| `sat/outdoor_temp` | `"7.5"` | Push external outdoor temperature (°C) |
| `sat/pv_surplus_w` | `"1500"` (0 to 50000) | Push PV surplus power (W) for PV boost |
| `sat/enabled` | `"true"` / `"false"` (also `"on"` / `"off"`, `"1"` / `"0"`) | Enable / disable SAT |
| `sat/control_mode` | `"continuous"` / `"pwm"` / `"auto"` (or `"1"` / `"2"` / `"0"`) / `"off"` | Ignored since this version: SAT chooses between continuous and PWM by itself and the command only writes a log line (so Home Assistant automations that send it do not break). `"off"` still switches SAT off, the same as `sat/enabled` 0 |
| `sat/preset` | `"comfort"` / `"eco"` / `"away"` / `"sleep"` / `"activity"` / `"home"` / `"none"` | Apply a preset; `"none"` clears it |
| `sat/weather_lat` | `"52.3702"` (-90 to 90) | Set the weather location latitude; anything but one number in range is ignored. State is retained on `sat/weather_lat`. Ignored while the location opt-out is set: clear `ui_locationoptout` first |
| `sat/weather_lon` | `"4.8952"` (-180 to 180) | Set the weather location longitude; same rule, and ignored while the location opt-out is set. State is retained on `sat/weather_lon` |
| `sat/heating_mode` | `"comfort"` / `"eco"` | Set heating mode |
| `sat/sun_elevation` | `"32.5"` (-90 to 90) | Push sun elevation (degrees) |
| `sat/window` | `"open"` / `"on"` / `"1"` = open, anything else = closed | Set window state (only acted on when window detection is enabled) |
| `sat/valves_open` | `"true"` / `"1"` / `"open"` = open, anything else = closed | Report the TRV valves open state |
| `sat/reset_integral` | (ignored) | Reset the PID integral |
| `sat/flush` | (ignored) | Flush short-lived data (PID integral and cycle window) |
| `sat/confirm` | `"1"`, not retained | The outside controller still decides: starts the confirmation period of SAT again (ADR-439). A retained message is refused; it never switches SAT on |
| `sat/area/{0-3}` | `"20.5"` | Push an area temperature (multi-area mode) |
| `sat/zone/{1-4}/room_temp` | `"20.5"` (-10 to 50) | Push a zone room temperature |
| `sat/zone/{1-4}/setpoint` | `"21.0"` (5 to 30) | Set a zone setpoint |

The commands below pass the payload unchanged to the named setting, the same setting that `POST /api/v2/settings` writes. The change is saved to flash:

| Topic suffix | Setting |
|-------------|---------|
| `sat/pwm_switch_margin` | `SATpwmswitchmargin` |
| `sat/heating_system` | `SATsystem` |
| `sat/manufacturer` | `SATmanufacturer` |
| `sat/max_modulation` | `SATmaxmodulation` |
| `sat/dhw_setpoint` | `SATdhwsetpoint` |
| `sat/max_setpoint` | `SATmaxsetpoint` |
| `sat/dhw_enabled` | `SATdhwenabled` |
| `sat/dhw_enable` | `SATdhwenable` |
| `sat/interval` | `SATinterval` |
| `sat/push_setpoint` | `SATpushsetpoint` |
| `sat/follow_thermostat` | `SATfollowthermostat` |
| `sat/curve_self_tune` | `SATcurveselftune` |
| `sat/fireplace_mode` | `SATfireplace` |
| `sat/mqtt_fallback` | `SATmqttfallback` |
| `sat/external_temp` | `SATexternaltemp` |
| `sat/flame_off_offset` | `SATflameoffset` |
| `sat/min_start_setpoint` | `SATminstartsetpoint` |
| `sat/overshoot_protection` | `SATovershootprotection` |
| `sat/flow_offset` | `SATflowoffset` |
| `sat/summer_simmer` | `SATsummersimmer` |
| `sat/summer_threshold` | `SATsummerthreshold` |
| `sat/summer_min_hours` | `SATsummerminhours` |
| `sat/simulation` | `SATsimulation` |
| `sat/ble_enable` | `SATbleenable` |
| `sat/ble_failover` | `SATblefailover` |
| `sat/ble_mac` | `SATblemac` |
| `sat/room_source` | `SATroomsource` |
| `sat/ble_interval` | `SATbleinterval` |
| `sat/preset_sync` | `SATpresetsync` |
| `sat/preset_sync_topic` | `SATpresetsynctopic` |
| `sat/multi_area` | `SATmultiarea` |
| `sat/multi_area_count` | `SATmultiareacount` |
| `sat/heating_curve_coeff` | `SATcoefficient` |
| `sat/mod_sup_delay` | `SATmodsupdelay` |
| `sat/mod_sup_offset` | `SATmodsupoffset` |
| `sat/boiler_capacity` | `SATboilercapacity` |
| `sat/dhw_capacity` | `SATdhwcapacity` |
| `sat/boiler_min_power` | `SATboilerminpower` |
| `sat/target_temp_step` | `SATtempstep` |
| `sat/min_pressure` | `SATminpressure` |
| `sat/max_pressure` | `SATmaxpressure` |
| `sat/max_pressure_drop` | `SATmaxpressdrop` |
| `sat/preset_comfort` | `SATpresetcomfort` |
| `sat/preset_eco` | `SATpreseteco` |
| `sat/preset_away` | `SATpresetaway` |
| `sat/preset_sleep` | `SATpresetsleep` |
| `sat/preset_activity` | `SATpresetactivity` |
| `sat/preset_home` | `SATpresethome` |
| `sat/solar_gain` | `SATsolargain` |
| `sat/window_detection` | `SATwindowdetect` |
| `sat/sensor_max_age` | `SATsensormaxage` |
| `sat/error_monitoring` | `SATerrormon` |
| `sat/cycles_per_hour` | `SATcyclesperhour` |
| `sat/after_stop` | `SATafterstop` |
| `sat/valve_offset` | `SATvalveoffset` |
| `sat/solar_freeze_integral` | `SATsolarfreezeint` |
| `sat/zone_count` | `SATzonecount` |
| `sat/zone_timeout_s` | `SATzonetimeout` |
| `sat/solar_min_elevation` | `SATsolarminelev` |
| `sat/flush_threshold_h` | `SATflushtreshold` |
| `sat/pv_boost_enabled` | `SATpvboostenabled` |
| `sat/pv_boost_threshold_w` | `SATpvboostthresholdw` |
| `sat/pv_boost_hold_s` | `SATpvboostholds` |
| `sat/pv_boost_delta_c` | `SATpvboostdeltac` |
| `sat/pv_boost_max_indoor_c` | `SATpvboostmaxindoorc` |
| `sat/pv_boost_max_duration_min` | `SATpvboostmaxdurationmin` |
| `sat/pv_surplus_max_age` | `SATpvsurplusmaxage` |

##### Gateway Command Topics

On every board, under `{TopTopic}/set/{UniqueId}/otgw/`:

| Topic suffix | Payload | Description |
|-------------|---------|-------------|
| `otgw/reset_water_total` | (any) | Reset the DHW water total to 0 (same as `POST /api/v2/otgw/reset_water_total`). Publish without the retain flag: a reset that arrives as a retained message, which the broker hands out after every reconnect, is ignored. |

#### Home Assistant Auto-Discovery

When `mqtthadiscovery` is enabled, the firmware publishes MQTT discovery payloads to the `homeassistant/` prefix (configurable via `mqtthaprefix`). Home Assistant processes these payloads and creates entities automatically.

##### Discovery Drip Publisher

Discovery uses an async bitmap-driven drip publisher. Instead of sending all 200+ entity configurations in a burst, the firmware:

1. Marks message IDs as "pending" in a bitmap.
2. From the main loop, publishes one discovery message per interval (typically 2 seconds).
3. When free heap drops below 8000 bytes, the interval slows down to reduce memory pressure.
4. When heap recovers, the interval returns to normal.

This approach prevents heap exhaustion and MQTT broker flooding that could occur with bulk discovery.

##### Just-in-time discovery (TASK-578)

The 2.0.0 firmware publishes OT-value discovery configs only when the corresponding MsgID has been observed at least once on the bus. The drip publisher walks all known IDs, but only adds an ID to the pending bitmap after `msglastupdated[id]` has been set. This eliminates the previous behaviour of advertising entities for MsgIDs that the boiler never exchanges, keeping the HA entity list aligned with what the device actually reports.

Discovery is triggered:
- On firmware boot or MQTT settings change (all eligible IDs marked pending).
- When `POST /api/v2/otgw/discovery` or `POST /api/v2/discovery/republish` is called (all eligible IDs marked pending).
- When Home Assistant sends `"online"` to `homeassistant/status` after being offline (all eligible IDs marked pending), provided the broker-restart heuristic (ADR-100) has not also signalled a session loss.
- When a new MsgID is observed for the first time after boot (single-ID JIT publish).

**Integration note:** After triggering a discovery republish, entities appear in Home Assistant gradually over several minutes as the drip publisher works through the pending bitmap. This is normal behaviour, not an error.

Discovery payloads include device metadata, entity names, unit of measurement, device class, state topics, and an availability topic. The `availability` reference is bound to the MQTT-client link (ADR-102), not to OT-bus liveness; HA marks entities `unavailable` only when the firmware is genuinely off-broker.

Discovery templates are compiled into PROGMEM (flash memory) at build time from the `mqttha.cfg` file, eliminating LittleFS I/O during discovery publishing.

Pending-state fan-out for retained sensors (cycle class, flame status, OEM fault code) is no longer throttled by the 250 ms rate-gate (ADR-104); first-seen values reach HA on the first publish loop tick.

---

### Telnet Debug Console

The firmware streams diagnostic output to a Telnet server on port 23.

#### Connecting

```bash
telnet otgw2.local 23
# or by IP
telnet 192.168.1.50 23
```

On Windows, use PuTTY (Telnet mode, port 23) or install the optional Windows Telnet client.

No authentication is required. The debug output is read-only; the Telnet connection does not accept commands.

#### Output Format

The stream is plain ASCII, one line per event. Output lines include:

- OpenTherm message decoding: message ID, type, values.
- MQTT state machine transitions: connecting, connected, disconnected, retrying.
- Settings load/save events.
- Sensor readings (Dallas, S0) on each measurement cycle.
- SAT control loop output: setpoint calculation, PID terms, boiler state.
- Heap statistics: free heap, heap health level.
- Network events: WiFi connect/disconnect, IP address.
- Error messages and warnings.
- REST API access log (when `bRestAPI` debug flag is enabled): method, URI, HTTP status code, matched route segment, and total handler wall-clock time in milliseconds.

Example output:

```
[OTGW] handleOTGW: B4001FF04 msgid=0 (Status flags)
[OTGW]   flamestatus=ON chmodus=ON
[MQTT] sendMQTTData: OTGW/value/otgw-AABBCC/flamestatus = ON
[SAT]  Control loop: Tr=20.5 Tboiler=62.3 setpoint=43.1 error=0.50
[HEAP] Free: 19234 bytes (healthy)
REST GET /api/v2/health => 200 v2/health 12ms
REST POST /api/v2/otgw/commands => 202 v2/otgw 4ms
```

MQTT connect heap trace (always on, TASK-1339 diagnostics). On every MQTT connect the firmware opens a windowed heap low-water mark (the IDF `heap_caps_monitor_local_minimum_free_size_start` monitor) and logs at most one line per second until the outbox has been empty for 3 s, 60 s have passed, or MQTT disconnects:

```
[HEAP] burst start window=on free=68164 maxblk=31732
[HEAP] burst t=1003 free=23400 minWin=13496 maxblk=9204 outbox=37
[HEAP] drip id=252 ok=1 topics=35 free=30112 maxblk=11252 outbox=35 minWin=27980
[HEAP] burst end t=5012 reason=drained minWin=13496 lines=4 free=61020 maxblk=27636
```

`free` and `maxblk` are the current free internal heap and largest free block, `minWin` the lowest free internal heap since the window opened (per-region minima summed, a worst-case bound), `outbox` the number of MQTT packets still queued in the client. A `drip` line follows every discovery drip tick that publishes: `topics` is the number of topics that tick queued and `minWin` covers only that tick (the queueing; the send shows up in the burst lines). The numbers in the example are illustrative.

The trailing number is the time spent in the handler, measured from URI parse to response flush. Use it to spot slow endpoints or flash/LittleFS stalls without needing an external profiler.

The verbosity of each category is controlled by boolean flags in `state.debug`:

| Flag | Category | Default |
|------|---------|---------|
| `bOTmsg` | OpenTherm message trace | true |
| `bMQTT` | MQTT publish/receive trace | false |
| `bRestAPI` | REST API request trace | false |
| `bSensors` | Dallas sensor scan trace | false |
| `bSAT` | SAT control loop trace | true |
| `bOTDirect` | OTDirect frame handling | true |
| `bMQTTGate` | MQTT publish gating and value-change dedup | false |

Debug flags can be toggled at runtime via the REST API settings endpoint or via web UI settings. High-verbosity flags (`bMQTT`, `bRestAPI`) should be disabled in normal operation to avoid flooding the Telnet stream and consuming heap.

#### TCP Serial Bridge (Port 25238)

A separate TCP socket on port 25238 exposes the raw OTGW serial stream. This is for tools like OTmonitor that need raw protocol access:

```bash
nc otgw2.local 25238
# or
telnet otgw2.local 25238
```

The output is the unprocessed ASCII stream from the PIC: lines like `T80000200`, `B4001FF04`, `R4001FF04`. You can also send raw PIC commands by typing them followed by a newline. This port is separate from the debug Telnet console.

---

### Port Reference

| Port | Protocol | Service |
|------|----------|---------|
| 80 | TCP (HTTP) | Web UI, REST API v2, file serving |
| 81 | TCP (WebSocket) | Live OT log stream, real-time graphs |
| 23 | TCP (Telnet) | Debug console output (read-only) |
| 25238 | TCP (raw) | TCP serial bridge to OTGW PIC |
| 1883 | TCP (MQTT) | MQTT broker connection (outbound) |
| 123 | UDP (SNTP) | NTP time synchronization (outbound) |
| 5353 | UDP (mDNS) | `otgw2.local` name resolution |
| 5355 | UDP (LLMNR) | Windows name resolution |
