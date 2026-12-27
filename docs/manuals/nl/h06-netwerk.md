## Hoofdstuk 6: Netwerkconfiguratie

Dit hoofdstuk beschrijft alle netwerkaspecten van OTGW-firmware: hoe het apparaat verbinding maakt met uw thuisnetwerk, hoe hostnamen worden geadverteerd, hoe de tijd wordt gesynchroniseerd en welke poorten het apparaat gebruikt. Het geeft ook richtlijnen voor gebruik achter een reverse proxy en voor firewallinstellingen.

---

### 6.1 WiFi-installatie en de AP-fallbackmodus

#### 6.1.1 Eerste verbinding

Bij de eerste opstart beschikt het apparaat nog over geen opgeslagen WiFi-instellingen. De firmware start dan automatisch de WiFiManager captive portal:

1. Het apparaat start als WiFi-accesspoint met de SSID `<hostname>-<MAC>`, standaard iets als `OTGW2-A4:CF:12:21:B4:F8`.
2. Verbind uw telefoon of laptop met dit netwerk.
3. Er opent automatisch een captiveportalpagina (of navigeer handmatig naar `192.168.4.1`).
4. Kies uw thuisnetwerk uit de lijst, vul het wachtwoord in en sla op.
5. Het apparaat herstart en verbindt met uw netwerk.

Zodra de verbinding is gemaakt, slaat de firmware de gegevens op in flash. Bij iedere volgende opstart verbindt het apparaat automatisch.

#### 6.1.2 Automatisch herstel bij WiFi-uitval

De firmware implementeert een tweelaags herstelmechanisme:

- **Laag 1**: De WiFi SDK (`WiFi.setAutoReconnect(true)`) herstelt kortdurende onderbrekingen (typisch binnen 30 seconden) transparant op radioniveau.
- **Laag 2**: Bij langere uitval neemt de toestandsmachine `loopWifi()` het over. Deze is volledig non-blocking: elke aanroep keert binnen minder dan een milliseconde terug, zodat de watchdog, de OpenTherm-berichtenverwerking, de MQTT-keepalives en de Web UI gewoon blijven draaien tijdens een herverbindingspoging. Per poging krijgt WiFi 30 seconden om scan, associatie en DHCP te voltooien. Na 2 mislukte pogingen activeert de firmware de AP-fallbackmodus (paragraaf 6.1.3; in alle builds vanaf beta.401, daarvoor alleen in betabuilds). Wordt de AP-fallback overgeslagen omdat het geheugen kritiek laag is, dan herstart het apparaat na 10 mislukte pogingen (maximaal 300 seconden voor de reboot); met de instelling `wifinoportal` blijft het proberen zonder herstart. Deze waarden zijn vastgelegd in ADR-075 (vervangt de oorspronkelijke 5 seconden / 15 retries uit ADR-047) om `WiFi.begin()` een volledig associatievenster te geven en te voorkomen dat de SDK auto-reconnect halverwege wordt afgebroken.

Bij herstel van de verbinding:
- Zet de firmware de geconfigureerde hostnaam opnieuw voor de volgende DHCP-uitwisseling.
- Worden MQTT, de WebSocket-verbinding en de Telnet-debugserver automatisch opnieuw gestart.

De firmware doet zelf geen DHCP-aanroepen: de WiFi SDK regelt DHCP als onderdeel van het herverbinden.

**Controle op een dode verbinding.** Een verbinding kan geassocieerd blijven terwijl er geen verkeer doorkomt. Zolang WiFi verbonden is, pingt de firmware de router eens per minuut (3 echoverzoeken). Nadat de router sinds de start één keer heeft geantwoord, telt een controle zonder enig antwoord als dood. 8 dode controles op rij (ongeveer 8 minuten) forceren een nieuwe verbinding; is de verbinding 8 controles later nog dood, dan herstart het apparaat. Er gebeurt niets zolang er in de laatste minuut MQTT-, REST- of poort-25238-verkeer binnenkwam, en een netwerkkabel heeft een eigen controle (paragraaf 6.2). Een controle die door geheugengebrek niet kan draaien, wordt overgeslagen, maar telt als dood wanneer het grootste vrije geheugenblok kleiner is dan 4 KB. Een nieuwe associatie terwijl het geheugen zo laag blijft, zet de reeks niet terug naar nul. Na 3 van zulke herstarts forceert het apparaat alleen nog een nieuwe verbinding, hooguit eens per 15 minuten. De telnet-logregels staan in paragraaf 7.12a.

#### 6.1.3 AP-fallbackmodus

Beschikbaar in alle builds vanaf 2.0.0-beta.401 (daarvoor alleen in betabuilds). Als het opgeslagen WiFi-netwerk niet bereikbaar is, opent het apparaat een eigen access point, zodat de webinterface bereikbaar blijft:

- **Tijdens bedrijf:** na 2 mislukte verbindingspogingen (ongeveer 60 seconden). Het telnet-log toont `WiFi: retries exhausted, entering AP fallback mode`.
- **Bij het opstarten:** als er WiFi-gegevens opgeslagen zijn maar het netwerk onbereikbaar is, in plaats van het configuratieportaal. Het telnet-log toont `WiFi: unavailable at boot, skipping config portal -> AP fallback`. Niet bij de opstart na een herstart door de WiFi-bewaking (ADR-211): het apparaat start dan zonder WiFi en blijft proberen. Zonder opgeslagen gegevens, of na een drievoudige reset, opent het configuratieportaal zoals voorheen.

Er is geen AP-fallback:

- **Met de instelling `wifinoportal`** ("No setup portal when Wi-Fi is down"): het apparaat blijft het opgeslagen netwerk elke 30 seconden proberen en herstart niet; een drievoudige reset opent het portaal.
- **Tijdens bedrijf, zolang het geheugen kritiek laag is** (vrij geheugen onder 8 KB of het grootste vrije blok onder 4 KB; vanaf beta.394; bij het opstarten wordt dit niet gecontroleerd): het starten van het access point liet de gateway dan crashen. Het telnet-log toont `WiFi: AP fallback skipped, heap starved (free ... B, largest block ... B); retrying, restart after 10 attempts`, en na 10 mislukte pogingen herstart het apparaat (`WiFi: too many reconnect failures`).

- **SSID**: `OTGW-<laatste 3 bytes van het MAC-adres in hoofdletters hex>`, bijvoorbeeld `OTGW-AABBCC`
- **IP-adres**: `192.168.4.1`
- **Wachtwoord**: `otgw1234`
- **MQTT**: uitgeschakeld in fallbackmodus
- **OTA-update**: beschikbaar vanuit fallbackmodus, zodat u een gecorrigeerde firmware kunt flashen zonder serieel toegang

In AP-fallbackmodus probeert de firmware elke 5 minuten opnieuw verbinding te maken met het geconfigureerde WiFi-netwerk. Zodra WiFi beschikbaar is, worden alle services automatisch hersteld en wordt de AP afgesloten. De AP sluit zodra de gateway weer een adres op je netwerk heeft. De gateway zoekt zonder pauze naar je netwerk tot de eerste poging vanuit het access point voorbij is, ongeveer vijf en een halve minuut nadat het access point openging. Daarna zoekt hij elke 5 minuten 30 seconden, dus een netwerk dat later terugkomt kan pas na 5 minuten gevonden worden. Een poging die al op het netwerk zit maar nog geen adres heeft, krijgt 30 seconden extra (TASK-3881).

**Herstelstappen:**
1. Verbind met de SSID `OTGW-XXXXXX` met wachtwoord `otgw1234`.
2. Open `http://192.168.4.1` in uw browser.
3. Pas de WiFi-instellingen aan via de Settings-pagina of gebruik Reset WiFi.
4. Herstart het apparaat.

#### 6.1.4 WiFi-gegevens wissen

| Methode | Hoe |
|---|---|
| Web UI | Settings-pagina, klik op de knop "Reset WiFi" |
| Driedubbele reset | Reset de gateway 3 keer achter elkaar, elke reset binnen 10 seconden nadat het bord weer is opgestart: druk op de resetknop of trek de stekker eruit (beide tellen, ook door elkaar). Een software-, USB- of watchdogreset telt niet. Zie `docs/guides/WIFI_RECOVERY_TRIPLE_RESET.md`. Trek bij een OTGW32 de netwerkkabel los voordat u met de driedubbele reset de WiFi-instelpagina opent; met de kabel erin kan de pagina na enkele seconden sluiten. |
| Telnet-debugconsole | Stuur het commando `resetwifi` op poort 23 |

---

### 6.2 Ethernet

De Original OTGW heeft geen Ethernet en gebruikt dus altijd WiFi; de Ethernet-instellingen verschijnen alleen op hardware met Ethernet.

#### OTGW32 met een netwerkkabel

U hebt geen WiFi nodig om de gateway te gebruiken.

1. Steek de kabel in de gateway en in uw router en geef de gateway daarna stroom. Bij een start zoekt de gateway eerst naar de kabel, hooguit 5 seconden, en wacht daarna hooguit 10 seconden op een adres van uw router. Met een kabel die werkt start WiFi niet. Zonder kabel start WiFi of het installatienetwerk na die 5 seconden. De verwarming blijft werken tijdens het wachten.
2. Zoek het adres op: kijk in de apparatenlijst van uw router naar het apparaat dat erbij kwam toen u de gateway aansloot, of open de netwerkpagina op het display van de gateway als dat er is.
3. Open `http://<IP-adres>/`.

**Als de gateway twee keer achter elkaar crasht, steeds binnen twee minuten na een start,** laat een OTGW32 met een netwerkchip Ethernet uit en gebruikt hij WiFi, zodat hij niet blijft herstarten. In het telnet-log (poort 23) staat dan `Ethernet is off` zodra u verbinding maakt. Haal de spanning eraf en zet hem er weer op om de kabel weer te gebruiken. Een herstart of een update is daarvoor niet genoeg.

**Als de kabel wegvalt.** Met een opgeslagen WiFi-netwerk gaat de gateway verder via WiFi. Zonder opgeslagen netwerk opent hij na 5 tot 10 seconden het installatienetwerk uit paragraaf 6.1.1. Hij gaat terug naar de kabel als die 30 seconden goed is geweest, en sluit het installatienetwerk dan, ook als iemand het gebruikt. Een kabel die in 30 seconden drie keer de verbinding verliest, telt als weggevallen. De gateway controleert de verbinding elke 2 seconden en kan een kortere onderbreking dus missen. Werkt de netwerkchip van de gateway niet meer, dan kan de gateway tot drie keer herstarten om dat te herstellen. Dat gebeurt ook terwijl het installatienetwerk open is, maar niet zolang er een apparaat mee verbonden is of dat in de laatste 60 seconden was.

**Als de kabel terug is maar geen adres krijgt.** Werkte de kabel eerder en is er geen WiFi-verbinding, dan zet de gateway na ongeveer 1 minuut de netwerkchip opnieuw op en herstart hij ongeveer 2 tot 3 minuten nadat de kabel terug is. Pas na die herstart opent hij zijn eigen WiFi-netwerk. Tot dan kunt u de gateway mogelijk niet bereiken. Stond het installatienetwerk al open, dan blijft het open en wacht de herstart zolang er een apparaat mee verbonden is. Na drie van deze herstarts herstart de gateway hiervoor niet meer, totdat de kabel een uur heeft gewerkt. Ook een router die langer dan 2 minuten nodig heeft om te starten, kan één zo'n herstart veroorzaken.

**Als de webpagina via de kabel niet meer antwoordt.** Is het geheugen van de gateway bijna vol en beantwoordt hij ongeveer 10 minuten geen enkel webverzoek, dan herstart hij vanzelf, hooguit drie keer achter elkaar. Tijdens de herstart, ongeveer een halve minuut, praten de thermostaat en de ketel niet via de gateway met elkaar. Dit gebeurt alleen zolang iets de pagina blijft opvragen, bijvoorbeeld een browsertabblad dat u open hebt staan, en alleen als de gateway ook via MQTT geen waarden kan versturen: MQTT staat uit, is niet verbonden, of er is geen geheugen meer voor. De gateway herstart niet als er in de laatste twee minuten een MQTT-bericht of iets op poort 25238 is binnengekomen. Zolang MQTT nog werkt, kan de pagina dus wegblijven tot er weer geheugen vrij is. Hebt u de pagina eerder nodig, haal dan de stroom eraf en zet hem er weer op.

**Voor een firmware-update is WiFi of USB nodig.** De updater kan de kabel niet gebruiken. Via het netwerk gaat het in twee rondes:

1. Open `http://<IP-adres>/update`, kies het zip-bestand van de release en klik op **Update**. De kabel werkt nu even niet.
2. Verbind uw laptop of telefoon na ongeveer een minuut met het WiFi-netwerk waarvan de naam op `-safeboot` eindigt. Een melding op de eerste pagina dat de updater niet antwoordt, hoort erbij. Heeft de gateway een WiFi-netwerk opgeslagen dat binnen bereik is, dan is er geen -safeboot-netwerk: de updater komt dan op uw eigen WiFi, op een ander adres. Zoek dat adres op in uw router.
3. Open `http://192.168.4.1/` (of het adres uit uw router) en upload alleen het bestand dat op `.ino.bin` eindigt (pak eerst het zip-bestand van de release uit).
4. Ga terug naar uw eigen netwerk, open `http://<IP-adres>/update` opnieuw en kies hetzelfde zip-bestand. Nu worden alleen de webbestanden gezet, over de kabel. Uw instellingen blijven bewaard.

Na twee minuten geen `-safeboot`-netwerk, of nog niets geüpload en u wilt stoppen? Haal de stroom eraf en zet die er weer op: de oude firmware start weer.

---

### 6.3 Statisch IP vs. DHCP

Standaard gebruikt het apparaat DHCP. Dit is de aanbevolen instelling voor de meeste situaties. Als uw router DHCP-reserveringen ondersteunt, is het toewijzen van een vast IP-adres op basis van MAC-adres de beste aanpak.

Voor een statisch IP geconfigureerd in de firmware:

1. Open de **Settings-pagina** in de Web UI.
2. Vul het gewenste IP-adres, subnetmasker, gateway en DNS-server in.
3. Sla op en herstart.

Laat alle velden leeg om terug te keren naar DHCP.

> Controleer bij het gebruik van een statisch IP altijd of het adres buiten het DHCP-bereik van uw router valt om adresconflicten te vermijden.

---

### 6.4 mDNS en hostnaam

De standaard hostnaam op 2.0.0 is `OTGW2`. Het apparaat is hiermee bereikbaar als `otgw2.local` in browsers en andere mDNS-compatibele clients (macOS, iOS, Linux met Avahi, Windows 10+ met Bonjour).

De 1.x-firmware houdt de standaardnaam `OTGW` (`otgw.local`). Een 1.x- en een 2.0.0-gateway in hetzelfde netwerk gebruiken dus niet meer dezelfde naam. Een apparaat dat van 1.x is bijgewerkt, houdt de hostnaam uit zijn instellingen, meestal `OTGW`. Alleen een nieuwe installatie of een reset waarbij `settings.ini` verloren gaat, begint met `OTGW2`.

De 2.x-firmware heeft geen LLMNR-responder. Het apparaat reageert dus zelf niet op de kale naam `otgw2` (zonder `.local`): gebruik `otgw2.local` of het IP-adres.

De hostnaam is instelbaar via de Settings-pagina. De nieuwe hostnaam werkt door in het DHCP-verzoek, de mDNS-advertentie, het MQTT client ID en de Web UI-titel.

---

### 6.5 NTP-tijdsynchronisatie

#### 6.5.1 Instellingen

| Instelling | Standaard | Beschrijving |
|---|---|---|
| NTP-server | `pool.ntp.org` | Elk NTP-serveradres (hostnaam of IP) |
| Tijdzone | `Europe/Amsterdam` | IANA-tijdzonenaam (zie hieronder) |
| NTP ingeschakeld | `true` | Kan worden uitgeschakeld als er geen internettoegang is |

#### 6.5.2 Tijdzoneafhandeling (AceTime)

De firmware gebruikt de AceTime-bibliotheek (4.x) voor tijdzoneafhandeling. U configureert de tijdzone met standaard IANA-tijdzonenamen (bijvoorbeeld `Europe/Amsterdam`, `America/New_York`, `Asia/Tokyo`). Deze namen worden opgezocht in de ingebouwde tijdzonedatabase van AceTime, die DST-regels en historische wijzigingen automatisch afhandelt.

In tegenstelling tot een POSIX-tijdzonestring hoeft u geen DST-overgangsregels handmatig op te geven. Voer gewoon de IANA-naam in en AceTime regelt de rest.

Als de geconfigureerde tijdzonenaam ongeldig is of niet wordt gevonden in de database, valt de firmware terug op de standaardwaarde (`Europe/Amsterdam`) en registreert een waarschuwing in de debuglog.

#### 6.5.3 Waarvoor wordt NTP gebruikt?

De firmware controleert de tijd elke 30 minuten opnieuw. Na elke geslaagde NTP-synchronisatie stuurt de firmware tijdcommando's naar de boiler-PIC (`SC=HH:MM/D`, `SR=21:MM,DD`, `SR=22:YH,YL`).

NTP-tijd is ook vereist voor de nachtelijke herstart (zie paragraaf 6.5.4) en voor tijdstempels in debuglogs en MQTT-berichten.

#### 6.5.4 Nachtelijke herstart voor geheugenherstel

De firmware biedt een optionele geplande nachtelijke herstart. Deze functie is standaard uitgeschakeld.

| Instelling | Standaard | Beschrijving |
|---|---|---|
| Nightly Restart | `uit` | Inschakelen om eenmaal per dag te herstarten op het geconfigureerde uur |
| Nightly Restart Hour | `4` | Lokaal uur (0-23) waarop de herstart plaatsvindt |

Voorwaarden voor de herstart:
- De instelling moet ingeschakeld zijn.
- NTP moet ingeschakeld en gesynchroniseerd zijn.
- Het apparaat moet langer dan 1 uur draaien (voorkomt herstartlussen na een recente herstart).

De herstart veroorzaakt een korte serviceonderbreking van ongeveer 30 seconden.

---

### 6.6 OTA-updates

OTA (Over-The-Air) staat voor draadloze firmware-updates. Hiermee kunt u de firmware bijwerken zonder USB-kabel.

Het OTA-update-endpoint is `/update`. Het valt onder de beschermde-admin-grens uit ADR-056 (vervangt ADR-054). Wanneer `settingHTTPpasswd` leeg is, is het endpoint open. Wanneer een wachtwoord is ingesteld, vereist het endpoint HTTP-authenticatie met gebruikersnaam `admin` (de hoofdfirmware vraagt Digest, de safeboot-updater Basic). Hetzelfde wachtwoord wordt bij het starten van het netwerk doorgegeven aan de OTA-updateserver, zodat een wijziging zonder her-flash actief wordt na de eerstvolgende reboot.

Browserverzoeken naar beschermde admin-endpoints (waaronder `/update`, `/upload`, `/ReBoot`, `/ResetWireless` en `POST /api/v2/settings`) worden bovendien gecontroleerd op overeenkomst van `Origin`/`Referer` met `Host`. Dit is een lichte CSRF-mitigatie, geen volledig sessieframework: verzoeken zonder `Origin` of `Referer` (curl, OTmonitor, scripts) worden toegestaan voor achterwaartse compatibiliteit; afwijkende origins worden afgewezen met HTTP 403.

**Stappen (ESP32-S3, 4 MB flash):**
1. Open `http://<ip>/update` in uw browser (het IP-adres, niet `otgw2.local`).
2. Kies de release-zip, of de bestanden `.ino.bin` en `.littlefs.bin`.
3. Druk op **Update** en laat het tabblad open tot er Done staat. De pagina doet de overdracht naar safeboot, de firmware-upload, 35 s wachttijd en de filesystem-upload, en controleert het resultaat.

De formulieren onder **Advanced** uploaden een bestand per keer. Zie [Firmware-updates via WiFi](../../guides/WIFI_FIRMWARE_UPDATE.md) (Engels) voor wat behouden blijft, wat opnieuw begint en wat u doet als een stap mislukt.

OTA is ook beschikbaar vanuit de AP-fallbackmodus, zodat u een apparaat dat vastzit op een slechte firmware kunt herstellen zonder serieel toegang.

#### 6.6.1 ESP32: Merged binaries alleen via USB

De OTA-updatepagina accepteert geen merged binaries (`*-merged*.bin`, `*-migrate-*.bin`): dat zijn USB-images voor `flash_otgw` en de pagina weigert ze. Gebruik de release-zip of de bestanden `.ino.bin` en `.littlefs.bin`.

#### 6.6.2 Beperkingen

- Flash nooit PIC-firmware via OTA. De OTA-updatepagina is uitsluitend voor ESP-firmware. Het flashen van PIC-firmware over het netwerk met OTmonitor kan de PIC permanent beschadigen.

---

### 6.7 OTmonitor verbinden

OTmonitor (het monitorprogramma van Schelte Bron voor de OpenTherm Gateway) verbindt met een 2.x-gateway via het netwerk, op TCP-poort 25238. De gateway spreekt daar hetzelfde regelprotocol als een klassieke OTGW op zijn seriële kabel, ook op hardware zonder PIC.

1. Open in de webinterface **Settings > OpenTherm Gateway** en zet **Legacy TCP port 25238** aan. Deze staat standaard uit. Sla op.
2. Open in OTmonitor de verbindingsinstellingen en kies **TCP connection**.
3. Vul bij **Remote host** het IP-adres van de gateway in (het adres dat u in de browser gebruikt) en bij **Remote port** **25238**.
4. Maak verbinding. OTmonitor toont de OpenTherm-berichten zoals bij een klassieke OTGW.

Goed om te weten:

- **USB is geen OTmonitor-verbinding.** Op hardware zonder PIC is de USB-poort alleen voor flashen en diagnose. Als een programma de USB-poort opent, kan de gateway herstarten, afhankelijk van hoe het programma de USB-besturingslijnen zet (dezelfde lijnen waarmee een USB-flash start); dit is niet met OTmonitor getest. Gebruik TCP-poort 25238.
- **Flash de PIC nooit via WiFi met OTmonitor.** Een mislukte of onderbroken upload over het netwerk kan de PIC onbruikbaar maken. Gebruik voor een update van de PIC-firmware op een Original OTGW **Advanced > PIC firmware** in de webinterface.
- **SAT beperkt wat OTmonitor mag.** Zolang SAT aan staat, weigert de gateway commando's die de ketelregeling zouden veranderen (bijvoorbeeld `CS=`), zodat ze niet tegen SAT in kunnen werken. Op een Original OTGW laat de poort dan alleen gewone tekstregels naar de PIC door en worden binaire gegevens weggegooid. Een PIC-upgrade via OTmonitor kan dus niet zolang SAT aan staat.
- Poort 25238 heeft geen wachtwoord. Laat hem uit als u hem niet gebruikt, en zet hem niet open in uw router.

---

### 6.8 Poortgebruik

| Poort | Protocol | Functie | Opmerkingen |
|---|---|---|---|
| 80 | TCP / HTTP | Web UI, REST API en OTA-update | Alle webroutes, bestandsbediening, firmware-update |
| 80 | TCP / WebSocket (`/ws`) | Live OpenTherm-logstream | Zelfde poort als de Web UI, pad `/ws` (poort 81 was de 1.x-lijn) |
| 23 | TCP / Telnet | Debugconsole | Tekstuele debuglog; bediend door SimpleTelnet-bibliotheek |
| 25238 | TCP | Seriele bridge (ser2net) | Ruwe OTGW PIC-serieel over TCP; bediend door SimpleTelnet-bibliotheek; OTmonitor-compatibel |
| 123 | UDP (uitgaand) | NTP (SNTP) | Alleen uitgaand |
| 5353 | UDP | mDNS | Lokale naamresolutie |
| 1883 | TCP (uitgaand) | MQTT | Uitgaand naar uw MQTT-broker |

---

### 6.9 Firewall- en routeroverwegingen

OTGW-firmware is uitsluitend bedoeld voor gebruik op een vertrouwd lokaal netwerk. Er hoeven geen poorten te worden doorgestuurd op uw router.

mDNS (`otgw2.local`) werkt alleen binnen een enkel Layer 2 broadcast-domein. Als Home Assistant op een ander VLAN staat, gebruik dan het statische IP-adres of een DNS-vermelding in plaats van `.local`.

---

### 6.10 Gebruik achter een reverse proxy

De webinterface, de REST API en de live log werken achter een reverse proxy, ook op een pad (bijvoorbeeld `https://example.lan/otgw/` of Home Assistant ingress) en via HTTPS: de interface bouwt elke URL op ten opzichte van de pagina waar hij vandaan komt, en de live log is een WebSocket op `ws` onder dat pad (`wss://` op een HTTPS-pagina). De proxy moet de Host-header van de browser doorgeven (anders wordt met een gateway-wachtwoord elke wijziging met 403 geweigerd) en WebSocket doorgeven. Zie [docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md](../../guides/REVERSE_PROXY_AND_HA_INGRESS.md) voor een getest nginx-voorbeeld en het hoofdstuk Home Assistant-integratie voor het HA-paneel.

---
