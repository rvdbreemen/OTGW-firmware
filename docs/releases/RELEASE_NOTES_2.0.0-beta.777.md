# OTGW-firmware v2.0.0-beta.777

> **This is a beta, not the stable release.** It is a small step after beta.774. The SAT setup and the SAT settings now show and explain the power of your boiler, the SAT self-tune follows your own time zone, and three small faults on the web page are repaired. The known problems of the earlier betas are still there, listed below. This build ran for one hour on one OTGW Classic with an ESP32-S3 module: all 122 checks were answered and it did not restart. An earlier run of one hour on the same gateway had one check without an answer, and we do not know why. It did not run for an hour on an OTGW32; we only did short checks there. Nothing in this build was tested on a gateway with a network cable. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

**Do you use SAT and come from beta.767 or older? The energy counters and the gas estimate can rise faster, often several times.** Since beta.774 SAT also counts the heat of a boiler that burns at its lowest output. Your boiler does not use more because of this. The old totals are not reset, so you cannot compare the days before and after the update.

Two hardware configurations are supported, with one flash zip: the OTGW Classic with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now may not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This build changes one thing in how SAT works: the self-tune of the heating curve now uses your local time, see "What is new". The other SAT changes are on the web page.

## What we ask you to try

- **The web page on a phone or tablet:** lock the phone or switch to another app, come back after a minute: is the live link back at once? Tell us the phone and the browser.
- **SAT setup:** is the new step about the boiler power clear, and could you find the numbers of your boiler?
- **OTGW32:** does the connection diagram show your thermostat the way it really is connected? Tell us the mode your gateway runs in.
- Run it as your normal gateway for some days and tell us if it restarts, drops off the network or stops talking to the boiler.
- **OTGW32 on a network cable:** does the gateway stay reachable for days? Pull the cable and put it back: does it come back, on WiFi and then on the cable? If it went silent, wait at least 15 minutes before you remove the power, then save the page `/api/v2/device/info` and send us only the lines that start with `eth_`, by direct message.
- **OTGW32 or another board without extra memory:** load the web page a few times after a restart: is the gateway unreachable, and for how long?
- **SAT users:** look at the two boiler power rows in the SAT settings. Does the value in use fit the data sheet of your boiler? Tell us the boiler type, the values, and the source that the page shows.
- **SAT users:** watch whether the boiler flow temperature follows what SAT asks.
- **Updating:** tell us which way you updated and whether your settings were still there.

## What is new since beta.774

**SAT**

- **The SAT settings show which boiler power SAT uses.** You find "Boiler capacity" and "Boiler minimum power" in the SAT settings under "System", in the card "Boiler data". Below each one you see the value in use and where it comes from: your own setting, the boiler, a default or an estimate. The page warns you when the minimum is higher than the maximum. The minimum now also has a clear name, a unit and a help text; in beta.774 it was called "Boilerminpower". A capacity of exactly 24 kW counts as not filled in: if the boiler reports another maximum, SAT uses that one (ref: TASK-3730).
- **The SAT setup has a new step for the boiler power.** It asks for the highest and the lowest heat output in kW. You find them on the type plate or in the manual; use the heat output, not the gas input. If you do not know a value, tick "I don't know". SAT then uses what the boiler reports. If the boiler reports nothing, SAT uses 24 kW as the maximum and 20 % of the maximum as the minimum. These numbers are only used to count power and energy, not to control the heating (ref: TASK-3730).
- **You can type a decimal comma in these two fields.** `8,5` is stored as 8.5. In all other fields on the settings pages you still need a point, see "Known issues" (ref: TASK-3730).
- **The self-tune of the heating curve follows your time zone.** The self-tune looks at the night, the morning, the afternoon and the evening separately. Before, those parts followed UTC. In the Netherlands every part started 1 hour late in winter and 2 hours late in summer. Now they follow the time zone in your settings. The self-tune is on by default when you use SAT. Hours it had already counted keep their old part of the day, until 12 new hours have been counted. Check that your time zone is right (ref: TASK-3694).
- **The simulated outside temperature follows your time zone too.** You only notice this in SAT simulation without weather data (ref: TASK-3694).

**Web page**

- **The header stays at "checking…" until the gateway has answered.** In beta.774 it could say "1 connection issue" for a few seconds after you opened the page, although nothing was wrong (ref: TASK-3731).
- **OTGW32, Dutch page: a thermostat that does not have to be there is now called "niet verwacht"** in the connection diagram (ref: TASK-3732).
- **The icons in the legend of the connection diagram are round again** (ref: TASK-3732).

The other changes since beta.774 are in tests, tools and documents. You do not notice them.

Do you come from an older beta? Then also read [the notes of beta.774](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.774) (SAT power and energy, web page). From beta.750 or older, read [the notes of beta.767](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.767) as well (network cable, WiFi setup, update page).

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

Since beta.774: none. No setting or command changed.

- **From beta.767 or older:** the SAT energy counters and the gas estimate rise faster since beta.774. In the energy graphs of Home Assistant you cannot compare the days before and after the update. The gas sensors in m3/h do not change.
- **From a beta older than beta.732:** the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once. Read the beta.732 notes.
- **From 1.x:**
  - ESP32-S3 only; first install over USB.
  - Pin numbers differ: set the Dallas, S0 and output pins again after you restore a 1.x `settings.ini`.
  - The default MQTT unique id contains the MAC address, and the new module has another one. Restore your 1.x `settings.ini`, or copy the unique id, to keep your Home Assistant entities.
  - The default hostname is `OTGW2` for new installs and after a settings reset.
  - The classic web interface is gone; the file explorer is the recovery page.
  - Port 25238 is off by default, as in 1.x. Switch it on if you use OTmonitor or the Home Assistant `opentherm_gw` integration.

The full list is in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.777/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **With the web page open, a request can be refused for lack of memory.** In a test of beta.767 on an OTGW Classic S3 with an extra page open, two requests were refused; in a repeat without that extra page none. The page can miss an answer at that moment; the gateway did not restart. This build uses 8 bytes less fixed memory than beta.767; that test was not repeated.
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Pages then stay empty or incomplete, requests fail, and the gateway can drop off the network for minutes (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for 1 to 4 minutes and then come back.** The cause is not found (ref: TASK-3704).
- **OTGW32: connect the thermostat before you power the gateway.** A user reported on beta.750 that the communication does not start correctly when the thermostat is connected later. Without a thermostat at the start, the gateway chooses master mode by itself. If you connect a thermostat later, it stays in that mode and keeps sending its own messages next to those of the thermostat. This build does not change that. What to do: with the thermostat connected, remove the power of the gateway and connect it again. We expect that this helps when you did not choose master mode yourself; we have not tested it. You can also do it without removing the power: go to Settings > OT-Direct mode, press "Switch to gateway" and then "Save settings". If you chose master mode yourself, there is no such button: choose "Gateway" in the list and press "Save settings". The page can keep saying "Running now: Master" until you load it again, while gateway mode already runs. We tested these steps on a test gateway without a thermostat, not yet with a real one.
- **OTGW32 in master mode: keep the "Message interval" (`MI=`) at 795 or lower.** From 800 up the gateway only sends the status message. The boiler temperatures are then no longer read, and SAT stops after a minute. The default is 100, so this only concerns you if you changed it. We found this in a test on a computer with the real code and have not tried it on a gateway.
- **OTGW32 on a cable: one tester saw the gateway drop off the network completely** until the power was removed. We could not repeat it.
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known.
- **A gateway can stop during its start and then restart by itself.** We saw this twice, both times with the same tester. The cause is not known and there is no repair yet. If it happens to you, please send a capture (ref: TASK-3142).
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards".
- **"Reset Wireless" can crash the gateway.** You clear the saved WiFi with this button in the web page while the gateway runs on WiFi, and the page stops answering. We saw this once, in one try. The gateway restarted by itself, the WiFi was cleared and the setup network came up. What to do: wait a minute, then look for the setup network. If it does not appear, remove the power for a few seconds and connect it again. On a DIYLESS board we expect that it can stay unresponsive until you do that (ref: TASK-3759).
- **OTGW32 on a cable with no saved WiFi: when the cable is lost, the WiFi setup page does not open.** The gateway opens its own access point instead. To get the setup page, restart the gateway without the cable (ref: TASK-3485).
- **SAT: a lower temperature asked by SAT does not always reach the boiler.** One user saw the boiler stay at the old, higher value on an early beta. A warning was added; the repair is not built. Watch your flow temperature when you start to use SAT.
- **SAT may not start after it was switched off for a long time.** If SAT was off for 25 to 49 days and the gateway was not restarted in that time, SAT can be on in the settings but not control the boiler, in the worst case for weeks. We found this in a test on a computer with the real SAT code; nobody has reported it. What to do: restart the gateway after you switch SAT on, and check that SAT controls. On a DIYLESS board, remove the power for 10 seconds instead. The repair is not in this build (ref: TASK-3786).
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **The answer with the device information can be wrong once in a while.** One character is then sent twice, so the answer cannot be read, or one name in it is misspelled. The web page does not ask again by itself in this build: load it again. Your own script has to ask again too. We found this in our own tests on later test builds; the code of this build has the same fault (ref: TASK-3698).
- **Type decimals with a point, not a comma.** On the settings pages only "Boiler capacity" and "Boiler minimum power" accept a comma. A tester reported that a setting typed as `0,69` does not keep that value. You get no message, and the page can keep showing what you typed until you load it again. We expect that the gateway drops everything after the comma, or uses the lowest value it allows. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. What to do: type `0.69`, load the page again and check the value. Did you use a comma before, then check those settings now (ref: TASK-3733).
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The small updater program does not use the fixed address; it asks your router for one. The page then says "The updater did not answer at this address within a minute". Nothing has been written at that moment. Choose one:
  - Go back: remove the power and connect it again. The old firmware starts, on the fixed address.
  - Finish the update: look up the gateway's new address in your router and open it. You see a page named "OTGW safeboot". Unpack the flash zip and upload the `.ino.bin` file there, not the zip itself. The gateway then returns on its fixed address. Open `/update` there and choose the flash zip again; now only the web files are installed.
  - Update over USB.

  Do not remove the power while a file is being uploaded.
- **With a hostname longer than 23 characters, the updater's own WiFi network is expected not to appear.** You need that network when you update a gateway that has no saved WiFi or cannot reach it, for example with the cable steps above. We have not tested this. What to do: before you update, make the hostname 23 characters or shorter. The default name `OTGW2` is fine. Are you already waiting for that network, then remove the power and connect it again: the old firmware should start. Or update over USB (ref: TASK-3735).
- **OTGW32: a thermostat that sends nothing for more than 30 seconds** shows as disconnected in gateway and monitor mode, until its next message. We have not tried this with a real thermostat (ref: TASK-3732).
- **A saved setting may not be stored.** On a test OTGW32 1 of 71 saves in the SAT settings was not kept, about a minute after an update. The page showed the new value, the gateway kept the old one. We could not repeat it and do not know the cause. We do know one way in which a change can get lost, from a test in a browser: you change a field again while the page is still saving. Wait for "Settings saved" before you change it again. After you save something important, load the page again and check the value.
- **The rule "location before remote telemetry" is in the web page only.** A program that uses the API can still switch remote telemetry on without a location (ref: TASK-3342).
- **OTGW32: when the gateway opened its own WiFi network and then takes over on a cable,** the display and the settings page can keep showing the old state, and the clock may not be set.
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **Boards without extra memory: switching the weather fetch or a webhook on later can fail** when the free memory is too broken up. The gateway tries again every minute. If it still does not work, restart the gateway. `/api/v2/device/info` shows it as `webhook_task_failed`.
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash. `/api/v2/device/info` then shows "USB reset (host)" as the last reset.
- **The built-in update from the web page can stop halfway.** If it does, upload the flash zip on `/update`, or flash over USB.
- **With Bluetooth scanning on, WiFi can lose packets** and an update of the web files can fail. Switch BLE off, restart the gateway, and then update. The restart is needed: switching BLE off does not stop a scan that already runs (ref: TASK-3126).
- **With remote telemetry on**, the answer to a command sent over port 25238 can be part of the recording.

## What was tested, and what not

- **One hour on one OTGW Classic with an ESP32-S3 module and extra memory:** 122 of 122 checks were answered, MQTT stayed connected, and there was no restart or crash. SAT ran in simulation. An earlier run of one hour, on the same gateway with the same build, had one check without an answer out of 121. The gateway did not restart then either. We do not know the cause.
- **OTGW32: not tested for an hour.** On a test OTGW32 without extra memory we did short checks only. It did not restart during those checks.
- **SAT boiler power:** on the test OTGW32 a minimum of `8,5` was stored as 8.5 and shown as your own setting, and with 0 the estimate came back. On the Classic the setup step showed both fields, but we did not finish the setup there. No real boiler was used.
- **Time zone:** the self-tune was tested on a computer with the real SAT code and a simple model of the clock library, for winter, summer and both clock changes. On the two test gateways we checked the simulated outside temperature, which uses the same clock. We have not seen the self-tune itself work with the new times on a gateway yet.
- **Web page:** the header was checked on the Classic and the Dutch diagram on the OTGW32. All 398 browser tests on a computer passed.
- **Refused page requests:** during the page checks the gateways refused a few requests: six in two runs on the Classic with beta.776, a test build with the same web page, and one on the OTGW32 with this build. The one on the OTGW32 came from too many requests at the same time.
- **Not tested:** a run longer than one hour on the test bench, a gateway with a network cable, the two-pass update on a cable, the DIYLESS protection on a real DIYLESS board, the live link on a real phone, the connection diagram with a real thermostat, and SAT on a real boiler or heat pump with this build. The new Dutch, German, Italian and Greek texts were not read by a native speaker.
- This build has not run at any user before this release.

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
