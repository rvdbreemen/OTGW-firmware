---
id: "ADR-318"
title: "The web UI may call two named third-party HTTPS services from the user's browser to set the location; the gateway makes no call itself"
status: "Accepted"
date: "2026-12-04"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-003"
  - "ADR-218"
  - "ADR-219"
  - "ADR-262"
  - "ADR-302"
  - "ADR-336"
  - "ADR-337"
  - "ADR-345"
  - "ADR-362"
  - "ADR-401"
  - "ADR-414"
topics:
  - "web-ui"
  - "location"
  - "privacy"
  - "third-party-services"
  - "sat"
aliases:
  - "location lookup from the browser"
  - "GeoJS and Open-Meteo geocoding"
  - "always ask for the location"
  - "TASK-3227"
components:
  - "Web UI location step and location dialog (browser-side lookup)"
  - "Location opt-out flag on the device"
symbols:
  - "satweatherlat"
  - "satweatherlon"
  - "ui_onboarded"
  - "satGeoSupported"
  - "remoteTelemetryPrepareMqtt"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-318 The web UI may call two named third-party HTTPS services from the user's browser to set the location; the gateway makes no call itself

## Status

Accepted, 2026-12-04 (proposed 2026-12-03).

Amended by ADR-414 (Accepted 2026-12-26): the location dialog also proposes the time zone, from the same two services or from the browser, and the gateway keeps the zone that the user chose (Decision, point 5 and the Must line on storing).

Decision maker: Robert van den Breemen (maintainer). Quoted verbatim:
- 2026-12-04, DM 1578297959026790413 (06:32:36 UTC): "A", the reply to question DM 1578297668591947837 (06:31:27 UTC,
  "mag ADR-318 op Accepted?"), whose option A read "Ja, Accepted (de architect doet de poorten, ik citeer je woorden)";
- 2026-12-03 22:4x, interactive, relayed by the coordinator, on Open-Meteo: "We gaan geen goedkeuring afwachten van open
  meteo. Dus leuk dat je het netjes wilt doen maar ik voldoe aan de ToS." (Decision 1);
- 2026-12-03 22:5x, interactive, relayed by the coordinator, on the map link: "Ja doe maar open street map".

## Status History

```yaml
status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal (TASK-3227 AC9, coordinator order 2026-12-03 19:08)
    changed_via: adr-kit
  - date: 2026-12-04
    status: Accepted
    changed_by: Robert van den Breemen (DM 1578297959026790413 'A', 06:32:36 UTC; relayed by the coordinator 07:33)
    reason: "Robert, DM 1578297959026790413: \"A\" (Ja, Accepted), reply to question DM 1578297668591947837 (06:31:27 UTC) 'mag ADR-318 op Accepted?'"
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat), UI (user interface), REST (Representational State Transfer), MQTT (Message
Queuing Telemetry Transport), CORS (Cross-Origin Resource Sharing, the browser rule that lets a page read an answer from
another site), LAN (local area network), NVS (non-volatile storage), DM (Discord direct message), GDPR (the EU General
Data Protection Regulation), ToS (terms of service).

SAT needs the gateway's location (*read* in the TASK-3227 description, Robert 2026-12-03 CLI, and in the code it names):
- the outdoor temperature for the heating curve comes from a weather fetch by latitude and longitude
  (`SATweather.ino`, `fReqLat`/`fReqLon`);
- the sun position (`satSunElevationStepAt`, `SATcontrol.ino:3525`) drives the solar gain and the heating-curve
  self-tune; with 0,0 every hour is left out as `no_sun` (TASK-3179).

The location is stored in the existing settings `satweatherlat` and `satweatherlon` (the web UI rounds to 2 decimals per TASK-3227, settings row `v2.js:4683`; the firmware stores the value it receives unrounded, `settingStuff.ino:1325-1326`, and the weather fetch sends it with 4 decimals, `SATweather.ino:95`). Many
units still have 0,0. The web UI cannot use the browser's own geolocation: it needs a secure context, and the gateway is
served over plain `http://` on the LAN (ADR-003; the secure-context test at `v2.js:8299-8303`, TASK-1349 parked).

Robert decided on 2026-12-03 (CLI, recorded in TASK-3227; his words *not seen* by otgw-architect, relayed by the
coordinator at 19:08):
- every unit must have a location, and the web UI always asks for it; switching it off is a deliberate choice;
- stage 1 is automatic from the public IP address, **without a click** (his option 1);
- stage 2 is a search by place or postcode, or typed latitude and longitude; **no street-address search** (option 3);
- remote telemetry gets the location only coarse, at 0.1 degree (about 11 km).

There is a precedent: ADR-262 (Accepted) lets the web UI call the GitHub releases API from the browser, with
`credentials: 'omit'` and `referrerPolicy: 'no-referrer'`, off until the user answers a one-time question
(`v2.js:9378`). This ADR follows the same pattern for the request itself, but not for the "off until asked" part
(see Decision 3 and Consequences).

## Decision

The web UI, running in the user's browser, may call exactly two named third-party HTTPS services to find the location.
The gateway itself makes no outbound call for this, stays HTTP-only, and stores only the two existing coordinates and
one opt-out flag.

1. **The two services, and nothing else.**
   - Stage 1, GeoJS: `GET https://get.geojs.io/v1/ip/geo.json`. It answers with a place, country, coordinates and an
     accuracy radius for the public IP address of the browser. No key; CORS allows any origin (TASK-3227 description).
   - Stage 2, Open-Meteo geocoding: `GET https://geocoding-api.open-meteo.com/v1/search` with `name`, `countryCode`,
     `count=8` and `language`. No key; CORS allows any origin. A postcode works as its numeric part with the country
     code (3811 with NL); a full Dutch postcode (3811AB) returned nothing (TASK-3227 description, not re-run here).
   - Every request is sent with `credentials: 'omit'`, `referrerPolicy: 'no-referrer'` and `cache: 'no-store'`, as in
     ADR-262.
   - Any other location service is a new decision (a new ADR or an amendment of this one).
   - **The place search ships on.** Open-Meteo's terms say "You may only use the free API services for
     non-commercial purposes" and list "Commercial products or promotional activities" as commercial use
     (https://open-meteo.com/en/terms, read 2026-12-03 by a web-fetch agent). Robert decided that the firmware complies
     with these terms and that no permission is asked from Open-Meteo. His words (interactive, 22:4x on 2026-12-03,
     relayed by the coordinator): "We gaan geen goedkeuring afwachten van open meteo. Dus leuk dat je het netjes wilt
     doen maar ik voldoe aan de ToS." This is the maintainer's own compliance judgement; this ADR states no answer or
     position from Open-Meteo.
   - **Attribution is required** wherever Open-Meteo data or search results are shown: the text "Weather data by
     Open-Meteo.com" with a link to https://open-meteo.com, and "Location data based on GeoNames" next to the place
     search results. This is the licence's own condition (https://open-meteo.com/en/licence, CC BY 4.0: "You must
     include a link next to any location Open-Meteo data are displayed"), and Robert's compliance claim rests on it.
     A screen that shows Open-Meteo weather values or search results without the credit is a bug.
   - Next to stage 1 and stage 2 the dialog keeps typed latitude and longitude, with a link to OpenStreetMap that opens
     in a new tab so the user can read off the coordinates:
     `https://www.openstreetmap.org/?mlat=<lat>&mlon=<lon>#map=<zoom>/<lat>/<lon>`. It is a plain link opened only by
     the user's click: neither the gateway nor the page makes any request to OpenStreetMap before that click, so it
     needs no service decision. Robert chose the site (interactive, 22:5x on 2026-12-03, relayed by the coordinator):
     "Ja doe maar open street map".
   - This ADR does not govern the gateway's own weather fetch from Open-Meteo (`SATweather.ino:95`, plain HTTP, every
     15 min by default). Robert's compliance statement above covers the same terms; the attribution rule applies to
     the screens that show its values.
2. **The gateway makes no call.** ADR-003 stays: the gateway serves plain HTTP and opens no TLS connection for this.
   ADR-218 (outbound TLS from the gateway on boards with PSRAM) does not apply: the browser makes the request, so the
   gateway needs no TLS client, no PSRAM and no flash for it.
3. **When the requests are made.**
   - GeoJS: automatically, without a click, when the location step of the first-time wizard or the location dialog opens
     and `satweatherlat` and `satweatherlon` are both 0 (Robert's option 1). This differs on purpose from ADR-262, which
     asks first; the cost is named under Consequences.
   - Open-Meteo: only when the user types a search and starts it (the user's initiative).
   - No street-address search, and no reverse lookup of coordinates.
4. **What the services receive, and what the user is told.**
   - GeoJS receives the browser's public IP address, the browser's User-Agent, the time of the request and the
     address of the gateway's page (the `Origin` header, below).
   - Open-Meteo receives the typed text, the country code, the UI language, the public IP address, the User-Agent and
     the `Origin` header.
   - **Origin header (FACT, bench capture 2026-12-03,
     `OTGW-field-data/bench-63/2026-12-03_task3227_geojs_origin/headers.json`):** a `fetch` from the unit page
     (`http://192.168.88.63`) to `get.geojs.io` with `referrerPolicy: 'no-referrer'` sent `Referer: ""` and
     `origin: http://192.168.88.63`, as the Fetch standard requires for a CORS request. So `no-referrer` removes the
     `Referer` header but not the `Origin`, and both services see the gateway's LAN address (a private address,
     usually 192.168.x.x or 10.x.x.x). Measured in headless Chrome 158; other browsers follow the same standard but
     were not captured. The same holds for the ADR-262 request to GitHub (see Related Decisions).
   - The dialog names this in plain words before the search, and next to the automatic result: "your public internet
     address and the address of this page go to geojs.io; what you type goes to open-meteo.com; nothing is sent from
     the gateway itself".
     The Open-Meteo and GeoNames credits are shown with a link (required, Decision 1).
5. **What is kept.** Only the chosen coordinates, rounded to 2 decimals, in `satweatherlat` and `satweatherlon`. No
   answer of either service is stored or cached, on the gateway or in the browser. A failure (timeout, HTTP 429, a
   content blocker, a malformed answer, a 0,0 result, no search results) falls through to manual entry and never
   overwrites a saved location.
6. **A deliberate opt-out is stored on the gateway, as a new UI flag.**
   - The UI flags already live in firmware settings: `settings.ui.bOnboarded` (`UItypes.h:26`), written to
     `settings.ini` (`settingStuff.ino:371`), read back (`:1096`), served by `GET /api/v2/settings`
     (`restAPI.ino:4332`), whitelisted for POST (`restAPI.ino:4676`) and hidden from the settings list in the web UI
     (`v2.js:4790`). `updatecheckasked` (ADR-262) follows the same path (`UItypes.h:29`, `settingStuff.ino:374`,
     `:1098`, `restAPI.ino:4335`, `:4677`).
   - So the opt-out needs **one new firmware settings key** on that path: `ui_locationoptout`, field
     `settings.ui.bLocationOptOut`, named after `ui_onboarded` / `settings.ui.bOnboarded`. It is a boolean, default false, and it is not a SAT setting: SAT keeps reading only the coordinates.
   - Rejected stores: browser `localStorage` (per browser, so the question comes back on every phone and laptop, against
     "stored on the device", TASK-3227 AC2), and a sentinel coordinate (SAT reads the coordinates).
7. **Remote telemetry gets the location only coarse.** When the user has turned remote telemetry on, a latitude or
   longitude reaches the stream only rounded to 0.1 degree. That is already the rule (`docs/telemetry/field-list.md:31-36`
   and `:66`; `RemoteTelemetryDevice.h:658`, `:676`). This ADR adds no field and no data category, so `consent_ver`
   does not change (ADR-302 decision 2). TASK-3227 AC7 proves with a test that no coordinate finer than 0.1 degree
   from this flow reaches the stream.
8. **Text.** All new dialog text goes through `t()` with keys in the en, nl, de and el packs (ADR-219).

## Decision Contract

### Must

- Call only `get.geojs.io/v1/ip/geo.json` and `geocoding-api.open-meteo.com/v1/search`, from the browser, with
  `credentials: 'omit'`, `referrerPolicy: 'no-referrer'` and `cache: 'no-store'`.
- Start the GeoJS request only while the location is 0,0 and the location step or dialog is open; start an Open-Meteo
  request only on the user's own search.
- Tell the user in the dialog what goes to which service. Show "Weather data by Open-Meteo.com" with a link, and
  "Location data based on GeoNames", wherever Open-Meteo data or search results appear (required).
- Store only the chosen coordinates (2 decimals) and the opt-out flag; store the opt-out on the gateway.
- Fall through to manual entry on every failure, without overwriting a saved location.

### Must Not

- Let the gateway call any location service, or open a TLS connection for it.
- Search for a street address, or send coordinates to a service (no reverse lookup).
- Store or cache a service answer, or the public IP address, anywhere.
- Send a latitude or longitude finer than 0.1 degree into the remote telemetry stream.
- Store the opt-out only in the browser.

### Exceptions

- None.

### Verification

- TASK-3227 AC8: a web UI test with a mocked `fetch` covers every failure path of Decision 5 and the request options
  of Decision 1 (red on origin/dev, green on the change).
- TASK-3227 AC7: a test on the real redaction proves the 0.1 degree rule for this flow.
- A manual contract script against the two real services, and a browser capture of the request headers (`Origin`,
  `Referer`, cookies), recorded in TASK-3227.
- Source check: no other third-party host in the location code of `v2.js`.

## Alternatives Considered

- **Browser geolocation (`navigator.geolocation`).** Precise and needs no third party, but browsers allow it only in a
  secure context; the gateway is plain HTTP on the LAN (ADR-003). Not usable. Rejected (TASK-1349 parked).
- **The gateway looks the location up itself.** Needs a TLS client on the gateway (ADR-218: PSRAM boards only, about
  100 KB of flash), and the service would see the home's public IP address anyway. More flash and more code for the same
  privacy result. Rejected.
- **Ask first, then look up (as ADR-262).** One extra click before the IP address leaves the browser. Robert chose the
  automatic lookup (option 1). Rejected by his decision; the cost is under Consequences.
- **Manual entry only.** No third party at all, but many users do not know their coordinates, so units stay at 0,0 and
  SAT runs without weather and sun. Kept as the fallback, rejected as the only path.
- **Other services (Nominatim, ip-api.com, ipinfo.io).** Not examined in depth for this ADR. Nominatim's usage policy
  requires an identifying User-Agent and forbids heavy use (not re-read here); several IP services need a key or allow
  only non-commercial use. The two chosen need no key and allow CORS. Rejected for now; open to revisit with the terms
  check.

## Consequences

**Positive:**

- Units get a location with one confirmation, so SAT gets outdoor temperature and sun position.
- The gateway stays HTTP-only and spends no flash on TLS for this.
- The privacy contract of remote telemetry is unchanged: nothing new is sent, and the location stays at 0.1 degree.

**Negative:**

- **The public IP address goes to GeoJS before the user has clicked anything.** The dialog explains it next to the
  result, not before. Under GDPR an IP address can be personal data, so this is a disclosure to a third party on the
  user's behalf. *Mitigation:* only while the location is 0,0 and the dialog is open, no cookies, no referrer, nothing
  stored, and the opt-out stops it. Robert decided this trade-off (option 1).
- **The gateway's LAN address goes along** in the `Origin` header (Decision 4, FACT from the bench capture). It is a
  private address that says little outside the home network, but it is sent. *Mitigation:* the dialog says it; a
  browser cannot drop the `Origin` header of a CORS request.
- **Terms compliance is the maintainer's judgement, not a confirmation by Open-Meteo.** Open-Meteo's free API is for
  non-commercial use; Robert judged that the firmware complies (Decision 1) and asked no permission. *Mitigation:* the
  required attribution on every screen that shows Open-Meteo data; if Open-Meteo objects, stage 2 is removed or
  replaced through an amendment of this ADR, and the typed coordinates keep working (Decision 5).
- **A dependency on two free services.** If either changes or stops, the flow falls back to manual entry
  (Decision 5). No firmware update is needed to survive it.
- **One more firmware settings key** (Decision 6), with its GET, POST whitelist and hide-row entries.

## Open Questions

- [x] Open-Meteo terms. — **Answered** 2026-12-03 by Robert (interactive, 22:4x, relayed by the coordinator): no
  permission request; "ik voldoe aan de ToS". The place search ships on, with the required attribution (Decision 1).
- [x] GeoJS terms of service: read and record what they allow. — **Answered** 2026-12-03 (web-fetch agent, quotes not
  re-opened by otgw-architect): https://www.geojs.io/tos/ has no clause on commercial use; "You must not use an
  excessive amount of API requests and querying", and GeoJS "reserves the right to limit the amount of allowed
  requests". The home page says "No rate limits (yet)"; https://www.geojs.io/privacy/ says "GeoJS does not currently
  store access logs, only error logs". The data come from MaxMind GeoLite; no attribution requirement is stated. One
  call per setup is allowed.
- [x] The map site of the link in the dialog. — **Answered** 2026-12-03 by Robert (interactive, 22:5x, relayed by the
  coordinator): "Ja doe maar open street map". Decision 1 names the OpenStreetMap link.
- [x] Does the `Origin` header with the gateway's LAN address reach the services? — **Answered** 2026-12-03 by the
  bench-tester's capture (`OTGW-field-data/bench-63/2026-12-03_task3227_geojs_origin/headers.json`): yes, `origin:
  http://192.168.88.63` with `Referer: ""`. Decision 4 and the dialog text say so.
- [x] The name of the opt-out key. — **Answered** 2026-12-04 by the architect: `ui_locationoptout`, field
  `settings.ui.bLocationOptOut`, after the existing `ui_onboarded` key (`settingStuff.ino:371`, `restAPI.ino:4332`,
  `UItypes.h:26`); a naming choice within that pattern, not a maintainer decision.

## Related Decisions

- **ADR-003 (HTTP only, no HTTPS)**: complied with. The gateway serves plain HTTP and makes no TLS call for this.
- **ADR-218 (outbound TLS on PSRAM boards)**: not used; the browser makes the requests.
- **ADR-262 (update check from the browser)**: the same request pattern; this ADR differs in starting without a
  question. **Amends ADR-262 on one sentence:** its Decision says `referrerPolicy: 'no-referrer'` means "not the
  gateway's LAN (local area network) address" goes to GitHub. The capture above shows the `Origin` header still carries
  it. Read ADR-262 as: no cookies and no `Referer` go to GitHub; the `Origin` header with the gateway's LAN address does.
  The rest of ADR-262 is unchanged.
- **ADR-302 (remote telemetry: collected, consent)**: unchanged; the location stays at 0.1 degree and no new field
  or category is added.
- **ADR-219 (web UI translation)**: the dialog text goes through `t()` in all packs.

## References

- TASK-3227 (implementation, AC1-AC9), TASK-3179 (self-tune hint), TASK-1349 (HTTPS geolocation, parked).
- `src/OTGW-firmware/data/v2.js:4683`, `:4790`, `:8299-8303`, `:9378`; `src/OTGW-firmware/UItypes.h:26`, `:29`;
  `src/OTGW-firmware/settingStuff.ino:371`, `:374`, `:1096`, `:1098`; `src/OTGW-firmware/restAPI.ino:4332`, `:4335`,
  `:4676-4677`; `src/OTGW-firmware/RemoteTelemetryDevice.h:658`, `:676`; `docs/telemetry/field-list.md:31-36`, `:66`
  (all at origin/dev 392e367fd).
- GeoJS: https://www.geojs.io/ (endpoint https://get.geojs.io/v1/ip/geo.json).
- Open-Meteo geocoding API: https://open-meteo.com/en/docs/geocoding-api; terms: https://open-meteo.com/en/terms.
- Fetch standard, the Origin header on CORS requests: https://fetch.spec.whatwg.org/#origin-header.
