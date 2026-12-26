# OTGW-firmware v2.0.0

**Draft: version 2.0.0 has not been released yet.**

<!-- DRAFT, not released. Every << ... >> is open and must be filled or removed before publishing. Comments like this one do not render. -->

2.0.0 is the first stable release of the 2.x line. It runs on the ESP32-S3 only.

**Read before you update:** "Which gateway can run it", "How to update" and "Known issues". If your 1.x gateway does what you need, you can stay on 1.x.

## Which gateway can run it

Two hardware configurations are supported. Both use the same flash zip (`esp32-combo`).

- **Original OTGW with an ESP32-S3 module** (a LOLIN S3 Mini in the module socket). You replace the Wemos D1 mini. The PIC stays and still talks OpenTherm.
- **OpenTherm Gateway OTGW32**, which talks OpenTherm itself, without a PIC. The OTGW32 is a new device that still has to prove itself in the field; hardware versions 1.0 and 1.1 are very similar.

The ESP8266 (Wemos D1 mini, NodeMCU) is not supported by 2.x and stays on 1.x. Going back to 1.x means putting the Wemos back.

## Before you connect anything (OTGW32)

**Hardware limit of the OTGW32: 3.3 V only.** The DI pad (GPIO 5, the S0 default) and the 1-wire pad (GPIO 4) are 3.3 V inputs and are not 5 V tolerant. Do not connect an S0 meter or sensor that drives them to 5 V or 12 V.

The web interface, the REST API and the WebSocket use plain HTTP on your local network; there is no HTTPS. Do not expose the gateway to the internet.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. With SAT off, the gateway leaves your thermostat and boiler in charge, as in 1.x. While SAT is on, the gateway refuses outside control commands (`CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`) from MQTT, REST and port 25238, so SAT in the firmware and a SAT integration in Home Assistant cannot run together.

## How to update

Save your settings first: download `settings.ini` from the file explorer, or save the output of `GET /api/v2/settings`.

- **From 1.x:** fit the new module, then flash over USB with `flash_otgw` (Windows `flash_otgw.bat`, Linux and macOS `./flash_otgw.sh`). Settings do not carry over by themselves.
- **From a 2.0.0 beta (beta.522 or later):** open `/update`, give it the flash zip and press **Update**. Your settings are kept.
- **From a 2.0.0 beta older than beta.522:** one USB step first, `flash_otgw --migrate --host <ip>`.
- **A USB flash that writes the filesystem resets every setting**, unless you save `settings.ini` first and use the `--migrate` step of the flash tool.
- **DIYLESS shield on a LOLIN S3 Mini:** update over USB, not over the web. See "DIYLESS boards".
- **Wired connection:** the updater program has no cable driver. Read "Updating" under "Known issues" before you press Update.

Do not flash the PIC over WiFi with OTmonitor.

## What is new compared with 1.x

- A new web interface, in English, Dutch, German and Greek. Italian is available too; your browser downloads that language from the internet, so without internet the page stays in English.
- Updates over WiFi with one file, through a small separate updater. If an upload fails or new firmware crashes right after the start, the gateway goes back to the updater and stays reachable.
- Support for the OTGW32 next to the Original OTGW with an ESP32-S3 module.
- A graph with history, a crash log, and capture tools for reporting problems.
- SAT, off by default.
- Bluetooth temperature sensors, only on boards with extra memory (PSRAM). A new sensor appears only after you press **Rescan** on the Sensors page. Choose it before the next restart: without a chosen sensor the search ends at that restart, and Home Assistant counts 0 Bluetooth sensors.
- Remote telemetry, off until you say yes (only on boards with extra memory, PSRAM).
- The licence changed from MIT to GNU GPLv3.

- On a board without extra memory, about 10 kB more memory is free while the webhook and the weather fetch are both off (measured on one OTGW32, 6 minutes after a start).
- On a DIYLESS board the gateway no longer restarts by software and takes no update over WiFi. See "DIYLESS boards".

## DIYLESS boards

On board mode DIYLESS a software restart can leave the gateway unresponsive until you remove the power. While it is unresponsive the boiler no longer gets commands from the gateway and can heat by its own rules. The cause is not solved (GitHub #738). This build does not restart by itself on this board and refuses a restart or update from the web page.

To update, to this version and later:

1. Download `settings.ini` from the file explorer.
2. Run `flash_otgw` from the flash zip over USB and choose **1, Update**. On a board that already runs beta.522 or later, do not use `--migrate`: the tool then says that updates now work over WiFi, and that is not true for this board.
3. Unplug the USB cable and remove the power for 10 seconds. Without this step the gateway can stay silent after the flash.
4. Put `settings.ini` back, or choose DIYLESS again under Settings, and save. Until the board choice is back, the protection is off.
5. Wait 10 seconds, then remove the power for 10 seconds again. Now the choice counts.

A crash, a watchdog reset or the reset button can still leave the board hanging; remove the power for 10 seconds. The restart at the end of a USB flash is done by the flash tool, not by the gateway. The DIYLESS board choice exists since beta.651. If your LOLIN S3 Mini still runs beta.504 or older, run `flash_otgw --migrate --no-backup` over USB once. The WiFi login is kept, all settings go back to their defaults. Then follow steps 3 to 5: remove the power, choose DIYLESS under Settings, and remove the power again. We have not tested this protection on a real DIYLESS board.

## Breaking changes compared with 1.x

- **ESP32-S3 only.**
- **First install over USB.**
- **Pin numbers differ.** Set the Dallas, S0 and output pins again after you restore a 1.x `settings.ini`.
- **Home Assistant makes new entities, also when you restore your 1.x `settings.ini`.** The old ones stay until you delete the device in Home Assistant. A restored `settings.ini` does keep your MQTT topics. Not tried with a real Home Assistant.
- **Default hostname is `OTGW2`** for new installs and after a settings reset. A saved hostname is kept.
- **The classic web interface is gone.** The file explorer is the recovery page. Some of its functions have no replacement, among them resizable table columns, log persistence across page reloads and the WiFi network scan in the page.
- **Port 25238 is off by default**, as in 1.x. Switch it on if you use OTmonitor or the Home Assistant `opentherm_gw` integration.

The full list, with what to do for each item, is in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/docs/BREAKING_CHANGES.md). Did you run a 2.0.0 beta older than beta.732? Read the beta.732 notes: the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once.

## Remote telemetry (optional, off unless you say yes)

<!-- OPEN, stable blocker: ADR-312 condition 3 requires the whitelist for the debug text (TASK-3280, TASK-3280.2) before the first stable 2.x. Shipping without it needs the maintainer's explicit decision; the "What is removed" line below describes pattern matching as it is now. -->

Remote telemetry sends a diagnostic recording from your gateway to a server of the firmware maker, so we can see real systems and not only our test bench. Nothing is sent until you say yes. It is experimental and only for boards with extra memory (PSRAM). Without PSRAM there is no card, no header chip and nothing is sent.

- **Where you choose:** a dialog asks once, and "No" there is final. You can switch it on or off under **Settings > System > Remote telemetry**. If you switch it off there, you may be asked once more after a new release.
- **What is sent:** OpenTherm messages between thermostat and boiler (also the room temperature), the decisions of SAT, firmware error and debug lines, and gateway events such as setting changes, MQTT and REST traffic, commands to the boiler and weather and sensor readings. This shows when your heating runs, and so roughly when someone is home. Settings are sent as numbers and on/off values; text values only as "set" or "empty". A location is rounded to about 11 km.
- **What is removed:** passwords and tokens, your WiFi name, the gateway's MAC address and host name, IP and e-mail addresses, sensor serial numbers and the MQTT and NTP server details are masked or removed. This is pattern matching and not perfect: an unusual host name or a one- or two-letter MQTT user name can remain.
- **Not anonymous:** your gateway is known by an ID that cannot be traced back to its MAC address. The ID, the rounded location and your heating times can together point to one household.
- **Where it goes:** a server of the firmware maker (a NAS at the maker's home), over an encrypted connection through Cloudflare's network, which can technically see it in transit.
- **How long:** recordings are deleted from the server after 30 days; a maintenance copy can hold them for up to 37 days. The record of your gateway (ID, firmware version, board, last login) stays until you ask us to delete it.
- **Delete your data:** first turn off remote telemetry and the gateway registration, then send the gateway ID (Settings > System) to the maintainer in a private message on Discord. We delete all data under that ID within 7 days. Switching telemetry off does not delete what was already sent.
- **Port 25238:** commands typed there, and the gateway's answers to them, can be in the recording.

## Known issues

### Network

- **Boards without extra memory: after you load the web page the gateway can be unreachable for 1 to 4 minutes and then come back**, mostly shortly after a start. MQTT messages can also be refused then. Keep to one or two web pages open; four at once is out of scope on these boards. The cause of the outage is not found.
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. It is not shown that it always comes back by itself: one tester had to remove the power. The cause is not known.
- **OTGW32 on a cable: the gateway can drop off the network completely** until the power is removed. One tester saw this; we could not repeat it.
- **OTGW32 on a cable: pulling and putting back the network cable can crash and restart the gateway.** Seen by one tester after the network had already stopped. A repair is not in this release.
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **With a fixed WiFi address, the gateway can get another address after the network cable is pulled.** Look up the new address in your router, or restart the gateway.
- **OTGW32: when the gateway opened its own WiFi network and then takes over on a cable,** the display and the settings page can keep showing the old state, and the clock may not be set.
- **OTGW32: the settings page does not show a working Ethernet link.** It can still show the WiFi access point state and no wired address.
- **A gateway with a hostname longer than 14 characters may not show its setup WiFi network** after its WiFi settings are cleared. Choose a short name before you clear them.
- **With Bluetooth scanning on, WiFi can lose packets.** An update of the web files that breaks off can leave the gateway without its web page until an upload succeeds. Switch BLE off **and restart** before you update; switching it off alone does not stop the scan.

### Updating

- **The built-in update from the web page can stop halfway**, for example at the switch to the small updater program. Remove the power and connect it again, then upload the flash zip on `/update`, or save `settings.ini` and update over USB. Do not remove the power while a file is being uploaded.
- **On a network cable without a stored WiFi network, every update from the web page needs a device with WiFi (your laptop or phone).** The small updater program has no cable driver. Unzip the flash zip first. Press **Update**, wait about a minute, connect to the WiFi network whose name ends in `-safeboot`, open `http://192.168.4.1/` (see also the [WiFi update guide](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0/docs/guides/WIFI_FIRMWARE_UPDATE.md), "When something goes wrong") and upload only the `.ino.bin` file there. The first page reporting that the updater did not answer is expected. Then go back to your own network, open `/update` again and give it the zip again; now only the web files are installed. If you have not uploaded anything yet, removing the power brings the old firmware back.
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The updater program asks your router for an address; this also holds for a unit on a cable that has a WiFi network stored. Nothing has been written at that moment. Remove the power to go back to the old firmware, or look up the new address in your router, open the page "OTGW safeboot", upload the `.ino.bin` file from the unpacked zip and then give `/update` the zip again. Or save `settings.ini` and update over USB.
- **Update from GitHub on a board with extra memory can stop with new firmware and old web files.** Seen once. The update page then cannot send the web files. Save `settings.ini` and update over USB; this way out was not tested in that state.
- **The first upload after the switch to the updater can get an empty answer.** Try again.
- **On a board without extra memory, an update of the web files at low memory can lose** the restart counter and log, the names of your Dallas sensors, your heating curve markers and the SAT self-tune history. Your settings are kept. Save those first if you need them.
- **The USB flash tool keeps the WiFi login but resets your settings by default.** Save `settings.ini` first. `flash_esp.py` from the repository (not in the zip) does not warn and can also lose the WiFi login.
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash.

### Setup

- **The first-time setup wizard asks for a location only while none is set.** A step that is always shown, and asking before remote telemetry is switched on, are not in this release.

### Low memory

- **A page such as OT Support can stay empty or incomplete, and the graph history or device information can answer "busy".** Wait a moment and load it again.
- **On a board without extra memory, very low memory during page loads can crash and restart the gateway.**
- **On a board without extra memory, switching the weather fetch or a webhook on later can fail.** The gateway tries again every minute; if it still does not work, restart it.
- **When MQTT refuses a message, the gateway can treat it as sent.** A value in Home Assistant can then stay old for up to about 11 minutes, and a new entity can be missing for about a day. A restart of the gateway sends them again.

### SAT

- **The temperature SAT asks for does not always reach the boiler.** This needs a gateway with a PIC and a thermostat that stops sending its own setpoint message for a while. The boiler then keeps the last value it got: it can stay too hot, or give almost no heat. Seen on beta.218 and beta.574. A warning was added; the repair is not built. Watch your flow temperature when you start to use SAT.
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.

## What was tested, and on what

- << Release build: minutes, unit (Original OTGW with S3 module, and OTGW32), result of the run >>
- The last public beta, 2.0.0-beta.750, ran 60 minutes on one Original OTGW with an S3 module and one web page open: no restart, no crash. One request in the first minute was answered "busy".
- On an OTGW32 without extra memory, 2.0.0-beta.750 ran 60 minutes with a web page open: no restart, no crash, no failed page request.
- SAT after a boiler fault, after a lost connection and with a heat pump was tested on our test gateways with recorded or simulated data. The hybrid, solar gain and the frost guard fix were tested only on a computer.
- << How long the release build has run at users; expected at most a few hours >>
- Not tested: a run longer than 60 minutes on the test bench, SAT on a real boiler or heat pump with this build, the DIYLESS protection on a real DIYLESS board, and the OTGW32 start on a network cable.

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never post your `settings.ini`. The capture tools are in the flash zip and are separate downloads on the release page. On a board with extra memory you can also switch on remote telemetry; it stays off until you say yes.

Thank you to everyone who tested the alphas and betas, to gruijter and maarten_41762 for the detailed feedback and the field captures, to tjfs for the OLED, OT-Direct, override, pump symbol, pressure, home dial and update page reports and the captures, to Crash-Evans for pull request #699 and the macOS capture runs, to André Brait for the pull requests (#697 and #698 in beta.118), the code size analysis and the page-load report, and to Sergeant D for the SAT design decisions.
