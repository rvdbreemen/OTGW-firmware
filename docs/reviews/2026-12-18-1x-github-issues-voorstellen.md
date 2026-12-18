# 1.x GitHub-issues: analyse en voorstellen (2026-12-18)

Basis: `origin/otgw-1.x.x` @ `b4eb3758` (worktree `../OTGW-1.x.x`, branch `claude/1x-issues-triage`), tags `v1.7.10` en `v1.7.11`.
Scope: de open issues die de 1.x-lijn (ESP8266) raken. #709 (SAT, 2.0.0-beta) en #714 (BLE, kan niet op ESP8266) zijn 2.x; #10 is een oud enhancement-verzoek.
Er is nog niets gewijzigd in firmware of op GitHub. Alles hieronder is een voorstel; per issue staat de bestaande backlog-taak erbij.

## Samenvatting en voorgestelde volgorde

| # | Issue | Ernst | Oorzaak | Status | Voorstel | Taak |
|---|---|---|---|---|---|---|
| 1 | #710 spurieuze CS=0 / TSet 0 sinds 1.7.11 | Hoog, regressie | Bewezen (host-repro op de echte `processOT`) | Fix klaar om uit te werken | Hotfix 1.7.12 | TASK-3474 |
| 2 | #713 REST weigert `C2=`/`H2=` | Middel | Bevestigd in code | Triviaal, dev-fix porten | Mee in 1.7.12 | TASK-3477 |
| 3 | #715 eigen PR=-polling op poort 25238 | Middel | Bevestigd in code, plus een tweede oorzaak | Ontwerpkeuze nodig | 1.8.0 | TASK-3444 |
| 4 | #711 daily heal publiceert configs voor ID's die nooit op de bus kwamen | Middel | Bevestigd in code | Ontwerp klaar | 1.8.0 | TASK-3475 |
| 5 | #712 RBP-flags (ID 6) komen nooit in HA | Middel | Bevestigd in code | Ontwerp klaar | 1.8.0 | TASK-3476 |
| 6 | #708 `force_update` voor buitentemperatuur | Laag, feature | n.v.t. | Robert beslist (staat op 2.1.0) | Kleine variant, geen override-bestand | TASK-3222 |

## 1. #710: CS=0 / TSet=0 bij GW=1 (regressie in 1.7.11)

**Oorzaak (aangetoond).** De enige functionele wijziging in 1.7.11 is TASK-3233 (`5ac0e8f8`): `processOT()` roept nu `flushDelayedOTframe()` aan voor elke regel die geen OT-frame is (`OTGW-Core.ino:4593`). Het vastgehouden frame wordt dan verwerkt met `bGatewaySubstituted = false` (`:4351`). Die vertraging met één frame is er juist voor de (T,R)-paring (ADR-069): een T-frame dat binnen 500 ms door een R van de gateway wordt vervangen, mag niet op het canonieke topic komen.

Bij een externe regelaar die elke 10 s `CS=` stuurt, print de PIC `CS: xx.xx` vaak tussen de T en de R van MsgID 1. In 1.7.11 gaat T1 (de eigen TSet van de thermostaat, vaak 0) dan als echte waarde naar het canonieke `TSet`-topic en naar `/boiler`. Daarna komt R1 met de CS-waarde. De ketel krijgt zelf nog steeds de juiste CS (R op de bus), maar MQTT en REST melden kort TSet=0. De software van de melder leest dat als "regeling weg" en gaat in lockout. Dezelfde fout treft de (B,A)-paring: een A-override (bijvoorbeeld `TO=`) kan zo als boilerwaarde doorlekken. PR=M (elke 60 s) en de PIC-settings-cyclus geven ook tussenregels.

**Bewijs.** Host-repro met de echte `processOT()` uit beide tags. Het harnas is dat van `tests/test_ot_log_order.py`, met invoer `T10010000`, `CS: 55.00`, `R10013700`, `B50013700`:

```
v1.7.10:  Thermostat T10010000  1 T  -  <ignored>     (correct: niet gepubliceerd)
v1.7.11:  Thermostat T10010000  1 T  >                (fout: TSet=0 gepubliceerd)
fix A:    Thermostat T10010000  1 T  -  <ignored>     (stempel 10.000 = eigen aankomsttijd, TASK-3233 blijft)
```

Script: scratchpad `repro710/repro.py`. Het komt als regressietest in de fix-commit.

**Voorstel, twee varianten.**
- **A (aanbevolen voor hotfix 1.7.12).** Flush bij een niet-frame-regel alleen als het vastgehouden frame niet meer kan paren: een R/A/E, of een T/B die ouder is dan 500 ms. Het is één conditie in `processOT()`. Kosten: als een regel tussen T/B en de opvolger valt, staat die regel in het log vóór het frame. Dat was ook zo in 1.7.10. De tijdstempelfix van TASK-3233 blijft intact (zie de repro).
- **B (volledig, later).** Niet-frame-regels die binnenkomen terwijl een T/B wacht, kort bufferen (bijvoorbeeld 2×64 B) en verwerken na de paring of na 500 ms. Volgorde en paring kloppen dan allebei, maar de verwerking van commando-antwoorden schuift tot ±1 frame op en er is meer code in een hot path.

**Bijvangst.** `tests/test_ot_log_order.py` compileert alleen met MSVC. Met g++ breekt hij op `_stricmp`, `OTTRACE("..")` en `strlcpy(std::string)`. Daardoor draait hij niet op Linux/CI. Drie stub-regels repareren dit. Bij variant A moet de verwachting in die test worden aangepast: Error 03 na B1 komt dan vóór B1.

**Verificatie.** Red/green-hosttest (old vs fix). Daarna een bench-run via de bench-tester met GW=1, CS= elke 10 s via MQTT en een thermostaat die TSet=0 stuurt: `TSet` op MQTT mag nooit 0 tonen. Vraag de melder (vrsf-nl) een build te testen.

## 2. #713: REST `POST /api/v2/otgw/commands` weigert `C2=`/`H2=`

**Oorzaak.** `restAPI.ino:237-239` eist `isalpha` op beide tekens vóór `=`. Dezelfde check zit in de validator van de bootcommando's (`OTGW-Core.ino:959-961`): een bootcommando `C2=..` of `H2=..` wordt stil overgeslagen. Op dev is dit al opgelost met `otgwCommandFormatOk()` (`OTGW-firmware.h:484`, TASK-1709).

**Voorstel.** `otgwCommandFormatOk()` letterlijk overnemen in de 1.x-`OTGW-firmware.h`: eerste teken een letter, tweede alfanumeriek. Gebruik hem op beide plekken en pas de foutmelding aan ("expected XX=value"). Voeg een hosttest toe voor de functie (C2, H2, CS geldig; `2C=`, `C=`, `C-=` ongeldig). Het PIC-6.8-probleem met MsgID 8 bij `C2=` valt buiten scope (gemeld bij Schelte Bron). Het bootpad op dev heeft een eigen taak (TASK-3480).

## 3. #715: eigen PR=-polling verstoort pyotgw op poort 25238

**Bevestigd in code.**
- `doTaskEvery60s()` stuurt `PR=M` (`OTGW-firmware.ino:310`, `queryOTGWgatewaymode()` `OTGW-Core.ino:600`).
- `addOTWGcmdtoqueue()` start een cyclus van 15 `PR=`-vragen na GW/GA/GB/SB/VR/TS/IT/OH/LA–LF (`OTGW-Core.ino:3138-3146`, één vraag per 3 s). Die cyclus draait ook bij boot.
- `PR=E` volgt elke 180 s als de PIC-temperatuursensor aan staat.
- `handleOTGW()` stuurt elke seriële byte ongefilterd door naar `OTGWstream` (TASK-1109, `OTGW-Core.ino:4935-4990`). Elk antwoord op een eigen commando bereikt dus de 25238-client. pyotgw matcht strikt op het commando dat het verwacht.

Dit is geen 1.7.11-regressie: PR=M-polling bestaat sinds 1.0. De melder vergelijkt met 0.10.3.

**Tweede, losstaande oorzaak: de "geplakte" regels.** `SimpleTelnet::_writeToClient()` (`SimpleTelnet_impl.tpp:212-223`) laat bij een korte TCP-write de staart van het chunk vallen en telt die als `tx_dropped`. Chunks hebben willekeurige grenzen, dus er vallen halve regels weg en je krijgt `MM: 0R00390000`. Zo'n write kan bovendien tot 1000 ms blokkeren (keep-alive-timeout) op een client die niet leegloopt. Bij ~17 KB vrije heap loopt de lwIP-sendbuffer snel vol.

**Voorstel (oplopend in impact).**
- **A. Kort, laag risico.** Zolang er een 25238-client verbonden is, de automatische polling pauzeren: PR=M, de 15-PR-cyclus na commando's van de client, en PR=E. pyotgw vraagt zelf PR=A/PR=M/GPIO op, en `handlePRresponse()` verwerkt die antwoorden toch al, omdat elke regel door `processOT()` gaat. De firmwarestatus blijft dus grotendeels actueel. Expliciete REST-triggers (`/api/v2/pic/settings`) blijven werken.
- **B. Structureel.** Antwoorden onderdrukken op commando's die de firmware zelf stuurde. De cmdqueue krijgt een origin-vlag. De passthrough wordt regel-bewust: bytes direct doorsturen, behalve als een regel begint met `XX:` en matcht op een intern openstaand commando dat niet ook door de client is gestuurd. Zo'n regel wordt tot het regeleinde vastgehouden en dan weggegooid. TASK-1109 (prompts zonder newline) blijft zo gerespecteerd.
- **C. Altijd, los van A/B.** Regel-atomisch droppen in de OTGWstream-passthrough: een regel die niet volledig past, in zijn geheel overslaan in plaats van halverwege afkappen.

Aanbeveling: A + C in 1.8.0. B alleen als blijkt dat pauzeren de statusweergave in de web-UI merkbaar veroudert. Verificatie: een pyotgw-client tegen een bench-unit, 30 min, met 0× "Unknown message in command queue" en `otgwstream_tx_dropped` stabiel. Hoort bij AC #1 en #2 van TASK-3444.

## 4. #711: daily auto-heal publiceert discovery voor nooit-geziene OT-ID's

**Bevestigd.** `OTGW-firmware.ino:403-416` roept dagelijks `markAllMQTTConfigPending()` aan (`MQTTstuff.ino:1682`). Die loopt alle 256 ID's met een tabelrij af en slaat alleen `OTGWdhwmeterid` en `OTGWpictempid` over. Dat gaat tegen JIT-discovery in (ADR-041/073). De melder ziet 186 van de 317 entiteiten permanent op `unknown`.

**Voorstel.** Een "gezien"-filter, maar zonder het nieuwe bitmap uit de issue. De firmware houdt al per richting bij welke ID's op de bus kwamen en bewaart dat op flash: `thermostatSentRead/Write` en `boilerAckedRead/Write` (`OTGW-Core.ino`, TASK-685/686/688). Een ID is "gezien" als één van die vier bits staat. Persistentie is hier een voordeel: ID's die alleen bij boot verschijnen (zoals ID 6) blijven ook na een herstart geldig. Pas het filter toe in de daily heal, met een parameter `markAllMQTTConfigPending(bool includeUnseen)`. De expliciete paden (REST republish, serieel `F`) blijven "alles". Pseudo-ID's (Dallas, S0, PIC, water meter, ≥ de faux-range) houden hun eigen regels.

Optionele vervolgstap: orphan-cleanup. Eenmalig, of na N dagen, een retained config van 0 bytes publiceren voor echte OT-ID's die niet gezien zijn (ADR-093-patroon). Zonder die stap blijven de 313 bestaande configs op bestaande installaties staan. Dat moet bewust gedoseerd: één ID per drip-tick, heap-gated.

## 5. #712: RBP-flags (ID 6) bereiken HA nooit

**Bevestigd.** `publishRBPFlagsState()` (`OTGW-Core.ino:2024`) publiceert alleen bij een binnenkomend ID 6-frame, niet retained. `requestMQTTRepublishAll()` (`:1435`) reset alleen de gates en wacht op busverkeer. Bij boot gaat de waarde uit vóórdat HA op de net-gepubliceerde JIT-config is geabonneerd. Dit raakt meer dan ID 6: alle "statische" ID's die een thermostaat alleen bij opstart leest (3, 15, 48/49, 125-127, afhankelijk van de thermostaat).

**Voorstel.** Een kleine cache per statisch ID (ID + 16-bit ruwe waarde, alleen voor een vaste lijst; ±30 B RAM) en één functie `republishCachedStaticIds()`. Die voert de waarde door hetzelfde decode/publish-pad als de PS=1-samenvatting (`publishPSSummaryFieldValue()` / de `case 6`-tak `OTGW-Core.ino:3843`), zodat er geen tweede publish-logica ontstaat. Aanroepen:
1. Op `homeassistant/status → online` (`MQTTstuff.ino:779`), na `requestMQTTRepublishAll()`.
2. Eén drip-tick (≥ 2 s) nadat de JIT-config van zo'n ID is gepubliceerd. Dit dekt de boot-race.

Retained publiceren (optie 3 uit de issue) raad ik af: dat wijkt af van het state-beleid (ADR-088) en laat na een ketelwissel verouderde waarden achter.

## 6. #708: `force_update` voor buitentemperatuur (feature)

Discovery wordt opgebouwd uit PROGMEM-tabellen (`MQTTstuff.h`, enums `HaStateClass`/`HaIcon`). Geen enkele rij zet `force_update` (1.x en dev). Een algemeen override-bestand met JSON-parsing op een ESP8266 met ~17 KB heap past niet bij ADR-146 (geen ArduinoJson) en de heap-marges. Voorstel als Robert het wil: een vlag per tabelrij `forceUpdate`, alleen voor de trage temperatuursensoren die SAT gebruikt (Toutside, eventueel Tr), achter een instelling die standaard uit staat. Nadeel: met de 60 s-heartbeat schrijft HA elke minuut een state-change naar de recorder. Workaround voor de gebruiker vandaag: een eigen `mqtt: sensor:` in HA-YAML op hetzelfde `stat_t` met `force_update: true`. De taak staat op milestone 2.1.0 en heeft `needs-maintainer-ok`: Robert beslist.

## Beslispunten voor Robert

1. **#710: hotfix 1.7.12 met variant A** (aanbeveling), of wachten op variant B in 1.8.0? A is klein, bewezen met een repro en herstelt het gedrag van 1.7.10 voor de paring. Gevolg: één regel in het log staat in een randgeval vóór zijn frame.
2. **#713 meenemen in dezelfde 1.7.12**? Aanbeveling: ja. Het is een port van de dev-fix met nauwelijks risico.
3. **#715: A + C** (polling pauzeren bij een verbonden 25238-client, regel-atomisch droppen) in 1.8.0, of meteen B? Aanbeveling: A + C.
4. **#711: filter op de bestaande persistente bus-bitmaps** plus een aparte, gedoseerde orphan-cleanup? Aanbeveling: filter in 1.8.0, cleanup als aparte taak.
5. **#708**: de kleine `forceUpdate`-vlag (standaard uit), of afwijzen met de HA-YAML-workaround?

Na zijn keuzes volgt per taak: AC's invullen, plan in de taak, red/green-test, bouwen met `./build.sh`, bench-run via de coordinator, en dan pas pushen naar `otgw-1.x.x`.

## Besluiten en stand (2026-12-18)

Robert, interactive, 20:17 UTC: "1. B in 1.7.13 / 2. Ja / 3. Alleen pauzeren en hele regels laten vallen in 1.7.12 / 4. Ja / 5. Kleine update."
Robert, interactive, 20:26 UTC: "Ik wil alles in 1.8.0". Er komen dus geen hotfixes 1.7.12/1.7.13; alles gaat in 1.8.0.

Lokale commits op `claude/1x-issues-triage` (basis `b4eb3758`, nog niet gepusht):

| Issue | Taak | Commit | Host-test (rood op v1.7.11, groen op fix) |
|---|---|---|---|
| #713 | TASK-3477 | `c3aeb069` | `tests/test_rest_command_format.py` |
| #715 A | TASK-3444 | `f1a47cd8` | `tests/test_pr_polling_stream_guard.py` |
| #715 C | TASK-3444 | `fd18b492` (+ SimpleTelnet `6a85bdf`, nog niet in de submodule-repo) | `tests/test_simpletelnet_whole_lines.py` |
| #710 B | TASK-3474 | `ff951699`, `dc96bd8c` | `tests/test_ot_pairing_deferred_lines.py` |
| #711 | TASK-3475 | `2eb2cff8` | `tests/test_discovery_daily_heal_seen.py` |
| #712 | TASK-3476 | `6f424af3` | `tests/test_rbp_flags_republish.py` |
| #708 | TASK-3222 | `b48603e5` | `tests/test_ha_force_update.py` |

Eindstand: `./build.sh --firmware --no-archive` exit 0 (779148 bytes flash, 53776 bytes globals), `evaluate.py --quick` 0 failed, alle 8 tests OK. Open per taak: de bench-AC (bench-tester), het antwoord op het GitHub-issue, en voor #711 de orphan-cleanup TASK-3577.
