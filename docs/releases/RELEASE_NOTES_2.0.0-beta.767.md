# OTGW-firmware v2.0.0-beta.767

> **This is the first release candidate for 2.0.0. It is still a beta, not the stable release.** It has known problems, listed below. It ran for about 60 minutes on each of two test gateways without a restart or a crash; a long run has not been done. Nothing in this build was tested on a gateway with a network cable. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

Two hardware configurations are supported, with one flash zip: the OTGW Classic with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now may not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This build changes no SAT control rule since beta.750.

## What we ask you to try

- Run it as your normal gateway for some days and tell us if it restarts, drops off the network or stops talking to the boiler.
- **OTGW32 on a network cable:** does the gateway stay reachable for days? Pull the cable and put it back: does it come back, on WiFi and then on the cable? If it went silent, wait at least 15 minutes before you remove the power, then save the page `/api/v2/device/info` and send us only the lines that start with `eth_`, by direct message.
- **OTGW32 or another board without extra memory:** load the web page a few times after a restart: is the gateway unreachable, and for how long?
- **SAT users:** watch whether the boiler flow temperature follows what SAT asks.
- **Updating:** tell us which way you updated and whether your settings were still there.

## What is new since beta.750

**Network cable (OTGW32):**

- **A safety net for a cable that goes silent while the link stays up.** The gateway pings your router over the cable. After about 8 minutes without an answer and without other traffic it writes a record that survives a power cycle (`/api/v2/device/info`, fields starting with `eth_`), and switches to your saved WiFi until you plug the cable in again or restart it. Without saved WiFi, or when that WiFi cannot be reached, it restarts, at most three times without an hour of a working cable in between. The cause of the silence is not known, so this is not a repair. It works only after your router has answered a ping at least once since the start (ref: TASK-3628).
- **Fixed: the gateway could crash a while after the cable was pulled** (ref: TASK-3723).
- **Fixed: a possible crash right after the switch from WiFi to the cable** (ref: TASK-3718).
- **Without a working WiFi network the gateway now opens its own access point after every loss of the cable**, about a minute later. Before, it did so the first time only, and sometimes too early (ref: TASK-3724).
- **With a fixed WiFi address, that address is used again** after the switch from the cable back to WiFi (ref: TASK-3713).
- **MQTT `otgw-firmware/network/mode` now changes to `wifi`** after a switch from the cable to WiFi (ref: TASK-3724).
- **Fixed: a cable put in while the WiFi setup page was open** left the gateway's own open WiFi network on (ref: TASK-3725).

**WiFi setup, webhook and update page:**

- **"Exit" on the WiFi setup page no longer locks you out.** The setup page opens again (ref: TASK-3711).
- **The setup network now appears when the gateway name is longer than 14 characters.** The network name then starts with the first 14 characters (ref: TASK-3720).
- **A webhook message is no longer lost** when the network drops and comes back during the last send attempt (ref: TASK-3696).
- **The update page now says what you need on a cabled gateway without saved WiFi** (ref: TASK-3726).

The changes for the network cable were tested on a computer only. Where one of them was also run on a test gateway, it was without a cable.

## How to update

Save your settings first.

- **From a 2.0.0 beta (beta.522 or later):** open `/update`, give it the flash zip and press **Update**. Your settings are kept. Not on a DIYLESS board. On a cable without saved WiFi, read the next section first.
- **From beta.504 or older:** one USB step first, `flash_otgw --migrate --host <ip>`. DIYLESS boards: see "DIYLESS boards".
- **From 1.x:** fit a LOLIN S3 Mini in place of the Wemos, then flash over USB with `flash_otgw`.
- **Over USB with the flash tool, option 1 (Update),** the WiFi login is kept and all other settings are reset. Put your `settings.ini` back afterwards.

Do not flash the PIC over WiFi with OTmonitor.

## A gateway on a network cable with no saved WiFi

The safe-mode updater has no Ethernet driver, so the update goes in two passes. You need a laptop or phone with WiFi that has the files. Without such a device, update over USB with `flash_otgw`.

1. Unpack the flash zip on that laptop or phone. Keep the zip too.
2. On the cable, open `/update`, choose the flash zip and press **Update**. The gateway goes into safe mode.
3. Wait about half a minute. The gateway opens its own WiFi network, named after the gateway with `-safeboot` at the end (by default `OTGW2-safeboot`). Join it and open `http://192.168.4.1/`.
4. **First pass:** choose the `.ino.bin` file there (not the zip, not the littlefs or merged image) and press **Upload**. If you set an admin password, the page asks for it. The gateway restarts with the new firmware.
5. **Second pass:** back on your normal network, open `/update` on the gateway's cable address again, choose the same flash zip and press **Update**. Now the web files are installed.

Do not remove the power while a file is being uploaded. We have not tried these steps on a gateway with a cable.

## DIYLESS boards

On board mode DIYLESS a software restart can leave the gateway unresponsive until you remove the power. While it is unresponsive the boiler no longer gets commands from the gateway and can heat by its own rules. The cause is not solved (GitHub #738). This build does not restart by itself on this board and refuses a restart or update from the web page.

To update, to this version and later:

1. Download `settings.ini` from the file explorer.
2. Run `flash_otgw` from the flash zip over USB and choose **1, Update**. On a board that already runs beta.522 or later, do not use `--migrate`: the tool then says that updates now work over WiFi, and that is not true for this board.
3. Unplug the USB cable and remove the power for 10 seconds. Without this step the gateway can stay silent after the flash.
4. Put `settings.ini` back, or choose DIYLESS again under Settings, and save. Until the board choice is back, the protection is off.
5. Wait 10 seconds, then remove the power for 10 seconds again. Now the choice counts.

A crash, a watchdog reset or the reset button can still leave the board hanging; remove the power for 10 seconds. The restart at the end of a USB flash is done by the flash tool, not by the gateway. The DIYLESS board choice exists since beta.651. If your LOLIN S3 Mini still runs beta.504 or older, run `flash_otgw --migrate --no-backup` over USB once. The WiFi login is kept, all settings go back to their defaults. Then follow steps 3 to 5: remove the power, choose DIYLESS under Settings, and remove the power again. We have not tested this protection on a real DIYLESS board.

## Breaking changes

- **From a beta older than beta.732:** the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once. Read the beta.732 notes.
- **From 1.x:**
  - ESP32-S3 only; first install over USB.
  - Pin numbers differ: set the Dallas, S0 and output pins again after you restore a 1.x `settings.ini`.
  - The default MQTT unique id contains the MAC address, and the new module has another one. Restore your 1.x `settings.ini`, or copy the unique id, to keep your Home Assistant entities.
  - The default hostname is `OTGW2` for new installs and after a settings reset.
  - The classic web interface is gone; the file explorer is the recovery page.
  - Port 25238 is off by default, as in 1.x. Switch it on if you use OTmonitor or the Home Assistant `opentherm_gw` integration.

The full list is in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.767/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **With the web page open, a request can be refused for lack of memory.** In a test on an OTGW Classic S3 with an extra page open, this build refused two requests and beta.750 refused one. In a repeat without that extra page neither refused any. The page can miss an answer at that moment; the gateway did not restart. This build uses 528 bytes more fixed memory than beta.750.
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Pages then stay empty or incomplete, requests fail, and the gateway can drop off the network for minutes (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for 1 to 4 minutes and then come back.** The cause is not found (ref: TASK-3704).
- **OTGW32: connect the thermostat before you power the gateway.** A user reported on beta.750 that the communication does not start correctly when the thermostat is connected later: the gateway keeps sending its own messages next to those of the thermostat. This build does not change that. What to do: with the thermostat connected, remove the power of the gateway and connect it again. We expect that this helps; we have not tested it.
- **OTGW32 on a cable: one tester saw the gateway drop off the network completely** until the power was removed. We could not repeat it.
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known.
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards".
- **"Reset Wireless" can crash the gateway.** You clear the saved WiFi with this button in the web page while the gateway runs on WiFi, and the page stops answering. We saw this once, in one try. The gateway restarted by itself, the WiFi was cleared and the setup network came up. What to do: wait a minute, then look for the setup network. If it does not appear, remove the power for a few seconds and connect it again. On a DIYLESS board we expect that it can stay unresponsive until you do that (ref: TASK-3759).
- **OTGW32 on a cable with no saved WiFi: when the cable is lost, the WiFi setup page does not open.** The gateway opens its own access point instead. To get the setup page, restart the gateway without the cable (ref: TASK-3485).
- **SAT: a lower temperature asked by SAT does not always reach the boiler.** One user saw the boiler stay at the old, higher value on an early beta. A warning was added; the repair is not built. Watch your flow temperature when you start to use SAT.
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **Type decimals with a point, not a comma.** A tester reported that a setting typed as `0,69` does not keep that value. You get no message, and the page can keep showing what you typed until you load it again. We expect that the gateway drops everything after the comma, or uses the lowest value it allows. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. What to do: type `0.69`, load the page again and check the value. Did you use a comma before, then check those settings now (ref: TASK-3733).
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The small updater program does not use the fixed address; it asks your router for one. The page then says "The updater did not answer at this address within a minute". Nothing has been written at that moment. Choose one:
  - Go back: remove the power and connect it again. The old firmware starts, on the fixed address.
  - Finish the update: look up the gateway's new address in your router and open it. You see a page named "OTGW safeboot". Unpack the flash zip and upload the `.ino.bin` file there, not the zip itself. The gateway then returns on its fixed address. Open `/update` there and choose the flash zip again; now only the web files are installed.
  - Update over USB.

  Do not remove the power while a file is being uploaded.
- **With a hostname longer than 23 characters, the updater's own WiFi network is expected not to appear.** You need that network when you update a gateway that has no saved WiFi or cannot reach it, for example with the cable steps above. We have not tested this. What to do: before you update, make the hostname 23 characters or shorter. The default name `OTGW2` is fine. Are you already waiting for that network, then remove the power and connect it again: the old firmware should start. Or update over USB (ref: TASK-3735).
- **OTGW32: when the gateway opened its own WiFi network and then takes over on a cable,** the display and the settings page can keep showing the old state, and the clock may not be set.
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **Boards without extra memory: switching the weather fetch or a webhook on later can fail** when the free memory is too broken up. The gateway tries again every minute. If it still does not work, restart the gateway. `/api/v2/device/info` shows it as `webhook_task_failed`.
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash. `/api/v2/device/info` then shows "USB reset (host)" as the last reset.
- **The built-in update from the web page can stop halfway.** If it does, upload the flash zip on `/update`, or flash over USB.
- **With Bluetooth scanning on, WiFi can lose packets** and an update of the web files can fail. Switch BLE off while you update.
- **With remote telemetry on**, the answer to a command sent over port 25238 can be part of the recording.

## What was tested, and what not

- **This build** ran about 60 minutes on one OTGW Classic S3 and on one OTGW32 without extra memory: no restart, no crash, MQTT stayed connected, no request refused for low memory during that hour. In a separate test with an extra web page open two requests were refused, see Known issues. On the OTGW32 only the firmware was new, the web files were still those of beta.750, and one health request got no answer (cause unknown).
- **Not verified:** nothing in this build was tested on a gateway with a network cable. The recovery of a silent cable was tested on a computer only. We make no promise that it ends a hang.
- This build has not run at any user before this release.
- **Not tested:** a run longer than 60 minutes on the test bench, the DIYLESS protection on a real DIYLESS board, the two-pass update on a cable, SAT on a real boiler or heat pump with this build, and how the memory behaves over many hours.

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
