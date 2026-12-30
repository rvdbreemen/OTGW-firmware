## Chapter 1: Introduction

### What Is OTGW-firmware?

OTGW-firmware turns the NodoShop OpenTherm Gateway into a fully networked smart heating controller. It runs on the ESP32-S3 Wi-Fi microcontroller (a LOLIN S3 Mini) plugged into the Original OTGW, monitors the OpenTherm communication bus between your room thermostat and your boiler, and connects your entire heating system to your home automation platform via MQTT, a browser-based web interface, and a REST API.

The firmware has two active lines. The 2.0.0 line (the `dev` branch documented here) is ESP32-S3 only: it is built on an async web stack plus FreeRTOS and runs on the NodoShop Original OTGW with a LOLIN S3 Mini in the Wemos D1 mini socket. The PIC stays in place, and one firmware image (`esp32-combo`) detects it at boot. The 1.x maintenance / LTS line is the firmware for the Wemos D1 mini (ESP8266); going back to 1.x means putting the Wemos D1 mini back. Both lines build with PlatformIO. **LOLIN S3 Mini Pro:** the firmware still recognises it, but its display does not work (tested by the maintainer), so it is not recommended. Use the LOLIN S3 Mini, which is tested.

Highlights new in the 2.0.0 line:

- A redesigned, mobile-friendly v2 Web UI, the only web UI on the 2.0.0 line (the classic UI was removed).
- BLE sensor support: Xiaomi MiBeacon (including encrypted v4/v5 via a per-sensor bindkey), ATC/pvvx custom firmware, and BTHome v2.
- A first-time-setup onboarding wizard that runs once on a fresh device and is re-runnable from Settings.
- A unified Home Assistant heat/cool/off climate entity driven by the OpenTherm status bits.

### The OpenTherm Gateway Hardware

OpenTherm is the communication protocol used by most modern central heating systems in Europe. A room thermostat and a boiler talk to each other over a two-wire OpenTherm bus, exchanging temperature requests, setpoints, modulation levels, fault codes, and dozens of other measurements.

The NodoShop OpenTherm Gateway (OTGW) is a small hardware device that sits physically in-line on that two-wire bus, between the thermostat and the boiler. Inside the device is a PIC microcontroller (PIC16F88 or PIC16F1847) that implements the OpenTherm electrical interface. Alongside it sits the Wi-Fi module: on the 2.x line a LOLIN S3 Mini (ESP32-S3) in the Wemos D1 mini socket. The PIC decodes every OpenTherm frame on the bus and forwards it to the ESP over a serial link. The ESP firmware then makes all of that data available on your home network.

On its own, the PIC does its job quietly. OTGW-firmware is the software that makes the entire system useful: it decodes, displays, stores, publishes, and acts on every message the thermostat and boiler exchange.

Firmware 2.0 supports two hardware configurations: the Original OTGW with an ESP32-S3 module (with a PIC), and the OpenTherm Gateway OTGW32 (no PIC; the firmware speaks OpenTherm itself, called OT-Direct). On the Original OTGW the firmware detects the PIC at boot and runs in PIC gateway mode. The OTGW32 is a new device that still has to prove itself in the field; see Chapter 11, and Chapter 12 for the differences between the two.

### Key Features

#### Standard Features

- Full OpenTherm bus monitoring: all 80+ standard message IDs decoded in real time, covering heating, hot water, modulation, fault codes, solar, ventilation, and more.
- MQTT integration with 250+ Home Assistant auto-discovery entities: sensors, binary sensors, and a climate entity, all created automatically without any manual YAML configuration.
- PROGMEM-based MQTT discovery: auto-discovery payloads are stored in flash (PROGMEM) and published asynchronously using a bitmap-driven drip publisher, eliminating large RAM staging buffers and reducing heap pressure.
- Browser-based web interface with live OpenTherm log, real-time temperature graphs, settings panel, dark and light themes, and OTA firmware updates.
- REST API v2 with consistent JSON responses and proper HTTP status codes.
- SAT (Smart Autotune Thermostat): an embedded, weather-compensated PID heating controller that runs entirely on the device and can replace the room thermostat's control role.
- Weather integration via Open-Meteo: free weather API provides outdoor temperature, solar elevation, and other atmospheric data for SAT weather compensation when no local outdoor sensor is available.
- DS18B20 Dallas temperature sensors on the 1-Wire bus, with custom labels, up to 16 sensors.
- S0 pulse-counting energy meter.
- Optional SSD1306 OLED display on the Original OTGW I2C header (128x64, four information pages).
- BLE room temperature and humidity sensors read passively: Xiaomi MiBeacon (plaintext and encrypted v4/v5 via a per-sensor bindkey), ATC/pvvx custom firmware, and BTHome v2.
- OTA firmware and filesystem updates via the web interface.
- TCP serial bridge on port 25238, compatible with OTmonitor and the Home Assistant built-in OpenTherm Gateway integration.
- Telnet debug log on port 23 (SimpleTelnet, multi-client capable).
- Webhook callbacks triggered on OpenTherm status bit changes.
- Triple-reset Wi-Fi credential recovery.
- Optional HTTP Basic Auth for settings and maintenance endpoints.
- Nightly scheduled restart: configurable automatic reboot (time and day selection) to recover heap fragmentation on long-running devices.
- AP fallback mode (in all builds from 2.0.0-beta.401): the web UI stays reachable even when the home network is unavailable (section 6.1.3).

#### Hardware-Dependent Features

- OT-Direct mode with its operating modes (gateway, monitor, master, loopback): only on hardware without a PIC, the OpenTherm Gateway OTGW32 (Chapter 11).
- Ethernet with runtime failover to and from Wi-Fi: only with Ethernet hardware. The Original OTGW has no Ethernet.

### What Is New in v2.0.0

Version 2.0.0 is a major platform release. It is the ESP32-S3-only async + FreeRTOS line. Settings files from v1.3.x load without modification.

Releases of 2.0.0 are on the GitHub Releases page: betas are published as GitHub prereleases, the stable 2.0.0 release as a normal release. The established functionality is feature complete; SAT, OTDirect and the new MQTT topic shape (see below) still receive refinement. SAT is stable from 2.0.0; it stays opt-in and is off by default (see Chapter 5).

**Breaking change in this release.** v2.0.0 changes the default MQTT topic names to a new self-describing scheme (ADR-106). Thirty-seven OT-spec-derived binary sensor topics are renamed to clearer, Home Assistant friendly labels (for example, the legacy `master_ch_enable` becomes `central_heating_enabled`). Users with existing automations pinned to the legacy labels can flip `settings.mqtt.bUseLegacyOtTopics` to `true` and keep the v1.x behaviour. The two modes are mutually exclusive: either the new names or the legacy names publish, never both. The REST API is still `/api/v2/`, with new routes, but it now refuses a wrong value (status 400) and an answer that does not fit in memory (status 503 or 500): see [docs/BREAKING_CHANGES.md](../../BREAKING_CHANGES.md#200).

#### Highlights

- **ESP32-S3 platform**: The Original OTGW runs with a LOLIN S3 Mini in the Wemos D1 mini socket. The PIC stays in place. One `esp32-combo` image detects the PIC at boot. Build with `build.bat` (Windows) or `./build.sh` (Linux/macOS).
- **OT-Direct mode**: operating modes gateway (default), monitor, master and loopback, only on hardware without a PIC, the OpenTherm Gateway OTGW32 (Chapter 11).
- **Ethernet with runtime failover**: only with Ethernet hardware; the Original OTGW has no Ethernet.
- **BLE temperature sensors**: On the ESP32-S3, sensors are read passively over Bluetooth LE. Xiaomi MiBeacon (plaintext and encrypted v4/v5 via a per-sensor bindkey), ATC/pvvx custom firmware, and BTHome v2 are supported. Room temperature and humidity feed directly into SAT and Home Assistant.
- **SAT (Smart Autotune Thermostat)**: A full embedded heating controller with weather-compensated PID control, multi-zone support, summer cutoff, solar gain compensation, pressure monitoring, OPV calibration, and six configurable presets.
- **Weather integration (Open-Meteo)**: Free weather API provides outdoor temperature and solar data for SAT when no local sensor is available.
- **OLED display**: optional 128x64 SSD1306 I2C display on the Original OTGW I2C header. Four information pages cover status, temperatures, network, and boiler. A button cycles pages; the display turns off automatically after a configurable timeout.
- **250+ Home Assistant entities**: Full climate entity, all SAT entities, pressure monitoring, BLE sensor entities, and OLED status, all via MQTT auto-discovery.
- **Streaming MQTT HA discovery**: Auto-discovery payloads are now compiled into flash (PROGMEM) and published via an asynchronous, bitmap-driven drip publisher that streams each entity directly to the broker. This replaces the previous LittleFS- and RAM-staged approach, eliminating large staging buffers and improving heap stability. The streaming pipeline also covers SAT switches and select entities (TASK-284), runtime-discovered Dallas sensors, the climate and number entities, and HA button and select entities for PIC commands.
- **Just-in-time MQTT discovery (ADR-100)**: Discovery configs for OpenTherm MsgIDs are now published only when the boiler or thermostat first emits that MsgID, instead of bulk-publishing all 256 IDs at every boot. This keeps the broker registry focused on the IDs your hardware actually uses and reduces start-up MQTT traffic. The handler for the `homeassistant/status` online event also no longer republishes everything; the broker retains discovery configs across HA restarts.
- **Flat per-value MQTT topics (ADR-101)**: Each sensor or control value publishes as a plain scalar on its own topic. No aggregated JSON state topics. This is a deliberate design choice that keeps auto-discovery transparent and avoids the need for a custom HA component.
- **Redesigned v2 Web UI**: A new, mobile-friendly web interface (`v2.html`), the only web UI on the 2.0.0 line; the classic UI was removed to fit the LittleFS partition of the WiFi-update layout. It includes a first-time-setup onboarding wizard that runs once on a fresh device and can be re-run from Settings.
- **Unified climate entity**: The Home Assistant climate entity now supports off / heat / cool. Its mode and action are derived from the OpenTherm status bits and published on their own topics (see Chapter 4).
- **Web UI in 22 languages**: English, Dutch, German, Greek, Italian, Spanish, Portuguese, Danish, Swedish, Finnish, Czech, Slovak, Slovenian, Croatian, Hungarian, Romanian, Bulgarian, Estonian, Latvian, Lithuanian, Maltese and Irish, with a menu at the top of the page (TASK-1764, TASK-3566, TASK-3933). See Chapter 3.
- **Nightly restart scheduling**: Configurable automatic reboot at a chosen time and day to recover from heap fragmentation on long-running devices.
- **Platform abstraction (boards.h)**: A new `boards.h` header defines pin maps, feature flags (`HAS_PIC`, `HAS_DIRECT_OT`, `HAS_ETH_CAPABLE`, `HAS_OLED_CAPABLE`), and hardware capabilities per board variant. This cleanly separates platform-specific configuration from application logic.
- **SimpleTelnet**: The telnet debug log now uses SimpleTelnet, a unified multi-client telnet library that replaces the separate TelnetStream and ESPTelnet libraries used in v1.x.
- **Toolchain**: Time handling has moved to AceTime 4.x, which is core-version independent and brings a smaller, faster time library.
- **Wi-Fi resilience**: AP fallback mode keeps the web UI reachable when the home network is unavailable (all builds from beta.401). A Wi-Fi signal quality indicator appears in the web UI header. Triple-reset credential recovery wipes saved credentials without a reflash.
- **PlatformIO build**: One `esp32-combo` environment in `platformio.ini`, built through `build.bat` / `./build.sh`.

### Platform Comparison

The 2.0.0 line runs on ESP32-S3 only. The table shows what it supports on the Original OTGW with a LOLIN S3 Mini.

| Feature | Original OTGW + LOLIN S3 Mini |
|---|---|
| OpenTherm via PIC co-processor | Yes |
| OT-Direct mode | No (only on hardware without a PIC) |
| Wi-Fi | Yes |
| Ethernet | No |
| BLE sensors | Yes |
| OLED display | Optional (Original OTGW I2C header) |
| SAT thermostat | Yes |
| Dallas sensors (DS18B20) | Yes |
| S0 pulse counter | Yes |

### How to Use This Manual

This manual is structured for two audiences.

**End users** who want to install, configure, and use the firmware should read:

- Chapter 2: Hardware Setup and Installation
- Chapter 3: The Web Interface
- Chapter 4: MQTT and Home Assistant Integration
- Chapter 5: SAT Smart Thermostat
- Chapter 6: Additional Sensors and Hardware

**Developers and advanced users** who want to build from source, understand the architecture, or extend the firmware should additionally read:

- Chapter 7: REST API Reference
- Chapter 8: Building from Source
- Chapter 9: Architecture Overview
- Chapter 10: Contributing

If you are upgrading from v1.x, start with Chapter 2 (the upgrade section) and the [CHANGELOG](../../../CHANGELOG.md) to check for any changes that affect your setup.

### Prerequisites

Before you begin, you need:

- A NodoShop Original OTGW with a LOLIN S3 Mini (ESP32-S3) in the Wemos D1 mini socket. Other boards are not officially supported.
- A USB cable for the first flash of the S3 Mini.
- A computer with a USB port and Python 3.6 or higher installed (for the flash script), or PlatformIO installed (for building from source).
- A home Wi-Fi network with a 2.4 GHz access point (the ESP32-S3 does not support 5 GHz).
- For MQTT and Home Assistant integration: a running MQTT broker (such as Mosquitto) on your local network.
- For full Home Assistant auto-discovery: Home Assistant with the MQTT integration enabled.

The firmware does not require an internet connection for normal operation. An internet connection is used optionally for: NTP time synchronization and the Open-Meteo weather API used by SAT for outdoor temperature and solar data.

---

### Community and Support

**GitHub**
The source code, releases, bug tracker, and pull requests are at:
`https://github.com/rvdbreemen/OTGW-firmware`

Report bugs and feature requests on the GitHub Issues page. With a bug report, always include: firmware version, firmware line (1.x or 2.x), a description of the problem, and, if available, the output of the Telnet debug log (port 23).

**Discord**
The community is active on the OTGW Discord server (`https://discord.gg/zjW3ju7vGQ`). You can ask there for help with installation, configuration, and Home Assistant integration. Beginners are welcome; the community is international and communicates in English.

**Releases**
New releases are published as GitHub Releases and contain prebuilt binaries: the `esp32-combo` zip for the 2.x line, the binaries of that line for the 1.x line. The 2.x firmware does not download updates itself: download the release zip and give it to the Update page of the web interface.

**Documentation**
The full technical documentation, including the C4 architecture diagrams, the API reference, and the ADRs, is in the `docs/` folder of the repository.

---
