# Location dialog and Settings row (TASK-3227): design spec

Author: otgw-ux-designer. Date: 2026-12-03 21:xx laptop clock. Status: design for otgw-webui to build. Contract: ADR-318 (Proposed).
No firmware code here. Mockups: `location-3227/mockup.html` (all states, open in a browser, `?theme=dark`) and the PNG sheets in `location-3227/` (320, 375 and 1100 px, light and dark). All data is synthetic. The PNG sheets were rendered before the Origin correction in the "What is sent" text (one sentence shorter); `mockup.html` is current.

## Decisions (Robert, via coordinator 2026-12-03)

- The location is always asked. Switching it off is a deliberate choice ("Do not use a location").
- Stage 1: automatic from the public IP (GeoJS), no click. Stage 2: search (Open-Meteo) or type latitude and longitude. No street search.
- The dialog says why SAT needs it, what remote telemetry gets (only 0.1 degree, about 11 km, only when telemetry is on) and what is sent to whom.

## One dialog, four entrances

| Entrance | When | Notes |
|---|---|---|
| Wizard step "Location" | first-time wizard, after Appliance, before Home Assistant (steps become 1/4 .. 4/4 with telemetry, 1/3 .. 3/3 without) | Continue stays disabled until a location is saved or "Do not use a location" is confirmed. "Ask me later" moves on. |
| Page-load dialog | page load, settings known, `satweatherlat` and `satweatherlon` both 0, no opt-out flag | Once per page view. Never while the wizard, the SAT wizard or another modal is open, never when the settings fetch failed (unknown is not 0,0). Close, Esc and "Ask me later" mean ask again next load. |
| Settings row "Location" (SAT > Weather group) | always | Opens the same dialog. Latitude and Longitude rows stay below it as direct edit. |
| SAT self-tune card (TASK-3179 folded in) | no_sun hours with 0,0, or opted out | One line plus a "Set location" button that opens the dialog. Replaces the link to Settings. |

The wizard sets "already asked this page view" so the page-load dialog does not follow it at once.

## States

1. Looking up. Starts when the dialog opens with 0,0 (ADR-318 decision 3). Spinner as a static ring under `prefers-reduced-motion`. Text: "Looking up your location from your internet address…". Escape hatch "Search or type instead" is visible from the first paint. Timeout 6 s, then state 3.
2. Found. Card: place, country, `lat, lon` (2 decimals), "accurate to about N km". Buttons: "Use this location" (primary), "Search or type another place". Quiet links: "Ask me later", "Do not use a location". Nothing is saved before the click.
2b. Found but rough (radius over 50 km): warning box "This is a rough guess. It follows your internet provider, which can be far from home. Check it, or search for your town." The first button is "Search for my town" (deliberate nudge), "Use this location" second.
3. Lookup failed (timeout, 429, blocked by a content blocker, malformed answer, a 0,0 result): warning box with one plain sentence, then the search form (state 4) at once. No technical codes in the text.
4. Search. Segmented control "Search | Type coordinates". Fields: Place or postcode, Country (select, prefilled from stage 1, "Any country" first; names from `Intl.DisplayNames` in the UI language, so no country list in the packs), Search button. Enter submits. Language parameter = UI language. Up to 8 results as a radio list (place, region, country, coordinates). The count is announced. Postcode help: digits only, with a country. A full Dutch postcode (3811AB) is trimmed to its digits before the request, and the status line says "Searched for 3811." (the research found 3811AB returns nothing).
5. No results: inline error under the field, text in the table below, offer "Type coordinates".
6. Type coordinates. Two numeric fields (`inputmode="decimal"`, comma and point accepted, shown with a point). Rules: both filled, latitude -90 to 90, longitude -180 to 180, not 0 and 0 together (0,0 is the "not set" value and a point in the ocean; the message points to "Do not use a location"). Errors are per field and linked with `aria-describedby`.
7. Saved. Both POSTs one after the other (backpressure rule, ADR-165 area), then a read back of `/api/v2/settings`. The line shows the values read back. In the wizard Continue becomes active; from Settings the dialog closes after 1.5 s and the row updates. Also tells what telemetry would get: the value rounded to 0.1.
8. Save failed. Nothing is overwritten (the old values are re-read and shown). "Try again" and Cancel.
9. Opt-out confirmation. Inline panel in the same dialog, not `window.confirm`. Focus on "Go back" (the safe choice). Esc is Go back. The confirm button says the same words as the link that led here ("Do not use a location").
10. Opted out. The flag lives on the gateway (ADR-318 decision 6). Settings row shows "Not used" with "Set location". The page-load dialog does not return. A saved non-zero location clears the flag (implementer: the same POST sequence also writes the flag false). The SAT card says self-tune is off because of the choice.

Never-overwrite rule: lat and lon are written only by an explicit button press in states 2, 4, 6 and 7, never by a lookup answer. Every failure path leaves the stored values as they were. With a stored location the dialog opens in the search state with the current value shown; it does not run the GeoJS lookup (ADR-318 "Must": only while 0,0). Open point 2 below.

## Layout

- Desktop (1100 and up): centered dialog, max 560 px, same card style as the wizard.
- Phone (320, 375): full width sheet, 14 px padding, buttons stacked and full width, primary first. All targets at least 44 px (results 48 px). Body text 14 px, helper text 13 px, nothing below 12 px. No horizontal scroll.
- Order inside the dialog: title, short "why" (3 lines), result or form, buttons, then the long text (remote telemetry, what is sent, credit). This keeps the primary button on the first screen at 320 px. In the first mockup the full text came first and pushed "Use this location" about 600 px down; fixed.
- Settings row follows the card row pattern of TASK-3225: label above value at 560 px and below, label beside value above.

## Accessibility

- Native `<dialog>` with `showModal()` (focus trap, Esc), `aria-labelledby` the title. The wizard step is not a dialog: it keeps its page structure and heading.
- Initial focus: the dialog heading (`tabindex="-1"`), not a button, so a screen reader reads the "looking up" status first. When the result arrives, focus moves to "Use this location" only if focus was still on the heading.
- One polite live region (`role="status"`) for looking up, found, results count and saved. Errors use `role="alert"`.
- Results are a `radiogroup` with roving arrow keys; the selected row also shows a filled dot, not only colour.
- Fields have visible labels, never placeholder-only. Invalid fields get `aria-invalid` and a text message; colour is never the only signal (warning boxes carry a bold lead sentence).
- Contrast: tokens `--text`, `--muted`, `--accent` and the warn pair were already checked at 4.5:1 in TASK-2956; the mockup uses the same values. Verify with the real CSS in the build.
- Keep the 6 s timeout and the spinner free of motion under `prefers-reduced-motion`.
- Links to open-meteo.com open in a new tab with `rel="noopener noreferrer"`.

## Copy (key group `loc.*`; en is the source, nl, de, el go through the translate sync)

The consent text of remote telemetry is not touched (ADR-309). The telemetry sentence here is new and states only the existing rule. "Gateway" is the glossary term. Dutch uses "je", German uses neutral wording, Greek uses the plural form of address as the existing pack does. Greek is a draft for the native review.

| key | en | nl | de | el |
|---|---|---|---|---|
| title | Set your location | Stel je locatie in | Standort festlegen | Ορισμός τοποθεσίας |
| looking | Looking up your location from your internet address… | Je locatie opzoeken via je internetadres… | Dein Standort wird über deine Internetadresse gesucht… | Αναζήτηση της τοποθεσίας σας μέσω της διεύθυνσης internet… |
| why | Your heating control needs your location for the <b>outdoor temperature</b> and for the <b>position of the sun</b> (solar gain and the heating-curve self-tune). Without it the self-tune counts no hours. | Je verwarmingsregeling heeft je locatie nodig voor de <b>buitentemperatuur</b> en voor de <b>stand van de zon</b> (zonnewinst en de zelfafstelling van de stooklijn). Zonder locatie telt de zelfafstelling geen uren mee. | Die Heizungsregelung braucht den Standort für die <b>Außentemperatur</b> und für den <b>Sonnenstand</b> (Solargewinn und die Selbstanpassung der Heizkurve). Ohne Standort zählt die Selbstanpassung keine Stunden. | Ο έλεγχος θέρμανσης χρειάζεται την τοποθεσία για την <b>εξωτερική θερμοκρασία</b> και για τη <b>θέση του ήλιου</b> (ηλιακό κέρδος και αυτόματη ρύθμιση της καμπύλης θέρμανσης). Χωρίς τοποθεσία η αυτόματη ρύθμιση δεν μετρά καμία ώρα. |
| near | We think you are near | We denken dat je in de buurt bent van | Wir denken, du bist in der Nähe von | Πιθανώς βρίσκεστε κοντά στην |
| accuracy | {{lat}}, {{lon}} · accurate to about {{km}} km | {{lat}}, {{lon}} · nauwkeurig tot ongeveer {{km}} km | {{lat}}, {{lon}} · genau auf etwa {{km}} km | {{lat}}, {{lon}} · ακρίβεια περίπου {{km}} km |
| rough | <b>This is a rough guess.</b> It follows your internet provider, which can be far from home. Check it, or search for your town. | <b>Dit is een grove schatting.</b> Ze volgt je internetprovider, die ver van huis kan zitten. Controleer het, of zoek je woonplaats. | <b>Das ist nur eine grobe Schätzung.</b> Sie folgt deinem Internetanbieter, der weit von zu Hause entfernt sein kann. Prüfe sie oder suche deinen Ort. | <b>Αυτή είναι πρόχειρη εκτίμηση.</b> Ακολουθεί τον πάροχο internet, που μπορεί να βρίσκεται μακριά από το σπίτι. Ελέγξτε την ή αναζητήστε την πόλη σας. |
| use_this | Use this location | Gebruik deze locatie | Diesen Standort verwenden | Χρήση αυτής της τοποθεσίας |
| change | Search or type another place | Zoek of typ een andere plaats | Anderen Ort suchen oder eingeben | Αναζήτηση ή εισαγωγή άλλου τόπου |
| manual | Search or type instead | Zoek of typ zelf | Stattdessen suchen oder eingeben | Αναζήτηση ή εισαγωγή χειροκίνητα |
| later | Ask me later | Vraag het me later | Später fragen | Ρωτήστε με αργότερα |
| optout | Do not use a location | Geen locatie gebruiken | Keinen Standort verwenden | Να μη χρησιμοποιηθεί τοποθεσία |
| tel_title | Remote telemetry | Telemetrie op afstand | Fern-Telemetrie | Τηλεμετρία από απόσταση |
| tel | Off unless you turned it on. If it is on, it gets only a rough location, rounded to 0.1 degree (about 11 km). | Staat uit tenzij je haar aanzette. Staat ze aan, dan krijgt ze alleen een grove locatie, afgerond op 0,1 graad (ongeveer 11 km). | Aus, solange du sie nicht eingeschaltet hast. Wenn sie an ist, bekommt sie nur einen groben Standort, gerundet auf 0,1 Grad (etwa 11 km). | Απενεργοποιημένη εκτός αν την ενεργοποιήσατε. Αν είναι ενεργή, λαμβάνει μόνο χονδρική τοποθεσία, στρογγυλεμένη στο 0,1 της μοίρας (περίπου 11 km). |
| sent_title | What is sent, and to whom | Wat wordt verstuurd, en naar wie | Was gesendet wird, und an wen | Τι αποστέλλεται και σε ποιον |
| sent | Your browser, not the gateway, asks geojs.io for a place based on your public internet address. If you search, what you type goes to open-meteo.com. Both services also see the address of this page (your gateway on your home network), because your browser sends it with the request. For this search the gateway sends nothing. Once a location is saved and weather compensation is on, the gateway itself asks open-meteo.com for the weather regularly (every 15 minutes by default) and sends it the saved location, over an unencrypted connection. Only the coordinates you pick are saved, on the gateway. | Je browser, niet de gateway, vraagt geojs.io om een plaats bij je openbare internetadres. Als je zoekt, gaat wat je typt naar open-meteo.com. Beide diensten zien ook het adres van deze pagina (je gateway in je thuisnetwerk), omdat je browser dat meestuurt. Voor deze zoekopdracht stuurt de gateway zelf niets. Is er een locatie opgeslagen en staat de weersafhankelijke regeling aan, dan vraagt de gateway zelf regelmatig (standaard elke 15 minuten) het weer op bij open-meteo.com en stuurt daarbij de opgeslagen locatie mee, via een onversleutelde verbinding. Alleen de coördinaten die je kiest worden bewaard, op de gateway. | Dein Browser, nicht das Gateway, fragt geojs.io nach einem Ort zu deiner öffentlichen Internetadresse. Wenn du suchst, geht dein Suchtext an open-meteo.com. Beide Dienste sehen außerdem die Adresse dieser Seite (dein Gateway im Heimnetz), weil dein Browser sie mitsendet. Für diese Suche sendet das Gateway selbst nichts. Ist ein Standort gespeichert und die Witterungsführung an, fragt das Gateway selbst regelmäßig (standardmäßig alle 15 Minuten) bei open-meteo.com das Wetter ab und sendet dabei den gespeicherten Standort mit, über eine unverschlüsselte Verbindung. Nur die gewählten Koordinaten werden gespeichert, im Gateway. | Το πρόγραμμα περιήγησής σας, όχι η πύλη (gateway), ζητά από το geojs.io μια τοποθεσία με βάση τη δημόσια διεύθυνση internet σας. Αν κάνετε αναζήτηση, το κείμενο που πληκτρολογείτε πηγαίνει στο open-meteo.com. Και οι δύο υπηρεσίες βλέπουν επίσης τη διεύθυνση αυτής της σελίδας (η πύλη σας στο οικιακό δίκτυο), επειδή την στέλνει το πρόγραμμα περιήγησής σας. Για αυτή την αναζήτηση η πύλη δεν στέλνει τίποτα. Αν έχει αποθηκευτεί τοποθεσία και η αντιστάθμιση εξωτερικής θερμοκρασίας είναι ενεργή, η ίδια η πύλη ζητά τακτικά (από προεπιλογή κάθε 15 λεπτά) τον καιρό από το open-meteo.com και στέλνει την αποθηκευμένη τοποθεσία, μέσω μη κρυπτογραφημένης σύνδεσης. Αποθηκεύονται μόνο οι συντεταγμένες που επιλέγετε, στην πύλη. |
| credit | Geocoding by {{link}} | Geocodering door {{link}} | Geocodierung durch {{link}} | Γεωκωδικοποίηση από {{link}} |
| fail | <b>Could not look up your location.</b> A content blocker or firewall may have stopped it, or the service did not answer. Search for your town, or type your coordinates. | <b>Je locatie opzoeken lukte niet.</b> Een contentblocker of firewall kan het tegenhouden, of de dienst antwoordde niet. Zoek je woonplaats, of typ je coördinaten. | <b>Der Standort konnte nicht gefunden werden.</b> Ein Inhaltsblocker oder eine Firewall kann es verhindern, oder der Dienst hat nicht geantwortet. Suche deinen Ort oder gib die Koordinaten ein. | <b>Δεν ήταν δυνατή η αναζήτηση της τοποθεσίας.</b> Ίσως την εμπόδισε ένας αποκλεισμός περιεχομένου ή τείχος προστασίας, ή η υπηρεσία δεν απάντησε. Αναζητήστε την πόλη σας ή πληκτρολογήστε τις συντεταγμένες. |
| tab_search / tab_type | Search / Type coordinates | Zoeken / Coördinaten typen | Suchen / Koordinaten eingeben | Αναζήτηση / Συντεταγμένες |
| place | Place or postcode | Plaats of postcode | Ort oder Postleitzahl | Τόπος ή ταχυδρομικός κώδικας |
| country | Country | Land | Land | Χώρα |
| any_country | Any country | Elk land | Beliebiges Land | Οποιαδήποτε χώρα |
| postcode_hint | For a postcode type the digits only, for example 3811 with the country Netherlands. | Typ bij een postcode alleen de cijfers, bijvoorbeeld 3811 met het land Nederland. | Gib bei einer Postleitzahl nur die Ziffern ein, zum Beispiel 3811 mit dem Land Niederlande. | Για ταχυδρομικό κώδικα πληκτρολογήστε μόνο τα ψηφία, π.χ. 3811 με τη χώρα Κάτω Χώρες. |
| trimmed | Searched for {{digits}}. | Gezocht op {{digits}}. | Gesucht nach {{digits}}. | Αναζήτηση για {{digits}}. |
| search_btn | Search | Zoeken | Suchen | Αναζήτηση |
| results_n | {{n}} places found. Choose one. | {{n}} plaatsen gevonden. Kies er een. | {{n}} Orte gefunden. Wähle einen. | Βρέθηκαν {{n}} τόποι. Επιλέξτε έναν. |
| none | Nothing found for “{{q}}”. Try the nearest town, or only the digits of a postcode, or type your coordinates. | Niets gevonden voor “{{q}}”. Probeer de dichtstbijzijnde plaats, of alleen de cijfers van een postcode, of typ je coördinaten. | Nichts gefunden für „{{q}}“. Versuche den nächsten Ort, nur die Ziffern einer Postleitzahl oder gib die Koordinaten ein. | Δεν βρέθηκε τίποτα για «{{q}}». Δοκιμάστε την πλησιέστερη πόλη, μόνο τα ψηφία ενός ταχυδρομικού κώδικα ή πληκτρολογήστε συντεταγμένες. |
| lat | Latitude (north is positive) | Breedtegraad (noord is positief) | Breitengrad (Nord ist positiv) | Γεωγραφικό πλάτος (το βόρειο είναι θετικό) |
| lon | Longitude (east is positive) | Lengtegraad (oost is positief) | Längengrad (Ost ist positiv) | Γεωγραφικό μήκος (το ανατολικό είναι θετικό) |
| err_both | Enter both numbers. | Vul beide getallen in. | Gib beide Zahlen ein. | Εισαγάγετε και τους δύο αριθμούς. |
| err_lat | Latitude must be between -90 and 90. | De breedtegraad moet tussen -90 en 90 liggen. | Der Breitengrad muss zwischen -90 und 90 liegen. | Το γεωγραφικό πλάτος πρέπει να είναι από -90 έως 90. |
| err_lon | Longitude must be between -180 and 180. | De lengtegraad moet tussen -180 en 180 liggen. | Der Längengrad muss zwischen -180 und 180 liegen. | Το γεωγραφικό μήκος πρέπει να είναι από -180 έως 180. |
| err_zero | 0, 0 is a point in the ocean. Enter your own coordinates, or choose Do not use a location. | 0, 0 is een punt in de oceaan. Vul je eigen coördinaten in, of kies Geen locatie gebruiken. | 0, 0 ist ein Punkt im Ozean. Gib deine eigenen Koordinaten ein oder wähle Keinen Standort verwenden. | Το 0, 0 είναι σημείο στον ωκεανό. Εισαγάγετε τις δικές σας συντεταγμένες ή επιλέξτε Να μη χρησιμοποιηθεί τοποθεσία. |
| use_coords | Use these coordinates | Gebruik deze coördinaten | Diese Koordinaten verwenden | Χρήση αυτών των συντεταγμένων |
| saved | Location saved: {{lat}}, {{lon}} | Locatie opgeslagen: {{lat}}, {{lon}} | Standort gespeichert: {{lat}}, {{lon}} | Η τοποθεσία αποθηκεύτηκε: {{lat}}, {{lon}} |
| saved_tel | Remote telemetry, if you turn it on, gets {{lat}}, {{lon}}. | Telemetrie op afstand krijgt, als je haar aanzet, {{lat}}, {{lon}}. | Fern-Telemetrie bekommt, wenn du sie einschaltest, {{lat}}, {{lon}}. | Η τηλεμετρία από απόσταση, αν την ενεργοποιήσετε, λαμβάνει {{lat}}, {{lon}}. |
| save_failed | <b>Could not save the location on the gateway.</b> Your earlier location is unchanged. | <b>De locatie opslaan op de gateway lukte niet.</b> Je eerdere locatie is niet veranderd. | <b>Der Standort konnte im Gateway nicht gespeichert werden.</b> Dein bisheriger Standort ist unverändert. | <b>Δεν ήταν δυνατή η αποθήκευση της τοποθεσίας στην πύλη.</b> Η προηγούμενη τοποθεσία δεν άλλαξε. |
| retry | Try again | Probeer opnieuw | Erneut versuchen | Δοκιμή ξανά |
| confirm_title | Do not use a location? | Geen locatie gebruiken? | Keinen Standort verwenden? | Να μη χρησιμοποιηθεί τοποθεσία; |
| confirm_body | Without a location the control has no outdoor temperature from the weather lookup and cannot know where the sun is. Solar gain stays off, and the heating-curve self-tune counts no hours. You can set a location later in Settings, under SAT, Weather. | Zonder locatie heeft de regeling geen buitentemperatuur uit de weeropvraag en weet ze niet waar de zon staat. Zonnewinst blijft uit en de zelfafstelling van de stooklijn telt geen uren. Je kunt later een locatie instellen bij Instellingen, SAT, Weer. | Ohne Standort hat die Regelung keine Außentemperatur aus der Wetterabfrage und weiß nicht, wo die Sonne steht. Solargewinn bleibt aus, und die Selbstanpassung der Heizkurve zählt keine Stunden. Du kannst den Standort später unter Einstellungen, SAT, Wetter festlegen. | Χωρίς τοποθεσία ο έλεγχος δεν έχει εξωτερική θερμοκρασία από την αναζήτηση καιρού και δεν ξέρει πού βρίσκεται ο ήλιος. Το ηλιακό κέρδος μένει ανενεργό και η αυτόματη ρύθμιση της καμπύλης θέρμανσης δεν μετρά ώρες. Μπορείτε να ορίσετε τοποθεσία αργότερα στις Ρυθμίσεις, SAT, Καιρός. |
| go_back | Go back | Terug | Zurück | Πίσω |
| row_label | Location | Locatie | Standort | Τοποθεσία |
| row_not_set | Not set | Niet ingesteld | Nicht festgelegt | Δεν έχει οριστεί |
| row_not_used | Not used | Niet in gebruik | Nicht verwendet | Δεν χρησιμοποιείται |
| row_change / row_set | Change / Set location | Wijzigen / Locatie instellen | Ändern / Standort festlegen | Αλλαγή / Ορισμός τοποθεσίας |
| row_hint_set | Remote telemetry, when on, gets this rounded to 0.1 degree. | Telemetrie op afstand krijgt dit, als ze aan staat, afgerond op 0,1 graad. | Fern-Telemetrie bekommt das, wenn sie an ist, auf 0,1 Grad gerundet. | Η τηλεμετρία από απόσταση, όταν είναι ενεργή, το λαμβάνει στρογγυλεμένο στο 0,1 της μοίρας. |
| row_hint_unset | Heating-curve self-tune and sun position need it. | De zelfafstelling van de stooklijn en de zonnestand hebben dit nodig. | Die Selbstanpassung der Heizkurve und der Sonnenstand brauchen ihn. | Η αυτόματη ρύθμιση της καμπύλης θέρμανσης και η θέση του ήλιου το χρειάζονται. |
| row_hint_off | You chose not to use a location. | Je koos ervoor geen locatie te gebruiken. | Du hast dich gegen einen Standort entschieden. | Επιλέξατε να μη χρησιμοποιείται τοποθεσία. |
| sat_nohours | <b>No hours counted.</b> The self-tune needs your location to know where the sun is. | <b>Geen uren geteld.</b> De zelfafstelling heeft je locatie nodig om te weten waar de zon staat. | <b>Keine Stunden gezählt.</b> Die Selbstanpassung braucht den Standort, um den Sonnenstand zu kennen. | <b>Δεν μετρήθηκε καμία ώρα.</b> Η αυτόματη ρύθμιση χρειάζεται την τοποθεσία για να ξέρει πού βρίσκεται ο ήλιος. |
| sat_off | Self-tune is off because you chose not to use a location. | De zelfafstelling staat uit omdat je koos geen locatie te gebruiken. | Die Selbstanpassung ist aus, weil du keinen Standort verwenden wolltest. | Η αυτόματη ρύθμιση είναι ανενεργή επειδή επιλέξατε να μη χρησιμοποιείται τοποθεσία. |

Notes on wording: "outdoor temperature", "solar gain" and "heating-curve self-tune" follow the existing SAT strings; the translate sync checks them against `i18n/glossary.md`. The "what is sent" text names the LAN address of the page, as confirmed (open point 1).

## Open points for ADR-318 and the implementer

1. Origin header: CONFIRMED by the bench-tester (OTGW-field-data/bench-63/2026-12-03_task3227_geojs_origin/, relayed by the coordinator 21:16): the `Origin` header carries the unit LAN address even with `no-referrer`. The "What is sent" copy now says so (both services see the address of this page). ADR-262 carries the same wrong sentence and needs the same correction (architect).
2. A stored location and a user-clicked lookup. The ADR "Must" only allows the GeoJS call while 0,0. A user who wants to re-check from the internet address (moved house) then has only search or typing. I recommend that this stays so (simple, inside the contract). If Robert wants a "Look up again" button, the ADR needs an amendment.
3. No place name is stored, only coordinates (ADR decision 5, no reverse lookup). The Settings row therefore shows `52.09, 5.12`, not "Utrecht". Say this in the build notes so nobody adds a stored name.
4. The text about what is sent appears together with the request, not before it (the lookup starts when the dialog opens, ADR decision 3). The ADR already names the cost. The design shows it from the first paint and keeps "Search or type instead" visible while the lookup runs.
5. Opt-out key name (`ui_locationoptout` placeholder) and its POST whitelist belong to the implementer. Design needs only: boolean, gateway side, cleared by a saved location.
6. Terms of Open-Meteo and GeoJS are still open (ADR open questions). The credit line "Geocoding by Open-Meteo.com" is in the design either way.

## Test hints for TASK-3227 AC8 (design side)

Mock `fetch`: GeoJS ok, 429, timeout, blocked (TypeError), malformed JSON, `0,0` answer; Open-Meteo ok, empty `results`, 429. Assert per path: the dialog lands in search or type state, no POST of lat or lon happened, the stored values are unchanged. Assert request options (`credentials: 'omit'`, `referrerPolicy: 'no-referrer'`, `cache: 'no-store'`). Phone test at 320 and 375: no horizontal scroll, every button and result at least 44 px, primary button inside the first 700 px in state 2.

## Evidence and what is not verified

- Mockup rendered in headless Chrome at 320, 375 and 1100 px, light and dark (PNG sheets in `location-3227/`); iframe widths were used for the phone sheets because headless Chrome will not open a window narrower than 500 px.
- Read at origin/dev 220b5796e: wizard (`startOnboarding`, v2.js ~8700), settings rows (`satweatherlat`, v2.js 4683), SAT location hint (v2.js ~8470), ADR-318 and TASK-3227.
- Not verified: the real services (no request was made), the Greek and German copy by native readers, contrast with the real CSS (mockup uses the same token values), screen reader behaviour (written from the pattern, not heard), a real phone.
- The `sent` row (all four languages) was taken verbatim from otgw-webui's unpushed lane (worktree `wt-ba-3211`: `v2.js:143`, `i18n/{nl,de,el}.json`, key `loc.sent`) on 2026-12-04 00:2x. It must be re-checked against origin/dev when his TASK-3227 code lands.
