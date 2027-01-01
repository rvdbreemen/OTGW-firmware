## Hoofdstuk 11: De OpenTherm Gateway OTGW32

---

Firmware 2.0 ondersteunt precies twee hardwareconfiguraties:

1. **De Original OTGW met een ESP32-S3-module.** De traditionele gateway met de PIC-coprocessor en een LOLIN S3 Mini in de modulesocket (hoofdstuk 2).
2. **De OpenTherm Gateway OTGW32.** Een print met een ESP32-S3 die zelf OpenTherm spreekt, met eigen aansluitingen naar de ketel en naar de thermostaat. Op deze print zit geen PIC. Dit hoofdstuk beschrijft hem. Hoofdstuk 12 zet de twee naast elkaar.

**Wat werkt op de OTGW32:** alles waarvoor de gateway er is (OpenTherm, MQTT, Home Assistant, SAT). Een paar optionele extra's (Bluetooth-sensoren, lange grafiekgeschiedenis, remote telemetry, grotere buffers) hebben PSRAM (extra werkgeheugen) nodig. Sommige OTGW32-printen hebben PSRAM, andere niet. Zonder PSRAM bewaart de grafiek tot 1 uur in plaats van tot 7 dagen, en staat Bluetooth uit. De firmware is voor elke print dezelfde en zoekt zelf naar PSRAM. Ze kan quad-PSRAM gebruiken (het type van 2 MB), geen octal-PSRAM (het type van 8 MB). We verwachten dat een print met octal-PSRAM werkt als een print zonder PSRAM, maar hebben dat niet getest. Ook een OTGW32 met quad-PSRAM hebben we niet getest. Of de firmware op uw print PSRAM gebruikt, ziet u in de webinterface (Geavanceerd, Debuginformatie, Hardware, PSRAM) of aan `psram_found` in `/api/v2/device/info`.

**Ook niet op de OTGW32:** een werkende bypass-stand (bypass heeft een relais op de print nodig, en dat relais is optioneel: printversie 1.0 heeft er geen mogelijkheid voor, op 1.1 is het een aanpassing achteraf, nieuwere printen ondersteunen het, nog steeds als optie. Ook met een relais biedt deze release geen bypass: de firmware stuurt GPIO47 alleen aan voor normale doorgifte), een kant-en-klaar klemmenblok (het 10-polige blok J4 is in de fabriek niet gemonteerd: u monteert het zelf) en PIC-firmware-updates (er is geen PIC).

> **De OTGW32 is nieuw en moet zich in de praktijk nog bewijzen.** De print is versie 1.0 ruim voorbij, en de opties Ethernet en OLED hebben zich in gebruik bewezen. De firmware stuurt het optionele bypass-relais alleen aan voor normale doorgifte; de bypass-stand is niet beschikbaar. Firmware 2.0 ondersteunt de print. Een klein aantal testers gebruikt hem thuis. Onze eigen tests draaien op een testopstelling, zonder echte thermostaat of ketel (een gesimuleerde ketel, en masterstand zonder thermostaat). Nog niet bewezen: hoe het zich gedraagt met verschillende ketels en thermostaten, lange runs, en OTmonitor (een pc-programma voor de OpenTherm Gateway) via poort 25238. Draait u een OTGW32? Stuur dan bij uw melding een capture mee (zie hoofdstuk 7).

**Welke heeft u?** Na de eerste flash laat het apparaat het zien: de webinterface heeft op een Original OTGW een tabblad Advanced, PIC firmware en op een OTGW32 niet, en `hardware_type` in de device info (`/api/v2/device/info`) is `otgw-original` of `otgw32`. Weet u niet zeker welke print u heeft, vraag het dan in het Discord-supportkanaal voordat u flasht: een fabrieksinstallatie wist het apparaat.

### 11.1 Wat het is

- **Processor en geheugen:** een ESP32-S3. Onze testprint heeft 4 MB flash en geen PSRAM (extra werkgeheugen). Andere printen kunnen wel PSRAM hebben, zie hierboven. De firmware zoekt bij het opstarten naar PSRAM.
- **OpenTherm:** de ESP32-S3 stuurt zelf de ketelzijde en de thermostaatzijde aan. De firmware noemt dit OT-Direct (de ESP32 doet het werk dat de PIC op de Original OTGW doet). Er is geen PIC, dus er is ook geen PIC-firmware om bij te werken.
- **Opties in de firmware:** bekabeld Ethernet (een W5500-chip), een klein OLED-schermpje en een ingang voor een Dallas-temperatuursensor worden door de firmware ondersteund. De Ethernet- en OLED-modules zijn optionele extra's en zitten niet op elke print. Ethernet en het OLED-scherm hebben zich op de OTGW32 in gebruik bewezen; ze horen niet bij onze eigen tests op de testopstelling.
- **Voeding:** 5 V via de USB-C-aansluiting, met een voeding van minstens 500 mA (handleiding van Nodo Shop). De OpenTherm-draden voeden de print niet.
- **Aansluitblok:** het 10-polige klemmenblok (J4) is in de fabriek niet gemonteerd; u monteert het zelf. Klem 1 is de klem die het dichtst bij de resetknop zit. Klem 1 en 2 zijn de OpenTherm-lijnen van de ketel en klem 3 en 4 zijn de OpenTherm-lijnen van de thermostaat. Klem 5 heeft het opschrift DI: die is via een serieweerstand van 330 ohm met GPIO 5 verbonden, met een pull-up van 3,3 k en een condensator van 470 pF naar massa. Klem 6 tot en met 10 voeren voeding, massa en de 1-wire-lijn, maar de volgorde kennen we nog niet. Sluit op klem 6 tot en met 10 niets aan zolang die niet is gedocumenteerd. **Waarschuwing: het DI-pad (GPIO 5, de S0-standaard) en het 1-wire-pad (GPIO 4) zijn 3,3 V-ingangen en zijn niet 5 V-tolerant. Sluit geen S0-meter of sensor aan die ze op 5 V of 12 V aanstuurt** (gemeld door de hardware-eigenaar van de print). Ongebruikte GPIO's van de ESP32-S3 zijn op de print niet uitgevoerd (een drukke tweelaagse print), reken dus niet op reservepinnen.
- **Wat het apparaat meldt:** `GET /api/v2/device/info` toont `hardware_type` `otgw32` en de hardwaremodus `OT-Direct`. MQTT publiceert hetzelfde als `otgw-firmware/hardware_type` en `otgw-firmware/hardware_mode`.

### 11.2 De werkstanden

OT-Direct kent deze standen. Kies er een in de webinterface (Settings, OT-Direct mode; de webinterface vraagt om bevestiging), via REST (`POST /api/v2/otdirect/mode?mode=...`) of met het commando `GW=`.

| Stand | Wat hij doet | Commando |
|---|---|---|
| **Gateway** (standaard) | Zit tussen thermostaat en ketel zoals de PIC dat doet: stuurt de berichten van de thermostaat door, beantwoordt er een aantal zelf en past de overrides toe (SAT, `CS=`, `TT=` enzovoort). | `GW=1` |
| **Monitor** | Stuurt elk bericht ongewijzigd door en logt alles. Er wordt niets overschreven. | `GW=0` of `GW=M` |
| **Master** | Het apparaat is de OpenTherm-master en vraagt de ketel zelf uit. Deze stand is bedoeld voor een ketel zonder thermostaat: stuurt een thermostaat zijn eerste geldige bericht, dan schakelt het apparaat over naar gatewaystand. | `GW=2` of `GW=S` |
| **Loopback** | Een teststand met gesimuleerde ketelantwoorden. Er is geen hardware voor nodig. | `GW=L` |

Een vijfde stand, **bypass** (de thermostaat via een relais rechtstreeks op de ketel), staat op sommige plaatsen genoemd, maar deze release biedt die niet aan (de firmware stuurt het relais alleen aan om de thermostaat via de gateway verbonden te houden, nooit om die te omzeilen): kiest u bypass, dan valt het apparaat terug op gateway en antwoordt `GW=P` met `NG`. Reken dus niet op bypass.

**Als de OTGW32 geen stroom heeft,** is de thermostaat alleen rechtstreeks met de ketel verbonden als het optionele bypass-relais is gemonteerd. Zonder dat relais kan de thermostaat de ketel niet bereiken zolang de OTGW32 uit staat. Printversie 1.0 heeft geen mogelijkheid voor het relais, op 1.1 is het een aanpassing achteraf en nieuwere printen ondersteunen het als optie. We hebben dit niet op een print getest.

De stand staat in de instelling `OTDmode` en blijft na een herstart bewaard. In gatewaystand luistert het apparaat bij het opstarten 5 seconden naar de thermostaat. Hoort het er geen, dan draait het alleen die start in masterstand; bij de volgende start kijkt het opnieuw.

Verschijnt er later een thermostaat, dan schakelt het apparaat zelf van masterstand naar gatewaystand en blijven de commando's die u gaf (`CS=`, `HW=`, `TT=` enzovoort) gelden. Dat gebeurt ook als u zelf voor masterstand koos. De opgeslagen stand verandert niet. Gaat de thermostaat weer weg, dan blijft het apparaat in gatewaystand en vraagt het na ongeveer 3 seconden de ketel zelf uit.

In masterstand zendt het apparaat ongeveer één bericht per seconde, net als de PIC. Elke waarde komt aan de beurt: de ketelstatus elke 2 tot 4 seconden, de aanvoertemperatuur ongeveer elke 10 tot 15 seconden, de retourtemperatuur en de modulatie ongeveer elke 15 tot 23 seconden, de meeste andere temperaturen ongeveer elke minuut en tellers ongeveer elke 10 minuten. Na een herstart kan het enkele minuten duren voordat alle waarden er zijn. De tijd tussen twee berichten stelt u in met **Berichtinterval** (`MI=`, 100 tot 1275 ms, standaard 1000). Met een lagere waarde zendt het apparaat sneller; een waarde boven 1000 werkt als 1000.

Kiest u masterstand terwijl er een thermostaat is aangesloten, dan wordt die keuze opgeslagen en blijft gatewaystand draaien. Wilt u masterstand met een aangesloten thermostaat, zet dan eerst **Thermostaat doorgeven (slave-passthrough)** uit en kies daarna masterstand. De thermostaat krijgt dan geen antwoord. Draait masterstand al, dan werkt het uitzetten meteen.

### 11.3 Eerste installatie en bijwerken

- **Eerste installatie via USB:** gebruik `flash_otgw.bat` (Windows) of `./flash_otgw.sh` (Linux en macOS) uit de release-zip. Een fabrieksinstallatie wist het apparaat: het WiFi-wachtwoord en de instellingen zijn weg. De tool vindt de USB-poort zelf. (De oudere flashgids geldt alleen voor de 1.x ESP8266.)
- **Bijwerken via WiFi:** open `http://<device-ip>/update` en geef de release-zip. De instellingen blijven bewaard; bewaar ze toch eerst.

> **Voor u bijwerkt:** gedurende 1 tot 2 minuten is de thermostaat niet met de ketel verbonden en draait de ketel op zijn eigen instellingen. Kies een moment waarop niemand de komende minuten een warm huis nodig heeft.
- **Flashindeling:** safeboot 960 KB, firmware 2368 KB, webbestanden 640 KB. Een apparaat met een oudere indeling heeft de eenmalige USB-migratie nodig (`flash_otgw --migrate --host <ip>`).

### 11.4 Hoe het apparaat merkt dat het een OTGW32 is

De release-image is een en dezelfde voor beide configuraties. Bij het opstarten zoekt de firmware, in de standaardinstelling (Hardwarebord: Automatisch herkennen), maximaal 3 keer naar een PIC. Antwoordt er een PIC, dan is het apparaat een Original OTGW en wordt dat onthouden. Antwoordt er geen en is de module geen LOLIN S3 Mini of S3 Mini Pro, dan start OT-Direct. Op een LOLIN-module waarop geen PIC antwoordt, start OT-Direct niet: het apparaat blijft in een verminderde toestand met de PIC-verbinding open.

U kunt Hardwarebord zelf op OTGW32 zetten. Het apparaat zoekt dan eenmalig naar een PIC en start OT-Direct als er geen is; dat scheelt bij elke start tot twee zoekpogingen.

Een OTGW32 met een ESP32-S3FH4R2-chip (flash en PSRAM in de chip, zoals op de LOLIN S3 Mini) wordt voor een LOLIN-module aangezien. Met Automatisch herkennen start OT-Direct dan niet vanzelf: zet Hardwarebord op OTGW32. Het bedrade netwerk blijft op zo'n print uit. We hebben dit in de code gelezen en niet op een print getest.

### 11.5 Wat de webinterface toont

De webinterface volgt wat het apparaat meldt (`otcommandinterface`), niet de naam van de print:

- Het tabblad **PIC firmware** (Advanced) is verborgen.
- De verbindingskaart toont **OT-Direct** in plaats van de PIC-verbinding; de commandoprompt toont `OT ›` in plaats van `PIC ›`.
- De panelen **OT-Direct overrides** en **OT-Direct status** en de instelling voor de OT-Direct-stand worden getoond.
- De rest is gelijk: Home, Monitor, SAT, Settings.

### 11.6 Optionele extra's die PSRAM nodig hebben, en andere grenzen

De kern van de gateway hangt niet af van PSRAM. De punten over de grafiekgeschiedenis, Bluetooth, de diagnose-recorder, remote telemetry en MQTT gelden voor een print zonder PSRAM dat de firmware kan gebruiken (`psram_found` is `0` in `/api/v2/device/info`). De punten over REST en de pinnen gelden voor elke OTGW32.

- **Grafiekgeschiedenis** (Monitor, Graph) bewaart tot 1 uur. Met PSRAM is dat tot 7 dagen. Na een herstart begint ze leeg.
- **Bluetooth (BLE) staat uit** omdat het PSRAM nodig heeft: de instelling is zichtbaar maar wordt geweigerd. Een Bluetooth-kamersensor kan dus op een OTGW32 zonder PSRAM niet voor SAT dienen.
- **REST:** tot 4 verzoeken worden tegelijk beantwoord zolang er genoeg geheugen vrij is. Is het geheugen krap, dan krijgt een verzoek dat naast een lopend verzoek binnenkomt HTTP 503 `Retry-After: 1`. `rest_max_inflight` in `/api/v2/health` toont het huidige aantal. De geheugenregel is gemeten op een Original OTGW met PSRAM.
- **Diagnose-recorder en remote telemetry:** niet beschikbaar. Gebruik het capturescript uit de flash-zip (hoofdstuk 7).
- **MQTT:** het apparaat verstuurt een bericht alleen als er genoeg geheugen vrij is. Is het geheugen krap, dan kan een bericht wegvallen.
- **Pinnen:** bekabeld Ethernet (W5500) gebruikt SPI op GPIO 11, 12, 13, 14 en 15, en de 1-Wire-ingang voor Dallas-sensoren zit op GPIO 4 (hardware-informatie van een OTGW32-bezitter, in overeenstemming met de pinnentabel in `docs/hardware/PINOUT.md`). Op een OTGW32 begint de Dallas-pin op GPIO 4: een installatie die nog de oude standaard heeft (GPIO 10, een pin die de print zelf gebruikt) wordt eenmalig naar 4 verplaatst, en een pin die u zelf koos wordt nooit gewijzigd. Het tellen van een S0-energiemeter blijft beschikbaar en heeft een ingangspin nodig. Pin 5 (DI) van het klemmenblok is via een serieweerstand van 330 ohm met GPIO 5 verbonden, met een pull-up van 3,3 k en een condensator van 470 pF naar massa, en is een digitale ingang voor algemeen gebruik; de 1-wire-lijn (GPIO 4, met een pull-up van 3,3 k en een condensator van 470 pF naar massa) is bedoeld voor DS18x20-temperatuursensoren. De oude S0-standaard (GPIO 12) is een W5500-pin, dus op een OTGW32 begint de S0-pin op GPIO 5, het DI-pad; een installatie die nog de oude standaard heeft wordt eenmalig naar 5 verplaatst, en een pin die u zelf koos wordt nooit gewijzigd. Pulsen tellen op het DI-pad is nog niet getest met een S0-meter. **Waarschuwing: het DI-pad (GPIO 5, de S0-standaard) en het 1-wire-pad (GPIO 4) zijn 3,3 V-ingangen en zijn niet 5 V-tolerant. Sluit geen S0-meter of sensor aan die ze op 5 V of 12 V aanstuurt** (gemeld door de hardware-eigenaar van de print). De S0-teller start niet op een pin die de ingeschakelde 1-wire-sensoren gebruiken. De GPIO-uitgang is niet beschikbaar op een OTGW32: er is geen pad voor, dus de instelling is verborgen in de web-UI en wordt geweigerd (het veld `has_output_pin` van `GET /api/v2/device/info` is op dit board false). De ESP32-S3-module zelf heeft ongebruikte pinnen die niet naar een connector zijn doorgevoerd.

### 11.7 Wat gelijk is aan de Original OTGW

- **SAT** is beschikbaar. Het is op OT-Direct de enige regelaar die in de firmware is ingebouwd; zonder SAT regelt de thermostaat de ketel zoals gebruikelijk. In gatewaystand werkt het via het regelsetpunt en het CH-enable-bit van het doorgestuurde statusbericht. Een capture met een echte thermostaat waarin de ketel SAT volgt op een OTGW32, ontbreekt nog.
- **MQTT, Home Assistant, de REST-API en de webinterface** werken gelijk. De discovery is just-in-time, dus een OTGW32 krijgt alleen entiteiten voor de OpenTherm-berichten die hij heeft gezien.
- **Poort 25238** (voor OTmonitor en de OpenTherm Gateway-integratie van Home Assistant) wordt op OT-Direct regel voor regel nagebootst en staat standaard uit. Hij is op een OTGW32 niet met OTmonitor getest. Een PIC-firmware-upgrade via OTmonitor bestaat op deze print niet.
- **Retourtemperatuur:** in gatewaystand vraagt het apparaat die aan de ketel in de ruimte van een ondersteund thermostaatverzoek en antwoordt de thermostaat uit zijn cache.

### 11.8 Wat getest is, en wat niet

Getest op een OTGW32-testapparaat: detectie bij het opstarten (OT-Direct, geen PIC), loopback en masterstand, SAT met de ingebouwde simulatie, MQTT en de webinterface, bijwerken via WiFi met safeboot, en geheugen- en MQTT-metingen zonder PSRAM.

Niet in onze eigen tests op een OTGW32: een echte thermostaat op de bus, een echte ketel in gateway- of monitorstand, Ethernet en het OLED-scherm (beide door anderen in gebruik bewezen), OTmonitor via poort 25238, de eerste installatie via USB, en lange runs. Dat laten de meldingen uit het veld zien.
