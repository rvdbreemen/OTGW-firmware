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

## Evidence and not verified

Rendered mockup at three widths. Not verified: the contrast ratios in a browser with the real CSS, the licence texts themselves (taken from ADR-318 as written), the list of other screens (not grepped).
