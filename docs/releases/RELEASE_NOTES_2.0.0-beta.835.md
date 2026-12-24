# OTGW-firmware v2.0.0-beta.835

> **This is the second release candidate (RC2) for 2.0.0. It is still a beta, not the stable release.** Since the first release candidate (beta.767) we repaired wrong and half answers of the web interface, settings that were stored differently from what you typed, and an OTGW32 that did not follow a thermostat that was connected later. The firmware also leaves more memory free. It still has known problems, listed below. This build ran for one hour on one OTGW Classic with an ESP32-S3 module and for 15 minutes on one OTGW32: all checks were answered and neither gateway restarted. That is short. On the OTGW32, code that runs for the first time after one hour was not covered. The new behaviour with a thermostat was tested on a computer only, not with a real thermostat, and nothing in this build was tested on a gateway with a network cable. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

**Do you use SAT and come from beta.767 or older? The energy counters and the gas estimate can rise faster, often several times.** Since beta.774 SAT also counts the heat of a boiler that burns at its lowest output. Your boiler does not use more because of this. The old totals are not reset, so you cannot compare the days before and after the update.

Two hardware configurations are supported, with one flash zip: the OTGW Classic with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now may not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. Since the first release candidate four things changed in how SAT works: the first minute after a start on an OTGW32, SAT that is switched on after weeks off, the time zone of the self-tune, and the boiler power that SAT uses for its energy figures. See "What is new".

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

## What is new since the first release candidate (beta.767)

**OpenTherm Gateway OTGW32: thermostat**

- **A thermostat that you connect or power later is followed at its first message.** Before, the gateway answered the thermostat itself until a restart. Commands that you gave before stay in force (ref: TASK-1728).
- **Master mode is only for a boiler without a thermostat,** also when you chose that mode yourself. See "Breaking changes". The page now says why master mode does not start and what you can do (ref: TASK-1728, TASK-3778).
- **When the thermostat goes away, the gateway sends its own messages again after about 3 seconds,** also after a reset command (`GW=R`) or a change of mode at that moment (ref: TASK-1728).
- **The connection diagram shows the thermostat's own state.** Before, it showed the state of the boiler there (ref: TASK-3732, GitHub #747).
- **A text over MQTT is no longer read as a room temperature of 0 °C.** Home Assistant can send `unavailable` when a sensor drops out. With `otgw32/room_temp` and `otgw32/room_setpoint` the gateway then sent 0 to the boiler. Now it ignores a message that is not one number, and the value you sent before stays in force. That last value has no time limit: it stays until a new value arrives, you clear it, or the gateway restarts (ref: TASK-3808).

**OpenTherm Gateway OTGW32: network cable**

- **When the network chip stops working, the gateway first tries to reset it, without a restart.** If that does not help, it moves to WiFi or restarts, as before (ref: TASK-3740).
- **On a cable without saved WiFi, the WiFi setup page opens 5 to 10 seconds after the cable is lost.** Before, the gateway opened its own access point after about a minute, without the setup page (ref: TASK-3485).
- **The page `/api/v2/device/info` has more lines that start with `eth_`.** They help us when a gateway on a cable goes silent (ref: TASK-3740).

**Settings**

- **A decimal comma on the settings pages is stored as you type it:** `0,69` is 0.69. Before, it was stored wrong without a message. When a number field holds something that is not a number, the page says so and saves nothing (ref: TASK-3733).
- **A setting that takes a whole number refuses other text and keeps its value.** Before, an empty value or letters over the API or MQTT were stored as 0 or as the lowest allowed value. The SAT flow offset now takes a decimal comma over the API too (ref: TASK-3782).
- **A setting that you change again while the page is saving is no longer lost.** It stays unsaved, and the next save writes it. When the gateway gives no answer within 12 seconds, the page says "Save failed" (ref: TASK-3795).
- **Clearing the saved WiFi should no longer crash the gateway** (ref: TASK-3759).

**Web page and API**

- **An answer that does not fit in memory is now refused or broken off, so the page can see it and asks again.** For the answers that are sent in pieces (settings, device information, SAT status, history and the debug dump) we did not test this with too little memory. A command or a save is sent once and is never repeated by itself (ref: TASK-3710).
- **The answers for the device information and the SAT status are no longer damaged** when a value changes while they are being sent. The answer for the settings is broken off then, and the page asks again (ref: TASK-3698).
- **The live link is back at once when you return to the page,** for example after you unlock your phone (ref: TASK-3731, GitHub #746).
- **Every run of the first setup has a step for the location.** You need a location before you can switch on remote telemetry in the web page (ref: TASK-3342).

**SAT**

- **SAT uses the power that your boiler reports** for the power, the energy and the gas estimate. Without a report it uses the values you type, and for an unknown minimum 20 % of the maximum. This does not change the heating control (ref: TASK-3730, TASK-3783).
- **SAT counts the heat of a boiler that burns at its lowest output.** The energy counters and the gas estimate rise faster because of this (ref: TASK-3730).
- **The SAT power goes to 0 when SAT stops.** Before, it could keep its last value (ref: TASK-3736).
- **SAT controls again when you switch it on after 25 to 49 days off** without a restart of the gateway (ref: TASK-3786).
- **The self-tune of the heating curve follows your own time zone.** Before, the parts of the day started 1 hour late in the Netherlands in winter, and 2 hours late in summer (ref: TASK-3694).
- **OTGW32 without a thermostat: the 60 seconds without SAT commands after a start count from the first message to the boiler** (ref: TASK-3339).

**Memory and MQTT**

- **More memory stays free.** On one OTGW32 about 97 kB was free at rest, against about 67 kB with beta.823 (three starts each). On one OTGW Classic with an ESP32-S3 module and the web page open, about 45 kB of the internal memory was free (median), against about 36 kB with beta.823 (one start each). The two were measured in different ways, so do not compare the gateways with each other. Boards without extra memory (PSRAM), such as the OTGW32, cannot use Bluetooth; they now use the memory that was reserved for it (ref: TASK-3741, TASK-3742, TASK-3743).
- **Boards without extra memory: MQTT no longer stops when the free memory is broken up but large enough in total.** Before, MQTT could be out of service for minutes after a page load, while there was enough free memory in total (ref: TASK-3703).

## What is new since beta.823

These are also part of the list above.

- Settings page: a change during a save is kept, and "Running now" at the OT-Direct mode follows the gateway without loading the page again (ref: TASK-3795, TASK-3778).
- OTGW32: the page says why master mode does not start while a thermostat is connected, and what you can do (ref: TASK-3778).
- A whole-number setting refuses other text (ref: TASK-3782).
- OTGW32: a text over MQTT is no longer read as a room temperature of 0 °C (ref: TASK-3808).
- Boards without extra memory: MQTT no longer stops when the free memory is broken up but large enough in total (ref: TASK-3703).
- Boards without extra memory: the memory that was reserved for Bluetooth is free now (ref: TASK-3743).
- SAT and other parts use less memory (ref: TASK-3741, TASK-3742).

Do you come from beta.767 or later? Then these notes are enough. From beta.750 or older, also read [the notes of the first release candidate](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.767) (network cable, WiFi setup, update page).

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

Since beta.823:

- **Your own scripts:** `POST /api/v2/settings`, `POST /api/v2/sat/settings/<name>` and `POST /api/v2/otdirect/settings` answer with status 400 when a whole-number setting gets other text. `5.0` is accepted as 5. `5.7` was read as 5 and is refused now; `1.000` is refused too. Over MQTT such a value is ignored without an answer. If you only use the web page you notice nothing.
- **Your own scripts for SAT:** the REST routes for the target, the room, outdoor and area temperature and the PV surplus answer with status 400 for a value with a comma. Before, `"20,5"` for the target was stored as 20. Send `20.5`.
- **OTGW32, your own automations over MQTT:** `otgw32/room_temp` and `otgw32/room_setpoint` take only a number without a unit, such as `21` or `21.5`, with a point for the decimals. `20,5` was read as 20 and `21.5 °C` as 21.5; both are ignored now.

From an older version:

- **From beta.813 or older, OTGW32 in master mode with a thermostat on the wires:** the gateway now changes to gateway mode at the first message of the thermostat, also when you chose master mode yourself. To keep master mode, first switch off "Enable slave (thermostat) passthrough". Then choose master mode, or press "Switch to master" when master mode is already chosen, and save. The thermostat then gets no answer.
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

The breaking changes since 1.x are in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.835/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **With the web page open, a request can be refused for lack of memory.** The page asks again, but it can still miss an answer. The gateway did not restart in our tests (ref: TASK-3710).
- **Now and then a request gets no answer for some seconds, and a new try works.** We know one cause. After a finished connection the gateway remembers the port that your computer used, for up to 2 minutes. If your computer uses that same port again in that time, the gateway does not answer. A new try normally uses another port and then works. We measured this on an OTGW32 and on an OTGW Classic with an ESP32-S3 module. It is not new in this build (ref: TASK-3812).
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Requests then fail and parts of the page can stay empty. The page now asks again and no longer takes half an answer for a complete one, but the memory is still tight (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for a while and then come back.** In older betas this took 1 to 4 minutes. With test build beta.783 we saw it once on a second OTGW32, for 47 seconds, in 1 of 8 restarts. With the later test builds beta.787 and beta.797 we did not see it again, but that does not prove that it is gone. The cause is not found (ref: TASK-3704).
- **Boards without extra memory: when all memory is used up, the gateway can restart.** We saw this once, on an older beta, in a load test with many requests at the same time (ref: TASK-3235).
- **Boards without extra memory: the free memory can become very low for a short time.** We saw this on one OTGW32, on beta.641 and again on beta.823, there during a test with small web requests. The gateway did not restart. The cause is not found.
- **OTGW32: a thermostat that is connected later is followed now, but we tested that on a computer only.** If the gateway stays in master mode with a thermostat connected, check the wiring and the power of the thermostat, and check that "Enable slave (thermostat) passthrough" is on. If it was off, switch it on and restart the gateway. If that does not help, restart the gateway with the thermostat connected and tell us (ref: TASK-1728).
- **OTGW32 in master mode: keep the "Message interval" (`MI=`) at 795 or lower.** From 800 up the gateway only sends the status message. The boiler temperatures are then no longer read, and SAT stops after a minute. The default is 100, so this only concerns you if you changed it. We found this in a test on a computer with the real code and have not tried it on a gateway (ref: TASK-3773).
- **OTGW32 on a cable: one tester saw the gateway drop off the network completely** until the power was removed. We could not repeat it. The new reset of the network chip may help, but we do not know that (ref: TASK-3740).
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known (ref: TASK-3325, TASK-3515).
- **A gateway can stop during its start and then restart by itself.** We saw this twice, both times with the same tester. The cause is not known and there is no repair yet. If it happens to you, please send a capture (ref: TASK-3142).
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards" (ref: TASK-3650, GitHub #738).
- **OTGW32 on a network cable, without a saved WiFi network: a bad contact can open the WiFi setup page.** If the plug or cable makes bad contact, a break of more than 5 seconds can open the setup page, and the page closes again as soon as the cable is back. If you were using the setup page at that moment, the gateway's own web page can stay away for up to 2 minutes. Check the plug, or save a WiFi network. We found this in the code and in computer tests; nobody has seen it on a gateway (ref: TASK-3485).
- **OTGW32 on a network cable: an update over USB with `--migrate --host` can be refused by the flash tool.** It then compares the address of the cable with that of the chip, and these are not the same. Nothing is written. We read this in the code and did not try it. From beta.522 or later, use the update on the web page instead. On a cable that takes two passes, see "A gateway on a network cable with no saved WiFi". For a gateway on a cable with an older build we have no tested way yet: ask us first (ref: TASK-3814).
- **OTGW Classic: the flow temperature that SAT asks does not always reach the boiler.** The gateway can only pass it on when the thermostat sends its own setpoint. With one user the thermostat stops sending it for long periods, and the boiler then very likely keeps the last value it received, which can be too high or too low. SAT shows a warning when this happens; the repair is not built. Watch your flow temperature when you start to use SAT (ref: TASK-3602, GitHub #709).
- **SAT cannot keep control of the boiler with some thermostats.** SAT needs the flow temperature of the boiler. When the thermostat never asks for it and leaves the gateway no room to ask, SAT gives the boiler back to the thermostat, normally within about 6 minutes after a start. This goes for the OTGW Classic, and for the OTGW32 in gateway mode. We read this in the code (ref: TASK-3779).
- **SAT: when the sensor that sends your room temperature over MQTT or REST stops, SAT keeps using its last value for up to 6 hours.** The manual says 5 minutes; that is wrong for this build. What to do: set "Sensor max age" in the SAT settings to a lower number of seconds, for example 300, and send the value more often than that. We read this in the code (ref: TASK-3771).
- **The frost guard works only while no thermostat is connected and SAT does not control the boiler.** It also needs a room temperature, from the chosen Bluetooth sensor or sent over MQTT or REST; without one it does nothing. It starts at 6 °C or lower and stops at 7 °C. Do not rely on it as your only protection (ref: TASK-3772, TASK-3780).
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **When memory is short, a SAT value can be missing or old in Home Assistant for some minutes.** The gateway normally sends it again within 7 to 11 minutes. An entity that could not be announced to Home Assistant can stay away for about a day; a restart of the gateway announces it again. We read this in the code (ref: TASK-3705).
- **In rare cases an old SAT command stays in force after SAT has given control back** because the outside or flow temperature was missing. It needs a boiler fault while hot water runs. On the OTGW Classic the boiler can then get the old flow temperature until the fault or the hot water ends. On both gateways a limit on the boiler power can stay, only if your maximum modulation is below 100 %. We found this in the code and, for the Classic, in a computer test (ref: TASK-3813, TASK-3807).
- **A request for the settings can fail when a setting changes at that moment.** The gateway then breaks the answer off on purpose, so that you do not read wrong settings. The settings page asks again by itself, so you should normally notice nothing there. Your own script gets a broken connection and has to ask again (ref: TASK-3698).
- **Did you type a decimal comma in an older beta? Check those settings.** Before beta.813 a value such as `0,69` was not stored as typed, without a message. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. The update does not correct a value that was stored wrong before (ref: TASK-3733).
- **Your own scripts: `POST /api/v2/sat/markers` still reads `5,5` as 5.** Use a decimal point there. The same goes for `POST /api/v2/sat/sim/event`, which only works while the SAT simulation is on (ref: TASK-3811).
- **Temperatures and the location over MQTT: use a decimal point; a value with a comma is ignored.** This goes for a room, outside or target temperature for SAT, for a latitude or longitude, and on the OTGW32 for `room_temp` and `room_setpoint`. The old value stays (ref: TASK-3811).
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The small updater program does not use the fixed address; it asks your router for one. The page then says "The updater did not answer at this address within a minute". Nothing has been written at that moment. Choose one:
  - Go back: remove the power and connect it again. The old firmware starts, on the fixed address.
  - Finish the update: look up the gateway's new address in your router and open it. You see a page named "OTGW safeboot". Unpack the flash zip and upload the `.ino.bin` file there, not the zip itself. The gateway then returns on its fixed address. Open `/update` there and choose the flash zip again; now only the web files are installed.
  - Update over USB.

  Do not remove the power while a file is being uploaded.
- **With a hostname longer than 23 characters, the updater's own WiFi network is expected not to appear.** You need that network when you update a gateway that has no saved WiFi or cannot reach it, for example with the cable steps above. We have not tested this. What to do: before you update, make the hostname 23 characters or shorter. The default name `OTGW2` is fine. Are you already waiting for that network, then remove the power and connect it again: the old firmware should start. Or update over USB (ref: TASK-3735).
- **OTGW32: a thermostat that sends nothing for more than 30 seconds** shows as disconnected in gateway and monitor mode, until its next message. We have not tried this with a real thermostat (ref: TASK-3732).
- **OTGW32: "OT bus offline" can appear and disappear many times an hour.** Two testers saw this in master mode. The gateway reports it after one missed answer of the boiler. The entity in Home Assistant can then go off and on (ref: TASK-3734).
- **OTGW32: when the WiFi was lost, the time between two messages to the boiler was once slightly too long.** In a test of 11 minutes without WiFi with beta.823 it was 1.193 seconds once; the OpenTherm specification allows 1.15 seconds. We do not know if it happened during the loss or when the WiFi came back. In a test of about 3.5 minutes without WiFi it did not happen. The gateway kept talking to a simulated boiler, did not restart, and came back by itself within half a minute after the WiFi returned. The cause is not known, and this build has no repair for it. With this build we tested 3 minutes without WiFi, and there the longest time was 1.135 seconds; the long test was not repeated.
- **OTGW32: after you change the OT-Direct mode, the commands `HW=`, `SW=`, `SH=` and `UI=` that you gave before no longer work.** A change between gateway and monitor mode is fine. Send them again, or restart the gateway. We read this in the code (ref: TASK-3775).
- **OTGW32: the display can show the normal pages again while the WiFi setup page is still open.** The setup network still works. We read this in the code (ref: TASK-3728).
- **A saved setting may not be stored.** On a test OTGW32 1 of 71 saves in the SAT settings was not kept, about a minute after an update. The page showed the new value, the gateway kept the old one. We could not repeat it and do not know the cause. One way in which a change could get lost is repaired in this build, but we do not know if that was the cause here. After you save something important, load the page again and check the value (ref: TASK-3795).
- **The first setup can show that it is done while a setting was not saved,** and some screens wait without a message when the gateway does not answer. After the setup, load the page again and check your settings. We read this in the code (ref: TASK-3796).
- **The rule "location before remote telemetry" is in the web page only.** A program that uses the API can still switch remote telemetry on without a location (ref: TASK-3342).
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **Boards without extra memory: switching the weather fetch or a webhook on later can fail** when the free memory is too broken up. The gateway tries again every minute. If it still does not work, restart the gateway. `/api/v2/device/info` shows it as `webhook_task_failed` (ref: TASK-3690).
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash. `/api/v2/device/info` then shows "USB reset (host)" as the last reset.
- **Do not press the key `d` in the telnet debug menu while the gateway is still starting.** In a rare case the gateway then restarts by itself after about 30 seconds, and the names you gave to your temperature sensors can be lost. After the line "Setup finished!" the key is safe. We read this in the code; nobody has reported it.
- **The built-in update from the web page can stop halfway.** If it does, upload the flash zip on `/update`, or flash over USB (ref: TASK-3469, TASK-3470).
- **With Bluetooth scanning on, WiFi can lose packets** and an update of the web files can fail. Switch BLE off, restart the gateway, and then update. The restart is needed: switching BLE off does not stop a scan that already runs (ref: TASK-3126).
- **With remote telemetry on**, the answer to a command sent over port 25238 can be part of the recording (ref: TASK-3210).
- **With remote telemetry on, a sensor serial number that has only digits is not removed.** Serial numbers with at least one letter are removed. Remote telemetry is off by default, and you can switch it off at any time (ref: TASK-3793).

## What was tested, and what not

- **One hour on one OTGW Classic with an ESP32-S3 module and extra memory, with the web page open:** 120 of 120 requests for the device information were answered, no restart, no crash, and MQTT stayed connected. Three of these answers took more than 2 seconds; we do not know why. A run of 15 minutes before it was good too, 31 of 31.
- **15 minutes on one OTGW32 without extra memory, with the web page open:** 30 of 30 requests for the device information and 199 of 199 small requests were answered, the slowest of the small ones in 0.26 seconds. No restart, no crash, and MQTT stayed connected.
- **These runs were short.** On the OTGW32, code that runs for the first time after one hour or later was not covered with this build. On both gateways a problem that needs more than an hour, or days, to show was not covered.
- **The last run of one hour on the OTGW32 was with beta.813:** one of 119 checks got no answer, without a restart. We do not know the cause.
- **The update from beta.823 over WiFi** kept all settings on both test gateways: 161 on the OTGW Classic and 174 on the OTGW32.
- **Memory on that OTGW Classic:** about 45 kB of the internal memory was free during the hour (median), and at least 30.6 kB. In the same hour with beta.823 that was about 35.6 kB and 23.4 kB. One gateway, one run per build.
- **Memory on the OTGW32:** at rest, without the web page open, about 97 kB was free on one test OTGW32 without extra memory. That is about 30 kB more than with beta.823, in 3 of 3 restarts. After one of these restarts the free memory became much lower for a short time; the cause is not known.
- **Bluetooth sensors on a board with extra memory:** tested on one OTGW Classic for 5 minutes, directly after the update. The three sensors that gave values with beta.823 give values with this build too.
- **Not tested: the WiFi setup page and a network cable on a board without extra memory, now that the Bluetooth memory is given back.**
- **The WiFi of one OTGW32 was taken away for 3 minutes:** the gateway opened its own WiFi network, was back on the saved WiFi 4 seconds after we gave it back, and MQTT worked again. It did not restart, and the free memory was back after 5 minutes.
- **MQTT with little memory:** we started one OTGW32 five times with many requests at the same time, with this build and with beta.823. With this build no MQTT message was refused, against 12 with beta.823. The lowest free memory per start was between 46 and 58 kB, against 6 to 19 kB with beta.823. No crash and no extra restart. The longest time without an answer was 1.1 seconds. There was enough memory all the time, so we did not see the new memory limit for MQTT at work on a gateway; we tested it on a computer only (ref: TASK-3703). A broker that stops reading was not tested with this build.
- **Saving a setting with a decimal comma from the web page to a real gateway:** not tested with this build; the page was tested in a browser with a simulated gateway. **"Running now" at the OT-Direct mode:** tested in a browser with a simulated gateway only.
- **The reason on the page why master mode does not start:** tested in a browser with a simulated gateway only, not with a real thermostat.
- **Whole-number settings:** tested on a computer with the real code; the new tests are good on this code, and 13 of 18 fail on beta.813. On the OTGW Classic one such setting refused an empty value, `abc` and `45.7` over the API and kept its value; beta.823 stored 10, 10 and 45. The SAT target `20,5` was refused there too; beta.823 stored 20.
- **Text over MQTT on the OTGW32:** tested on a computer with the real code; with beta.813 the test shows 0 °C ready for the boiler, now nothing is sent. On one OTGW32 with this build `20.5` was sent to the boiler side as 20.50, for the room temperature and for the room setpoint. The text `unavailable` was ignored, and in the 40 seconds after it no 0 was sent. That was without a real boiler.
- **A thermostat that comes later:** tested on a computer with the real code, 37 of 37 tests good on this build; with the code of beta.813 23 of them failed. Not tested with a real thermostat or a real boiler.
- **With beta.823, on a test OTGW32 without a thermostat:** after a restart, after `GW=R` and after a change of mode the gateway kept sending its own messages, with at most 3.0 seconds of silence. SAT stayed silent for 60.0 seconds after a start, in 3 of 3 restarts.
- **A decimal comma over the API:** on the OTGW Classic `0,69` was stored as 0.69 and `55abc` was refused.
- **With beta.813, and not again:** the settings and SAT status answers, the device information and the boiler power. The numbers are in [the notes of beta.813](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.813).
- **Not tested:** a run longer than one hour on the OTGW Classic or longer than 15 minutes on the OTGW32, WiFi that goes away on the OTGW Classic, or for more than 3 minutes on the OTGW32, MQTT that stays away for more than 5 minutes, the WiFi setup page on an OTGW32 or another board without extra memory, an OTGW32 on a network cable, whether an OTGW32 keeps the sensor names and the SAT markers after a restart, the two-pass update on a cable, the DIYLESS protection on a real DIYLESS board, the live link on a real phone, the connection diagram with a real thermostat, and SAT on a real boiler or heat pump with this build. The Dutch, German, Italian and Greek texts were not read by a native speaker.
- **Our tests on a computer:** 900 of 901 test files are good, two of them after a repair of the test itself. One is still red. It checks a measuring script of our own against a simulated gateway, not the firmware, and we do not know the cause yet (ref: TASK-3806).
- We have no report from a user about this build yet.

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
