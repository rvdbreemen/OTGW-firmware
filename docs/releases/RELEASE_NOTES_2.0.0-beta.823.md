# OTGW-firmware v2.0.0-beta.823

> **This is a beta, not the stable release.** It is a small step after beta.813. An OTGW32 now follows a thermostat that is connected or powered later, without a restart. An OTGW32 on a network cable without saved WiFi opens its WiFi setup page when the cable is lost. The firmware also uses less memory. The other known problems of the earlier betas are still there, listed below. This build ran for one hour on one OTGW Classic with an ESP32-S3 module: all 122 checks were answered and it did not restart. The hour on an OTGW32 was not repeated with this build; with beta.813 one of 119 checks got no answer there, and we do not know the cause. The new thermostat behaviour was tested on a computer only, not with a real thermostat, and nothing in this build was tested on a gateway with a network cable. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

**Do you use SAT and come from beta.767 or older? The energy counters and the gas estimate can rise faster, often several times.** Since beta.774 SAT also counts the heat of a boiler that burns at its lowest output. Your boiler does not use more because of this. The old totals are not reset, so you cannot compare the days before and after the update.

Two hardware configurations are supported, with one flash zip: the OTGW Classic with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now may not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This build repairs one thing in the first minute after a start on an OTGW32. How SAT controls the heating after that does not change. See "What is new".

## What we ask you to try

- **The web page on a phone or tablet:** lock the phone or switch to another app, come back after a minute: is the live link back at once? Tell us the phone and the browser.
- **OTGW32 with a thermostat:** start the gateway without the thermostat, wait a minute and then connect or power the thermostat. Does the page change to gateway mode, and does your thermostat work normally? Tell us the type of the thermostat.
- **SAT setup:** is the step about the boiler power clear, and could you find the numbers of your boiler?
- **OTGW32:** does the connection diagram show your thermostat the way it really is connected, also when you connect it later? Tell us the mode your gateway runs in.
- Run it as your normal gateway for some days and tell us if it restarts, drops off the network or stops talking to the boiler.
- **OTGW32 on a network cable:** does the gateway stay reachable for days? Pull the cable: does the gateway go on over WiFi, or does the WiFi setup page open when no WiFi is saved? Put the cable back: does it come back on the cable? This build can reset the network chip by itself; the lines `eth_chip_resets` and `eth_chip_resets_ok` on the page `/api/v2/device/info` count how often it tried and how often that worked. If it went silent, wait at least 15 minutes before you remove the power, then save the page `/api/v2/device/info` and send us only the lines that start with `eth_`, by direct message.
- **OTGW32 or another board without extra memory:** load the web page a few times after a restart: is the gateway unreachable, and for how long?
- **SAT users:** look at the two boiler power rows in the SAT settings. Does the value in use fit the data sheet of your boiler? Tell us the boiler type, the values, and the source that the page shows. If your boiler reports its power, the field is read-only and shows the value of the boiler. Please write down both values before the update, and tell us the values again about 10 minutes after it.
- **SAT users:** watch whether the boiler flow temperature follows what SAT asks.
- **Updating:** tell us which way you updated and whether your settings were still there.

## What is new since beta.813

**OpenTherm Gateway OTGW32: thermostat**

- **A thermostat that you connect or power later is now followed at its first message.** Before, a gateway that heard no thermostat in the first 5 seconds after its start kept sending its own messages to the boiler and answered the thermostat itself, until a restart. Now it changes to gateway mode by itself. Commands that you gave before stay in force. A room setpoint that you set with `TT=` or `TC=` is from then on passed to the thermostat and no longer written to the boiler (ref: TASK-1728).
- **Master mode is now only for a boiler without a thermostat,** also when you chose that mode yourself. If you choose master mode while a thermostat is connected, the choice is stored but does not start. See "Breaking changes" if you want master mode with a thermostat on the wires (ref: TASK-1728).
- **When the thermostat goes away, the gateway sends its own messages again after about 3 seconds,** also after a reset command (`GW=R`) or a change of mode at that moment. Before, it could then stay silent to the boiler (ref: TASK-1728).

**OpenTherm Gateway OTGW32: network cable without saved WiFi**

- **When the cable is lost, the WiFi setup page now opens after 5 to 10 seconds.** It closes when the cable is back and the gateway has an address on it. Before, the gateway opened its own access point after about a minute, without the setup page (ref: TASK-3485).
- **The restart that repairs a dead network chip now also works while the setup page is open.** The gateway restarts at most three times. It waits when a device is connected to the setup network, or was connected in the last 60 seconds (ref: TASK-3485).

**SAT**

- **OTGW32: the first minute without SAT commands no longer ends too early.** In beta.813 it could, when a thermostat talked first after the start and went away again within that minute. Now only messages of the gateway itself count (ref: TASK-3339).
- **The SAT figures over the last 4 hours use less memory.** The averages use at most the newest 240 cycles; the part of the time that the boiler burned still counts all of them. The number of cycles on MQTT (`sat/4h_cycles`) no longer starts again at 0 after 255 (ref: TASK-3741).

**Memory**

- **The firmware uses about 7 kB less fixed memory** than beta.813 (ref: TASK-3741).

One more change only concerns how we build a later stable version (ref: TASK-3698).

Do you come from an older beta? Then also read [the notes of beta.813](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.813) (boiler power, decimal comma, status codes for scripts). From beta.774 or older, also [the notes of beta.777](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.777) (SAT boiler power, time zone of the self-tune). From beta.767 or older, read [the notes of beta.774](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.774) as well (SAT power and energy, web page). From beta.750 or older, also [the notes of beta.767](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.767) (network cable, WiFi setup, update page).

## How to update

Save your settings first.

- **From a 2.0.0 beta (beta.522 or later):** open `/update`, give it the flash zip and press **Update**. Your settings are kept. Not on a DIYLESS board. On a network cable, read the next section first.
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

**With a saved WiFi network that is in range** there is no `-safeboot` network: the updater joins your WiFi at another address. Look that address up in your router, open it and do the first pass there.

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

Since beta.813:

- **OTGW32 in master mode with a thermostat on the wires:** the gateway now changes to gateway mode at the first message of the thermostat, also when you chose master mode yourself. To keep master mode, first switch off "Enable slave (thermostat) passthrough" and then choose master mode. The thermostat then gets no answer.

From an older version:

- **From beta.777 or older, your own scripts:** when an answer does not fit in memory, a read now gets status 503 and an action gets status 500, or the connection is closed. Before, both could get status 200 with half an answer. Ask again after a 503. After a 500 the action may already have been done, so check first.
- **From beta.777 or older, SAT boiler power:** a value that the boiler reports replaces your own "Boiler capacity" and "Boiler minimum power". You cannot change that value on the page while the boiler reports it.
- **From beta.777 or older, your own scripts:** `POST /api/v2/settings` and `POST /api/v2/sat/settings/<name>` now answer with status 400 when the value for a decimal setting is not a number. Before, `55abc` was accepted.
- **From beta.767 or older:** the SAT energy counters and the gas estimate rise faster since beta.774. In the energy graphs of Home Assistant you cannot compare the days before and after the update. The gas sensors in m3/h do not change.
- **From a beta older than beta.732:** the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once. Read the beta.732 notes.
- **From 1.x:**
  - ESP32-S3 only; first install over USB.
  - Pin numbers differ: set the Dallas, S0 and output pins again after you restore a 1.x `settings.ini`.
  - The default MQTT unique id contains the MAC address, and the new module has another one. Restore your 1.x `settings.ini`, or copy the unique id, to keep your Home Assistant entities.
  - The default hostname is `OTGW2` for new installs and after a settings reset.
  - The classic web interface is gone; the file explorer is the recovery page.
  - Port 25238 is off by default, as in 1.x. Switch it on if you use OTmonitor or the Home Assistant `opentherm_gw` integration.

The breaking changes since 1.x are in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.823/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **With the web page open, a request can be refused for lack of memory.** The page asks again, but it can still miss an answer. The gateway did not restart in our tests.
- **Now and then a request gets no answer for some seconds, and a new try works.** We know one cause. After a finished connection the gateway remembers the port that your computer used, for up to 2 minutes. If your computer uses that same port again in that time, the gateway does not answer. A new try normally uses another port and then works. We measured this on an OTGW32 and on an OTGW Classic with an ESP32-S3 module. It is not new in this build.
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Requests then fail and parts of the page can stay empty. The page now asks again and no longer takes half an answer for a complete one, but the memory is still tight (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for a while and then come back.** In older betas this took 1 to 4 minutes. With test build beta.783 we saw it once on a second OTGW32, for 47 seconds, in 1 of 8 restarts. With the later test builds beta.787 and beta.797 we did not see it again, but that does not prove that it is gone. The cause is not found (ref: TASK-3704).
- **OTGW32: a thermostat that is connected later is followed now, but we tested that on a computer only.** If the page keeps saying "Running now: Master" with a thermostat connected, load the page again, check the wiring and the power of the thermostat, and check that "Enable slave (thermostat) passthrough" is on. If it was off, switch it on and restart the gateway. If that does not help, restart the gateway with the thermostat connected and tell us (ref: TASK-1728).
- **OTGW32 in master mode: keep the "Message interval" (`MI=`) at 795 or lower.** From 800 up the gateway only sends the status message. The boiler temperatures are then no longer read, and SAT stops after a minute. The default is 100, so this only concerns you if you changed it. We found this in a test on a computer with the real code and have not tried it on a gateway.
- **OTGW32 on a cable: one tester saw the gateway drop off the network completely** until the power was removed. We could not repeat it. The new reset of the network chip may help, but we do not know that (ref: TASK-3740).
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known.
- **A gateway can stop during its start and then restart by itself.** We saw this twice, both times with the same tester. The cause is not known and there is no repair yet. If it happens to you, please send a capture (ref: TASK-3142).
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards".
- **OTGW32 on a network cable, without a saved WiFi network: a bad contact can open the WiFi setup page.** If the plug or cable makes bad contact, a break of 5 to 10 seconds opens the setup page, and the page closes again as soon as the cable is back. If you were using the setup page at that moment, the gateway's own web page can stay away for up to 2 minutes. Check the plug, or save a WiFi network. We found this in the code and in computer tests; nobody has seen it on a gateway (ref: TASK-3485).
- **OTGW32 on a network cable: an update over USB with `--migrate --host` can be refused by the flash tool.** It then compares the address of the cable with that of the chip, and these are not the same. Nothing is written. We read this in the code and did not try it. From beta.522 or later, use the update on the web page instead. On a cable that takes two passes, see "A gateway on a network cable with no saved WiFi". For a gateway on a cable with an older build we have no tested way yet: ask us first.
- **SAT: a lower temperature asked by SAT does not always reach the boiler.** One user saw the boiler stay at the old, higher value on an early beta. A warning was added; the repair is not built. Watch your flow temperature when you start to use SAT.
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **A request for the settings can fail when a setting changes at that moment.** The gateway then breaks the answer off on purpose, so that you do not read wrong settings. The settings page asks again by itself, so you should normally notice nothing there. Your own script gets a broken connection and has to ask again (ref: TASK-3698).
- **Did you type a decimal comma in an older beta? Check those settings.** Before beta.813 a value such as `0,69` was not stored as typed, without a message. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. The update does not correct a value that was stored wrong before (ref: TASK-3733).
- **Your own scripts: use a decimal point on the `/api/v2/sat/` routes.** Scripts that send a number as JSON to these routes must use a point, for example `{"value":"20.5"}`. A value with a comma is cut off at the comma, without an error. Values with a point are fine. A repair is being tested (ref: TASK-3733).
- **Temperatures and the location over MQTT: use a decimal point; with a comma the value is ignored or cut off.** A room, outside or target temperature for SAT is ignored, and so is a latitude or longitude. On the OTGW32 the commands `room_temp` and `room_setpoint` cut the value off, so `20,5` becomes 20. We read this in the code and did not test it (ref: TASK-3733).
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

- **One hour on one OTGW Classic with an ESP32-S3 module and extra memory, with the web page open:** 122 of 122 requests for the device information were answered, no restart, no crash, MQTT stayed connected and all 161 settings were unchanged. One of these answers took 2.0 seconds; we do not know why.
- **OTGW32 without extra memory: no test of one hour with this build.** With beta.813 that hour was not passed: one of 119 checks got no answer, without a restart. We do not know the cause yet.
- **The update from beta.813** kept all settings on both test gateways.
- **WiFi:** on the OTGW Classic the gateway was back on the saved WiFi 8 seconds after a restart, in 2 of 2 restarts, the same as with beta.813.
- **A thermostat that comes later:** tested on a computer with the real code, 37 of 37 tests good; with the code of beta.813 23 of them failed. Not tested with a real thermostat or a real boiler, because our test gateways have none.
- **OTGW32 without a thermostat:** it works as before. After a restart, after a reset command (`GW=R`, 3 times), after a change of mode, and after switching the thermostat side off and on, the gateway kept sending its own messages. The longest silence was 3.0 seconds, after `GW=R`.
- **The WiFi setup page after a lost cable, and the restart for a dead network chip:** tested on a computer only. None of our test gateways has the network chip.
- **The first minute of SAT:** the repair was tested on a computer. On a test OTGW32 without a thermostat SAT still stayed silent for 60.0 seconds, in 3 of 3 restarts.
- **Memory:** the fixed memory went from 240835 to 233563 bytes, measured in the firmware file. On a test OTGW32 about 7 kB more memory was free at rest than with beta.813, in 3 of 3 restarts.
- **Tested with beta.813 and not again with this build:** the decimal comma, the settings and SAT status answers, the device information and the boiler power. The numbers are in the notes of beta.813.
- **Not tested:** a run longer than one hour on the test bench, WiFi that goes away and comes back, a gateway with a network cable, the two-pass update on a cable, the DIYLESS protection on a real DIYLESS board, the live link on a real phone, the connection diagram with a real thermostat, and SAT on a real boiler or heat pump with this build. The Dutch, German, Italian and Greek texts were not read by a native speaker.
- We have no report from a user about this build yet.

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
