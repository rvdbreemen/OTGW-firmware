---
id: "ADR-414"
title: "The location dialog also proposes the time zone and the gateway keeps the one the user chose (amends ADR-318)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-318"
  - "ADR-327"
  - "ADR-336"
  - "ADR-346"
topics:
  - "location"
  - "time zone"
  - "web-ui"
aliases:
  - "TASK-3883"
  - "time zone from the location"
components:
  - "Location dialog and first setup of the web page"
  - "Time zone setting"
symbols:
  - "ntptimezone"
  - "locSave"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-414 The location dialog also proposes the time zone and the gateway keeps the one the user chose (amends ADR-318)

## Status

Accepted, 2026-12-26.

## Status History

```yaml
status_history:
  - date: 2026-12-26
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-26
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert ordered the time zone from the location, typed 2026-12-26 10:24 (2026-12-26T09:24:42Z): 'Use location to setup time zone as well. By guess country and then the time zone. Use an online service if available for this.' Accepted on Robert's advance approval, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' (all ADRs you still want to put to me, I agree with in advance). The coordinator read the text on 2026-12-26; Robert did not read it"
    changed_via: adr-kit lifecycle
```

## Context

The gateway needs a place, for the weather and the position of the sun, and a time zone, for its clock. The page asks for the place in the location dialog and in the first setup (ADR-318, ADR-336). It never asks for the time zone: that stays `Europe/Amsterdam` until the user finds the setting `ntptimezone`.

Robert ordered on 2026-12-26, typed in the coordinator session at 10:24 (2026-12-26T09:24:42Z): "Use location to setup time zone as well. By guess country and then the time zone. Use an online service if available for this." At 10:27 they added that it must be visible in 2.0.0, before the third release candidate.

The country does not have to be guessed. The two services that ADR-318 allows already give a time zone: GeoJS in the field `timezone` of its answer, and Open-Meteo in the field `timezone` of a search result (documentation of both, read on 2026-12-26; no real answer was looked at). Open-Meteo leaves an empty field out, so a result can lack it. The page now throws that field away.

ADR-318 stands in the way on one point. It says that the gateway "stores only the two existing coordinates and one opt-out flag", and its contract says "Store only the chosen coordinates (2 decimals) and the opt-out flag".

A second problem shows up here. The gateway takes any text as a time zone. A name it does not know is replaced by `Europe/Amsterdam` at the next time synchronisation, without a message (`networkStuff.ino:2470-2474`). A service or a browser can give a name that the list in the firmware does not have.

File and line references are at origin/dev ba678864d, in `src/OTGW-firmware/`.

## Decision

When the user sets the location, the page also proposes the time zone of that place, and after the user's yes the gateway stores it in the existing setting `ntptimezone`.

**Decision Maker:** Robert van den Breemen, 2026-12-26, for the time zone from the location and the use of an online service. The points below are choices by Agent: Claude (otgw-architect), based on TASK-3883.

1. **Where the proposal comes from.**
   - Place from GeoJS or from the place search: the time zone in that same answer.
   - Typed coordinates or the location of the browser: the time zone of the browser. The page says that it comes from the browser and not from the chosen place.
   - No answer, or an answer without a time zone: no proposal. The present zone stays.
2. **The user decides.** The page shows the present zone and the proposed one. The user takes the proposal, keeps the present zone or fills in another. When both are the same, the page asks nothing and writes nothing.
3. **Order.** The location is saved first. When the time zone cannot be saved, the location stays saved and the page says that the time zone was not.
4. **An unknown name is refused.** The gateway looks the name up in its own list before it stores it. It keeps the old zone when the name is not there. This holds for every way to change the setting. The page reads the setting back and says so when its choice was not taken.
5. **Nothing new goes out.** No new service, no extra request, no call by the gateway. Coordinates are still never sent to a service.
6. **What is kept.** The coordinates, the opt-out and the chosen time zone. Nothing else of an answer is stored.
7. **The text in the dialog follows.** The sentence that only the coordinates are saved is no longer true and changes in every language of the web page.

## Decision Contract

### Must

- Ask before a time zone is written, and name the source when that is the browser.
- Look the name up with a read-only search in the zone list (`indexForZoneName()`). The setting can be written from another task than the main loop, and creating a zone object there is not safe (`SATcontrol.ino:7179`).
- Treat the zone name of a service as untrusted text: show it as text, never as HTML.
- Decide from the setting that was read back whether the time zone was stored, not from the status code alone.

### Must Not

- Add a service, a request or a field to a request for the time zone.
- Guess a zone from the country or from the coordinates.
- Undo the saved location because the time zone failed.
- Use extra static RAM for the check.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080): no gate of its own. Nothing is built yet. TASK-3883 holds the ten criteria. The tests of the page cover both services, the browser zone, the same zone, no zone and a failed save. A host test on the real code shows that an unknown zone is refused. A real browser shows the proposal.

## Alternatives Considered

- **Guess the country, then the zone.** This was Robert's first idea for the way to do it. Not needed, because the services give the zone itself. It would also be wrong in countries with more than one zone.
- **A separate time zone service for typed coordinates.** Not chosen: it is a third service, and it would receive the coordinates, which ADR-318 forbids.
- **Calculate the zone from the coordinates in the page or the gateway.** Not chosen: that needs a map of all zones, and there is no room for it.
- **Write the zone without asking.** Not chosen: the place found from an internet address can be in another country, for example with a VPN (virtual private network).
- **Leave the check of the name out.** Not chosen: the user would see the choice accepted and later find another zone.

## Consequences

**Benefits**

- A user outside the Netherlands gets the right clock in the first setup.
- A typing error in the time zone is seen at once and no longer replaced later.

**Trade-offs**

- One more question in the dialog, only when the zones differ.
- With typed coordinates the proposal is wrong when the browser is in another zone than the gateway. The page names the source, and the user can change it.
- The list in the firmware is as old as its library (AceTime 2.0.1). A newer zone name is refused, and the user picks another name with the same time.

**Risks and mitigations**

- *Risk:* a client that writes a wrong name got a silent default before and now keeps its old zone. *Mitigation:* the change is named in the API documentation.

## Related Decisions

- **ADR-318**: amended. The gateway may also keep the time zone that the user chose from the location dialog (Decision, point 5 and the Must line on storing). Everything else stays.
- **ADR-327**: the location of the browser, on a secure page. Unchanged.
- **ADR-336**, **ADR-346**: the location as a general setting, and the opt-out. Unchanged. Without a location there is no proposal.

## References

- TASK-3883.
- `src/OTGW-firmware/settingStuff.ino:1244-1247` (the setter), `src/OTGW-firmware/networkStuff.ino:2470-2474` (the silent default), `src/OTGW-firmware/OTGW-firmware.h:1276-1278` (the zone list).
- `src/OTGW-firmware/data/v2.js`: `LOC_GEO_URL`, `LOC_SEARCH_URL`, `locSave()`.
- GeoJS: <https://www.geojs.io/docs/v1/endpoints/geo/>. Open-Meteo: <https://open-meteo.com/en/docs/geocoding-api>.
