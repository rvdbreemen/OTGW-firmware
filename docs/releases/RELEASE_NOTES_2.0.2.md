# OTGW-firmware v2.0.2

**OTGW-firmware v2.0.2** is a patch release on top of v2.0.1 (ESP32-S3 only): the rest of the EU web UI languages, fixes and small improvements. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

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
- Registration: an explicit dialog per device with green "Akkoord met registratie" and grey "Nee, geen registratie voor statistieken"; only after green is a registration sent; old answers from before 2.0.2 (old yes and old no) no longer count, so every gateway is asked again (TASK-3955, ADR-430, ADR-431). v2.0.1 registered a gateway unless you said no. Registrations from before 2.0.2 therefore get a removal date of 1 February 2027, unless you register again. A registration from 2.0.2 or later is kept for 24 months after the last report. Remote telemetry data has its own terms and does not change. To have a registration removed earlier, see "How long it stays" in chapter 3 of the manual (TASK-3963, ADR-437).
- Internal/tooling: the commit-msg gate requires the updated task markdown in the same commit (TASK-3972); undefined-test fix (TASK-3964); new SAT loop research (TASK-3961, 3965, 3966); scratch-clone backlog guide (TASK-3962); docs and ADR work (ADR-432, ADR-435, ADR-436, TASK-3891).

Upgrade: from v2.0.1 via `http://<device-ip>/update` (your settings stay); from 1.x via USB first flash (2.x runs on the ESP32-S3).

**DIYLESS board mode: update over USB only, not via `/update`.** On that board a restart by software can leave the gateway silent until you remove the power (GH #738), so the firmware refuses it. A tester confirmed on a real DIYLESS board that v2.0.1 refuses the Reboot button of the web page; only that button was tested.

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Not verified in this release

- No native-speaker review of the 17 new EU language packs (machine translated; sk and ga are single-pass). TASK-3934 stays open for that.
- The language choice for nl, de and el from GitHub Pages can only be benched after the Pages publication; until then those languages fall back to English on the device.
- TASK-3948 (self-tune threshold 0.3 C) and TASK-3945 (SAT PWM pause) rely on their bench and field signal;
- TASK-3379 AC1 is accepted with a waiver: the update-page path was not tested on a unit; poor WiFi can still cause the Empty-reply error; safeboot still closes at 5 s.
- TASK-3950 step 4 (with a thermostat connected) is not tested.
- TASK-3385 is proven with a host test; the loss itself was not reproduced on a unit.
- TASK-3799: the text of a crash on the USB port was not tested with this build; ESP-IDF error lines still appear.
- Of Claude-dev's 176-file SAT/OT/settings test selection, 162 files were not run on the TASK-3945/3948 change if the clock did not allow; targeted tests and evaluate.py --quick are green; the rest follows after 2.0.2.

## Internal (not user-facing)

Release type assessment: PATCH 2.0.2 (bug fixes, language packs, small web UI additions; no breaking changes). After publication dev goes to 2.0.3-beta.1 (patch+1, beta numbering reset) per the standing post-publication rule. Beta.11 = TASK-3799 (CORE_DEBUG_LEVEL=0, 2321984 B, 95.8 %); beta.12 = TASK-3385. ADR-434 accepted with 0.3 C (Q14=B; a later Sergeant D correction asks for a new change); ADR-433 accepted (Q13=A). Commit gate TASK-3972 landed; ADRs 430, 431, 432, 435 and 436 accepted. Release tag gates prepared: evaluate.py --quick, the task-id and changelog checks, and the release checklist; no release without the coordinator's sign.
