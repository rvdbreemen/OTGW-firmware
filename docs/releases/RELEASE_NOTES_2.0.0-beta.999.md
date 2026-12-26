# OTGW-firmware v2.0.0-beta.999

> **This is the third release candidate (RC3) for 2.0.0. It is still a beta, not the stable release.** Since RC2 (beta.835) more memory stays free, the gateway can recover by itself from more network problems, old sensor values no longer count as new, two saves at the same moment no longer mix, and a settings file that the gateway cannot read is refused. It still has known problems, listed below. This build ran for 15 minutes on one Original OTGW with an ESP32-S3 module and for 15 minutes on one OTGW32 without extra memory, with the web page open and without a restart. That is short. We did not test it with a network cable, a real thermostat or a real boiler. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

**Do you send a room temperature to the gateway over MQTT or REST? Check your automation before you update.** The gateway now forgets that value after 5 minutes; in RC2 that was 6 hours. Let your sensor repeat it, for example every minute, also when it did not change. See "Breaking changes".

**Do you use an OTGW32 without a thermostat?** Values come in less often than with RC2, and `HW=A` now switches hot water off. See "Breaking changes".

**Do you use an OTGW32 with a ventilation unit? Check the four ventilation settings before you update.** Until now they were stored but never sent. A setting that is already on sends a real command after the update. See "Breaking changes".

**Do you use SAT and come from beta.767 or older? The energy counters and the gas estimate can rise faster, often several times.** Since beta.774 SAT also counts the heat of a boiler that burns at its lowest output. Your boiler does not use more because of this. The old totals are not reset, so you cannot compare the days before and after the update.

Two hardware configurations are supported, with one flash zip: the Original OTGW with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now may not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. What changed in SAT since RC2 is in the list below. We did not test SAT with a real boiler on this build.

## What we ask you to try

- **Updating from RC2:** tell us which way you updated and whether your settings were still there.
- **A room temperature that you send yourself:** does SAT keep it while the room is steady? If the SAT page says that the temperature is too old, your sensor does not repeat its value often enough.
- **OTGW32 without a thermostat:** do all values still come in, and is the slower pace good enough for you? Does your boiler behave normally? Tell us the type of the boiler.
- **OTGW32 with your own commands (`TT=`, `TC=`, `BS=`, `TP=`):** do you now and then get no answer where you got one before? Then the queue to the boiler was full. Tell us how often that happens.
- **A Bluetooth sensor:** after a restart, do the page and Home Assistant show no value until the sensor has sent one? Does the temperature go away when the sensor is silent for more than 5 minutes?
- **Registration:** is it clear what is sent, and where you switch it off?
- **OTGW32 on a network cable:** does it start on the cable after a restart, and how long does that take? Pull the cable: does the gateway go on over WiFi, or does the WiFi setup page open when no WiFi is saved? Put the cable back and wait a minute: does it come back on the cable? Does it stay reachable for days?
- **OTGW32 on a network cable, when it went silent:** wait at least 15 minutes before you remove the power. Then save the page `/api/v2/device/info` and send us only the lines that start with `eth_`, by direct message.
- **OTGW32 with a thermostat:** start the gateway without the thermostat, wait a minute and then connect or power the thermostat. Does the page change to gateway mode, and does your thermostat work normally? Tell us the type of the thermostat.
- **SAT users:** watch whether the boiler flow temperature follows what SAT asks.
- Run it as your normal gateway for some days and tell us if it restarts, drops off the network or stops talking to the boiler.

## Which builds are in this release candidate

RC3 holds the changes of the public betas 855, 861, 883, 895 and 934, and of the test builds after them. The build you download is beta.999+e3f3b88, the same file that ran in the test. The version on your gateway shows the same letters and digits after the plus sign. Did you run one of those betas? Then a part of this list is not new for you; the notes of each beta say what it added.

## What is new since RC2 (beta.835)

**Memory**

- **Bluetooth starts at a restart only when you have chosen a sensor.** Chosen means: as the room sensor, for an area, or by giving it a name or a key. RC2 started it at every restart on a board with extra memory (PSRAM), also in a home without a Bluetooth sensor. On one Original OTGW about 93 kB was free without Bluetooth, against about 47 kB with it (three starts each, test build beta.840, no web page open) (ref: TASK-3691).
- **OTGW32: more memory stays free.** The gateway no longer reserves memory for a PIC, a chip that this board does not have. On one OTGW32 about 107 kB was free at rest, against about 97 kB with RC2 (three starts each, test build beta.840) (ref: TASK-3688).
- **The gateway refuses a new web connection when there is no memory for it.** Before, it restarted. A connection that is broken off early no longer keeps memory until the next restart (ref: TASK-3235).
- **The values on Monitor > Values need less memory for each answer** (ref: TASK-3788).
- **On WiFi: a gateway that is almost out of memory can recover by itself.** When it answers no web request and cannot send values over MQTT either, it connects to WiFi again after about 8 to 10 minutes. If that does not help, it restarts about 8 minutes later. A gateway that still sends values over MQTT is left alone, and so is one that gets no web requests. We tested this on a computer and could not show it on a real gateway (ref: TASK-2038).
- **More internal memory stays free.** The gateway sets aside about 10.8 kB less from the start than RC2, because buffers are smaller or are made only when they are needed. On a board without extra memory the history of the graph takes about 2 kB of that back. Measured on one gateway of each kind with the build just before this one, against test build beta.994, with one start and no web page open: on the Original OTGW with extra memory about 57 kB was free instead of 49 kB, and on the OTGW32 without extra memory about 108 kB instead of 103 kB (ref: TASK-3754, TASK-3767, TASK-3769, TASK-3869).
- **On top of that, about 9 kB more of internal memory stays free on every board.** On one Original OTGW we measured about 67 kB free shortly after the start, against about 58 kB without this change. For the OTGW32 the 9 kB is calculated, not measured. A part of the program now runs from the flash memory, and drivers for flash chips that our boards do not have are left out (ref: TASK-3745).

**Room temperature that you send yourself**

- **A room temperature over MQTT or REST is valid for 5 minutes; it was 6 hours.** SAT no longer goes on for hours with an old temperature when a sensor stops, and the SAT page says when the temperature is too old. The update changes the old setting of 6 hours to 5 minutes once. Any other time you chose stays, and you can choose a longer one with "Sensor max age" (ref: TASK-3771).
- **OTGW32: a room temperature sent to `otgw32/room_temp` goes to the boiler for 5 minutes at most.** After that the thermostat's own value goes to the boiler again; without a thermostat the gateway sends none. A value set with `RT=` stays until `RT=0`, and `otgw32/room_setpoint` has no time limit, as before (ref: TASK-3771).
- **The frost guard no longer starts on an old temperature.** When the temperature falls away while the guard is heating, it goes on until 6 hours after the last reading. A new reading of 7 °C or more stops it, and so does switching that sensor off in the settings. A room temperature that the MQTT broker sends again after a reconnect (a retained message) does not start it or make it last longer (ref: TASK-3771).
- **The solar surplus keeps its 6 hours** and has its own setting, "Surplus max age". At the update it takes the time your gateway had (ref: TASK-3771).

**Bluetooth and wired sensors**

- **To find a new Bluetooth sensor, press Rescan on the Sensors page.** The search then runs until the next restart. Choose the sensor before that restart, or press **Rescan** again after it. The card says why a search does not run. A search needs 72,000 bytes of free memory; with less, the gateway tries again every minute (ref: TASK-3691).
- **No false zero any more.** A sensor that has not sent a temperature, a humidity or a battery level yet no longer shows 0. A temperature or humidity older than 5 minutes is gone too, on the page, over MQTT, in the REST API and for SAT. A sensor that really measures 0 % still shows 0 % (ref: TASK-3858, TASK-3863, TASK-3864).
- **A wrong address for the Bluetooth room sensor is refused with a message.** Before, the gateway stored it, and SAT then got no temperature from that sensor. The sensors of the averaged room temperature get the same check (ref: TASK-3850).
- **The names of your sensors and your SAT markers are safer.** A file with names or markers that you upload is no longer replaced by the older ones. The telnet key `d`, pressed while the gateway starts, can no longer hang the gateway and lose the names. A name longer than 23 characters is no longer cut (ref: TASK-3817).

**Settings**

- **A `settings.ini` that the gateway cannot read is refused.** Before, all your settings went back to their defaults without a word. The page now says why, and your settings stay as they were (ref: TASK-3865).
- **Two saves at the same moment no longer mix,** for example from two browser tabs or from a script. Before, one could be refused, or a setting could get the value of the other one while the gateway said that all was well (ref: TASK-3859).
- **When the settings could not be loaded, the page says so,** with a **Try again** button. Values that were already shown and changes you did not save yet stay on the page. The SAT Settings page does the same (ref: TASK-3822, TASK-3823).
- **SAT Settings: "Boiler capacity" and "Boiler minimum power" show the value that the gateway saved** when the boiler stops reporting its power (ref: TASK-3795).

**SAT**

- **Original OTGW: an old boiler temperature no longer comes back.** After SAT had given the boiler back to the thermostat, because a temperature was missing or the boiler did not answer, it could send the old flow temperature again while hot water ran (ref: TASK-3813).
- **A limit on the burner power no longer stays in force after a boiler fault.** This could happen after a restart with a missing temperature and a fault while hot water ran (ref: TASK-3807).
- **SAT keeps what it learned when you restart the gateway from the web page.** It now saves its state at such a restart, and otherwise at most once every 15 minutes and only when something changed; that spares the flash memory. After a power cut you can lose up to 15 minutes of learning (ref: TASK-3872).
- **A step that could send a fixed 45 °C to the boiler is gone.** It was meant for 2 hours without a new room temperature, and in practice almost nobody could reach it (ref: TASK-3871).

**OTGW32 without a thermostat (master mode)**

- **The gateway sends about one message per second to the boiler; it was up to 10.** Every value still comes in, but less often: the boiler status every 2 to 4 seconds, the flow temperature about every 10 to 15 seconds, most other temperatures about once a minute, and settings and counters of the boiler about every 10 minutes. After a restart it can take some minutes before all values are there. Switching heating, hot water or cooling still goes out in the next message (ref: TASK-3774).
- **A long message interval no longer stops the readings.** With `MI=` at 800 or higher the gateway only read the boiler status, and SAT stopped after a minute (ref: TASK-3773).
- **`HW=A` switches hot water off at once.** Before, it stayed on until the next restart and was off after it. Use `HW=1` to keep hot water on (ref: TASK-3776).
- **`TT=`, `TC=` and `BS=` are refused when the queue to the boiler is full,** without an answer. Before, the gateway answered "done" and could lose the value or send half of it. SAT sends its own setpoint again at its next step (ref: TASK-3860, TASK-3862).
- **Every `TT=0` and `TC=0` tells the boiler that your override has ended.** Before, a second one did nothing, and with a full queue the message was lost (ref: TASK-3860).
- **`CL=` now also switches cooling on, and `C2=` the second heating circuit,** as they already did with a thermostat. `CE=0` and `H2=0` switch them off (ref: TASK-3877).

**OTGW32, every mode**

- **What you set with `HW=`, `SW=`, `SH=`, `UI=` and `VS=` stays in force** when you change the mode of the gateway, and after `GW=R`. Before, it came back only after a restart. When you chose a maximum flow temperature in SAT, SAT sends that one again (ref: TASK-3775).
- **"Set stored response" sets a stored response.** On the web page and over REST it set something else, a response modifier (`RM=`) (ref: TASK-3868).
- **`TP=` (a parameter of the boiler) is no longer confirmed when the queue is full.** SAT uses this command for Immergas boilers, and now sends it again (ref: TASK-3862).
- **A `TT=` or `TC=` right after `GW=2` or `GW=R` is no longer confirmed and then lost** (ref: TASK-3860).
- **A hot water temperature that you set with `SW=` stays when the boiler does not know that message.** Before, the gateway forgot it, also the stored value. When the boiler refuses the value itself, it is still cleared (ref: TASK-3886).
- **A typing error in `UI=`, `KI=`, `CR=`, `CM=`, `AA=`, `DA=` or `TP=` is refused and changes nothing.** Before, a text counted as 0: `TP=` could write a 0 to a setting of your boiler, and after `UI=abc` a gateway without a thermostat no longer asked the boiler for its status. `UI=` no longer stops the messages that every boiler must know (ref: TASK-3876).
- **"Set stored response" gives the thermostat the value that you typed.** Before, a value without a letter was read as a decimal number, so `0100` became `0064` (ref: TASK-3876).
- **The ventilation settings now reach the ventilation unit.** Before, they were stored but never sent. A thermostat that sends its own ventilation message keeps control. The two bypass settings have a row under Settings, OT-Direct (ref: TASK-3877).
- **An outside temperature that you set with `OT=` also replaces the one that the thermostat sends to the boiler** (ref: TASK-3878).
- **`RR=` refuses a text or a number above 255.** Before, `RR=abc` sent request 0 and `RR=257` sent request 1. A request that the boiler does not answer is sent again, three times in all (ref: TASK-3878).

**OTGW32 on a network cable.** We have no gateway with a cable, so this was tested on a computer only.

- **At a start the gateway looks for a network cable first.** It looks for at most 5 seconds, and then waits at most 10 seconds for an address. With a cable that works, WiFi does not start. The messages to the boiler go on during the wait. An OTGW32 without the network chip and the Original OTGW do not wait (ref: TASK-3339).
- **A cable that is back but gets no address leads to one restart** before the gateway opens its own WiFi network. The gateway resets the network chip after about 1 minute and restarts about 2 to 3 minutes after the cable came back. This also works for a cable that the gateway had given up on. It does not restart when the cable stays out, when WiFi is connected, or after three restarts by the network checks (ref: TASK-3832, TASK-3851).
- **An address that the router takes back while the cable stays in is noticed at once,** instead of after 2 minutes (ref: TASK-3832).
- **A cable with a bad contact no longer switches back and forth.** After a lost cable the gateway goes back to it only when it has been good for 30 seconds. A cable that is lost three times in 30 seconds is left for WiFi, or for the WiFi setup page when no WiFi is saved (ref: TASK-3485).
- **A gateway that crashes twice in a row leaves the network cable off.** It counts a crash within two minutes after a start. The gateway then uses WiFi, so that it does not keep restarting. Switch the power off and on to use the cable again (ref: TASK-3339).
- **A gateway on a cable that has almost no memory, answers no web request and cannot send over MQTT either restarts by itself** after about 10 minutes, at most three times in a row. A gateway that gets no web requests is left alone (ref: TASK-3838).
- **One damaged message from the network chip no longer stops the reception.** We do not know whether this ever happened to a user (ref: TASK-3846).
- **The page `/api/v2/device/info` shows more about the cable:** the state of the cable (`eth_cable_log`), when real traffic last came in (`eth_traffic_log`), what was wrong in the network chip before a reset (`eth_chip_bad`), and whether such a reset had to wait for memory (`eth_link_log`) (ref: TASK-3831, TASK-3790).

**Web page and WiFi**

- **A page or request no longer hangs when your browser uses the port of a connection that was closed less than two minutes ago.** The gateway opens a new connection at once, as long as the browser numbers its connections upwards. Windows and Linux did in our test; a Mac, a phone and a tablet were not tested. This was one cause of a page that now and then did not load, not the only one (ref: TASK-3812).
- **The outside temperature of the weather service is no longer valid when it is an hour old.** The last value and its age stay visible in the REST answer, and MQTT no longer repeats it (ref: TASK-3856).
- **The gateway no longer keeps graph values of a simulation or of a replayed recording** (ref: TASK-3855).
- **The notice about a new version can name a release candidate,** for releases that are published with such a name (ref: TASK-3824).
- **For keyboard and screen reader users:** the focus stays on a visible button after you save a location or answer the question about remote telemetry, and a screen reader reads the notice about the board type (ref: TASK-3819).
- **`/api/v2/device/info` shows with `wifi_stored` whether a WiFi network is saved,** without its name or password. A network that you type on the setup page now counts at once (ref: TASK-3791).
- **The telnet keys `u` and `o` no longer write a pin that the board uses itself.** On the OTGW32 that was the reset line of the network chip. When the keys do nothing, the console says why (ref: TASK-3884).
- **The graph goes on while the page is in a background tab.** The page then collects the values about every 45 seconds. Before, the SAT lines stopped after 2.5 minutes. After sleep, the page fills the gap from the history of the gateway where it can; the gateway keeps no history of wired sensors and of the hot water temperature (ref: TASK-3854).
- **The room and outside temperature on the web page no longer jump to 0.0** when the boiler confirms a value that was written to it, and puts 0.0 in that answer. Only the page changed, not the values on MQTT. The boiler fault "Air Temperature" is now called "Air Pressure Fault" (ref: TASK-3880).
- **Advanced > Debug says whether the gateway has a WiFi network saved,** also while it is on a cable. It does not name the network (ref: TASK-3791).
- **The File Explorer asks first** before it clears the WiFi network, restarts the gateway or deletes a file. Before it flashes a PIC, it names the file, the version on the PIC, the version in the file and the risk (ref: TASK-3840).

**Registration of your gateway**

- **You can register your gateway, once and again after each firmware update.** This helps us to see how many gateways are in use, and with which firmware and hardware. The web page asks you first: in the first setup, or with the button **Register gateway** at the top of the page when your gateway is already in use. **Nothing is sent before you answer that question.** The switch is on when you open the question; switch it off there if you do not want this (ref: TASK-3835).
- **What your browser then sends:** the firmware version and the board type, the ESP32-S3 type and memory size, Wi-Fi or cable, whether the board has a network port, your location rounded to about 11 km if you set one, whether remote telemetry is allowed, and the gateway ID. No heating data is sent, and the gateway itself does not make this connection.
- **What else the server sees and keeps:** it sees your internet address, your operating system, and the type, version and language of your browser. It keeps the list above with the time of each report. Its request log keeps the time, the browser and operating system, and the result for about 7 days, without your internet address. The connection passes through Cloudflare, which can read it and sees your internet address too.
- **This is pseudonymous, not anonymous.** The gateway ID cannot be turned back into the MAC address. Remote telemetry uses the same ID, so a registration and the recordings of the same gateway can be linked. Remote telemetry itself is separate and stays off until you say yes.
- **Where the switch is:** Settings > System > Gateway registration, on every board. Switching it off stops new reports; it does not remove earlier ones.
- **How long it stays:** a registration is deleted 24 months after its last report. To have it removed earlier, first turn off the registration, and remote telemetry too if you use it. Then send the gateway ID, shown on the same page, to `number3nl` in a private message on Discord. All data under that ID is deleted within 7 days. Do not post the ID in public. The manual has the full text in chapter 3, "Gateway registration".
- **The registration card keeps the switch off** when you close it and open it again, or when the gateway could not save your choice. When you switch it off just as the page is about to send a report, that report is not sent any more (ref: TASK-3835).

**Remote telemetry (off unless you say yes)**

- **Every gateway makes its gateway ID at the first start,** also a board without extra memory and a gateway that does not use remote telemetry. Making the ID sends nothing and does not switch remote telemetry on. A gateway that already has an ID keeps it (ref: TASK-3833).
- **Serial numbers of sensors: read this if you turned remote telemetry on.** Recordings made with RC2, beta.855 or older can contain the serial number of a temperature sensor when that number has only digits. The text on the Remote telemetry page said that these numbers are removed, but the filter missed this case. This build removes them, for wired sensors and for the Bluetooth sensors in your settings, and also the short form of the number that the old topic format uses. Recordings that were already sent are not changed. They are deleted after 30 days. If you want yours deleted earlier, first turn off remote telemetry, and the gateway registration too if you use it. Then send the gateway ID from Settings > System to `number3nl` in a private message on Discord. We then delete all data under that ID within 7 days (ref: TASK-3793, TASK-3820).
- **A recording no longer holds the debug lines that say for every value whether it goes to MQTT.** Those lines were most of the debug text, so the gateway needs fewer uploads. Telnet still shows them (ref: TASK-3892).
- **A slow or hanging upload should no longer cost records,** as long as there is room in the memory for them (ref: TASK-3890).
- **A record leaves the memory of the gateway only when the server confirms that it is stored.** When the server refuses a record, the gateway tries it again after about 5 minutes and once more after about 10. Only a third refusal drops it (ref: TASK-3893).
- **After a failed upload the gateway waits at most 10 minutes before it tries again.** Before, that could grow to 4 hours. A gateway that was paused on the server also goes on within 10 minutes (ref: TASK-3895).

**Updating, tools and manual**

- **What the gateway remembers during a restart, such as the reason, has a fixed place in every version from now on.** So a later version can still read it after an update (ref: TASK-3848).
- **For users of the script `flash_esp.py` in the source code:** `--download` works again with a 2.x release, and the script says before it writes what will be lost (ref: TASK-3866).
- **Manual corrected: the OTGW needs its own power supply.** Older 2.x manuals said that the OpenTherm wires power the OTGW. That is wrong. Look at the power socket, not only at the version number: an Original OTGW with a USB socket on the OTGW board (version 2.3 and later, also 2.12 and 2.13) needs 5 V on that socket, an older one with a round power socket needs 19 to 24 V DC, and an OTGW32 needs 5 V over USB-C. On an Original OTGW, do not use the USB port of the WiFi module while it sits in the board.
- **Manual corrected: an outside temperature that you send to SAT is valid for 1 hour.** The manual said 10 minutes. The examples for Home Assistant now repeat the value every minute, so that SAT keeps it when the temperature does not change (ref: TASK-3897).

There were also changes to our own tests, test switches and build tools; you do not notice those.

Do you come from RC2 or later? Then these notes are enough. From an older version, also read [the notes of RC2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.835). From beta.750 or older, also read [the notes of RC1](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.767) (network cable, WiFi setup, update page).

## How to update

Save your settings first.

- **From RC2 or another 2.0.0 beta (beta.522 or later):** open `/update`, give it the flash zip and press **Update**. Your settings are kept. Not on a DIYLESS board. On a network cable, read the next section first. **With an ESP32-S3 module with extra memory:** RC2 and older search for Bluetooth sensors all the time, and the update of the web files can then fail. Switch BLE off, restart the gateway, update, and switch BLE on again if you use it.
- **From beta.504 or older:** one USB step first, `flash_otgw --migrate --host <ip>`. DIYLESS boards: see "DIYLESS boards".
- **From 1.x:** fit a LOLIN S3 Mini in place of the Wemos, then flash over USB with `flash_otgw`.
- **Over USB with the flash tool, option 1 (Update),** the WiFi login is kept and all other settings are reset. Put your `settings.ini` back afterwards.

**Was a filesystem update on RC2, beta.855 or an older beta cut off, and does the gateway now show the updater page?** Upload the firmware of the version it had there first, and leave the power on. That version then puts your settings back, and after that you can install this build. With this build at once, or after a power cut, the gateway can start with default settings. The firmware is the `.ino.bin` file in the flash zip of that version, on the [releases page](https://github.com/rvdbreemen/OTGW-firmware/releases). From beta.861 on every public version keeps your settings at the same place during an update, so this build can find them, as long as the power stays on. We compared those places in the program files; we have not tried it on a gateway.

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

Since RC2 (beta.835):

- **A room temperature that you send over MQTT or REST is valid for 5 minutes; it was 6 hours.** Let your sensor repeat its value, for example every minute, also when it did not change. A sensor that sends only on a change loses its place while the room is steady. The manual has a Home Assistant example that also stops when the sensor itself is dead. Do not send the value retained. Did you choose 6 hours on purpose? The gateway cannot see that, so the update changes it once; set it again with "Sensor max age".
- **OTGW32: a room temperature sent to `otgw32/room_temp` goes to the boiler for 5 minutes at most.** Repeat it as well. A retained `otgw32/room_temp`, the copy the broker sends after every reconnect, is ignored: after a restart the first new message counts.
- **OTGW32 without a thermostat: values come in less often.** The gateway sends about one message per second. The message interval (`MI=`) has a new default of 1000 ms. A stored 100, the old default, becomes 1000 once at the update; any other value stays, and a value above 1000 works as 1000. Do your automations need new values faster? Set the interval back to 100 after the update.
- **OTGW32 without a thermostat: `HW=A` switches hot water off.** Send `HW=1` to keep it on.
- **OTGW32, your own scripts and automations:** `TT=`, `TC=`, `BS=` and `TP=` can now stay without an answer when the queue to the boiler is full. Send the command again after a few seconds.
- **Bluetooth sensors without a choice:** if you never chose a sensor, the gateway does not search after a restart. The Sensors page then shows no fresh values, and Home Assistant counts 0 Bluetooth sensors. Press **Rescan** and choose your sensor: as the room sensor, for an area, or by giving it a name.
- **Your own scripts that read `GET /api/v2/sat/ble/discovery`:** without a chosen sensor, send `POST /api/v2/sat/ble/rescan` once after each restart. The new field `scan_state` says whether the search runs, and if not, why. `temp`, `hum` and `battery` are left out when there is no valid value; before, they were 0.
- **Your own scripts for SAT:** `sensor_max_age` is 300 by default, was 21600, and now concerns only the room temperature. The solar surplus has its own value, `pv_surplus_max_age`, 21600 by default. New in the SAT status is `external_temp_expired`: true when the room temperature that you sent is too old.
- **Your own scripts that read the outside temperature:** `outside_temperature.valid` becomes false when the weather value is an hour old.
- **Your own scripts that copy settings:** `GET /api/v2/settings` has three new keys, `statistics`, `statisticsasked` and `statisticsreported`. A POST of the first or the last one needs `source`; without it the answer is status 400. So a copy of your settings that you send back cannot switch the registration on or off.
- **MQTT and Home Assistant: `supports_pump_control` now means what it says.** It was `ON` when the boiler does not allow it; it is now `ON` when the boiler allows it. The name stays the same, so an automation goes on without an error but works the other way round: swap `ON` and `OFF` (ref: TASK-3885).
- **MQTT and Home Assistant: `supports_remote_reset` is now `supports_remote_water_filling`,** and it is also turned around. It is about filling the heating system with water, not about a reset. `ON` now means that the function is available or that the boiler does not say; `OFF` means that it is not available. The gateway removes the old entity from Home Assistant; its history does not move to the new one. The old 1.x topic names (setting `mqttuselegacyottopics`) do not change, so they say the opposite of the new ones (ref: TASK-3885).
- **OTGW32, your own scripts:** `UI=`, `KI=`, `CR=`, `CM=`, `AA=`, `DA=` and `TP=` give an error for a text or a wrong number. The value for a stored response over REST (`action=sr`) is always read as hexadecimal.
- **OTGW32 without a thermostat: `CL=` and `C2=` now switch cooling and the second heating circuit on.** Before, the boiler got only the value.
- **OTGW32 with a ventilation unit: check the ventilation settings before you update.** A setting that is already on sends a real command to the ventilation unit after the update. The two bypass settings are not on the page of an older version: open `/api/v2/otdirect/settings` on your gateway to read all four (`vent_enable`, `open_bypass`, `auto_bypass` and `free_vent_enable`), or look under Settings, OT-Direct, right after the update. They are off by default, and with all four off nothing changes.
- **OTGW32 with a solar storage unit: the gateway no longer asks for its status by itself,** because that request also told it to switch off. Without a thermostat that asks for it, the status is no longer updated.
- **OTGW32, your own scripts:** `RR=` gives an error for a text or a number above 255.
- **Modules with octal flash (such as the ESP32-S3-WROOM-2) are not supported.** No board that we support has one (ref: TASK-3745).

From a version before RC2:

- **From beta.823 or older, your own scripts:** `POST /api/v2/settings`, `POST /api/v2/sat/settings/<name>` and `POST /api/v2/otdirect/settings` answer with status 400 when a whole-number setting gets other text. `5.0` is accepted as 5. `5.7` was read as 5 and is refused now; `1.000` is refused too. Over MQTT such a value is ignored without an answer. If you only use the web page you notice nothing.
- **From beta.823 or older, your own scripts for SAT:** the REST routes for the target, the room, outdoor and area temperature and the PV surplus answer with status 400 for a value with a comma. Before, `"20,5"` for the target was stored as 20. Send `20.5`.
- **From beta.823 or older, OTGW32, your own automations over MQTT:** `otgw32/room_temp` and `otgw32/room_setpoint` take only a number without a unit, such as `21` or `21.5`, with a point for the decimals. `20,5` was read as 20 and `21.5 °C` as 21.5; both are ignored now.
- **From beta.813 or older, OTGW32 in master mode with a thermostat on the wires:** the gateway now changes to gateway mode at the first message of the thermostat, also when you chose master mode yourself. To keep master mode, first switch off "Enable slave (thermostat) passthrough". Then choose master mode, or press "Switch to master" when master mode is already chosen, and save. The thermostat then gets no answer.
- **From beta.777 or older, your own scripts:** when an answer does not fit in memory, a read now gets status 503 and an action gets status 500, or the connection is closed. Before, both could get status 200 with half an answer. Ask again after a 503. After a 500 the action may already have been done, so check first.
- **From beta.777 or older, SAT boiler power:** a value that the boiler reports replaces your own "Boiler capacity" and "Boiler minimum power". You cannot change that value on the page while the boiler reports it.
- **From beta.777 or older, your own scripts:** `POST /api/v2/settings` and `POST /api/v2/sat/settings/<name>` now answer with status 400 when the value for a decimal setting is not a number. Before, `55abc` was accepted.
- **From beta.767 or older:** the SAT energy counters and the gas estimate rise faster since beta.774. In the energy graphs of Home Assistant you cannot compare the days before and after the update. The gas sensors in m3/h do not change.
- **From a beta older than beta.732:** the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once. Read the beta.732 notes.
- **From 1.x:**
  - ESP32-S3 only; first install over USB.
  - Pin numbers differ: set the Dallas, S0 and output pins again after you restore a 1.x `settings.ini`.
  - The default MQTT unique id contains the MAC address, and the new module has another one. Restore your 1.x `settings.ini`, or copy the unique id. Home Assistant still creates new entities after a move from 1.x, because 2.x builds the entity ids differently; the old ones stay until you remove them. We read this in the code and did not try it with a real Home Assistant.
  - The default hostname is `OTGW2` for new installs and after a settings reset.
  - The classic web interface is gone; the file explorer is the recovery page.
  - Port 25238 is off by default, as in 1.x. Switch it on if you use OTmonitor or the Home Assistant `opentherm_gw` integration.

The breaking changes since 1.x are in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.999/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **With the web page open, a request can be refused for lack of memory.** The page asks again, but it can still miss an answer. When memory stays short, the values on Monitor > Values can stand still for about 6 seconds. The gateway did not restart in our tests with RC2 (ref: TASK-3710, TASK-3788).
- **Now and then a request gets no answer for some seconds, and a new try works.** We repaired one cause, a port that your computer uses again within 2 minutes. The repair works only when your computer numbers its connections upwards. Windows and Linux did in our test. A Mac, a phone, a tablet and several devices behind one proxy were not tested. There can be other causes (ref: TASK-3812).
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Requests then fail and parts of the page can stay empty. The page now asks again and no longer takes half an answer for a complete one, but the memory is still tight (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for a while and then come back.** In older betas this took 1 to 4 minutes. With test build beta.783 we saw it once on a second OTGW32, for 47 seconds, in 1 of 8 restarts. With the later test builds beta.787 and beta.797 we did not see it again, but that does not prove that it is gone. The cause is not found (ref: TASK-3704).
- **Boards without extra memory: when all memory is used up, the gateway can still restart.** One way in which this happened, a new web connection with no memory left, is repaired in this build. We cannot promise that no other way exists (ref: TASK-3235).
- **Boards without extra memory: after the memory was almost all used up, the gateway can be silent for one to two minutes and then come back.** In a test on one OTGW32 we took away most of the memory on purpose, with a heavy web load. The gateway did not restart. Its log connection (telnet) then stayed silent for about 1.5 to 2 minutes after we gave the memory back: in 4 of 5 runs with beta.861 and in 2 of 5 runs with beta.855. We did not repeat this test with this build, and nothing in this build is meant to repair it. The cause is not found (ref: TASK-3704).
- **A gateway that runs out of memory again and again restarts each time.** The limit of three restarts in a row starts again after an hour of normal work. Do you see the restart reason "Ethernet: app starved, no progress" or "WiFi: app starved, no progress" more than once? Then please send us a capture. The restart on a cable was only checked in computer tests (ref: TASK-3838, TASK-2038).
- **After a longer WiFi outage the gateway can come back late.** On one OTGW32 the network was blocked for 12 minutes, with beta.895. The gateway answered again about 5 minutes after the block was gone. It tries your WiFi only once every 5 minutes then. This build has no repair for it (ref: TASK-3881).
- **Boards without extra memory: the free memory can become very low for a short time.** We saw this on one OTGW32, on beta.641 and again on beta.823, there during a test with small web requests. The gateway did not restart. The cause is not found.
- **Home Assistant can show ventilation or solar values that your boiler does not have,** for example ventilation that is always off. The gateway also passes on empty answers of the boiler. We read this in the code (ref: TASK-3879).
- **OTGW32: a thermostat that is connected later is followed now, but we tested that on a computer only.** If the gateway stays in master mode with a thermostat connected, check the wiring and the power of the thermostat, and check that "Enable slave (thermostat) passthrough" is on. If it was off, switch it on and restart the gateway. If that does not help, restart the gateway with the thermostat connected and tell us (ref: TASK-1728).
- **OTGW32 on a cable: the gateway dropping off the network completely has been seen.** We could not repeat it. The reset of the network chip and the restart for a cable without an address may help, but we do not know that (ref: TASK-3740).
- **OTGW32 on a network cable: after the cable comes back without an address, the gateway can be out of reach for about 3 minutes,** because its own WiFi network opens only after the restart. A router that needs longer than 2 minutes to start can cause one needless restart. The heating control stops for about half a minute during a restart. We calculated these times from the code (ref: TASK-3832).
- **OTGW32 on a network cable: all network services can stop at the same moment,** the web page, MQTT and telnet, and the gateway does not come back by itself. There were reports of this on older betas. The cause is not known. This build repairs some causes that we found in the code, but we cannot say that this problem is gone (ref: TASK-3628).
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known (ref: TASK-3325, TASK-3515).
- **A gateway can stop during its start and then restart by itself.** We saw this twice. The cause is not known and there is no repair yet. If it happens to you, please send a capture (ref: TASK-3142).
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards" (ref: TASK-3650, GitHub #738).
- **OTGW32 on a network cable, without a saved WiFi network: the WiFi setup page closes when the cable has been good for 30 seconds, also when you are using it.** The gateway's own web page can then stay away for up to 2 minutes. Finish the setup with the cable unplugged. We found this in the code and in computer tests; nobody has seen it on a gateway (ref: TASK-3485).
- **OTGW32 with a network chip: after two crashes in a row the network cable stays off until you switch the power off and on.** Every crash within two minutes after a start counts, whatever its cause. A restart or an update does not switch the cable on again. A gateway without a saved WiFi network can then be reached only over its own WiFi setup network. The telnet log says `Ethernet is off` when you connect (ref: TASK-3339).
- **OTGW32 on a network cable: an update over USB with `--migrate --host` can be refused by the flash tool.** It then compares the address of the cable with that of the chip, and these are not the same. Nothing is written. We read this in the code and did not try it. From beta.522 or later, use the update on the web page instead. On a cable that takes two passes, see "A gateway on a network cable with no saved WiFi". For a gateway on a cable with an older build we have no tested way yet: ask us first (ref: TASK-3814).
- **Windows: `flash_otgw.bat` can say "Flash complete" while the flash failed.** This can happen when esptool, the program that writes the firmware, itself crashes. After a flash, always check that the gateway shows the new version. If it does not, flash again (ref: TASK-3789).
- **Original OTGW: the flow temperature that SAT asks does not always reach the boiler.** The gateway can only pass it on when the thermostat sends its own setpoint. With one user the thermostat stops sending it for long periods, and the boiler then very likely keeps the last value it received, which can be too high or too low. SAT shows a warning when this happens; the repair is not built. Watch your flow temperature when you start to use SAT (ref: TASK-3602, GitHub #709).
- **SAT cannot keep control of the boiler with some thermostats.** SAT needs the flow temperature of the boiler. When the thermostat never asks for it and leaves the gateway no room to ask, SAT gives the boiler back to the thermostat, normally within about 6 minutes after a start. This goes for the Original OTGW, and for the OTGW32 in gateway mode. We read this in the code (ref: TASK-3779).
- **OTGW32: after a room temperature from `otgw32/room_temp` has ended, the boiler may go on with the last value.** OpenTherm has no message to take a value back. We did not check what boilers do (ref: TASK-3771).
- **OTGW32 without a thermostat and without SAT: the Home page can keep showing an old room temperature.** A room temperature that you send over MQTT ends 5 minutes after the last message. The Home page then keeps showing the last value until you reload the page or open Monitor > Values. The graph and Monitor > Values do show that the value has ended. We read this in the code; it was not measured in a browser (ref: TASK-3826).
- **The frost guard works only while no thermostat is connected and SAT does not control the boiler.** It also needs a room temperature, from the chosen Bluetooth sensor or sent over MQTT or REST; without one of at most 5 minutes old it does not start. It starts at 6 °C or lower and stops at 7 °C. Do not rely on it as your only protection (ref: TASK-3772, TASK-3780).
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **When memory is short, a SAT value can be missing or old in Home Assistant for some minutes.** The gateway normally sends it again within 7 to 11 minutes. An entity that could not be announced to Home Assistant can stay away for about a day; a restart of the gateway announces it again. We read this in the code (ref: TASK-3705).
- **A request for the settings can fail when a setting changes at that moment.** The gateway then breaks the answer off on purpose, so that you do not read wrong settings. The settings page asks again by itself, so you should normally notice nothing there. Your own script gets a broken connection and has to ask again (ref: TASK-3698).
- **Did you type a decimal comma in an older beta? Check those settings.** Before beta.813 a value such as `0,69` was not stored as typed, without a message. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. The update does not correct a value that was stored wrong before (ref: TASK-3733).
- **Your own scripts: `POST /api/v2/sat/markers` still reads `5,5` as 5.** Use a decimal point there. The same goes for `POST /api/v2/sat/sim/event`, which only works while the SAT simulation is on (ref: TASK-3811).
- **Temperatures and the location over MQTT: use a decimal point; a value with a comma is ignored.** This goes for a room, outside or target temperature for SAT, for a latitude or longitude, and on the OTGW32 for `room_temp` and `room_setpoint`. The old value stays (ref: TASK-3811).
- **A filesystem update on RC2, beta.855 or older that was cut off: do not install this build at once.** Upload the firmware of the version it had first, see "How to update". Otherwise the gateway can start with default settings. We read this in the code.
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The small updater program does not use the fixed address; it asks your router for one. The page then says "The updater did not answer at this address within a minute". Nothing has been written at that moment. Choose one:
  - Go back: remove the power and connect it again. The old firmware starts, on the fixed address.
  - Finish the update: look up the gateway's new address in your router and open it. You see a page named "OTGW safeboot". Unpack the flash zip and upload the `.ino.bin` file there, not the zip itself. The gateway then returns on its fixed address. Open `/update` there and choose the flash zip again; now only the web files are installed.
  - Update over USB.

  Do not remove the power while a file is being uploaded.
- **With a hostname longer than 23 characters, the updater's own WiFi network is expected not to appear.** You need that network when you update a gateway that has no saved WiFi or cannot reach it, for example with the cable steps above. We have not tested this. What to do: before you update, make the hostname 23 characters or shorter. The default name `OTGW2` is fine. Are you already waiting for that network, then remove the power and connect it again: the old firmware should start. Or update over USB (ref: TASK-3735).
- **OTGW32: a thermostat that sends nothing for more than 30 seconds** shows as disconnected in gateway and monitor mode, until its next message. We have not tried this with a real thermostat (ref: TASK-3732).
- **OTGW32: "OT bus offline" can appear and disappear many times an hour.** Two testers saw this in master mode. The gateway reports it after one missed answer of the boiler. The entity in Home Assistant can then go off and on (ref: TASK-3734).
- **OTGW32: when the WiFi was lost, the time between two messages to the boiler was once slightly too long.** In a test of 11 minutes without WiFi with beta.823 it was 1.193 seconds once; the OpenTherm specification allows 1.15 seconds. We do not know if it happened during the loss or when the WiFi came back. In a test of about 3.5 minutes without WiFi it did not happen. The gateway kept talking to a simulated boiler, did not restart, and came back by itself within half a minute after the WiFi returned. The cause is not known, and this build has no repair for it. With RC2 we tested 3 minutes without WiFi, and there the longest time was 1.135 seconds; the long test was not repeated.
- **OTGW32: the display can show the normal pages again while the WiFi setup page is still open.** The setup network still works. We read this in the code (ref: TASK-3728).
- **A saved setting may not be stored.** On a test OTGW32 1 of 71 saves in the SAT settings was not kept, about a minute after an update. The page showed the new value, the gateway kept the old one. We could not repeat it and do not know the cause. This build repairs one way in which a change could get lost, but we do not know if that was the cause here. After you save something important, load the page again and check the value (ref: TASK-3795).
- **The first setup can show that it is done while a setting was not saved,** and some screens wait without a message when the gateway does not answer. After the setup, load the page again and check your settings. We read this in the code (ref: TASK-3796).
- **With the keyboard only: at most steps of the first setup the focus still jumps to the top of the page.** We measured this in a browser with a simulated gateway (ref: TASK-3830).
- **The rule "location before remote telemetry" is in the web page only.** A program that uses the API can still switch remote telemetry on without a location (ref: TASK-3342).
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **Boards without extra memory: switching the weather fetch or a webhook on later can fail** when the free memory is too broken up. The gateway tries again every minute. If it still does not work, restart the gateway. `/api/v2/device/info` shows it as `webhook_task_failed` (ref: TASK-3690).
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash. `/api/v2/device/info` then shows "USB reset (host)" as the last reset.
- **The built-in update from the web page can stop halfway.** If it does, upload the flash zip on `/update`, or flash over USB (ref: TASK-3469, TASK-3470).
- **While Bluetooth is searching, WiFi can lose packets** and an update of the web files can fail. RC2 and older search from every start on a board with extra memory. This build searches only when you chose a sensor or pressed **Rescan**. Before an update: switch BLE off, restart the gateway, then update, and switch BLE on again after it. The restart is needed: switching BLE off does not stop a search that already runs (ref: TASK-3126).
- **With remote telemetry on**, the answer to a command sent over port 25238 can be part of the recording (ref: TASK-3210).
- **With remote telemetry on, some sensor numbers can still be in a recording:** the number of a Bluetooth sensor that is no longer in your settings, when it is written without colons and has only digits, and a name of only digits that you give to a Bluetooth sensor yourself. Remote telemetry is off by default, and you can switch it off at any time (ref: TASK-3793, TASK-3827).
- **With remote telemetry on, a recording can have gaps.** On an Original OTGW with extra memory and a test load that is heavier than normal, 5 pieces were lost in about 3 minutes in which the server could not be reached, and a backlog did not get smaller. The gateway itself went on working.
- **Shortly after you fetch a newer PIC firmware file, the question before the flash can still show the old file version.** Reload the page first to see the right version. We read this in the code (ref: TASK-3840).

## What was tested, and what not

**With this build (beta.999)**

- **Original OTGW with an ESP32-S3 module and extra memory, 15.8 minutes with the web page open:** no restart and no crash, and MQTT was connected at all 96 checks. All settings stayed the same. Remote telemetry sent its recordings without a failed upload. The lowest free memory was about 51 kB.
- **OTGW32 without extra memory, without a boiler or a thermostat, 15 minutes with the web page open:** no restart and no crash, no answer missed, and MQTT stayed connected. All settings stayed the same. The lowest free memory was about 106 kB.
- **What 15 minutes does not show:** the work that the gateway does only after it has run for an hour. That was not tested on this build.
- **Update over WiFi from RC2 (beta.835) straight to this build, on the Original OTGW:** the settings were kept. Only the changes under "Breaking changes" and the new settings were different. The OTGW32 was updated from the build just before this one, not from RC2; its settings stayed the same.
- **Three minutes of writing files under load, on both gateways:** every file and every setting was read back correctly, and there was no restart. On the Original OTGW all 1643 answers of the PIC came through complete.
- **A second update of the firmware and the web files under load, on both gateways:** good, without a crash.
- **On a computer:** 22 test files for the build and the memory change, all good.

**With the build just before this one (beta.999+0cbe961), and not repeated with this build**

That build differs only in the memory change of TASK-3745.

- **OTGW32, ventilation settings, with a simulated boiler:** each of the four settings sent only its own command, and with all four off the message carried no command. The gateway did not ask for the solar storage status by itself.
- **OTGW32, commands, without a boiler:** after `CL=` and `C2=` the message to the boiler asked for cooling and for the second heating circuit, and after `CE=0` and `H2=0` no longer. `RR=` refused a text and a number above 255, and sent a request without an answer three times.
- **The two changed MQTT values, on the Original OTGW:** `supports_pump_control` went from `OFF` to `ON`, `supports_remote_water_filling` came in place of `supports_remote_reset`, and the old name and its Home Assistant entry were gone from the broker.
- **On a computer:** 34 test files for the last five changes before the memory change, with 766 tests, all good and 2 skipped.

**With test build beta.944, on one OTGW32 without extra memory, a boiler or a thermostat, and not repeated with this build**

- **It ran for 15 minutes:** no restart, no crash, no answer missed, and MQTT was connected at every check. Then every page was opened once, without an error.
- **A `settings.ini` that cannot be read:** a file with everything on one line and an empty file were both refused with a message, and all settings stayed the same. After the file on one line we also restarted the gateway: the settings were still the same. The normal file was accepted.
- **A wrong address for the Bluetooth sensor:** refused with a message; the stored value did not change.
- **"Set stored response":** the value came up as a stored response, not as a modifier.
- **What SAT learned, with a simulated boiler:** it was saved at a restart from the web page and was there again after it. We did not show the limit of once every 15 minutes on a gateway.
- **Three page loads at once, after 10 restarts:** no restart and no refused MQTT message. The lowest free memory was 20 kB.

**With the public betas since RC2.** Their tests are not repeated with this build. The main results:

- **Memory:** 80 connections that were broken off cost 44 bytes with beta.861 and 14,440 bytes with beta.855, on one Original OTGW.
- **Two saves at the same moment, on one OTGW32:** wrong in 5 of 5 rounds with beta.895, good in 5 of 5 with test build beta.923.
- **An old room temperature, on one Original OTGW and one OTGW32:** the value ended after about 300 seconds, and an old value from the broker no longer switched the frost guard on.
- **The pace of the messages, on one OTGW32 without a boiler, 10 minutes:** the longest time between two messages was 1.06 seconds.
- **A full queue to the boiler, on one OTGW32:** `BS=`, `TT=` and `TP=` got no answer and nothing was sent.
- **Registration with the real server:** one gateway was registered from a browser. The server got only the data listed above. After we switched it off, the page said "Off. Nothing is sent."
- **Almost no memory left, on one Original OTGW:** the gateway answered 0 of 90 web requests in 30 minutes and did not recover by itself; it answered again when the memory was free. So the new recovery is not shown on a real gateway. The control went on during that time.

The full lists are in the notes of [beta.934](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.934) and [beta.855](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.855).

**Not tested on a real unit**

- A long run of this build, and real OpenTherm traffic with a real thermostat, boiler or heat pump.
- Everything with a network cable or a W5500 network chip: we have no gateway with a cable. That goes for the wait at the start, the restart for a cable without an address, a crash during the start of the cable, and the two-pass update.
- Registration: a second visit to the page, a report after a firmware update, the question in the first setup, and a phone.
- Bluetooth sensors: the limit of 5 minutes, a sensor that really measures 0 %, and what SAT does without a value.
- The outside temperature of the weather service that gets too old, and the recovery of a gateway that is almost out of memory.
- A start with the WiFi itself switched off, and a Bluetooth start close to the limit of 72,000 bytes of free memory.
- What a boiler does when the gateway stops sending the room temperature.
- The advice for a filesystem update that was cut off.
- The DIYLESS protection on a real DIYLESS board, the WiFi setup page on a board without extra memory, the live link on a real phone, a real screen reader, and WiFi or MQTT that stays away for longer than 5 minutes with this build.
- The Dutch, German, Italian and Greek texts were not read by a native speaker.
- We have no report from a user about this build yet.
- OTGW32: `SW=` with a boiler that does not know the hot water setpoint. We tested it on a computer only (TASK-3886).
- How Home Assistant itself shows the two changed MQTT values (TASK-3885).
- The telnet keys `u` and `o` with an output pin that is in use (TASK-3884).
- Remote telemetry with an upload that really hangs, on a gateway. We tested it on a computer; in the run on a gateway no upload failed (TASK-3890).
- OTGW32: the new behaviour of `CL=`, `C2=` and the ventilation settings with a real boiler, ventilation unit or solar system (TASK-3877).
- OTGW32: `OT=` with a thermostat that sends an outside temperature itself, and `RR=` with a boiler that answers. We tested both on a computer only (TASK-3878).
- Switching remote telemetry off (TASK-3769).
- This build after a power cut, and on an ESP32-S3 module with 8 MB of extra memory (TASK-3745).

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
