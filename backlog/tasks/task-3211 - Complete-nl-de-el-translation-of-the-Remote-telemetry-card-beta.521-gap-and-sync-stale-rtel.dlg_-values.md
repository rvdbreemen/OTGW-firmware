---
id: TASK-3211
title: >-
  Complete nl/de/el translation of the Remote telemetry card (beta.521 gap) and
  sync stale rtel.dlg_* values
status: Done
assignee:
  - '@claude'
created_date: '2026-12-02T22:09:00Z'
updated_date: '2026-12-03T20:13:00Z'
labels:
  - webui
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1036000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Beta 521 shows the Remote telemetry card half Dutch. Card/UI rtel.* keys are still English in nl (39 of 51), de (36), el (36); the consent dialog stays English by ADR-302 decision 9 / ADR-309, but the English dlg_* copies in the nl/de/el packs are a stale draft that differs from consent text version 1 (must be byte-exact). Web UI only, no firmware logic. Ordered by Robert 2026-12-02.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 dlg_sync: the 5 stale rtel.dlg_* values in nl/de/el equal the current English text byte for byte, test red before and green after
- [x] #2 card_translated: every rtel.* card/UI key is translated in every shipped pack (nl, de, el), consent dialog stays English
- [x] #3 screenshots: card per language on synthetic data, 2 adversarial reviews and editor pass recorded
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Seed text for the Dutch manual section (from the abandoned adr3164 branch, commit 0228199a0, written 26-27 Nov from the final dialog text of consent version 1; check against the dialog text on dev and the English guide docs/guides/remote-telemetry.md before use, it may be out of date):

## Nederlands

### Remote telemetry (optioneel, standaard uit)

Remote telemetry stuurt een diagnostische opname van je gateway naar een server van de firmwaremaker, zodat problemen die alleen in echte huizen opduiken, gevonden kunnen worden. Het staat **uit tenzij je ja zegt**. Het heeft een print met PSRAM (extra geheugen) nodig; op een print zonder PSRAM wordt nooit iets verzonden, en de kaart in **Instellingen > Systeem** zegt dat ook.

**De vraag.** Na de eerste inrichting, en daarna één keer opnieuw na een nieuwe release als je het via Instellingen hebt uitgezet (niet als je in het venster Nee hebt geantwoord), vraagt de webinterface "Help improve the firmware? (optional)". Je kiest **Yes, help out** of **No, keep it off**. Beide knoppen zien er bewust hetzelfde uit. **Let op:** de Nederlandse, Duitse en Griekse webinterface toont dit venster nog in het Engels (ADR-302, besluit 9). Het venster legt uit wat er gebeurt; hieronder in het Nederlands, de Engelse tekst staat in het Engelse deel hierboven:

- **Waarom:** echte gegevens uit echte huizen laten problemen zien die we op een testbank niet kunnen nabootsen: ketels die anders reageren, ongebruikelijke opstellingen, zeldzame fouten. Dat maakt de SAT-regeling en elke nieuwe versie beter voor iedereen.
- **Wat er wordt verzonden:** de verwarmingsmetingen en het diagnostische log van de gateway: OpenTherm-berichten tussen thermostaat en ketel (temperaturen, ook de kamertemperatuur, setpoints, vlam aan of uit), de beslissingen van de SAT-regeling, foutregels en debugregels van de firmware, en gebeurtenissen van de gateway zoals wijzigingen van instellingen, MQTT- en REST-verkeer, commando's naar de ketel (ook die in de seriële netwerkpoort van de gateway zijn getypt), en weer- en sensorwaarden. Daaruit is te zien wanneer je verwarming draait, en dus ongeveer wanneer er iemand thuis is. Je instellingen gaan ook mee: getallen en aan/uit-waarden zoals ze zijn, tekstwaarden alleen als "set" of "empty". Heb je een locatie voor de weerfunctie ingevuld, dan gaat die mee, afgerond op ongeveer 11 km.
- **Verwijderd of afgeschermd:** wachtwoorden en tokens worden afgeschermd; je WiFi-naam, het MAC-adres en de hostnaam van de gateway, IP-adressen (IPv4 en IPv6), e-mailadressen, de serienummers van aangesloten sensoren en de MQTT-broker, gebruikersnaam, topic-prefix en NTP-servernaam worden uit de diagnostische tekst gehaald. Je gateway wordt herkend aan een ID dat niet naar het MAC-adres terug te voeren is. De gegevens zijn pseudoniem, niet anoniem: het ID, de afgeronde locatie en de tijden waarop je verwarming draait kunnen samen naar één huishouden wijzen.
- **Mogelijk nog aanwezig:** de diagnostische tekst wordt met patroonherkenning schoongemaakt, en dat is niet perfect. Een naam die de schoonmaak niet herkent, zoals een hostnaam met een ongewone uitgang of een MQTT-gebruikersnaam van een of twee letters, kan nog in een diagnostische regel staan.
- **Waar en hoe lang:** de gegevens staan op een server van de firmwaremaker (een NAS bij de maker thuis), niet bij een telemetriebedrijf. De verbinding is versleuteld en loopt via het netwerk van Cloudflare (een tunnel), dat haar doorgeeft en haar technisch onderweg kan inzien. Na 30 dagen worden de gegevens van de server verwijderd.
- **Jouw keuze:** het blijft uit tenzij je ja zegt. Je kunt het altijd uitzetten onder Instellingen > Systeem > Remote telemetry; het verzenden stopt direct. Gegevens die al zijn verzonden blijven op de server tot ze na 30 dagen worden verwijderd, of eerder als je om verwijdering vraagt: noem het gateway-ID dat onder Instellingen > Systeem > Remote telemetry staat, en de beheerder verwijdert het binnen 7 dagen. Hier Nee antwoorden is definitief: we vragen het niet opnieuw. Zet je het in Instellingen uit, dan vragen we het na een nieuwe release mogelijk nog één keer.

De 30 en 7 dagen zijn beloften van de serverkant; de firmware van de gateway dwingt ze niet af en kan niet laten zien dat er verwijderd is.

**Van gedachten veranderen.** Open **Instellingen > Systeem > Remote telemetry** (gemarkeerd "Experimental"). De kaart heeft: de schakelaar **Send remote telemetry**; **Status** (uit, aan, aan en verbinden, aan en verbonden, of aan met mislukte laatste upload); **Gateway ID** met een knop Copy (vóór de eerste keer aanzetten staat er dat het nog niet is toegekend); **Consent** met de datum van je Ja en de versie van de tekst; **What is sent**, die dezelfde tekst als het venster opent; en op een print zonder PSRAM de melding dat het niet beschikbaar is en dat er nooit iets wordt verzonden. Zolang het aan staat toont de kop een klein label "Telemetry online", "Telemetry paused" of "Telemetry offline".

**Als de tekst verandert.** De toestemming heeft een versie. Verandert een nieuwe release wat er wordt verzonden, dan opent het venster één keer opnieuw en wordt er niets verzonden onder het oude Ja tot je antwoordt (het veld `consent_ver` in de health-aanroep, zie de API-referentie).

**Je gegevens laten verwijderen.** Vraag het via een GitHub-issue of in het Discord-supportkanaal en noem het ID dat op de pagina staat. De beheerder verwijdert alle gegevens onder dat ID binnen 7 dagen. Verzonden gegevens worden ook na 30 dagen automatisch verwijderd.

**Instellen vanuit software.** Home Assistant of een script kan de opt-in lezen en zetten via de REST API; een Aan moet de versie van de toestemmingstekst meesturen. Zie de API-referentie (`remotetelemetry`, `consentVersion`). Een sleutel `remotetelemetry` in een met de hand bewerkte `settings.ini` wordt genegeerd: de schakelaar kan alleen in de webinterface of via die aanroep aan.

---

## Open points for the coordinator

1. **`settingsHelp.h:71`** (not touched, it is under `src/`): it reads "Off by default. On: the gateway sends OpenTherm messages, SAT decisions, firmware errors and settings (no passwords or tokens) to the firmware maker, encrypted via Cloudflare to the maker's NAS in the Netherlands. Deleted after 30 days. Needs a board with PSRAM." The dialog says "a NAS at the maker's home" and has more categories (room temperature, MQTT and REST traffic, commands to the boiler, weather and sensor readings, the location rounded to about 11 km). Proposed wording that matches the dialog, for otgw-poc-dev to apply: "Off by default. On: the gateway sends a diagnostic recording (OpenTherm messages, SAT decisions, firmware lines, gateway events, your settings without passwords or tokens) to a server of the firmware maker, encrypted via Cloudflare. Deleted after 30 days, or within 7 days when you ask. Needs a board with PSRAM. See the card under Settings > System for the full text."
2. **ADR-299 says the dialog is translated; ADR-302 decision 9 says the packs carry English.** The Dutch section follows what the UI really does (English dialog) and says so. Decide whether the nl and de packs get a translation before the release; the Dutch paragraphs above would then be the base.
3. **The sentence "again once after a new release if you switched it off under Settings"** is read from `dlg_choice` and `askNow()` (`RemoteTelemetryPolicy.h:261-268`); it is not benched.
4. **Server promises** (30 days, 7 days, who can see the data in transit) are not verifiable from the firmware; the manual says so in one line.
5. **No stable date, nothing about shop, stock or roadmap, no names**: checked.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed earlier on dev: 82219f8f8 (5 stale rtel.dlg_* values in nl/de/el equal the English consent text), becd01028 (26-27 card/UI keys per pack translated; two adversarial reviewers over nl/de/el, editor applied 9 findings, recorded in that commit message), ccb30d672 (badge_on/badge_off back to online/offline meaning), 0b783b6a6 (em dash sweep). Evidence now, 2026-12-03 on origin/dev c0e1c03b0: AC1+AC2 tests/webui/i18n-telemetry-consent-sync.test.mjs 10/10 green; same test against the nl/de/el packs from before 82219f8f8 (git checkout 82219f8f8^ -- i18n/*.json, restored after): 6 of 10 fail. rtel.* gap on dev: 51 keys per pack, none missing; the keys still equal to English are on purpose (consent dialog dlg_* and title by ADR-302 decision 9 / ADR-309, {{placeholders}} id_hint, consent_value_date, reason_http, product-name labels, Status in nl/de). AC3: docs/evidence/2026-12-03_webui-3211 (capture.mjs plus 16 PNG and summary.json): card in en/nl/de/el, connected at 1400 px, never-asked, connected and no-PSRAM at 375 px, synthetic health data, real v2.html/v2.js and the shipped packs; card scrollWidth and document width show 0 overflow in 16 of 16. Not verified: no native-speaker review of the nl/de/el wording (the two reviews were model reviewers), no real device or WebKit, the consent dialog itself stays English by decision.
<!-- SECTION:FINAL_SUMMARY:END -->
