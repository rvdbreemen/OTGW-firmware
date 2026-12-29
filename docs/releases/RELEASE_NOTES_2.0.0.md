# OTGW-firmware v2.0.0

**Answer first: 2.0.0 is the first stable release of the 2.x firmware, and it runs on the ESP32-S3 only.** On an Original OTGW the LOLIN S3 Mini takes the place of the ESP8266 module (Wemos D1 mini or NodeMCU); the PIC stays where it is and still talks OpenTherm. One download, the flash zip with `esp32-combo` in its name, serves both the Original OTGW with an ESP32-S3 module and the OpenTherm Gateway OTGW32. Coming from 1.x you do the first installation over USB, with `flash_otgw.bat` (Windows) or `./flash_otgw.sh` (Linux and macOS); that also installs the safeboot layout. After that, updates go over WiFi with the zip on `/update`. Going back to 1.x means putting the Wemos back. If your 1.x gateway does what you need, you can stay on 1.x (latest stable v1.7.11).

**Current state:** 2.0.0 is released as v2.0.0 on 29 December 2026: [release v2.0.0](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0). The 1.x line stays maintained for the ESP8266 gateways; the latest stable 1.x is v1.7.11. The notes of the last release candidate ([v2.0.0-beta.1044](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1044)) and the complete history of the 2.0.0 line in [CHANGELOG_2.0.0.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/docs/releases/CHANGELOG_2.0.0.md) stay online.

**Read before you update:** "Which gateway can run it", "Coming from 1.x", "Coming from RC4 or an earlier 2.0.0 beta", "Breaking changes" and "Known issues".

## What 2.0.0 is

The gateway sits between your thermostat and your boiler, on the OpenTherm wires. It reads every message, shows it on a web page, passes it on to Home Assistant or another system over MQTT, and lets you send commands, such as another room setpoint. Without any of that it passes the messages on and your thermostat stays in charge. 2.0.0 adds a web interface for phone and computer, a graph that keeps its history, updates over WiFi with a recovery program, Bluetooth temperature sensors on boards with extra memory, and SAT, an optional heating controller in the gateway itself that is off by default.

2.0.0 is a big step: it runs on new hardware, the ESP32-S3. **Is your 1.x gateway doing what you need? Then you can stay on 1.x.** Nobody has to change today.

| You have | What to do |
|---|---|
| An Original OTGW with a Wemos D1 mini or NodeMCU | Stay on 1.x, or fit a LOLIN S3 Mini and read "Coming from 1.x" |
| An Original OTGW and a new LOLIN S3 Mini | "New installation: first flash over USB" |
| An OTGW32 | "New installation: first flash over USB", and first read "Before you connect anything" |
| A gateway on a 2.0.0 beta | "Coming from RC4 or an earlier 2.0.0 beta" |
| A DIYLESS shield | Read "DIYLESS boards" first |

## Which gateway can run it

Two hardware configurations are supported. Both use the same flash zip (`esp32-combo`).

- **Original OTGW with an ESP32-S3 module** (a LOLIN S3 Mini in the module socket). The S3 Mini replaces the Wemos D1 mini. The PIC stays and still talks OpenTherm.
- **OpenTherm Gateway OTGW32**, which talks OpenTherm itself, without a PIC. The OTGW32 is a new device that still has to prove itself in the field; hardware versions 1.0 and 1.1 are very similar.

The ESP8266 (Wemos D1 mini, NodeMCU) is not supported by 2.x and stays on 1.x. Going back to 1.x means putting the Wemos back. ESP32-S3 modules with octal flash (for example ESP32-S3-WROOM-2) are not supported. We do not advise the LOLIN S3 Mini Pro: its display does not work.

**Some functions need extra memory (PSRAM).** The LOLIN S3 Mini has it, the OTGW32 does not. Without it there are no Bluetooth sensors and no remote telemetry, the graph keeps a shorter history, and there is less room for several web pages at once.

## Before you connect anything

- **Power.** The gateway needs its own power supply; it does not get power from the OpenTherm wires. Original OTGW with a USB socket on the OTGW board: 5 V on that socket. Original OTGW with a round power socket: 19 to 24 V DC, plus on the centre pin. OTGW32: 5 V over USB-C.
- **Original OTGW: do not use the USB port of the WiFi module while the module sits in the OTGW board.** Take the module out to flash it over USB.
- **OTGW32: 3.3 V only on the DI pad (GPIO 5, the S0 default) and the 1-wire pad (GPIO 4).** They are not 5 V tolerant. Do not connect an S0 meter or sensor that drives them to 5 V or 12 V.
- **Keep the gateway on your own network.** The web interface, the REST API and the WebSocket use plain HTTP on your local network; there is no HTTPS. Do not expose the gateway to the internet.
- **Never flash the PIC over WiFi with OTmonitor.** Use the PIC firmware page of the gateway.

## New installation: first flash over USB

1. Download the flash zip below and unpack it. Keep the zip too.
2. **Original OTGW:** leave the S3 Mini out of the OTGW board and connect its USB port to your computer. **OTGW32:** connect its USB-C port.
3. Run `flash_otgw.bat` (Windows) or `./flash_otgw.sh` (Linux and macOS) in the unpacked folder. Choose the factory install (option 2) and follow the text on the screen. It erases everything that was on the module.
4. **Original OTGW:** remove the USB cable, take the power off the OTGW board, put the S3 Mini in the module socket, and switch the power on again.
5. Your phone or laptop now shows a new WiFi network that starts with `OTGW2-`. Join it, choose your own WiFi and enter the password. If no page opens, go to `http://192.168.4.1/`.
6. Open `http://otgw2.local/`, or the address that your router shows. A short first setup starts.
7. For Home Assistant: go to **Settings > MQTT**, switch MQTT on and fill in the address, user and password of your broker. The entities then appear in Home Assistant by themselves.

An OTGW32 with a network cable needs no WiFi setup.

## Coming from 1.x

You need a LOLIN S3 Mini. **Keep your Wemos:** put it back and flash your 1.x version and you are on 1.x again.

1. **Save your settings.** Open the file explorer of the 1.x gateway and download `settings.ini`. Do you have Dallas temperature sensors? Download `dallas_labels.ini` too.
2. **Write down what is connected to which hole** of the module: Dallas sensors, an S0 meter, an output.
3. **Flash the S3 Mini over USB, outside the OTGW board:** steps 1 to 3 of "New installation".
4. **Swap the module.** Take the power off, take the Wemos out, put the S3 Mini in, and switch the power on.
5. **Connect it to your WiFi:** step 5 of "New installation". The WiFi password is not in `settings.ini`.
6. **Put your settings back.** Upload `settings.ini` and `dallas_labels.ini` in the file explorer and restart the gateway. A file from 1.3 or later can be used as it is.
7. **Set the pins again.** The same hole has another number on the S3 Mini. Check the pin of the Dallas sensors, the S0 meter and the outputs. The manual has a table.
8. **Check Home Assistant and your automations** with the list below.

Never let the old and the new gateway run at the same time with the same settings: they then write to the same MQTT topics.

**With your `settings.ini` put back, or without it?** This makes a big difference for MQTT:

| | You put your 1.x `settings.ini` back | You start fresh |
|---|---|---|
| Name of the gateway | Stays | `OTGW2` (was `OTGW`) |
| MQTT unique id, part of every topic | Stays | New, because it contains the MAC address of the module |
| Names of the OpenTherm on/off values over MQTT | Stay as in 1.x | 37 values have a new, clearer name, for example `central_heating_enabled` |
| Entities in Home Assistant | New ones, next to the old ones | New ones, next to the old ones |

You can choose between the old and the new names yourself: Settings > MQTT, "Legacy OT topic layout".

**Home Assistant: this takes some work.** 2.0.0 gives every entity another internal id than 1.x. So Home Assistant makes new entities, also when you put your 1.x settings back. The old ones stay until you delete them, and a new one can get a name that ends in `_2`. Earlier beta notes said that your `settings.ini` keeps your entities. That was wrong.

The best moment is after you took the Wemos out and before the S3 Mini is on your WiFi: the old and the new entities then never meet.

1. Make a backup of Home Assistant.
2. Go to **Settings > Devices & services > MQTT** in Home Assistant, open the device of your OTGW and choose **Delete**. Do you see two devices? Delete only the old one.
3. Restart the gateway. It announces its entities again. That takes some minutes: a value comes back when the gateway sees it on the wires.
4. Compare the names with your dashboards and automations, and give an entity its old name back where needed. An automation that points to the device has to be set again.

We read this in the code and did not try it with a real Home Assistant. We do not know whether the history of an entity goes on under the same name.

## Coming from RC4 or an earlier 2.0.0 beta

Save your settings first: download `settings.ini` from the file explorer, or save the output of `GET /api/v2/settings`. During the update the gateway does nothing for your heating for 1 to 2 minutes.

- **From RC4, RC3, RC2 or another 2.0.0 beta (beta.522 or later):** open `/update`, give it the flash zip and press **Update**. Your settings are kept. Not on a DIYLESS board. On a network cable, read "A gateway on a network cable without a saved WiFi" first. With an ESP32-S3 module with extra memory, RC2 and older search for Bluetooth sensors all the time and the update of the web files can then fail: switch BLE off, restart the gateway, update, and switch BLE on again.
- **From beta.504 or older:** one USB step first, `flash_otgw --migrate --host <ip>`. DIYLESS boards: see "DIYLESS boards".
- **Over USB with the flash tool, option 1 (Update):** the WiFi login is kept and all other settings are reset. Put your `settings.ini` back afterwards.
- **A USB flash that writes the filesystem resets every setting,** unless you save `settings.ini` first and use the `--migrate` step of the flash tool.

**Was a filesystem update on RC2, beta.855 or an older beta cut off, and does the gateway now show the updater page?** Upload the firmware of the version it had there first, and leave the power on. That version then puts your settings back, and after that you can install 2.0.0. With 2.0.0 at once, or after a power cut, the gateway can start with default settings. The firmware is the `.ino.bin` file in the flash zip of that version. We read this in the code and did not try it.

**Did you already run a 2.0.0 beta before beta.732?** Read the [beta.732 notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.732): the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once.

**What changed between your beta and 2.0.0** is in the release notes of [RC1](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.767), [RC2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.835), [RC3](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.999), [RC4](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1017) and [RC5](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1044), and in the complete [CHANGELOG_2.0.0.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/docs/releases/CHANGELOG_2.0.0.md). Three things from RC3 are easy to miss: a room temperature that you send counts for 5 minutes instead of 6 hours; without a chosen Bluetooth sensor the gateway does not search after a restart; and `supports_pump_control` in Home Assistant now means the opposite of before. From RC5: remote telemetry on now also registers your gateway.

### A gateway on a network cable without a saved WiFi

The safeboot updater has no Ethernet driver, so the update goes in two passes. You need a laptop or phone with WiFi that has the files. Without such a device, update over USB with `flash_otgw`.

1. Unpack the flash zip on that laptop or phone. Keep the zip too.
2. On the cable, open `/update`, choose the flash zip and press **Update**. The gateway goes into safe mode.
3. Wait about half a minute. The gateway opens its own WiFi network, named after the gateway with `-safeboot` at the end (by default `OTGW2-safeboot`). Join it and open `http://192.168.4.1/`.
4. **First pass:** choose the `.ino.bin` file there (not the zip, not the littlefs or merged image) and press **Upload**. If you set an admin password, the page asks for it. The gateway restarts with the new firmware.
5. **Second pass:** back on your normal network, open `/update` on the gateway's cable address again, choose the same flash zip and press **Update**. Now the web files are installed.

**With a saved WiFi network that is in range** there is no `-safeboot` network: the updater joins your WiFi at another address. Look that address up in your router, open it and do the first pass there.

Do not remove the power while a file is being uploaded. We have not tried these steps on a gateway with a cable.

Do not flash the PIC over WiFi with OTmonitor.

## What is new in 2.0.0, grouped by theme

The complete list with every TASK number is in [CHANGELOG_2.0.0.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/docs/releases/CHANGELOG_2.0.0.md); the list below names what a user or tester notices, grouped by theme.

### Memory and extra memory (PSRAM)

- **About 5.8 kB more free internal memory than RC4:** 122.8 kB on the OTGW32 ten minutes after a start (117.2 kB with RC4 in a like run), and 77.3 kB against 71.5 kB on the Original OTGW in the speed runs (TASK-3755).
- The tables that are only needed for a connection measurement, and the diagnostics of test builds, take memory only while they are in use (TASK-3755).
- Smaller buffers for the log, telnet, wired sensors and SAT, and one shared text buffer: about 3 kB and 1.7 kB more free memory (TASK-3754, TASK-3767, TASK-3741, TASK-3742). The SAT day samples take half the space (TASK-3754).
- The Original OTGW keeps its graph history in the extra memory (PSRAM) of the S3 module; boards without PSRAM get a shorter history, and the reservation for it is freed (TASK-3769).
- On an OTGW32 the gateway no longer reserves memory for a PIC that this board does not have: about 10 kB more free (TASK-3688).
- Boards without PSRAM create the webhook and weather task only while one of the two is switched on: about 10 kB more free while both are off (measured on one OTGW32, 6 minutes after a start).
- Part of the code of the ESP32 framework now runs from flash, and flash chip drivers for chips no supported board has are left out: about 9 kB more internal memory. Modules with octal flash (for example ESP32-S3-WROOM-2) are not supported (TASK-3745, ADR-392).
- Bluetooth sensors, remote telemetry, the longer graph history and more room for open pages need PSRAM. The LOLIN S3 Mini has it, the OTGW32 does not (see "Which gateway can run it").
- **Not in 2.0.0:** two changes for more free memory that were in beta.1042 and beta.1043 (FreeRTOS code from flash, TASK-3905; malloc and free from flash, TASK-3906). They made the gateway slower and were taken out again in beta.1044. ADR-424 and ADR-426 are Deprecated.

### Web interface

- **A new web interface** for phone and computer: Home, Monitor with values and the live log, Settings with help text at every setting, a graph that keeps its history, and the File Explorer as the recovery page. The classic web interface is gone.
- **English, Dutch, German and Greek**, and Italian: since RC5 the page also opens in Italian by itself when your browser is set to Italian. The browser then fetches the Italian texts from GitHub at every visit; without internet the page stays English. A language you choose is kept (TASK-3912).
- **Works behind a reverse proxy**, including a Home Assistant sidebar panel (ingress) (TASK-1377.5).
- **The live link shows "Connecting"** while the page connects or comes back on screen, and no longer "Disconnected"; it does not count a connection issue for that (TASK-3914, GitHub #746).
- **The connection map on OT-Direct (OTGW32) no longer shows the boiler as connected when only the thermostat talks** (TASK-3915, GitHub #747).
- **Original OTGW: the page with the PIC settings is up to date again while a program is connected to port 25238,** such as OTmonitor or the `opentherm_gw` integration of Home Assistant. Opening the page reads the settings on request, at most once per 5 minutes (TASK-3908, GitHub #715).
- The room temperature and the outside temperature no longer jump to 0.0 when a boiler confirms a message with an empty value (TASK-3880). Boiler fault names are corrected in all languages (TASK-3880).
- File Explorer asks before it clears the WiFi network, restarts the gateway or deletes a file; flashing a PIC asks in a dialog that names the file, the version on the PIC, the version in the file and the risk (TASK-3840).
- The Settings and SAT Settings pages say "The settings could not be loaded." with a **Try again** button when loading failed (TASK-3823).
- Settings is one page of collapsible groups; Monitor remembers its tab (TASK-1312). A graph in a background tab keeps collecting values, about every 45 seconds.
- A separate Credits page and About cards, with a link to CONTRIBUTORS.md (TASK-3272, TASK-2948); an Open-Meteo credit on the Home and SAT Outside tiles (TASK-3249).
- Advanced > Debug says whether the gateway has a WiFi network stored, also on a cable, without naming it (TASK-3791).
- Keyboard and screen reader improvements and a layout for small screens; focus returns to the switch you used after remote telemetry, location and BLE choices (several fixes from community reports).

### SAT (Smart Autotune Thermostat)

- **SAT is built in and off by default.** It sets the boiler flow temperature from the weather and the room temperature (a weather-compensated heating curve with a PID controller), with presets, zones, a simulation mode, and its own status over MQTT and REST. It began as [SAT for Home Assistant](https://github.com/Alexwijn/SAT) by Alex Wijn (see [SAT](#sat)). It works without Home Assistant and stays off until you switch it on.
- **OTGW32 with a thermostat that never asks for the flow temperature: SAT keeps control.** The gateway asks the boiler itself, about every 30 seconds, in the place of a question that the thermostat repeats; the thermostat gets the boiler's last answer, less than 30 seconds old (TASK-3779).
- **When the thermostat leaves no room for that question, the SAT page says so** (TASK-3779).
- **New experimental setting "After a heating stop (experimental)"** in the group "Burner cycling (PWM)": it decides how SAT goes on after a stop. "Continue in PWM" is the default and works as before; "Start in continuous" is the other choice (TASK-3738).
- **No more false warning that the boiler does not follow SAT's setpoint** when SAT changes the setpoint often and the boiler confirms each one (TASK-3911, GitHub #751). Found and recorded by @dafik.
- **Frost protection** works also with a thermostat connected and with SAT on: at 6 °C or colder the gateway or SAT asks the boiler for heat (30 °C) until the room is 7 °C, unless the thermostat asks for heat itself or the boiler reports a fault. It needs a room temperature; there is no setting to switch it off. Home and the SAT page say when frost protection is on, and the SAT page also says when there is no room temperature for it. New REST fields: `frost_guard_state`, `frost_guard_room_temp` and `frost_guard_room_temp_source` (TASK-3772, TASK-3780). The frost protection message on the SAT page is easier to read (TASK-3910).
- **"Push setpoint" and "Follow thermostat":** when the thermostat is disconnected and comes back, SAT sends its target once more; with both on, switching SAT on takes over the thermostat's setpoint (TASK-3777, TASK-3900).
- **The heating curve self-tune** evaluates every clean hour on a 12-counted-hour window, and waits after a target change of 0.5 °C or more until the room has settled (TASK-1525, TASK-3575). The day's room temperature errors survive a filesystem update (TASK-3898).
- **SAT saves its learned PID state at most once per 15 minutes** and only when something changed, and also on a restart from the web page (TASK-3872).
- **SAT warns when its control setpoint does not reach the boiler** (TASK-3601, GitHub #709).
- Home Assistant discovers SAT power, energy and gas estimate sensors for the Energy dashboard (TASK-1276, TASK-1123).

### OpenTherm, Original OTGW and OTGW32

- **OpenTherm Gateway OTGW32 (OT-Direct):** the ESP32-S3 talks OpenTherm itself, without a PIC, in gateway or master mode, with a W5500 Ethernet connection and failover to WiFi. It has the same web interface, SAT, MQTT, Home Assistant and REST API; port 25238 for OTmonitor is imitated by the firmware and off by default (see [Which gateway can run it](#which-gateway-can-run-it)).
- **`GET /api/v2/otgw/overrides` has two new fields, `boot_id` and `control_revision`.** `boot_id` is a new random number at every start; `control_revision` goes up when the gateway accepts a `TT=`, `TC=` or `GW=` command, changes mode, sees the PIC restart, or when the thermostat ends the setpoint (TASK-3852, TASK-3627, GitHub #737, PR #750). Made by @MrBambix.
- **OTGW32 without a thermostat** sends about one OpenTherm message per second (was up to 10); `MI=` has a new default of 1000 ms (see "Breaking changes").
- OTGW32: stored values stay in force when you change the gateway mode and after `GW=R`; `CL=` and `C2=` switch cooling and the second heating circuit on; the ventilation settings reach the ventilation unit in the gateway's own message; `SW=` is kept when the boiler answers Unknown-DataID; the gateway no longer asks for the solar storage status by itself; a typing error in `UI=`, `KI=`, `CR=`, `CM=`, `AA=`, `DA=` or `TP=` is refused; "Set stored response" sets a response modifier as typed; `OT=` also replaces an outside temperature the thermostat sends itself (TASK-3733, TASK-3877, TASK-3878, TASK-3886, and related entries).
- OTGW32 on a cable: a wrong frame length can no longer stop reception; `/api/v2/device/info` shows chip resets, link and traffic data (`eth_*`) for diagnosis. On a cable without a saved WiFi the update goes in two passes (see "Coming from RC4 or an earlier 2.0.0 beta").
- Original OTGW: a write into a full PIC command queue takes the place of an unsent read instead of being dropped (TASK-1555); a command that the PIC never confirms is reported on MQTT and in Home Assistant (`otgw-firmware/command_dropped`, `command_retry_exceeded`, `cmd_dropped`) (TASK-1439); telnet and `/api/v2/device/info` show why and when WiFi dropped (TASK-1446, TASK-1444).
- **Dropped commands, MQTT retries and stale values:** MQTT values that could not be sent are sent again soon; a refused MQTT message is no longer counted as sent (see "Known issues"); the gateway keeps 4 KB free for its answers and closes the connection when a save does not fit (TASK-3859, TASK-3705).
- Cumulative hot water total for the Home Assistant Energy dashboard; the hot water flow rate unit reads `L/min`; all 80+ OpenTherm message IDs are decoded in the live log and value tables (TASK-1123 and related).

### Installation, updates and recovery

- **ESP32-S3 only, one flash zip for both boards.** The USB flash tool `flash_otgw.bat` (Windows) and `flash_otgw.sh` (Linux, macOS) installs the firmware and the web files in one go.
- **The safeboot layout:** a small recovery updater sits next to the firmware. If an update fails, or new firmware crashes right after its start, the gateway returns to the updater and stays reachable. A whole-number update over WiFi takes the release zip on `/update` and runs firmware and web files in one action (TASK-1283). The update page offers "Repair web files" when the web files do not match the firmware.
- **New flash layout since beta.522 (breaking):** the firmware slot grows from 2240 KB to 2368 KB and the filesystem shrinks from 768 KB to 640 KB. Every unit set up before beta.522 needs one USB flash with `--migrate` once (TASK-1283 and the beta.522 notes).
- **DIYLESS protection:** on board mode DIYLESS the gateway does not restart itself and refuses an update from the web page (see "DIYLESS boards").
- A network cable update without a stored WiFi network works in two passes (see "Coming from RC4 or an earlier 2.0.0 beta").
- `flash_esp.py --download` can flash a 2.x release again and says what it writes before it writes.
- The firmware image is 97.8 % of the firmware slot on beta.1044 (app image 2371664 B); static RAM 198576 B, 5784 B lower than RC4.

### Remote telemetry, registration and diagnostics

- **Remote telemetry is optional and off unless you say yes.** It sends a diagnostic recording of your gateway to a server of the firmware maker, so problems that only show up in real homes can be found. It is only available on boards with extra memory (PSRAM); a board without PSRAM uses the capture tool. See "Remote telemetry and your data" below for what is sent and removed, and how long it is kept.
- **Since RC5, remote telemetry on also means that your gateway is registered, without a question, also if you turned the registration off before.** To stop it, turn off remote telemetry in Settings > System, and check there that gateway registration is off too (TASK-3913, ADR-429). See "Breaking changes".
- A registration report that does not reach the server is tried again with growing waits while the page is open (TASK-3870).
- Remote telemetry sends why a gateway restarted itself; a slow or hanging upload no longer loses records (a record leaves the buffer only when the server confirms it), the wait after a failed upload is at most 10 minutes, and a catch-up burst reuses one TLS connection (TASK-3901, TASK-3890, TASK-3893, TASK-3895, TASK-3615).
- **Crash log and capture tools:** a crash log with core-dump details after a panic, and capture tools (`capture-mqtt-debug.bat`, `capture-mqtt-debug.sh`, `capture-mqtt-debug-macos.sh`, `otgw_capture.py`) in the flash zip and on the release page, for boards with and without PSRAM.
- Diagnostic fields in `/api/v2/device/info` and telnet for WiFi outages, memory, Ethernet and uploads (`hd_web_cut`, `hd_mqtt_drops`, `eth_chip_resets`, `eth_traffic_log`, and others).

### Manual and documentation

- The manual in English and Dutch covers the two hardware configurations, SAT, OTGW32, WiFi updates and the recovery paths; API and MQTT reference pages, the C4 architecture documents, `BREAKING_CHANGES.md` and the guides (`REVERSE_PROXY_AND_HA_INGRESS.md`, `WIFI_FIRMWARE_UPDATE.md`, `BUILD.md`, `worktrees.md`) are on the repository.
- Chapters 11 and 12 describe the OTGW32 hardware and the differences between an Original OTGW with PIC and an OTGW32 (TASK-3115); the manual has a table of the socket holes with their GPIO numbers on the Wemos and on the S3 module (TASK-1662).
- **Corrected in the manual (TASK-3916):** the gateway keeps the last outside temperature you send with `OT=` (MQTT/REST), and SAT can go on using it. Clearing works with `OT=-`, a value from 64 up to 128 (use `OT=99`) or a value above 255; a value above 128 up to 255 does not clear it. SAT can still use the old value for up to an hour after that.
- The boards are called Original OTGW and OTGW32 in the manual, README and release notes.

### Home Assistant and your own programs

- **Home Assistant MQTT auto-discovery** for OpenTherm values, SAT, sensors and diagnostics. Summary mode (`PS=1`) fields were renamed (see "Breaking changes"); the pump control and remote water filling topics changed meaning and one changed its name (TASK-3885, TASK-3879).
- **REST API v2** with consistent JSON and HTTP status codes: a wrong value now gives status 400 instead of being guessed, a decimal needs a point (`20.5`, not `20,5`), and when an answer does not fit in memory a read gets status 503 and an action status 500 (see "Breaking changes").
- **`POST /api/v2/settings` and SAT settings** persist in a single save; a save that fails to load says so instead of resetting every setting.
- New REST fields and topics are documented in the API and MQTT reference pages and listed in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/docs/BREAKING_CHANGES.md).

## SAT

SAT (Smart Autotune Thermostat) works out how warm the water in your heating should be, from the outside temperature and the room temperature, and asks the boiler for that. It works without Home Assistant.

- **SAT is opt-in and off by default.** It stays off until you switch it on. With SAT off, your thermostat and boiler stay in charge, as in 1.x. The frost protection can then be an exception.
- **With SAT on, the gateway refuses heating commands from outside**, over MQTT, REST and port 25238: `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=`. Hot water (`HW=`, `SW=`, `BW=`, `MW=`) stays free. So SAT in the gateway and SAT in Home Assistant cannot work together.
- **Watch your flow temperature during the first days.** Read the SAT part of "Known issues" before you switch it on.

## Breaking changes

The full list, with what to do for each item, is in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/docs/BREAKING_CHANGES.md). The most important, compared with 1.x:

- **ESP32-S3 only.** First install over USB. **Pin numbers differ** after a module swap.
- **Home Assistant makes new entities**, also when you restore your 1.x `settings.ini` (see "Coming from 1.x").
- **Default hostname is `OTGW2`** for new installs and after a settings reset.
- **The classic web interface is gone.** The File Explorer is the recovery page.
- **New flash layout since beta.522:** one USB migration per unit set up before beta.522 (see "Installation, updates and recovery").
- **MQTT topic names:** 37 on/off values have new names; choose Settings > MQTT, "Legacy OT topic layout" to keep the 1.x names (a new install keeps the new names).
- **Remote telemetry on now means registered** (TASK-3913, ADR-429): also a gateway whose owner turned registration off before is registered the next time its page opens, and again after each update; while remote telemetry is on you cannot turn the registration off. To stop it, turn off remote telemetry.
- **While SAT is on, the gateway refuses the commands named under "SAT"**, and a message holds one command; a message with more than one is refused as a whole (TASK-3781).
- **Frost protection can start the heating in a house with a thermostat or with SAT on**: at 6 °C or colder it asks the boiler for heat (30 °C) until the room is 7 °C. There is no setting to switch it off (TASK-3772, TASK-3780).
- **A room temperature that you send over MQTT or REST is valid for 5 minutes; it was 6 hours.** Let your sensor repeat its value, for example every minute, also when it did not change. A sensor that sends only on a change loses its place while the room is steady. Do not send the value retained.
- **OTGW32 without a thermostat:** `MI=` has a new default of 1000 ms (a stored 100 becomes 1000 once); `HW=A` switches hot water off (send `HW=1` to keep it on); `TT=`, `TC=`, `BS=` and `TP=` can stay without an answer when the queue to the boiler is full.
- **OTGW32 with a ventilation unit: the ventilation settings now reach the ventilation unit in the gateway's own message.** Check them before you update (TASK-3877). With a solar storage unit the gateway no longer asks for its status by itself.
- **Summary mode (`PS=1`):** `MaxCapacityMinModLevel_value_hb` and `_lb` are now `MaxCapacityMinModLevel_hb_u8` and `_lb_u8` (TASK-3879).
- **MQTT and Home Assistant:** `supports_pump_control` now says `ON` when the boiler allows it; `supports_remote_reset` is now `supports_remote_water_filling` and also turned around. An automation must be swapped or renamed (TASK-3885).
- **Bluetooth sensors without a choice:** if you never chose a sensor, the gateway does not search after a restart. Press **Rescan** on the Sensors page and choose your sensor (TASK-3691).
- **SAT settings:** `sensor_max_age` is 300 by default (was 21600); the solar surplus has its own `pv_surplus_max_age`; new status field `external_temp_expired`; `outside_temperature.valid` becomes false when the weather value is an hour old.
- **Your own scripts:** wrong values now give status 400 (`5.7`, `55 C`, `20,5`); a decimal needs a point; `UI=`, `KI=`, `CR=`, `CM=`, `AA=`, `DA=` and `TP=` give an error for a text on the OTGW32; `RR=` gives an error for a text or a number above 255; a stored response over REST (`action=sr`) is always read as hexadecimal; the new fields `boot_id` and `control_revision` in `GET /api/v2/otgw/overrides` (TASK-3852).
- **Original OTGW, your own programs on port 25238:** when somebody opens the PIC settings page or asks for `GET /api/v2/pic/settings`, your program can see up to 15 answers that start with `PR:` and that it did not ask for, at most once per 5 minutes. When the PIC has a return temperature sensor, the gateway can after that also ask `PR=D` and `PR=E` every 60 seconds (TASK-3908).
- **Licence changed from MIT to GNU GPLv3.**

Did you run a 2.0.0 beta before beta.732? Read the beta.732 notes: the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once.

## Remote telemetry and your data

Remote telemetry sends a diagnostic recording from your gateway to a server of the firmware maker, so we can see real systems and not only our test bench. Nothing is sent until you say yes. It is only available on boards with extra memory (PSRAM). Without PSRAM there is no card and nothing is sent; use the capture tool there.

- **Where you choose:** under **Settings > System**. When you switch remote telemetry on, the gateway is registered by your browser the next time you open the page and again after each update (since RC5, TASK-3913); while remote telemetry is on you cannot switch the registration off separately. Switching remote telemetry off stops both.
- **What is sent:** OpenTherm messages between thermostat and boiler (also the room temperature), the decisions of SAT, firmware error and debug lines, and gateway events such as setting changes, MQTT and REST traffic, commands to the boiler and weather and sensor readings. This shows when your heating runs, and so roughly when someone is home. Settings are sent as numbers and on/off values; text values only as "set" or "empty". A location is rounded to about 11 km.
- **What is removed:** passwords and tokens, your WiFi name, the gateway's MAC address and host name, IP and e-mail addresses, sensor serial numbers and the MQTT and NTP server details are masked or removed. This is pattern matching and not perfect: an unusual host name, a one- or two-letter MQTT user name, a name you gave to a Bluetooth sensor or a command over port 25238 can remain.
- **Not anonymous:** your gateway is known by an ID that cannot be traced back to its MAC address. Every gateway makes this ID at its first start. The ID, the rounded location and your heating times can together point to one household.
- **Where it goes:** a server of the firmware maker (a NAS at the maker's home), over an encrypted connection through Cloudflare's network, which can technically see it in transit.
- **How long:** recordings are deleted from the server after 30 days; a maintenance copy can hold them for up to 37 days. The record of your gateway stays until you ask us to delete it, or 24 months after the last report.
- **Delete your data:** first turn off remote telemetry (and the registration) in Settings > System, then send the gateway ID (Settings > System) to the maintainer in a private message on Discord. We delete all data under that ID within 7 days. Switching telemetry off does not delete what was already sent.
- **Port 25238:** commands typed there, and the gateway's answers to them, can be in the recording.

## DIYLESS boards

On board mode DIYLESS a software restart can leave the gateway unresponsive until you remove the power. While it is unresponsive the boiler no longer gets commands from the gateway and can heat by its own rules. The cause is not solved (GitHub #738). This build does not restart by itself on this board and refuses a restart or update from the web page.

To update, to this version and later:

1. Download `settings.ini` from the file explorer.
2. Run `flash_otgw` from the flash zip over USB and choose **1, Update**. On a board that already runs beta.522 or later, do not use `--migrate`: the tool then says that updates now work over WiFi, and that is not true for this board.
3. Unplug the USB cable and remove the power for 10 seconds. Without this step the gateway can stay silent after the flash.
4. Put `settings.ini` back, or choose DIYLESS again under Settings, and save. Until the board choice is back, the protection is off.
5. Wait 10 seconds, then remove the power for 10 seconds again. Now the choice counts.

A crash, a watchdog reset or the reset button can still leave the board hanging; remove the power for 10 seconds. The restart at the end of a USB flash is done by the flash tool, not by the gateway. The DIYLESS board choice exists since beta.651. If your LOLIN S3 Mini still runs beta.504 or older, run `flash_otgw --migrate --no-backup` over USB once. The WiFi login is kept, all settings go back to their defaults. Then follow steps 3 to 5: remove the power, choose DIYLESS under Settings, and remove the power again. We have not tested this protection on a real DIYLESS board.

## Known issues, most serious first

The list below is from the RC5 notes (v2.0.0-beta.1044), the final release candidate; it applies to 2.0.0 unless a fix is made in the release build.

- **With the web page open, a request can be refused for lack of memory.** The page asks again, but it can still miss an answer. When memory stays short, the values on Monitor > Values can stand still for about 6 seconds. The gateway did not restart in our tests with RC2, and not in 15 minutes with RC4 or RC5 (ref: TASK-3710, TASK-3788).
- **Now and then a request gets no answer for some seconds, and a new try works.** We repaired one cause, a port that your computer uses again within 2 minutes. The repair works only when your computer numbers its connections upwards. Windows and Linux did in our test. A Mac, a phone, a tablet and several devices behind one proxy were not tested. There can be other causes (ref: TASK-3812).
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Requests then fail and parts of the page can stay empty. The page now asks again and no longer takes half an answer for a complete one, but the memory is still tight (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for a while and then come back.** In older betas this took 1 to 4 minutes. With test build beta.783 we saw it once on a second OTGW32, for 47 seconds, in 1 of 8 restarts. With RC3 we started one OTGW32 ten times with the same heavy page load, and the longest silence was 1.2 seconds; test build beta.723 was silent for 135 seconds in its one start. That does not prove that it is gone: the cause is not found, and we did not repeat the test with RC4 or RC5 (ref: TASK-3704).
- **When all memory is used up, the gateway can still restart.** Boards without extra memory get there sooner. Two ways in which this could happen are repaired: a new web connection with no memory left (in RC3) and the live log (in RC4). We cannot promise that no other way exists. In an earlier test, in which we kept almost all memory in use on purpose, a gateway with the repair for the live log restarted in 2 of 15 tries. The cause is not known. With test build beta.1029 we did it again, 21 times on each of two gateways, and there was no restart (ref: TASK-3235, TASK-3231).
- **After the memory was almost all used up, the gateway can be silent for some minutes and then come back.** In a test on one OTGW32 we took away most of the memory on purpose, with a heavy web load. The gateway did not restart. Its log connection (telnet) then stayed silent for about 1.5 to 2 minutes after we gave the memory back: in 4 of 5 runs with beta.861 and in 2 of 5 runs with beta.855. With test build beta.1029 we kept almost all memory in use for a minute, 21 times on each gateway. An Original OTGW with extra memory lost WiFi in 20 of those runs, and an OTGW32 in 6. Both came back by themselves, within 4.2 minutes after we gave the memory back. Nothing in this build is meant to repair it. The cause is not found (ref: TASK-3704, TASK-3918).
- **A gateway that runs out of memory again and again restarts each time.** The limit of three restarts in a row starts again after an hour of normal work. Do you see the restart reason "Ethernet: app starved, no progress" or "WiFi: app starved, no progress" more than once? Then please send us a capture. The restart on a cable was only checked in computer tests (ref: TASK-3838, TASK-2038).
- **After a longer WiFi outage the gateway can still come back late.** While its own WiFi network is open, it tries yours only once every 5 minutes. On one OTGW32 with beta.895 it answered again about 5 minutes after a block of 12 minutes was gone. Since RC4 the gateway no longer breaks off a connection that is almost there, and sees a connection that came back by itself. We did not repeat the test with the router (ref: TASK-3881, TASK-3902).
- **Boards without extra memory: the free memory can become very low for a short time.** We saw this on one OTGW32, on beta.641 and again on beta.823, there during a test with small web requests. The gateway did not restart. The cause is not found.
- **Home Assistant can still show ventilation or solar entities that you do not have,** without a value from the boiler. They appear when the thermostat asks for them. The false OFF values are gone since RC4 (ref: TASK-3879).
- **OTGW32: a thermostat that is connected later is followed now, but we tested that on a computer only.** If the gateway stays in master mode with a thermostat connected, check the wiring and the power of the thermostat, and check that "Enable slave (thermostat) passthrough" is on. If it was off, switch it on and restart the gateway. If that does not help, restart the gateway with the thermostat connected.
- **OTGW32 on a cable: the gateway dropping off the network completely has been seen.** We could not repeat it. The reset of the network chip and the restart for a cable without an address may help, but we do not know that (ref: TASK-3740).
- **OTGW32 on a network cable: after the cable comes back without an address, the gateway can be out of reach for about 3 minutes,** because its own WiFi network opens only after the restart. A router that needs longer than 2 minutes to start can cause one needless restart. The heating control stops for about half a minute during a restart. We calculated these times from the code (ref: TASK-3832).
- **OTGW32 on a network cable: all network services can stop at the same moment,** the web page, MQTT and telnet, and the gateway does not come back by itself. There were reports of this on older betas. The cause is not known. RC3 repaired some causes that we found in the code, but we cannot say that this problem is gone (ref: TASK-3628).
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known (ref: TASK-3325, TASK-3515).
- **A gateway can stop during its start and then restart by itself.** We saw this twice. The cause is not known and there is no repair yet. If it happens to you, please send a capture (ref: TASK-3142).
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards" (ref: TASK-3650, GitHub #738).
- **OTGW32 on a network cable, without a saved WiFi network: the WiFi setup page closes when the cable has been good for 30 seconds, also when you are using it.** The gateway's own web page can then stay away for up to 2 minutes. Finish the setup with the cable unplugged. We found this in the code and in computer tests; nobody has seen it on a gateway (ref: TASK-3485).
- **OTGW32 with a network chip: after two crashes in a row the network cable stays off until you switch the power off and on.** Every crash within two minutes after a start counts, whatever its cause. A restart or an update does not switch the cable on again. A gateway without a saved WiFi network can then be reached only over its own WiFi setup network. The telnet log says `Ethernet is off` when that happens.
- **OTGW32 on a network cable: an update over USB with `--migrate --host` can be refused by the flash tool.** It then compares the address of the cable with that of the chip, and these are not the same. Nothing is written. We read this in the code and did not try it. From beta.522 or later, use the update on the web page instead. On a cable that takes two passes, see "A gateway on a network cable without a saved WiFi".
- **Windows: `flash_otgw.bat` can say "Flash complete" while the flash failed.** This can happen when esptool, the program that writes the firmware, itself crashes. After a flash, always check that the gateway shows the new version. If it does not, flash again (ref: TASK-3789).
- **Original OTGW: the flow temperature that SAT asks does not always reach the boiler.** The gateway can only pass it on when the thermostat sends its own setpoint. With one user the thermostat stops sending it for long periods, and the boiler then very likely keeps the last value it received, which can be too high or too low. SAT shows a warning when this happens; the repair is not built. Watch your flow temperature when you start to use SAT (ref: TASK-3601, GitHub #709).
- **Original OTGW: SAT cannot keep control of the boiler with some thermostats.** SAT needs the flow temperature of the boiler. When the thermostat never asks for it and leaves the gateway no room to ask, SAT gives the boiler back to the thermostat, normally within about 6 minutes after a start. The SAT page then says why. We read this in the code (ref: TASK-3779).
- **OTGW32: SAT with a thermostat that never asks the flow temperature is repaired, but not tried with a real thermostat and boiler.** On the bench the gateway itself played the thermostat and the boiler. A thermostat that asks nothing that the gateway can replace still leaves no room; the SAT page then says so (ref: TASK-3779).
- **OTGW32: after a room temperature from `otgw32/room_temp` has ended, the boiler may go on with the last value.** OpenTherm has no message to take a value back. We did not check what boilers do (ref: TASK-3771).
- **OTGW32 without a thermostat and without SAT: the Home page can keep showing an old room temperature.** A room temperature that you send over MQTT ends 5 minutes after the last message. The Home page then keeps showing the last value until you reload the page or open Monitor > Values. The graph and Monitor > Values do show that the value has ended. We read this in the code; it was not measured with a real sensor.
- **Frost protection needs a room temperature of at most 5 minutes old** to start: from the chosen Bluetooth sensor, over MQTT or REST, or from the thermostat. The average of Home Assistant areas does not count. When the temperature falls away while it is heating, it goes on until 6 hours after the last reading. It cannot help when the boiler has a fault. We did not test it with a thermostat that asks for heat at the same moment (ref: TASK-3772).
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **When memory is short, a new entity can stay away from Home Assistant for about a day.** After five refused tries the gateway gives up announcing it until the daily round. A restart of the gateway announces it again. We read this in the code (ref: TASK-3705).
- **A request for the settings can fail when a setting changes at that moment.** The gateway then breaks the answer off on purpose, so that you do not read wrong settings. The settings page asks again by itself, so you should normally notice nothing there. Your own script gets a broken connection and has to ask again (ref: TASK-3698).
- **Did you type a decimal comma in an older beta? Check those settings.** Before beta.813 a value such as `0,69` was not stored as typed, without a message. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. The update does not correct a value that was stored wrong before (ref: TASK-3733).
- **Your own scripts: `POST /api/v2/sat/markers` still reads `5,5` as 5.** Use a decimal point there. The same goes for `POST /api/v2/sat/sim/event`, which only works while the SAT simulation is on (ref: TASK-3811).
- **Temperatures and the location over MQTT: use a decimal point; a value with a comma is ignored.** This goes for a room, outside or target temperature for SAT, for a latitude or longitude, and on the OTGW32 for `room_temp` and `room_setpoint`. The old value stays (ref: TASK-3811).
- **A filesystem update on RC2, beta.855 or older that was cut off: do not install this build at once.** Upload the firmware of the version it had first, see "Coming from RC4 or an earlier 2.0.0 beta". Otherwise the gateway can start with default settings. We read this in the code.
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The small updater program does not use the fixed address; it asks your router for one. The page then says "The updater did not answer at this address within a minute". Nothing has been written at that moment. Choose one: go back (remove the power and connect it again; the old firmware starts), or finish the update (look up the gateway's new address in your router, open it, upload the `.ino.bin` file from the unpacked zip on the "OTGW safeboot" page, then open `/update` on the fixed address and choose the zip again), or update over USB. Do not remove the power while a file is being uploaded.
- **With a hostname longer than 23 characters, the updater's own WiFi network is expected not to appear.** You need that network when you update a gateway that has no saved WiFi or cannot reach it. We have not tested this. What to do: before you update, make the hostname 23 characters or shorter. The default name `OTGW2` is fine.
- **OTGW32: a thermostat that sends nothing for more than 30 seconds** shows as disconnected in gateway and monitor mode, until its next message. We have not tried this with a real thermostat (ref: TASK-3732).
- **OTGW32: "OT bus offline" can appear and disappear many times an hour.** Two testers saw this in master mode. The gateway reports it after one missed answer of the boiler. The entity in Home Assistant can then go off and on (ref: TASK-3734).
- **OTGW32: when the WiFi was lost, the time between two messages to the boiler was once slightly too long.** In a test of 11 minutes without WiFi with beta.823 it was 1.193 seconds once; the OpenTherm specification allows 1.15 seconds. The cause is not known, and this build has no repair for it. The gateway kept talking to a simulated boiler and did not restart.
- **OTGW32: the display can show the normal pages again while the WiFi setup page is still open.** The setup network still works. We read this in the code (ref: TASK-3728).
- **A saved setting may not be stored.** On a test OTGW32 1 of 71 saves in the SAT settings was not kept, about a minute after an update. The page showed the new value, the gateway kept the old one. We could not repeat it and do not know the cause. RC3 repaired one way in which a change could get lost, but we do not know if that was the cause here. After you save something important, load the page again and check.
- **The first setup can show that it is done while a setting was not saved,** and some screens wait without a message when the gateway does not answer. After the setup, load the page again and check your settings. We read this in the code (ref: TASK-3796).
- **With the keyboard only: at most steps of the first setup the focus still jumps to the top of the page.** We measured this in a browser with a simulated gateway (ref: TASK-3830).
- **The rule "location before remote telemetry" is in the web page only.** A program that uses the API can still switch remote telemetry on without a location (ref: TASK-3342).
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **Boards without extra memory: switching the weather fetch or a webhook on later can fail** when the free memory is too broken up. The gateway tries again every minute. If it still does not work, restart the gateway. `/api/v2/device/info` shows it as `webhook_task_failed` (ref: TASK-3690).
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash. `/api/v2/device/info` then shows "USB reset (host)" as the last reset.
- **The built-in update from the web page can stop halfway.** If it does, upload the flash zip on `/update`, or flash over USB (ref: TASK-3469, TASK-3470).
- **While Bluetooth is searching, WiFi can lose packets** and an update of the web files can fail. RC2 and older search from every start on a board with extra memory. Since RC3 the gateway searches only when you chose a sensor or pressed **Rescan**. Before an update: switch BLE off, restart the gateway, then update, and switch BLE on again after it. The restart is needed: switching BLE off does not stop a search that already runs (ref: TASK-3126).
- **With remote telemetry on**, the answer to a command sent over port 25238 can be part of the recording (ref: TASK-3210).
- **With remote telemetry on, some sensor numbers can still be in a recording:** the number of a Bluetooth sensor that is no longer in your settings, when it is written without colons and has only digits, and a name of only digits that you give to a Bluetooth sensor yourself. Remote telemetry is off by default, and you can switch it off at any time (ref: TASK-3793, TASK-3827).
- **With remote telemetry on, a recording can have gaps.** On an Original OTGW with extra memory and a test load that is heavier than normal, 5 pieces were lost in about 3 minutes in which the server could not be reached, and a backlog did not get smaller. The gateway itself went on working.
- **Shortly after you fetch a newer PIC firmware file, the question before the flash can still show the old file version.** Reload the page first to see the right version. We read this in the code (ref: TASK-3840).

- **Boards without extra memory: a slow reader of the live log (WebSocket) can take the free memory very low.** The send path has no bound on a WebSocket with Nagle off. Seen on an OTGW32 without PSRAM: the lowest free memory fell to 140 B and MQTT refused about 25 packets until the live log connection closed (ref: TASK-2954).
- **Boards without extra memory: a stalled live-log reader together with a browser page and REST polling at the cap can take the lowest free memory below 2 KB.** One answer of `sat/status` was 503 in that state (ref: TASK-3024).
- **After a long hold on the soft AP tools on an Original OTGW with extra memory, REST can answer 503 for several minutes while the largest free block stays at 7668 B.** We measured 97 of 100 REST lines as 503 after a hold of about a minute, and nothing was written or restarted (ref: TASK-3299.3).
- **Boards without extra memory: MQTT can be out of service for minutes after a page load near a start, while there is enough free memory in total.** The fix looks at the total free memory and the size of the packet; the bench proof of a good boot and a field signal on a public beta are still to be quoted (ref: TASK-3703).
- **A value that MQTT refused can take up to about 11 minutes in Home Assistant.** The gateway now sends a refused value again soon; the field signal on a public beta is still to be quoted (ref: TASK-3705).
- **Remote telemetry removes text with pattern matching, not with a whitelist.** The debug text stream and the answer to a command over port 25238 can still hold free text, such as a personal name. ADR-312 accepts this residual risk for now; the whitelist is a follow-up (ref: TASK-3280, ADR-312).
- **With remote telemetry off, the gateway sends nothing.** Remote telemetry is off by default; see "Remote telemetry and your data".

Smaller points and the full test list are in the [notes of RC5](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1044).

## What was tested, and what not

**With the release candidate (v2.0.0-beta.1044, the code of 2.0.0 unless a fix is needed):**

- Bench PASS on both units for beta.1044+4526820. Original OTGW with S3 module (extra memory): update from RC4 with the settings kept, registration, TASK-3738, TASK-3779, TASK-3908, PR #750, 10 minutes of uploads and a flash under load. OTGW32 without extra memory: update over WiFi, function tests including TASK-3738, TASK-3779, TASK-3912, TASK-3914, TASK-3915, TASK-3911, PR #750 and the TASK-3755 restgate, 314 of 314 uploads of 60 kB, updates under load.
- Soak PASS on both: 15.8 minutes on the Original OTGW (96 of 96 samples, no restart, MQTT connected) and 15 minutes on the OTGW32 (30 of 30 samples, no restart, MQTT connected in all 904 samples).
- Full test round on a computer: 1001 of 1001 test files good (999 green in the round; 2 red at first passed on a rerun: the web onboarding test 9 of 9, and a release-asset test 21 pass and 1 skipped), plus three extra tests and five contract tests; host 35 of 35.
- Speed compared with RC4 on both units: no measurement more than 20 % slower. Original OTGW: `device_info` median -1.9 %, p95 -2.7 %. OTGW32: `device_info` p50 90.0 ms in both runs against 91.7 and 91.3 ms, p95 127.3 and 133.5 ms against 114.7 and 130.3 ms.
- The full test list is in the [notes of RC5](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1044).

**With the 2.0.0 release build (build ledger 2.0.0, verified before the publication):**

- The 2.0.0 release binary ran 75 minutes on both bench units, the Original OTGW with an S3 module and the OTGW32, with MQTT connected and without a restart; the verdict and the lowest free memory are in the build ledger 2.0.0 and in `soak-verdict.txt`.
- Field proof: remote telemetry of the tester units on v2.0.0-beta.1044 over 24 hours per unit (TASK-3482 row F1, build ledger 2.0.0). Read on 2026-12-29: unit B met all criteria over 23.99 h (lowest largest free block 69620 B, zero REST 503, no restart, one session, uptime monotonic 65 to 86420 s); unit A was clean on memory and REST 503 over its 23.97 h window (lowest largest free block 69620 B) but had one power-on restart at 17:59:22Z (boot 78, crash log empty), so it did not meet the no-restart criterion. Under the agreed Option B (one tester unit or bench .63 24 h) the row is met by unit B. The field proof was measured on RC5 (v2.0.0-beta.1044); compared with RC5 the 2.0.0 release build differs by a text correction only.
- First installation from 1.x over USB with `flash_otgw` and update from RC4 to the 2.0.0 release file: both done on the bench units, the update with the settings kept; the result is in the build ledger 2.0.0.

**Not tested:**

- A real boiler, thermostat or heat pump on our test bench. We use a simulated boiler and recorded messages.
- Everything with a network cable or a W5500 chip: we have no gateway with a cable. That includes the two-pass update steps.
- An S3 module with 8 MB of extra memory, and the DIYLESS protection on a real DIYLESS board.
- The move from 1.x with a real Home Assistant.
- The Dutch, German, Italian and Greek texts were not all read by a native speaker.

## How to report

Open a [GitHub issue](https://github.com/rvdbreemen/OTGW-firmware/issues) or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder. On a board with extra memory remote telemetry is the preferred way; it stays off until you say yes. On a board without extra memory there is no telemetry option and the capture tool is the way.

**Report your SAT results.** If you run SAT, tell us the type of your boiler and thermostat, the SAT settings you use (preset, curve and control mode) and whether the flow temperature follows what SAT asks. The manual has the list under "Reporting SAT field results" in chapter 5.

## Credits and thank you

2.0.0 was made with the help of many people. Thank you to these testers and contributors, and to everyone else who helped.

- **SAT:** Sergeant D (George Ntellas) designed the SAT algorithm and tested it for a long time; SAT began as [SAT for Home Assistant](https://github.com/Alexwijn/SAT) by Alex Wijn (Alexwijn).
- **The OpenTherm Gateway:** Schelte Bron designed the OpenTherm Gateway and its PIC firmware, wrote the OTGWSerial library and gave access to the PIC upgrade routines.
- **Code and documentation:** Crash-Evans (capture tools for macOS and Linux, tests on DIYLESS), André Brait (the page on small screens, faster web files, names in Home Assistant, and a lot of testing), justink0k (the unit of the hot water flow), MrBambix (the design of following an override, and PR #750 with `boot_id` and `control_revision`), and dafik (found and recorded the false SAT setpoint warning, GitHub #751).
- **Testing, recordings and documentation:** gruijter, maarten_41762, tjfs, and everyone in [CONTRIBUTORS.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/CONTRIBUTORS.md).
- **The hardware and libraries:** Nodo Shop, and the authors of the libraries in the firmware (see [CONTRIBUTORS.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/CONTRIBUTORS.md)).

Everyone who helped over the years is in [CONTRIBUTORS.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/CONTRIBUTORS.md).
