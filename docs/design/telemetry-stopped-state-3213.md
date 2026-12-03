# Remote telemetry "stopped by the collection point": UX spec (TASK-3213 P4/P5)

Author: otgw-ux-designer, 2026-12-03 22:5x. Spec only, no code. Plan: `OTGW-field-data/_comms/plan_task3213_remote_stop_resume_2026-12-03.md` (item 3). Mockup: `telemetry-stopped-3213/mockup.html` (`?theme=dark`), sheets at 320 (light), 375 (dark) and 1100 (dark). Synthetic data.

## What the user needs to understand

"Stopped by the collection point" means: the people who run the server asked your gateway to stop sending for now. It is not a fault and not caused by the user. Nothing is recorded for upload and nothing is sent. Recording on the gateway itself (the local recorder) continues. The gateway asks again regularly (the interval is `poll_minutes`, 15 in the plan) and starts by itself. The user can do nothing to restart it, and needs to do nothing. The user can still turn the setting off at any time.

## Contract (decided by otgw-poc-dev and the coordinator, 2026-12-03 23:00)

`health.remote_telemetry` keeps `state` (off | connecting | connected | error) unchanged and gains two booleans, `stopped` and `blocked`, and a number `poll_minutes`. `blocked` wins over `stopped`: the firmware never sends both true. The UI reads the fields as sent and never computes the precedence itself (same rule as `ask`, ADR-299).

| fields | meaning for the user | gateway behaviour (plan) | UI |
|---|---|---|---|
| neither true | today's states | uploads | unchanged |
| `blocked: true` | the server does not accept data from this gateway right now | keeps recording, sends later by itself | the "paused" wording, chip `warn` |
| `stopped: true` | the collection point asked for a stop | captures nothing for upload, sends nothing; the local recorder keeps running (confirmed by otgw-poc-dev, RemoteTelemetryDevice.h:1306 on lane 1d77d7817, code read, not run) | the "stopped" wording, new chip state |

If a firmware sends neither field (older build), the card and chip behave as today.

## Header chip (`#hdrTel`)

- `stopped` is a fourth chip state next to ok, warn (paused), alert (offline). Text "Telemetry stopped", grey like offline (a stop is neither healthy nor an alarm; amber would suggest the user must act), with a square mark instead of a dot, so the two greys differ by text and shape, not by colour.
- Hidden exactly when it is hidden today: not opted in, or no PSRAM (TASK-3214). A stop does not show a chip for a user who has telemetry off.
- `telBadgeState(rt)`: after the optin and psram checks, `rt.blocked === true` returns `warn` (paused), then `rt.stopped === true` returns `stopped`, then today's svc logic. Old firmware without the two fields: today's behaviour unchanged.
- Tooltip and `aria-label` carry the longer sentence (key `badge_stopped_title`). The chip stays a button that scrolls to the card as it does now.

## Card status row

- Row "Status" value: `blocked` shows `state_paused` ("On, paused by the collection point"), `stopped` shows `state_stopped` ("On, stopped by the collection point"), otherwise the existing value from `state`. A pause replaces "On, last upload failed": a pause is not a failed upload, and the old text sent users looking for a fault.
- Directly under the row, one note paragraph (`stopped_note`, `paused_note`), 13 px muted, same card style, `role="status"` so a change is announced once when the 15 s health poll brings it.
- Nothing else on the card changes: the switch stays enabled (turning it off always works), Gateway ID and Consent rows stay.
- Phone: the row and note follow the TASK-3225 row pattern (label above value at 560 px and below). The note is the longest text on the card, about 7 lines at 320 px.

## Copy (keys under `rtel.*`; the consent text is untouched, ADR-309)

Dutch "je", German neutral, Greek plural form as in the existing pack. Greek is a draft for native review. The number of minutes comes from `poll_minutes` (placeholder `{{minutes}}`). When the field is missing the `_nomin` variants below are used, which say "regularly" and carry no number. Q1 (what happens to unsent records) is not decided; the stopped note says nothing about it. If Robert picks "drop at the stop", no text changes, because the note does not promise a later send for `stopped`. The `paused` note does promise it, and that matches today's blocked behaviour.

| key | en | nl | de | el |
|---|---|---|---|---|
| state_stopped | On, stopped by the collection point | Aan, gestopt door het verzamelpunt | An, vom Sammelpunkt gestoppt | Ενεργή, σταματημένη από το σημείο συλλογής |
| state_paused | On, paused by the collection point | Aan, onderbroken door het verzamelpunt | An, vom Sammelpunkt pausiert | Ενεργή, σε παύση από το σημείο συλλογής |
| badge_stopped | Telemetry stopped | Telemetrie gestopt | Telemetrie gestoppt | Η τηλεμετρία σταμάτησε |
| badge_stopped_title | The collection point asked your gateway to stop sending for now. It checks every {{minutes}} minutes and starts again by itself. You can turn it off under Settings > System > Remote telemetry. | Het verzamelpunt vroeg je gateway voorlopig te stoppen met versturen. De gateway kijkt elke {{minutes}} minuten en begint zelf weer. Je kunt het uitzetten bij Instellingen > Systeem > Telemetrie op afstand. | Der Sammelpunkt hat dein Gateway gebeten, vorerst nichts zu senden. Es prüft alle {{minutes}} Minuten und beginnt von selbst wieder. Du kannst es unter Einstellungen > System > Fern-Telemetrie ausschalten. | Το σημείο συλλογής ζήτησε από την πύλη σας να σταματήσει προσωρινά την αποστολή. Ελέγχει κάθε {{minutes}} λεπτά και ξεκινά μόνη της ξανά. Μπορείτε να την απενεργοποιήσετε στις Ρυθμίσεις > Σύστημα > Τηλεμετρία από απόσταση. |
| stopped_note | The collection point asked your gateway to stop sending for now. Nothing is recorded for upload and nothing is sent. Recording on the gateway itself continues. This is not a fault. The gateway checks every {{minutes}} minutes and starts again by itself. You do not need to do anything, and you can turn it off at any time. | Het verzamelpunt vroeg je gateway voorlopig te stoppen met versturen. Er wordt niets opgenomen om te versturen en er wordt niets verstuurd. Het opnemen op de gateway zelf gaat door. Dit is geen storing. De gateway kijkt elke {{minutes}} minuten en begint zelf weer. Je hoeft niets te doen en je kunt het altijd uitzetten. | Der Sammelpunkt hat dein Gateway gebeten, vorerst nichts zu senden. Es wird nichts zum Senden aufgezeichnet und nichts gesendet. Die Aufzeichnung im Gateway selbst läuft weiter. Das ist keine Störung. Das Gateway prüft alle {{minutes}} Minuten und beginnt von selbst wieder. Du musst nichts tun und kannst es jederzeit ausschalten. | Το σημείο συλλογής ζήτησε από την πύλη σας να σταματήσει προσωρινά την αποστολή. Δεν καταγράφεται τίποτα για αποστολή και δεν στέλνεται τίποτα. Η καταγραφή στην ίδια την πύλη συνεχίζεται. Δεν πρόκειται για βλάβη. Η πύλη ελέγχει κάθε {{minutes}} λεπτά και ξεκινά μόνη της ξανά. Δεν χρειάζεται να κάνετε τίποτα και μπορείτε να την απενεργοποιήσετε οποιαδήποτε στιγμή. |
| badge_stopped_title_nomin | The collection point asked your gateway to stop sending for now. It checks again regularly and starts again by itself. You can turn it off under Settings > System > Remote telemetry. | Het verzamelpunt vroeg je gateway voorlopig te stoppen met versturen. De gateway kijkt regelmatig opnieuw en begint zelf weer. Je kunt het uitzetten bij Instellingen > Systeem > Telemetrie op afstand. | Der Sammelpunkt hat dein Gateway gebeten, vorerst nichts zu senden. Es prüft regelmäßig erneut und beginnt von selbst wieder. Du kannst es unter Einstellungen > System > Fern-Telemetrie ausschalten. | Το σημείο συλλογής ζήτησε από την πύλη σας να σταματήσει προσωρινά την αποστολή. Ελέγχει τακτικά ξανά και ξεκινά μόνη της ξανά. Μπορείτε να την απενεργοποιήσετε στις Ρυθμίσεις > Σύστημα > Τηλεμετρία από απόσταση. |
| stopped_note_nomin | The collection point asked your gateway to stop sending for now. Nothing is recorded for upload and nothing is sent. Recording on the gateway itself continues. This is not a fault. The gateway checks again regularly and starts again by itself. You do not need to do anything, and you can turn it off at any time. | Het verzamelpunt vroeg je gateway voorlopig te stoppen met versturen. Er wordt niets opgenomen om te versturen en er wordt niets verstuurd. Het opnemen op de gateway zelf gaat door. Dit is geen storing. De gateway kijkt regelmatig opnieuw en begint zelf weer. Je hoeft niets te doen en je kunt het altijd uitzetten. | Der Sammelpunkt hat dein Gateway gebeten, vorerst nichts zu senden. Es wird nichts zum Senden aufgezeichnet und nichts gesendet. Die Aufzeichnung im Gateway selbst läuft weiter. Das ist keine Störung. Das Gateway prüft regelmäßig erneut und beginnt von selbst wieder. Du musst nichts tun und kannst es jederzeit ausschalten. | Το σημείο συλλογής ζήτησε από την πύλη σας να σταματήσει προσωρινά την αποστολή. Δεν καταγράφεται τίποτα για αποστολή και δεν στέλνεται τίποτα. Η καταγραφή στην ίδια την πύλη συνεχίζεται. Δεν πρόκειται για βλάβη. Η πύλη ελέγχει τακτικά ξανά και ξεκινά μόνη της ξανά. Δεν χρειάζεται να κάνετε τίποτα και μπορείτε να την απενεργοποιήσετε οποιαδήποτε στιγμή. |
| paused_note | The collection point does not accept data from your gateway at the moment. The gateway keeps recording and sends it later, by itself. You do not need to do anything. | Het verzamelpunt neemt op dit moment geen gegevens van je gateway aan. De gateway blijft opnemen en stuurt het later zelf op. Je hoeft niets te doen. | Der Sammelpunkt nimmt derzeit keine Daten von deinem Gateway an. Das Gateway zeichnet weiter auf und sendet sie später von selbst. Du musst nichts tun. | Το σημείο συλλογής δεν δέχεται αυτή τη στιγμή δεδομένα από την πύλη σας. Η πύλη συνεχίζει να καταγράφει και τα στέλνει αργότερα μόνη της. Δεν χρειάζεται να κάνετε τίποτα. |

"Collection point" is the term used in ADR-302; "gateway" is the glossary term; "remote telemetry" is never "cloud recording".

## Open points

1. Minutes: decided, `poll_minutes` with `{{minutes}}`; the `_nomin` texts are the fallback when the field is absent.
2. Consent: a stop only reduces collection, so no text change and no version bump (plan, architect to confirm).
3. The sentence "Recording on the gateway itself continues" is confirmed by otgw-poc-dev (code read, not run, not benched). Keep.
4. Old firmware without `stopped` and `blocked`: the card behaves as today.
5. The mockup sheets show the states as before; they do not show the `_nomin` variants.

## Tests (design side)

Web UI test with a mocked health answer: neither flag, `blocked: true`, `stopped: true`, both absent (old firmware), and `poll_minutes` present and absent. Assert chip class and text, status row text, note present only for blocked and stopped, the `_nomin` text when `poll_minutes` is absent, chip hidden for optin off and for psram false, switch still enabled in all three, and no horizontal scroll at 320 and 375. Red on origin/dev: `stopped: true` shows no chip text and no note.

## Evidence and not verified

Read at origin/dev (c4e146d60 or later): `telBadgeState` and `rtelCard()` in v2.js (about 9410 and 9618), the `rtel` key group, the plan file. Mockup rendered in headless Chrome at three widths. Not verified: the firmware field does not exist yet; real device; Greek and German by native readers; screen reader behaviour.
