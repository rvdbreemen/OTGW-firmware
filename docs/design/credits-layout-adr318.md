# Credits layout per ADR-318 (Open-Meteo and GeoNames): UX spec

Author: otgw-ux-designer, 2026-12-03 22:5x. Spec only. Contract: ADR-318 decision 1 ("A screen that shows Open-Meteo weather values or search results without the credit is a bug"). Mockup: `credits-adr318/mockup.html`, sheets at 320 (light), 375 (dark) and 1100 (dark).

## Rules

| Where | Text | When |
|---|---|---|
| Weather values (SAT weather card) | Weather data by Open-Meteo.com | always when the card shows weather values |
| Place search results (location dialog) | Place search by Open-Meteo.com. Location data based on GeoNames. | once a search ran, with results and also with no results |
| Not shown | no credit | GeoJS stage, typed coordinates, saved line (they show no Open-Meteo or GeoNames data) |

- Both links open in a new tab (`target="_blank"`, `rel="noopener noreferrer"`): Open-Meteo to https://open-meteo.com/, GeoNames to https://www.geonames.org/. The link text is the exact name, "Open-Meteo.com" and "GeoNames"; the surrounding words are translated.
- The word "Weather data by" and "Location data based on" follow ADR-318 literally in English. A translated sentence is fine as long as the link text and the link stay.

## Placement and look

- Weather card: the last line inside the card, under the values and the "updated" line, left aligned. 12 px, `--muted`, link in `--accent` with underline. Same style as other card footnotes (`g-sat-note`). Not in the card header, not in a tooltip, not behind an (i): the licence wants the link next to the data.
- Dialog: directly under the results list (and under the "nothing found" message), above the buttons, so on a phone the credit sits next to the results it belongs to and not far down in the privacy text. Same 12 px muted style, 8 px above, one line on desktop, two lines at 320.
- Link target size: inline links in a sentence are exempt from the 44 px rule (WCAG 2.5.8); give the link `padding-block: 4px` so the tap area is about 28 px high without moving the text. Do not turn the credit into a button.
- Dark mode: `--muted` (#a0a8b0) on the panel (#2c2c2e) is about 6:1, `--accent` (#00bffe) about 7:1. Light mode: `--muted` #5e6266 on white is about 6:1, `--accent` #016f83 about 5.7:1 (values from the token file; contrast not re-measured in this session).
- The earlier credit key in the location spec ("Geocoding by Open-Meteo.com") is replaced by the two keys below. The "What is sent" block in the dialog no longer carries the credit.

## Other screens to check (builder to grep, I did not)

Any other place that shows a value fetched by the gateway from Open-Meteo needs the same line or a link next to it: the Home outdoor tile if its source is the weather fetch (not when it comes from a sensor or MQTT), the SAT page hint with the sun elevation, and the Monitor values list. If the tile is too small for a line, use a 12 px "Open-Meteo.com" link inside the tile footer. Rule: the credit appears only where the value came from Open-Meteo.

## Copy (key group `credits.*`)

| key | en | nl | de | el |
|---|---|---|---|---|
| weather | Weather data by {{link}} | Weergegevens van {{link}} | Wetterdaten von {{link}} | Δεδομένα καιρού από {{link}} |
| search | Place search by {{link}} | Plaatszoeken door {{link}} | Ortssuche durch {{link}} | Αναζήτηση τόπων από {{link}} |
| geonames | Location data based on {{link}} | Locatiegegevens gebaseerd op {{link}} | Standortdaten auf Basis von {{link}} | Δεδομένα τοποθεσίας βασισμένα στο {{link}} |

Implementation note: build the sentence from the key by splitting on `{{link}}` and inserting a real `<a>`, as the SAT location hint already does (`satGeoHint`), so no HTML sits in the pack. Greek is a draft for native review.

## Tests (design side)

Web UI test: the weather card with values has a link to open-meteo.com in its last element; the dialog with results and with no results has both links; the GeoJS state and the typed-coordinates state have none; every link has `rel` containing `noopener`; at 320 px no horizontal scroll. Red on origin/dev where the credit is missing.

## Open-source attribution card (Robert, interactive 2026-12-03 23:51, via the coordinator)

Robert, verbatim, with a screenshot of the credits list: "dit zit in de firmware, echter dat hoort op een aparte kaart, en is attribution naar andere open source makers." Ruling: the open-source attribution gets its OWN card, separate from the people credits. Open-Meteo and GeoNames credits stay where this spec puts them (weather card, location dialog); they are data credits, not part of the new card.

### What exists today (origin/dev, read 2026-12-03 23:5x)

- `data/v2.html:797` Makers card (`#setAbout`); `:803` Credits card (`#setCredits`) with rows Schelte Bron, George Ntellas, Alex (Alexwijn), Nodo Shop (`:805-808`), Ihor Melnyk (`:809`), Bert Melis (`:810`), Jens Fleischer (`:811`), RobR (`:812`) and one closing line (`:813`, key `h_set.about_libs`): "And the authors of the open-source libraries the firmware is built on, among them AsyncTCP, ESPAsyncWebServer, NimBLE-Arduino, WiFiManager, SSD1306Ascii, OneWire, DallasTemperature, AceSorting and EthernetESP32."; `:818` Community card (`#setContrib`).
- Keys in `data/v2.js:707-728` (`about_credits`, `about_ihor`, `about_bert`, `about_jens`, `about_robr`, `about_libs`); names are `data-i18n-skip` (not translated).
- Code comment above the cards says the upstream names came from code headers, `library.properties` and README credits (TASK-2947/2948).

### Decision for the reader of this spec (one point is mine, flagged)

"This" in Robert's sentence can mean only the closing libraries line or all code-origin entries. My reading and recommendation: **move all code-origin entries to the new card** (Ihor Melnyk, Bert Melis, Jens Fleischer, RobR, and the libraries), because they are all "other open-source makers"; the Credits card then keeps the people and the company behind the product (Schelte Bron, George Ntellas, Alex, Nodo Shop). Alternative: move only the libraries line and leave the four named authors where they are. Consequence of the alternative: Credits stays longer and the new card is only the library list. I did not ask Robert; the coordinator can.

### The new card

- Title: "Open-source software". Placed directly under Credits, above Community. Same card class and row classes as the other About cards (`srow`, `slbl`, `shint`), so text size matches.
- Intro line (one sentence, muted): "This firmware is built on the work of other open-source makers. Thank you."
- Group 1 "Code used in this firmware": one row per author, name bold (not translated), one sentence what they wrote (the existing `about_*` sentences, moved), licence where a file states it. Rows: Ihor Melnyk (OpenTherm library, MIT, `src/libraries/OpenTherm/LICENSE`, `library.properties` v1.1.5), Bert Melis (espMqttClient, MIT, `src/libraries/espMqttClient/library.json` v1.7.3 and LICENSE), Schelte Bron (OTGWSerial, MIT, header `src/libraries/OTGWSerial/OTGWSerial.h:1-8`; no manifest in that folder; new row), Jens Fleischer (FSexplorer; `FSexplorer.ino:12-21` header: "Copyright (c) 2018 Jens Fleischer", GNU Lesser General Public License version 2.1 or later), RobR (S0 pulse counter; `s0PulseCount.ino:6-9` header: "Copyright (c) 2021-2024 Rob Roos / Robert van Breemen", "TERMS OF USE: MIT License").
- Group 2 "Libraries (N)": a native `<details>` (closed by default, 44 px summary, count in the label, a visible chevron because the mockup's flex summary hides the browser's own marker), then one row per library: name (link to the project when the manifest has an https `url` or `repository.url`), version in muted small type, a second line "authors · licence". Authors come from the manifest `author` or `authors`; where the package states no licence the licence part is left out and nothing is guessed.
- Phone: one column; each library row is two lines; no horizontal scroll at 320 px; the summary is the only extra tap.

### The list (esp32-combo build, read from the build copies of each package)

Source of each row: `.pio/libdeps/esp32-combo/<name>/library.json` or `library.properties` (author, version) and its `LICENSE` file (licence named by its text); pins in `platformio.ini` (WiFiManager 34, TelnetStream 35, NetApiHelpers 36, AceCommon 37, AceSorting 38, AceTime 40, OneWire 41, DallasTemperature 42, SSD1306Ascii 48, EthernetESP32 183, NimBLE-Arduino 192, AsyncTCP 223, ESPAsyncWebServer 224). The `.pio` folder is a build product and not in git: the real source is the manifest of the pinned version, so the list must be generated at build time, not typed (see Tests).

| Library | Version | Authors (manifest) | Licence (LICENSE file / manifest) |
|---|---|---|---|
| AsyncTCP | 3.4.10 | ESP32Async | LGPL-3.0 (manifest and file) |
| ESPAsyncWebServer | 3.11.2 | ESP32Async | LGPL-3.0 (manifest and file) |
| NimBLE-Arduino | 2.5.1 | h2zero | Apache-2.0 (file) |
| WiFiManager | 2.0.17 | tzapu, tablatronix | MIT (file) |
| SSD1306Ascii | 1.3.5 | Bill Greiman | MIT (LICENSE.md) |
| OneWire | 2.3.8 | Paul Stoffregen and 12 more (see manifest) | none stated: no LICENSE file, no licence field |
| DallasTemperature | 4.0.6 | Miles Burton, Tim Newsome, Guil Barros, Rob Tillaart | MIT (manifest and file) |
| AceCommon | 1.6.2 | Brian T. Park | MIT (file) |
| AceSorting | 1.0.0 | Brian T. Park | MIT (file) |
| AceTime | 2.0.1 | Brian T. Park | MIT (file; pinned from git tag v2.0.1) |
| EthernetESP32 | 1.0.2 | Juraj Andrassy | LGPL-3.0 (file) |
| NetApiHelpers | 1.0.2 | Juraj Andrassy | LGPL-3.0 (file) |
| TelnetStream | 1.3.0 | Juraj Andrassy | GPL-3.0 (file) |

Plus the tracked libraries above (OpenTherm, espMqttClient, OTGWSerial). Not listed on purpose: SimpleTelnet and Platform (Robert's own). Two facts for the architect or Robert, not mine to decide: OneWire ships without any licence statement in the package I read, so the card shows the authors and no licence; and the licence texts of the LGPL and GPL libraries are not shown or linked on the card, only named (whether the release needs more is a legal question I did not research).

### Copy (key group `oss.*`; names stay untranslated)

| key | en | nl | de | el |
|---|---|---|---|---|
| title | Open-source software | Open-source software | Open-Source-Software | Λογισμικό ανοιχτού κώδικα |
| intro | This firmware is built on the work of other open-source makers. Thank you. | Deze firmware is gebouwd op het werk van andere open-sourcemakers. Bedankt. | Diese Firmware baut auf der Arbeit anderer Open-Source-Entwickler auf. Danke. | Αυτό το υλικολογισμικό στηρίζεται στη δουλειά άλλων δημιουργών ανοιχτού κώδικα. Ευχαριστούμε. |
| code_head | Code used in this firmware | Code die in deze firmware zit | Code in dieser Firmware | Κώδικας σε αυτό το υλικολογισμικό |
| libs_head | Libraries ({{n}}) | Bibliotheken ({{n}}) | Bibliotheken ({{n}}) | Βιβλιοθήκες ({{n}}) |
| licence | Licence: {{name}} | Licentie: {{name}} | Lizenz: {{name}} | Άδεια: {{name}} |
| about_schelte_serial (new) | Wrote OTGWSerial, the PIC serial driver. | Schreef OTGWSerial, het seriële stuurprogramma voor de PIC. | Schrieb OTGWSerial, den seriellen PIC-Treiber. | Έγραψε το OTGWSerial, τον σειριακό οδηγό του PIC. |

`h_set.about_libs` is removed (its packs drop it on the next sync); `about_ihor`, `about_bert`, `about_jens`, `about_robr` keep their text and only move in the markup. Greek is a draft for native review. "Licence" (British) matches the spelling already used on this card family; the code identifiers stay `SPDX` names.

### Tests (design side)

1. The new card exists after Credits and before Community, has the exact title, and holds the four code authors; Credits no longer contains them (recommended reading) or the closing libraries line.
2. Generated list: a script reads the manifests of every library in the esp32-combo build and writes the rows (name, version, authors, licence from the LICENSE file or manifest); a test fails, red, when a library is in `lib_deps` and not on the card, then green after regeneration. A library with no licence information renders without a licence part, not with a guessed one.
3. Every library link is https, `target="_blank"`, `rel` contains `noopener`; the `<details>` summary is a 44 px target and keyboard operable; no horizontal scroll at 320 px.
4. i18n: keys in en, nl, de, el with equal placeholders; the existing no-hardcoded-text test stays green; names are `data-i18n-skip`.

## Evidence and not verified

Rendered mockup at three widths (state E added for the open-source card). Library facts read from the build copies in `.pio/libdeps/esp32-combo` on 2026-12-03 and from the tracked library folders; licences named from LICENSE file text by keyword, not by a lawyer. Not verified: the contrast ratios in a browser with the real CSS, the licence texts themselves (taken from ADR-318 as written), the list of other screens (not grepped).
