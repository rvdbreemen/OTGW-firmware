# OTGW-firmware v2.0.5

[![Join the Discord chat](https://img.shields.io/discord/812969634638725140.svg?style=flat-square)](https://discord.gg/zjW3ju7vGQ)
[![GitHub release](https://img.shields.io/github/v/release/rvdbreemen/OTGW-firmware?style=flat-square)](https://github.com/rvdbreemen/OTGW-firmware/releases)
[![License: GPLv3](https://img.shields.io/badge/License-GPLv3-blue.svg?style=flat-square)](LICENSE)

> **Beta 2.1.0-beta.12 is in testing on the `dev` branch.** It is a prerelease. New: SAT can switch itself off when an outside controller, for example Home Assistant, goes silent (off by default). See [the notes of this beta](docs/releases/RELEASE_NOTES_2.1.0-beta.12.md) for what is in it and what is not tested yet. For normal use, stay on the stable release below.

**Which firmware do you need?**

- Your gateway has a **Wemos D1 mini or NodeMCU (ESP8266)**: use the stable 1.x firmware. Take [v1.8.2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.8.2), the latest stable 1.x release, and read the [1.x README](https://github.com/rvdbreemen/OTGW-firmware/tree/release/1.x) (the `release/1.x` branch; `otgw-1.x.x` is the 1.x maintenance line).
- Your gateway is the **OpenTherm Gateway OTGW32**: firmware 2.0 supports it, as one of the two supported hardware configurations. Read the note on this new device under [Hardware Support](#hardware-support) first.
- Your gateway has a **LOLIN S3 Mini (ESP32-S3)**, or you want to try 2.0.0 (swap the module first, see [Migrating from ESP8266](#migrating-from-esp8266-1x)): read on. 2.0.5 is the current stable release (v2.0.5); read the [release notes of v2.0.5](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.5).

> **v2.0.0 is the first stable release of the 2.x firmware.** It runs on the ESP32-S3 only. It has had alpha and beta testing on a group of units, a full evaluation of the release candidate and, before the publication, a 75-minute soak on the release binary and field proof on beta.1044. Save your settings before you flash (a power cut during a filesystem update can still reset them), and read the [release notes of v2.0.0](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0) first, including the known issues. The release notes are also in [docs/releases/RELEASE_NOTES_2.0.0.md](docs/releases/RELEASE_NOTES_2.0.0.md), and the whole 2.0.0 line is in [docs/releases/CHANGELOG_2.0.0.md](docs/releases/CHANGELOG_2.0.0.md).
>
> Still on a 1.x gateway (Wemos D1 mini or NodeMCU, ESP8266)? Stay on the 1.x line: the [`release/1.x` branch](https://github.com/rvdbreemen/OTGW-firmware/tree/release/1.x) for stable 1.x and the [`otgw-1.x.x` maintenance line](https://github.com/rvdbreemen/OTGW-firmware/tree/otgw-1.x.x), latest stable [v1.8.2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.8.2), and the [published releases](https://github.com/rvdbreemen/OTGW-firmware/releases).

OTGW-firmware turns the NodoShop OpenTherm Gateway into a networked smart heating controller. It runs on an ESP32-S3 (LOLIN S3 Mini) in the traditional NodoShop OTGW with the PIC co-processor, monitors the OpenTherm bus between your thermostat and boiler, and connects your heating system to your home automation platform via MQTT, a browser-based web interface and a REST API. Firmware 2.0 supports two hardware configurations, described under [Hardware Support](#hardware-support).

The second supported configuration is the **OpenTherm Gateway OTGW32**, a board with an ESP32-S3 that speaks OpenTherm itself (OT-Direct), without a PIC. It is a new device that still has to prove itself in the field: see [Hardware Support](#hardware-support).

---

## Quick Start

### 0. Check your hardware

2.0.0 runs on an ESP32-S3: a LOLIN S3 Mini in the NodoShop OTGW. The OpenTherm Gateway OTGW32 is supported as well (see [Hardware Support](#hardware-support)). Does your gateway still have the ESP8266 module (Wemos D1 mini or NodeMCU)? Then swap the module first: see [Migrating from ESP8266 (1.x)](#migrating-from-esp8266-1x). Or stay on the 1.x firmware.

### 1. Flash the firmware

Choose the route that fits your unit:

- **New S3 module, or a clean start:** a factory install over USB. It **erases everything on the unit**, so its WiFi login and all its settings are gone. If the unit still runs and you want to keep its settings, save them first: the update page (`http://<device-ip>/update`) has a **Download a settings backup** link. Unpack the release zip (`OTGW-firmware-<board>-<version>-flash.zip`), connect the unit over USB and run the flash tool from it:

  ```bash
  flash_otgw.bat            # Windows
  ./flash_otgw.sh           # Linux/macOS
  ```

  In the menu, choose 4 (Factory reset) and type `ERASE`.

  Use the USB port of the S3 module; it has built-in USB and normally needs no extra driver. The tool finds the port by itself. If it does not, or more than one S3 is connected, name the port: `flash_otgw.bat --port COM5` (Windows) or `./flash_otgw.sh --port /dev/ttyACM0` (Linux). More in [Flashing the Firmware](docs/manuals/en/ch02-hardware-setup.md#flashing-the-firmware).

- **Unit already on 2.0.0:** update over WiFi: open `http://<device-ip>/update` and choose the files from the release zip; your settings stay (save them first anyway: a power cut during the update can still reset them). During the update the gateway does nothing for your heating for 1 to 2 minutes, so pick a quiet moment. Over USB with the flash tool menu: Option 1 keeps your WiFi login and your settings: it saves them from the unit first (it asks for the unit's IP address) and puts them back. With a fixed IP address in the unit's own settings, `/update` is simpler: with Option 1 the unit is on another address until its settings are back, and the tool can ask you for that address. A DIYLESS board can only be updated over USB. If the unit has a password, start the tool with `--password <password>`. Option 2 updates the firmware only: your settings stay, but the web pages stay old and the web UI shows "The web files do not match the firmware" until you repair them on its update page. A unit with the old memory layout (an early 2.0.0 alpha) needs a one-time USB step first, which changes how the unit's flash memory is divided. See [docs/guides/WIFI_FIRMWARE_UPDATE.md](docs/guides/WIFI_FIRMWARE_UPDATE.md).

To build from source, see [docs/guides/BUILD.md](docs/guides/BUILD.md).

### 2. Connect to Wi-Fi

On first boot the device creates its own WiFi network named `<hostname>-<mac>`, for example `OTGW2-A4:CF:12:21:B4:F8`. Connect to it with your phone or PC. A setup page opens where you enter the credentials of your home WiFi. On an ESP32 board with a W5500 and an Ethernet cable plugged in, wired Ethernet is used directly and the WiFi setup is optional.

If the gateway has your Wi-Fi settings but cannot reach that network (new router, changed password, no coverage), it opens an emergency network named `OTGW-XXXXXX` (the last six characters of its MAC address), also on a unit without a screen. Password: `otgw1234`. Then open `http://192.168.4.1/`. It does not open when the setting "No setup portal when Wi-Fi is down" is on.

### 3. Open the Web UI

Find the unit's address in your router's list of connected devices (look for a new device, named OTGW2 by default if your router shows names), then open `http://<that address>/`. If `http://otgw2.local/` opens, you can use that too; not every phone or network resolves `.local` names. **Home** shows the system view with temperatures and boiler status; the live OpenTherm log is under **Monitor > Log**.

### 4. Configure MQTT

MQTT is how the gateway talks to Home Assistant. The "broker" is the add-on in Home Assistant that passes the messages (usually Mosquitto). Go to **Settings > MQTT**, switch on **Enable MQTT** and fill in the broker's address, port, user and password. Step by step: [Setting Up MQTT with Home Assistant](#setting-up-mqtt-with-home-assistant). Home Assistant discovery is always on; the **HA discovery prefix** must match Home Assistant (default `homeassistant`). Click **Save**. Home Assistant discovers the device within seconds.

### 5. Check Home Assistant

Go to **Settings > Devices and Services > MQTT**. The OTGW device appears with its entities already created and ready to use.

---

## What's New in v2.0.4

Version 2.0.4 is a patch release on top of v2.0.3: the web UI shows clearly when the gateway overrides a value, and the USB flash tools keep your settings by default. See [docs/releases/RELEASE_NOTES_2.0.4.md](docs/releases/RELEASE_NOTES_2.0.4.md).

- **Web UI**: an overridden value on Home has the label "Override", with the real value under it when that is known; the panel with the overrides opens next to the label that you clicked, and the list on Statistics is refreshed while the page is open.
- **USB flash tools**: choice 1 in the menu saves your settings and puts them back. The factory reset is now choice 4 (it was 2).
- **USB flash tools**: an update that stopped half way can be finished with the settings that were saved before it.

## What's New in v2.0.3

Version 2.0.3 is a patch release on top of v2.0.2: the OT log and the override list show the value of an override, with a clearer update notice. See [docs/releases/RELEASE_NOTES_2.0.3.md](docs/releases/RELEASE_NOTES_2.0.3.md).

- **OT log**: an override value from the gateway is marked with `*` instead of `>` and shows its value.
- **Override list**: the value that the gateway put in is kept (also MsgID 27 without a boiler answer and MsgID 56/57; ADR-438).
- **Web UI**: a clear bar at the top when a newer firmware is available; Statistics reads the `*` marked value.

## What's New in v2.0.2

Version 2.0.2 is a patch release on top of v2.0.1: the remaining EU web UI languages, and fixes and small improvements; no breaking changes. See [docs/releases/RELEASE_NOTES_2.0.2.md](docs/releases/RELEASE_NOTES_2.0.2.md).

- **Web UI languages**: the remaining EU language packs (sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga) plus es, pt, da, as remote packs from GitHub Pages (TASK-3933, TASK-3934); nl, de and el move to GitHub Pages too (TASK-3969).
- **Web UI**: the heating curve card explains the self-tune and offers a reset (TASK-3949); Home and the graph show the outside temperature that SAT uses while SAT is on (TASK-3917); board names read "Original OTGW" everywhere (TASK-3953, TASK-3967).
- **SAT**: the curve self-tune does not count no-demand ticks as too warm when the room is more than 0.3 C above the target (TASK-3948); a PWM pause sends CH=0 with the calculated setpoint when it is not delivered (TASK-3945).
- **Registration**: an explicit dialog per device with a green "Akkoord met registratie" and a grey "Nee, geen registratie voor statistieken" button; only after green is registration sent; old answers from before 2.0.2 no longer count (TASK-3955, ADR-430, ADR-431). `GET /api/v2/settings`: `statistics` is now true only after a yes; in 2.0.1 it was also true for a gateway that was never asked; an answer from before 2.0.2 reads as not asked (`statistics` and `statisticsasked` both false).
- **Fixes**: the USB-serial `IO 11 is not set as GPIO` line flood is gone (GH #754, TASK-3950); the Arduino core error lines are left out of the image and our own boot lines are printed directly (TASK-3799, ADR-389); a failed safeboot upload reports bytes sent and duration (TASK-3379); the restart counter and log stay when the unit is short of memory during a filesystem update (TASK-3385).
- **Upgrade on DIYLESS board mode**: USB only - v2.0.1 refuses the web-Reboot (GH #738 comment 8218611428; only that button is tested).

## What's New in v2.0.0

Version 2.0.0 is a major platform release. It targets the ESP32-S3 in the traditional OTGW with PIC; the ESP8266 is no longer a 2.0.0 build target. If you are coming from a v1.x ESP8266 build, see [Migrating from ESP8266 (1.x)](#migrating-from-esp8266-1x).

### Highlights

- **ESP32-S3 platform**: an asynchronous web server and FreeRTOS on a LOLIN S3 Mini in place of the old Wemos D1 mini. One firmware image (`esp32-combo`) detects the board at boot.
- **v2 web UI**: the only web UI in 2.0.0. Live value table, graph with history, help text for every setting, SAT page. The File Explorer stays as the recovery page.
- **Firmware updates over WiFi**: a small recovery updater (called safeboot) sits next to the firmware. If an update fails or a new firmware crashes in its first 30 seconds, the unit returns to the recovery updater and stays reachable. Units with an older flash layout (the way the memory is divided) need one USB migration first.
- **SAT (Smart Autotune Thermostat), opt-in**: an embedded heating controller, off by default. See [SAT](#sat-smart-autotune-thermostat).
- **Home Assistant**: MQTT auto-discovery for the OpenTherm values, SAT, sensors and diagnostics, including SAT power, energy and gas estimates for the Energy dashboard.
- **Works behind a reverse proxy**, including a Home Assistant sidebar panel (ingress). Guide: [docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md](docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md).
- **BLE room sensors**: Xiaomi LYWSD03MMC sensors (BTHome v2) are read passively over Bluetooth LE and feed Home Assistant, and SAT once you choose your sensor.
- **Diagnostics**: a capture tool (launchers for Windows and for Linux/macOS) that records telnet, MQTT, the crash log and raw OpenTherm frames in one upload file, and a crash log with core-dump details after a panic.
- **Remote telemetry, optional and off unless you say yes** (beta.522): a diagnostic recording of your gateway goes to a server of the firmware maker, so problems that only show up in real homes can be found. A consent question explains what is sent, what is removed and how long it is kept (30 days). Remote telemetry is the preferred way to send us data on a board with PSRAM. A board without PSRAM has no remote telemetry option; use the capture tool there. See the release notes.
- **New flash layout, one USB flash per unit** (beta.522, breaking): the firmware slot grows from 2240 KB to 2368 KB. A running unit cannot move its own partition table, so units set up before beta.522 need the migration over USB once; after that updates go over WiFi again. Steps: [docs/guides/USB_MIGRATION_PARTITION_LAYOUT.md](docs/guides/USB_MIGRATION_PARTITION_LAYOUT.md).
- **Relicensed to GNU GPLv3** (was MIT).

**Breaking changes**: 2.0.0 changes MQTT topics, REST fields and settings compared with 1.x. Check your Home Assistant automations, Node-RED flows and scripts against the [list of breaking changes](docs/BREAKING_CHANGES.md) before you upgrade.

---

## Features at a Glance

### Core features

- Full OpenTherm bus monitoring: all 80+ message IDs decoded in real time
- MQTT integration with Home Assistant auto-discovery
- Web interface: live OT log, real-time graphs, dark/light theme, settings panel
- REST API v2 with consistent JSON and proper HTTP status codes
- SAT (Smart Autotune Thermostat): weather-compensated PID heating controller, opt-in and off by default
- DS18B20 Dallas temperature sensors with custom labels (up to 16)
- S0 pulse-counting energy meter
- Optional SSD1306 OLED display (128x64, I2C)
- Updates over WiFi of the firmware and of the web page files (the filesystem), through the recovery updater (safeboot)
- TCP serial bridge on port 25238 for OTmonitor and the HA built-in integration (off by default)
- Telnet debug log on port 23
- Webhook callbacks on OpenTherm status bit changes
- Triple-reset Wi-Fi credential recovery
- Optional HTTP Basic Auth for settings and maintenance endpoints

---

## Hardware Support

### Platform overview

Firmware 2.0 supports exactly two hardware configurations:

1. **The Original OTGW with an ESP32-S3 module.** The NodoShop OTGW with the PIC co-processor (a small extra chip that speaks OpenTherm for the module) and a LOLIN S3 Mini in the module socket. The PIC talks OpenTherm; the ESP32-S3 is connected to it by a serial link. **LOLIN S3 Mini Pro:** the firmware still recognises it, but its display does not work (tested by the maintainer), so it is not recommended. Use the LOLIN S3 Mini, which is tested.
2. **The OpenTherm Gateway OTGW32.** A board with an ESP32-S3 that speaks OpenTherm itself, with its own connections to the boiler and to the thermostat (OT-Direct: the ESP32 does the work that the PIC does on the Original OTGW). There is no PIC on this board. The board is well past version 1.0. The firmware drives the optional bypass relay only for normal pass-through; bypass mode is not available.

Both use the same release zip: download the file whose name contains `esp32-combo`, for example `OTGW-firmware-esp32-combo-<version>-flash.zip`. The firmware finds out by itself which of the two it is on.

**Which one do you have?** After the first flash the unit tells you: the web UI has an Advanced, PIC firmware tab on an Original OTGW and no such tab on an OTGW32, and `hardware_type` in the device info (`/api/v2/device/info`) is `otgw-original` or `otgw32`. If you are not sure which board you have, ask in the Discord support channel before you flash: a factory install erases the unit.

| | Original OTGW with an ESP32-S3 module | OpenTherm Gateway OTGW32 |
|---|---|---|
| OpenTherm interface | PIC co-processor, serial link | The ESP32-S3 itself (OT-Direct), no PIC |
| PIC firmware and PIC updates | Yes | No PIC, so none |
| Web UI, SAT, MQTT, Home Assistant, REST | Yes | Yes |
| Port 25238 (lets the PC program OTmonitor connect) | Yes, off by default | Imitated by the firmware, off by default |
| Field experience | Alpha and beta runs on several units | New device, well past version 1.0; used at home by a small number of testers |

**What works on the OTGW32:** everything the gateway is for (OpenTherm, MQTT, Home Assistant, SAT). A few optional extras (Bluetooth sensors, long graph history, remote telemetry, bigger buffers) need PSRAM (extra working memory). Some OTGW32 boards have PSRAM, others do not. Without PSRAM the graph keeps up to 1 hour instead of up to 7 days, and Bluetooth is off. The firmware is the same for every board and looks for PSRAM by itself. It can use quad PSRAM (the 2 MB type), not octal PSRAM (the 8 MB type). We expect a board with octal PSRAM to work like a board without PSRAM, but have not tested it. We have not tested an OTGW32 with quad PSRAM either. To see whether the firmware uses PSRAM on your board, look in the web UI (Advanced, Debug Information, Hardware, PSRAM) or at `psram_found` in `/api/v2/device/info`.

**Warning: the DI pad (GPIO 5, the S0 default) and the 1-wire pad (GPIO 4) of the OTGW32 are 3.3 V inputs and are not 5 V tolerant. Do not connect an S0 meter or sensor that drives them to 5 V or 12 V** (reported by the board's hardware owner).

**Also not on the OTGW32:** a working bypass mode (bypass needs a relay on the board, and that relay is optional: board version 1.0 has no option for it, on 1.1 it is a modification afterwards, newer boards support it, still as an option. Also with the relay fitted, this release does not offer bypass: the firmware only drives GPIO47 for normal pass-through), a ready-made terminal block (the 10 way block J4 is not fitted at the factory: you fit it yourself) and PIC firmware updates (there is no PIC).

**The OTGW32 is new and still has to prove itself in the field.** A small number of testers use it at home. The board is well past version 1.0, and its Ethernet and OLED options have been proven in use. Our own tests run on a bench, without a real thermostat or boiler (simulated boiler and master mode). What is not proven yet: how it behaves with different boilers and thermostats, long runs, and OTmonitor (a PC program for the OpenTherm Gateway) over port 25238. If you run an OTGW32, you are among the first. Please send what you see, with a capture if you can (see [Reporting a problem](docs/manuals/en/ch07-troubleshooting.md)): it is how the gaps in the list above get closed.

More: [OTGW32 hardware configuration](docs/manuals/en/ch11-otgw32-hardware.md) and [Differences between an Original OTGW with PIC and an OTGW32](docs/manuals/en/ch12-classic-vs-otgw32.md) (Dutch: [OTGW32 hardwareconfiguratie](docs/manuals/nl/h11-otgw32-hardware.md) en [Verschillen](docs/manuals/nl/h12-classic-versus-otgw32.md)).

### Migrating from ESP8266 (1.x)

Firmware v1.x ran on the ESP8266 module that shipped on earlier NodoShop OTGW boards:

| NodoShop OTGW version | ESP8266 module (v1.x) |
|---|---|
| 1.x through 2.0 | NodeMCU ESP8266 |
| 2.3 and later | Wemos D1 mini ESP8266 |

The ESP8266 is no longer a 2.0.0 build target. To move an existing OTGW to v2.0.0, swap the Wemos D1 mini ESP8266 for a LOLIN S3 Mini (ESP32-S3) drop-in: it keeps the same OTGW board and PIC co-processor, and the firmware builds for it from the same source tree. Settings files from v1.3.x load without modification. The step-by-step move from 1.x is in Chapter 2 of the manual, "Moving from 1.x to 2.0.0, step by step" ([docs/manuals/en/ch02-hardware-setup.md](docs/manuals/en/ch02-hardware-setup.md#moving-from-1x-to-200-step-by-step)).

This ESP32-S3 plus PIC combination is what the firmware supports.

---

## SAT: Smart Autotune Thermostat

> **SAT is opt-in and off by default.** When you switch it on, it takes over the control setpoint of your boiler, and other channels can no longer send central heating commands. The setup wizard asks you to confirm that first. See Chapter 5 of the manual ([docs/manuals/en/ch05-sat-thermostat.md](docs/manuals/en/ch05-sat-thermostat.md)). Without SAT, the gateway is a transparent OpenTherm gateway, as in 1.x.

SAT is an embedded heating controller that runs entirely on the device, a port of the [SAT Home Assistant integration](https://github.com/Alexwijn/SAT). It replaces the room thermostat's role in controlling the boiler: it computes the boiler flow temperature from the outdoor temperature and the room temperature error, and keeps your home at the target temperature without needing Home Assistant or any external controller in the control loop.

### What SAT does

SAT combines a **weather-compensated heating curve** with a **PID controller**. The heating curve calculates a base flow setpoint from the outdoor temperature using a configurable coefficient. The PID loop adds a correction on top, based on the difference between actual and target room temperature. The PID gains follow from the heating curve coefficient. A **self-tune** (on by default, can be switched off) decides every counted hour on the last 12 counted hours and moves the coefficient by 0.05 when they show the curve is clearly too low or too high; after a step it waits at least 12 counted hours (from 2.0.0-beta.379, ADR-260).

### Key capabilities

- **Weather compensation**: configurable heating curve coefficient (0.1 to 5.0), an hourly self-tune of that coefficient, and a curve recommendation based on error statistics
- **PID control**: proportional + integral + derivative correction on top of the heating curve
- **Two control modes**: continuous modulation (direct boiler modulation) and PWM flame cycling (on/off duty cycle)
- **Heating system types**: radiators, underfloor heating, heat pump
- **Six presets**: comfort, eco, away, sleep, activity, home, each with a configurable target temperature
- **Multi-zone room temperature**: averages readings from up to four sources (OT, MQTT, BLE, Dallas)
- **BLE room sensor** (ESP32 only): reads temperature and humidity from a Xiaomi LYWSD03MMC via BTHome v2
- **Solar gain compensation**: detects solar gain from indoor temperature rise rate and sun elevation angle; reduces setpoint to prevent overheating
- **Summer suppression**: independent outdoor-temperature-based heating cutoff with configurable duration threshold
- **Pressure monitoring**: tracks system pressure; raises alarm on low pressure or fast pressure drop
- **OPV calibration**: finds the boiler's Overpressure Valve temperature so SAT stays below it
- **Six safety layers**: flame health, CH circuit sync, setpoint mismatch, pressure, cycle classification, overshoot detection
- **Open-Meteo integration**: optional free weather API for outdoor temperature when no local source is available

### Quick start

1. Open the OTGW web interface and go to **SAT** in the navigation.
2. Start the setup wizard. Read and confirm the "Before you enable SAT" step.
3. Select your heating system type (radiators / underfloor / heat pump) and set your target room temperature.
4. Enter your boiler capacity in kW.
5. Set an initial heating curve coefficient (start with 1.0 for radiators, 0.6 for underfloor; the curve recommendation and the self-tune guide further tuning).
6. Save. SAT takes over the flow setpoint immediately. To report how SAT runs in your house, follow "Reporting SAT field results" in Chapter 5 of the manual.

For the full setup, see [Enabling SAT](docs/manuals/en/ch05-sat-thermostat.md#53-enabling-sat) and the [Home Assistant integration](docs/manuals/en/ch05-sat-thermostat.md#521-home-assistant-integration) in chapter 5 of the manual.

### Home Assistant integration

When SAT is enabled and MQTT is configured, Home Assistant receives:

- A `climate` entity with target temperature control and presets; the mode (off, heat, cool) is read-only
- 40+ sensor and binary_sensor entities for SAT state, diagnostics, and settings
- BLE sensor entities (ESP32 only): temperature and humidity per sensor

Commands via MQTT or the REST API (`/api/v2/sat/*`) control all SAT parameters at runtime.

| Reference | Link |
|---|---|
| MQTT topics | [docs/api/MQTT.md](docs/api/MQTT.md) |
| Full SAT topic list | [docs/api/MQTT.md, section SAT](docs/api/MQTT.md#sat-smart-autotune-thermostat) |
| REST API | [docs/api/openapi.yaml](docs/api/openapi.yaml) |
| Overshoot protection and PWM | [Manual 5.6, Control Modes](docs/manuals/en/ch05-sat-thermostat.md#56-control-modes-continuous-and-pwm) |
| Preset configuration | [Manual 5.4, Preset temperatures](docs/manuals/en/ch05-sat-thermostat.md#preset-temperatures) |

---

## Setting Up MQTT with Home Assistant

### Prerequisites

- Home Assistant with the MQTT integration installed (Settings > Devices and Services > MQTT).
- An MQTT broker running (Mosquitto add-on, or an external broker).
- Your OTGW device connected to the same network.

### Step 1: Configure MQTT in the web UI

Open `http://<device-ip>/` and go to **Settings**.

| Setting | Description | Example |
|---|---|---|
| MQTT Broker | IP or hostname of your broker | `192.168.1.100` |
| MQTT Port | Broker port | `1883` |
| MQTT User | Broker username | `mqttuser` |
| MQTT Password | Broker password | (your password) |
| MQTT Top Topic | Prefix for all published topics | `OTGW` |
| MQTT Unique ID | Identifier for this device in HA | `otgw` |
| HA discovery prefix | Must match the discovery prefix of the HA MQTT integration (discovery itself is always on) | `homeassistant` |

### Step 2: Verify in Home Assistant

After saving, Home Assistant discovers the OTGW device. Go to **Settings > Devices and Services > MQTT** to see all entities: temperatures, setpoints, modulation, flame, DHW, faults, and more. No manual YAML required.

### Step 3: Tune the publish interval

By default, **MQTT Publish On-Change** (Settings > MQTT) is enabled: the gateway publishes immediately when an OpenTherm value changes and republishes unchanged values every `60` seconds as a heartbeat. This keeps data fresh while avoiding the high MQTT traffic of publishing every repeated OpenTherm frame.

With **MQTT Publish On-Change** enabled the gateway will publish immediately when a value **changes** and re-publish unchanged values once per **MQTT Interval** as a heartbeat (so Home Assistant does not mark sensors as unavailable). A value of `10`-`60` seconds is a good starting point. Unticking **MQTT Publish On-Change** restores legacy behaviour: every OpenTherm frame is published as it arrives. When upgrading from a release that published every frame (`MQTTinterval=0`), the gateway migrates that setting once to `60` seconds with Publish On-Change enabled.

### Step 4: Send commands from Home Assistant

The gateway subscribes to a command topic. Structure:

```
<TopTopic>/set/<UniqueId>/<command>
```

Common commands:

| Command | Description | Example payload |
|---|---|---|
| `setpoint` | Temporary temperature override (TT) | `21.5` |
| `constant` | Constant temperature override (TC) | `22.0` |
| `outside` | Override outside temperature (OT) | `15.5` |
| `hotwater` | DHW control: `0`=off, `1`=on, `P`=push, `A`=auto | `1` |
| `maxchsetpt` | Max CH water setpoint (SH) | `60` |
| `maxdhwsetpt` | Max DHW setpoint (SW) | `55` |

Example: sync outdoor temperature from another HA sensor:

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

More examples: [Outside Temperature Override](docs/archive/1.x/example-api/outside_temperature_override_examples.md) | [Hot Water Control](docs/archive/1.x/example-api/hotwater_examples.md)

### Alternative: built-in HA OpenTherm Gateway integration

The Home Assistant [OpenTherm Gateway integration](https://www.home-assistant.io/integrations/opentherm_gw/) can connect directly via the TCP serial bridge without MQTT. The bridge is off by default: switch on "Legacy TCP port 25238" in the OTGW settings first.

```
socket://<device-ip>:25238
```

This provides basic thermostat control but does not expose the full range of data that MQTT auto-discovery covers.

---

## Connectivity Summary

| Port | Protocol | Purpose |
|---|---|---|
| 80 | HTTP | Web UI and REST API |
| 80 (`/ws`) | WebSocket | Live OpenTherm log stream |
| 23 | Telnet | Debug log output |
| 25238 | TCP | OTGW serial bridge (OTmonitor, HA built-in integration); off by default, switch on "Legacy TCP port 25238" |
| 1883 | MQTT (outbound) | Home automation integration |

The device also exposes a Wi-Fi configuration portal (AP mode) on first boot or after triple-reset recovery.

---

## Security Notes

The web UI and APIs are designed for use on a trusted local network. The device itself speaks plain HTTP and WebSocket only. Do not expose it directly to the internet; use a VPN for remote access. A reverse proxy works, including an HTTPS-terminating one and the Home Assistant panel (ingress): the live log then runs over `wss://` through the proxy, as long as the proxy carries WebSocket. See [docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md](docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md).

### Protected endpoints (optional)

Set an **endpoint password** in Settings (`httppasswd`) to require HTTP Basic Auth for:

- Reading and changing device settings
- File upload, download, and delete
- Reboot and wireless reset
- Updates over WiFi (OTA) of the firmware and of the web page files
- Webhook test

Live monitoring, sensor values, and the WebSocket stream remain open without authentication.

---

## Documentation

| Topic | Link |
|---|---|
| Wiki (recommended starting point) | <https://github.com/rvdbreemen/OTGW-firmware/wiki> |
| Flash guide (ESP8266, 1.x) | [docs/guides/FLASH_GUIDE.md](docs/guides/FLASH_GUIDE.md) |
| Firmware updates over WiFi (ESP32-S3) | [docs/guides/WIFI_FIRMWARE_UPDATE.md](docs/guides/WIFI_FIRMWARE_UPDATE.md) |
| Local build guide | [docs/guides/BUILD.md](docs/guides/BUILD.md) |
| REST API reference | [docs/api/README.md](docs/api/README.md) |
| OpenAPI specification | [docs/api/openapi.yaml](docs/api/openapi.yaml) |
| MQTT topic reference | [docs/api/MQTT.md](docs/api/MQTT.md) |
| WebSocket protocol | [docs/api/WEBSOCKET_FLOW.md](docs/api/WEBSOCKET_FLOW.md) |
| Dallas sensor labels API | [docs/api/DALLAS_SENSOR_LABELS_API.md](docs/api/DALLAS_SENSOR_LABELS_API.md) |
| Webhook documentation | [docs/features/webhook.md](docs/features/webhook.md) |
| Dallas sensor documentation | [docs/features/dallas-temperature-sensors.md](docs/features/dallas-temperature-sensors.md) |
| Architecture Decision Records | [docs/adr/README.md](docs/adr/README.md) |
| C4 architecture context | [docs/c4/c4-context.md](docs/c4/c4-context.md) |
| Code quality checker | [docs/process/EVALUATION.md](docs/process/EVALUATION.md) |
| Remote telemetry (optional, off by default): what is sent, privacy, retention | [docs/guides/remote-telemetry.md](docs/guides/remote-telemetry.md) |
| Upgrading from 0.x | [docs/upgrade-from-0.x.md](docs/upgrade-from-0.x.md) |
| Release notes | [docs/releases/](docs/releases/) |
| Release notes 2.1.0-beta.12 (beta) | [docs/releases/RELEASE_NOTES_2.1.0-beta.12.md](docs/releases/RELEASE_NOTES_2.1.0-beta.12.md) and [release v2.1.0-beta.12](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.12) |
| Release notes 2.0.5 | [docs/releases/RELEASE_NOTES_2.0.5.md](docs/releases/RELEASE_NOTES_2.0.5.md) and [release v2.0.5](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.5) |
| Release notes 2.0.4 | [docs/releases/RELEASE_NOTES_2.0.4.md](docs/releases/RELEASE_NOTES_2.0.4.md) and [release v2.0.4](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4) |
| Release notes 2.0.3 | [docs/releases/RELEASE_NOTES_2.0.3.md](docs/releases/RELEASE_NOTES_2.0.3.md) and [release v2.0.3](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.3) |
| Release notes 2.0.2 | [docs/releases/RELEASE_NOTES_2.0.2.md](docs/releases/RELEASE_NOTES_2.0.2.md) and [release v2.0.2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) |
| Release notes 2.0.1 | [docs/releases/RELEASE_NOTES_2.0.1.md](docs/releases/RELEASE_NOTES_2.0.1.md) and [release v2.0.1](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.1) |
| Release notes 2.0.0 | [docs/releases/RELEASE_NOTES_2.0.0.md](docs/releases/RELEASE_NOTES_2.0.0.md) and [release v2.0.0](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0) |
| Complete changelog of the 2.0.0 line | [docs/releases/CHANGELOG_2.0.0.md](docs/releases/CHANGELOG_2.0.0.md) |

---

## Important Warnings

- **Do not flash PIC firmware over Wi-Fi using OTmonitor.** This can brick the PIC microcontroller. Use the built-in PIC firmware upgrade feature in the web UI instead.
- **Dallas GPIO default changed in v1.0.0 (1.x, ESP8266)**: The default pin moved from GPIO 13 (D7) to GPIO 10 (SD3). If upgrading a 1.x unit from a version before v1.0.0, verify your wiring or change the setting back to 13.
- **REST API v0/v1 removed in v1.2.0**: Only `/api/v2/` endpoints remain. See the [REST API reference](docs/api/README.md).
- **MQTT topic corrections in v1.2.0**: A few spelling fixes changed topic names (`eletric_production` to `electric_production`, etc.). Delete orphaned Home Assistant entities and let discovery recreate them. Details: [breaking changes](docs/archive/1.x/fixes/opentherm-v42-mqtt-breaking-changes.md).
- **ESP32 OTDirect note**: When OTDirect is active, the PIC UART is bypassed. Do not attempt PIC firmware upgrades while OTDirect is the active OpenTherm path.

---

## History and Scope

The OpenTherm Gateway hardware and PIC firmware originate from **Schelte Bron's OTGW project** (<https://otgw.tclcode.com/>). This firmware builds on that ecosystem by running on the ESP32 inside the NodoShop OTGW to expose the gateway's data and controls over the network.

The primary hardware target is the NodoShop OTGW with an ESP32-S3 (LOLIN S3 Mini). Earlier ESP8266 boards ran firmware v1.x; see [Migrating from ESP8266 (1.x)](#migrating-from-esp8266-1x). Other boards may work, but these are the tested and supported configurations.

---

## Community and Support

- Discord: <https://discord.gg/zjW3ju7vGQ>
- Issues and bug reports: <https://github.com/rvdbreemen/OTGW-firmware/issues>
- Sending us diagnostics: on a board with PSRAM, remote telemetry is the preferred way (optional, off until you say yes); you can also use the capture tool from the flash zip (`capture-mqtt-debug.bat`, `capture-mqtt-debug.sh` or `otgw_capture.py`). A board without PSRAM has no remote telemetry option: use the capture tool.
- GitHub Releases (prebuilt binaries): <https://github.com/rvdbreemen/OTGW-firmware/releases>

---

## Credits

Reaching v2.0.0 would not have been possible without years of community testing, feedback, and contribution. Thank you to everyone who has reported issues, pushed for features, and helped others in the Discord.

Special thanks to:

- **@hvxl (Schelte Bron)** for all his work on the OTGW hardware, PIC firmware, and ESP coding, and for providing access to the PIC upgrade routines that make reliable PIC firmware flashing possible. If you want to thank Schelte for his work, head over to <https://otgw.tclcode.com/> and donate.
- **@sjorsjuhmaniac** for improving the MQTT naming convention and Home Assistant integration, and for the climate entity and OTGW device model.
- **@GeorgeZ83** for improving Home Assistant MQTT integration and climate entity support across many releases.
- **@DaveDavenport** for fixing known and unknown codebase issues and making the firmware substantially more stable.
- **@DutchessNicole** for improving the Web UI over multiple releases.
- **@vampywiz17** for early adoption and thorough testing.
- **@Stemplar** for early issue reporting.
- **@proditaki** for creating the Domoticz plugin for OTGW-firmware.
- **@tjfsteele** for endless hours of testing.
- **@RobR** for the S0 pulse counter implementation.

And to everyone who keeps reporting issues, pushing for more, and helping others in the community.

---

## Buy Me a Coffee

[![Buy me a coffee](https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&emoji=&slug=rvdbreemen&button_colour=5F7FFF&font_colour=ffffff&font_family=Cookie&outline_colour=000000&coffee_colour=FFDD00)](https://www.buymeacoffee.com/rvdbreemen)

---

## License

GNU General Public License v3.0. See [LICENSE](LICENSE).

Relicensed from MIT to GPLv3 on 2026-07-06. This applies to the project's own code (Robert van den Breemen, sole copyright holder); third-party vendored libraries (`src/libraries/OpenTherm`, `src/libraries/OTGWSerial`) and the LGPL-2.1-licensed portions of `FSexplorer.ino` keep their original licenses and copyright notices unchanged.
