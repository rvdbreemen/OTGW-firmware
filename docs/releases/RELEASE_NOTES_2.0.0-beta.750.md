# OTGW-firmware v2.0.0-beta.750

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. It has known problems, listed below. It ran for 60 minutes on one test gateway (an OTGW Classic with an ESP32-S3) without a restart or a crash; a long run has not been done. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

Two hardware configurations are supported, with one flash zip: the OTGW Classic with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now does not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This beta changes four SAT control rules, see "SAT" under "What is new". If you do not use SAT, nothing changes for you there.

## What we ask you to try

- Run it as your normal gateway for some days and tell us if it restarts, drops off the network or stops talking to the boiler.
- **OTGW32 or another board without extra memory:** switch on a webhook or the weather fetch while the gateway runs. Does it start working within a few minutes? And load the web page a few times after a restart: is the gateway unreachable, and for how long?
- **Wired connection:** does the gateway stay reachable for days, and does it keep its DNS server?
- **SAT users:** watch whether the boiler flow temperature follows what SAT asks.
- **SAT with a heat pump or a hybrid:** does it now run for at least 10 minutes (hybrid: 3 minutes) before SAT stops it, and does your room stay comfortable?
- **Updating:** tell us which way you updated and whether your settings were still there.

## What is new since beta.736

- **Boards without extra memory have about 10 kB more free memory** (measured on one OTGW32, 6 minutes after a start) while the webhook and the weather fetch are both off, which is the default. The part that does this work is now created only when you switch one of them on. The web page says when it could not start (ref: TASK-3690).
- **DIYLESS boards are protected against the hanging restart:** the gateway no longer restarts by itself on this board, and the web page refuses a restart or update. A fixed WiFi address is also kept when the setup portal ends (ref: TASK-3709).

**SAT:**

- **A heat pump is no longer stopped right after it starts.** When SAT needs no more heat, it now keeps a heat pump on until it has run for 10 minutes, and a hybrid for 3 minutes, counted from the moment the appliance reports that its flame or compressor is on. During that time it can deliver a little more heat than SAT needs. This works only when "Appliance type" in the SAT settings is heat pump or hybrid. "Auto" counts as a gas boiler, and a gas boiler still stops at once. A boiler fault, a hot-water draw or closed valves still end the run earlier (ref: TASK-3502).
- **After a lost OpenTherm connection SAT goes on in on/off (PWM) mode** when it was in that mode before. Until now it went back to continuous mode. While the boiler does not answer, `sat/mode` stays `pwm`; SAT gives control back to the boiler, as before (ref: TASK-3426).
- **Solar gain now also works while the flame is off.** Until now a high last modulation value could block it. A boiler counts as doing little when its flame is off, or when it reports a modulation of 20 % or less. Solar gain is an option and is off by default (ref: TASK-3455).
- **Fixed: a boiler fault now also stops the frost guard when two temperatures are missing.** In a rare case SAT could keep asking the boiler for 30 °C during a boiler fault. That needed all of this at once: SAT on, no thermostat connected, a room at 6 °C or lower, and both the flow and the outside temperature missing. The betas since beta.635 have this fault (ref: TASK-3424).

None of these four changes has run on a real boiler or heat pump yet. The minimum run time of a heat pump and the lost OpenTherm connection were tested on our test gateways with recorded or simulated data. The hybrid, solar gain and the frost guard fix were tested only on a computer.

Numbers 737 to 749 were not published.

## How to update

Save your settings first.

- **From a 2.0.0 beta (beta.522 or later):** open `/update`, give it the flash zip and press **Update**. Your settings are kept. Not on a DIYLESS board.
- **From beta.504 or older:** one USB step first, `flash_otgw --migrate --host <ip>`. DIYLESS boards: see "DIYLESS boards".
- **From 1.x:** fit a LOLIN S3 Mini in place of the Wemos, then flash over USB with `flash_otgw`.
- **Over USB with the flash tool, option 1 (Update),** the WiFi login is kept and all other settings are reset. Put your `settings.ini` back afterwards.
- **Wired connection:** the safe-mode updater has no Ethernet driver.

Do not flash the PIC over WiFi with OTmonitor.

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

The full list is in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.750/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **Boards without extra memory (no PSRAM): after you load the web page the gateway can be unreachable for 1 to 4 minutes and then come back**, mostly shortly after a start. MQTT messages can also be refused then. The cause of the outage is not found.
- **OTGW32 on a cable: one tester saw the gateway drop off the network completely** until the power was removed. We could not repeat it.
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known.
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards".
- **SAT: a lower temperature asked by SAT does not always reach the boiler.** One user saw the boiler stay at the old, higher value on an early beta. A warning was added; the repair is not built. Watch your flow temperature when you start to use SAT.
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The small updater program does not use the fixed address; it asks your router for one. The page then says "The updater did not answer at this address within a minute". Nothing has been written at that moment. Choose one:
  - Go back: remove the power and connect it again. The old firmware starts, on the fixed address.
  - Finish the update: look up the gateway's new address in your router and open it. You see a page named "OTGW safeboot". Unpack the flash zip and upload the `.ino.bin` file there, not the zip itself. The gateway then returns on its fixed address. Open `/update` there and choose the flash zip again; now only the web files are installed.
  - Update over USB.

  Do not remove the power while a file is being uploaded.
- **A gateway with a fixed WiFi address can get another address after the network cable is pulled.**
- **OTGW32: when the gateway opened its own WiFi network and then takes over on a cable,** the display and the settings page can keep showing the old state, and the clock may not be set.
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **Boards without extra memory: switching the weather fetch or a webhook on later can fail** when the free memory is too broken up. The gateway tries again every minute. If it still does not work, restart the gateway. `/api/v2/device/info` shows it as `webhook_task_failed`.
- **A page such as OT Support can stay empty or incomplete when the free memory is low.** Wait a moment and load it again. On 2.0.0-beta.736 one tester also saw the gateway stop for one to two seconds while the data for that page was loading. The web page also loads this data once, a few seconds after you open it. This build does not change that.
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash. `/api/v2/device/info` then shows "USB reset (host)" as the last reset.
- **A gateway whose name (hostname) is longer than 14 characters may not show its setup WiFi network after its WiFi settings are cleared.** The default name is short enough. Choose a short name before you clear the WiFi settings.
- **The built-in update from the web page can stop halfway.** If it does, upload the flash zip on `/update`, or flash over USB.
- **With Bluetooth scanning on, WiFi can lose packets** and an update of the web files can fail. Switch BLE off while you update.
- **With remote telemetry on**, the answer to a command sent over port 25238 can be part of the recording.

## What was tested, and what not

- **This build** ran 60 minutes on one OTGW Classic S3 with one web page open: no restart, no crash. One request in the first minute got the answer "busy", because the free memory was low just after the start.
- **On an OTGW32 without extra memory**, this build and 2.0.0-beta.736 each ran 60 minutes with the same steps and a web page open. This build had more free memory: about 45,900 bytes in the middle of the range against 35,900, and 10,232 against 2,304 at the lowest point. It had no restart, no crash and no failed page request. Each build ran once, so take this as a good sign, not as proof.
- **SAT** after a boiler fault, after a lost connection and with a heat pump was tested on our test gateways with recorded or simulated data, most of it once. The hybrid, solar gain and the frost guard fix were tested only on a computer.
- The beta this builds on, 2.0.0-beta.736, ran 60 minutes on one OTGW Classic S3 without a restart or crash. That run opened no web page, and about 3 % of the pings got no answer. It also got a short check on an OTGW32 without extra memory.
- This build has not run at any user before this release.
- **Not tested:** a run longer than 60 minutes on the test bench, the DIYLESS protection on a real DIYLESS board, SAT on a real boiler or heat pump with this build, how the memory behaves over many hours, and the new try after a failed start of the webhook or the weather fetch on a real board.
- The OTGW32 start on a network cable changed during the betas and has not been tested on our test bench. If you use a cable, tell us how the first start and a restart go.

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
