# OTGW-firmware (ESP8266) for NodoShop OpenTherm Gateway

[![Join the Discord chat](https://img.shields.io/discord/812969634638725140.svg?style=flat-square)](https://discord.gg/zjW3ju7vGQ)

This repository contains the **ESP8266 firmware for the NodoShop OpenTherm Gateway (OTGW)**. It runs on the ESP8266 "devkit" that is part of the NodoShop OTGW and turns the gateway into a standalone network device.

> ⚠️ **This is the 1.x release branch (`release/1.x`); the 1.x maintenance line is [`otgw-1.x.x`](https://github.com/rvdbreemen/OTGW-firmware/tree/otgw-1.x.x).** The latest stable 1.x release is [v1.8.2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.8.2): one older admin route now makes the same request checks as the other admin routes. If you run v1.7.9 or earlier, v1.7.10 and later also carry the file handler fix (file paths are normalised before the access check). If your gateway has an admin password set and still runs v1.7.4 or earlier, upgrade: those versions served `settings.ini`, which holds that password in cleartext, without authentication.
>
> ➡️ **Using an ESP32-S3 gateway?** [v2.0.0](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0) is the first stable release of the 2.x firmware for the ESP32-S3: the Original OTGW with a LOLIN S3 Mini in the module socket, the OTGW32, and DIYLESS shields on an S3 Mini. The 1.x firmware on this branch stays maintained for the ESP8266 gateways.

## What's New in v1.8.2

v1.8.2 is a small maintenance release for the 1.x (ESP8266) line. No breaking changes.

- **One older admin route now makes the same request checks as the other admin routes.** With a web password set, it requires the same authentication as the other admin routes. Without a web password, the admin routes stay open, as before.

Full release notes: [RELEASE_NOTES_1.8.2.md](RELEASE_NOTES_1.8.2.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## What's New in v1.8.1

v1.8.1 is a small maintenance release for the 1.x (ESP8266) line. No breaking changes.

- **The three connected flags stay true in PS=1 summary mode (GH #753).** In PS=1 summary mode the PIC sends summary lines instead of separate OpenTherm messages. The summary handler did not update the bus liveness, so `thermostatconnected`, `boilerconnected` and `otgwconnected` went false while the summary values kept updating. A valid summary line now marks both sides as seen and evaluates the liveness right away; after 30 seconds without a summary the regular check still clears them, as before.

Full release notes: [RELEASE_NOTES_1.8.1.md](RELEASE_NOTES_1.8.1.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## What's New in v1.8.0

v1.8.0 is a release for the 1.x (ESP8266) line, driven by your bug reports on v1.7.11. No breaking changes versus v1.7.11, but some behaviour changes: read them in [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md).

- **Home Assistant shows fewer empty entities.** The firmware removes, once, the discovery messages of OpenTherm IDs your bus never carried, and no longer announces them every day. The S0 entities exist only while the S0 counter is on. (GH #711, TASK-3475, TASK-3577)
- **Optional force update for the outside and room temperature in Home Assistant**, for integrations that see a steady value as stale. Off by default. (GH #708, TASK-3222)
- **pyotgw and other clients on port 25238 no longer see the firmware's own `PR=` polling**, and every line arrives in one piece. (GH #715, TASK-3444)
- **`C2=` and `H2=` are accepted** by the REST API, the boot commands and the command bar. (GH #713, TASK-3477, TASK-3706)
- **No more false `CS=0` with `GW=1`, and the RBP flags reach Home Assistant.** (GH #710, GH #712, TASK-3474, TASK-3476)
- **The flash tools always download the newest stable 1.x release**, check it before flashing, and ask for the port when they are not sure. Use the tools of this release or later: older copies follow the release that GitHub marks as "Latest", which can be a 2.x release for another board. (TASK-3117, TASK-3715, TASK-3825)

Flash **both** firmware and filesystem. Save your settings first: `flash_otgw.bat` and `flash_otgw.sh` erase everything, including your settings and the WiFi login. A web update is meant to keep them.

Full release notes: [RELEASE_NOTES_1.8.0.md](RELEASE_NOTES_1.8.0.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## What was new in v1.7.11

v1.7.11 is a maintenance release for the 1.x (ESP8266) line. No breaking changes versus v1.7.10.

- **OT log lines carry their own arrival time and stay in PIC order.** Each OT frame used to be stamped with the arrival time of the frame after it, and lines that are no OT frame (errors, command responses, banner) could show up before the frame that preceded them. Each frame now keeps its own time, and a held-back frame is printed before any line that is no frame. Decoding and MQTT are unchanged. (TASK-3233)

Flash **both** firmware and filesystem. Settings are preserved.

Full release notes: [RELEASE_NOTES_1.7.11.md](RELEASE_NOTES_1.7.11.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## What was new in v1.7.10

v1.7.10 is a maintenance release for the 1.x (ESP8266) line. No breaking changes versus v1.7.9.

- **File paths are normalised before the access check.** The web server brings every requested file path into one normal form before it decides whether the admin password is needed, and opens exactly that path. Without an admin password nothing changes. (TASK-1935)

Flash **both** firmware and filesystem. Settings are preserved.

Full release notes: [RELEASE_NOTES_1.7.10.md](RELEASE_NOTES_1.7.10.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## What was new in v1.7.9

v1.7.9 is a small release for the 1.x (ESP8266) line. No breaking changes versus v1.7.8.

- **Force WiFi 802.11g.** On some new routers (seen on a Bouygues Bbox Wi-Fi 7) the gateway joins in 802.11n but never gets an address. Turn on "Force WiFi 802.11g" in the settings page and restart, or type `11g` in the new "WiFi mode" field of the WiFi setup portal. Off by default. (TASK-1597)

Flash **both** firmware and filesystem. Settings are preserved.

Full release notes: [RELEASE_NOTES_1.7.9.md](RELEASE_NOTES_1.7.9.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## What was new in v1.7.8

v1.7.8 is a network reliability release for the 1.x (ESP8266) line, driven by long field captures on GH #681 and GH #682. No breaking changes versus v1.7.7.

- **A WiFi link that stays associated but passes no traffic is detected and recovered**: the gateway pings its router and reconnects, then restarts, instead of staying off the network for over an hour. (TASK-1248)
- **MQTT comes back after a failed broker name lookup**, the radio no longer dozes in modem-sleep, a gratuitous ARP every 60 s keeps the router's entry fresh, and after an access point outage the gateway rejoins in seconds instead of opening the setup portal. (TASK-1250, TASK-1261, TASK-1290, ADR-099, TASK-1262)
- **The gateway says why it went down**: a restart reason in `reboot_log.txt`, and the last WiFi outage (802.11 reason, access point, duration) in the telnet banner and `/api/v2/device/info`. (TASK-1247, TASK-1278, TASK-1434)
- **Dropped and refused PIC commands are reported** on `otgw-firmware/command_dropped` and in two Home Assistant entities. (TASK-1431, TASK-1442)
- **The web interface works behind a reverse proxy and in a Home Assistant sidebar panel.** Guide: [docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md](docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md). (TASK-1378)

Flash **both** firmware and filesystem. Settings are preserved.

Full release notes: [RELEASE_NOTES_1.7.8.md](RELEASE_NOTES_1.7.8.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## What was new in v1.7.7

v1.7.7 is a small feature and fix release for the 1.x (ESP8266) line. No breaking changes versus v1.7.6.

- **New: the temperature sensor wired to the PIC reaches MQTT and Home Assistant.** Turn on PIC Temperature Sensor in the PIC section of the settings page (off by default); the gateway reads it every 3 minutes and publishes `otgw-pic/temperature_reading` with a Home Assistant sensor PIC Temperature Reading. (TASK-1147)
- **Two tools on the same computer no longer knock each other off port 25238** when one reconnects over a stale connection. (TASK-1170)
- **A Telegraf scrape is no longer refused while a web interface tab is open.** The poll budget allows a burst of 2 at the same sustained rate, and a 429 carries `retry_after` in its body. (TASK-1188, ADR-098)

Flash **both** firmware and filesystem. Settings are preserved.

Full release notes: [RELEASE_NOTES_1.7.7.md](RELEASE_NOTES_1.7.7.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## What was new in v1.7.6

v1.7.6 is a reliability release for the 1.x (ESP8266) line, driven by field reports on GH #682 and GH #685. One breaking change versus v1.7.5: port 25238 accepts two clients again, with one writer at a time.

- **No more corrupted MQTT values or "malformed packet" disconnects when the network is slow.** Four defects on the same publish path were fixed in turn, the last of which wrote the MQTT DISCONNECT packet (`E0 00`) into an unfinished message, so Home Assistant received values like `10.\xe0\x00`. New counters `mqtt_sndbuf_skips` and `mqtt_desync_drops` in `/api/v2/device/info`. (GH #682, TASK-1134, TASK-1154, TASK-1164, TASK-1166)
- **The Home Assistant OpenTherm Gateway integration can connect over port 25238 again.** The first command after connecting was discarded. (GH #685, TASK-1146)
- **Boiler and thermostat no longer stay "connected" after the PIC goes silent.** (TASK-1135)
- **New: a diagnose screen in the web interface** when the PIC runs the diagnostic firmware, a telnet reboot command (`R`), and `capture-otgw.sh` for Linux, WSL and macOS. (TASK-1127, TASK-1089, TASK-1161)
- **Breaking: port 25238 accepts two clients again, with one writer at a time.** Both receive everything the PIC sends; a client keeps the right to send until it has been quiet for 100 ms (3 seconds after binary data), so commands cannot get mixed. Device Info shows who holds the port. (ADR-097, TASK-1167)

Flash **both** firmware and filesystem. Settings are preserved.

Full release notes: [RELEASE_NOTES_1.7.6.md](RELEASE_NOTES_1.7.6.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)
Full per-commit detail: [`CHANGELOG.md`](CHANGELOG.md). Architectural rationale in the linked ADRs under [`docs/adr/`](docs/adr/).

## What was new in v1.7.5

v1.7.5 is a security and fix release for the 1.x (ESP8266) line. One breaking change versus v1.7.4: port 25238 accepts one client instead of two.

- **Security: `settings.ini` was served without authentication.** It holds `httppasswd` and `MQTTpasswd` in cleartext, and the file-serving path had no auth check while every sibling operation did, so an unauthenticated client on the local network could read both credentials off a password-protected gateway and replay them. Now gated, including the `//settings.ini` alias that resolves to the same file. If your gateway has an admin password and sits on a network you do not fully trust, change that password and your MQTT password after upgrading. (TASK-1099, ADR-056)
- **Security: a CORS preflight could reach protected routes unauthenticated**, and the same-origin check could never read its own headers, so it always passed. Both fixed, which turns origin enforcement on for every route behind `checkHttpAuth()`. The `/upload` same-origin check also ran only after the file had been written. (TASK-1100, TASK-1101, TASK-1103)
- **Updating the PIC firmware from the web works again.** Three defects sat between the button and the PIC: the WebSocket server stopped listening for good after a single WiFi reconnect, the flash button gated the whole operation on that WebSocket and gave up before ever sending the request, and port 25238 buffered until a line terminator arrived, so a prompt carrying no newline never reached a client. All reported by Schelte Bron, author of the PIC firmware. (TASK-1107, TASK-1108, TASK-1109, ADR-095)
- **Boot commands are no longer typed into the diagnose firmware's menu.** That image reads single keystrokes, so the default `GW=1` arrived as `G`, `W`, `=`, `1` and CR and selected menu entries at every boot. (TASK-1121)
- **New: a cumulative DHW water total for the Home Assistant Energy dashboard.** The gateway integrates MsgID 19 itself and publishes `dhw_water_total` as an auto-discovered sensor, selectable in the Energy dashboard water section with no helper and no YAML. Nothing is published until a MsgID 19 frame has actually decoded. The gateway does not poll that id: if your thermostat never asks for it, `AA=19` (`addalternative`) makes the gateway substitute the request itself. The alternative-message table is finite, so a full table answers `NS - No Space`. (GH #675, TASK-1091, ADR-093, ADR-094)
- **The bundled PIC images are now gateway 6.8 and diagnose 2.2.** Gateway 6.8 also carries the PIC-side fix behind GH #677 and GH #678, where MsgID 24 stopped reaching the boiler after updating to PIC 6.7. (TASK-1122)
- **Breaking: port 25238 accepts one client instead of two.** Two clients writing at once spliced their bytes into a single command stream toward the PIC. The library cannot tell a reader from a writer, so a passive second consumer is refused as well. (TASK-1115)

Flash **both** firmware and filesystem. Settings are preserved.

Full release notes: [RELEASE_NOTES_1.7.5.md](RELEASE_NOTES_1.7.5.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)
Full per-commit detail: [`CHANGELOG.md`](CHANGELOG.md). Architectural rationale in the linked ADRs under [`docs/adr/`](docs/adr/).

## What was new in v1.7.4

v1.7.4 is a fix release for the 1.x (ESP8266) line. No breaking changes versus v1.7.2.

- **Entities no longer stay on "unknown" after a Home Assistant Core restart.** Discovery configs are retained so Home Assistant rebuilds the entities, but state topics are not, and most values publish only when they change: a restarted Home Assistant was waiting for data the gateway had no reason to send. The `offline` to `online` transition on `homeassistant/status` now re-publishes every tracked value as first-seen, paced by OpenTherm bus traffic rather than emitted in one burst. Discovery itself is unchanged. (TASK-1058, ADR-088)
- **`hvac_mode` and `hvac_action` no longer latch a value Home Assistant never received**, and now republish at least every 5 minutes. They were the only on-change gated topics without a heartbeat; on a bench gateway, `hvac_mode` published exactly once across a ten minute capture before the fix. (TASK-1058, TASK-1060)
- **Remeha message IDs 131, 132 and 133 now decode.** The vendor messages (dF-/dU-codes, service message, connected SCU detection) were logged as `Unknown message` and produced no sensors, because the internal message-id list sat three positions below the message table. Remeha qSense and Tzerra owners gain three working entities. (TASK-1064)
- **Four ventilation and heat-recovery topics refresh again**: `vh_fault`, `vh_ventilation_mode`, `vh_bypass_status` and `vh_bypass_automatic_status` published once at startup and never on their one minute heartbeat, because the master-side status fan-out reset their shared timers microseconds before the slave-side fan-out read them. (TASK-1066)
- **Deprecated**: the "MQTT Home Assistant Reboot Detection" setting is no longer shown and no longer affects behaviour. It is still read from and written to `settings.ini`, so existing configurations load unchanged.

Flash **both** firmware and filesystem. Settings are preserved.

Full release notes: [RELEASE_NOTES_1.7.4.md](RELEASE_NOTES_1.7.4.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)
Full per-commit detail: [`CHANGELOG.md`](CHANGELOG.md). Architectural rationale in the linked ADRs under [`docs/adr/`](docs/adr/).

## What was new in v1.7.2

v1.7.2 is a long-run stability release for the 1.x (ESP8266) line. v1.7.0 fixed heap *fragmentation*; this release fixes the two genuine heap *leaks* that were still draining devices to an out-of-memory reboot after roughly 1 to 1.5 hours. No breaking changes versus v1.7.1.

- **Heap leak fixed: MQTT discovery-verify retry storm.** The automatic discovery-verify read back only a fraction of the retained configs under the reduced PubSubClient buffer, falsely declared the rest missing, and triggered a republish that re-armed every hour. That loop leaked until the device ran out of memory. The verify readback is removed; the daily auto-heal is now an unconditional, heap-gated drip republish. Bench-confirmed over a 5 hour soak. (TASK-1037, TASK-1048, ADR-087)
- **Heap leak fixed: DHCP-supplied NTP servers (option 42).** On networks whose DHCP server advertises an NTP server (Pi-hole, several D-Link routers), every lease renewal leaked memory through the SDK's SNTP module. The firmware runs its own NTP client, so `sntp_servermode_dhcp(0)` now disables this at boot. The field signature was an uptime-locked reboot around 90 minutes. (TASK-1050)
- **Crash fixed: mDNS answer on an exhausted heap.** The six `stcMDNS_RRAnswer` allocation sites now use `new (std::nothrow)` with a null guard, so out-of-memory drops the answer instead of faulting the device. Patched into the core at build time. (TASK-1049)
- **Less periodic churn**: NTP resyncs once per day instead of every 30 minutes, the web UI ticks its clock locally and polls less, and the two UI-polled REST endpoints are rate-limited to 1 request per second server-side. (TASK-1043, TASK-1044, TASK-1046, ADR-086)
- Also fixed: gateway-mode and OTGW-connected discovery entities are queued at boot, so they publish once and self-heal instead of appearing only after a mode change. (TASK-1035)

Flash **both** firmware and filesystem: the reduced polling lives in the web assets.

Full release notes: [docs/releases/RELEASE_NOTES_1.7.2.md](docs/releases/RELEASE_NOTES_1.7.2.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)
Full per-commit detail: [`CHANGELOG.md`](CHANGELOG.md). Architectural rationale in the linked ADRs under [`docs/adr/`](docs/adr/).

## What was new in v1.7.1

v1.7.1 is a Home Assistant integration release for the 1.x (ESP8266) line. No breaking changes versus v1.7.0.

- **Cooling support in the climate entity**: the Home Assistant MQTT climate entity now models `off`/`heat`/`cool`, driven by new `hvac_mode` and `hvac_action` topics from the OpenTherm status bits. Cooling-capable systems (for example a Honeywell Round Modulation Heat/Cool on a heatpump) no longer show as heating-only. `hvac_action` reads the central-heating bit, not flame, so domestic-hot-water draws do not read as heating. (GH #665, ADR-085)
- **HVAC Mode and HVAC Action sensors**: the climate topics are also exposed as two standalone discoverable sensors (`off`/`heat`/`cool` and `off`/`idle`/`heating`/`cooling`).
- **Gateway mode and OTGW-connected binary-sensors**: see gateway/monitor mode and the OTGW-to-PIC link state in Home Assistant, index-gated so they publish once and self-heal.
- **Device-health sensors**: uptime, unsupported-message-id count, and the heap-fragmentation back-off counters (`http_fragskips` / `mqtt_fragskips` / `ws_fragskips`) are now auto-discovery sensors.
- Fixes: a compile break (missing seconds unit) that kept the previous betas from shipping, so these entities reach devices for the first time; a stale Mosquitto winget package ID in the `capture-mqtt-debug` helper.

Full release notes: [docs/releases/RELEASE_NOTES_1.7.1.md](docs/releases/RELEASE_NOTES_1.7.1.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)
Full per-commit detail: [`CHANGELOG.md`](CHANGELOG.md). Architectural rationale in the linked ADRs under [`docs/adr/`](docs/adr/).

## What was new in v1.7.0

v1.7.0 is a stability and headroom release for the 1.x (ESP8266) line.

- **Heap-fragmentation crash-proofing**: random reboots under sustained load are fixed at the source. MQTT, WebSocket, and HTTP serving gate on the largest contiguous heap block and back off gracefully, the ESP8266 core's `streamFile` NULL-write fault is patched at build time (ADR-084), and the main loop is back on its field-proven `delay(1)` pacing.
- **RAM / heap-headroom optimization pass**: the OpenTherm message-name table moved into flash plus about 25 verified buffer and integer-width trims. About 6.6 KB of static RAM reclaimed; largest-contiguous-block floor under load up from about 4.9 KB to about 11 KB. No feature behaviour changed.
- **Active gateway overrides over MQTT and Web UI** (ADR-082): override state set on the PIC is now visible to Home Assistant and the dashboard.
- **WiFi signal quality** (percentage and label) in the telnet welcome banner.
- New diagnostic counters `mqtt_fragskips`, `ws_fragskips`, `http_fragskips` on telnet and in MQTT stats.
- Fixes: MQTT broker ports above 32767 can be saved, S0 pulses-per-kWh above 65535 no longer wrap, friendly labels for the runtime WiFi rows on the Debug Information tab.

Full release notes: [RELEASE_NOTES_1.7.0.md](RELEASE_NOTES_1.7.0.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)
Full per-commit detail: [`CHANGELOG.md`](CHANGELOG.md). Architectural rationale in the linked ADRs under [`docs/adr/`](docs/adr/).

## What was new in v1.6.1

v1.6.1 is a focused follow-up to v1.6.0. It makes MQTT on-change publishing the default, redesigns the boiler-unsupported diagnostics panel, and lands a set of MQTT and Web UI reliability fixes.

**MQTT**
- **On-change publishing is now the default** (ADR-081): the new `MQTTonChangePublishing` setting defaults to `true` with `MQTTinterval=60`. Changed values publish immediately; unchanged values refresh once per minute as a heartbeat instead of on every repeated frame, cutting broker traffic while keeping Home Assistant fresh. A **Publish on change** checkbox and tooltips were added to Settings > MQTT. Existing `MQTTinterval=0` installs are migrated once to `60` on upgrade.
- **Truncated-publish protection**: a partial or failed chunk write now drops the TCP connection instead of finalising a truncated discovery or value publish.
- **Publish timing jitter**: periodic timers are spread with a small random offset so they no longer fire together and cause a burst-publish heap spike.

**Web UI and diagnostics**
- **Redesigned boiler-unsupported panel**: the "Boiler does not implement these OpenTherm messages" notice is now a clean table (MsgID, Description, OpenTherm Name, Direction) with human-readable names, styled as a notice card in light and dark themes.
- **Styling updates reliably after a flash**: CSS is served with `no-cache` + ETag revalidation instead of a long browser cache (one hard refresh may be needed the first time after upgrading).
- **Mobile settings layout** and **statistics table column resizing** fixes; boiler tooltip exposed.

**Tooling**
- **`scripts/capture-mqtt-debug.bat`**: Windows helper to capture MQTT debug output for issue reports.

Full release notes: [RELEASE_NOTES_1.6.1.md](RELEASE_NOTES_1.6.1.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)
Full per-commit detail: [`CHANGELOG.md`](CHANGELOG.md). Architectural rationale in the linked ADRs under [`docs/adr/`](docs/adr/).

## What's New in v1.6.0

v1.6.0 is a significant feature release that delivers MQTT/HA reliability fixes, static IP address configuration, a bilateral OpenTherm bus support map, and systematic mainloop performance improvements. Shipped after 25 beta builds and extensive community testing.

**MQTT and Home Assistant**
- **HA entities no longer flap `unavailable`** (ADR-074, regression fix): availability now reflects the MQTT link; OT-bus liveness moves to `otgw_connected`. **Contract change:** migrate consumers reading the base topic as OT-bus liveness to `otgw_connected`.
- **HA capability-flag bits 2-5 (cooling, OTC active, CH2 active, summer/winter) fixed** (ADR-076): no longer stuck at `unknown`.
- **MQTT proxy-answer routing fixed** (ADR-075): MsgIDs without a boiler response route correctly.
- **Pure JIT MQTT discovery** (ADR-073): OT MsgID configs publish on first MsgID reception, not at boot.
- **HA PIC-control entities**: `button` and `select` entities for PIC reset and mode controls under pseudo-ID 251.
- **Standalone HA discovery topic wiper**: clean stale retained topics from the broker after an upgrade.

**Settings and networking**
- **Static IP address settings** (TASK-548, TASK-709): fixed IP, subnet, gateway, and DNS servers with a "Use DHCP" toggle, DHCP-prefill, and segmented octet inputs with ARIA accessibility.

**Web UI and diagnostics**
- **Bilateral OT-bus support map** (#640): see which MsgIDs your thermostat and boiler are exchanging, with "T / B / T+B" labels in telnet and `GET /api/v2/otgw/support-map`.
- **Statistics table drag-to-resize columns** (TASK-703): column widths saved in localStorage.
- **LittleFS size display fixed** (TASK-701): was reporting 1 MB instead of 2 MB.
- **OT log auto-scroll preserved** (TASK-701): no longer resets on tab switch.
- **"Update Firmware" button visible on touch-capable desktops** (#575).
- **`logHeapStats` lifetime counters** (TASK-697): correct monotonic totals, not ephemeral window resets.

**Performance**
- **Mainloop responsiveness**: four audit rounds removed all blocking `delay()` calls from the cooperative path, bounded `handleOTGW()` drains, removed `String` from hot paths, and made `emergencyHeapRecovery()` a real recovery routine (TASK-651, 671, 673, 674).

Full release notes: [RELEASE_NOTES_1.6.0.md](RELEASE_NOTES_1.6.0.md)
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)
Full per-commit detail: [`CHANGELOG.md`](CHANGELOG.md) under `## [1.6.0]`. Architectural rationale in the linked ADRs under [`docs/adr/`](docs/adr/).

## What's New in v1.5.0

v1.5.0 is the first stable release of the `1.5.x` long-term-support line on **Arduino Core 2.7.4**. It ships 29 beta builds worth of fixes, MQTT improvements, and Home Assistant discovery refinements.

- **Sibling-suffix MQTT topic shape (ADR-070/071)**: `TSet_thermostat` / `TSet_boiler` instead of `TSet/thermostat` / `TSet/boiler` — source-variant entities now actually register in HA for the first time.
- **Worldview semantics for /thermostat and /boiler (ADR-069)**: each sub-topic reflects the correct actor perspective.
- **Human-readable HA discovery friendly names (ADR-072)**: entity names use spaces and Title Case; `unique_id` unchanged so automations are unaffected.
- **HA discovery for diagnostic topics**: PIC and firmware metrics publish proper HA sensors.
- **GET /api/v2/debug**: one-call diagnostic dump for troubleshooting and field support.
- **MQTT topic flapping fixed (ADR-066)**: base topic uses Read-Ack and Write-Data only; `bSlaveEchoesValue` per-MsgID flag gates the boiler echo path.
- **TSet flip for heat-pump stability**: MsgID 1 `bSlaveEchoesValue=false` stops flapping on non-echoing boilers.
- **No-Python flash and build scripts**: `flash_otgw.sh` / `flash_otgw.bat` and `build.sh` / `build.bat`.
- **Arduino Core 2.7.4 baseline**: partition layout retained at `eesz=4M2M` — no filesystem partition reformat needed when upgrading from v1.4.1.

Full release notes: [RELEASE_NOTES_1.5.0.md](docs/releases/RELEASE_NOTES_1.5.0.md)  
Breaking changes: [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md)

## Latest stable release: v1.8.2

`v1.8.2` is the current stable release on `release/1.x` (the 1.x release branch; `otgw-1.x.x` is the 1.x maintenance line). One older admin route now makes the same request checks as the other admin routes. No breaking changes versus v1.8.1.

Full release notes: [RELEASE_NOTES_1.8.2.md](RELEASE_NOTES_1.8.2.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.8.2)

## Previous stable release: v1.8.1

`v1.8.1`: the three connected flags stay true in PS=1 summary mode (GH #753). No breaking changes versus v1.8.0.

## Previous stable release: v1.8.0

## Previous stable release: v1.7.11

`v1.7.11` is a maintenance release: OT log lines carry their own arrival time and stay in PIC order. No breaking changes.

Full release notes: [RELEASE_NOTES_1.7.11.md](RELEASE_NOTES_1.7.11.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.11)

## Earlier stable release: v1.7.10

`v1.7.10` is a maintenance release: file paths are normalised before the access check. No breaking changes.

Full release notes: [RELEASE_NOTES_1.7.10.md](RELEASE_NOTES_1.7.10.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.10)

## Earlier stable release: v1.7.9

`v1.7.9` adds an option to force WiFi 802.11g, for routers where the gateway joins in 802.11n but gets no network. No breaking changes.

Full release notes: [RELEASE_NOTES_1.7.9.md](RELEASE_NOTES_1.7.9.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.9)

## Older stable release: v1.7.8

`v1.7.8` recovers by itself from a WiFi link without traffic, a failed broker name lookup and an access point outage, keeps the radio awake and the router's ARP entry fresh, reports dropped and refused PIC commands, records why the gateway went down, and works behind a reverse proxy. No breaking changes.

Full release notes: [RELEASE_NOTES_1.7.8.md](RELEASE_NOTES_1.7.8.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.8)

## Older stable release: v1.7.7

`v1.7.7` let the temperature sensor wired to the PIC reach MQTT and Home Assistant, stopped two tools on one computer from evicting each other on port 25238, and stopped a web interface tab from starving a Telegraf scrape. No breaking changes.

Full release notes: [RELEASE_NOTES_1.7.7.md](RELEASE_NOTES_1.7.7.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.7)

## Older stable release: v1.7.6

`v1.7.6` fixed a chain of MQTT defects that ended in corrupted values and "malformed packet" disconnects, let the Home Assistant OpenTherm Gateway integration connect over port 25238 again, and brought back two clients on that port with one writer at a time. One breaking change: port 25238 accepted two clients again.

Full release notes: [RELEASE_NOTES_1.7.6.md](RELEASE_NOTES_1.7.6.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.6)

## Older stable release: v1.7.5

`v1.7.5` closed a credential leak (`settings.ini`, holding the admin and MQTT passwords in cleartext, was served without authentication), made updating the PIC firmware from the web work again, and added a cumulative hot-water total for the Home Assistant Energy dashboard.

Full release notes: [RELEASE_NOTES_1.7.5.md](RELEASE_NOTES_1.7.5.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.5)

## Older stable release: v1.7.4

`v1.7.4` made Home Assistant entities survive a Core restart instead of sitting on "unknown", decoded the Remeha vendor message IDs 131 to 133 for the first time, and restored the one minute heartbeat on four ventilation and heat-recovery topics.

Full release notes: [RELEASE_NOTES_1.7.4.md](RELEASE_NOTES_1.7.4.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.4)

## Older stable release: v1.7.2

`v1.7.2` fixed two genuine heap leaks that drained long-running devices to an out-of-memory reboot after roughly 1 to 1.5 hours (the MQTT discovery-verify retry storm, and DHCP-supplied NTP servers via option 42), plus the mDNS out-of-memory crash that was their visible symptom.

Full release notes: [docs/releases/RELEASE_NOTES_1.7.2.md](docs/releases/RELEASE_NOTES_1.7.2.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.2)

## Earlier stable release: v1.7.1

`v1.7.1` added cooling support to the Home Assistant climate entity (a unified off/heat/cool entity for heatpump and Heat/Cool-thermostat users), plus gateway-mode, OTGW-connected, uptime and heap-health auto-discovery sensors.

Full release notes: [docs/releases/RELEASE_NOTES_1.7.1.md](docs/releases/RELEASE_NOTES_1.7.1.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.1)

## Previous stable release: v1.7.0

`v1.7.0` is a stability and headroom release: heap-fragmentation crash-proofing and a RAM / heap-headroom optimization pass (about 6.6 KB of static RAM reclaimed).

Full release notes: [docs/releases/RELEASE_NOTES_1.7.0.md](docs/releases/RELEASE_NOTES_1.7.0.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.7.0)

## Previous stable release: v1.6.1

`v1.6.1` delivered MQTT on-change publishing as the default, a redesigned boiler-unsupported diagnostics panel, and a set of MQTT and Web UI reliability fixes on top of v1.6.0.

Full release notes: [docs/releases/RELEASE_NOTES_1.6.1.md](docs/releases/RELEASE_NOTES_1.6.1.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.6.1)

## Previous stable release: v1.6.0

`v1.6.0` delivered the MQTT and HA reliability overhaul, static IP support, bilateral OT-bus diagnostics, and mainloop performance improvements, shipped after 25 beta builds.

Full release notes: [RELEASE_NOTES_1.6.0.md](RELEASE_NOTES_1.6.0.md)
Download: [GitHub Releases](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.6.0)

## Previous stable releases: v1.5.x

`v1.5.0` was the first stable release of the 1.5.x LTS line on Arduino Core 2.7.4. `v1.5.0-fix` and `v1.5.0-fix2` added maintenance fixes on top. Partition layout retained at `eesz=4M2M` — no filesystem reformat needed when upgrading from v1.4.1.

Full release notes: [docs/releases/RELEASE_NOTES_1.5.0.md](docs/releases/RELEASE_NOTES_1.5.0.md)
Maintenance tags: [v1.5.0-fix](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.5.0-fix), [v1.5.0-fix2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.5.0-fix2)

---

## What was new in v1.3.4

Version 1.3.4 fixes MQTT throttle slot suppression, adds Debug Info tooltips, renames "OTGW Connected" to "OpenTherm Active", and adds thermostat-only MQTT support. Full release notes: [RELEASE_NOTES_1.3.4.md](docs/releases/archive/RELEASE_NOTES_1.3.4.md)

## What was new in v1.3.3

Version 1.3.3 adds PIC-less OTGW support and fixes the dashboard showing empty values for unsupported OpenTherm message IDs. Full release notes: [RELEASE_NOTES_1.3.3.md](docs/releases/archive/RELEASE_NOTES_1.3.3.md)

## What was new in v1.3.2

Version 1.3.2 fixes the persistent file explorer failures reported after v1.3.1. Full release notes: [RELEASE_NOTES_1.3.2.md](docs/releases/archive/RELEASE_NOTES_1.3.2.md)

## What was new in v1.3.1

Version 1.3.1 was a stability release fixing command queue reliability, CS override interference, and serial coordination issues reported after v1.3.0. Full release notes: [RELEASE_NOTES_1.3.1.md](docs/releases/archive/RELEASE_NOTES_1.3.1.md)

## What was new in v1.3.0

Version 1.3.0 is a major feature release building on v1.2.0 with PIC settings visibility, safer upgrades, better recovery, optional admin protection, fuller `PS=1` integration, and significantly lower RAM pressure. Full release notes: [RELEASE_NOTES_1.3.0.md](docs/releases/archive/RELEASE_NOTES_1.3.0.md) / [Breaking Changes Log](docs/BREAKING_CHANGES.md)

### Highlights

- **PIC Gateway Settings Panel:** All 15 PIC configuration registers (setpoint override, GPIO, LEDs, tweaks, smart power, thermostat detection, etc.) are now exposed via REST API (`/api/v2/pic/settings`), MQTT, and a new "Gateway Settings" section in the Web UI. Settings are read on-demand from the PIC (one PR= every 3s, full cycle ~45s) and cached in the browser with localStorage for up to 7 days. Live values show in green, cached in amber.
- **Single-Click GitHub Release OTA:** The update page now lists GitHub releases with Installed/Update/Rollback badges. One-click download and flash with semver-aware version comparison including pre-release tags.
- **Optional Protected Admin Endpoints:** Settings, maintenance, file-management, reboot, and OTA routes can now be protected with HTTP Basic Auth.
- **Configurable MQTT Publish Gating:** OpenTherm and `PS=1` summary publishing can now be rate-limited to reduce MQTT broker load and WiFi chatter, with better status republish behavior after boot and reconnect.
- **Full `PS=1` Summary Integration:** `PS=1` output is now translated into the normal data pipeline, published to MQTT, and exposed to Home Assistant discovery.
- **Web UI Enhancements:** Light/dark theme toggle, one-shot OTGW PIC commands from the monitor page, richer settings tooltips, gateway mode indicator, WebSocket connection status with tooltips, simulation badge, and improved heap/device reporting.
- **Safer OTA / LittleFS Updates:** Reboot verification via `/api/v2/health`, browser backups of `settings.ini` and `dallas_labels.ini`, Dallas labels auto-preserved through localStorage, hardened filesystem flashing against WiFi reconnect corruption.
- **Triple-Reset WiFi Recovery:** Three quick hardware resets within 10 seconds clear stored WiFi credentials and reopen the captive portal without requiring a reflash.
- **Non-Blocking WiFi Reconnect:** The blocking 30-second reconnect loop is replaced with a state machine, preventing main-loop freezes on a heating system controller.
- **Security Hardening:** Centralized HTTP Basic Auth enforcement for all POST/PUT API endpoints. CORS wildcard replaced with dynamic origin validation. Webhook hostname SSRF prevention via DNS resolution. XSS fix in statistics table. Boot command and MQTT payload validation. ~450 lines of dead code removed.
- **Memory and Stability:** ArduinoJson removed, settings/state reorganized into structs, String class eliminated from hot paths including CSRF validation. MQTT autodiscovery memory reduced via streaming. ~1,400 bytes of stack pressure eliminated through centralized buffers. Fixed `millis()` wraparound bug, f8.8 negative value encoding, and OT message parse validation.
- **No New Breaking Changes:** For v1.2.0 users, this release adds features and hardening without introducing new MQTT topic, REST API, or settings-format breaks.

## What was new in v1.2.0

Version 1.2.0 was the protocol-alignment and discovery release. It expanded Home Assistant coverage across the OpenTherm specification and tightened MQTT, REST API, and Web UI behavior. Full release notes: [RELEASE_NOTES_1.2.0.md](docs/releases/archive/RELEASE_NOTES_1.2.0.md)

### Highlights

- **Complete Home Assistant discovery expansion:** 309 auto-discovery configurations across 80+ OpenTherm message IDs, covering heating, cooling, solar, DHW, ventilation, CH2, humidity, counters, and system status.
- **OpenTherm v4.2 alignment:** Added missing IDs `39` and `93-97`, corrected types and units, and introduced compatibility handling for legacy IDs `50-63`.
- **MQTT / webhook / diagnostics improvements:** Added optional source-separated MQTT topics, webhook support, safer MQTT auto-configuration, and richer serial/WebSocket diagnostics.
- **v2-only API baseline:** `/api/v0/` and `/api/v1/` were removed in favor of `/api/v2/`, with related device-info key updates for raw API consumers.
- **Upgrade note:** v1.2.0 introduced real migration items for MQTT topics, Home Assistant entities, and some raw API fields. See [RELEASE_NOTES_1.2.0.md](docs/releases/archive/RELEASE_NOTES_1.2.0.md) and [docs/fixes/opentherm-v42-mqtt-breaking-changes.md](docs/fixes/opentherm-v42-mqtt-breaking-changes.md).

## What was new in v1.1.0

Version 1.1.0 builds on the stable v1.0.0 foundation with Dallas temperature sensor enhancements, a complete RESTful API v2, WebUI data persistence, and 20 bug fixes from a comprehensive codebase review. Full release notes: [RELEASE_NOTES_1.1.0.md](docs/releases/archive/RELEASE_NOTES_1.1.0.md)

### Dallas Sensors, RESTful API v2, and 20-Bug Codebase Overhaul

**v1.1.0 delivers custom labels and real-time graphs for Dallas temperature sensors, a fully RESTful API v2 with 13 new endpoints (compliance score 5.4 → 8.5/10), and resolution of 20 bugs spanning memory safety, data integrity, concurrency, and security.**

- **Dallas Sensor Custom Labels & Graphs** — Inline label editing in the Web UI, stored in `/dallas_labels.ini` with zero backend RAM, automatic backup/restore during filesystem flash, and real-time graph visualization with 16-color palette. REST API: `GET/POST /api/v2/sensors/labels`.
- **RESTful API v2** — 13 new endpoints with consistent JSON errors, proper HTTP status codes (202 for async), CORS/OPTIONS support, RESTful resource naming (`messages/{id}`, `commands`, `device/info`). All frontend calls migrated to v2. See [ADR-035](docs/adr/ADR-035-restful-api-compliance-strategy.md).
- **20-bug codebase review** — Memory safety (OOB write, stack overflow), data integrity (MQTT hour bitmask, −127°C sensor published to MQTT), concurrency (ISR race in S0 counter), security (reflected XSS), reliability (file descriptor leak, null pointer crash, 750ms blocking sensor read), GPIO output feature fix, flash wear reduction (20 writes → 1). Full details: [Codebase Review](docs/reviews/2026-02-13_codebase-review/CODEBASE_REVIEW.md).
- **WebUI Data Persistence** — Automatic `localStorage` persistence with debounced saves, dynamic memory management, normal/capture modes, and auto-restoration on page load.
- **Heap Memory Monitoring** — 4-level health system (CRITICAL/WARNING/LOW/HEALTHY) with adaptive throttling and WebSocket backpressure control ([ADR-030](docs/adr/ADR-030-heap-memory-monitoring-emergency-recovery.md)).
- **Browser Debug Console (`otgwDebug`)** — Full diagnostic toolkit in the browser console: `status()`, `info()`, `settings()`, `wsStatus()`, `logs()`, `api()`, `health()`, `sendCmd()`, `exportLogs()`, and more.
- **PS Mode detection** — Automatic detection of `PS=1`; hides the OT log section, disables WebSocket streaming, suppresses time-sync commands.
- **MQTT auth fix** — Whitespace automatically trimmed from MQTT credentials, fixing auth failures when upgrading from v0.10.x.

### Notes for upgraders from v1.0.x

No breaking API or MQTT changes. A filesystem flash and hard browser refresh (Ctrl+F5) are recommended. The v0 and unversioned REST API endpoints deprecated in this release were removed in v1.2.0 (return 410 Gone).

## 🏁 Introduced in v1.0.0

Version 1.0.0 was a major milestone delivering improved stability, a modern user interface, and robust integration.

> 📝 Full release notes: [RELEASE_NOTES_1.0.0.md](docs/releases/archive/RELEASE_NOTES_1.0.0.md)

### Highlights

- **Real-Time Graphs & Statistics**: Live boiler data visualization (temperatures, setpoints) with responsive graphs and a long-term statistics dashboard.
- **Modern Web UI**: Fully integrated Dark Mode, responsive mobile design, redesigned File System Explorer, and WebSocket-based live log viewer.
- **Improved Flashing**: Reliable web-based firmware and filesystem flashing with health-check reboot verification. New `flash_esp.py` script for easy updates.
- **MQTT Auto Discovery**: Added Outside Temperature override (`outside`) support; static 1350-byte MQTT buffer prevents heap fragmentation.
- **Binary Safety**: Critical fix for Exception (2) crashes during PIC flashing (`strncmp_P` → `memcmp_P`).
- **Connectivity & Security**: Rewritten Wi-Fi logic with improved watchdog handling; CSRF protection, masked password fields, input sanitization.
- **Gateway Mode**: Reliable detection using `PR=M` command. New `NTPsendtime` setting.

---

## Features at a glance

### Home Assistant integration via MQTT

The recommended way to integrate with Home Assistant. The firmware publishes all OpenTherm data to MQTT and supports automatic discovery of entities.

- **309 auto-discovery configurations** across 80+ OpenTherm message IDs -- heating, cooling, solar thermal, DHW, ventilation, CH2, humidity, operational counters, fault diagnostics.
- Climate entity with temperature override support.
- Configurable publish interval to reduce broker load while keeping data fresh.
- Source-separated MQTT topics (optional) for per-device breakdown.
- Webhook support for triggering HTTP calls on status bit changes (flame on, fault detected, etc.).

See [Setting up MQTT with Home Assistant](#setting-up-mqtt-with-home-assistant) below for configuration steps.

### Web interface

- Live OpenTherm message log via WebSocket (port 81), with filtering, pausing, and raw message decoding.
- Real-time graphs for boiler temperatures, setpoints, water pressure, and modulation level ([ECharts](https://echarts.apache.org/)).
- Dallas temperature sensors shown in graphs with custom labels and a 16-color palette.
- Dark/light theme toggle with per-browser persistence.
- PIC gateway settings panel -- all 15 PIC configuration registers readable from the browser.
- File system explorer with upload, download, and delete.
- Firmware and filesystem OTA updates with health-check verification after reboot.

### REST API

A documented, versioned REST API for automation and integration beyond MQTT.

- All endpoints under `/api/v2/` with consistent JSON responses and proper HTTP status codes.
- OpenTherm data queries by message ID or label.
- Command submission, settings management, sensor label CRUD, PIC settings readout.
- CORS support for browser-based tools.
- **[REST API reference](docs/api/README.md)** -- full endpoint documentation with examples for Home Assistant, Python, and JavaScript.
- **[OpenAPI 3.0 specification](docs/api/openapi.yaml)** -- machine-readable spec for Swagger UI, Postman, or code generation.

### MQTT reference

Full MQTT topic documentation including namespace conventions, published topics, command topics, and Home Assistant discovery details.

- **[MQTT topic reference](docs/api/MQTT.md)**

### Ser2net / OTmonitor

- TCP serial socket on port **25238** for OTmonitor and other tools that speak the OTGW serial protocol.
- Command queue coordination: the firmware detects ser2net traffic and pauses its own queued commands to avoid PIC serial bus conflicts ([ADR-059](docs/adr/ADR-059-ser2net-queue-awareness.md)).
- `NTPsendtime` setting available to disable time synchronization when your ser2net workflow handles time independently.

### Dallas temperature sensors

- DS18B20/DS18S20/DS1822 support with Home Assistant auto-discovery.
- Custom labels editable in the Web UI (click to rename). Stored in `/dallas_labels.ini` with zero backend RAM usage.
- Automatic backup and restore of labels during filesystem flash.
- REST API: `GET/POST /api/v2/sensors/labels`. See [Dallas sensor API](docs/api/DALLAS_SENSOR_LABELS_API.md) and [sensor documentation](docs/features/dallas-temperature-sensors.md).

### S0 pulse counter

- kWh meter pulse counting on a configurable GPIO pin.

### Stability and memory

- Extensive use of PROGMEM to keep string literals in flash, not RAM.
- ArduinoJson removed; `String` class eliminated from all hot paths.
- Non-blocking WiFi reconnect state machine -- heating continues while WiFi recovers.
- Triple-reset WiFi recovery: three quick resets reopen the captive portal without reflashing.
- Heap monitoring with adaptive throttling and WebSocket backpressure.
- Optional HTTP Basic Auth for settings and maintenance endpoints.

---

## Setting up MQTT with Home Assistant

### Prerequisites

- Home Assistant with MQTT integration installed (Settings > Devices & Services > MQTT).
- An MQTT broker running (e.g., Mosquitto add-on in Home Assistant, or an external broker).
- Your OTGW device connected to the same network.

### Step 1: Configure MQTT in the OTGW Web UI

Open `http://<device-ip>/` in your browser and go to **Settings**.

| Setting | What to enter | Example |
| --- | --- | --- |
| **MQTT Broker** | IP address or hostname of your broker | `192.168.1.100` |
| **MQTT Port** | Broker port (usually 1883) | `1883` |
| **MQTT User** | Broker username (if authentication is enabled) | `mqttuser` |
| **MQTT Password** | Broker password | `••••••` |
| **MQTT Top Topic** | Prefix for all topics published by the gateway | `OTGW` |
| **MQTT Unique ID** | Unique identifier for this device | `otgw` |
| **HA Discovery** | Enable Home Assistant MQTT auto-discovery | Checked |

Click **Save** and the device will connect to your broker. The status bar at the bottom of the Web UI shows MQTT connection state.

### Step 2: Verify in Home Assistant

After saving, Home Assistant should discover the OTGW device within a few seconds:

1. Go to **Settings > Devices & Services > MQTT**.
2. Look for a new device named after your OTGW.
3. Click it to see all discovered entities -- heating status, temperatures, setpoints, modulation, flame, DHW, and more.

If your boiler supports cooling, solar thermal, ventilation, or a second heating circuit, those entities appear automatically too. No manual YAML configuration needed.

### Step 3: Tune the publish interval

By default, **Publish on change** (Settings > MQTT) is enabled: the gateway publishes immediately when an OpenTherm value changes and republishes unchanged values every `60` seconds as a heartbeat. This keeps data fresh while avoiding the high MQTT traffic of publishing every repeated OpenTherm frame.

With **Publish on change** enabled the gateway will:
- Publish immediately when a value **changes**.
- Re-publish unchanged values once per **Publish Interval** as a heartbeat (so Home Assistant does not mark sensors as unavailable).

A value of `10`-`60` is a good starting point. Adjust based on how responsive you need your automations to be. Unticking **Publish on change** restores legacy behaviour: every OpenTherm frame is published as it arrives.

When upgrading from a release that published every frame (`MQTTinterval=0`), the gateway migrates that setting once to `60` seconds with Publish on change enabled. Untick it afterwards if you prefer the old behaviour.

### Step 4: Optional -- send commands from Home Assistant

The gateway accepts commands on its MQTT subscribe topic. The topic structure is:

```
<TopTopic>/set/<UniqueId>/<command>
```

Common commands:

| Command | Description | Example payload |
| --- | --- | --- |
| `setpoint` | Temporary temperature override (TT) | `21.5` |
| `constant` | Constant temperature override (TC) | `22.0` |
| `outside` | Override outside temperature (OT) | `15.5` |
| `hotwater` | DHW control: `0`=off, `1`=on, `P`=push, `A`=auto | `1` |
| `maxchsetpt` | Max CH water setpoint (SH) | `60` |
| `maxdhwsetpt` | Max DHW setpoint (SW) | `55` |

**Example automation -- sync outside temperature from another sensor:**

```yaml
automation:
  - alias: "Sync Outside Temperature to OTGW"
    trigger:
      - platform: state
        entity_id: sensor.outdoor_temperature
    action:
      - service: mqtt.publish
        data:
          topic: "OTGW/set/otgw/outside"
          payload: "{{ states('sensor.outdoor_temperature') }}"
```

For more examples: [Outside Temperature Override](example-api/outside_temperature_override_examples.md) | [Hot Water Control](example-api/hotwater_examples.md)

### Alternative: OpenTherm Gateway integration (no MQTT)

If you prefer not to use MQTT, Home Assistant has a built-in [OpenTherm Gateway integration](https://www.home-assistant.io/integrations/opentherm_gw/) that connects directly via the TCP serial socket:

```
socket://<device-ip>:25238
```

Use port **25238**, not 23. Port 23 is the telnet debug console.

This integration provides basic thermostat control but does not expose the full range of OpenTherm data that MQTT auto-discovery covers.

---

## Quick start

1. **Flash the firmware** to your ESP8266.
   - **Recommended**: Use the included script: `python3 flash_esp.py` (downloads and flashes the newest stable 1.x release).
   - `python3 flash_esp.py --build` to build from source instead.
   - See [FLASH_GUIDE.md](docs/guides/FLASH_GUIDE.md) for detailed instructions.
2. **Connect to WiFi**: The device starts an AP named `<hostname>-<mac>`. Connect and configure your WiFi credentials.
3. **Open the Web UI** at `http://<device-ip>/` and configure MQTT (see [above](#setting-up-mqtt-with-home-assistant)).
4. **Check Home Assistant** for auto-discovered entities.

## Hardware support

Starting with hardware version 2.3, the included ESP8266 devkit changed from NodeMCU to a Wemos D1 mini. Both are supported.

| NodoShop OTGW version | ESP8266 devkit |
| --- | --- |
| 1.x--2.0 | NodeMCU ESP8266 devkit |
| 2.3--2.x | Wemos D1 mini ESP8266 devkit |

For NodoShop boards in the **Wemos D1 mini family**, the firmware assumes the standard ESP8266 **UART0** pins (**TX/GPIO1**, **RX/GPIO3**) for PIC communication plus **D5/GPIO14** for PIC reset. A **Wemos D1 mini Pro** uses the same D1 mini-family footprint and pin mapping, so there is **no separate board profile or pin-remap option** in the firmware. If a Mini Pro still reports `picavailable=false`, the next step is a boot-time serial capture and hardware continuity/orientation check rather than a firmware pin-definition change.

## Connectivity summary

| Port | Protocol | Purpose |
| --- | --- | --- |
| 80 | HTTP | Web UI and REST API |
| 23 | Telnet | Debug logging |
| 25238 | TCP | OTGW serial interface (OTmonitor, HA OpenTherm integration) |
| -- | MQTT | Home automation integration (recommended) |

The firmware also exposes a Wi-Fi configuration portal (AP mode) when it cannot connect to a saved network.

## Security note

The Web UI and APIs are designed for use on a trusted local network. Do not expose the device directly to the internet; use a VPN for remote access. To open the Web UI from Home Assistant ("Visit device" link or a sidebar panel) or through your own reverse proxy, see [docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md](docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md). Through a proxy everything works except the live OpenTherm log, which needs direct access.

### Protected endpoints (optional)

Set an **endpoint password** in Settings (field: `httppasswd`) to require HTTP Basic Auth for:

- Settings (reading and changing device configuration)
- File management (upload/delete)
- Reboot and wireless reset
- OTA firmware updates
- Webhook test

Read-only monitoring (sensor values, device status, WebSocket connection) stays open.

## Documentation

| Topic | Link |
| --- | --- |
| Wiki (recommended starting point) | <https://github.com/rvdbreemen/OTGW-firmware/wiki> |
| REST API reference | [docs/api/README.md](docs/api/README.md) |
| OpenAPI specification | [docs/api/openapi.yaml](docs/api/openapi.yaml) |
| MQTT topic reference | [docs/api/MQTT.md](docs/api/MQTT.md) |
| Dallas sensor labels API | [docs/api/DALLAS_SENSOR_LABELS_API.md](docs/api/DALLAS_SENSOR_LABELS_API.md) |
| Webhook documentation | [docs/features/webhook.md](docs/features/webhook.md) |
| Flash guide | [docs/guides/FLASH_GUIDE.md](docs/guides/FLASH_GUIDE.md) |
| Local build guide | [docs/guides/BUILD.md](docs/guides/BUILD.md) |
| Code quality checker | [docs/process/EVALUATION.md](docs/process/EVALUATION.md) |
| Architecture Decision Records | [docs/adr/README.md](docs/adr/README.md) |
| WebSocket architecture | [docs/api/WEBSOCKET_FLOW.md](docs/api/WEBSOCKET_FLOW.md) |
| Upgrading from 0.9.x / 0.10.y | [docs/archive/upgrade-from-0.x.md](docs/archive/upgrade-from-0.x.md) |
| Release notes index (current + archive) | [docs/releases/README.md](docs/releases/README.md) |
| Documentation link policy | [docs/process/DOCUMENTATION_LINKS_POLICY.md](docs/process/DOCUMENTATION_LINKS_POLICY.md) |

## Important warnings

- **Do not flash OTGW PIC firmware over Wi-Fi using OTmonitor.** You can brick the PIC. Use the built-in PIC firmware upgrade feature instead.
- **Dallas GPIO default changed in v1.0.0**: Default pin moved from GPIO 13 (D7) to GPIO 10 (SD3). If upgrading from an older version, verify your wiring or change the setting back to 13.
- **REST API v0/v1 removed in v1.2.0**: Only `/api/v2/` remains. See the [REST API reference](docs/api/README.md).
- **MQTT topic spelling corrections in v1.2.0**: A few typos were fixed (`eletric_production` -> `electric_production`, etc.). Delete orphaned HA entities and let discovery recreate them. See [breaking changes details](docs/fixes/opentherm-v42-mqtt-breaking-changes.md).

## History and scope

The OpenTherm Gateway itself (hardware + PIC firmware + OTmonitor tooling) originates from **Schelte Bron's OTGW project**. This firmware builds on that ecosystem by running on the ESP8266 inside the **NodoShop OTGW** to expose OTGW data and controls over the network.

This project is primarily designed for the NodoShop OTGW hardware with an ESP8266 (NodeMCU / Wemos D1 mini). If you have a different OTGW build, it may work, but NodoShop OTGW compatibility is the main target.

## Release history

Release notes for all versions are in [docs/releases/](docs/releases/). Prebuilt firmware binaries are on the [GitHub releases page](https://github.com/rvdbreemen/OTGW-firmware/releases).

For historical versions (`v1.3.x` and older), links intentionally point to [docs/releases/archive/](docs/releases/archive/) because those notes are archived.

<details><summary>Version history (click to expand)</summary>

| Version | Highlights |
| --- | --- |
| **1.5.x** | Stable LTS line on Arduino Core 2.7.4. `v1.5.0` introduced reboot reliability hardening, tighter MQTT publish gating, HA discovery for stats topics, WebUI design system, and boot/loop diagnostics. [1.5.0](docs/releases/RELEASE_NOTES_1.5.0.md) [v1.5.0-fix2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.5.0-fix2) |
| **1.4.x** | Arduino Core 3.1.2 baseline, SimpleTelnet migration, MQTT HA discovery streaming rewrite (309 configs / 80+ msgIds), WiFi reconnect hardening, heap-aware discovery drip, retained-discovery self-heal, unified time-boundary dispatcher, OpenTherm v4.2 alignment. [1.4.1](docs/releases/RELEASE_NOTES_1.4.1.md) |
| **1.3.x** | PIC gateway settings panel, optional HTTP Basic Auth, configurable MQTT publish gating, full PS=1 integration, triple-reset WiFi recovery, non-blocking WiFi reconnect, MQTT uptime/version publishing, PIC-less OTGW support, ser2net command queue coordination. [1.3.0](docs/releases/archive/RELEASE_NOTES_1.3.0.md) [1.3.1](docs/releases/archive/RELEASE_NOTES_1.3.1.md) [1.3.2](docs/releases/archive/RELEASE_NOTES_1.3.2.md) [1.3.3](docs/releases/archive/RELEASE_NOTES_1.3.3.md) [1.3.4](docs/releases/archive/RELEASE_NOTES_1.3.4.md) [1.3.5](docs/releases/RELEASE_NOTES_1.3.5.md) |
| **1.2.0** | Complete HA discovery expansion (309 configs, 80+ message IDs), OpenTherm v4.2 alignment, webhook support, source-separated MQTT topics, v0/v1 API removed. [Notes](docs/releases/archive/RELEASE_NOTES_1.2.0.md) |
| **1.1.0** | Dallas sensor custom labels and graphs, RESTful API v2 (13 new endpoints), WebUI data persistence, browser debug console, PS mode detection, 20 bug fixes. [Notes](docs/releases/archive/RELEASE_NOTES_1.1.0.md) |
| **1.0.0** | Milestone release: real-time graphs, modern Web UI with dark mode, WebSocket live log, MQTT auto-discovery, interactive flashing tool, PROGMEM memory safety. [Notes](docs/releases/archive/RELEASE_NOTES_1.0.0.md) |
| 0.10.3 | MQTT password masking, HA discovery template improvements, status function fixes. |
| 0.10.2 | PIC firmware update fix, filesystem update with latest PIC firmware. |
| 0.10.1 | Build process improvements, VH status parsing fix, WiFi quality indicator. |
| 0.10.0 | PIC16F1847 (6.x firmware) support, DHCP NTP override, S0 pulse counter, Dallas auto-configure. |
| 0.9.x | JIT HA auto-discovery, climate entity, MQTT set commands, time setup, NTP improvements. |
| 0.8.x | MQTT topic convention change, HA device grouping, climate entity, PIC firmware integration, Dallas sensors, command queue. |
| 0.7.x | LittleFS migration, ser2net on port 25238, ventilation/heat recovery message IDs, PIC reset on boot. |
| 0.6.x | Standalone Web UI, OTA support. |
| 0.5.x | REST API v1, settings UI. |
| 0.4.x | Ser2net, REST API v0. |
| 0.2--0.3 | MQTT integration, serial stream. |
| 0.0.1 | Initial OT protocol parsing. |

</details>

## Community and support

- Discord: <https://discord.gg/zjW3ju7vGQ>
- Issues / bug reports: <https://github.com/rvdbreemen/OTGW-firmware/issues>

## Credits

Shoutout to early adopters helping me out testing and discussing the firmware in development. For pushing features, testing and living on the edge.

Reaching version 1.0.0 wouldn't have been possible without the community. So shoutout to the following people for the collaboration on development:

- @hvxl for all his work on the OTGW hardware, PIC firmware and ESP coding.
- @sjorsjuhmaniac for improving the MQTT naming convention and HA integration, adding climate entity and otgw device
- @vampywiz17 early adopter and tester
- @Stemplar reporting issues realy on
- @proditaki for creating Domiticz plugin for OTGW-firmware
- @tjfsteele for endless hours of testing
- @DaveDavenport for fixing all known and unknown issues with the codebase, it's stable with you
- @DutchessNicole for fixing the Web UI over time
- @RobR for his work in the s0 counter implementation
- @GeorgeZ83 for improving Home Assistant MQTT integration and climate entity support

And for all those people that keep reporting issue, pushing for more and helping other in the community all the time.

A big thank should goto **Schelte Bron** @hvxl for amazing work on the OpenTherm Gateway project and for providing access to the upgrade routines of the PIC. Enabling this custom firmware a reliable way to upgrade you PIC firmware. If you want to thank Schelte Bron for his work on the OpenTherm Gateway project, just head over to his homepage and donate to him: <https://otgw.tclcode.com/>

## Buy me a coffee

In case you want to buy me a coffee, head over here:

[![Buy me a coffee](https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&emoji=&slug=rvdbreemen&button_colour=5F7FFF&font_colour=ffffff&font_family=Cookie&outline_colour=000000&coffee_colour=FFDD00)](https://www.buymeacoffee.com/rvdbreemen)

## License

MIT. See `LICENSE`.
