# OTGW-firmware v2.0.0-beta.813

> **This is a beta, not the stable release.** It is a step after beta.777. SAT now uses the power that your boiler reports itself. When you switch SAT on after weeks off, it controls again. An answer that does not fit in the memory of the gateway is no longer shown as if it were complete, clearing the saved WiFi should no longer crash the gateway, the answer with the device information is repaired, and an OTGW32 can reset its network chip without a restart. The other known problems of the earlier betas are still there, listed below. This build ran for one hour on one OTGW Classic with an ESP32-S3 module: all 122 checks were answered and it did not restart. On an OTGW32 one of 119 checks got no answer in the same test. The gateway did not restart, and we do not know the cause, so we do not count that hour as passed. Nothing in this build was tested on a gateway with a network cable. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

**Do you use SAT and come from beta.767 or older? The energy counters and the gas estimate can rise faster, often several times.** Since beta.774 SAT also counts the heat of a boiler that burns at its lowest output. Your boiler does not use more because of this. The old totals are not reset, so you cannot compare the days before and after the update.

Two hardware configurations are supported, with one flash zip: the OTGW Classic with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now may not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This build changes when SAT may send its first command after a start on an OTGW32 without a thermostat, and it repairs SAT after a long time off. The new boiler power values are only used to count power, energy and gas, not to control the heating. See "What is new".

## What we ask you to try

- **The web page on a phone or tablet:** lock the phone or switch to another app, come back after a minute: is the live link back at once? Tell us the phone and the browser.
- **Clearing the saved WiFi ("Reset Wireless"):** does the gateway restart normally and does its setup network appear? Only try this when you can enter your WiFi again. Do not try it on a DIYLESS board.
- **SAT setup:** is the step about the boiler power clear, and could you find the numbers of your boiler?
- **OTGW32:** does the connection diagram show your thermostat the way it really is connected? Tell us the mode your gateway runs in.
- Run it as your normal gateway for some days and tell us if it restarts, drops off the network or stops talking to the boiler.
- **OTGW32 on a network cable:** does the gateway stay reachable for days? Pull the cable and put it back: does it come back, on WiFi and then on the cable? This build can reset the network chip by itself; the lines `eth_chip_resets` and `eth_chip_resets_ok` on the page `/api/v2/device/info` count how often it tried and how often that worked. If it went silent, wait at least 15 minutes before you remove the power, then save the page `/api/v2/device/info` and send us only the lines that start with `eth_`, by direct message.
- **OTGW32 or another board without extra memory:** load the web page a few times after a restart: is the gateway unreachable, and for how long?
- **SAT users:** look at the two boiler power rows in the SAT settings. Does the value in use fit the data sheet of your boiler? Tell us the boiler type, the values, and the source that the page shows. If your boiler reports its power, the field is read-only and shows the value of the boiler. Please write down both values before the update, and tell us the values again about 10 minutes after it.
- **SAT users:** watch whether the boiler flow temperature follows what SAT asks.
- **Updating:** tell us which way you updated and whether your settings were still there.

## What is new since beta.777

**SAT**

- **The power that your boiler reports now wins over the value you typed.** Some boilers report their maximum power and their lowest level over OpenTherm. SAT now uses those values first, then your own setting, then an estimate: 24 kW, and 20 % of the maximum. In beta.777 your own setting came first. When the boiler reports another value than the one that is stored, with a difference of 0.5 kW or more, or when you did not fill in a minimum, the gateway also saves the value of the boiler in your settings. It does that after the value was the same for a few minutes, at most once an hour, and also while SAT is off. Only the figures for power, energy and gas change. Does your boiler report a minimum, and does it give its modulation as a percentage of its maximum? Then these figures are too high at a low flame, and a typed minimum of 0.1 no longer corrects that. We tested the saving on a computer only, not on a gateway with a boiler (ref: TASK-3784).
- **The page shows a power that the boiler reports as read-only,** in the SAT setup and in the SAT settings. If your boiler does not report a minimum and you tick "I don't know" in the setup, 20 % of the maximum is now stored (ref: TASK-3783).
- **OTGW32 without a thermostat: SAT can start a few seconds earlier after a restart.** SAT sends no commands of its own in the first minute after a start. That minute now counts from the first message of the gateway to the boiler. Before, it counted from the start of SAT, which can be some seconds later. With a thermostat, and on the OTGW Classic, nothing changes (ref: TASK-3339).
- **SAT controls again when you switch it on after weeks off.** If SAT was off for 25 to 49 days without a restart of the gateway, it could be on in the settings but not control the boiler, in the worst case for weeks. The same fault is repaired in other timers, such as the pause after a solar (PV) boost, the repeat of the SAT values on MQTT and the login of the remote telemetry (ref: TASK-3786).
- **The frost guard no longer pauses for a minute once every 49.7 days.** The frost guard warms a house without a thermostat when the room gets too cold. It waits 60 seconds after a start of the gateway. By a counting fault it did the same again every 49.7 days, also while it was heating (ref: TASK-3786).

**Web page and API**

- **An answer that does not fit in the memory of the gateway is no longer sent as if it were complete.** Before, the page could get half an answer, or an empty one, with the message that all was well. Now the gateway says that it has no room at that moment, or closes the connection (ref: TASK-3710).
- **The web page asks again when an answer breaks off or cannot be read.** It only does that when it reads something. A command or a save is sent once and is never repeated by itself. If a save fails, press save again (ref: TASK-3710).
- **If the page "Monitor > OT Support" cannot load what the gateway stored about your thermostat and boiler, it now says so** and shows a "Try again" button (ref: TASK-3710).
- **The device information shows how often an answer did not fit in memory:** `hd_web_cut` in `/api/v2/device/info` (ref: TASK-3710).
- **The answer with the device information is repaired.** Before, one character in it was sent twice once in a while, when a number became longer while the answer was being sent. Then the answer could not be read, or one name in it was misspelled (ref: TASK-3698).
- **The answer with the SAT status no longer gets damaged either** when a value changes while it is being sent (ref: TASK-3698).
- **The answer with the settings is now broken off when a setting changes while it is being sent.** Before, you could get an answer with a wrong character in it. Now the request fails and has to be made again. The settings page does that by itself, so you should normally notice nothing there. The values for Home Assistant over MQTT are not affected (ref: TASK-3698).
- **You can type a decimal comma on the settings pages.** `0,69` is stored as 0.69 in a setting that takes a decimal number. The same works for a setting that you send over MQTT or with `POST /api/v2/settings`. Some other ways to send a number still need a point, see "Known issues". The page refuses text that is not a number with a message that names the field, and then nothing is saved. In a field for whole numbers a decimal is refused too (ref: TASK-3733).

**Network**

- **Clearing the saved WiFi should no longer crash the gateway.** WiFi now stays on until the restart. We tested this on another test build with the same change, beta.803, not on this build (ref: TASK-3759).
- **OTGW32: the gateway can reset its network chip without a restart.** It does this when the chip loses its setup or stops receiving. If three resets do not help, it goes on as before: to WiFi when that is saved, else a restart. While the gateway runs on WiFi and the cable is connected but gets no address, it also tries a reset, at most once per 15 minutes. We tested this on a computer only, not on a gateway with a cable (ref: TASK-3740).
- **OTGW32 on a cable: the check for a silent cable works in more cases:** when your router does not answer ping, when the memory is low, and directly after you put the cable back. Also tested on a computer only (ref: TASK-3740).

**Memory**

- **The firmware uses about 1 kB less fixed memory** than beta.777 (ref: TASK-3787).

Do you come from an older beta? Then also read [the notes of beta.777](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.777) (SAT boiler power, time zone of the self-tune). From beta.767 or older, read [the notes of beta.774](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.774) as well (SAT power and energy, web page). From beta.750 or older, also [the notes of beta.767](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.767) (network cable, WiFi setup, update page).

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

Since beta.777:

- **Your own scripts:** when an answer does not fit in memory, a read now gets status 503 and an action gets status 500, or the connection is closed. Before, both could get status 200 with half an answer. Ask again after a 503. After a 500 the action may already have been done, so check first.
- **SAT boiler power:** a value that the boiler reports replaces your own "Boiler capacity" and "Boiler minimum power". You cannot change that value on the page while the boiler reports it.
- **Your own scripts:** `POST /api/v2/settings` and `POST /api/v2/sat/settings/<name>` now answer with status 400 when the value for a decimal setting is not a number. Before, `55abc` was accepted.

From an older version:

- **From beta.767 or older:** the SAT energy counters and the gas estimate rise faster since beta.774. In the energy graphs of Home Assistant you cannot compare the days before and after the update. The gas sensors in m3/h do not change.
- **From a beta older than beta.732:** the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once. Read the beta.732 notes.
- **From 1.x:**
  - ESP32-S3 only; first install over USB.
  - Pin numbers differ: set the Dallas, S0 and output pins again after you restore a 1.x `settings.ini`.
  - The default MQTT unique id contains the MAC address, and the new module has another one. Restore your 1.x `settings.ini`, or copy the unique id, to keep your Home Assistant entities.
  - The default hostname is `OTGW2` for new installs and after a settings reset.
  - The classic web interface is gone; the file explorer is the recovery page.
  - Port 25238 is off by default, as in 1.x. Switch it on if you use OTmonitor or the Home Assistant `opentherm_gw` integration.

The breaking changes since 1.x are in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.813/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **With the web page open, a request can be refused for lack of memory.** The page asks again, but it can still miss an answer. The gateway did not restart in our tests.
- **Now and then a request gets no answer for some seconds, and a new try works.** We know one cause. After a finished connection the gateway remembers the port that your computer used, for up to 2 minutes. If your computer uses that same port again in that time, the gateway does not answer. A new try normally uses another port and then works. We measured this on an OTGW32 and on an OTGW Classic with an ESP32-S3 module. It is not new in this build.
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Requests then fail and parts of the page can stay empty. The page now asks again and no longer takes half an answer for a complete one, but the memory is still tight (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for a while and then come back.** In older betas this took 1 to 4 minutes. With test build beta.783 we saw it once on a second OTGW32, for 47 seconds, in 1 of 8 restarts. With the later test builds beta.787 and beta.797 we did not see it again, but that does not prove that it is gone. The cause is not found (ref: TASK-3704).
- **OTGW32: connect the thermostat before you power the gateway.** A user reported on beta.750 that the communication does not start correctly when the thermostat is connected later. Without a thermostat at the start, the gateway chooses master mode by itself. If you connect a thermostat later, it stays in that mode and keeps sending its own messages next to those of the thermostat. This build does not change that. What to do: with the thermostat connected, remove the power of the gateway and connect it again. We expect that this helps when you did not choose master mode yourself; we have not tested it. You can also do it without removing the power: go to Settings > OT-Direct mode, press "Switch to gateway" and then "Save settings". If you chose master mode yourself, there is no such button: choose "Gateway" in the list and press "Save settings". The page can keep saying "Running now: Master" until you load it again, while gateway mode already runs. We tested these steps on a test gateway without a thermostat, not yet with a real one.
- **OTGW32 in master mode: keep the "Message interval" (`MI=`) at 795 or lower.** From 800 up the gateway only sends the status message. The boiler temperatures are then no longer read, and SAT stops after a minute. The default is 100, so this only concerns you if you changed it. We found this in a test on a computer with the real code and have not tried it on a gateway.
- **OTGW32 on a cable: one tester saw the gateway drop off the network completely** until the power was removed. We could not repeat it. The new reset of the network chip may help, but we do not know that (ref: TASK-3740).
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known.
- **A gateway can stop during its start and then restart by itself.** We saw this twice, both times with the same tester. The cause is not known and there is no repair yet. If it happens to you, please send a capture (ref: TASK-3142).
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards".
- **OTGW32 on a cable with no saved WiFi: when the cable is lost, the WiFi setup page does not open.** The gateway opens its own access point instead. To get the setup page, restart the gateway without the cable (ref: TASK-3485).
- **SAT: a lower temperature asked by SAT does not always reach the boiler.** One user saw the boiler stay at the old, higher value on an early beta. A warning was added; the repair is not built. Watch your flow temperature when you start to use SAT.
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **A request for the settings can fail when a setting changes at that moment.** The gateway then breaks the answer off on purpose, so that you do not read wrong settings. The settings page asks again by itself, so you should normally notice nothing there. Your own script gets a broken connection and has to ask again (ref: TASK-3698).
- **Did you type a decimal comma in an older beta? Check those settings.** Before this build a value such as `0,69` was not stored as typed, without a message. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. This build does not correct a value that was stored wrong before (ref: TASK-3733).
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

- **One hour on one OTGW Classic with an ESP32-S3 module and extra memory:** 122 of 122 checks were answered, MQTT stayed connected, and there was no restart or crash. The web page was open all the time. All settings were the same as before the update.
- **One hour on an OTGW32 without extra memory: not passed.** 118 of 119 checks were answered. One request got no connection for 10 seconds, while the gateway did answer another one. There was no restart or crash, and MQTT stayed connected. We do not know the cause yet.
- **Short tests on that OTGW32 did pass:** the update from beta.797 kept all settings, and switching SAT off and on again worked. The boiler power, the start of the frost guard, the settings answer and the decimal comma are listed below.
- **Device information:** in a test of 20 minutes on the OTGW Classic we asked for it 13579 times and no answer was damaged. Five requests were refused with status 503 and five got no answer, cause not known. In the same test with beta.787, 4 of 12665 were damaged. On an OTGW32 we tested this with beta.797 only: 0 damaged answers of 1195.
- **Clearing the saved WiFi:** tested on test build beta.803, not on this build. There the old code crashed at the first try, and the new code did it 10 times in a row without a restart. After one real "Reset Wireless" from the web page the setup network came up.
- **Reset of the network chip:** tested on a computer only.
- **An answer that does not fit in memory:** we forced this on both test gateways with beta.783. The gateway refused the answer, the page asked again and was filled without a reload. We did not test it for the large answers that are sent in pieces, such as the settings.
- **Boiler power from the boiler:** tested on a test OTGW32 with a recorded boiler: SAT used the power that this boiler reports, 8.75 kW. Beta.797 showed the typed 5 kW with the same recording. With the flame off the power went to 0 kW. We could not test the automatic saving of the value on a gateway, because no boiler is connected to our test gateways; the test on a computer passed. If your boiler reports its power, we would like to hear what you see.
- **The web page for the boiler power and the decimal comma:** the read-only boiler power, and typing a decimal comma on the page, were tested in a browser on a computer with a simulated gateway only. On the OTGW Classic a script in a real Chrome browser saved one field on the SAT settings page two times, without a comma. Both times it was stored and the page showed no error. Two times is too few to say that a save never fails.
- **The timers after weeks:** tested on a computer with the real code.
- **The frost guard:** on a test OTGW32 it still started about a minute after a restart, as before. The repair itself was tested on a computer only, because the fault shows only after 49.7 days.
- **The first minute of SAT:** on a test OTGW32 without a thermostat SAT stayed silent for 60.0 seconds after the first message to the boiler, in 3 of 3 restarts. With beta.797 it was about 65.5 seconds.
- **Settings and SAT status:** tested on an OTGW Classic, with a very slow reader and a value that changed while the answer was being sent. The SAT status was right 8 of 8 times; with beta.797 it was damaged 8 of 8 times. The settings answer was broken off 8 of 8 times and was never complete and wrong; with beta.797 it was damaged 8 of 8 times. On an OTGW32 the settings answer was also broken off 8 of 8 times. In a worst case test on the OTGW Classic a script asked for the settings 60 times at the moment of a save: 31 answers were broken off, and all 31 came complete at the second try, within a third of a second. We did not test on a gateway that the web page itself asks again after an answer that is broken off.
- **Speed:** the answers with the settings, the SAT status and the device information are not slower than with beta.797. On the OTGW32 3 of 1800 requests got no answer within 20 seconds in that test; with beta.797 it was 2 of 1800. We do not know the cause.
- **Decimal comma:** with `POST /api/v2/settings`, on both test gateways, `0,69` was stored as 0.69, and `55abc` was refused.
- **Not tested:** a run longer than one hour on the test bench, WiFi that goes away and comes back, a gateway with a network cable, the two-pass update on a cable, the DIYLESS protection on a real DIYLESS board, the live link on a real phone, the connection diagram with a real thermostat, and SAT on a real boiler or heat pump with this build. The Dutch, German, Italian and Greek texts were not read by a native speaker.
- This build was offered as a test build in the alpha channel on Discord. Nobody has told us yet how it runs.

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
