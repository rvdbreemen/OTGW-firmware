## Chapter 12: Differences between an Original OTGW with PIC and an OTGW32

---

Firmware 2.0 supports two hardware configurations: the **Original OTGW with an ESP32-S3 module** (with a PIC co-processor) and the **OpenTherm Gateway OTGW32** (no PIC, OT-Direct). Most of what you do is the same. This chapter lists what differs, so you know which parts of this manual apply to your unit. Chapter 11 describes the OTGW32 in more detail.

> **The OTGW32 is new and still has to prove itself in the field.** The board is well past version 1.0, and its Ethernet and OLED options have been proven in use. The firmware drives the optional bypass relay only for normal pass-through; bypass mode is not available. The Original OTGW has alpha and beta runs on several units behind it; the OTGW32 is used at home by a small number of testers, and our own tests run on a bench, without a real thermostat or boiler.

**Which one do you have?** After the first flash the unit tells you: the web UI has an Advanced, PIC firmware tab on an Original OTGW and no such tab on an OTGW32, and `hardware_type` in the device info (`/api/v2/device/info`) is `otgw-original` or `otgw32`. If you are not sure which board you have, ask in the Discord support channel before you flash: a factory install erases the unit.

### 12.1 Side by side

| | Original OTGW with an ESP32-S3 module | OpenTherm Gateway OTGW32 |
|---|---|---|
| **Who speaks OpenTherm** | The PIC co-processor. The ESP32-S3 talks to the PIC over a serial link. | The ESP32-S3 itself (OT-Direct), with its own connections to the boiler and to the thermostat. |
| **PIC firmware and its updates** | Yes. Update it from the web UI (Advanced, PIC firmware). Never over WiFi with OTmonitor. | There is no PIC. The PIC firmware tab is hidden. |
| **Serial bridge, port 25238** | Passes the PIC's serial stream. Off by default. While SAT is on it filters control commands. | Emulated line by line. Off by default. Not tested with OTmonitor on an OTGW32. |
| **OTmonitor** | OTmonitor (a PC program for the OpenTherm Gateway) connects over port 25238. | USB is not an OTmonitor connection. Opening the USB port from a program can reset the unit, depending on how the program sets the USB control lines; this was not tested with OTmonitor. |
| **Operating modes** | The PIC decides (gateway behaviour). You steer it with PIC commands. | Gateway (default), monitor, master, loopback (chapter 11.2). |
| **Graph history** | Up to 7 days on a module with PSRAM. | Up to 1 hour. Up to 7 days on a board with PSRAM that the firmware can use (chapter 11). |
| **Bluetooth (BLE) room sensor** | Yes, on a module with PSRAM. | Only on a board with PSRAM that the firmware can use; not tested on an OTGW32. |
| **Ethernet and OLED** | OLED optional. No Ethernet. | Ethernet (W5500) and OLED are optional extras, both proven in use. |
| **Updating over WiFi** | The PIC keeps passing messages (not measured on a bench). | The thermostat to boiler link is interrupted for 1 to 2 minutes; the boiler runs on its own settings. |
| **Field experience** | Alpha and beta runs on several units. | New device, well past version 1.0; used at home by a small number of testers. |

### 12.1b For the curious

Technical rows: you do not need these to choose or to use your unit.

| | Original OTGW with an ESP32-S3 module | OpenTherm Gateway OTGW32 |
|---|---|---|
| **Flash and memory** | 4 MB flash. The LOLIN S3 Mini has extra memory (PSRAM). | Our test board: 4 MB flash, no PSRAM. Newer boards can have PSRAM (chapter 11). |
| **REST requests at the same time** | Up to 4, fewer when memory is short. | The same rule (chapter 11.6). |
| **Start-up detection** | Finds the PIC and remembers that. | Finds no PIC and starts OT-Direct. Up to 3 PIC probes at every start while Hardware board is Auto-detect. |
| **Free header pins** | As on the Original OTGW board. | On the OTGW32 the Dallas sensors start on GPIO 4 (the 1-wire line) and the S0 counter on GPIO 5 (terminal 5, DI), and you can change both in the settings; counting S0 pulses on an OTGW32 has not been tested. The GPIO output has no pad on this board (chapter 11.6). The DI pad (GPIO 5, the S0 default) and the 1-wire pad (GPIO 4) are 3.3 V inputs and are not 5 V tolerant: do not connect an S0 meter or sensor that drives them to 5 V or 12 V. |

### 12.2 What is the same

- The **web UI**, the **REST API**, **MQTT** and **Home Assistant** discovery.
- **SAT** (the Smart Autotune Thermostat) works on both. On the OTGW32 it is the only controller built into the firmware; without SAT the thermostat controls the boiler as usual.
- The **settings**, the **update page** (`/update`) and the **safeboot** recovery.
- Both use the same release zip: download the file whose name contains `esp32-combo`. The firmware finds out by itself which of the two it is on.

### 12.3 What to read in this manual

- **Original OTGW:** chapters 1 to 10 as written. Skip chapter 11.
- **OTGW32:** chapters 1 to 10, with these exceptions: everything about the PIC (PIC firmware, PIC commands such as `PR=`, the `otgw-pic/` MQTT topics, the PIC reset button in Home Assistant) does not apply, because there is no PIC. Read chapter 11 for the OT-Direct modes.
- **Reporting a problem:** say which of the two you have. The device info shows it as `hardware_type`: `otgw-original` or `otgw32`.
