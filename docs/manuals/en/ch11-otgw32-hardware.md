## Chapter 11: The OpenTherm Gateway OTGW32

---

Firmware 2.0 supports exactly two hardware configurations:

1. **The Original OTGW with an ESP32-S3 module.** The traditional gateway with the PIC co-processor and a LOLIN S3 Mini in the module socket (chapter 2).
2. **The OpenTherm Gateway OTGW32.** A board with an ESP32-S3 that speaks OpenTherm itself, with its own connections to the boiler and to the thermostat. There is no PIC on this board. This chapter describes it. Chapter 12 compares the two.

**What works on the OTGW32:** everything the gateway is for (OpenTherm, MQTT, Home Assistant, SAT). A few optional extras (Bluetooth sensors, long graph history, remote telemetry, bigger buffers) need PSRAM (extra working memory). Some OTGW32 boards have PSRAM, others do not. Without PSRAM the graph keeps up to 1 hour instead of up to 7 days, and Bluetooth is off. The firmware is the same for every board and looks for PSRAM by itself. It can use quad PSRAM (the 2 MB type), not octal PSRAM (the 8 MB type). We expect a board with octal PSRAM to work like a board without PSRAM, but have not tested it. We have not tested an OTGW32 with quad PSRAM either. To see whether the firmware uses PSRAM on your board, look in the web UI (Advanced, Debug Information, Hardware, PSRAM) or at `psram_found` in `/api/v2/device/info`.

**Also not on the OTGW32:** a working bypass mode (bypass needs a relay on the board, and that relay is optional: board version 1.0 has no option for it, on 1.1 it is a modification afterwards, newer boards support it, still as an option. Also with the relay fitted, this release does not offer bypass: the firmware only drives GPIO47 for normal pass-through), a ready-made terminal block (the 10 way block J4 is not fitted at the factory: you fit it yourself) and PIC firmware updates (there is no PIC).

> **The OTGW32 is new and still has to prove itself in the field.** The board is well past version 1.0, and its Ethernet and OLED options have been proven in use. The firmware drives the optional bypass relay only for normal pass-through; bypass mode is not available. Firmware 2.0 supports the board. A small number of testers use it at home. Our own tests run on a bench, without a real thermostat or boiler (a simulated boiler, and master mode without a thermostat). What is not proven yet: how it behaves with different boilers and thermostats, long runs, and OTmonitor (a PC program for the OpenTherm Gateway) over port 25238. If you run an OTGW32, please send a capture with your report (see Chapter 7).

**Which one do you have?** After the first flash the unit tells you: the web UI has an Advanced, PIC firmware tab on an Original OTGW and no such tab on an OTGW32, and `hardware_type` in the device info (`/api/v2/device/info`) is `otgw-original` or `otgw32`. If you are not sure which board you have, ask in the Discord support channel before you flash: a factory install erases the unit.

### 11.1 What it is

- **Processor and memory:** an ESP32-S3. Our test board has 4 MB of flash and no PSRAM (extra working memory). Other boards can have PSRAM, see above. The firmware looks for PSRAM at start-up.
- **OpenTherm:** the ESP32-S3 drives the boiler side and the thermostat side itself. The firmware calls this OT-Direct (the ESP32 does the work that the PIC does on the Original OTGW). There is no PIC, so there is no PIC firmware to update.
- **Options in the firmware:** wired Ethernet (a W5500 chip), a small OLED display and a Dallas temperature sensor input are supported by the firmware. The Ethernet and OLED modules are optional extras and are not on every board. Ethernet and the OLED display have been proven in use on the OTGW32; they are not part of our own bench tests.
- **Power:** 5 V over the USB-C socket, from a supply of at least 500 mA (Nodo Shop manual). The OpenTherm wires do not power the board.
- **Connector:** the 10 way terminal block (J4) is not fitted at the factory; you fit it yourself. Terminal 1 is the one nearest the reset button. Terminals 1 and 2 are the OpenTherm boiler lines and terminals 3 and 4 are the OpenTherm thermostat lines. Terminal 5 is labelled DI: it is connected to GPIO 5 through a 330 ohm series resistor, with a 3.3 k pull-up and a 470 pF capacitor to ground. Terminals 6 to 10 carry power, ground and the 1-wire line, but we do not know their order yet. Do not connect anything to terminals 6 to 10 until it is documented. **Warning: the DI pad (GPIO 5, the S0 default) and the 1-wire pad (GPIO 4) are 3.3 V inputs and are not 5 V tolerant. Do not connect an S0 meter or sensor that drives them to 5 V or 12 V** (reported by the board's hardware owner). Unused GPIOs of the ESP32-S3 are not brought out on the board (a congested two-layer board), so do not expect spare pins.
- **What the unit reports:** `GET /api/v2/device/info` shows `hardware_type` `otgw32` and the hardware mode `OT-Direct`. MQTT publishes the same as `otgw-firmware/hardware_type` and `otgw-firmware/hardware_mode`.

### 11.2 The operating modes

OT-Direct has these modes. Choose one in the web UI (Settings, OT-Direct mode; the web UI asks for a confirmation), over REST (`POST /api/v2/otdirect/mode?mode=...`) or with the command `GW=`.

| Mode | What it does | Command |
|---|---|---|
| **Gateway** (default) | Sits between the thermostat and the boiler like the PIC does: it forwards the thermostat's messages, answers some itself and applies the overrides (SAT, `CS=`, `TT=` and so on). | `GW=1` |
| **Monitor** | Forwards every message unchanged and logs everything. Nothing is overridden. | `GW=0` or `GW=M` |
| **Master** | The unit is the OpenTherm master and polls the boiler itself. This mode is for a boiler without a thermostat: when a thermostat sends its first valid message, the unit changes to gateway mode. | `GW=2` or `GW=S` |
| **Loopback** | A test mode with simulated boiler answers. No hardware is needed. | `GW=L` |

A fifth mode, **bypass** (the thermostat wired straight to the boiler through a relay), is listed in some places, but this release does not offer it (the firmware drives the relay only to keep the thermostat connected through the gateway, never to bypass it): choosing it falls back to gateway and `GW=P` answers `NG`. Do not plan on bypass.

**When the OTGW32 has no power,** the thermostat is connected directly to the boiler only if the optional bypass relay is fitted. Without that relay the thermostat cannot reach the boiler while the OTGW32 is off. Board version 1.0 has no option for the relay, on 1.1 it is a modification afterwards, and newer boards support it as an option. We have not tested this on a board.

The mode is stored in the setting `OTDmode` and kept across restarts. In gateway mode the unit listens for the thermostat for 5 seconds at start-up. If it hears none, it runs in master mode for that start only; the next start looks again.

When a thermostat appears later, the unit changes from master mode to gateway mode by itself and keeps the commands you gave (`CS=`, `HW=`, `TT=` and so on). This also happens when you chose master mode yourself. The stored mode does not change. When the thermostat goes away again, the unit stays in gateway mode and polls the boiler itself after about 3 seconds.

In master mode the unit sends about one message per second, like the PIC. Every value gets its turn: the boiler status every 2 to 4 seconds, the flow temperature about every 10 to 15 seconds, the return temperature and the modulation about every 15 to 23 seconds, most other temperatures about once a minute, and counters about every 10 minutes. After a restart it can take some minutes before all values are there. You set the time between two messages with **Message interval** (`MI=`, 100 to 1275 ms, default 1000). A lower value sends faster; a value above 1000 works as 1000.

If you choose master mode while a thermostat is connected, the choice is stored and gateway mode keeps running. To run master mode with a thermostat wired, first switch off **Enable slave (thermostat) passthrough** and then choose master mode. The thermostat then gets no answer. If master mode is already running, switching the option off takes effect at once.

### 11.3 First install and updating

- **First install over USB:** use `flash_otgw.bat` (Windows) or `./flash_otgw.sh` (Linux and macOS) from the release zip. A factory install erases the unit: its WiFi login and its settings are gone. The tool finds the USB port by itself. (The older flash guide is for the 1.x ESP8266 only.)
- **Updating over WiFi:** open `http://<device-ip>/update` and give it the release zip. Settings are kept; save them first anyway.

> **Before you update:** for 1 to 2 minutes the thermostat is not connected to the boiler, and the boiler runs on its own settings. Pick a time when nobody needs a warm house in the next few minutes.
- **Flash layout:** safeboot 960 KB, firmware 2368 KB, web files 640 KB. A unit on an older layout needs the one-time USB migration (`flash_otgw --migrate --host <ip>`).

### 11.4 How the unit finds out it is an OTGW32

The release image is one image for both configurations. At start-up, in the default setting (Hardware board: Auto-detect), the firmware looks for a PIC, up to 3 times. If a PIC answers, the unit is an Original OTGW and that is remembered. If none answers and the module is not a LOLIN S3 Mini or S3 Mini Pro, it starts OT-Direct. On a LOLIN module without an answering PIC, OT-Direct does not start: the unit stays in a degraded state with the PIC link open.

You can set Hardware board to OTGW32 yourself. The unit then looks for a PIC once and starts OT-Direct when there is none; this saves up to two probes at every start.

An OTGW32 with an ESP32-S3FH4R2 chip (flash and PSRAM inside the chip, as on the LOLIN S3 Mini) is taken for a LOLIN module. With Auto-detect, OT-Direct then does not start by itself: set Hardware board to OTGW32. The wired network stays off on such a board. We read this in the code and have not tested it on a board.

### 11.5 What the web UI shows

The web UI follows what the unit reports (`otcommandinterface`), not the board name:

- The **PIC firmware** tab (Advanced) is hidden.
- The connection map shows **OT-Direct** instead of the PIC link; the command prompt reads `OT ›` instead of `PIC ›`.
- The **OT-Direct overrides** and **OT-Direct status** panels and the OT-Direct mode setting are shown.
- Everything else is the same: Home, Monitor, SAT, Settings.


### 11.6 Optional extras that need PSRAM, and other limits

The core of the gateway does not depend on PSRAM. The points about the graph history, Bluetooth, the diagnostic recorder, remote telemetry and MQTT are for a board without PSRAM that the firmware can use (`psram_found` is `0` in `/api/v2/device/info`). The points about REST and the pins are for every OTGW32.

- **Graph history** (Monitor, Graph) keeps up to 1 hour. With PSRAM it keeps up to 7 days. It starts empty after a restart.
- **Bluetooth (BLE) is off** because it needs PSRAM: the setting is visible but refused. A Bluetooth room sensor therefore cannot feed SAT on an OTGW32 without PSRAM.
- **REST:** up to 4 requests are answered at the same time while enough memory is free. When memory is short, a request that comes in next to a running one gets HTTP 503 `Retry-After: 1`. `rest_max_inflight` in `/api/v2/health` shows the present number. The memory rule was measured on an Original OTGW with PSRAM.
- **Diagnostic recorder and remote telemetry:** not available. Use the capture script from the flash zip (chapter 7).
- **MQTT:** the unit sends a message only while enough memory is free. When memory is short, a message can be left out.
- **Pins:** wired Ethernet (W5500) uses SPI on GPIO 11, 12, 13, 14 and 15, and the 1-Wire input for Dallas sensors is on GPIO 4 (hardware information from an OTGW32 owner, matching the pin table in `docs/hardware/PINOUT.md`). On an OTGW32 the Dallas pin starts at GPIO 4: an installation that still holds the old default (GPIO 10, a pin the board uses itself) is moved to 4 once, and a pin you chose yourself is never changed. S0 energy meter counting stays available and needs an input pin. Pin 5 (DI) of the terminal block is connected to GPIO 5 through a 330 ohm series resistor, with a 3.3 k pull-up and a 470 pF capacitor to ground, and is a general purpose digital input; the 1-wire line (GPIO 4, with a 3.3 k pull-up and a 470 pF capacitor to ground) is intended for DS18x20 temperature sensors. The old S0 default (GPIO 12) is a W5500 pin, so on an OTGW32 the S0 pin starts at GPIO 5, the DI pad; an installation that still holds the old default is moved to 5 once, and a pin you chose yourself is never changed. Counting pulses on the DI pad has not been tested with an S0 meter yet. **Warning: the DI pad (GPIO 5, the S0 default) and the 1-wire pad (GPIO 4) are 3.3 V inputs and are not 5 V tolerant. Do not connect an S0 meter or sensor that drives them to 5 V or 12 V** (reported by the board's hardware owner). The S0 counter does not start on a pin the enabled 1-wire sensors use. The GPIO output is not available on an OTGW32: there is no pad for it, so the setting is hidden in the web UI and refused (the `has_output_pin` field of `GET /api/v2/device/info` is false on this board). The ESP32-S3 module itself has unused pins that are not routed to a connector.

### 11.7 What is the same as on the Original OTGW

- **SAT** is available. It is the only controller built into the firmware on OT-Direct; without SAT the thermostat controls the boiler as usual. In gateway mode it works through the control setpoint and the CH-enable bit of the relayed status message. A capture with a live thermostat that shows the boiler following SAT on an OTGW32 is still open. (chapter 5)
- **MQTT, Home Assistant, the REST API and the web UI** work the same. Discovery is just in time, so an OTGW32 only gets entities for the OpenTherm messages it has seen.
- **Port 25238** (for OTmonitor and the Home Assistant OpenTherm Gateway integration) is emulated on OT-Direct, line by line, and is off by default. It was not tested with OTmonitor on an OTGW32. A PIC firmware upgrade through OTmonitor does not exist on this board.
- **Return temperature:** in gateway mode the unit asks the boiler for it in the slot of a supported thermostat request and answers the thermostat from its cache.

### 11.8 What has been tested, and what has not

Tested on one OTGW32 bench unit: start-up detection (OT-Direct, no PIC), loopback and master mode, SAT with the built-in simulation, MQTT and web UI work, updates over WiFi through safeboot, and memory and MQTT measurements without PSRAM.

Not part of our own tests on an OTGW32: a real thermostat on the bus, a real boiler in gateway or monitor mode, Ethernet and the OLED display (both proven in use by others), OTmonitor over port 25238, the USB first install, and long runs. These are what field reports show.
