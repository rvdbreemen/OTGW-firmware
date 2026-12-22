# OTGW-firmware v2.0.0-beta.732

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. This build ran for 60 minutes on one test unit (OTGW Classic with an ESP32-S3 module): no restart, no crash log, and MQTT connected in every check. About 3 % of the pings to the unit got no answer during that hour; the web API kept answering. The lowest free memory seen dropped from about 13 kB to under 5 kB in one step after ten minutes, while a web page was loaded, and then stayed there; cause not examined. A longer run has not been done. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This beta changes no SAT control rule. It changes how the SAT page looks, two SAT settings for OT-Direct master mode now work, and the SAT self-tune history now survives a filesystem update (on a board without extra memory it can still be lost).

## In short

- **What this is:** everything that landed on the development line after the public beta.706.
- **Who it is for:** anyone who runs the 2.0.0 betas on the two supported configurations: the OTGW Classic with an ESP32-S3 module, and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field; hardware versions 1.0 and 1.1 are very similar.
- **What matters most:** two settings for OT-Direct master mode now work, more files survive an update, a wired unit keeps its DNS server, and the web pages are clearer on a phone.
- **Check before you update:** if you send `DP=`, `RS=` or `RM=` commands (MQTT `debugptr`, `resetcounter`) from a script, read "Breaking changes".
- **How to update:** through `/update` with the flash zip, which keeps your settings. Save your settings first. A USB flash that writes the filesystem resets every setting, unless you save `settings.ini` first and use the `--migrate` step of the flash tool.
- **DIYLESS shield on a LOLIN S3 Mini:** do not update over the web unless you can reach the USB port. Read "Known issues" first.
- **Update page and Ethernet:** the safe-mode updater has no Ethernet driver. A unit that runs on a wired connection gets a warning before it jumps into safe mode (TASK-3631).
- **First install on a new S3 Mini:** flash over USB first.
- **Running beta.504 or older?** Do the one-time USB step first (`flash_otgw --migrate`, see the beta.522 notes).

## Which builds are in this beta

Beta.732 is the build you flash. The previous public beta is beta.706. The builds between them were development builds and were not published. Only beta.732 had the 60 minute soak. The development builds 721 and 723 were used for bench checks of single changes and had no soak.

## What is new, in plain words

Every change you or a tester can notice, since beta.706.

### Web pages

- When a boiler never reports the hot water temperature, the hot water box now shows the flow temperature while hot water runs, labelled as boiler flow. It is not a tank temperature. The text also fits on a phone (ref: TASK-3489).
- The SAT page shows the most severe message first (ref: TASK-3605).
- The SAT setup wizard moved from the page header to the SAT settings, the tabs have drawn icons, and the SAT switch stays on the title line on a phone (ref: TASK-3607).
- The room display on the home page now says what the thermostat reads, so the measured temperature is not mistaken for a setpoint (ref: TASK-3608).
- The help for the hardware board setting is corrected for a LOLIN module without a PIC, and every setting has a name for screen readers (ref: TASK-3525).

### OpenTherm on OT-Direct boards (OTGW32, DIYLESS)

- In master mode with a thermostat connected, the SAT settings "Push setpoint to thermostat" and "Follow thermostat setpoint" now work. A setpoint that you dial on the thermostat ends the push (ref: TASK-3571).
- The text of a setpoint command that is refused on port 25238 because SAT is on is no longer kept in the remote telemetry recording (ref: TASK-3210).

### Updates, network and webhook

- The SAT self-tune history now survives a filesystem update. The update to this version can still erase it once, and on a board without extra memory it can still be lost (ref: TASK-3508).
- On a board with extra memory (PSRAM), the files that are kept across a web filesystem update are now kept when memory is short too. This works from the second update on. On a board without extra memory they can still be lost (ref: TASK-3508).
- A wired unit keeps its DNS server, so it is less likely to lose name lookup after start-up. This needs a DHCP server that answers (ref: TASK-3649).
- A webhook message is sent again when the gateway sees the network drop during the last attempt. A very short drop can still be missed. A server name that cannot be found is tried three times (ref: TASK-3617).

### For testers (prerelease builds only)

- The OTGW32 timing numbers now count frames that are sent by the chip's hardware block; they stayed 0 before (ref: TASK-3522).
- Telnet key `M` prints a map of the internal memory (ref: TASK-3329).

## Breaking changes

- OT-Direct boards (OTGW32, DIYLESS): `DP=` (MQTT `debugptr`) now takes 2 or 3 hex digits, like the PIC (`DP=00`, not `DP=0`). A wrong counter code after `RS=` (MQTT `resetcounter`) answers `SE`. `RM=` refuses extra or odd characters with `BV`; before, it could store a wrong value without a warning (ref: TASK-3210).
- New fields in `/api/v2/device/info`: `eth_dns_from_gotip` and `eth_dns_restore_ms`.

## Left out of the lines above, and why

30 internal changes have no visible effect for you: build tools, tests, the release process, repository clean-up, code comments, and a preparation for a later wired start-up change.
<!-- TASK-2955.1, 3296, 3339 (preparation, client id and AP name from the chip MAC), 3462, 3472, 3538, 3574 (comments), 3592, 3645, 3661, 3664 to 3680, 3682 to 3684. SAT changes in this beta with a register entry: 685 (TASK-3571). -->

## Not verified yet, in plain words

On the release build itself, two bench units were checked. On a Classic with extra memory: an update over the web page with the firmware and filesystem images, and a second filesystem update through `/update`; both times the files came back and the settings were unchanged. On an OTGW32 without extra memory: it started, MQTT connected, there was no crash log, and the `DP=`, `RS=`, `RM=` and `CM=` commands on port 25238 answered as expected with SAT off. The other bench checks named here were done on earlier builds of this range.

- Kept files and self-tune history (TASK-3508): checked on a bench unit with extra memory, with a filesystem update over the web page while memory was short; the files came back unchanged. Not checked on a bench: the update with the flash scripts, a board without extra memory, and a history written by a real tuning step.
- Wired DNS (TASK-3649): checked on WiFi only. Not confirmed on a wired unit.
- Push and follow thermostat setpoint (TASK-3571): the commands were checked on a bench unit without a thermostat and without a boiler. The behaviour with a real thermostat is proven in tests on the computer only.
- Timing numbers (TASK-3522) and the memory map (TASK-3329): checked on a bench unit.
- SAT page header (TASK-3607): looked at on the release build at phone width in Dutch and German. The tabs and the hardware board help (TASK-3525): looked at on a bench unit, on an earlier build.
- Hot water box (TASK-3489) and room display (TASK-3608): the layout was looked at on the release build at phone width in Dutch, German, Italian and Greek; the text fits and is not cut off. When each text appears is proven in tests on the computer.
- SAT message order (TASK-3605): tests on the computer only; the bench unit had only one message.
- Stricter `DP=`, `RS=` and `RM=` commands (TASK-3210): checked on the release build, on an OTGW32 without extra memory.
- Webhook (TASK-3617) and the refused command text that is no longer kept while SAT is on (TASK-3210): tests on the computer only.
- SAT was not run on a real boiler.
- The soak ran on one unit only. No soak on an OTGW32, on a DIYLESS shield, on a board without extra memory or on a wired connection.

## Known issues

- **A gateway without extra memory (no PSRAM): MQTT messages can be refused after a page load, and the gateway can be unreachable for some minutes and then come back** (TASK-3703, TASK-3710, open). The changes for this are not in this build.
- **DIYLESS shields on a LOLIN S3 Mini (OT-Direct, board mode DIYLESS): a restart can leave the gateway unresponsive** (TASK-3650, open, under investigation). On one tester's unit, a restart from the web interface, or the restart at the end of a web update, can leave the gateway unresponsive until the power is removed and restored. A start after power-on works normally. While the gateway is unresponsive it sends nothing to the boiler, so the boiler runs on its own built-in logic. On that unit the boiler showed a communication fault and fired on its own. Restarts also happen without you: the nightly restart (a setting), saving some settings, and an automatic restart after WiFi trouble; you cannot prevent the last one. Until this is understood on a DIYLESS board: turn the nightly restart off, and restart or update only while you can watch the boiler. If a restart from the web interface does not bring the gateway back within a few minutes, remove the power for a few seconds and plug it back in. A web update is different: in one report a web update left the unit dead and it had to be recovered over USB, so a power cycle may not be enough. On a DIYLESS unit do not update over the web unless you can reach its USB port. If your boiler can fall back on its own thermostat input, keep that as a backup. We are investigating.
- The other known issues of beta.706 stay open, see its notes.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.

Which way to send us data: on a board with extra memory (PSRAM), remote telemetry is the preferred way. It is optional and stays off until you say yes. The capture script from the flash zip also stays possible. On a board without extra memory there is no upload option and the capture script is the way. The capture tools are inside the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder: `otgw_capture.py` finds the wheel next to itself.

Please save your settings before you update.
