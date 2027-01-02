## Chapter 2: Hardware Setup and Installation

### Supported Hardware

#### Original OTGW with LOLIN S3 Mini (NodoShop)

The 2.x firmware runs on the NodoShop Original OTGW with a LOLIN S3 Mini (ESP32-S3) in the Wemos D1 mini socket. The S3 Mini fits the Wemos D1 mini socket: each signal of the Original OTGW lands on the S3 GPIO at the matching hole. The PIC stays in place. You flash one image, `esp32-combo`, which detects the PIC at boot and runs in PIC gateway mode. **LOLIN S3 Mini Pro:** the firmware still recognises it, but its display does not work (tested by the maintainer), so it is not recommended. Use the LOLIN S3 Mini, which is tested.

Characteristics:

- PIC16F88 or PIC16F1847 co-processor for the OpenTherm bus
- ESP32-S3 (LOLIN S3 Mini) in the Wemos D1 mini socket
- 4 MB SPI flash with a safeboot partition layout: one firmware slot plus an updater for firmware updates over WiFi (see Partition Table below)
- I2C header for the external watchdog and an optional SSD1306 OLED display
- 1-Wire GPIO for Dallas DS18B20 temperature sensors
- Bluetooth LE radio for BLE temperature sensors
- The on-board RGB pixel of the LOLIN module shows the WiFi status
- No Ethernet and no OT-Direct hardware

The 1.x line (maintenance branch `otgw-1.x.x`) runs on the Wemos D1 mini (ESP8266). Going back to 1.x means putting the Wemos D1 mini back in its socket and flashing a 1.x release; a 1.x zip does not run on an S3.

#### The OpenTherm Gateway OTGW32

The second supported configuration is the OpenTherm Gateway OTGW32: an ESP32-S3 board without a PIC that speaks OpenTherm itself (OT-Direct). It is a new device (the board is well past version 1.0) that still has to prove itself in the field. Its 10 way terminal block (J4) is not fitted at the factory. Chapter 11 describes it and Chapter 12 compares it with the Original OTGW.

#### DIYLESS OpenTherm shields on a LOLIN S3 Mini (community board)

A LOLIN S3 Mini with the DIYLESS OpenTherm Master shield (boiler side) and Slave shield (thermostat side) stacked on its D1-mini headers can run the firmware as an OT-Direct gateway, like the OTGW32 but without step-up, bypass relay or Ethernet (ADR-357). It is a community board, contributed by Crash-Evans, and not one of the two supported configurations. The shields use these pins:

| Shield line | LOLIN S3 Mini hole | GPIO |
|---|---|---|
| Master in (from boiler) | D2 | 35 |
| Master out (to boiler) | D1 | 36 |
| Slave in (from thermostat) | D6 | 13 |
| Slave out (to thermostat) | D7 | 11 |

Auto-detect cannot recognise this stack: a LOLIN S3 Mini without an answering PIC may also be an Original OTGW whose PIC is broken. Choose it yourself with the **Hardware board** setting (next section).

**Restarting and updating this board.** On a tester's unit a restart by software left the gateway silent until the power was removed, and the boiler fired on its own during that time. The cause is not known yet. Therefore the firmware does not restart this board by itself, and it refuses a restart or an update from the web page:

- **Restart:** remove the power for 10 seconds and switch it on again. The nightly restart and the restart after long WiFi trouble do not happen on this board; it keeps trying to reconnect.
- **Settings that need a restart,** and a `settings.ini` that you upload: they apply after you remove the power.
- **Reset Wireless** clears the WiFi settings. The setup access point appears after you remove the power.
- **Update:** over USB with `flash_otgw`, not over WiFi. Save a copy of `settings.ini` first and choose 1 (Update and keep my settings). When the tool asks for it, unplug the USB cable and remove the power for 10 seconds: the settings and the board choice apply only after that. Do not choose 2: the web pages then stay old, and this board refuses the repair on the update page. Choice 3 clears the settings and the board choice: remove the power for 10 seconds, choose DIYLESS again, save, wait 10 seconds and remove the power once more. These steps have not been tested on a DIYLESS board.

Until you have chosen DIYLESS again and removed the power, the firmware does not recognise the board and can restart it. A crash can also still restart it. If the gateway stays silent, remove the power for 10 seconds.

#### Other Boards

Other ESP32-S3 boards may compile and run the firmware but are not tested or supported. GPIO pin assignments for Dallas sensors, OLED, and the S0 counter may need adjustment in the settings.

### Choosing the hardware board

In the web UI, Settings, System, **Hardware board** tells the firmware which board it runs on. It takes effect after a reboot. When you choose DIYLESS, wait 10 seconds after saving and remove the power for 10 seconds instead.

| Option | Value | Use it for |
|---|---|---|
| Auto-detect (default) | 0 | The Original OTGW and the OTGW32. A PIC that answers means an Original OTGW (S3 Mini or S3 Mini Pro, told apart by the Pro's IMU) and is remembered; no PIC means OTGW32 for that boot, except on a LOLIN module, where OT-Direct is then not started. |
| Original OTGW (LOLIN S3 Mini) | 1 | An Original OTGW with a LOLIN S3 Mini. |
| Original OTGW (LOLIN S3 Mini Pro) | 3 | An Original OTGW with a LOLIN S3 Mini Pro. |
| OTGW32 | 2 | The OTGW32. A PIC that answers still switches it back to Original OTGW. |
| DIYLESS shields on LOLIN S3 Mini | 4 | The DIYLESS stack above. It runs only on a LOLIN S3 Mini (the firmware reads the module type from the chip's eFuse) where no PIC answers. On an Original OTGW, a PIC that answers switches it to Original OTGW; on any other module it falls back to Auto-detect. |

When Hardware board is Auto-detect, the module is a LOLIN S3 Mini and no PIC answers, the setting shows a note: that is either an Original OTGW whose PIC does not respond or a DIYLESS stack, and only you can say which. The value numbers are the REST key `boardmode` (`/api/v2/settings`).

### Hardware Capability Flags (boards.h)

The `boards.h` header defines compile-time capability flags that control which code is included in the firmware binary. Understanding these flags helps when reading build logs or contributing to the firmware.

| Flag | Compiled into esp32-combo | Meaning |
|---|---|---|
| `HAS_PIC` | 1 | PIC co-processor support. Includes OTGWSerial, PIC detection, PIC firmware upgrade, and I2C watchdog code. |
| `HAS_DIRECT_OT` | 1 | OT-Direct mode, used only on hardware without a PIC. Includes OTDirect.ino and the opentherm_library. |
| `HAS_ETH_CAPABLE` | 1 | Ethernet support, used only with Ethernet hardware. Includes Ethernet.ino and the EthernetESP32 library. |

The `esp32-combo` image compiles in both the PIC path and the OT-Direct path and picks one at boot (`HAS_RUNTIME_HW_DETECT`). On the Original OTGW it detects the PIC and runs in PIC gateway mode. `build.bat` (Windows) or `./build.sh` (Linux/macOS) builds this image.

Application code guards platform-specific blocks with `#if HAS_PIC`, `#if HAS_DIRECT_OT`, and `#if HAS_ETH_CAPABLE`. User-facing runtime checks use the helper functions `isPICEnabled()` and `isOTDirectEnabled()`, which add a runtime detection layer on top of the compile-time flag.

### GPIO Pin Maps

The following table lists the GPIO assignments defined in `boards.h` for the Original OTGW. The S3 Mini and S3 Mini Pro sit in the Wemos D1 mini socket, so each signal is listed by its socket hole. The firmware detects at boot whether a Mini or a Mini Pro is fitted. Application code uses the `PIN_*` constants and never references hole labels or raw GPIO numbers directly.

#### Original OTGW with LOLIN S3 Mini / S3 Mini Pro

| Function | Socket hole | S3 Mini GPIO | S3 Mini Pro GPIO | Notes |
|---|---|---|---|---|
| PIC UART (ESP TX to PIC RX) | TX | 43 | 43 | Serial link to the PIC |
| PIC UART (ESP RX from PIC TX) | RX | 44 | 44 | Serial link to the PIC |
| I2C SCL | D1 | 36 | 11 | Watchdog + OLED |
| I2C SDA | D2 | 35 | 12 | Watchdog + OLED |
| Button | D3 | 18 | 13 | Config/reset, active LOW |
| LED1 | D4 | 16 | 14 | Active LOW |
| PIC reset | D5 | 12 | 40 | Resets the PIC co-processor |
| LED2 | D0 | 4 | 41 | Active LOW |
| RGB status pixel | (on the module) | 47 | 8 | WiFi status |

### Physical Connections

#### Connecting the OTGW to Your Heating System

The OTGW hardware must be wired in-line between your room thermostat and your boiler on the OpenTherm bus. This is a two-wire connection and is not polarity-sensitive.

```
[Room Thermostat] --- (OpenTherm 2-wire) --- [OTGW] --- (OpenTherm 2-wire) --- [Boiler]
```

The OTGW PCB has clearly labelled terminal blocks for the thermostat side (TT) and boiler side (CV) connections. Refer to the NodoShop OTGW hardware documentation and your boiler's wiring diagram for the exact terminal locations on each device.

> **Important**: Only connect one end of the OpenTherm bus to the OTGW at a time during installation. Follow your boiler manufacturer's instructions for any work on the boiler terminals.

> **New PIC**: a PIC straight from the factory starts in monitor mode: it only listens and passes the bus through, so commands such as `CS=` or `TT=` have no effect. Send `GW=1` once (the command bar of the web UI, or port 25238); the PIC stores the mode in its EEPROM and keeps it. A PIC that ran with an earlier OTGW firmware keeps the mode it has.

#### Power

The OTGW needs its own power supply. It does not get its power from the OpenTherm wires, also not when the boiler and the thermostat are connected. Which supply you need depends on the board. For an Original OTGW, look at the power socket on the board, not only at the version number:

| Board | Power supply |
|---|---|
| Original OTGW with a USB socket on the board (version 2.3 and later, also 2.12 and 2.13) | 5 V on that USB socket (USB-B, or USB-C on newer versions), not on the WiFi module |
| Original OTGW with a round power socket (older boards) | 19 to 24 V DC on that socket, with the plus on the centre pin |
| OTGW32 | 5 V over USB-C |

For an Original OTGW with a USB socket, the Nodo Shop manuals say 500 mA or 1 A, depending on the version; a supply of 1 A is fine for all of them. For the OTGW32, Nodo Shop names 500 mA. Use a short, good cable: a weak supply or a thin cable is a common cause of restarts. If you are not sure about your board, look in the Nodo Shop manual of your version.

> **Original OTGW: use the USB socket of the OTGW board, not the one of the WiFi module.** The Nodo Shop manual says not to connect a USB cable to the WiFi module while it sits in the board. It says so for the Wemos D1 mini; do the same with an S3 Mini.

### ESP32-S3 Partition Table

The ESP32-S3 firmware uses a custom partition layout for 4 MB flash (ADR-191). The firmware does not fit twice, so instead of two firmware slots there is one firmware slot plus a small updater (safeboot) that installs a new firmware over WiFi:

| Partition | Offset | Size | Purpose |
|---|---|---|---|
| nvs | 0x9000 | 20 KB | Non-volatile storage (WiFi credentials) |
| otadata | 0xE000 | 8 KB | OTA state |
| safeboot | 0x10000 | 960 KB | Updater for firmware updates over WiFi |
| app0 | 0x100000 | 2368 KB | Application firmware |
| spiffs | 0x350000 | 640 KB | LittleFS filesystem (web UI, settings, PIC firmware) |
| coredump | 0x3F0000 | 64 KB | Core dump storage |

> **Note**: Units on the earlier layout (an early 2.0.0 alpha) need one USB migration (`flash_otgw --migrate --host <ip>`); after that, firmware updates work over WiFi. See [WiFi firmware updates](../../guides/WIFI_FIRMWARE_UPDATE.md).

### Optional Hardware

#### Ethernet

The Original OTGW has no Ethernet. The Ethernet settings in the web UI apply only to Ethernet hardware.

#### OLED Display (SSD1306)

A 128x64 SSD1306 I2C OLED display can be connected to the I2C header of the Original OTGW. The firmware looks for it at I2C address 0x3C at start-up and skips all display code when none answers. The display shows five pages of information, cycled by a button press (a press on a sleeping display wakes it on page 1; one more press after page 5 turns it off):

1. Network (WiFi network name or Ethernet, IP address, MQTT broker and status)
2. OpenTherm status (hardware mode, bus state, flame, temperatures)
3. Device (firmware version, hostname, uptime, heap). A stable build shows the plain version (`FW 2.0.0`); a prerelease build adds the prerelease tag
4. Dashboard (key temperatures and flame, CH and DHW state)
5. Heating (room setpoints and flow temperatures of heating circuit 1 and 2)

The display turns off after 30 seconds without a button press; this timeout is fixed. While the AP fallback is open (section 6.1.3) the display stays on and shows how to connect.

#### Dallas DS18B20 Temperature Sensors

Up to 16 DS18B20 sensors can be connected on a single 1-Wire bus to a configurable GPIO pin (setting range 0 to 16, default GPIO 10). Each sensor is identified by its 64-bit address and can be given a custom label via the web interface. All sensors are published to MQTT and appear in Home Assistant auto-discovery.

> **Note for users upgrading from versions before v1.0.0**: The default Dallas GPIO pin changed from GPIO 13 (D7) to GPIO 10 (SD3) in v1.0.0. If your sensors stopped working after an upgrade, check the Dallas GPIO setting in Settings and change it back to 13 if needed.

> **Moving from a Wemos D1 mini (1.x) to an S3 Mini (2.x): set the pin again.** The setting is a GPIO number, not a hole label, and the same hole has a different GPIO number on the S3. If you restore your 1.x settings or keep the old number, the 1-Wire bus moves to another hole and the sensors disappear. Example: a sensor on hole D7 is GPIO 13 on the Wemos but GPIO 11 on the S3 Mini. The same applies to the S0 counter pin and the GPIO output pin.

| Socket hole | Wemos D1 mini GPIO (1.x) | S3 Mini GPIO (2.x) | S3 Mini Pro GPIO (2.x) | Free for a sensor on the Original OTGW? |
|---|---|---|---|---|
| D6 | 12 | **13** | 39 | Yes |
| D7 | 13 | **11** | 38 | Yes |
| D8 | 15 | **10** | 37 | Yes |
| D0 | 16 | 4 | 41 | No: LED2 |
| D1 | 5 | 36 | 11 | No: I2C (watchdog, OLED) |
| D2 | 4 | 35 | 12 | No: I2C (watchdog, OLED) |
| D3 | 0 | 18 | 13 | No: button |
| D4 | 2 | 16 | 14 | No: LED1 |
| D5 | 14 | 12 | 40 | No: PIC reset |

The firmware refuses a pin that the board uses: the sensors do not start and the telnet log says why. On the S3 Mini Pro the free holes D6, D7 and D8 are GPIO 39, 38 and 37; the setting accepts every S3 GPIO (0 to 21 and 26 to 48) since beta.125. The S3 Mini Pro numbers for D6 to D8 come from the SPI pins of its Arduino board definition (`lolin_s3_mini_pro`); the other rows are in [PINOUT.md](../../hardware/PINOUT.md) sections 3a and 4a.

Wiring a DS18B20 sensor:

- Connect VDD to 3.3 V (or use parasitic power mode with VDD tied to GND).
- Connect GND to ground.
- Connect DATA to the configured GPIO pin.
- Add a 4.7 kOhm pull-up resistor between VDD and DATA.

#### S0 Pulse Counter

The S0 pulse counter reads electricity pulses from an energy meter that has an S0 output (a standard impulse interface common on DIN-rail energy meters). Connect the S0 output to a configurable GPIO pin. Configure the pulses-per-kWh ratio in Settings. The firmware reports cumulative kWh and instantaneous power in watts to MQTT and Home Assistant.

#### BLE Temperature Sensors

Up to four Xiaomi LYWSD03MMC Bluetooth LE sensors are supported on the ESP32-S3; the LOLIN S3 Mini has the BLE radio. The firmware reads them passively using the BTHome v2 protocol (these sensors broadcast their readings as advertisements; no pairing is required). Room temperature and humidity from these sensors feed into the SAT multi-zone averaging and are published to Home Assistant as individual sensor entities.

### Flashing the Firmware

#### First-Time Flashing with flash_otgw (Recommended)

The first flash of a new S3 Mini goes over USB. The release zip (`OTGW-firmware-esp32-combo-<version>-flash.zip`) contains the flash scripts `flash_otgw.bat` (Windows) and `flash_otgw.sh` (Linux/macOS) and a merged-full image that combines the bootloader, partition table, firmware, and filesystem in a single file flashed at address 0x0.

The scripts need no Python: on the first run they download Espressif's standalone esptool to `./tools/esptool/`. A bare run shows a menu (see below). Choice 4, the factory reset, erases the flash and writes the merged-full image: WiFi credentials and settings are removed.

**Prerequisites:**

- A USB cable between your computer and the USB port of the S3 Mini. Take the S3 Mini out of the OTGW board first (see Power above)
- The S3 Mini uses the built-in ESP32-S3 USB-Serial/JTAG interface (Espressif VID 0x303A, PID 0x1001), typically no extra driver needed. A fresh board that still runs its factory firmware can show up as PID 0x4001 until the first flash; `flash_otgw` finds both without `--port`
- Linux: the script escalates with `sudo` when your user is not in the `dialout` group. To avoid that, add your user to the group (`sudo usermod -aG dialout $USER`, then log out and back in)

**Steps:**

1. Unpack the release zip and connect the USB cable to the S3 Mini.

2. Open a terminal in the unpacked folder and run:

```bash
flash_otgw.bat          # Windows
./flash_otgw.sh         # Linux/macOS
```

3. The script shows a menu. For a new board, choose 4 (Factory reset) and type `ERASE` when it asks. For this choice the script picks the merged-full image from the folder. It auto-detects the serial port by USB VID/PID. If auto-detection fails, or more than one S3 is connected, specify the port explicitly:

```bash
flash_otgw.bat --port COM5              # Windows
./flash_otgw.sh --port /dev/ttyACM0     # Linux
./flash_otgw.sh --port /dev/cu.usbmodem-XXXX  # macOS
```

4. After flashing completes, the device reboots automatically.

A bare `flash_otgw` run shows a menu. Option 1 keeps your WiFi login and your settings: it saves them from the unit first (it asks for the unit's IP address) and puts them back. Option 2 updates the firmware only: your settings stay, but the web pages stay old and the web UI shows "The web files do not match the firmware" until you repair them on its update page. Option 3 also writes the web pages and resets your settings (hostname too); it asks you to type RESET. Option 4 is the factory reset. Without the menu, `--update --host <ip>` saves and puts back the settings the same way.

If an update that keeps your settings stops half way, remove the USB cable and all other power for 10 seconds, connect the unit again and run the tool again from the same folder with the same choices: it finds the settings it saved in the backup folder and finishes the update. If the unit has other settings by then, it asks which ones to keep; if they cannot be read, it asks before it uses the saved ones. `--settings-from saved` or `--settings-from unit` answers this beforehand. Without it, the tool stops when it cannot ask, for example in a script.

When such an update stopped while the web pages were being written, the unit can keep restarting. Run the tool again as above. If the tool cannot connect to the board, remove the USB cable and all other power, and hold the BOOT button of the ESP32 board while you connect the USB cable again. Finishing a stopped update has been tested only with a simulated unit, not on a real one.

**Does the unit have a fixed IP address in its own settings?** Then update over WiFi if you can: the settings stay on the unit. While the updater runs, the unit can be on another address for a short time (see [WiFi firmware updates](../../guides/WIFI_FIRMWARE_UPDATE.md)). A DIYLESS board can only be updated over USB.

With option 1 over USB the unit can first come back on another address, because its settings are put back later. Until then it runs with the default settings. The tool looks for it at the fixed address and under the default name `otgw2.local`. If it does not find the unit, it asks "Address of the unit now": look that address up in your router and type it (Enter stops the tool; in a script it stops without asking). After the settings are back, the tool follows the unit to its fixed address.

If the tool stops with "The unit did not come back", first open the fixed address: if the web UI opens there with your settings, the update is done. If not, run the tool again from the same folder, with option 1 and the address the unit has now (see your router). Your settings are still saved on your computer. This has been tested only with a simulated unit, not on a real one.

To write only the firmware and/or the filesystem over USB, without an erase, use `--update`: `flash_otgw.bat --update` or `./flash_otgw.sh --update` picks the firmware image (`.ino.bin`) and the filesystem image (`.littlefs.bin`) next to the script. `--app <fw.bin>` or `--fs <littlefs.bin>` writes only that one image. Nothing is erased, so the WiFi credentials are kept. A filesystem image resets `settings.ini` to the defaults, unless you add `--host <ip>`: then the tool saves the settings first and puts them back. An app-only update keeps it. `--update` reads the partition table of the unit first and refuses when the unit needs `--migrate`.

Later updates go over WiFi (see Upgrading from a Previous Version below). A unit on the old partition layout (an early 2.0.0 alpha) needs one `--migrate` run: `flash_otgw.bat --migrate --host <ip>` or `./flash_otgw.sh --migrate --host <ip>`. It saves `settings.ini` over HTTP, writes the new layout with WiFi kept, and restores the settings. Run the script with `--help` for all options.

#### Building from Source

On the 2.x line the only build is `esp32-combo`. Build it with the wrapper scripts, which set up their own Python environment and the PlatformIO toolchain:

```bash
# Clone the repository
git clone --recursive https://github.com/rvdbreemen/OTGW-firmware.git
cd OTGW-firmware

build.bat                # Windows: firmware + filesystem, esp32-combo
./build.sh               # Linux/macOS: firmware + filesystem, esp32-combo
./build.sh --firmware    # Firmware only (skip filesystem)
./build.sh --filesystem  # Filesystem only
./build.sh --clean       # Clean build artifacts
```

The build writes its output to `build/`, including the release-style zip with the merged-full image and the flash scripts. Flash it with `flash_otgw` as described above. Run `./build.sh --help` for the full, current list of flags. Chapter 8 covers the build in more detail.

#### Manual Flashing with Existing Binaries

If you already have a merged-full image, pass it explicitly:

```bash
flash_otgw.bat --bin OTGW-firmware-esp32-combo-<version>-merged-full.bin
./flash_otgw.sh --bin OTGW-firmware-esp32-combo-<version>-merged-full.bin
```

### Release artefact verification

Every GitHub release ships a `SHA256SUMS` file next to the binaries (the `-flash.zip`, `-merged-full.bin`, `.elf` and the safeboot image). The firmware (`.ino.bin`) and filesystem (`.littlefs.bin`) images are not separate downloads: they are inside the `-flash.zip`. Each line holds the SHA-256 digest of one file and its name, in the format `sha256sum` reads. A check takes seconds and catches a corrupted or tampered download, or a stale file you had on disk.

**Linux and macOS:** put `SHA256SUMS` in the folder with the files you downloaded and run:

```bash
sha256sum -c --ignore-missing SHA256SUMS          # Linux
shasum -a 256 -c --ignore-missing SHA256SUMS      # macOS
```

`--ignore-missing` skips the files you did not download. Each file you have prints `OK`; a `FAILED` line means: do not flash that file, download it again from the GitHub release page.

**Windows (PowerShell):** print the digest of a file and compare it with its line in `SHA256SUMS`:

```powershell
Get-FileHash -Algorithm SHA256 OTGW-firmware-esp32-combo-<version>-flash.zip
```

### First-Time Setup: Connecting to Wi-Fi

> **OTGW32 with a network cable?** Wi-Fi setup is not needed. See chapter 6, section 6.2 Ethernet.

On the first boot after flashing, the device has no saved Wi-Fi credentials. It broadcasts a temporary Wi-Fi access point so you can configure it.

**AP name format**: `<hostname>-<MAC address>`: the hostname, a dash, and the full MAC address of the board with colons. Of a hostname longer than 14 characters only the first 14 are used, because a Wi-Fi name has at most 32 characters. The network has no password.

The default hostname on 2.0.0 is `OTGW2`, so the AP will typically be named something like `OTGW2-A4:CF:12:21:B4:F8`.

**Steps:**

1. On your phone or laptop, open the Wi-Fi settings and connect to the network named after your gateway, like `OTGW2-A4:CF:12:21:B4:F8`.

2. A captive portal opens automatically in your browser. If it does not open automatically, navigate to `http://192.168.4.1/`.

3. Select your home Wi-Fi network from the list, enter the password, and tap Save.

4. The device connects to your home network, obtains a DHCP address, and announces itself as `otgw2.local` via mDNS.

5. Navigate to `http://otgw2.local/` in your browser to open the web interface. On Windows, the device also responds to `http://otgw2/` via LLMNR.

> **AP Fallback Mode (all builds from 2.0.0-beta.401; before that beta builds only)**: If the configured Wi-Fi network becomes unavailable after initial setup, or cannot be reached at boot, the device opens a fallback AP named `OTGW-<last 3 bytes of the MAC>` (for example `OTGW-21B4F8`; a different name from the setup network) with password `otgw1234` and IP `192.168.4.1`, keeping the web UI accessible.

### Filesystem Upload (LittleFS)

The web assets (HTML, CSS, JavaScript, OLED icons, PIC firmware files, and the Home Assistant discovery configuration) are stored in a LittleFS partition on the flash. This partition must be flashed alongside the firmware binary.

In the menu of `flash_otgw`, choice 4 (Factory reset) writes the web pages as part of the merged-full image. Choices 1 and 3 write them as a separate image, and choice 2 leaves them as they are.

> **After a firmware update via OTA**: The web assets in LittleFS must match the firmware. The **Update** page installs both in one action (choose the release zip, press Update). You can also update only the filesystem on the same page, or upload a new filesystem image manually via the File Manager.

### Upgrading from a Previous Version

#### OTA Upgrade (Recommended)

Open `http://<ip>/update`, choose the release zip (or the `.ino.bin` and `.littlefs.bin` files) and press **Update**. The page hands over to the safeboot updater, installs the firmware, waits for the restart and then installs the web files; your settings and sensor names are kept. Keep the tab open for 2 to 3 minutes. A unit on the earlier layout needs one USB migration first (`flash_otgw --migrate --host <ip>`). Details: [WiFi firmware updates](../../guides/WIFI_FIRMWARE_UPDATE.md).

#### Manual OTA Upload

If you have a firmware binary file and want to upload it directly:

1. Navigate to the **Update** page in the web interface.
2. Use the file upload area to select your firmware `.bin` file.
3. The device flashes the binary and reboots.

#### Moving from 1.x to 2.0.0, step by step

1. **On the 1.x unit, save your settings.** Open the File Manager (FSexplorer) and download `settings.ini` and, if you have Dallas sensors, `dallas_labels.ini`. The MQTT **Unique id** is in `settings.ini`; keeping it keeps your MQTT topics (see the notes below).
2. **Flash the S3 over USB** with `flash_otgw`, before it goes into the OTGW board (see First-Time Flashing with flash_otgw).
3. **Swap the module.** Power off the OTGW and replace the Wemos D1 mini with the flashed LOLIN S3 Mini. Then switch the power on again.
4. **Connect it to your WiFi** through its access point (see First-Time Setup: Connecting to Wi-Fi). WiFi credentials are not stored in `settings.ini`, so this step is needed either way.
5. **Put your settings back.** Upload the saved `settings.ini` (and `dallas_labels.ini`) in the File Manager and restart the gateway: settings are read at boot. The hostname and the unique id of the 1.x unit come with the file.
6. **Set the GPIO pins again.** A GPIO number from 1.x points to a different hole on the S3 (see the Dallas pin table above). Check the Dallas pin and any S0 or output pin in Settings.
7. **Clean up Home Assistant.** Home Assistant makes new entities, also with the old unique id; the old ones stay until you delete them (see the notes below). If you keep a SAT integration in Home Assistant, check its command topic and never let it control while the firmware SAT is on.
8. **Read what changed.** MQTT, the REST API and the web UI differ from 1.x in places; see [docs/BREAKING_CHANGES.md](../../BREAKING_CHANGES.md#200) before you rely on automations, Node-RED flows or scripts.

#### Notes When Upgrading from v1.x

- Moving from 1.x to 2.x means replacing the Wemos D1 mini with a LOLIN S3 Mini and flashing it over USB (see Flashing the Firmware). Going back to 1.x means putting the Wemos D1 mini back and flashing a 1.x release; a 1.x zip does not run on an S3.
- No settings migration is required. Settings files from v1.3.x load without modification in v2.0.0.
- MQTT topics, the REST API and the web UI changed in places compared with v1.x (for example the v2 web UI replaces the classic web UI, a fresh install gets the default hostname `OTGW2` instead of `OTGW`, and while the new firmware SAT is on the gateway refuses heating commands from MQTT and REST). See the 2.0.0 section of [docs/BREAKING_CHANGES.md](../../BREAKING_CHANGES.md#200).
- If you are upgrading from before v1.2.0, be aware that REST API v0 and v1 endpoints were removed in v1.2.0. Only `/api/v2/` endpoints are available. See [docs/BREAKING_CHANGES.md](../../BREAKING_CHANGES.md).
- **SAT is built into the firmware: the old SAT component in Home Assistant is no longer needed.** In 2.0, SAT (Smart Autotune Thermostat) is part of the firmware itself; it is off by default. Never let the firmware SAT and a SAT integration in Home Assistant (for example from HACS) control at the same time: while the firmware SAT is on, the gateway refuses `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=` from MQTT and the REST API, so the integration cannot control. If you want to keep the integration, leave the firmware SAT off.
- **Keeping the Home Assistant SAT integration? Check its command topic.** An integration set up on the Wemos keeps sending to `OTGW/set/otgw-<old MAC>/command` after the swap to the S3. The new gateway then receives nothing and the thermostat keeps controlling, while everything looks normal in Home Assistant. Fix: carry the Wemos unique id over (see below), or remove the integration, delete the old `otgw-<old MAC>` branches (for example in MQTT Explorer) and add the integration again with the new device.
- **Home Assistant gets new entities, also when you restore your 1.x settings.** 2.0.0 gives every entity another internal id than 1.x: `otgw-<MAC>-<name>` became `otgw-<MAC>-pic_<name>` (or `esp_`, `sensors_`, `sat_` or `otd_` in place of `pic_`). Home Assistant recognises an entity by that id. So expect new entities next to the old ones, and a name that ends in `_2` where the old name is still taken. The best moment to clean up is after you took the Wemos out and before the S3 is on your WiFi: the old and the new entities then never meet. To clean up:
  1. In Home Assistant, go to **Settings > Devices & services > MQTT**, open the device of your OTGW and choose **Delete**. Home Assistant then also removes the old announcements from the broker. Did you restore the 1.x unique id? Then the old and the new entities are on the same device, and this deletes both. Did you start fresh, and do you see two devices? Then delete only the old one.
  2. Restart the gateway. It announces its own entities again. That takes some minutes: an OpenTherm value comes back when the gateway sees it on the wires.
  3. Compare the names with those in your dashboards and automations, and give an entity its old name back where needed. An automation that points to the device instead of to an entity has to be set again.

  We read this in the code of both versions and in the documentation and code of Home Assistant. We did not try it with a real Home Assistant, and we do not know whether the history of an entity goes on under the same name. Make a backup of Home Assistant first.
- **Keeping the same MQTT topics: carry the unique id over.** This matters for your own automations, Node-RED flows and scripts that read the topics. The default unique id, a part of every topic, is `otgw-` plus the MAC address of the module, and the S3 has another MAC address than the Wemos. Restore your 1.x `settings.ini` on the S3, or copy the **Unique id** from the MQTT settings of the Wemos. With a restored 1.x `settings.ini` the OpenTherm on/off values also keep their 1.x topic names; a fresh start gets the new names (see Chapter 4). Never run the two gateways at the same time afterwards: they then write to the same topics.

#### Important Warnings

- **Never flash PIC firmware over Wi-Fi using OTmonitor.** This can brick the PIC microcontroller. Use the built-in PIC firmware upgrade feature in the web UI instead.
- **In OT-Direct mode** (only on hardware without a PIC), the PIC UART is bypassed. Do not attempt PIC firmware upgrades while OT-Direct is the active OpenTherm path.

---
