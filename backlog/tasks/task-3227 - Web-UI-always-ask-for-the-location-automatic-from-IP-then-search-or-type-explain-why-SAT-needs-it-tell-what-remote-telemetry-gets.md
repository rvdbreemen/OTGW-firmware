---
id: TASK-3227
title: >-
  Web UI: always ask for the location (automatic from IP, then search or type),
  explain why SAT needs it, tell what remote telemetry gets
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T17:59:00Z'
updated_date: '2026-12-04 21:52'
labels:
  - webui
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1040000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-03 18:5x (CLI): every unit must have a location, for SAT. Two-stage flow in the web UI: (1) automatic from the public IP, (2) the user confirms, searches (place, postcode, country) or types latitude/longitude. Location is ALWAYS asked; switching it off must be a deliberate choice. Decisions: automatic lookup without a click (Robert chose option 1), no street-address search (option 3). Browser geolocation is not usable on http://LAN (secure context only; v2.js satGeoSupported, TASK-1349 parked), so the browser calls two HTTPS services: GeoJS (https://get.geojs.io/v1/ip/geo.json, CORS *, no key, accuracy radius in km) then Open-Meteo geocoding (https://geocoding-api.open-meteo.com/v1/search?name=...&countryCode=..&count=8&language=.., CORS *, no key; postcode works as the numeric part with countryCode, e.g. 3811 + NL; a full NL postcode 3811AB returned nothing). The device stays HTTP-only (ADR-003) and makes no call itself. No firmware change planned except possibly one ui_ key for the deliberate opt-out (check how ui_onboarded is stored). Stores satweatherlat/satweatherlon (existing settings, v2.js:4287, 2 decimals). Why it matters, to be shown to the user in plain words: (a) the outdoor temperature for the heating curve comes from the weather fetch by latitude/longitude (SATweather.ino fReqLat/fReqLon); (b) the sun position (satSunElevationStepAt, SATcontrol.ino:3525) drives solar gain and the heating-curve self-tune; with 0,0 every hour is left out as no_sun (TASK-3179). Remote telemetry (only when the user turned it on): the location goes along ONLY coarse, at 0.1 degree (about 11 km), per the privacy review 2026-11-27 (RemoteTelemetryDevice.h:658 comment; to be proven by a test). Related: TASK-3179 (hint in the self-tune card, to be covered by this dialog), TASK-1349 (HTTPS geolocation, parked). Open: terms of use of Open-Meteo for an open-source product (non-commercial free tier, nothing stated for firmware; licence page unreadable) and GeoJS terms of service (not read): Robert/coordinator check before release.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Onboarding wizard has a location step when satweatherlat and satweatherlon are both 0; the GeoJS lookup starts when the step opens without a click, shows place, country, coordinates and the accuracy radius, with Use this and Change
- [x] #2 A unit that is already 0,0 gets the same dialog on page load until a location is saved; it stops only through a deliberate Do not use a location choice that is stored on the device (mechanism of ui_onboarded checked)
- [x] #3 Second stage: search by place or postcode with a country filter pre-filled from stage 1 (Open-Meteo, up to 8 results, UI language), pick one or type latitude/longitude; Open-Meteo.com attribution with link shown
- [ ] #4 The dialog says in plain words why the location matters (outdoor temperature for the heating curve, sun position for solar gain and self-tune) and what remote telemetry gets (only a coarse location, 0.1 degree, about 11 km, and only when telemetry is on); text in en, nl, de, el
- [ ] #5 The dialog names what is sent to whom (public IP to geojs.io, the typed query to Open-Meteo, nothing from the device) and the fetches use referrerPolicy no-referrer
- [x] #6 Failure paths (timeout, 429, blocked by a content blocker, malformed answer, 0,0 result, no search results) fall through to manual entry and never overwrite a saved location; saved values are 2 decimals and read back
- [x] #7 A test proves that no coordinate finer than 0.1 degree from this flow reaches the remote telemetry stream (events, settings snapshot, MQTT text)
- [ ] #8 webui test with mocked fetch covering every path of AC6, red on origin/dev and green on the change; a manual contract script against the real services; screenshots with synthetic data at 320, 375 and desktop, light and dark; phone-width check by the bench-tester; evaluate --quick 0 failed
- [ ] #9 A Proposed ADR via adr-kit covers the web UI calling two named third-party services from the browser on the user's behalf (relation to ADR-003, ADR-218, ADR-302)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 01:30 webui: implementation in lane lane/ba-3211 (uncommitted until this note). Evidence: tests/webui/location-dialog-3227.test.mjs 13/13 green (geo ok, 429/blocked/malformed/0,0, timeout, typed coords, failed 2nd POST rollback, opt-out two-step, Settings row, wizard step, place search + credit, phone 320/375, SAT weather credit en/nl, OSM map link); mutant (credit anchor removed) turns place-search and weather-credit tests red 2/2; tests/test_location_optout_setting.py 6/6 green, 4 of 6 red on origin/dev; python scripts/run_tests.py 482 passed 0 failed 2 skipped; python evaluate.py --quick 0 FAIL 100 percent; webui gates v2-undefined-names, v2-nested-helper-scope, setting-hints-two-lines, i18n-lang, i18n-no-hardcoded, lang-menu, sat-detect-location, sat-weather-hint-link, remote-telemetry-optin all green, one file per run.

Found while testing: locEsc used a regex literal containing a double quote, which the v2-nested-helper-scope scanner (no regex-literal support) read as a string start and so misjudged scope for 38 later functions; replaced by split/join. Also my own regex-replace had turned typeForm into infinite recursion (3 tests hit the 150 s limit); fixed.

NOT verified yet: AC4 and AC5 wording against the live dialog copy by a native reader; AC8 screenshots (320/375/desktop, light/dark), manual contract run against real GeoJS/Open-Meteo, phone-width check by bench-tester; no native review of NL/DE/EL copy (Greek is a draft); real device not flashed. Follow-up needed: credit the other Open-Meteo-derived values (Home outdoor tile when from weather fetch, SAT page satOut tile).

2026-12-04 01:41 build: beta.533 githash 3250287 (HEAD 325028777 on origin/dev d9773d745), esp32-combo, app 2279904 B of 2424832 B, free 144928 B; artifacts in wt-ba-3211/build/ (.ino.bin, .littlefs.bin, -flash.zip), archive OTGW-build-archive/2.0.0-beta.533+3250287.zip. Label 527 was first taken by a build on another lane; re-bumped to 533 on the coordinator's order. Bench run requested via the coordinator (0,0 unit, unit with coordinates, phone width, no outbound call from the gateway, weather credit).

Not verified (verbatim): real GeoJS/Open-Meteo contact; screenshots at 320, 375 and desktop, light and dark; native review of NL/DE/EL copy (Greek is a draft); nothing run on a device. ADR-318 is still Proposed (AC9 is the architect's).

2026-12-04 02:12 bench result beta.533+3250287 (.76 and .63, externals mocked): PASS dialog on 0,0 with GeoJS fetch without click, opt-out two steps saved and survives reload, no dialog and 0 external calls with coordinates, phone 320/375 no scroll and 44 px buttons. Settings row shows coordinates only, by design (spec docs/design/location-dialog-3227.md:119, no place name stored; map link only in the dialog coordinate form, v2.js locMapUrl). Open: weather credit on a unit with SAT UI on, opt-out persistence over a reboot, packet-level gateway outbound check, real GeoJS/Open-Meteo contact.

2026-12-04 02:16 webui: correction to the 02:12 bench line above: my announcement that the Settings row shows place name and a map link was wrong. The spec says coordinates only (docs/design/location-dialog-3227.md:119) and the map link lives only in the dialog coordinate form; build 533 matches the spec. PUSH HOLD by the coordinator: ADR-318 is still Proposed (third-party calls from the browser, a privacy decision for Robert); push only after his yes or a changed ADR. Lane wt-ba-3211 and the beta.533 artifacts are kept until then, no rebuild.

2026-12-04 16:45 webui: ADR-318 is Accepted on origin/dev (c220587d2, Robert answered A, coordinator relay 16:43), so the earlier line 'ADR-318 is still Proposed' is outdated and AC9 is covered by the Accepted ADR. The push hold is lifted. Lane rebuilt as one web bundle with TASK-3225 and TASK-3047: branch lane/ba-3211 HEAD f02c34d28 on origin/dev e7e08a63e, this task re-bumped to beta.539 (the old beta.533 artifacts no longer match). Waits for the 3129 push, then rebase, re-bump, firmware build (key ui_locationoptout), bench read-back and screenshot run.

2026-12-04 20:20 webui: bench read-back of beta.542+e0d2b43 on .76 (headless Chrome via CDP, synthetic data, evidence OTGW-evidence-3227-bench): dialog, opt-out, wizard-after-opt-out and telemetry card pass; finding: dialog and wizard stayed English for NL/DE/EL when the language pack arrived after the first render (4 of 4 runs on the no-PSRAM unit, which answers 503 and the page retries after 3 s). Fix in this bundle: an open dialog and the wizard step are rebuilt when the pack arrives (locRerenderAll, wizard render keeps the location host so the lookup is not repeated). Tests: two new cases in location-dialog-3227.test.mjs, red on e0d2b43 (title stays 'Set your location'), 16/16 green on the fix.

2026-12-04 22:58 webui: PUSHED to origin/dev as e99286e8c (lane rebase, banner beta.549, benched binary 94d07b2 on .76: CDP run 22:35-22:44, dialog NL/DE/EL translated, wizard location step, opt-out and coordinates without dialog and with 0 GeoJS calls, 0 console errors; bench-tester FINAL OK, settings diff empty). Not shown on hardware: the late language pack path (host test only: red on e0d2b43, green on 14c42d81f) and any soak. Flag from the bench-tester after my run: hd_min_free_heap 27136 -> 676 and min_max_block 23540 -> 3188 on .76 (ws 3, timewait 10, files 1, rest_503 20, no crash, no reboot). n=1, no 14c42d8 baseline, a low-water mark and not a trend, in a multi-connection harness window on a no-PSRAM unit (TASK-3024 class). Coordinator decision A (22:58): push as is, follow-up task for a quiet re-measure. The first-try 503 on the NL dialog check: only the last try's failure list was kept; most likely my harness (settings and health rewrites and the i18n pack fetched outside the serialised chain, 3-4 requests in flight against ADR-300's cap), an inference and not measured.
<!-- SECTION:NOTES:END -->
