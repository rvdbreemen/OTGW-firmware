## Hoofdstuk 4: Home Assistant-integratie

### Vereisten

Voor de integratie van OTGW-firmware met Home Assistant heeft u nodig:

- **Een werkende MQTT-broker** op uw thuisnetwerk. De meest gebruikte optie is de Mosquitto MQTT-broker als Home Assistant add-on.
- **De Home Assistant MQTT-integratie** geconfigureerd en verbonden met diezelfde broker.
- **OTGW-firmware geconfigureerd** met het IP-adres (of hostnaam) van de broker en optioneel inloggegevens.

Home Assistant zelf is niet vereist voor de basisfunctionaliteit van de firmware (MQTT-publicatie werkt ook zonder HA), maar is het primaire integratieplatform waarvoor auto-discovery is ontworpen.

---

### MQTT-broker instellen

#### Mosquitto als Home Assistant add-on (aanbevolen)

Als u Home Assistant OS of Home Assistant Supervised gebruikt, kunt u Mosquitto installeren als officiële add-on:

1. Ga in Home Assistant naar **Instellingen > Add-ons > Add-on Store**.
2. Zoek naar **Mosquitto broker** en klik op **Installeren**.
3. Start de add-on. Ga naar de tab **Configuratie** en voeg een gebruiker toe:

```yaml
logins:
  - username: otgw
    password: uw-wachtwoord
```

4. Sla op en herstart de add-on.
5. Ga naar **Instellingen > Apparaten en services > MQTT** en controleer de broker-verbinding.

Het IP-adres van de broker is in dit geval het IP-adres van uw Home Assistant-server. De standaard TCP-poort is `1883`.

#### Externe MQTT-broker

Als u al een zelfstandige Mosquitto-installatie, EMQX, HiveMQ of een andere broker heeft, gebruik dan het IP-adres en de inloggegevens van die broker. Zorg dat de OTGW en Home Assistant dezelfde broker gebruiken.

---

### Firmware configureren voor MQTT

1. Open de webinterface van de OTGW (`http://otgw2.local/`).
2. Ga naar **Instellingen > MQTT**.
3. Vul de volgende velden in:

| Veld | Waarde | Voorbeeld |
|---|---|---|
| Broker | IP of hostnaam van de MQTT-broker | `192.168.1.10` |
| Poort | TCP-poort (standaard 1883) | `1883` |
| Gebruikersnaam | MQTT-gebruikersnaam (optioneel) | `otgw` |
| Wachtwoord | MQTT-wachtwoord (optioneel) | `uw-wachtwoord` |
| TopTopic | Bovenste namespace voor alle topics | `OTGW` |
| UniqueID | Uniek apparaat-ID in topics | `otgw-{MAC}` |
| HA Discovery | Aanvinken voor auto-discovery | aangevinkt |
| HA Prefix | Auto-discovery topic-prefix | `homeassistant` |
| Device Manufacturer | Fabrikant in HA device block | `NodoShop` |
| Device Model | Modelnaam in HA device block | `OTGW` |
| Separate Sources | Per-bron sibling-topics publiceren (`<topic>_thermostat`, `<topic>_boiler`) naast het canonieke topic (ADR-097). Canonieke entiteit blijft altijd actief. | uit |
| Legacy OT topic layout | Wanneer uit (standaard): publiceer de nieuwe zelfbeschrijvende binary_sensor-labels. Wanneer aan: publiceer de legacy OT-spec-labels. Wederzijds uitsluitend (nooit beide tegelijk). Zie sectie "MQTT topic-structuur". | uit |

4. Klik op **Opslaan**.

De velden Device Manufacturer en Device Model zijn nieuw in 2.0.0 en instelbaar, zodat dezelfde firmware passend bij de hardware waarop hij draait gelabeld wordt in Home Assistant (**Instellingen > Apparaten en services > MQTT > OTGW**). Als verwijzing naar de oorsprong van het project wordt het topic `otgw-pic/designer` altijd gepubliceerd met de waarde `Schelte Bron`, ter credit aan de auteur van de originele PIC-firmware.

De firmware verbindt onmiddellijk met de broker en publiceert het geboorte-bericht (`online`). Daarna beginnen de auto-discovery payloads te verschijnen.

---

### MQTT-publicatiefilter (intervalpoort)

Standaard publiceert de firmware elke OpenTherm-waarde zodra die ontvangen wordt. Op drukke installaties kunnen dit tientallen berichten per seconde zijn. De instelling `MQTT Interval` maakt het mogelijk het berichtenverkeer te beperken.

#### Hoe het werkt

De instelling `MQTT Interval` (instellingenpagina, veld `iInterval`) bepaalt wanneer een waarde gepubliceerd wordt:

| Waarde `iInterval` | Publiceergedrag |
|---|---|
| `0` (standaard) | Publiceer bij elk ontvangen bericht, geen filtering |
| `> 0` (seconden) | Publiceer alleen als: de waarde voor het eerst gezien wordt (`firstSeen`), de waarde veranderd is ten opzichte van de vorige publicatie (`valueChanged`), of het ingestelde interval verstreken is (`intervalElapsed`) |

Met een interval van 60 seconden wordt een stabiele keteltemperatuur maximaal eenmaal per minuut gepubliceerd. Een waarde die tussentijds verandert, wordt alsnog direct gepubliceerd.

Het interval geldt alleen voor OpenTherm-databerichten. SAT-topics, verbindingsstatus, versie-informatie en andere niet-OT-topics worden altijd gepubliceerd zodra ze wijzigen.

#### MQTT debuggen

Maak via telnet verbinding op poort 23. Er zijn twee afzonderlijke debug-schakelaars voor MQTT:

| Toets | Vlag | Wat het logt |
|---|---|---|
| `3` | `bMQTT` | MQTT module-trace: verbinden, subscriben, publiceren, discovery, fouten |
| `g` | `bMQTTGate` | Per-bericht-beslissingen van het publicatiefilter |

Schakel `g` in om te zien waarom een bericht wel of niet door het publicatiefilter komt:

```
MQTT gate id=25 src=S slot=25 prev=0x0000 curr=0x0510 first=true changed=true interval=false last=0 now=42 => publish [tracked update]
MQTT gate id=25 src=S slot=25 prev=0x0510 curr=0x0510 first=false changed=false interval=false last=42 now=71 => skip [suppressed by interval]
```

Schakel `3` in voor een hoger-niveau MQTT-trace bij het onderzoeken van verbindings-, subscriptie- of discovery-problemen. De twee vlaggen zijn onafhankelijk: de gate-log is volume-intensief, dus in de praktijk schakelt u die alleen kortstondig in tijdens het diagnosticeren van een specifieke sensor.

---

### MQTT topic-structuur

#### Publish topics (firmware → broker)

Alle gepubliceerde waarden staan onder de namespace:

```
{TopTopic}/value/{UniqueId}/{topic}
```

Met standaardinstellingen wordt dit:

```
OTGW/value/otgw-AABBCCDDEEFF/{topic}
```

Voorbeelden:

```
OTGW/value/otgw-AABBCCDDEEFF/boilertemperature        → "45.50"
OTGW/value/otgw-AABBCCDDEEFF/flamestatus              → "ON"
OTGW/value/otgw-AABBCCDDEEFF/roomtemperature          → "20.80"
OTGW/value/otgw-AABBCCDDEEFF/otgw-firmware/version    → "2.0.0"
```

De meeste waarden worden gepubliceerd met `retain = true`, zodat clients die later subscriben de laatste waarde meteen ontvangen.

#### Command topics (broker → firmware)

Opdrachten worden gestuurd naar:

```
{TopTopic}/set/{UniqueId}/{commando}
```

Voorbeelden:

```
OTGW/set/otgw-AABBCCDDEEFF/setpoint       → "21.5"
OTGW/set/otgw-AABBCCDDEEFF/hotwater       → "1"
OTGW/set/otgw-AABBCCDDEEFF/command        → "TT=21.00"
```

#### Geboorte- en LWT-berichten

| Topic | Waarde | Omschrijving |
|---|---|---|
| `{TopTopic}/value/{UniqueId}` | `online` | Gepubliceerd bij verbinden (retained) |
| `{TopTopic}/value/{UniqueId}` | `offline` | Gepubliceerd door broker bij verbindingsverlies (LWT, retained) |

Home Assistant gebruikt het `online`/`offline`-bericht om de beschikbaarheidsstatus van het apparaat bij te houden.

Vanaf 2.0.0 hoort dit topic uitsluitend bij het MQTT birth/LWT-mechanisme. De beschikbaarheid van HA-entiteiten volgt nu alleen de ESP-naar-broker-link; een stille OpenTherm-bus laat de HA-entiteiten niet meer als `unavailable` knipperen. De OT-bus-liveness wordt apart gepubliceerd onder `otgw_connected` (ADR-102).

#### Topic-naammodus (nieuw in 2.0.0, breaking change)

Volgens ADR-106 zijn 37 binary_sensor-labels standaard hernoemd naar zelfbeschrijvende namen. Voorbeelden:

| Legacy-label (vóór 2.0.0) | Nieuw standaardlabel |
|---|---|
| `dhw_present` | `supports_hot_water` |
| `cooling_config` | `supports_cooling` |
| `fault` | `fault_indication` |
| `centralheating` | `central_heating` |
| `domestichotwater` | `hot_water` |
| `vh_bypass_position` | `ventilation_bypass_position` |
| `solar_storage_slave_fault_indicator` | `solar_storage_fault` |

De volledige mapping staat in ADR-105 (Categorieën A, B en C). De nieuwe namen sluiten waar mogelijk aan op de `opentherm_gw`-integratie van Home Assistant core, zodat automatisaties zonder herschrijven blijven werken.

Om de legacy-labels terug te krijgen: schakel `Legacy OT topic layout` in onder de MQTT-instellingen (`MQTTuseLegacyOtTopics` op disk, `mqttuselegacyottopics` via REST). De twee modi zijn wederzijds uitsluitend: de firmware publiceert nooit zowel het nieuwe als het legacy-label voor dezelfde bit. Bij het omschakelen wordt op de achtergrond de retained discovery-set van de andere modus opgeruimd, zodat de broker schoon blijft.

Bij een verse upgrade vanaf een pre-ADR-106 build kunnen 37 stale retained legacy discovery-configs nog op uw broker blijven staan. Verhelp dit door (a) `Legacy OT topic layout` één keer aan en weer uit te zetten, of (b) handmatig op te schonen met `mosquitto_pub -t '<haPrefix>/binary_sensor/<gw>/<legacy_label>/config' -n -r`. De oude HA-entiteiten staan tot die opschoning op `unavailable`.

De 21 binary_sensor-labels zonder alias (`flame`, `cooling`, `low_water_pressure`, `air_pressure_fault`, `electric_production`, master-side enable-bits, enz.) blijven onder hun bestaande naam publiceren.

---

### Home Assistant auto-discovery

#### Hoe het werkt

OTGW-firmware implementeert de MQTT-auto-discovery van Home Assistant. De firmware publiceert discovery-payloads naar het geconfigureerde prefix (standaard `homeassistant/`).

Een discovery-payload is een JSON-bericht dat Home Assistant vertelt:
- Welk type entiteit het is (sensor, binary sensor, climate, switch, select, number)
- Wat de naam en het unieke ID zijn
- Op welk MQTT-topic de waarden worden gepubliceerd
- Op welk topic opdrachten kunnen worden gestuurd (voor climate, switch, select, number)
- Welke meeteenheid van toepassing is

Voorbeeld van een discovery-payload voor de aanvoertemperatuur:

```json
{
  "name": "Boiler flow temperature",
  "unique_id": "otgw-AABBCCDDEEFF_boilertemperature",
  "state_topic": "OTGW/value/otgw-AABBCCDDEEFF/boilertemperature",
  "unit_of_measurement": "°C",
  "device_class": "temperature",
  "availability_topic": "OTGW/value/otgw-AABBCCDDEEFF",
  "payload_available": "online",
  "payload_not_available": "offline",
  "device": { "identifiers": ["otgw-AABBCCDDEEFF"], "name": "OTGW", "manufacturer": "NodoShop", "model": "OTGW" }
}
```

#### Streaming discovery architectuur

Vanaf v2.0.0 gebruikt de firmware een streaming discovery pipeline (geïmplementeerd in `MQTTHaDiscovery.cpp`). Elke discovery-payload wordt on the fly opgebouwd door een kleine JSON-writer: een eerste pass meet de exacte lengte, een tweede pass schrijft de payload in een tijdelijke heap-buffer van die grootte (ongeveer 900 bytes in het slechtste geval), en de buffer wordt in één keer gepubliceerd en meteen weer vrijgegeven. Er blijft geen JSON-template op volle grootte in RAM staan, dus het heapgebruik blijft laag en kortstondig.

De streaming-functies (`streamSensorDiscovery`, `streamBinarySensorDiscovery`, `streamClimateDiscovery`, `streamNumberDiscovery`, `streamDallasSensorDiscovery`, `streamSatSwitchDiscovery`, `streamSatSelectDiscovery`) vervangen de eerdere PROGMEM-template aanpak. Streaming staat altijd aan; er is geen schakelaar om het uit te zetten.

Het oude bestand `mqttha.cfg` dat eerdere versies op LittleFS opsloegen, wordt niet meer tijdens runtime gebruikt. Het is gearchiveerd in `docs/archive/mqttha.cfg` en dient enkel nog als referentie voor de oorspronkelijke template-indeling.

#### Bitmap-gestuurde drip publisher (JIT, ADR-100)

Discovery is incrementeel en just-in-time. Een 256-bits "done" bitmap houdt bij welke OpenTherm message-ID's al een discovery-publicatie hebben gekregen. Twee entry points sturen de pipeline aan:

- `doAutoConfigure()` is voorbehouden aan het expliciete force-pad (telnet `F`, REST `POST /api/v2/otgw/discovery`). Het markeert elke OT-id pending en streamt ze allemaal.
- `doAutoConfigureMsgid(OTid)` werkt opportunistisch: zodra een OpenTherm-bericht met een bepaalde id binnenkomt op de bus, worden de bijbehorende discovery-items eenmalig gestreamd en wordt de bitmap-bit gezet zodat dezelfde id niet opnieuw publiceert. Zo wordt de discovery-set voor een specifieke ketel natuurlijk opgebouwd terwijl berichten gezien worden, in plaats van bij boot alle 256 mogelijke id's te dumpen.

Bij opstart worden alleen de niet-OT-entiteiten in de queue gezet (climate + DHW, number-entiteit voor buitentemperatuur-override, Dallas-sensoren, heap-stats); de OT-datasensoren verschijnen in HA zodra hun MsgID voor het eerst gezien wordt.

Twee pseudo-ID's worden gebruikt om niet-OT-entiteiten aan de bitmap op te hangen:

- ID `0` bevat de twee climate-entiteiten (thermostaat en DHW-control), de 15 SAT-switches en de SAT-select.
- ID `27` bevat de number-entiteit voor buitentemperatuur-override.

Dallas-sensoren hebben een eigen pad (`streamDallasSensorDiscovery`) omdat hun discovery afhankelijk is van het 1-Wire-adres dat pas tijdens runtime bekend wordt; ze worden via `configSensors()` gepubliceerd zodra die adressen beschikbaar zijn.

De PIC-temperatuursensor (Original OTGW, instelling **PIC temperature sensor**, standaard uit) wordt op dezelfde manier pas aangekondigd als er data is: de sensor `PIC_Temperature_Reading` (state-topic `otgw-pic/temperature_reading`, temperatuur in °C, op het Sensors-apparaat) verschijnt bij de eerste geldige meting. Een PIC zonder sensor antwoordt `-`, dan ontstaat er geen entity. Het is niet de diagnostische entity `PIC_Temp_Sensor`, die laat zien waarvoor de sensor dient (`O` buiten, `R` retourwater).

#### Heap-bescherming

Elke `stream*Discovery`-functie controleert de vrije heap (`STREAM_HEAP_MIN = 4000` bytes) voordat een payload opgebouwd wordt en geeft `false` terug als het geheugen te laag is. De drip-loop probeert het dan later opnieuw, wanneer het geheugen hersteld is. Zo blijft discovery doorlopen bij tijdelijke heap-druk zonder dat het apparaat crasht.

#### Wanneer wordt discovery opnieuw uitgevoerd?

De firmware publiceert discovery-configuraties opnieuw in de volgende situaties:

1. **Firmware-opstart.** De bitmap wordt gewist en de niet-OT-configs worden direct in de queue gezet. OT-configs publiceren JIT zodra MsgIDs binnenkomen.
2. **Top Topic gewijzigd.** Idem boot.
3. **MQTT-herverbinding na meer dan 5 minuten offline (broker-restart-heuristiek).** Wordt als een waarschijnlijke broker-restart behandeld: bitmaps worden gewist en niet-OT-configs opnieuw in de queue gezet; OT-configs publiceren JIT. Een korte herverbinding (≤ 5 minuten) doet niets, want de broker heeft de discovery-configs retained.
4. **Handmatig forceren.** Telnet `F` of `POST /api/v2/otgw/discovery` markeert elke OT-id pending zodat de volledige set opnieuw gestreamd wordt.

Een Home Assistant-herstart (`homeassistant/status → online`) triggert niet langer zelfstandig een re-publish. De broker bewaart de discovery-berichten retained, dus HA pikt ze direct op uit retained state.

#### Volledige discovery handmatig afdwingen

Druk in de telnet-debugconsole op `F` (hoofdletter). Dit wist de done-bitmap en verstuurt discovery voor elke entiteit opnieuw. Hetzelfde is te bereiken via de REST API:

```bash
curl -X POST http://otgw2.local/api/v2/otgw/discovery
```

---

### Auto-ontdekte entiteiten

#### Sensoren (selectie)

| Entiteitnaam | Topic (suffix) | Eenheid | Omschrijving |
|---|---|---|---|
| Boiler aanvoertemperatuur | `boilertemperature` | °C | CH aanvoertemperatuur |
| Retourtemperatuur | `returnwatertemperature` | °C | CH retourtemperatuur |
| Ruimtetemperatuur | `roomtemperature` | °C | Gemeten ruimtetemperatuur |
| Buitentemperatuur | `outsidetemperature` | °C | Buitentemperatuur |
| Warmwatertemperatuur | `dhwtemperature` | °C | DHW temperatuur |
| Relatieve modulatie | `relmodlvl` | % | Modulatieniveau van de ketel |
| CH waterdruk | `chwaterpressure` | bar | Systeemdruk |
| Aanvoersetpoint | `controlsetpoint` | °C | Aanvraag aanvoertemperatuur |
| Ruimtetemperatuursetpoint | `roomsetpoint` | °C | Gewenste ruimtetemperatuur |
| OEM diagnostiekcode | `oemdiagnosticcode` | - | Ketelspecifieke diagnosecode |

De exacte set sensoren is afhankelijk van welke OpenTherm bericht-ID's uw ketel en thermostaat uitwisselen. Elke gedefinieerde bericht-ID kan een of meer entiteiten genereren.

#### Binaire sensoren (selectie)

| Entiteitnaam | Topic (suffix) | Omschrijving |
|---|---|---|
| Vlam | `flamestatus` | Branderstatus (aan/uit) |
| CV actief | `chmodus` | Centrale verwarming actief |
| Warm water actief | `dhwmode` | Warmwaterbereiding actief |
| Storing | `faultindicator` | Ketelstoring aanwezig |
| Koeling actief | `coolingactive` | Koeling actief |
| CH2 actief | `ch2modus` | Tweede CV-circuit actief |
| Diagnostische indicator | `diagnosticindicator` | Diagnostische indicator ketel |
| PIC beschikbaar | `otgw-pic/picavailable` | PIC co-processor aanwezig |
| Ketel verbonden | `otgw-pic/boiler_connected` | Ketelcommunicatie OK |
| Thermostaat verbonden | `otgw-pic/thermostat_connected` | Thermostaatcommunicatie OK |

#### Climate-entiteiten

Er worden twee climate-entiteiten gepubliceerd:

- Thermostaat-climate: toont de huidige ruimtetemperatuur en het actieve setpoint en laat u vanuit het HA-dashboard een nieuwe doeltemperatuur instellen.
- DHW-climate: exposeert de warmwaterregeling als climate-entiteit.

Als SAT is ingeschakeld, is de thermostaat-climate de SAT-gestuurde variant, met ondersteuning voor preset-keuze. De modus op de kaart is alleen-lezen: SAT heeft een eigen schakelaar-entiteit.

##### HVAC mode en action (off / heat / cool)

De thermostaat-climate-entiteit ondersteunt de HVAC-modi `off`, `heat` en `cool`. De firmware berekent twee waarden uit de OpenTherm-statusbits en publiceert ze op eigen topics:

```
<pub>/hvac_mode     →  off | heat | cool
<pub>/hvac_action   →  off | idle | heating | cooling
```

- `hvac_mode` volgt de master (thermostaat) enable-bits: het weerspiegelt de staande intentie van de thermostaat. Het is `off` als er geen thermostaat verbonden is, `cool` als de cooling-enable-bit van de master gezet is, en anders `heat`. Een verwarmingsthermostaat blijft `heat`, ook als hij tussen warmtevragen door idle is.
- `hvac_action` volgt de slave (ketel) actual-bits: `cooling` als de cooling-bit gezet is, `heating` als de centrale-verwarming-bit gezet is, anders `idle`, en `off` als er geen thermostaat verbonden is.

De modus is reflectief: de firmware weerspiegelt de status, hij stuurt de thermostaat niet aan. De thermostaat bepaalt zelf het schakelen tussen heat en cool. Let op: `hvac_action` wordt afgeleid uit de centrale-verwarming- en cooling-statusbits, niet uit de vlam, zodat een warmwater-tapping niet als heating wordt gelezen.

**De kaart toont Off zonder thermostaat, ook als SAT verwarmt.** Zit er geen thermostaat op de OpenTherm-bus, dan zijn `hvac_mode` en `hvac_action` allebei `off` en toont de kaart Off. Dat is zo bedoeld. SAT werkt gewoon door, en met SAT ingeschakeld kloppen de doeltemperatuur en de kamertemperatuur op de kaart. Gebruik in zo'n opstelling `hvac_mode`, `hvac_action` en `thermostat_connected` niet in een automatisering om te zien of er wordt verwarmd. Gebruik deze topics:

| Topic | Waarde | Wat het zegt |
|---|---|---|
| `<pub>/sat/active` | `true` / `false` | Of SAT de regeling in handen heeft |
| `<pub>/centralheating` | `ON` / `OFF` | Of de ketel meldt dat hij voor de verwarming werkt |

Beide waarden worden ook als twee zelfstandige, discoverable Home Assistant-sensoren blootgesteld (`hvac_mode` en `hvac_action`). Ze worden bij de eerste boot automatisch aangemeld, naast de andere niet-OT-entiteiten, zodat ze ook verschijnen als u de climate-entiteit zelf niet gebruikt.

#### Number-entiteit

Voor het overschrijven van de buitentemperatuur wordt een number-entiteit gepubliceerd; hiermee kan Home Assistant een waarde pushen alsof die van een bekabelde buitensensor komt. De entiteit stuurt `OT=` naar de gateway (commando-topic `{TopTopic}/set/{UniqueId}/outside`). Op een board met een PIC telt SAT die waarde als verse buitentemperatuur: de PIC beantwoordt de vraag van de thermostaat naar de buitentemperatuur zelf, en SAT accepteert dat antwoord (TASK-2040, vanaf 2.0.0-beta.381).

**De gateway onthoudt de laatste waarde (TASK-3916).** Dit geldt voor de Original OTGW en de OTGW32, en voor de topics `{TopTopic}/set/{UniqueId}/outside` en `{TopTopic}/set/{UniqueId}/outside_temp`. Stopt u met sturen, dan blijft de gateway de laatste waarde gebruiken en kan SAT op die oude temperatuur blijven stoken. Die waarde gaat dan ook vóór de weerdienst. Wis de waarde daarom één keer als u stopt: stuur `99` naar `{TopTopic}/set/{UniqueId}/outside`, of geef het commando `OT=99`. Het getal in Home Assistant gaat niet hoger dan 50, dus daar kan het niet. SAT kan de oude waarde daarna nog hooguit 1 uur gebruiken. Is de waarde alleen voor SAT, gebruik dan liever het topic `{TopTopic}/set/{UniqueId}/sat/outdoor_temp`: een waarde die u daarheen stuurt, verloopt vanzelf na 1 uur.

#### Override-sensoren van de gateway

Als de gateway zelf een waarde op de bus zet (hij antwoordt de thermostaat zelf, of hij schrijft zijn eigen waarde naar de ketel in plaats van die van de thermostaat), blijft de gewone sensor tonen wat de ketelkant meldt. Een aparte sensor, alleen-lezen, toont de waarde die de gateway invoegt (ADR-118):

- Eén sensor per MsgID waarvoor de gateway een override kan zetten: 1 `TSet`, 8 `TsetCH2`, 9 `TrOverride`, 14 `MaxRelModLevelSetting`, 16 `TrSet`, 39 `TrOverride2`, 56 `TdhwSet`, 57 `MaxTSet`. MsgID 27 (buitentemperatuur) heeft in plaats daarvan de number-entiteit hierboven.
- Naam `<label> Override`, op het Gateway-device, state topic `<pub>/<label>/override`. Eenheid °C met device class temperature; voor MsgID 14 is de eenheid % (de maximale relatieve modulatie die de gateway na `MM=` toepast).
- Hij wordt aangekondigd zoals de andere OpenTherm-sensoren, zodra zijn MsgID op de bus is gezien.
- Het topic is retained en wordt elke 60 s opnieuw gepubliceerd zolang de override actief is. Komt er 10 minuten geen override-frame, dan geldt de override als beëindigd: de firmware stuurt een leeg retained bericht, dat het topic van de broker verwijdert, zodat de oude waarde na een herstart van Home Assistant niet terugkomt.
- Vanaf firmware 2.0.3 eindigt `TrOverride` (`TT=`, `TC=`) meestal eerder: beëindigt u de override en antwoordt de gateway MsgID 9 met 0, dan verdwijnt het topic binnen ongeveer een minuut. Beantwoordt de ketel MsgID 9 zelf, dan duurt het nog steeds tot 10 minuten.
- Vanaf firmware 2.0.3 tonen de sensoren altijd de waarde die de gateway invoegt. Daarvoor konden `TdhwSet` (`SW=`) en `MaxTSet` (`SH=`) de waarde tonen waar de thermostaat om vroeg. `TrOverride`, en de waarde op de number-entiteit van de buitentemperatuur (`OT=`), verschijnen nu ook als de ketel dat bericht zelf niet beantwoordt.
- Na een herstart is de override-opslag leeg. Na de volgende MQTT-verbinding verwijdert de firmware daarom elk `<label>/override`-topic dat niet opnieuw actief is (TASK-1991).

#### Button-entiteit (PIC reset)

Onder pseudo-ID 244 wordt een `button`-entiteit gepubliceerd met de naam `resetgateway` (`entity_category: config`, `payload_press: "1"`). Een druk vanuit het HA-dashboard reset de PIC hardwarematig via de reset-pin. Om stormen door verkeerd geconfigureerde automatisaties te voorkomen vereist de firmware nu exact de payload `"1"` en geldt er een cooldown van 5 seconden tussen opeenvolgende resets; elke andere payload wordt stil genegeerd.

#### BLE-sensorentiteiten (alleen ESP32, nieuw in 2.0.0)

Als BLE op ESP32-hardware is ingeschakeld, wordt elke voor het eerst gezien sensor als eigen HA-apparaat aangemeld met vier sensor-entiteiten (temperatuur, vochtigheid, batterij, RSSI). De per-sensor-statetopics staan onder:

```
OTGW/value/<uniqueId>/sat/ble/<mac>/{temp,rh,bat,rssi}
```

Het MAC-adres staat als 12 kleine hex-tekens zonder scheidingstekens (bijv. `a4c138123456`). Discovery gebeurt eenmaal per MAC per sessie. De vier entiteiten worden gegroepeerd onder één HA-apparaat met `model: "BLE Sensor"` en `via_device: <uniqueId>`.

Elke BLE-probe verschijnt als een apart Home Assistant child-device, gekoppeld aan het hoofd-OTGW-apparaat via `via_device` (ADR-148). Dit is de enige uitzondering op de single-device-topologie (ADR-140): elke niet-BLE-entiteit blijft binnen het ene OTGW-apparaat, en alleen BLE-probes worden afgesplitst naar hun eigen child-device zodat elke fysieke sensor als eigen apparaat in Home Assistant zichtbaar is.

#### SAT-switches en -select (nieuw in 2.0.0)

Wanneer SAT is ingeschakeld, publiceert de streaming-pipeline 15 boolean switches en 1 select, waarmee Home Assistant direct de SAT-feature-vlaggen kan aansturen. Alle entiteitsnamen worden voorafgegaan door de hostname.

Switches:

| Suffix | Doel |
|---|---|
| `SAT_Solar_Gain` | Zon-gain compensatie inschakelen |
| `SAT_Summer_Simmer` | Summer simmer auto-disable inschakelen |
| `SAT_Multi_Area` | Multi-area gewogen ruimtetemperatuur inschakelen |
| `SAT_Simulation` | SAT draaien in simulatiemodus (geen echte ketelregeling). Niet beschikbaar zolang een echte ketel antwoordt, want simulatie wordt dan geweigerd; weer beschikbaar als er geen ketel antwoordt of zolang simulatie aan staat (ADR-255, Home Assistant 2021.2 of nieuwer) |
| `SAT_Window_Detection` | Openraamdetectie inschakelen |
| `SAT_Overshoot_Protection` | PWM-start en modulatie-onderdrukking (CS-override in de PWM-fasen) |
| `SAT_Push_Setpoint` | Control-setpoint via TC= naar de ketel pushen |
| `SAT_Follow_Thermostat` | Een setpointwijziging op de thermostaat wordt het SAT-doel |
| `SAT_External_Temp` | De MQTT/REST-binnentemperatuur (`sat/indoor_temp`) als ruimtebron gebruiken |
| `SAT_Curve_Self_Tune` | Zelfafstelling van de stooklijn: SAT past de curvehelling met 0,05 aan na getelde uren schone verwarming (standaard aan) |
| `SAT_Fireplace_Mode` | Haardmodus: SAT stuurt alleen de stooklijnwaarde, P/I/D 0 |
| `SAT_Preset_Sync` | Climate-preset synchroniseren naar secondaire entiteiten |
| `SAT_DHW_Enabled` | DHW-regeling binnen SAT inschakelen |
| `SAT_DHW_Enable` | Hoofdschakelaar voor DHW; wordt alleen aangemeld als de ketel een voorraadvat meldt |
| `SAT_Enabled` | SAT in- of uitschakelen |

Select:

| Suffix | Opties | Doel |
|---|---|---|
| `SAT_Heating_System` | `0`, `1`, `2`, `3` | Type verwarmingssysteem (radiator, vloerverwarming, laagtemperatuur, warmtepomp) |

Elke switch gebruikt `true`/`false` als payload en is retained; de select publiceert en accepteert bovenstaande numerieke strings.

#### SAT-sensorentiteiten

Wanneer SAT is ingeschakeld, worden ook diagnostische sensor-entiteiten automatisch aangemeld bij Home Assistant. Deze worden gepubliceerd onder het topic-prefix `sat/`.

**Kern SAT-topics (altijd gepubliceerd als SAT actief is):**

| Topic-suffix | Omschrijving | Eenheid |
|---|---|---|
| `sat/setpoint` | Definitief aanvoertemperatuur-setpoint naar de ketel | °C |
| `sat/target` | Doelruimtetemperatuur | °C |
| `sat/mode` | Bedrijfsmodus: `off`, `continuous` of `pwm` | - |
| `sat/heating_curve` | Berekende verwarmingscurvewaarde | °C |
| `sat/pid_output` | PID-gecorrigeerde uitvoer | °C |
| `sat/error` | PID-fout (doel minus ruimtetemp) | °C |
| `sat/room_temp` | Ruimtetemperatuur gebruikt door PID | °C |
| `sat/outside_temp` | Buitentemperatuur gebruikt door de verwarmingscurve | °C |
| `sat/boiler_status` | Actuele ketelstatus (tekstlabel) | - |
| `sat/active` | Of SAT actief is | bool |
| `sat/safety_tripped` | Of een veiligheidslaag is geactiveerd | bool |

**Vermogen-, energie- en gasverbruiksensoren (5 entiteiten; de vermogen- en energiesensoren zijn bruikbaar in het Energy-dashboard van Home Assistant):**

| Topic-suffix | Home Assistant-entiteit | Omschrijving | Eenheid | Device class / state class |
|---|---|---|---|---|
| `sat/power` | `SAT Power` | Geschat warmtevermogen van de ketel: 0 als de vlam uit is, anders tussen het laagste en het hoogste vermogen, op de plek die de modulatie aangeeft (`satboilerminpower`, `satboilercapacity`, of `satdhwcapacity` als maximum zolang warm tapwater loopt). 0 zolang SAT niet regelt. Niet retained | kW | `power` / `measurement` |
| `sat/energy_total` | `SAT Energy Total` | Opgetelde warmteafgifte sinds de teller startte. Retained, blijft bewaard na een herstart | kWh | `energy` / `total_increasing` |
| `sat/energy_estimated_kwh` | `SAT Estimated Gas Input` | Geschatte gasinput: `sat/power` gedeeld door `satboilerefficiency`, begrensd door `satboilerratedkw`. Retained. Alleen gepubliceerd als `satboilerratedkw` groter is dan 0; tot die tijd staat de entiteit op `unknown` | kWh | `energy` / `total_increasing` |
| `sat/consumption` | `SAT CH Gas Consumption` | Gasverbruik voor verwarming: `satminconsumption` + modulatie/100 x (`satmaxconsumption` - `satminconsumption`) zolang de vlam brandt, de ketel in CV-modus staat en geen warm tapwater maakt; anders 0. Niet retained. Alleen gepubliceerd als beide instellingen boven 0 staan; tot die tijd staat de entiteit op `unknown` | m³/h | `volume_flow_rate` / `measurement` |
| `sat/consumption_dhw` | `SAT DHW Gas Consumption` | Gasverbruik voor warm tapwater: dezelfde formule zolang de vlam brandt en de ketel warm tapwater actief meldt; anders 0. Niet retained. Zelfde publicatievoorwaarde | m³/h | `volume_flow_rate` / `measurement` |

De entiteit-id's volgen de naamgeving van de andere SAT-sensoren, bijvoorbeeld `sensor.<apparaatnaam>_sat_power`. De instellingen staan in paragraaf 5.20.

Topics zonder Home Assistant-entiteit (wel gepubliceerd en retained; te gebruiken vanuit Node-RED, Homey of een andere MQTT-client):

| Topic-suffix | Omschrijving |
|---|---|
| `sat/enabled` | SAT-instelling (`true`/`false`), ook gepubliceerd terwijl SAT uit staat |
| `sat/control_mode` | Altijd `auto`: SAT kiest zelf tussen continu en PWM (`sat/mode` is de gebruikte modus) |
| `sat/preset` | Actief preset (`none`, `away`, `eco`, ...) |
| `sat/fallback_active` | De MQTT-verlies-terugval heeft SAT ingeschakeld. Staat via MQTT altijd op `false`, omdat de terugval alleen draait zolang MQTT weg is; REST `/api/v2/sat/status` toont de live waarde |
| `sat/ot_link_lost` | `true` zolang SAT 30 s geen ketelantwoord heeft gezien; SAT heeft de ketel één keer overgedragen en gaat vanzelf verder bij het volgende antwoord (zie hoofdstuk 5, veiligheidssysteem) |
| `sat/no_ignition` | `true` als CV 180 s gevraagd is (PWM-aanfase, of CS boven de koude grens) met de aanvoer onder CS en zonder vlam. Alleen een melding, geen regeling (TASK-1882) |
| `sat/heating_failure` | `true` als SAT 15 min op het maximum stond (setpoint begrensd of PWM op maximale duty) en de kamer minder dan 0,5 C steeg. Alleen een melding, geen regeling; een traag huis kan hem op een koude ochtend geven (TASK-1882) |
| `sat/outside_temp_missing` | `true` zolang SAT geen buitentemperatuur heeft die jonger is dan 1 uur; SAT heeft de ketel één keer overgedragen en gaat vanzelf verder zodra er weer een is (zie hoofdstuk 5, veiligheidssysteem) |
| `sat/flow_temp_missing` | `true` zolang de aanvoertemperatuur van de ketel (MsgID 25) niet vers is (Data-Invalid, of 60 s niets geldigs); SAT heeft de ketel één keer overgedragen en gaat vanzelf verder zodra er weer een verse is (zie hoofdstuk 5, veiligheidssysteem) |
| `sat/confirm_state` | Bevestigingstermijn van een externe regeling: `off`, `inactive`, `waiting`, `ok` of `expired` (SAT heeft zichzelf uitgezet; zie hoofdstuk 5) |
| `sat/stop_reason` | `confirmation_missing` als SAT zichzelf heeft uitgezet omdat de externe regeling niet meer bevestigde, anders `none` |
| `sat/simulation` | Simulatiemodus `ON`/`OFF` |

**SAT-commando-topics (firmware abonneert hierop):**

| Topic-suffix | Geaccepteerde waarden | Omschrijving |
|---|---|---|
| `sat/target` | Getal, bijv. `21.0` | Stel doelruimtetemperatuur in |
| `sat/control_mode` | `off` | Zet SAT uit (hetzelfde als `sat/enabled` 0). Elke andere waarde wordt genegeerd, dus SAT aanzetten kan hier niet mee; gebruik `sat/enabled` |
| `sat/enabled` | `true` / `false` | SAT in- of uitschakelen |
| `sat/indoor_temp` | Getal, bijv. `20.5` | Stuur binnentemperatuur van externe sensor; 5 minuten geldig, dus herhaal de waarde |
| `sat/outdoor_temp` | Getal, bijv. `5.2` | Stuur buitentemperatuur van externe bron; 1 uur geldig, dus herhaal haar |
| `sat/sun_elevation` | Getal, bijv. `32.5` | Stuur de zonhoogte in graden (HA-entiteit `sun`). SAT gebruikt die zolang de waarde jonger is dan 1 uur; anders rekent SAT de zonhoogte uit met breedte- en lengtegraad |

---

### Commando's sturen vanuit Home Assistant

#### Setpoint instellen

Stuur een getal (als tekst) naar het setpoint-commando-topic:

```yaml
# Home Assistant automation voorbeeld
service: mqtt.publish
data:
  topic: "OTGW/set/otgw-AABBCCDDEEFF/setpoint"
  payload: "21.5"
```

Dit stuurt `TT=` naar de thermostaat. Zolang SAT aan staat, weigert de gateway dat, en MQTT geeft geen antwoord op een geweigerd commando. Stuur het doel met SAT naar `OTGW/set/otgw-AABBCCDDEEFF/sat/target`.

Of via de klimaatentiteit (als SAT actief is):

```yaml
service: climate.set_temperature
target:
  entity_id: climate.otgw
data:
  temperature: 21.5
```

#### Warm water inschakelen

```yaml
service: mqtt.publish
data:
  topic: "OTGW/set/otgw-AABBCCDDEEFF/hotwater"
  payload: "1"
```

#### Ruwe OTGW-commando's sturen

Voor gevorderde gebruikers: u kunt ruwe PIC-commando's sturen via het `command`-topic. Dit is gelijkwaardig aan het typen van een commando in de TCP serial bridge.

```yaml
service: mqtt.publish
data:
  topic: "OTGW/set/otgw-AABBCCDDEEFF/command"
  payload: "TT=21.00"
```

**Let op:** Ruwe commando's worden direct doorgestuurd naar de PIC zonder validatie. Gebruik uitsluitend geldige OTGW-commando's. Raadpleeg de PIC-firmware documentatie voor de volledige commandolijst.

#### Hardware-reset van de PIC

```yaml
service: mqtt.publish
data:
  topic: "OTGW/set/otgw-AABBCCDDEEFF/resetgateway"
  payload: "1"
```

De payload moet exact `"1"` zijn; elke andere waarde wordt genegeerd. Er geldt een cooldown van 5 seconden, dus opeenvolgende triggers worden beperkt tot één PIC-reset per 5 seconden. Zonder PIC (OT-Direct-modus) is dit een no-op. De HA-`Reset Gateway`-button-entiteit publiceert deze payload automatisch.

---

### Voorbeeldautomatiseringen

#### Weg-modus: setpoint verlagen als iedereen weg is

```yaml
automation:
  - alias: "OTGW: verlaag setpoint bij afwezigheid"
    trigger:
      - platform: state
        entity_id: group.personen_thuis
        to: "not_home"
    action:
      - service: climate.set_preset_mode
        target:
          entity_id: climate.otgw
        data:
          preset_mode: "away"
```

#### Buitentemperatuur doorsturen naar SAT

Als uw thermostaat geen buitentemperatuur via OpenTherm publiceert, kunt u een weerstation of de Home Assistant weerservice gebruiken om de buitentemperatuur door te sturen naar SAT:

```yaml
automation:
  - alias: "OTGW: buitentemperatuur naar SAT sturen"
    trigger:
      - platform: state
        entity_id: sensor.buitentemperatuur
      - platform: time_pattern
        minutes: "/1"
    condition:
      - condition: template          # only while the sensor itself still reports
        value_template: "{{ (now() - states.sensor.buitentemperatuur.last_reported).total_seconds() < 3600 }}"
    action:
      - service: mqtt.publish
        data:
          topic: "OTGW/set/otgw-AABBCCDDEEFF/sat/outdoor_temp"
          payload_template: "{{ states('sensor.buitentemperatuur') }}"
```

De buitentemperatuur is 1 uur geldig. De tweede trigger herhaalt haar daarom elke minuut, ook als ze niet verandert. De voorwaarde stopt de herhaling als de sensor zelf een uur niets heeft gemeld.

#### Melding bij ketelstoring

```yaml
automation:
  - alias: "OTGW: melding bij ketelstoring"
    trigger:
      - platform: state
        entity_id: binary_sensor.otgw_storing
        to: "on"
    action:
      - service: notify.mobile_app
        data:
          message: "Ketelstoring gedetecteerd! Controleer de ketel."
          title: "OTGW Waarschuwing"
```

---

### Handmatige HA-configuratie zonder auto-discovery

Als u auto-discovery niet wenst in te schakelen, kunt u entiteiten handmatig definiëren in `configuration.yaml`. Dit is optioneel en voor de meeste gebruikers niet nodig.

#### Sensor (YAML-voorbeeld)

```yaml
mqtt:
  sensor:
    - name: "Ketel aanvoertemperatuur"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/boilertemperature"
      unit_of_measurement: "°C"
      device_class: temperature
      availability_topic: "OTGW/value/otgw-AABBCCDDEEFF"
      payload_available: "online"
      payload_not_available: "offline"

    - name: "Relatieve modulatie"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/relmodlvl"
      unit_of_measurement: "%"
```

#### Binaire sensor (YAML-voorbeeld)

```yaml
mqtt:
  binary_sensor:
    - name: "Ketel vlam"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/flamestatus"
      payload_on: "ON"
      payload_off: "OFF"
      device_class: heat

    - name: "Ketelstoring"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/faultindicator"
      payload_on: "ON"
      payload_off: "OFF"
      device_class: problem
```

#### Klimaatentiteit voor SAT (YAML-voorbeeld)

```yaml
mqtt:
  climate:
    - name: "OTGW Thermostaat"
      mode_state_topic: "OTGW/value/otgw-AABBCCDDEEFF/sat/enabled"
      mode_state_template: "{{ 'heat' if value == 'true' else 'off' }}"
      mode_command_topic: "OTGW/set/otgw-AABBCCDDEEFF/sat/enabled"
      mode_command_template: "{{ 'true' if value == 'heat' else 'false' }}"
      temperature_state_topic: "OTGW/value/otgw-AABBCCDDEEFF/sat/target"
      temperature_command_topic: "OTGW/set/otgw-AABBCCDDEEFF/sat/target"
      current_temperature_topic: "OTGW/value/otgw-AABBCCDDEEFF/sat/room_temp"
      modes:
        - "off"
        - "heat"
      min_temp: 5
      max_temp: 30
      temp_step: 0.5
```

De stand `heat` zet SAT aan en `off` zet SAT uit. De twee templates vertalen die standen naar de waarden `true` en `false` van `sat/enabled`.

**Opmerking:** Bij handmatige configuratie werkt `availability_topic` naar behoren zolang u het juiste `{TopTopic}/value/{UniqueId}`-topic gebruikt en `payload_available: "online"` instelt.

---

### Nachtelijke herstart

De firmware ondersteunt een optionele geplande nachtelijke herstart om heap-geheugen vrij te maken. Dit is nuttig voor langlopende installaties waar geleidelijke heap-fragmentatie uiteindelijk instabiliteit kan veroorzaken.

| Instelling | Standaard | Omschrijving |
|---|---|---|
| Nightly Restart | uit | Schakel de dagelijkse geplande herstart in of uit |
| Nightly Restart Hour | 4 | Uur (0-23) waarop de herstart plaatsvindt. Alleen actief als NTP ingeschakeld en gesynchroniseerd is. |

Deze instellingen zijn beschikbaar in de Web UI (instellingenpagina), via de REST API (`/api/v2/settings`) en via het MQTT settings-topic. De herstart veroorzaakt een korte onderbreking van ongeveer 30 seconden.

### De webinterface openen vanuit Home Assistant

Twee manieren, beide getest met Home Assistant 2026.10.4; de volledige handleiding
met alle regels en een algemeen nginx-voorbeeld staat (in het Engels) in
[docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md](../../guides/REVERSE_PROXY_AND_HA_INGRESS.md).

**Link "Bezoeken".** MQTT-discovery stuurt `configuration_url` =
`http://<IP van de gateway>/` mee. HA toont die als **Bezoeken** (Visit) op de
apparaatpagina van de gateway; de link opent de webinterface in een nieuw
tabblad, vanuit een browser op uw thuisnetwerk. Geef de gateway een vast adres via
een DHCP-reservering: de link volgt een IP-wijziging pas bij de volgende
discovery-ronde.

**Paneel in de zijbalk (ingress).** De custom integration
[hass_ingress](https://github.com/lovelylain/hass_ingress) (Apache-2.0, HACS)
zet de webinterface in de zijbalk van HA, achter de HA-login, ook via HTTPS en
van buitenaf. Voorbeeld van de testopstelling:

```yaml
ingress:
  otgw:
    title: OTGW
    icon: mdi:water-boiler
    url: http://192.168.1.50      # het IP-adres van de gateway, niet <hostnaam>.local
    require_admin: true
```

Alles werkt via het paneel, ook de live OpenTherm-log.

> **Beveiliging.** Laat `require_admin: true` staan: via het paneel zijn de
> beheerfuncties van de gateway (instellingen, firmware-update, herstart) bereikbaar
> overal waar HA bereikbaar is, ook via Nabu Casa. Gebruik nooit `static_token`
> (een link die de HA-login overslaat), zet geen `host`-header (met een
> gateway-wachtwoord wordt dan elke wijziging met 403 geweigerd) en zet het
> gateway-wachtwoord niet in een `headers: authorization`-regel (dan wordt elke
> HA-beheerder ook beheerder van de gateway). De gateway zelf blijft gewoon HTTP op
> uw thuisnetwerk; HA zorgt voor de HTTPS.

> **Firmware bijwerken via het paneel** lukte op de testopstelling 2 van de 3
> keer; één keer antwoordde de proxy met 502 op de firmware-upload en wachtte de
> gateway in zijn updater tot de firmware opnieuw via het IP-adres werd verstuurd.
> Werk de firmware waar mogelijk bij via het IP-adres op uw thuisnetwerk.
