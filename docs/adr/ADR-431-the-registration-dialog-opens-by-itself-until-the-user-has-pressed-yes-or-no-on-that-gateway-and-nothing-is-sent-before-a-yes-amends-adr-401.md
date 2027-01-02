---
id: "ADR-431"
title: "The registration dialog opens by itself until the user has pressed yes or no on that gateway, and nothing is sent before a yes (amends ADR-401)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-401"
  - "ADR-429"
  - "ADR-437"
  - "ADR-442"
  - "ADR-443"
topics:
  - "registration"
  - "privacy"
  - "web-ui"
aliases:
  - "registration dialog"
  - "registration yes or no"
components:
  - "Web UI registration"
symbols:
  - "regOwn"
  - "regAsk"
  - "maybeRegAsk"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-431 The registration dialog opens by itself until the user has pressed yes or no on that gateway, and nothing is sent before a yes (amends ADR-401)

## Status

Accepted, 2026-12-30.

Amended by ADR-442 (Accepted 2027-01-02): the dialog does not come again for the boiler and thermostat that the user fills in and sends.

## Status History

```yaml
status_history:
  - date: 2026-12-30
    status: Proposed
    changed_by: "Agent: Claude (otgw-docs)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-30
    status: Accepted
    changed_by: "Agent: Claude (otgw-docs)"
    reason: "Robert accepted it: direct message 1587845475174977687 (\"ADR-431 cb4002174 Accepted, en de link in ADR-401 en ADR-429 mag\"), 2026-12-30 14:51:02 UTC, in reply to 1587844981274579109"
    changed_via: adr-kit lifecycle
```

## Context

Registration means that the browser of the user sends a short, fixed list about the gateway to the maker of the firmware (ADR-401). A gateway already in use gets a button in the header for it. That button opens a card with a switch, which is on, and OK. ADR-401 sends nothing before the user has pressed OK.

On 2026-12-29 Robert decided that a gateway is also registered when the user does nothing. TASK-3941 built that (commit bfb44275a), with a button that each browser shows once. It is in 2.0.1-beta.2 and in the stable release v2.0.1 of 2026-12-29. On 2026-12-30 he looked at it again, after he was told that silence is not consent under the GDPR (General Data Protection Regulation, recital 32), and chose otherwise. His words, from private messages on Discord, read back by Claude-docs. The rows marked interactive were passed on by OMP-Coordinator:

| Time (UTC) and message | His words | What it decides |
|---|---|---|
| 13:15:12, 1587821360363872328 | "ADR-431 akkoord, niet reageren of geen antwoordt geven is gelijk aan akkoord gaan. Echter, je blijft aanbieden de opt-out dialoog tot je de gebruiker een keer de OK (ik ben akkoord) of de schakelaar uitschakelen (Opt-Out) hebt laten doen." | The dialog stays on offer until there is an answer. The first sentence no longer holds, see 13:40 |
| 13:16:08, 1587821596121239655 | "Let wel toestemming voor registratie is maar 1x per device te vragen, elke upgrade checkt of dat al eens beantwoordt is. ZO ja, en de reigstratie is toegestaan, dan altijd gewoon registeren." | One answer per gateway; after a yes every update is registered |
| 13:33:02, 1587825847857979474 | "1. ja laat weg. 2. juridische toets ingedaan, beste is om expliciet de dialoog te laten zien. Daar kan iemand dan op "Groen: Akkoord met registratie" knop klikken. Of, "Grijs: Nee, geen registratie voor statistieken"." | The word "toestemming" stays out of the texts; the dialog is shown openly, with a green and a grey button |
| 13:40:26, 1587827708983906365 | "C, en blijven vragen tot iemand echt reageert" | C in the question was "Alleen versturen na groen": only a press on green sends |
| 14:15, interactive | "optie 2" | The step in the setup wizard gets the same two buttons, with no switch that is on beforehand |
| 14:18, interactive | "akkoord met voorstel adr 431" | The text of that moment, with skipping the step in the wizard as no answer |
| 14:20, interactive | "Ja" | ADR-429 stays as it is |
| 14:21, interactive | "B" | Only the registrations of the versions with the old rule are removed. Replaced at 14:39 |
| 14:34, interactive | "extra vraag: ja" | An extra sentence for a gateway that was registered without an answer. Replaced at 14:39 |
| 14:39, interactive | "Kan je het eenvoudig houden, namelijk nu gewoon expliciet toestemming vragen. En alle registraties tot 2.0.2 verwijderen. En gewoon opnieuw beginnen?" | All registrations from before 2.0.2 are removed, see point 9. The extra sentence is dropped |
| 14:41, interactive | "A" | The question was from OMP-Coordinator, about answers stored before 2.0.2. A in it was: ask everybody again, also who said no. See point 10 |

The first text of this record had the rule of 29 December. It never became Accepted.

## Decision

The browser registers a gateway only after the user has pressed yes, and the dialog keeps opening by itself until the user has pressed yes or no on that gateway.

**Decision Maker:** Robert van den Breemen, 2026-12-30, with the words above. What is not in his words is marked.

1. **Two buttons.** The dialog has a green button, "Akkoord met registratie" (agree with registration), and a grey one, "Nee, geen registratie voor statistieken" (no registration for statistics). They replace the switch and OK.
2. **Green registers.** The gateway stores "on" and the page sends the registration, now and once after every firmware update, without asking again.
3. **Grey is a no.** The gateway stores "off". Nothing is sent, also not after an update, and the dialog does not come back.
4. **No press, nothing sent.** Closing the dialog or leaving it open stores nothing and sends nothing.
5. **It keeps asking.** While the gateway has no answer, the dialog opens by itself once per browser session, in every browser. A session here is one tab, until that tab is closed (`sessionStorage`). After closing, the button in the header stays and opens it again. *Once per session is a choice of Claude-architect and Claude-webui, approved by the coordinator:* the page reloads itself after a restart or an update, and would otherwise ask several times a day.
6. **One answer per gateway.** The gateway keeps the answer, so it holds for every browser. The switch in Settings writes the same answer.
7. **The setup wizard has the same two buttons,** and no switch. Nothing is chosen beforehand. A user who leaves the wizard without pressing one of them has given no answer, so nothing is stored or sent and the dialog comes later. This replaces "skipping the step switches sharing off" of ADR-401.
8. **The same on every board**, also on a board without PSRAM (external pseudo-static memory).
9. **All registrations from before 2.0.2 go, and the count starts again.** After the release of 2.0.2 every registration whose last reported version is older than 2.0.2, its betas included, is removed from the server once. That includes gateways whose user pressed a button, and gateways that were registered through remote telemetry. Copies, backups and derived collections go too, as far as they hold these registrations. The removal itself needs a separate yes from Robert at that moment.
10. **Answers from before 2.0.2 no longer count.** 2.0.2 treats every gateway as not answered, whether it had stored a yes or a no, and shows the ordinary dialog. *Reading of Claude-docs:* an answer given in a beta of 2.0.2 that already has the two buttons does count, because that is the new question.

What is sent, the ID, how long a new registration is kept and how a user asks for removal do not change (ADR-401). While remote telemetry is on, ADR-429 holds without a change: the gateway is registered, the switch is locked and the dialog is not shown.

## What this changes in ADR-401

- The card for a gateway in use opened only from the button in the header. It now also opens by itself.
- "A card with the same text and switch. OK answers it" becomes the two buttons.
- The step in the setup wizard, "with the switch on", gets the two buttons and no switch. "Switching off in that step is skipping it" goes with it: the grey button is the no, and skipping is no answer.
- "Rows go only after 24 months or on request" gets one exception: the removal of point 9.
- A stored answer held until the user changed it. Once, at the update to 2.0.2, it no longer holds (point 10).

The rest stays, and with it the Must "Send nothing before the user has pressed the button of the step or the card", "Closing the card stores nothing", and the rule to ask once more before a new field, a finer location or a new receiver is used. The code of TASK-3941 breaks the first of these and has to change.

## How the code has to change

For point 9 the server can tell the versions apart: a registration keeps the full version, with the beta number (`regRelease()`, `data/v2.js`). What the server, its derived collections and its backups hold has to be checked before the removal (ADR-328).

Read at origin/dev, commit 1ec2c868e. Most of it is in the web page. Point 10 needs more: the gateway must be able to tell an answer to the new question from an older one, a stored no included. `statisticsreported` cannot show that, because a gateway that said no may never have reported. *Design of Claude-dev, agreed by Claude-architect:* the answer stays in the key `share` in NVS (non-volatile storage), and a second key keeps the version of the question that was answered. When that version is missing or lower than the current one, there is no answer. A later new question gets a higher version, which fits the rule of ADR-401 to ask once more before a new field, a finer location or a new receiver is used. Because `share` keeps its meaning, a no stays a no after going back to v2.0.1.

| Now | Where | Needed |
|---|---|---|
| The gateway keeps "on", "off" or no entry | `StatisticsShare.h:26`, read at `:55-61` | Counts only with the current version of the question beside it |
| `statistics` is true unless "off" is stored, so also without an answer; `statisticsasked` is true only after an answer | `restAPI.ino:5042-5043` | The page looks at both. The API should say `statistics` true only for a stored "on" (`share == SHARE_ON`, as before TASK-3941); else it says "on" for a gateway that is not registered. With `StatisticsShare.h` this makes two files that need a firmware build |
| No answer counts as on | `regOptedOut()` and `regOwn()`, `data/v2.js:11824-11827` | Only a stored "on" counts as on |
| The button comes once per browser | `regAskSeen()` and `regAskMark()`, key `otgw-reg-ask`, `data/v2.js:12107-12123` | Remove the key; an old one in a browser is ignored |
| The dialog opens after a click, with a switch and OK | `regAsk()`, `data/v2.js:12058-12089` | Opens by itself once per session, with two buttons |
| The wizard step starts with yes when there is no answer | `reg:` in the state of the wizard, `data/v2.js:10738` | Starts with nothing chosen, two buttons |
| The wizard always stores an answer when telemetry is off (`!!st.reg`) | `commit()` of the wizard, `data/v2.js` | Stores nothing without a press; `!!` would turn no answer into a no |
| `reg.intro_ok` speaks of pressing OK | All language packs | Text for the two buttons |

## Decision Contract

### Must

- Send only when the gateway has a stored "on", or as part of a Yes to remote telemetry (ADR-429), including the one correction of its point 3.
- Keep offering the dialog until the gateway has a stored answer.
- Read the answer from the gateway, not from the browser.
- Make the grey button a real choice: the same size as the green one, readable, and reachable with the keyboard.
- Say in the dialog what is sent, and where the choice can be changed.

### Must Not

- Send, or store an answer, because the user closed the dialog, skipped the step in the wizard or did nothing.
- Choose an answer for the user beforehand, in the dialog or in the wizard.
- Read `statistics` without `statisticsasked`.
- Offer the dialog again after an answer to the new question, also not because of an update.
- Send on a "yes" that was stored before 2.0.2.
- Remove a registration that 2.0.2 or a later version sent, in the removal of point 9.
- Use the word "toestemming", or "consent" in English, in the texts about registration that the user reads.

### Exceptions

- The dialog comes again, once, before a new field, a finer location or a new receiver is used. That rule of ADR-401 stays.
- When the gateway cannot read its stored choice, the page asks nothing and sends nothing (`SHARE_UNREAD` in `StatisticsShare.h`).

### Verification

Guideline-level (ADR-080): no gate of its own. `tests/webui/registration-default-3941.test.mjs` now checks the opposite in U1, U2 and U6 (registering without a click, and no second offer). It has to change together with the code: red on the code of today, green after it. The cases to cover: an old yes and an old no are both asked again, grey is a no, green is a yes, and no press sends nothing and keeps asking.

## Alternatives Considered

- **A: register when the dialog is closed, and when it has been open for 60 seconds.** Most registrations. Robert chose C and gave no reason against A. The effect of A would be that somebody who clicks the dialog away is registered.
- **B: register when it is left open, not when it is closed.** Robert chose C and gave no reason against B. The effect of B would be that somebody who does not look at the open page is registered.
- **Keep TASK-3941: register without an answer and show the button once per browser.** Every opened gateway is counted. Dropped by Robert on 2026-12-30.
- **Keep ADR-401 as it is: only a button in the header.** Nothing to build but the way back. Not chosen: Robert wrote that it is best to show the dialog explicitly (13:33).

## Consequences

**Benefits**

- Nobody is registered without a press on a button that says so, unless remote telemetry is on.
- Every user sees the question, and answers it once per gateway.
- The rule fits ADR-401 and ADR-429, so only the points of ADR-401 named above change.

**Trade-offs**

- Fewer registrations than with the rule of 29 December. The number of gateways in the dashboard says less about how many are in use.
- Who said no before 2.0.2 is asked once more, although that answer was clear.
- A user who never answers sees the dialog in every new browser session.
- v2.0.1 registers without an answer until it is updated. The registrations of before the removal go with point 9.
- That removal also takes gateways out of the count whose user said yes. They come back only after a new yes in 2.0.2 or later, or while remote telemetry is on.
- A gateway that stays on v2.0.1 and has not registered yet can still register without an answer after the removal, so new registrations from before 2.0.2 can come in.
- Robert decided against a legal check ("ingedaan", which we read as "dropped"). This record does not say that the rule is legally sound; nobody has assessed that.

**Risks and mitigations**

- *Risk:* a user of v2.0.1 does not know that the gateway is registered without an answer. *Mitigation:* TASK-3955 changes the page for the next release, and the notes of that release have to say what v2.0.1 did, that its registrations will be removed, and how to have one removed earlier.

## Open Questions

- [x] **Does the step in the setup wizard get the two buttons too?** Yes. Robert, interactive, 2026-12-30, "optie 2", passed on by OMP-Coordinator.
- [x] **What happens to the registrations from before 2.0.2?** All of them are removed after the release of 2.0.2, see point 9. Robert, interactive, 2026-12-30 14:39 UTC, passed on by OMP-Coordinator. This replaces his "B" of 14:21.
- [x] **Do answers that a gateway stored before 2.0.2 still count?** No, neither a yes nor a no, see point 10. Robert, interactive, 2026-12-30 14:41 UTC, "A", passed on by OMP-Coordinator.
- [x] **Does ADR-429 stay as it is?** Yes. Robert, interactive, 2026-12-30 14:20 UTC, "Ja", passed on by OMP-Coordinator.

## Related Decisions

- **ADR-401**: amended, see above.
- **ADR-429**: not changed by this record. With remote telemetry on, the gateway is always registered.
- **ADR-299**: unchanged. Remote telemetry stays off until the user says yes.
- **ADR-407** and **ADR-415**: unchanged. They decide the attempts after a failure.

## References

- TASK-3941 (the rule of 29 December, built), TASK-3942 (this record), TASK-3955 (the change of the page).
- Direct messages of Robert, 2026-12-30: 1587821360363872328, 1587821596121239655, 1587825847857979474 and 1587827708983906365; the last one answers 1587826898094915689.

## Enforcement

Guideline-level (ADR-080): no gate of its own.
