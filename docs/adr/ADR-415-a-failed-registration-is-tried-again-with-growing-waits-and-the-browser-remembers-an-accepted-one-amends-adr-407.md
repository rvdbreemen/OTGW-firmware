---
id: "ADR-415"
title: "A failed registration is tried again with growing waits, and the browser remembers an accepted one (amends ADR-407)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-401"
  - "ADR-407"
  - "ADR-442"
topics:
  - "registration"
  - "statistics"
  - "web-ui"
aliases:
  - "back-off of the registration"
  - "registration remembered in the browser"
components:
  - "Setup wizard and Settings of the web page"
symbols:
  - "maybeRegister"
  - "regSend"
  - "statisticsreported"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-415 A failed registration is tried again with growing waits, and the browser remembers an accepted one (amends ADR-407)

## Status

Accepted, 2026-12-26.

Amended by ADR-442 (Accepted 2027-01-02): the browser remembers an accepted report with the ID, the version and a number that each press on "Send" raises, and the gateway stores the version only when that number is the current one.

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
    reason: "Robert asked for growing waits, for storing only after success and for the browser as a place to store, typed 2026-12-26 10:38 (2026-12-26T09:38:32Z). Accepted on Robert's advance approval, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' (all ADRs you still want to put to me, I agree with in advance). The coordinator read the text on 2026-12-26; Robert did not read it"
    changed_via: adr-kit lifecycle
```

## Context

The browser that shows the web page tells the project's server which gateway runs which firmware (ADR-401). ADR-407 lets an open page try a failed report again every 5 minutes. When the server took the report but the gateway did not store that, the page remembers it only until it is closed. The next page load then sends the same report again.

Robert asked on 2026-12-26 at 10:38 (2026-12-26T09:38:32Z), typed in the coordinator session, whether the registration always arrives in the end:

- On the waiting: "dat hij een back-off doet, dat hij het binnen een minuut nog een keer probeert en daarna na 3 minuten en daarna na et cetera, et cetera" (that it waits longer each time, tries again within a minute, then after 3 minutes, and so on).
- On storing: "En pas als het backend registratie gelukt is, mag je proberen het weg te schrijven op firmware settings of om te zorgen dat niet continu geregistreerd wordt." (only when the registration at the server succeeded may you try to store it in the gateway, so that it does not register all the time) and "Dat mag trouwens ook in de browser storage opgeslagen worden." (it may also be stored in the browser).
- Shortly after: "Misschien is het wel handig om het in de browser te doen en daarna ook in de firmware backend." (maybe it is handy to do it in the browser and after that in the gateway too).

The limit of the server has not changed: 10 new registrations per hour from one internet address (ADR-407). Nothing of ADR-407 is built yet (TASK-3870).

## Decision

After a failure the page waits 1, 3, 5 and 10 minutes and then 15 minutes each time, and a report that the server accepted is remembered in the browser first and in the gateway after that.

**Decision Maker:** Robert van den Breemen, 2026-12-26 10:38, for a growing wait that starts with 1 and 3 minutes, for storing only after success, and for the browser as a place to store. The waits of 5, 10 and 15 minutes come from the coordinator. The order "browser first" is Robert's proposal, worked out by the coordinator, who reported it to them. The points below are by the coordinator, otgw-docs and Agent: Claude (otgw-architect).

1. **Waits.** After each failed attempt the next wait: 1, 3, 5, 10 and then 15 minutes, for as long as the page is open. The wait starts at the end of the attempt. A new page load, or switching sharing on, starts again at the first attempt. What counts as a failure stays as in ADR-407 point 1.
2. **Only after success.** Nothing is stored, in the browser or in the gateway, before the server answered with a 2xx (success) code.
3. **First the browser.** The page then writes the telemetry ID and the version together in `localStorage`, the small store that a browser keeps per address. After that it asks the gateway to store the version.
4. **Read before sending.** When a report is due according to the gateway, but the browser holds the same ID and the same version, the server already has it. The page then sends nothing and only asks the gateway to store the version.
5. **Storing in the gateway follows the same waits.** It is done when the settings that are read back show the version. The answer to the request itself only means that the gateway will try.
6. **Another gateway on the same address** has another ID, so the entry does not match and it is reported as usual. There is one entry; the newest replaces the older one.
7. **No `localStorage`,** because it is blocked or full: the page remembers it only while it is open, as in ADR-407 point 4.

The rest of ADR-407 stays: reading the gateway again before every attempt, when to stop, the hidden tab, and no message after a failure.

## Decision Contract

### Must

- Compare both the ID and the version. One of the two is not enough.
- Keep one timer and one attempt at a time per page, for sending and for storing together.
- Read the switch before every attempt, also when only the storing is left (ADR-407).
- Write the text of the card without a number of minutes, in every language: "Your browser keeps trying while this page is open".

### Must Not

- Send because the gateway did not store the version, when the browser knows that the server has it.
- Treat the entry in the browser as permission to share. Only the switch in the gateway decides.
- Store anything else of the report in the browser, such as the location.
- Store the version in the gateway before the server accepted the report.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080): no gate of its own. Nothing is built yet. Cases for `tests/webui/registration-3835.test.mjs`, next to those of ADR-407, with shortened waits:

- Six failures in a row: the waits are 1, 3, 5, 10, 15 and 15 minutes. After a new page load the first wait is 1 minute again.
- The server accepts and the gateway does not store: one report. After a new page load no second report, and the version is stored in the gateway.
- The same browser with another ID, or with another version: a report is sent.
- `localStorage` throws an error: the report still goes out, and the page does not repeat it while it is open.
- A failed report leaves nothing in the browser.

## Alternatives Considered

- **Stay at every 5 minutes (ADR-407).** Replaced by Robert's request. It is slower after a short failure and asks more often during a long one.
- **Keep doubling the wait, up to hours.** Not chosen: a page is often open for less than an hour, and one small request per 15 minutes is no load.
- **Only store in the browser.** Not chosen: then every phone and laptop reports the same gateway once.
- **Only store in the gateway.** This is ADR-401. It sends a second report when the storing fails and the page is closed.
- **IndexedDB, the larger store of the browser.** Not needed for two short values.

## Consequences

**Benefits**

- A short failure is repaired after a minute.
- One page makes 7 attempts in the first hour (at 0, 1, 4, 9, 19, 34 and 49 minutes, when each attempt itself takes no time) and 4 per hour after that. That stays below the limit of 10.
- A gateway that does not store the version no longer causes a report at every page load in the same browser.

**Trade-offs**

- The telemetry ID stays in the browser. It is not a new secret: the page shows it in Settings, and every page on that address can already read it from the gateway.
- When the user clears the browser, or opens the page in another one, a second report is possible as long as the gateway has not stored the version. The dashboard counts IDs and not rows (ADR-401), so the count stays right.
- After a long failure it takes up to 15 minutes, instead of 5, before the page notices that the server is back.

**Risks and mitigations**

- *Risk:* two pages behind one address meet the limit of the server in the first hour, with 14 attempts together. *Mitigation:* none needed: every hour has 10 new places, and a page that succeeds stops.

## Open Questions

None.

## Related Decisions

- **ADR-407**: amended. The waits replace the 5 minutes of points 1, 2 and 4, the browser entry replaces "Closing the page loses this knowledge", and the text of the card in point 6 changes.
- **ADR-401**: the report itself, the switch and what the gateway stores. Unchanged.

## References

- TASK-3870.
- `src/OTGW-firmware/data/v2.js`: `maybeRegister()`, `regSend()`, `regReadSettings()`.
- `src/OTGW-firmware/StatisticsShare.h`: `requestReported()` and `loop()`, which store the version after the answer.
