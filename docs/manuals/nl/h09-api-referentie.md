## Hoofdstuk 9: API-referentie

Dit hoofdstuk beschrijft alle externe interfaces van de OTGW-firmware: de REST API v2, de WebSocket-interface, de MQTT-interface en het Telnet-debugprotocol.

Dit hoofdstuk is een gebruikersgericht overzicht. Voor de volledige, machine-leesbare specificatie (request/response schemas, statuscodes, voorbeelden) raadpleeg de OpenAPI 3.1-documenten in de repository:

- `docs/api/openapi.yaml`: volledige REST API-specificatie, gezaghebbende bron
- `docs/api/MQTT.md`: volledige MQTT-topicreferentie met payload-voorbeelden
- `docs/api/WEBSOCKET_FLOW.md`: WebSocket-verbindingslevenscyclus en berichtformaat

Wanneer dit hoofdstuk en de OpenAPI-specificatie elkaar tegenspreken, wint OpenAPI. Meld het als issue zodat dit hoofdstuk kan worden gecorrigeerd.

---

### 9.1 REST API -- Overzicht

#### Basis-URL

```
http://<hostname>/api/v2/
```

Vervang `<hostname>` door het IP-adres of de mDNS-naam van het apparaat (standaard: `OTGW2.local`).

#### Versioning

Er zijn drie gereserveerde prefixen; slechts een is actief:

| Versie | Pad | Status |
|--------|-----|--------|
| v0 | `/api/v0/` | Legacy, verwijderd. Retourneert HTTP 410 Gone. |
| v1 | `/api/v1/` | Standaard (verwijderd in 2.x). Retourneert HTTP 410 Gone. |
| v2 | `/api/v2/` | Huidig, aanbevolen. Alle nieuwe integraties gebruiken deze prefix. |

#### Route-dispatch (ADR-050)

Intern worden `/api/v2/`-verzoeken afgehandeld door een statische routetabel `kV2Routes[]` in `src/OTGW-firmware/restAPI.ino`. Elk top-level resourcepadsegment wijst naar een handlerfunctie:

`health`, `settings`, `sensors`, `device`, `flash`, `pic`, `otdirect` (alleen in OT-Direct-modus), `firmware`, `filesystem`, `simulate`, `otgw`, `webhook`, `sat`, `discovery`, `debug`, `network`.

Een nieuw eindpunt toevoegen kost twee regels: registreer een handler en voeg een regel toe aan `kV2Routes[]`. Zo blijft de API stabiel over builds heen: het dispatch-oppervlak is klein, expliciet en herleesbaar.

CORS-preflight `OPTIONS`-verzoeken op elk `/api/v2/...`-pad worden centraal afgehandeld en retourneren HTTP 204 met de noodzakelijke CORS-headers voor browserclients.

#### Berichtformaat

Alle verzoeken en antwoorden gebruiken `application/json`. Aanvraagtekst bij POST/PUT mag zowel JSON als een enkelvoudige waarde als platte tekst zijn (afhankelijk van het eindpunt).

#### Foutformaat

Alle fouten worden gegenereerd door de helperfunctie `sendApiError(httpCode, F("message"))` en gebruiken dezelfde JSON-envelope:

```json
{
  "error": {
    "status": 400,
    "message": "Omschrijving van de fout"
  }
}
```

Veelvoorkomende foutcodes:

| Code | Betekenis |
|------|-----------|
| 400 | Bad Request: ongeldige JSON of ontbrekend veld |
| 401 | Unauthorized: authenticatie vereist |
| 403 | Forbidden: CSRF-controle mislukt |
| 404 | Not Found: onbekend eindpunt of bron |
| 405 | Method Not Allowed |
| 409 | Conflict: actie geweigerd vanwege toestand (verificatie al actief, markerquotum bereikt, SAT-simulatie terwijl een ketel antwoordt, BLE op een bord zonder PSRAM) |
| 410 | Gone: verouderde API-versie (v0, v1) |
| 413 | Request Entity Too Large: commando te lang |
| 414 | URI Too Long: URI overschrijdt de 50-byte parserbuffer |
| 429 | Too Many Requests: cooldown actief (bijv. `/api/v2/discovery/republish`) |
| 500 | Internal Server Error: weinig geheugen (< 4 KB), bestandssysteemfout |
| 503 | Service Unavailable: MQTT niet verbonden, geen OT-interface, PIC-flash bezig, of tijdelijke belasting (te veel gelijktijdige verzoeken, weinig geheugen) |

Een 503 door tijdelijke belasting bevat `Retry-After: 1`. Een 503 voor ontbrekende hardware, een verbroken MQTT-verbinding of een lopende PIC-flash heeft die header niet. Is het grootste vrije geheugenblok kleiner dan 4096 bytes, dan kan de gateway dat antwoord niet eens meer opbouwen: hij sluit de verbinding zonder enig antwoord, zodat de client een verbroken verbinding ziet in plaats van een 503. Behandel zo'n verbreking als een 503 en probeer het na een korte pauze opnieuw. De v2-webinterface doet dat voor zijn API-aanroepen: maximaal 3 pogingen, 400 ms en daarna 800 ms uit elkaar.

#### Authenticatie

Alle POST- en PUT-verzoeken vereisen HTTP Basic Auth wanneer een HTTP-wachtwoord is ingesteld (ADR-056). De gebruikersnaam is de apparaathostname (standaard `OTGW`). Authenticatie wordt centraal gecontroleerd voordat een mutatiehandler wordt uitgevoerd.

GET-verzoeken vereisen authenticatie alleen voor gevoelige gegevens (`/api/v2/settings`, `/api/v2/sat/*`, `/api/v2/debug`, PIC-instellingen). CORS `OPTIONS`-verzoeken worden altijd toegestaan (RFC 7231). Dezelfde-oorsprong-validatie via `Origin`/`Referer`-headers beschermt tegen CSRF-aanvallen (ADR-054). Beide controles, HTTP Basic Auth en CSRF, moeten slagen voordat een mutatie wordt uitgevoerd.

---

### 9.2 REST API -- Eindpunten

De onderstaande secties beschrijven de meest gebruikte eindpunten met gebruiksaanwijzingen en voorbeelden. Dit is geen uitputtende lijst. Voor de complete set eindpunten, inclusief elk veld, elke enum-waarde en elke foutvorm, zie `docs/api/openapi.yaml`. Dit bestand kan worden weergegeven als interactieve documentatie met Swagger UI, Redoc of elk ander OpenAPI-compatibel hulpmiddel.

#### GET /api/v2/health

Systeemgezondheid opvragen. Geen authenticatie vereist.

**Geen bestandssysteemtoegang:** de aanroep meldt alleen wat de firmware al weet; er wordt niets op LittleFS gelezen of geschreven (TASK-2020 verwijderde de oude `/.health`-schrijftest). Poll met een interval van 30-60 seconden.

**Antwoord:**
```json
{
  "health": {
    "status": "UP",
    "uptime": "2d 3h 45m",
    "heap": 25600,
    "networkmode": "wifi",
    "wifirssi": -65,
    "mqttconnected": "true",
    "otgwconnected": "true",
    "picavailable": "true",
    "littlefsMounted": "true"
  }
}
```

| Veld | Type | Beschrijving |
|------|------|-------------|
| `status` | string | `"UP"`, of `"DEGRADED"` als LittleFS niet gemount is of het laatste bestand dat de file-writer-taak schreef niet terug te lezen was zoals geschreven |
| `uptime` | string | Uptime in leesbaar formaat |
| `heap` | int | Vrij heap-geheugen in bytes |
| `networkmode` | string | `"wifi"`, `"ethernet"` of `"ap"` |
| `wifirssi` | int | WiFi-signaalsterkte in dBm (0 in AP- of Ethernet-modus) |
| `mqttconnected` | string | MQTT-verbinding actief |
| `otgwconnected` | string | PIC of OTDirect actief |
| `picavailable` | string | PIC aanwezig en reagerend |
| `simulation_active` | boolean | Simulatiemodus (afspelen van OT-frames) staat aan |
| `simulation_source` | string | `file` (`/otgw_simulation.log`) of `builtin`: wat de volgende afspeelronde leest |
| `littlefsMounted` | string | LittleFS is gemount (leescontrole ongeveer elke 60 s) |

**Object `remote_telemetry`** (alleen in builds met remote telemetry; `sendHealth()` in `restAPI.ino`, velden uit `RemoteTelemetryHealth` in `RemoteTelemetry.h:43-61`). Het zit in deze poll omdat deze poll nog antwoordt als telnet en `device/info` dat niet doen. Alle tellers tellen sinds de start.

| Veld | Type | Beschrijving |
|------|------|--------------|
| `enabled` | boolean | De upload is ingesteld en gestart |
| `state` | string | `off`, `connecting`, `connected` of `error` (afgeleid van `enabled` en `svc`) |
| `svc` | integer | Uploaddienst: 0 proef, 1 up, 2 wachten na fout, 3 telemetrie-ID al in gebruik, 4 uit |
| `capturing` | boolean | De recorder legt nu vast (false = gepauzeerd) |
| `optin` | integer | De keuze op het apparaat: 0 uit, 1 aan, 2 nog nooit gevraagd |
| `ask` | boolean | De webinterface moet het toestemmingsvenster tonen |
| `consent_ver` | integer | Versie van de toestemmingstekst waarmee de gebruiker akkoord ging, 0 = nooit |
| `consent_at` | integer | Unix-seconden van dat Ja, 0 = onbekend |
| `psram` | boolean | De print heeft PSRAM; zonder wordt er geen opname verzonden |
| `id` | string | Het telemetrie-ID zoals de webinterface het toont (hooguit 15 tekens) |
| `connects`, `connect_fails`, `heap_skips` | integer | Gemaakte verbindingen, mislukte verbindingen, pogingen overgeslagen door te weinig vrije heap |
| `sent`, `failed`, `last_status` | integer | Geaccepteerde uploads, mislukte uploads, laatste HTTP-status van een upload |
| `conn_heap`, `conn_block`, `conn_psram` | integer | Vrije heap, grootste vrije blok en vrije PSRAM in bytes direct na de laatste geslaagde verbinding |
| `fail_heap`, `fail_block` | integer | Vrije heap en grootste vrije blok in bytes bij de laatste mislukte verbinding |
| `evicted`, `dropped` | integer | Wachtrijrecords opgegeven voor ruimte (oudste eerst), records verloren omdat de enige vrije plek op de lijn zat |
| `refused_lost` | integer | Wachtrijrecords opgegeven nadat het verzamelpunt ze 3 keer achter elkaar weigerde (een gewone 400); het verloren-gedeelte van het volgende record telt ze ook mee |
| `tls_refused` | integer | Grote TLS-blokken geweigerd uit intern RAM omdat het vrije geheugen onder de drempel lag |
| `ring_bytes`, `ring_entries`, `ring_unsent` | integer | De ene uitvalbuffer in PSRAM (ADR-315): grootte in bytes, aantal records, aantal nog niet verzonden records |
| `ring_refused` | integer | Waarom er geen ring is: 0 geen reden, 1 onder de 256 KB-drempel, 2 toewijzing mislukt |
| `lost_lock`, `lost_full`, `lost_cut` | integer | Verloren items per reden: te lang op het slot gewacht, buffer vol, tekst afgekapt |
| `loc_sync_fail` | integer | Locatie-updates voor het apparaatrecord die het verzamelpunt weigerde (een andere 4xx, of een 200 zonder de waarden); pas na de volgende login of tokenvernieuwing weer geprobeerd |
| `maxblock`, `min_free` | integer | Grootste vrije heapblok nu, laagste vrije heap sinds de start (bytes) |

---

#### GET /api/v2/settings

Huidige instellingen opvragen. Authenticatie vereist.

**Antwoord (fragment):**
```json
{
  "settings": {
    "hostname": "OTGW2",
    "mqttbroker": "192.168.1.10",
    "mqttport": "1883",
    "mqtttoptopic": "OTGW",
    "mqttuniqueid": "otgw-AABBCCDDEEFF",
    "ntptimezone": "Europe/Amsterdam",
    "ssid": "MijnWifiNetwerk",
    "nightlyrestart": false,
    "nightlyrestarthour": 4
  }
}
```

Het veld `ssid` is alleen-lezen: het geeft het momenteel verbonden WiFi-netwerk terug. Bij gebruik van Ethernet retourneert `/api/v2/device/info` de waarde `"Wired"`.

**Nachtelijke herstart:** Het veld `nightlyrestart` (boolean) schakelt een dagelijkse geplande herstart in. Het veld `nightlyrestarthour` (0-23) bepaalt het uur waarop de herstart plaatsvindt.

---

#### POST /api/v2/settings

Instellingen bijwerken. Authenticatie vereist.

**Verzoektekst:**
```json
{
  "name": "mqttbroker",
  "value": "192.168.1.20"
}
```

De firmware valideert elk veld afzonderlijk en coalesceert flash-schrijfbewerkingen (2-seconden debounce). Serviceherstarts (MQTT, NTP, mDNS) worden uitgesteld tot na het wegschrijven.

**Antwoord bij succes:**
```json
{"status": "ok", "saved": true}
```

**Settings whitelist:** Alleen bekende instellingsnamen worden geaccepteerd. De volledige lijst omvat onder andere: `hostname`, `httppasswd`, `ledblink`, `nightlyrestart`, `nightlyrestarthour`, `mqttenable`, `mqttbroker`, `mqttbrokerport`, `mqttuser`, `mqttpasswd`, `mqtttoptopic`, `mqtthaprefix`, `mqttuniqueid`, `mqttotmessage`, `mqttinterval`, `mqttseparatesources`, `ntpenable`, `ntptimezone`, `ntphostname`, `webhookenable`, `webhookurlon`, `webhookurloff`, `webhooktriggerbit`, `webhookpayload`, `webhookcontenttype`, `satenabled`, `satsystem`, `sattargettemp`, `satcoefficient`, `satinterval`, `updatecheck`, `updatecheckbeta`, `updatecheckasked`, en nog veel meer SAT-gerelateerde instellingen.

**Updatecontrole (TASK-2023):** `updatecheck`, `updatecheckbeta` en `updatecheckasked` zijn booleans van de melding "nieuwe versie beschikbaar" in de webinterface. Staat `updatecheck` aan, dan vraagt de browser (niet de gateway) hooguit elke 6 uur de GitHub-releases-API om een nieuwere versie; de gateway doet zelf geen uitgaand verzoek. Met `updatecheckbeta` krijgt een stabiele firmware ook bericht over betas. `updatecheckasked` legt vast dat de eenmalige vraag van de webinterface is beantwoord. De standaardwaarden zijn `updatecheck` uit, `updatecheckbeta` uit en `updatecheckasked` uit, zodat de webinterface één keer vraagt.

**Instellingen voor remote telemetry** (alleen in builds met remote telemetry): de opt-in staat in het NVS van het apparaat, nooit in `settings.ini`, en staat standaard uit. `GET /api/v2/settings` geeft drie booleans: `remotetelemetry` (aangezet), `remotetelemetryasked` (de gebruiker heeft de vraag één keer beantwoord) en `remotetelemetrypsram` (de print kan uploaden; zonder PSRAM niet). Een sleutel `remotetelemetry` in een met de hand bewerkte `settings.ini` wordt genegeerd (`settingStuff.ino`, `updateSetting`). Een POST van `remotetelemetry` met waarde `true` op een bord zonder PSRAM wordt geweigerd met HTTP 409 en de body `{"error":"remote telemetry needs PSRAM: not available on this board"}`; er wordt niets opgeslagen. Deze controle komt vóór de controle op `consentVersion`; uitzetten wordt niet geraakt (TASK-3350, vanaf beta.582).

`POST /api/v2/settings` met `{"name":"remotetelemetry","value":true,"consentVersion":1}` zet het aan. Een Aan moet `consentVersion` meesturen gelijk aan de versie van de toestemmingstekst die het apparaat verwacht (nu `1`, `CONSENT_VER_CURRENT` in `RemoteTelemetryPolicy.h:275`); een ontbrekende of andere versie wordt geweigerd met `400` en `{"error":"consentVersion must be the current consent text version"}`. Een Uit heeft geen versie nodig. De optionele sleutel `"source":"prompt"` markeert een antwoord uit het toestemmingsvenster; zonder telt de wijziging als gedaan in Instellingen. Een `200` geeft de body terug. De afhandeling zit in `postSettings()` in `restAPI.ino`.

`POST /api/v2/settings` met `{"name":"remotetelemetryresetid","value":true}` maakt een nieuw telemetrie-ID. Het werkt alleen als remote telemetry uit staat: anders is het antwoord `409` met `{"error":"switch remote telemetry off first"}`; bij succes `200` met `{"ok":true,"note":"..."}`. De noot zegt dat het oude apparaatrecord op de server blijft staan tot de bewaartermijn van 30 dagen het verwijdert. Die bewaartermijn is een belofte van de serverkant; de firmware dwingt hem niet af. Een registratie onder het oude ID blijft ook staan, tot 24 maanden na de laatste melding of tot u om verwijdering vraagt.

**Instellingen voor de registratie** (TASK-3835, ADR-401, vanaf v2.0.0-beta.895): de webpagina verstuurt de registratie, niet de gateway. De gateway bewaart de schakelaar en de laatst geregistreerde versie, in het NVS en nooit in `settings.ini`. `GET /api/v2/settings` geeft `statistics` (boolean, alleen true na een ja), `statisticsasked` (boolean, alleen lezen: de gebruiker heeft de vraag beantwoord) en `statisticsreported` (de versie zonder het deel na `+`, leeg als er geen is). Een antwoord van vóór v2.0.2 telt niet: `statistics` en `statisticsasked` zijn dan allebei false (TASK-3955). Alle drie ontbreken zolang het NVS niet te lezen is. Een POST van `statistics` of `statisticsreported` heeft `"source"` nodig met `wizard`, `card` of `settings`; zonder, of met een andere waarde voor `statistics` dan true of false, is het antwoord `400`. Een `statisticsreported` die niet de versie is die nu draait, krijgt `409`. Een `200` betekent aangenomen: lees de waarde terug.

**BLE heeft PSRAM nodig (TASK-2025):** een POST van `SATbleenable` met waarde `true` op een bord zonder PSRAM wordt geweigerd met HTTP 409 en de body `{"error":"BLE needs PSRAM: not available on this board"}`. Er wordt niets opgeslagen; een opgeslagen `true` op zo'n bord wordt bij het laden van de instellingen gewist.

---

#### POST /api/v2/otgw/commands

Een OTGW-commando naar de PIC of OTDirect sturen. Authenticatie vereist.

**Verzoektekst (JSON):**
```json
{"command": "TT=21.0"}
```

**Verzoektekst (platte tekst):**
```
TT=21.0
```

Het commando wordt gevalideerd en in de commandowachtrij geplaatst.

**Antwoord bij succes (HTTP 202 Accepted):**
```json
{"status": "queued"}
```

**Antwoord wanneer geen OT-interface beschikbaar (HTTP 503):**
```json
{"error": {"status": 503, "message": "No OT command interface detected - commands disabled"}}
```

Veelgebruikte commando's:

| Commando | Beschrijving |
|----------|-------------|
| `TT=21.0` | Tijdelijk kamersetpoint 21,0 C |
| `TC=20.0` | Constant kamersetpoint |
| `GW=1` | Gateway-modus inschakelen |
| `GW=0` | Monitor-modus (transparant) |
| `CS=55` | Control setpoint (aanvoertemperatuur) |
| `SH=80` | Maximale CV-watertemperatuur |
| `HW=1` | Warmwater aan |
| `HW=0` | Warmwater uit |
| `HW=A` | Warmwater weer automatisch (de thermostaat bepaalt het). Op een OTGW32 zonder thermostaat staat warmwater dan uit, net als bij de PIC: gebruik `HW=1` om het aan te houden |
| `HW=P` | Warmwater eenmalige puls |
| `OT=12.0` | Buitentemperatuur doorgeven |
| `SB=15.0` | Setback-temperatuur |

Op hardware zonder PIC (OT-Direct) beantwoordt de firmware deze commando's zelf, met de tekst van PIC-firmware 6.8, zodat programma's die voor de PIC geschreven zijn dezelfde antwoorden lezen:

| Commando | Antwoord op OT-Direct |
|----------|-----------------------|
| `PR=P` | `PR: P=Low power`, `Medium power` of `High power`: het Smart Power-niveau naar de thermostaat |
| `PR=R` | `PR: R=D` (automatisch, de standaard), of `S`, `C`, `I` na `FT=` |
| `PR=O` | `PR: O=N` zonder kamersetpoint-override; `T`/`C` en het setpoint bij een `TT=`/`TC=`-override, kleine `t`/`c` zolang de thermostaat hem nog niet heeft overgenomen, `n` zolang een wissen nog onderweg is. Alleen een `CS=`-override geeft `N`, net als de PIC |
| `PR=C` | `PR: C=240 MHz` |
| `PR=B` | `PR: B=UU:MM DD-MM-JJJJ`, de bouwtijd van de firmware |
| `PR=L` | `PR: L=FXOMPC` totdat `LA=`..`LF=` het wijzigen |
| `PR=T` | `PR: T=11`: overgangen negeren (`IT=`) en override high byte (`OH=`), allebei standaard 1 net als op de PIC |
| `SC=9:05/3` | `SC: 09:05/3` (uren met twee cijfers) |
| `SR=18:1,230` | `SR: 18:1/230`: het opgeslagen antwoord als `<id>:<hoge byte>/<lage byte>`, in welke vorm het argument ook kwam |
| `FT=X` | `FT: D`: het gekozen model (`C`, `I`, `S` of `D`), niet het argument |

Zolang SAT aan staat, weigert de gateway de verwarmingscommando's `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` en `BS=` via MQTT, de REST API (antwoord 409), de opgeslagen opstartcommando's en poort 25238. Het MQTT-topic `otgw32/room_setpoint` wordt ook geweigerd. Zet SAT uit om ze te sturen. Warm water (`HW=`, `SW=`, `BW=`, `MW=`) en alle andere commando's blijven vrij. Een kamersetpoint van `BS=` of `otgw32/room_setpoint` dat is ingesteld voordat SAT aanging, wordt gewist als SAT aangaat. De andere waarden van daarvoor blijven gelden tot SAT uit is (TASK-3781).

Op OT-Direct leest de firmware de getallen in deze commando's zoals PIC-firmware 6.8 ze leest. De ketel krijgt daardoor dezelfde bytes, en een verkeerde waarde krijgt hetzelfde antwoord:

- Twee decimalen tellen mee en de derde rondt af (`CS=49.72` stuurt 49,72, `OT=9.999` stuurt 10,00); één decimaal is tienden (`RT=25.4` is 25,40). Het antwoord toont de opgeslagen waarde met twee decimalen.
- `CS=`, `C2=`, `BS=`, `CL=`, `CC=` en `RT=` nemen 0 tot 100: boven 100 is `OR`, een minteken, een lege waarde of tekst is `SE`. `CL=` met tekst wist het koelniveau juist (`CL: -`).
- Op de OTGW32 zet `CL=` ook de koeling aan en `C2=` het tweede verwarmingscircuit, met en zonder thermostaat, tot `CE=0` of `H2=0`.
- `TT=`, `TC=` en `SB=` weigeren een minteken (`SE`); `SB=0` is `SE`. `SB=` blijft tussen 1 en 30.
- `SW=` en `SH=` antwoorden `BV` buiten de grenzen die de ketel in MsgID 48 en 49 meldt, of 20-80 en 10-90 zolang hij die nog niet gemeld heeft; 0 zet ze terug.
- `OT=` wist de buitentemperatuur (`OT: -`) bij tekst, bij `OT=-`, bij een waarde vanaf 64 tot 128 (gebruik `OT=99`) en bij een waarde boven 255. Een waarde van 128 tot en met 255 wist niet: die wordt bewaard als een negatieve temperatuur (`OT=200` is -56 °C).
- `MM=` neemt een heel getal: tekst, `MM=-` of een minteken wist hem (`MM: -`), boven 100 is `OR`.
- `PM=` neemt een Data-ID van 0 tot 255. Bij een tabelgrootte (10, 12, 88, 90, 105, 107) leest hij daarna elke entry van het volgende ID, en bij een tekst (93, 94, 95) elk teken, net als de PIC.
- Unknown-DataID-antwoorden schakelen MsgID 0, 1, 3, 14, 17 en 25 nooit uit, net als op de PIC.
- Een commando zonder waarde (`CS=`, `TT=`, `SW=` ...) antwoordt `SE`; `OT=`, `MM=` en `CL=` zonder waarde wissen (`OT: -`), net als op de PIC (TASK-1957).
- `OT=`, `SW=` en `SH=` bereiken de ketel ook als de thermostaat geen vrij slot overlaat: met een `OT=`-waarde gaat de eigen READ of WRITE van MsgID 27 van de thermostaat als WRITE 27 met die waarde naar de ketel, en na `SW=` / `SH=` gaat zijn volgende READ van MsgID 56 / 57 één keer als de WRITE, als MsgID 6 die schrijfactie toestaat (TASK-1803).
- `RR=` neemt een verzoekcode van 0 tot en met 255: tekst of een minteken geeft `SE`, boven 255 is `OR`. Zonder antwoord van de ketel gaat het verzoek opnieuw, drie keer in totaal; daarna staat in het log dat er geen antwoord was. Een nieuwe `RR=` komt ervoor in de plaats, en een andere modus of `GW=R` stopt het.
- Zolang een `MW=`-, `MH=`-, `M2=`- of `HW=P`-schrijfactie wacht, behandelt de gateway de eigen MsgID 99 van de thermostaat zoals de PIC (zijn READ wordt de WRITE van de gateway) (TASK-1906).
- `TT=` beantwoordt de MsgID 100-read van de thermostaat met `0x03` en `TC=` met `0x01`; `OH=1`, sinds TASK-1961 de standaard net als op de PIC, zet dat ook in de high byte. Elk OT-Direct-board gaat bij de eerste boot met deze versie één keer naar `OH=1` (marker `OTDohpicdefault` in `settings.ini`); een `OH=0` daarna blijft staan.
- Master mode: `TT=0` zet een `BS=`- of MQTT-`room_setpoint`-waarde terug op MsgID 16 (TASK-1751).
- `SC=` neemt precies `UU:MM/D`: uren boven 23 en minuten boven 59 zijn `OR`, een ontbrekende `:` of `/` of iets na de dag is `SE`, een dag buiten 1-7 is `BV`; een geweigerde waarde verandert niets (TASK-1908).

Alias: `POST /api/v2/otgw/command` (achterwaartse compatibiliteit)

---

#### POST /api/v2/otgw/discovery

Home Assistant auto-discovery herstarten. Authenticatie vereist. Alternatief pad: `/api/v2/otgw/autoconfigure`.

**Verzoek:** geen parameters

**Antwoord (HTTP 202 Accepted):**
```json
{"status": "accepted"}
```

Discovery gebruikt een asynchrone bitmap-gestuurde drip publisher: alle bericht-ID's worden als "pending" gemarkeerd en vervolgens een voor een vanuit de hoofdlus gepubliceerd. Zie "MQTT Discovery Drip Publisher" hieronder voor meer details.

---

#### POST /api/v2/otgw/reset_water_total

Het warmwatertotaal (`dhw_water_total`, de waterteller voor het Energy-dashboard) op 0 zetten. Authenticatie vereist. Alleen POST; elke andere methode geeft 405.

Alleen de antwoorden van de ketel op MsgID 19 tellen mee. Een PIC-gateway in PS=1-modus telt geen water, omdat de samenvattingsregel van de PIC opgeslagen waarden herhaalt zonder hun leeftijd (ADR-181); zie [MQTT.md](../../api/MQTT.md) voor wat er telt.

**Verzoek:** geen parameters

**Antwoord (HTTP 200 OK):**
```json
{"status": "ok", "dhw_water_total": 0}
```

Het antwoord komt voordat de reset loopt: het verzoek wordt in een wachtrij gezet. De hoofdlus zet het totaal daarna op 0 in het geheugen en in `/dhw_water.json`, en publiceert `0.0`, voordat het volgende OpenTherm-bericht wordt verwerkt. Tijdens een firmware-, bestandssysteem- of PIC-update, of zolang LittleFS niet beschikbaar is, wacht de reset tot het bestand geschreven kan worden. `0.0` wordt alleen gepubliceerd als MQTT op dat moment kan publiceren. Home Assistant ziet de daling naar 0 als een meterreset. Het MQTT-equivalent is `otgw/reset_water_total` (zie "Gateway-commando's" hieronder).

---

#### GET /api/v2/otgw/otmonitor

Alle huidige OpenTherm-waarden opvragen in gestructureerd key-value formaat. Elk veld bevat waarde, eenheid en laatste update-tijdstempel. Compatibel met Telegraf en OTmonitor.

Alias: `GET /api/v2/otgw/telegraf`

---

#### GET /api/v2/otgw/messages/{id}

OpenTherm-berichtwaarde opvragen op bericht-ID (0-127). Alias: `/api/v2/otgw/id/{id}`.

**Voorbeeld:** `GET /api/v2/otgw/messages/25`

**Antwoord:**
```json
{
  "label": "boilertemperature",
  "value": 55.25,
  "unit": "C"
}
```

---

#### GET /api/v2/otgw/label/{label}

OpenTherm-berichtwaarde opvragen op labelnaam (niet hoofdlettergevoelig).

---

#### GET /api/v2/sensors

Alle Dallas DS18B20 temperatuursensoren en S0-pulsteller opvragen. Geen authenticatie vereist.

#### GET /api/v2/sensors/status

Alias van `GET /api/v2/sensors`. Toegevoegd in 2.x zodat externe monitoringtools een voorspelbaar `/status`-pad kunnen pollen, zoals bij `/health` en `/sat/status`. Beide paden leveren exact dezelfde payload.

**Antwoord:**
```json
{
  "sensors": {
    "dallas_enabled": true,
    "dallas_detected": true,
    "dallas_count": 2,
    "dallas_gpio": 4,
    "dallas_poll_sec": 30,
    "simulated": false,
    "devices": {
      "28FF64D1841703F1": {"temp": 21.5, "epoch": 1774548600},
      "28AB12CD34EF0012": {"temp": 18.3, "epoch": 1774548600}
    },
    "s0": {
      "enabled": false,
      "gpio": 0,
      "poll_sec": 10,
      "pulses": 0,
      "total": 0,
      "power_kw": 0.000,
      "epoch": 0
    }
  }
}
```

---

#### GET /api/v2/sensors/labels

Sensorlabels opvragen.

#### POST /api/v2/sensors/labels

Sensorlabels bijwerken. Authenticatie vereist.

**Verzoektekst:**
```json
{
  "28FF64D1841703F1": "Cv-aanvoer",
  "28AB12CD34EF0012": "Woonkamer"
}
```

---

#### GET /api/v2/device/info

Apparaatinformatie opvragen (firmware, hardware, netwerk). Geen authenticatie vereist.

**Antwoord (fragment):**
```json
{
  "device": {
    "author": "Robert van den Breemen",
    "fwversion": "2.0.0",
    "hostname": "OTGW2",
    "board": "Nodoshop OTGW Combo (ESP32-S3)",
    "hardware_type": "otgw-original",
    "hardwaremode": "pic",
    "networkmode": "wifi",
    "ipaddress": "192.168.1.100",
    "macaddress": "AA:BB:CC:DD:EE:FF",
    "ssid": "MijnWifiNetwerk",
    "psram_found": 1,
    "psram_size": 2097152,
    "psram_free": 2000000,
    "flash_size": 8388608,
    "internal_free": 180000,
    "internal_maxblk": 110000,
    "chip_model_est": "ESP32-S3FH4R2",
    "picavailable": true,
    "otgwconnected": true,
    "otcommandinterface": true,
    "otdirectavailable": false
  }
}
```

De ESP32-S3 chip- en geheugenvelden voeden het Debug-scherm (alle integers, bytes tenzij anders vermeld): `psram_found` (`1` als PSRAM aanwezig is, `0` als afwezig), `status_pixel_gpio` (GPIO van de RGB-statuspixel op de LOLIN die de firmware aanstuurt, `47` op een S3 Mini of `8` op een S3 Mini Pro, `0` als er geen is; alleen builds `esp32-combo` en `esp32-classic`), `psram_size` (totale PSRAM, 0 indien afwezig), `psram_free` (vrije PSRAM), `flash_size` (grootte flash-chip), `internal_free` (vrij intern, niet-PSRAM heap), `internal_maxblk` (grootste vrije interne heap-blok) en `chip_model_est` (string; best-effort ESP32-S3 package-onderdeelnummer afgeleid uit flash + PSRAM, bijvoorbeeld `"ESP32-S3FH4R2"`, of `"ESP32-S3FN8"` zonder PSRAM).

`board` is de weergavenaam van het firmware-image (`"Nodoshop OTGW Combo (ESP32-S3)"` voor de esp32-combo-build). `hardware_type` is de machineleesbare hardware-slug: `"otgw-original"` op een Original OTGW, waar de firmware in PIC-gatewaymodus draait.

In OT-Direct-modus (alleen op hardware zonder PIC): het veld `otdirectavailable` is `true` en aanvullende `otd*`-velden zijn aanwezig (`otdmode`, `otdbypass`, `otdmonitor`, `otdmaster`, `otdstepup`, `otdthermostat`, `otdsetback`, `otdschedtotal`, `otdschedactive`, `otdscheddisabled`, `otdoverrides`). In PIC-gatewaymodus is alleen `otdirectavailable: false` aanwezig.

Het veld `otcommandinterface` is een string met de actieve OT-interface: `"PIC"`, `"OT-Direct"` of `"None"` (compatibiliteitsopmerking: eerdere versies retourneerden een boolean).

Twee velden tonen de status van de bedrade link en hebben alleen betekenis met Ethernet-hardware: `ethernetpresent` (PHY gedetecteerd) en `ethernetlink` (kabel aangesloten en link actief). De Original OTGW heeft geen Ethernet. Wanneer de actieve netwerkmodus `ethernet` is, retourneert het `ssid`-veld de letterlijke string `"Wired"` en wordt `wifirssi` als `0` gerapporteerd. De runtime kan zonder reboot tussen WiFi en Ethernet failoveren (TASK-581); `networkmode` weerspiegelt het momenteel actieve transport.

Wanneer het apparaat in AP-fallback-modus draait (het vangnet voor onbereikbare WiFi; in alle builds vanaf beta.401, daarvoor alleen in prerelease-builds), is `apfallback: true` aanwezig en bevat `ssid` de AP-SSID.

Aanvullende velden ontsluiten MQTT-discovery-telemetrie (`disc_published_topics`, `disc_pending_ids`, `disc_verify_runs`, `disc_republish_triggered`, `disc_last_missing`, `disc_last_orphan`, `disc_last_outcome`) en REST-handler-timing (`perf_device_info_total_ms`, `perf_settings_total_ms`, `perf_sat_status_total_ms`, …) voor ADR-062- en TASK-361-observability.

---

#### GET /api/v2/device/time

Actuele systeemtijd opvragen (NTP-gesynchroniseerd).

**Antwoord:**
```json
{
  "devtime": {
    "dateTime": "2026-04-12T10:00:00+02:00",
    "epoch": 1712870400,
    "message": "OpenTherm Gateway",
    "psmode": false,
    "otgwsimulation": false,
    "freeheap": 25600,
    "networkmode": "wifi",
    "wifiquality": 80
  }
}
```

---

#### GET /api/v2/device/crashlog

Meest recente crash-logboek opvragen. Retourneert een leeg object als er geen crash-logboek beschikbaar is.

---

#### GET /api/v2/sat

Smart Autotune Thermostat status opvragen. Authenticatie vereist. Alias: `GET /api/v2/sat/status`. De respons bevat een `zones`-array met een object per extra ruimte (`index` vanaf 1, `room_temp`, `setpoint`, `active`; `room_temp` en `setpoint` zijn `null` tot de ruimte gegevens heeft ontvangen), maximaal `satzonecount` ruimtes; de array is leeg bij `satzonecount` 0.

Voeg `?detail=full` toe voor uitgebreide diagnostiek, waaronder synchronisatie-gezondheid, drukmetrieken, cyclusdiagnostiek, PID-foutstatistieken.

**Antwoord (fragment):**
```json
{
  "enabled": true,
  "active": true,
  "control_mode": 1,
  "target_temp": 21.0,
  "room_temp": 20.8,
  "outside_temp": 8.0,
  "heating_curve": 42.3,
  "pid_output": 43.1,
  "final_setpoint": 43.1,
  "boiler_status": 3,
  "flame_status": "healthy",
  "cycle_class": "good",
  "safety_tripped": false,
  "pressure": 1.5,
  "pressure_alarm": false
}
```

De status bevat ook een object `curve_tune` met de voortgang van de zelfafstelling van de stooklijn: `running`, `window_hours`, `window_hours_needed`, `last_decision` (`raise`, `lower`, `hold` of `none`), `last_reason` en `excluded_hours` (uren die buiten het venster bleven, per reden).

**BREAKING voor REST-clients (TASK-1889, ADR-260):** de zelfafstelling beslist nu elk geteld uur op een venster van `window_hours_needed` (12) uur. De velden `days`, `days_needed`, `clean_hours_today`, `clean_hours_needed` en `hours_today` zijn uit `curve_tune` verwijderd; `window_hours` en `window_hours_needed` vervangen ze. Een client die de verwijderde velden leest, krijgt niets terug. De bijbehorende MQTT-onderwerpen `sat/curve_tune/days` en `sat/curve_tune/clean_hours_today` zijn vervangen door `sat/curve_tune/window_hours`.

---

#### POST /api/v2/sat/target

SAT doeltemperatuur instellen. Authenticatie vereist.

**Verzoektekst:**
```
21.5
```
of:
```json
{"value": "21.5"}
```

Geldig bereik: 5,0 tot 30,0 graden C.

---

#### POST /api/v2/sat/externaltemp

Binnentemperatuur aanleveren vanuit een externe sensor. Authenticatie vereist. Verloopt na 5 minuten als de waarde niet wordt ververst.

**Verzoektekst:**
```
20.8
```

---

#### POST /api/v2/sat/externaloutdoor

Buitentemperatuur aanleveren vanuit een externe bron. Overschrijft de OT MsgID 27-waarde en de Open-Meteo-weerbron. Verloopt na 1 uur zonder nieuwe waarde; stuur haar dus ook opnieuw als ze niet verandert.

---

#### Overige SAT-eindpunten

| Methode | Pad | Beschrijving |
|---------|-----|-------------|
| POST | `/api/v2/sat/preset` | Voorinstelling activeren (`comfort`, `eco`, `away`, `sleep`, `activity`, `home`) |
| POST | `/api/v2/sat/enable` | SAT in-/uitschakelen (`true`/`false` of `1`/`0`) |
| POST | `/api/v2/sat/mode` | `off` zet SAT uit. Elke andere waarde wordt genegeerd (antwoord ook `200`): SAT kiest zelf tussen continu en PWM. Aanzetten gaat met `sat/enable` |
| POST | `/api/v2/sat/window` | Raamopendetectie (`open`/`closed`, `1`/`0`, `ON`) |
| POST | `/api/v2/sat/flush` | PID-integraal en cyclusvenster wissen |
| POST | `/api/v2/sat/reset_integral` | Alleen PID-integraal resetten |
| POST | `/api/v2/sat/area/{0-3}` | Gebiedstemperatuur aanleveren (multi-area modus) |
| GET | `/api/v2/sat/weather` | Weerdata gebruikt door de verwarmingscurve |
| GET | `/api/v2/sat/weather/needs-setup` | Geeft aan of de weer-onboardingwizard getoond moet worden (TASK-511) |
| POST | `/api/v2/sat/settings/{naam}` | SAT-instelling bijwerken (spiegelt MQTT `sat/*`-commando's) |
| GET / POST / DELETE | `/api/v2/sat/markers` | Verwarmingscurve-kalibratiemarkers beheren (TASK-586) |
| GET / PATCH | `/api/v2/sat/sensor-areas` | DS18B20-naar-SAT-area-mapping (TASK-587) |
| GET | `/api/v2/sat/ble/discovery` | BLE-roster opvragen (alleen ESP32, TASK-508) |
| POST | `/api/v2/sat/ble/select` | BLE-sensor selecteren via `{"mac": "..."}` (alleen ESP32) |
| POST | `/api/v2/sat/ble/label` | BLE-sensorlabel zetten via `{"mac": "...", "label": "..."}` (alleen ESP32) |
| POST / DELETE | `/api/v2/sat/ble/forget` | BLE-roster-slot wissen via `{"mac": "..."}` (alleen ESP32) |
| POST / PUT | `/api/v2/sat/ble/bindkey` | Encrypted-MiBeacon bindkey per sensor zetten via `{"mac": "...", "key": "<32 hex>"}` (alleen ESP32). Als het MAC-adres nieuw is wordt er een roster-slot voor toegewezen; een lege `key` wist de opgeslagen bindkey. De bindkey is een **alleen-schrijven geheim**: gevalideerd (leeg of exact 32 hex-tekens, anders 400), nooit gelogd, nooit teruggegeven (roster/discovery tonen alleen een `has_bindkey`/`has_key`-boolean). HTTP 507 wanneer de roster vol is. |
| POST / PUT | `/api/v2/sat/ble/rescan` | Zonder body: sensoren zoeken. Start de scanner tot de volgende herstart als er geen sensor is gekozen (alleen ESP32). |

##### POST /api/v2/sat/settings/{naam}

Het volledige instellingenvocabulaire bevat onder andere: `heating_curve`, `boiler_capacity`, `max_modulation`, `dhw_setpoint`, `max_setpoint`, `min_start_setpoint`, `dhw_enabled`, `dhw_enable`, `interval`, `push_setpoint`, `follow_thermostat`, `curve_self_tune`, `flame_off_offset`, `overshoot_protection`, `flow_offset`, `summer_simmer`, `summer_threshold`, `summer_min_hours`, `simulation`, `ble_enable`, `ble_mac`, `ble_interval`, `preset_sync`, `preset_sync_topic`, `multi_area`, `multi_area_count`, `mod_sup_delay`, `mod_sup_offset`, `target_temp_step`, `min_pressure`, `max_pressure`, `max_pressure_drop`, `preset_comfort`, `preset_eco`, `preset_away`, `preset_sleep`, `preset_activity`, `preset_home`, `solar_gain`, `solar_freeze_integral`, `window_detection`, `sensor_max_age`, `error_monitoring`, `cycles_per_hour`, `after_stop`, `valve_offset`, `heating_mode`, `heating_system`, `manufacturer`, `control_mode`, `preset`, `reset_integral`. De naam `reset_integral` accepteert geen waarde. Onbekende namen retourneren HTTP 404.
Het volledige instellingenvocabulaire bevat onder andere: `heating_curve`, `boiler_capacity`, `max_modulation`, `dhw_setpoint`, `max_setpoint`, `min_start_setpoint`, `dhw_enabled`, `dhw_enable`, `interval`, `push_setpoint`, `follow_thermostat`, `fireplace_mode`, `flame_off_offset`, `overshoot_protection`, `flow_offset`, `summer_simmer`, `summer_threshold`, `summer_min_hours`, `simulation`, `ble_enable`, `ble_mac`, `ble_interval`, `preset_sync`, `preset_sync_topic`, `multi_area`, `multi_area_count`, `mod_sup_delay`, `mod_sup_offset`, `target_temp_step`, `min_pressure`, `max_pressure`, `max_pressure_drop`, `preset_comfort`, `preset_eco`, `preset_away`, `preset_sleep`, `preset_activity`, `preset_home`, `solar_gain`, `solar_freeze_integral`, `window_detection`, `sensor_max_age`, `error_monitoring`, `cycles_per_hour`, `after_stop`, `valve_offset`, `heating_mode`, `heating_system`, `manufacturer`, `control_mode`, `preset`, `reset_integral`. De naam `reset_integral` accepteert geen waarde. Onbekende namen retourneren HTTP 404.

De instelling `simulation` op `true` zetten terwijl een echte ketel op de bus antwoordt, wordt geweigerd met HTTP 409 en de body `{"error":{"status":409,"message":"simulation unavailable: boiler hardware detected"}}` (TASK-795); de SAT-simulatie is een testmodus voor een toestel zonder ketel.

##### GET / POST / DELETE /api/v2/sat/markers

Beheer van door de gebruiker geplaatste kalibratiemarkers op de verwarmingscurve (TASK-586). Markers worden bewaard in `/sat_markers.json` op LittleFS. De web-UI toont ze als ankerpunten op de verwarmingscurvegrafiek.

- **GET** retourneert de markerarray (of `[]` indien leeg).
- **POST** voegt een marker toe. Body: `{"outside_temp": 5.0, "flow_temp": 55.0, "label": "optionele tekst"}`. Bereik: `outside_temp` -15..25, `flow_temp` 10..90. Retourneert HTTP 201 met `{"id": N}`. Maximum 20 markers; een extra `POST` retourneert HTTP 409.
- **DELETE** `/api/v2/sat/markers/{id}` verwijdert de marker met de gegeven id.

##### GET / PATCH /api/v2/sat/sensor-areas

Beheer van de DS18B20-naar-SAT-area-mapping voor multi-area modus (TASK-587). Elk van vier areas (`0..3`) kan worden gekoppeld aan een Dallas-sensor via diens 16-tekens ROM-adres.

- **GET** retourneert de huidige mapping:
  ```json
  {"areas":[{"index":0,"sensor":"28FF64D1841703F1"},{"index":1,"sensor":""},{"index":2,"sensor":""},{"index":3,"sensor":""}]}
  ```
- **PATCH** (of POST / PUT) werkt een mapping bij. Body: `{"area": 0, "sensor": "28FF64D1841703F1"}`. Een lege `sensor`-string wist het slot. Het 16-teken ROM-adres moet hex zijn; anders HTTP 400.

##### SAT BLE-roster (alleen ESP32)

De BLE-roster toont nabije BLE-temperatuursensoren die door de ESP32-S3 worden gedetecteerd en laat de gebruiker er een promoveren tot actieve kamertemperatuurbron (TASK-508). Alle vier de eindpunten retourneren HTTP 404 wanneer het opgegeven MAC-adres niet in de roster staat. Op builds zonder BLE-ondersteuning zijn deze paden afwezig (route geeft 404).

---

#### OTDirect (alleen in OT-Direct-modus)

Deze eindpunten zijn alleen beschikbaar in OT-Direct-modus, op hardware zonder PIC. In PIC-gatewaymodus retourneren alle eindpunten 503 Service Unavailable.

##### GET /api/v2/otdirect/status

Retourneert de bedrijfsmodus, schema-tellingen, thermostaatverbindingsstatus, bypass-relaisstatus en ketelverbindingsstatus.

**Antwoord:**
```json
{
  "otdirect_status": {
    "mode": "gateway",
    "bypass": false,
    "stepup": true,
    "monitor_mode": false,
    "master_mode": false,
    "thermostat_connected": true,
    "schedule_total": 12,
    "schedule_active": 11,
    "schedule_disabled": 1,
    "overrides_active": 2,
    "ot_online": true,
    "thermostat": true,
    "boiler": true
  }
}
```

##### POST /api/v2/otdirect/mode

Bedrijfsmodus instellen.

**Query parameter:** `mode=gateway|monitor|bypass|master|loopback`

| Modus | PIC-code | Beschrijving |
|-------|----------|-------------|
| `gateway` | `GW=1` | Volledige gateway: scheduler + thermostaat-doorschakeling + overrides (standaard) |
| `monitor` | `GW=0` | Transparante doorvoer: alle frames ongewijzigd doorgestuurd (PIC-parity, TASK-438) |
| `bypass` | `GW=P` | Thermostaat rechtstreeks op ketel via relais; OTDirect inactief. **Niet beschikbaar in deze release:** geen relaisondersteuning; de stand valt terug op gateway en `GW=P` antwoordt `NG`. |
| `master` | `GW=S` | Zelfstandige OT-master: alleen scheduler, geen thermostaat verwacht |
| `loopback` | `GW=L` | Interne test: gesimuleerde ketelantwoorden, geen hardware nodig |

Opmerking (TASK-438): `monitor` is nu gekoppeld aan `GW=0` voor parity met PIC-firmwareconventies. De pre-2.0-mapping die `GW=0` voor bypass gebruikte, is verplaatst naar de alias `GW=P`.

##### GET /api/v2/otdirect/settings

Retourneert de opgeslagen OT-direct-configuratie: modus, de setback-temperatuur en ventilatie. SAT is de enige temperatuurregelaar op OT-Direct; de voormalige parameters voor verwarmingscurve en PI-kamercompensatie zijn verwijderd. Bij verlies van de thermostaat stuurt OT-Direct geen setback-aanvoertemperatuur meer (TASK-1806, zoals de PIC): na ongeveer 3 s zonder thermostaatframes (TASK-1802) stuurt de gateway eigen frames met CV uit, tenzij er een CS= actief is. `setback_temp` en de FS=-noodvlag worden nog opgeslagen en geaccepteerd, maar niet meer gebruikt.

**Antwoord:**
```json
{
  "otdirect_settings": {
    "mode": 1,
    "setback_temp": 15.0,
    "vent_enable": false,
    "open_bypass": false,
    "auto_bypass": false,
    "free_vent_enable": false,
    "vent_setpoint": 0
  }
}
```

##### POST /api/v2/otdirect/settings

OT-direct-instellingen bijwerken. Alleen meegegeven parameters worden gewijzigd. Parameters: `setbacktemp`, `ventenable`, `openbypass`, `autobypass`, `freeventenable`, `ventsetpoint`. Onbekende parameters worden genegeerd.

De gateway stuurt `ventenable`, `openbypass`, `autobypass` en `freeventenable` naar de ventilatie-unit in zijn eigen MsgID 70-bericht; een gewijzigde instelling gaat met het eerstvolgende bericht mee. Een MsgID 70-bericht van de thermostaat verandert hij niet, en een thermostaat die zelf MsgID 70 stuurt, beslist alleen.

Op de OTGW32 vraagt de gateway de status van de zonneboiler (MsgID 101) niet uit zichzelf op, omdat dat verzoek ook de stand van de zonneboiler instelt. `PM=101` vraagt hem nog wel op, met stand 0: helemaal uit.

##### GET /api/v2/otdirect/overrides

Retourneert alle actieve stored response overrides en response modifiers. Gebruikt chunked JSON-streaming voor potentieel grote lijsten.

##### POST /api/v2/otdirect/overrides

Overrides beheren per bericht-ID.

**Query parameters:**
- `action=sr&msgid=X&value=HHHH` : stored response instellen op een hexadecimale waarde van 1 tot 4 cijfers
- `action=cr&msgid=X` : stored response wissen
- `action=rm&msgid=X&value=HHHH` : response modifier instellen
- `action=cm&msgid=X` : response modifier wissen
- `action=ui&msgid=X` : bericht-ID markeren als onbekend
- `action=ki&msgid=X` : bericht-ID markeren als bekend

`msgid` is een getal van 1 tot 3 cijfers, van 0 tot en met 127. Iets anders geeft `400` en verandert niets. `action=ui` markeert nooit de bericht-ID's die elke ketel moet kennen: 0, 1, 3, 14, 17 en 25.

---

#### Webhook

##### POST /api/v2/webhook/test

Een test-webhook versturen. Authenticatie vereist.

**Query parameter:** `state=on|off|1|0` : te simuleren payload-status.

Op een board zonder PSRAM draait de verzender alleen als de webhook of het ophalen van het weer aan staat. Zonder verzender is het antwoord `409` als de webhook uit staat of geen URL heeft, en `503` als de verzender door geheugengebrek nog niet kon starten.

---

#### Simulation

| Methode | Pad | Beschrijving |
|---------|-----|-------------|
| GET | `/api/v2/simulate` | Huidige simulatiestatus |
| POST | `/api/v2/simulate/start` | Simulatiemodus inschakelen |
| POST | `/api/v2/simulate/stop` | Simulatiemodus uitschakelen |

---

#### Flash, firmware en bestandssysteem

| Methode | Pad | Beschrijving |
|---------|-----|-------------|
| GET | `/api/v2/flash/status` | Flash-status (ESP en PIC) |
| GET | `/api/v2/firmware/files` | Beschikbare firmwarebestanden |
| GET | `/api/v2/filesystem/files` | Bestandslijst op LittleFS |
| GET | `/api/v2/filesystem/hash-check` | Controleer of firmware- en bestandssysteem-hash overeenkomen |

---

#### PIC

| Methode | Pad | Beschrijving |
|---------|-----|-------------|
| GET | `/api/v2/pic/flash-status` | PIC flash-status |
| GET | `/api/v2/pic/update-check` | Controleer op PIC-firmwareupdate |
| GET | `/api/v2/pic/settings` | PIC-instellingen (via PR=-commando's). Met een client op poort 25238 hoogstens eens per 5 minuten opnieuw gelezen |

---

#### MQTT Discovery-verificatie (ADR-062)

Deze eindpunten ontsluiten de bitmap-gestuurde discovery-publisher en zijn verificatievenster. Ze vormen de runtime-contract gebruikt door de Maintenance-pagina van de web-UI en door HA-integratiescripts.

##### GET /api/v2/discovery

Retourneert de huidige discovery-status en tellers. `last_outcome` is een van `clean`, `missing`, `aborted_heap`, `aborted_disconnect`, `unknown`.

```json
{
  "verification": {"active": false, "last_epoch": 1774548600, "last_missing": 0, "last_orphan": 0, "last_outcome": "clean"},
  "counters":     {"published_topics": 217, "pending_ids": 0, "verify_runs": 4, "republish_triggered": 1},
  "settings":     {"auto_verify": true}
}
```

##### POST /api/v2/discovery/verify

Start een verificatievenster. De firmware abonneert zich op zijn eigen discovery-prefix, telt retained config-topics en rapporteert `missing` en `orphan` totalen. Authenticatie vereist.

Geweigerd met HTTP 503 wanneer MQTT niet verbonden is of het vrije geheugen onder de verificatie-drempel ligt. Geweigerd met HTTP 409 wanneer er al een verificatievenster loopt of de drip-publisher nog pending ID's heeft. Bij succes HTTP 202 met `{"status":"verification_started","expected":N,"window_ms":15000}`.

##### POST /api/v2/discovery/republish

Markeert alle discovery-topics als pending voor de drip-publisher. Authenticatie vereist.

Onderworpen aan een 60 s cooldown om te voorkomen dat de drip-queue permanent niet-leeg blijft (TASK-356). Opeenvolgende aanroepen binnen de cooldown retourneren HTTP 429 met het aantal resterende seconden. Bij succes HTTP 200 met `{"status":"marked_pending","count":N}`.

#### Debug-dump

##### GET /api/v2/debug

Retourneert een enkel plat JSON-object met build-identiteit, runtime-state, instellingen, MQTT-status, OT-bus-status, heap- en discovery-tellers, SAT-runtime en (waar van toepassing) OTDirect-runtime. Authenticatie vereist.

Dit is de primaire diagnostische snapshot bij issue-rapportage; de veldenset is bewust breed en valt niet onder het stabiele contract. Gevoelige waarden (`http_passwd`, `mqtt.passwd`, `sat.weather_key`) zijn gemaskeerd als `"***"` wanneer ze zijn ingesteld.

#### Monitor-grafiekgeschiedenis

##### GET /api/v2/graph/history

Retourneert de geschiedenis die het apparaat zelf bijhoudt voor de Monitor > Graph-reeksen (TASK-1296): oudste eerst, als JSON-kolommen `flow`, `ret`, `chSet`, `roomSet`, `room`, `outside`, `mod`, `flame`, `dhw_on` en `ch`, plus `interval_s`, `newest_age_ms`, `count` en `scale`. Een bord zonder PSRAM levert maximaal 120 slots van 30 s (1 uur). Een bord met PSRAM bewaart 7 dagen (5040 slots van 120 s) en levert standaard 24 uur (720 slots); met `?hours=N` (1 tot 168; een ontbrekende of ongeldige waarde betekent 24) vraag je een ander venster, begrensd door wat de ring bevat. Een antwoord bevat hooguit 1008 slots, dus een langer venster komt uitgedund terug in langere slots (`?hours=168` geeft 1008 slots van 600 s), elk met de nieuwste waarde van zijn groep en de vlaggen van elk slot erin (TASK-1963, ADR-245). `interval_s` geeft de slotlengte. Zolang SAT aan staat bevat de geschiedenis ook een kolom `satTarget`, de SAT-streeftemperatuur (`target_temp` van de SAT-status; TASK-2018, ADR-256); de kolom ontbreekt als geen enkel slot van het venster een SAT-streefwaarde heeft, dus een client moet hem als optioneel behandelen. Temperaturen zijn gehele getallen, de waarde maal `scale` (10); `null` betekent dat er voor dat slot geen meting is. `newest_age_ms` is de leeftijd van het EINDE van het nieuwste slot; slot `i` begint op `now - newest_age_ms - (count - i) * interval_s * 1000`. De webinterface laadt de geschiedenis als het Graph-tabblad opent (na 10 minuten opnieuw) en voegt haar op tijd samen met de samples die de browser zelf verzamelt, waarbij elk slot zijn begintijd krijgt. Dallas-sensoren worden niet bijgehouden. De geschiedenis staat in het RAM (2 KB intern RAM zonder PSRAM, 79 KB PSRAM met PSRAM) en is na een herstart leeg. Authenticatie is niet nodig. HTTP 503 met `Retry-After: 1` bij te weinig heap; onder 4096 bytes grootste vrije blok wordt de verbinding zonder antwoord gesloten (zie de foutcodes hierboven).

#### Netwerk

##### GET /api/v2/network/scan

Start en polt een asynchrone WiFi-scan (TASK-585). De v2-webinterface roept het niet aan.

- Eerste aanroep: start de scan en retourneert `{"status":"scanning"}`.
- Vervolgaanroepen tijdens de scan: retourneren `{"status":"scanning"}`.
- Na voltooiing: retourneert eenmaal `{"status":"ready","count":N,"networks":[...]}`. Elke `networks`-entry: `{"ssid":"...", "rssi":-60, "channel":6, "secured":true, "connected":true}`.

Geweigerd met HTTP 503 zolang een PIC-flash-operatie loopt (de radio kan dan geen CPU delen). De scanbuffer wordt vrijgegeven nadat het resultaat is geserveerd.

---

### 9.3 WebSocket-API

Voor de volledige verbindingslevenscyclus, broadcast-gating-regels en de heap-backpressure-toestandsmachine, zie `docs/api/WEBSOCKET_FLOW.md`.

#### Verbinding

```
ws://<hostname>:81/
```

De WebSocket-server luistert op poort 81 (gescheiden van HTTP op poort 80). Alleen platte `ws://`, geen `wss://` (ADR-003, ADR-005). Geen authenticatie (vertrouwd LAN-model). Maximaal 3 gelijktijdige verbindingen.

#### Verbindingsstroom

```
Browser                        ESP32-S3
=======                        ========
                               [Luistert op poort 81]
new WebSocket("ws://host:81/")
    |--- verbindingsverzoek --->|
    |<-- verbinding geaccepteerd|
    |                           |
    |<====== berichtenstroom ===|
    |   (OpenTherm-frames, etc.)|
```

Gegevensstroom is primair van server naar client. De browser stuurt automatisch Pong-antwoorden op Ping-berichten van de server.

#### Berichtformaat

Elk bericht is een JSON-object met een `type`-veld:

```json
{"type": "otlog", "frame": "B4001FF04", "msgid": 0, "msgtype": "READ_ACK", "source": "boiler", "timestamp": 1712870400}
```

#### Berichttypen

| Type | Richting | Beschrijving |
|------|----------|-------------|
| `otlog` | Server naar Client | OpenTherm-frame van PIC of OTDirect |
| `flash` | Server naar Client | OTA-voortgang in procenten |
| `sat` | Server naar Client | SAT-statusverandering |

#### Frame-prefixen in `otlog`

| Prefix | Beschrijving |
|--------|-------------|
| `T` | Bericht van thermostaat naar boiler |
| `B` | Antwoord van boiler |
| `R` | Verzoek ingespoten door gateway |
| `A` | Antwoord van gateway |

#### Herverbindingsgedrag

De web-UI verbindt automatisch opnieuw bij verbindingsverlies (3 seconden vertraging). Er is geen berichtgeschiedenis; de stream is alleen live.

De SPA voorkomt re-entry van `initOTLogWebSocket()` zodat een snelle pagina-reload geen dubbele WebSocket-clients lekt op de firmware (TASK-563).

#### Heap backpressure

Bij laag vrij geheugen stopt de server met het versturen van WebSocket-berichten om het systeem te beschermen. Berichten die in deze periode worden overgeslagen, zijn definitief verloren.

---

### 9.4 MQTT-API

Voor de volledige topicinventaris (alle gepubliceerde waarden, alle geaccepteerde commando's, retained/niet-retained vlaggen en payload-voorbeelden), zie `docs/api/MQTT.md`. De tabellen in dit hoofdstuk zijn een snelle referentie voor de meest gebruikte topics. Binnenkomende commandotopics worden verwerkt door `handleMQTTcallback()` in `MQTTstuff.ino`, dat het laatste topicsegment parseert en naar de bijbehorende handler routeert.

#### Onderwerpsstructuur

Alle MQTT-onderwerpen volgen de naamruimteconventie:

```
Publiceren:   {TopTopic}/value/{UniqueId}/{onderwerp}
Abonneren:    {TopTopic}/set/{UniqueId}/{commando}
```

Standaardwaarden:
- `{TopTopic}` = `OTGW`
- `{UniqueId}` = `otgw-{MAC-adres}` (bijv. `otgw-AABBCCDDEEFF`)

**Voorbeeld:**
```
Publicatie:   OTGW/value/otgw-AABBCCDDEEFF/boilertemperature  -> "55.25"
Abonnement:   OTGW/set/otgw-AABBCCDDEEFF/setpoint             -> "21.0"
```

#### Verbindingslevenscyclus

Bij verbinding:
1. **Geboorte-bericht**: Publiceert `"online"` naar `{TopTopic}/value/{UniqueId}` (retained)
2. **Last Will**: Bij verbreking wordt automatisch `"offline"` gepubliceerd (retained)
3. **Abonnement**: Op `{TopTopic}/set/{UniqueId}/#` voor binnenkomende commando's
4. **Abonnement**: Op `homeassistant/status` voor Home Assistant levenscyclusdetectie
5. **Herpublicatie**: Alle OT-waarden worden opnieuw gepubliceerd zodat HA de huidige status ontvangt

Let op: Discovery-status wordt niet gewist bij herverbinding. MQTT retained-berichten overleven een ESP-herverbinding op de broker. Discovery wordt alleen opnieuw geactiveerd bij (a) firmware-opstart of MQTT-instellingswijziging, en (b) Home Assistant herstart (gedetecteerd via `homeassistant/status`).

#### Gepubliceerde onderwerpen (selectie)

Tenzij anders vermeld zijn alle gepubliceerde onderwerpen retained.

**Firmwareinfo** (bij start en elke 5 minuten):

| Onderwerp | Beschrijving |
|-----------|-------------|
| `otgw-firmware/version` | Firmwareversie |
| `otgw-firmware/uptime` | Uptime in seconden (niet retained) |
| `otgw-firmware/reboot_count` | Aantal herstarts |
| `otgw-firmware/reboot_reason` | Reden laatste herstart |
| `otgw-firmware/hardware_type` | Hardware-slug (`otgw-original` op de Original OTGW) |
| `otgw-firmware/hardware_mode` | Hardwaremodus (`pic` of `otdirect`) |
| `otgw-firmware/network_mode` | Netwerkmodus (`wifi`, `ethernet` of `ap`) |
| `otgw-firmware/boiler/unsupported_msgids` | MsgIDs waarop de ketel Unknown-DataID antwoordde, als `<id>R` (lezen) en `<id>W` (schrijven), bijvoorbeeld `14W,24R` (retained) |
| `otgw-firmware/boiler/supported_msgids` | MsgIDs die de ketel bevestigde, bijvoorbeeld `0R,3R,25R,1W,16W`: de kolommen `blAR`/`blAW` van `GET /api/v2/otgw/ot-support` (retained, binnen een minuut na een nieuwe MsgID bijgewerkt en bij elke MQTT-connect opnieuw verstuurd; verschijnt zodra er een MsgID bekend is, nooit als lege lijst) |
| `otgw-firmware/thermostat/sent_msgids` | MsgIDs die de thermostaat stuurde als lezen (`<id>R`) of schrijven (`<id>W`): de kolommen `tsR`/`tsW` van `GET /api/v2/otgw/ot-support` (retained, zelfde regel) |

**PIC Gateway-info**:

| Onderwerp | Waarden | Beschrijving |
|-----------|---------|-------------|
| `otgw-pic/version` | `"5.4"` | PIC-firmwareversie |
| `otgw-pic/picavailable` | `"ON"` / `"OFF"` | PIC aanwezig |
| `otgw-pic/boiler_connected` | `"ON"` / `"OFF"` | Ketelverbinding |
| `otgw-pic/thermostat_connected` | `"ON"` / `"OFF"` | Thermostaatverbinding |
| `otgw-pic/gateway_mode` | `"ON"` / `"OFF"` | Gateway-modus actief |
| `otgw-pic/otgw_connected` | `"ON"` / `"OFF"` | Seriele verbinding met PIC |

**OT Direct-info (alleen in OT-Direct-modus)**:

| Onderwerp | Beschrijving |
|-----------|-------------|
| `otgw-otdirect/available` | OT-direct hardware aanwezig |
| `otgw-otdirect/mode` | Bedrijfsmodus (gateway, monitor, bypass, master, loopback) |
| `otgw-otdirect/bypass` | Bypass-relais actief |
| `otgw-otdirect/thermostat_connected` | Thermostaatframe ontvangen binnen timeout |
| `otgw-otdirect/schedule_active` | Aantal actieve schema-items |
| `otgw-otdirect/overrides_active` | Aantal actieve write-overrides |
| `otgw-otdirect/boiler_connected` | Ketel OT-bus actief |
| `otgw-otdirect/ot_online` | OT seriele bus actief |

In PIC-gatewaymodus wordt alleen `otgw-otdirect/available` gepubliceerd met waarde `"OFF"`.

**OpenTherm numerieke waarden** (bij ontvangst):

| Onderwerp | Eenheid | Beschrijving |
|-----------|---------|-------------|
| `controlsetpoint` | C | Aanvoertemperatuur setpoint |
| `roomsetpoint` | C | Kamersetpoint |
| `roomtemperature` | C | Kamertemperatuur |
| `boilertemperature` | C | Ketelwatertemperatuur |
| `returnwatertemperature` | C | Retourwatertemperatuur |
| `dhwtemperature` | C | Warmwatertemperatuur |
| `dhwsetpoint` | C | Warmwater setpoint |
| `maxchwatersetpoint` | C | Maximale CV-watertemperatuur |
| `outsidetemperature` | C | Buitentemperatuur |
| `chwaterpressure` | bar | CV-waterdruk |
| `relmodlvl` | % | Relatief modulatieniveau |
| `maxrelmodlvl` | % | Maximaal modulatieniveau |
| `exhaust_temperature` | C | Uitlaattemperatuur |
| `boiler_fan_speed` | rpm | Ventilatortoerental |
| `electrical_current_burner_flame` | uA | Vlamsignaalstroom |
| `dhw_flowrate` | l/min | Warmwaterdebiet |

**OpenTherm statusvlaggen** (bericht-ID 0):

| Onderwerp | Waarden | Beschrijving |
|-----------|---------|-------------|
| `flamestatus` | `"ON"` / `"OFF"` | Vlam actief |
| `chmodus` | `"ON"` / `"OFF"` | CV actief |
| `dhwmode` | `"ON"` / `"OFF"` | Warmwater actief |
| `chenable` | `"ON"` / `"OFF"` | CV-vrijgave door thermostaat |
| `faultindicator` | `"ON"` / `"OFF"` | Storingsmelding |
| `diagnosticindicator` | `"ON"` / `"OFF"` | Diagnostische indicator |
| `status_master` | tekst | Volledige master-statusweergave |
| `status_slave` | tekst | Volledige slave-statusweergave |

**SAT-onderwerpen** (elke 30 s, wanneer SAT actief is):

| Onderwerp | Retained | Beschrijving |
|-----------|----------|-------------|
| `sat/mode` | ja | Bedrijfsmodus (`off`, `continuous`, `pwm`) |
| `sat/active` | ja | Controller actief |
| `sat/setpoint` | ja | Aanvoertemperatuur setpoint (C) |
| `sat/target` | ja | Gewenste kamertemperatuur (C) |
| `sat/climate_target` | ja | Doel op de Home Assistant-thermostaatkaart: SAT's doel met SAT aan, het thermostaat-setpoint (TrSet) met SAT uit (°C). Ook gepubliceerd met SAT uit (TASK-1979) |
| `sat/climate_current` | ja | Kamertemperatuur op de thermostaatkaart: de temperatuur waarop SAT regelt met SAT aan, de kamertemperatuur van de thermostaat (Tr) met SAT uit (°C). Ook gepubliceerd met SAT uit (TASK-1979) |
| `sat/heating_curve` | ja | Verwarmingscurve berekende waarde (C) |
| `sat/pid_output` | ja | PID-output = curve + P + I + D |
| `sat/error` | nee | PID-fout = doel - kamertemperatuur (C) |
| `sat/pid_p` | nee | Proportionele PID-term |
| `sat/pid_i` | nee | Integrerende PID-term |
| `sat/pid_d` | nee | Differentierende PID-term |
| `sat/room_temp` | nee | Gemeten kamertemperatuur (C) |
| `sat/outside_temp` | nee | Buitentemperatuur (C) |
| `sat/boiler_status` | nee | Ketelstatuscode (0=Uit ... 14=Koeling) |
| `sat/flame_status` | nee | Vlamstatus (`healthy`, `short_cycling`, ...) |
| `sat/cycle_class` | nee | Cyclusclassificatie (`good`, `overshoot`, ...) |
| `sat/safety_tripped` | ja | Veiligheidsuitschakeling actief |
| `sat/ot_link_lost` | ja | `"true"` zolang SAT 30 s geen ketelantwoord heeft gezien (TASK-1365) |
| `sat/no_ignition` | ja | `"true"` zolang CV 180 s gevraagd is zonder vlam (TASK-1882, alleen een melding) |
| `sat/heating_failure` | ja | `"true"` na 15 min op het maximum met een kamerstijging < 0,5 C (TASK-1882, alleen een melding) |
| `sat/outside_temp_missing` | ja | `"true"` zolang SAT geen buitentemperatuur heeft die jonger is dan 1 uur (TASK-1390) |
| `sat/flow_temp_missing` | ja | `"true"` zolang de aanvoertemperatuur van de ketel (MsgID 25) Data-Invalid of ouder dan 60 s is (ADR-333) |
| `sat/confirm_state` | ja | Stand van de bevestigingstermijn: `"off"`, `"inactive"`, `"waiting"`, `"ok"` of `"expired"`. Bij `"expired"` heeft SAT zichzelf uitgezet omdat de regelaar van buiten niet meer bevestigde (ADR-439) |
| `sat/stop_reason` | ja | `"confirmation_missing"` na zo'n stop, anders `"none"` |
| `sat/pressure` | nee | CV-systeemdruk, glad (bar) |
| `sat/pressure_alarm` | nee | Druk-alarm actief |
| `sat/power` | nee | Geschat ketelvermogen (kW) |
| `sat/energy_total` | ja | Cumulatieve energie (kWh, voor HA-energiedashboard) |
| `sat/curve_recommendation` | nee | Verwarmingscurve-aanbeveling |
| `sat/preset_comfort` | ja | Comfort-voorinstelling (C) |
| `sat/preset_eco` | ja | Eco-voorinstelling (C) |
| `sat/preset_away` | ja | Afwezig-voorinstelling (C) |
| `sat/preset_sleep` | ja | Slaap-voorinstelling (C) |
| `sat/thermal_coeff` | ja | Geleerde thermische afname-coefficient |
| `sat/window_open` | nee | Raamopendetectie |
| `sat/solar_gain` | nee | Zonne-opbrengstcompensatie actief |
| `sat/summer_active` | nee | Zomer-simmeronderdrukking actief |

Aanvullende settings echo topics, BLE-sensoronderwerpen en multi-zone-onderwerpen zijn gedocumenteerd in `docs/api/MQTT.md`, sectie "SAT (Smart Autotune Thermostat)".

**Dallas temperatuursensoren**:

| Onderwerp | Eenheid | Beschrijving |
|-----------|---------|-------------|
| `{sensor_adres}` | C | Temperatuur per sensoradres (bijv. `28FF64D1841703F1`) |

**S0-pulsteller**:

| Onderwerp | Eenheid | Beschrijving |
|-----------|---------|-------------|
| `s0pulsecount` | - | Pulsen in huidig interval |
| `s0pulsecounttot` | - | Totaal aantal pulsen |
| `s0powerkw` | kW | Berekend vermogen |

**Ruw OpenTherm-bericht (optioneel)**:

Wanneer `mqttotmessage` is ingeschakeld:

| Onderwerp | Beschrijving |
|-----------|-------------|
| `otmessage` | Ruw OpenTherm-frame zoals ontvangen van de PIC |

#### Geabonneerde onderwerpen (commando's)

De firmware abonneert op `{TopTopic}/set/{UniqueId}/#`. Het laatste segment na `set/{UniqueId}/` bepaalt het commando; `handleMQTTcallback()` routeert elke match naar het juiste OTGW PIC-commando of de interne handler.

**Directe besturingscommando's (snelle referentie):**

Publiceer een platte-tekstpayload naar deze topics. Deze tabel is een snelle referentie voor de meest gebruikte commandotopics; de gezaghebbende lijst staat in `docs/api/MQTT.md`.

| Onderwerpsuffix | Voorbeeld payload | OT-commando | Beschrijving |
|----------------|-------------------|-------------|-------------|
| `command` | `"TT=20.5"` | (rauw) | Ruw OTGW-commando |
| `setpoint` | `"20.5"` | `TT=20.5` | Tijdelijk kamersetpoint |
| `constant` | `"20.5"` | `TC=20.5` | Constant kamersetpoint |
| `outside` | `"12.0"` | `OT=12.0` | Buitentemperatuur |
| `hotwater` | `"1"` / `"0"` / `"P"` | `HW=...` | Warmwater aan/uit/puls |
| `gatewaymode` | `"1"` / `"0"` | `GW=...` | Gateway/monitor-modus |
| `maxchsetpt` | `"80"` | `SH=80` | Max. CV-watertemperatuur |
| `maxdhwsetpt` | `"60"` | `SW=60` | Max. warmwatertemperatuur |
| `maxmodulation` | `"100"` | `MM=100` | Max. modulatieniveau |
| `ctrlsetpt` | `"55"` | `CS=55` | Aanvoersetpoint direct |
| `chenable` | `"1"` / `"0"` | `CH=...` | CV-vrijgave |
| `coolingenable` | `"1"` / `"0"` | `CE=...` | Koeling vrijgave |
| `summermode` | `"1"` / `"0"` | `SM=...` | Zomermodus (opgeslagen in flash) |
| `outside_temp` | `"8.0"` | `OT=8.0` | Buitentemperatuur (alias van `outside`) |
| `setback` | `"15.0"` | `SB=15.0` | Setback-temperatuur |
| `ventsetpt` | `"50"` | `VS=50` | Ventilatie-setpoint |
| `temperaturesensor` | `"O"` / `"R"` | `TS=O` / `TS=R` | Temperatuursensorfunctie (outside / return) |
| `addalternative` / `delalternative` | `"34"` | `AA=…` / `DA=…` | OT-MsgID toevoegen aan/verwijderen uit alternatieve-rotatie |
| `unknownid` / `knownid` | `"34"` | `UI=…` / `KI=…` | MsgID als onbekend / bekend markeren |
| `priomsg` | `"5"` | `PM=5` | Prioriteitsbericht instellen |
| `setresponse` / `clearrespons` | `"18:1,230"` / `"18"` | `SR=…` / `CR=…` | Stored response zetten / wissen |
| `resetcounter` | `"HBS"` | `RS=HBS` | Een ketelteller resetten (`HBS`, `HBH`, `HPS`, `HPH`, `WBS`, `WBH`, `WPS`, `WPH`); elke andere waarde wordt geweigerd |
| `gpioa` / `gpiob` | `"0".."7"` | `GA=…` / `GB=…` | GPIO A/B functie instellen |
| `leda`..`ledf` | letter | `LA=…`..`LF=…` | LED A..F functie (B/C/E/F/H/M/O/P/R/T/W/X) |
| `resetgateway` | (genegeerd) | hardware-reset | PIC hardware-resetten (payload genegeerd) |

Let op: Commando's worden alleen verwerkt wanneer een OT-interface (PIC of OTDirect) beschikbaar is. Zonder interface worden MQTT-commando's in de standaard-debugstream zichtbaar gemaakt en daarna verwijderd (niet langer stilletjes gedropt; zie commit 5571d9b7).

**SAT-commando's:**

Onderwerp: `{TopTopic}/set/{UniqueId}/sat/<commando>`. Commandonamen zijn niet hoofdlettergevoelig; een onbekend commando wordt genegeerd.

| Onderwerpsuffix | Payload | Beschrijving |
|----------------|---------|-------------|
| `sat/target` | `"21.0"` (5 tot 30) | Doeltemperatuur van de kamer instellen (°C) |
| `sat/climate_target` | `"21.5"` (5 tot 30) | Doeltemperatuur van de Home Assistant-thermostaatkaart (°C). Met SAT aan stelt het SAT's doel in, zoals `sat/target` (en kiest een preset met dezelfde temperatuur); met SAT uit stuurt het `TT=<waarde>`, zoals voorheen (TASK-1979) |
| `sat/indoor_temp` | `"20.8"` | Externe kamertemperatuur doorgeven (°C); 5 minuten geldig, dus herhaal de waarde |
| `sat/outdoor_temp` | `"7.5"` | Externe buitentemperatuur doorgeven (°C) |
| `sat/pv_surplus_w` | `"1500"` (0 tot 50000) | PV-overschot (W) doorgeven voor PV-boost |
| `sat/enabled` | `"true"` / `"false"` (ook `"on"` / `"off"`, `"1"` / `"0"`) | SAT in- of uitschakelen |
| `sat/control_mode` | `"continuous"` / `"pwm"` / `"auto"` (of `"1"` / `"2"` / `"0"`) / `"off"` | Genegeerd sinds deze versie: SAT kiest zelf tussen continu en PWM en het commando schrijft alleen een logregel (zodat Home Assistant-automatiseringen die het sturen niet breken). `"off"` zet SAT nog steeds uit, net als `sat/enabled` 0 |
| `sat/preset` | `"comfort"` / `"eco"` / `"away"` / `"sleep"` / `"activity"` / `"home"` / `"none"` | Voorinstelling activeren; `"none"` wist de voorinstelling |
| `sat/weather_lat` | `"52.3702"` (-90 tot 90) | Breedtegraad van de weerlocatie instellen; alles behalve één getal binnen het bereik wordt genegeerd. De status staat retained op `sat/weather_lat` |
| `sat/weather_lon` | `"4.8952"` (-180 tot 180) | Lengtegraad van de weerlocatie instellen; zelfde regel. De status staat retained op `sat/weather_lon` |
| `sat/heating_mode` | `"comfort"` / `"eco"` | Verwarmingsmodus instellen |
| `sat/sun_elevation` | `"32.5"` (-90 tot 90) | Zonhoogte (graden) doorgeven |
| `sat/window` | `"open"` / `"on"` / `"1"` = open, al het andere = dicht | Raamstand instellen (alleen gebruikt als raamdetectie aanstaat) |
| `sat/valves_open` | `"true"` / `"1"` / `"open"` = open, al het andere = dicht | Doorgeven of de TRV-kleppen open staan |
| `sat/reset_integral` | (genegeerd) | PID-integraal resetten |
| `sat/flush` | (genegeerd) | Kortstondige data wissen (PID-integraal en cyclusvenster) |
| `sat/confirm` | `"1"`, niet retained | De externe regeling beslist nog: de bevestigingsperiode van SAT begint opnieuw (ADR-439). Een retained bericht wordt geweigerd; het zet SAT nooit aan |
| `sat/area/{0-3}` | `"20.5"` | Gebiedstemperatuur doorgeven (multi-area modus) |
| `sat/zone/{1-4}/room_temp` | `"20.5"` (-10 tot 50) | Kamertemperatuur van een zone doorgeven |
| `sat/zone/{1-4}/setpoint` | `"21.0"` (5 tot 30) | Setpoint van een zone instellen |

De onderstaande commando's geven de payload ongewijzigd door aan de genoemde instelling, dezelfde instelling die `POST /api/v2/settings` schrijft. De wijziging wordt in flash opgeslagen:

| Onderwerpsuffix | Instelling |
|----------------|-----------|
| `sat/pwm_switch_margin` | `SATpwmswitchmargin` |
| `sat/heating_system` | `SATsystem` |
| `sat/manufacturer` | `SATmanufacturer` |
| `sat/max_modulation` | `SATmaxmodulation` |
| `sat/dhw_setpoint` | `SATdhwsetpoint` |
| `sat/max_setpoint` | `SATmaxsetpoint` |
| `sat/dhw_enabled` | `SATdhwenabled` |
| `sat/dhw_enable` | `SATdhwenable` |
| `sat/interval` | `SATinterval` |
| `sat/push_setpoint` | `SATpushsetpoint` |
| `sat/follow_thermostat` | `SATfollowthermostat` |
| `sat/curve_self_tune` | `SATcurveselftune` |
| `sat/fireplace_mode` | `SATfireplace` |
| `sat/mqtt_fallback` | `SATmqttfallback` |
| `sat/external_temp` | `SATexternaltemp` |
| `sat/flame_off_offset` | `SATflameoffset` |
| `sat/min_start_setpoint` | `SATminstartsetpoint` |
| `sat/overshoot_protection` | `SATovershootprotection` |
| `sat/flow_offset` | `SATflowoffset` |
| `sat/summer_simmer` | `SATsummersimmer` |
| `sat/summer_threshold` | `SATsummerthreshold` |
| `sat/summer_min_hours` | `SATsummerminhours` |
| `sat/simulation` | `SATsimulation` |
| `sat/ble_enable` | `SATbleenable` |
| `sat/ble_failover` | `SATblefailover` |
| `sat/ble_mac` | `SATblemac` |
| `sat/room_source` | `SATroomsource` |
| `sat/ble_interval` | `SATbleinterval` |
| `sat/preset_sync` | `SATpresetsync` |
| `sat/preset_sync_topic` | `SATpresetsynctopic` |
| `sat/multi_area` | `SATmultiarea` |
| `sat/multi_area_count` | `SATmultiareacount` |
| `sat/heating_curve_coeff` | `SATcoefficient` |
| `sat/mod_sup_delay` | `SATmodsupdelay` |
| `sat/mod_sup_offset` | `SATmodsupoffset` |
| `sat/boiler_capacity` | `SATboilercapacity` |
| `sat/dhw_capacity` | `SATdhwcapacity` |
| `sat/boiler_min_power` | `SATboilerminpower` |
| `sat/target_temp_step` | `SATtempstep` |
| `sat/min_pressure` | `SATminpressure` |
| `sat/max_pressure` | `SATmaxpressure` |
| `sat/max_pressure_drop` | `SATmaxpressdrop` |
| `sat/preset_comfort` | `SATpresetcomfort` |
| `sat/preset_eco` | `SATpreseteco` |
| `sat/preset_away` | `SATpresetaway` |
| `sat/preset_sleep` | `SATpresetsleep` |
| `sat/preset_activity` | `SATpresetactivity` |
| `sat/preset_home` | `SATpresethome` |
| `sat/solar_gain` | `SATsolargain` |
| `sat/window_detection` | `SATwindowdetect` |
| `sat/sensor_max_age` | `SATsensormaxage` |
| `sat/error_monitoring` | `SATerrormon` |
| `sat/cycles_per_hour` | `SATcyclesperhour` |
| `sat/after_stop` | `SATafterstop` |
| `sat/valve_offset` | `SATvalveoffset` |
| `sat/solar_freeze_integral` | `SATsolarfreezeint` |
| `sat/zone_count` | `SATzonecount` |
| `sat/zone_timeout_s` | `SATzonetimeout` |
| `sat/solar_min_elevation` | `SATsolarminelev` |
| `sat/flush_threshold_h` | `SATflushtreshold` |
| `sat/pv_boost_enabled` | `SATpvboostenabled` |
| `sat/pv_boost_threshold_w` | `SATpvboostthresholdw` |
| `sat/pv_boost_hold_s` | `SATpvboostholds` |
| `sat/pv_boost_delta_c` | `SATpvboostdeltac` |
| `sat/pv_boost_max_indoor_c` | `SATpvboostmaxindoorc` |
| `sat/pv_boost_max_duration_min` | `SATpvboostmaxdurationmin` |
| `sat/pv_surplus_max_age` | `SATpvsurplusmaxage` |

**Gateway-commando's (elk bord)**, onder `{TopTopic}/set/{UniqueId}/otgw/`:

| Onderwerpsuffix | Payload | Beschrijving |
|----------------|---------|-------------|
| `otgw/reset_water_total` | (willekeurig) | Warmwatertotaal op 0 zetten (gelijk aan `POST /api/v2/otgw/reset_water_total`). Publiceer zonder retain-vlag: een reset die binnenkomt als bewaard bericht, dat de broker na elke herverbinding uitdeelt, wordt genegeerd. |

#### Brongescheiden onderwerpen (optioneel)

Wanneer `settings.mqtt.bSeparateSources = true`, worden OpenTherm-waarden aanvullend gepubliceerd met een sibling-suffix-shape (ADR-097):

```
{TopTopic}/value/{UniqueId}/{label}_thermostat   (wat de thermostaat stuurde of ontving)
{TopTopic}/value/{UniqueId}/{label}_boiler        (wat de ketel ontving of stuurde)
```

Sibling-suffix-namen (`<label>_<source>`) vervangen de oudere subtopic-shape zodat het HA-discovery `state_topic`-regex aan een enkel segment blijft gebonden. Er bestaat geen `_gateway`- of `_answer`-topic. Een door de gateway vervangen schrijfbericht (R-prefix) gaat naar `_boiler`; een gateway-antwoord (A-prefix) gaat naar `_thermostat`, en ook naar `_boiler` als het een proxy-antwoord is zonder ketelantwoord erachter (ADR-103). Een gateway-override zie je dus als verschil tussen `_thermostat` en `_boiler`.

Dit maakt het mogelijk om te onderscheiden wat de thermostaat vroeg en wat de ketel ontving.

#### Zelfbeschrijvende onderwerpnamen (ADR-106, standaard in 2.0.0)

Uitgebrachte 2.0.0-firmware publiceert OpenTherm-waarden onder zelfbeschrijvende onderwerpnamen: het label bevat de OT-semantische rol en eenheid (bijvoorbeeld `tboiler_c`, `controlsetpoint_c`, `chmodus`, `flame_status`). De korte legacy-namen uit de 1.4.x-lijn (`boilertemperature`, `controlsetpoint`, …) blijven beschikbaar via de toggle `settings.mqtt.bUseLegacyOtTopics = true` voor gebruikers die hun dashboards of automatiseringen niet kunnen migreren. Dit is een breaking change voor verse installaties; de toggle is het ondersteunde downgradepad.

#### HA-Core alias-topics (ADR-105, opt-in)

Wanneer `settings.mqtt.bHaCoreAliasEnable = true`, worden 37 aanvullende topic-aliassen gepubliceerd onder namen die overeenkomen met de Home Assistant Core `opentherm_gw`-integratie. Dit geeft gebruikers die migreren van die integratie drop-in-compatibiliteit voor bestaande automatiseringen. De aliassen zijn pure mirrors; firmware-side semantiek blijft ongewijzigd.

#### Home Assistant Auto-Discovery

Wanneer `mqtthadiscovery` is ingeschakeld, publiceert de firmware discovery-payloads naar het `homeassistant/`-prefix (configureerbaar via `mqtthaprefix`).

##### Discovery Drip Publisher

Discovery gebruikt een asynchrone bitmap-gestuurde drip publisher. In plaats van alle 200+ entity-configuraties in een burst te verzenden:

1. Bericht-ID's worden als "pending" gemarkeerd in een bitmap.
2. Vanuit de hoofdlus wordt per interval (normaal 2 seconden) een discovery-bericht gepubliceerd.
3. Bij weinig vrij geheugen (< 8000 bytes) wordt het interval vertraagd.
4. Bij voldoende geheugen keert het interval terug naar normaal.

##### Just-in-time discovery (TASK-578)

De 2.0.0-firmware publiceert OT-waarde-discovery-configs uitsluitend wanneer de bijbehorende MsgID minstens een keer op de bus is waargenomen. De drip-publisher loopt door alle bekende ID's, maar voegt een ID pas toe aan de pending-bitmap nadat `msglastupdated[id]` is gezet. Dit elimineert het eerdere gedrag waarbij entities werden geadverteerd voor MsgID's die de ketel nooit uitwisselt; de HA-entitylijst sluit nu aan op wat het apparaat daadwerkelijk rapporteert.

Discovery wordt geactiveerd:
- Bij firmware-opstart of MQTT-instellingswijziging (alle in aanmerking komende ID's pending).
- Bij aanroep van `POST /api/v2/otgw/discovery` of `POST /api/v2/discovery/republish` (alle in aanmerking komende ID's pending).
- Wanneer Home Assistant `"online"` stuurt naar `homeassistant/status` na offline te zijn geweest, mits de broker-restart-heuristiek (ADR-100) geen sessieverlies meldt.
- Wanneer een nieuw MsgID voor het eerst na opstart wordt waargenomen (single-ID JIT-publicatie).

**Integratie-opmerking:** Na het activeren van discovery verschijnen entiteiten geleidelijk in Home Assistant gedurende enkele minuten. Dit is normaal gedrag.

Discovery-payloads bevatten apparaat-metadata, entiteitnamen, meeteenheid, device class, state topics en een availability topic. De `availability`-referentie is gekoppeld aan de MQTT-clientverbinding (ADR-102), niet aan OT-bus-liveness; HA markeert entities alleen als `unavailable` wanneer de firmware echt los van de broker is.

Discovery-sjablonen zijn gecompileerd in PROGMEM (flash-geheugen) tijdens het bouwen vanuit het `mqttha.cfg`-bestand, waardoor LittleFS I/O tijdens discovery-publicatie wordt geelimineerd.

Pending-state-fan-out voor retained sensors (cycle class, flame status, OEM fault code) wordt niet langer gehinderd door de 250 ms rate-gate (ADR-104); first-seen-waarden bereiken HA in de eerste publish-lus.

#### Retain-vlaggen samenvatting

| Type onderwerp | Retained |
|---------------|----------|
| Geboorte/LWT (`{naamruimte}`) | Ja |
| Firmwareinfo | Ja |
| PIC-info | Ja |
| OT Direct-info | Ja |
| OpenTherm numerieke waarden | Ja |
| SAT setpoints, modus, health-vlaggen | Ja |
| SAT PID-termen, temperaturen (vluchtig) | Nee |
| S0-pulsteller | Ja |
| Uptime, fouten | Nee |

---

### 9.5 Telnet-debugprotocol

#### Verbinding

```bash
telnet <ip-adres> 23
# of:
nc <ip-adres> 23
```

Geen authenticatie. Alleen beschikbaar op het lokale netwerk (LAN-vertrouwensmodel). De debug-uitvoer is alleen-lezen; de Telnet-verbinding accepteert geen commando's.

#### Uitvoerformaat

De Telnet-server (poort 23) streamt alle debuguitvoer die via `DebugTln()`, `DebugT()` en `DebugTf()` wordt gegenereerd. Dit omvat:

- Opstartberichten (WiFi-verbinding, MQTT-verbinding, NTP-synchronisatie)
- Inkomende en uitgaande OTGW-seriele berichten
- MQTT-publicaties en -abonnementen
- REST API-verzoeken (wanneer `bRestAPI` debug-vlag actief is): methode, URI, HTTP-statuscode, geselecteerd routesegment en totale handler-wandkloktijd in milliseconden
- SAT-regelkringuitvoer: setpointberekening, PID-termen, ketelstatus
- Timer-gebeurtenissen en achtergrondtaken
- Storings- en waarschuwingsmeldingen
- Heap-statistieken

**Voorbeeld van typische uitvoer:**
```
[MQTT] Verbonden met broker 192.168.1.10:1883
[OT]   T80000200 (ID:0 Master status)
[OT]   B40000200 (ID:0 Boiler Ack)
[MQTT] Publiceer boilertemperature = 55.25
[SAT]  Control loop: Tr=20.5 Tboiler=62.3 setpoint=43.1 error=0.50
REST GET /api/v2/health => 200 v2/health 12ms
REST POST /api/v2/otgw/commands => 202 v2/otgw 4ms
```

Het laatste getal is de tijd doorgebracht in de handler, gemeten van URI-parse tot responsflush. Handig om trage eindpunten of flash-/LittleFS-onderbrekingen op te sporen zonder externe profiler.

#### Debug-vlaggen

| Vlag | Categorie | Standaard |
|------|---------|---------|
| `bOTmsg` | OpenTherm-berichten | aan |
| `bMQTT` | MQTT-verkeer | uit |
| `bRestAPI` | REST API-verzoeken | uit |
| `bSensors` | Dallas-sensorscan | uit |
| `bSAT` | SAT-regelkring | aan |
| `bOTDirect` | OTDirect frame-afhandeling | aan |
| `bMQTTGate` | MQTT publish-gating en value-change deduplicatie | uit |

Debug-vlaggen kunnen tijdens runtime worden in-/uitgeschakeld via de REST API of het web-UI. Hoogfrequente vlaggen (`bMQTT`, `bRestAPI`) dienen in normaal gebruik uitgeschakeld te blijven.

#### Let op: seriele poort

De UART is na initialisatie exclusief in gebruik voor PIC-communicatie. `Serial.print()` is na de initialisatiefase **verboden** in de broncode. Alle debuguitvoer gaat uitsluitend via Telnet.

#### TCP-seriebrug (poort 25238)

Een apart TCP-socket op poort 25238 biedt toegang tot de ruwe OTGW-seriestream. Dit is bedoeld voor tools als OTmonitor die directe protocoltoegang nodig hebben:

```bash
nc otgw2.local 25238
```

De uitvoer bestaat uit onverwerkte ASCII-regels van de PIC: regels als `T80000200`, `B4001FF04`, `R4001FF04`. Via deze poort kunnen ook ruwe PIC-commando's worden verstuurd.

---

### 9.6 Poortreferentie

| Poort | Protocol | Dienst |
|-------|----------|--------|
| 80 | TCP (HTTP) | Web-UI, REST API v2, bestandsserver |
| 81 | TCP (WebSocket) | Live OT-logstream, realtime-grafieken |
| 23 | TCP (Telnet) | Debug-console (alleen-lezen) |
| 25238 | TCP (raw) | TCP-seriebrug naar OTGW PIC |
| 1883 | TCP (MQTT) | MQTT-brokerverbinding (uitgaand) |
| 123 | UDP (SNTP) | NTP-tijdsynchronisatie (uitgaand) |
| 5353 | UDP (mDNS) | `otgw2.local` naamresolutie |
| 5355 | UDP (LLMNR) | Windows naamresolutie |
