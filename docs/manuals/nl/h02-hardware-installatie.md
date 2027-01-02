## Hoofdstuk 2: Hardware en Installatie

### Ondersteunde hardware

#### NodoShop Original OTGW met LOLIN S3 Mini

De 2.x-firmware draait op de NodoShop Original OTGW met een LOLIN S3 Mini (ESP32-S3) in de Wemos D1 mini-voet. De S3 Mini past in de Wemos D1 mini-voet: elk signaal van de Original OTGW komt uit op de S3-GPIO achter het bijbehorende gaatje. De PIC blijft zitten. U flasht een enkel image, `esp32-combo`, dat bij het opstarten de PIC detecteert en in PIC-gatewaymodus draait. **LOLIN S3 Mini Pro:** de firmware herkent hem nog wel, maar het display werkt niet (getest door de beheerder), dus hij wordt niet aanbevolen. Gebruik de LOLIN S3 Mini, die is getest.

Kenmerken:

- PIC16F88 of PIC16F1847 co-processor voor de OpenTherm bus
- ESP32-S3 (LOLIN S3 Mini) in de Wemos D1 mini-voet
- 4 MB SPI-flash met een safeboot-partitielayout: een firmwareslot plus een updater voor firmware-updates via WiFi (zie Partitietabel hieronder)
- I2C-header voor de externe watchdog en een optioneel SSD1306 OLED-display
- 1-Wire GPIO voor Dallas DS18B20 temperatuursensoren
- Bluetooth LE radio voor BLE-temperatuursensoren
- De RGB-led op de LOLIN-module toont de WiFi-status
- Geen Ethernet en geen OT-Direct-hardware

De 1.x-lijn (onderhoudsbranch `otgw-1.x.x`) draait op de Wemos D1 mini (ESP8266). Terug naar 1.x betekent de Wemos D1 mini terug in de voet zetten en een 1.x-release flashen; een 1.x-zip draait niet op een S3.

#### De OpenTherm Gateway OTGW32

De tweede ondersteunde configuratie is de OpenTherm Gateway OTGW32: een ESP32-S3-print zonder PIC die zelf OpenTherm spreekt (OT-Direct). Het is een nieuw apparaat (de print is versie 1.0 ruim voorbij) dat zich nog in het veld moet bewijzen. Het 10-polige klemmenblok (J4) is in de fabriek niet gemonteerd. Hoofdstuk 11 beschrijft hem en Hoofdstuk 12 vergelijkt hem met de Original OTGW.

#### DIYLESS OpenTherm-shields op een LOLIN S3 Mini (communityboard)

Een LOLIN S3 Mini met de DIYLESS OpenTherm Master-shield (ketelkant) en Slave-shield (thermostaatkant) op zijn D1-mini-headers gestapeld kan de firmware draaien als OT-Direct-gateway, zoals de OTGW32 maar zonder step-up, bypassrelais of Ethernet (ADR-357). Het is een communityboard, bijgedragen door Crash-Evans, en niet een van de twee ondersteunde configuraties. De shields gebruiken deze pinnen:

| Shieldlijn | Gat op de LOLIN S3 Mini | GPIO |
|---|---|---|
| Master in (van de ketel) | D2 | 35 |
| Master uit (naar de ketel) | D1 | 36 |
| Slave in (van de thermostaat) | D6 | 13 |
| Slave uit (naar de thermostaat) | D7 | 11 |

Automatisch herkennen kan deze stapel niet herkennen: een LOLIN S3 Mini waarop geen PIC antwoordt, kan ook een Original OTGW met een kapotte PIC zijn. Kies hem zelf met de instelling **Hardwarebord** (volgende paragraaf).

**Dit bord herstarten en bijwerken.** Bij een tester bleef de gateway na een herstart door de software stil tot de stroom eraf ging, en in die tijd brandde de ketel uit zichzelf. De oorzaak is nog niet bekend. Daarom herstart de firmware dit bord niet uit zichzelf en weigert ze een herstart of update vanaf de webpagina:

- **Herstarten:** haal 10 seconden de stroom eraf en zet hem er weer op. De nachtelijke herstart en de herstart na lange wifi-problemen gebeuren op dit bord niet; het blijft proberen opnieuw te verbinden.
- **Instellingen die een herstart nodig hebben,** en een `settings.ini` die u uploadt: die gaan in nadat u de stroom eraf hebt gehaald.
- **Reset Wireless** wist de wifi-instellingen. Het toegangspunt voor de configuratie verschijnt nadat u de stroom eraf hebt gehaald.
- **Bijwerken:** via USB met `flash_otgw`, niet via wifi. Bewaar eerst een kopie van `settings.ini` en kies 1 (bijwerken met behoud van uw instellingen). Trek de USB-kabel los en haal 10 seconden de stroom eraf als het programma daarom vraagt: de instellingen en de bordkeuze gelden pas daarna. Kies niet 2: de webpagina's blijven dan oud, en dit bord weigert de reparatie op de updatepagina. Keuze 3 wist de instellingen en de bordkeuze: haal 10 seconden de stroom eraf, kies opnieuw DIYLESS, sla op, wacht 10 seconden en haal nog een keer de stroom eraf. Deze stappen zijn niet getest op een DIYLESS-bord.

Zolang u DIYLESS niet opnieuw hebt gekozen en de stroom eraf hebt gehaald, herkent de firmware het bord niet en kan ze het herstarten. Ook een crash kan het bord nog herstarten. Blijft de gateway stil, haal dan 10 seconden de stroom eraf.

#### Andere boards

OTGW-firmware kan in principe ook gebouwd worden voor andere ESP32-S3-boards, maar is uitsluitend getest en ondersteund op de NodoShop OTGW-hardware. De PIC co-processor op het NodoShop-printje is specifiek afgesteld op de OTGW-bedrading. Gebruik van andere hardware valt buiten de scope van dit handboek.

---

### Het hardwarebord kiezen

In de webinterface, Instellingen, Systeem, vertelt **Hardwarebord** de firmware op welk bord ze draait. De keuze gaat in na een herstart. Kiest u DIYLESS, wacht dan na het opslaan 10 seconden en haal in plaats daarvan 10 seconden de stroom eraf.

| Optie | Waarde | Gebruik |
|---|---|---|
| Automatisch herkennen (standaard) | 0 | De Original OTGW en de OTGW32. Een PIC die antwoordt betekent een Original OTGW (S3 Mini of S3 Mini Pro, onderscheiden door de IMU van de Pro) en wordt onthouden; geen PIC betekent OTGW32 voor die start, behalve op een LOLIN-module: daar start OT-Direct dan niet. |
| Original OTGW (LOLIN S3 Mini) | 1 | Een Original OTGW met een LOLIN S3 Mini. |
| Original OTGW (LOLIN S3 Mini Pro) | 3 | Een Original OTGW met een LOLIN S3 Mini Pro. |
| OTGW32 | 2 | De OTGW32. Een PIC die antwoordt zet hem toch terug naar Original OTGW. |
| DIYLESS-shields op LOLIN S3 Mini | 4 | De DIYLESS-stapel hierboven. Draait alleen op een LOLIN S3 Mini (de firmware leest het moduletype uit de eFuse van de chip) waarop geen PIC antwoordt. Op een Original OTGW zet een PIC die antwoordt hem naar Original OTGW; op elke andere module valt hij terug op Automatisch herkennen. |

Staat Hardwarebord op Automatisch herkennen, is de module een LOLIN S3 Mini en antwoordt er geen PIC, dan toont de instelling een opmerking: dat is een Original OTGW waarvan de PIC niet reageert of een DIYLESS-stapel, en alleen u weet welke. De waarden zijn de REST-sleutel `boardmode` (`/api/v2/settings`).

### Hardware-capability-vlaggen (boards.h)

Het headerbestand `boards.h` definieert compile-time capability-vlaggen die bepalen welke code in de firmwarebinary wordt opgenomen. Deze vlaggen zijn nuttig bij het lezen van buildlogs of bij bijdragen aan de firmware.

| Vlag | Meegecompileerd in esp32-combo | Betekenis |
|---|---|---|
| `HAS_PIC` | 1 | Ondersteuning voor de PIC co-processor. Omvat OTGWSerial, PIC-detectie, PIC-firmware-upgrade en I2C-watchdog. |
| `HAS_DIRECT_OT` | 1 | OT-Direct-modus, alleen gebruikt op hardware zonder PIC. Omvat OTDirect.ino en de opentherm_library. |
| `HAS_ETH_CAPABLE` | 1 | Ethernet-ondersteuning, alleen gebruikt met Ethernet-hardware. Omvat Ethernet.ino en de EthernetESP32-bibliotheek. |

Het `esp32-combo`-image bevat zowel het PIC-pad als het OT-Direct-pad en kiest er bij het opstarten een (`HAS_RUNTIME_HW_DETECT`). Op de Original OTGW detecteert het de PIC en draait het in PIC-gatewaymodus. `build.bat` (Windows) of `./build.sh` (Linux/macOS) bouwt dit image.

Applicatiecode bewaakt platformspecifieke blokken met `#if HAS_PIC`, `#if HAS_DIRECT_OT` en `#if HAS_ETH_CAPABLE`. Gebruiksvriendelijke runtimecontroles maken gebruik van de helperfuncties `isPICEnabled()` en `isOTDirectEnabled()`, die een runtimedetectielaag toevoegen bovenop de compile-time vlag.

---

### GPIO-pintoewijzingen

De volgende tabel toont de GPIO-toewijzingen voor de Original OTGW zoals gedefinieerd in `boards.h`. De S3 Mini en S3 Mini Pro zitten in de Wemos D1 mini-voet, dus elk signaal staat bij het gaatje in de voet. De firmware detecteert bij het opstarten of er een Mini of een Mini Pro in zit. Applicatiecode gebruikt de `PIN_*`-constanten en verwijst nooit rechtstreeks naar gaatjeslabels of ruwe GPIO-nummers.

#### Original OTGW met LOLIN S3 Mini / S3 Mini Pro

| Functie | Gaatje in voet | S3 Mini GPIO | S3 Mini Pro GPIO | Opmerkingen |
|---|---|---|---|---|
| PIC UART (ESP TX naar PIC RX) | TX | 43 | 43 | Seriele verbinding met de PIC |
| PIC UART (ESP RX van PIC TX) | RX | 44 | 44 | Seriele verbinding met de PIC |
| I2C SCL | D1 | 36 | 11 | Watchdog + OLED |
| I2C SDA | D2 | 35 | 12 | Watchdog + OLED |
| Button | D3 | 18 | 13 | Config/reset, actief LOW |
| LED1 | D4 | 16 | 14 | Actief LOW |
| PIC reset | D5 | 12 | 40 | Reset van de PIC co-processor |
| LED2 | D0 | 4 | 41 | Actief LOW |
| RGB-statusled | (op de module) | 47 | 8 | WiFi-status |

---

### Fysieke aansluitingen

#### OpenTherm bus bedrading

De OTGW wordt aangesloten in serie op de twee-draads OpenTherm bus tussen de thermostaat en de ketel. De volgorde is: **thermostaat > OTGW > ketel**.

```
  [Thermostaat] ──── OT-bus ──── [OTGW] ──── OT-bus ──── [Ketel]
```

De OpenTherm bus is polariteitsonafhankelijk: het maakt niet uit welke draad u op welke aansluitklem aansluit. U knipt de bestaande bedrading tussen thermostaat en ketel door en plaatst de OTGW daartussen. De OTGW heeft daarnaast een eigen voeding nodig (zie Voeding hieronder).

**Aansluitstappen:**

1. Zet de cv-installatie uit via de schakelaar op de ketel.
2. Koppel de twee OpenTherm-draden los van de thermostaataansluitingen op de ketel.
3. Sluit deze twee draden aan op de OTGW-aansluitklemmen gemarkeerd als "THERMOSTAT" (of "T").
4. Gebruik twee nieuwe draden van minimaal 0,5 mm2 om de OTGW te verbinden met de ketel. Sluit aan op de aansluitklemmen gemarkeerd als "BOILER" (of "B") op de OTGW en op de OpenTherm-ingang van de ketel.
5. Controleer of alle klemmen goed vastgedraaid zijn.

**Let op:** Gebruik uitsluitend de voor de OTGW bestemde aansluitklemmen. Andere aansluitingen op de ketel (220V, potentiaalvrij) zijn niet bedoeld voor OpenTherm.

**Nieuwe PIC:** een PIC rechtstreeks uit de fabriek start in monitor mode: hij luistert alleen en geeft de bus door, dus commando's als `CS=` of `TT=` doen niets. Stuur een keer `GW=1` (via de commandobalk in de webinterface of poort 25238); de PIC bewaart de modus in zijn EEPROM en houdt hem vast. Een PIC die al met een eerdere OTGW-firmware draaide, houdt de modus die hij heeft.

#### Voeding

De OTGW heeft een eigen voeding nodig. Hij krijgt geen stroom uit de OpenTherm-draden, ook niet als de ketel en de thermostaat zijn aangesloten. Welke voeding u nodig hebt, hangt af van de print. Kijk bij een Original OTGW naar de voedingsaansluiting op de print, niet alleen naar het versienummer:

| Print | Voeding |
|---|---|
| Original OTGW met een USB-aansluiting op de print (versie 2.3 en nieuwer, ook 2.12 en 2.13) | 5 V op die USB-aansluiting (USB-B, of USB-C op nieuwere versies), niet op de WiFi-module |
| Original OTGW met een ronde voedingsaansluiting (oudere prints) | 19 tot 24 V gelijkspanning op die aansluiting, plus op de middenpen |
| OTGW32 | 5 V via USB-C |

Voor een Original OTGW met een USB-aansluiting noemen de handleidingen van Nodo Shop 500 mA of 1 A, afhankelijk van de versie; een voeding van 1 A is goed voor allemaal. Voor de OTGW32 noemt Nodo Shop 500 mA. Gebruik een korte, goede kabel: een zwakke voeding of een dunne kabel is een veelvoorkomende oorzaak van herstarts. Twijfelt u over uw print, kijk dan in de handleiding van Nodo Shop voor uw versie.

> **Original OTGW: gebruik de USB-aansluiting van de OTGW-print, niet die van de WiFi-module.** De handleiding van Nodo Shop zegt dat u geen USB-kabel op de WiFi-module mag aansluiten zolang die in de print zit. Dat staat er voor de Wemos D1 mini; doe hetzelfde met een S3 Mini.

---

### ESP32-S3 partitietabel

De ESP32-S3-firmware gebruikt een aangepaste partitielayout voor 4 MB flash (ADR-191). De firmware past er geen twee keer in. Daarom is er in plaats van twee firmwaresloten een enkel firmwareslot, plus een kleine updater (safeboot) die nieuwe firmware via WiFi installeert:

| Partitie | Offset | Grootte | Doel |
|---|---|---|---|
| nvs | 0x9000 | 20 KB | Non-volatile storage (WiFi-gegevens) |
| otadata | 0xE000 | 8 KB | OTA state |
| safeboot | 0x10000 | 960 KB | Updater voor firmware-updates via WiFi |
| app0 | 0x100000 | 2368 KB | Applicatiefirmware |
| spiffs | 0x350000 | 640 KB | LittleFS filesystem (webinterface, instellingen, PIC-firmware) |
| coredump | 0x3F0000 | 64 KB | Core dump opslag |

> **Let op**: Een unit met de eerdere layout (een vroege 2.0.0-alpha) moet eenmalig via USB gemigreerd worden (`flash_otgw --migrate --host <ip>`). Daarna werken firmware-updates via WiFi. Zie [Firmware-updates via WiFi](../../guides/WIFI_FIRMWARE_UPDATE.md) (Engels).

---

### Optionele hardware

#### Ethernet

De Original OTGW heeft geen Ethernet. De Ethernet-instellingen in de webinterface gelden alleen voor Ethernet-hardware.

#### SSD1306 OLED-display

Een 128x64 pixels OLED-display via I2C biedt lokale statusweergave zonder browser. Het display toont vijf pagina's die u met een druk op de knop doorloopt (een druk op een slapend display maakt het wakker op pagina 1; nog een druk na pagina 5 zet het uit):

1. Netwerk (WiFi-netwerknaam of Ethernet, IP-adres, MQTT-broker en status)
2. OpenTherm-status (hardwaremodus, busstatus, vlam, temperaturen)
3. Apparaat (firmwareversie, hostnaam, uptime, heap). Een stabiele build toont de kale versie (`FW 2.0.0`); een prerelease-build voegt de prerelease-tag toe
4. Dashboard (belangrijkste temperaturen en vlam-, CH- en DHW-status)
5. Verwarming (kamersetpoints en aanvoertemperaturen van verwarmingscircuit 1 en 2)

Aansluiting via de I2C-header van de Original OTGW. Het display wordt automatisch herkend op I2C-adres 0x3C.

Het display schakelt uit na 30 seconden zonder knopdruk; deze timeout staat vast. Zolang de AP-fallback open staat (paragraaf 6.1.3) blijft het display aan en toont het hoe u verbinding maakt.

#### Dallas DS18B20 temperatuursensoren

Maximaal 16 DS18B20 temperatuursensoren kunnen worden aangesloten op de 1-Wire bus. De sensoren delen een enkele GPIO-pin (parasitaire voeding of externe 3,3V voeding met pull-up weerstand van 4,7 kOhm).

De standaard GPIO-pin is GPIO 10. De pin is instelbaar via de webinterface (bereik 0 tot 16). Elke sensor heeft een uniek 64-bits adres en kan worden voorzien van een beschrijvend label via de webinterface. Alle sensorwaarden worden gepubliceerd via MQTT en zijn beschikbaar in Home Assistant via auto-discovery.

> **Opmerking voor gebruikers die upgraden van versies voor v1.0.0**: De standaard Dallas GPIO-pin is gewijzigd van GPIO 13 (D7) naar GPIO 10 (SD3) in v1.0.0. Als uw sensoren niet meer werken na een upgrade, controleer dan de Dallas GPIO-instelling in Instellingen en wijzig deze eventueel terug naar 13.

> **Van een Wemos D1 mini (1.x) naar een S3 Mini (2.x): stel de pin opnieuw in.** De instelling is een GPIO-nummer, geen gaatje op de printplaat, en hetzelfde gaatje heeft op de S3 een ander GPIO-nummer. Zet u uw 1.x-instellingen terug of houdt u het oude nummer, dan komt de 1-Wire-bus op een ander gaatje uit en verdwijnen de sensoren. Voorbeeld: een sensor op gaatje D7 is GPIO 13 op de Wemos, maar GPIO 11 op de S3 Mini. Hetzelfde geldt voor de pin van de S0-teller en de GPIO-uitgang.

| Gaatje | Wemos D1 mini GPIO (1.x) | S3 Mini GPIO (2.x) | S3 Mini Pro GPIO (2.x) | Vrij voor een sensor op de Original OTGW? |
|---|---|---|---|---|
| D6 | 12 | **13** | 39 | Ja |
| D7 | 13 | **11** | 38 | Ja |
| D8 | 15 | **10** | 37 | Ja |
| D0 | 16 | 4 | 41 | Nee: LED2 |
| D1 | 5 | 36 | 11 | Nee: I2C (watchdog, OLED) |
| D2 | 4 | 35 | 12 | Nee: I2C (watchdog, OLED) |
| D3 | 0 | 18 | 13 | Nee: knop |
| D4 | 2 | 16 | 14 | Nee: LED1 |
| D5 | 14 | 12 | 40 | Nee: PIC-reset |

De firmware weigert een pin die het bord zelf gebruikt: de sensoren starten dan niet en het telnet-log meldt waarom. Op de S3 Mini Pro zijn de vrije gaatjes D6, D7 en D8 GPIO 39, 38 en 37; sinds beta.125 accepteert de instelling elke S3-GPIO (0 tot 21 en 26 tot 48). De S3 Mini Pro-nummers voor D6 tot D8 komen uit de SPI-pinnen van de Arduino-borddefinitie (`lolin_s3_mini_pro`); de andere rijen staan in [PINOUT.md](../../hardware/PINOUT.md), paragraaf 3a en 4a.

Bedrading van een DS18B20 sensor:

- Verbind VDD met 3,3 V (of gebruik parasitaire voedingsmodus met VDD aan GND).
- Verbind GND met massa.
- Verbind DATA met de geconfigureerde GPIO-pin.
- Voeg een 4,7 kOhm pull-up weerstand toe tussen VDD en DATA.

#### S0-pulsaansluiting voor energiemeters

De S0-ingang maakt het mogelijk een S0-compatibele energiemeter (bijv. een slimme meter of zonnepaneelomvormer) aan te sluiten. Elke puls wordt geteld en omgezet naar momentaan vermogen (W) en gecumuleerde energie (kWh). De waarden worden gepubliceerd via MQTT.

#### BLE temperatuursensoren

Op de ESP32-S3 kunnen tot vier Xiaomi LYWSD03MMC Bluetooth LE sensoren worden uitgelezen; de LOLIN S3 Mini hebben allebei de BLE-radio. De firmware scant passief via het BTHome v2-protocol: de sensoren zenden hun waarden uit als advertisements, er is geen koppeling of verbinding nodig. Ruimtetemperatuur en luchtvochtigheid van deze sensoren worden gebruikt voor de SAT multi-zone middeling en als individuele sensorentiteiten gepubliceerd naar Home Assistant.

---

### Firmware flashen

#### Eerste installatie via flash_otgw (aanbevolen)

Een nieuwe S3 Mini flasht u de eerste keer via USB. De release-zip (`OTGW-firmware-esp32-combo-<versie>-flash.zip`) bevat de flashscripts `flash_otgw.bat` (Windows) en `flash_otgw.sh` (Linux/macOS) en een merged-full image dat bootloader, partitietabel, firmware en filesystem combineert in een enkel bestand dat op adres 0x0 wordt geflasht.

De scripts hebben geen Python nodig: bij het eerste gebruik downloaden ze de standalone esptool van Espressif naar `./tools/esptool/`. Een kale run toont een menu (zie hieronder). Keuze 4, de factory reset, wist de flash en schrijft het merged-full image: WiFi-gegevens en instellingen worden daarbij verwijderd.

**Vereisten:**

- Een USB-kabel tussen uw computer en de USB-poort van de S3 Mini. Haal de S3 Mini eerst uit de OTGW-print (zie Voeding hierboven)
- De S3 Mini gebruikt de ingebouwde ESP32-S3 USB-Serial/JTAG interface (Espressif VID 0x303A, PID 0x1001), normaal geen extra driver nodig. Een nieuw board met nog de fabrieksfirmware kan tot de eerste flash als PID 0x4001 verschijnen; `flash_otgw` vindt beide zonder `--port`
- Linux: het script schakelt over op `sudo` als uw gebruiker niet in de `dialout`-groep zit. Om dat te voorkomen voegt u uw gebruiker toe aan de groep (`sudo usermod -aG dialout $USER`, dan uitloggen en weer inloggen)

**Stappen:**

1. Pak de release-zip uit en sluit de USB-kabel aan op de S3 Mini.

2. Open een terminal in de uitgepakte map en start het script:

```bash
flash_otgw.bat          # Windows
./flash_otgw.sh         # Linux/macOS
```

3. Het script toont een menu. Kies voor een nieuw board 4 (Factory reset) en typ `ERASE` als het daarom vraagt. Bij deze keuze neemt het script het merged-full image uit de map. Het detecteert de seriele poort automatisch via USB VID/PID. Als autodetectie niet lukt, of als er meer dan een S3 is aangesloten, geef de poort dan zelf op:

```bash
flash_otgw.bat --port COM3              # Windows
./flash_otgw.sh --port /dev/ttyACM0     # Linux
./flash_otgw.sh --port /dev/cu.usbmodem-XXXX  # macOS
```

4. Na het flashen herstart het apparaat automatisch.

Een kale `flash_otgw`-run toont een menu. Optie 1 behoudt uw WiFi-login en uw instellingen: ze worden eerst uit de unit opgeslagen (het menu vraagt het IP-adres van de unit) en daarna teruggezet. Optie 2 werkt alleen de firmware bij: uw instellingen blijven, maar de webpagina's blijven oud en de web-UI toont "The web files do not match the firmware" tot u ze repareert op de updatepagina. Staat de web-UI in het Nederlands, dan luidt die melding "De webbestanden horen niet bij de firmware". Optie 3 schrijft ook de webpagina's en zet uw instellingen terug naar de standaardwaarden (de hostnaam ook); het menu vraagt u RESET te typen. Optie 4 is de fabrieksreset. Zonder menu bewaart en herstelt `--update --host <ip>` de instellingen op dezelfde manier.

Stopt een update die uw instellingen behoudt halverwege, haal dan de USB-kabel en alle andere voeding 10 seconden los, sluit de unit weer aan en start het programma opnieuw vanuit dezelfde map met dezelfde keuzes: het vindt de bewaarde instellingen in de map backup en maakt de update af. Heeft de unit dan andere instellingen, dan vraagt het welke u wilt houden; zijn ze niet te lezen, dan vraagt het eerst of het de bewaarde mag gebruiken. `--settings-from saved` of `--settings-from unit` geeft dat antwoord vooraf. Zonder die optie stopt het programma als het niets kan vragen, bijvoorbeeld in een script.

Stopte zo'n update tijdens het schrijven van de webpagina's, dan kan de unit blijven herstarten. Start het programma opnieuw, zoals hierboven. Krijgt het programma geen verbinding met het board, haal dan de USB-kabel en alle andere voeding los en houd de BOOT-knop van het ESP32-board ingedrukt terwijl u de USB-kabel weer aansluit. Het afmaken van een gestopte update is alleen getest met een nagebootste unit, niet op een echte.

**Heeft de unit een vast IP-adres in zijn eigen instellingen?** Werk dan zo mogelijk bij via WiFi: de instellingen blijven op de unit staan. Terwijl de updater draait, kan de unit even op een ander adres staan (zie [Firmware-updates via WiFi](../../guides/WIFI_FIRMWARE_UPDATE.md), Engels). Een DIYLESS-bord kunt u alleen via USB bijwerken.

Met optie 1 via USB kan de unit eerst op een ander adres terugkomen, omdat de instellingen pas later worden teruggezet. Tot dan draait hij met de standaardinstellingen. Het programma zoekt de unit op het vaste adres en onder de standaardnaam `otgw2.local`. Vindt het de unit niet, dan vraagt het "Address of the unit now": zoek dat adres op in uw router en typ het in (Enter stopt het programma; in een script stopt het zonder te vragen). Als de instellingen terug zijn, volgt het programma de unit naar het vaste adres.

Stopt het programma met "The unit did not come back", open dan eerst het vaste adres: opent de webinterface daar met uw instellingen, dan is de update klaar. Zo niet, start het programma dan opnieuw vanuit dezelfde map, met optie 1 en het adres dat de unit nu heeft (zie uw router). Uw instellingen staan nog op uw computer. Dit is alleen getest met een nagebootste unit, niet met een echte.

Wilt u via USB alleen de firmware en/of het filesystem schrijven, zonder wissen, gebruik dan `--update`: `flash_otgw.bat --update` of `./flash_otgw.sh --update` kiest het firmware-image (`.ino.bin`) en het filesystem-image (`.littlefs.bin`) naast het script. `--app <fw.bin>` of `--fs <littlefs.bin>` schrijft alleen dat ene image. Er wordt niets gewist, dus de WiFi-gegevens blijven bewaard. Een filesystem-image zet `settings.ini` terug naar de standaardwaarden, tenzij u `--host <ip>` toevoegt: dan bewaart het programma de instellingen eerst en zet ze daarna terug. Een update van alleen de app laat het staan. `--update` leest eerst de partitietabel van de unit en weigert als de unit eerst `--migrate` nodig heeft.

Latere updates gaan via WiFi (zie Upgraden van een vorige versie hieronder). Een unit met de oude partitielayout (een vroege 2.0.0-alpha) heeft eenmalig een `--migrate` nodig: `flash_otgw.bat --migrate --host <ip>` of `./flash_otgw.sh --migrate --host <ip>`. Dat bewaart `settings.ini` via HTTP, schrijft de nieuwe layout met behoud van WiFi en zet de instellingen terug. Start het script met `--help` voor alle opties.

#### Bouwen vanuit broncode

Op de 2.x-lijn is `esp32-combo` de enige build. Bouw die met de wrapperscripts, die zelf hun Python-omgeving en de PlatformIO-toolchain opzetten:

```bash
# Kloon de repository
git clone --recursive https://github.com/rvdbreemen/OTGW-firmware.git
cd OTGW-firmware

build.bat                # Windows: firmware + filesystem, esp32-combo
./build.sh               # Linux/macOS: firmware + filesystem, esp32-combo
./build.sh --firmware    # Alleen firmware (zonder filesystem)
./build.sh --filesystem  # Alleen filesystem
./build.sh --clean       # Build-artefacten opruimen
```

De build schrijft zijn uitvoer naar `build/`, inclusief de zip zoals bij een release, met het merged-full image en de flashscripts. Flash die met `flash_otgw` zoals hierboven beschreven. Gebruik `./build.sh --help` voor de actuele, complete lijst met vlaggen. Hoofdstuk 8 beschrijft de build uitgebreider.

#### Handmatig flashen met bestaande binaries

Als u al een merged-full image heeft, geef dat dan expliciet op:

```bash
flash_otgw.bat --bin OTGW-firmware-esp32-combo-<versie>-merged-full.bin
./flash_otgw.sh --bin OTGW-firmware-esp32-combo-<versie>-merged-full.bin
```

---

### Release-bestanden controleren

Elke GitHub-release levert een bestand `SHA256SUMS` mee naast de binaries (de `-flash.zip`, `-merged-full.bin`, `.elf` en de safeboot-image). De firmware- (`.ino.bin`) en filesystem-image (`.littlefs.bin`) zijn geen losse downloads: ze zitten in de `-flash.zip`. Elke regel bevat de SHA-256-digest van één bestand en de naam ervan, in het formaat dat `sha256sum` leest. Een controle duurt seconden en vangt een beschadigde of gemanipuleerde download, of een oud bestand dat nog op uw schijf stond.

**Linux en macOS:** zet `SHA256SUMS` in de map met de gedownloade bestanden en voer uit:

```bash
sha256sum -c --ignore-missing SHA256SUMS          # Linux
shasum -a 256 -c --ignore-missing SHA256SUMS      # macOS
```

`--ignore-missing` slaat de bestanden over die u niet hebt gedownload. Elk bestand dat u wel hebt geeft `OK`; een regel `FAILED` betekent: flash dat bestand niet, maar download het opnieuw van de GitHub-releasepagina.

**Windows (PowerShell):** toon de digest van een bestand en vergelijk die met de regel in `SHA256SUMS`:

```powershell
Get-FileHash -Algorithm SHA256 OTGW-firmware-esp32-combo-<versie>-flash.zip
```

### Eerste Wi-Fi-configuratie

> **OTGW32 met een netwerkkabel?** U hoeft Wi-Fi niet in te stellen. Zie hoofdstuk 6, paragraaf 6.2 Ethernet.

Bij de allereerste start, of na het wissen van de Wi-Fi-instellingen, opent de OTGW een eigen Wi-Fi-accesspoint (AP).

**AP-naamformaat**: `<hostname>-<MAC-adres>`: de hostname, een streepje en het volledige MAC-adres van het board met dubbele punten. Van een hostname langer dan 14 tekens worden alleen de eerste 14 gebruikt, omdat een Wi-Fi-naam maximaal 32 tekens heeft. Het netwerk heeft geen wachtwoord.

De standaard hostname op 2.0.0 is `OTGW2`, dus het AP heet doorgaans iets als `OTGW2-A4:CF:12:21:B4:F8`.

**Stappen voor de eerste configuratie:**

1. Zet de OTGW aan. Wacht 10-15 seconden.

2. Zoek op uw telefoon of laptop naar Wi-Fi-netwerken. U ziet een netwerk met de naam `OTGW2-XX:XX:XX:XX:XX:XX` (waarbij de suffix het MAC-adres is).

3. Verbinding maken met dit netwerk. Er is geen wachtwoord vereist.

4. Een captive portal opent automatisch. Als dat niet het geval is, open dan een browser en navigeer naar `http://192.168.4.1`.

5. Selecteer uw thuisnetwerk (SSID) in de lijst en voer het Wi-Fi-wachtwoord in.

6. Klik op **Opslaan** (of **Save**). De OTGW verbindt met uw thuisnetwerk en herstart.

7. Zoek het IP-adres van de OTGW in uw router, of gebruik de mDNS-hostnaam `http://otgw2.local/` in uw browser.

**mDNS-opmerking:** De hostnaam `otgw2.local` werkt op de meeste thuisnetwerken. Op sommige Windows-systemen werkt mDNS alleen als de Bonjour-service actief is. Gebruik bij twijfel het IP-adres van uw router.

> **AP-fallbackmodus (in alle builds vanaf 2.0.0-beta.401; daarvoor alleen in betabuilds)**: Als het geconfigureerde Wi-Fi-netwerk na de initialisatie onbereikbaar wordt, of bij het opstarten niet bereikbaar is, opent het apparaat een fallback-AP genaamd `OTGW-<laatste 3 bytes van het MAC-adres>` (bijvoorbeeld `OTGW-21B4F8`; een andere naam dan het installatienetwerk) met wachtwoord `otgw1234` en IP `192.168.4.1`, zodat de webinterface bereikbaar blijft.

---

### Upgraden van een vorige versie

#### Via OTA vanuit de webinterface (aanbevolen)

Open `http://<ip>/update`, kies de release-zip (of de bestanden `.ino.bin` en `.littlefs.bin`) en druk op **Update**. De pagina schakelt over naar de safeboot-updater, installeert de firmware, wacht op de herstart en installeert daarna de webbestanden. Uw instellingen en sensornamen blijven behouden. Laat het tabblad 2 tot 3 minuten open. Een unit met de eerdere layout moet eerst eenmalig via USB gemigreerd worden (`flash_otgw --migrate --host <ip>`). Details: [Firmware-updates via WiFi](../../guides/WIFI_FIRMWARE_UPDATE.md) (Engels).

#### Handmatige OTA via bestandsupload

Als alternatief kunt u een firmwarebinary handmatig uploaden:

1. Download de `.bin`-file van de GitHub-releasepagina.
2. Ga in de webinterface naar **Update > Handmatig uploaden**.
3. Selecteer het gedownloade bestand en klik op **Uploaden**.

**Let op:** Upload altijd de `esp32-combo`-binary. Een 1.x-binary draait niet op de S3. Het uploaden van een verkeerde binary kan het apparaat in een bootloop brengen; in dat geval is serieel herflashen via USB nodig.

#### Van 1.x naar 2.0.0, stap voor stap

1. **Bewaar op de 1.x-unit uw instellingen.** Open de bestandsbeheerder (FSexplorer) en download `settings.ini` en, als u Dallas-sensoren heeft, `dallas_labels.ini`. De MQTT **Unique id** staat in `settings.ini`; houdt u die, dan houdt u uw MQTT-topics (zie de opmerkingen hieronder).
2. **Flash de S3 via USB** met `flash_otgw`, voordat hij in de OTGW-print gaat (zie Eerste installatie via flash_otgw).
3. **Wissel de module.** Haal de stroom van de OTGW en vervang de Wemos D1 mini door de geflashte LOLIN S3 Mini. Zet daarna de stroom weer aan.
4. **Verbind hem met uw WiFi** via zijn access point (zie de eerste WiFi-installatie). WiFi-gegevens staan niet in `settings.ini`, dus deze stap is altijd nodig.
5. **Zet uw instellingen terug.** Upload het bewaarde `settings.ini` (en `dallas_labels.ini`) in de bestandsbeheerder en herstart de gateway: instellingen worden bij het opstarten gelezen. De hostnaam en de unique id van de 1.x-unit komen met het bestand mee.
6. **Stel de GPIO-pinnen opnieuw in.** Een GPIO-nummer uit 1.x wijst op de S3 naar een ander gaatje (zie de tabel bij de Dallas-sensoren). Controleer in Settings de Dallas-pin en eventuele S0- en uitgangspinnen.
7. **Ruim Home Assistant op.** Home Assistant maakt nieuwe entiteiten aan, ook met de oude unique id; de oude blijven staan tot u ze verwijdert (zie de opmerkingen hieronder). Houdt u een SAT-integratie in Home Assistant, controleer dan het commando-topic en laat die nooit sturen terwijl de firmware-SAT aan staat.
8. **Lees wat er veranderd is.** MQTT, de REST API en de webinterface wijken op punten af van 1.x; zie [docs/BREAKING_CHANGES.md](../../BREAKING_CHANGES.md#200) voordat u op automatiseringen, Node-RED-flows of scripts vertrouwt.

#### Opmerkingen bij upgraden van v1.x

- Overstappen van 1.x naar 2.x betekent de Wemos D1 mini vervangen door een LOLIN S3 Mini en die via USB flashen (zie Firmware flashen). Terug naar 1.x betekent de Wemos D1 mini terugplaatsen en een 1.x-release flashen; een 1.x-zip draait niet op een S3.
- Geen settings-migratie nodig. Instellingenbestanden van v1.3.x laden zonder wijziging in v2.0.0.
- MQTT-topics, de REST API en de webinterface zijn op punten veranderd ten opzichte van v1.x (bijvoorbeeld: de v2-webinterface vervangt de klassieke webinterface, een nieuwe installatie krijgt de standaardhostnaam `OTGW2` in plaats van `OTGW`, en terwijl de nieuwe firmware-SAT aan staat weigert de gateway verwarmingscommando's via MQTT en REST). Zie de 2.0.0-sectie van [docs/BREAKING_CHANGES.md](../../BREAKING_CHANGES.md#200).
- Als u upgradet van een versie voor v1.2.0: REST API v0 en v1 endpoints zijn verwijderd in v1.2.0. Alleen `/api/v2/` endpoints zijn beschikbaar. Zie [docs/BREAKING_CHANGES.md](../../BREAKING_CHANGES.md).
- **SAT zit in de firmware: het oude SAT-component in Home Assistant is niet meer nodig.** In 2.0 is SAT (Smart Autotune Thermostat) in de firmware zelf ingebouwd; het staat standaard uit. Laat de firmware-SAT en een SAT-integratie in Home Assistant (bijvoorbeeld via HACS) nooit tegelijk regelen: zolang de firmware-SAT aan staat, weigert de gateway `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` en `BS=` via MQTT en de REST API, dus de integratie kan dan niet sturen. Wilt u de integratie houden, laat dan de firmware-SAT uit.
- **Houdt u de SAT-integratie in Home Assistant, let dan op het commando-topic.** Een integratie die op de Wemos is ingesteld, blijft na de wissel naar de S3 sturen naar `OTGW/set/otgw-<oud MAC>/command`. De nieuwe gateway krijgt dan niets binnen en de thermostaat regelt zelf verder, terwijl alles in Home Assistant er normaal uitziet. Oplossing: neem de unique id van de Wemos mee (zie hieronder), of verwijder de integratie, wis de oude `otgw-<oud MAC>`-takken (bijvoorbeeld in MQTT Explorer) en voeg de integratie opnieuw toe met het nieuwe apparaat.
- **Home Assistant krijgt nieuwe entiteiten, ook als u uw 1.x-instellingen terugzet.** 2.0.0 geeft elke entiteit een andere interne id dan 1.x: `otgw-<MAC>-<naam>` werd `otgw-<MAC>-pic_<naam>` (of `esp_`, `sensors_`, `sat_` of `otd_` in plaats van `pic_`). Home Assistant herkent een entiteit aan die id. Verwacht dus nieuwe entiteiten naast de oude, met een naam die op `_2` eindigt als de oude naam nog bezet is. Het beste moment om op te ruimen is als u de Wemos eruit heeft gehaald en de S3 nog niet op uw WiFi zit: de oude en de nieuwe entiteiten komen elkaar dan niet tegen. Zo ruimt u op:
  1. Ga in Home Assistant naar **Instellingen > Apparaten & diensten > MQTT**, open het apparaat van uw OTGW en kies **Verwijderen**. Home Assistant haalt dan ook de oude aankondigingen van de broker. Heeft u de unique id van 1.x teruggezet? Dan staan de oude en de nieuwe entiteiten bij hetzelfde apparaat, en verwijdert u ze allebei. Bent u opnieuw begonnen en ziet u twee apparaten? Verwijder dan alleen het oude.
  2. Herstart de gateway. Hij kondigt zijn eigen entiteiten opnieuw aan. Dat duurt enkele minuten: een OpenTherm-waarde komt terug zodra de gateway hem op de draden ziet.
  3. Vergelijk de namen met die in uw dashboards en automatiseringen, en geef een entiteit waar nodig zijn oude naam terug. Een automatisering die naar het apparaat verwijst in plaats van naar een entiteit, moet u opnieuw instellen.

  Dit hebben we gelezen in de code van beide versies en in de documentatie en de code van Home Assistant. We hebben het niet geprobeerd met een echte Home Assistant, en we weten niet of de geschiedenis van een entiteit onder dezelfde naam doorloopt. Maak eerst een back-up van Home Assistant.
- **Dezelfde MQTT-topics houden: neem de unique id mee.** Dit is van belang voor uw eigen automatiseringen, Node-RED-flows en scripts die de topics lezen. De standaard unique id, een deel van elk topic, is `otgw-` plus het MAC-adres van de module, en de S3 heeft een ander MAC-adres dan de Wemos. Zet uw 1.x-`settings.ini` terug op de S3, of neem de **Unique id** over uit de MQTT-instellingen van de Wemos. Met een teruggezette 1.x-`settings.ini` houden ook de OpenTherm-aan/uit-waarden hun topicnamen uit 1.x; wie opnieuw begint krijgt de nieuwe namen (zie hoofdstuk 4). Laat de twee gateways daarna nooit tegelijk draaien: ze schrijven dan naar dezelfde topics.

#### Belangrijke waarschuwingen

- **Flash nooit PIC-firmware via Wi-Fi met OTmonitor.** Dit kan de PIC-microcontroller onherstelbaar beschadigen. Gebruik in plaats daarvan de ingebouwde PIC-firmware-upgradefunctie in de webinterface.
- **In OT-Direct-modus** (alleen op hardware zonder PIC) wordt de PIC-UART omzeild. Probeer geen PIC-firmware-upgrades terwijl OT-Direct het actieve OpenTherm-pad is.

---

### Driedubbele reset: Wi-Fi-instellingen wissen

Als u geen toegang meer heeft tot de webinterface en de Wi-Fi-instellingen wilt wissen (bijv. omdat u naar een ander netwerk gaat), kunt u dit doen zonder USB-kabel:

Trek bij een OTGW32 de netwerkkabel los voordat u met de driedubbele reset de WiFi-instelpagina opent; met de kabel erin kan de pagina na enkele seconden sluiten.

1. Zet de OTGW aan.
2. Wacht tot de status-LED begint te knipperen (normaal opstartproces, 5-10 seconden).
3. Zet de OTGW uit.
4. Wacht 2 seconden.
5. Herhaal stappen 1-4 nog twee keer (dus in totaal drie keer aan- en uitzetten).
6. Bij de vierde start wist de firmware de Wi-Fi-instellingen en opent het AP.

Na het wissen van de Wi-Fi-instellingen volgt u de stappen voor eerste Wi-Fi-configuratie (zie hierboven). Overige instellingen (MQTT, SAT, sensorlabels) blijven bewaard.
