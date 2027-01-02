---
id: TASK-4081
title: >-
  Registration record takes the boiler and thermostat that the user filled in:
  collection point and dashboard
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-02T19:21:15Z'
updated_date: '2027-01-02T20:27:58Z'
field_updated_at:
  content: '2027-01-02T20:27:58.194Z'
labels: []
milestone: 2.2.0
dependencies: []
ordinal: 3926000
workflow_history:
  - at: '2027-01-02T19:21:17Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The user can fill in the boiler and the thermostat on a Settings card of the gateway. This task is the side that receives it: new fields in the registration record at the collection point (PocketBase), and the dashboard that shows them. It goes live before the firmware part.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The collection point accepts maker and name for boiler and thermostat in the registration record, and an older firmware without these fields still registers
- [ ] #2 A name is at most 40 characters and matches a safe pattern that allows accented letters; anything else is refused, and the dashboard escapes every value (tests with script text in the name)
- [ ] #3 A later report replaces the older rows of the same gateway, and an emptied field is really gone from the server, also from derived rows
- [ ] #4 The values fall under the 24 months of ADR-437 and under removal on request
- [ ] #5 The dashboard shows "filled in by the user" and "measured through OpenTherm" apart and never merges them
- [ ] #6 Robert said yes to the change of the live database before it ran, and it is live before the firmware that sends the fields
- [ ] #7 Tests are red on the old code and green on the change
- [ ] #8 The rule of the server for these texts is written down as "later only wider, never stricter", with a test that holds the texts that are accepted today: a text that is refused later would stop every report of that gateway
- [ ] #9 The registration record also takes the measured codes of IDs 2, 3, 126 and 127 (member ID and product code of boiler and thermostat), all optional. Only the backend links them to a brand; the dashboard keeps them apart from what the user filled in
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "Aanvullend, maak op de settings een kaart waar de gebruiker zelf het type ketel cq. fabrikant, en een vrije tekstveld met ketel naam. Doe het zelfde voor de thermostaat. Die gegevens als de gebruiker ze zelf invult, worden dan doorgegeven via een registratie record naar de backend. Dit alles kan dus alleen als de gebruiker ook meedoet met het leveren van gegevens." The other half is TASK-4082.

Open, asked to Robert by OMP-Coordinator: does "meedoet" mean that the registration is on, or only that remote telemetry is on? Also open: without taking part, is the card hidden, or can the user still fill it in for the gateway alone? Do not build this part before his answer.

Design points from Claude-dashboard-builder, passed on by OMP-Coordinator on 2027-01-02 at 20:19, not decided by Robert one by one. (1) New fields need a database migration, with a yes from Robert, and the collection point goes first. (2) The gateway reports only after the first setup and after a change of firmware, so a change needs an extra report; the limit is 10 registrations per hour per sender. (3) A report replaces the older rows of the gateway, so it always holds the complete record. (4) Anyone can write to the free text without a login: at most 40 characters, a safe pattern, always escaped. (5) Maker is a list from the maker table plus "other". (6) The dashboard keeps filled in and measured apart. (7) Kept 24 months (ADR-437); emptying really removes the text.

Robert, Discord DM 1589000487108087960, 2027-01-02 20:20: "Aanvullende specs voor webui, settings: Ketel/warmtepomp fabrikant en Thermostaat fabrikant. Als wij het niet herkennen, dan een vrij veld geven, waarin de gebruiker het zelf aan ons kan doorgeven. Dat doorgeven gaat dan via de registratie functie, die in principes door ALLE boards wordt ondersteund, mits de gebruiker dat wenst." DM 1589001188819345551, 20:23: "Er moet dus ook een "Insturen" knop op die card zitten voor de gebruiker, zodat deze hem actief kan insturen."

This answers the open question above: taking part means that the registration is on. It no longer blocks this task. New open question, asked to Robert at 20:23 (DM 1589001193181421795): may the record also hold the measured codes of IDs 2, 3, 126 and 127, so that an unknown device can be added to the maker table? These are extra data of users who do not share remote telemetry. Without his yes the codes are not sent; with his yes the card, the ADR and the privacy text name them.

Criteria added on 2027-01-02 at 20:54 on request of OMP-Coordinator, from the review of ADR-442 (9bed11a58 on lane/adr-442, Proposed). Robert has not accepted that ADR yet; when it changes, these criteria follow. Two choices in it are for him: the registration dialog does not come back for these fields, and the values go along after every update without a new press on "Send".

Robert, typed in the session of Claude-dashboard-builder, 2027-01-02 21:24 (read in the log of that session by Claude-docs): "2. akkoord met bouwen" and "3. ja, die mogen met de regsitratie mee, alleen in de backend kunnen we dat koppelen.", to the question whether the measured codes of IDs 2, 3, 126 and 127 may go along with the registration, with the disadvantage named: people who do not share remote telemetry then send something extra, so it comes into the privacy text. The change of the live database still needs its own yes of Robert (criterion 6). Criterion 9 is new.
<!-- SECTION:NOTES:END -->
