# OTGW-firmware v2.0.0-beta.736

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. This build ran for 60 minutes on one test unit, an OTGW Classic S3: no restart, no crash, all 122 checks answered and MQTT connected in every check. The lowest free memory the unit recorded since its start was 19404 bytes. The test opened no web page, so this figure says nothing about memory while you use the web pages, and it cannot be compared with the beta.732 figure. About 3 % of the pings got no answer (99 of 3735). An earlier run stopped after 45 minutes because both test units restarted at the same moment, apparently a power cut; it does not count. Not done: a run longer than 60 minutes, and a long run on an OTGW32. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This beta changes no SAT control rule. One daily SAT calculation now needs less memory and gives the same result.

## In short

- **What this is:** a small update after the public beta.732: more free memory on every gateway, and three additions for debugging.
- **Who it is for:** anyone who runs the 2.0.0 betas on the two supported configurations: the OTGW Classic with an ESP32-S3 module, and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field; hardware versions 1.0 and 1.1 are very similar.
- **What matters most:** about 5.7 kB more free internal memory.
- **What it does not solve:** the memory trouble after a page load on a board without extra memory. Read "Known issues".
- **How to update:** through `/update` with the flash zip, which keeps your settings. Save your settings first. A USB flash that writes the filesystem resets every setting, unless you save `settings.ini` first and use the `--migrate` step of the flash tool.
- **DIYLESS shield on a LOLIN S3 Mini:** do not update over the web unless you can reach the USB port. Read "Known issues" first.
- **Update page and Ethernet:** the safe-mode updater has no Ethernet driver. A unit that runs on a wired connection gets a warning before it jumps into safe mode (TASK-3631).
- **First install on a new S3 Mini:** flash over USB first.
- **Coming from a beta older than beta.732?** Read the beta.732 notes too, they hold a breaking change for `DP=`, `RS=` and `RM=` commands. This update can still erase the SAT self-tune history once.
- **Running beta.504 or older?** Do the one-time USB step first (`flash_otgw --migrate`, see the beta.522 notes).

## Which builds are in this beta

Beta.736 is the build you flash. The previous public beta is beta.732. Beta.735 was a step in between and was not published on its own; numbers 733 and 734 are not in this beta.

## What is new, in plain words

Every change since beta.732.

### Memory

- Every gateway has about 5.7 kB more free internal memory. The daily SAT heating curve calculation kept a second copy of its samples in memory all the time, also with SAT off. It now sorts the samples where they are, and the result is the same (ref: TASK-3687).

### For testers (prerelease builds only, unless stated)

- `/api/v2/device/info` shows `dram_free`: the free internal memory without about 7.7 kB of special memory that the present figure also counts. This field is in every build. It is for diagnosis only, the gateway makes no decision with it (ref: TASK-3693).
- A debug route sets the size from which the gateway prefers the extra memory (PSRAM). The default is unchanged, a restart or an update sets it back, and a board without extra memory refuses it (ref: TASK-3692).
- A debug switch, `wsnagle`, joins small messages on the live web connection. It is off by default (ref: TASK-2999).

## Breaking changes

- None since beta.732.
- New field in `/api/v2/device/info`: `dram_free`.

## Not verified yet, in plain words

- The memory gain comes from the build itself: the fixed memory is 5760 bytes smaller than in beta.732. On a Classic with extra memory, two minutes after a start, 29240 bytes were free and the largest block was 16372 bytes; beta.732 had 23228 and 8180. That is one reading for each build, so the exact gain in use can differ. On the OTGW32 without extra memory there is no beta.732 figure to compare with.
- It is not shown that slow or failing page loads, or refused MQTT messages, happen less often in this build.
- The heating curve calculation is proven in tests on the computer only, against a reference with rings of 0 to 2880 samples. SAT was not run on a real boiler.
- Short check on the release build, on a Classic with extra memory and on an OTGW32 without: update over the web with the firmware and filesystem images, settings unchanged, no files lost, MQTT connected, web page answers, no crash log.
- The two debug switches were checked for their default values, and the refusal on a board without extra memory was checked. Their effect has not been measured.
- The soak ran on one unit only. No soak on an OTGW32, on a DIYLESS shield, on a board without extra memory or on a wired connection.

## Known issues

- **A gateway without extra memory (no PSRAM): MQTT messages can be refused after a page load, and the gateway can be unreachable for some minutes and then come back** (TASK-3703, TASK-3710, open). This build has more free memory, but the changes for this problem are not in it.
- **DIYLESS shields on a LOLIN S3 Mini (OT-Direct, board mode DIYLESS): a restart can leave the gateway unresponsive** (TASK-3650, open, under investigation). On one tester's unit, a restart from the web interface, or the restart at the end of a web update, can leave the gateway unresponsive until the power is removed and restored. A start after power-on works normally. While the gateway is unresponsive it sends nothing to the boiler, so the boiler runs on its own built-in logic. On that unit the boiler showed a communication fault and fired on its own. Restarts also happen without you: the nightly restart (a setting), saving some settings, and an automatic restart after WiFi trouble; you cannot prevent the last one. Until this is understood on a DIYLESS board: turn the nightly restart off, and restart or update only while you can watch the boiler. If a restart from the web interface does not bring the gateway back within a few minutes, remove the power for a few seconds and plug it back in. A web update is different: in one report a web update left the unit dead and it had to be recovered over USB, so a power cycle may not be enough. On a DIYLESS unit do not update over the web unless you can reach its USB port. If your boiler can fall back on its own thermostat input, keep that as a backup. We are investigating.
- The other known issues of beta.732 and beta.706 stay open, see their notes.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.

Which way to send us data: on a board with extra memory (PSRAM), remote telemetry is the preferred way. It is optional and stays off until you say yes. The capture script from the flash zip also stays possible. On a board without extra memory there is no upload option and the capture script is the way. The capture tools are inside the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder: `otgw_capture.py` finds the wheel next to itself.

Please save your settings before you update.
