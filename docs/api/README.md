# OTGW-firmware REST API Documentation

This directory contains formal API documentation for the OTGW-firmware REST API.

## OpenAPI Specification

The `openapi.yaml` file provides a complete OpenAPI 3.1 specification of the REST API.

### Using the Specification

**View in Swagger UI**:
1. Visit https://editor.swagger.io/
2. Click File > Import File
3. Upload `openapi.yaml`

**Generate Client Code**:
Use the OpenAPI specification to generate client libraries:
```bash
# Install OpenAPI Generator
npm install @openapitools/openapi-generator-cli -g

# Generate Python client
openapi-generator-cli generate -i openapi.yaml -g python -o ./client/python

# Generate JavaScript client
openapi-generator-cli generate -i openapi.yaml -g javascript -o ./client/javascript
```

**Validate the Specification**:
```bash
# Using swagger-cli
npm install -g @apidevtools/swagger-cli
swagger-cli validate openapi.yaml
```

## API Overview

### Base URL
```
http://{device-ip}/api
```

### API Version

**v2** is the only supported API version. v0 and v1 have been removed and return **410 Gone**.

### Authentication

Optional HTTP Basic Auth. When a password is configured in device settings, mutating endpoints require authentication with username `admin` and the configured password.

**Protected endpoints** (require auth when password is set):

- Settings: `GET/POST/PUT /api/v2/settings`
- OTGW commands: `POST /api/v2/otgw/commands`, `POST /api/v2/otgw/command/{cmd}`
- MQTT discovery: `POST /api/v2/otgw/discovery`, `POST /api/v2/otgw/autoconfigure`
- Discovery verify/republish/cleanup: `POST /api/v2/discovery/verify`, `POST /api/v2/discovery/republish`, `POST /api/v2/discovery/cleanup`
- MQTT value republish: `POST /api/v2/mqtt/republish`
- DHW water total reset: `POST /api/v2/otgw/reset_water_total`
- Simulation: `POST /api/v2/simulate/start`, `POST /api/v2/simulate/stop`
- Webhook test: `POST /api/v2/webhook/test`
- Debug dump: `GET /api/v2/debug`
- Debug log flags: `GET` / `POST /api/v2/debug/flags`
- All `POST/PUT/PATCH/DELETE` SAT endpoints (including markers, sensor-areas, and BLE roster)
- File management, PIC firmware (`/pic`), reboot, reset, and OTA update endpoints

**Unprotected endpoints** (always accessible):

- Health, device info/time/crashlog, OpenTherm data, sensor labels, PIC settings, firmware/filesystem info
- Network scan: `GET /api/v2/network/scan`
- Monitor graph history: `GET /api/v2/graph/history`

CSRF same-origin validation is enforced for authenticated requests from browsers (Origin/Referer header must match the Host header).

**Security Note**: Do not expose the device directly to the internet. The device uses plain HTTP only (no HTTPS). Use VPN for remote access.

## Complete Endpoint Reference

### Health & Status

#### `GET /api/v2/health`

Returns the current health status of the device.

**Authentication**: Not required

**No filesystem access**: the call only reports state the firmware already holds; it reads and writes nothing on LittleFS (TASK-2020 removed the old `/.health` write probe). Poll at 30-60 second intervals.

**Response** `200 OK`:
```json
{
  "health": {
    "status": "UP",
    "uptime": "2d 3h 45m",
    "heap": 25600,
    "rest_max_inflight": 4,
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
| `status` | string | `"UP"`, or `"DEGRADED"` when LittleFS is not mounted, or when the last state file written by the file-writer task (SAT state) did not read back as written |
| `uptime` | string | Human-readable uptime |
| `heap` | integer | Free heap memory in bytes |
| `rest_max_inflight` | integer | How many API calls the device admits at the moment of this answer, and so how many the web UI keeps in flight (ADR-300, ADR-325). The base cap (4 in a stable build; a prerelease build reports its `restcap` override) while the largest free internal block is at least 8192 B and the free internal heap at least 22528 B, otherwise 1. The value can change between answers: the web UI applies it from every health answer. A client that does not see the field assumes 2. The device still answers `503` with `Retry-After` when its memory drops between two answers |
| `networkmode` | string | Active network mode: `"wifi"`, `"ethernet"`, or `"ap"` |
| `wifirssi` | integer | WiFi signal strength in dBm (0 in AP or Ethernet mode) |
| `mqttconnected` | string | `"true"` / `"false"` |
| `otgwconnected` | string | `"true"` / `"false"` |
| `picavailable` | string | `"true"` / `"false"` |
| `simulation_active` | boolean | OT frame replay (simulation mode) is running |
| `simulation_source` | string | `"file"` (`/otgw_simulation.log`) or `"builtin"`: what the next replay reads |
| `littlefsMounted` | string | `"true"` / `"false"`: LittleFS is mounted (read check about every 60 s) |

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
| `evicted`, `dropped` | integer | Unsent ring records given up for room (oldest first), records lost at the hand-off (no free staging slot) |
| `store_stack_free`, `store_max_us` | integer | The task that moves finished records into the ring (ADR-417): lowest free stack in bytes, 0 = there is no such task and the records move between uploads; longest time for one record in microseconds |
| `refused_lost` | integer | Queued records given up after the collection point refused them 3 times (a plain 400), with 5 to 6 and 9 to 10 minutes in between (ADR-418); the next record's lost section counts them too |
| `tls_refused` | integer | Large TLS blocks refused from internal RAM because free memory was below the floor |
| `ring_bytes`, `ring_entries`, `ring_unsent` | integer | The one outage buffer in PSRAM (ADR-315): capacity in bytes, records held, records not yet sent |
| `ring_refused` | integer | Why there is no ring: 0 none, 1 below the 256 KB floor, 2 allocation failed |
| `lost_lock`, `lost_full`, `lost_cut` | integer | Items lost by reason: waited too long for the lock, buffer full, text cut |
| `loc_sync_fail` | integer | Location updates for the device record that the collection point refused (another 4xx, or a 200 without the values); not tried again before the next login or token refresh |
| `maxblock`, `min_free` | integer | Largest free heap block now, lowest free heap since boot (bytes) |

---

### Device Information

#### `GET /api/v2/device/info`

Returns comprehensive device information as a flat JSON map. Boolean values are proper JSON booleans in this endpoint.

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "device": {
    "author": "Robert van den Breemen",
    "fwversion": "1.3.0",
    "picavailable": true,
    "picfwversion": "5.4",
    "picdeviceid": "gateway",
    "picfwtype": "gateway",
    "compiled": "Mar 26 2026 10:30:00",
    "hostname": "OTGW2",
    "ipaddress": "192.168.1.100",
    "macaddress": "AA:BB:CC:DD:EE:FF",
    "freeheap": 25600,
    "maxfreeblock": 20480,
    "psram_found": 1,
    "psram_size": 2097152,
    "psram_free": 2000000,
    "flash_size": 8388608,
    "internal_free": 180000,
    "internal_maxblk": 110000,
    "dram_free": 172000,
    "webhook_task_failed": false,
    "chip_model_est": "ESP32-S3FH4R2",
    "chip_model": "ESP32-S3FH4R2",
    "module_kind": "flash-psram",
    "efuse_pkg": 0,
    "efuse_flash_cap": 2,
    "efuse_flash_vendor": 1,
    "efuse_psram_cap": 2,
    "efuse_psram_vendor": 1,
    "chipid": "1A2B3C",
    "coreversion": "3.1.2",
    "sdkversion": "2.2.2",
    "cpufreq": 80,
    "sketchsize": 524288,
    "freesketchspace": 524288,
    "flashchipid": "001640EF",
    "flashchipsize": 4.0,
    "flashchiprealsize": 4.0,
    "LittleFSsize": 1.0,
    "flashchipspeed": 40.0,
    "flashchipmode": "QIO",
    "ssid": "MyWiFi",
    "wifirssi": -55,
    "wifiquality": 80,
    "wifiquality_text": "Good",
    "ntpenable": true,
    "ntptimezone": "Europe/Amsterdam",
    "uptime": "2d 3h 45m",
    "lastreset": "Software/System restart",
    "bootcount": 42,
    "fsupdateincomplete": false,
    "mqttconnected": true,
    "thermostatconnected": true,
    "boilerconnected": true,
    "otgwmode": "on",
    "otgwconnected": true,
    "otcommandinterface": true,
    "otgwsimulation": false,
    "board": "esp8266",
    "hardwaremode": "pic",
    "networkmode": "wifi",
    "otdirectavailable": true,
    "otdmode": "gateway",
    "otdbypass": false,
    "otdmonitor": false,
    "otdmaster": false,
    "otdstepup": true,
    "otdthermostat": true,
    "otdschedtotal": 12,
    "otdschedactive": 11,
    "otdscheddisabled": 1,
    "otdoverrides": 0,
    "otdpiccompat": "6.8"
  }
}
```

The `otcommandinterface` field is `true` when either a PIC or OT-direct hardware interface is present and active.

The `board`, `hardwaremode`, and `networkmode` fields indicate the hardware platform and active modes:
- `board`: hardware identifier (e.g., `"esp8266"`, `"esp32s3"`)
- `hardwaremode`: `"pic"` for standard PIC-based OTGW, `"otdirect"` for OTGW32
- `networkmode`: `"wifi"`, `"ethernet"`, or `"ap"` (AP fallback mode)

The `otd*` fields are only present when `otdirectavailable` is `true` (OTGW32 builds). On standard ESP8266+PIC builds, only `otdirectavailable: false` is included.

The ESP32-S3 chip/memory fields feed the Debug screen (all integers, bytes unless noted):
- `psram_found`: `1` when PSRAM is present, `0` when absent
- `status_pixel_gpio`: GPIO of the LOLIN on-board RGB status pixel the firmware drives (`47` on an S3 Mini, `8` on an S3 Mini Pro), `0` when none, for example on an OTGW32 (`esp32-combo` and `esp32-classic` builds only)
- `psram_size`: total PSRAM size (0 when absent)
- `psram_free`: free PSRAM
- `flash_size`: flash chip size
- `internal_free`: free internal (non-PSRAM) heap
- `internal_maxblk`: largest free internal (non-PSRAM) heap block
- `dram_free`: `internal_free` without the RTC FAST RAM (about 7.7 kB). For diagnosis only; the gateway's own memory checks use `freeheap` and `maxfreeblock`
- `webhook_task_failed`: `true` when the webhook or the SAT weather fetch is switched on but the task that runs both could not start for lack of memory. The gateway keeps trying; a restart solves it when that does not help
- `chip_model_est`: the ESP32-S3 part from eFuse (same as `chip_model`, ADR-357 item 8); only when the eFuse reads unknown, the older best-effort part number extrapolated from flash + PSRAM (string, e.g. `"ESP32-S3FH4R2"`, or `"ESP32-S3FN8"` when no PSRAM)
- `chip_model`: the ESP32-S3 part the chip's eFuse describes (TASK-3529, ADR-357 item 8): `"ESP32-S3"` (no in-package flash or PSRAM, e.g. a WROOM-1 N4), `"ESP32-S3FN8"`, `"ESP32-S3FH4R2"` (LOLIN S3 Mini), `"ESP32-S3R8"` (WROOM-1 N8R8), `"ESP32-S3R8V"`, `"ESP32-S3-PICO-1"`, or `"unknown"` for codes outside the known tables
- `module_kind`: `bare`, `flash`, `flash-psram`, `psram` or `unknown`, the same eFuse reading as a class
- `efuse_pkg`, `efuse_flash_cap`, `efuse_flash_vendor`, `efuse_psram_cap`, `efuse_psram_vendor`: the raw eFuse BLOCK1 codes (PKG_VERSION, FLASH_CAP, FLASH_VENDOR, PSRAM_CAP with PSRAM_CAP_3 as bit 2, PSRAM_VENDOR), as `espefuse.py summary` shows them

#### `GET /api/v2/device/time`

Returns the current device date and time.

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "devtime": {
    "dateTime": "2026-03-26 10:30:00",
    "epoch": 1774548600,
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

| Field | Description |
|-------|-------------|
| `dateTime` | Current date/time in device timezone |
| `epoch` | Unix timestamp |
| `message` | Current status message text |
| `psmode` | Priority Service mode active |
| `otgwsimulation` | OTGW simulation mode active |
| `freeheap` | Free heap memory in bytes |
| `maxfreeblock` | Largest contiguous free block |
| `networkmode` | Active network mode: `"wifi"`, `"ethernet"`, or `"ap"` |
| `wifiquality` | WiFi signal quality 0-100 (0 in AP mode or Ethernet, 100 for wired Ethernet) |
| `apfallback` | Only present in pre-release builds when AP fallback is active: `true` |

#### `GET /api/v2/device/crashlog`

Returns the latest stored abnormal reboot/crash diagnostics, if available.

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "crashlog": {
    "available": true,
    "summary": "Exception (28) at 0x40201234",
    "details": "epc1=0x40201234 epc2=0x00000000 ..."
  }
}
```

When no crash log is available, `available` is `false` and `summary`/`details` are empty strings.

#### `GET /api/v2/device/coredump`

Downloads the ESP32 core dump stored in the `coredump` partition after a panic or watchdog reset (ADR-210). The dump is an ELF image; decode it offline with `esp-coredump` against the `.elf` of the app that wrote the dump. That is usually an older build than the one running now, so the file is named after the dump itself, not after the running githash.

**Authentication**: Required when an admin password is set (HTTP Basic Auth plus the same-origin check, ADR-056).

**Response** `200 OK`: `application/octet-stream`, the dump image (its real length, not the 64 KB partition), `Content-Disposition: attachment; filename="otgw-coredump-app-<first 9 hex>.bin"` (plain `otgw-coredump.bin` when the dump has no readable summary), `X-Coredump-App-Sha256: <hex>` (omitted in that case), streamed from flash. Both come from the dump's own summary (`app_elf_sha256`): the ESP-IDF stores 9 hex characters by default, so the header usually holds that prefix. The matching ELF is the one whose `sha256sum` starts with that prefix (esp-coredump compares exactly this string); it is in the build archive (`../OTGW-build-archive/<semver>.zip`, written by `build.py`) or in the release `.elf` asset of that build.

**Response** `404`: no valid core dump is stored.

```bash
curl -u admin:<password> -o otgw-coredump.bin http://<ip>/api/v2/device/coredump
sha256sum *.elf | grep ^<hex from the header>     # the .elf files of the build archive or release
esp-coredump info_corefile --core otgw-coredump.bin --core-format raw <matching>.elf
```

---

### Settings

#### `GET /api/v2/settings`

Returns all device configuration settings.

**Authentication**: Required (when password is configured)

**Response** `200 OK`:

Returns a JSON map with all setting fields. Each setting includes its value, type indicator, and constraints. Settings cover: hostname, MQTT configuration, NTP, UI preferences, GPIO sensors, S0 counter, GPIO outputs, OTGW commands, webhook configuration, and HTTP password.

Some groups depend on the running hardware mode. The OT-Direct fields (`otd*`) are left out in PIC mode: board mode 1 or 3, or whenever a PIC is live, also when a forced PIC turns out dead (TASK-1719). The Ethernet fields (`eth*`) appear only when a W5500 was found (TASK-865.18). A POST still accepts these keys in every mode, and `settings.ini` keeps their values.

**Password fields** use a protected round-trip format:
- `password=0` means no password is currently stored
- `password=XX` means a password is stored and `XX` is its length

#### `POST /api/v2/settings` | `PUT /api/v2/settings`

Update a single device setting.

**Authentication**: Required (when password is configured)

**Request body**:
```json
{"name": "hostname", "value": "MyOTGW"}
```

**Password field behavior**:
- `"notthispassword"` keeps the existing stored password unchanged
- `""` clears the stored password
- Any other string replaces the stored password

**Response** `200 OK`: Echo of the submitted JSON body

**Error responses**:
- `400` - Invalid JSON, missing name, unknown setting name, or missing value
- `400` - A decimal setting (type `f` in the GET) got a value that is not one number, such as `""`, `"abc"` or `"1.234,5"`; body `{"error":{"status":400,"message":"value must be a number"}}`, nothing is stored. A decimal comma is accepted: `"0,69"` is stored as 0.69. Before this, text after a number was cut off (`"55abc"` was stored as 55). `POST /api/v2/sat/settings/<name>` follows the same rule (TASK-3733)
- `400` - A whole-number setting (type `i` in the GET) got a value that is not one whole number, such as `""`, `"abc"`, `"5abc"`, `"5.7"` or `true`; body `{"error":{"status":400,"message":"value must be a whole number, such as 30; 5.7 and 1.000 are refused"}}`, nothing is stored. `"5.0"` is accepted as 5, with at most two zeros; `"1.000"` is refused, because it can mean one or a thousand. Before this, such a value was stored as 0, as the lowest allowed value, or as the digits in front (`"5.7"` as 5). `SATroomsource` also takes names and does not follow this rule. `POST /api/v2/sat/settings/<name>` follows the same rule; `heating_mode` there takes `eco`, `comfort`, 0 or 1; another whole number is limited to 0 or 1. Over MQTT a refused value is ignored without an answer (TASK-3782)
- `400` - `satblemac` got a text that is not empty and not a Bluetooth address; body `{"error":{"status":400,"message":"value must be empty or a Bluetooth address, such as AA:BB:CC:DD:EE:FF"}}`, nothing is stored. `satsensorarea0` to `satsensorarea3` follow the same rule and also take the 16 hex digits of a DS18B20. `POST /api/v2/sat/settings/ble_mac` follows the same rule; over MQTT a wrong address is ignored without an answer (TASK-3850)
- `401` - Authentication required
- `403` - CSRF protection: invalid origin
- `409` - `SATbleenable` set to `true` on a board without PSRAM; body `{"error":"BLE needs PSRAM: not available on this board"}`, nothing is stored (TASK-2025)

**Known setting names**: `hostname`, `mqttenable`, `mqttbroker`, `mqttbrokerport`, `mqttuser`, `mqttpasswd`, `mqtttoptopic`, `mqtthaprefix`, `mqttharebootdetection`, `mqttuniqueid`, `mqttotmessage`, `mqttonchangepublishing`, `mqttinterval`, `mqttseparatesources`, `mqtthaforceupdate`, `ntpenable`, `ntptimezone`, `ntphostname`, `ntpsendtime`, `ledblink`, `darktheme`, `nightlyrestart`, `nightlyrestarthour`, `telnetenabled`, `wifinoportal`, `ui_onboarded`, `gpiosensorsenabled`, `gpiosensorslegacyformat`, `gpiosensorspin`, `gpiosensorsinterval`, `s0counterenabled`, `s0counterpin`, `s0counterdebouncetime`, `s0counterpulsekw`, `s0counterinterval`, `gpiooutputsenabled`, `gpiooutputspin`, `gpiooutputstriggerbit`, `otgwcommandenable`, `otgwcommands`, `pictempsensor`, `webhookenable`, `webhookurlon`, `webhookurloff`, `webhooktriggerbit`, `webhookpayload`, `webhookcontenttype`, `httppasswd`, `satenabled`, `satsystem`, `sattargettemp`, `satcoefficient`, `satinterval`, `satexternaltemp`, `satpresetcomfort`, `satpreseteco`, `satpresetaway`, `satbleriskack`

**Update check settings** (TASK-2023): `updatecheck`, `updatecheckbeta` and `updatecheckasked` are booleans of the web UI's "new version available" notice. With `updatecheck` on, the browser (not the gateway) asks the GitHub releases API at most every 6 hours; the gateway makes no outbound request. `updatecheckbeta` lets a stable firmware also be told about betas. `updatecheckasked` records that the UI's one-time question was answered. Defaults: all three `false`, so the web UI asks once.

**Remote telemetry settings** (builds with remote telemetry only): the opt-in is stored in the unit's NVS, never in `settings.ini`, and it is off by default. `GET /api/v2/settings` returns three booleans: `remotetelemetry` (opted in), `remotetelemetryasked` (the user has answered the question once) and `remotetelemetrypsram` (the board can upload; without PSRAM it cannot). A `remotetelemetry` key in a hand-edited `settings.ini` is ignored (`settingStuff.ino`, `updateSetting`). A POST of `remotetelemetry` with value `true` on a board without PSRAM is refused with HTTP 409 and the body `{"error":"remote telemetry needs PSRAM: not available on this board"}`; nothing is stored. This check comes before the `consentVersion` check; switching it off is not affected (TASK-3350, beta.582 and later).

`POST /api/v2/settings` with `{"name":"remotetelemetry","value":true,"consentVersion":1}` switches it on. An On must carry `consentVersion` equal to the version of the consent text the unit expects (now `1`, `CONSENT_VER_CURRENT` in `RemoteTelemetryPolicy.h:275`); a missing or other version is refused with `400` and `{"error":"consentVersion must be the current consent text version"}`. An Off needs no version. The optional key `"source":"prompt"` marks an answer given in the consent dialog; without it the change counts as made in Settings. A `200` echoes the request body. The handler is in `postSettings()` in `restAPI.ino`.

`POST /api/v2/settings` with `{"name":"remotetelemetryresetid","value":true}` makes a new telemetry ID. It works only while remote telemetry is off: otherwise the answer is `409` with `{"error":"switch remote telemetry off first"}`; on success it is `200` with `{"ok":true,"note":"..."}`. The note says the old device record stays on the server until the 30-day retention deletes it. That retention is a promise of the server side; the firmware does not enforce it. A registration under the old ID stays too, until 24 months after its last report or until you ask for its removal.

**Registration settings** (TASK-3835, ADR-401): the web page, not the gateway, sends a registration once and after each firmware change. The gateway only keeps the switch and the release that was registered last, in NVS and never in `settings.ini`. `GET /api/v2/settings` returns `statistics` (boolean, true only after a yes), `statisticsasked` (boolean, the user answered the question; an answer from before 2.0.2 does not count, so both are then false, TASK-3955) and `statisticsreported` (release without the part after `+`, empty when none). All three are absent while NVS is not read yet or cannot be read; a client must then ask nothing and send nothing.

`POST /api/v2/settings` with `{"name":"statistics","value":true,"source":"card"}` switches sharing on, and `{"name":"statisticsreported","value":"2.0.0-beta.876","source":"card"}` records a registration. `source` must be `wizard`, `card` or `settings`, otherwise the answer is `400`, also for off: a posted copy of the settings answer changes nothing. `statistics` accepts only `true` and `false` (`400`). `statisticsreported` must be the release that runs now (`409`, "statistics: this is not the release that runs now"). A `200` means the request was accepted; the value is written shortly after. The GET shows it only when the write succeeded, so read it back. A new telemetry ID clears `statisticsreported`.

**Nightly restart settings**:

| Setting | Type | Range | Default | Description |
|---------|------|-------|---------|-------------|
| `nightlyrestart` | bool | - | `false` | Enable a scheduled daily restart to recover heap memory |
| `nightlyrestarthour` | int | 0-23 | `4` | Local hour when the nightly restart runs (requires NTP to be enabled and synced) |
| `wifinoportal` | bool | - | `false` | Saved WiFi unreachable at boot: open no config portal and no AP fallback, keep retrying in the background. No saved WiFi or a triple reset still opens the portal. Read at the next boot |
| `telnetenabled` | bool | - | `true` | Telnet debug console on TCP port 23. `false` closes the port at once and drops a connected client; `true` opens it again. No reboot needed |

**SAT setting details**:

| Setting | Type | Range | Default | Description |
|---------|------|-------|---------|-------------|
| `satenabled` | bool | - | `false` | Enable/disable SAT controller |
| `satsystem` | int | 0-1 | `0` | Heating system (0=radiator, 1=underfloor) |
| `sattargettemp` | float | 5-30 | `20.0` | Target room temperature (°C) |
| `satcoefficient` | float | 0-5 | `1.5` | Heating curve coefficient |
| `satinterval` | int | 10-300 | `30` | Control loop interval (seconds) |
| `satexternaltemp` | bool | - | `false` | Prefer external indoor sensor over OT bus |
| `satroomsource` | int | 0-4 | `0` | Primary room temperature source: 0 auto, 1 thermostat, 2 external, 3 ble, 4 areas (TASK-3011). `POST /api/v2/sat/settings/room_source` also accepts the name |
| `satpresetcomfort` | float | 15-28 | `21.0` | Comfort preset temperature (°C) |
| `satpreseteco` | float | 10-22 | `18.0` | Eco preset temperature (°C) |
| `satpresetaway` | float | 5-18 | `15.0` | Away preset temperature (°C) |

---

### OpenTherm Data

#### `GET /api/v2/otgw/otmonitor`

Returns all available OpenTherm data including temperatures, status flags, pressures, sensor data, and Dallas temperature sensors.

**Authentication**: Not required

**Aliases**: `GET /api/v2/otgw/telegraf` (same response, compatibility alias)

**Response** `200 OK`:
```json
{
  "otmonitor": {
    "flamestatus": {"value": "ON", "unit": "", "lastupdated": 1234567},
    "chmodus": {"value": "ON", "unit": "", "lastupdated": 1234567},
    "chenable": {"value": "ON", "unit": "", "lastupdated": 1234567},
    "ch2modus": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "ch2enable": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "dhwmode": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "dhwenable": {"value": "ON", "unit": "", "lastupdated": 1234567},
    "diagnosticindicator": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "faultindicator": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "coolingmodus": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "coolingactive": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "otcactive": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "servicerequest": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "lockoutreset": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "lowwaterpressure": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "gasflamefault": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "airtemp": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "waterovertemperature": {"value": "OFF", "unit": "", "lastupdated": 1234567},
    "outsidetemperature": {"value": 12.5, "unit": "\u00b0C", "lastupdated": 1234567},
    "roomtemperature": {"value": 21.0, "unit": "\u00b0C", "lastupdated": 1234567},
    "roomsetpoint": {"value": 20.0, "unit": "\u00b0C", "lastupdated": 1234567},
    "remoteroomsetpoint": {"value": 0.0, "unit": "\u00b0C", "lastupdated": 1234567},
    "controlsetpoint": {"value": 55.0, "unit": "\u00b0C", "lastupdated": 1234567},
    "relmodlvl": {"value": 50.0, "unit": "%", "lastupdated": 1234567},
    "maxrelmodlvl": {"value": 100.0, "unit": "%", "lastupdated": 1234567},
    "boilertemperature": {"value": 45.5, "unit": "\u00b0C", "lastupdated": 1234567},
    "returnwatertemperature": {"value": 35.0, "unit": "\u00b0C", "lastupdated": 1234567},
    "dhwtemperature": {"value": 55.0, "unit": "\u00b0C", "lastupdated": 1234567},
    "dhwsetpoint": {"value": 60.0, "unit": "\u00b0C", "lastupdated": 1234567},
    "maxchwatersetpoint": {"value": 80.0, "unit": "\u00b0C", "lastupdated": 1234567},
    "chwaterpressure": {"value": 1.5, "unit": "bar", "lastupdated": 1234567},
    "oemdiagnosticcode": {"value": 0, "unit": "", "lastupdated": 1234567},
    "oemfaultcode": {"value": 0, "unit": "", "lastupdated": 1234567},
    "s0powerkw": {"value": 0.0, "unit": "kW", "lastupdated": 1234567},
    "s0intervalcount": {"value": 0, "unit": "", "lastupdated": 1234567},
    "s0totalcount": {"value": 0, "unit": "", "lastupdated": 1234567},
    "sensorsimulation": {"value": false, "unit": "", "lastupdated": 1234567},
    "numberofsensors": {"value": 2, "unit": "", "lastupdated": 1234567}
  }
}
```

`airtemp` is the air pressure fault of the boiler (MsgID 5, bit 4 of the high byte), `ON` or `OFF`. It is not a temperature; the name stays for existing users of the API.

S0 counter fields (`s0powerkw`, `s0intervalcount`, `s0totalcount`) are only included when S0 counter is enabled in settings. Dallas temperature sensor entries are included when sensors are enabled or sensor simulation is active.

#### `GET /api/v2/otgw/messages/{msgid}`

Retrieve the current value for a single OpenTherm message by its numeric ID.

**Authentication**: Not required

**Parameters**:
- `msgid` (path, required) - Integer 0-127

**Response** `200 OK`:
```json
{"label": "boilertemperature", "value": 45.5, "unit": "\u00b0C", "status": "ack", "last_seen_age_s": 3, "source": "boiler"}
```

The `value` field type depends on the message type: `float` for `f88` (fixed-point) types, `integer` for all others.

`status` is the boiler's latest answer for this ID since boot: `never_seen` (no answer yet; `value` is then a default, not a boiler value), `ack` (Read-Ack or Write-Ack), `unknown_dataid` (the boiler does not know the ID) or `data_invalid`. Only genuine boiler answers count, not answers the gateway made itself. `last_seen_age_s` is the number of seconds since that answer, or `-1` when `status` is `never_seen` (TASK-1871). `source` says which frame wrote the `value` (TASK-1965): `boiler`, `gateway` (a value the gateway supplies itself, such as a PIC outside sensor's Write-Data 27, an OT-Direct `OT=` value or a PIC answer to the thermostat), `thermostat`, `summary` (PIC PS=1), `replay` or `none`. `status` stays the boiler's own answer, so `status` `data_invalid` with `source` `gateway` is a valid gateway value for an ID the boiler does not support. `/api/v2/otgw/label/{label}` returns the same three fields.

**Error responses**:
- `400` - Invalid or missing message ID

#### `GET /api/v2/otgw/id/{msgid}`

Alias for `/api/v2/otgw/messages/{msgid}`. Prefer the primary endpoint for new integrations.

#### `GET /api/v2/otgw/label/{msglabel}`

Retrieve the current value for an OpenTherm message by its human-readable label name. Label matching is case-insensitive.

**Authentication**: Not required

**Parameters**:
- `msglabel` (path, required) - Label string (e.g., `boilertemperature`)

**Response** `200 OK`: Same format as `/api/v2/otgw/messages/{msgid}`

#### `GET /api/v2/otgw/overrides`

Returns the values that the gateway puts in the place of a value of the thermostat or the boiler at this moment, for example after `TT=` or `OT=`. Two fields help a program that sends commands itself and wants to know whether something changed since its last request.

**Authentication**: Not required

**Response** `200 OK` (example without an active override):

```json
{"boot_id":"00000abc","control_revision":17,"overrides":[]}
```

- `overrides`: one object for each OpenTherm message with an override, numbers with decimals only. `id`, `label` and `friendly` name the message. `value` is always the value that the gateway put in, never the one that it replaced (ADR-438; before 2.0.3 `SW=` and `SH=` could show the old value of the thermostat). `kind` is `substituted` when the gateway changed what the thermostat sends to the boiler (`CS=`, `MM=`, `SW=`, `SH=`), and `answer` when the gateway gave the thermostat another answer (`TT=`, `TC=`, `OT=`). `age_s` is the time since the last message with that value. A row goes away after 10 minutes without such a message, or at once when the gateway answers message 9 (`TT=`, `TC=`) with 0.
- What is not in the list: a temperature that a sensor on the PIC itself measures, and the maximum that the PIC gives for messages 56 and 57 when the boiler does not know them. An `OT=` value (message 27) is not in the list as long as the gateway has not read the sensor settings of the PIC (`PR=G`, `PR=D`), because it can be a measurement then. The OT log does not mark it with `*` then either. That can last when a program stays connected to port 25238 from the start; `GET /api/v2/pic/settings` (the PIC page) reads them.
- `boot_id`: a random number for each start of the gateway, eight hexadecimal digits.
- `control_revision`: goes up when the gateway accepts a `TT=`, `TC=` or `GW=` command, when the gateway changes mode, when the PIC restarts, and when the thermostat ends a `TT=` or `TC=` (somebody turns it, or it is gone). It starts at 0 after each start of the gateway.

Compare both with your last answer. When one of them differs, check the state again; the size of the difference has no meaning. On a gateway with a PIC the command can still be on its way, so check again after a few seconds.

**When the thermostat ends a `TT=` or `TC=`**: the OTGW32 decides this itself and counts it at once. On the Original OTGW the PIC decides it and does not report it, so the gateway follows the messages between the thermostat and the PIC. Two limits there: it can count once too often, for example after `TT=0` or when the thermostat is gone without an active setpoint, and with `PS=1` it sees no separate messages, so it does not count another setpoint on the thermostat.

---

### Commands

#### `POST /api/v2/otgw/commands` | `PUT /api/v2/otgw/commands`

Send a command to the OpenTherm Gateway. The command is queued for asynchronous processing.

**Authentication**: Not required

**Request body** (JSON preferred):
```json
{"command": "TT=20.5"}
```

If the body is not valid JSON with a `command` field, the raw body text is used as the command string.

**Command format**: Two uppercase letters + `=` + value (e.g., `TT=20.5`, `GW=1`, `PR=A`).

**Response** `202 Accepted`:
```json
{"status": "queued"}
```

**Error responses**:
- `400` - Missing command, or invalid format (must be `LL=value`)
- `413` - Command too long
- `409` - Refused: SAT is enabled and controls the boiler, so an external heating command (`CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=`, `BS=`) is not sent (ADR-179, ADR-380). It stays refused while SAT is enabled; other commands are not affected (TASK-1970)
- `503` - Not queued: the command queue or the OT-Direct command ring is full; retry later

A command that is accepted but refused later when it runs (PIC queue or OTGW32 OT-Direct, for example a full OT-Direct queue) is published on `otgw-firmware/command_dropped` and counted in `cmd_dropped` of `/api/v2/device/info`; the next confirmed command clears `command_retry_exceeded`.

#### `POST /api/v2/otgw/command/{cmd}` | `PUT /api/v2/otgw/command/{cmd}`

Backward compatibility alias. The command is passed in the URL path instead of the request body.

**Prefer** `/api/v2/otgw/commands` (JSON body) for new integrations.

**Parameters**:
- `cmd` (path, required) - OTGW command string (e.g., `TT=20.5`)

**Response** `202 Accepted`: Same as above.

---

### Discovery

#### `POST /api/v2/otgw/discovery` | `PUT /api/v2/otgw/discovery`

Triggers a full MQTT autodiscovery cycle. Marks all discovery IDs as pending and drip-publishes their configs asynchronously (one every 3 seconds, slowed to 30 seconds under heap pressure).

Discovery configs are composed on the fly by hand-written streaming functions in `MQTTHaDiscovery.cpp` (see ADR-077). The old filesystem template (`data/mqttha.cfg`) has been archived under `docs/archive/` and is no longer read at runtime.

Produced entity categories:
- `sensor`: 289 entries (PROGMEM table)
- `binary_sensor`: 53 entries (PROGMEM table)
- `climate`: 2 (Thermostat + DHW Control)
- `number`: 1 (`Toutside_override`)
- `switch` (SAT, TASK-284): 12 (solar gain, summer simmer, multi-area, simulation, window detection, push setpoint, preset sync, DHW enabled, DHW enable, overshoot protection, follow thermostat, external temp)
- `select` (SAT, TASK-284): 1 (`sat_heating_system`, options `"0"`..`"3"`)
- `sensor` (Dallas): runtime, one per detected 1-Wire address

**Authentication**: Not required

**Aliases**: `POST /api/v2/otgw/autoconfigure` (backward compatibility)

**Response** `202 Accepted`:
```json
{"status": "accepted"}
```

#### Discovery verification and republish (v1.4.1+)

Version 1.4.1 adds three endpoints under `/api/v2/discovery/` that complement the existing unconditional publish at `/api/v2/otgw/discovery`. They cover broker-side retained-state loss, which is invisible to the legacy MQTT reconnect and HA-restart recovery paths. See [ADR-062](../adr/ADR-062-retained-discovery-verification.md) for the mechanism rationale.

- `GET /api/v2/discovery`: returns `verification.*` (active flag, last epoch, last missing and orphan counts), `counters.*` (published topics, pending IDs, verify runs, republishes triggered) and `settings.auto_verify`. Read-only; does not publish anything.
- `POST /api/v2/discovery/verify`: subscribes to `<haprefix>/+/<nodeId>/#` for 15 seconds, counts retained configs that arrive, and calls `markSeenMQTTConfigPending()` (the OT IDs this bus carried) only when `received < expected`. Returns `202 Accepted` with `{status, expected, window_ms}` on success, `409` when a verify or drip is already in progress, and `503` when MQTT is down, heap is low, or the verification layer refuses to start.
- `POST /api/v2/discovery/cleanup`: (2.0.0-beta.671) removes the retained discovery configs of OT IDs this bus never carried, with a zero-byte retained publish per topic, one OT ID per drip tick. IDs 0 and 27 are never removed; an ID seen later is announced again by JIT discovery. The same cleanup runs once by itself (one hour after boot when a bus map was read from file, else after 24 hours; marker file `/disc-cleanup.done`). Progress is in `GET /api/v2/discovery` under `cleanup`. Returns `202 Accepted`, `409` while a cleanup runs, or `503` when MQTT is down.
- `POST /api/v2/discovery/republish`: unconditionally marks every discovery ID pending in the drip pipeline. Use this only when you already know the broker's retained state is bad, for example after a broker reinstall without persistence. Returns `200 OK` with `{status, count}` or `503` when MQTT is down.

For normal troubleshooting prefer the verify endpoint: it only re-announces when something is actually missing and avoids a full flood of ~80 retained messages.

---

### MQTT

#### `POST /api/v2/mqtt/republish`

Forces a full OT-VALUE republish: resets MQTT publish eligibility so every observed OpenTherm value re-publishes as first-seen (TASK-936). This is distinct from `POST /api/v2/discovery/republish`, which re-announces the Home Assistant discovery **configs** rather than the OT **values**. A 60-second cooldown rate-limits repeated calls.

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
{"status": "republish_requested"}
```

**Error responses**:
- `429` - Republish cooldown active: `{"error":{"status":429,"message":"Republish cooldown active, retry in <N>s"}}`
- `503` - MQTT not connected

---

### DHW water total

#### `POST /api/v2/otgw/reset_water_total`

Sets the DHW water total (`dhw_water_total`, ADR-176) to 0. Answered like `POST /api/v2/sat/reset_integral`, and the answer comes before the reset runs: the request is queued, and the main loop then zeroes the total in RAM and in `/dhw_water.json` and publishes `0.0`, before it decodes the next OpenTherm frame, also when no MsgID 19 frame has decoded on this boot. While a firmware, filesystem or PIC upgrade runs, or LittleFS is unavailable, the reset waits until the file can be written. The `0.0` is published only if MQTT can publish at that moment. Home Assistant reads the drop to 0 as a meter reset. The MQTT equivalent is `<TopTopic>/set/<node_id>/otgw/reset_water_total` (see [MQTT.md](MQTT.md#dhw-water-total-energy-dashboard)).

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
{"status": "ok", "dhw_water_total": 0}
```

**Error responses**:
- `405` - Any method other than POST

---

### Sensors

#### `GET /api/v2/sensors` | `GET /api/v2/sensors/status`

Returns the current hardware sensor status. Both paths return the same response.

**Authentication**: Not required

**Response** `200 OK`:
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
      "28FF94E2841703F2": {"temp": 18.3, "epoch": 1774548600}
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

| Field | Type | Description |
|-------|------|-------------|
| `dallas_enabled` | boolean | Whether Dallas sensors are enabled in settings |
| `dallas_detected` | boolean | Whether at least one Dallas sensor was found on the bus |
| `dallas_count` | integer | Number of detected Dallas sensors |
| `dallas_gpio` | integer | GPIO pin used for the 1-Wire bus |
| `dallas_poll_sec` | integer | Sensor polling interval in seconds |
| `simulated` | boolean | Whether sensor simulation mode is active |
| `devices` | object | Per-device readings (only present when sensors are detected or simulation is active). Keys are 16-character 1-Wire addresses; values contain `temp` (°C) and `epoch` (seconds since boot). |
| `s0.enabled` | boolean | Whether S0 pulse counter is enabled |
| `s0.gpio` | integer | GPIO pin for S0 input |
| `s0.poll_sec` | integer | S0 reporting interval in seconds |
| `s0.pulses` | integer | Pulse count in the current interval |
| `s0.total` | integer | Total pulse count since boot |
| `s0.power_kw` | number | Calculated power in kW |
| `s0.epoch` | integer | Timestamp of last pulse (seconds since boot) |

#### `GET /api/v2/sensors/labels`

Returns all configured Dallas temperature sensor labels as a JSON object mapping sensor addresses to labels.

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "28FF64D1841703F1": "Living Room",
  "28FF94E2841703F2": "Kitchen"
}
```

Returns `{}` if no labels file exists.

#### `POST /api/v2/sensors/labels` | `PUT /api/v2/sensors/labels`

Update all Dallas temperature sensor labels. Provide a JSON object mapping sensor addresses to their new labels.

**Authentication**: Not required

**Request body**:
```json
{
  "28FF64D1841703F1": "Living Room",
  "28FF94E2841703F2": "Kitchen"
}
```

---

### PIC Gateway

#### `GET /api/v2/pic/flash-status`

Returns the PIC microcontroller flash status. Used for polling during PIC firmware upgrades.

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "flashstatus": {
    "flashing": false,
    "progress": 0,
    "filename": "",
    "error": ""
  }
}
```

When `flashing` turns false, `progress` is `100` on success and `-1` on failure. `error` holds the failure reason and is empty on success (TASK-1255; earlier builds put `PIC upgrade was successful` there). The same holds for `pic_progress` / `pic_error` in `/api/v2/flash/status`.

#### `GET /api/v2/pic/update-check`

Checks for available PIC firmware updates by making an outbound HTTP request to `otgw.tclcode.com`. Only call on-demand (e.g., when user opens a firmware tab).

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "pic_update": {
    "current": "5.4",
    "latest": "5.5",
    "update_available": true
  }
}
```

#### `GET /api/v2/pic/settings`

Returns the cached PIC gateway settings last queried via `PR=` commands. Triggers a new readout cycle (one `PR=` command every 3 seconds, approximately 45 seconds for a full cycle). Empty string values mean "not yet queried" or "not supported by this firmware version". While a client is connected to port 25238, a new readout starts at most once per 5 minutes, and that client can see the `PR:` answers. If the readout finds that the temperature sensor of the PIC measures the return water (`PR=D` answers `R`), the gateway then asks `PR=D` and `PR=E` every 60 seconds, also with a client connected.

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "pic_settings": {
    "setpoint_override": "20.00",
    "setback": "15.00",
    "dhw_override": "",
    "gpio": "0/1",
    "gpio_states": "0/0",
    "led": "F/X/O/M/P/C",
    "tweaks": "1/1/1/1",
    "temp_sensor": "O=19.50",
    "smart_power": "Low",
    "thermostat_detect": "I",
    "builddate": "2023-01-01",
    "clock_mhz": "4",
    "reset_cause": "Power-on",
    "standalone_interval": "0",
    "voltage_ref": "3.3"
  }
}
```

| Field | Description |
|-------|-------------|
| `setpoint_override` | Current temperature setpoint override (PR=A) |
| `setback` | Setback temperature (PR=B) |
| `dhw_override` | DHW override state |
| `gpio` | GPIO pin configuration (PR=G) |
| `gpio_states` | GPIO pin states (PR=I) |
| `led` | LED function assignments (PR=L) |
| `tweaks` | Tweak flags (PR=T) |
| `temp_sensor` | Temperature sensor reading (PR=O) |
| `smart_power` | Smart power mode (PR=P) |
| `thermostat_detect` | Thermostat detection mode (PR=D) |
| `builddate` | PIC firmware build date (PR=B) |
| `clock_mhz` | PIC clock speed (PR=C) |
| `reset_cause` | Last PIC reset cause (PR=Q) |
| `standalone_interval` | Standalone mode interval (PR=M) |
| `voltage_ref` | Voltage reference (PR=V) |

See the [OTGW firmware documentation](https://otgw.tclcode.com/firmware.html) for details on PIC `PR=` responses.

---

### Flash & Firmware

#### `GET /api/v2/flash/status`

Returns unified flash status for both ESP8266 and PIC firmware upgrades.

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "flashstatus": {
    "flashing": false,
    "pic_flashing": false,
    "pic_progress": 0,
    "pic_filename": "",
    "pic_error": ""
  }
}
```

#### `GET /api/v2/firmware/files`

Lists available PIC firmware files on the filesystem.

**Authentication**: Not required

**Response** `200 OK`: JSON array of firmware file objects.

#### `GET /api/v2/filesystem/files`

Lists all files on the LittleFS filesystem.

**Authentication**: Not required

**Response** `200 OK`: JSON array of file objects.

#### `GET /api/v2/filesystem/hash-check`

Compares the firmware git hash with the filesystem git hash to detect mismatches (e.g., after a firmware-only OTA update without flashing the new LittleFS image).

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "filesystem_check": {
    "match": true,
    "fw_hash": "abc1234",
    "fs_hash": "abc1234"
  }
}
```

---

### Simulation

The OT frame replay feeds `/otgw_simulation.log` from LittleFS when that file exists,
otherwise the fixture built into the firmware (TASK-1294), to the OpenTherm
decoder, one line every 750 ms, and starts again at the top when the source ends.
Each line is one frame in the PIC's text format, for example `T10010A00`.
A line may instead be a line of `otframes.log` (capture tool): tab separated
`host_time`, `device_time` (`HH:MM:SS.uuuuuu`), source letter and frame; only the
last three columns are read. The replay then dispatches that line once the
difference between its device time and the previous timed line's has elapsed
(wraps at midnight, clamped to 0..60 s; the first line after a start goes out at
once). Lines without these columns keep the 750 ms interval, and lines starting
with `#` are skipped (ADR-209).
Replayed frames take the same decode, state and MQTT publish path as live
frames. This works on every board: PIC (Original OTGW) and OT-Direct (OTGW32).
A replayed frame is no evidence about the boiler on the bus, though: it sets no
"does not implement" verdict and no acknowledged bit in
`GET /api/v2/otgw/ot-support`, and it does not switch SAT simulation off. It
does keep `boiler_connected` up, as a live boiler frame would.

Use the replay on a bench, not on a live heating system. What reaches the
boiler while it runs depends on the board:

- **PIC board.** Commands for the PIC are dropped, also those from a client on
  port 25238. The one exception is a PIC reset with the MQTT `resetgateway`
  command. The PIC keeps passing the thermostat's traffic to the boiler by
  itself, and makes its own requests when no OpenTherm thermostat is connected.
  The firmware discards what the PIC reports.
- **OT-Direct board.** The boiler gets no OpenTherm frames from the gateway, so
  a connected thermostat cannot reach it either. Loopback mode (`GW=L`) and
  some thermostat-side frames still reach the decoder, so keep both out of a
  replay run.

The replay pauses while the network is down, during an OTA upload (firmware or
filesystem) and during a PIC flash.

#### `GET /api/v2/simulate`

Returns the replay status.

**Authentication**: Not required

**Response** `200 OK`:
```json
{
  "simulation": {
    "active": false,
    "available": true,
    "source": "builtin",
    "file": "/otgw_simulation.log",
    "interval_ms": 750,
    "timing": "fixed"
  }
}
```

| Field | Description |
|---|---|
| `active` | `true` while the replay is on. |
| `timing` | `"timed"` while the last replayed line carried a device time (recorded gaps), otherwise `"fixed"` (the `interval_ms` spacing). |
| `available` | Always `true`. Without a `/otgw_simulation.log` on LittleFS the replay reads the fixture built into the firmware. |
| `source` | Where the next replay reads from: `"file"` when `/otgw_simulation.log` exists on LittleFS (it takes precedence), otherwise `"builtin"`. |
| `file` | The optional replay file on LittleFS. Fixed. |
| `interval_ms` | Time between replayed bare lines. Fixed at 750. Timed lines use their recorded gap instead. |

#### `POST /api/v2/simulate/start` | `PUT /api/v2/simulate/start`

Starts the replay.

**Authentication**: Required (when password is configured)

**Response** `200 OK`: Same format as `GET /api/v2/simulate`, with `active: true`.

A missing `/otgw_simulation.log` is not an error: the replay uses the fixture
built into the firmware. It also runs when LittleFS is not mounted. The source
is chosen again each time the replay starts and each time it wraps around.

#### `POST /api/v2/simulate/stop` | `PUT /api/v2/simulate/stop`

Stops the replay, and live operation resumes. Stop is always allowed, also when
`available` is `false`, so a set replay flag can always be cleared.

**Authentication**: Required (when password is configured)

**Response** `200 OK`: Same format as `GET /api/v2/simulate`, with `active: false`.

---

### Webhook

#### `POST /api/v2/webhook/test` | `PUT /api/v2/webhook/test`

Triggers a test webhook call to verify the configured webhook URL is reachable.

**Authentication**: Required (when password is configured)

**Parameters**:
- `state` (query, required) - `on` / `1` or `off` / `0`

**Response** `200 OK`:
```json
{"status": "ok"}
```

**Error responses**:
- `400` - Missing or invalid `state` parameter
- `401` - Authentication required
- `403` - CSRF protection
- `409` - The webhook is off or has no URL, on a board without PSRAM where the sender does not run
- `503` - The sender could not start yet for lack of memory

---

### Debug

#### `GET /api/v2/debug/flags` / `POST /api/v2/debug/flags`

The telnet debug flags by name (TASK-1561, ADR-206). The same flags the telnet keys switch (1-8, g, n, d, s), from one table in `debugFlags.h`, so a script can read and set them without key presses. Unlike a telnet key, a POST sets a flag to a value: sending the same request twice leaves it as asked. The flags are transient: a reboot restores the defaults. `sensorsim` and `otgwsim` start or stop the Dallas sensor simulation and the OTGW serial replay; their side effect runs only when the value changes, and the replay shows simulated values in Home Assistant too.

**Authentication**: Required (when password is configured)

Names: `otmsg`, `restapi`, `mqtt`, `sensors`, `sat`, `otdirect`, `satble` (builds with SAT BLE), `sattrace`, `mqttgate`, `ntp`, `sensorsim`, `otgwsim`.

**Response** `200 OK` (GET, and after a successful POST):
```json
{ "flags": { "otmsg": true, "restapi": false, "mqtt": false, "sensors": false, "sat": true, "otdirect": true, "satble": false, "sattrace": false, "mqttgate": false, "ntp": true, "sensorsim": false, "otgwsim": false } }
```

**Set one flag**: `POST /api/v2/debug/flags` with `{"name":"sat","value":false}` (the shape of `POST /api/v2/settings`), or the path form `POST /api/v2/debug/flags/sat/off`. Values: `true`/`false`, `on`/`off`, `1`/`0`; the name is not case-sensitive.

**Errors**: `400` for an unknown name or a value that is not one of the above (nothing changes); `405` for other methods.

**Beta builds only** (not in a release build): the names `pacesat`, `pacedrip`, `paceconn` and `pacetail` switch the held MQTT steps (telnet keys `x`, `y`, `c`, `k`; a reboot switches them back on), and the number `restcap` (2 to 8, default 2, telnet key `R`) raises the REST in-flight limit for a test; a value outside 2 to 8 gets `400`. The GET answer then also lists them (`restcap` as a number next to the flags).

**Beta builds only**: the name `wsgate` (telnet key `e`, default on, a reboot switches it back on) switches the handshake gate of the `/ws` live log off for a bench run; a release build always gates.

#### `GET /api/v2/debug`

Returns a flat JSON map of build identifiers, runtime counters, every persistent setting (sensitive fields masked), and the full transient state struct. Intended for bug reports and field-support triage; the shape is not part of the long-term stable contract and may gain new keys between releases. OT-direct sub-sections appear only on OTGW32 builds; SAT BLE and weather sub-sections only on ESP32 builds.

**Authentication**: Required (when password is configured)

Sensitive values (HTTP password, MQTT password) are emitted as `"***"` when present and `"(not set)"` when empty.

**Response** `200 OK`:
```json
{
  "debug": {
    "build.version": "2.0.0-alpha.34",
    "build.number": 1234,
    "runtime.heap_free": 25600,
    "settings.mqtt.broker": "192.168.1.10",
    "settings.mqtt.passwd": "***",
    "state.mqtt.connected": true
  }
}
```

The authoritative key list is `handleDebugDump()` in `src/OTGW-firmware/restAPI.ino`.

---

### Diagnostic recording

The opt-in on-device diagnostic recording of ADR-213 (TASK-1666). Code: `handleDiag()` and `sendDiagRecording*()` in `src/OTGW-firmware/restAPI.ino`.

#### `GET /api/v2/diag/recording`

Downloads the recording as `application/octet-stream` (`otgw-recording.bin`, `Cache-Control: no-store`): the file header with the route name table, then the recorded blocks. `?since=<block_seq>` returns only the blocks with a higher block sequence number. An empty or never-started recorder gives a valid file with block count 0; on a board with PSRAM a stopped recording stays readable until the next start (TASK-1960). Open, not rate limited.

- `400` `since must be a block sequence number`
- `503` `low heap` (largest free block under 8192 B) or `recorder busy`, with `Retry-After`; on a starved heap the connection closes without a response
- `500` `recording header too large`

#### `GET /api/v2/diag/recording/status`

```json
{"recording":{"state":"recording","enabled":true,"active":true,"reason":"","psram":true,
  "block_size":4096,"ring_blocks":64,"ring_bytes":262144,"has_data":true,"oldest_seq":1,"newest_seq":42,
  "dropped":0,"append_count":0,"append_max_us":0,"append_avg_us":0,"exact":true}}
```

`state` is `recording`, `stopped` or `refused`; `enabled` is the persisted `DiagRecordingOn` setting (the recording resumes at boot); `exact` is false when the recorder lock was busy. The numbers in the example are illustrative. Open.

#### `POST /api/v2/diag/recording/start` | `PUT /api/v2/diag/recording/start`

Starts the recording. Answer: `{"ok":true,"result":"started","reason":"","recording":{...}}`. `result` is `started`, `already_running` or `refused`. A refused start is HTTP 200 with `ok: false` and a `reason`: `free heap would drop below 5120 B`, `allocation failed`, or on a board without PSRAM `not available on this board: the recorder needs PSRAM and this board has none` (beta.583 and later; `localRecording.h:34`, `localRecording.h:43`).

#### `POST /api/v2/diag/recording/stop` | `PUT /api/v2/diag/recording/stop`

Stops the recording. `result` is `stopped`, or `lock_busy` with `ok: false`. Start and stop are mutating methods and pass the admin authentication check.

### Network

#### `GET /api/v2/network/scan`

Triggers and reports a non-blocking WiFi network scan (TASK-585). First call starts the scan and returns `{"status":"scanning"}`. Subsequent polls return the same payload while the scan is in progress. Once complete the response is `{"status":"ready","count":N,"networks":[...]}`, the scan buffer is freed, and the next call starts a fresh scan.

**Authentication**: Not required

**Response while scanning** `200 OK`:
```json
{"status": "scanning"}
```

**Response when ready** `200 OK`:
```json
{
  "status": "ready",
  "count": 2,
  "networks": [
    {"ssid": "MyWiFi", "rssi": -55, "channel": 6, "secured": true, "connected": true},
    {"ssid": "Guest",  "rssi": -78, "channel": 11, "secured": true, "connected": false}
  ]
}
```

Quotes and backslashes in SSIDs are replaced with `_` to keep the JSON valid without escaping. A PIC flash in progress causes the endpoint to return `503` (`Scan unavailable during PIC flash`).

---

### Monitor graph history

#### `GET /api/v2/graph/history`

The device-side history of the Monitor > Graph series (TASK-1296): oldest first, in columns: up to 120 slots of 30 s (1 hour) on a board without PSRAM, up to 720 slots of 120 s (24 hours) by default on a board with PSRAM. The v2 UI loads it when the Graph tab opens and merges it into the samples it collects itself, so the chart windows and the CSV export are filled right away. Dallas sensors are not recorded. A board with PSRAM keeps 7 days; `?hours=N` (1 to 168, default 24) asks for another window. A response holds at most 1008 slots, so a longer window comes back thinned: `?hours=168` is 1008 slots of 600 s, each with the newest value of its group and the flame/DHW/CH flags of any slot in it (TASK-1963, ADR-245).

**Authentication**: Not required

**Response** `200 OK` (arrays shortened):
```json
{
  "interval_s": 120,
  "newest_age_ms": 45210,
  "count": 3,
  "scale": 10,
  "flow": [655, 658, null],
  "ret": [301, 305, null],
  "chSet": [700, 700, null],
  "roomSet": [205, 205, 205],
  "room": [198, 199, 199],
  "outside": [-35, -35, -34],
  "satTarget": [205, 205, 210],
  "mod": [42, 40, null],
  "flame": [1, 1, 0],
  "dhw_on": [0, 0, 0],
  "ch": [1, 1, 1]
}
```

Temperatures are integers: the value times `scale` (655 is 65.5 C). `null` means there is no sample for that slot (the boiler had not reported the value, or the loop was stalled). For `room` it also means a room dropout (TASK-1578): SAT reports `room_temp_lost`, or MsgID 24 has been silent for more than 270 s; the v2 UI draws such slots as the same interruption as the live graph. `flame`, `dhw_on` and `ch` are 1 when the state was active at any moment of the slot. `newest_age_ms` is the age of the END of the newest slot; slot `i` starts at `now - newest_age_ms - (count - i) * interval_s * 1000` and the web UI stamps it with that start, like its own 5-second records. `interval_s` is 30 or 120 accordingly, and longer for a thinned window (600 for `?hours=168`). `satTarget` (TASK-2018, ADR-256) is the SAT target while SAT was enabled and `null` otherwise; the array is left out when no slot of the window holds a SAT target, so a client must treat it as optional. The history is held in RAM (2 KB internal RAM without PSRAM, 79 KB PSRAM with PSRAM) and starts empty after a reboot. The body is about 4 KB (no PSRAM) or 24 KB (PSRAM, 27 KB with `satTarget`) when full and is sent in chunks; the endpoint answers `503` with `Retry-After: 1` when the heap is low. Firmware without this endpoint answers `404`.

---

### SAT (Smart Autotune Thermostat)

The SAT endpoints provide access to the embedded smart heating controller. SAT runs entirely on the ESP  - these endpoints are for monitoring state and pushing external inputs.

#### `GET /api/v2/sat/status`

Returns the full SAT runtime state including temperatures, PID terms, cycle data, and safety status.

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
{
  "enabled": true,
  "active": true,
  "control_mode": 1,
  "boiler_status": 3,
  "target_temp": 21.0,
  "room_temp": 20.5,
  "outside_temp": 8.0,
  "heating_curve": 42.3,
  "flow_temp": 44.8,
  "return_temp": 37.5,
  "flame_on": true,
  "room_temp_age_s": 95,
  "outside_temp_age_s": 1210,
  "pid_output": 43.1,
  "final_setpoint": 43.1,
  "error": 0.50,
  "pid_p": 0.82,
  "pid_i": 0.03,
  "pid_d": -0.04,
  "kp": 1.6350,
  "ki": 0.000195,
  "kd": 549.360000,
  "coefficient": 1.5,
  "cycle_count": 12,
  "last_cycle_class": 1,
  "cycle_max_flow": 45.2,
  "cycle_overshoot_sec": 0,
  "pwm_duty": 0.00,
  "pwm_flame_req": false,
  "heating_system": 0,
  "external_temp_valid": false,
  "external_temp_expired": false,
  "confirm_timeout_min": 0,
  "confirm_state": "off",
  "confirm_remaining_s": 0,
  "stop_reason": "",
  "external_outdoor_valid": false,
  "safety_tripped": false
}
```

| Field | Type | Description |
|-------|------|-------------|
| `enabled` | boolean | Whether SAT is enabled in settings |
| `active` | boolean | Whether SAT is actively controlling |
| `control_mode` | integer | 0=Off, 1=Continuous, 2=PWM |
| `boiler_status` | integer | Boiler status enum (0-14, see below) |
| `target_temp` | float | Desired room temperature (°C) |
| `room_temp` | float | Current room temperature (°C, from OT bus or external sensor) |
| `outside_temp` | float | Current outside temperature (°C, from OT bus or external sensor) |
| `outside_src` | string | The source behind `outside_temp` right now: `sensor` (OpenTherm MsgID 27, an external push, or the outside simulation), `weather` (the weather service) or `none`; a value restored from flash after a restart reports `none` (TASK-3254) |
| `heating_curve` | float | Calculated heating curve setpoint (°C) |
| `flow_temp` | float or null | Actual boiler flow temperature (°C, OT MsgID 25; the model value in simulation). `null` when SAT has no valid flow temperature (no answer, Data-Invalid, Unknown-DataID or older than 60 s) |
| `return_temp` | float or null | Actual return temperature (°C, OT MsgID 28 or the PIC board sensor; the model value in simulation). `null` when SAT has none |
| `flame_on` | boolean | Boiler flame on (MsgID 0 slave status bit 3; the model flame in simulation) |
| `room_temp_source` | string | The source behind `room_temp` right now: `simulation`, `ble`, `areas`, `external`, `thermostat`, `estimate` or `none` (TASK-3015) |
| `room_source` | string | The primary room temperature source setting: `auto`, `thermostat`, `external`, `ble` or `areas` (TASK-3011) |
| `room_temp_age_s` | integer | Age of the `room_temp` reading in seconds; `-1` when no age is known (no reading, the thermal fallback estimate, or a room temperature not stamped by a thermostat frame such as a `TR=` feed). A multi-area average reports its oldest area |
| `outside_temp_age_s` | integer | Age of the outside temperature SAT uses, in seconds; `-1` when no source is valid |
| `pid_output` | float | PID output = curve + P + I + D (°C) |
| `final_setpoint` | float | Setpoint sent to boiler after mode/clamp (°C) |
| `error` | float | PID error = target - room temp (°C) |
| `pid_p` | float | Proportional term |
| `pid_i` | float | Integral term |
| `pid_d` | float | Derivative term |
| `pid_curve_only` | bool | True while the output is the heating curve alone (no room temperature yet, or lost): `pid_i` is shown but not applied (TASK-1866) |
| `kp` | float | Current Kp gain |
| `ki` | float | Current Ki gain |
| `kd` | float | Current Kd gain |
| `coefficient` | float | Heating curve coefficient setting |
| `cycle_count` | integer | Total completed flame cycles |
| `last_cycle_class` | integer | 0=None, 1=Good, 2=Overshoot, 3=Underheat, 4=Short, 5=Uncertain |
| `cycle_max_flow` | float | Maximum flow temp in last cycle (°C) |
| `cycle_overshoot_sec` | float | Seconds flow temp exceeded setpoint+margin in last cycle |
| `pwm_duty` | float | PWM duty cycle (0.0–1.0) |
| `pwm_flame_req` | boolean | Whether PWM is requesting flame |
| `heating_system` | integer | 0=Radiator, 1=Underfloor |
| `external_temp_valid` | boolean | Whether an external indoor sensor is active |
| `external_temp_expired` | boolean | `satexternaltemp` is on, a room temperature came in over MQTT or REST, and it is older than `sensor_max_age` |
| `confirm_timeout_min` | number | the setting `SATconfirmtimeout`: minutes without a confirmation after which SAT switches itself off, 0 = off (ADR-439) |
| `confirm_state` | string | `off` (the timeout is 0), `inactive` (SAT is off for another reason, also during the takeover of `SATmqttfallback`), `waiting` (after a restart, no confirmation yet), `ok`, or `expired` (SAT switched itself off; stays until SAT is switched on or the timeout goes to 0) |
| `confirm_remaining_s` | number | seconds until SAT switches itself off without a new confirmation; 0 when no period runs |
| `stop_reason` | string | `confirmation_missing` when SAT switched itself off for this reason, else empty |
| `external_outdoor_valid` | boolean | Whether an external outdoor sensor is active |
| `safety_tripped` | boolean | Whether safety shutdown is active |
| `sun_elevation_source` | string | Where the sun elevation comes from: `"external"` (`sat/sun_elevation` over MQTT, younger than 1 h), `"local"` (computed from the weather latitude and longitude) or `"none"` (TASK-2015) |
| `sun_elevation` | float | Sun elevation in degrees; present only when `sun_elevation_source` is not `"none"` |
| `curve_tune` | object | Heating curve self-tune progress: `running`, `window_hours`, `window_hours_needed` (12), `last_decision` (`"raise"`, `"lower"`, `"hold"`, `"none"`), `last_reason`, `steps` (TASK-3508, diagnostics only: `count`, `run` = signed count of consecutive same-direction steps, `sign_flips`, `band_hours`, `settled`, `stable`, `confidence` = settled x stable (TASK-3518), `history` = the last 16 steps oldest first with `at`, `old`, `new`, `step`, `dir`), `excluded_hours` (hours kept out of the window, per reason; `target_change` = the room had not settled yet after a change of the target, TASK-3575; `no_demand` = the room was more than 0.3 C above the target while SAT asked for no heat, TASK-3948) |

**BREAKING (TASK-1889, ADR-260):** the self-tune decides every counted hour on a 12-hour window. The `curve_tune` fields `days`, `days_needed`, `clean_hours_today`, `clean_hours_needed` and `hours_today` are removed; `window_hours` and `window_hours_needed` replace them. The MQTT topics `sat/curve_tune/days` and `sat/curve_tune/clean_hours_today` are replaced by `sat/curve_tune/window_hours`.

**Boiler status values**: 0=Off, 1=Idle, 2=Preheating, 3=At Setpoint, 4=Modulating Up, 5=Modulating Down, 6=Ignition Surge, 7=Stalled Ignition, 8=Anti-Cycling, 9=Pump Starting, 10=Waiting Flame, 11=Overshoot Cooling, 12=Post-Cycle, 13=Heating, 14=Cooling

#### `POST /api/v2/sat/target`

Set the SAT target room temperature. Persists to flash via deferred settings write.

**Authentication**: Required (when password is configured)

**Request body**: Raw value or JSON:
```
21.5
```
or:
```json
{"value": "21.5"}
```

**Valid range**: 5.0–30.0 °C

**Response** `200 OK`:
```json
{"status": "ok"}
```

A decimal comma is refused with `400`, as plain text and as a quoted value in JSON: use `20.5`. The same holds for the routes `externaltemp`, `externaloutdoor`, `pvsurplus` and `area`. Before beta.825 a quoted value was cut off at the comma: `{"value": "20,5"}` was stored as 20. An unquoted `20,5` is not valid JSON and is still read as 20. On all SAT routes a quoted value without its closing quote is refused with `400` (TASK-3782).

#### `POST /api/v2/sat/settings/{name}` | `PUT`

Set one SAT setting. `{name}` is the name of the MQTT command `sat/<name>`, such as `flow_offset` or `room_source` (list: `MQTT.md`, SAT section).

**Authentication**: Required (when password is configured)

**Request**: the value as plain text, as `{"value": "10"}`, or in the path (`/api/v2/sat/settings/flow_offset/10`).

**Response** `200 OK`:
```json
{"status": "ok", "setting": "flow_offset", "value": "10.0"}
```

`value` is the value that is stored now, always as text, so it can differ from the posted value (TASK-3023):
- a value outside the range is limited: `99` for `flow_offset` answers `10.0`;
- an unknown word for `room_source` or `preset` changes nothing, and the answer is the value that was stored before;
- the text is the one of `GET /api/v2/settings`: a decimal setting with its decimals (`5` answers `5.0`), a switch as `true` or `false`. One exception: `room_source` answers the name (`ble`), where that GET has the number (`3`);
- `heating_mode` answers `0` (comfort) or `1` (eco), and `control_mode` always answers `auto`: that command is ignored (ADR-305).

Before this, `value` was the posted text, also when it was limited or ignored, and a long text or a text with a quote gave an answer that is not JSON.

`reset_integral` takes no value and answers `{"status": "ok"}`.

**Error responses**: `400` for a value that is refused (see `POST /api/v2/settings`), `404` for an unknown name, `409` for `simulation` while a real boiler answers. Nothing is stored then.

#### `POST /api/v2/sat/externaltemp`

Push an external indoor temperature reading (e.g., from a more accurate room sensor). The reading expires after the configured `sensor_max_age` (default 300 s, 5 minutes); SAT then takes the next room source. Every accepted reading starts the time again, so repeat the value, for example every minute, also when it did not change.

**Authentication**: Required (when password is configured)

**Request body**: Raw value or JSON:
```
20.8
```
or:
```json
{"value": "20.8"}
```

**Valid range**: -50.0–100.0 °C

**Response** `200 OK`:
```json
{"status": "ok"}
```

#### `POST /api/v2/sat/externaloutdoor`

Push an external outdoor temperature reading. Expires after 1 hour if not refreshed, falling back to the next outside temperature source.

**Authentication**: Required (when password is configured)

**Request body**: Same format as `externaltemp`.

**Valid range**: -50.0–100.0 °C

**Response** `200 OK`:
```json
{"status": "ok"}
```

#### `POST /api/v2/sat/flush`

Flushes short-lived SAT data (PID integral accumulator and cycle statistics window). Useful after large configuration changes or when troubleshooting.

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
{"result": "ok", "flushed": ["pid", "cycles"]}
```

#### `POST /api/v2/sat/confirm`

An outside controller confirms that it still decides (ADR-439). No body. Only this message and the MQTT command `sat/confirm` count; a new target or a repeated `enabled` does not. It starts the confirmation period again and never switches SAT on.

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
{"status": "ok", "confirm_state": "ok"}
```

`confirm_state` is `off` when the setting `satconfirmtimeout` is 0: the confirmation is accepted, but SAT is not guarded.

`409 Conflict` when `SATenabled` is off, also while `SATmqttfallback` has SAT running. The message says whether SAT was switched off because a confirmation was missing.

#### `GET /api/v2/sat/weather/needs-setup`

Reports whether the browser-side weather setup wizard should be shown (TASK-511). Becomes `true` only after a 5-minute startup grace window AND when the canonical outside temperature (`OTcurrentSystemState.Toutside`, populated from OT MsgID 27) is still zero AND no weather reading was ever fetched since the start. An outage of the weather service later on does not make it `true` again (TASK-3856).

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
{"needs_setup": false}
```

#### `GET /api/v2/sat/markers`

Lists heating-curve calibration markers persisted to `/sat_markers.json` (TASK-586). Returns an empty array when the file does not yet exist.

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
[
  {"id": 1, "outside_temp": 5.0, "flow_temp": 45.5, "added": 1774548600, "label": "evening"}
]
```

#### `POST /api/v2/sat/markers`

Appends a marker (TASK-586). Up to 20 markers may be stored; a 409 is returned when the limit is reached. The new `id` is `max(existing_id) + 1`. The `added` timestamp is the current epoch when the marker is written.

**Authentication**: Required (when password is configured)

**Request body**:
```json
{"outside_temp": 5.0, "flow_temp": 45.5, "label": "optional"}
```

| Field | Range |
|-------|-------|
| `outside_temp` | -15.0 to 25.0 °C |
| `flow_temp` | 10.0 to 90.0 °C |
| `label` | optional, max 31 chars; embedded quote/backslash replaced with `_` |

**Response** `201 Created`:
```json
{"status": "ok", "id": 4}
```

#### `DELETE /api/v2/sat/markers/{id}`

Removes the marker with the given numeric `id` (TASK-586).

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
{"status": "ok"}
```

**Error responses**: `404` when the id is not found or the file does not exist.

#### `GET /api/v2/sat/sensor-areas`

Returns the persistent Dallas-to-SAT-area mapping (TASK-587). Empty `sensor` strings indicate unmapped slots; addresses are 16 uppercase hex characters.

**Authentication**: Required (when password is configured)

**Response** `200 OK`:
```json
{
  "areas": [
    {"index": 0, "sensor": "28FF64D1841703F1"},
    {"index": 1, "sensor": ""},
    {"index": 2, "sensor": ""},
    {"index": 3, "sensor": ""}
  ]
}
```

#### `PATCH /api/v2/sat/sensor-areas` | `POST` | `PUT`

Updates one of the four slots (TASK-587). Addresses are validated as 16 hex characters and normalised to uppercase; an empty `sensor` string clears the slot. The handler also accepts POST and PUT for browsers that cannot issue PATCH.

**Authentication**: Required (when password is configured)

**Request body**:
```json
{"area": 0, "sensor": "28FF64D1841703F1"}
```

**Response** `200 OK`:
```json
{"status": "ok"}
```

#### `POST /api/v2/sat/force-boiler` | `PUT /api/v2/sat/force-boiler`

**Test/debug hook, not for production use.** Asserts that a boiler is present so the SAT availability gate (edge auto-disable, REST 409, MQTT enable-reject) can be verified on the bench without real hardware (TASK-802). The override is transient: it lives in RAM only and is cleared on reboot.

**Authentication**: Required (when password is configured)

**Request**: value in the body (`0`, `1`, `true`, `false`) or in the path (`/api/v2/sat/force-boiler/1`).

**Response** `200 OK`:
```json
{"status": "ok", "force_boiler_present": true}
```

**Error responses**: `400` when the value is missing.

#### BLE roster (ESP32 only)

The `/v2/sat/ble/*` family is only mounted on ESP32 builds (TASK-508). On ESP8266 builds these paths return 404.

- `GET /api/v2/sat/ble/discovery`: stream the BLE roster as JSON (slot MAC, label, last temp/humidity, RSSI, selection state). `temp` is left out until the sensor has sent a temperature, and when its last temperature is more than 5 minutes old; `hum` follows the same rule for the humidity. `battery` is left out until the sensor has sent it.
- `POST /api/v2/sat/ble/select`: body `{"mac":"AA:BB:CC:DD:EE:FF"}`; promote a roster MAC to the active sensor slot.
- `POST /api/v2/sat/ble/label`: body `{"mac":"...","label":"Living room"}`; set the persistent label.
- `POST | PUT | DELETE /api/v2/sat/ble/forget`: body `{"mac":"..."}`; drop the slot and unpublish its HA discovery config.
- `POST | PUT /api/v2/sat/ble/bindkey`: body `{"mac":"...","key":"<32 hex>"}`; set the per-sensor encrypted-MiBeacon bindkey. If the MAC is new a roster slot is allocated for it; an empty `key` clears the stored bindkey. The **bindkey is a write-only secret**: validated (empty or exactly 32 hex chars, else `400`), never logged, never echoed back. `507` when the roster is full and no slot can be allocated.
- `POST | PUT /api/v2/sat/ble/rescan`: no body; search for sensors. Starts the scanner until the next restart when no sensor was chosen (pinned, on an area, or a roster sensor with a name or key). `scanning` in the discovery answer says whether it runs, and `scan_state` why or why not: `off` (BLE is switched off, or the board has no PSRAM), `idle` (no sensor chosen, no search started), `starting`, `running`, `low_memory` (less than 72,000 B of free internal heap; tried again every 60 s) or `failed` (the Bluetooth stack did not start; restart the gateway). After BLE is switched off, `scan_state` is `off` while `scanning` stays true until the restart, because the scanner is not stopped. `rescan` answers `ok` as soon as the search is requested, so read `scan_state` to see whether it runs.

`select`, `label`, and `forget` return `{"status":"ok"}` on success and `404` when the MAC is not present in the roster. `bindkey` and `rescan` return `{"status":"ok"}` on success.

#### `GET | PUT | POST | DELETE /api/v2/sat/ble/roster` (ESP32 only)

Structured 8-slot BLE roster CRUD (TASK-935/946), gated on `HAS_SAT_BLE`. On builds without BLE support every method returns `404` (`BLE not supported on this build`).

**Authentication**: Required (when password is configured)

- **GET** returns `{"count":int, "name_prefix":string, "name_filter_ingest":bool, "slots":[{"idx":0-7, "mac":string, "label":string, "has_bindkey":bool}, ... 8 entries]}`. The per-slot **bindkey is write-only**: GET emits only `has_bindkey` (bool), never the secret value.
- **PUT** / **POST** write a single slot. Params (query or body): `idx` (required, integer 0-7; non-numeric → `400`), `mac` (optional, empty or 17-char colon-hex `AA:BB:CC:DD:EE:FF` → else `400`), `label` (optional free text), `bindkey` (optional, empty or exactly 32 hex chars, else `400`). At least one of `mac`/`label`/`bindkey` is required (else `400`). Response `200 {"status":"ok","idx":N,"has_bindkey":bool}` (no user text echoed).
- **DELETE** clears a slot. Param `idx` (required 0-7). Response `200 {"status":"cleared"}`.

---

### OT Direct -- OTGW32 Only

The `/api/v2/otdirect/*` endpoints are only present in OTGW32 builds (`HAS_DIRECT_OT=1`).
On standard ESP8266+PIC hardware all these endpoints return `503 Service Unavailable`.

#### `GET /api/v2/otdirect/status`

Returns the full OTGW32 OT-direct runtime state.

**Authentication**: Not required

**Response** `200 OK`:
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

All fields are **read-only** runtime state. See the field reference table below.

#### `POST /api/v2/otdirect/mode`

Switch the OT-direct engine to the requested operating mode. Send `mode` as a form or JSON parameter.

**Authentication**: Not required

**Valid mode values**:

| Value | Equivalent command | Description |
|-------|--------------------|-------------|
| `gateway` | `GW=1` | Full gateway with scheduler, thermostat forwarding, and overrides (default) |
| `monitor` | `GW=M` | Transparent pass-through; all frames forwarded unmodified |
| `bypass` | `GW=P` | Thermostat direct to boiler via hardware relay. **Not available in this release:** no relay support; the mode falls back to gateway and `GW=P` answers `NG`. (`GW=0` is monitor.) |
| `master` | `GW=2` | OTGW32 is the sole OT master; scheduler only, no thermostat expected |
| `loopback` | `GW=L` | Internal loopback test with simulated boiler; no hardware needed |

**Response** `200 OK`: Full `otdirect_status` object reflecting the mode after the switch command has been queued.

**Error responses**:
- `400`  - Missing or invalid `mode` parameter
- `503`  - OT Direct hardware not available

#### `GET /api/v2/otdirect/settings`

Returns the persisted OT-direct configuration settings.

**Authentication**: Not required

**Response** `200 OK`:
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

| Field | Type | Description |
|-------|------|-------------|
| `mode` | integer | Persisted mode index: 0=bypass, 1=gateway, 2=monitor, 3=master, 4=loopback |
| `setback_temp` | float | SB= setback temperature, stored and printed (PR=S) like the PIC; no effect on OT-Direct (C, range 1-30) |
| `vent_enable` | boolean | Ventilation control enabled (OT MsgID 70 HB bit 0) |
| `open_bypass` | boolean | Open the ventilation bypass valve (OT MsgID 70 HB bit 1) |
| `auto_bypass` | boolean | Automatic ventilation bypass valve mode (OT MsgID 70 HB bit 2) |
| `free_vent_enable` | boolean | Free ventilation mode (OT MsgID 70 HB bit 3) |
| `vent_setpoint` | integer | Ventilation setpoint 0-100 % (OT MsgID 71 LB) |

SAT is the only temperature controller on OT-Direct. The former standalone controller fields (`ch_mode`, `flow_temp`, `flow_max`, `room_setpoint`, `gradient`, `exponent`, `offset`, `room_comp`, `kp`, `ki`, `kboost`, `hysteresis_enable`, `hysteresis`) are removed (see `docs/BREAKING_CHANGES.md`).

#### `POST /api/v2/otdirect/settings`

Update OT-direct settings. Only provided parameters are updated.

**Authentication**: Not required

**Form parameters**: `setbacktemp` (float, 1.0-30.0), `ventenable` (bool), `openbypass` (bool), `autobypass` (bool), `freeventenable` (bool), `ventsetpoint` (integer, 0-100). Unknown parameters, including the removed controller parameters, are ignored.

**Response** `200 OK`: Full `otdirect_status` object.

**Error responses**: `400` when `setbacktemp` is not a number or `ventsetpoint` is not a whole number; none of the parameters is stored then (TASK-3782).

#### `GET /api/v2/otdirect/overrides`

Returns all active write overrides and response overrides in the OT-direct engine.

**Authentication**: Not required

**Response** `200 OK`: JSON object with override lists (structure defined by `getOTDirectOverridesJSON()`). `overrides.sat_owns` (boolean, TASK-1681) is `true` while SAT owns the heating commands (`satOwnsControlSetpoint()`: SAT enabled, or its MQTT-loss fallback active). The firmware then refuses `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=` from every other channel (TASK-1695, TASK-3781), so the write overrides those commands set (MsgID 1, 7, 8, 14, 16, 57, 100) cannot be cleared by a command until SAT is off.

`overrides.remote` (TASK-1749) is `null` when no `TT=`/`TC=` remote override is active, else an object: `mode` (`"temporary"` for `TT=`, `"constant"` for `TC=`), `value` (setpoint in degrees Celsius), `msgid9_answered` (boolean, the thermostat has read MsgID 9 since it was set), `accepted` (boolean, a thermostat MsgID 16 frame matched the value) and `mismatches` (integer, thermostat frames that did not match). In gateway mode `TT=`/`TC=` are answer state (ADR-223), not entries of `overrides.write`; `TT=0` clears the remote override.

#### `POST /api/v2/otdirect/overrides`

Add, clear, or manage override entries. All actions require `action` and `msgid`. Actions `sr` and `rm` additionally require `value`.

**Form parameters**:

| Parameter | Required | Description |
|-----------|----------|-------------|
| `action` | Yes | One of: `sr`, `cr`, `rm`, `cm`, `ui`, `ki` |
| `msgid` | Yes | OpenTherm Message ID (0-127), 1 to 3 digits; anything else gives `400` and nothing is queued |
| `value` | For `sr`/`rm` | Data word, 1 to 4 hex digits (e.g., `3C00`) |

| Action | OT command | Description |
|--------|------------|-------------|
| `sr` | `SR=MsgID:high,low` | Set stored response (gateway answers thermostat with fixed data for this MsgID). The hex `value` goes out as two decimal bytes: `0100` is `1,0` |
| `cr` | `CR=MsgID` | Clear stored response |
| `rm` | `RM=MsgID:HHHH` | Set response modifier (replace the data word of the boiler's answer sent to the thermostat; value 1 to 4 hex digits) |
| `cm` | `CM=MsgID` | Clear response modifier |
| `ui` | `UI=MsgID` | Mark MsgID as unknown (gateway replies UNKNOWN_DATAID). The MsgIDs that every boiler must know (0, 1, 3, 14, 17 and 25) are never marked |
| `ki` | `KI=MsgID` | Mark MsgID as known again (restore normal forwarding) |

**Response** `200 OK`: Updated override list.

**Error responses**:
- `400`  - Invalid or missing parameters
- `503`  - OT Direct hardware not available

---

#### OT Direct State Field Reference

The `state.otd.*` struct fields are exposed via two REST endpoints:
1. `/api/v2/otdirect/status`  - as an `otdirect_status` object with unprefixed field names
2. `/api/v2/device/info`  - as flattened fields with `otd` prefix (only when `otdirectavailable` is `true`)

All fields are **read-only** runtime state except where noted.

| `otdirect_status` field | `device/info` field | Struct field | Type | Access | Description |
|-------------------------|---------------------|--------------|------|--------|-------------|
| `mode` | `otdmode` | `eMode` | string enum | read-only | Current operating mode: `gateway`, `monitor`, `bypass`, `master`, or `loopback` |
| `bypass` | `otdbypass` | `bBypassActive` | boolean | read-only | True when thermostat is routed directly to boiler via bypass relay |
| `monitor_mode` | `otdmonitor` | `bMonitorMode` | boolean | read-only | True when engine is in transparent pass-through mode |
| `master_mode` | `otdmaster` | `bMasterMode` | boolean | read-only | True when OTGW32 is acting as sole OT master with no thermostat |
| `stepup` | `otdstepup` | `bStepUpEnabled` | boolean | read-only | True when the 24V step-up converter is active |
| `thermostat_connected` | `otdthermostat` | `bThermostatConnected` | boolean | read-only | True when a thermostat frame has been received within the last 3 s |
| `schedule_total` | `otdschedtotal` | `iScheduleTotal` | integer | read-only | Total number of OT message IDs in the polling schedule |
| `schedule_active` | `otdschedactive` | `iScheduleActive` | integer | read-only | Number of schedule entries currently active (not disabled by boiler) |
| `schedule_disabled` | `otdscheddisabled` | `iScheduleDisabled` | integer | read-only | Number of entries disabled (boiler returned UNKNOWN_DATA_ID three times) |
| `overrides_active` | `otdoverrides` | `iOverrideCount` | integer | read-only | Number of active write-override slots (CS=, SH=, SW= etc.), plus 1 while a `TT=`/`TC=` remote override is active (TASK-1749) |
| `pic_compat` | `otdpiccompat` | _(OTD_PIC_COMPAT_VERSION)_ | string | read-only | PIC firmware version whose command set OT-Direct implements, e.g. `6.8`; also `PR=X` and the `PR=A` banner. Absent on a PIC board (use `picfwversion` there) (TASK-1860) |
| `ot_online` | _(not in device/info)_ | _(otBus.bOnline)_ | boolean | read-only | True when the OT bus is alive (frames recently received) |
| `thermostat` | _(not in device/info)_ | _(otBus.bThermostatState)_ | boolean | read-only | True when the thermostat OT bus side is active |
| `boiler` | _(not in device/info)_ | _(otBus.bBoilerState)_ | boolean | read-only | True when the boiler OT bus side is active |
| _(not exposed)_ | _(not in device/info)_ | `iLastThermostatMs` | uint32 | internal | `millis()` timestamp of last thermostat frame received; used internally for the 3 s thermostat-loss check, not exposed via REST |

The `otdirectavailable` field in `/api/v2/device/info` is always present (boolean). When `false`, all other `otd*` fields are absent from the response.

---

### Non-API Routes

These routes are served directly by the web server (not under `/api`):

| Route | Description |
|-------|-------------|
| `/` or `/index` or `/index.html` or `/v2.html` | Web UI (`v2.html.gz`, gzipped, one file); FSexplorer when it is missing |
| `/pic` | Flash, download or delete a PIC firmware file on the gateway; the PIC page of the web UI uses it. When a password is set it asks for the login. It takes only the plain name of a `.hex` file (63 characters at most); any other name is refused with 400 and nothing happens |
| `/upload` (POST) | File upload handler. Success is a 303 redirect. A `settings.ini` must have one setting per line and the `hostname` line; any other file with that name is refused with 400 and a text, and the stored settings stay (TASK-3865). 507: the file could not be stored |
| `/ReBoot` | Restart the gateway. A DIYLESS board (`restart_needs_power_cut` is `true` in `/api/v2/device/info`) answers 409 and does not restart: remove the power for 10 seconds |
| `/ResetWireless` | Clear the WiFi settings and restart. A DIYLESS board clears them only with `?powercut=1` and does not restart; without it the answer is 409 and nothing changes |
| `/update` | Firmware and filesystem update over WiFi. A DIYLESS board shows a page about the USB update, and answers 409 to an upload and to `POST /safeboot` |
| `/FSexplorer` or `/FSexplorer.html` | Filesystem explorer (debug builds only) |

**Deprecated unversioned routes** (may be removed in a future release):
| Route | Replacement |
|-------|-------------|
| `/api/firmwarefilelist` | `GET /api/v2/firmware/files` |
| `/api/listfiles` | `GET /api/v2/filesystem/files` |

---

## Response Formats

### Standard JSON Response

All v2 endpoints return JSON with a named wrapper object:
```json
{"health": {...}}
{"device": {...}}
{"settings": {...}}
```

### Error Responses

All errors return structured JSON (ADR-035):
```json
{"error": {"status": 400, "message": "Invalid message ID"}}
```

### 405 Method Not Allowed

All 405 responses include an `Allow` header listing valid HTTP methods (RFC 7231 ss 6.5.5):
```
HTTP/1.1 405 Method Not Allowed
Allow: GET
Content-Type: application/json

{"error":{"status":405,"message":"Method not allowed"}}
```

### 410 Gone (Legacy API Versions)

Requests to `/api/v0/...` or `/api/v1/...` return:
```json
{"error": {"status": 410, "message": "API version removed; use /api/v2"}}
```

### CORS Support

All responses include `Access-Control-Allow-Origin: *`.

All v2 endpoints support **OPTIONS preflight** for cross-origin requests:
```
OPTIONS /api/v2/health HTTP/1.1

HTTP/1.1 204 No Content
Access-Control-Allow-Origin: *
Access-Control-Allow-Methods: GET, POST, PUT, OPTIONS
Access-Control-Allow-Headers: Content-Type
Access-Control-Max-Age: 86400
```

### Queued Operations

Commands and discovery return **202 Accepted**:
```json
{"status": "queued"}
```

## Boolean Values

Most endpoints return boolean values as strings (`"true"` / `"false"`).
The `/v2/device/info` and `/v2/device/time` endpoints return proper JSON booleans (`true`/`false`).

## OpenTherm Message IDs

Message IDs range from 0-127. Common IDs:

| ID | Label | Description | Unit |
|----|-------|-------------|------|
| 0 | Status | Master/Slave status flags | - |
| 1 | controlsetpoint | Control setpoint | C |
| 5 | ASFflags | Application-specific fault flags | - |
| 17 | relmodlvl | Relative modulation level | % |
| 25 | boilertemperature | Boiler water temperature | C |
| 26 | dhwtemperature | DHW temperature | C |
| 28 | returnwatertemperature | Return water temperature | C |
| 56 | dhwsetpoint | DHW setpoint | C |

See OpenTherm Protocol specification for complete list.

## OTGW Commands

Commands use two-letter codes followed by `=value`:

| Command | Description | Example |
|---------|-------------|---------|
| TT | Temporary temperature override | `TT=20.5` |
| TC | Temperature constant | `TC=20.5` |
| OT | Outside temperature | `OT=12.0` |
| HW | Hot water on/off/push | `HW=1` |
| GW | Set gateway mode | `GW=1` |
| SB | Setback temperature | `SB=15.0` |
| SH | Set max CH water setpoint | `SH=80` |
| SW | Set DHW setpoint | `SW=60` |
| MM | Max modulation | `MM=100` |
| CS | Control setpoint | `CS=55` |
| C2 | Control setpoint 2 | `C2=0` |
| CH | CH enable | `CH=1` |
| H2 | CH2 enable | `H2=0` |
| VS | Ventilation setpoint | `VS=50` |
| PR | Print report | `PR=A` |
| PS | Print summary | `PS=1` |

See [OTGW firmware documentation](https://otgw.tclcode.com/firmware.html) for complete command reference.

## Rate Limiting

### Recommended Polling Intervals

- **Health checks**: 30-60 seconds (a call does no LittleFS access)
- **OpenTherm data**: 5-10 seconds
- **Flash status (during upgrade)**: 1-2 seconds
- **Settings**: On-demand only
- **PIC update check**: On-demand only (makes outbound HTTP request)

> **Health endpoint and the filesystem**: `GET /v2/health` does no LittleFS access (TASK-1865): the
> handler reports the mount flag that the loop task refreshes with a read-only check about every 60 s.
> The old `/.health` write probe is gone (TASK-2020), because a flash write stalls the other core too.
> A filesystem that is mounted but no longer writable shows up as `status: "DEGRADED"` after the next
> failed write by the file-writer task. The designed use-case is
> post-OTA polling, which stops immediately once `status: UP` is received.

### Memory Protection

The API enforces a minimum 4KB free heap before processing requests. If heap is below this threshold, the API returns:
```
500: internal server error (low heap)
```

This prevents crashes and ensures stable operation.

A `503` for transient pressure (too many concurrent requests, a heap floor) carries `Retry-After: 1`. When the largest free heap block is below 4096 bytes the gateway cannot build even that answer and closes the connection without any response (TASK-2910): the client sees a connection reset instead of a `503`. Treat a reset like a `503` and retry after a short pause. An answer sent in pieces can also be broken off after a `200`, when a setting changes while it is sent: treat it as failed and ask again. The v2 web UI retries a `503` or a network error up to 3 attempts in total, 400 ms and then 800 ms apart.

## Examples

### Get Device Health

```bash
curl http://otgw2.local/api/v2/health
```

### Get Device Information

```bash
curl http://otgw2.local/api/v2/device/info
```

### Get Boiler Temperature

```bash
curl http://otgw2.local/api/v2/otgw/messages/25
```

### Send Temperature Override

```bash
curl -X POST -H "Content-Type: application/json" \
  -d '{"command":"TT=21.5"}' \
  http://otgw2.local/api/v2/otgw/commands
```

### Get All OpenTherm Data

```bash
curl http://otgw2.local/api/v2/otgw/otmonitor
```

### Trigger MQTT Autodiscovery

```bash
curl -X POST http://otgw2.local/api/v2/otgw/discovery
```

### Get PIC Gateway Settings

```bash
curl http://otgw2.local/api/v2/pic/settings
```

### Check Simulation Status

```bash
curl http://otgw2.local/api/v2/simulate
```

### Start Simulation

```bash
curl -X POST http://otgw2.local/api/v2/simulate/start
```

### Test Webhook

```bash
curl -X POST "http://otgw2.local/api/v2/webhook/test?state=on"
```

### Get SAT Status

```bash
curl http://otgw2.local/api/v2/sat/status
```

### Set SAT Target Temperature

```bash
curl -X POST -H "Content-Type: application/json" \
  -d '{"value":"21.5"}' \
  http://otgw2.local/api/v2/sat/target
```

### Push External Room Temperature to SAT

```bash
curl -X POST -H "Content-Type: application/json" \
  -d '{"value":"20.8"}' \
  http://otgw2.local/api/v2/sat/externaltemp
```

### Push External Outdoor Temperature to SAT

```bash
curl -X POST -d "8.5" http://otgw2.local/api/v2/sat/externaloutdoor
```

## Integration Examples

### Home Assistant REST Sensor

```yaml
sensor:
  - platform: rest
    name: "OTGW Boiler Temperature"
    resource: "http://otgw2.local/api/v2/otgw/messages/25"
    value_template: "{{ value_json.value }}"
    unit_of_measurement: "\u00b0C"
    scan_interval: 10
```

### Python Script

```python
import requests

# Get health status
response = requests.get('http://otgw2.local/api/v2/health')
health = response.json()['health']
print(f"Status: {health['status']}, Heap: {health['heap']} bytes")

# Get device info
response = requests.get('http://otgw2.local/api/v2/device/info')
device = response.json()['device']
print(f"Firmware: {device['fwversion']}, Gateway: {device['otgwmode']}")

# Set temperature override (JSON body, returns 202)
cmd = requests.post('http://otgw2.local/api/v2/otgw/commands',
                     json={"command": "TT=21.5"})
print(cmd.json())  # {"status": "queued"}

# Get PIC settings
response = requests.get('http://otgw2.local/api/v2/pic/settings')
pic = response.json()['pic_settings']
print(f"Setpoint override: {pic['setpoint_override']}")
```

### JavaScript Fetch

```javascript
// Get OpenTherm data
fetch('http://otgw2.local/api/v2/otgw/otmonitor')
  .then(response => {
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  })
  .then(data => console.log('OpenTherm Data:', data.otmonitor))
  .catch(error => console.error('Error:', error));

// Send command (JSON body)
fetch('http://otgw2.local/api/v2/otgw/commands', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({command: 'TT=21.5'})
})
  .then(response => response.json())
  .then(data => console.log(data));  // {status: "queued"}
```

## Testing Tools

### Swagger Editor
View and test the API interactively:
1. Go to https://editor.swagger.io/
2. Import `openapi.yaml`
3. Use "Try it out" feature to test endpoints

### Postman
Import the OpenAPI specification into Postman:
1. File > Import
2. Select `openapi.yaml`
3. Create requests from the imported collection

### cURL
All examples in this documentation use cURL and can be run directly from command line.

## Related Documentation

- **MQTT Topics**: See [MQTT.md](MQTT.md) for complete MQTT topic documentation
- **Main README**: See repository root for general firmware documentation
- **OpenTherm Specification**: `docs/opentherm specification/` directory in repository
- **OTGW Hardware**: https://otgw.tclcode.com/
- **Issues**: https://github.com/rvdbreemen/OTGW-firmware/issues

## Contributing

Found an error in the API documentation? Please open an issue or submit a pull request.

When updating the API:
1. Update `openapi.yaml` with new endpoints/changes
2. Validate the specification: `swagger-cli validate openapi.yaml`
3. Test endpoints on actual hardware
4. Update examples in this README if needed
