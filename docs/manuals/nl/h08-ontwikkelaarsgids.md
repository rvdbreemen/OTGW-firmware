## Hoofdstuk 8: Ontwikkelaarsgids

Dit hoofdstuk is de primaire referentie voor iedereen die bijdraagt aan of ontwikkelt met de OTGW-firmware broncode. Het behandelt de projectindeling, het bouwsysteem, het architectuurmodel, belangrijke codeerpatronen en de stapsgewijze workflows voor het toevoegen van nieuwe REST-eindpunten, MQTT-topics en instellingen. Lees dit hoofdstuk voordat je ook maar een regel code schrijft.

---

### 8.1 Projectindeling

De broncode bevindt zich in `src/OTGW-firmware/`. Elk `.ino`-bestand vormt een logische module; de Arduino IDE en PlatformIO behandelen alle `.ino`-bestanden in dezelfde map als één single translation unit, terwijl `.cpp`-bestanden afzonderlijk worden gecompileerd. `OTGW-firmware.h` wordt als eerste verwerkt: het is nu vooral een aggregator die de per-component `*types.h`-headers includeert en de globale `settings` en `state` instanties definieert (ADR-079).

#### Bronbestanden

| Bestand | Domein |
|---------|--------|
| `OTGW-firmware.ino` | Hoofdbestand: `setup()`, `loop()`, bootsequentie, LED-beheer |
| `OTGW-Core.ino` | OpenTherm-protocoldecodering, PIC serieel I/O, commandowachtrij, MQTT-throttle |
| `OTGW-Core.h` | OpenTherm-datastructuren: `OTdataStruct`, `OTLibMessageID`, frame type enums |
| `OTGW-firmware.h` | Top-level aggregator: includeert de per-component `*types.h` headers, definieert de aggregate `OTGWSettings` / `OTGWState`, forward declarations, gedeelde constanten |
| `*types.h` | Per-component state + settings structheaders (ADR-079 / ADR-081). Eén bestand per subsysteem: `SATtypes.h`, `OTDirecttypes.h`, `Devicetypes.h`, `Hardwaretypes.h`, `Networktypes.h`, `PICtypes.h`, `OTBustypes.h`, `Flashtypes.h`, `Uptimetypes.h`, `NTPtypes.h`, `Sensorstypes.h`, `S0types.h`, `Outputstypes.h`, `Webhooktypes.h`, `UItypes.h` |
| `MQTTstuff.ino` | MQTT-client state machine, HA auto-discovery, commandoabonnementen, `sendMQTTData()` |
| `networkStuff.ino` | WiFi, mDNS, LLMNR, NTP, OTA, platformabstractie netwerk |
| `restAPI.ino` | REST API v2 dispatchtabel, alle resource handlers, HTTP Basic Auth, CSRF, bestandsserving |
| `FSexplorer.ino` | LittleFS-browser: bestandslijst, upload/verwijder-eindpunten |
| `jsonStuff.ino` | Low-level JSON formatting helpers: `sendJsonMapEntry()`, `sendJsonKVLine()`, streaming map builders |
| `settingStuff.ino` | Instellingen laden/opslaan (LittleFS JSON), `updateSetting()` validatie, gedebouncede flush, side-effect dispatch |
| `webSocketStuff.ino` | WebSocket-server poort 81, OT-logstreaming, heap backpressure gate |
| `helperStuff.ino` | Heap health monitor, `canSendWebSocket()`, `canPublishMQTT()`, LittleFS-statushelpers (de mountcontrole van 60 s leest alleen; er is geen periodieke schrijftest meer, `helperStuff.ino:279-289`) |
| `fsWriter.ino` / `fsWriter.h` | Achtergrondtaak voor statusbestanden (SAT-PID- en energiebestanden); leest elk bestand na het schrijven terug (`fsWriter.ino:83-94`) |
| `OTDirect.ino` | OT-Direct-engine (alleen gebruikt op hardware zonder PIC): OTDirect operating modes, command queue met coalesce-by-MsgID |
| `SATcontrol.ino` | SAT-regellus, verwarmingscurve, boiler state machine, setpoint-injectie, master enable/disable |
| `SATpid.ino` | PID v3 implementatie: proportioneel, integraal, derivaat met deadband |
| `SATcycles.ino` | Cyclusclassificatie, overshootdetectie, anti-cycling |
| `SATpressure.ino` | SAT boilerdrukbewaking, lage-drukwaarschuwing, trenddetectie |
| `SATweather.ino` | Open-Meteo weersophaling, buitentemperatuur voor SAT-verwarmingscurve |
| `SATble.ino` | ESP32 BLE kamertemperatuursensor scanner op NimBLE-Arduino (ADR-092), BTHome v2-protocol |
| `MQTTHaDiscovery.cpp` | Gegenereerde PROGMEM-tabellen voor MQTT Home Assistant auto-discovery (sensors, binary sensors, climate, number) |
| `mqtt_discovery_verify.cpp` | Compile-time sanity checks op de discovery-tabellen (geen runtime-kosten) |
| `sensors_ext.ino`, `s0PulseCount.ino`, `OLED.ino` | Dallas DS18B20 temperatuursensoren, S0-pulsteller, OLED-display |
| `Ethernet.ino` | Ethernet runtime-probe en failover (alleen met Ethernet-hardware) |
| `safeTimers.h` | Timer-macro's: `DECLARE_TIMER_SEC()`, `DUE()`, `RESTART_TIMER()` |

De platformabstractie staat buiten de sketch, in de eigen Platform-bibliotheek van het project onder `src/libraries/Platform/src/`:

| Bestand | Domein |
|---------|--------|
| `platform.h` | Dispatcher, wordt door applicatiecode geïncludeerd |
| `platform_esp32.h` | ESP32-S3-includes, `platformXxx()`-shims, type-aliassen |
| `boards.h` | Boardspecifieke pin maps en feature flags (`HAS_PIC`, `HAS_DIRECT_OT`, `HAS_ETH_CAPABLE`, `HAS_OLED_CAPABLE`, ...) |

#### Web Assets

De browser-SPA bevindt zich in `src/OTGW-firmware/data/`. Deze bestanden worden naar LittleFS geflasht:

| Bestand | Doel |
|---------|------|
| `index.html` | Single-page application shell (~11 KB, altijd streamen, nooit in RAM laden) |
| `index.js` | Hoofd-SPA JavaScript: live OT-log, WebSocket-client, instellingenformulieren |
| `graph.js` | ECharts-gebaseerde realtime temperatuurgrafieken |
| `index.css` | Stylesheet met donker/licht thema-ondersteuning |

#### Bouwinfrastructuur

| Bestand / Map | Doel |
|--------------|------|
| `build.bat` / `build.sh` | Bouw-entrypoints: zetten hun eigen Python-venv op en starten dan `build.py` |
| `build.py` | Bouwscript achter de wrappers: roept PlatformIO intern aan, verpakt firmware- en LittleFS-artefacten, produceert de distributiezip (die ook de scriptmodules meepakt die `otgw_capture.py` importeert, `build.py:1224-1235`, `build.py:1308-1310`) |
| `flash_otgw.bat` / `flash_otgw.sh` | Flash-entrypoints, meegeleverd in de releasezip: eerste USB-flash, `--update` (schrijft de app en/of het filesystem zonder wissen, `--app` / `--fs` kiezen een enkel image; `flash_otgw.sh:141-148`), `--migrate` |
| `flash_esp.py` | Python-flasher: detecteert de seriële poort, schrijft firmware + filesystem naar de ESP32-S3 |
| `platformio.ini` | PlatformIO-project: omgevingen `esp32`, `esp32-classic` en `esp32-combo`; `esp32-combo` is het target dat gebouwd en uitgeleverd wordt |
| `evaluate.py` | Statische codekwaliteitscontrole: PROGMEM-gebruik, onveilige patronen, String-klasse audit |
| `scripts/` | PlatformIO pre-build scripts (versie-injectie, bibliotheekpatching) en hulpmiddelen zoals `build_manual.py` |
| `src/libraries/` | De Platform-bibliotheek en vendored Arduino-bibliotheken |
| `docs/` | C4-architectuurdocs, ADRs, API-referenties, functiedocumentatie. `docs/MANUAL.md` wordt gegenereerd uit de Engelse hoofdstukken door `scripts/build_manual.py` (`python scripts/build_manual.py`; `--check` geeft exit 1 als het achterloopt); pas het nooit met de hand aan. `tests/test_manual_generated.py` faalt als het niet actueel is |
| `other-projects/` | Read-only referentiecodebases (PIC-firmware, OTmonitor, SAT) |
| `backlog/` | Projecttaakbeheer (Backlog.md) |

---

### 8.2 Bouwsysteem

#### build.bat / build.sh (releasebouwen)

Bouw met de wrappers: `build.bat` op Windows, `./build.sh` op Linux en macOS. Ze zetten hun eigen Python-venv op (`.build-python`) en starten daarna `build.py`, dat PlatformIO intern aanroept en versie-inbedding, filesystemverpakking en artefactverzameling verzorgt. Roep `python build.py` nooit rechtstreeks aan: de standaard-Python van de host kan een versie zijn die PlatformIO weigert.

```bash
./build.sh                         # Firmware + filesystem, esp32-combo (build.bat op Windows)
./build.sh --firmware              # Alleen firmware, geen filesystem
./build.sh --filesystem            # Alleen filesystem
./build.sh --clean                 # Verwijder build-artefacten, behoud libdeps-cache
./build.sh --distclean             # Verwijder build-artefacten + cores + bibliotheken-cache
./build.sh --no-merged             # Sla de samengevoegde binaries over (snellere dev-builds)
./build.sh --compress              # Comprimeer de samengevoegde binary met gzip
./build.sh --no-zip                # Sla de distributiezip over
./build.sh --no-color              # Schakel gekleurde uitvoer uit
./build.sh --help                  # Toon help
```

Standaard bouwt het script `esp32-combo`, het target dat gebouwd en uitgeleverd wordt, inclusief de samengevoegde binaries en de distributiezip. Het script leest de Git-tag voor versienummerinbedding en plaatst uitvoer in de `build/`-map.

**Eén build tegelijk**: `build.py` neemt een machinebreed build-lock (`%LOCALAPPDATA%/OTGW-build/build.lock`, gedeeld door alle worktrees), zodat een tweede build wacht tot de eerste klaar is. Het draait maximaal 4 compilerjobs.

**esptool**: `build.py` gebruikt esptool v5 voor het maken van samengevoegde binaries. Het wordt automatisch geinstalleerd bij het eerste gebruik via `pip install esptool` als het nog niet aanwezig is.

#### PlatformIO

`build.py` stuurt PlatformIO aan. In `platformio.ini` zijn drie omgevingen gedefinieerd: `esp32` (de basisomgeving), `esp32-classic` en `esp32-combo`; zie Build targets en boards (2.0.0) verderop. Start `pio run` niet rechtstreeks: dan omzeil je het build-lock.

De pre-build scripts in `scripts/` verzorgen versie-injectie (`platformio_version.py`) en compatibiliteitspatching van bibliotheken (`patch_pio_libs.py`).

##### ESP32-specifieke PlatformIO-opmerkingen

PlatformIO's ctags-scanner verwerkt alle `.ino`-bestanden ongeacht `#if`-bewakers en genereert forward declarations voor elke gevonden functie. In de `esp32`-omgeving (`HAS_PIC=0`) wordt `OTGWSerial.h` nooit geincludeerd, waardoor `OTGWFirmware` (een enum type gebruikt als parameter in `fwreportinfo()`) onbekend is op het moment dat de ctags-forward declaration wordt gecompileerd. De bouwvlag `-DOTGWFirmware=int` stelt het type tijdelijk in als `int` zodat de gegenereerde forward declaration compileert. De eigenlijke `fwreportinfo()`-functie bevindt zich in een `#if HAS_PIC`-blok en wordt in die omgeving nooit gecompileerd. `esp32-classic` en `esp32-combo` includeren `OTGWSerial.h` en gebruiken deze stub niet.

#### evaluate.py

Voer de codekwaliteitscontrole uit na wijzigingen om veelvoorkomende firmwarefouten te detecteren:

```bash
python evaluate.py                  # Volledige evaluatie (alle bestanden)
python evaluate.py --quick          # Alleen essentiele controles
python evaluate.py --report         # Genereer gedetailleerd JSON-rapport
python evaluate.py --output FILE    # Aangepast rapportpad (standaard: evaluation-report.json)
python evaluate.py --verbose        # Toon alle controles, niet alleen fouten
python evaluate.py --no-color       # Schakel gekleurde uitvoer uit
```

Het script voert uitgebreide evaluaties uit, waaronder:
- Codekwaliteitsmetrieken (PROGMEM-gebruik, onveilige patronen, String-klasse audit)
- Build system validatie
- Gezondheidscontrole van afhankelijkheden
- Documentatiedekking
- Beveiligingsanalyse
- Geheugen- en bronnenanalyse

Belangrijkste patronen die worden gemarkeerd:
- `Serial.print()`-aanroepen (mogen nooit verschijnen na initialisatie)
- Letterlijke tekenreeksen niet verpakt in `F()` of `PSTR()`
- `String`-klasse in hot paths
- `strcpy`/`sprintf` zonder grenzen (moet `strlcpy`/`snprintf_P` zijn)
- `strncmp_P`/`strstr_P` op binaire data (gebruik `memcmp_P`)

#### MQTTHaDiscovery.cpp (geen generator)

De MQTT Home Assistant-auto-discoverymetadata staat in `src/OTGW-firmware/MQTTHaDiscovery.cpp`, de met de hand geschreven bron (ADR-077). Pas dat bestand rechtstreeks aan en houd het consistent met de streaming-discovery-consumer in `MQTTstuff.ino`. De oude generatorscripts (`tools/generate_mqttha_*.py`) zijn in TASK-285 verwijderd; het teksttemplate dat ze lazen staat gearchiveerd als `docs/archive/mqttha.cfg`, en de pijplijn staat beschreven in `docs/archive/mqttha-generator/README.md`.

---

### 8.3 Boardhardwarevarianten

De ondersteunde 2.x-hardware is de NodoShop Original OTGW met een LOLIN S3 Mini in de Wemos D1 mini-socket; de PIC blijft zitten. De boarddefinities staan in `src/libraries/Platform/src/boards.h`. Elke PlatformIO-omgeving zet precies één `BOARD_*`-preprocessorvlag in `platformio.ini`, en `boards.h` vertaalt die vlag naar `HAS_*`-capability-vlaggen.

**Deze vlaggen zijn boardniveau, niet MCU-niveau.** De aanwezigheid van een PIC, Ethernet-hardware of een directe OpenTherm-interface is een eigenschap van het specifieke Nodoshop-printboard, niet van de MCU-familie. Applicatiecode test alleen de `HAS_*`-vlaggen, nooit de ruwe `BOARD_*`-macro's.

#### Compilatievlaggen

Vier compilatietijdvlaggen in `boards.h` beschrijven de hardwaremogelijkheden van het board:

| Vlag | Type | Original OTGW + S3 Mini | Betekenis |
|------|------|------------------------|-----------|
| `HAS_PIC` | `0` / `1` | `1` | Board heeft een PIC-co-processor die de OpenTherm-bus afhandelt via UART |
| `HAS_DIRECT_OT` | `0` / `1` | `0` | OT-Direct-engine meegecompileerd (alleen gebruikt op hardware zonder PIC) |
| `HAS_ETH_CAPABLE` | `0` / `1` | `0` | Ethernet-ondersteuning meegecompileerd (alleen met Ethernet-hardware; de Original OTGW heeft die niet) |
| `HAS_OLED_CAPABLE` | `0` / `1` | `1` | Optionele SSD1306 128x64 I2C-OLED op de I2C-header van de Original OTGW (runtime-probe op adres `0x3C`) |

De uitgeleverde `esp32-combo`-image linkt beide OpenTherm-engines in en kiest er één bij het opstarten; hij zet `HAS_RUNTIME_HW_DETECT=1` en maakt de keuze tussen PIC en OT-Direct tijdens runtime in plaats van tijdens het compileren.

Gebruik deze vlaggen in conditionele compilatie:

```cpp
#if HAS_PIC
  // PIC-specifieke code: addCommandToQueue(), OTGWSerial, fwreportinfo(), etc.
#endif

#if HAS_DIRECT_OT
  // OTDirect GPIO-code: loopOTDirect(), OTDirectMode, etc.
#endif

#if HAS_ETH_CAPABLE
  // Ethernetcode: loopEthernet(), state.hw.bEthernetPresent, etc.
#endif
```

---

### Build targets en boards (2.0.0)

De `dev`-lijn (firmware 2.0.0) is uitsluitend ESP32-S3, gebouwd op een async + FreeRTOS-stack. De 1.x-lijn blijft alleen bestaan op de `otgw-1.x.x` maintenance-branch. Op 2.0.0 verloopt de build uitsluitend via PlatformIO en is elk target een ESP32-S3.

#### Build targets (ADR-127)

De twee vaste single-engine targets doen geen runtime hardwaredetectie; elk linkt precies één OpenTherm-engine. Het `esp32-combo`-target linkt beide en detecteert de hardware bij het opstarten (ADR-127). Drie omgevingen zijn gedefinieerd in `platformio.ini`:

| Target (`--target`) | Hardware | OpenTherm-engine |
|---|---|---|
| `esp32` | Zonder PIC | Alleen OTDirect |
| `esp32-classic` | Original OTGW + LOLIN S3 Mini | PIC (OTGWSerial via UART) |
| `esp32-combo` | Original OTGW + LOLIN S3 Mini, engine gekozen bij boot | Beide engines ingelinkt |

`esp32-combo` is het target dat gebouwd en uitgeleverd wordt, en het enige dat op `dev` gebouwd wordt. Bouw het met de wrapper, zonder target-argument:

```bash
./build.sh                             # firmware + filesystem, esp32-combo (build.bat op Windows)
```

`esp32` is de standaard PlatformIO-omgeving. `esp32-classic` en `esp32-combo` breiden die uit (`extends = env:esp32`) en erven het platform, board, de partitietabel, `lib_deps` en `build_unflags`; ze overschrijven alleen `build_flags` en `lib_ignore`.

#### Combo boot-detectie (ADR-127 / ADR-158 / ADR-201 / ADR-357)

De `esp32-combo`-binary linkt beide OT-engines en kiest er één bij het opstarten. De `iBoardMode`-instelling bepaalt de modus:

| `iBoardMode` | Modus | Hardware |
|---|---|---|
| `0` | AUTO | herprobeer PIC vs OTDirect (en S3 Mini vs S3 Mini Pro) bij boot |
| `1` | Force PIC | LOLIN S3 Mini in de socket van de Original OTGW |
| `2` | OT-Direct-modus | alleen op hardware zonder PIC; probeert eenmaal per boot, en een PIC die antwoordt corrigeert de modus naar `1` of `3` |
| `3` | Force PIC | LOLIN S3 Mini Pro in de socket van de Original OTGW |
| `4` | DIYLESS (OT-Direct) | LOLIN S3 Mini met DIYLESS OpenTherm-shields (ADR-357): draait alleen als het moduletype uit de eFuse een LOLIN S3 Mini is (ESP32-S3FH4R2, `platformModuleKind()`), de IMU van de Pro ontbreekt en geen PIC antwoordt; een PIC corrigeert naar `1`/`3`, een andere module zet terug naar `0`. De OT-lijnen komen uit de boardprofieltabel in `boards.h`. |

De S3 Mini Pro onderscheidt zich van de gewone S3 Mini door zijn onboard QMI8658C IMU. De Pro herbedraadt de I2C-headers van de Original OTGW en heeft een andere pin map nodig; `state.hw.bClassicPro` legt het resultaat vast. AUTO probeert tot 3 keer per boot de PIC te vinden. Een gevonden PIC wordt vastgelegd als `1` (S3 Mini) of `3` (S3 Mini Pro). Een misser draait alleen die boot OT-Direct, behalve op een LOLIN-module (een Original OTGW waarvan de PIC niet antwoordde): daar start OT-Direct niet. Een misser wordt nooit naar `iBoardMode` geschreven, zodat de volgende boot opnieuw probeert (ADR-201). Niets in de firmware schrijft uit zichzelf `2`.

#### PSRAM

Elke S3-build definieert `BOARD_HAS_PSRAM` en selecteert het `qio_qspi` memory type (`board_build.arduino.memory_type`). PSRAM wordt daarom tijdens runtime gedetecteerd, niet per board: `psramFound()` is de enige discriminator en stuurt de PSRAM-bewuste BLE-standaard aan (`bleActive()` in `SATble.ino`). Een board zonder PSRAM start netjes op (BOOT_INIT staat uit, dus `psramInit()` geeft false terug zonder abort).

#### Async webstack-afstemming

De async-stack vervangt het synchrone `WebServer` + `PubSubClient`-pad (ADR-123). `platformio.ini` stemt hem af in de globale `[env]`, zodat alle drie de targets de instellingen erven:

- `CONFIG_ASYNC_TCP_STACK_SIZE=16384`: een gecontroleerde load-ramp A/B toonde aan dat de oude stack van 4096 bytes overliep in AsyncTCP's low-heap-opschoonpad tijdens een gelijktijdige burst, waardoor poort 80 permanent vastliep. Met 16384 overleeft de task dat pad, zodat de server herstelt zodra de belasting afneemt.
- NimBLE is teruggebracht tot een passive-scan observer-only footprint (`ROLE_PERIPHERAL`/`BROADCASTER`/`CENTRAL_DISABLED`, één connection slot, geen bonds of CCCDs, 23-byte MTU) om intern DRAM terug te winnen. SATble scant alleen (`setActiveScan(false)`); het maakt nooit verbinding en adverteert nooit.

#### Partitie-layout

De ESP32-S3-partitietabel `partitions_otgw_esp32.csv` geldt voor elk 4 MB-target en is een safeboot-layout (ADR-191): een safeboot-updater (factory) van 960 KB op `0x10000`, een slot van 2368 KB voor de hoofdfirmware (`app0`, ota_0) op `0x100000`, een LittleFS van 640 KB (label `spiffs`) op `0x350000`, plus een coredump van 64 KB. Firmware-OTA via WiFi loopt via de safeboot-updater; de hoofdfirmware schrijft nooit zijn eigen app-slot.

#### Flashen (flash_esp.py)

`flash_esp.py` leest de LittleFS-offset uit de partitie-CSV (`_read_fs_offset_from_csv()`) in plaats van die hard te coderen, zodat de flash-offset nooit kan afwijken van de firmware-build. Het detecteert de geïnstalleerde esptool-hoofdversie en kiest de bijpassende subcommandovorm: esptool v5 gebruikt het gekoppelde `write-flash`/`erase-flash`, terwijl v4 en eerder alleen de underscore-vorm accepteren. Een volledige erase van de ESP32-S3 is opt-in (`-e`); de merged images bevatten een verse partitietabel en otadata, zodat ze ook zonder erase schoon opstarten. Beide merged images worden vanaf adres 0x0 geschreven en wissen de NVS, dus de opgeslagen WiFi-gegevens gaan verloren. `merged-full` vervangt ook het filesystem, dus dan zijn ook de instellingen weg; `merged` laat het filesystem ongemoeid. Het script meldt dit voordat het schrijft. `--download` pakt de nieuwste stabiele release en werkt ook met een release die alleen een `merged-full` image heeft. Wil je de WiFi-gegevens en de instellingen houden, werk dan bij via WiFi of gebruik `flash_otgw --update --app <firmware image>`. Elke build wordt gearchiveerd (bin/elf/zip) zodat een latere crash-backtrace met addr2line kan worden gedecodeerd.

#### Relevante ADRs

| ADR | Onderwerp |
|-----|-----------|
| ADR-127 | Eén `esp32-combo`-binary met runtime PIC/OT-Direct-bootdetectie; de vaste targets `esp32` en `esp32-classic` blijven bestaan |
| ADR-158 | variant met LOLIN S3 Mini Pro voor de Original OTGW (IMU-gedetecteerd) |
| ADR-201 | Combo-detectie legt alleen een positief PIC-oordeel vast en probeert elke boot opnieuw |
| ADR-130 | PIC-UART FreeRTOS-task |
| ADR-146 | Streaming JsonEmit-writer (ArduinoJson verwijderd) |
| ADR-147 / ADR-149 | Async static-serve config en LWIP TCP-pcb-limieten |

---

### 8.4 C4-architectuuroverzicht

De firmware gebruikt een vierniveau C4-model, gedocumenteerd in `docs/c4/`. Lees het relevante niveau voordat je code aanraakt.

#### Niveau 1: Context (`c4-context.md`)

De OTGW-firmware bevindt zich tussen de OpenTherm-verwarmingsbus en het domotica-netwerk. Externe actoren zijn: kamerthermostaat, ketel (via PIC co-processor, of OTDirect in OT-Direct-modus), MQTT-broker, Home Assistant, NTP-server, webbrowser, OTmonitor TCP-client, Dallas/S0/BLE-sensoren.

#### Niveau 2: Container (`c4-container.md`)

De 2.x-firmware draait op een ESP32-S3 (LOLIN S3 Mini) in de NodoShop Original OTGW. De PIC16F-co-processor handelt de OpenTherm-bus af; de ESP32-S3 praat ermee via UART op 9600 baud.

#### Niveau 3: Component (`c4-component.md`)

Zeven componenten, elk met een eigen document in `docs/c4/c4-component-*.md`:

| Component | Primaire bestanden | Verantwoordelijkheid |
|-----------|-------------------|---------------------|
| OpenTherm Core | `OTGW-Core.ino`, `OTDirect.ino` | Protocoldecode, PIC UART, commandowachtrij |
| Netwerk en connectiviteit | `networkStuff.ino` | WiFi, NTP, mDNS, Ethernet failover |
| Integratielaag | `MQTTstuff.ino`, `restAPI.ino`, `jsonStuff.ino` | MQTT, REST API, HA discovery |
| Configuratie en status | `settingStuff.ino`, `OTGW-firmware.h` | Instellingenpersistentie, OTGWSettings/State |
| Smart Thermostat (SAT) | `SAT*.ino`, `SATcontrol.ino`, `SATpid.ino` | Verwarmingscurve, PID, cyclusbeheer |
| Sensoren en hardware | `sensorStuff.ino` | Dallas, S0, GPIO-relais, OLED |
| Webinterface | `webSocketStuff.ino`, `helperStuff.ino`, `data/` | WebSocket, telnet, heap gate, browser-SPA |

#### Niveau 4: Code (`c4-code-*.md`)

Gedetailleerde functiehandtekeningen, regelnummers en afhankelijkheden tussen bestanden voor elke module. Lees het relevante `c4-code-*.md`-bestand voordat je een niet-triviale functie wijzigt.

---

### 8.5 Sleutelpatronen

#### Coöperatieve scheduling

De applicatiecode draait coöperatief in de Arduino-`loop()`-task. De firmware zelf draait op FreeRTOS (de async webstack, ADR-123, en de PIC-UART-task, ADR-130, hebben hun eigen tasks), maar de `loop()`-functie roept `doBackgroundTasks()` aan, dat reeksen taken één voor één uitvoert.

Kritische implicaties:
- Functies mogen niet blokkeren. Gebruik timers (`DUE()`), nooit `delay()`.
- `feedWatchDog()` in lange lussen voorkomt een reset door de watchdog.
- `doBackgroundTasks()` kan re-entrant worden aangeroepen vanuit bestandsleesfuncties (via `yield()`). Buffers die gedeeld worden over een yield-venster moeten `static` of lokaal zijn.

#### Statische buffers

Dynamische allocatie fragmenteert de heap. Deze regel komt van de 1.x-lijn en geldt nog steeds op 2.x (ADR-053 voor statische buffers, ADR-180 voor de `String`-klasse). Richtlijnen:
- Gebruik `char[]`-buffers met `strlcpy()`, `snprintf_P()`, `strncat()`.
- Gebruik nooit de `String`-klasse in kritieke paden (heap-fragmentatie, ADR-180).
- Grote buffers op de stack kunnen een stack overflow veroorzaken. Maak ze `static`.

#### PROGMEM

Alle letterlijke tekenreeksen moeten in flash blijven, niet in RAM:

```cpp
// Correct: tekenreeks in flash
DebugTln(F("Verbonden met MQTT broker"));
DebugTf(PSTR("Temperatuur: %d graden\r\n"), temp);
snprintf_P(buf, sizeof(buf), PSTR("Waarde: %s"), value);
const char myStr[] PROGMEM = "Lange vaste tekenreeks";

// Vergelijking met PROGMEM-tekenreeks
if (strcasecmp_P(veld, PSTR("hostname")) == 0) { ... }

// Binaire data vergelijken: gebruik memcmp_P, NOOIT strncmp_P op binaire data
if (memcmp_P(datamem + ptr, banner, bannerLen) == 0) { ... }
```

Wissel nooit een PROGMEM-pointer uit voor een RAM-pointer en omgekeerd: dit veroorzaakt Exception (2) crashes.

Het MQTT-pad voegt een PROGMEM-veiligheidshelper toe in `MQTTstuff.h`: `pgm_strncmp_PP()` (byte-voor-byte PROGMEM-vergelijking). Gebruik hem wanneer de operand in flash staat; geef nooit een `PGM_P` mee aan `printf("%s", ...)` of `MQTTclient.write()`.

#### Geen re-entrancy

De watchdog-functie `feedWatchDog()` roept geen `yield()` aan (uitgecommentarieerd). `handleOTGW()` gebruikt `static`-lokale buffers als beveiliging tegen re-entrancy vanuit `doBackgroundTasks()`.

#### Geen ArduinoJson

Voeg ArduinoJson niet toe aan dit project. JSON wordt:
- **Opgebouwd**: met `snprintf_P`, `sendJsonMapEntry()` en chunked `httpServer.sendContent()`.
- **Geparsed**: met de eigen `parseJsonKVLine()` helper (key-value line scanner, voldoende voor de platte settings JSON en MQTT-commandopayloads).

#### Heap Backpressure Gate

Twee gate-functies beschermen de heap-gezondheid tijdens normaal gebruik:

```cpp
bool canPublishMQTT();     // false wanneer heap onder HEAP_LOW drempel
bool canSendWebSocket();   // false wanneer heap onder HEAP_WARNING drempel
```

Controleer altijd de juiste gate voordat je MQTT-berichten verstuurt in achtergrondtaken. De heap-monitor in `helperStuff.ino` definieert vier niveaus: `HEAP_HEALTHY` (>8 KB), `HEAP_LOW` (5-8 KB), `HEAP_WARNING` (3-5 KB), `HEAP_CRITICAL` (<3 KB).

#### Settings / State scheiding (ADR-051, geamendeerd door ADR-079 en ADR-081)

Alle persistente configuratie leeft in `OTGWSettings settings` (geserialiseerd naar `/settings.ini` op LittleFS). Alle transiente runtime-status leeft in `OTGWState state`. Beide structs gebruiken tweeniveau benoemde subsecties met Hongaarse prefixen:

```cpp
settings.mqtt.sBroker          // persistent: MQTT-brokerhostnaam
settings.sat.fHeatingCurveCoeff // persistent: SAT-verwarmingscurvecoefficient
state.otgw.bOnline             // transient: PIC serieel verbinding actief
state.pic.sFwversion           // transient: PIC-firmwareversiestring
```

Volgens ADR-079 declareert elk subsysteem zijn sectiestructs in een `*types.h`-header (`SATtypes.h` bevat zowel `SATRuntimeSection` als `SATSection`; `OTDirecttypes.h` bevat zowel `OTDirectSection` als `OTDirectSettingsSection`). `OTGW-firmware.h` `#include`t deze headers en definieert de aggregate `OTGWSettings` / `OTGWState` plus de globale `settings` en `state`. ADR-081 vereenvoudigt de regel: bestaat er al een `<Component>stuff.h`-sibling, dan vouwen de types in dat bestand in plaats van een aparte `<Component>types.h` aan te maken. Veldtoegang blijft ongewijzigd: nog steeds `settings.sat.<veld>` / `state.sat.<veld>`.

Persisteer nooit transiente status. Benader nooit `state`-velden vanuit `writeSettings()`. Bij het toevoegen van een nieuw subsysteem heeft een nieuwe `<Component>types.h` de voorkeur boven het laten groeien van `OTGW-firmware.h`.

#### Platformabstractielaag (ADR-061)

Alle platformspecifieke SDK-zaken zijn geïsoleerd in de Platform-bibliotheek onder `src/libraries/Platform/src/`: `platform.h` (dispatcher), `platform_esp32.h` (shims) en `boards.h` (pin maps en `HAS_*`-capability-vlaggen). Applicatiecode includeert uitsluitend `platform.h`, roept de `platformXxx()`-shims aan en schermt optionele functies af met `HAS_*`-vlaggen. Roep nooit platform-specifieke SDK-functies rechtstreeks aan in `.ino`-bestanden en schrijf buiten deze bestanden nooit een ruwe `#ifdef ESP32`: `evaluate.py` (`check_esp_abstraction_boundary()`) faalt op nieuwe overtredingen.

Belangrijke functies:

| Functie | Beschrijving |
|---------|-------------|
| `platformSetHostname(hostname)` | Stel de WiFi-hostnaam in voor DHCP |
| `platformGetHostname()` | Lees de huidige hostnaam terug |
| `platformFreeHeap()` | Vrij heap in bytes |
| `platformMaxFreeBlock()` | Grootste aaneengesloten vrij blok (fragmentatie-indicator) |
| `platformRestart()` | Platformveilige herstart |
| `platformCoreVersion()` | Arduino-core versiestring |
| `platformChipId()` | Uniek chip-ID |
| `platformGetMacAddress(mac)` | Vul een 6-byte buffer met het MAC-adres |

`platform_esp32.h` definieert `MDNS_NEEDS_UPDATE` als `0`: mDNS draait in een achtergrondtask, dus de hoofdlus roept `MDNS.update()` niet aan. De hoofdlus bewaakt die aanroep met `#if MDNS_NEEDS_UPDATE`.

De klasse `PlatformDir` in `platform.h` biedt een uniforme interface voor directoryiteratie over LittleFS. Gebruik `PlatformDir` in plaats van filesystem-API's direct aan te roepen.

---

### 8.6 Een nieuw REST-eindpunt toevoegen

De REST API v2 gebruikt een gecentraliseerde dispatchtabel (ADR-050) in `restAPI.ino`. Een eindpunt toevoegen vereist:

1. Schrijf de handler-functie.
2. Voeg een vermelding toe aan `kV2Routes[]`.
3. Geen wijzigingen aan de router.

#### Stap 1: Schrijf de handler

Handler-handtekening:

```cpp
void handleMijnDing(const char words[][API_WORD_LEN], uint8_t wc,
                    HTTPMethod method, const char* originalURI)
```

Parameters:
- `words`: URI-tokens na `/api/v2/`, bijv. `words[0]` = `"mijnding"`, `words[1]` = `"status"`.
- `wc`: Aantal tokens.
- `method`: `HTTP_GET`, `HTTP_POST`, etc.
- `originalURI`: De volledige originele URI-string.

Voorbeeldhandler voor `GET /api/v2/mijnding/status`:

```cpp
void handleMijnDing(const char words[][API_WORD_LEN], uint8_t wc,
                    HTTPMethod method, const char* originalURI) {
  if (method != HTTP_GET) {
    httpServer.send(405, F("application/json"),
                    F("{\"error\":{\"status\":405,\"message\":\"Method Not Allowed\"}}"));
    return;
  }
  if (!checkHttpAuth()) return;

  char buf[CMSG_SIZE];
  snprintf_P(buf, sizeof(buf),
    PSTR("{\"mijnwaarde\":%d,\"status\":\"ok\"}"),
    mijnGlobaleWaarde);
  httpServer.send(200, F("application/json"), buf);
}
```

Regels:
- Gebruik nooit `Serial.print()` voor debug. Gebruik `DebugTln()` of `DebugTf()`.
- Gebruik `CMSG_SIZE` (512 bytes) als standaard responsbuffer, tenzij je een groter antwoord nodig hebt.
- Voor antwoorden groter dan `CMSG_SIZE`, gebruik `httpServer.sendContent()` in een chunked loop met `httpServer.setContentLength(CONTENT_LENGTH_UNKNOWN)`.
- Alle mutatie-eindpunten (POST, PUT, DELETE) moeten `checkHttpAuth()` aanroepen en direct terugkeren als het `false` retourneert.
- Gebruik `sendApiError(httpCode, F("bericht"))` voor consistente JSON-foutantwoorden.
- Bestandsserving moet `httpServer.streamFile()` gebruiken voor bestanden groter dan 2 KB.

#### Stap 2: Registreer in de dispatchtabel

Zoek `kV2Routes[]` in `restAPI.ino`. Voeg een vermelding toe:

```cpp
{ PSTR("mijnding"), handleMijnDing },
```

Het eerste veld is de PROGMEM-resourcenaam die overeenkomt met het eerste URI-token na `/api/v2/`. Het tweede is de handler function pointer. Volgorde in de tabel heeft geen invloed op routering.

Dat is alles. De router in `processAPI()` matcht `words[0]` tegen de tabel en dispatcht automatisch.

---

### 8.7 Een nieuw MQTT-topic toevoegen

#### Publiceren

Alle MQTT-publicaties verlopen via `sendMQTTData()` in `MQTTstuff.ino`:

```cpp
void sendMQTTData(const char* topic, const char* value, const bool retain = false);
void sendMQTTData(const __FlashStringHelper* topic, const char* value, const bool retain = false);
void sendMQTTData(const __FlashStringHelper* topic, const __FlashStringHelper* value,
                  const bool retain = false);
```

De functie voegt automatisch de geconfigureerde topic-namespace (`{TopTopic}/value/{UniqueId}/`) toe. De functie controleert ook `canPublishMQTT()` voordat er wordt verstuurd.

Voorbeeld: publiceer een nieuwe float-waarde:

```cpp
if (canPublishMQTT()) {
  char payload[16];
  dtostrf(mijnFloatWaarde, 0, 2, payload);
  sendMQTTData(F("mijnnieuwetopic"), payload, true);  // retain=true voor sensorwaarden
}
```

Voor brongescheiden topics (wanneer `settings.mqtt.bSeparateSources` is ingeschakeld), gebruik `publishToSourceTopic()`:

```cpp
publishToSourceTopic(label, valueStr, sourceFlag);  // sourceFlag: 'T', 'B', of 'A' (Answer)
```

Publiceer nooit grote buffers op de stack. Gebruik `static` of de gedeelde scratch-buffer `mqttAutoCfgScratch` (alleen in de MQTT-module, bewaakt door een `inUse`-vlag). Voor periodiek gepubliceerde waarden, roep `sendMQTTData()` aan binnen een `DUE()`-controle zodat de broker niet wordt overspoeld.

#### Abonneren en verwerken

De firmware abonneert op `{TopTopic}/set/{UniqueId}/#` bij MQTT-verbinding. Inkomende berichten worden gedispatcht in `mqttCallback()` in `MQTTstuff.ino`. De dispatchtabel is `setcmds[]`, een array van `MQTT_set_cmd_t`-structs (ADR-078):

```cpp
const MQTT_set_cmd_t setcmds[] PROGMEM = {
  { PSTR("setpoint"),    PSTR("TT"), PSTR("temperature") },
  { PSTR("mijncommando"), PSTR("XX"), PSTR("raw")        },  // nieuw
  // ...
};
```

Velden:
- `setcmd`: Het MQTT-topicsuffix (wat na `{UniqueId}/` komt).
- `otgwcmd`: De tweeletterige OTGW PIC-commandocode die naar `addCommandToQueue()` wordt gestuurd.
- `ottype`: Waardetype: `"temperature"`, `"on/off"`, `"level"`, `"raw"`, of `"int"`.

Voor commando's die niet naar een PIC-commando mappen (bijv. SAT-specifieke topics), voeg een aparte handler toe in `mqttCallback()` voor de tabeldispatch.

#### Home Assistant auto-discovery

HA discovery-payloads worden tijdens runtime opgebouwd uit compile-time PROGMEM-tabellen in `MQTTHaDiscovery.cpp`. De streaming-discovery-emitter in `MQTTstuff.ino` (`doAutoConfigure()` / `doAutoConfigureMsgid()`) doorloopt die tabellen en streamt elk discovery-bericht rechtstreeks naar de broker zonder een volledige payload in RAM te bufferen. `MQTTHaDiscovery.cpp` is de source of truth; het oudere `mqttha.cfg`-template is gearchiveerd naar `docs/archive/`.

Discovery is **just-in-time** (ADR-100): de OT-specifieke configs worden pas gepubliceerd zodra de bijbehorende MsgID daadwerkelijk op de bus is gezien, met een broker-restart-heuristiek die het opnieuw publiceren bij reconnect afhandelt. Topics volgen de **flat per-value** vorm (ADR-101): één MQTT-topic per waarde, nooit aggregaten in JSON. ADR-106 bepaalt de standaard topicnamen (zelfbeschrijvend); de oude geaggregeerde vorm blijft bereikbaar via de `bUseLegacyOtTopics`-schakelaar.

Om een nieuwe discoverable entity toe te voegen, plaats een extra vermelding in de passende PROGMEM-array (sensors, binary sensors, climate, number) in `MQTTHaDiscovery.cpp`, met bestaande vermeldingen als voorbeeld. Velden die per entity varieren (device class, unit, state class, icon, entity category) zijn als enum-waarden gecodeerd om flash-gebruik te beperken. Bouw de firmware opnieuw en forceer discovery (toets `F` op de telnet-debugconsole) om de nieuwe entity te publiceren.

---

### 8.8 Een nieuwe instelling toevoegen

Instellingen volgen het patroon uit ADR-051: twee niveaus, Hongaarse prefixen.

**Stap 1: Voeg het veld toe aan de juiste sectiestruct.** Voor bestaande subsystemen woont de struct in de bijbehorende `<Component>types.h` (SAT → `SATtypes.h`, OTDirect → `OTDirecttypes.h`, HA device-identiteit → `Devicetypes.h`, MQTT → in de aggregate `OTGWSettings` in `OTGW-firmware.h`):

```cpp
struct MQTTSettingsSection {
  // ... bestaande velden ...
  bool   bMijnOptie  = false;   // b = bool
  char   sMijnString[41] = "";  // s = string/char[]
  int    iMijnGetal  = 0;       // i = int
  float  fMijnFloat  = 1.0f;    // f = float
};
```

Voor een nieuw subsysteem: maak een eigen `<Component>types.h`, include die vanuit `OTGW-firmware.h` en voeg de sectie toe aan `OTGWSettings` / `OTGWState`. Toegang overal in de firmware: `settings.mqtt.bMijnOptie`.

**Stap 2: Voeg serialisatie toe in `writeSettings()` (`settingStuff.ino`)**:

```cpp
writeJsonBoolKV(f, PSTR("mijnoptie"), settings.mqtt.bMijnOptie);
writeJsonStringKV(f, PSTR("mijnstring"), settings.mqtt.sMijnString);
```

**Stap 3: Voeg parsering toe in `updateSetting()` (`settingStuff.ino`)**:

```cpp
} else if (strcasecmp_P(field, PSTR("mijnoptie")) == 0) {
  settings.mqtt.bMijnOptie = EVALBOOLEAN(newValue);
  settingsDirty = true;
} else if (strcasecmp_P(field, PSTR("mijnstring")) == 0) {
  strlcpy(settings.mqtt.sMijnString, newValue, sizeof(settings.mqtt.sMijnString));
  settingsDirty = true;
```

Wanneer een instelling een service-herstart vereist (bijv. MQTT opnieuw verbinden):

```cpp
pendingSideEffects |= SIDE_EFFECT_MQTT;  // of SIDE_EFFECT_NTP, SIDE_EFFECT_MDNS
```

De `settingsDirty`-vlag triggert een uitgestelde LittleFS-schrijfoperatie (doorgaans na een 2-seconden debounce timer). `writeSettings()` slaat de daadwerkelijke flashbewerking over als de geserialiseerde inhoud gelijk is aan de versie op schijf, zodat een no-op `updateSetting()`-rondreis de flash niet slijt.

**Stap 4: Stel beschikbaar via REST API (optioneel)**

`GET /api/v2/settings` retourneert alle instellingen. Het antwoord wordt opgebouwd in `sendDeviceSettings()`. Voeg het nieuwe veld toe aan de JSON-uitvoer daar. Voor `POST /api/v2/settings` itereert de bestaande `postSettings()`-functie over de JSON-body en roept `updateSetting()` aan voor elk sleutel-waardepaar, dus nieuwe instellingen worden automatisch geaccepteerd zonder codewijzigingen in de POST-handler.

**Stap 5: Web UI-veld (optioneel)**

Instellingenvelden bevinden zich in `data/index.js`. Voeg een vermelding toe aan het instellingenformulier-configuratieobject volgens het bestaande patroon. Voor een boolean toggle:

```javascript
{ key: 'mijnoptie', label: 'Mijn Nieuwe Functie', type: 'checkbox', section: 'device' }
```

Voor een tekstveld:

```javascript
{ key: 'mijnstring', label: 'Mijn Stringwaarde', type: 'text', section: 'device', maxlength: 40 }
```

---

### 8.9 Codeerstijl

| Element | Conventie | Voorbeeld |
|---------|-----------|-----------|
| Variabelen | camelCase | `settingHostname`, `lastReset` |
| Constanten / defines | UPPER\_CASE | `CMSG_SIZE`, `ON`, `OFF` |
| Functies | camelCase | `startWiFi()`, `readSettings()` |
| Globale instellingen | `setting`-prefix | `settingMqttBroker` (verouderd; nieuwe code gebruikt `settings.mqtt.sBroker`) |
| Struct-velden | Hongaars prefix + camelCase | `bEnabled`, `sHostname`, `fTargetTemp`, `iInterval` |
| Enum-klassen | PascalCase | `OTGWHardwareMode`, `HeapHealthLevel` |
| PROGMEM-strings | Inline `F()` of `PSTR()` | `F("tekst")`, `PSTR("format %d")` |

#### Veiligheidsregels

- Schrijf nooit naar `Serial` na de bootsequentie. De UART is de PIC serieel link. Gebruik `DebugTln(F("..."))` in plaats daarvan.
- Stuur nooit OTGW-commando's rechtstreeks naar de serieel poort. Gebruik altijd `addCommandToQueue(cmd, len)`.
- Valideer altijd buffergroottes voor stringoperaties. Gebruik `strlcpy()`, `snprintf_P()`, nooit `strcpy()` of `sprintf()`.
- Schrijf geen ruwe platformcondities (`#ifdef ESP32` en dergelijke) in applicatiecode. Roep een `platformXxx()`-shim aan of scherm af met een `HAS_*`-vlag; `evaluate.py` (`check_esp_abstraction_boundary()`) dwingt dit af.
- Gebruik `enum class` voor interne discriminatoren, geen string tokens.

Leidend principe: schrijf code die een andere ontwikkelaar na zes maanden nog direct kan begrijpen. Slim is minder waard dan duidelijk.

---

### 8.10 Debugtools

#### Telnet (poort 23)

Alle debuguitvoer gaat naar de Telnet-server, nooit naar `Serial.print()` (de seriële poort is exclusief voor PIC-communicatie na initialisatie). De Telnet-server is geïmplementeerd met de SimpleTelnet-bibliotheek (`SimpleTelnet<1> debugTelnet` op poort 23, gedeclareerd in `OTGW-firmware.h` en gedefinieerd in `networkStuff.ino`). SimpleTelnet vervangt de oudere TelnetStream- en ESPTelnet-bibliotheken.

Verbinden:
```bash
telnet <ip-adres> 23
# of via netcat:
nc <ip-adres> 23
```

Debugmacro's (gedefinieerd in `Debug.h`):

| Macro | Gebruik |
|-------|---------|
| `DebugTln(tekst)` | Regel met newline, ondersteunt `F()` |
| `DebugT(tekst)` | Zonder newline |
| `DebugTf(PSTR("fmt"), ...)` | Printf-stijl met PROGMEM-formaatstring |
| `DebugFlush()` | Doorsturen van buffers |

Bij verbinding toont de firmware een banner met de actuele status en alle beschikbare debugtoetsen. Druk op `h` om het menu opnieuw te tonen. De huidige toetsen:

| Toets | Actie |
|-------|-------|
| `1` | Zet OT-berichtparsering aan/uit (`state.debug.bOTmsg`) |
| `2` | Zet REST API-handler­log aan/uit (`state.debug.bRestAPI`) |
| `3` | Zet MQTT-module­log aan/uit (`state.debug.bMQTT`) |
| `4` | Zet sensor­module­log aan/uit (`state.debug.bSensors`) |
| `5` | Zet SAT-regellus­log aan/uit (`state.debug.bSAT`) |
| `6` | Zet OTDirect-framelog aan/uit (`state.debug.bOTDirect`, OT-Direct-modus) |
| `g` | Zet MQTT interval-gating­log aan/uit (`state.debug.bMQTTGate`) |
| `d` | Zet Dallas-sensorsimulatie aan/uit (`state.debug.bSensorSim`) |
| `s` / `S` | Zet OTGW serieel-simulatie-replay aan/uit |
| `r` | Herstel WiFi, Telnet, OTGW-stream en MQTT |
| `F` | Forceer MQTT HA-discovery voor alle bericht-ID's |
| `q` | Leest `settings.ini` opnieuw uit LittleFS (`readSettings(true)`). Waarden uit het bestand gelden niet als wijziging door de gebruiker: een actieve SAT-preset houdt zijn doeltemperatuur (`SettingsLoadScope`, TASK-2013); andere setters voeren hun bijwerkingen nog wel uit |
| `p` | Reset PIC handmatig |
| `H` | Alleen in prerelease-builds: de heap bewust leegtrekken, of weer vrijgeven (benchhaak, TASK-2026; `handleDebug.ino:585-589`). De loop-taak houdt vrije heap onder 7168 B en het grootste blok onder 2048 B vast, nooit onder een ondergrens van 4096 B vrij, en geeft zelf na 30 minuten vrij (`handleDebug.ino:316-320`) |
| `B` | Alleen in prerelease-builds: schakelt een modus in waarin de REST-gate zich gedraagt als bij een uitgeputte heap: maximaal 1 request tegelijk, en het busy-pad sluit de verbinding zonder antwoord (benchhaak, TASK-2921; `handleDebug.ino:590-593`, `restAPI.ino:48-62`, `restAPI.ino:76`, `restAPI.ino:210-214`). Bij elke boot uit |
| `h` | Toon het volledige help-menu; in prerelease-builds staan ook `H` en `B` erin (`handleDebug.ino:478-481`) |

De macro's sturen uitvoer naar de `debugTelnet`-instantie (een `SimpleTelnet<1>` op poort 23). Er wordt nooit naar `Serial` geschreven. Modulespecifieke conditionele macro's volgen een per-modulevlag in `state.debug`:

| Vlag | Modulemacro's | Beschrijving |
|------|--------------|-------------|
| `state.debug.bOTmsg` | `OTDebugTln()`, `OTDebugTf()` | OpenTherm-berichtparsering |
| `state.debug.bRestAPI` | `RESTDebugTln()`, `RESTDebugTf()` | REST API-handlerlogging |
| `state.debug.bMQTT` | `MQTTDebugTln()`, `MQTTDebugTf()` | MQTT-client en publish/subscribe |
| `state.debug.bMQTTGate` | (inline checks) | MQTT interval-gatingbeslissingen |
| `state.debug.bSensors` | `SensorDebugTln()`, `SensorDebugTf()` | Dallas, S0, sensorpolling |
| `state.debug.bSAT` | `SATDebugTln()`, `SATDebugTf()` | SAT-regellus, cycli, verwarmingscurve |
| `state.debug.bOTDirect` | `OTDDebugTln()`, `OTDDebugTf()` | OTDirect frame handling (OT-Direct-modus) |

#### Browser Console Debug

Wanneer `window.otgwDebug = true` is ingesteld in de browserconsole voor het laden van de pagina, logt de JavaScript-SPA uitgebreide diagnostiek. Het SAT-subsysteem heeft een aparte vlag: `window.SAT_DEBUG = true`.

#### evaluate.py

Na het aanbrengen van wijzigingen, voer altijd uit:

```bash
python evaluate.py
```

Dit controleert op de patronen die het meest waarschijnlijk crashes veroorzaken op het apparaat. Verhelp alle waarschuwingen voordat je een pull request indient.

---

### 8.11 Timerbeheer

De firmware gebruikt een coöperatief timer-systeem uit `safeTimers.h`. Gebruik nooit `delay()` of `millis()`-vergelijkingen direct.

#### Timers declareren

```cpp
// In een functie of als globale variabele:
DECLARE_TIMER_SEC(timerMijnTaak, 30, SKIP_MISSED_TICKS);  // elke 30 seconden
DECLARE_TIMER_MS(timerSnel, 250, CATCH_UP_MISSED_TICKS);   // elke 250 ms
DECLARE_TIMER_MIN(timerUur, 60, SKIP_MISSED_TICKS);        // elk uur
```

#### Timer controleren

```cpp
if (DUE(timerMijnTaak)) {
  // Wordt elke 30 seconden uitgevoerd
  voerTaakUit();
}
```

#### Timer-type kiezen

| Type | Gedrag bij gemiste ticks |
|------|------------------------|
| `SKIP_MISSED_TICKS` | Sla over; volgende tick op normaal interval |
| `CATCH_UP_MISSED_TICKS` | Haal in; vuur meerdere keren achter elkaar |
| `SKIP_MISSED_TICKS_WITH_SYNC` | Zoals SKIP maar met synchronisatie (O(1)) |

#### Timer aanpassen tijdens runtime

```cpp
CHANGE_INTERVAL_SEC(timerMijnTaak, 60, SKIP_MISSED_TICKS);
RESTART_TIMER(timerMijnTaak);
```

De `timerFlushSettings`-timer (2 seconden debounce) coalesceert meerdere instellingswijzigingen tot één flash-schrijfoperatie. Dit beschermt de flash tegen slijtage.

---

### 8.12 Commandowachtrij

Stuur **nooit** rechtstreeks naar de PIC-seriële poort. Gebruik altijd `addCommandToQueue()`. In OT-Direct-modus (hardware zonder PIC) routeert dezelfde API naar de OTDirect-wachtrij, die **coalesceert op MsgID** (TASK-494): zit er al een frame voor dezelfde OT-MsgID in de wachtrij, dan wordt de bestaande entry in situ vervangen, zodat meerdere producenten die dezelfde MsgID binnen één OT-cyclus (~115 ms) uitgeven de bus niet overspoelen.

```cpp
// Signatuur:
void addCommandToQueue(const char* buf, int len,
                       const bool forceQueue = false,
                       const int16_t delay = 1000);   // inter-command verzendvertraging in ms

addCommandToQueue(cmd, strlen(cmd));                  // Standaard, 1000 ms vertraging
addCommandToQueue(cmd, strlen(cmd), true);            // forceQueue: omzeil deduplicatie
addCommandToQueue(cmd, strlen(cmd), false, 500);      // Aangepaste verzendvertraging (ms)
```

De wachtrij is een FIFO-buffer met retry/backoff. Hij levert commando's een voor een aan de PIC en handelt seriele fouten af zonder verlies. In OT-Direct-modus toont `loopOTDirect()` daarnaast een high-water-markeerdiagnostiek op de telnet-console. Voorbeeldcommando's:

```cpp
addCommandToQueue(PSTR("TT=20.50"), 8);   // Tijdelijk setpoint 20.5 graden Celsius
addCommandToQueue(PSTR("GW=1"), 4);       // Gateway-modus aan
addCommandToQueue(PSTR("CS=1"), 4);       // Control setpoint 1
```

Zie `OTGW-Core.ino` en `docs/adr/ADR-016-opentherm-command-queue.md` voor volledige semantiek.

---

### 8.13 OpenTherm-berichtverwerking

Het begrijpen van deze pipeline is essentieel voordat je OT-berichtverwerking wijzigt:

```
Ketel/Thermostaat
       |
  OpenTherm-bus (2-draads)
       |
  PIC co-processor (PIC-gatewaymodus) of OTDirect-engine (OT-Direct-modus)
       |
  UART 9600 baud ASCII-regel (bijv. "BA000001\r")   [PIC-gatewaymodus]
  of gedecodeerd OT frame struct                     [OT-Direct-modus]
       |
  handleOTGW() / OTGW-Core.ino
    - leest serieel byte voor byte in sRead[256] (static)
    - bij CR: dispatcht naar processOT()
       |
  processOT(buf, len) / OTGW-Core.ino
    - parset frame type prefix (T=thermostaat, B=ketel, R=response, A=answer, E=error)
    - extraheert 8-hex-digit datawoord
    - decodeert message ID (bits 23-16)
    - decodeert message type (bits 31-28)
    - extraheert getypeerde waarde via OTValueType (f8.8, s16, u16, flag8, status, datetime, ...)
    - werkt OTcurrentSystemState bij (het globale OTdataStruct)
    - controleert mqttlastsent[msgId] throttle timestamp
    - roept sendMQTTData(label, value) aan als throttle toestaat
    - roept sendEventToWebSocket(frame) aan voor elk frame
    - roept publishToSourceTopic() aan bij ingeschakelde bronscheiding
       |
  sendMQTTData(topic, value) / MQTTstuff.ino
    - controleert canPublishMQTT()
    - voegt {TopTopic}/value/{UniqueId}/ namespace toe
    - roept PubSubClient.publish() aan
       |
  MQTT-broker
       |
  Home Assistant / automatiseringsclients
```

De `sRead[256]`-buffer in `handleOTGW()` is een `static` lokale variabele, wat het re-entrancy-veilig maakt. De functie kan worden aangeroepen vanuit zowel de hoofdlus als vanuit de yield-punten van MQTT autoconfig's bestandsleesfunctie.

---

### 8.14 Architecture Decision Records (ADRs)

ADRs documenteren belangrijke architectuurbeslissingen en bevinden zich in `docs/adr/`. Er zijn momenteel meer dan 100 ADRs.

#### Wanneer een ADR raadplegen

Raadpleeg relevante ADRs voordat je wijzigingen aanbrengt aan:
- Architectuur of componentgrenzen
- API-contracten (MQTT, REST, WebSocket)
- Nieuwe afhankelijkheden (bibliotheken)
- Build- of CI-tooling

Voor puur refactoren, bugfixes en kleine functies binnen bestaande patronen is geen ADR vereist.

#### Sleutel-ADRs

| ADR | Onderwerp | Impact |
|-----|-----------|--------|
| ADR-003 | Alleen HTTP/WS, geen HTTPS/WSS | Plain HTTP en WebSocket; beveiligingsmodel is vertrouwd LAN |
| ADR-009 | PROGMEM string literals | Alle literals in flash via `F()` / `PSTR()` |
| ADR-016 | OpenTherm command queue | Altijd `addCommandToQueue()` |
| ADR-019 | REST API versioning | `/api/v2/` is huidig; v0/v1 retourneren 410 Gone |
| ADR-028 | File streaming | Bestanden >2 KB moeten `streamFile()` gebruiken, nooit laden |
| ADR-040 | MQTT source-specific topics | Bronscheiding topicstructuur |
| ADR-049 | String-verbod op protocolpaden | Geen `String`-klasse op MQTT/REST/WebSocket hot paths |
| ADR-050 | Centralized API dispatch | Enkele `kV2Routes[]`-tabel; geen per-route routerwijzigingen |
| ADR-051 | Dual encapsulating structs | `OTGWSettings` / `OTGWState`-architectuur |
| ADR-053 | Large feature buffer allocation | Statische allocatie voor grote per-feature buffers |
| ADR-061 | Platformabstractie | Gebruik `platform.h`-abstracties, geen directe SDK-aanroepen |
| ADR-064 | OTDirect operating-mode architectuur | Gateway / Monitor / Thermostat / Off modi in OT-Direct-modus |
| ADR-079 | Per-component type-headers | Elk subsysteem bezit zijn state + settings structs in `<Component>types.h` |
| ADR-081 | Types vouwen in `<Component>stuff.h` | Amendement op ADR-079: fold in de bestaande stuff-sibling waar die al bestaat |
| ADR-083 | PlatformIO als buildsysteem | `platformio.ini` is de buildconfiguratie; op 2.x bouw je via `build.bat` / `./build.sh` |
| ADR-090 | Re-entrancy guard pattern voor gedeelde scratch buffers | `MQTTAutoConfigSessionLock` en de `inUse`-vlag op `publishToSourceTopic` |
| ADR-092 | NimBLE-Arduino voor BLE-scanner | De SAT BLE-scanner gebruikt NimBLE-Arduino 2.x in plaats van Bluedroid |
| ADR-101 | Flat per-value MQTT-topics | Eén topic per waarde; geen geaggregeerde JSON-payloads |
| ADR-106 | Zelfbeschrijvende MQTT-topicnamen | Nieuwe standaard topicnaamgeving; legacy vorm via `bUseLegacyOtTopics` |
| ADR-146 | Streaming JsonEmit-writer | Geen ArduinoJson; REST-JSON gaat via de streaming `JsonEmit`-writer (`jsonEmit.h`) |
| ADR-174 | On-change MQTT-state opnieuw publiceren als Home Assistant terugkomt | `offline` naar `online` op `homeassistant/status` roept `requestMQTTRepublishAll()` aan; JIT-discovery blijft zoals in ADR-100 |
| ADR-180 | `String`-klasse buiten hot-path-bronbestanden houden | Richtlijnniveau; `evaluate.py` meldt WARN met de aanroepplek |
| ADR-197 | SAT PID v3-regelaar | Huidige PID-regelwet voor Smart Autotune Thermostat, volgens thermo-nova `pid.py` |

#### Levenscyclus

`Proposed` → `Accepted` → `Deprecated` of `Superseded`. Een `Accepted` ADR is bindend. Om een beslissing te herzien: maak een nieuwe ADR die de oude supersedes; markeer de oude als "Superseded by ADR-XXX".

#### Nieuwe ADR aanmaken

Maak een nieuwe ADR aan wanneer je wijziging: een nieuwe afhankelijkheid introduceert, een API-contract wijzigt, het bouwsysteem verandert, of architectuurgrenzen verschuift. Gebruik het formaat:

```
# ADR-NNN-Korte-Titel
## Status: Proposed
## Context
## Decision
## Consequences
## Related
```

Om een Accepted ADR terug te draaien: maak een nieuwe ADR die deze superseded en markeer de oude als "Superseded by ADR-NNN".

---

### 8.15 Bijdragenworkflow

1. Fork de repository op GitHub.
2. Maak een feature branch aan vanaf `dev`: `git checkout -b feature/mijn-functie dev`.
3. Zoek een bestaande backlog-taak: `backlog search "mijn onderwerp" --plain`. Maak er een aan als er geen is.
4. Zet de taak op in progress en wijs aan jezelf toe: `backlog task edit <id> -s "In Progress" -a @jouwnaam`.
5. Schrijf een implementatieplan in de taak voordat je code schrijft.
6. Implementeer de wijziging. Markeer acceptatiecriteria als gereed terwijl je vordert.
7. Voer `python evaluate.py` uit en los alle gerapporteerde problemen op.
8. Bouw en bevestig dat er geen compileerfouten zijn: `build.bat` (Windows) of `./build.sh` (Linux/macOS), dat `esp32-combo` bouwt.
9. Test op echte hardware indien mogelijk. Als er geen hardware beschikbaar is, gebruik dan de OTGW seriele-simulatie-replay (toets `s` / `S` op de telnet-debugconsole, aangestuurd door `state.debug.bOTGWSimulation`) of de Dallas-sensorsimulatie (toets `d`).
10. Schrijf een final summary in de backlog-taak.
11. Open een pull request naar de `dev`-branch, niet naar een release-branch.
12. Vermeld het backlog-taak-ID in de PR-beschrijving.

Pull requests naar een release-branch (`release/1.x`, `release/2.x`) worden niet direct geaccepteerd. Alle merges naar `release/2.x` verlopen via `dev` en worden gecoordineerd door de maintainer.
