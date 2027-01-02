---
id: "ADR-442"
title: "The registration also takes the boiler and thermostat that the user fills in and sends (amends ADR-401, ADR-415 and ADR-431)"
status: "Accepted"
date: "2027-01-02"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-401"
  - "ADR-415"
  - "ADR-431"
  - "ADR-437"
  - "ADR-429"
  - "ADR-302"
  - "ADR-443"
topics:
  - "registration"
  - "statistics"
  - "privacy"
  - "web-ui"
  - "boiler and thermostat identity"
aliases:
  - "Insturen"
  - "Send button"
  - "boiler maker"
  - "TASK-4081"
  - "TASK-4082"
components:
  - "Settings of the web page"
  - "Collection point"
symbols:
  - "regRecord"
  - "regSend"
  - "regAccepted"
  - "REG_ITEMS"
  - "statisticsreported"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-442 The registration also takes the boiler and thermostat that the user fills in and sends (amends ADR-401, ADR-415 and ADR-431)

## Status

Accepted, 2027-01-02.

## Status History

```yaml
status_history:
  - date: 2027-01-02
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert asked for the card, the fields and the button on 2027-01-02, 20:17 to 20:23; this record writes his words down and works them out"
    changed_via: adr-kit
  - date: 2027-01-02
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert accepted it in two direct messages on Discord, 2027-01-02: \"Ja\" (1589010999246196881, 21:02) to the question whether to accept ADR-442 with the two proposals (1589010091208876193), and \"Ja\" (1589011111267663966, 21:02) to the addition about old values that arrive last (1589010488937947137)"
    changed_via: adr-kit lifecycle
```

## Context

A gateway often cannot tell which boiler or thermostat is connected. OpenTherm gives a number for the maker (the member ID) and a product code, but many devices send none, and several brands share one number. The user knows what hangs on the wall.

The registration of ADR-401 is the only message that every board can send, also an OTGW32 (OpenTherm Gateway with an ESP32-S3) without PSRAM (external pseudo-static memory). It holds fixed values that the gateway measures itself, it goes out once and after every firmware change, and a new report replaces the older ones of that gateway (ADR-437). It has no room for something that the user types, and no way to send at the moment the user wants.

ADR-401 and ADR-431 also say that the registration dialog comes back once before a new field is used. That rule fits values that the gateway collects by itself. It does not fit a value that exists only because the user typed it.

## Decision

The registration record gets four optional fields, the maker and the name of the boiler or heat pump and of the thermostat; they hold only what the user filled in and sent with the "Send" button on a card in Settings.

**Decision Maker:** Robert van den Breemen, in direct messages on Discord, 2027-01-02. The words that decide:

| Time | His words | What it decides |
|---|---|---|
| 20:17 | "maak op de settings een kaart waar de gebruiker zelf het type ketel cq. fabrikant, en een vrije tekstveld met ketel naam. Doe het zelfde voor de thermostaat. Die gegevens als de gebruiker ze zelf invult, worden dan doorgegeven via een registratie record naar de backend." | The card, the four fields, and the registration record as the way |
| 20:20 | "Ketel/warmtepomp fabrikant en Thermostaat fabrikant. Als wij het niet herkennen, dan een vrij veld geven" | The free field is for a device that we do not recognise |
| 20:20 | "via de registratie functie, die in principes door ALLE boards wordt ondersteund, mits de gebruiker dat wenst" | Every board, and only with the registration on |
| 20:23 | "Er moet dus ook een "Insturen" knop op die card zitten voor de gebruiker, zodat deze hem actief kan insturen." | The button |

**Two choices are not in Robert's words.** They were proposals in the question to Robert, who accepted both on 2027-01-02:

1. **The registration dialog does not come back for these fields** (point 4). ADR-401 and ADR-431 say that it does for a new field.
2. **The values go along again after every update, without a new press on the button** (point 2).

The points below work the decision out. They are by Agent: Claude (otgw-architect), with the design points of Claude-dashboard-builder and OMP-Coordinator in TASK-4081 and TASK-4082, and a review by Claude-dev-2.

### 1. The fields

| Field | Content | Rule |
|---|---|---|
| `boiler_maker` | Maker of the boiler or heat pump | From a list, or `other` |
| `boiler_name` | Name or type, in the words of the user | Free text |
| `thermostat_maker` | Maker of the thermostat | From a list, or `other` |
| `thermostat_name` | Name or type, in the words of the user | Free text |

- Each field may be empty. A record without them is still valid, so older firmware keeps registering.
- Each is at most 40 characters. The first is a letter or a digit; after that letters (also with accents), digits, spaces and `. , _ ( ) / + & ' -`. This refuses `<`, `>`, `"`, `@`, `:` and line ends, so no markup, no mail address and no address with `http://`. A bare `www.example.nl` still passes.
- The page first joins loose accents to their letter (`normalize('NFC')`, Unicode Normalization Form C), as some computers paste them apart. The page and the server use the same rule, and the server decides.
- The server checks a maker as text and not against the list, so a longer list needs no change of the database. Where the list comes from is for TASK-4075 and not decided here.
- The name field shows when the gateway does not recognise the device, and also when it holds a text. Otherwise a user could not remove that text after an update that does recognise the device.

### 2. Sending

- Typing stores nothing and sends nothing. Nothing is filled in beforehand.
- Before the button the card shows the whole record that goes out, not only the four fields.
- "Send" stores the four values on the gateway and then sends one complete record, in the same way as every registration: by the browser, from the `data:` worker. Every press gives a report, also when nothing changed.
- **The gateway keeps a number with the values.** Only a press raises it, and a press makes the gateway forget which version it reported (`statisticsreported`). So a record that did not arrive is due again, at the waits of ADR-415 and at the next visit.
- **The browser works with that number.** It remembers an accepted report by ID, version and number, and names the number when it tells the gateway that the version is registered. When that is not the current number, that browser sent older values: the gateway then stores nothing and changes nothing. A report that was due stays due and goes out with the current values; the case where it was no longer due is named under the trade-offs.
- After that the card says one of four things: it arrived; the server received too many registrations from this connection (code 429, at most 10 per hour) and the page tries again by itself while it is open; the server refuses the text (code 400), change it; or it did not arrive and the page tries again while it is open.
- **Later reports repeat the values,** after an update and after a change of remote telemetry (ADR-429). A report replaces the older ones, so without them the server would lose them. The card says so.
- Emptying a field and pressing "Send" removes the value on the gateway and, with the next accepted record, on the server.
- A new telemetry ID (ADR-302) clears the four values on the gateway and counts as a press, so an attempt that still runs with the old ID cannot mark the new ID as registered. Otherwise the same free text would tie the old ID to the new one. The text beside that button says so.

### 3. With the registration off

Nothing of this leaves the gateway. The fields and the button are locked, and the card says why and where the registration is switched on. Values that were sent before stay on the gateway. When the user switches the registration on again they go along, and the text of the registration names them.

### 4. The dialog does not come back

The rule "show the step or card again, once, before a new field is used" gets one exception: these four fields. They are empty until the user types something, sees the record and presses "Send". That is a clearer moment than a dialog about a field that is still empty. The list in the dialog, in Settings and in the field list gets one line: the boiler and thermostat that you filled in, if any.

### 5. The server and the dashboard

- The four fields come into the collection `registrations`, all optional. They follow the removal dates of ADR-437 and the removal on request of ADR-401, derived data included.
- The dashboard shows "filled in by the user" and "measured through OpenTherm" apart, and never merges them or fills one from the other.
- Everyone may add a row without a login, so every value is a stranger's text: the dashboard escapes it everywhere.
- A public page shows at most counts per maker, and only for makers of our own list. It never shows a free text.

### 6. The measured codes are not sent

Robert was asked at 20:23 whether the record may also hold the measured member ID and product code, so that an unknown device can be added to the list. **Without his yes they are not in the record.** His answer stands apart from the acceptance of this record. When it is yes, a record that amends this one adds the fields below, and the card and the privacy text name them:

| Field | Content |
|---|---|
| `boiler_member` | Member ID of the boiler: low byte of Data-ID 3 |
| `boiler_product` | Product type and version of the boiler: Data-ID 127 |
| `thermostat_member` | Member ID of the thermostat: low byte of Data-ID 2 |
| `thermostat_product` | Product type and version of the thermostat: Data-ID 126 |

They would go along only when the user presses "Send", and are stored with the values of that moment. The high bytes of Data-ID 2 and 3 are settings of the device and stay out.

### What this changes in other decisions

- **ADR-401 point 1:** besides the first report and a change of version, "Send" also gives a report. "Small, fixed record" gets four optional fields.
- **ADR-401 and ADR-431, asking again before a new field:** the exception of point 4. Their rule stays for every value that the gateway collects by itself.
- **ADR-415 points 3 and 4:** the browser remembers an accepted report by ID and version. The number of point 2 comes with it.
- **ADR-302, a new telemetry ID:** it also clears these four values.

## Decision Contract

### Must

- Use the number of point 2 in the browser and in the gateway. With the key of today (`regAccepted()`, ID and version) the page would skip the sending, store the version and say that it arrived. Comparing the values themselves is not enough: when one browser sends A, another sends B and the first goes back to A, its key fits again and the server keeps B.
- Send again at once when "Send" is pressed while an attempt is under way.
- Take the four values in one request and store them with the number as one value in NVS (non-volatile storage), written by the loop task. First forget the reported version, then write the values: a power cut in between then costs one extra report, and never loses one.
- Give the values a REST (Representational State Transfer) route of their own. They do not belong in `/api/v2/settings`: that answer is in every capture, and testers post captures in public. A route of its own also keeps a posted copy of the settings from changing them. Keep the route out of the capture script, or let the script hide the values.
- Keep them out of `settings.ini`: a settings file of another gateway must not bring them along.
- Write only "set" or "empty" to the debug log and the recordings. A name of digits only would pass the check of today (`diagIsPlainValue()`).
- Add the four fields to the record after the check for missing values, as `lat` and `lon` are. `regRecord()` gives nothing when one value is empty, so a gateway without a filled in boiler would no longer register at all.
- Build the record from the values that are read back from the gateway, and use the same function for the preview.
- Let the worker pass on the status code, so that the card can tell 400 and 429 from no answer. Today it passes only good or not good.
- Ask on the card not to enter a name of a person, an address or a serial number.
- Have the server live before a release carries the card. An older server could accept the record and drop the unknown fields, and the card would then say that they arrived.
- Make the rule of the server for these texts only wider later, never stricter. Every report repeats the values, so a text that is refused later would stop all reports of that gateway.
- Name the fields in `docs/telemetry/registration-fields.md`, the privacy text, the manual and `docs/api/openapi.yaml` in the same change.

### Must Not

- Send or store because the user typed something, left the field or closed the page.
- Fill in a maker or a name for the user, also not from a measured code.
- Send the measured codes, until a record that amends this one allows it.
- Put these values in the recordings of remote telemetry, in MQTT (Message Queuing Telemetry Transport) or in Home Assistant.
- Show a free text, or a value per gateway, in public.
- Keep a copy of the four texts in static RAM (random-access memory) without measuring what it costs (the check of static RAM), or a copy on the stack of the settings answer.

### Exceptions

- With remote telemetry on, the registration is on (ADR-429), so the card works there too, whatever the own choice is.

### Verification

Nothing is built yet. TASK-4081 and TASK-4082 hold the full list. Each test is red without the rule it checks. These decide:

- A browser that had already registered this version presses "Send": one record goes out, with the values. Red with the key of today.
- A gateway without values registers, and its record is accepted.
- Browser 1 sends A, browser 2 sends B, browser 1 goes back to A: the server ends with A. Red with a key of ID, version and values.
- Browser 2 reads the old values, browser 1 presses "Send", and browser 2 then says that the version is registered: the gateway does not store it, and the new values go out.
- Two browsers with attempts that overlap come to rest: no more reports after the version is stored.
- "Send" during an attempt under way: the new values go out.
- A new telemetry ID: the four values are empty. Also during an attempt under way the new ID gets registered.
- A capture, `/api/v2/settings`, the debug log and a recording hold none of the texts, also not a name of digits only.
- "Send" fails, the page is closed and another browser opens it: the record still goes out.
- Typing, leaving the field and closing the page: no request to the gateway or the server.
- The preview equals the record that the server gets, field by field.
- Registration off: no record, also after an update. On again: the values go along.
- After an update the record still holds the values. After emptying and sending, the server has no row or derived value with the old text.
- Codes 400 and 429, no answer and a good answer give four different texts.
- On a real PocketBase: 40 accented characters are accepted and 41 refused; a text with `<`, `@` or a line end is refused; a record without the fields is accepted.
- A settings file of another gateway brings no values along.
- On the bench: an OTGW32 without PSRAM and an Original OTGW (OpenTherm Gateway) send the record.

## Alternatives Considered

### A. A separate message and a collection of its own

It would leave ADR-401 alone, and a change would not repeat the whole record. Rejected: Robert named the registration record (20:17, 20:20). It would also need its own rules for removal, limits and consent.

### B. Send while typing, or together with the next update

No button needed. Rejected: Robert wants the user to send it actively (20:23), and after an update only could take weeks.

### C. Free text only, no maker

One field less for each device, and no list needed. Rejected: Robert asked for the maker apart (20:20), and "Nefit", "nefit" and "Nefit-Bosch" would be three makers in a count.

### D. Show the registration dialog again to everyone

This follows the rule of ADR-401 to the letter. Rejected: it asks every user about a field that is empty for nearly all of them.

### E. Do nothing

Unknown devices stay unknown, and boards without PSRAM tell nothing about the boiler. Rejected by the request itself.

### F. Raise the number also when a browser names an old one

The next report would then repair the case of two browsers that is named under the trade-offs. Raising it every time can go on without end when two browsers keep overlapping. Claude-dev-2 found this by working out every order of steps in a small model of the rule, and found a form that does stop, with a second number on the gateway. In the same model the single number always stops too. Rejected: a second number and a third case in the code, for something that takes two browsers in the same few seconds and is over at the next update.

## Consequences

**Benefits**

- Every board can tell which boiler and thermostat it is connected to, when the user wants that.
- Unknown devices become known by name.

**Trade-offs**

- What users fill in is not checked and can be wrong. The dashboard therefore keeps it apart from measured values.
- Going back to a firmware from 2.0.2 on without this card sends a record without the fields, and the server then drops them. The gateway sends them again after the next update.
- A full erase of the flash loses the values on the gateway.
- The limit of 10 per hour counts per connection, so several gateways in one home share it.

- When a second browser is just sending the old values while the user presses "Send", and its record arrives last, the server keeps the old values until the next press or update, while the card says that the new ones arrived. This takes two browsers in the same few seconds. See alternative F.
- NVS has 20 KB on every board and is shared. Four texts of 40 accented letters take about 320 bytes. How much is free has not been measured yet; TASK-4082 has to do that.

**Risks and mitigations**

- *Risk:* a user types personal data. *Mitigation:* the text on the card, the characters that are refused, no free text in public, and removal by emptying and sending. A serial number of only letters and digits is not stopped.
- *Risk:* false or rude texts, because anyone can add rows. *Mitigation:* the limit per connection, the strict rule for text, escaping, and no free text in public.
- *Risk:* a rare boiler together with a location points to a home. *Mitigation:* the location stays rounded to 0.1 degree, and no value per gateway is public. What is left is known, and is part of the decision.

## Open Questions

None for this decision. The measured codes of point 6 are left out; Robert was asked about them on 2027-01-02, 20:23.

## Related Decisions

- ADR-401, ADR-415, ADR-431: amended, see the Decision.
- ADR-429: remote telemetry on means registered. Unchanged.
- ADR-437: removal dates, and a later report replaces the earlier ones. Unchanged.
- ADR-218: the gateway itself makes no connection for this. Unchanged.

## References

- TASK-4081 (server and dashboard), TASK-4082 (card), TASK-4075 (list of makers).
- Robert's messages: Discord 1588999759085965457 (20:17), 1589000487108087960 (20:20), 1589001188819345551 (20:23). The open question: 1589001193181421795.
- `src/OTGW-firmware/data/v2.js`, origin/dev 4a2ffc51a: `regAccepted()` and `regKeep()` (key of ID and version), `regRecord()` (the record), `regSend()` (passes only good or not good), `REG_ITEMS` (the list in the dialog).
- `src/OTGW-firmware/StatisticsShare.h`: what the gateway keeps in NVS, and `forgetReported()`. `restAPI.ino`, `postStatistics()`: compares only the version.
- `localRecording.h`: `diagIsPlainValue()`. `scripts/otgw_capture.py`: `SWEEP_ENDPOINTS`, with `/api/v2/settings`.
- OTGW-dashboard d6fd529: `pb_migrations/1764800008_registrations.js` (fields, limit of 10 per hour), `pb_hooks/otgw_dash_lib.js`, `replaceRegistrations()`.
- `docs/opentherm specification/member-ids/README.md`: which Data-IDs hold the member ID and the product code.

## Enforcement

Guideline-level (ADR-080): no gate of its own. The tests of TASK-4081 and TASK-4082 check the rules.
