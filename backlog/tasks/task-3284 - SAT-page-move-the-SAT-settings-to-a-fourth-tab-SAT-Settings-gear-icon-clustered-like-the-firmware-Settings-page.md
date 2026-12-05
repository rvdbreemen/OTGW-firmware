---
id: TASK-3284
title: >-
  SAT page: move the SAT settings to a fourth tab 'SAT Settings' (gear icon),
  clustered like the firmware Settings page
status: To Do
assignee: []
created_date: '2026-12-05T07:56:00Z'
updated_date: '2026-12-05T08:03:00Z'
labels:
  - webui
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1260000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed 2026-12-05 about 08:55 (interactive, screenshot of the SAT page showing the tabs Thermostat, Control, Technical), verbatim: "In the advanced page of SAT there is a bunch of SAT settings. Can you move them to a seperate tab on that page, it will be come: Thermostat, Control, Technical, SAT Settings. Us a 'tandwiel' icon for the settings. On the settings page, can you use the design as we do for the firmware settings, and cluster the settings in a logical way, so the overview of SAT Settings become more understandable." Where: src/OTGW-firmware/data/v2.html:357-361 (the .sat-views tab strip, buttons .satview-btn data-sv=simple|control|technical, icons are emoji) and v2.js around :8433-8494 (view switch, localStorage key otgw-v2-satview) and :7474 (SAT page). New tab data-sv=settings with a gear icon in the same style as the other tab icons, label and sub-label via data-i18n (h_mon.sv_settings, h_mon.sv_settings_sub) in en, nl, de and el. The settings that now sit on the Technical tab move to the new tab; the cards keep their REST keys and behaviour (no firmware change). Use the card and row design of the firmware Settings page (Settings > ...) and group the rows by purpose; the proposed grouping goes to Robert for a look before it is built (screenshot of the layout with synthetic data). Owner: otgw-ux-designer via the coordinator. This task was created by otgw-docs only to record the request; no UI code was changed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A fourth tab 'SAT Settings' with a gear icon sits after Technical on the SAT page; the choice survives a reload like the other tabs; all four tabs work by keyboard and keep aria-current
- [ ] #2 Every SAT setting that was on the Technical tab is on the new tab, none is lost or duplicated (list before and after in the notes), values read and written through the same REST keys
- [ ] #3 Rows are clustered by purpose in cards that use the firmware Settings page design (design-system classes, no ADR-091 drift); the grouping was shown to Robert as a screenshot with synthetic data before the build
- [ ] #4 New text exists in en, nl, de and el; the web UI tests that cover the SAT page and the language packs pass (one test file at a time on the laptop); screenshots before and after at phone and desktop width
- [ ] #5 Bench-tester checks the page on one unit (settings change and read back); firmware prerelease bump per policy
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 08:57 Robert, typed in the same session, verbatim: "SAT settings are all things that can be set by the user to influence the behaviour of SAT." Reading: scope of the new tab is EVERY user-settable SAT setting that influences SAT behaviour, wherever it sits today (Technical tab, Control tab, setup wizard, firmware Settings page), not only what is on the Technical tab. Read-only status, live values and controls that act now (enable switch, target, preset, mode) stay where they are unless the designer shows a reason. First step of the build: an inventory table of all user-settable SAT keys (REST key, current place, default, unit) from the settings emitter and the SAT page, shown to Robert with the proposed clusters. Replaces my earlier assumption that the settings sit only on the Technical tab.

2026-12-05 08:59 Robert, typed in the same session, verbatim: "Ik wil de verplaatsing van SAT settings mee gaat in 2.0.0 was." Reading (interpretation, the sentence has a slip): he wants the move of the SAT settings to go with 2.0.0, so this task is IN 2.0.0. Priority raised from medium to high; milestone stays 2.0.0. Whether it blocks the stable release is the coordinator's call with Robert; no change of the stable gate by me.

2026-12-05 09:00 Robert, typed in the same session, verbatim: "De verplaatsing van SAT Settings moet mee in de stable release." This answers the open question of 08:59: the task is IN the stable release, so it is a stable blocker (TASK-1740 gate). Milestone 2.0.0, priority high. No stable date follows from this.

2026-12-05 09:01 Robert, typed in the same session, verbatim: "SAT Tuning hoort ook bij de settings." Scope: the block headed 'SAT tuning' (v2.html:488-489, h_mon.sat_tuning_head; its comment lists curve, PID/PWM, offsets, boiler, thermal, sensors, PV boost, TASK-1211) moves into the new SAT Settings tab together with the other user-settable SAT settings. The self-tune settings (v2.js:7763 sat_tune_title, tools section) are to be checked in the inventory: any self-tune setting the user can change belongs on the tab too; live self-tune status and advice stay display.

2026-12-05 09:02 Robert, typed in the same session with a screenshot, verbatim: "Dit deel van het technical scherm zijn geen 'SAT Settings'die moeten achterblijven op de Technical page:". The screenshot (kept at C:/Users/rvdbr/AppData/Local/Temp/claude/d9c572fbc7f8e9ee/5ec8027d-cd22-475f-a12a-e2c5910c1274/images/2.png, session scratch, may be cleared) shows the cards that STAY on the Technical tab: Health (Device, Cycle, Flame, Pressure, Setpoint, Modulation), PID controller, PWM & cycle tracking, Burner cycles (last 24 h), PWM ON phases: asked vs done, Smart features (Solar gain, Summer mode, Thermal learning, PV boost, Window detection), External sensors (Indoor sensor, Outdoor sensor), Simulation & diagnostics (incl. the Bench simulation switch) and Raw data (JSON). Reading (interpretation): everything in that image stays on Technical, also the Bench simulation switch; only the block 'SAT tuning' (v2.html:488-489) and the other user-settable SAT settings move. The shown Smart features and External sensors cards are status displays; if the inventory finds a user-settable key behind them, ask Robert before moving it.

2026-12-05 09:02 Robert, typed in the same session with a screenshot, verbatim: "Dit is onderdeel van de settings page". The screenshot (session scratch, may be cleared) is the block 'SAT tuning' as it looks today. Reading (interpretation): this is the content that becomes the SAT Settings tab. Cards and rows as seen, 40 rows: Curve (4: Heating curve slope, Heating curve self-tune, Setpoint step, PWM switch margin); PWM (4: PWM overshoot protection, Update interval, PWM cycle length, Solar freeze integral); Offsets (6: Flame-off offset, Flow offset, Valve offset, Modulation suppression delay, Modulation suppression offset, Flush threshold); Boiler (11: Manufacturer, Boiler rated input, Boiler efficiency, Gas use at min modulation, Gas use at max modulation, Boiler capacity, DHW capacity, Max flow setpoint, Min pressure, Max pressure, Max pressure drop); Thermal (5: Thermal-drop coefficient, Enable solar gain, Min rise rate, Setpoint offset, Solar min elevation); Sensors (1: Error monitoring); PV boost (6: Enable PV boost, Surplus threshold, Hold time, Setpoint boost, Max indoor temp, Max duration); Simulation (3: Enable simulation, Heat rate, Cool rate). OBSERVATIONS of otgw-docs for the designer, NOT Robert's words: PWM switch margin sits in Curve though it is a PWM rule (ADR-306); Solar freeze integral sits in PWM while the other solar rows are in Thermal; the Boiler card mixes boiler data (manufacturer, power, efficiency, gas use), flow limit and water-pressure limits; two setpoint-offset style rows (Offsets, Thermal) and a modulation-suppression pair could cluster by purpose; 'Enable simulation' (settings) next to the 'Bench simulation' switch that stays on Technical: check whether they are the same key. Robert asked for a more understandable overview: proposal of clusters goes to him first.

2026-12-05 09:03 Robert, typed in the same session with a screenshot, verbatim: "Dit is onderdeel van de sat settings page." The screenshot (session scratch, may be cleared) is the block headed 'SAT settings'. Reading (interpretation): together with the 'SAT tuning' block of 09:02 it forms the content of the new SAT Settings tab: 'SAT settings' (7 cards, 40 rows) plus 'SAT tuning' (8 cards, 40 rows) = 80 rows. Cards and rows as seen: System (7: Heating system, Appliance type, Heating mode, Push setpoint to thermostat, Follow thermostat setpoint, Fireplace mode, Take over when MQTT is lost); Presets (8: Comfort, Eco, Away, Sleep, Activity, Home preset, Sync presets via MQTT, Preset sync topic); Indoor temperature (3: Room temperature source, Use MQTT/REST as indoor temp source, Sensor max age); Averaged room sensors (10: Average several room sensors, Number of sensors, Sensor 1-4, Weight sensor 1-4); Zones (2: Number of zones, Zone sensor timeout); Weather (5: Location with Change button, Enable weather compensation, Latitude, Longitude, Update interval); Season (5: Enable summer simmer, Summer threshold, Min summer hours, Window detection, Window min open time). OBSERVATIONS of otgw-docs, NOT Robert's words: Window detection (2 rows) sits in Season though it is not a seasonal setting; Latitude and Longitude repeat the Location row of the same card; the indoor-temperature source, the MQTT/REST switch and the averaged-sensor block all answer one question (where the room temperature comes from) and sit in two cards; the push and follow thermostat switches and Fireplace mode are behaviour switches next to the system choice; preset temperatures and preset sync form one group. Open for the designer: do the two blocks stay two headed sections on the tab, or merge into one cluster list; the inventory must give the REST key of every row.
<!-- SECTION:NOTES:END -->
