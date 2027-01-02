---
id: TASK-4082
title: >-
  Settings card where the user fills in the boiler and the thermostat, sent with
  the registration record
status: To Do
assignee:
  - '@claude-dev'
  - '@claude-webui'
created_date: '2027-01-02T19:21:18Z'
updated_date: '2027-01-02T20:28:22Z'
field_updated_at:
  content: '2027-01-02T20:28:22.437Z'
labels: []
milestone: 2.2.0
dependencies:
  - TASK-4081
  - TASK-4075
ordinal: 3927000
workflow_history:
  - at: '2027-01-02T19:21:39Z'
    status: To Do
  - at: '2027-01-02T20:09:46Z'
    checked: {ac: [6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A card in Settings with the maker of the boiler or heat pump, and the maker of the thermostat. When the gateway does not recognise the device, the user gets a free field to tell us what it is. A button "Send" on the card sends it, with the registration record. This works on every board, also without PSRAM, and only when the registration is on. The gateway reports now after the first setup and after a change of firmware, so the button needs a report of its own.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Settings has one card with "boiler / heat pump" and "thermostat": for each a list of makers from the table of TASK-4075 plus "other", and a free text field that shows only when the gateway does not recognise the device
- [ ] #2 The values stay after a restart and after an update, and nothing is filled in beforehand
- [ ] #3 The name is at most 40 characters with the same pattern as the server; the card says what is sent and where it shows, and asks not to enter a name of a person, an address or a serial number
- [ ] #4 It works on every board, also without PSRAM. With the registration off nothing of this leaves the gateway, and the card says why
- [ ] #5 A button "Send" on the card sends one complete registration record; nothing is sent by typing alone. Before sending, the card shows exactly what goes out. After sending it says whether it arrived, also when the limit of 10 registrations per hour per sender refuses it. Emptying a field and sending removes it
- [x] #6 An ADR that amends ADR-401 records the new fields, and Robert accepted it before the code lands
- [ ] #7 The texts are in every language of the web UI; the manual, the privacy text and docs/api/openapi.yaml describe the card and the fields
- [ ] #8 Tests are red on the old code and green on the change, and a bench run shows the record that is sent
- [ ] #9 Only a press on "Send" (or a new telemetry ID) raises a number that the gateway keeps with the values. A browser that sent older values cannot mark the version as registered, so the new values still go out, and two browsers that overlap come to rest (tests with two browsers). ADR-442 names the one case that stays: the old record arrives last at the server
- [ ] #10 The values have a REST route of their own. They are not in /api/v2/settings, because that answer is in every capture and captures are posted in public; a test shows that a capture, the settings answer, the debug log and a recording hold none of the texts
- [ ] #11 The card says so when the server refuses a text, and that message differs from "too often", "no answer" and "arrived"
- [ ] #12 A new telemetry ID clears the four values on the gateway, and the text beside that button says so
- [ ] #13 The free space in NVS is measured before the values are stored there, with the number in the notes
- [ ] #14 The measured codes of IDs 2, 3, 126 and 127 go along with the registration as an ADR that amends ADR-442 describes, and Robert accepted that ADR before the code lands. The gateway sends only the codes, no brand that it derived from them; the card, the preview and the privacy text name them
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "Aanvullend, maak op de settings een kaart waar de gebruiker zelf het type ketel cq. fabrikant, en een vrije tekstveld met ketel naam. Doe het zelfde voor de thermostaat. Die gegevens als de gebruiker ze zelf invult, worden dan doorgegeven via een registratie record naar de backend. Dit alles kan dus alleen als de gebruiker ook meedoet met het leveren van gegevens." The other half is TASK-4081.

Open, asked to Robert by OMP-Coordinator: does "meedoet" mean that the registration is on, or only that remote telemetry is on? Also open: without taking part, is the card hidden, or can the user still fill it in for the gateway alone? Do not build this part before his answer.

Design points from Claude-dashboard-builder, passed on by OMP-Coordinator on 2027-01-02 at 20:19, not decided by Robert one by one. (1) New fields need a database migration, with a yes from Robert, and the collection point goes first. (2) The gateway reports only after the first setup and after a change of firmware, so a change needs an extra report; the limit is 10 registrations per hour per sender. (3) A report replaces the older rows of the gateway, so it always holds the complete record. (4) Anyone can write to the free text without a login: at most 40 characters, a safe pattern, always escaped. (5) Maker is a list from the maker table plus "other". (6) The dashboard keeps filled in and measured apart. (7) Kept 24 months (ADR-437); emptying really removes the text.

Robert, Discord DM 1589000487108087960, 2027-01-02 20:20: "Aanvullende specs voor webui, settings: Ketel/warmtepomp fabrikant en Thermostaat fabrikant. Als wij het niet herkennen, dan een vrij veld geven, waarin de gebruiker het zelf aan ons kan doorgeven. Dat doorgeven gaat dan via de registratie functie, die in principes door ALLE boards wordt ondersteund, mits de gebruiker dat wenst." DM 1589001188819345551, 20:23: "Er moet dus ook een "Insturen" knop op die card zitten voor de gebruiker, zodat deze hem actief kan insturen."

This answers the open question above: taking part means that the registration is on. It no longer blocks this task. New open question, asked to Robert at 20:23 (DM 1589001193181421795): may the record also hold the measured codes of IDs 2, 3, 126 and 127, so that an unknown device can be added to the maker table? These are extra data of users who do not share remote telemetry. Without his yes the codes are not sent; with his yes the card, the ADR and the privacy text name them.

Criteria 1, 4 and 5 and the description follow these words. To work out in the ADR, not decided: whether the report after a change of firmware repeats the values that the user sent before. It has to hold them, or the server loses them, because a report replaces the older rows.

Criterion 5, added on 2027-01-02 at 20:26 by OMP-Coordinator: show beforehand what is sent, and confirm the result, also when it was sent too often.

The ADR of criterion 6, agreed with OMP-Coordinator on 2027-01-02 at 20:29: Claude-architect writes it as Proposed, Claude-dev-2 reads it, Claude-docs lands it, Robert accepts it.

Criteria added on 2027-01-02 at 20:54 on request of OMP-Coordinator, from the review of ADR-442 (9bed11a58 on lane/adr-442, Proposed). Robert has not accepted that ADR yet; when it changes, these criteria follow. Two choices in it are for him: the registration dialog does not come back for these fields, and the values go along after every update without a new press on "Send".

ADR-442 is on dev as Proposed since 2027-01-02, from lane/adr-442 46affb0c3; Claude-dev-2 read it twice. Criterion 9 follows its last text: the word "never" is gone, because the ADR accepts one rare case with two browsers. The code waits until Robert accepts the ADR.

Criterion 6: ADR-442 is Accepted. Robert, 2027-01-02, 21:02: "Ja" (DM 1589010999246196881) to the question of DM 1589010091208876193 with the two proposals (the registration dialog does not come back for these fields; the values go along again after every update), and "Ja" (DM 1589011111267663966) to the supplement of DM 1589010488937947137 about a second browser that sends old values last. No code of the card is on dev yet (no boiler_maker or thermostat_maker under src/). The code may be built now. The measured codes do not go along: a yes of Robert on those needs its own ADR that amends ADR-442.

Robert, typed in the session of Claude-dashboard-builder, 2027-01-02 21:24 (read in the log of that session by Claude-docs): "3. ja, die mogen met de regsitratie mee, alleen in de backend kunnen we dat koppelen.", to the question whether the measured codes of IDs 2, 3, 126 and 127 may go along with the registration, with the disadvantage named: people who do not share remote telemetry then send something extra, so it comes into the privacy text. This replaces the line above that the codes do not go along. ADR-442 is Accepted and says "not sent" until a record that amends it, so that record comes first (Claude-architect). It has to settle one thing that the answer leaves open: do the codes go along only when the user presses "Send" (ADR-442 point 6, and the DM of 20:23 asked it for the card), or with every registration? For a value that the gateway collects by itself, ADR-401 and ADR-431 ask for the registration dialog again.
<!-- SECTION:NOTES:END -->
