# OTGW v2 Web UI: terminology glossary (nl, de, el, it, es, pt, da)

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
  termostato, bomba de calor, ciclos cortos (short cycling), suelo radiante.
- Keep in English: firmware, gateway, setpoint, override, live, standby, log, PID, SAT,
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

## Remote telemetry card (TASK-3211)
- Register in this block: nl je-form, de Sie, el polite plural. The earlier "du" note for de does not apply to the card.
- nl keeps "Remote telemetry" and "Telemetry" as the English product term (also in toggle and badge_paused); de "Remote-Telemetrie"; el "Απομακρυσμένη τηλεμετρία".
- Toggle state words for the card use the form that agrees with the noun: el feminine Ενεργή / Ανενεργή (η τηλεμετρία), as the badges do.
- The consent dialog text (title, dlg_*) stays English in every pack until Robert approves translations (ADR-302 decision 9, ADR-309); a test keeps the dlg_* values equal to the English source.
- "maintainer" in the deletion hint: nl beheerder, de Projektbetreuer, el συντηρητής του έργου, it responsabile del progetto.
- it: the card uses the formal **Lei** (like de Sie); "Remote telemetry" = "Telemetria remota".
