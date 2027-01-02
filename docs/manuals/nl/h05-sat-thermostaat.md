## Hoofdstuk 5: SAT - Smart Autotune Thermostaat

### Wat doet SAT?

SAT (Smart Autotune Thermostat) verandert de OpenTherm Gateway van een passieve protocol-brug in een actieve verwarmingscontroller. In plaats van simpelweg de thermostaat de ketel te laten aansturen, berekent SAT zelf de optimale aanvoertemperatuur op basis van de buitentemperatuur, de gewenste ruimtetemperatuur en hoe uw woning daadwerkelijk reageert.


> **SAT is opt-in en staat standaard uit.** SAT neemt het regelsetpoint van je ketel over. Daarom blijft het uit (`satenabled` staat op false) tot je het zelf aanzet, en vraagt de installatiewizard eerst om een bevestiging.
>
> **SAT-veldresultaten melden.** Met velddata wordt SAT beter. Gebruik je SAT, stuur dan een capture mee: (1) controleer de versie via `http://<ip>/api/v2/device/info` (`fwversion`); (2) controleer dat `http://<ip>/api/v2/sat/status` `"simulation": false` toont; (3) start de capture-tool uit de release-zip (`capture-mqtt-debug.bat`, `.sh` of `-macos.sh`) met `--long-run`, minstens een nacht en een ochtend; (4) noteer je ketelmodel, radiatoren of vloerverwarming, en elke instelling die je wijzigt, met het tijdstip; (5) stop met `q` en voeg de `-upload.zip` toe aan een GitHub-issue, of zet hem in #nederlandse-ondersteuning of #english-support op Discord (betatesters: #beta-testing).

**Hoe het verschil eruitziet in de praktijk:**

Zonder SAT: de wandthermostaat schakelt de ketel volledig aan (maximale temperatuur) totdat het setpoint bereikt is, schakelt dan uit, de kamer koelt af, en de cyclus herhaalt zich. Dit geeft temperatuurschommelingen, onnodig hoge aanvoertemperaturen en veel aan/uit-cycli.

Met SAT: de ketel draait continu op een lage aanvoertemperatuur die net genoeg warmte levert voor de actuele buitentemperatuur. Op een milde herfstdag draait de ketel op 30-35 C; op een koude winterdag op 50-55 C. De ruimtetemperatuur blijft stabiel binnen fracties van een graad. Moderne condenserende ketels zijn ontworpen voor precies dit gebruik en bereiken hun hoogste rendement bij lage aanvoertemperaturen.

SAT draait volledig op het ESP-apparaat. Er is geen Home Assistant, geen cloud en geen internetverbinding vereist voor de basiswerking.

SAT is geinspireerd op (en geport van) de uitstekende Home Assistant SAT custom component van Alex Wijnholds (Alexwijn), met ontwerpfeedback en validatie van George Dellas (sergeantd). De firmware draait de controller rechtstreeks op de OTGW, zodat de verwarmingslus blijft werken ook als Home Assistant, MQTT of WiFi tijdelijk niet beschikbaar zijn.

---

### 5.1 Vereisten en compatibiliteit

**Ketelcompatibiliteit**
SAT werkt met elke OpenTherm-compatibele ketel. Dit omvat de meeste moderne condenserende CV-ketels van merken als Atag, Baxi, Ferroli, Geminox, Ideal, Immergas, Intergas, Itho, Nefit, Radiant, Remeha, Sime, Vaillant, Viessmann, Worcester en andere. SAT bevat een manufacturer table met quirk flags per merk. Auto-detect is de standaardinstelling.

SAT geeft een `CS=` (Control Setpoint) opdracht aan de PIC co-processor, die dit als aanvoertemperatuur-setpoint in de OpenTherm-bus injecteert. De ketel moduleert zijn aanvoertemperatuur naar gelang de belasting.

De OTGW moet in gateway mode staan (GW=1), niet in bypass of monitor mode.

**Niet-modulerende ketels**
Bij ketels die niet of slecht moduleren (vast toerental of hoge minimale modulatie) werkt de PWM-modus beter dan de continue modus. SAT kan automatisch wisselen tussen de twee modi.

**Verwarmingssysteemtypes**
SAT ondersteunt vier systeemtypes: auto-detect, radiatoren, warmtepomp en vloerverwarming. Vloerverwarming gebruikt een lagere aanvoertemperatuur (max 50 C) en een vlakkere verwarmingscurve.

**Ruimtetemperatuurmeting**
SAT heeft een ruimtetemperatuurmeting nodig. SAT gebruikt de eerste bron met een bruikbare waarde, in deze volgorde:
1. BLE-sensor (Xiaomi LYWSD03MMC of BTHome v2; verouderd na 5 minuten zonder update)
2. Gewogen gemiddelde van de kamersensoren (tot 4 sensoren; als "Meerdere kamersensoren middelen" aan staat en minstens één sensor geldig is)
3. Externe push via MQTT (`sat/indoor_temp`) of de REST API (alleen met `satexternaltemp` aan; verouderd na `satsensormaxage`, standaard 300 s = 5 minuten)
4. OpenTherm bericht-ID 24 van uw thermostaat (verouderd na 5 minuten zonder verversing)

---

### 5.2 SAT inschakelen

#### Via de webinterface

De v2-webinterface toont SAT als een enkele pagina met vier tabs, zodat u alleen ziet wat u nodig heeft: een eenvoudige thermostaatweergave (draaiknop, presets, actuele status), een control-weergave (bedrijfsmodus, ketelstatus, coefficient, PID-uitvoer) en een technische weergave (health, ruwe PID-termen, PWM-/cyclusdetail, simulatie, ruwe JSON). Alle vier delen de UI-schil die in hoofdstuk 3 wordt beschreven. Sinds v2.0.0-beta.574 (TASK-3284) staan de SAT-instellingen die u kunt wijzigen op een vierde tab, **SAT-instellingen** (tandwielicoon), na Thermostat, Control en Technical; de technische weergave houdt de alleen-lezen waarden.

1. Open de webinterface (`http://otgw2.local/`).
2. Ga naar het tabblad **SAT** of **Instellingen > SAT**.
3. Zet de schakelaar **SAT inschakelen** op aan.
4. Stel het verwarmingssysteem in (auto, radiatoren of vloerverwarming) en de warmtebron (auto, gasketel, warmtepomp of hybride). Systeem en bron zijn aparte instellingen (zie hieronder).
5. Voer de gewenste doeltemperatuur in.
6. Klik op **Opslaan**.

#### Via MQTT

```
Onderwerp: OTGW/set/otgw-AABBCCDDEEFF/sat/enabled
Waarde:    true
```

Elke configureerbare SAT-parameter heeft een MQTT-commandotopic van de vorm `%mqtt_sub_topic%/sat/<naam>`. De volledige set wordt gedeclareerd in `MQTTstuff.ino` (`handleMQTTcallback`) en omvat onder andere: `enabled`, `target`, `control_mode` (genegeerd sinds deze versie: SAT wisselt zelf tussen continu en PWM en schrijft alleen een logregel), `heating_system`, `manufacturer`, `max_modulation`, `interval`, `preset`, `heating_curve_coeff`, `pwm_switch_margin`, `flow_offset`, `flame_off_offset`, `mod_sup_delay`, `mod_sup_offset`, `cycles_per_hour`, `valve_offset`, `boiler_capacity`, `target_temp_step`, `sensor_max_age`, `error_monitoring`, `heating_mode`, `overshoot_protection`, `push_setpoint`, `follow_thermostat`, `fireplace_mode`, `external_temp`, `reset_integral`, `flush`, `flush_threshold_h`, `simulation`, `solar_gain`, `solar_freeze_integral`, `solar_min_elevation`, `sun_elevation`, `summer_simmer`, `summer_threshold`, `summer_min_hours`, `window`, `window_detection`, `multi_area`, `multi_area_count`, `area/<0..3>`, `zone_count`, `zone_timeout_s`, `zone/<n>/room_temp`, `zone/<n>/setpoint`, `valves_open`, `preset_sync`, `preset_sync_topic`, `preset_<comfort|eco|away|sleep|activity|home>`, `min_pressure`, `max_pressure`, `max_pressure_drop`, `dhw_enabled`, `dhw_setpoint`, `indoor_temp`, `outdoor_temp`, `ble_enable`, `ble_mac`, `ble_interval`.

Als `sat/valves_open` naar 0 gaat, stopt SAT met verwarmen zodra de regellus weer draait (regelsetpoint 10, CH uit) en houdt dat vast tot de waarde weer 1 is; de minimale brandtijd geldt niet voor deze stop. Een kamerregelaar die de kleppen elke paar minuten aan en uit zet, kan daardoor korte branders veroorzaken. Gebruik liever een kamerregelaar die de klepopening volgt en geef die een lange inschakelvertraging.

Voor booleaanse topics werken `ON` / `OFF` / `true` / `false` / `1` / `0`. Numerieke topics accepteren de gebruikelijke decimale notatie.

#### Via REST API

```bash
curl -X POST -d '{"name":"satenabled","value":"true"}' \
  http://otgw2.local/api/v2/settings
```

---

### 5.3 Configuratieparameters

#### Kernparameters

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satenabled` | `false` | bool | SAT in-/uitschakelen |
| `satsystem` | `0` | 0-2 | Verwarmings-SYSTEEM (warmteafgifte): 0=auto (valt terug op radiatoren), 1=radiatoren, 2=vloerverwarming |
| `satsource` | `0` | 0-3 | WarmteBRON (energie-apparaat): 0=auto, 1=gasketel, 2=warmtepomp, 3=hybride |
| `sattargettemp` | `20.0` | 5-30 C | Gewenste ruimtetemperatuur |
| `satcoefficient` | `1.5` | 0.1-5.0 | Steilheid van de verwarmingscurve |
| `satinterval` | `30` | 10-300 s | Regelinterval: hoe vaak SAT het setpoint berekent en verstuurt. De PID-toestand volgt dit niet: die schuift op met een eigen vaste timer van 60 s (zie PID-tuning) |
| `satexternaltemp` | `false` | bool | Externe ruimtetemperatuurbron gebruiken |
| `satroomsource` | `auto` | auto, thermostat, external, ble, areas | Primaire bron voor de ruimtetemperatuur (TASK-3011). REST en MQTT accepteren de naam of het nummer 0 tot 4. `auto` probeert eerst de vastgepinde BLE-sensor, dan de gemiddelde kamersensoren, dan de externe sensor, dan de thermostaat. Een andere keuze gaat voor, de overige bronnen volgen in diezelfde volgorde. Een bron telt alleen mee als hij aan staat en een verse waarde heeft. Is er geen enkele geldig, dan regelt SAT alleen op de stooklijn. De ruimtetegel in de webinterface en `sat/room_temp_source` tonen welke bron in gebruik is. De simulatiemodus gaat boven alles |
| `satovershootprotection` | `true` | bool | PWM-start en modulatie-onderdrukking (zie 5.6). Geldt voor elke warmtebron |
| `satmaxrelmod` | `100` | 0-100 % | Maximale relatieve modulatie naar ketel (MM= commando) |
| `satmanufacturer` | `0` | 0-18 | Ketelmerkt (0 = auto-detect) |

#### Warmtebron versus verwarmingssysteem

SAT houdt twee losstaande keuzes uit elkaar:

- Het verwarmings**systeem** (`satsystem`) bepaalt hoe warmte wordt afgegeven: radiatoren of vloerverwarming. Het stuurt de basis-offset van de verwarmingscurve, de harde temperatuurgrens (vloerverwarming is lager begrensd) en de cold cutoff per systeem.
- De warmte**bron** (`satsource`) is het energie-apparaat: gasketel, warmtepomp of hybride. Deze stuurt de timing (minimale aan-tijd, cycli) en, voor warmtepompen, het forceren van maximale relatieve modulatie.

De bronkeuze is handmatig en leidend: wat u instelt, is waar SAT tegen regelt. SAT kan ook een bron-hint afleiden uit de OpenTherm-bus (een koelcapabele ketel is waarschijnlijk een warmtepomp), maar die auto-detectie is slechts een hint voor weergave en overschrijft uw handmatige keuze nooit.

Een **cold cutoff** per systeem (COLD_SETPOINT: 28,2 C voor radiatoren, 21,0 C voor vloerverwarming) betekent dat wanneer werkelijk lage vraag het gevraagde aanvoer-setpoint onder die drempel drukt, SAT de ketel volledig uit commandeert in plaats van te branden voor een sprankje warmte. Dit voorkomt onnodige korte cycli op milde dagen. Staat SAT in PWM, dan pauzeert de cutoff PWM in plaats van het te beëindigen (zie "Verwarming uit en PWM" hieronder).

#### Preset-temperaturen

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satpresetcomfort` | `21.0` | 15-28 C | Comfort-voorinstelling |
| `satpreseteco` | `18.0` | 10-22 C | Eco-voorinstelling |
| `satpresetaway` | `15.0` | 5-18 C | Weg-voorinstelling |
| `satpresetsleep` | `16.0` | 5-22 C | Slaap-voorinstelling |
| `satpresethome` | `18.0` | 5-28 C | Thuis-voorinstelling |
| `satpresetactivity` | `10.0` | 5-20 C | Activiteit-voorinstelling (gebruikt bij raamdetectie) |
| `satpresetsync` | `false` | bool | Preset-wijzigingen synchroniseren met secundaire entiteiten via MQTT |

#### PID-afstemming

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|

De integraalterm gebruikt een **symmetrische clamp** `[-curveValue, +curveValue]` en geen andere absolute bovengrens (de eerdere grens van `+/-20 C` is verwijderd). Negatieve accumulatie is nodig bij mild weer zodat de regelaar het flow-setpoint onder de verwarmingscurve kan trekken wanneer de kamer licht boven het doel zit. De PID-integraal en de ruwe-afgeleide-toestand worden bij elke save gepersisteerd en bij de volgende boot **warm gestart** (alpha.32), dus een power cycle leidt niet tot een cold start. `sat/flush` of een expliciete `satdisable` wist de gepersisteerde state.

**PID-timing (TASK-1368).** De integraal en de afgeleide schuiven één keer per 60 s op, met een eigen timer, zoals in thermo-nova. Dat staat los van `satinterval`: elke regeltik berekent de uitvoer opnieuw uit de actuele verwarmingscurve, maar alleen de stap van 60 s verandert de PID-toestand. Vóór TASK-1368 deed elke tik van 30 s een PID-stap, waardoor de integraal twee keer zo snel groeide. De afgeleide is 0 bij de eerste uitvoer na een reset of herstel. Zone-PID's stappen op dezelfde timer. Na een boot blijft de herstelde toestand ongewijzigd tot de eerste geldige kamertemperatuur binnenkomt; die meting doet direct een stap. De eerste tik na het inschakelen van SAT stuurt een berekend setpoint, niet het SAT-minimum `CS=10`.

**PID-gains.** SAT berekent de gains opnieuw uit de waarde van de verwarmingscurve: Kp = 2 x curvewaarde / 3 voor radiatoren (/ 4 voor vloerverwarming), met de factor 2 vast, voor elke ruimte (de coëfficiënt van de verwarmingscurve bepaalt de curvewaarde, maar schaalt Kp niet nog eens), Ki = Kp / 8400, Kd = 0,04 x 8400 x Kp = 336 x Kp, elk afgerond op 6 decimalen zoals thermo-nova (vóór beta.428 3 decimalen, waardoor Ki bij een lage curvewaarde op 0 kon uitkomen); Kd is een 32-bit getal en houdt in de praktijk ongeveer 3 decimalen. De Kd-factor is vanaf beta.428 0,04; hij was 0,05 vanaf beta.386 en daarvoor 0,063. Thermo-nova gebruikt 0,07 (`custom_components/sat/pid.py:93`), dus de lagere factor is een bewuste keuze van Sergeant D. De PID-uitvoer wordt afgerond op 1 decimaal zoals thermo-nova (`pid.py:132`); P, I en D houden 3 decimalen.

**Integraal buiten de deadband (TASK-1890).** De integraal loopt alleen op zolang de kamer binnen 0,1 C van het doel zit. Verlaat de fout die band, dan wordt de integraal één keer gehalveerd en daarna vastgehouden zolang de fout buiten de band blijft; binnen de band bouwt hij weer op vanaf de vastgehouden waarde (ADR-259, Proposed). Dit geldt voor de hoofd-PID en voor elke zone-PID. Een wijziging van het doel zet de integraal nog steeds op 0. Thermo-nova zet de integraal op 0 zodra de fout de band verlaat (`custom_components/sat/pid.py:185-189`); het halveren is een bewuste afwijking.

#### Geavanceerde regeling

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satmaxsetpoint` | `65.0` | 30-80 C | Maximaal toegestaan setpoint (veiligheidsplafond) |
| `satminstartsetpoint` | `22.0` | 10-80 C | Minimaal startsetpoint: het laagste regelsetpoint waarmee de ketel start. Tot de vlam brandt stuurt SAT minstens deze waarde; de PWM-UIT-fase blijft 10 sturen. Vóór de vlam werkt het niet in drie gevallen: in de eerste minuten na het opstarten zolang de retourtemperatuur nog niet bekend is, met de PWM-beveiliging tegen doorschieten uit, en zolang de aanvoertemperatuur onbekend is |
| `satflameoffoffset` | 18.0 | 0-30 C | Alleen in de PWM-AAN-fase: zolang de vlam nog niet brandt, is het setpoint de retourtemperatuur + deze offset. Niet in continue modus en niet in de PWM-UIT-fase |
| `satpwmswitchmargin` | `3.0` | 0.5-5 C | De ene overshoot-marge. Continu naar PWM: de aanvoer blijft 60 s lang op of boven het gevraagde PID-setpoint + marge. Ook de marge van de cyclusklasse OVERSHOOT aan het einde van een cyclus. Een opgeslagen 1,5 of 2,0 (de oude standaardwaarden) wordt eenmalig 3,0; elke andere waarde die je zelf instelde blijft staan |
| `satmodsupdelay` | `20.0` | 0-60 s | Modulatie-onderdrukkingsvertraging |
| `satmodsupoffset` | `1.0` | 0-5 C | Modulatie-onderdrukkingsoffset onder setpoint |
| `satflowoffset` | `2.0` | 0-10 C | Continue modus: maximale setpoint-daling t.o.v. keteltemperatuur |
| `satcyclesperhour` | `3` | 3-4 | PWM-cyclusduur voor gasketels en Auto, opgeslagen als cycli per uur: 3 = 20 min, 4 = 15 min. De webinterface toont voor elk apparaattype het veld "PWM-cyclusduur" in minuten; warmtepompen en hybrides slaan het op in `sathpcycle` (seconden: 1800 = 30 min, 2400 = 40 min, 3600 = 60 min alleen voor een warmtepomp) |
| `satafterstop` | `0` | 0-1 | **Experimentele testinstelling.** "Na een verwarmingsstop": hoe SAT verdergaat als een stop de PWM pauzeerde. 0 = verder in PWM, na de uit-tijd. 1 = starten in continu bij de eerste regelstap met verwarming aan. Geldt voor alle zeven stops: geen warmte nodig (koude grens), alle kleppen dicht, zomerstand, een ketelstoring, een ontbrekende buitentemperatuur, een ontbrekende aanvoertemperatuur en een verbroken OpenTherm-verbinding. Tijdens de stop verandert er niets, en een stop die in continu begon eindigt altijd in continu. Vergelijken: gebruik dezelfde ketel, draai een paar dagen per stand bij vergelijkbaar weer, en vergelijk het aantal branderstarts, de brandduur en de kamertemperatuur. De SAT-status en MQTT `sat/after_stop` tonen de instelling. Later wordt een van de twee gekozen en vervalt de instelling (ADR-374) |
| `satpushsetpoint` | `false` | bool | SAT-doel naar thermostaatdisplay sturen (TC= commando). SAT pusht het kamersetpoint naar de thermostaat bij een doelwijziging (zoals thermo-nova); een thermostaat die de override op afstand weigert houdt zijn eigen setpoint en SAT blijft niet opnieuw pushen. Was de thermostaat weg en komt hij terug, dan stuurt SAT de huidige waarde nog één keer, behalve als die thermostaat hem had geweigerd. Met `satfollowthermostat` aan neemt SAT in plaats daarvan een setpoint over dat intussen op de thermostaat is veranderd, met de hand of door zijn eigen klokprogramma |
| `satfollowthermostat` | aan als `satpushsetpoint` aan staat, anders uit | bool | Een setpointwijziging op de thermostaat wordt het SAT-doel (zie 5.20). Een unit zonder opgeslagen waarde krijgt eenmalig de waarde van `satpushsetpoint`. De eerste keer dat SAT wordt ingeschakeld terwijl een thermostaat is aangesloten, zet SAT volgen thermostaat eenmalig zelf aan, ook als de waarde uit was opgeslagen (zie 5.20) |
| `satfireplace` | uit | bool | Openhaardmodus: SAT stookt alleen op de stooklijn, zoals zonder kamertemperatuur (zie 5.20). MQTT `sat/fireplace_mode` |
| `satconfirmtimeout` | 0 | 0, 2-240 min | Bevestigingstermijn: SAT zet zichzelf uit als een externe regeling zo lang niet heeft bevestigd (zie 5.20). 0 = uit. Geen MQTT-commando |
| `satcurveselftune` | aan | bool | Zelfafstemming van de verwarmingscurve: SAT mag `satcoefficient` per stap met 0,05 wijzigen (zie 5.10). MQTT `sat/curve_self_tune` |

#### Coefficient kiezen

De coefficient is de belangrijkste instelparameter. Een hogere coefficient betekent een steilere curve: de aanvoertemperatuur stijgt sneller als het buiten kouder wordt.

| Isolatieniveau | Type woning | Aanbevolen coefficient |
|---|---|---|
| Uitstekend | Passiefhuis, HR++-glas | 0,5 - 0,8 |
| Goed | Gebouwd na 2000, spouwmuurisolatie | 0,8 - 1,2 |
| Gemiddeld | 1970-2000, gedeeltelijke isolatie | 1,2 - 1,8 |
| Matig | Voor 1970, enkel glas, geen spouwmuur | 1,8 - 2,5 |

Begin met de aanbevolen waarde voor uw woningtype. Als de woning bij koude buitentemperaturen niet warm genoeg wordt, verhoog de coefficient licht. Als de woning overkookt, verlaag hem. SAT publiceert ook een Heating Curve Recommendation (zie paragraaf 5.11) om de juiste waarde te vinden.

---

### 5.4 De verwarmingscurve

De verwarmingscurve is de basis van weerscompenserende verwarming. Ze beantwoordt de vraag: "Welke aanvoertemperatuur heeft de ketel nodig bij de huidige buitentemperatuur om de doeltemperatuur te handhaven?"

#### De formule

```
setpoint = basis_offset + (coefficient / 4) x curvewaarde

waarbij:
  curvewaarde = 4 x (T_doel - 20)
              + 0,03 x (T_buiten - 20)^2
              - 0,4 x (T_buiten - 20)
```

| Parameter | Radiatoren | Vloerverwarming | Omschrijving |
|---|---|---|---|
| `basis_offset` | 27,2 C | 20,0 C | Aanvoertemp bij curvewaarde = 0 |
| `coefficient` | 0,5-3,0 (typisch 1,5) | 0,5-2,0 (typisch 1,0) | Steilheid van de curve |
| `T_doel` | Gebruikersinstelling | Gebruikersinstelling | Gewenste ruimtetemperatuur |
| `T_buiten` | OpenTherm-bus of sensor | OpenTherm-bus of sensor | Actuele buitentemperatuur |

De kwadratische term `0,03 x (T_buiten - 20)^2` modelleert de niet-lineair toenemende warmteverliezen bij extreem koude buitentemperaturen.

#### Rekenvoorbeelden (radiatoren, coefficient = 1,5)

| Buitentemperatuur | Doeltemp | Setpoint | Interpretatie |
|---|---|---|---|
| 15 C | 20 C | ~28 C | Milde dag, lage aanvoertemperatuur |
| 5 C | 20 C | ~32 C | Koele dag, gematigd |
| -5 C | 20 C | ~38 C | Koude dag, hogere aanvoer |
| -10 C | 21 C | ~43 C | Vriezend, duidelijke verwarming |
| -20 C | 21 C | ~53 C | Extreme kou, bijna op maximum |

---

### 5.5 Bedrijfsmodi: continu en PWM

#### Continue modus (standaard)

In continue modus stuurt SAT het PID-uitvoersignaal direct als aanvoertemperatuur-setpoint. De ketel moduleert zijn brander om deze temperatuur te bereiken en te handhaven. Dit is de optimale modus voor moderne condenserende ketels met goede modulatie (10-100% vermogen).

De continue modus bevat klemlogica: als het PID-setpoint snel daalt maar het ketelwater nog warm is, wordt het minimum-setpoint geklemd op `keteltemperatuur - flow_offset` (standaard 2 C). Dit voorkomt dat de ketel stopt en direct weer opstart (kort-cycleren).

#### PWM-modus

Bij ketels met een hoge minimale modulatie (bijv. 30-40% minimum) kan de continue modus resulteren in te veel warmteafgifte bij mild weer. PWM-modus lost dit op door de vlam aan/uit te schakelen met een berekende duty cycle. Minimale vlam-AAN-tijd: 180 seconden (om te korte brandercycli te voorkomen).

**Overshoot-beveiliging** (`satovershootprotection`, standaard aan, elke warmtebron): in PWM-modus stuurt SAT zelf het regelsetpoint (CS). UIT-fase: CS = 10 C en CH uit, zodat de ketel niet opnieuw ontsteekt. AAN-fase, wachten op de vlam: CS = retourtemperatuur + `satflameoffoffset`, vastgehouden tot `satmodsupdelay` seconden na ontsteking. Daarna: CS = aanvoertemperatuur - `satmodsupoffset`, ongeveer elke 3 seconden ververst (niet op de 30 s regeltik), zodat de brander op de laagste stand blijft. Stond de vlam al aan toen de AAN-fase begon, dan houdt CS de vorige waarde tot `satmodsupdelay` is verstreken sinds de echte vlam-aan-tijd. Staat de instelling uit, dan stuurt de UIT-fase toch CS = 10 C en CH uit, zodat de ketel in elke UIT-fase stopt (een bewuste keuze; thermo-nova doet dit alleen met de optie aan). De AAN-fase krijgt dan geen vasthouden en geen onderdrukking: CS houdt de waarde van de eerste AAN-tik (het gevraagde setpoint) voor de rest van die AAN-fase, en MM=0 werkt.

**PWM-duty** (TASK-2993): de duty is (gevraagd setpoint - basis) / (aanvoertemperatuur ketel - basis), met basis 27,2 C voor radiatoren en 20 C voor vloerverwarming. In de AAN-fase wordt de actuele aanvoertemperatuur gebruikt; in de eerste 30 seconden na ontsteking wordt de aanvoer afgevlakt (EMA 0,3 nieuw / 0,7 oud), zodat de dip bij het ontsteken niet meetelt. In de UIT-fase ligt de aanvoer van de laatste AAN-meting vast, maar het gevraagde setpoint blijft actueel en kan de UIT-tijd nog veranderen. Vóór 2.0.0-beta.410 werd de aanvoer 180 s afgevlakt en daarna vastgehouden tot de volgende AAN-fase. Dit is een bewuste afwijking van thermo-nova.

**Modulatie (MM=) in PWM-modus**: MM=0 in beide fasen zolang PWM aan staat. Warmtepompen en hybride systemen krijgen nooit MM=0: zij houden de ingestelde maximale modulatie (`satmaxrelmod`). Geminox-ketels krijgen MM=10 in plaats van 0. SAT stuurt geen `MM=T` meer zolang PWM draait, ook niet bij de maximale duty (TASK-3143, entries 505 en 514): in PWM krijgt een gasketel MM=0, in continu krijgt elke bron de ingestelde maximale modulatie. `MM=T` gaat alleen als teruggave wanneer SAT wordt uitgezet of na een herstart. De flame-off offset wordt niet meer opgeteld buiten de PWM-AAN-fase, dus de continue modus stuurt het PID-setpoint ook als de vlam uit is.

#### Automatisch wisselen

SAT bewaakt altijd de ketelprestaties via cyclusclassificatie (zie paragraaf 5.11) en wisselt zelf tussen continu en PWM, met dezelfde regels als thermo-nova:

- **Continu naar PWM:** als de aanvoertemperatuur min het gevraagde (PID-)setpoint 60 seconden lang op of boven de schakelmarge blijft. De marge is de instelling `satpwmswitchmargin` (0,5 tot 5,0 C), standaard 3,0 C (thermo-nova heeft 3,0 C vast); een opgeslagen oude standaardwaarde van 1,5 C of 2,0 C wordt eenmalig 3,0 C, een zelf gekozen waarde blijft staan. Elke tick die niet voldoet laat de 60 seconden opnieuw beginnen. De regel werkt niet tijdens warm water en de 300 seconden erna, en niet zolang verwarmen niet mag (bijvoorbeeld een pauze van de tolerantieband met CH uit). Het is de enige weg naar PWM tijdens een brand: er is geen tweede snelle regel (het vangnet bij vlam uit is vervallen) en geen limiet van één wissel per brand, dus SAT kan in dezelfde brand opnieuw naar PWM zodra de regel geldt. Alleen de eerste PWM AAN van een brand telt als start voor de cycluslimiet per uur; een latere PWM AAN in dezelfde brand telt niet.
- **PWM naar continu:** in een PWM AAN-fase, als de aanvoertemperatuur 180 seconden lang minstens 3,0 C onder het gevraagde setpoint blijft (de underheat-regel van thermo-nova zelf, zonder vlam-poort), of na 300 seconden verzadiging (de PWM-uit-tijd blijft 0). Bij een koude start met een echt tekort eindigt PWM meestal eerder, na ongeveer 5 minuten, via de verzadigingsregel (het log zegt "PWM saturation"): de eindtoestand is dezelfde, continu. Bereikt het verzoek het maximale setpoint, dan verlaat SAT PWM meteen. Een volledige verwarming-uit (cold cutoff, alle kranen dicht, summer simmer) pauzeert PWM in plaats van het te beëindigen, zie "Verwarming uit en PWM" hieronder. Tijdens warm water en de 300 seconden erna lopen de uitgangs-timers niet.

De PWM AAN-tijd begint opnieuw elke keer dat SAT PWM ingaat en wanneer PWM eindigt (zoals thermo-nova). Warm water pauzeert de PWM-klok niet: een fasewissel die tijdens een tapbeurt aan de beurt komt, wordt meteen genomen. De tolerantieband houdt zijn eigen wachttijd: heeft de vlam van een AAN-fase minder dan 180 s gebrand sinds het ontsteken, dan wacht een bandstop op die 180 s.
- Het configuratiebericht van de ketel (MsgID 3, ook "master low-off not allowed") blokkeert PWM niet: PWM mag op elke ketel vanaf de start (ADR-251).

**Elke verwarmingsstart begint in continu.** Bij een start (na een pauze, na het aanzetten van SAT, na een herstart) begint SAT in continu, zoals thermo-nova. PWM komt pas na een volgehouden overshoot (zie Automatisch wisselen hierboven), met één uitzondering: na een volledige verwarming-uit die in PWM begon, gaat de volgende verwarming door in PWM (zie "Verwarming uit en PWM" hieronder). Er is geen startpoort en geen wachttijd voordat een uitgang kan afgaan. Na een herstart waarin PWM actief was, komt SAT terug in PWM: hij stuurt het gewone verzoek tot zijn eerste regeltick met een bekende aanvoertemperatuur, en die tick start de PWM AAN-fase; staat de verwarming uit op die tick, dan wordt PWM gepauzeerd en blijft de bewaarde vlag uit zolang de pauze duurt. In dat venster draait geen opstartreeks.

**Verwarming uit en PWM (TASK-3255).** Zet SAT de ketel volledig uit terwijl hij in PWM staat (het gevraagde aanvoersetpoint is gelijk aan of onder de cold cutoff, alle radiatorkranen zijn dicht, of summer simmer staat aan), dan pauzeert SAT PWM in plaats van het te beëindigen, zoals SAT 5.1.0 doet. Tijdens de pauze stuurt SAT CH uit, het minimale setpoint en de maximale modulatie. Komt de verwarming terug, dan staat SAT nog in PWM: de volgende AAN-fase begint zodra de PWM-uit-tijd sinds de pauze voorbij is, en alleen als de grens voor starts per uur dat toestaat. De pauze heeft geen tijdslimiet. Tijdens de pauze staat de bewaarde "PWM aan"-vlag uit; die gaat weer aan als PWM hervat (twee kleine flash-schrijfacties per verwarming-uit). Een herstart van de gateway binnen een pauze komt daarom terug in continu. Een verwarming-uit die in continu begint blijft continu, en SAT uitzetten beëindigt PWM nog steeds. **PWM overleeft de pauze niet altijd:** de vlam die door de pauze uitgaat wordt beoordeeld als elke PWM-cyclus. Telt die cyclus als underheat (minstens 180 s gebrand en de aanvoer bleef minstens 3 C onder het verzoek), dan schakelt SAT naar continu, zoals 5.1.0. Op de testbank, met een gesimuleerde ketel, gebeurde dit bij 2 van 3 gesimuleerde verwarming-uit-momenten; met een echte ketel is het nog niet gecontroleerd.

**Tolerantieband** (ADR-253, die ADR-250 deels vervangt): komt de kamer op het doel + 0,1 C, dan zet SAT CH uit terwijl PWM zijn AAN/UIT-ritme houdt; een brand in continu-modus loopt eerst nog minstens 180 s. De verwarming gaat weer aan zodra de kamer onder het doel + 0,1 C komt, maar pas als CH minstens 10 minuten uit is geweest, gerekend vanaf het moment dat de band CH uitzette. Onze lezingen, nog te bevestigen door Sergeant D: een band-besluit terwijl CH al uit stond (bijvoorbeeld een warme kamer vlak na een herstart) start geen pauze, en een weggevallen kamertemperatuur beeindigt de pauze, zodat de stooklijn het overneemt. PWM AAN-fasen die tijdens een bandpauze beginnen, tellen niet mee als start voor de uurlimiet ; mag CH weer terwijl zo'n fase nog loopt, dan telt de fase op dat moment één keer mee. Met zones laat eco de hoofdkamer beslissen en blijft comfort verwarmen zolang een kamer meer dan 0,1 C onder zijn eigen doel zit.

| Situatie | Aanbevolen modus |
|---|---|
| Moderne condenserende ketel met goede modulatie | Continu |
| Ketel met hoge minimale modulatie (>30%) | PWM |
| Vloerverwarming (trage respons) | Continu |
| Oversized ketel met radiatoren | PWM |
| Niet zeker | Begin met Continu, SAT wisselt zelf |

---

### 5.6 Het veiligheidssysteem

SAT implementeert zes onafhankelijke verdedigingslagen. Alleen Laag 6 is een veiligheidsafsluiting, die SAT uitschakelt. De andere gevallen staan per laag beschreven.

**Fundamentele veiligheidsprincipes:**
- **Veilig bij falen:** als SAT niet kan regelen, stuurt het `CS=0`. De ketel valt terug op de wandthermostaat.
- **Geen automatisch herstel na een veiligheidsafsluiting:** SAT blijft uitgeschakeld totdat de gebruiker het expliciet opnieuw inschakelt of de gateway herstart. Een verloren OpenTherm-verbinding is geen veiligheidsafsluiting; zie "OpenTherm weg" hieronder.
- **Onafhankelijke lagen:** een bug in een laag raakt de andere lagen niet.

**Laag 1: Opstart.** Na een opstart, herstart of stroomuitval stuurt SAT de eerste 60 s geen stuurcommando (CS, MM, CH). Op een OTGW32 zonder thermostaat tellen die 60 s vanaf het eerste bericht aan de ketel, zodat een trage start ze niet langer maakt. De eigen opstart-uitlezingen van de gateway (MsgID 3, 15 en 48) lopen in die tijd wel. De vroegere `CS=0` bij het opstarten bestaat niet meer; zie "Herstart" hieronder voor wat daarna gebeurt.

**Laag 2: Uitschakel-veiligheid.** Wanneer SAT wordt uitgeschakeld (via instellingen, MQTT of REST API), wordt onmiddellijk `CS=0` gestuurd, de PID wordt gereset en alle toestandsvariabelen worden gewist.

**Laag 3: Verlopen sensorwaarden.** Een externe ruimtetemperatuur vervalt na 5 minuten zonder update (`satsensormaxage`), een ruimtetemperatuur van een BLE-sensor na 5 minuten en een externe buitentemperatuur na 1 uur. Voor de ruimte valt SAT terug op de waarde van de OpenTherm-bus, zonder alarm; is ook die er niet, zie dan Laag 5. Voor de buitentemperatuur neemt SAT de volgende geldige bron, zie "Buitentemperatuur ontbreekt" hieronder.

**Laag 4: Harde temperatuurgrens.** Na elke berekening wordt het setpoint hard begrensd: vloerverwarming max 50 C, radiatoren max 80 C, globaal veiligheidsplafond instelbaar (standaard 65 C). Minimum: 10 C.

**Laag 5: Geen ruimtetemperatuur.** Dit stopt SAT niet en is geen veiligheidsafsluiting. Als geen enkele bron een geldige ruimtetemperatuur geeft, regelt SAT verder op alleen de stooklijn, met de buitentemperatuur, tot er weer een ruimtetemperatuur binnenkomt (TASK-1364).

**Laag 6: Geen weg om opdrachten te sturen.** Als de gateway 5 regelrondes achter elkaar geen werkende PIC en ook geen OT-Direct heeft, activeert SAT een veiligheidsafsluiting en schakelt het zichzelf uit. Eén ronde met verbinding zet de teller terug. Dit is de enige oorzaak van een veiligheidsafsluiting.

#### Herstel na veiligheidsafsluiting

1. Het `safety_tripped`-veld is zichtbaar in de webinterface (rode badge), MQTT (`sat/safety_tripped`) en REST API.
2. SAT blijft inactief totdat de gebruiker hem expliciet opnieuw inschakelt. Een herstart van de gateway wist de afsluiting ook: SAT begint dan opnieuw, en sluit weer af als de oorzaak er nog is.
3. Herstel via webinterface: SAT-schakelaar uit en opnieuw aan.
4. Herstel via MQTT: publiceer `true` naar `OTGW/set/{UniqueId}/sat/enabled`.

**OpenTherm weg (TASK-1365).** Als SAT 30 s geen antwoord van de ketel heeft gezien, geldt de OpenTherm-verbinding als verloren. Elk ketelantwoord telt, ook een Data-Invalid-antwoord (maintainer, Q33 A). Bij het begin van het verlies stuurt SAT één keer de overdracht, dezelfde als bij uitschakelen: `CS=0`, `CH=1`, `MM=T`. Daarna stuurt SAT niets meer naar de ketel zolang het verlies duurt. SAT blijft ingeschakeld en er wordt geen instelling geschreven. Bij het eerste nieuwe ketelantwoord gaat SAT vanzelf verder en neemt MsgID 1 terug; de PID begint opnieuw bij 0. Stond SAT in PWM, dan blijft het in PWM: de cyclus pauzeert tijdens het verlies en de volgende brandfase wacht op de rest van de uit-tijd. `sat/mode` toont dan `pwm` tijdens het verlies; `ot_link_lost` geeft aan dat SAT niet regelt. De toestand is zichtbaar als `sat/ot_link_lost` via MQTT, als `ot_link_lost` in `GET /api/v2/sat/status` en, vanaf beta.382, als de melding "SAT gepauzeerd: geen OpenTherm-verbinding, de ketel regelt weer normaal" op de SAT-pagina.

**Geen ontsteking en verwarmingsfout (TASK-1882).** Twee meldingen helpen een ketelprobleem te zien; geen van beide verandert wat SAT stuurt. *Geen ontsteking*: SAT vroeg 3 minuten om warmte (een PWM-aanfase, of een setpoint boven de koude grens), de aanvoer bleef onder het setpoint en er kwam geen vlam. *Verwarmingsfout*: SAT stond 15 minuten op zijn maximum (setpoint of PWM-duty) en de kamer steeg minder dan 0,5 °C. Een traag, zwaar huis kan de tweede op een koude ochtend geven zonder dat er iets mis is; de telnetregel `SATEVENT heating_failure=...` geeft de kamertemperatuur aan het begin en einde van elk venster van 15 minuten. Beide staan op de SAT-pagina (waarschuwing), in REST `sat/status` (`no_ignition`, `heating_failure`, met tellers en het begin en einde van het laatste venster), via MQTT en als probleemsensoren in Home Assistant.

**Buitentemperatuur ontbreekt (TASK-1390).** SAT heeft een buitentemperatuur nodig die jonger is dan 1 uur. SAT neemt de eerste geldige van: de externe sensor (MQTT/REST) zolang de laatste waarde jonger is dan 1 uur, de eigen sensor van de ketel (MsgID 27, uit een echt ketelantwoord; vanaf beta.381 ook het eigen antwoord van de PIC aan de thermostaat met de waarde die `OT=` heeft gezet), de weerdienst, en de waarde die bij de laatste herstart is bewaard. Een waarde van `OT=` verloopt niet vanzelf: de gateway onthoudt hem, en hij telt weer als nieuw telkens als hij over de OpenTherm-bus gaat, bijvoorbeeld als de thermostaat naar de buitentemperatuur vraagt. Wis hem met `OT=99` als u stopt met sturen (zie hoofdstuk 4). Is er geen geldige, dan stuurt SAT één keer dezelfde overdracht als bij een verloren OpenTherm-verbinding (`CS=0`, `CH=1`, `MM=T`) en daarna niets meer; zodra er weer een geldige waarde is, gaat SAT vanzelf verder. Was SAT in PWM, dan wordt de PWM bij de overdracht gepauzeerd (de AAN-fase wordt een UIT-fase) en gaat die door na de uit-tijd zodra de waarde terug is; was SAT in continu, dan gaat het weer in continu verder (ADR-338). De toestand is zichtbaar als `sat/outside_temp_missing` via MQTT, als `outside_temp_missing` in `GET /api/v2/sat/status` en als melding op de SAT-pagina (vanaf beta.382: "SAT gepauzeerd: al 1 uur geen buitentemperatuur, je thermostaat regelt de ketel"). Zolang de waarde van de ketel vers is, wordt de weerdienst niet opgehaald; vanaf beta.380 begint het ophalen weer 10 minuten voordat die waarde 1 uur oud wordt, zodat de twee bronnen niet tegelijk verlopen (TASK-2039).

**Aanvoertemperatuur ontbreekt (ADR-333).** SAT heeft ook de aanvoertemperatuur van de ketel nodig (MsgID 25). Antwoordt de ketel daarop met Data-Invalid of Unknown-DataID, of is er 60 s geen geldige waarde binnengekomen, dan stuurt SAT één keer dezelfde overdracht (`CS=0`, `CH=1`, `MM=T`) en daarna niets meer; zodra er weer een verse aanvoertemperatuur is, gaat SAT vanzelf verder. Een opstart waarin de aanvoertemperatuur nog nooit binnenkwam telt pas na 360 s vanaf het opstarten als ontbrekend, zodat SAT's eigen `PM=25`-verzoek op een PIC-bord de kans krijgt; tijdens de overdracht blijft SAT erom vragen. Vraagt de thermostaat zelf nooit om de aanvoertemperatuur, dan verschillen de twee borden. De OTGW32 (gateway-modus) vraagt er zelf om als de thermostaat dat 45 s niet deed: elke 30 s, op de plaats van een vraag die de thermostaat herhaalt. De thermostaat krijgt dan het laatste antwoord van de ketel op die vraag, minder dan 30 s oud. Raakt een antwoord kwijt, dan probeert de gateway het na 10 s opnieuw, zolang SAT nog een bruikbare waarde heeft. Antwoordt de ketel drie keer achter elkaar dat die de aanvoertemperatuur niet kent, dan stopt het vragen (ADR-383, ADR-422). De Original OTGW kan alleen vragen op de plaats van een vraag die de ketel niet ondersteunt; stelt de thermostaat zo'n vraag niet, dan kan SAT daar niet regelen. Is er geen bruikbare vraag, dan meldt de SAT-pagina dat en is `sat/pm25_no_slot` `true`. Een ketelstoring gaat voor: zolang het storingsbit gezet is, is er geen overdracht om de aanvoertemperatuur. Was SAT in PWM, dan wordt de PWM bij de overdracht gepauzeerd en gaat die door na de uit-tijd; was SAT in continu, dan gaat het weer in continu verder (ADR-338). De toestand is zichtbaar als `sat/flow_temp_missing` via MQTT en als `flow_temp_missing` in `GET /api/v2/sat/status`.


**Herstart (TASK-1482).** SAT bewaart de laatste geldige buitentemperatuur bij de PID-toestand. Na een herstart binnen het uur, met een PID-toestand van hoogstens 30 minuten oud, zwijgt SAT de eerste 60 s na het opstarten en neemt het daarna bij zijn eerste regelronde weer over zodra de ketel heeft geantwoord; tot de eerste kamertemperatuur binnenkomt, regelt SAT alleen op de stooklijn; een PIC houdt de laatste setpoint van SAT ongeveer een minuut vast. Anders draagt SAT de ketel één keer over en blijft het stil tot er een ketelantwoord en een geldige buitentemperatuur zijn. Ook of PWM aan stond blijft bewaard: SAT start dan weer in PWM, met een nieuwe cyclus, tenzij de herstart binnen een PWM-pauze viel (zie "Verwarming uit en PWM"): dan start SAT in continu.

De overdracht reset de PID. Die nullen worden ook op flash opgeslagen, behalve als het verlies komt vóór de eerste kamertemperatuur sinds de boot, of voordat de klok via NTP is gezet. Dan blijft de opgeslagen PID-toestand op flash staan, zodat een ketel die vlak na een boot traag antwoordt de warmstart-toestand niet wist (d06005d7d).

**Vorstbeveiliging (TASK-3021, TASK-3772, TASK-3780).** Vraagt niemand de ketel om warmte, dan houdt de gateway zelf het huis vorstvrij. Is de kamer 6 °C of kouder, dan vraagt hij de ketel om warmte met een aanvoersetpoint van 30 °C, tot de kamer 7 °C is. Die twee temperaturen liggen vast; er is geen instelling. Het werkt hetzelfde op de Original OTGW en op de OTGW32. Het werkt met SAT uit, met SAT aan, en ook als SAT de ketel heeft teruggegeven omdat er een temperatuur ontbreekt.

- **Met SAT aan.** SAT gaat voor: zolang SAT om warmte vraagt, stuurt SAT zijn eigen waarden. Is de kamer 6 °C of kouder en vraagt SAT geen warmte, dan stuurt SAT 30 °C naar de ketel tot de kamer 7 °C is. Dat kan gebeuren bij een lage doeltemperatuur, in de zomerstand, of als alle kranen dicht zijn. Bij een ketelstoring blijft de ketel uit, ook als het vriest. SAT leert niet van deze warmte. Na een herstart wacht de beveiliging, net als SAT zelf, 60 seconden vanaf het eerste bericht aan de ketel. Na een veiligheidsstop stuurt SAT niets tot je het weer aanzet; de gateway zorgt dan zelf voor de vorstbeveiliging, net als met SAT uit.
- **Met een thermostaat, en SAT uit.** De thermostaat gaat voor: zolang die om warmte vraagt, doet de vorstbeveiliging niets, en ze stopt meteen als de thermostaat om warmte gaat vragen. Een thermostaat die is aangesloten maar geen warmte vraagt, houdt haar niet tegen.
- **Kamertemperatuur.** Nodig is een meting van hooguit 5 minuten oud, van de Bluetooth-sensor die je hebt gekozen, via MQTT of REST, of van de thermostaat, in deze volgorde; de bron die je als kamerbron hebt gekozen gaat voor. De eerste geldige meting telt, niet de koudste. Het gemiddelde van Home Assistant-ruimten telt niet mee. Een temperatuur die de MQTT-broker na een nieuwe verbinding opnieuw stuurt (een retained bericht) telt ook niet. Een meting van precies 0,0 °C van de thermostaat telt niet, omdat die kan betekenen dat er niets gemeten is; 0,1 en -0,1 tellen wel.
- **Valt de kamertemperatuur weg** terwijl ze verwarmt, dan gaat ze door tot 6 uur na de laatste meting. Een nieuwe meting van 7 °C of meer stopt haar. Zet je die sensor uit in de instellingen, dan stopt ze meteen, tenzij een andere bron nog een geldige temperatuur geeft.
- **Je eigen `CS=`-waarde.** Een waarde van 8 of hoger gaat voor. Een waarde onder 8, of `CS=0`, houdt de vorstbeveiliging niet tegen; als ze stopt, gaat jouw lage waarde terug naar de ketel.

De pagina Home meldt het als de vorstbeveiliging actief is, met de kamertemperatuur en de bron. De SAT-pagina meldt dat ook, en zegt daarnaast wanneer de gateway geen vorstbeveiliging kan bieden omdat er geen bruikbare kamertemperatuur is. In de technische weergave van de SAT-pagina toont de regel "Vorstbeveiliging" de stand. De telnetregels zijn `SAT: frost guard on` en `SAT: frost guard off`; de REST-velden zijn `frost_guard_active`, `frost_guard_state`, `frost_guard_room_temp` en `frost_guard_room_temp_source` in `/api/v2/sat/status`.

---

### 5.7 Simulatiemodus

In simulatiemodus draait de volledige SAT-regellus tegen een **gesimuleerde ketel** in
plaats van een echte, zodat het hele algoritme getest en bekeken kan worden zonder
verwarmingshardware. In simulatiemodus:
- Berekent SAT alle setpoints en PID-waarden normaal.
- Verstuurt SAT **geen** OpenTherm-opdrachten op de bus (bus-tx-isolatie). De uitvoer van
  de regelaar wordt vastgelegd als *command trace* (de laatste zou-verstuurde opdracht is
  zichtbaar) in plaats van naar de PIC/ketel gestuurd.
- Zijn alle MQTT-topics en REST API-waarden beschikbaar met gesimuleerde data.

Anders dan de eerste versie (die alleen de ruimtetemperatuur modelleerde)
modelleert de simulator nu ook de **ketelzijde**, zodat de cyclusclassificatie, de
vlam-toestandsmachine, de 4-uurs-statistieken, de dagelijkse verwarmingscurve-aanbeveling
allemaal onder simulatie draaien:

- **Vlam-toestandsmachine**: de gesimuleerde vlam ontsteekt en dooft op basis van
  aanvoer versus setpoint, met realistische minimale aan/uit-tijden.
- **Modulatie en aanvoer/retour-temperaturen**: modulatie volgt de vraag; de
  aanvoertemperatuur stijgt tijdens branden en de retour volgt met een
  belastingsafhankelijke ΔT.
- **Ruimtetemperatuur**: reageert op de gesimuleerde vlam met instelbare verwarmings- en
  afkoelsnelheden (`fSimHeatRate`, `fSimCoolRate`). De standaardwaarden (0,5 en 0,1 °C/min)
  maken het gesimuleerde huis ongeveer 6 keer sneller dan een echt huis, zodat een testrun kort
  blijft. Thermisch leren werkt op die snelheid niet: elke meting komt uit op 6 × de
  afkoelsnelheid (0,6), boven de grens van 0,3, en het log meldt één keer per run "Sim: thermal
  learning skips samples". Wil je thermisch leren testen, zet dan `satsimcoolrate` op
  0,016 en `satsimheatrate` op 0,08 (een realistisch huis, coëfficiënt rond 0,1) en zet ze
  daarna terug.
- **Dag/nacht-buitentemperatuur**: een etmaalcurve voedt de weersafhankelijke
  verwarmingscurve (of de echte weerfeed wanneer geldig).
- **Scenario-injectie**: korte testscenario's (bijv. sensorruis, een warmwatertapping)
  kunnen worden geïnjecteerd om specifieke codepaden te beproeven.

**Veiligheid bij ketelafwezigheid:** simulatie vereist dat geen echte ketel op de bus
antwoordt. Wordt er tijdens simulatie tóch een echte ketel gedetecteerd, dan wordt
simulatie **automatisch uitgeschakeld**, zodat SAT nooit regelt tegen gesimuleerde
toestand terwijl een echte ketel meeluistert.

Simulatie aanzetten wordt ook geweigerd zolang een echte ketel antwoordt (REST antwoordt `409` met `simulation unavailable: boiler hardware detected`). In Home Assistant staat de simulatieschakelaar op niet beschikbaar zolang een echte ketel antwoordt en simulatie uit staat, zodat hij niet per ongeluk omgezet wordt; hij is weer beschikbaar als er geen ketel antwoordt, en altijd zolang simulatie aan staat, zodat je hem kunt uitzetten (MQTT `sat/simulation_available`, ADR-255; de schakelaar in de webinterface volgt dezelfde regel).

Sinds v2.0.0-beta.574 (TASK-3284) heeft de webinterface één simulatieschakelaar, in de groep Simulation van de tab **SAT-instellingen**, naast Heat rate en Cool rate. De technische weergave houdt de gesimuleerde waarden (kamer, aanvoer, retour, vlam, modulatie, fallbackstatus) in de kaart Simulation & diagnostics en verwijst met **Wijzigen in SAT-instellingen** naar die schakelaar in plaats van er zelf een te hebben. Het is dezelfde instelling (`satsimulation`), dus voor REST, MQTT en Home Assistant verandert er niets.

De simulatiemodus is nuttig voor:
- Testen van Home Assistant-automatiseringen
- Controleren of de verwarmingscurve logische waarden geeft
- Valideren van de cyclus-/vlamlogica
- Demonstraties zonder actieve verwarmingsinstallatie

Het volledige contract staat in [ADR-117](../../adr/ADR-117-sat-simulation-contract.md).

Activeren via instellingen (`satsimulation = true`) of REST API:
```bash
curl -X POST -d '{"name":"satsimulation","value":"true"}' \
  http://otgw2.local/api/v2/settings
```

---

### 5.8 Weerintegratie (Open-Meteo)

SAT kan weerdata en een 24-uurs uurtemperatuurverwachting ophalen via de Open-Meteo API. Dit is een gratis API zonder API-sleutel.

Op ESP32 vraagt de firmware de volledige Open-Meteo current-conditions set op: temperatuur, gevoelstemperatuur, luchtvochtigheid, windsnelheid / -richting / -vlagen, bewolking, zeespiegeldruk, neerslag / regen / sneeuwval, zonne-elevatie, WMO weather code, en de `is_day`-vlag. De uurarrays bevatten temperatuur, dauwpunt, bewolking en neerslagkans.

Weerdata levert:
- Buitentemperatuur voor de verwarmingscurve (als terugval of primaire bron).
- Luchtvochtigheiddata, alleen ter weergave (ze regelt niets).
- Zonne-elevatiedata voor solar gain gating.
- Voorspellingsdata voor proactieve setpoint-planning.

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satweatherenable` | `false` | bool | Weerdata ophalen inschakelen |
| `locationlat` | `0.0` | -90 tot 90 | Breedtegraad van uw woning. Een algemene gateway-instelling (TASK-3341); instellen onder Instellingen > Systeem > Locatie, in de locatiedialoog of via MQTT. De oude naam `satweatherlat` werkt nog als alias |
| `locationlon` | `0.0` | -180 tot 180 | Lengtegraad van uw woning (oude alias `satweatherlon`) |
| `satweatherinterval` | `900` | 900-3600 s | Poll-interval (standaard 15 min, minimum 15 min: een lagere waarde wordt naar 900 gezet, `settingStuff.ino:1327-1331`) |

De locatie kan ook via MQTT worden gezet: `sat/weather_lat` en `sat/weather_lon` (payload is één getal, bijvoorbeeld `52.3702`; een waarde buiten -90..90 of -180..180, of tekst, wordt genegeerd). Het apparaat publiceert de huidige waarden terug als retained `sat/weather_lat` en `sat/weather_lon` met 4 decimalen. Omdat ze retained zijn, blijven uw coördinaten op de MQTT-broker staan en bereiken ze elke client die daarop leest: gebruik een positie in het stadscentrum, of laat de locatie op 0 bij een gedeelde broker (TASK-3016). Het instellingenbestand bewaart de plaats met 4 decimalen (ongeveer 11 m): een plaats die met meer decimalen wordt opgegeven, wordt geaccepteerd en op 4 decimalen afgerond opgeslagen.

**De locatie is een algemene instelling, geen SAT-instelling (TASK-3341, TASK-3346).** De plaats wordt opgeslagen als `locationlat` en `locationlon`. Ze is dus niet vergrendeld als SAT uit staat en wordt gebruikt door het ophalen van het weer, de zonnestandberekening en, als u dat inschakelt, het apparaatrecord van remote telemetry. De oude namen blijven werken, zodat niets van u breekt: `settings.ini` bevat naast de nieuwe sleutels nog steeds `SATweatherlat` en `SATweatherlon` (een downgrade behoudt de plaats), en als een bestand beide heeft wint de nieuwe sleutel; een REST-schrijfactie accepteert `satweatherlat` en `satweatherlon` als alias en een REST-leesactie geeft ze nog terug, alleen-lezen; de MQTT-topics `sat/weather_lat` en `sat/weather_lon` veranderen niet. Een wijziging werkt direct: de zonnestandberekening gebruikt haar meteen en een nieuwe weer-fetch voor de nieuwe plaats start binnen 60 seconden; een wijziging naar 0,0 start geen fetch.

**Geen locatie gebruiken (`ui_locationoptout`).** De locatiedialoog heeft de optie "Geen locatie gebruiken", alleen aangeboden zolang remote telemetry uit staat. Kiest u die, dan wordt de locatie op 0,0 gezet en zolang de optie aan staat wordt er geen plaats geschreven (de dialoog zet haar eerst uit en slaat dan de plaats op). Remote telemetry inschakelen vraagt eerst om een locatie, vóór de toestemmingsdialoog; annuleert u de locatiedialoog op die weg, dan betekent dat "nu niet": telemetry blijft uit en het telt niet als het definitieve Nee van de toestemmingsdialoog. Dit wordt alleen in de webinterface afgedwongen: een REST-client of een met de hand bewerkte `settings.ini` kan de opt-out nog steeds combineren met remote telemetry aan. Een unit die al remote telemetry draait zonder locatie krijgt de locatiedialoog bij het volgende bezoek aan de webinterface. Zolang de locatie 0,0 is en u de optie niet koos, opent de web UI de locatiedialoog een keer per paginabezoek (niet voordat de wizard voor de eerste keer is doorlopen).

**Upgrade van een unit waarop de opt-out stond terwijl er een plaats was opgeslagen:** de opt-out maakt de opgeslagen plaats leeg bij de eerste start die haar leest (uit de code gelezen, niet gezien op een echte unit).

**Wat wordt waarheen verstuurd.** Vier stromen raken de locatie. Ze staan los van elkaar; geen enkele zet een andere aan.

| Stroom | Van, naar | Wanneer | Wat erin zit |
|---|---|---|---|
| Weeropvraag | De gateway naar `api.open-meteo.com`, gewoon HTTP, dus niet versleuteld (`SATweather.ino:94-110`) | Alleen als `satweatherenable` aan staat. Eerste opvraag ongeveer 5 minuten na het opstarten, daarna elke `satweatherinterval` seconden (standaard 900, dus 96 per dag per gateway) | Uw opgeslagen breedte- en lengtegraad met 4 decimalen, precies zoals opgeslagen (`SATweather.ino:392`), plus de lijst weervelden die wordt opgevraagd. Dit wordt **niet** op 0,1 graad afgerond. Open-Meteo ziet ook uw openbare IP-adres, zoals elke webserver |
| Plaats zoeken | Uw browser (niet de gateway) naar de geocoding- en IP-locatiediensten uit ADR-318 | In de webinterface sinds v2.0.0-beta.558 (TASK-3227): een locatiedialoog. Die zoekt een ruwe plaats op uit uw openbare internetadres (GeoJS), zoekt een plaats of postcode (Open-Meteo geocoding) of neemt coördinaten die u typt. De tab **Mijn apparaatlocatie** vraagt de eigen geolocatie van uw browser. Coördinaten worden opgeslagen met 2 decimalen, ongeveer 1 km (`v2.js` `locFmt`, `satDetectLocation`) | Wat u in het zoekvak typt en het adres van de webpagina. De gateway stuurt hiervoor niets; alleen de coördinaten die u kiest worden op de gateway opgeslagen |
| Telemetrie op afstand | De gateway naar de telemetrieserver van de firmwaremaker, HTTPS | Alleen als u Ja antwoordde in de toestemmingsdialoog | De locatie alleen afgerond op 0,1 graad, ongeveer 11 km (`localRecording.h:75-84`). De weermetingen daarin bevatten geen coördinaten. Zie de [gids telemetrie op afstand](../../guides/remote-telemetry.md) |
| Registratie van de gateway (vanaf v2.0.0-beta.895) | Uw browser (niet de gateway) naar de server van de firmwaremaker, HTTPS | Nadat u de setup-wizard afrondt of op de registratiekaart op **OK** drukt, en één keer na elke firmware-update, tenzij u het hebt uitgezet. Zolang remote telemetry aan staat: altijd, zodra u de pagina opent | De locatie alleen afgerond op 0,1 graad, ongeveer 11 km, of leeg als er geen is ingesteld. Zie "Registratie van de gateway" in hoofdstuk 3 |

Publiceert u de locatie via MQTT (`sat/weather_lat`, `sat/weather_lon`), dan publiceert de gateway de opgeslagen waarden ook terug naar uw eigen broker met 4 decimalen, retained (zie hierboven).

De knop **Locatie wijzigen** op de weerkaart in de Control-weergave opent de locatiedialoog, ook via gewoon `http://<device-ip>`. Browsers staan geolocatie alleen toe via HTTPS of op localhost; de dialoogtab **Mijn apparaatlocatie** verschijnt dus alleen daar, bijvoorbeeld achter een HTTPS-ingress van Home Assistant. Is geolocatie niet bruikbaar en publiceert Home Assistant geen zonnestand, dan toont de weerkaart deze hint: "Stel je locatie in onder Instellingen › Locatie, of laat Home Assistant sat/sun_elevation publiceren." De woorden "Instellingen › Locatie" zijn een link: die opent Instellingen > Systeem en zet de focus op de kaart Locatie. Zolang Home Assistant een verse `sat/sun_elevation` publiceert, zijn de knop en de hint verborgen, behalve als het ophalen van het weer aan staat zonder locatie. Een gepubliceerde `sat/sun_elevation` vervangt alleen de zonnestand voor solar gain (paragraaf 5.9); voor het ophalen van het weer is nog steeds een locatie nodig. Weerdata wordt opgehaald via plain HTTP (geen HTTPS). De eerste fetch wordt 5 minuten na opstart vertraagd zodat DHCP, NTP en MQTT eerst tot rust kunnen komen. De streaming JSON-parser is allocatie-vrij (geen malloc in de SAT-loop). Voor debugging accepteert de telnet-console `w` om direct een fetch + dump te forceren (TASK-513).

De locatie heeft een eigen kaart **Locatie** onder **Instellingen > Systeem** (TASK-3346): ze toont de plaats met 2 decimalen, of "Niet ingesteld" of "Niet in gebruik", met een knop **Locatie instellen** of **Wijzigen** die de locatiedialoog opent. De kaart valt buiten de SAT-vergrendeling en werkt dus ook als SAT uit staat. De kaart **Weer** op de tab **SAT-instellingen** houdt de weerschakelaars (weercompensatie aan, vernieuwinterval) en krijgt één verwijsrij "Locatie" met een knop **Instellingen** die de kaart Locatie opent; die rij is geen instelling. De links in de Technische hint en op de weerkaart luiden "Instellingen › Locatie". Vóór TASK-3346 (vanaf beta.574, TASK-3284) was de locatie een groep **Locatie en weer** op de tab SAT-instellingen. De losse velden breedtegraad en lengtegraad staan niet op de pagina; de instellingen blijven in REST en MQTT. De locatiedialoog heeft drie tabs: zoeken, coördinaten typen en **Mijn apparaatlocatie** (de geolocatie van de browser, alleen via HTTPS of localhost, zoals hierboven). De knop **Locatie wijzigen** op de weerkaart in de Control-weergave opent dezelfde dialoog.

---

### 5.9 Solar Gain Compensatie

Solar gain compensatie detecteert wanneer zonlicht door de ramen de kamer verwarmt en verlaagt het aanvoertemperatuur-setpoint om oververhitting te voorkomen.

**Hoe het werkt:**
1. SAT volgt de stijgsnelheid van de binnentemperatuur met een EMA (exponentieel voortschrijdend gemiddelde).
2. Wanneer de stijgsnelheid het ingestelde minimum overschrijdt en de ketel weinig doet, wordt een solar gain conditie gedetecteerd. De ketel doet weinig als de vlam uit is, of als hij brandt en een modulatie van 20% of lager meldt. Een ketel die zijn modulatie nooit meldt, telt alleen mee zolang de vlam uit is.
3. Als er een zonne-elevatie bekend is, controleert SAT ook of de zon boven de minimale elevatie staat. De bron: `sat/sun_elevation` via MQTT (bijvoorbeeld van de sun-entiteit van Home Assistant), die voorgaat zolang de waarde jonger is dan 1 uur; anders berekent de firmware hem uit de breedte- en lengtegraad van de weerinstellingen en de NTP-tijd. De SAT-weerkaart in de web UI noemt de bron die gebruikt wordt en vraagt geen locatie zolang een gepushte waarde vers is (TASK-2015).
4. De conditie moet 10 minuten aanhouden voordat activering plaatsvindt (om valse triggers te voorkomen).
5. Na activering wordt het setpoint verlaagd met `fSolarSetpointOffset` (standaard 2 C).
6. Wanneer de stijgsnelheid 10 minuten onder de drempel blijft, wordt solar gain gewist.
7. Optioneel wordt de PID integral term bevroren tijdens solar gain om integral windup te voorkomen.

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satsolargain` | `false` | bool | Solar gain compensatie inschakelen |
| `satsolarminrise` | `0.5` | 0.1-5.0 C/uur | Minimale stijgsnelheid om te activeren |
| `satsolaroffset` | `2.0` | 0.5-5.0 C | Setpoint-verlaging tijdens solar gain |
| `satsolarminelevation` | `12.0` | 0-90 graden | Minimale zonne-elevatie voor activering |
| `satsolarfreezeintegral` | `true` | bool | PID integral bevriezen tijdens solar gain |

---

### 5.10 Cyclusbewaking

SAT volgt vlam aan/uit-overgangen en classificeert elke voltooide verwarmingscyclus. Dit stuurt automatische PWM/continu-moduswisseling aan en levert diagnostische data.

**Verzamelde metrics per cyclus:**
- Duur (seconden)
- Maximale aanvoertemperatuur
- Overshoot-tijd (seconden boven setpoint + marge)
- Aanvoer-setpoint-fout
- Aanvoer-retour temperatuurverschil (gemiddeld)

**Cyclusclassificatie:**
- NORMAL: gezonde cyclus met passende duur en geen langdurige overshoot.
- SHORT_CYCLING: cyclus korter dan 60 seconden (ketel kan niet laag genoeg moduleren).
- OVERSHOOT: aanvoertemperatuur overschreed setpoint + de PWM-schakelmarge (`satpwmswitchmargin`) langer dan 60 seconden.
- UNDERHEAT: aanvoertemperatuur bleef meer dan 2 C onder het setpoint langer dan 180 seconden.

Sinds alpha.31 gebruikt de classificatie **tail-window percentielen** (de laatste 180 s) in plaats van de full-cycle P90/P10. Een cyclus die begon met overshoot maar zichzelf corrigeerde, wordt niet meer als OVERSHOOT bestempeld op basis van zijn vroege piek; de full-cycle P90 wordt voor diagnostiek wel naast de tail-waarde gelogd.

**Rolling statistieken:**
- Cycli per uur teller (rollend 60-minuten venster, max 6).
- 4-uur rollend venster met per-cyclus records.
- EMA-afgevlakte fracties: duty ratio, overshoot-fractie, underheat-fractie, lange-cyclus-fractie.

**Heating Curve Recommendation (HCR):**
SAT verzamelt intra-day foutmonsters (het verschil tussen de ruimtetemperatuur en het doel) en berekent een dagelijkse mediaan. Met een rollend venster van maximaal 30 dagelijkse medianen (opgeslagen op LittleFS in `/sat/sat_hcr.json`) publiceert SAT een aanbeveling:

| Conditie | Aanbeveling |
|---|---|
| Dagelijkse mediaan fout > +0,5 C gedurende 3+ opeenvolgende dagen | DECREASE (kamer consequent te warm) |
| Dagelijkse mediaan fout < -0,5 C gedurende 3+ opeenvolgende dagen | INCREASE (kamer consequent te koud) |
| Anders | HOLD (curve is goed afgestemd) |

De aanbeveling wordt gepubliceerd via MQTT als `sat/curve_recommendation` en getoond in de webinterface. De data overleeft herstarts.

**Zelfafstemming van de verwarmingscurve (TASK-1525, TASK-1889).** Met `satcurveselftune` aan (standaard) kan SAT de coëfficiënt van de verwarmingscurve zelf wijzigen. SAT kijkt hoeveel de PID bovenop de verwarmingscurve moet bijleggen (de PID-uitvoer min de curvewaarde, begrensd op het setpointplafond dat SAT stuurt). Na elk meetellend uur volgt een besluit, op een lopend venster van de laatste 12 meetellende uren (ADR-260, Proposed). Een uur telt mee als minstens 90 % van de verwachte regeltikken schoon is. Tikken met warm water, een zonnehoogte van 12 graden of meer of een onbekende zonnehoogte, een verloren kamertemperatuur of een actieve melding geen ontsteking of verwarmingsfout blijven buiten beschouwing, evenals PWM-tikken bij een warmtepomp of hybride; buiten PWM bij een gasketel vallen ook tikken af met de vlam uit terwijl CH aan staat, of met een modulatie op of onder het ketelminimum; die laatste uitsluiting geldt niet zolang de kamer meer dan 0,1 C onder het doel zit (TASK-3106), dus uren op heel laag vermogen tellen dan wel mee. De afstemming is gesplitst in een opwarmfase (kamer meer dan 0,1 C van het doel) en een drijvende fase (binnen 0,1 C). De coëfficiënt verandert met 0,05 alleen als beide fasen een gemiddelde boven +1,0 C (verhogen) of onder -1,0 C (verlagen) hebben in dezelfde richting; een fase zonder data heeft geen veto, en een drijvende fase met minder dan 1 uur data in het venster stemt niet mee, zodat de opwarmfase alleen beslist. Na een stap wordt het venster leeggemaakt, dus twee stappen liggen minstens 12 meetellende uren uit elkaar. Een handmatige wijziging van de coëfficiënt maakt het venster ook leeg. De afstemming wijzigt alleen `satcoefficient`, nooit de PID-termen. In thermo-nova is de coëfficiënt een vaste configuratie-optie (`custom_components/sat/const.py:97`, `entry_data.py:213`); de zelfafstemming is een toevoeging van de firmware.

---

### 5.11 Drukbewaking

SAT bewaakt de CV-waterdruk van de ketel (OT MsgID 18) en genereert alarmen wanneer de druk buiten het ingestelde bereik valt.

**Kenmerken:**
- EMA-afgevlakte druklezing om ruis te filteren.
- Lineaire regressie voor detectie van drukvaldebiet (bar/uur).
- 120 seconden bevestigingsvenster voordat het alarm actief wordt (voorkomt valse triggers door korte transienten).

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satminpressure` | `0.8` | 0-5 bar | Drempel voor lage-drukalarm |
| `satmaxpressure` | `2.5` | 0-5 bar | Drempel voor hoge-drukalarm |
| `satmaxpressuredrop` | `0.3` | 0-2 bar/uur | Maximale drukdalingssnelheid |

**MQTT-topics:**
- `sat/ch_pressure`: actuele ruwe OT MsgID 18 lezing (bar).
- `sat/ch_pressure_status`: `ok`, `low`, of `high`.

---

### 5.12 Zomeronderdrukking (Summer Simmer)

Indien ingeschakeld, schakelt SAT automatisch de verwarming uit wanneer de buitentemperatuur gedurende een instelbaar aantal uren boven een drempel blijft. Dit voorkomt dat de ketel onnodig draait bij warm weer.

**Hoe het werkt:**
1. SAT controleert de buitentemperatuur elke 5 minuten.
2. Wanneer de buitentemperatuur op of boven de drempel blijft, worden uren opgeteld.
3. Wanneer het opgetelde aantal uren het minimum bereikt, activeert de zomermodus en wordt verwarming onderdrukt.
4. De zomermodus deactiveert wanneer de buitentemperatuur onder `drempel - 2 C` daalt en de opgetelde uren weer tot nul aflopen.

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satsummersimmer` | `false` | bool | Automatische zomeruitschakeling inschakelen |
| `satsummerthreshold` | `18.0` | 5-35 C | Buitentemperatuur drempel |
| `satsummerminhours` | `6` | 1-48 uur | Aaneengesloten uren boven drempel om te activeren |

**Thermisch comfort verwijderd:** SAT regelt op de gemeten kamertemperatuur, in elk pad. Luchtvochtigheid verandert geen enkele regelwaarde (TASK-3180, zie sectie 5.16).

---

### 5.13 Gemiddelde kamersensoren

SAT ondersteunt tot 4 kamersensoren met configureerbare gewichten. De effectieve ruimtetemperatuur die door de PID-controller wordt gebruikt, is het gewogen gemiddelde van alle geldige, niet-verlopen sensortemperaturen. In de webinterface heet dit de groep **Gemiddelde kamersensoren** (Sensor 1 tot 4 met hun gewichten); het aantal zones en de time-out van de zonesensor staan in de aparte groep **Zones** (paragraaf 5.14). Sleutels, MQTT en REST zijn niet veranderd (TASK-3014). Of dit gemiddelde de ruimtetemperatuur is die SAT gebruikt, hangt af van `satroomsource` (paragraaf 5.4).

Area-waarden kunnen uit drie onafhankelijke bronnen komen:

1. **MQTT-push** naar `sat/area/<0..3>`.
2. **DS18B20 sensor-toewijzing** (TASK-587). Een Dallas-sensoradres (16 hex-tekens) kan in de Settings-UI aan een area worden gekoppeld; `pollSensors()` routeert de meting van die sensor dan automatisch naar `satSetAreaTemp()`. REST-endpoints: `GET /api/v2/sat/sensor-areas`, `PATCH /api/v2/sat/sensor-areas`. Opgeslagen als `settings.sat.sSensorArea[0..3]`.
3. **REST API** `POST /api/v2/sat/area/<n>`.

Voorbeeld MQTT-push:
```bash
mosquitto_pub -h your-broker -t "OTGW/set/otgw-AABBCCDDEEFF/sat/area/0" -m "21.5"
mosquitto_pub -h your-broker -t "OTGW/set/otgw-AABBCCDDEEFF/sat/area/1" -m "20.8"
```

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satmultiarea` | `false` | bool | Meerdere kamersensoren middelen (gewogen gemiddelde) |
| `satmultiareacount` | `0` | 0-4 | Aantal geconfigureerde zones |
| `satareaweight0..3` | `1.0` | 0-10 | Gewicht per zone |

Elke area-waarde vervalt na 5 minuten zonder update. Verlopen zones worden uitgesloten van het gewogen gemiddelde. Als alle zones verlopen zijn, valt SAT terug op de primaire ruimtetemperatuurbron.

---

### 5.14 Multi-zone PID-regeling

Voor woningen met meerdere onafhankelijk geregelde verwarmingszones (bijv. aparte radiatorcircuits of zoneafsluiters) ondersteunt SAT tot 4 PID-zones. Elke zone voert zijn eigen PID-berekening uit. SAT combineert de zones met de PID van de hoofdruimte tot een enkel ketel-setpoint, volgens dezelfde methode als de thermo-nova-referentie-implementatie:

- **Welke zones tellen mee**: een zone telt mee als er recente, geldige temperatuur- en doelwaarden zijn (niet uit, niet verlopen, binnen bereik) en de eigen PID-uitvoer boven het koude setpoint ligt (28,2 C bij radiatoren, 21,0 C bij vloerverwarming). Een zone zonder gegevens telt niet mee.
- **Vraag van de zones**: uit de meetellende zones neemt SAT de PID-uitvoer op het 75e percentiel, nooit hoger dan de hoogste zone-uitvoer. Bij maximaal 4 zones is dat de hoogste uitvoer, dus de zones vragen wat de meest veeleisende zone nodig heeft. De zones mogen hooguit 5,0 C boven die P75-uitvoer vragen (een vaste waarde, zoals in thermo-nova); bij 4 zones of minder heeft dat geen merkbaar effect en er is geen instelling voor.
- **Hoofdruimte**: het ketel-setpoint is de hoogste van de eigen PID-uitvoer van de hoofdruimte en de vraag van de zones. De zones kunnen de vraag van de hoofdruimte alleen verhogen, nooit verlagen.
- **Overshoot-cap**: als een meetellende zone meer dan 0,3 C boven zijn doel zit, wordt het setpoint begrensd op het koude setpoint plus 10 C, min 4 C per graad dat de zone te warm is. De cap komt nooit onder het koude setpoint en de laagste cap van alle zones geldt. De cap kan het setpoint onder de vraag van de hoofdruimte brengen. Voorbeeld bij radiatoren: een zone die 1 C te warm is, begrenst het setpoint op 34,2 C; een zone die 4 C te warm is, begrenst het op 28,2 C, het koude setpoint (op of onder die waarde zet SAT de centrale verwarming uit).
- **ECO-verwarmingsmodus**: in ECO worden de zones genegeerd en telt alleen de PID van de hoofdruimte.
- Elke zone-PID gebruikt een symmetrische integral-clamp `[-curveValue, +curveValue]` zodat een zone die net boven zijn doel zit zijn aandeel van het setpoint onder de verwarmingscurve kan trekken. Buiten zijn deadband van 0,1 C halveert een zone-PID zijn integraal één keer en houdt hem daarna vast, net als de hoofd-PID (zie PID-afstemming).

Zones ontvangen hun temperatuur en doel via MQTT. Elke zone, ook zone 1, is een extra kamer naast de hoofdkamer, met een eigen doel en temperatuurinvoer.

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satzonecount` | `0` | 0-4 | Aantal extra ruimtes naast de hoofdruimte (0 = geen) |
| `satzonetimeout` | `300` | 30-3600 s | Seconden zonder update voordat een zone inactief wordt |

`satzonecount` telt de extra ruimtes naast de hoofdruimte: 0 (standaard) betekent geen extra ruimtes, 1 tot 4 voegen er zoveel toe. SAT gebruikt een extra ruimte alleen als er ruimte- en doelwaarden voor worden gepusht. Een ruimte zonder gegevens telt niet mee, dus een opstelling zonder zonegegevens gedraagt zich zoals voorheen. De MQTT-diagnosewaarden per zone (`sat/zone/<n>/...`) worden gepubliceerd vanaf een extra ruimte, en alleen voor een ruimte die gegevens heeft ontvangen. De retained status `sat/zone_count` geeft de instelling weer en `GET /api/v2/sat/status` toont de ruimtes in een `zones`-array. Een installatie die zijn instellingen opsloeg voordat deze sleutel bestond, houdt 1.

---

### 5.15 BLE-temperatuursensor (alleen ESP32)

Op de LOLIN S3 Mini scant SAT BLE-temperatuursensoren en kan er een als ruimtetemperatuurinvoer gebruiken. BLE-sensoren staan in de webinterface onder hun eigen categorie **Sensors** (niet meer verstopt onder SAT), naast de 1-Wire- en GPIO-sensoren. BLE is standaard toegestaan (onder voorbehoud van de PSRAM-poort hieronder). Druk op **Rescan** om uw sensoren te vinden; hebt u er een gekozen, dan start de scanner bij elke herstart en scant hij passief op de achtergrond. De BLE-stack is **NimBLE-Arduino** (ADR-092), die in 2.0.0 Bluedroid heeft vervangen en zo'n 400 KB flash bespaart. Ondersteunde advertising-formaten:

- **ATC/pvvx custom firmware** (Xiaomi LYWSD03MMC met custom firmware): service data UUID 0x181A. Rapporteert temperatuur, luchtvochtigheid en batterijniveau.
- **BTHome v2**: service data UUID 0xFCD2. Standaard BTHome-protocol voor temperatuur- en luchtvochtigheidssensoren. Versleutelde advertisements worden geweigerd.
- **Xiaomi MiBeacon** (standaard Mijia-sensoren zoals MJ_HT_V1 en de onversleutelde LYWSD03MMC): service data UUID 0xFE95. Plaintext-frames worden direct gedecodeerd. **Versleutelde MiBeacon v4/v5**-frames worden ook ondersteund: geef een bindkey per sensor op en SAT ontsleutelt ze ter plaatse met AES-128-CCM. Bindkeys worden per sensor in het roster ingevoerd (een trusted-LAN-functie). Ze zijn write-only: de UI toont alleen of er een sleutel is ingesteld, nooit de sleutel zelf.

Een sensor moet minstens elke 5 minuten een temperatuur sturen. Na 5 minuten zonder temperatuur heeft de sensor er voor de gateway geen meer, en gebruikt SAT de volgende bron. Berichten met alleen luchtvochtigheid of batterijniveau tellen niet mee. Zendt uw sensor minder vaak en is het interval instelbaar, kies dan een korter interval. Voor de luchtvochtigheid geldt dezelfde grens: zonder recente waarde toont de gateway er geen.

Zolang de scanner draait, scant de radio sinds 2.0.0 **continu** (TASK-494). Elk geldig advertisement wordt opgenomen in een persistent 8-slot roster, ongeacht of het geselecteerd is. De parameter `satbleinterval` regelt nu de publish/state-update-cadans en niet langer de radio-scan zelf.

#### PSRAM-bewuste standaard

Er wordt een enkele gecombineerde firmware-image geleverd voor alle ESP32-boards; `psramFound()` bepaalt bij runtime of BLE daadwerkelijk scant:

- **Boards MET PSRAM** (de LOLIN S3 Mini): BLE staat standaard aan. De scanner start bij het opstarten als u een sensor hebt gekozen, en anders wanneer u op **Rescan** drukt.
- **Boards ZONDER PSRAM**: BLE kan niet worden ingeschakeld (TASK-2025, ADR-257). Zonder PSRAM gebruikt de scanner het geheugen op dat de gateway nodig heeft: op een testunit was de heap binnen ongeveer 2 minuten op en reageerde de gateway niet meer. De schakelaar **BLE-sensoren inschakelen** blijft zichtbaar maar is uitgeschakeld en grijs, met de reden als tooltip, en de BLE-kaart meldt het. Een REST- of MQTT-verzoek om BLE aan te zetten wordt geweigerd (REST antwoordt `409` met `BLE needs PSRAM: not available on this board`), en een opgeslagen `aan`, bijvoorbeeld uit instellingen van een oudere firmware, wordt bij het opstarten uitgezet en als uit opgeslagen.

Kort gezegd: BLE is actief wanneer het is ingeschakeld, het board PSRAM heeft, en er een sensor is gekozen of u sinds de laatste herstart op **Rescan** hebt gedrukt. Firmware van vóór 2.0.0-beta.375 liet u een risicowaarschuwing accepteren om BLE zonder PSRAM te draaien; loopt zo'n gateway vast of wordt hij onbereikbaar, dan staat in paragraaf 7.12a hoe u hem herstelt.

#### Zelfontdekkende sensor-roster (TASK-508)

Open de categorie **Sensors** in de webinterface om het ontdekte roster te zien, een lijst van 8 slots. Elke regel toont de laatste temperatuur, RSSI en leeftijd. Geef sensoren herkenbare namen ("Woonkamer", "Slaapkamer") en hernoem ze op elk moment; de actieve sensor wordt vanuit het roster vastgepind. SAT kiest er nooit zelf een: BLE stuurt SAT alleen vanaf de vastgepinde sensor (TASK-3011; de eerdere auto-select is verwijderd). Labels worden via de retained discovery-configs doorgegeven aan Home Assistant (per-MAC entiteiten worden automatisch aangemaakt). "Forget" leegt een slot en wist de bijbehorende HA-discovery-topics met zero-byte retained payloads.

De Sensors-kaart biedt drie bedieningselementen:

- **Rescan**: zoekt sensoren. Hebt u nog geen sensor gekozen, dan start dit de scanner, die daarna draait tot de volgende herstart. De BLE-scanner gebruikt ongeveer 48 kB geheugen; na een herstart draait hij daarom alleen als u een sensor hebt gekozen: een vastgepinde sensor, een sensor in een SAT-ruimte, of een sensor met een naam of sleutel. De zoekactie heeft 72 kB vrij geheugen nodig. Is er minder, dan probeert de gateway het elke minuut opnieuw en meldt dat in de debuglog.
- **Clear roster**: wist alle acht slots (een twee-druk-bevestiging voorkomt ongelukken).
- **Naam-prefix filter**: typ een hoofdletterongevoelige prefix om het roster te beperken op de geadverteerde BLE-naam van de sensor. Standaard filtert dit alleen de weergave. Zet de toggle **restrict roster** aan om het te promoveren tot een ingest-poort: sensoren waarvan de bekende naam niet met de prefix overeenkomt, worden dan volledig uit het roster gehouden. Sensoren met een lege of onbekende naam worden altijd toegelaten.

**Vertrouwen.** BLE-advertisements zijn niet-geauthenticeerde uitzendingen: elke sensor binnen radiobereik die een ondersteund formaat stuurt, komt in het roster terecht, ook die van de buren. SAT gebruikt alleen de vastgepinde sensor. Zonder vastgepinde sensor worden BLE-metingen getoond en gepubliceerd, maar negeert SAT ze. Na een upgrade vanaf oudere firmware blijft een opgeslagen sensor vastgepind; de SAT-pagina vraagt dan één keer om hem te **bevestigen** of te **wijzigen**, en het SAT-log noemt hem één keer per start. Kies in een gebouw met veel BLE-apparaten uw sensor met de hand, of stel een naam-prefix filter in met **restrict roster** aan. De firmware maakt nooit verbinding met een sensor en schrijft er nooit naar.

REST-endpoints voor het roster:

- `GET /api/v2/sat/ble/discovery` -  JSON-dump van alle roster-slots
- `POST /api/v2/sat/ble/select` `{"mac":"AA:BB:.."}` -  MAC promoveren tot actieve sensor
- `POST /api/v2/sat/ble/label`  `{"mac":"AA:BB:..","label":"Woonkamer"}` -  slot hernoemen
- `POST /api/v2/sat/ble/bindkey` `{"mac":"AA:BB:..","key":"<32 hex>"}` -  bindkey voor versleutelde MiBeacon van een slot instellen (of wissen met een lege sleutel). Write-only.
- `POST /api/v2/sat/ble/rescan` -  sensoren zoeken (start de scanner als die niet draait)
- `POST /api/v2/sat/ble/forget` `{"mac":"AA:BB:.."}` -  slot wissen en HA opruimen

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satbleenable` | `true` | bool | BLE-sensor scanning inschakelen (passief, continu). De scanner start zodra er een sensor is gekozen of na **Rescan**. No-op op boards zonder BLE-radio. Op een board zonder PSRAM altijd false: aanzetten wordt geweigerd (REST `409`) en een opgeslagen true wordt bij het opstarten gewist (TASK-2025) |
| `satbleriskack` | `false` | bool | Blijft bestaan voor instellingenbestanden van oudere firmware; opent BLE niet meer op een board zonder PSRAM (TASK-2025, ADR-257) |
| `satblemac` | `""` | MAC-adres | Vastgepinde sensor-MAC (via roster select gezet). Leeg = geen BLE-ruimtebron: SAT gebruikt BLE niet |
| `satblefailover` | `false` | bool | Wordt de vastgepinde sensor verlopen, gebruik dan de eerste verse BLE-sensor die u aan een area hebt toegewezen (nooit een sensor die alleen in de buurt uitzendt). Standaard uit. SAT keert terug naar de vastgepinde sensor als die weer vers is (TASK-3011) |
| `satbleinterval` | `30` | 10-300 s | Publish/state-update-cadans (NIET scaninterval; de scan is continu) |
| `satblenameprefix` | `""` | tot 23 tekens | Naam-prefix filter (hoofdletterongevoelig; leeg = uit) |
| `satblenamefilteringest` | `false` | bool | false = alleen de weergave filteren; true = ook roster-ingest beperken (restrict roster) |

#### MQTT-topicstructuur

Per-sensor-state wordt gepubliceerd onder de subtree `sat/ble/<mac>/...` (compacte MAC, zonder dubbele punten):

| Topic-suffix | Payload |
|---|---|
| `sat/ble/<mac>/temp` | Temperatuur (C) |
| `sat/ble/<mac>/rh` | Relatieve luchtvochtigheid (%) |
| `sat/ble/<mac>/bat` | Batterijniveau (%) |
| `sat/ble/<mac>/rssi` | Signaalsterkte (dBm) |

De oude topics `sat/ble_temp` / `sat/ble_humidity` / `sat/ble_sensor_rssi` / `sat/ble_battery` / `sat/ble_sensor_count` / `sat/ble_temp_valid` blijven bestaan en dragen de waarden van de huidige geselecteerde sensor voor achterwaartse compatibiliteit.

BLE-temperatuurwaarden vervallen na 5 minuten zonder nieuw advertisement. SAT valt terug op MQTT- of OT-buswaarden wanneer de geselecteerde sensor verloopt.

---

### 5.16 Thermisch comfort (verwijderd)

Het thermisch-comfortmodel is verwijderd (TASK-3180). SAT vervangt de kamertemperatuur die de PID ziet niet langer door een Summer Simmer-comfortindex: SAT regelt in elk pad op de gemeten kamertemperatuur en luchtvochtigheid verandert geen enkele regelwaarde.

Samen met het model zijn verwijderd: de instelling `satthermalcomfort`, de vochtigheidsinvoer (MQTT `sat/humidity`, REST `POST /api/v2/sat/humidity`, de instelling `sathumiditytimeout`) en de MQTT-topics `sat/thermal_comfort`, `sat/humidity_timeout_s`, `sat/humidity`, `sat/humidity_valid`, `sat/summer_simmer_index` en `sat/summer_simmer_perception`. Een oude `settings.ini` met `satthermalcomfort` of `sathumiditytimeout` laadt zonder fout; de sleutels worden genegeerd. De firmware leegt de bewaarde (retained) kopieen van de verwijderde topics op de broker.

De zomeronderdrukking (sectie 5.12) en de eigen vochtigheidsmeting van de BLE-sensor (`sat/ble_humidity`, alleen ter weergave) blijven. De eerdere vochtigheidscorrectie op het doel (`satcomfortadjust`, `satcomforthumidity`, `satcomfortmaxoffset`) is verwijderd in TASK-1282.

---

### 5.17 Raamdetectie

SAT kan open ramen detecteren via MQTT-invoer en de verwarming verlagen naar de Activity preset-temperatuur zolang het raam open is.

```bash
mosquitto_pub -h your-broker -t "OTGW/set/otgw-AABBCCDDEEFF/sat/window" -m "open"
```

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satwindowdetection` | `false` | bool | Raamdetectie inschakelen |
| `satwindowminopentime` | `60` | 10-600 s | Minimum seconden dat raam open moet zijn voordat actie volgt |

---

### 5.18 Warmwater (DHW) regeling

SAT kan het warmwater-setpoint regelen in standalone of fallback mode.

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satdhwenabled` | `false` | bool | Standalone warmwaterregeling. SAT stuurt het warmwater-setpoint alleen naar de ketel zolang dit aan staat. De SAT-pagina heeft hiervoor een schakelaar |
| `satdhwsetpoint` | `0.0` | 30-60 C | Warmwater-setpoint. Een waarde onder 30 betekent inactief (getoond als "uit"); de schuifregelaar op de SAT-pagina is uitgeschakeld zolang de standalone warmwaterregeling uit staat |

---

### 5.19 Vermogen- en energieregistratie

SAT schat het ketelvermogen en houdt het cumulatieve energieverbruik bij.

| Parameter | Standaard | Bereik | Omschrijving |
|---|---|---|---|
| `satboilercapacity` | `24.0` | 1-100 kW | Hoogste warmtevermogen van de ketel. Meldt de ketel zijn maximum (MsgID 15), dan wint die waarde: de firmware slaat hem na een paar minuten ook op in deze instelling, hooguit één keer per uur. Wat u invult geldt alleen als de ketel sinds de laatste herstart geen MsgID 15 meldde; 24.0 telt als niet ingevuld |
| `satdhwcapacity` | `0.0` | 0-100 kW | Capaciteit die in plaats van `satboilercapacity` geldt zolang de ketel DHW actief meldt. Stel dit in als uw ketel modulatie meldt ten opzichte van een aparte DHW-limiet. 0 = ketelcapaciteit gebruiken |
| `satboilerminpower` | `0.0` | 0-100 kW | Laagste warmtevermogen van de ketel terwijl hij brandt (technische gegevens: minimaal vermogen). `sat/power` = minimum + modulatie % x (maximum - minimum). Meldt de ketel zijn minimum (MsgID 15), dan wint die waarde: de firmware slaat hem na een paar minuten ook op in deze instelling, hooguit één keer per uur. Wat u invult geldt alleen als de ketel sinds de laatste herstart geen MsgID 15 meldde; 0 = onbekend: dan 20 % van het maximum als schatting, nooit 0 kW. Voor een aan/uit-ketel vult u hetzelfde in als het maximum. Meldt uw ketel de modulatie als percentage van zijn maximum, vul dan 0.1 in; dat werkt alleen als de ketel zelf geen minimum meldt (MsgID 15). Meldt hij dat wel, dan zijn vermogen, energie en gasschatting op lage stand te hoog |
| `satboilerratedkw` | `0.0` | 0-200 kW | Nominaal gasingangsvermogen van de ketel. Schakelt de geschatte gasinput in (> 0) en is de bovengrens ervan; het is niet de vermenigvuldiger. 0 = schatting uit |
| `satboilerefficiency` | `0.92` | 0.5-1.0 | Ketelrendement. Geschatte gasinput (`energy_estimated_kwh`) = `sat/power` / rendement |
| `satminconsumption` | `0.0` | 0-8 m³/h | Gasverbruik bij de laagste modulatie. Samen met `satmaxconsumption` bepaalt dit `sat/consumption` en `sat/consumption_dhw`. 0 = uit |
| `satmaxconsumption` | `0.0` | 0-8 m³/h | Gasverbruik bij de hoogste modulatie. Verbruik = minimum + modulatie/100 x (maximum - minimum) zolang de vlam brandt, anders 0. Het wordt gepubliceerd als `sat/consumption` (CV: de ketel meldt CV-modus en geen warm tapwater) of als `sat/consumption_dhw` (warm tapwater actief); de andere staat dan op 0. Wordt alleen gepubliceerd als beide instellingen boven 0 staan |

Gepubliceerd via MQTT als `sat/power` (kW) en `sat/energy_total` (kWh), en als `sat/consumption` (CV) en `sat/consumption_dhw` (warm tapwater), beide m³/h, wanneer beide verbruiksinstellingen boven 0 staan.

---

### 5.20 Home Assistant-integratie

#### Klimaatentiteit

Wanneer SAT is ingeschakeld en MQTT met auto-discovery is geconfigureerd, publiceert de firmware een klimaatentiteit voor de thermostaat:

| Entiteit | Beschrijving |
|---|---|
| `climate.<hostname>_thermostat` | Thermostaat-klimaatentiteit, modi `off` / `heat` / `cool` (alleen-lezen), bereik 5 C tot 30 C, stap 0,5 C, precisie 0,1 C |
| `climate.<hostname>_dhw_control` | Optionele warmwater-klimaatentiteit, modi `off` / `auto`, bereik 40 C tot 60 C |

De modus (`off`, `heat` of `cool`) is alleen-lezen: u kunt SAT er niet mee in- of uitschakelen. Hij volgt de thermostaat op de OpenTherm-bus, dus zonder thermostaat toont de kaart Off, ook als SAT verwarmt. Zie "HVAC mode en action" in hoofdstuk 4 voor de topics voor automatiseringen. Is SAT ingeschakeld, dan gaat een nieuwe doeltemperatuur uit HA naar SAT. Staat SAT uit, dan gaat hij als `TT=` commando naar de thermostaat. Presets (comfort, eco, away, sleep, home, activity) worden doorgestuurd via `sat/preset` als ze zijn geconfigureerd.

De klimaatentiteit publiceert ook `sat/climate_attributes` (een JSON-blob) als `json_attributes_topic` (TASK-594). HA toont de SAT-bedrijfstoestand zo als attributen van de klimaat-kaart (modus, PID-uitvoer, fout, curve-aanbeveling enz.) zonder dat template-sensors nodig zijn.

#### Thermostaatsetpoint volgen (TASK-1259)

Met `satfollowthermostat` aan en SAT ingeschakeld wordt een wijziging van het kamersetpoint op de thermostaat het SAT-doel. De thermostaat werkt dan als bediening naast de SAT-UI en Home Assistant. Regels:

- Alleen een wijziging wordt overgenomen (op de flank), nooit een periodieke sync. Een verschil van 0,1 C of meer telt; er is geen minimumtijd tussen twee wijzigingen. Het eerste setpoint na een herstart, en het eerste na het aanzetten van SAT of de optie, wordt alleen onthouden.
- Debounce: de nieuwe waarde moet in twee opeenvolgende MsgID 16-frames van de thermostaat staan (binnen 0,05 C van elkaar). Een andere waarde ertussen start de controle opnieuw, zodat een flits van een enkel frame, een clear-before-set van de PIC (Remeha iSense) of een reset-glitch niets overneemt.
- De bron is de eigen MsgID 16 Write-Data van de thermostaat (het T-frame), geldig bereik 5-30 C. Dat is de waarde van de thermostaat, ook als SAT een TC=-override pusht, en het werkt hetzelfde op een PIC-gateway en op OT-Direct. De PS=1-samenvatting bevat geen thermostaatframe, dus in PS=1-modus wordt niets overgenomen.
- Een wijziging op de thermostaat zet ook een actieve preset op geen (en werkt het preset-synctopic bij). De temperatuur van voor de preset wordt niet teruggezet, zodat de zojuist gekozen waarde blijft staan.
- Met `satpushsetpoint` aan wordt een wijziging overgenomen zodra SAT sinds de start een TC= heeft gestuurd. Vóór de eerste push wordt de waarde alleen onthouden. Met `satpushsetpoint` uit is geen push nodig: elke bevestigde wijziging wordt overgenomen. (Tot TASK-1298 moest ook de vorige thermostaatwaarde overeenkomen met de laatste push; thermostaten zoals de Honeywell Round tonen een geaccepteerde override nooit als hun eigen setpoint, waardoor die regel elke draai aan de knop blokkeerde.)
- Echobeveiliging: met `satpushsetpoint` aan is een nieuwe waarde binnen 0,25 C van de laatste door SAT gepushte TC=, of van de laatste door SAT van de thermostaat overgenomen waarde, de echo van SAT zelf en wordt niet overgenomen. Een thermostaat die de override spiegelt en na een nieuwere push nog even de oudere meldt, geeft geen wijziging: die oudere waarde is al de onthouden waarde. De 0,25 C dekt thermostaten die TC= afronden op hun stap van 0,5 C (TC=20.3 getoond als 20.5). Met `satpushsetpoint` uit wordt elke bevestigde wijziging overgenomen.
- SAT pusht alleen bij een doelwijziging (zoals thermo-nova), nooit op een timer. Een van de thermostaat overgenomen doel wordt niet teruggepusht. Een thermostaat die de override op afstand weigert houdt zijn eigen setpoint, en SAT pusht niet opnieuw.
- Bekende beperking: als raamdetectie het raam weer sluit, herstelt die de preset van vóór het raam; dat kan een intussen overgenomen thermostaatwijziging ongedaan maken. Herspeelde thermostaatframes (de `/simulate`-bench-replay) worden net als live frames geaccepteerd.
- De CH-enable verandert niet: zolang SAT is ingeschakeld stuurt SAT de ketel aan met eigen CS en CH, en de CH-enable van de thermostaat beslist niet. Bij SAT uit, of na een veiligheidstrip, stuurt de thermostaat de ketel weer aan.
- Een unit zonder opgeslagen `satfollowthermostat` krijgt bij de eerste start de waarde van `satpushsetpoint`; die waarde wordt dan opgeslagen en een latere wijziging van `satpushsetpoint` verandert hem niet.
- SAT aanzetten met `satpushsetpoint` en `satfollowthermostat` allebei aan: het setpoint van de thermostaat wordt het doel van SAT. SAT houdt het eigen oude doel vast tot de thermostaat zijn setpoint heeft gemeld; de meeste thermostaten doen dat binnen twee minuten. Komt er binnen 5 minuten geen setpoint, bijvoorbeeld zonder thermostaat, dan stuurt SAT het eigen doel. Een doel dat je na het aanzetten instelt, gaat bij de eerstvolgende regelstap naar de thermostaat. Een doel dat je vlak vóór het aanzetten instelt, wordt vervangen door het setpoint van de thermostaat.
- Eenmalig aanzetten (TASK-3340): de eerste keer dat SAT wordt ingeschakeld (uit naar aan, na het opstarten) terwijl een thermostaat is aangesloten, zet SAT `satfollowthermostat` zelf aan, ook als de waarde uit was opgeslagen, en het eerstvolgende thermostaatsetpoint wordt direct overgenomen. Een thermostaat telt als aangesloten als er in de laatste 30 seconden een thermostaatframe is gehoord. Een logregel meldt "Follow thermostat switched on once: a thermostat is connected at this SAT start". Daarna is de instelling van jou: SAT zet hem nooit uit en een latere inschakeling zet hem niet opnieuw aan. Een unit die SAT voor het eerst zonder thermostaat inschakelt, wordt later niet alsnog omgezet. Een inschakeling voor het eerste thermostaatframe sinds de start (een Original OTGW die geen thermostaatregels meldt, of een start waarin nog geen thermostaat is gehoord) beslist niets; de volgende inschakeling beslist. Een unit waarop SAT aan blijft staan over de update heen wordt niet aangeraakt. De eenmalig-markering is intern (alleen `settings.ini`), niet in de REST-API, MQTT of de webinterface. Alleen op de host getest; niet op een echte unit gedraaid.

#### Bevestigingstermijn van een externe regeling (ADR-439)

Voor een woning waar een andere regeling, bijvoorbeeld Home Assistant of een zoneregeling, het doel van SAT bepaalt en een thermostaat als reserve aangesloten blijft. Als die regeling stopt, zou SAT doorstoken met het laatste doel. Met `satconfirmtimeout` aan moet de regeling regelmatig melden dat zij nog beslist. Doet zij dat niet, dan zet SAT zichzelf uit en heeft de thermostaat de regie.

- **De bevestiging**: `1` op MQTT `sat/confirm`, niet retained, of `POST /api/v2/sat/confirm`. Iets anders telt niet: geen nieuw doel, geen kamertemperatuur, geen herhaald `sat/enabled`.
- **De termijn**: 2 tot 240 minuten, 0 = uit (standaard). Goede beginwaarden zijn 15 minuten en elke 5 minuten een bevestiging, zodat er één verloren mag gaan. Een herstart of uitval van de broker, de regeling of het netwerk die langer duurt dan de termijn zet SAT uit. Een korte termijn reageert dus ook op een korte uitval. Een lagere waarde kan SAT meteen stoppen, want de tijd sinds de laatste bevestiging telt.
- **De stop**: SAT geeft de ketel terug zoals bij gewoon uitzetten (`CS=0`, `CH=1`, `MM=T`, één keer) en `SATenabled` gaat uit. De SAT-pagina toont de reden, MQTT heeft haar in `sat/confirm_state` en `sat/stop_reason`, en Home Assistant krijgt een probleemsensor.
- **Weer aan**: SAT blijft uit tot iemand het aanzet: de knop op de SAT-pagina, REST, of een nieuwe `1` op `sat/enabled`. Een retained `sat/enabled` telt niet zolang de termijn aanstaat, en ook "Overnemen als MQTT wegvalt" start SAT dan niet. Een regeling die `sat/enabled` = `1` uit zichzelf herhaalt, zet SAT weer aan. Laat haar dat dus alleen sturen als SAT aan moet.
- **Na een herstart van de gateway** met SAT aan geeft SAT de ketel na 60 seconden terug en wacht het op de eerste bevestiging. De termijn loopt vanaf de start van de gateway.
- **Stuur het doel naar `sat/target`**, niet naar `sat/climate_target`: met SAT uit gaat het tweede naar de thermostaat.
- **Zonder thermostaat** vraagt na een stop niemand om warmte. Alleen de vorstbeveiliging blijft over, en die heeft een kamertemperatuur nodig. De instelling waarschuwt als de gateway geen thermostaat ziet.
- **Terug naar 0**: de reden verdwijnt en een retained `sat/enabled` = `1` werkt weer. Die kan SAT aanzetten bij de volgende verbinding met de broker. De SAT-pagina vergrendelt haar instellingen als SAT uitstaat: zet SAT daar dus eerst aan, of gebruik REST.

#### Openhaardmodus (TASK-1374)

Voor een woning waar een kachel of airco de kamer met de kamersensor verwarmt. Met `satfireplace` aan (HA-schakelaar "Fireplace mode", MQTT `sat/fireplace_mode`, instelling op de SAT-pagina) stuurt SAT alleen de stooklijnwaarde naar de regelaar, met P, I en D op 0, precies zoals bij een ontbrekende kamertemperatuur; de rest van het huis blijft warmte krijgen ook als de sensorkamer haar setpoint haalt. De kamertemperatuur blijft zichtbaar en wordt nog vastgelegd, maar SAT regelt er niet op, leert er niet van en start er geen PV-boost mee. Uitschakelen laat de normale PID-regeling hervatten.

#### TT= en TC= remote-override semantiek (TASK-466)

Wanneer `satpushsetpoint` aan staat, duwt SAT zijn doel met `TC=` naar het thermostaatdisplay, zoals de PIC-gateway: de waarde is alleen antwoordstatus. Op OT-Direct in gateway-modus leest de thermostaat hem uit OpenTherm MsgID 9 (remote override-kamersetpoint) en MsgID 100 (`RemoteOverrideFunction`); er wordt niets voor naar de ketel geschreven en het eigen kamersetpoint van de thermostaat (MsgID 16) gaat ongewijzigd door. De twee commando's hebben verschillende prioriteiten in MsgID 100:

- `TT=<v>` -  prioriteit voor handmatige en programma-wijziging (MsgID 100 low byte `0x03`, de `b'11'` van de PIC).
- `TC=<v>` -  alleen prioriteit voor handmatige wijziging (MsgID 100 low byte `0x01`, de `b'01'` van de PIC).

Met `OH=1` (de standaard, net als op de PIC) staat de low byte ook in de high byte, dus de thermostaat leest `0x0303` of `0x0101`; met `OH=0` blijft de high byte 0 (TASK-1750, TASK-1961).

Beide eindigen bij `TT=0` / `TC=0`, bij vervanging door een nieuw `TT=` / `TC=`, of door de loslaatregel van de PIC, die voor TT en TC hetzelfde geldt: het tellen begint nadat de thermostaat MsgID 9 een keer heeft gelezen. Een thermostaat-MsgID 16 binnen 0,25 C van de override geldt als acceptatie. Voor acceptatie laat het 4e afwijkende MsgID 16-frame de override los; na acceptatie doet het eerste afwijkende frame dat. Een thermostaat die MsgID 9 nooit leest, laat de override nooit los. In OT-Direct master-modus (geen thermostaat) schrijven `TT=` / `TC=` MsgID 16 en MsgID 100 naar de ketel; `TT=0` zet dan een `BS=`- of MQTT-`room_setpoint`-waarde terug op MsgID 16 in plaats van die te wissen, zoals `TT=0` op de PIC `BS=` met rust laat (TASK-1751). De huidige override-modus wordt gespiegeld in de `PR=O`-rapportage als `O=T<v>` (TT), `O=C<v>` (TC) of `O=N` (geen). Multi-kanaals set-commando's (MQTT, REST, web-UI, serieel) worden binnen de OTDirect-commandowachtrij gecoalesceerd per MsgID (TASK-494): herhaalde WRITE_DATA voor dezelfde MsgID binnen een OT-cyclus collapsen tot een enkel "laatste waarde wint"-frame op de bus.
Push setpoint uitzetten terwijl SAT aan staat en SAT een `TC=` heeft gepusht, heft die override eenmalig op: SAT stuurt één keer `TC=0`. Heeft SAT niets gepusht, dan wordt er niets gestuurd, en SAT daarna uitzetten stuurt geen tweede `TC=0` (TASK-3903).

#### SAT-instellingen als HA-entiteiten (Task-81 / Task-284)

Sinds 2.0.0 worden alle bestuurbare SAT-parameters als aparte HA-entiteiten gepubliceerd, zodat de volledige SAT-feature set vanaf een dashboard bestuurbaar is zonder rechtstreeks MQTT-berichten te sturen.

| HA-component | Aantal | Voorbeelden |
|---|---|---|
| `number` | ~25 | verwarmingscurve-coefficient, PWM-schakelmarge, regelinterval, max modulatie, flame-off offset, flow offset, mod-sup delay/offset, ketelcapaciteit, zomerdrempel, preset-temperaturen (comfort/eco/away/sleep/activity/home), min/max druk, max drukval, target temp step |
| `switch` | 13 | `solar_gain`, `summer_simmer`, `multi_area`, `simulation`, `window_detection`, `overshoot_protection`, `push_setpoint`, `follow_thermostat`, `fireplace_mode`, `external_temp`, `preset_sync`, `dhw_enabled`, `dhw_enable` |
| `select` | 1 | `sat_heating_system` met opties `0` (auto), `1` (radiatoren), `2` (warmtepomp), `3` (vloerverwarming) |

Elke entiteit schrijft naar het bijbehorende `%mqtt_sub_topic%/sat/<parameter>` commandotopic en leest uit het bijbehorende state-topic. Alle wijzigingen lopen via `updateSetting()` en worden dus naar flash gepersisteerd en binnen veilige grenzen geklemd.

#### SAT-sensorentiteiten

SAT publiceert ook afzonderlijke diagnostische entiteiten via auto-discovery:

| Entiteit | Topic-suffix | Omschrijving |
|---|---|---|
| `sensor.otgw_sat_setpoint` | `sat/setpoint` | Definitief aanvoertemperatuur-setpoint naar de ketel (C) |
| `sensor.otgw_sat_heating_curve` | `sat/heating_curve` | Berekende waarde van de verwarmingscurve (C) |
| `sensor.otgw_sat_pid_output` | `sat/pid_output` | PID-uitvoer (curve + P + I + D) (C) |
| `sensor.otgw_sat_error` | `sat/error` | PID-fout (doeltemp minus ruimtetemp) (C) |
| `sensor.otgw_sat_mode` | `sat/mode` | Bedrijfsmodus: `off`, `continuous` of `pwm` |
| `sensor.otgw_sat_boiler_status` | `sat/boiler_status` | Ketelstatus (tekstlabel) |
| `sensor.otgw_sat_room_temp` | `sat/room_temp` | Ruimtetemperatuur gebruikt door PID (C) |
| `sensor.otgw_sat_outside_temp` | `sat/outside_temp` | Buitentemperatuur gebruikt door de verwarmingscurve (C) |
| `sensor.otgw_sat_pwm_duty` | `sat/pwm_duty` | PWM-duty-cycle (0-1) |
| `sensor.otgw_sat_power` | `sat/power` | Geschat ketelvermogen (kW) |
| `sensor.otgw_sat_energy_total` | `sat/energy_total` | Gecumuleerde energieschatting (kWh) |
| `sensor.otgw_sat_ch_pressure` | `sat/ch_pressure` | CV-waterdruk (bar) |
| `sensor.otgw_sat_ch_pressure_status` | `sat/ch_pressure_status` | Drukstatus: ok, low of high |
| `sensor.otgw_sat_curve_recommendation` | `sat/curve_recommendation` | Verwarmingscurve-aanbeveling: INCREASE, DECREASE of HOLD |
| `binary_sensor.otgw_sat_safety_tripped` | `sat/safety_tripped` | Of een veiligheidslaag is geactiveerd |
| `binary_sensor.otgw_sat_modulation_reliable` | `sat/modulation_reliable` | Of modulatiefeedback van de ketel betrouwbaar is |
| `binary_sensor.otgw_sat_setpoint_mismatch` | `sat/setpoint_mismatch` | Setpoint-mismatch tussen SAT en ketel |
| `binary_sensor.otgw_sat_thermal_model_valid` | `sat/thermal_model_valid` | Of het thermisch model voldoende data heeft |
| `binary_sensor.otgw_sat_solar_gain` | `sat/solar_gain` | Solar gain compensatie actief |
| `binary_sensor.otgw_sat_summer_active` | `sat/summer_active` | Zomeronderdrukking actief |

#### Externe ruimtetemperatuur doorsturen

Als uw thermostaat geen ruimtetemperatuur via OpenTherm (bericht-ID 24) stuurt, gebruik dan een Home Assistant-automatisering om de waarde van een ander sensorentiteit door te sturen:

```yaml
automation:
  - alias: "Ruimtetemperatuur naar SAT"
    trigger:
      - platform: state
        entity_id: sensor.woonkamer_temperatuur
      - platform: time_pattern
        minutes: "/1"
    condition:
      - condition: template          # only while the sensor itself still reports
        value_template: "{{ (now() - states.sensor.woonkamer_temperatuur.last_reported).total_seconds() < 3600 }}"
    action:
      - service: mqtt.publish
        data:
          topic: "OTGW/set/otgw-AABBCCDDEEFF/sat/indoor_temp"
          payload_template: "{{ states('sensor.woonkamer_temperatuur') }}"
```

De kamertemperatuur is 5 minuten geldig. De tweede trigger herhaalt haar elke minuut, ook als ze niet verandert; zonder die herhaling raakt SAT de kamertemperatuur kwijt zolang de kamer gelijk blijft. Na 5 minuten zonder waarde neemt SAT de volgende bron, en de SAT-pagina meldt dat de temperatuur te oud is. Met `satsensormaxage` (seconden) kies je een langere tijd. De voorwaarde stopt de herhaling als de sensor zelf een uur niets heeft gemeld. Zonder die voorwaarde kan Home Assistant de laatste waarde van een defecte sensor eindeloos herhalen, en de gateway kan dat niet zien. Kies een tijd die langer is dan de langste pauze van je sensor. Bij een MQTT-sensor telt Home Assistant een gelijke waarde alleen als melding met `force_update: true`; zet die regel in de sensor als je hem zelf definieert. Zonder die regel stopt de herhaling ook in een kamer die een uur lang precies gelijk blijft, en dan neemt SAT de volgende bron, of verwarmt het alleen op de stooklijn als die er niet is. Een langere tijd, bijvoorbeeld 3 uur (10800), voorkomt dat meestal, maar dan kan SAT ook zoveel langer doorgaan op de laatste waarde van een defecte sensor. Verstuur de waarde niet als retained: de broker zou na een nieuwe verbinding een oude waarde opnieuw afleveren. Het zonnestroomoverschot heeft een eigen grens, `satpvsurplusmaxage`, standaard 6 uur.

#### Buitentemperatuur doorsturen

Als de OpenTherm-bus geen buitentemperatuur (bericht-ID 27) bevat:

```yaml
automation:
  - alias: "Buitentemperatuur naar SAT"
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

De buitentemperatuur is 1 uur geldig, gerekend vanaf de laatste keer dat ze is verstuurd. Zolang ze geldig is, gaat ze voor alle andere bronnen. De tweede trigger herhaalt haar elke minuut, ook als ze niet verandert; zonder die herhaling raakt SAT de waarde kwijt als het buiten een uur lang even warm blijft. De voorwaarde stopt de herhaling als de sensor zelf een uur niets heeft gemeld, net als in het voorbeeld voor de kamertemperatuur.

Na dat uur neemt SAT de volgende geldige bron: de buitentemperatuur van OpenTherm (MsgID 27) en daarna de weerdienst. Is er geen, dan draagt SAT de ketel over aan de thermostaat tot er weer een waarde is (zie "Buitentemperatuur ontbreekt").

---

### 5.21 Bekende beperkingen

- Niet alle thermostaten sturen ruimtetemperatuur via OT MsgID 24. Als de uwe dat niet doet, gebruik dan een externe sensor via MQTT, REST API, BLE (ESP32) of een DS18B20-sensor gekoppeld aan een area.
- Buitentemperatuur (MsgID 27) wordt zelden via de bus uitgewisseld. Een externe push, weather API fetch, of REST API push is doorgaans nodig.
- BLE-temperatuursensoren zijn alleen beschikbaar op de ESP32. Het roster heeft 8 slots; slechts een sensor tegelijk is geselecteerd als actieve SAT-invoer.
- Zolang SAT is ingeschakeld bepaalt SAT zowel het aanvoertemperatuur-setpoint als de CH-enable-bit die de ketel ziet: SAT's `CH=0` (koude cutoff, PWM-uitfase, alle kranen dicht, zomerstand) gaat voor de warmtevraag van de thermostaat. Op een board met PIC past de PIC de `CH=`-override toe op het statusbericht van de thermostaat; in OT-Direct-gatewaymodus herschrijft de gateway de CH-enable-bit van het doorgegeven statusbericht van de thermostaat (MsgID 0). Bij SAT uit, of na een veiligheidstrip, bepaalt de thermostaat de CH-enable weer. Voor OT-Direct ontbreekt nog een capture met een echte thermostaat die laat zien dat de ketel SAT's `CH=0` volgt. Bronnen: ADR-208, ADR-199, ADR-179.
- Multi-zone ondersteuning draait onafhankelijke PID-lussen per zone, maar SAT bestuurt een enkele ketel. Afzonderlijke ketelcircuits per zone worden niet ondersteund.
- De PIC co-processor houdt het laatste `CS=`-setpoint vast als de ESP uitvalt. Laag 1 (opstart-veiligheid) corrigeert dit bij de volgende start.
- Weerdata wordt opgehaald via plain HTTP. Er wordt geen HTTPS gebruikt.

---

### 5.22 Probleemoplossing

| Symptoom | Mogelijke oorzaak | Oplossing |
|---|---|---|
| Woning wordt niet warm genoeg | Coefficient te laag | Verhoog de coefficient stapsgewijs met 0,2. Controleer `sat/curve_recommendation`. |
| Ketel schakelt te vaak aan en uit | Coefficient te hoog of PWM-modus nodig | Verlaag de coefficient of schakel over op PWM. Verlaag `satcyclesperhour`. |
| SAT stuurt geen setpoints | PIC niet bereikbaar | Controleer de seriele verbinding; controleer `otgw-pic/picavailable` via MQTT. |
| Veiligheidslaag activeert herhaaldelijk | Ruimtetemperatuur ontbreekt | Controleer MQTT-push of OpenTherm ID 24. |
| SAT schakelt zichzelf uit | Veiligheidslaag 6: 5 regelrondes zonder PIC of OT-Direct | Controleer de verbinding met de PIC; zie `sat/safety_tripped`. |
| Temperatuur schommelt sterk | Slechte ketelmodulatie (de ketel kan niet laag genoeg draaien) | Gebruik PWM. De PID-deadband staat vast op 0,1 C en is niet instelbaar. Bij het doel zet de tolerantieband (paragraaf 5.5) CH uit bij doel + 0,1 C en houdt hem minstens 10 minuten uit. |
| Setpoint stijgt niet ver genoeg bij vriesweer | Coefficient te laag | Verhoog coefficient; controleer buitentemperatuurmeting. |
| Home Assistant klimaatentiteit verschijnt niet | Auto-discovery uitgeschakeld of MQTT niet verbonden | Controleer MQTT-verbinding en HA-discovery instelling. |
| Setpoint altijd op minimum (10 C) | SAT actief maar veiligheidslaag getripped | Herstart SAT via webinterface of MQTT. Controleer `sat/safety_tripped`. |
| SAT-tab niet zichtbaar in webinterface | SAT nog niet ingeschakeld | SAT inschakelen in instellingen. |
| Drukalarm blijft triggeren | Drukbereik te smal of ketelvulprobleem | Pas `satminpressure`/`satmaxpressure` aan. Controleer de drukmanometer van de ketel. |
| Solar gain activeert nooit | Stijgsnelheidsdrempel te hoog of zonne-elevatie ontbreekt | Verlaag `satsolarminrise`. Push `sat/sun_elevation` vanuit Home Assistant, of stel de breedte- en lengtegraad van de weerinstellingen in zodat de firmware hem berekent (NTP-tijd nodig). |
| Zomermodus activeert niet | Drempel te hoog of uren te lang | Verlaag `satsummerthreshold` of `satsummerminhours`. |

---

### 5.23 Debuggen

**Telnet debug-trace.** SAT heeft zijn eigen conditionele debugkanaal. Verbind met de OTGW via TCP-poort 23 en druk op `5` om SAT control-/cycle-/HCR-tracing om te schakelen (standaard aan in 2.0.0), op `6` voor OTDirect-tracing (standaard aan), en op `7` voor de SAT-BLE-scan-debugstroom (per-advertisement samenvatting). De telnet-shortcut `w` forceert direct een Open-Meteo-fetch + dump. Alle togglekeys worden getoond in de telnet-welkomstbanner.

**Kortlevende toestand wissen.** `sat/flush` wist tijdelijke runtime-state (cyclusvenster, HCR-monsters, recente drukhistorie) zonder de permanente instellingen te verwijderen. Handig na grote wijzigingen aan het verwarmingssysteem of de sensoren.

**Gepersisteerde bestanden op LittleFS.** SAT slaat langlopende state op onder `/sat/`: `sat_hcr.json` (heating curve recommendation monsters), plus cyclus- en vensterrecords. Deze overleven herstarts.
