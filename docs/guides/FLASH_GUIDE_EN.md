# ESP8266 Firmware Guide

*→ Ook beschikbaar in het [Nederlands](FLASH_GUIDE_NL.md)*

This guide covers what OTGW-firmware adds on top of the PIC firmware, and all methods for
flashing OTGW-firmware onto your ESP8266 device (NodeMCU or Wemos D1 mini).

For information about the PIC microcontroller firmware, see the
[PIC Firmware Guide](PIC_FIRMWARE_EN.md).

---

## What OTGW-firmware adds on top of the PIC

Alongside the PIC sits an **ESP8266 Wi-Fi module** running OTGW-firmware. The PIC is the
bus-level electrical interface; the ESP8266 is where all the intelligence lives. It fully
understands the OpenTherm protocol, decodes every message the PIC relays, and bridges your
heating system to your smart home.

### Full OpenTherm protocol understanding

OTGW-firmware is not a passive relay. It contains a complete OpenTherm decoder that parses
every raw frame the PIC passes along:

- All **80+ OpenTherm message IDs** defined by the OpenTherm specification (v2.2 and v4.2)
  are decoded: heating setpoints, boiler temperatures, water pressure, modulation level,
  DHW, solar thermal, CH2, ventilation, humidity, operational counters, fault codes, and more.
- Each decoded value is stored by name (`TBoiler`, `TSet`, `FlameStatus`, `FaultCode`, …)
  so the rest of the firmware can work with meaningful data instead of raw byte frames.
- The live OpenTherm message log in the Web UI shows every message type, direction, and
  decoded value as they arrive in real time.

### Controlling the heater through the PIC

OTGW-firmware is also the command layer. When you (or your smart home) want to change the
boiler's behaviour, OTGW-firmware translates the request into the correct PIC serial command
and queues it for delivery:

- Temporary room temperature override (`TT` command)
- CH water temperature setpoint override (`SW` command)
- DHW setpoint override, outside temperature injection, and all other OTGW commands
- A command queue ensures commands are sent in order without overrunning the serial buffer

### Home Assistant integration via MQTT

OTGW-firmware is the recommended integration layer for Home Assistant:

- **309 auto-discovery configurations** across 80+ message IDs — entities appear in Home
  Assistant automatically, including a climate entity with temperature control.
- Source-separated MQTT topics (thermostat vs. boiler perspective) for accurate state.
- Configurable publish interval to keep data fresh without flooding the broker.
- **Webhook support** — trigger HTTP calls when status bits change (flame on, fault detected,
  CH active, DHW active, etc.).

### REST API

A fully documented REST API (`/api/v2/`) lets any tool query or control the gateway:

- Query decoded OpenTherm data by message ID or human-readable label.
- Submit OTGW commands and read PIC gateway settings.
- Manage device settings, Dallas sensor labels, and diagnostic data.
- OpenAPI 3.0 specification available for Swagger UI, Postman, or code generation.

### Web interface

- Live OpenTherm message log via WebSocket — filtered, pauseable, with per-message decoding.
- Real-time graphs for boiler temperatures, setpoints, water pressure, and modulation level.
- PIC gateway settings panel — all 15 PIC configuration registers readable from the browser.
- Firmware and filesystem OTA updates with health-check reboot verification.
- File system explorer with upload, download, and delete.
- Dark/light theme toggle.

### External sensors and meters

- **Dallas temperature sensors** (DS18B20/DS18S20/DS1822) with custom labels, real-time
  graphs, and Home Assistant auto-discovery — entirely independent of OpenTherm.
- **S0 pulse counter** — kWh meter pulse counting on a configurable GPIO pin.

### TCP serial socket for OTmonitor

A raw TCP socket on port **25238** exposes the OTGW serial protocol so OTmonitor and other
tools can communicate with the PIC. The port is off by default. Turn it on with the setting
**Legacy: enable otmonitor TCP port 25238**. OTGW-firmware detects ser2net traffic and pauses its own
command queue to avoid conflicts.

### Reliability and networking

- **NTP time synchronisation** with configurable timezone.
- **Non-blocking WiFi reconnect** state machine — heating continues while WiFi recovers.
- **Triple-reset WiFi recovery**: three quick presses of the reset button reopen the
  WiFiManager captive portal without reflashing. A power cycle does not count.
- Hardware watchdog reboot if the firmware hangs.
- Optional HTTP Basic Auth for settings and maintenance endpoints.
- Telnet diagnostics server (port 23) for field troubleshooting.

### Automatic PIC firmware management

OTGW-firmware checks for new PIC firmware versions, downloads them from
[otgw.tclcode.com](https://otgw.tclcode.com/), and programs them into the PIC — all from
the Web UI, without a programmer or serial cable. It detects the PIC variant (PIC16F88 vs.
PIC16F1847) automatically and selects the correct image.

---

## Flashing the ESP8266

### Flashing tools at a glance

| Tool | Requires Python? | Best for |
|---|---|---|
| `flash_otgw.sh` / `flash_otgw.bat` | **No** | End users — run from terminal or double-click the `.bat` |
| `flash_esp.py` | Yes (Python 3.6+) | Developers, OTA download, advanced options |

`flash_otgw.sh` and `flash_otgw.bat` are attached to each release and included in the flash bundle. `flash_esp.py` is only in the repository root.

The three tools download the newest stable **1.x** release (`v1.*`), also when GitHub marks a 2.x release as "Latest": 2.x is for another board. If GitHub cannot be reached or refuses the request, the tool stops and says why. Then download the two `.bin` files of the newest `v1` release yourself.

---

### Prerequisites

#### Hardware
- ESP8266 development board (NodeMCU or Wemos D1 mini)
- Micro USB cable (data cable, not charge-only)
- Computer with USB port

#### Software
- **Simple method**: no extra software — `flash_otgw.sh`/`flash_otgw.bat` downloads esptool automatically on first run
- **Advanced method**: Python 3.6 or higher — `flash_esp.py` installs esptool via pip if needed

#### USB Drivers
Depending on your board and OS, install drivers as needed:
- Windows: CP210x or CH340 USB-to-UART driver (check Device Manager if the port is missing)
- macOS: Drivers are usually included on recent versions
- Linux: Ensure your user is in the `dialout` group for serial port access (`sudo usermod -aG dialout $USER`)

---

### Fresh Installation (First-Time Flash)

> **Important**: A fresh install requires BOTH the firmware binary (`OTGW-firmware-<version>.ino.bin`) and the filesystem binary (`OTGW-firmware.<version>.littlefs.bin`). Flashing only the firmware will cause the device to spend several minutes reformatting an empty filesystem on first boot or, in the worst case, result in a bootloop.

#### Simple method (no Python required)

1. From the GitHub release page, download `flash_otgw.sh` (Linux/macOS) or `flash_otgw.bat` (Windows) **and** both binary files:
   - `OTGW-firmware-*.ino.bin` (firmware)
   - `OTGW-firmware*.littlefs.bin` (filesystem)
2. Place all three files in the same directory.
3. Run the script:

**Linux / macOS:**
```bash
chmod +x flash_otgw.sh
./flash_otgw.sh
```

**Windows** (run from Command Prompt or PowerShell):
```bat
flash_otgw.bat
```

The script downloads esptool on first run and auto-detects your serial port. It then shows a summary and asks `Continue? [y/N]`. Without an answer it cancels after 30 seconds. After you confirm, it erases the entire flash and writes both binaries. Pass `--yes` to skip the question. No extra software is needed.

The script picks the port when exactly one known USB-serial adapter (CP210x, CH340 or FTDI) is connected. Otherwise it lists the serial ports and asks you to type one. It also asks on a Mac that shows one adapter under two names, because only one of them may work. Pass `--port` to pick a specific one:
```bash
./flash_otgw.sh --port /dev/ttyUSB1
```
```bat
flash_otgw.bat --port COM5
```

#### Advanced method (Python)

```bash
# Download the newest 1.x release and erase flash for a clean start
python3 flash_esp.py --download --erase
```

This does everything in one step:
1. Downloads the newest stable 1.x `OTGW-firmware-<version>.ino.bin` (firmware) and `OTGW-firmware.<version>.littlefs.bin` (filesystem) from GitHub
2. Erases the entire flash chip before writing (removes any stale data from older versions)
3. Flashes firmware at `0x0` and filesystem at `0x200000` in a single esptool operation

#### Why `--erase` matters for a fresh install

Older firmware versions (v1.3.x and below) wrote a 1 MB filesystem image. v1.4.x and later write a 2 MB image. Both start at `0x200000`. If you skip `--erase`, data from the old filesystem may remain in flash. The new firmware may then find no valid filesystem and will either:
- Spend 5–10 minutes silently reformatting the flash (device appears unresponsive — not a bootloop)
- Boot repeatedly into an error state that looks like a bootloop

Using `--erase` eliminates this class of issue entirely.

---

### Upgrading via USB (Recommended for Major Version Changes)

When upgrading from **v1.3.x or earlier** to **v1.4.x or later**, the LittleFS partition size changed from 1 MB to 2 MB. A firmware-only upgrade via USB will trigger a filesystem reformat on first boot and **wipe all your settings**.

#### Upgrade procedure (USB, preserving settings where possible)

Every USB flash that includes the filesystem image replaces `settings.ini` with the default settings from that image. `flash_esp.py` does not back up your settings. `flash_otgw.sh` and `flash_otgw.bat` erase the entire flash, which also removes your WiFi credentials.

> **Note**: To keep your settings, prefer the Web UI OTA update described below. If you flash over USB, save `settings.ini` first and put it back afterwards.

**Save your settings first.** In the Web UI, open **Advanced > File system contents**, or browse to `http://<device-ip>/FSexplorer`. Click **Download** next to `settings.ini` and keep the file.

For upgrading v1.4.x or later (same partition layout, no reformat needed):

```bash
python3 flash_esp.py --download
```

Both firmware and filesystem are written in a single operation. No erase is needed.

For upgrading v1.3.x or earlier → v1.4.x+ (partition layout change, settings will be lost):

```bash
python3 flash_esp.py --download --erase
# or the no-Python scripts, which also erase:
./flash_otgw.sh      # Linux/macOS
flash_otgw.bat       # Windows
```

**Restore your settings afterwards.** If the flash erased the chip, first set up WiFi again (see [After Flashing](#after-flashing)). Then open **Advanced > File system contents**, upload the saved file and click **ReBoot** right away. The file must be named exactly `settings.ini`; rename it first if your browser or the Flash utility saved it under another name.

---

### Upgrading via Web UI OTA

> **WARNING**: When upgrading from v1.3.x or earlier to v1.4.x via the Web UI OTA page, you **must** flash the filesystem binary first, then the firmware binary. Flashing in the wrong order causes the new firmware to boot against the old 1 MB filesystem layout. The device will spend 5–10 minutes silently reformatting and will then lose all settings.

**Correct OTA order for v1.3.x → v1.4.x upgrades:**

1. Save your settings: browse to `http://<device-ip>/FSexplorer` and click **Download** next to `settings.ini`
2. Open the Flash utility (`http://<device-ip>/update`, or **Update Firmware** on the FSexplorer page), upload `OTGW-firmware*.littlefs.bin` first and wait for the reboot
3. Upload `OTGW-firmware-*.ino.bin` second and wait for the reboot
4. Hard-refresh the browser (Ctrl+F5)
5. If your settings are gone, open **Advanced > File system contents**, upload the saved file (named exactly `settings.ini`) and click **ReBoot**

**This order requirement does NOT apply to upgrades from v1.4.x or later** (the partition layout is identical).

When the device already runs v1.5.0 or later, a filesystem OTA update keeps your settings: after the flash the firmware writes the settings it holds in memory back to `settings.ini`. The Flash utility also downloads a backup copy named `settings-<date-time>.ini` when **Download backups** is ticked (the default).

---

### Quick Start (Standard)

#### Preferred: no-Python scripts

Download `flash_otgw.sh` (Linux/macOS) or `flash_otgw.bat` (Windows) and both binary files from the GitHub release page. Place all three in the same directory and run:

```bash
chmod +x flash_otgw.sh
./flash_otgw.sh          # Linux/macOS
```

```bat
flash_otgw.bat           :: Windows — Command Prompt or PowerShell
```

The script downloads esptool on first run (no Python needed), erases flash, and writes both images in one step.

#### Download the newest 1.x release and flash (Python)

```bash
python3 flash_esp.py --download
```

Without options, `python3 flash_esp.py` opens a menu where you choose to build locally, flash existing build files or download the newest stable 1.x release.

#### Developer mode — build and flash from source

```bash
python3 flash_esp.py --build
```

#### Manual mode — use existing binary files

```bash
python3 flash_esp.py --firmware OTGW-firmware-1.5.0.ino.bin --filesystem OTGW-firmware.1.5.0.littlefs.bin
```

---

### Common Options

| Option | Description |
|---|---|
| `--port PORT` | Serial port (e.g., `COM5` or `/dev/ttyUSB0`) |
| `--baud BAUD` | Flash baud rate (default: 460800; try 115200 on unstable connections) |
| `--erase` | Erase entire flash before writing. **Use for first installs and cross-generation upgrades.** |
| `--download` | Download the newest stable 1.x release from GitHub and flash |
| `--build` | Build firmware locally and flash (requires arduino-cli) |
| `--no-interactive` / `-y` | Skip all prompts (for automation) |

---

### Troubleshooting Bootloops

A bootloop (device resets repeatedly and never reaches the Web UI) after flashing is almost always caused by one of the following:

#### 1. Firmware flashed without a matching filesystem

The firmware cannot find a valid filesystem and resets.

**Fix:** Erase the flash and write both firmware and filesystem in one step.

No-Python scripts (erase is always included):
```bash
./flash_otgw.sh      # Linux/macOS
flash_otgw.bat       # Windows
```

Python:
```bash
python3 flash_esp.py --download --erase
```

#### 2. Upgrading from v1.3.x without erasing (stale filesystem data)

v1.4.x changed the filesystem image from 1 MB to 2 MB, both at `0x200000`. If the old filesystem data is still present, the new firmware may behave unexpectedly.

**Fix:**

No-Python scripts:
```bash
./flash_otgw.sh      # Linux/macOS
flash_otgw.bat       # Windows
```

Python:
```bash
python3 flash_esp.py --download --erase
```

#### 3. Flash incomplete or interrupted

**Fix:** Retry with a lower baud rate.

No-Python scripts:
```bash
./flash_otgw.sh --baud 115200
flash_otgw.bat --baud 115200
```

Python:
```bash
python3 flash_esp.py --download --erase --baud 115200
```

#### 4. Diagnosing with the serial monitor

If the device is in a bootloop, connect via USB and open a serial terminal at **74880 baud** to capture the ESP8266 ROM bootloader messages. Then switch to **115200 baud** once the firmware banner starts printing (if it does). The first 20–30 lines almost always identify the crash reason (e.g., `Exception 3`, `Fatal exception 28`, `LittleFS mount failed`).

Tools: Arduino IDE Serial Monitor, PuTTY, `screen /dev/ttyUSB0 74880`, or any terminal at the correct baud.

#### 5. Hard recovery (device completely unresponsive)

If the Web UI and serial output are both unavailable, specify the port and a conservative baud rate explicitly.

No-Python scripts:
```bash
./flash_otgw.sh --port /dev/ttyUSB0 --baud 115200
flash_otgw.bat --port COM3 --baud 115200
```

Python:
```bash
python3 flash_esp.py --download --erase --baud 115200 --port <your-port>
```

If no port appears, check Device Manager (Windows) or `ls /dev/tty*` (Linux/macOS) for the USB-serial adapter. Common driver packages: CP210x (Silicon Labs) or CH340 (WCH).

---

### After Flashing

After a fresh flash (whether via the simple scripts or `flash_esp.py`), the device opens a WiFi access point named `OTGW-<MAC-address>`. Connect to it and browse to `http://192.168.4.1` to configure your WiFi network and other settings. On subsequent boots the device connects to your configured network.

---

### Notes

- **Never flash the PIC firmware over WiFi using OTmonitor** — this can brick the PIC microcontroller.
- Use a reliable, direct USB cable (avoid hubs) to minimise flash errors.
- If auto-install of esptool fails, install it manually: `pip install esptool`
- On Linux, add yourself to the `dialout` group and log out/in before flashing. On first run, `flash_otgw.sh` auto-escalates with `sudo` if serial port access is denied.

For full usage details of the Python tool:

```bash
python3 flash_esp.py --help
```
