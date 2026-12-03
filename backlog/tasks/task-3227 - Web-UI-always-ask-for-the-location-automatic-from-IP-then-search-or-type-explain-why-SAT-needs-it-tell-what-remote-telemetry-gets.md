---
id: TASK-3227
title: >-
  Web UI: always ask for the location (automatic from IP, then search or type),
  explain why SAT needs it, tell what remote telemetry gets
status: To Do
assignee: []
created_date: '2026-12-03T17:59:00Z'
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
- [ ] #1 Onboarding wizard has a location step when satweatherlat and satweatherlon are both 0; the GeoJS lookup starts when the step opens without a click, shows place, country, coordinates and the accuracy radius, with Use this and Change
- [ ] #2 A unit that is already 0,0 gets the same dialog on page load until a location is saved; it stops only through a deliberate Do not use a location choice that is stored on the device (mechanism of ui_onboarded checked)
- [ ] #3 Second stage: search by place or postcode with a country filter pre-filled from stage 1 (Open-Meteo, up to 8 results, UI language), pick one or type latitude/longitude; Open-Meteo.com attribution with link shown
- [ ] #4 The dialog says in plain words why the location matters (outdoor temperature for the heating curve, sun position for solar gain and self-tune) and what remote telemetry gets (only a coarse location, 0.1 degree, about 11 km, and only when telemetry is on); text in en, nl, de, el
- [ ] #5 The dialog names what is sent to whom (public IP to geojs.io, the typed query to Open-Meteo, nothing from the device) and the fetches use referrerPolicy no-referrer
- [ ] #6 Failure paths (timeout, 429, blocked by a content blocker, malformed answer, 0,0 result, no search results) fall through to manual entry and never overwrite a saved location; saved values are 2 decimals and read back
- [ ] #7 A test proves that no coordinate finer than 0.1 degree from this flow reaches the remote telemetry stream (events, settings snapshot, MQTT text)
- [ ] #8 webui test with mocked fetch covering every path of AC6, red on origin/dev and green on the change; a manual contract script against the real services; screenshots with synthetic data at 320, 375 and desktop, light and dark; phone-width check by the bench-tester; evaluate --quick 0 failed
- [ ] #9 A Proposed ADR via adr-kit covers the web UI calling two named third-party services from the browser on the user's behalf (relation to ADR-003, ADR-218, ADR-302)
<!-- AC:END -->
