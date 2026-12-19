# OTGW-firmware v2.0.0-beta.NEXT Release Notes (draft: everything on dev since the last public beta, beta.642)

Not a release yet. This draft lists what changed on dev after the public beta.642 (tag v2.0.0-beta.642), up to the dev banner beta.671. Builds beta.643 to beta.671 were never public. One line per change a tester or user can see, each with its TASK number. Every line is cross-checked against `git log v2.0.0-beta.642..origin/dev -- src/ scripts/ build.py platformio.ini` (35 commits). Lines marked [verify] or [BENCH-TBD] are filled from the bench of the build that ships, or cut. Public text: English, no names.

> **SAT (the Smart Autotune Thermostat) is off by default.** In this range SAT gets one change in how it controls the boiler (the start-up floor, TASK-3563) and a diagnostics-only addition to the self-tune. None of it touches a unit with SAT off.

## Heads-up

Running beta.504 or older? Do the one-time USB step first (flash_otgw --migrate), see the beta.522 notes. The update page refuses the image otherwise (TASK-3573).

## What is new in this beta, in plain words

### SAT

- **SAT lifts the control setpoint in the start-up window before the flame** (TASK-3563). Before the flame lights, while no return temperature is known yet, the boiler is not yet known as a no-return boiler, protection is on, there is no hot water and the request is above the cold threshold, SAT now sends at least the pre-flame floor: the higher of the cold setpoint of your heating system and your "Minimum start setpoint", capped at the maximum setpoint. It only raises, and the floor ends when the flame lights. The PWM OFF phase, hot water, the cold cutoff and the fault stop are unchanged. [BENCH-TBD: host tests only so far, no real boiler]
- **Self-tune keeps a history of its steps, for diagnosis only** (TASK-3508, TASK-3518). The tuner records its last 16 steps, a run counter of same-direction steps, the number of steps and sign flips, and a confidence value. It is shown in the REST answer `/api/v2/sat` under `curve_tune.steps`, on the MQTT topics `sat/curve_tune/steps/count`, `run`, `sign_flips`, `history` and `confidence`, and in the log lines SATTUNES and SATTUNEC. The tuner decision never reads these values. A manual change of the heating curve resets the run and the confidence. The history is kept in its own file and only counts while SAT and the tuner are on; when the tuner starts again the run and the settled count start over.
- **BREAKING, DRAFT LINE, NOT LANDED YET (TASK-3483): the 7-day curve advice is removed.** The advice that came in with beta.504 is gone again: the REST object `curve_tune.advice_7d` in `/api/v2/sat` and the MQTT topics `sat/curve_tune/advice_7d/*` are no longer published, and the file `/sat_advice7d.json` is no longer written. If you made a sensor of your own on those topics, it shows unavailable. No Home Assistant entity was created by the firmware for them, so nothing in Home Assistant needs cleaning up. The hourly self-tune itself stays as it is. Delete this line if TASK-3483 does not land in this beta.

### Home Assistant and MQTT

- **Daily discovery heal announces only OpenTherm IDs that were seen on your bus** (TASK-3579). Before, the daily heal re-created retained Home Assistant configs for IDs your bus never carried. Explicit "republish all" still announces everything.
- **Thermostat flags (ID 6) are published again after their discovery config exists** (TASK-3580). Most thermostats read ID 6 only around boot, so the first publish went out before Home Assistant knew the entity, and a republish after a Home Assistant restart waited for a frame that never came. The cached value is now republished about 5 seconds after the config and after every republish-all.
- **New setting "HA force_update" for the room and outside temperature sensors, off by default** (TASK-3581). When on, the discovery configs of the room temperature (ID 24) and the outside temperature (ID 27) carry `force_update: true`, so Home Assistant records a steady value as a fresh reading. It is meant for Home Assistant consumers outside this firmware; the built-in SAT reads the value from the bus and does not need it. Switching it only re-announces those two sensors.

### OpenTherm and the PIC

- **The thermostat's own TSet is no longer shown as the canonical TSet when a PIC answer arrives between a request and its reply** (TASK-3578). The T/R and B/A pairing now survives a line such as the answer to a CS= refresh; the line is held for up to 500 ms and the log order is kept.
- **The firmware's own PR= polling pauses while a client is connected on port 25238** (TASK-3584). Those answers broke the command matching of tools such as pyotgw. The first PR=M (mode unknown) still runs, and the settings cycle resumes where it was when the client leaves.
- **Configured PIC boot commands such as C2= and H2= are no longer skipped as invalid** (TASK-3480, GitHub issue 713). They use the same command format rule as the REST command path.
- **A malformed PS=1 summary field no longer overruns a buffer** (TASK-3114). Values outside the f8.8 range (-128 up to, not including, 128), nan and inf are rejected.

### Hardware boards

- **The board-mode setting is now called "Hardware board" and has a new option for DIYLESS shields on a LOLIN S3 Mini** (TASK-3525, TASK-3524, TASK-3523, TASK-3531). The options are Auto-detect, OTGW Classic (LOLIN S3 Mini), OTGW Classic Pro, the combined board, and DIYLESS shields. When auto-detect finds no PIC on a LOLIN S3 Mini, a note under the setting asks you to choose, because a silent Classic and DIYLESS shields look the same. A wrong choice leaves the gateway non-functional until you set it back; the change takes effect after a reboot. The DIYLESS option runs the OpenTherm lines directly and reports the hardware type `diyless-s3mini`. [BENCH-TBD: not seen on real DIYLESS hardware]
- **The module type is read from the chip's eFuse, not guessed from extra memory** (TASK-3528, TASK-3521). A board with a WROOM-1 module that has extra memory is no longer taken for a LOLIN. `/api/v2/device/info` shows `chip_model` and `chip_model_est`.
- **Start-up: the board-mode hint no longer touches flash on the boot path** (TASK-3537). It sits in RTC memory now. This answers a silent start (no access point, no panic) seen once on a bench build of this cycle; the cause of the hang itself is not known. After a power-on the hint is empty, so a DIYLESS board runs its early probe once. [BENCH-TBD: host test only, a unit boot is not part of this note yet]

### Web UI

- **Italian web UI** (TASK-3565, TASK-3566). The language is machine translated and not reviewed by a native speaker; consent texts stay English. It does not fit in the unit's file system, so the browser fetches it from the project's GitHub Pages after you pick Italian in the language menu (marked "online"). It needs internet; without it the page stays in English. Dutch, German and Greek stay on the unit.
- **Fonts load from the OTGW site, with system fonts as fallback** (TASK-3570). The page asks otgw.vandenbreemen.net for Inter and JetBrains Mono when it loads; without internet it renders at once in Arial/Helvetica and Courier New/Consolas. Your browser makes one automatic request to that site per page load.
- **The legacy PIC 4.3 hex image is gone from the unit's file system** (TASK-3568). The file and its version note took 28 KiB and nothing referred to them.
- **Settings > System no longer shows "Locationlat" and "Locationlon" as raw rows** (TASK-3484). The Location card reads and writes the new location keys and falls back to the old SAT weather keys only on older firmware.
- **Every cell of the Monitor OT support grid prints its message ID** (TASK-3488), with text contrast of at least 4.5 in each theme and a smaller font on narrow screens so all 128 IDs fit.
- **The Home schematic puts the setpoint line on its own row** (TASK-3520), so the thermostat form "set 20.5 (thermostat 20.5)" is no longer cut off at the right, in all four languages.

## Not changed

- No setting is removed or renamed. New: the setting "HA force_update" (default off) and the value 4 of the "Hardware board" setting. New output: the `curve_tune.steps` REST fields, the MQTT topics under `sat/curve_tune/steps/`, and `chip_model` in device info.

## Task ids in the range that are not in the lines above

Cross-check: every TASK id in `git log v2.0.0-beta.642..origin/dev` (74 ids at origin/dev 0a10a83bb) is either in a line above or named here with its reason.

- **No behaviour change, code or tests only:** TASK-3513 (comments), TASK-3514 and TASK-3517 (self-tune convergence test), TASK-3509 and TASK-3515 (step-size simulation), TASK-3530 and TASK-3572 (host tests for the DIYLESS board), TASK-3529 (bench script `efuse_check.py`), TASK-3538 (test environment note that rides with TASK-3537).
- **Task files, notes, closures and documents only, no firmware change:** TASK-1740, TASK-3215 and TASK-3482 (acceptance criteria split into a 60 minute bench run and a field row), TASK-1984, TASK-2002, TASK-3170, TASK-3291, TASK-3388, TASK-3450 (note; its code shipped in an earlier beta), TASK-3483, TASK-3499 (control run recorded on beta.642), TASK-3500, TASK-3507, TASK-3510, TASK-3511, TASK-3512 (VTherm 13.0 addendum), TASK-3519 (Greek comparison page on the OTGW site), TASK-3526 (note on the field test request), TASK-3534 (task for an OpenTherm TX spike), TASK-3567 (closed as superseded), TASK-3574 (SAT spec paragraph follows the code), TASK-3575 (draft SAT question), TASK-3588 (dashboard task file).
- **1.x line only, shipped in v1.8.0-beta.1, task files on dev:** TASK-3222, TASK-3444, TASK-3474, TASK-3475, TASK-3476, TASK-3477, TASK-3577; TASK-3478 (skip note). The 2.x ports have their own lines above (TASK-3578 to TASK-3584).
- **New or follow-up tasks, nothing built yet:** TASK-3522 (OpenTherm timing statistics), TASK-3536 (see Known issues), TASK-3560 (OT-Direct discovery mode, decision accepted, code not on dev), TASK-3561 and TASK-3562 (follow-ups of TASK-3537), TASK-3569 (see Known issues), TASK-3571 (OT-Direct master-mode override, decision text only).
- TASK-3516: named in the subject of the self-tune confidence commit, which was renumbered to TASK-3518 (the id TASK-3516 belongs to another task, the upload schedule, which has no commit on dev in this range).
- TASK-3221, TASK-3445, TASK-3582 and TASK-3583 are named in the TASK-3584 commit text only; no change on dev in this range.
- Commits outside `src/`, `scripts/`, `build.py` and `platformio.ini` change notes, task files, tests or decision records, and every TASK id in them is in the lists above.

## Good to know: Home Assistant names for hot water

- **Not a change in this beta, a pointer for people who compare names.** With the default MQTT topic layout the hot water status entity in Home Assistant is called "Hot Water". With the setting "Legacy OT topic layout" switched on (MQTT settings) the same entity is called "Domestic Hot Water", as in 1.x. A unit that was updated from 1.x keeps the legacy layout until you switch it; a new unit or a 2.0.0 unit that already stored the setting uses the layout it stores. [verify: read from the code (MQTTHaDiscovery.cpp:778 and :846 for the two names, rows :1463 and :1578, :2362 for how the name is shown, settingStuff.ino:724-733 for the 1.x default), not seen on a payload; keep this out of the "what is new" list]

## Not verified yet, in plain words

- Nothing in this range was run on a real boiler. The SAT start-up floor has host tests only.
- The DIYLESS option and the eFuse module detection are not tried on real DIYLESS hardware. [BENCH-TBD]
- A unit start after the change of the board-mode hint (TASK-3537). [BENCH-TBD]
- The Italian pack loaded from the live Pages site in a real browser. [BENCH-TBD]

## Known issues

- On a unit without extra memory, two web pages open at the same time plus other requests can bring the memory low for a moment; the unit recovered by itself in our test.
- A board without extra memory can answer HTTP 503 for about half of a burst of requests although it reported it could take 4 at once (TASK-3506, open).
- **OT-Direct, gateway mode:** a thermostat that never asks for or writes the hot water setpoint (ID 56) or the maximum flow setpoint (ID 57) and leaves no free slot never passes SW= or SH= to the boiler. One tester reported this; nothing is decided or released yet (TASK-3569).
- **OT-Direct, gateway mode:** Data-IDs that the thermostat never asks, such as ID 18 (water pressure) and ID 26, can stay empty although they show in master mode. One tester reported this; the discovery mode that would ask for them is decided but not built (TASK-3560).
- **OT-Direct:** a reply on the slave line can be dropped when the loop runs within 500 microseconds of sending it. Found by code review, not seen in the field, and how often it can happen is not measured (TASK-3536).
- The known issues of beta.642 stay open, see its notes.
