---
id: "ADR-407"
title: "The web page tries a failed registration again every 5 minutes while it is open (amends ADR-401)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-401"
  - "ADR-415"
topics:
  - "registration"
  - "statistics"
  - "web-ui"
aliases:
  - "retry of the registration"
  - "registration failed"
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

# ADR-407 The web page tries a failed registration again every 5 minutes while it is open (amends ADR-401)

## Status

Accepted, 2026-12-25.

Amended by ADR-415 (Accepted 2026-12-26): the waits are 1, 3, 5, 10 and then 15 minutes instead of 5 each time, and the browser remembers an accepted report, with the ID and the version, before the gateway stores it.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert ordered the retry, typed 2026-12-25 21:45; this record writes it down and changes ADR-401 on this point"
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen ordered it, typed in the coordinator session 2026-12-25 21:45 (2026-12-25T20:45:35Z): 'Zorg dat als een registratie bij de backend niet gelijk lukt. Dat je het blijft proberen elke paar minuten in de webapplicatie'. For the text itself: typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They did not read this text; the coordinator read it in full at b1c48ffcf and approved it, 2026-12-25 21:57."
    changed_via: adr-kit lifecycle
  - date: 2026-12-25
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Status unchanged. Points 1 and 2 made exact after otgw-webui read the code: also the ID and the consent are read again, an old answer does not count, and incomplete data is tried again as well."
    changed_via: "edit by otgw-architect"
```

## Context

The browser that shows the web page tells the project's server which gateway runs which firmware (ADR-401). ADR-401 allows one attempt per page load. When that attempt fails, the next one comes when somebody opens the page again. A page that stays open for days then never reports, and a gateway whose page is opened once per version is missed.

The server accepts 10 new registrations per hour from one internet address (dashboard repository, `1764800008_registrations.js`). One attempt every 5 minutes is 12 per hour, so a page can meet that limit. PocketBase, the server software, counts in a fixed hour: a refused attempt does not make the hour longer, and after that hour there are 10 new places (`apis/middlewares_rate_limit.go`, `rateClient.consume()`, read in v0.40.6 and in the current source). The server counts per visitor, so gateways of different households do not share the limit.

## Decision

As long as a registration has not succeeded, the open web page tries again every 5 minutes.

**Decision Maker:** Robert van den Breemen, typed in the coordinator session, 2026-12-25 21:45 (2026-12-25T20:45:35Z): "Zorg dat als een registratie bij de backend niet gelijk lukt. Dat je het blijft proberen elke paar minuten in de webapplicatie" (make sure that when a registration at the server does not succeed at once, the web application keeps trying every few minutes). The 5 minutes come from the coordinator. The points below are choices by Agent: Claude (otgw-architect), with input of otgw-webui.

1. **When.** 5 minutes after an attempt that failed. The same holds when the settings or the data for the report are still not complete after the 8 short looks at the start (every 15 s). Failed means: no answer within the time limit, or any answer other than a 2xx (success) code. The kind of error makes no difference.
2. **Read again first.** Before every attempt after a failure the page reads the switch, the reported version, the running version, the ID and the telemetry consent from the gateway. An older answer that the page still holds does not count. It sends only when a report is still due (ADR-401 point 1). When the gateway does not answer, nothing is sent and the page looks again after 5 minutes.
3. **Stop.** The attempts end when the server has accepted the report, when sharing is off, when another tab has reported this version, or when the page is closed.
4. **Accepted, but not stored.** When the server accepted the report and the gateway did not store the version, the page repeats only the storing, also every 5 minutes, after the same reading of point 2. It does not send the report again. Closing the page loses this knowledge: the next page load then sends one more report.
5. **Hidden tab.** An attempt after a failure also runs in a tab that is not visible. The first attempt still waits for a visible page and a closed wizard, as today.
6. **Quiet.** No message appears after a failure. The card in Settings > System shows the state. Its text "Your browser tries again at your next visit" becomes "Your browser tries again every 5 minutes while this page is open", in all languages.

What the browser sends does not change, and neither does the server.

## Decision Contract

### Must

- Read the switch, both versions, the ID and the telemetry consent from the gateway before every attempt after a failure, and send only when a report is due.
- Keep one timer and at most one attempt at a time per page. Switching sharing on while a timer runs replaces that timer.
- Wait 5 minutes after the end of a failed attempt.
- Change the text of the card in every language in the same change.

### Must Not

- Send again after an accepted report because the gateway did not store it, as long as the page is open.
- Send without the `data:` worker (ADR-401), also not after several failures.
- Let the gateway itself send or repeat a report.
- Show a message or delay the page because of a failure.

### Exceptions

- None.

### Verification

Nothing is built yet (TASK-3870). Cases in `tests/webui/registration-3835.test.mjs`, with a shortened timer, each red on the code before this change where the behaviour is new:

- Answers 404, 403, 429, 500 and no answer: a second attempt after the wait, and after a 201 the version is stored and nothing follows. This replaces the part "one attempt" of case R10.
- Sharing switched off, or the version reported by another tab, between two attempts: nothing more is sent.
- The gateway does not answer before an attempt, also when only the device information fails: nothing is sent, and the attempt after that works.
- The gateway refuses to store (409): one report, a second attempt to store, no second report. This changes case R11.
- Switching off and on again during the wait: one attempt, not two.
- A hidden tab: the attempt after a failure still comes.

## Alternatives Considered

- **Leave it at one attempt per page load.** Rejected by Robert's order.
- **Stop at answers that will probably not change (400, 403), or wait an hour after 429.** Not chosen. Because of the fixed hour a longer wait gains nothing, and a server that is repaired while the page is open is then missed. One rule for every failure is easier to test.
- **Wait longer after every failure.** Not chosen: Robert asked for every few minutes, and one small request per 5 minutes is no load worth sparing.
- **Every 6 minutes or more, to stay below 10 per hour.** Not chosen: two open pages behind one address would meet the limit anyway, and meeting it does no harm.

## Consequences

**Benefits**

- A gateway is counted when the server or the internet was away for a while, without anybody opening the page again.

**Trade-offs**

- A page that stays open while the server is away sends one small request per 5 minutes, and reads the settings, the device information and the health information of its own gateway as often.
- When the server stored a report but its answer came too late, the next attempt adds a second row. The dashboard counts IDs and not rows (ADR-401), so the count stays right.
- A browser slows down timers in a hidden tab, and a phone that sleeps stops them. The attempt then comes later.

**Risks and mitigations**

- *Risk:* more than ten pages behind one address keep failing and use up the places of a page that could succeed. *Mitigation:* none needed for a household: every hour has 10 new places, and a page that succeeds stops.
- *Risk:* many browsers try at the same moment when the server comes back. *Mitigation:* each page counts from its own last attempt, so they are spread over 5 minutes.

## Open Questions

None.

## Related Decisions

- ADR-401: amended. "There is no report on a timer", "One attempt per page load" and the ban on trying again within one page load no longer hold after a failure. Everything else stays.
- ADR-318: the named HTTPS addresses the page may call. Unchanged.

## References

- `src/OTGW-firmware/data/v2.js`: `maybeRegister()`, `regSend()`, `regReadSettings()`, `regStored()`, text `reg.st_wait`.
- `tests/webui/registration-3835.test.mjs`, cases R10 and R11.
- Dashboard repository at 32604e6: `pocketbase/pb_migrations/1764800008_registrations.js` (10 per hour).
- PocketBase: <https://github.com/pocketbase/pocketbase/blob/v0.40.6/apis/middlewares_rate_limit.go>.
