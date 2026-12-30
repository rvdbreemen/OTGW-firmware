---
id: "ADR-327"
title: "Browser geolocation may set the location only on a secure page, rounded to 2 decimals, with no third service and no gateway call (amends ADR-318)"
status: "Accepted"
date: "2026-12-06"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-414"
topics:
  - "web-ui"
  - "location"
  - "geolocation"
  - "privacy"
  - "secure context"
aliases:
  - "device location"
  - "Use my device location"
  - "navigator.geolocation"
components:
  - "v2.js location dialog"
symbols:
  - "satGeoUsable"
  - "useGps"
  - "locCheck"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-327 Browser geolocation may set the location only on a secure page, rounded to 2 decimals, with no third service and no gateway call (amends ADR-318)

## Status

Accepted, 2026-12-06. Guideline-level (ADR-080): no CI gate; the web UI test named under Verification covers it. Amends ADR-318 (Accepted, unchanged) on one point: its rejected alternative "Browser geolocation".

Origin: otgw-architect's independent review of commit 7db1bc9ab (TASK-3284, lane-ux-satset, not on `origin/dev` at the time of writing), finding B, routed by the coordinator on 2026-12-05 12:48.

## Status History

```yaml
status_history:
  - date: 2026-12-05
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Coordinator order 12:48: finding B of the TASK-3284 review (ADR-318 lists browser geolocation as rejected, the new location dialog offers it on a secure page)"
    changed_via: adr-kit
  - date: 2026-12-06
    status: Accepted
    changed_by: "User: Robert van den Breemen (interactive, 17:10)"
    reason: "Robert interactive (coordinator session, 2026-12-06 17:10): 'Ja, accepteren (Recommended)'; relayed by the coordinator 17:10."
    changed_via: adr-kit lifecycle
```

## Context

Terms: **web UI** (user interface, the pages `v2.html`/`v2.js` that run in the user's browser); **secure context** (a page served over HTTPS (HyperText Transfer Protocol Secure) or from localhost; browsers expose `navigator.geolocation` only there); **GPS** (here: the browser's device-location API, whatever source the browser uses); **REST** (the gateway's HTTP API); **ADR** (Architecture Decision Record).

ADR-318 lets the web UI call two named third-party HTTPS services to find the location, and the gateway makes no call itself. Under Alternatives Considered it says of browser geolocation: "Precise and needs no third party, but browsers allow it only in a secure context; the gateway is plain HTTP on the LAN (ADR-003). Not usable. Rejected (TASK-1349 parked)" (`docs/adr/ADR-318-...md:220-221`). The reason given is that it cannot work on plain HTTP, not that it is unwanted.

FACT (opened 2026-12-05): before TASK-3284 the web UI already used browser geolocation behind the same gate. At 56a89ff08 (parent of 7db1bc9ab), `satDetectLocation()` (`v2.js:8460`) returned with "needs HTTPS" when `satGeoUsable()` was false (`:8461`), rounded with `toFixed(2)` (`:8464`), and the Detect button got its click handler and stayed visible only when `satGeoUsable()` held (`:8605`, `:8624`). That code ran under ADR-318 without being named in it.

FACT (commit 7db1bc9ab, TASK-3284): the Detect button is gone; the location dialog gets a third tab, "Use my device location", only when `satGeoUsable()` holds (`v2.js:9097`). `satGeoUsable()` is `window.isSecureContext !== false && !!navigator.geolocation` (`v2.js:8514`). `useGps()` (`v2.js:9082`) passes the browser's position through `locCheck()` (`v2.js:8923-8931`: range check, `locRound2` to 2 decimals, 0,0 refused) and then saves it through the dialog's own save path, the same one the two services and the typed coordinates use. On plain HTTP, which is how the gateway serves the page (ADR-003), the tab does not exist.

So the record and the code disagree in wording only: ADR-318 calls the alternative "Rejected", while the code offers it where it can work. ADR-318 is Accepted and immutable; this ADR records the narrower rule.

## Decision

The web UI may use the browser's geolocation API to set the location, only on a secure page, only after the user picks it in the location dialog, with the position rounded to 2 decimals through `locCheck()`, and saved through the same path as the other location sources; it adds no third-party service to ADR-318's two and makes the gateway call nothing.

This amends ADR-318's Alternatives Considered entry "Browser geolocation (`navigator.geolocation`) ... Rejected": it is allowed on a secure page and stays unavailable on plain HTTP. Everything else in ADR-318 stands, in particular "exactly two named third-party HTTPS services" and "the gateway makes no call itself".

## Decision Contract

### Must

- Offer device location only when `satGeoUsable()` is true (secure context and `navigator.geolocation` present).
- Ask the browser only after an explicit user action (the "Use my device location" button); never on page load.
- Pass the position through `locCheck()` before saving: range check, 2 decimals (about 1 km), 0,0 refused.
- Save through the dialog's save path (`satweatherlat`, then `satweatherlon`, over the gateway's REST settings route), like the other sources.
- Show a reason when the browser refuses or fails (permission denied, unavailable, timeout).

### Must Not

- Add a third-party service, or a fetch by the web UI itself, for device location.
- Make the gateway call any location service.
- Save more than 2 decimals, or store or send the unrounded position anywhere.
- Show the device-location tab on a plain HTTP page.

### Exceptions

- None.

### Verification

- `tests/webui/sat-settings-tab-3284.test.mjs:138` (at 7db1bc9ab): on a secure page the dialog has the device-location tab and saves lat then lon with 2 decimals; on `isSecureContext = false` it has no such tab. Run 2026-12-05 by otgw-architect in wt-ux-satset: "tests 7 pass 7 fail 0 skipped 0".
- Missing: the error branch of `useGps()` (codes 1, 2, 3) has no test since `tests/webui/sat-detect-location.test.mjs` was deleted in 7db1bc9ab; routed to the UX lane (review finding C). This ADR should not be accepted before that test exists.

## Alternatives Considered

- **Leave ADR-318 as it is.** The code would contradict an Accepted record that calls the option "Rejected", and a reviewer would have to rediscover that the rejection was about plain HTTP only. Rejected.
- **Remove the device-location tab to match ADR-318.** Removes a working, more precise option for users behind an HTTPS reverse proxy, a case the code has supported since TASK-1257, for no privacy gain (no third party is added). Rejected.
- **Supersede ADR-318 as a whole.** ADR-318's decision is right and unchanged; only one rejected alternative becomes allowed under conditions. An amendment is the smaller record. Rejected.

## Consequences

**Positive:**

- The record matches the code: the third location source is named, with its conditions.
- No new party sees anything: the web UI makes no extra request for it.

**Negative:**

- INFER, not verified: a browser may resolve the position through its own location provider (for example a network location service of the browser vendor). That request is made by the browser, outside the web UI's control and outside ADR-318's list; the user grants it through the browser's own permission prompt. Mitigation: the tab's help text says the browser asks for permission; the tab appears only on HTTPS, which most users of the gateway do not have.
- One more path in the location dialog to keep tested (see Verification, the missing error-branch test).

## Open Questions

- [x] Robert: is browser geolocation on a secure page wanted as a third location source (yes = accept this ADR; no = the UX lane removes the tab and ADR-318 stays as it is)? — **Answered 2026-12-06 by User: Robert van den Breemen (interactive, 17:10):** Yes. Robert, interactive 2026-12-06 17:10, chosen option: "Ja, accepteren (Recommended)" (relayed by the coordinator 17:10).

## Related Decisions

- **ADR-318** (Accepted): amended on its rejected alternative "Browser geolocation"; its two-service list and no-gateway-call rule stand.
- **ADR-003**: the gateway serves plain HTTP on the LAN, which is why the tab is absent there.

## References

- `src/OTGW-firmware/data/v2.js` at 7db1bc9ab: `satGeoUsable` `:8514`, `SAT_GEO_ERR` `:8517`, `locCheck` `:8923-8931`, `useGps` `:9082`, tab gate `:9097`.
- `src/OTGW-firmware/data/v2.js` at 56a89ff08 (before TASK-3284): `satDetectLocation` `:8460-8464`, button gate `:8605`, `:8624`.
- `docs/adr/ADR-318-...md:87-88`, `:220-221`.
- TASK-3284 (implementation), TASK-1257 (secure-context Detect button), TASK-1349 (HTTPS geolocation, parked).
- W3C Geolocation API, secure-context requirement: https://www.w3.org/TR/geolocation/
