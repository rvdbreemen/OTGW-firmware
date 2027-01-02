---
id: "ADR-401"
title: "The web page registers a gateway at the collection point once and after every firmware change, on unless the user switches it off (amends ADR-302, ADR-318, ADR-337 and ADR-362)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-299"
  - "ADR-302"
  - "ADR-318"
  - "ADR-328"
  - "ADR-337"
  - "ADR-362"
  - "ADR-407"
  - "ADR-415"
  - "ADR-429"
  - "ADR-431"
  - "ADR-437"
  - "ADR-442"
  - "ADR-443"
topics:
  - "registration"
  - "statistics"
  - "remote-telemetry"
  - "privacy"
  - "web-ui"
aliases:
  - "share statistics"
  - "register your gateway"
components:
  - "Setup wizard and Settings of the web page"
  - "Collection point"
symbols:
  - "statSend"
  - "statRecord"
  - "statisticsreported"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-401 The web page registers a gateway at the collection point once and after every firmware change, on unless the user switches it off (amends ADR-302, ADR-318, ADR-337 and ADR-362)

## Status

Accepted, 2026-12-24.

Amended by ADR-429 (Accepted 2026-12-27): while remote telemetry is on, the browser always registers the gateway, whatever the own choice is, and the registration goes first.

Amended by ADR-407 (Accepted 2026-12-25): after a failed attempt the open page tries again every 5 minutes. "There is no report on a timer", "One attempt per page load" and the ban on trying again within one page load no longer hold after a failure.

Amended by ADR-442 (Accepted 2027-01-02): four optional fields, the boiler and thermostat that the user fills in, go along, and the "Send" button also gives a report. The step or card is not shown again for these fields.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert ordered the registration for 2.0.0 on 2026-12-24, 21:51 to 22:59; this record writes his decisions down"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen decided each main point on 2026-12-24, typed and interactive in the coordinator session between 21:51 and 22:59; see the table in the Decision. For the text itself: typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They did not read this text; the coordinator read it in full at 8467de496 and approved it, 2026-12-24 23:00. After that only the two answers of 22:59 were added."
    changed_via: adr-kit lifecycle
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Status unchanged. Point 2 now says what the server really sees, as measured; Robert approved the sentence of the step, interactive 00:54 (2026-12-24T23:54:46Z): 'Ja, deze zin (Recommended)'. One known consequence added by otgw-architect, on the word of the coordinator."
    changed_via: "edit by otgw-architect"
  - date: 2026-12-25
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Status unchanged. Note added that ADR-407 amends the retry."
    changed_via: "edit by otgw-architect"
```

## Context

Nobody knows how many gateways run firmware 2.x, on which board and with which version. Remote telemetry gives a part of the answer only: it is off until the user says yes (ADR-299), and it needs PSRAM (external pseudo-static memory). An OTGW32 (OpenTherm Gateway with an ESP32-S3) without PSRAM can never take part, because the gateway makes TLS (Transport Layer Security, the encryption of HTTPS) connections only with PSRAM (ADR-218).

The browser that shows the web page has no such limit. It already talks to a few named HTTPS addresses (ADR-318, ADR-362).

ADR-302 says that nothing is sent until the user has switched remote telemetry on, and that everything is deleted after 30 days. A registration that is on by default and stays longer does not fit in that text. So this needs a decision of its own.

## Decision

The user's browser sends one small, fixed record about the gateway to the collection point of ADR-302: once at registration, and once after every change of firmware version. Sharing is on unless the user switches it off, and nothing is sent before the user has seen the step or the card that says what is sent.

**Decision Maker:** Robert van den Breemen, in the coordinator session on 2026-12-24, typed unless the table says interactive. The words that decide:

| Time | His words | What it decides |
|---|---|---|
| 21:51 | "Bouw statistiek verzameling in 2.0.0. Conform je voorstel vanuit de browser." | In 2.0.0, sent by the browser |
| 21:52 | "Absoluut GEEN toestemming afvraag. Het is een simpele stap in registratie." | A step, no question for consent |
| 21:51 to 21:55, 22:21 | Version, location, board type; memory and type of the ESP32-S3; cable or WiFi; "of het de bekabelde optie heeft"; "of er wel of niet sprake is van remote telemetry toestemming" | The eight values |
| 22:13 | "alle units eenmalig bij registratie en bij upgrades laten doorgeven dat ze er zijn. Mits de gebruiker het toestaat. Het uploaden van statistieken is een opt out feature." | When it is sent; on by default |
| 22:15, 22:16 | "Er moet wel gewerkt worden met dezelfde remote telemetry id." "Door het unieke ID maakt het niet meer uit. Of iets zich meermaals aanmeld." | One ID for both; a double report is no problem |
| 22:19 | "Ja maak het ID altijd aan. Ongeacht of remote telemetry gebruikt gaat worden." | Every board has an ID (TASK-3833) |
| 22:26 | A dashboard with the total number of registered gateways, and these values counted in the Statistics tab | The dashboard is part of this |
| 22:35 | "8 ja" | Skipping the step switches sharing off |
| 22:53, interactive | "RC3 wacht erop" | The third release candidate comes only when this is built and tested and the server is ready |
| 22:53, interactive | "24 maanden (Recommended)" | A registration stays until 24 months after the last report of that ID |
| 22:53, interactive | "Knopje bovenin (Recommended)" | The card for a gateway in use opens from a button in the header |
| 22:55, interactive | "Privébericht Discord (Recommended)" | Removal is asked in a private message on Discord, for the registration and for remote telemetry |
| 22:55, interactive | "Ja, zo goed (Recommended)" | The texts, and the name "registration" instead of "statistics" |
| 22:55, interactive | "Overal zelfde lijst (Recommended)" | Every board shows the same list, also a board without PSRAM |
| 22:59, interactive | "Ja, akkoord (Recommended)" | Three added sentences: the 24 months, switch off first and then the private message, and removal within 7 days for registrations too |
| 22:59, interactive | "Ja, in handleiding (Recommended)" | The Discord name of the maintainer stands in the manual, not on the screen |
| 00:54 on 2026-12-25, interactive | "Ja, deze zin (Recommended)" | The step says: the server also sees your internet address, your operating system, and the type, version and language of your browser |

The rest of this record is technique, chosen by the design run of TASK-3835 and TASK-3836, by the coordinator and by Agent: Claude (otgw-architect).

### 1. When the browser sends

The gateway keeps two values in NVS (non-volatile storage, the flash key-value store):

- `share`: absent means the user has never seen the step or card, 1 is on, 0 is off.
- `reported`: the version that was last reported, without the part after `+`.

The page sends when `share` is 1 and `reported` differs from the version that runs. That one rule covers the first report, an upgrade, a downgrade and a retry. There is no report on a timer.

- **New gateway:** a step in the setup wizard, after the remote telemetry question, with the switch on. The report goes out when the wizard stores its answers. Switching off in that step is skipping it.
- **Gateway already in use:** a button in the header opens a card with the same text and switch. OK answers it, and then the button never comes back. Closing the card stores nothing; the button is there again at the next visit.
- **After an upgrade:** without a question, when somebody opens the page.
- Closing the page or going back stores nothing and sends nothing.
- One attempt per page load. No internet, a refusal or a missing server never delays or breaks the page. `reported` changes only after a good answer.

The user sees the name "registration", because the page already has a tab "Statistics" about OpenTherm messages. In the code and the API the names stay `statistics`.

### 2. What is sent

| Value | Field | Rule |
|---|---|---|
| Firmware version | `fw` | Without the part after `+` |
| Location | `lat`, `lon` | Rounded in the browser to 0.1 degree, about 11 km. Empty when it is not set or when the user chose no location (ADR-346) |
| Board type | `board` | As `hardware_type` |
| Memory | `flash_mb`, `psram_mb` | Whole MB. When PSRAM did not start, the size the chip says it has |
| Type of the ESP32-S3 | `chip` | As `chip_model` |
| Connection in use | `net` | `ethernet` or `wifi` |
| Wired option | `wired` | `yes` or `no` |
| Remote telemetry consent | `consent` | `yes`, `no`, `not_asked` or `not_possible` (no PSRAM) |

With it go the telemetry ID and, added by the server, the time. The server also sees the internet address of the user, the operating system, and the type, version and language of the browser. It does not see the address of the page, which is the address of the gateway in the home network: a plain request would carry it in the Origin header, so the page sends from a worker made from a `data:` URL, and then that header is `null`. When the worker cannot start, nothing is sent. Measured in Chromium, Firefox, WebKit, Chrome and Edge on 2026-12-24 against a local server; not measured on a phone, a real gateway or through the tunnel.

### 3. The ID

It is the telemetry ID of ADR-302, made at boot on every board (TASK-3833). It cannot be turned back into the hardware address, but it is pseudonymous, not anonymous: **a registration and the recordings of the same gateway can be linked.** The step says that both use the same ID, and the manual explains what that means. The ID is shown in Settings on every board, because removal needs it.

### 4. Remote telemetry does not change

It stays off until the user says yes (ADR-299), with its own text and its own version of that text. The two switches never change each other. A No to remote telemetry does not switch the registration off, and the other way round.

### 5. How long it stays

A registration is an exception to the 30 days of ADR-302, and to the 30 days after which ADR-337 clears the location of a gateway. It stays until 24 months after the last report of that ID; then all rows of the ID are deleted. A job in PocketBase does that, not the dashboard, as ADR-328 asks for the other data. The job has to run before the first registration is 24 months old; the user text names the period from the start.

A user asks for removal in a private message on Discord to the maintainer, with the ID. This holds for remote telemetry too, where ADR-302 named a GitHub issue or the Discord support channel: both are public, and somebody who knows an ID can send false reports for it. The user switches the registration off first. Removal covers the registrations and the recordings of an ID, within the same 7 days, also when that ID never sent a recording. Copies follow ADR-328.

### 6. The server and the dashboard

- A collection of its own, `registrations`. Everyone may add a row. Only the dashboard account may read. Nobody changes a row. Rows go only after 24 months or on request.
- The server refuses a missing field, an unknown form and a location with more than one decimal, and limits the number of rows per address.
- The dashboard counts IDs, never rows. It says that the number is an estimate.

### What this changes in other decisions

- **ADR-302:** "Send nothing until the user has turned telemetry on" keeps its meaning for recordings. The registration is a separate message with its own switch. The ID gets a second use. Point 5 changes: a user asks for deletion in a private message on Discord, no longer in public, and the deletion covers registrations too.
- **ADR-318 and ADR-362:** the page may call one more named address, for this one purpose.
- **ADR-337:** the location in the device record is still cleared after 30 days, but the registration keeps its own.

## Decision Contract

### Must

- Send nothing before the user has pressed the button of the step or the card.
- Build the record from named fields, and never pass on a whole answer of the gateway.
- Accept a change of `statistics` or `statisticsreported` over REST only with a `source` of `wizard`, `card` or `settings`. A settings file that is posted back could otherwise answer for the user.
- Store `reported` only when it equals the version that runs.
- Read the switch again from the gateway before a report after an upgrade: another browser may have switched it off.
- Send without cookies, without a referrer and without a cache, as ADR-318, and only from the `data:` worker, so that the address of the gateway is not sent.
- Clear `reported` when the user makes a new ID.
- Say in the step and in the card what is sent, that the ID is shared with remote telemetry and where to switch it off. Every board shows the same list, also without PSRAM. Settings says how long a registration stays and how to have it removed.
- Say in the manual that the server keeps the time of each report, that the connection passes Cloudflare, which can read it, and that the data is pseudonymous. The manual also names the Discord account to write to; the screen says "the maintainer".
- Delete all rows of an ID 24 months after its last report, from a job in PocketBase.
- Show the step or card again, once, before a new field, a finer location or a new receiver is used.
- Have the server path live before a release carries the page.

### Must Not

- Let the gateway itself make this connection (ADR-003, ADR-218).
- Send a hardware address, the chip ID, a host or network name, an IP address or a password in the record.
- Raise the version of the remote telemetry text, or ask that question again, because of this.
- Report on a timer, or keep trying within one page load.
- Show an ID, or a location per gateway, in public.
- Ask a user to post an ID in public. The remote telemetry text and guide that do so now must change in the same release.

### Exceptions

- A full erase of the flash loses the switch, but also the ID. Nothing is sent until the user has seen the step again.

### Verification

Nothing has been built or run yet. TASK-3835 and TASK-3836 hold the full list. Each test must fail on a version without the rule it checks. These decide:

- A page on another address stores the exact record on a local PocketBase and can read the good answer. This is the first proof to run: the whole route rests on it.
- No request leaves the page before the button is pressed.
- The record holds exactly the fields of point 2, also when the answer of the gateway holds more.
- Off stays off after a restart, an update over WiFi, a new filesystem, a restored settings file and a posted settings file.
- After a good answer the next page load sends nothing. After an upgrade and a downgrade one report follows.
- A missing server, no internet and a refusal do not hold up the wizard.
- The four answers for the consent, also directly after the user has answered that question.
- On the bench: the values match an OTGW Classic and an OTGW32.
- Removal by ID, with and without recordings.
- An ID whose last report is older than 24 months is deleted with all its rows. An ID with one old and one newer report stays.

## Alternatives Considered

### A. The gateway sends it

Rejected. A gateway without PSRAM may not open a TLS connection (ADR-218), so the OTGW32 without PSRAM would be missing. It would also cost memory in the firmware.

### B. Count only the gateways with remote telemetry

This is the situation of today. Rejected: it misses every board without PSRAM and everyone who said no.

### C. Ask for consent first

Off by default, or a yes/no question. Rejected by Robert (21:52, 22:13). It would remove most of the privacy risk below, and would probably give far fewer registrations.

### D. A random code of its own instead of the telemetry ID

Registration and recordings could then not be linked by their ID. This was the first advice of Agent: Claude (otgw-architect). Rejected by Robert (22:15): with the same ID a gateway is counted once.

### E. Count downloads on GitHub

Rejected: a download is not a gateway, and it tells nothing about the board or the version that runs.

## Consequences

**Benefits**

- The number of gateways, versions and boards becomes visible, with and without PSRAM.
- No TLS and no new connection in the firmware. The memory it costs has not been measured yet.

**Trade-offs**

- **The number is an estimate.** A gateway is missed when nobody opens its page, when the browser has no internet or blocks the call, when the card was not answered, or when only the firmware was updated and not the filesystem. A full erase gives a new ID, so that gateway counts twice.
- A changed telemetry consent is seen only at the next upgrade.
- A gateway that switched Ethernet off after crashed starts (ADR-369) says that it has no wired option. This is rare and accepted.
- A gateway that still runs but gets no new firmware for 24 months drops out of the count.
- Asking for removal needs a Discord account.
- Somebody who switches sharing off, has the registration removed and later switches sharing on again is registered only after the next change of version, because the gateway still remembers this version as reported. Known and accepted (2026-12-25).
- Somebody who ignores the button in the header is never counted.
- After a new ID, the old and the new registration can still be matched by location and board. Whoever does not want that switches sharing off first.

**Risks and mitigations**

- *Risk:* privacy law. With sharing on by default there is no consent to rest on. Location, ID and time together, kept until 24 months after the last report, can be personal data, certainly in an area with few houses. This is an estimate, not legal advice, and it has not been checked by a lawyer. Rules about reading data from a user's device may ask for consent anyway; that was not checked either. *Mitigation:* plain text before the first report, a switch that works, a rounded location or none, and removal on request. The remaining risk is Robert's choice.
- *Risk:* false rows. The address is public, and anyone can add rows, also with somebody else's ID. *Mitigation:* a limit per address, strict forms, and a dashboard that calls the number an estimate. It slows this down and does not stop it.
- *Risk:* somebody who knows an ID that has never sent a recording could sign it up for remote telemetry first. *Mitigation:* the dashboard never publishes an ID, and a user sends it only in a private message.
- *Risk:* the page is out before the server path exists. The gateway then stays "not reported" and tries again at the next page load, but a page that is not opened again on that version is missed. *Mitigation:* the server goes first.
- *Risk:* a gateway on the test bench registers itself on the real server. *Mitigation:* switch sharing off before a bench run, or catch the call.

## Open Questions

- [x] **How long does a registration stay?** 24 months after the last report of that ID (Robert, 2026-12-24 22:53).
- [x] **How visible is the card for a gateway in use?** A button in the header (Robert, 2026-12-24 22:53).
- [x] **How does a user ask for removal?** In a private message on Discord, for registrations and recordings (Robert, 2026-12-24 22:55).

## Related Decisions

- ADR-302, ADR-318, ADR-337, ADR-362: amended, see the Decision.
- ADR-299: remote telemetry stays off until the user says yes. Unchanged.
- ADR-328: copies of the data and deletion on request. It now also covers registrations.
- ADR-336, ADR-346: the location and the choice for no location. Unchanged.
- ADR-003, ADR-218: the gateway makes no connection for this. Unchanged.
- ADR-369: why a gateway can say that it has no wired option.

## References

- TASK-3833 (ID at boot), TASK-3835 (step, card and page), TASK-3836 (server and dashboard).
- `src/OTGW-firmware/restAPI.ino`, lines of 6c05c9d6d: 3874 to 3921 (version, board, connection, wired option), 4064 to 4093 (memory and chip), 4353 to 4363 (ID and consent).
- `src/OTGW-firmware/data/v2.js`, lines of 6c05c9d6d: 11385 (`telBody()`, which drops `source` for other settings), 9956 (`telAccepted()`, which does not update the version of the consent text).
- `src/OTGW-firmware/Ethernet.ino`, lines of 6c05c9d6d: 508 and 522 (when the wired option reads as present).
- `src/libraries/Platform/src/module_kind.h:43` (size of the PSRAM inside the chip).

## Enforcement

Guideline-level (ADR-080): no gate of its own. The tests of TASK-3835 and TASK-3836 check the rules.
