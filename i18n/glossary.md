# OTGW v2 Web UI: terminology glossary (nl, de, el, it, es, pt, da, sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga)

Binding for the translators of `v2.html` / `v2.js`. One English term = one target term,
everywhere in the UI. If a string needs a term that is not here, pick the natural hobbyist word,
use it consistently, and list it in your hand-off notes so the other languages can align.

Audience: home-automation hobbyists, not heating engineers. Prefer the word a user knows from
their boiler display, thermostat app or Home Assistant over the textbook word.

Sources used: the English strings in `base/v2.html` and `base/v2.js`, and the Greek OTGW site
page `otgw-site/el/index.html` (Greek terms marked "site" are taken from that page, so the UI
matches it). The other choices are my judgement of common usage, not checked against a
corpus; the notes say where a choice is a judgement call.

---

## 1. Never translate (keep exactly as in English)

- Product and protocol names: OTGW, OTGW firmware, OpenTherm, OT, OT-Direct, SAT,
  Smart Autotune Thermostat, Home Assistant, MQTT, PIC, BLE, Bluetooth, Dallas, 1-Wire,
  DS18B20, Wi-Fi (exception: de writes "WLAN" in translated text), LittleFS, OTA, REST, API, JSON, CSV, PNG, NTP, Open-Meteo, OTmonitor,
  FSexplorer, Schelte Bron, PID, PWM, COP.
- OpenTherm MsgID names and numbers, protocol commands (`TT=`, `CS=`, `GW=`, `HW=`, `PR=`,
  `PS=1`, `KI`, `UI`, `CM`, `CR`, `RM`, `SR` ...) and the protocol roles **master / slave**.
  In "KI · Mark known ID" translate only the text after the dot; the code stays.
- Units: °C, bar, %, kW, l/min, min, s, h. Abbreviations like `ΔT` stay.
- Anything inside `{{...}}`, HTML tags and attributes, CSS classes, ids, JSON keys, URLs and
  paths (`/api/v2/debug`, `scripts/diag_decode.py`).
- Runtime text from the device (setting labels from JSON, status words, PIC/OT messages,
  error strings): it is not in the translation files.

---

## 2. Glossary

`(short)` = form for tight labels, buttons, chart legends, column heads.

### 2.1 Heating system

| # | English | Nederlands (nl) | Deutsch (de) | Ελληνικά (el) | Italiano (it) | Note |
|---|---|---|---|---|---|---|
| 1 | boiler | cv-ketel (short: ketel) | Heizkessel (short: Kessel) | λέβητας (site) | caldaia | DE: "Therme" is regional (gas wall boilers, AT); use Kessel. NL works for NL and BE. |
| 2 | central heating (CH) | centrale verwarming, cv | Heizung | κεντρική θέρμανση (short: θέρμανση) | riscaldamento (impianto di riscaldamento) | NL "cv" lowercase mid-sentence, "Cv" at sentence start. |
| 3 | heating (on/active) | verwarming / verwarmen | Heizen / Heizbetrieb | θέρμανση | riscaldamento | "Heating" as a mode = NL "verwarmen", DE "Heizbetrieb". |
| 4 | space heating | ruimteverwarming | Raumheizung | θέρμανση χώρου | riscaldamento ambiente | |
| 5 | hot water, DHW | warm tapwater (short: tapwater) | Warmwasser (short: WW) | ζεστό νερό χρήσης (site) (short: ΖΝΧ) | acqua calda sanitaria (short: ACS) | Translate the abbreviation DHW too; keep the command `HW=`. |
| 6 | DHW setpoint | tapwatertemperatuur | Warmwasser-Solltemperatur (short: WW-Soll) | θερμοκρασία ΖΝΧ | temperatura ACS | |
| 7 | flow temperature | aanvoertemperatuur (short: aanvoer) | Vorlauftemperatur (short: Vorlauf) | θερμοκρασία προσαγωγής (site) (short: προσαγωγή) | temperatura di mandata (short: mandata) | "FLOW →" diagram label = AANVOER / VORLAUF / ΠΡΟΣΑΓΩΓΗ. |
| 8 | return temperature | retourtemperatuur (short: retour) | Rücklauftemperatur (short: Rücklauf) | θερμοκρασία επιστροφής (site) (short: επιστροφή) | temperatura di ritorno (short: ritorno) | |
| 9 | ΔT (flow minus return) | ΔT | ΔT (Spreizung in prose) | ΔT | ΔT | |
| 10 | setpoint (generic) | setpoint | Sollwert | θερμοκρασία-στόχος (site) (short: στόχος) | setpoint | NL hobbyists say "setpoint"; "gewenste temperatuur" in plain sentences is fine. |
| 11 | room setpoint | gewenste kamertemperatuur (short: kamer-setpoint) | Raum-Solltemperatur (short: Raum-Soll) | θερμοκρασία-στόχος χώρου | temperatura ambiente desiderata (short: setpoint ambiente) | |
| 12 | control setpoint / boiler setpoint | gevraagde aanvoertemperatuur (short: ketel-setpoint) | Vorlauf-Sollwert (short: Kessel-Soll) | στόχος προσαγωγής | temperatura di mandata richiesta (short: setpoint caldaia) | This is the flow temperature asked of the boiler (`CS=`), not the room. |
| 13 | max flow setpoint | max. aanvoertemperatuur | max. Vorlauftemperatur | μέγ. θερμοκρασία προσαγωγής | temp. max di mandata | |
| 14 | target | doel | Ziel | στόχος | obiettivo | "target —" (no value) = "doel —". |
| 15 | room temperature | kamertemperatuur (short: kamer) | Raumtemperatur (short: Raum) | θερμοκρασία χώρου (site) (short: χώρος) | temperatura ambiente (short: ambiente) | |
| 16 | outside temperature | buitentemperatuur (short: buiten) | Außentemperatur (short: außen) | εξωτερική θερμοκρασία (short: εξωτ.) | temperatura esterna (short: esterna) | |
| 17 | modulation | modulatie | Modulation | διαμόρφωση (site) | modulazione | |
| 18 | relative modulation level | modulatiegraad | Modulationsgrad | βαθμός διαμόρφωσης | livello di modulazione | "Max relative modulation" = max. modulatiegraad / max. Modulationsgrad / μέγ. βαθμός διαμόρφωσης. |
| 19 | burner | brander | Brenner | καυστήρας (site) | bruciatore | |
| 20 | flame | vlam | Flamme | φλόγα (site) | fiamma | Status "flame on" = vlam aan / Flamme an / φλόγα αναμμένη. |
| 21 | burner cycle / cycle | branderstart, cyclus | Brennertakt, Takt | κύκλος καυστήρα (site), κύκλος | ciclo del bruciatore, ciclo | "Cycles this hour" = cycli dit uur / Takte in dieser Stunde / κύκλοι αυτή την ώρα. |
| 22 | short cycling / anti-cycling | pendelen / anti-pendel | Takten / Taktsperre | συχνές εκκινήσεις / προστασία από συχνές εκκινήσεις | cicli brevi / protezione anti-cicli brevi | |
| 23 | duty cycle | inschakelduur | Einschaltdauer | ποσοστό λειτουργίας | percentuale di funzionamento | |
| 24 | pump | pomp (cv-pomp) | Pumpe (Heizungspumpe) | κυκλοφορητής | circolatore | EL: heating trade word is κυκλοφορητής, not αντλία. |
| 25 | water pressure, pressure | waterdruk, druk | Wasserdruck, Druck | πίεση νερού (site), πίεση | pressione acqua, pressione | |
| 26 | fault | storing | Störung | σφάλμα (site) | anomalia | Fault code = storingscode / Störungscode / κωδικός σφάλματος. |
| 27 | thermostat | thermostaat | Thermostat | θερμοστάτης (site) | termostato | |
| 28 | heating curve | stooklijn | Heizkurve | καμπύλη θέρμανσης | curva climatica | |
| 29 | curve slope | helling (van de stooklijn) | Steilheit (der Heizkurve) | κλίση (καμπύλης) | pendenza (della curva) | |
| 30 | weather-compensated | weersafhankelijk | witterungsgeführt | με αντιστάθμιση εξωτερικής θερμοκρασίας | climatico, con compensazione climatica | |
| 31 | heat pump | warmtepomp | Wärmepumpe | αντλία θερμότητας (site) | pompa di calore | |
| 32 | cooling | koeling | Kühlung | ψύξη | raffrescamento | |
| 33 | defrost | ontdooien | Abtauen | απόψυξη | sbrinamento | |
| 34 | compressor | compressor | Verdichter | συμπιεστής | compressore | |
| 35 | appliance (type) | toestel(type) | Wärmeerzeuger (Typ) | τύπος συσκευής | tipo di generatore | "Gas boiler" = gasketel / Gaskessel / λέβητας αερίου. |
| 36 | emitters / radiators / underfloor | afgiftesysteem / radiatoren / vloerverwarming | Heizflächen / Heizkörper / Fußbodenheizung | τερματικές μονάδες / καλοριφέρ (σώματα) / ενδοδαπέδια θέρμανση | terminali / radiatori / pavimento radiante | |
| 37 | preheat | voorverwarmen | Vorheizen | προθέρμανση (site) | preriscaldamento | |
| 38 | frost protection | vorstbeveiliging | Frostschutz | αντιπαγετική προστασία | protezione antigelo | |
| 39 | presets: Comfort / Eco / Home / Away / Sleep | Comfort / Eco / Thuis / Afwezig / Slapen | Komfort / Eco / Zuhause / Abwesend / Schlafen | Άνεση / Eco / Σπίτι / Απουσία / Ύπνος | Comfort / Eco / Casa / Assente / Notte | Only if these appear as UI text, not as runtime values. |
| 40 | standby | stand-by | Standby | αναμονή | standby | |
| 41 | idle | in rust | Leerlauf | αδράνεια | inattivo | "Heating idle · pump running" = Verwarming in rust · pomp draait / Heizung im Leerlauf · Pumpe läuft / Θέρμανση σε αδράνεια · ο κυκλοφορητής λειτουργεί. |
| 42 | override (gateway override) | override (plural: overrides) | Übersteuerung | παράκαμψη | forzatura (plural: forzature) | A value the gateway imposes instead of the thermostat's. "Active overrides" = Actieve overrides / Aktive Übersteuerungen / Ενεργές παρακάμψεις. NL: not "overschrijving" (reads as a bank transfer, especially in BE). |
| 43 | control loop / controller | regellus / regelaar | Regelkreis / Regler | βρόχος ελέγχου / ελεγκτής | anello di regolazione / regolatore | "PID controller" = PID-regelaar / PID-Regler / ελεγκτής PID. |
| 44 | gain (PID gains) | versterking | Verstärkung | κέρδος | guadagno | |
| 45 | self-tune / autotune | zelf inregelen | Selbstoptimierung | αυτόματη ρύθμιση | autotaratura | |
| 46 | calibration (markers) | kalibratie(markeringen) | Kalibrierung (Markierungen) | βαθμονόμηση (σημάδια) | calibrazione (marcatori) | |

### 2.2 Gateway, connections, devices

| # | English | Nederlands (nl) | Deutsch (de) | Ελληνικά (el) | Italiano (it) | Note |
|---|---|---|---|---|---|---|
| 47 | gateway | gateway | Gateway | gateway (site, neuter: το gateway) | gateway (il gateway) | |
| 48 | device | apparaat | Gerät | συσκευή (site) | dispositivo | |
| 49 | sensor | sensor | Sensor (temperature: Fühler is fine in prose) | αισθητήρας (site) | sensore | "External sensors" = externe sensoren / externe Sensoren / εξωτερικοί αισθητήρες. |
| 50 | room sensor (BLE) | ruimtesensor | Raumsensor | αισθητήρας χώρου | sensore ambiente | |
| 51 | connected / disconnected | verbonden / niet verbonden | verbunden / getrennt | συνδεδεμένο / αποσυνδεδεμένο | connesso / disconnesso | |
| 52 | connection | verbinding | Verbindung | σύνδεση | connessione | |
| 53 | link up / link down | verbinding actief / verbinding weg | Verbindung steht / Verbindung unterbrochen | σύνδεση ενεργή / σύνδεση διακόπηκε | connessione attiva / connessione interrotta | |
| 54 | live | live | live | ζωντανά (site) | live | "WS ● live" stays as is (technical badge). |
| 55 | OT bus | OT-bus | OT-Bus | δίαυλος OT | bus OT | |
| 56 | message | bericht | Nachricht | μήνυμα (site) | messaggio | "msgIDs" and "MsgID" stay. |
| 57 | command | commando | Befehl | εντολή (site) | comando | |
| 58 | response | antwoord | Antwort | απάντηση | risposta | |
| 59 | supported / not supported | ondersteund / niet ondersteund | unterstützt / nicht unterstützt | υποστηρίζεται / δεν υποστηρίζεται | supportato / non supportato | "Boiler: not supported" = Ketel: niet ondersteund. |
| 60 | never seen / unknown | nooit gezien / onbekend | nie gesehen / unbekannt | δεν εμφανίστηκε ποτέ / άγνωστο | mai visto / sconosciuto | |
| 61 | status | status | Status | κατάσταση | stato | |
| 62 | health | toestand | Zustand | υγεία συστήματος | stato di salute | Judgement call: NL "gezondheid" reads oddly for a device. |
| 63 | degraded / operational | beperkt / werkt normaal | eingeschränkt / betriebsbereit | υποβαθμισμένο / σε λειτουργία | degradato / operativo | |
| 64 | network / router | netwerk / router | Netzwerk / Router | δίκτυο (site) / router | rete / router | AP mode stays "AP-modus" / "AP-Modus" / "λειτουργία AP". |
| 65 | scan / rescan | scannen / opnieuw scannen | suchen / erneut suchen | σάρωση / νέα σάρωση | scansione / nuova scansione | |
| 66 | weather / location | weer / locatie | Wetter / Standort | καιρός (site) / τοποθεσία | meteo / posizione | "Detect location" = Locatie bepalen / Standort ermitteln / Εντοπισμός τοποθεσίας. |
| 67 | simulation / bench simulation | simulatie / testopstelling-simulatie | Simulation / Prüfstand-Simulation | προσομοίωση / προσομοίωση πάγκου δοκιμών | simulazione / simulazione al banco | |
| 68 | diagnostics / diagnose | diagnose | Diagnose | διάγνωση | diagnostica | "Diagnostic recording" = diagnose-opname / Diagnoseaufzeichnung / καταγραφή διάγνωσης. |

### 2.3 App, files, actions

| # | English | Nederlands (nl) | Deutsch (de) | Ελληνικά (el) | Italiano (it) | Note |
|---|---|---|---|---|---|---|
| 69 | Home (nav) | Overzicht | Übersicht | Αρχική | Panoramica | Not "Start": that is the Start/Stop button. |
| 70 | Monitor (nav) | Monitor | Monitor | Παρακολούθηση | Monitor | |
| 71 | Settings | Instellingen | Einstellungen | Ρυθμίσεις (site) | Impostazioni | |
| 72 | Advanced | Geavanceerd | Erweitert | Για προχωρημένους (short: Προχωρημένα) | Avanzate | |
| 73 | System | Systeem | System | Σύστημα | Sistema | |
| 74 | firmware | firmware | Firmware | firmware (site) | firmware | "Update Firmware" = Firmware bijwerken / Firmware aktualisieren / Ενημέρωση firmware. |
| 75 | update (noun / verb) | update / bijwerken | Update / aktualisieren | ενημέρωση (site) | aggiornamento / aggiornare | "Check for updates" = Controleren op updates / Nach Updates suchen / Έλεγχος για ενημερώσεις. |
| 76 | flash (write firmware) | flashen | flashen | εγγραφή (flash) | flash / flashare | "Ready to flash" = Klaar om te flashen / Bereit zum Flashen / Έτοιμο για εγγραφή. |
| 77 | restart / reboot | herstarten | neu starten | επανεκκίνηση | riavviare | "ReBoot"/"REBOOT" buttons: Herstarten / Neustart / Επανεκκίνηση. |
| 78 | reset | resetten (Wi-Fi: Wi-Fi wissen) | zurücksetzen | επαναφορά | reimpostare | "Reset Wireless" = Wi-Fi resetten / WLAN zurücksetzen / Επαναφορά Wi-Fi. |
| 79 | setup wizard / run setup | installatiehulp / instellen starten | Einrichtungsassistent / Einrichtung starten | οδηγός ρύθμισης / εκτέλεση ρύθμισης | procedura guidata / avvia configurazione | "Run SAT setup" = SAT instellen / SAT einrichten / Ρύθμιση SAT. |
| 80 | upload | uploaden | hochladen | μεταφόρτωση | caricare | |
| 81 | download | downloaden | herunterladen | λήψη | scaricare | "⬇ Download" button: Downloaden / Herunterladen / Λήψη. |
| 82 | file / directory / file system | bestand / map / bestandssysteem | Datei / Ordner / Dateisystem | αρχείο / φάκελος / σύστημα αρχείων | file / cartella / file system | |
| 83 | log | log | Log | καταγραφή (site) | log | NL/DE hobbyists say "log"; "logboek" is too formal. |
| 84 | graph / chart | grafiek | Diagramm | γράφημα (site) | grafico | |
| 85 | statistics | statistieken | Statistik | στατιστικά (site) | statistiche | |
| 86 | capture / stream to file | opname / naar bestand schrijven | Aufzeichnung / in Datei schreiben | καταγραφή / εγγραφή σε αρχείο | registrazione / scrivi su file | |
| 87 | value / unit / name / description / direction / count | waarde / eenheid / naam / omschrijving / richting / aantal | Wert / Einheit / Name / Beschreibung / Richtung / Anzahl | τιμή / μονάδα / όνομα / περιγραφή / κατεύθυνση / πλήθος | valore / unità / nome / descrizione / direzione / conteggio | |
| 88 | timestamp / interval / last change | tijdstempel / interval / laatste wijziging | Zeitstempel / Intervall / letzte Änderung | χρονοσφραγίδα / διάστημα / τελευταία αλλαγή | timestamp / intervallo / ultima modifica | |
| 89 | enabled / disabled | ingeschakeld / uitgeschakeld | aktiviert / deaktiviert | ενεργό / ανενεργό | abilitato / disabilitato | Toggle state on its own: aan/uit, an/aus, ενεργό/ανενεργό. "SAT is off" = SAT staat uit / SAT ist aus / Το SAT είναι ανενεργό. |
| 90 | warning / error / failed | waarschuwing / fout / mislukt | Warnung / Fehler / fehlgeschlagen | προειδοποίηση / σφάλμα / απέτυχε | avviso / errore / non riuscito | "Save failed" = Opslaan mislukt / Speichern fehlgeschlagen / Η αποθήκευση απέτυχε. |
| 91 | unsaved changes | niet-opgeslagen wijzigingen | ungespeicherte Änderungen | μη αποθηκευμένες αλλαγές | modifiche non salvate | |
| 92 | Loading… / Checking… | Laden… / Controleren… | Wird geladen… / Wird geprüft… | Φόρτωση… / Έλεγχος… | Caricamento… / Verifica… | |

### 2.4 Buttons (fixed set)

| English | nl | de | el | it |
|---|---|---|---|---|
| Save / Save settings | Opslaan / Instellingen opslaan | Speichern / Einstellungen speichern | Αποθήκευση / Αποθήκευση ρυθμίσεων | Salva / Salva impostazioni |
| Apply | Toepassen | Übernehmen | Εφαρμογή | Applica |
| Cancel | Annuleren | Abbrechen | Ακύρωση | Annulla |
| Discard | Verwerpen | Verwerfen | Απόρριψη | Scarta |
| Close / Dismiss | Sluiten | Schließen | Κλείσιμο | Chiudi |
| Retry | Opnieuw | Erneut versuchen | Επανάληψη | Riprova |
| Delete | Verwijderen | Löschen | Διαγραφή | Elimina |
| Forget (BLE sensor) | Vergeten | Entfernen | Αφαίρεση | Rimuovi |
| Assign / Select | Toewijzen / Kiezen | Zuweisen / Auswählen | Ανάθεση / Επιλογή | Assegna / Seleziona |
| Ignore / Not now | Negeren / Niet nu | Ignorieren / Nicht jetzt | Παράβλεψη / Όχι τώρα | Ignora / Non ora |
| Send | Versturen | Senden | Αποστολή | Invia |
| Clear | Wissen | Leeren | Εκκαθάριση | Cancella |
| Start / Stop / Pause | Start / Stop / Pauze | Start / Stopp / Pause | Έναρξη / Διακοπή / Παύση | Avvia / Arresta / Pausa |
| Enable / Disable | Inschakelen / Uitschakelen | Aktivieren / Deaktivieren | Ενεργοποίηση / Απενεργοποίηση | Abilita / Disabilita |
| Back / Return | Terug | Zurück | Επιστροφή | Indietro |

---

## 3. Style per language

### Common to all languages

- **Placeholders**: copy `{{name}}` exactly; you may move it within the sentence. Never
  translate the name inside the braces.
- **Plurals**: nl, de and el all have only the CLDR forms `one` and `other`. Provide
  `key_one` and `key_other` whenever the English has them; no other plural keys. Italian
  also has the CLDR form `many` (large round numbers such as 1 000 000); give only `key_one`
  and `key_other`: `t()` falls back to `key_other` when `key_many` is absent (v2.js `t()`).
- **Length**: UI labels stay short. Aim for at most about 130 % of the English length on
  buttons, tabs, chart legends and diagram labels; use the `(short)` forms of the glossary
  and standard abbreviations (max., min., temp.). Sentences in help text may be longer.
- **Case**: sentence case, as the English. Where the English is ALL CAPS (diagram labels like
  SPACE HEATING, OUTSIDE), write the translation in caps too.
- **Decimal comma**: nl, de, el and it all write `1,5 bar`, `0,1 bar`, `21,5 °C`. Applies to numbers
  you write inside a translated string. Values the page formats at runtime are not yours to
  change. Keep the space and unit exactly as the English (`°C`, `l/min`).
- **Symbols and punctuation**: keep the icons and separators of the English (`⬇`, `▸`, `·`, `→`,
  `…`, `—`). Use the single character `…`, not three dots.
- **SAT**: always "SAT", never expanded except the product name "Smart Autotune Thermostat",
  which stays English. Grammatical gender: nl "de SAT-regeling" or just "SAT"; de "SAT" without
  article where possible, else "die SAT-Regelung"; el "το SAT" (neuter, like the site does with
  "το gateway").
- **Experimental/beta**: do not soften or strengthen warnings. A risk warning stays a risk
  warning ("Enable anyway (accept risk)").
- Do not translate what you cannot place: if a string's meaning is unclear, keep the English
  for that key and list it in your notes.

### Nederlands (nl)

- Register: informal **je/jouw**, never "u". Netherlands and Belgium both read it.
- Buttons and menu items: the **infinitive** ("Opslaan", "Toepassen", "Firmware bijwerken").
- Instructions in sentences: imperative with je-form ("Kies eerst een bestand.",
  "Druk op Opnieuw scannen.").
- Status texts: short, no subject where possible ("Instellingen opgeslagen",
  "Apparaat herstart…").
- Compounds: write together ("aanvoertemperatuur"); with a product name or abbreviation, use a
  hyphen ("SAT-instellingen", "OT-bus", "BLE-sensoren", "cv-ketel", "Wi-Fi-instellingen").
- Common hobbyist anglicisms are fine where the Dutch word is stiffer: setpoint, override, log,
  flashen, uploaden, downloaden, firmware, gateway, live.
- Quotes: "..." as in the English source.

### Deutsch (de)

- Register: **neutral, without "Sie" or "du"** wherever possible.
- Buttons and menu items: the **infinitive** ("Speichern", "Übernehmen", "Neu starten").
- Instructions: infinitive constructions ("Zuerst eine Datei auswählen.") or impersonal
  passive ("Die Einstellungen werden gespeichert."). If a sentence truly needs an address
  (rare, e.g. a warning to the user), use **"du"** in lowercase. Reason: hobbyist home-automation
  UIs lean informal (Home Assistant's German UI uses "du", to my knowledge; not re-checked
  for this glossary).
- Status texts: noun or participle style ("Einstellungen gespeichert", "Gerät startet neu…").
- Compounds: together or with a hyphen next to a product name or abbreviation
  ("SAT-Einstellungen", "OT-Bus", "BLE-Sensoren", "WLAN-Einstellungen").
- Wi-Fi: always **"WLAN"** in translated German text ("WLAN zurücksetzen", "WLAN-Einstellungen").
- German runs about 30 % longer: use `(short)` forms in labels (Vorlauf, Rücklauf, WW,
  max. Vorlauftemp.).
- Quotes: „…“.

### Ελληνικά (el)

- Register: **polite plural**, as on the OTGW site ("Κατεβάστε", "Εγκαταστήστε", "σας").
- Buttons and menu items: the **noun form** that Greek UIs use ("Αποθήκευση", "Εφαρμογή",
  "Ακύρωση", "Επανεκκίνηση"), not the imperative.
- Instructions in sentences: plural imperative ("Επιλέξτε πρώτα ένα αρχείο.",
  "Πατήστε Νέα σάρωση.").
- Status texts: short, impersonal ("Οι ρυθμίσεις αποθηκεύτηκαν", "Η συσκευή επανεκκινείται…").
- Keep the English words the site keeps: firmware, gateway, browser, log in technical lines,
  and all names in section 1. Give them neuter gender ("το firmware", "το gateway").
- **All caps**: Greek capitals drop the accent (tonos): write "ΠΡΟΣΑΓΩΓΗ", "ΕΠΙΣΤΡΟΦΗ",
  "ΕΞΩΤΕΡΙΚΑ", not "ΠΡΟΣΑΓΩΓΉ". Where the page uppercases via CSS, the browser only drops the
  tonos correctly when `lang="el"` is set on the page: flag this for the Apply step
  (setting `document.documentElement.lang` on a language switch).
- Final sigma `ς` at word end, also before a hyphen or slash.
- Greek question mark: plain ASCII `;` only. Greek quotes «…».
- Abbreviations: μέγ. (max), ελάχ. (min), θερμ. (temperature), ΖΝΧ (DHW).

### Italiano (it)

Added by TASK-3565 (2026-12-18): remote telemetry showed a unit in Italy. Machine translation,
not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: informal **tu**, as Italian home-automation UIs commonly do (judgement call, not
  checked against a corpus). Exception: the remote telemetry card, see below.
- Buttons and menu items: the **imperative 2nd person singular**, the Italian UI convention
  ("Salva", "Applica", "Riavvia", "Aggiorna firmware").
- Instructions: imperative tu ("Scegli prima un file.", "Premi Nuova scansione.").
- Status texts: past participle, no subject ("Impostazioni salvate", "Dispositivo in riavvio…").
- Heating terms follow the Italian boiler trade: caldaia, mandata, ritorno, ACS (acqua calda
  sanitaria), circolatore (not "pompa"), anomalia (fault, as on Italian boiler displays),
  curva climatica.
- Common hobbyist anglicisms stay: setpoint, firmware, gateway, log, live, standby, file.
- Nouns from section 1 keep their English form and take the masculine article ("il gateway",
  "il firmware", "il SAT").
- Quotes: "..." as in the English source.

### Español (es)

Added by TASK-3933 (2026-12-30): remote pack, machine translated (workflow
translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any
choice below.

- Register: informal **tú**, as Spanish home-automation UIs commonly do. Instructions with
  the tú imperative ("Elige primero un archivo.", "Pulsa Volver a escanear.").
- Buttons and menu items: the **infinitive**, the Spanish UI convention ("Guardar", "Aplicar",
  "Cancelar", "Reiniciar").
- Status texts: past participle, no subject ("Ajustes guardados", "Reiniciando dispositivo…").
- Heating terms: caldera, temperatura de impulsión (short: impulsión), temperatura de
  retorno (short: retorno), ACS (agua caliente sanitaria), bomba de circulación (short:
  bomba), avería (fault, as on Spanish boiler displays; "fault code" = código de avería),
  consigna (setpoint), curva climática (heating curve), temperatura ambiente (short:
  ambiente), temperatura exterior (short: exterior), quemador, llama, modulación,
  termostato, bomba de calor, ciclos cortos (short cycling), suelo radiante,
  anulación (override; plural anulaciones).
- Keep in English: firmware, gateway, setpoint, live, standby, log, PID, SAT,
  OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1.
- Decimal comma: `1,5 bar`, `21,5 °C`. Quotes: «…» or "…" — use "…" as in the English source.
- Caps (diagram labels): "IMPULSIÓN", "RETORNO", "EXTERIOR".

### Português (pt)

Added by TASK-3933 (2026-12-30): remote pack, machine translated (workflow
translate-webui-language), not reviewed by a native speaker yet. European Portuguese
(pt-PT) is the base; a reviewer may change any choice below.

- Register: informal **tu** (common in PT home-automation UIs). Instructions with the tu
  imperative ("Escolhe primeiro um ficheiro.", "Carrega em Procurar novamente.").
- Buttons and menu items: the **infinitive** ("Guardar", "Aplicar", "Cancelar", "Reiniciar").
- Status texts: past participle, no subject ("Definições guardadas", "A reiniciar o
  dispositivo…").
- Heating terms: caldeira, temperatura de ida / impulsão (short: ida), temperatura de
  retorno (short: retorno), AQS (águas quentes sanitárias), bomba circuladora (short:
  bomba), avaria (fault; "fault code" = código de avaria), valor de referência / consigna
  (setpoint), curva de aquecimento, temperatura ambiente (short: ambiente), temperatura
  exterior (short: exterior), queimador, chama, modulação, termóstato, bomba de calor,
  ciclos curtos (short cycling), pavimento radiante.
- Keep in English: firmware, gateway, setpoint, override, live, standby, log, PID, SAT,
  OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1.
- pt-PT vocabulary: ficheiro (not arquivo), definições (not configurações), ecrã (not tela),
  transferir/descarregar (download), carregar/atualizar (update).
- Decimal comma: `1,5 bar`, `21,5 °C`. Quotes: «…» — use "…" as in the English source.

### Dansk (da)

Added by TASK-3933 (2026-12-30): remote pack, machine translated (workflow
translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any
choice below.

- Register: informal **du**, as Danish home-automation UIs do. Instructions with the du
  imperative ("Vælg først en fil.", "Tryk på Scan igen.").
- Buttons and menu items: the **infinitive** ("Gem", "Anvend", "Annuller", "Genstart").
- Status texts: participle or short noun style ("Indstillinger gemt", "Enheden genstarter…").
- Heating terms: kedel, fremløb (flow temperature), returløb (return temperature), varmt
  brugsvand (short: brugsvand; DHW, keep the command `HW=`), pumpe (cirkulationspumpe),
  fejl (fault; "fault code" = fejlkode), sætpunkt (setpoint), varmekurve (heating curve),
  rumtemperatur (short: rum), udetemperatur (short: ude), brænder, flamme, modulation,
  termostat, varmepumpe, cyklusser / korte cyklusser (short cycling), gulvvarme.
- Keep in English: firmware, gateway, setpoint, override, live, standby, log, PID, SAT,
  OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1.
- Decimal comma: `1,5 bar`, `21,5 °C`. Quotes: »…« — use "…" as in the English source.
- Caps (diagram labels): "FREMLØB", "RETURLØB", "UDE".

### Swedish (sv)
Remote pack, machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: informal **du** (lowercase), never "Ni". Keep sentences short and direct, and drop "vänligen" ("Starta om enheten", not "Vänligen starta om enheten").
- Buttons and menu items: the **imperative**, as is usual in Swedish software ("Spara", "Avbryt", "Starta om", "Ladda ner", "Uppdatera"). Headings and tabs are nouns ("Inställningar", "Statistik").
- Status texts: short forms with a present participle or "…" for ongoing actions ("Ansluter…", "Sparar…"), and a past participle or adjective for results ("Sparat", "Ansluten", "Frånkopplad", "Misslyckades"). States: "På" / "Av", "Aktiv" / "Inaktiv". Make adjectives agree with the implied noun.
- Heating terms (equipment): boiler = **panna** ("värmepanna" where "panna" alone is unclear); central heating = **centralvärme** ("värme" in tight labels); hot water/DHW = **varmvatten**; burner = **brännare**; flame = **låga**; pump = **pump**; heat pump = **värmepump**; thermostat = **termostat**; water pressure = **vattentryck**; fault = **fel** ("felkod").
- Heating terms (temperatures and setpoints): setpoint = **börvärde**; DHW setpoint = **börvärde för varmvatten**; room setpoint = **rumsbörvärde**; control setpoint = **styrbörvärde**; flow temperature = **framledningstemperatur**; return temperature = **returtemperatur**; room temperature = **rumstemperatur**; outside temperature = **utetemperatur**.
- Heating terms (control): modulation = **modulering**; cycle = **cykel** ("brännarcykel"); short cycling = **täta start och stopp**; heating curve = **värmekurva**; weather-compensated = **väderkompenserad**; override = **åsidosättning** (verb "åsidosätta"); self-tune = **självinställning**.
- Keep in English: firmware, gateway, log (as part of a product or file name, otherwise "logg"), PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1.
- Compounds are written as one word ("varmvattentemperatur"). Use a hyphen after abbreviations and English names ("MQTT-inställningar", "Wi-Fi-nätverk", "PID-regulator").
- Decimal **comma** in running text ("21,5 °C"), with a space before units and "%" ("50 %"). Do not change decimal points in code, JSON, MQTT payloads or commands.
- Quotes: **”text”**, with the same mark at both ends.
- Capitals: sentence case everywhere ("Inställningar för varmvatten"). Diagram labels follow the source: where it uses all caps, write "PANNA", "TERMOSTAT", "VARMVATTEN" and keep Å, Ä and Ö. Keep labels short so they fit the boxes.

### Finnish (fi)

Added by TASK-3933 phase 2 (2026-12-30): remote pack, machine translated (workflow translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any choice below.

Remote pack, machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: informal **sinä**, usually carried by the verb ending without the pronoun ("Tarkista yhteys", "Haluatko jatkaa?"). Do not use the formal *te*. Avoid unnecessary possessive pronouns.
- Buttons and action menu items: the **second-person singular imperative** (Tallenna, Peruuta, Poista, Päivitä, Käynnistä uudelleen). Page names, tabs and headings are nouns (Asetukset, Tilastot, Laiteohjelmiston päivitys).
- Status texts: short and impersonal. Use the passive for ongoing actions and results ("Tallennetaan…", "Yhdistetään…", "Tallennettu") and plain states for conditions (Päällä, Pois, Yhdistetty, Ei yhteyttä, Ei tiedossa).
- Heating terms, system and water: boiler = **kattila**; central heating = **keskuslämmitys**; hot water/DHW = **käyttövesi** (lämmin käyttövesi where needed for clarity); DHW setpoint = **käyttöveden asetusarvo**; flow temperature = **menoveden lämpötila**; return temperature = **paluuveden lämpötila**; pump = **pumppu**; water pressure = **veden paine**; heat pump = **lämpöpumppu**.
- Heating terms, control: setpoint = **asetusarvo**; room setpoint = **huonelämpötilan asetusarvo**; control setpoint = **ohjausasetusarvo**; room temperature = **huonelämpötila**; outside temperature = **ulkolämpötila**; thermostat = **termostaatti**; heating curve = **lämmityskäyrä**; weather-compensated = **säänmukainen** (säänmukainen säätö); override = **ohitus** (verb *ohittaa*); self-tune = **itseviritys**.
- Heating terms, operation: modulation = **modulointi**; burner = **poltin**; flame = **liekki**; cycle = **käyntijakso**; short cycling = **pätkäkäynti**; fault = **vika** (fault code = vikakoodi; a software error is *virhe*).
- Keep in English: gateway (when part of the product name), OpenTherm, MQTT, BLE, Wi-Fi, PID, SAT and the names in section 1. Translate firmware (**laiteohjelmisto**), log (**loki**) and standby (**valmiustila**).
- Compounds and inflection: join abbreviations and foreign names to Finnish words with a hyphen (MQTT-välittäjä, Wi-Fi-verkko, OpenTherm-väylä, PID-säädin). Do not build sentences that require inflecting a placeholder; put a head noun before or after it ("Laitteen {name} yhteys katkesi").
- Numbers and quotes: decimal **comma** (21,5 °C; 1,4 bar), with a space before units and the percent sign (45 %). Use Finnish quotes **”näin”**, with the same mark at both ends. Do not change decimal points in code, topics, commands or configuration values.
- Capitals: sentence case for titles, buttons and labels. Diagram labels that are all caps in the source stay all caps, keeping Ä and Ö (KATTILA, MENOVESI, PALUUVESI, KÄYTTÖVESI, LIEKKI). Keep them short, as Finnish compounds can easily overflow.

### Czech (cs)

Added by TASK-3933 phase 2 (2026-12-30): remote pack, machine translated (workflow translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **vy** (vykání), written in lower case ("vaše zařízení", not "Vaše"). Prefer impersonal wording where it is shorter and natural, and avoid past-tense forms that force a gender on the user.
- Buttons and menu items: the **infinitive** (Uložit, Zrušit, Obnovit, Restartovat, Nahrát, Stáhnout). Instructions in running text use the formal imperative (Zadejte, Vyberte, Zkontrolujte).
- Status texts: short impersonal forms or adjectives (Načítání…, Ukládání…, Uloženo, Připojeno, Odpojeno, Zapnuto, Vypnuto, Neznámé). Adjectives agree with the noun they describe (hořák zapnutý, čerpadlo zapnuté).
- Heating terms (system): boiler = **kotel**; central heating = **ústřední topení**; hot water/DHW = **teplá voda** (abbreviated **TV**); burner = **hořák**; flame = **plamen**; pump = **čerpadlo**; heat pump = **tepelné čerpadlo**; thermostat = **termostat**; water pressure = **tlak vody**; fault = **porucha**.
- Heating terms (temperatures): flow temperature = **teplota topné vody**; return temperature = **teplota zpátečky**; room temperature = **teplota v místnosti**; outside temperature = **venkovní teplota**; setpoint (general) = **požadovaná hodnota** (**požadovaná teplota** for temperatures); room setpoint = **požadovaná teplota v místnosti**; control setpoint = **požadovaná teplota topné vody**; DHW setpoint = **požadovaná teplota TV**.
- Heating terms (control): modulation = **modulace**; cycle = **cyklus**; short cycling = **taktování**; heating curve = **topná křivka**; weather-compensated = **ekvitermní** (ekvitermní regulace); override = **přepsání** (verb **přepsat**); self-tune = **automatické ladění**.
- Keep in English: firmware, gateway, log, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Decline them only where it reads naturally (log, v logu); otherwise add a Czech noun and leave the name unchanged (přes protokol MQTT, síť Wi-Fi).
- Numbers and units: **decimal comma** (21,5 °C), a space between number and unit (45 %, 1,5 bar), and a space as the thousands separator (10 000). Do not change decimal points in code, MQTT payloads, commands or IP addresses.
- Quotes: Czech **„…“** in visible text; keep straight quotes in code and configuration values.
- Capitalisation: sentence case for headings, labels and buttons. Diagram labels that are all caps in English stay all caps, **with diacritics** (KOTEL, HOŘÁK, ČERPADLO, ZPÁTEČKA, TEPLÁ VODA).

### Slovak (sk)

Added by TASK-3933 phase 2 (2026-12-30): remote pack, machine translated (workflow translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any choice below.
Machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **vy** (vykanie), with lowercase "vy/váš". Use the plural imperative in instructions ("Skontrolujte pripojenie"). Prefer neutral or impersonal wording where it avoids gendered past-tense forms.
- Buttons and menu items: the **infinitive** ("Uložiť", "Zrušiť", "Obnoviť", "Reštartovať"). Headings and tabs are nouns ("Nastavenia", "Štatistiky").
- Status texts: short participles or nouns, agreeing in gender with the thing described ("Pripojené", "Odpojené", "Zapnuté", "Vypnuté"; "horák: zapnutý", "čerpadlo: zapnuté"). Ongoing actions use a verb or noun with an ellipsis ("Načítava sa…", "Ukladanie…").
- Heating terms (equipment): boiler = **kotol**; central heating = **ústredné kúrenie** (short: **ÚK**); hot water/DHW = **teplá voda** (short: **TÚV**); burner = **horák**; flame = **plameň**; pump = **čerpadlo**; heat pump = **tepelné čerpadlo**; thermostat = **termostat**; fault = **porucha**; water pressure = **tlak vody**.
- Heating terms (temperatures): setpoint = **požadovaná hodnota** (**požadovaná teplota** for temperatures); DHW setpoint = **požadovaná teplota TÚV**; room setpoint = **požadovaná izbová teplota**; control setpoint = **riadiaca požadovaná teplota**; flow temperature = **teplota výstupnej vody**; return temperature = **teplota spiatočky**; room temperature = **izbová teplota**; outside temperature = **vonkajšia teplota**.
- Heating terms (control): modulation = **modulácia**; cycle = **cyklus**; short cycling = **taktovanie** (of the boiler); heating curve = **vykurovacia krivka**; weather-compensated = **ekvitermický** ("ekvitermická regulácia"); override = **prepísanie** (verb: **prepísať**); self-tune = **samoladenie**.
- Keep in English: firmware, gateway, live, log, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Decline them only where it reads naturally; otherwise add a Slovak head noun ("protokol OpenTherm", "server MQTT").
- Numbers and quotes: **decimal comma** ("21,5 °C"), a space before units and % ("45 %"), and Slovak quotes **„…“**. Do not change decimal points in code, commands, payloads or configuration values.
- Capitals: **sentence case** for headings, buttons and labels ("Teplota spiatočky", not "Teplota Spiatočky"). Diagram labels that are all caps in English stay all caps **with diacritics** ("HORÁK", "ČERPADLO", "TÚV").
- Length: Slovak is often longer than English. In tight diagram labels and table columns, use the established short forms (**ÚK**, **TÚV**, "tepl.", "max.", "min.") and keep the full term in tooltips.

### Slovenian (sl)

Added by TASK-3933 phase 2 (2026-12-30): remote pack, machine translated (workflow translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any choice below.
Machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **vi** (vikanje), written in lower case in running text: "Preverite povezavo", "vaše nastavitve". Prefer impersonal wording where it is shorter, and avoid forms that assume the user's gender ("Ali ste prepričani, da …" → "Želite res …?").
- Buttons and menu items: the short **second-person singular imperative**, as usual in Slovenian software (Shrani, Prekliči, Izbriši, Osveži, Zapri). Full instructions to the user use the vi imperative (Izberite datoteko). Page and section titles are nouns (Nastavitve, Statistika).
- Status texts: a verbal noun with an ellipsis for actions in progress (Shranjevanje …, Nalaganje …), a neuter participle or short sentence for results (Shranjeno, Povezano, Shranjevanje ni uspelo). With counts from placeholders, allow for singular, dual and plural (1 cikel, 2 cikla, 3 cikli, 5 ciklov), or use a label form ("Število ciklov: {n}").
- Heating terms: boiler = **kotel**; central heating = **centralno ogrevanje** (short: CO); hot water / DHW = **sanitarna topla voda** (short: STV); DHW setpoint = **nastavljena temperatura STV**; flow temperature = **temperatura dviznega voda**; return temperature = **temperatura povratnega voda**; setpoint = **nastavljena vrednost** (for temperatures: nastavljena temperatura); room setpoint = **nastavljena temperatura prostora**; control setpoint = **krmilna nastavljena vrednost**; room temperature = **temperatura prostora**; outside temperature = **zunanja temperatura**.
- More heating terms: modulation = **modulacija**; burner = **gorilnik**; flame = **plamen**; cycle = **cikel**; pump = **črpalka**; water pressure = **tlak vode**; fault = **napaka**; thermostat = **termostat**; heating curve = **ogrevalna krivulja**; weather-compensated = **vremensko vodeno**; heat pump = **toplotna črpalka**; short cycling = **prepogosto vklapljanje**; override = **preglasitev** (verb: preglasiti); self-tune = **samodejna nastavitev parametrov**.
- Keep in English: firmware, gateway, log, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Where case endings would be awkward, leave the name unchanged and put a Slovenian noun before it (v protokolu OpenTherm, prek omrežja Wi-Fi, naprava gateway).
- Numbers and quotes: **decimal comma** (21,5), a space before units and the percent sign (21,5 °C, 45 %, 1,5 bar), and quotes **»…«**. Do not change decimal points in code, commands, payloads or configuration values.
- Diagram labels: **CAPITALS** where the English label is in capitals, keeping Č, Š and Ž (KOTEL, ČRPALKA, PLAMEN, DVIŽNI VOD, POVRATNI VOD). Elsewhere use sentence case, not English-style title case.

### Croatian (hr)
Remote pack, machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **vi**, written in lowercase mid-sentence, for instructions, help and confirmations ("Odaberite", "Provjerite postavke", "Jeste li sigurni?"). Prefer impersonal wording where it reads naturally.
- Buttons and menu items: the short **singular imperative** customary in Croatian software ("Spremi", "Odustani", "Zatvori", "Osvježi", "Preuzmi"). Headings and tab names use nouns ("Postavke", "Statistika").
- Status texts: short and impersonal ("Spremanje…", "Učitavanje…", "Spremljeno", "Povezano", "Nije povezano", "Spremanje nije uspjelo"). On/off states are "Uključeno" / "Isključeno". Match gender and number to the noun where it is known ("pumpa uključena", "plamen aktivan").
- Heating terms: boiler = **kotao**; central heating = **centralno grijanje**; hot water / DHW = **potrošna topla voda (PTV)**; DHW setpoint = **zadana temperatura PTV-a**; flow temperature = **temperatura polaza**; return temperature = **temperatura povrata**; setpoint = **zadana vrijednost** ("zadana temperatura" for a temperature); room setpoint = **zadana sobna temperatura**; control setpoint = **upravljačka zadana vrijednost**; room temperature = **sobna temperatura**; outside temperature = **vanjska temperatura**.
- Heating terms, continued: modulation = **modulacija**; burner = **plamenik**; flame = **plamen**; cycle = **ciklus**; pump = **pumpa**; water pressure = **tlak vode**; fault = **kvar** ("šifra kvara"; use "greška" for software errors); thermostat = **termostat**; heating curve = **krivulja grijanja**; weather-compensated = **vođen vanjskom temperaturom**; heat pump = **dizalica topline**; short cycling = **taktanje** (in help text "prečesto paljenje i gašenje"); override = **nadjačavanje** (verb "nadjačati"); self-tune = **samopodešavanje**.
- Keep in English: firmware, gateway, log, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Attach Croatian case endings to abbreviations with a hyphen ("PTV-a", "MQTT-u"), and avoid inflecting product names by adding a noun ("na uređaju OTGW").
- Plurals: where a count is shown, account for the three forms (1 ciklus, 2 ciklusa, 5 ciklusa; 1 greška, 2 greške, 5 grešaka). If a string allows only one form, use a label with a colon ("Broj ciklusa: 5").
- Decimal comma (21,5 °C) and a dot for thousands (1.250), with a space before units, including °C and %. Do not change decimal points in code, configuration values, MQTT payloads or commands.
- Quotes: „ovako”. Use the single ellipsis character (…).
- Capitals: sentence case for headings, buttons and labels, not English title case. Diagram labels that are all caps in the source stay all caps with their diacritics (KOTAO, PLAMENIK, POVRAT, GREŠKA). Keep diagram labels short, using "POLAZ", "POVRAT", "PTV" and "VANI" where space is tight.

### Hungarian (hu)
Remote pack, machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **magázás** (third-person imperative: *Válassza ki*, *Ellenőrizze a kapcsolatot*). Leave out the pronoun **Ön** where the sentence is clear without it, capitalise it when used, and never use *te*.
- Buttons and menu items: a **verbal noun** (*Mentés*, *Törlés*, *Frissítés*, *Újraindítás*, *Beállítások*), not an imperative. Use full-sentence imperatives only in instructions and confirmations.
- Status texts: short participles or nouns (*Csatlakoztatva*, *Nincs kapcsolat*, *Mentve*, *Frissítés folyamatban…*, *Be* / *Ki*, *Aktív* / *Inaktív*).
- Heating terms: boiler = **kazán**; central heating = **központi fűtés** (short: *fűtés*); hot water / DHW = **használati melegvíz (HMV)**; DHW setpoint = **HMV-alapjel**; flow temperature = **előremenő hőmérséklet**; return temperature = **visszatérő hőmérséklet**; setpoint = **alapjel**; room setpoint = **szobahőmérséklet-alapjel**; control setpoint = **vezérlési alapjel**; room temperature = **szobahőmérséklet**; outside temperature = **külső hőmérséklet**.
- More heating terms: modulation = **moduláció**; burner = **égő**; flame = **láng**; cycle = **ciklus** (*égőciklus*); pump = **szivattyú**; water pressure = **víznyomás**; fault = **hiba**; thermostat = **termosztát**; heating curve = **fűtési görbe**; weather-compensated = **időjáráskövető**; heat pump = **hőszivattyú**; short cycling = **taktolás**; override = **felülírás** (verb *felülírni*; label "Felülírva"); self-tune = **önhangolás**.
- Keep in English: firmware, gateway, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Translate log as **napló**. Attach Hungarian suffixes to acronyms with a hyphen (*MQTT-kapcsolat*, *PID-szabályozó*, *SAT-ot*).
- Placeholders: avoid attaching a suffix or a definite article (*a* / *az*) directly to a variable value, since both depend on how it is pronounced. Rephrase instead (*Fájl: {name}*).
- Numbers and units: **decimal comma** (*21,5 °C*), a space before units such as °C and bar, and no space before % (*45%*). Do not change the decimal point in code, payloads, commands or input values that require it.
- Quotes: **„…”**. Use sentence case in headings and labels, not English-style title case.
- Diagram labels: **ALL CAPS** where the English label is, keeping every accent (*KAZÁN*, *ELŐREMENŐ*, *VISSZATÉRŐ*, *SZIVATTYÚ*, *LÁNG*, *HMV*).

### Romanian (ro)
Remote pack, machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal, using the **second person plural** ("Selectați", "Verificați setările"). Write **dumneavoastră** only where the sentence needs a pronoun, and never use **tu**. Always use diacritics, with comma below (**ș, ț**), not cedilla.
- Buttons and menu items: the **action noun** (Salvare, Anulare, Ștergere, Repornire, Actualizare). Instructions in running text use the polite imperative ("Apăsați Salvare").
- Status texts: short participles or nouns (Conectat, Deconectat, Pornit, Oprit, Se încarcă…, Eroare). Agree in gender with the noun referred to (pompă **pornită**, arzător **pornit**).
- Heating plant: boiler = **centrală termică** (short: **centrală**; never "boiler", which in Romanian means a hot water tank), central heating = **încălzire centrală** (short: **încălzire**), hot water/DHW = **apă caldă menajeră** (short: **ACM**), burner = **arzător**, flame = **flacără**, pump = **pompă**, heat pump = **pompă de căldură**, thermostat = **termostat**.
- Temperatures and setpoints: flow temperature = **temperatură tur**, return temperature = **temperatură retur**, room temperature = **temperatura camerei**, outside temperature = **temperatură exterioară**, setpoint = **valoare setată** (for temperatures: **temperatură setată**), DHW setpoint = **temperatură setată ACM**, room setpoint = **temperatură setată în cameră**, control setpoint = **temperatură de comandă**.
- Operation and control: modulation = **modulare**, cycle = **ciclu**, short cycling = **cicluri scurte**, water pressure = **presiunea apei**, fault = **defecțiune** (**eroare** for codes and software errors), heating curve = **curbă de încălzire**, weather-compensated = **cu compensare climatică**, override = **suprascriere**, self-tune = **autoreglare**.
- Keep in English: firmware, gateway, live, standby, log, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Attach Romanian articles with a hyphen where needed (gateway-ul, log-ul).
- Numbers and quotes: **decimal comma** (21,5 °C) in translated prose, with a space before units. Quotes are **„…”**. Do not change decimal points in code, MQTT payloads, API values or input formats.
- Diagram labels: **sentence case** (Temperatură tur, Pompă de căldură), even where English uses Title Case. Keep all caps only where the source label is all caps, and keep the diacritics (CENTRALĂ, ÎNCĂLZIRE). If space is tight, use **Tur**, **Retur**, **Ext.** and **ACM**.

### Bulgarian (bg)
Remote pack, machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **Вие** with plural verb forms in instructions, help and confirmations („Изберете мрежа“, „Сигурни ли сте?“). Capitalise **Вие / Ваш** only when addressing the user directly. Avoid gendered participles that refer to the user.
- Buttons and menu items: buttons use the short **singular imperative**, the usual software convention: „Запази“, „Изтрий“, „Обнови“, „Рестартирай“ (Cancel is „Отказ“). Menu items, tabs and headings use **nouns**: „Настройки“, „Статистика“, „Актуализация“.
- Status texts: short and impersonal. Ongoing actions use a verbal noun with an ellipsis („Свързване…“, „Зареждане…“), results use a neuter participle („Записано“, „Свързано“), and on/off states are „Включено“ / „Изключено“. Where a participle describes a named item, agree in gender („Помпата е включена“).
- Heating terms (equipment): boiler = **котел**; central heating = **централно отопление** (short **ЦО**); hot water / DHW = **битова гореща вода** (short **БГВ**); burner = **горелка**; flame = **пламък**; pump = **помпа**; heat pump = **термопомпа**; thermostat = **термостат**.
- Heating terms (temperatures and setpoints): setpoint = **зададена стойност** (**зададена температура** for temperatures); DHW setpoint = **зададена температура на БГВ**; room setpoint = **зададена стайна температура**; control setpoint = **управляваща зададена температура**; flow temperature = **температура на подаване**; return temperature = **температура на връщане**; room temperature = **стайна температура**; outside temperature = **външна температура**.
- Heating terms (control and operation): modulation = **модулация**; cycle = **цикъл**; water pressure = **налягане на водата**; fault = **неизправност** (use **грешка** for software errors); heating curve = **отоплителна крива**; weather-compensated = **с компенсация по външна температура**; short cycling = **тактуване** (in help text, explain it once as „чести включвания и изключвания“); override = **заместване** (verb **замени**; label „Заместено“); self-tune = **самонастройка**.
- Keep in English: gateway (in the product name), PID, SAT, OpenTherm, OTGW, MQTT, BLE, Wi-Fi, Home Assistant and the names in section 1. Write firmware as **фърмуер**, log as **дневник**, and live as **на живо**. Do not transliterate acronyms into Cyrillic.
- Grammar with inserted terms: apply the full article to a masculine subject (**котелът**) and the short article otherwise (**на котела**). Do not attach Bulgarian articles directly to English acronyms; add a noun instead („MQTT връзката“).
- Numbers and punctuation: decimal **comma** (21,5 °C), a space before units, and Bulgarian quotes **„…“**. Do not change decimal points in code, MQTT payloads, IP addresses or version numbers.
- Diagram labels: **ALL CAPS** where the English source uses caps (КОТЕЛ, ГОРЕЛКА, ПОДАВАНЕ, ВРЪЩАНЕ, БГВ, ЦО). Elsewhere use sentence case, not English-style title case. Keep labels short, since Bulgarian text often runs longer than English.

### Estonian (et)

Added by TASK-3933 phase 2 (2026-12-30): remote pack, machine translated (workflow translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any choice below.
Machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **teie** (lowercase) in sentences addressed to the user. Leave out the pronoun where the verb form is enough ("Kontrollige ühendust").
- Buttons and menu items: the short **second person singular imperative**, as is usual in Estonian software ("Salvesta", "Loobu", "Kustuta", "Värskenda"). Headings and setting names are noun phrases ("Võrguseaded").
- Status texts: short and impersonal, for example "Salvestamine…", "Salvestatud", "Ühendatud", "Ühendus puudub", "Salvestamine nurjus". Use "sees" / "väljas" for on / off.
- Heating terms: boiler **katel**, central heating **keskküte**, hot water/DHW **soe tarbevesi** (short: STV), DHW setpoint **sooja tarbevee seadeväärtus**, flow temperature **pealevoolu temperatuur**, return temperature **tagasivoolu temperatuur**, setpoint **seadeväärtus**, room setpoint **toatemperatuuri seadeväärtus**, control setpoint **juhtseadeväärtus**, room temperature **toatemperatuur**, outside temperature **välistemperatuur**.
- More heating terms: modulation **modulatsioon**, burner **põleti**, flame **leek**, cycle **tsükkel**, pump **pump**, water pressure **veerõhk**, fault **rike** (software error: **viga**), thermostat **termostaat**, heating curve **küttekõver**, weather-compensated **välistemperatuuri järgi juhitav**, heat pump **soojuspump**, short cycling **lühikesed töötsüklid**, override **alistamine** (verb: alistada), self-tune **isehäälestus**.
- Keep in English: OpenTherm, OTGW, PID, SAT, MQTT, BLE, Wi-Fi, API and the names in section 1. Attach Estonian case endings to abbreviations with a hyphen where needed ("MQTT-ga").
- Translate general computing words: firmware **püsivara**, gateway **lüüs** (but keep the product name "OpenTherm Gateway"), log **logi**, standby **ooterežiim**, live **reaalajas**.
- Numbers and quotes: decimal **comma** (21,5 °C) in running text and **„…“** for quotes. Put a space before units and %, following the style of section 1 where it differs. Never localise numbers in code, configuration values or MQTT payloads.
- Capitals: sentence case everywhere, with no English-style title case. Diagram labels that are all caps in the source stay all caps, keeping the diacritics (PÕLETI, KÜTTEKÕVER).
- Length: Estonian compounds and case forms can be long. In narrow diagram labels and table headers, prefer established short forms (STV, "välistemp.") over dropping diacritics or inventing abbreviations.

### Latvian (lv)
Remote pack, machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **jūs**, written in lower case in running text. Prefer impersonal phrasing where it reads naturally ("Nepieciešama restartēšana"). Do not use **tu**.
- Buttons and menu items: the **infinitive** ("Saglabāt", "Atcelt", "Restartēt", "Lejupielādēt"). Instructions in help text use the polite imperative ("Ievadiet", "Izvēlieties").
- Status texts: short participles or nouns ("Savienots", "Atvienots", "Ieslēgts", "Izslēgts", "Saglabāts"). Actions in progress use "Notiek …" ("Notiek saglabāšana…"). Make participles agree with the noun they describe ("Liesma ieslēgta", "Sūknis ieslēgts").
- Heating terms, equipment: boiler = **apkures katls** (short: **katls**); central heating = **centrālā apkure**; hot water / DHW = **karstais ūdens**; burner = **deglis**; flame = **liesma**; pump = **sūknis**; heat pump = **siltumsūknis**; thermostat = **termostats**; fault = **kļūme**.
- Heating terms, temperatures and setpoints: setpoint = **iestatītā vērtība** (for temperatures: **iestatītā temperatūra**); DHW setpoint = **karstā ūdens iestatītā temperatūra**; room setpoint = **telpas iestatītā temperatūra**; control setpoint = **vadības iestatītā vērtība**; flow temperature = **turpgaitas temperatūra**; return temperature = **atgaitas temperatūra**; room temperature = **telpas temperatūra**; outside temperature = **āra temperatūra**.
- Heating terms, control: modulation = **modulācija**; cycle = **cikls**; short cycling = **bieža ieslēgšanās un izslēgšanās**; water pressure = **ūdens spiediens**; heating curve = **apkures līkne**; weather-compensated = **pēc āra temperatūras regulēts**; override = **aizstāšana** (verb: **aizstāt**); self-tune = **automātiska pieregulēšana**.
- Keep in English: gateway, firmware, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Attach Latvian words around them instead of adding endings to them ("MQTT savienojums", "gateway iestatījumi").
- Decimal comma ("21,5 °C"), a space as the thousands separator, and a space between number and unit ("45 %", "1,5 bar"). Do not localise decimals in code, JSON, MQTT payloads or commands.
- Quotes: **„…”**. Keep straight quotes in code and in literal values the user must type.
- Capitalisation: sentence case for headings, buttons and labels. Diagram labels that are all caps in English stay all caps, with diacritics kept (KATLS, DEGLIS, SŪKNIS, ĀRA TEMPERATŪRA).

### Lithuanian (lt)
Remote pack, machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: formal **jūs**, written in lower case. Prefer impersonal phrasing where it reads naturally ("Nepavyko įrašyti" rather than "Jums nepavyko įrašyti"). In instructions, use the polite plural imperative ("Patikrinkite ryšį", "Palaukite").
- Buttons and menu items: the **infinitive** (Įrašyti, Atšaukti, Ištrinti, Atnaujinti, Paleisti iš naujo, Uždaryti). Page titles and section headings are noun phrases (Nustatymai, Statistika).
- Status texts: short neuter participles for states (Prijungta, Atjungta, Įjungta, Išjungta, Įrašyta). Use "-ama / -iama" for actions in progress (Įkeliama…, Jungiamasi…, Atnaujinama…). Make labels after numbers or placeholders work with all Lithuanian plural forms (1 ciklas, 2 ciklai, 10 ciklų), for example "Ciklų skaičius: {n}".
- Heating terms (1): boiler = katilas; central heating = centrinis šildymas; hot water / DHW = karštas vanduo; DHW setpoint = nustatytoji karšto vandens temperatūra; flow temperature = tiekiamo srauto temperatūra; return temperature = grįžtamo srauto temperatūra; setpoint = nustatytoji vertė; room setpoint = nustatytoji patalpos temperatūra; control setpoint = valdymo nustatytoji vertė; room temperature = patalpos temperatūra; outside temperature = lauko temperatūra.
- Heating terms (2): modulation = moduliacija; burner = degiklis; flame = liepsna; cycle = ciklas; pump = siurblys; water pressure = vandens slėgis; fault = gedimas; thermostat = termostatas; heating curve = šildymo kreivė; weather-compensated = reguliuojamas pagal lauko temperatūrą; heat pump = šilumos siurblys; short cycling = dažnas įsijungimas ir išsijungimas; override (noun / verb) = pakeitimas / pakeisti; self-tune = automatinis derinimas.
- Software terms: firmware = mikroprograma; gateway = šliuzas; log = žurnalas; standby = budėjimo veiksena; live = tiesiogiai.
- Keep in English: OpenTherm, PID, SAT, MQTT, BLE, Wi-Fi and the names in section 1. Do not add Lithuanian endings to them; where a case is needed, put a Lithuanian noun next to the name ("MQTT serveris", "Wi-Fi tinklas").
- Numbers and punctuation: decimal **comma** (21,5 °C), with a space before °C and %. Use Lithuanian quotes „…“. Do not change decimal points in code, MQTT payloads, API values or input formats that require them.
- Capitals: sentence case for titles, buttons and labels ("Karštas vanduo", not "Karštas Vanduo"). Diagram labels that are all caps in English stay all caps, with every diacritic kept (KATILAS, DEGIKLIS, ŠILDYMAS, GRĮŽTAMAS SRAUTAS).
- Length: Lithuanian is often longer than English. In narrow tiles and diagrams, shorten by dropping a word that the context already makes clear (Tiekimas, Grįžtamas, Patalpa, Laukas), not by inventing abbreviations.

### Maltese (mt)

Added by TASK-3933 phase 2 (2026-12-30): remote pack, machine translated (workflow translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any choice below.
Machine translated, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: address the user directly in the **second person singular** (**int / inti**; "your settings" → "is-settings tiegħek"). Keep it plain and neutral, and do not use plural **intom** as a polite form.
- Buttons and menu items: the **singular imperative**: Issejvja, Ikkanċella, Agħlaq, Iftaħ, Ħassar, Fittex, Niżżel, Tella'.
- Status texts: ongoing actions take **Qed** + imperfect (Qed jitgħabba…, Qed jitqabbad…). States take a participle or adjective (Imqabbad, Skonnettjat, Mixgħul, Mitfi), agreeing in gender and number with the noun (il-pompa mixgħula).
- Heating equipment: boiler = **bojler**; central heating = **tisħin ċentrali**; burner = **berner**; flame = **fjamma**; pump = **pompa**; heat pump = **pompa tas-sħana**; thermostat = **termostat**; fault = **ħsara**; water pressure = **pressjoni tal-ilma**.
- Hot water and temperatures: hot water = **ilma sħun**; DHW = **ilma sħun domestiku** (**DHW** in tight labels); flow temperature = **temperatura tal-provvista**; return temperature = **temperatura tar-ritorn**; room temperature = **temperatura tal-kamra**; outside temperature = **temperatura ta' barra**.
- Control terms: setpoint = **setpoint**; DHW setpoint = **setpoint tal-ilma sħun**; room setpoint = **setpoint tal-kamra**; control setpoint = **setpoint tal-kontroll**; modulation = **modulazzjoni**; cycle = **ċiklu**; short cycling = **ċikli qosra**.
- Regulation: heating curve = **kurva tat-tisħin**; weather-compensated = **ikkumpensat skont it-temp**; override = **override**; self-tune = **aġġustament awtomatiku**.
- Keep in English: firmware, gateway, setpoint, override, live, standby, log, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Attach the Maltese article with a hyphen (il-firmware, il-gateway, il-log, is-setpoint).
- Numbers and quotes: decimal **point** (21.5 °C), with a space before the unit; double quotes **“…”**.
- Spelling: always write **ċ, ġ, għ, ħ, ż** in full, and assimilate the article before "sun letters" (it-temperatura, is-sħana, iċ-ċiklu, ir-ritorn).
- Capitals: sentence case in the UI. Diagram labels that are all caps in English stay all caps, keeping the Maltese letters and hyphens (BOJLER, FJAMMA, PROVVISTA, RITORN, ILMA SĦUN, ĊIKLU).

### Irish (ga)

Added by TASK-3933 phase 2 (2026-12-30): remote pack, machine translated (workflow translate-webui-language), not reviewed by a native speaker yet; a reviewer may change any choice below.
Machine drafted, not reviewed by a native speaker yet; a reviewer may change any choice below.

- Register: Irish has no formal/informal split, so address the user as **tú** (**sibh** is plural only). Keep the tone plain and direct, and follow the Caighdeán Oifigiúil.
- Buttons and menu items: the **second person singular imperative**: Sábháil, Cealaigh, Scrios, Oscail, Dún, Nuashonraigh, Atosaigh, Íoslódáil.
- Status texts: **ag** + verbal noun for ongoing actions (Ag nascadh…, Ag lódáil…, Ag sábháil…), the verbal adjective for states (Nasctha, Dícheangailte, Sábháilte), and Ar siúl / As for on/off. "Sábháilte" also means "safe", so write "Socruithe sábháilte agat" or "Sábháladh na socruithe" where it could be misread.
- Heating terms (system): boiler = **coire**; central heating = **téamh lárnach**; hot water = **uisce te**; DHW = **uisce te tí**; burner = **dóire**; flame = **lasair**; pump = **caidéal**; heat pump = **teaschaidéal**; thermostat = **teirmeastat**; water pressure = **brú uisce**; fault = **locht**.
- Heating terms (temperatures and setpoints): setpoint = **socphointe**; DHW setpoint = **socphointe an uisce the**; room setpoint = **socphointe an tseomra**; control setpoint = **socphointe rialaithe**; flow temperature = **teocht an tsreafa**; return temperature = **teocht an uisce fillte**; room temperature = **teocht an tseomra**; outside temperature = **teocht lasmuigh**.
- Heating terms (control): modulation = **modhnú**; cycle = **timthriall**; short cycling = **gearrthimthriallú**; heating curve = **cuar téimh**; weather-compensated = **cúitithe de réir na haimsire**; override = **sárú** (verb: sáraigh); self-tune = **féinchoigeartú**.
- Keep in English: firmware, gateway, live, standby, log, PID, SAT, OpenTherm, MQTT, BLE, Wi-Fi and the names in section 1. Avoid attaching initial mutations to these words; rephrase with a generic noun instead (for example "an córas SAT", "an prótacal MQTT").
- Placeholders: never let a mutation or inflection depend on an inserted value. Put the value after a colon where needed ("Locht: {0}"). With numbers, check the noun form and mutation, and prefer "Timthriallta: {0}" over a counted phrase.
- Decimal point (21.5 °C), with a space before the unit. Use curly double quotes: “…”.
- Capitals: sentence case for headings, buttons and labels. Diagram labels that are in caps in English stay in caps (COIRE, DÓIRE, CAIDÉAL), keeping a prefixed mutation letter in lowercase (an tSEOMRA, an gCOIRE) and all fadas (BRÚ UISCE).

## Remote telemetry card (TASK-3211)
- Register in this block: nl je-form, de Sie, el polite plural. The earlier "du" note for de does not apply to the card.
- nl keeps "Remote telemetry" and "Telemetry" as the English product term (also in toggle and badge_paused); de "Remote-Telemetrie"; el "Απομακρυσμένη τηλεμετρία".
- Toggle state words for the card use the form that agrees with the noun: el feminine Ενεργή / Ανενεργή (η τηλεμετρία), as the badges do.
- The consent dialog text (title, dlg_*) stays English in every pack until Robert approves translations (ADR-302 decision 9, ADR-309); a test keeps the dlg_* values equal to the English source. The short help text settings.help.remotetelemetry is translated: Robert approved that on 2026-12-30 (Q27 = B, TASK-3985). Write clearly that only "filled in or empty" is sent for texts, never "sent if filled in".
- "maintainer" in the deletion hint: nl beheerder, de Projektbetreuer, el συντηρητής του έργου, it responsabile del progetto.
- it: the card uses the formal **Lei** (like de Sie); "Remote telemetry" = "Telemetria remota".
