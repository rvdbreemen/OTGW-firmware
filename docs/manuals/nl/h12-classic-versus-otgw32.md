## Hoofdstuk 12: Verschillen tussen een Original OTGW met PIC en een OTGW32

---

Firmware 2.0 ondersteunt twee hardwareconfiguraties: de **Original OTGW met een ESP32-S3-module** (met een PIC-coprocessor) en de **OpenTherm Gateway OTGW32** (geen PIC, OT-Direct). Het meeste wat u doet is gelijk. Dit hoofdstuk zet op een rij wat verschilt, zodat u weet welke delen van deze handleiding voor uw apparaat gelden. Hoofdstuk 11 beschrijft de OTGW32 uitgebreider.

> **De OTGW32 is nieuw en moet zich in de praktijk nog bewijzen.** De print is versie 1.0 ruim voorbij, en de opties Ethernet en OLED hebben zich in gebruik bewezen. De firmware stuurt het optionele bypass-relais alleen aan voor normale doorgifte; de bypass-stand is niet beschikbaar. De Original OTGW is in alpha- en betatests op meerdere apparaten gedraaid; de OTGW32 wordt door een klein aantal testers thuis gebruikt, en onze eigen tests draaien op een testopstelling, zonder echte thermostaat of ketel.

**Welke heeft u?** Na de eerste flash laat het apparaat het zien: de webinterface heeft op een Original OTGW een tabblad Advanced, PIC firmware en op een OTGW32 niet, en `hardware_type` in de device info (`/api/v2/device/info`) is `otgw-original` of `otgw32`. Weet u niet zeker welke print u heeft, vraag het dan in het Discord-supportkanaal voordat u flasht: een fabrieksinstallatie wist het apparaat.

### 12.1 Naast elkaar

| | Original OTGW met een ESP32-S3-module | OpenTherm Gateway OTGW32 |
|---|---|---|
| **Wie spreekt OpenTherm** | De PIC-coprocessor. De ESP32-S3 praat met de PIC over een seriële verbinding. | De ESP32-S3 zelf (OT-Direct), met eigen aansluitingen naar de ketel en naar de thermostaat. |
| **PIC-firmware en updates daarvan** | Ja. Werk hem bij vanuit de webinterface (Advanced, PIC firmware). Nooit via WiFi met OTmonitor. | Er is geen PIC. Het tabblad PIC firmware is verborgen. |
| **Seriële brug, poort 25238** | Geeft de seriële stroom van de PIC door. Standaard uit. Zolang SAT aan staat, filtert hij besturingscommando's. | Regel voor regel nagebootst. Standaard uit. Op een OTGW32 niet met OTmonitor getest. |
| **OTmonitor** | OTmonitor (een pc-programma voor de OpenTherm Gateway) verbindt via poort 25238. | USB is geen OTmonitor-verbinding. Als een programma de USB-poort opent, kan het apparaat herstarten, afhankelijk van hoe het programma de USB-besturingslijnen zet; dit is niet met OTmonitor getest. |
| **Werkstanden** | De PIC bepaalt (gatewaygedrag). U stuurt hem met PIC-commando's. | Gateway (standaard), monitor, master, loopback (hoofdstuk 11.2). |
| **Grafiekgeschiedenis** | Tot 7 dagen op een module met PSRAM. | Tot 1 uur. Tot 7 dagen op een print met PSRAM dat de firmware kan gebruiken (hoofdstuk 11). |
| **Bluetooth (BLE) kamersensor** | Ja, op een module met PSRAM. | Alleen op een print met PSRAM dat de firmware kan gebruiken; niet getest op een OTGW32. |
| **Ethernet en OLED** | OLED optioneel. Geen Ethernet. | Ethernet (W5500) en OLED zijn optionele extra's, beide in gebruik bewezen. |
| **Bijwerken via WiFi** | De PIC blijft berichten doorgeven (niet op een testapparaat gemeten). | De verbinding thermostaat naar ketel is 1 tot 2 minuten onderbroken; de ketel draait op zijn eigen instellingen. |
| **Ervaring in het veld** | Alpha- en betatests op meerdere apparaten. | Nieuw apparaat, versie 1.0 ruim voorbij; thuis in gebruik bij een klein aantal testers. |

### 12.1b Voor de nieuwsgierigen

Technische rijen: u hebt ze niet nodig om te kiezen of om uw apparaat te gebruiken.

| | Original OTGW met een ESP32-S3-module | OpenTherm Gateway OTGW32 |
|---|---|---|
| **Flash en geheugen** | 4 MB flash. De LOLIN S3 Mini heeft extra geheugen (PSRAM). | Onze testprint: 4 MB flash, geen PSRAM. Nieuwere printen kunnen PSRAM hebben (hoofdstuk 11). |
| **REST-verzoeken tegelijk** | Tot 4, minder als het geheugen krap is. | Dezelfde regel (hoofdstuk 11.6). |
| **Detectie bij het opstarten** | Vindt de PIC en onthoudt dat. | Vindt geen PIC en start OT-Direct. Tot 3 PIC-zoekpogingen bij elke start zolang Hardwarebord op Automatisch herkennen staat. |
| **Vrije headerpinnen** | Zoals op de print van de Original OTGW. | Op de OTGW32 beginnen de Dallas-sensoren op GPIO 4 (de 1-wire-lijn) en de S0-teller op GPIO 5 (klem 5, DI); beide kunt u in de instellingen wijzigen, en het tellen van S0-pulsen is op een OTGW32 niet getest. De GPIO-uitgang heeft op deze print geen pad (hoofdstuk 11.6). Het DI-pad (GPIO 5, de S0-standaard) en het 1-wire-pad (GPIO 4) zijn 3,3 V-ingangen en niet 5 V-tolerant: sluit geen S0-meter of sensor aan die ze op 5 V of 12 V aanstuurt. |

### 12.2 Wat gelijk is

- De **webinterface**, de **REST-API**, **MQTT** en de **Home Assistant**-discovery.
- **SAT** (de Smart Autotune Thermostat) werkt op beide. Op de OTGW32 is het de enige regelaar die in de firmware is ingebouwd; zonder SAT regelt de thermostaat de ketel zoals gebruikelijk.
- De **instellingen**, de **updatepagina** (`/update`) en het **safeboot**-herstel.
- Beide gebruiken dezelfde release-zip: download het bestand waarvan de naam `esp32-combo` bevat. De firmware merkt zelf op welke van de twee hij draait.

### 12.3 Wat u in deze handleiding leest

- **Original OTGW:** hoofdstuk 1 tot en met 10 zoals geschreven. Sla hoofdstuk 11 over.
- **OTGW32:** hoofdstuk 1 tot en met 10, met deze uitzonderingen: alles over de PIC (PIC-firmware, PIC-commando's zoals `PR=`, de `otgw-pic/`-MQTT-topics, de PIC-resetknop in Home Assistant) geldt niet, omdat er geen PIC is. Lees hoofdstuk 11 voor de OT-Direct-standen.
- **Een probleem melden:** vermeld welke van de twee u heeft. De device info toont het als `hardware_type`: `otgw-original` of `otgw32`.
