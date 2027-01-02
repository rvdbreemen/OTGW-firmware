---
id: "ADR-443"
title: "The registration also takes the measured codes of boiler and thermostat when the user presses Send (amends ADR-401, ADR-431 and ADR-442)"
status: "Proposed"
date: "2027-01-02"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-442"
  - "ADR-440"
  - "ADR-401"
  - "ADR-431"
topics:
  - "registration"
  - "privacy"
  - "web-ui"
  - "boiler and thermostat identity"
aliases:
  - "member ID"
  - "product code"
  - "MsgID 2, 3, 126 and 127"
  - "TASK-4081"
  - "TASK-4082"
components:
  - "Settings of the web page"
  - "Collection point"
symbols:
  - "regRecord"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-443 The registration also takes the measured codes of boiler and thermostat when the user presses Send (amends ADR-401, ADR-431 and ADR-442)

## Status

Proposed, 2027-01-02.

## Status History

```yaml
status_history:
  - date: 2027-01-02
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert said yes on 2027-01-02, 21:24; this record writes that down and works it out"
    changed_via: adr-kit
```

## Context

Since ADR-442 a user can fill in the maker and the name of the boiler and the thermostat, and send them with the registration. Point 6 of that record left out what the gateway measures itself: the member ID, a number for the maker, and the product code. Without those numbers a name tells us that a device exists, but not how to recognise the next one.

## Decision

When the user presses "Send", the registration also takes the measured member ID and product code of each device that the user filled something in for.

**Decision Maker:** Robert van den Breemen, 2027-01-02, 21:24, typed in the session of Claude-dashboard-builder: "ja, die mogen met de regsitratie mee, alleen in de backend kunnen we dat koppelen." This answers two questions. The one in that session asked whether the codes may go "with the registration", and named the drawback: people who do not share telemetry then send something extra. The one of 20:23 (direct message 1589001193181421795) was about sending them along with what the user fills in on the card.

So his yes leaves room for sending the codes with every registration. This record proposes the narrowest reading, and asks Robert to confirm two things when he accepts it:

- **The codes go along only after a press on "Send", and only for a device that the user filled something in for** (point 2).
- **The registration dialog does not come back for the codes** (point 3).

The points below work this out. They are by Agent: Claude (otgw-architect), after a review by Claude-dev-2.

1. **Four optional fields,** as a decimal number in text. Empty means that the gateway has no value from the device itself since its last start; 0 means that the device sent 0:

   | Field | Content | Values |
   |---|---|---|
   | `boiler_member` | Member ID of the boiler: low byte of MsgID (message ID) 3 | 0 to 255 |
   | `boiler_product` | Product code of the boiler: the whole value of MsgID 127 | 0 to 65535 |
   | `thermostat_member` | Member ID of the thermostat: low byte of MsgID 2 | 0 to 255 |
   | `thermostat_product` | Product code of the thermostat: the whole value of MsgID 126 | 0 to 65535 |

2. **Only with a press, and only for a device that was filled in.** The codes of the boiler go along when its maker or name is filled in, and the same for the thermostat. The maker "other" without a name counts as filled in. Somebody who never uses the card sends no codes. Emptying a device and pressing "Send" removes its codes too.
3. **The user sees them first.** They are in the record that the card shows above the button, and the card says what they are for. So the registration dialog does not come back. This is a second exception to ADR-401 and ADR-431, which ask for the dialog before a new value that the gateway collects by itself. The reason: the user sees the codes and presses the button after that. Before the press the card also says which codes are still missing, and that pressing again later adds them.
4. **The codes of that moment,** as point 6 of ADR-442 already describes. The page sends the codes that it showed. The gateway keeps them with the four texts and repeats them in later reports. They do not follow a new boiler until the next press, because they belong to the name that was filled in.
5. **The server makes the link.** The record holds the numbers and never a maker that was derived from them. The dashboard links them to a maker. It reads the texts that a user filled in straight from the registration and does not copy them into its hourly numbers.
6. **Everything else as in ADR-442:** every board, only with the registration on, the number per press, a new telemetry ID clears them, 24 months, and removal on request.

### What this changes in other decisions

ADR-442:

- Point 6, "the measured codes are not sent", and the matching line under Must Not no longer hold.
- Point 1 goes from four to eight optional fields.

ADR-401 and ADR-431: the exception of point 3, only for these four codes. Their rule stays for every other value that the gateway collects by itself.

## Decision Contract

### Must

- Take the codes in the same request and the same stored value as the four texts, so that a report never holds a new name with old codes.
- In every later report, take the codes from the stored value and never again from the bus. Only then does the number of ADR-442 still stand for one fixed content.
- Show a boiler code only after two equal answers, on every board (ADR-440 point 4, TASK-4076): one damaged frame must not become a brand.
- Use only a real value from the device itself, and leave the code empty otherwise:
  - MsgID 2 and 126 only from a message of the thermostat. As master the gateway writes these two to the boiler itself (`otdBootHandshake()`), and that is not a thermostat.
  - Nothing from an answer Unknown-DataID or Data-Invalid. Such an answer often holds 0.
  - Nothing from the loopback, the SAT (Smart Autotune Thermostat) simulation or a replayed recording.
- Check the range on the gateway before storing, and again on the server. Both accept only digits, without a leading zero, sign or space, or nothing. The server refuses every report of a gateway that stored a wrong code, also after an update. The codes are text because 0 is a real value and differs from empty.
- Name the codes on the card, in the list of the registration dialog, in `docs/telemetry/registration-fields.md` and in the privacy text, in the same change.
- Have the server live before the firmware, with the four texts in one change of the database (TASK-4081).

### Must Not

- Send a code because of an update, a first registration or a remote telemetry yes, when the user never pressed "Send" on the card.
- Send the high byte of MsgID 2 or 3: those are settings of the device. Send the texts of MsgID 93, 94 or 95, the serial number least of all.
- Fill in the maker on the card from a code.
- Add a name to the table of makers because one user sent it. Anybody can send a registration, without a login, so its codes are no more certain than its names.
- Mix these codes with codes that were measured through remote telemetry.
- Add a missing code later without a press. The content would change under the same number, and the user would not have seen it.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080): no gate of its own. The tests belong to TASK-4081 and TASK-4082, each red without the rule it checks:

- Only the boiler filled in: its codes go along, those of the thermostat do not.
- Nothing filled in: a registration without codes, also after an update.
- The record on the card equals the record that the server gets.
- A boiler is replaced after the press: the next report after an update still holds the codes of the press.
- Product code 0 from the device arrives as 0, and a code that was not seen arrives empty.
- As master without a thermostat: both thermostat codes are empty.
- The boiler answers Unknown-DataID or Data-Invalid with 0 in the message: the code is empty.
- In loopback, in the simulation and during a replay: all four are empty.
- The gateway and the server each refuse 256 as a member ID, 65536 as a product code, a letter, `007` and a space. After a refusal on the gateway the old values are still there.
- Right after a restart the card names the missing codes before the press.

## Alternatives Considered

### A. Send the codes with every registration

We would learn the codes of every gateway, also where nobody fills in the card. Robert's yes leaves room for it. Not proposed: nobody sees the codes before they go, so ADR-401 and ADR-431 then ask for the dialog to be shown again to everybody. And a code without a name does not help to fill the table.

### B. Let the gateway send the maker that it derived

Rejected: Robert wants the link made in the backend. A table in old firmware would also keep sending old names.

### C. Leave the codes out

Rejected by Robert's yes. A name alone does not make the next device recognisable.

## Consequences

**Benefits**

- One press gives us a name and the numbers that belong to it, also from boards that cannot share remote telemetry.

**Trade-offs**

- People without remote telemetry send a little more. They see it before they press.
- Codes are often empty. They are not kept over a restart, and the card appears after an update, so after a restart. The OTGW32 asks MsgID 127 only after 15 minutes (ADR-440). MsgID 2 and 126 come only from a thermostat that sends them; how many do has not been counted. On the Original OTGW (OpenTherm Gateway) it depends on TASK-4076.
- Who corrects a typing error shortly after a restart replaces codes that were there by empty ones. The card says so before the press, and pressing again later brings them back.

**Risks and mitigations**

- *Risk:* a damaged message gives a wrong thermostat code, because for the thermostat the last message counts (ADR-440 point 11). *Mitigation:* one registration is never enough for the table.
- *Risk:* a wrong name ends up in the table. *Mitigation:* a name from one user is never enough, and the dashboard keeps "filled in by the user" and "measured through OpenTherm" apart.

## Related Decisions

- ADR-442: amended, see the Decision.
- ADR-440: how the gateway learns these values.
- ADR-401 and ADR-431: the dialog before a new field, see the exception above.
- ADR-437: the removal date. Unchanged.

## References

- TASK-4081 (server and dashboard), TASK-4082 (card), TASK-4075 (table of makers).
- OpenTherm Protocol Specification v4.2, Data-IDs 2, 3, 126 and 127: `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2-message-id-reference.md:169-182`.

## Enforcement

Guideline-level (ADR-080): no gate of its own. The tests of TASK-4081 and TASK-4082 check the rules.
