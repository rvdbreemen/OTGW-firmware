# Review: browser geolocation through a hosted HTTPS helper page

Agent: Claude (otgw-architect), 2026-12-05 00:2x laptop time. Order: coordinator 00:12. Read-only review. No ADR is accepted, no code written.

Inputs:
- Two research reports (coordinator's session, 2026-12-04):
  - report 1: "Browser-geolocation vanaf een plain-HTTP firmware-pagina", with its critic section;
  - report 2: "Locatie van een laptop of pc vanuit de browser" (mylocation.org).
- Primary sources opened by me at origin/dev 5f52f6959:
  - ADR-318 (Decision 1, 3, 4, 5; Decision Contract; Alternatives);
  - ADR-321 Decision 7 (`:125-127`);
  - ADR-218 (Status, Decision);
  - `src/OTGW-firmware/data/v2.js`, the location dialog (`:8771-8990`) and its English texts (`:134-135`).

Labels: FACT = opened by me. REPORT = a research report's claim, which I did not re-check against the web. INFER = my reading.

## Verdict

Do not build the helper page now. Its gain is accuracy the firmware does not use. The wrong-city risk it is meant to fix is better and more cheaply fixed inside the existing ADR-318 dialog. The cheapest fix is one constant and one condition in `v2.js` (see 3).

## 1. Fit with ADR-318, ADR-321 and ADR-218

A helper page needs a new ADR that amends both ADR-318 and ADR-321. ADR-218 is not touched.

- **ADR-318:**
  - FACT: it allows exactly two hosts, GeoJS and Open-Meteo geocoding, and says "Any other location service is a new decision (a new ADR or an amendment of this one)" (Decision 1).
  - FACT: its Decision Contract pins `credentials: 'omit'`, `referrerPolicy: 'no-referrer'` and `cache: 'no-store'` on every request.
  - A helper reached by `window.open` or a navigation is a third host. Those three fetch options do not apply to a navigation. The amendment must name substitute controls: `<meta name="referrer" content="no-referrer">` on the device page, a per-request nonce, and rounding in `locCheck()`.
  - FACT: browser geolocation is listed under Alternatives as "Not usable. Rejected (TASK-1349 parked)", only because the page is not a secure context. The popup route was not weighed there. So the amendment may reopen it without contradicting the record.
- **ADR-321 Decision 7:**
  - FACT: "What Pages holds: release images and manifests only. No settings, no secrets, no per-user or per-device data." Enabling or pushing Pages needs Robert's explicit yes for that one action.
  - A helper page is neither a release image nor a manifest, so hosting it on Pages needs an amendment of Decision 7 and Robert's yes.
  - REPORT (critic, A.1), INFER plausible: a project Pages site shares its origin with every other Pages page of the account (origin = scheme, host, port; no path). A pinned origin therefore does not isolate the helper; a nonce or a separate origin is required. This also weighs against Pages.
- **ADR-218:**
  - FACT: Accepted; it is about the gateway as a TLS client.
  - The helper runs in the browser, so the gateway opens no TLS connection. ADR-318 Decision 2 already says the same for the current dialog. No conflict.

## 2. Is it worth it?

No, for this use.

- FACT: only the chosen coordinates are kept, rounded to 2 decimals (ADR-318 Decision 5): about 1.1 km of latitude.
- INFER: any source that is right to about 1 km gives the same stored value. For SAT, that is the outdoor temperature from a weather grid plus the sun position.
  - REPORT 2: sunrise moves about 3.5 s per km east-west at 52 N.
  - REPORT 2, unsourced: weather grid cells are a few km.
- A town-level answer (Open-Meteo search, already allowed) is enough. Wi-Fi or GPS accuracy adds nothing after rounding.
- REPORT 2: mylocation.org's "more accurate" part is plain `navigator.geolocation` after a click, so there is no better technique to copy.
- The real risk is the IP lookup naming the wrong town. REPORT 2: the researcher's GeoJS test gave a 50 km radius; ISP gateways and VPNs can name another city.
- The helper does not remove that risk for users who never click it. It adds:
  - a permanent third host to maintain;
  - a threat model: target-origin spoofing with a lasting grant, fragment injection in option B, and the shared Pages origin;
  - unverified browser behaviour: report 1 says every browser claim is untested, and its spike E0-E6 has not run;
  - two ADR amendments and a Pages yes.

## 3. Recommendation: the cheapest fix for the wrong-city risk

The dialog already does most of it. FACT, `v2.js`:
- the GeoJS result is shown as a card ("near" place, country, coordinates and the radius in km);
- nothing is saved until the user presses "Use this location" (`:8967-8973`);
- the user can search a town (Open-Meteo, `count=8`) or type coordinates with an OpenStreetMap link (ADR-318 Decision 1);
- when the radius is large, the card shows "This is a rough guess. It follows your internet provider, which can be far from home. Check it, or search for your town." and puts "Change" before "Use" (`:8968`, `:8972`, text `:134`).

Two gaps, both in one line of `v2.js:8968`. FACT: `rough = g.km !== null && g.km > LOC_ROUGH_KM`, with `LOC_ROUGH_KM = 50` (`:8773`).
- **A 50 km radius is not flagged.** The test is strictly greater than 50. REPORT 2 measured exactly 50 km from GeoJS, so the typical answer may get no warning. Not checked by me against a live GeoJS answer.
- **An unknown radius is not flagged.** `g.km === null` gives `rough = false`.

Cheapest fix (S, a web UI task under ADR-318, no new ADR, no new host):
1. Treat every IP result as rough unless its radius is known and small: `rough = g.km === null || g.km >= LOC_ROUGH_KM`. Better still, lower `LOC_ROUGH_KM` to 25, or always show the warning: an IP location is never better than town level.
2. Optionally open the dialog on the town-search tab with the GeoJS town pre-filled, so confirming means seeing the town name in the search result list.
3. Host test: a GeoJS answer with `accuracy` 50 and one without `accuracy` both render the warning, and "Change" comes first. It is red on origin/dev for both cases.

This changes no service, no request, no stored data and no text that names a service. It stays inside the ADR-318 Decision Contract.

Keep report 1's design (popup plus `postMessage`, nonce, allow-list, redirect fallback with confirm) as the reference if Robert later wants browser geolocation anyway. In that case:
- run the 1-day spike E0-E6 on a throwaway host first (not the project Pages site);
- then write one ADR that amends ADR-318 and ADR-321, with a nonce bound to each request and a dedicated origin.

TASK-1349 stays parked.

## Not verified

- Any browser behaviour: report 1, section 7. Nothing was run.
- The 50 km GeoJS radius: REPORT 2's own test. Real answers vary by provider. I made no GeoJS call.
- The Pages shared-origin point: the critic's reading. I did not check GitHub's documentation.
- Weather grid size: unsourced in report 2.
