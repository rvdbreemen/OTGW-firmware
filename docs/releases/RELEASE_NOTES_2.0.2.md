# OTGW-firmware v2.0.2

**OTGW-firmware v2.0.2** is a patch release on top of v2.0.1 (ESP32-S3 only): the rest of the EU web UI languages, fixes and small improvements. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

**Heating curve slope reset on the first start of 2.0.2.** On the first start of 2.0.2 the heating curve slope goes back to 2.0 (the default) once, for everyone, also when you set it yourself and also when the self-tune is off. Write your own slope down before the update and set it again after it. With the self-tune off nothing corrects the slope for you. If the heating system is set to underfloor, its 50 C limit still applies. A settings.ini from before 2.0.2 that you put back later is reset again.

After the reset the water can be warmer than needed, because SAT keeps the integral that it built up with the old slope. It is cleared when the target temperature changes, or with the MQTT command sat/reset_integral.

Fixes and improvements:
- Web UI: the remaining EU language packs (sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga) and es, pt, da are available as remote packs from GitHub Pages; nl, de and el move to GitHub Pages too (TASK-3933, TASK-3934, TASK-3969).
- Web UI: the heating curve card explains the self-tune and offers a reset (TASK-3949).
- Web UI: Home and the graph show the outside temperature that SAT uses while SAT is on (TASK-3917).
- Board names read "Original OTGW" in all language packs (TASK-3953, TASK-3967).
- Two ambiguous English source texts are corrected, with all 22 language packs (TASK-3958).
- SAT: the curve self-tune no longer counts no-demand ticks as too warm when the room is more than 0.3 C above the target (TASK-3948; Sergeant D Q4/Q5, register entries 718 and 719).
- SAT: a PWM pause sends CH=0 with the calculated setpoint when it is not delivered (TASK-3945, option A for GH #709).
- USB-serial: the `IO 11 is not set as GPIO` line flood from a closed thermostat port is gone (GH #754, TASK-3950).
- USB-serial: the Arduino core error lines are left out of the image (CORE_DEBUG_LEVEL=0) and our own two boot lines are printed directly; the image is about 50 KB smaller (TASK-3799, ADR-389).
- Safeboot updater: a failed upload reports how many bytes were sent and how long it took (TASK-3379).
- Filesystem update: the restart counter and the restart log stay when the unit is short of memory during the update (TASK-3385).
- API: `GET /api/v2/settings`: `statistics` is true only after a yes; in 2.0.1 it was also true for a gateway never asked. An answer from before 2.0.2 reads as not asked: `statistics` and `statisticsasked` are both false (TASK-3955).
- Registration: an explicit dialog per device with green "Akkoord met registratie" and grey "Nee, geen registratie voor statistieken"; only after green is a registration sent; old answers from before 2.0.2 (old yes and old no) no longer count, so every gateway is asked again (TASK-3955, ADR-430, ADR-431). v2.0.1 registered a gateway unless you said no. Registrations from before 2.0.2 therefore get a removal date of 1 February 2027, unless you register again. A registration from 2.0.2 or later is kept for 24 months after the last report. Remote telemetry data has its own terms and does not change. To have a registration removed earlier, see "How long it stays" in chapter 3 of the manual (TASK-3963, ADR-437).
- Internal/tooling: the commit-msg gate requires the updated task markdown in the same commit (TASK-3972); undefined-test fix (TASK-3964); new SAT loop research (TASK-3961, 3965, 3966); scratch-clone backlog guide (TASK-3962); docs and ADR work (ADR-432, ADR-435, ADR-436, TASK-3891).

Upgrade: from v2.0.1 via `http://<device-ip>/update` (your settings stay); from 1.x via USB first flash (2.x runs on the ESP32-S3).

**DIYLESS board mode: update over USB only, not via `/update`.** On that board a restart by software can leave the gateway silent until you remove the power (GH #738), so the firmware refuses it. A tester confirmed on a real DIYLESS board that v2.0.1 refuses the Reboot button of the web page; only that button was tested.

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Not verified in this release

- No native speaker has reviewed the 17 new language packs. They are machine translated; 14 of them, including sk and ga, were then corrected by an AI model (TASK-3934; 5589 corrections, 914 wrong meanings fixed). es, pt and da did not get that full second review; nl/de/el/it are older and 10 new + 2-3 changed texts per language since 2.0.1 were not fully reviewed (TASK-3934 open for native speakers). In the 17 new languages, 171 help texts on the Settings page are not translated yet and show in English (TASK-3985).
- The language choice for nl, de and el from GitHub Pages can only be benched after the Pages publication; until then those languages fall back to English on the device.
- TASK-3945 and TASK-3948 were tested with simulations; there is no signal from the field yet.
- TASK-3379 AC1 is accepted with a waiver: the update-page path was not tested on a unit; poor WiFi can still cause the Empty-reply error; safeboot still closes at 5 s.
- TASK-3950 step 4 (with a thermostat connected) is not tested.
- TASK-3945 AC4 (bench on an Original OTGW with a thermostat that stops sending MsgID 1) is not done; no waiver; the task stays open.
- Known limit (follow-up TASK-3979, after 2.0.2): after a frost-guard band pause with option A the next control tick restores the asked setpoint; if the thermostat stops sending MsgID 1 exactly then, the boiler can stay at 10 degrees.
- TASK-3385: the bench on .76 and .63 confirms the handover and that the old log lines are kept (15/15, RTC snapshot); the low-heap path itself was not reproduced (the memory path ran, no low-heap line).
- TASK-3799: the text of a crash on the USB port was not tested with this build; ESP-IDF error lines still appear.
- TASK-3955 and TASK-3385 were tested on a unit with build 6f34810; the heating-curve reset and the flash-script fix were added after that, and the full 75-minute soak ran on 0e8b78d. Not proven on a unit: the USB migration, deleting the two sat_tune files (the host test covers the reset), the reset line in a telnet capture, and the low-heap path of TASK-3385.
- Of our selection of 212 SAT, OpenTherm and settings test files, 63 were run on the TASK-3945/3948 change before the release build was made. The others were not part of that check. 19 of the 63 also ran with TASK-3948 included.


Release type assessment: PATCH 2.0.2 (bug fixes, language packs, small web UI additions; no breaking changes).
