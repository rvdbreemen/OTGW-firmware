# OTGW agentic werkplaats: technische naslag

> **Voor wie het precies wil weten.** Het leesbare verhaal over de mensen, het team en de routes staat in [`agentic-setup.md`](agentic-setup.md) en [`agentic-workflows.md`](agentic-workflows.md). Dit is de naslag erachter: regels, poorten, cijfers, tegenspraken en bevindingen, met een bron per uitspraak.

| | |
|---|---|
| Status | Bijgewerkte technische beschrijving. Vervangt de naslag met peildatum 2026-11-29 (`agentic-setup-reference-2026-11-29.md`, terug te vinden in de geschiedenis op commit `d26d7978b`) |
| Peildatum | 2026-12-21, `dev` @ `d7b640337`, firmware 2.0.0-beta.706 (vorige peildata: 2026-11-29, `dev` @ `0243dfbfc`, beta.503; 2026-11-15, beta.327; 2026-11-04, beta.79) |
| Taak | TASK-3655 (vorige versies TASK-3170, TASK-1984 en TASK-1624) |
| Leesbare versie | [`agentic-setup.md`](agentic-setup.md) en [`agentic-workflows.md`](agentic-workflows.md) (TASK-3653), en de Engelstalige webpagina [`agentic-setup.html`](agentic-setup.html). Beschreven op dezelfde dag; waar ze afwijken van deze naslag, staat dat in §13.6 |
| Platen | [Overzichtsplaat "architecture at a glance"](images/agentic-setup-overview.png) (downloads: [PDF](images/agentic-setup-overview.pdf), [PNG 5120 × 2880](images/agentic-setup-overview-2x.png), [SVG](images/agentic-setup-overview.svg)), [plaat A, de zones](images/agentic-setup-plate-a.png) en [plaat B, BlueFlame Bot](images/agentic-setup-plate-b.png), licht thema, Engelse labels; SVG-bronnen en generator in [`tools/agentic-plates/`](../../tools/agentic-plates/README.md) |
| Beeldbrief | [`agentic-setup-image-brief.md`](agentic-setup-image-brief.md): compositie en prompts voor een image generator |
| Taal | Lopende tekst Nederlands; alle diagrammen Engels (maintainer, 2026-11-15) |
| Opgesteld door | Claude (Cowork, cloudsessie) in opdracht van Robert (maintainer). Bijgewerkt op basis van de wijzigingen sinds de vorige peildatum, niet opnieuw geschreven; hoofdstuk 15 zegt wat wel en niet is nagelezen |
| Citaten | `pad:regel`, relatief aan de repo-root; een feit dat alleen uit de geschiedenis blijkt als `commit <hash>`. Taakbestanden staan bij hun eerste vermelding met volledig pad en daarna als `task-NNNN:regel`; alle volledige paden staan in §15.3. Spanningen heten `S<hoofdstuk>.<n>` (S7.3), bevindingen `F1`-`F36` (hoofdstuk 13) |

Dit document beschrijft hoe het OTGW-firmwareproject wordt ontwikkeld. Het behandelt:

- welke mensen en agents erbij betrokken zijn, en welke modelfamilies die agents gebruiken;
- langs welke kanalen informatie binnenkomt en naar buiten gaat, inclusief de externe bronnen die geraadpleegd worden;
- welke regels gelden, hoe ze in een sessie terechtkomen en hoe ze worden gehandhaafd;
- welke kennis wordt bijgehouden, waaronder de ADR-kit;
- welke poorten een wijziging passeert op weg naar testers en gebruikers.

Hoofdstuk 6 gaat in detail over BlueFlame Bot: de persona die Discord, GitHub en Tweakers bewaakt en per kanaal anders reageert.

Het document beschrijft wat er nu is, met bronvermelding. Waar de praktijk verder is dan de regels, staat dat er expliciet bij. Afwijkingen tussen bestanden staan als "spanningen" aan het eind van elk hoofdstuk, en de belangrijkste zijn samengevat als bevindingen in hoofdstuk 13. Wat sinds de vorige peildatum veranderde, staat in §1.1.

**Het project in vijf zinnen.** De OpenTherm Gateway (OTGW) zit tussen de kamerthermostaat en de cv-ketel of warmtepomp en leest en stuurt het OpenTherm-verkeer daartussen. Deze repo bevat de firmware voor de ESP32-S3 in de gateway: web-UI, MQTT, REST-API, Home Assistant-koppeling en een seriële brug (`CLAUDE.md:51`). Firmware 2.0 ondersteunt twee hardwareconfiguraties: de OTGW32, waarin de ESP32-S3 zelf OpenTherm spreekt (OT-Direct), en de OTGW Classic met een ESP32-S3-module, waarin een PIC-coprocessor met eigen firmware van Schelte Bron het protocol afhandelt; beide draaien op één image, `esp32-combo` (`CLAUDE.md:17`, `:28`, `:51`; `.claude/rules/discord.md:28`). SAT (Smart Autotune Thermostat) is een regelalgoritme dat begon als port van de Home Assistant-integratie van Alex Wijn; sinds 2026-11-21 is de eigen implementatie met de vastgelegde besluiten van Sergeant D (SAT-ontwerper) en Robert leidend en is Alex Wijns SAT een referentie (`.claude/rules/sat-ground-truth.md:6-15`). Bouwen, testen en publiceren gebeurt door een groep AI-agents rond één maintainer, en dat is het onderwerp van dit document.

**Leeswijzer.** Wie tien minuten heeft: hoofdstuk 1 en de platen in hoofdstuk 2 en 6. Wie de vorige versie kent: §1.1. Wie de bot wil begrijpen: hoofdstuk 6. Wie iets wil veranderen: hoofdstuk 8 (regels), 13 (bevindingen) en 14 (voorstellen en de open beslissingen voor Robert). De termen staan in hoofdstuk 3, de cijfers met hun meetwijze in hoofdstuk 12.

---

## 1. Kernpunten

De werkplaats is sinds eind november strenger en sneller geworden, en tegelijk ruimer in wat als bewijs telt. Meer regels zitten nu in scripts die weigeren, de instructies zijn meer dan gehalveerd, en er is één plek voor bewijs per build. Daar staan twee besluiten van december tegenover die een benchresultaat of een volle soak vervangbaar maken. De twaalf punten beschrijven de stand van 2026-12-21; §1.1 zet de wijzigingen op een rij.

1. **Een coördinerende sessie is het knooppunt; ontwikkelsessies draaien de cyclus** (hoofdstuk 5). De coördinator legt beslissingen aan Robert voor, geeft push-slots uit en start de publieke beta's. Ontwikkelsessies draaien `/implement-next-task` in een eigen worktree, en één bench-tester flasht als enige hardware (`CLAUDE.md:18-23`). `/check_otgw_issues` verdeelt het werk over vier andere rollen (`.claude/commands/check_otgw_issues.md:9-15`); de definities staan buiten de repo, in `roles.json` op de werkplek (F28).
2. **Het werk is verdeeld per model, en de review per risico** (§5.3). Sonnet implementeert. Reviewers volgen sinds 2026-12-11 een risicoklasse: A (SAT, PIC, OTA, beveiliging) krijgt een Opus-reviewer en een tweede lezer, B één Sonnet-reviewer, C geen. De hoofdsessie draait de poorten zelf; de Haiku-uitvoerder is vervallen (`.claude/skills/implement-next-task/SKILL.md:29-43`, `:214-221`).
3. **Bewijs heeft één vaste plek: het build ledger** (§7.2.1, nieuw 2026-11-29). Per build is er één bestand, en "a fact that is not in the ledger is not evidence" (`CLAUDE.md:22`; `docs/guides/agent-build-and-bench.md:63`). Een tweede lezer bekijkt de vastgelegde diff vóór de build. De ledgers staan buiten de repo, op één machine (F34).
4. **Mensen beslissen, agents voeren uit** (hoofdstuk 4). Robert beslist over scope, prioriteit, waivers en releases, Sergeant D over SAT-gedrag; testers leveren input en bewijs. Vijf acties zijn een harde stop met een ja per keer. Nieuw is een staande toestemming voor de GitHub Pages-push bij publieke beta's.
5. **Een SAT-vraag blokkeert niet meer zonder limiet** (§6.8, 2026-12-17). Antwoordt Sergeant D niet binnen 24 uur, dan beslist Robert of het eigen advies, vastgelegd als `SD-AUTO`; Sergeant D kan het corrigeren (`.claude/rules/sat-ground-truth.md:25`). De eigen implementatie met de vastgelegde besluiten blijft leidend; thermo-nova is sinds ADR-329 alleen nog geschiedenis (§9.9).
6. **BlueFlame Bot is de stem van de werkplaats, geen apart programma** (hoofdstuk 6). Publieke antwoorden in de supportkanalen gaan pas uit na een akkoord van de coördinator op de letterlijke tekst (`.claude/commands/check_otgw_issues.md:12`). Een alleen-lezende watcher meldt nieuwe Discord-berichten aan een sessie (`scripts/discord-watch.py`).
7. **De instructies zijn korter** (hoofdstuk 8). `CLAUDE.md` ging van 193 naar 87 regels; twee ADR-lijsten werden één zoekopdracht. De afgeleide teksten zijn niet allemaal meegegaan: de cyclusskill loopt op drie besluiten achter (F33).
8. **Er zijn zeven controles bijgekomen bij commit en push** (§7.4, §8.4). Pre-push doet er vijf, waaronder een mechanische poort op submodule-pointers, adressen en lokale paden. `adr-judge` staat weer aan, zonder LLM. CI leest dezelfde regels na de push. Let op: één controle gaat op 2026-12-23 vanzelf weigeren (F32).
9. **Publieke beta's rijden als trein** (§7.9). Vertrektijden 08:00, 13:00 en 18:00, binnen het venster van 07:00 tot 22:00 en met minstens 3 uur ertussen (`.claude/skills/beta-release-2x/SKILL.md:50-61`). Sinds de vorige peildatum verschenen er 16. Drie publicaties sinds eind november vielen buiten het venster (F35).
10. **Wat als bewijs telt, is ruimer geworden dan de regels zeggen** (F30, F31). Sinds 2026-12-17 mag gelande code in een gepubliceerde beta een ontbrekend benchresultaat vervangen, en op 2026-12-21 zijn twee soaks ingekort van 60 naar 15 minuten. Beide zijn besluiten van Robert; geen van de kernregels noemt ze.
11. **Remote telemetry van testers is een bron van bewijs** (hoofdstuk 9 en 11). De skill `dl-remote-telemetry` haalt gegevens op van units die ervoor kozen, en een "field proof" toetst een acceptatiecriterium tegen echte units. Wat langer duurt dan 60 minuten, hoort uit het veld te komen.
12. **Twee dingen vragen nu aandacht** (hoofdstuk 13). Beta.706 stond op 2026-12-21 om 23:32 niet in het updatekanaal, zodat gateways met een oudere beta hem niet aangeboden krijgen (F29). En de controle van punt 8 heeft een datum. Van de twintig oude open bevindingen is er één opgelost en zijn er twaalf deels opgelost; er kwamen er acht bij. Hoofdstuk 14 geeft de voorstellen en zeven open vragen voor Robert.

### 1.1 Wat veranderde sinds 2026-11-29

Er kwamen op `dev` 1.984 commits, 16 publieke beta's (beta.504 tot en met beta.706), 48 ADR's en 474 taakbestanden bij (§12.1). De tijdlijn toont wat de werkplaats zelf raakt.

```mermaid
timeline
  title Workshop changes between 2026-11-29 and 2026-12-21
  section Evidence
    Nov 29 : Build ledger is the single truth per build : Second read of the diff before the build
    Dec 2 : A waiver needs the maintainer's own words
    Dec 9 : Done gate for task files, warns only
    Dec 14 : A proof route per acceptance criterion
    Dec 17 : Field rule, landed code in a public beta may replace a bench result
  section Rules and knowledge
    Dec 3 : HTTPS rule split in inbound and outbound
    Dec 7 : ADR-329, thermo-nova is history
    Dec 11 : CLAUDE.md from 193 to 87 lines : Review by risk class : ADR judge on again, no LLM
    Dec 17 : 24 hour limit on SAT questions
  section Gates
    Dec 7 : Pre-push checks the bump per commit
    Dec 16 : Push hygiene in CI : Guard on submodule pointers
    Dec 19 : Mechanical push gate : Six compiler jobs and a second heavy slot
  section Releases and field
    Dec 10 : GitHub Pages push is part of every public beta : Field proof from remote telemetry
    Dec 16 : Release train at 08, 13 and 18 h : Soak cap of 60 minutes
    Dec 17 : This document lands on dev through PR 707
    Dec 21 : Soak waiver in the publish script : beta.694 and beta.706
```

| Datum | Wijziging | Gevolg voor de werkplaats | Bron |
|---|---|---|---|
| 2026-11-29 | Build ledger per build; tweede lezing van de vastgelegde diff | Bewijs staat op één plek en een fout wordt vóór de build gevonden | commits `af5b111a2`, `2ab89dd90`; `docs/guides/agent-build-and-bench.md:11-23`, `:59-76` |
| 2026-12-02 | Een waiver bestaat uit Roberts woorden, het criterium, het restrisico en een vervolgtaak | Een waiver is na te lezen | commit `2662b8019`; `CLAUDE.md:21` |
| 2026-12-03 | "No HTTPS" gesplitst in inkomend en uitgaand | F23 opgelost | commit `5cd6033dc`; `CLAUDE.md:24` |
| 2026-12-07 | Pre-push controleert de bump per commit; ADR-329 maakt thermo-nova historisch | Een rebase kan geen bump meer laten vallen; één referentie voor SAT | commits `31c978b3e`, `8dbc6179b` |
| 2026-12-09 | Done-poort en controle op verweesde testnamen, beide waarschuwend | De eerste blijft waarschuwen tot iemand hem omzet, de tweede weigert vanaf 2026-12-23 | commits `ec02d3980`, `cd29f443e`; F32 |
| 2026-12-10 | De Pages-push is een standaardstap van elke publieke beta; field proof op remote telemetry | De update in de web-UI ziet nieuwe beta's, mits de stap draait (F29) | commits `e2816410c`, `39730c625` |
| 2026-12-11 | Instructiedieet; reviewers per risicoklasse; `adr-judge` aan | Minder tekst per sessie; reviewwerk volgt het risico | commits `d6578c9db`, `94b5584a8`, `c4a6e6379`, `3e31bb8fd` |
| 2026-12-14 | Een bewijsroute per acceptatiecriterium; schrijven naar productie gaat vooraf naar Robert | Een onbewijsbaar criterium komt vóór de bouw boven tafel | commit `105503a32` |
| 2026-12-16 | Releasetrein; soakklassen en een bovengrens van 60 minuten; `push-hygiene.yml`; `/check_otgw_issues` herschreven | Vaste vertrektijden; de coördinator bouwt niet meer zelf | commits `87a0fb632`, `0f7d16879`, `c9ebbfb3b` |
| 2026-12-17 | 24-uursregel voor SAT-vragen; veldregel voor benchcriteria | Werk blijft niet liggen; de veldregel staat in geen regelbestand (F30) | commit `94d5c821c`; `task-3480:50` |
| 2026-12-19 | Mechanische pushpoort; zes compilerjobs en een tweede zware taak; taak en build noemen elkaar | Pushfouten worden lokaal gestopt; de skill noemt nog vier jobs (F33) | commits `405155925`, `ff5d6ec13`, `71e01a357` |
| 2026-12-21 | `--soak-waiver`; de build weigert als een library afwijkt van de vastgelegde versie; pointer van de OpenTherm-library toegestaan | Een ingekorte soak vraagt Roberts woorden; de skilltekst zegt nog dat het niet kan (F31) | commits `f0f6c6d42`, `173122112`, `5c378ab37` |

Wat niet veranderde: de harde stops, de regel dat alleen de bench-tester flasht, het aantal eigen agentdefinities (1) en Copilot-profielen (13), en de stabiele 2.0.0, die nog niet is uitgebracht.

---

## 2. Het geheel in één beeld

Drie platen en één diagram tonen de werkplaats als geheel. De overzichtsplaat zet alles op één blad, plaat A is de eenvoudigere kaart van de zones, plaat B (hoofdstuk 6) zoomt in op BlueFlame Bot. Alle drie dragen de peildatum 2026-12-21 in de kop; het zonediagram hieronder is de versie die in elke Markdown-weergave leesbaar is.

![Overview plate: OTGW agentic workshop, architecture at a glance](images/agentic-setup-overview.png)

*Overzichtsplaat "architecture at a glance" (2560 × 1440, [SVG](images/agentic-setup-overview.svg); kop: "as of 2026-12-21 · dev d7b640337 · firmware 2.0.0-beta.706"). Van boven naar beneden:*

- *Mensen en kanalen. Vijf groepen (eindgebruikers, alleen-lezen-leden, alpha-testers, Sergeant D, Robert) boven zes kanalen (Tweakers, GitHub, Discord-support, `#alpha-testing`, `#dev-sat-mqtt`, de DM met de maintainer). Rechts de matrix "who decides what", met de rij voor de publieke 2.x-beta als "max 1 per 3 h, 07-22 h" met de treintijden onder staande toestemming en de harde stops als "per-action yes via DM".*
- *Midden: BlueFlame Bot als "a persona, not a program", met links zijn drie bewakingslussen en rechts de spelregels, waaronder "English, Dutch in #nederlandse-ondersteuning", "OTGW32 may be named · no date, price, shop" en "SAT claim: our code + recorded decisions, cited". Daaronder de sessies (ontwikkellanes, coördinator, bench-tester, comms-sessie), de subagents per modelfamilie en de andere agents met hetzelfde kernblok.*
- *Links: de regellagen naast wat een wijziging echt tegenhoudt. Een gevuld schild met "REFUSES" is een poort die weigert (Claude-hooks, git-hooks, `evaluate.py`, scripts); "LOCAL ONLY", "AFTER PUSH", "JUDGEMENT" en "NO GATE" markeren tests, CI, review en afspraak. Onder het blok staat dat de harde stops in de repo conventie zijn.*
- *Rechts: de kennisbank met omvang (SAT-register en open vragen als privé-submodule), de ADR-kit met de vier poorten en het handhavingspad, waarin `adr-judge` in pre-commit sinds 2026-12-11 weer aanstaat, zonder LLM.*
- *Onder: de pijplijn van backlogtaak tot zip en ledger met onder elke stap wat hem laat weigeren, de vier producten (alpha-zip, beta 2.x, stable 2.x, 1.x LTS), de externe bronnen en de kerncijfers (706, 16 nieuwe publieke beta's, 47 checks, 599 Python-tests, 12 + 2 skills en commands, 9 workflows, 1.984 commits).*

*De cijfers op de plaat staan met hun meetwijze in hoofdstuk 12.*

![Plate A: reference wireframe of the agentic workshop](images/agentic-setup-plate-a.png)

*Plaat A, referentiewireframe in het lichte thema ([SVG](images/agentic-setup-plate-a.svg)). Bovenaan vier groepen mensen en zes kanalen; links kennis en regels (regels, ADR's en ADR-kit met "337 decisions · 10 binding", C4, het SAT-register als "private submodule · record first", de open vragen, Backlog.md, OpenWolf, graphify); in het midden de agentlaag met de vlam, acht skills en commands, de subagents en daaronder de comms-sessie ("BlueFlame · posts after GO"), de andere agents, het build ledger en de bench-tester; rechts de pijplijn in negen genummerde stappen; onderaan de externe kennis (waaronder "Alex Wijn SAT 5.x") en wat naar buiten gaat (beta 2.x als "train at 08 · 13 · 18 h"). De plaat tekent de subagents en de pijl "executes" naar de pijplijn bij de vlam; volgens de skill horen die bij de ontwikkelsessie die de cyclus draait (§5.3), zoals het diagram hieronder laat zien. Bedoeld als layoutbasis voor een image generator, zie [de beeldbrief](agentic-setup-image-brief.md). Plaat B over BlueFlame Bot staat aan het begin van hoofdstuk 6.*

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  M["PEOPLE<br/>end users · alpha testers<br/>Sergeant D, SAT designer · Robert, maintainer"]:::human
  K["CHANNELS<br/>Tweakers RSS · GitHub · Discord support<br/>#alpha-testing · #dev-sat-mqtt · DM"]:::ext
  BF(("BlueFlame Bot<br/>coordinator and comms session")):::bot
  DEV["DEVELOPER SESSIONS<br/>own worktree · run /implement-next-task"]:::agent
  SUB["SUBAGENTS<br/>Sonnet · Opus · advisor"]:::agent
  BT["BENCH TESTER<br/>the only one that flashes<br/>measurements run on the NAS"]:::agent
  OA["OTHER AGENTS<br/>Codex · Copilot · CI Claude"]:::agent
  KN["KNOWLEDGE AND RULES<br/>rules · ADRs and ADR kit · C4<br/>Backlog.md · OpenWolf · graphify"]:::store
  REG["SAT REGISTER AND QUEUE<br/>private submodule<br/>public files cite entry numbers only"]:::store
  EXT["EXTERNAL KNOWLEDGE<br/>OpenTherm matrix · OpenTherm spec<br/>Alex Wijn SAT 5.x as reference · toolchains<br/>remote telemetry from testers"]:::ext
  P["PIPELINE AND GATES<br/>task · plan · red to green · review<br/>second read · gates · bump · build<br/>bench · push · build ledger<br/>GitHub Actions CI on push"]:::gate
  O["WHAT SHIPS<br/>alpha zip · beta 2.x · stable 2.x · 1.x LTS"]:::ship
  M -->|"reports, feedback, decisions"| K
  M ==>|"Robert: instructions in the session"| BF
  K <-->|"watch and reply"| BF
  BF -->|"assigns tasks, relays bench requests and DM answers"| DEV
  DEV -->|"delegates"| SUB
  BF <-->|"reads rules, writes notes"| KN
  BF -->|"records decisions first"| REG
  DEV <-->|"reads rules, writes notes"| KN
  REG -.->|"rank 1 for SAT behaviour"| DEV
  EXT -.->|"consults"| BF
  DEV -->|"runs"| P
  BF -.->|"coordinates: GO, ledger, public beta"| P
  P <-->|"bench request and OK"| BT
  P ==>|"publishes"| O
  O ==>|"zips, announcements, notices to requesters"| K
  OA -.->|"own instruction file, same core block"| KN
```

De werkplaats bestaat uit zeven zones. **Mensen**, met een strikt verschil in zeggenschap (hoofdstuk 4). **Kanalen** waarlangs zij met de werkplaats praten (hoofdstuk 6 en 11). De **agentlaag**: een coördinerende sessie en een comms-sessie die als BlueFlame Bot naar buiten optreden, ontwikkelsessies met hun eigen subagents die de cyclus draaien, een aparte bench-tester die als enige hardware aanraakt, en andere agents (Codex, Copilot, CI-Claude) met een eigen instructiebestand en hetzelfde kernblok (hoofdstuk 5). Verder **kennis en regels** (hoofdstuk 8, 9 en 10), de **pijplijn met poorten** (hoofdstuk 7), de **externe kennis** (hoofdstuk 11) en **wat naar buiten gaat** (§7.8).

Drie dingen staan anders in beeld dan op 2026-11-29. De pijplijn heeft een vast punt voor bewijs gekregen, het build ledger, en een tweede lezer vóór de build (§7.2.1). Remote telemetry van testers is een bron van bewijs geworden naast de bench (hoofdstuk 9 en 11). En de aparte Haiku-uitvoerder is vervallen: de hoofdsessie draait de poorten zelf en leest de ruwe uitvoer (`.claude/skills/implement-next-task/SKILL.md:29-43`). Op plaat A staan kennis en regels links, de pijplijn rechts, de externe kennis linksonder en wat naar buiten gaat rechtsonder.

---

## 3. Definities

Dit hoofdstuk legt de projecteigen termen vast die de rest van het document gebruikt, in de betekenis die op 2026-12-21 geldt. Waar het project zelf een term definieert (`CLAUDE.md`, de regelbestanden onder `.claude/rules/`, skills, ADR's, scripts), volgt de definitie die bron en staat de vindplaats in de laatste kolom. Sinds de vorige peildatum (2026-11-29) zijn zes dingen veranderd die veel definities raken: het build-ledger is de enige plaats waar bewijs over een build telt (2026-11-29), `CLAUDE.md` is ingekort van 193 naar 87 regels en verwijst voor details naar gidsen en skills (2026-12-11), reviewers worden gekozen per risicoklasse (2026-12-11), de publieke beta vertrekt met een trein op drie snijtijden en elke soak is hoogstens 60 minuten (2026-12-16), een SAT-vraag wacht niet langer dan 24 uur op Sergeant D (2026-12-17), en thermo-nova is alleen nog geschiedenis (ADR-329, 2026-12-07). Termen die alleen in de praktijk bestaan en in geen regelbestand staan (de delegaties van Robert) zijn als zodanig gemarkeerd.

### 3.1 Begrippenkaart

De kaart verbindt de termen die het vaakst samen voorkomen. Oranje is een mens, petrol een agentrol, blauw de botpersona en de sessies die als bot spreken, amber een poort of mandaat, rood een harde stop, wit een bestand of register, grijs gestippeld een extern systeem, groen wat naar buiten gaat. Dezelfde kleuren gelden in alle diagrammen.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  MT["Maintainer"]:::human
  SD["SAT designer"]:::human
  TS["Testers and end users"]:::human

  BF["BlueFlame Bot<br/>Discord persona"]:::bot
  CO["Coordinator<br/>coordinating 2.0.0 session"]:::bot
  CM["Comms session<br/>named BlueFlame in skills"]:::bot
  DV["Developer session<br/>own lane and worktree"]:::agent
  BT["Bench-tester<br/>otgw-bench-tester"]:::agent

  TK[("Backlog task<br/>AC and DoD")]:::store
  NM["needs-maintainer-ok"]:::gate
  GT["Gates<br/>hooks, evaluate, tests"]:::gate
  HS["Hard stop<br/>explicit yes per action"]:::stop
  SM["Standing mandate<br/>one beta per 3 h, 07:00 to 22:00<br/>train at 08:00, 13:00, 18:00"]:::gate
  REG[("Decision register<br/>private submodule")]:::store
  ZIP["Alpha zip<br/>BlueFlame Build Bot webhook"]:::ship
  LED[("Alpha ledger<br/>posted or covered")]:::store
  BL[("Build ledger<br/>one file per build, only evidence")]:::store
  BETA["Public beta<br/>GitHub prerelease"]:::ship

  TS -->|"reports, captures"| BF
  BF -->|"change request"| NM
  NM -->|"released by"| MT
  CO ---|"speaks as"| BF
  CM ---|"speaks as"| BF
  CO -->|"question by DM"| MT
  MT -->|"explicit yes"| HS
  MT -->|"standing permission"| SM
  SD -->|"decisions recorded first"| REG
  REG -->|"drives"| TK
  DV -->|"works from"| TK
  DV -->|"commit and build"| GT
  DV -->|"bench request, copy to coordinator"| BT
  DV -->|"build and test lines"| BL
  BT -->|"bench and soak lines"| BL
  BL -->|"check --for publish"| BETA
  BT -->|"OK, ticks bench ACs"| DV
  DV -->|"push, then post"| ZIP
  ZIP -->|"tag posted"| LED
  CO -->|"keeps"| LED
  SM -->|"coordinator publishes"| BETA
  BETA -->|"notices and SAT change post"| CM
```

### 3.2 Rollen: mensen

De rollen zijn uitgewerkt in hoofdstuk 4; hier staat alleen de definitie met haar vindplaats.

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **Maintainer** | Robert: beslist over scope, prioriteit, waivers en releases, en legt samen met Sergeant D de SAT-besluiten vast. Open vragen gaan per Discord-DM via de coördinator. | `CLAUDE.md:18`, `:44`; `.claude/rules/sat-ground-truth.md:11` |
| **SAT-ontwerper** | Sergeant D: ontwierp SAT op papier, "stays the SAT designer and decides SAT behaviour". Zijn vastgelegde besluiten staan samen met die van Robert op rang 1 van de grondwaarheid (gewijzigd 2026-11-21). | `CLAUDE.md:18`; `.claude/rules/sat-ground-truth.md:8`, `:11` |
| **Alex Wijn** | Auteur van de SAT-integratie voor Home Assistant, de eerste implementatie van SAT in code. Onze firmware begon als port daarvan; zijn code is nu referentie, niet leidend (gewijzigd 2026-11-21). | `.claude/rules/sat-ground-truth.md:8`, `:15` |
| **Tester** | Alpha- of betatester die builds flasht en captures levert; levert input en bewijs, nooit besluiten. Een verzoek wordt een taak met het label `needs-maintainer-ok`. | `CLAUDE.md:18`; `.claude/commands/backlog_discord.md:21` |
| **Read-only lid** | Discord-lid dat één antwoord krijgt: "Changes go through Robert." | `docs/guides/discord-mcp-server.md:66-67` |
| **Eindgebruiker** | Melder in een supportkanaal, op GitHub of op Tweakers; bewaakt door `/check_otgw_issues`. | `.claude/commands/check_otgw_issues.md:29-31` |
| **Aanvrager** | Gebruiker of tester die een idee, feature of taak aandroeg. Krijgt bij publicatie één korte melding per release, op de plek waar hij het vroeg (staande opdracht van Robert, 2026-11-27). | `.claude/skills/beta-release-2x/SKILL.md:483`; `.claude/skills/release-2x/SKILL.md:229` |
| **People-bestand** | `.claude/discord-people.local.md`: namen, ID's en regels per persoon. Lokaal en gitignored; de repo bevat alleen het sjabloon. | `.claude/commands/backlog_discord.md:19`; `.gitignore:47`; `docs/guides/second-machine-setup.md:11` |

### 3.3 Rollen: agents en persona's

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **BlueFlame Bot** | De Discord-identiteit (botaccount) waaronder een Claude Code-sessie leest en schrijft, via de lokale `discord-mcp`-server. Geen programma met eigen logica: het gedrag staat in commands, skills en regelbestanden. Ook de genummerde DM-vragen aan Robert gaan onder deze naam ("BlueFlame Bot DM" in ADR-tekst). Zie hoofdstuk 6. | `docs/guides/discord-mcp-server.md:18`; `.claude/rules/discord.md:12`; `docs/adr/ADR-295-emergency-heap-recovery-drops-the-ws-clients-by-aborting-their-tcp-connections-instead-of-a-websocket-close-partly-supersedes-adr-107-action-1.md:123` |
| **BlueFlame** (als agentnaam) | In de release-skills en in `scripts/beta_publish.py` de naam van de comms-sessie: "The comms session (BlueFlame)", "BlueFlame does the Discord posting". Hetzelfde woord betekent dus het botaccount en één sessie (S3.3). | `.claude/skills/beta-release-2x/SKILL.md:483-484`; `scripts/beta_publish.py:26` |
| **BlueFlame Build Bot** | De webhook op `#alpha-testing` waarmee `scripts/discord-post-build.sh` de flash-zip post. Een aparte afzender naast het botaccount; de webhook-URL staat buiten de repo en wordt nooit afgedrukt. | `backlog/archive/tasks/task-1313 - Post-the-combo-flash-zip-to-alpha-testing-via-webhook-after-each-build.md:32`; `scripts/discord-post-build.sh:2`, `:9-11` |
| **Coördinator** (coördinerende 2.0.0-sessie) | De sessie die het knooppunt tussen sessies en maintainer vormt. Zij beheert het DM-kanaal met Robert, stempelt een interactief antwoord met `date`, krijgt elke build-aankondiging, kondigt build- en push-freezes af, geeft elke push een slot, krijgt een kopie van elke bench-aanvraag, keurt de tekst van een publiek antwoord goed, post het verslag in `#alpha-testing`, houdt het alpha-ledger en het STATUS-blok van het build-ledger bij, en start en publiceert de publieke beta. Haar runbook staat buiten de repo. Welke sessie de rol op de peildatum draagt: niet gevonden in de repo. | `CLAUDE.md:18-19`, `:44`, `:63`; `.claude/rules/discord.md:21-22`; `.claude/skills/beta-release-2x/SKILL.md:107-110`; `docs/guides/worktrees.md:19`; `docs/guides/agent-build-and-bench.md:68-69`, `:72`, `:122`; `.claude/commands/check_otgw_issues.md:10` |
| **Comms-sessie** | Eén eigenaar van het concept van de releasenotities en van de Discord-post, bijgewerkt na elke push. Sinds de staande opdrachten van 2026-11-27 ook eigenaar van twee stappen na elke release: de aanvragersmelding en het SAT-wijzigingsbericht. In taaknotities stelt zij ook de SAT-vragen aan Sergeant D en legt zij registerentries vast (hoofdstuk 6). In `/check_otgw_issues` heet zij sinds 2026-12-16 `BlueFlame Communication Officer`: zij post antwoorden aan melders na een "GO" van de coördinator en stelt als enige vragen aan Sergeant D. `CLAUDE.md` definieert de rol niet (S3.2). | `.claude/commands/check_otgw_issues.md:10`, `:13`; `.claude/skills/beta-release-2x/SKILL.md:117-118`, `:141-142`, `:483-484`; `.claude/skills/release-2x/SKILL.md:229-230`; `backlog/tasks/task-3039 - SAT-the-PWM-ON-time-counts-once-per-flame-on-phase-and-freezes-in-continuous-instead-of-resetting-entry-475-Sergeant-D.md:100`; `backlog/tasks/task-2993 - SAT-PWM-duty-always-with-the-live-flow-no-held-BT-entry-437-Sergeant-D.md:53` |
| **Bench-tester** (`otgw-bench-tester`) | De enige agent die een unit flasht (USB of OTA) en benchtests draait, sinds de directive van 2026-11-11; daarvoor heette hij `otgw-cycle`. Beheert elke hardware-unit "on the laptop", kiest de tests, legt het bewijs vast en vinkt de bench-AC's af. `.claude/agents/` bevat alleen `otgw-device-verify.md`: een agentdefinitie voor de bench-tester is niet gevonden in de repo. | `CLAUDE.md:23`, `:64`; `docs/guides/agent-build-and-bench.md:119-121`; `backlog/tasks/task-1826 - Process-one-bench-tester-agent-flashes-and-tests-every-unit-developers-request-it.md:23` |
| **Ontwikkelsessie** (developer) | Sessie die een taak implementeert: hosttests rood op de oude code en groen op de fix, `python evaluate.py --quick`, eigen bump, commit, een tweede lezing van de diff en een esp32-combo-build; daarna een bench-aanvraag aan de bench-tester en pas na het OK, met een slot van de coördinator, een push. | `CLAUDE.md:64`; `docs/guides/agent-build-and-bench.md:9`, `:11`, `:122` |
| **Hoofdsessie** | De sessie die `/implement-next-task` draait en elke stap aanstuurt: ontwerp, advisor-aanroepen, het eindoordeel over bewijs en elke Discord-post. Zij vraagt de bench-run aan "through the coordinator" en meldt aan "the coordinating session": hoofdsessie en coördinator zijn verschillende rollen. | `.claude/skills/implement-next-task/SKILL.md:9`, `:29-30`, `:261`, `:265` |
| **Subagent** | Door de hoofdsessie gestarte agent met een smalle opdracht: implementeren (`sonnet`) of reviewen naar risicoklasse. De `haiku`-runner voor de poorten is op 2026-12-11 vervallen: de hoofdsessie draait de poorten zelf en leest de ruwe uitvoer. Een subagent bumpt, commit en pusht niet. | `.claude/skills/implement-next-task/SKILL.md:33-36`, `:41-42`, `:197` |
| **Rolnaam** | Naam waarmee een sessie in taaknotities, ADR's en ledgers tekent, zoals `otgw-architect`, `otgw-dev`, `otgw-docs` en `otgw-bench-tester`. Sinds 2026-12-16 wijst `/check_otgw_issues` de stappen van de sweep aan rolnamen toe, en de gids noemt de namen voor de kolom `who` van het build-ledger. Een bestand dat alle rollen definieert is niet gevonden in de repo; `CLAUDE.md` noemt alleen de bench-tester. | `.claude/commands/check_otgw_issues.md:5-13`; `docs/guides/agent-build-and-bench.md:67`; `backlog/tasks/task-2955 - Repo-hygiene-clean-up-the-OTGW-firmware-repository-without-losing-anything.md:34`, `:38` |
| **Andere agents** | Codex (`AGENTS.md`) en GitHub Copilot (`.github/copilot-instructions.md`). Ze delen het AGENT-CORE-blok met `CLAUDE.md`; waar ze afwijken, wint `CLAUDE.md`. | `CLAUDE.md:15`; `tests/test_agent_core_block.py:3-7` |

### 3.4 Zeggenschap: stops, mandaten en labels

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **Harde stop** | Actie die Roberts expliciete ja voor die ene actie vraagt, als antwoord op een DM die actie en doel noemt: release, PIC flashen, push naar `main`, force-push, andermans PR mergen. Een algemeen "go on" telt niet. | `CLAUDE.md:18`, `:44` |
| **Staand mandaat** | Doorlopende toestemming met voorwaarden. Vier bestaan: push naar `origin/dev`, push naar `origin/otgw-1.x.x`, sinds 2026-11-14 de publieke 2.x-beta via `/beta-release-2x` in haar publicatievenster, en sinds 2026-12-10 de push van de Pages-branch (`gh-pages`) bij elke publieke beta, omdat de in-app-update anders de beta niet ziet. Een stabiele release houdt het ja per actie, ook voor Pages. | `CLAUDE.md:75`, `:18`; `docs/process/directive-changelog.md:29`; `.claude/skills/beta-release-2x/SKILL.md:317-322`; `.claude/skills/release-2x/SKILL.md:203-205` |
| **Publicatievenster** (gewijzigd 2026-11-27; vervangt het beta-slot van 08:00 en 20:00) | Hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00, en alleen met een kandidaat die zijn soak van 60 minuten heeft afgerond; een venster zonder gesoakte kandidaat vervalt. Uitzondering: een fix voor een publieke beta die units breekt of laat crashen mag meteen uit. De uurslots van 2026-11-25 en de 12-uursregel van 2026-11-02 (08:00 en 20:00) zijn vervangen. De tags van `beta.503`, `beta.629` en `beta.637` vielen na 22:00 (S3.18). | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:50-53`, `:98-99`; `docs/process/directive-changelog.md:32`, `:42`; `git for-each-ref refs/tags/v2.0.0-beta.*` |
| **Releasetrein** (directive 2026-12-16) | Binnen het venster vertrekt de publieke beta op drie snijtijden per dag: 08:00, 13:00 en 18:00. Een kandidaat die op een snijtijd klaar is met zijn soak gaat mee, een andere wacht op de volgende. Een spoedtrein is een publicatie buiten de snijtijden, geroepen door Robert, of door de coördinator bij een defect dat gebruikers raakt, met het bewijs in de notes. Hij houdt hetzelfde venster en dezelfde 3 uur aan. TASK-3465 staat nog op To Do: een controle op de snijtijden in het publicatiescript is er niet. | `.claude/skills/beta-release-2x/SKILL.md:54-61`; `docs/guides/agent-build-and-bench.md:72`; `backlog/tasks/task-3465 - Release-train-three-cut-times-per-day-for-the-public-beta-plus-an-urgent-train-on-request.md` |
| **Push-slot** (directive 2026-12-16) | Toestemming van de coördinator voor één push. Elke push vraagt er een, ook een push met alleen docs (Robert: "Nee, slot blijft"). `python scripts/push_check.py` drukt de cijfers voor een slotaanvraag af. `CLAUDE.md` noemt het slot niet (S3.21). | `docs/guides/agent-build-and-bench.md:110`, `:122` |
| **DM-standaard** (directive 2026-11-26) | DM is het standaardkanaal voor vragen aan Robert. Vraagt hij in de coördinatorsessie om interactief bevraagd te worden, dan geldt dat alleen voor die batch; de coördinator stempelt elk antwoord met `date` en noteert "interactive, HH:MM" naast zijn woorden. De standaard verandert niet. | `CLAUDE.md:19`; `.claude/rules/discord.md:39` |
| **Delegaties van Robert** (praktijk) | Vier uitspraken die de coördinator ruimte geven om taken te sluiten of zelf te beslissen: "Ask me only if you really can't do it yourself. You have my permission." (2026-11-15), "Je hebt mijn toestemming om zaken af te ronden" (2026-11-27), "Force them to done if needed, you have my permission to evaluate the options" (2026-12-10) en de harde regel van 2026-12-17 (zie Veldregel in §3.5). Alle vier staan alleen in taaknotities, niet in een regelbestand (S3.4). | `backlog/tasks/task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md:58`; `backlog/tasks/task-2986 - Move-the-bench-MQTT-broker-and-the-mqtt-job-from-the-laptop-to-the-NAS.md:40`; `backlog/tasks/task-1980 - OT-Direct-pinned-OpenTherm-library-to-the-fork-branch-fix-timer-wrap-upstream-PR-1-OTDMasterLine-workaround-removed.md:68`; `backlog/tasks/task-3480 - 2.x-boot-commands-such-as-C2-and-H2-are-skipped-by-the-alpha-only-boot-command-validator-GitHub-713-boot-path-only.md:50` |
| **`needs-maintainer-ok`** | Label op een taak die pas mag worden opgepakt na vrijgave door Robert. Het komt op wijzigingsverzoeken van testers; `/implement-next-task` slaat elke taak met dit label over. Op de peildatum dragen 32 actieve taken het label, waarvan 19 niet Done (hoofdstuk 12). | `CLAUDE.md:18`; `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:85`, `:120` |
| **Plan-checkpoint** | Het moment waarop het plan met Robert wordt gedeeld en op akkoord wacht. Binnen `/implement-next-task` vervangen een advisor-zelfreview en een melding in `#alpha-testing` die wachtstap. Harde stops blijven de cyclus stoppen. Een wijziging van hoe SAT de ketel regelt wacht op het OK van Sergeant D of op de 24-uursregel, en een AC dat een schrijfactie in productie vraagt gaat vóór de build naar Robert (TASK-3308). | `CLAUDE.md:36`, `:40`; `.claude/skills/implement-next-task/SKILL.md:19-25`, `:167-182`; `.claude/rules/sat-ground-truth.md:25-26` |
| **Freeze** (build of push) | Door de coördinator afgekondigde periode waarin niet gebouwd of gepusht wordt. Een lane pusht pas als de poorten en de afgekondigde freezes het toelaten. Rond een publieke beta schrijft de skill juist geen freeze voor: alleen de bench-unit wordt vastgehouden. | `CLAUDE.md:26`; `docs/guides/worktrees.md:19`; `.claude/skills/beta-release-2x/SKILL.md:131-132`, `:141` |
| **2.0.0-stabielpoort** (directive 2026-11-16; tekst herzien 2026-12-10) | De poort voor de stabiele 2.0.0 is `TASK-1740`; zij vervangt de eis van 2026-11-04 dat 2.0.0 wacht op veldvalidatie van SAT low-load. De criteria zijn op 2026-12-10 herschreven naar tien AC's: heap en REST 503, het updatepad, een volledige testronde, hardware, SAT, remote telemetry, 60 minuten soak op twee units, notes en handleiding, Roberts go, en een veldrij uit telemetrie. De taak staat op To Do, milestone 2.0.0; de stabiele 2.x is nog niet uitgebracht. | `docs/process/directive-changelog.md:30`, `:44`; `backlog/tasks/task-1740 - 2.0.0-stable-release-readiness-gate-Robert-2026-11-08-replaces-the-4-Nov-TASK-1412-gate-for-stable.md:6`, `:12`, `:21-45` |
| **SAT low-load naar 2.1.0** (directive 2026-11-16) | Het epic `TASK-1412` en zijn volledige poort verhuisden naar 2.1.0; 2.0.0 hield alleen `TASK-1412.24`, `TASK-1412.25` en het host-LL-contract. Op 2026-12-17 is het epic op Roberts order op Done gezet ("Epic 1412 naar done."); het taakbestand draagt milestone 2.1.0. | `docs/process/directive-changelog.md:30`, `:44`; `backlog/tasks/task-1412 - SAT-low-load-remediation-epic-ordered-implementation-bench-acceptance-and-field-proof.md:6`, `:16`, `:108` |

### 3.5 Werkeenheden en bewijs

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **Backlog-taak** | De eenheid van werk in Backlog.md (`TASK-NNN`). Elke wijziging begint met een taak. Lezen en schrijven gaat alleen via de `backlog`-CLI: nooit de MCP-server, nooit een directe bewerking van `backlog/tasks/*.md`. | `CLAUDE.md:20`, `:36`, `:38` |
| **AC / DoD** | Acceptatiecriteria en Definition of Done per taak. Een AC wordt alleen afgevinkt met bewijs uit de sessie die het produceerde: build-output, testrun, capture, screenshot. De bench-AC's vinkt de bench-tester af. | `CLAUDE.md:21`, `:23`, `:40` |
| **Oud-tegen-fix-bewijs** | Dezelfde reproductie faalt op de oude code en slaagt op de fix. Een groene run op alleen de fix is geen bewijs; een hosttest die de code nabouwt in plaats van aanroept, bewijst niets over die code. | `CLAUDE.md:21`, `:71` |
| **Build-ledger** (directive 2026-11-29) | Eén bestand per build, `OTGW-field-data/_builds/<build>.md`, buiten de repo: de enige waarheid over die build. Een soak, benchresultaat, test of waiver zonder regel erin is geen bewijs, en een andere binary dan de gesoakte vraagt een eigen soakregel of een waiverregel met Roberts woorden. Het logdeel is alleen aanvulbaar; de tijd komt van het script. Elke regel over een build noemt een taak en een gesloten taak noemt haar ledger (2026-12-19). Zeven dagen na publicatie gaat het naar het archief. | `CLAUDE.md:22`; `docs/guides/agent-build-and-bench.md:63-76`; `scripts/buildledger.py:2-14` |
| **Waiver** (gedefinieerd 2026-12-02) | Roberts eigen woorden, geciteerd in de Final Summary, samen met de tekst van het vrijgestelde AC, het risico dat blijft en een vervolgtaak of "none". Per open AC hoort er één vaste `Waiver AC<N>`-regel in het taakbestand. | `CLAUDE.md:21`; `docs/guides/backlog-cli.md:316-337` |
| **Done-poort** (TASK-3332) | Controle in de pre-commit-hook op taakbestanden die naar Done gaan met een open AC zonder waiverregel. Staat op waarschuwen (`ENFORCE = False`): de commit gaat door. | `.githooks/pre-commit:77-92`; `scripts/check_done_gate.py:24`, `:37` |
| **Veldregel** (praktijk; Robert, 2026-12-17) | "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." en "Bench test = Host test." Grens: zonder rode en groene test sluit een taak niet. Geciteerd in 52 bestanden onder `backlog/` (`git grep -l "Bench test = Host test\|harde regel" -- backlog`), in geen regelbestand (S3.26). | `backlog/tasks/task-3480 - 2.x-boot-commands-such-as-C2-and-H2-are-skipped-by-the-alpha-only-boot-command-validator-GitHub-713-boot-path-only.md:50` |
| **Bewijsroute** (TASK-3308, 2026-12-14) | Het plan noemt per AC hoe het bewezen wordt: hosttest, bench of een schrijfactie in productie. | `.claude/skills/implement-next-task/SKILL.md:167-172`; `docs/guides/pr-checklist.md:34` |
| **Tweede lezing** (besluit 2026-11-29, TASK-3172) | Een andere sessie leest de gecommitte diff vóór het buildslot, met een checklist van acht punten. Een bevinding met het merk Must wordt eerst verwerkt. | `docs/guides/agent-build-and-bench.md:11-21` |
| **Risicoklasse** (2026-12-11) | Bepaalt de review. A (SAT-regeling, PIC, locks en geheugen, OTA, security, migratie): één `opus` die weerlegt plus een tweede lezer. B (REST, MQTT, web-UI): één `sonnet` met één lens. C (docs, tests, bump, backlog): geen reviewer. Een lagere klasse vraagt een geciteerde reden. | `.claude/skills/implement-next-task/SKILL.md:214-221` |
| **Veldbewijs** (field proof, TASK-3387) | Oordeel over een build uit remote telemetry van units die daarvoor kozen: PASS, FAIL, INSUFFICIENT, REVIEW of SKIP. Een proef met een vaste lijst specificaties; het vinkt zelf geen AC af en vervangt de bench niet. | `.claude/skills/dl-remote-telemetry/FIELD-PROOF.md:3-9`, `:32-43` |
| **"Explain the number"** (directive 2026-11-20) | Ontwerpprincipe voor metingen. Vooraf: welke uitkomst verandert het besluit, en wat is de ruisvloer. Achteraf: wat begrenst het getal, uit tellers of een profiel van de run zelf, en wat het anders kan meten (fouten, overgeslagen of gecachet werk, code die niet draaide, een bench-artefact, ruis). Aantal runs, spreiding en begrenzer blijven bij het getal. | `CLAUDE.md:46`; `docs/process/directive-changelog.md:31` |
| **"Sequence verifiable units"** (directive 2026-11-20) | Ontwerpprincipe voor meerstapswerk: kleine eenheden die elk in een controleerbare toestand eindigen, en de volgende pas als de huidige groen is. De volgorde bewijst het werk: de falende test vóór de fix, de baseline vóór de behandeling. Elke commit staat op zichzelf. | `CLAUDE.md:47`; `docs/process/directive-changelog.md:31` |
| **Statusrapport** (directive 2026-11-26) | Een bericht dat "committed", "pushed" of "build started" zegt, citeert de uitvoer van `git rev-parse --short HEAD` of de eerste regel van het buildlog, genomen nadat het commando terugkwam, in dezelfde aanroep. Nooit rapporteren vanuit het plan. `scripts/assert-head.sh <hash>` controleert vóór BUILD START dat de aangekondigde hash HEAD is. | `CLAUDE.md:29`; `scripts/assert-head.sh:2-5` |
| **Citeerregel voor toegeschreven tijden** (directive 2026-11-26) | Elke tijd, datum of elk getal dat in een skill, ADR, registerentry of publieke post aan Robert of Sergeant D wordt toegeschreven, staat er letterlijk, met het bericht-ID. De tijd komt uit een REST-read-back of uit `date`, nooit uit het geheugen; een schatting heet `estimate, <who>`. | `.claude/rules/discord.md:33-39` |
| **Capture** | De diagnose-opname die een gebruiker draait met `capture-mqtt-debug.bat` of `.sh`: telnet, MQTT, browser, crashlog en ruwe OT-frames, met geheimen weggelakt. Sinds 2026-11-15 neemt de tool standaard alleen de eigen MQTT-topics van de gateway op (alles alleen met `--mqtt-all-topics`) en past de upload in één Discord-bijlage (grens 24 MB). Sinds 2026-12-10 staan de capturetools ook los bij elke betarelease. Zonder capture wordt een bug niet gefixt; voor het eigen systeem van de gebruiker gaat een capture boven de equipment matrix. | `scripts/otgw_capture.py:2-14`, `:86`, `:3597-3599`, `:4173-4177`; `CLAUDE.md:69`; `.claude/skills/beta-release-2x/SKILL.md:166-170`; `.claude/rules/discord.md:31` |
| **Poort** (gate) | Geautomatiseerde controle die een stap kan weigeren: de git-hooks in `.githooks/`, `python evaluate.py --quick` zonder nieuwe FAIL, `python scripts/run_tests.py`, en de weigercontroles van het postscript en van `scripts/beta_publish.py`. | `CLAUDE.md:25`, `:27`; `scripts/discord-post-build.sh:13-15`; `scripts/beta_publish.py:4-26` |
| **Git-hooks** | Vier hooks in `.githooks/`. `pre-commit`: weigert elke gewijzigde submodulepointer (`OTGW_GITLINK_ALLOW=1` alleen voor de pointercommit, TASK-3460), bumpcontrole, dubbel taak-ID, Done-poort (waarschuwt), en sinds 2026-12-11 standaard de declaratieve adr-judge zonder LLM (TASK-3398); het adr-suggest-advies staat uit. `commit-msg`: Pass 0 (registerpointer alleen met passend onderwerp, TASK-3493), Pass 1 (TASK-NNN vereist), Pass 1b (geen tijd in een `docs(adr)`- of `docs(skill)`-onderwerp die later is dan de auteursdatum), Pass 2 (taakbestand aanwezig). `pre-push`: zie hieronder. `post-checkout`: haalt submodules binnen in een nieuwe worktree. | `.githooks/pre-commit:15-30`, `:34-58`, `:60-75`, `:77-92`, `:101-106`, `:158-161`; `.githooks/commit-msg:39-57`, `:59`, `:105`, `:123`; `.githooks/post-checkout:2-6` |
| **Pre-push-hook** (vijf controles) | (1) taak-ID dat `origin/dev` al onder een andere naam heeft; (2) een firmwarecommit zonder eigen bump (TASK-3306); (3) tests die een verwijderde naam nog gebruiken, alleen waarschuwing tot 2026-12-23, daarna weigert de code vanzelf (F32) (TASK-3331); (4) prototype-hoisting bij gewijzigde `.ino` of `.h` (TASK-3494); (5) de mechanische pushpoort voor `dev`: submodulepointers, streepjes, unit-id's, IPv4-adressen, lokale paden en broncode in een docs-commit (TASK-3592). Geen controle kijkt naar een push naar `main` of een force-push. | `.githooks/pre-push:2-19`; `scripts/check_orphaned_test_refs.py:51` |
| **Bench** | De fysieke testunits aan de werkplek van de maintainer, beheerd door de bench-tester. Flashen gaat eerst over WiFi-OTA (app via de safeboot-updater, filesystem via `/update?cmd=100`); USB alleen als OTA niet kan. | `CLAUDE.md:23`, `:64`; `docs/guides/agent-build-and-bench.md:124-126`, `:148-149` |
| **Bench-aanvraag** (route gewijzigd 2026-12-16) | Het verzoek van een ontwikkelsessie om een benchrun, met de githash, het absolute artefactpad, het te controleren gedrag en het ledgerbestand. Volgens de gids gaat het rechtstreeks naar de bench-tester met een kopie aan de coördinator; `CLAUDE.md` en de skill zeggen nog "through the coordinator" (S3.21). | `docs/guides/agent-build-and-bench.md:122`; `CLAUDE.md:23`, `:64`; `.claude/skills/implement-next-task/SKILL.md:257`, `:265` |
| **Candidate-artefact** (directive 2026-12-16) | Een groen CI-artefact van een `lane/**`-branch dat de coördinator als kandidaat heeft gemerkt. De bench-tester mag het flashen en erover rapporteren zonder tussenkomst van de coördinator. De gids zegt zelf dat een CI-artefact van een lane-build nog niet standaard bestaat. | `docs/guides/agent-build-and-bench.md:123` |
| **NAS-bench** (directive 2026-11-21) | Alle metingen tegen een unit draaien als jobs op de NAS (`terradisk`), nooit op de laptop: telnetloggers, REST-pollers, MQTT-abonnementen, soaks, captures, A/B-reruns en browserchecks. De hulpmiddelen staan in `scripts/nas-bench/` (`bench.sh`, `uicheck.sh`) en de jobs overleven een herstart van de laptop. | `docs/guides/agent-build-and-bench.md:181-190`, `:236-241` |
| **Bench-broker** (eigenaar vastgelegd 2026-12-11) | `otgw-bench-mqtt`: de vaste MQTT-broker van de bench op de NAS. De container draait altijd, `otgw-bench-tester` is eigenaar en geen run start, stopt of verwijdert hem. Vóór de soakklok start controleert de bench-tester per unit dat zij `mqttconnected=true` meldt tegen deze broker en niet tegen de productiebroker; minstens 99 % van de health-samples moet dat tonen. | `docs/guides/agent-build-and-bench.md:167`, `:219-223`; `.claude/skills/beta-release-2x/SKILL.md:268` |
| **Soak en soakniveaus** (gewijzigd 2026-12-16) | Duurloop zonder herstart als poort. 15 minuten per taak op de bench, 60 minuten op de releasebuild van een publieke beta. Sinds 2026-12-16 is 60 minuten het maximum voor elke validatierun, ook voor de stabiele kandidaat; wat langer duurt komt uit remote telemetry van testerunits, als veldrij (TASK-3482). Waarom 60: het uurblok draait pas boven een uptime van 3600 s. `/release-2x` noemt nog meer dan 24 uur (S3.23). Alleen Robert kan de 60 minuten voor één publicatie inkorten (`--soak-waiver`, 2026-12-21; S3.22). | `.claude/skills/beta-release-2x/SKILL.md:68-71`, `:85-93`, `:382`; `.claude/skills/release-2x/SKILL.md:59-63`; `docs/guides/agent-build-and-bench.md:71` |
| **Soakklasse small** (TASK-3466, 2026-12-16) | 15 minuten voor een kandidaat die sinds de laatste volledige soak alleen web-UI-data, docs, tests, vertalingen en de bump wijzigt. De ledgerregel noemt klasse, reden en referentiebuild. Geldt nooit voor de binary van een publieke beta of stabiele release. | `.claude/skills/beta-release-2x/SKILL.md:72-84`; `docs/guides/agent-build-and-bench.md:71` |
| **Lane** | Een parallelle werklijn: een sub-branch voor echt parallel werk. Enkelvoudig werk commit direct op `dev`. Een lane wordt afgesloten zodra `git cherry origin/dev <branch>` laat zien dat het werk is geland: branch lokaal en remote weg, worktree weg. | `CLAUDE.md:26`, `:83`; `docs/guides/worktrees.md:13`, `:19-25` |
| **Worktree** | Een eigen git-werkmap per lopende sessie (`wt-<topic>`). Twee live sessies delen nooit een werkmap. Een achtergebleven map verhuist naar `RvdB/OTGW-worktree-leftovers/` en wordt niet blind verwijderd. Een nieuwe worktree krijgt zijn submodules van de `post-checkout`-hook. | `CLAUDE.md:26`; `docs/guides/worktrees.md:25`, `:37`, `:45`; `.githooks/post-checkout:2-6` |
| **Build-lock** | Machinebrede vergrendeling in `build.py`: één build tegelijk over alle sessies en worktrees, hoogstens 6 compilerjobs (sinds 2026-12-19, TASK-3590), op `dev` alleen `esp32-combo`. Naast de build mag één testronde draaien zolang de processortijd onder 60 % en het vrije geheugen boven 16 GB blijft. De skill en de changelog noemen nog 4 jobs (S3.24). Bouwen gaat alleen via `build.bat` of `./build.sh`. | `CLAUDE.md:63`; `docs/guides/agent-build-and-bench.md:7` |

### 3.6 Versies, lijnen en distributie

Twee sporen delen dezelfde tag. Het alpha-spoor post na elke firmwaretaak een zip in `#alpha-testing`; het beta-spoor publiceert binnen het venster een GitHub-prerelease. Het eerste diagram toont de begrippen van het alpha-spoor, het tweede de tijdlijn van een publieke beta rond het publicatiemoment T.

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  C["Firmware commit"]:::agent
  B["Prerelease bump<br/>bin/bump-prerelease.sh"]:::gate
  T["Tag<br/>_VERSION_PRERELEASE"]:::store
  Z["Flash zip<br/>esp32-combo"]:::store
  P["discord-post-build.sh<br/>refuses stale or duplicate tag"]:::gate
  W["BlueFlame Build Bot<br/>#alpha-testing"]:::bot
  PT[("published-tags.txt<br/>published-posts.tsv")]:::store
  L[("Alpha ledger<br/>posted or covered")]:::store
  R["Public beta<br/>GitHub prerelease, #beta-testing"]:::ship

  C --> B --> T --> Z --> P --> W
  P -->|"append on success"| PT
  PT --> L
  T -->|"git log -G"| L
  T -->|"publish window"| R
```

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  D["All day<br/>notes draft kept current"]:::bot
  T75["T-75 compose<br/>release docs inside the candidate commit, pushed to dev"]:::agent
  T70["T-70 to T-62<br/>build that release commit"]:::agent
  T62["T-62 flash<br/>bench unit, soak starts"]:::agent
  SK["60 min soak<br/>MQTT connected, no restart"]:::gate
  PUB["T publish, a cut time of the train<br/>tag, draft, Pages push, verify, publish"]:::ship
  BP["beta_publish.py<br/>verdict, sha256 and Pages gates"]:::gate
  N1["Notices to requesters"]:::bot
  N2["SAT change post<br/>#dev-sat-mqtt"]:::bot

  D --> T75 --> T70 --> T62 --> SK --> PUB
  BP -.->|"runs phases 4 to 5"| PUB
  PUB --> N1
  PUB --> N2
```

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **Lijnen** | `dev` is de 2.x-lijn (alleen ESP32-S3, async en FreeRTOS). `otgw-1.x.x` is de 1.x-onderhoudslijn (ESP8266). `main` is de laatste publieke release en wordt alleen in de releaseflow gepusht. `release/2.x` is de stabiele 2.x-lijn (besluit 2026-11-01) en merget nooit als geheel terug naar `dev`. | `CLAUDE.md:17`, `:75`; `docs/process/directive-changelog.md:28`; `.claude/skills/release-2x/SKILL.md:35-36` |
| **OTGW32** (gewijzigd 2026-11-22 en 2026-11-27) | De OpenTherm Gateway OTGW32: een van de twee ondersteunde hardwareconfiguraties voor firmware 2.0, naast de OTGW Classic met een ESP32-S3-module. Mag publiek bij naam genoemd worden; een verkoopdatum, prijs of winkel die Robert niet gaf, wordt nooit genoemd. Het oude verbod om het bord publiek te noemen is vervallen. | `CLAUDE.md:17`, `:28`; `.claude/skills/beta-release-2x/SKILL.md:40-43` |
| **Stille hardwarelancering** (2026-11-27) | Noemen van de OTGW32 mag in docs en op GitHub, maar er komt geen Discord-aankondiging van de hardwarelancering tot Robert dat zegt. Staat in het regelbestand, de gids en de skill, niet in het AGENT-CORE-blok (S3.6). | `.claude/rules/discord.md:5`; `docs/guides/discord-mcp-server.md:70`; `docs/process/directive-changelog.md:34` |
| **Alpha-tag** (prerelease-tag) | De waarde van `_VERSION_PRERELEASE` waaraan een tester zijn build herkent; op `dev` nu `2.0.0-beta.N`. Elke commit die `src/OTGW-firmware/**` of `src/libraries/**` raakt, draagt een eigen bump via `bin/bump-prerelease.sh`; de pre-commit-hook controleert dat en de pre-push-hook per gepushte commit opnieuw. Elke tag op `dev` wordt gepubliceerd (directive 2026-10-29). | `CLAUDE.md:25`, `:83`; `docs/guides/versioning-policy.md:5`, `:36`; `.githooks/pre-commit:32-47`; `.claude/rules/discord.md:18` |
| **Build-stempel** | Wijzigingen die een build zelf in `version.h` en `version.hash` zet. Geen bump: terugzetten. Het postscript negeert ze bij zijn controle op een schone `src/`. | `.claude/skills/implement-next-task/SKILL.md:287-288`; `scripts/discord-post-build.sh:13-14` |
| **Alpha-zip** | `build/OTGW-firmware-esp32-combo-*-flash.zip`, de complete flashset van één build. Het postscript weigert als de githash van de zip niet HEAD is, als `src/` niet schoon is of als de zip groter is dan 10 MB. | `scripts/discord-post-build.sh:5`, `:13-15`; `docs/guides/agent-build-and-bench.md:58` |
| **Gedekte tag** (covered) | Een tag zonder eigen zip, die meelift op de volgende geposte zip; die post en zijn `-m`-regel noemen elke gedekte tag. | `.claude/rules/discord.md:20`; `scripts/alpha_ledger.py:15-16` |
| **Published-tags** | `published-tags.txt` en `published-posts.tsv` in `%LOCALAPPDATA%\OTGW-capture`, machinebreed gedeeld door elke worktree en sessie. Eén tag per geposte build; het script weigert een al gepubliceerde of niet-nieuwere tag. | `scripts/discord-post-build.sh:63-79`, `:143`; `docs/guides/second-machine-setup.md:13-14` |
| **Alpha-ledger** | `.claude/alpha-build-ledger.local.md` in de hoofd-dev-tree, gitignored, met de hand bijgehouden door de coördinator: welke tag is gepost of gedekt. Vóór elke post vergeleken met `git log -G"_VERSION_PRERELEASE"`; herbouwbaar met `scripts/alpha_ledger.py`. | `.claude/rules/discord.md:21-22`; `scripts/alpha_ledger.py:2-16`; `docs/guides/second-machine-setup.md:12` |
| **Alpha-track en publieke beta** | Elke firmwaretaak houdt haar eigen `2.0.0-beta.N`-bump en haar zip in `#alpha-testing` (alpha-track). Alleen de release in het venster krijgt een GitHub-prerelease (`--latest=false`) en een post in `#beta-testing`. Sinds de vorige peildatum verschenen 16 publieke beta-tags, `beta.504` tot en met `beta.706`; in totaal zijn het er 63 (hoofdstuk 12). | `.claude/skills/beta-release-2x/SKILL.md:62-64` |
| **T-75, kandidaatcommit en releasecommit** (gewijzigd 2026-11-25) | T is het publicatiemoment. Op T-75 stelt de coördinator de release samen en pusht de kandidaatcommit direct naar `dev`. De release-docs (notes, CHANGELOG, README-link) gaan ín die commit, vóór de build: geen docs-only releasecommit erbovenop, geen tweede build en geen tweede soak. De tag komt op die commit, niet op HEAD; de gesoakte binary is de gepubliceerde binary (sha256 gelijk). Dezelfde skill beschrijft voor `beta_publish.py` een docs-only releasecommit na de soak (S3.7). | `.claude/skills/beta-release-2x/SKILL.md:103-105`, `:119-128`, `:373` |
| **`beta_publish.py`** | Eén commando voor Phase 4 tot 5 van de beta-skill: preflight, soakverdict (PASS, minstens 60 minuten), buildbestanden en sha256, Pages-manifest klaarzetten, body, tag, SHA256SUMS, draft, Pages-push met controle, publiceren, opnieuw downloaden, tweede Pages-controle, rapport. Het zet de capturetools als losse assets klaar, weigert een stabiele tag en weigert Pages terug te zetten naar een oudere beta. Een echte run vraagt `--yes-publish` en twee eerdere dry runs. Het script post niets op Discord. | `scripts/beta_publish.py:2-36`, `:52-54`; `.claude/skills/beta-release-2x/SKILL.md:324-332` |
| **Release notes in gewone taal** (directive 2026-11-27) | Structuurregel voor de beta-notes: eerst een korte kop in gewone taal, dan "Which builds are in this beta", dan "What is new, in plain words": elke zichtbare toevoeging, wijziging en fix in één tot drie zinnen die een huiseigenaar begrijpt. TASK-nummers alleen als "(ref: TASK-NNN)", geen functie-, bestands-, ADR- of protocolnamen; interne zaken in één regel met een telling. | `.claude/skills/beta-release-2x/SKILL.md:174-184`; `docs/process/directive-changelog.md:33` |
| **Aanvragersmelding** (staande opdracht 2026-11-27) | Na publicatie krijgt elke aanvrager één kort bericht per release, op de plek van zijn vraag: wat veranderde, wat wel en niet geverifieerd is, en de releaselink. Eigenaar: de comms-sessie; een ledger buiten de repo voorkomt dubbele meldingen. | `.claude/skills/beta-release-2x/SKILL.md:483`; `.claude/skills/release-2x/SKILL.md:229` |
| **Dry run vóór de go** (stabiele release) | Optionele Phase 3b van `/release-2x`: de productiecommit lokaal bouwen en benchen zonder push of tag. Na Roberts go gaat exact dezelfde commit door, met een sha256-controle per asset; elke gewijzigde commit betekent opnieuw bouwen en benchen. | `.claude/skills/release-2x/SKILL.md:142-148` |
| **Watermerk** | Tijdstempelbestand `.claude/*_last_checked.txt` waarmee een command bepaalt wat nieuw is en of een run kan worden overgeslagen. `/backlog_discord` gebruikt `discord_backlog_last_checked.txt`; `/check_otgw_issues` gebruikt `discord_`, `github_` en `tweakers_last_checked.txt`. | `.claude/commands/backlog_discord.md:10`, `:16`; `.claude/commands/check_otgw_issues.md:19`, `:32`; `.gitignore:74-78` |

### 3.7 Regels en kennis

De grootste verschuiving in dit blok is de SAT-grondwaarheid. Het diagram toont de rangorde van ADR-292; de pijlen onderaan tonen wat een vergelijking met de referentie oplevert.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3

  SD["SAT designer"]:::human
  MT["Maintainer"]:::human
  R1[("Rank 1<br/>recorded decisions<br/>private submodule docs/sat/decisions")]:::store
  R2[("Rank 2<br/>our SAT implementation<br/>SAT sources, SAT ADRs, firmware-sat-spec.md")]:::store
  R3[("Rank 3<br/>OpenTherm specification, application notes, field data")]:::store
  R4["Reference, not leading<br/>Alex Wijn SAT latest 5.x<br/>other-projects/SAT-develop, thermo-nova-spec.md"]:::ext
  CMP["Comparison rule<br/>facts, pros and cons, recommendation"]:::gate
  PUBF["Public files<br/>entry numbers only, never quotes"]:::gate
  MSG["SAT change post after each release<br/>#dev-sat-mqtt"]:::bot

  SD -->|"corrections and decisions"| R1
  MT -->|"SAT decisions"| R1
  R1 -->|"decision wins, code is a bug"| R2
  R2 --> R3
  R3 --> R4
  R4 -->|"reason to look"| CMP
  CMP -->|"put to"| SD
  R1 -.->|"referred to by number"| PUBF
  R2 -->|"what shipped"| MSG
  MSG --> SD
```

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **AGENT-CORE-blok** | Het blok kernregels tussen de markers `AGENT-CORE START` en `END`, woordelijk gelijk in `CLAUDE.md`, `AGENTS.md` en `.github/copilot-instructions.md`. Een test bewaakt de gelijkheid; wijzigen gebeurt in alle drie tegelijk. Sinds 2026-11-29 telt het 13 punten: "Build ledger" is nieuw. | `CLAUDE.md:12-30`; `tests/test_agent_core_block.py:1-11`; commit `af5b111a2` |
| **Regelbestand** | Bestand onder `.claude/rules/`; er zijn er vijf (geteld met `ls .claude/rules/`). Drie zonder `paths:`-frontmatter laden in elke sessie (SAT ground truth, Discord, OpenWolf), twee alleen bij het lezen of bewerken van bestanden onder bepaalde paden (firmware-coding, navigation). `CLAUDE.md` noemt `openwolf.md` niet (S3.12). **Gewijzigd op 2026-12-22 (TASK-3464):** ook de regels voor SAT en Discord laden nu op pad; alleen OpenWolf laadt nog in elke sessie. | `CLAUDE.md:87`; `.claude/rules/firmware-coding.md:1-6`; `.claude/rules/navigation.md:1-6` |
| **Directive** | Gedateerde uitspraak van de maintainer die een regel wordt. Het overzicht van geldende en vervangen directives is `docs/process/directive-changelog.md`: 24 rijen onder "Directives in force" en 12 onder "Replaced directives" (hoofdstuk 12). De changelog is niet volledig: onder meer de DM-standaard, het build-ledger, de releasetrein, de soakgrens en de bench-route hebben geen eigen rij (S3.17, → zie S8.1). | `CLAUDE.md:87`; `docs/process/directive-changelog.md:8-35`, `:37-52` |
| **Binding ADR** | Architectuurbesluit op patroonniveau met een geautomatiseerde poort in `evaluate.py` of `tests/` (ADR-080). De frontmatter `binding: true` is de bron van waarheid en `gate:` noemt de poort. Sinds 2026-12-11 staat er geen lijst meer in `CLAUDE.md`, alleen een verwijzing naar dat veld; `tests/test_adr_governance.py` faalt juist als er weer nummers in het blok staan. Ongewijzigd: 12 ADR-bestanden dragen `binding: true`, waarvan ADR-122 en ADR-124 de status Superseded hebben, dus 10 gelden (`grep -l '^binding: true' docs/adr/ADR-*.md`). | `CLAUDE.md:57`; `tests/test_adr_governance.py:164-176`; `scripts/adr_governance.py:91-95` |
| **Structurele ADR** | Architectuurbesluit dat bij review wordt gecontroleerd, zonder geautomatiseerde poort. De lijst in `CLAUDE.md` is op 2026-12-11 vervallen; de indeling staat in ADR-080. | `docs/adr/ADR-080-binding-adr-rules-must-have-a-ci-gate.md:66` |
| **`rest_max_inflight`** (ADR-300, 2026-11-26) | De grens voor gelijktijdige API-calls die het apparaat zelf meldt in `GET /api/v2/health`. De web-UI houdt hoogstens dat aantal calls in de lucht, en 2 als het apparaat niets meldt. ADR-300 vervangt ADR-165 (vaste grens 2). | `CLAUDE.md:24`; `docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:10-11`, `:135`; `docs/process/directive-changelog.md:48` |
| **ADR-kit** | Claude Code-plugin voor het schrijven, linten en bewaken van ADR's. `/adr-kit:context <topic>` gaat vooraf aan een architectuurwijziging; `/adr-kit:adr` schrijft een ADR. Een ADR gaat alleen van Proposed naar Accepted door vier poorten (Completeness, Evidence, Clarity, Consistency) en is daarna onveranderlijk: vervangen, niet bewerken. | `CLAUDE.md:57`, `:59`; `.claude/adr-kit-guide.md:13`, `:42-47`; `.claude/settings.json:121-122` |
| **Enforcement-blok** | Optionele sectie `## Enforcement` aan het eind van een ADR: een JSON-blok dat `bin/adr-judge` leest. Declaratieve regels worden tegen de diff gecontroleerd; `llm_judge: true` laat een model de diff tegen de Decision-tekst beoordelen als de LLM-pass aan staat. Een ADR zonder blok slaat de judge stil over. In de pre-commit-hook van dit project draait die judge sinds 2026-12-11 weer standaard, alleen declaratief: `llm_enabled` staat op false (TASK-3398). | `.claude/adr-kit-guide.md:58-60`, `:80-81`; `.githooks/pre-commit:101-106`; `docs/adr/.adr-kit.json:26` |
| **Grondwaarheid (SAT, ground truth)** (gewijzigd 2026-11-21, ADR-292 vervangt ADR-196) | De rangorde voor SAT-gedrag: (1) de vastgelegde correcties en besluiten van Sergeant D en de SAT-besluiten van Robert; (2) onze SAT-implementatie met de SAT-ADR's en `docs/sat/firmware-sat-spec.md`, waarbij een besluit wint van afwijkende code en die code een bug is; (3) de OpenTherm-specificatie, de application notes en velddata van testers; (4) als referentie, niet leidend: Alex Wijns SAT. Elke uitspraak citeert `file:line` en is in de huidige sessie geopend. | `.claude/rules/sat-ground-truth.md:6`, `:10-15`, `:18`; `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:4`, `:10-11` |
| **thermo-nova** (gewijzigd 2026-12-07) | De branch `releases/thermo-nova` van Alex Wijns SAT, waarvan commit `7beaaf5` (2026-03-18) het startpunt van onze port was. Volgens ADR-329 alleen nog geschiedenis: geen rang, geen referentie, en de vastgepinde kopie wordt niet hersteld. `docs/sat/thermo-nova-spec.md` beschrijft `7beaaf5` en is historisch; oudere citaten op die commit blijven geldig. Resten: `tests/test_thermo_nova_pin.py` leest nog de verdwenen kopie en slaat over (TASK-3296), en de titel van `thermo-nova-spec.md` zegt nog "ground truth" (S3.11). | `.claude/rules/sat-ground-truth.md:8`, `:15`; `docs/adr/ADR-329-the-sat-reference-is-the-latest-alexwijn-sat-5-x-release-the-pinned-thermo-nova-7beaaf5-copy-and-thermo-nova-spec-md-are-historical-only-amends-adr-292.md`; `tests/test_thermo_nova_pin.py:2-7`; `docs/sat/thermo-nova-spec.md:1` |
| **Referentie-implementatie: Alex Wijns SAT 5.x en `SAT-develop`** (gewijzigd 2026-11-28) | Vergelijkingen gebruiken Alex Wijns laatste 5.x-release. De lokale kopie is `other-projects/SAT-develop/` op de commit in haar `UPSTREAM_COMMIT` (release 5.1.0 = `9c2fad9`); de mapnaam is historisch. Verversen gebeurt alleen met opzet, in één commit die tag en commit vastlegt. `docs/sat/alex-sat-5.1.0-delta.md` beschrijft wat 5.1.0 anders doet dan `7beaaf5`. `evaluate.py --quick` waarschuwt als de kopie ontbreekt en faalt als haar commit van de regel afwijkt (TASK-3040). In deze checkout is `other-projects` niet uitgecheckt. | `.claude/rules/sat-ground-truth.md:15`, `:28`; `docs/process/directive-changelog.md:18`; `docs/sat/alex-sat-5.1.0-delta.md:1-5`; `.claude/rules/navigation.md:21`, `:28`, `:49` |
| **Vergelijkingsregel** (2026-11-21) | Verwijst Sergeant D naar thermo-nova of naar Alex Wijns SAT, dan is dat een reden om die code te bekijken, geen grondwaarheid. Hij krijgt de feitelijke verschillen, de voor- en nadelen en een aanbeveling; de vergelijking volgt het bewijs in beide richtingen. Een geclaimd verschil wordt pas gepubliceerd nadat een tweede lezer beide citaten heeft geopend. | `.claude/rules/sat-ground-truth.md:21`, `:27` |
| **Beslisregister** (pad gewijzigd 2026-11-21) | `docs/sat/decisions/sergeant-d-corrections.md`: één genummerde entry per correctie of besluit, vastgelegd in dezelfde sessie en vóór de wijziging waartoe het leidt. Oude entries worden nooit herschreven. Het oude pad `docs/sat/sergeant-d-corrections.md` is vervallen; het bestand bestaat niet meer op HEAD. | `.claude/rules/sat-ground-truth.md:11`, `:23`; `CLAUDE.md:28`; commit `0c59f2db0` |
| **Privé-submodule `docs/sat/decisions`** (directive 2026-11-21) | Het register en de open-vragenwachtrij staan in de privérepo `OTGW-sat-decisions`, gemount als submodule; een van de 4 submodules van de repo. Publieke bestanden, commits, ADR's en Discord-posts verwijzen naar entries op nummer en citeren ze nooit. In een checkout zonder toegang is de map leeg en is het aantal entries niet te meten (hoofdstuk 12). Het hoogste nummer dat publieke bestanden op HEAD noemen is 691. | `.claude/rules/sat-ground-truth.md:12`; `.gitmodules:10-13` |
| **Open-vragenwachtrij** (pad gewijzigd 2026-11-21) | `docs/sat/decisions/open-questions.md`: de SAT-vragen voor Sergeant D met de status queued, asked, answered of dropped. Eén vraag per Discord-bericht, in het tempo van zijn aanwezigheid. Een open vraag blokkeert de implementatie hoogstens 24 uur (volgende rij). | `.claude/rules/sat-ground-truth.md:25` |
| **24-uursregel** en **SD-AUTO** (directive 2026-12-17, entry 678) | Een SAT-vraag die langer dan 24 uur op Sergeant D wacht, wordt zonder hem besloten: met Roberts antwoord als hij er een geeft, anders met ons eigen advies uit de vraag. Het besluit krijgt een eigen entry met een id `SD-AUTO-YYYYMMDD-NN`, Sergeant D hoort de uitkomst, en zijn latere antwoord wint. Vervangt "an open question blocks the implementation, never a guess". | `.claude/rules/sat-ground-truth.md:25-26`; `docs/process/directive-changelog.md:35`, `:41` |
| **SAT-wijzigingsbericht** (staande opdracht 2026-11-27) | Na elke beta en stabiele release één post aan Sergeant D in `#dev-sat-mqtt`: de nummers van zijn entries die in deze release zijn doorgevoerd, wat de firmware nu doet (voor en na, in gewone taal), wat wel en niet getest is, en welke beta het draagt. Alleen wat werkelijk in de build zit. Eigenaar: BlueFlame. | `.claude/skills/beta-release-2x/SKILL.md:484`; `.claude/skills/release-2x/SKILL.md:230` |
| **Remote telemetry** (dev, vóór 2.0.0) | Diagnose-opname die een unit met PSRAM naar een server van de maker stuurt, uit tot de gebruiker ja zegt. Voor een bord zonder PSRAM blijft de capture de route. `/dl-remote-telemetry` haalt een tijdvenster van één unit op; die data blijft lokaal en gaat nooit naar Discord of de repo. | `docs/guides/remote-telemetry.md`; `.claude/skills/dl-remote-telemetry/SKILL.md:8-16` |
| **Taalregel Discord** (gewijzigd 2026-11-21) | Antwoorden in het Engels, antwoord eerst, met de echte `<@ID>`-mention; in `#nederlandse-ondersteuning` altijd in het Nederlands. | `CLAUDE.md:28` |
| **Equipment matrix** | De OpenTherm Gateway-matrix van Schelte Bron (auteur van de PIC-firmware), opgebouwd uit OTmonitor-logs van gebruikers. Sinds de directive van 2026-11-11 de eerste bron bij elke vraag of een ketel of thermostaat werkt. "Best effort, not a guarantee"; ontbreekt een model, dan volgt een captureverzoek. | `.claude/rules/discord.md:26-31` |
| **C4-documentatie** | `docs/c4/`: context, componenten en code per onderdeel. Bepaalt welk component welke code bezit; wie dat niet kan noemen, leest eerst `docs/c4/c4-context.md`. | `CLAUDE.md:51`; `.claude/rules/navigation.md:10` |
| **OpenWolf** (taakverdeling gewijzigd 2026-12-11) | Contextlaag in `.wolf/`. De hooks houden `anatomy.md` (bestandsindex) en `memory.md` zelf bij; agents bewerken die niet met de hand. Vóór codegeneratie leest een agent `do-not-repeat.md`; `cerebrum.md` (lessen en voorkeuren) wordt op verzoek doorzocht. `buglog.json` telt op HEAD 259 entries. `CLAUDE.md:5` noemt nog de oude leesplicht (S3.25). | `.wolf/OPENWOLF.md:7`, `:12-13`, `:17`, `:21`; `.claude/rules/openwolf.md:6-8`; `.claude/settings.json:17`, `:60`, `:70`, `:82` |
| **graphify** | Kennisgraaf van `src/` voor structuurvragen (`graphify query`, `path`, `explain`). Vult de C4-leesregels aan en vervangt ze niet. | `CLAUDE.md:87` |

### 3.8 Spanningen

Leidend is steeds `CLAUDE.md` met zijn regelbestanden (`CLAUDE.md:15`), tenzij de rij iets anders zegt.

| # | Spanning | De ene kant | De andere kant |
|---|---|---|---|
| S3.1 | **"Coördinator" heeft geen eigen definitie.** De rol draagt DM-kanaal, freezes, ledger en beta-publicatie, maar bestaat alleen als verwijzing in losse regels. | "by Discord DM (via the coordinator)"; "through the coordinator" (`CLAUDE.md:18`, `:44`) | geen sectie of agentbestand dat de rol beschrijft: niet gevonden in de repo; `CLAUDE.md:87` noemt geen bestand ervoor, en het runbook van de coördinator staat buiten de repo (`docs/guides/agent-build-and-bench.md:72`) |
| S3.2 | **"Comms-sessie" heeft vaste stappen, maar geen regel.** Het onderdeel "wie de beta start" uit de vorige versie is opgelost: de coördinator start en publiceert zelf (`.claude/skills/beta-release-2x/SKILL.md:107-110`; `scripts/beta_publish.py:26`). → zie S6.1 | "The comms session (BlueFlame) owns this step" (`.claude/skills/beta-release-2x/SKILL.md:483`) | `CLAUDE.md` noemt de rol niet: niet gevonden in `CLAUDE.md:12-30`; alleen `/check_otgw_issues` geeft haar taken (`.claude/commands/check_otgw_issues.md:10`, `:13`) |
| S3.3 | **"BlueFlame" betekent twee dingen.** → zie S6.2 | "The bot posts as **BlueFlame Bot**" (`docs/guides/discord-mcp-server.md:18`) | "Owner: BlueFlame" voor een sessie (`.claude/skills/beta-release-2x/SKILL.md:484`), sinds 2026-12-16 ook `BlueFlame Communication Officer` (`.claude/commands/check_otgw_issues.md:10`) |
| S3.4 | **De delegaties van Robert staan in geen regelbestand.** → zie S4.1 | "Ask me only if you really can't do it yourself" en de afrondwaiver van 2026-11-27, de toestemming van 2026-12-10 en de veldregel van 2026-12-17, alleen in taaknotities (`task-1919:58`; `task-2986:40`; `task-1980:68`; `task-3480:50`) | Robert beslist over waivers (`CLAUDE.md:18`); de changelog heeft voor geen ervan een rij (`docs/process/directive-changelog.md:8-35`) |
| S3.5 | **"DM-standaard" staat naast "nooit interactief".** Het kernblok laat een interactieve batch toe; dezelfde `CLAUDE.md` verbiedt elders elke interactieve vraag. → zie S4.15 | "When Robert asks in the coordinator session to be asked interactively, that applies to that batch only" (`CLAUDE.md:19`) | "never as an interactive CLI question" (`CLAUDE.md:18`, `:44`) |
| S3.6 | **"OTGW32 publiek noembaar" tegenover de stille lancering.** Beide gelden samen; het kernblok noemt de beperking niet. → zie S8.25 | "may be named in public" (`CLAUDE.md:28`) | "may be named in docs and on GitHub, no Discord announcement of the hardware launch until Robert says so" (`.claude/rules/discord.md:5`) |
| S3.7 | **"T-75" heeft twee beschrijvingen.** Niet eenduidig: Phase 0 van de skill zet de release-docs in de kandidaatcommit; Phase 6.1 van dezelfde skill (`.claude/skills/beta-release-2x/SKILL.md:428-429`), de changelog-rij de tags van beta.451, beta.452, beta.496 en beta.503, en sinds 2026-12-16 de draaivolgorde voor `beta_publish.py` ("push the docs-only release commit", regel 373) kennen een docs-only release-commit. De praktijk van beta.635 tot beta.637 volgt die tweede vorm. Dit document leest Phase 0 als leidend en legt dat aan Robert voor (S7.5; hoofdstuk 14, vraag 6). → zie S8.24 | "docs-only release commit at T-75" (`docs/process/directive-changelog.md:32`) | "no docs-only release commit on top of the candidate" (`.claude/skills/beta-release-2x/SKILL.md:104-105`) |
| S3.8 | **"Harde stop" telt vijf of vier acties.** → zie S4.3 | vijf, met "merging someone else's PR" (`CLAUDE.md:18`) | vier: "PIC flash, release, push to `main` and force-push" (`CLAUDE.md:40`) |
| S3.9 | **"Alpha-tag" heet alpha, maar is nu een beta-nummer.** → zie S7.7 | "Every alpha tag on `dev` is published" (`.claude/rules/discord.md:18`) | "its own `2.0.0-beta.N` bump and its #alpha-testing zip (alpha track)" (`.claude/skills/beta-release-2x/SKILL.md:62-63`) |
| S3.10 | **`main` heeft twee definities.** Opgelost in `CLAUDE.md` (2026-12-11, commit `94b5584a8`): de zin over de 1.x-lijn is daar weg. De stabiele skill draagt hem nog. | "`main` is the latest public release" (`CLAUDE.md:17`, `:75`) | "Stays the 1.x stable line until 1.x is end-of-life" (`.claude/skills/release-2x/SKILL.md:27`) |
| S3.11 | **"Grondwaarheid" is omgedraaid, maar oude tekst staat er nog.** Grotendeels opgelost: ADR-329 (2026-12-07) maakt thermo-nova historisch en `analyze-capture` vraagt nu een citaat van onze implementatie of een besluit (`.claude/skills/analyze-capture/SKILL.md:62-65`). → zie S5.17 en S9.24. De rang-1-bron is in een publieke checkout niet leesbaar. → zie S9.17 | onze implementatie op rang 2, Alex Wijns SAT als referentie (`.claude/rules/sat-ground-truth.md:13`, `:15`) | "comparison with thermo-nova and the firmware" (`.claude/commands/backlog_discord.md:20`); "That thermo-nova code is the ground truth" (`docs/sat/firmware-sat-spec.md:8`); titel "thermo-nova, ground truth" (`docs/sat/thermo-nova-spec.md:1`); de pintest noemt ADR-196 (`tests/test_thermo_nova_pin.py:6-7`, → zie S8.30) |
| S3.12 | **`CLAUDE.md` mist een regelbestand in zijn opsomming.** → zie S8.14 | vier regelbestanden genoemd (`CLAUDE.md:87`) | `.claude/rules/openwolf.md` bestaat en laadt in elke sessie |
| S3.13 | **De bench-tester heeft een naam maar geen definitie; rolnamen evenmin.** → zie S7.10 en S5.7 | "Only the bench-tester agent (`otgw-bench-tester`) flashes a unit" (`CLAUDE.md:23`) | `.claude/agents/` bevat alleen `otgw-device-verify.md` |
| S3.14 | **"Freeze" bestaat als begrip, de beta-skill schrijft er geen voor.** → zie S5.9 | "announced freezes" (`CLAUDE.md:26`) | "No dev freeze"; "No push freeze" (`.claude/skills/beta-release-2x/SKILL.md:131`, `:141`) |
| S3.15 | **De watermerken staan in `.gitignore` en zijn toch getrackt.** → zie S6.19 | `.claude/discord_last_checked.txt`, `github_` en `tweakers_last_checked.txt` staan in `.gitignore:76-78` | dezelfde drie bestanden zijn getrackt (`git ls-files .claude`) |
| S3.16 | **Het pushmandaat definieerde "build verifies" met een verboden commando.** Opgelost (2026-12-11, commit `94b5584a8`): `CLAUDE.md:75` zegt alleen nog "the build verifies". → zie S7.1 en S8.8 | opgelost | opgelost |
| S3.17 | **De directive-changelog definieert de vraagroute nog interactief.** → zie S8.1 | "Open questions go to Robert interactively" (`docs/process/directive-changelog.md:26`) | "DM is the default channel" (`CLAUDE.md:19`) |
| S3.18 | **"Publicatievenster" tegenover de tags van `beta.503`, `beta.629` en `beta.637`.** De skill is leidend; de publicatietijd zelf staat niet in de repo. → zie S4.21 en S7.6 | "published 07:00 to 22:00" (`.claude/skills/beta-release-2x/SKILL.md:50-52`) | tags op 2026-11-28 22:48:27, 2026-12-12 22:50:17 en 2026-12-17 00:51:09 (`git for-each-ref refs/tags/v2.0.0-beta.*`) |
| S3.19 | **"Bench-broker" had twee definities.** Opgelost (2026-12-11, commit `baef22def`, TASK-3417): één vaste container met de bench-tester als eigenaar (`docs/guides/agent-build-and-bench.md:167`, `:219-223`). → zie S7.16 | opgelost | opgelost |
| S3.20 | **"OTGW32 noembaar" tegenover oude verboden in de docs-skill.** De directive van 2026-11-27 is leidend (`docs/process/directive-changelog.md:34`). → zie S5.18 en S7.23 | "may be named in the README, manuals and release notes" (`.claude/skills/update-docs-2x/SKILL.md:41`); `CLAUDE.md:28` | "no OTGW32" en een grep op `OTGW32` in de notes (`.claude/skills/update-docs-2x/SKILL.md:213`, `:219`, `:239`); doel "OTGW32=0" (`scripts/docs-scope-2x.sh:124-125`) |
| S3.21 | **"Bench-aanvraag" en "pushmandaat" hebben sinds 2026-12-16 twee routes (nieuw).** De nieuwste uitspraak van Robert staat in de gids. → zie S5.23 | "the bench request goes straight to the bench-tester", met kopie aan de coördinator; elke push vraagt een slot (`docs/guides/agent-build-and-bench.md:122`) | "request a bench run through the coordinator" (`CLAUDE.md:64`, `:23`); de staande pushtoestemming noemt geen slot (`CLAUDE.md:75`) |
| S3.22 | **"Soak-waiver" bestaat niet en bestaat wel (nieuw).** `beta.694` ging op 2026-12-21 na 15 minuten uit op Roberts woorden voor die ene keer; `beta.706` kreeg dezelfde dag ook 15 minuten. | "No soak waiver" en "takes 60 min and nothing else" (`.claude/skills/beta-release-2x/SKILL.md:97`, `:88`) | `--soak-waiver "<his words>"` (`.claude/skills/beta-release-2x/SKILL.md:382`; `scripts/beta_publish.py:200-202`; `backlog/tasks/task-3637 - Public-beta-2.0.0-beta.694.md:28`) |
| S3.23 | **De soak vóór een stabiele release heeft twee lengtes (nieuw).** Leidend: de latere uitspraak van 2026-12-16. | "The cap is 60 minutes for every validation run, also for the stable candidate" (`.claude/skills/beta-release-2x/SKILL.md:85`) | "the long run of more than 24 h on the final candidate" (`.claude/skills/release-2x/SKILL.md:59-60`; ook nog `.claude/skills/beta-release-2x/SKILL.md:70`) |
| S3.24 | **De build-lock kent 6 of 4 compilerjobs (nieuw).** Leidend: `CLAUDE.md:63` en `docs/guides/agent-build-and-bench.md:7`. | "at most 6 compiler jobs" (`CLAUDE.md:63`) | "at most 4 jobs" (`.claude/skills/implement-next-task/SKILL.md:198`), "max 4 jobs" (`docs/process/directive-changelog.md:23`), `OTGW_BUILD_JOBS=4` (`.claude/skills/beta-release-2x/SKILL.md:242`; `.claude/skills/release-2x/SKILL.md:156`) |
| S3.25 | **De leesplicht van OpenWolf spreekt zichzelf tegen (nieuw).** | "Check .wolf/cerebrum.md before generating code. Check .wolf/anatomy.md before reading files" (`CLAUDE.md:5`) | beide lezen is niet verplicht; wel `do-not-repeat.md` (`.wolf/OPENWOLF.md:7`, `:12-13`; `.claude/rules/openwolf.md:6-7`) |
| S3.26 | **"Done" vraagt sessiebewijs, de veldregel van 2026-12-17 niet altijd (nieuw).** → zie S4.23 | "Tick an acceptance criterion only with evidence from the session that produced it" (`CLAUDE.md:21`) | "Dan bewijst de code in het veld het" en "Bench test = Host test" (`task-3480:50`), alleen in taaknotities |

Vervallen sinds de vorige versie: de `haiku`-runner als vaste subagent (`.claude/skills/implement-next-task/SKILL.md:33-36`, `:197`), de lijsten van binding en structurele ADR's in `CLAUDE.md` (`CLAUDE.md:57`), de broker die per soakrun werd gestart (`docs/guides/agent-build-and-bench.md:167`), en "an open question blocks the implementation" zonder tijdslimiet (`docs/process/directive-changelog.md:41`).

---

## 4. Mensen, rollen en zeggenschap

Mensen beslissen, agents voeren uit. Twee personen hebben beslismacht: Robert (maintainer) over scope, prioriteit, waivers en releases, en Sergeant D (SAT-ontwerper) over SAT-gedrag (`CLAUDE.md:18`). Sinds 2026-11-21 is daarbij vastgelegd wat als SAT-waarheid geldt: onze eigen implementatie met de vastgelegde besluiten van Sergeant D én Robert is leidend, en de SAT van Alex Wijn is alleen nog referentie (`CLAUDE.md:18`; `.claude/rules/sat-ground-truth.md:6-15`). Sinds 2026-12-17 wacht een SAT-vraag nog hoogstens 24 uur op Sergeant D; daarna beslist Robert of ons eigen advies, en Sergeant D kan dat altijd herzien (`.claude/rules/sat-ground-truth.md:25`). Alle anderen leveren input en bewijs. Vijf acties zitten op slot en vragen per keer Roberts expliciete ja; daarnaast lopen vier staande mandaten waarbinnen de agents zonder vraag doorwerken.

Dit hoofdstuk beschrijft wie wat mag en hoe een besluit wordt gevraagd en vastgelegd. De Discord-mechaniek erachter (kanalen, sweeps, antwoordregels, de vraag-en-antwoordcyclus met Sergeant D, de meldingen na een release) staat in hoofdstuk 6.

### 4.1 De rollen in één beeld

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  subgraph DECIDE["Decision power"]
    R["Robert, maintainer<br/>scope, priority, waivers, releases<br/>and his own SAT decisions"]:::human
    SD["Sergeant D, SAT designer<br/>SAT behaviour"]:::human
  end
  subgraph INPUT["Input and evidence, no decisions"]
    T["Testers<br/>feedback, captures, logs"]:::human
    EU["End users and contributors<br/>issues, PRs, forum posts"]:::human
    RO["Read-only members<br/>no effect on the bot"]:::human
  end
  subgraph UPSTREAM["External sources, read only"]
    AL["Alex Wijn, author of the SAT integration<br/>latest 5.x release, reference only"]:::ext
    SB["Equipment matrix maintainer<br/>boiler and thermostat support"]:::ext
  end

  C["Coordinator session<br/>speaks as BlueFlame Bot"]:::bot
  BL["Backlog task"]:::store
  REG["SAT decision register<br/>private submodule, rank 1"]:::store
  LAB{"needs-maintainer-ok"}:::gate

  R ==>|"decision by DM"| C
  SD ==>|"decision in channel"| C
  C -->|"record first"| REG
  R ==>|"SAT decision, own entry"| REG
  T -.->|"change request"| LAB
  EU -.->|"feature request"| LAB
  EU -.->|"bug report or PR"| BL
  LAB -->|"Robert releases"| BL
  RO -.->|"request, answered once"| C
  AL -.->|"compared, never leading"| C
  SB -.->|"checked before answering"| C
  C -->|"work for agents"| BL
```

Een dikke lijn is een besluit van een mens, een gestippelde lijn is input. Geen enkele lijn uit het blok "Input and evidence" bereikt de backlog als uitvoerbaar werk zonder een poort of een triageregel. Robert heeft een eigen dikke lijn naar het register, en de lijn van Alex Wijn loopt niet naar het register maar naar de vergelijking die de agents voor Sergeant D maken (§4.4).

### 4.2 De rollen

| Rol | Wie | Zeggenschap | Bron |
|---|---|---|---|
| **Maintainer** | Robert | Beslist over scope, prioriteit, waivers en releases. Geeft elke harde stop per actie vrij. Accepteert ADR's: een agent maakt alleen een Proposed ADR, "never self-accepted". Keurt het masterplan voor werk over beide lijnen goed. Zijn SAT-besluiten staan sinds 2026-11-21 naast die van Sergeant D op rang 1 van de grondwaarheid (gewijzigd 2026-11-21). | `CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:159-160`; `docs/guides/worktrees.md:68-78`; `.claude/rules/sat-ground-truth.md:11` |
| **SAT-ontwerper** | Sergeant D | "Sergeant D stays the SAT designer and decides SAT behaviour." Een wijziging van hoe SAT de ketel regelt wacht op zijn OK, sinds 2026-12-17 hoogstens 24 uur; zijn latere antwoord wint altijd. Elke correctie of elk besluit van hem wordt eerst vastgelegd, dan gebouwd. Een taak aanmaken uit zijn melding mag; builds worden hem niet aangekondigd, maar sinds 2026-11-27 krijgt hij na elke beta één bericht over wat er in SAT veranderde (mechaniek in hoofdstuk 6). | `.claude/rules/sat-ground-truth.md:8`, `:23`, `:25-26`; `.claude/commands/backlog_discord.md:20`; `.claude/skills/beta-release-2x/SKILL.md:484` |
| **Auteur van de SAT-integratie** | Alex Wijn | Geen beslisrol in dit project. Hij zette het ontwerp van Sergeant D als eerste om in code; onze firmware begon als port daarvan. Zijn code staat nu op rang 4: "Reference, not leading", op de laatste 5.x-release (directive 2026-11-28). Een kanaal of procedure om hem iets te vragen is niet gevonden in de repo: gaten gaan naar Sergeant D. Ook zijn oude thermo-nova-code is geen referentie meer (ADR-329, 2026-12-07). | `.claude/rules/sat-ground-truth.md:8`, `:15`, `:19` |
| **Testers** | de alpha-testers uit het lokale people-bestand, "and any other regular test user" | Input en bewijs, nooit besluiten. Een wijzigingsverzoek wordt een taak met het label `needs-maintainer-ok`. Hun bewijs (captures, logs) mag een bestaande taak verifiëren en sluiten, en hun velddata valideert onze SAT-implementatie. | `CLAUDE.md:18`; `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:120-124`; `.claude/rules/sat-ground-truth.md:22` |
| **Read-only leden** | vermeld in het people-bestand | Niets wat zij schrijven leidt tot code, een taak, een build, een registerentry of een andere botactie. Vraagt zo iemand iets, dan volgt één keer "Changes go through Robert." met Roberts mention, plus een melding in de sessiesamenvatting. | `.claude/commands/backlog_discord.md:22` |
| **Eindgebruikers** | melders op GitHub, in de Discord-supportkanalen en op Tweakers | Een GitHub-issue of -PR wordt een backlog-taak: een bugmelding of PR krijgt prioriteit `high`, een feature-verzoek, voorstel of vraag krijgt `needs-maintainer-ok`. De sweep `/check_otgw_issues` volgt sinds 2026-12-16 dezelfde indeling: een bug krijgt prioriteit `high` en wordt pas geanalyseerd met een capture, een feature of vraag krijgt `needs-maintainer-ok` en één DM-vraag aan Robert. | `.claude/skills/implement-next-task/SKILL.md:51-54`, `:82-88`; `.claude/commands/check_otgw_issues.md:36-38`, `:45` |
| **Externe bijdragers** | auteurs van een PR | Hun PR wordt gereviewd, getest en zo nodig gebencht. Mergen blijft Roberts beslissing, per PR. Bij elke publieke stable komen nieuwe bijdragers in `CONTRIBUTORS.md`, geteld uit GitHub- en Discord-activiteit (Robert, 2026-11-20). Zeven commits sinds de vorige peildatum dragen naast Claude een menselijke co-auteur (`git log --no-merges --format='%(trailers:key=Co-Authored-By,valueonly)' 0243dfbfc..HEAD`), en twee commits hebben een externe auteur. | `.claude/skills/implement-next-task/SKILL.md:77-79`, `:93-98`; `.claude/skills/release-2x/SKILL.md:107` |
| **Beheerder van de equipment-matrix** | Schelte Bron, auteur van de PIC-firmware | Geen rol in het project zelf. Zijn matrix is de eerste bron bij elke vraag of een ketel of thermostaat werkt. Zij is "best effort, not a guarantee"; een capture van de gebruiker gaat voor. | `.claude/rules/discord.md:26-31` |

Wie tester of read-only lid is, staat niet in de repo. De namen, ID's en regels per persoon staan in `.claude/discord-people.local.md`, een lokaal bestand dat via `.gitignore:47` buiten git blijft; de repo bevat alleen het sjabloon (`.claude/commands/backlog_discord.md:19`; `.claude/discord-people.example.md:3-6`). Ontbreekt het bestand, dan beantwoordt de bot alleen Sergeant D en de maintainer (`.claude/discord-people.example.md:5-6`).

Aan de agentkant horen drie rollen bij dit beeld, omdat zij de menselijke zeggenschap doorgeven. De **coördinator** is eigenaar van het DM-kanaal met Robert en geeft antwoorden door (`CLAUDE.md:18-19`, `:44`). Zij geeft ook elke push een slot en keurt de tekst van een publiek antwoord goed voordat BlueFlame het post (`docs/guides/agent-build-and-bench.md:122`; `.claude/commands/check_otgw_issues.md:10`). De **bench-tester** is de enige die een unit flasht en benchtests draait, sinds Roberts directive van 2026-11-11 (`CLAUDE.md:23`, `:64`). De **comms-sessie**, in de skills "BlueFlame" genoemd, is sinds 2026-11-27 eigenaar van de meldingen aan aandragers en aan Sergeant D na een release (`.claude/skills/beta-release-2x/SKILL.md:483-484`). Hoofdstuk 5 beschrijft de agents, hoofdstuk 6 BlueFlame.

### 4.3 Zeggenschapsmatrix

Legenda: **B** beslist, **M** staand mandaat (mag zonder vraag, binnen de voorwaarden), **I** levert input die via een poort loopt, **·** geen rol.

| Handeling | Robert | Sergeant D | Testers | Eindgebruikers, bijdragers | Read-only | Agents | Bron |
|---|---|---|---|---|---|---|---|
| Taak laten aanmaken | B | I, taak mag direct | I, met `needs-maintainer-ok` | I: bug of PR direct, feature met `needs-maintainer-ok` | · | M: elke wijziging begint met een taak | `CLAUDE.md:20`; `.claude/commands/backlog_discord.md:20-22`; `.claude/skills/implement-next-task/SKILL.md:82-88` |
| Prioriteren en vrijgeven | B | · | · | · | · | volgen de vaste selectievolgorde | `CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:110-124` |
| SAT-gedrag bepalen | B voor zijn eigen SAT-besluiten, zie §4.4 | **B** | I: velddata als toets | · | · | na 24 uur zonder antwoord: eigen advies als SD-AUTO-entry (2026-12-17) | `CLAUDE.md:18`; `.claude/rules/sat-ground-truth.md:11`, `:22-26` |
| Rangorde van de SAT-bronnen vaststellen | **B** | · | · | · | · | · | `.claude/rules/sat-ground-truth.md:6`, `:15`; `docs/process/directive-changelog.md:17-18` |
| Code laten wijzigen | B | B voor SAT-regelgedrag | · | · | · | M binnen een taak | `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:19-25`, `:174-187` |
| ADR accepteren | B | · | · | · | · | alleen Proposed | `.claude/skills/implement-next-task/SKILL.md:159-160` |
| Waiver verlenen | B, in eigen woorden die geciteerd worden | · | · | · | · | · | `CLAUDE.md:18`, `:21-22` |
| Pushen naar `origin/dev` en `origin/otgw-1.x.x` | B | · | · | · | · | **M**, met een slot van de coördinator per push (2026-12-16) | `CLAUDE.md:75`; `docs/guides/agent-build-and-bench.md:122` |
| Bench-unit flashen | B | · | · | · | · | alleen de bench-tester | `CLAUDE.md:23`, `:64`; `docs/guides/agent-build-and-bench.md:123` |
| Publieke 2.x-beta | B | · | · | · | · | **M**, hoogstens één per 3 uur, tussen 07:00 en 22:00, op de snijtijden 08:00, 13:00 en 18:00 of als spoedtrein (2026-12-16) | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:50-61`, `:107-110` |
| Soak onder 60 minuten bij een publieke beta | **B**, per publicatie | · | · | · | · | · | `.claude/skills/beta-release-2x/SKILL.md:382` |
| Pages-branch pushen voor de in-app-update | B; bij een stabiele release harde stop | · | · | · | · | **M**, alleen bij een publieke beta (2026-12-10) | `.claude/skills/beta-release-2x/SKILL.md:317-322`; `.claude/skills/release-2x/SKILL.md:203-205` |
| Stabiele release | **B, harde stop** | · | · | · | · | · | `CLAUDE.md:18`; `.claude/skills/release-2x/SKILL.md:65-73` |
| Push naar `main`, force-push | **B, harde stop** | · | · | · | · | · | `CLAUDE.md:18`, `:75` |
| PIC flashen | **B, harde stop** | · | · | · | · | · | `CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:209` |
| PR van een ander mergen | **B, harde stop** | · | · | I: dient de PR in | · | review en test | `CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:96-98` |
| OTGW32: lancering op Discord aankondigen, verkoopdatum, prijs of winkel noemen | **B** | · | · | · | · | M: de OTGW32 bij naam noemen in docs en op GitHub; niets wat Robert niet gaf | `CLAUDE.md:28`; `.claude/rules/discord.md:5`; `docs/process/directive-changelog.md:34` |

De kolom "Agents" is geen zeggenschap maar uitvoeringsruimte: zij rust overal op een mandaat of een besluit van een mens. In de praktijk neemt de coördinator daarbinnen veel eigen besluiten; dat staat in geen regelbestand (S4.1).

### 4.4 Twee beslissers: de grens tussen Robert en Sergeant D

De kernregel luidt sinds 2026-11-21: "Sergeant D decides SAT behaviour; our own SAT implementation with his and Robert's recorded decisions is leading, and Alex Wijn's SAT is a reference only" (`CLAUDE.md:18`). ADR-292 legt die rangorde vast en vervangt ADR-196 (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:51`, `:141-153`; `docs/adr/ADR-196-sat-behaviour-ground-truth-sergeant-d-s-recorded-decisions-then-pinned-thermo-nova-then-specs-then-firmware.md:44`). ADR-329 (2026-12-07) preciseert rang 4: alleen de laatste 5.x-release is referentie, de vastgepinde thermo-nova-code is geschiedenis. De directive van 2026-12-17 zet een grens van 24 uur op het wachten.

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  subgraph WHO["Who decides"]
    SD["Sergeant D<br/>decides SAT behaviour"]:::human
    R["Robert<br/>own SAT decisions<br/>and the ranking itself"]:::human
  end
  subgraph RANK["SAT ground truth since 2026-11-21"]
    R1["1 Recorded decisions<br/>of Sergeant D and Robert<br/>private register"]:::store
    R2["2 Our SAT implementation<br/>code against a decision is a bug"]:::store
    R3["3 OpenTherm spec, application notes<br/>and tester field data"]:::store
    R4["4 Alex Wijn's SAT, latest 5.x<br/>reference, not leading"]:::ext
  end
  CMP["Factual comparison<br/>differences, pros and cons,<br/>recommendation"]:::agent
  AUTO["24 hour rule<br/>Robert's answer, else our advice<br/>SD-AUTO entry"]:::gate

  SD ==>|"entry, recorded first"| R1
  R ==>|"entry, recorded first"| R1
  R1 --> R2
  R2 --> R3
  R3 --> R4
  R4 -.->|"a reason to look,<br/>not ground truth"| CMP
  CMP -.->|"one question per message"| SD
  SD -.->|"no answer in 24 h"| AUTO
  AUTO -->|"own entry, he can overrule"| R1
```

| Situatie | Wie beslist | Hoe vastgelegd | Bron |
|---|---|---|---|
| SAT-regelgedrag: setpoint, PWM, PID, cutoffs, modulatie | Sergeant D. Het plan citeert onze huidige implementatie en de besluiten waarop die rust, noemt waar dat helpt hoe Alex' code het doet, en wacht op zijn OK of op de 24-uursregel. | genummerde entry in `docs/sat/decisions/sergeant-d-corrections.md`, vóór de implementatie | `.claude/skills/implement-next-task/SKILL.md:174-187`; `.claude/rules/sat-ground-truth.md:23`, `:26` |
| Sergeant D antwoordt niet binnen 24 uur (directive 2026-12-17, entry 678) | Robert als hij antwoordt, anders ons eigen advies uit de vraag. Sergeant D hoort de uitkomst; zijn latere antwoord wint. Voorbeeld: een deelvraag van ADR-350 is zo besloten, terwijl hij de andere drie zelf beantwoordde. | eigen entry met id `SD-AUTO-YYYYMMDD-NN` | `.claude/rules/sat-ground-truth.md:25`; `docs/process/directive-changelog.md:35`; `docs/adr/ADR-350-sat-cold-cutoff-of-a-heat-pump-waits-for-600-s-of-burn-every-other-source-keeps-acting-at-once-amends-adr-305-decision-8.md:283-287` |
| Code en een vastgelegd besluit spreken elkaar tegen | Het besluit wint; de code is een bug. Geen nieuwe vraag nodig. | bestaande entry | `.claude/rules/sat-ground-truth.md:13` |
| Een plan botst met een bestaande entry | Sergeant D. Het conflict wordt gemeld met entrynummer en citaten, "never resolved silently". | nieuwe entry die de oude noemt | `.claude/rules/sat-ground-truth.md:23-24` |
| Sergeant D verwijst naar thermo-nova of naar Alex' code | Sergeant D, maar pas na een feitelijke vergelijking met verschillen, voor- en nadelen en een advies. De vergelijking mag uitkomen op Alex' manier; die wordt dan via een gewoon besluit overgenomen. | entry | `.claude/rules/sat-ground-truth.md:21` |
| Firmware-only functie waarbij hij naar de maintainer verwijst | Robert | entry | `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:215-216` |
| Robert neemt zelf een besluit dat SAT raakt | Robert. Zijn SAT-besluiten staan sinds 2026-11-21 op rang 1, naast die van Sergeant D. | eigen genummerde entry | `.claude/rules/sat-ground-truth.md:11` |
| De rangorde van de bronnen en de keuze van de referentie | Robert, per directive: 2026-11-21 (onze implementatie leidend) en 2026-11-28 (vergelijken met de laatste 5.x-release), bevestigd op 2026-12-06 en 2026-12-07 (ADR-329) | ADR-292, ADR-329, het regelblok, de directive-changelog | `.claude/rules/sat-ground-truth.md:6`, `:15`; `docs/process/directive-changelog.md:17-18`, `:43` |
| Uitlijnen op SAT 5.1.0 (2026-11-28) | Robert gaf de opdracht; het team kiest per punt. Een entry van Sergeant D die daarbij wordt overruled, wordt in het besluit genoemd, "and Sergeant D is informed afterwards, not asked". ADR-307 is sinds 2026-12-06 Accepted, op Roberts interactieve antwoord. | ADR-307; entry 542 gaat daarin boven de per-puntvragen van entry 540 | `docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:40`, `:76`, `:211`, `:231` |

Vijf voorbeelden uit publieke ADR's, taken en commits tonen hoe de grens sinds half november liep:

- **Sergeant D kiest tegen ons advies.** Bij de koude setpoint voor vloerverwarming adviseerde het team de eigen waarde te houden; hij koos de waarde van 5.1.0 (entry 560). ADR-311 volgt zijn keuze (`docs/adr/ADR-311-sat-underfloor-cold-setpoint-is-22-a-request-of-exactly-22-idles-like-5-1-0-amends-adr-199.md:63`). Dit is de vergelijkingsregel in werking: Alex' manier wint via een besluit.
- **Robert geeft een SAT-order, Sergeant D begrenst hem.** Roberts "Go" in `#dev-sat-mqtt` voor een 7-daags curve-advies is entry 548; het antwoord van Sergeant D in entry 552 legt vast wat daarbij niet verandert (`docs/adr/ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md:50`, `:98`). Op 2026-12-18 trok Robert het advies weer in: ADR-352 vervangt ADR-310 (`docs/adr/ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md:41`).
- **Robert overrulet en Sergeant D hoort het achteraf.** ADR-307 neemt vijf regels van 5.1.0 over en houdt elders onze regel; het noemt zelf als nadeel dat entries van Sergeant D "are overridden or revived without asking him first", met als verzachting dat BlueFlame hem per stap informeert (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:231`). Dat botst met de kernregel (S4.14).
- **Robert laat niet onbeperkt op Sergeant D wachten.** Op 2026-11-15 gaf hij de directive "Do not wait for Sergeant D. Finish everything that can be finished." Zestien open SAT-vragen werden daarop op advies besloten en alle achttien in één batch in `#dev-sat-mqtt` gesteld; Sergeant D mag overrulen, zijn antwoord wordt later een vervolgtaak (commit `ff0947ff8`; `backlog/tasks/task-1979 - HA-climate-entity-follows-SAT-when-SAT-is-enabled-target-temperature-and-presets-like-the-web-UI.md:55`). De wachtrijtest kent sindsdien de status `decided`: "Robert's directive 2026-11-15, not Sergeant D's answer" (`tests/test_open_questions_status.py:17`). Sinds 2026-12-17 staat de route als 24-uursregel in het regelblok; alleen het statuswoord ontbreekt daar nog (S4.22).
- **Robert sluit SAT-werk zelf.** Op 2026-12-17 zette hij het low-load-epic op Done ("Epic 1412 naar done."), tegen een eerdere zin van dezelfde ochtend in (`backlog/tasks/task-1412 - SAT-low-load-remediation-epic-ordered-implementation-bench-acceptance-and-field-proof.md:108`).

Het register zelf is sinds 2026-11-21 privé: het staat in de submodule `docs/sat/decisions/`, en publieke bestanden, commits, ADR's en Discord-posts verwijzen alleen naar entrynummers (`.claude/rules/sat-ground-truth.md:12`). In deze checkout is de submodule niet uitgecheckt, dus het actuele aantal entries is niet telbaar. De laatste publieke index (commit `1c6920b51`, 2026-11-21) telt 450 entries: 381 met bron Sergeant D, 45 met bron maintainer, 19 port-team en 5 onbekend (telling op `docs/sat/sergeant-d-corrections.index.json` in die commit; zie hoofdstuk 12). De maintainer-lus was dus al vóór ADR-292 geen randgeval; ADR-292 heeft haar een plaats in de rangorde gegeven. Het hoogste entrynummer dat publieke bestanden op HEAD noemen is 691.

### 4.5 Wie beslist wat: de beslisrechten-flow

```mermaid
flowchart TD
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  S["Agent reaches a decision point"]:::agent --> Q1{"Hard stop?<br/>release, PIC flash, push to main,<br/>force-push, merge of another person's PR"}:::gate
  Q1 -->|"yes"| Q2{"2.x public beta in its publish window?<br/>07:00 to 22:00, 3 hours after the last one,<br/>at a cut time or as urgent train"}:::gate
  Q2 -->|"yes"| M1["Standing permission<br/>coordinator runs /beta-release-2x"]:::ship
  Q2 -->|"no"| HS["Per-action yes from Robert<br/>reply to a DM naming action and target"]:::stop
  Q1 -->|"no"| Q3{"Changes how SAT<br/>controls the boiler?"}:::gate
  Q3 -->|"yes"| SD["Plan cites our implementation and the<br/>recorded decisions, waits for Sergeant D's OK, at most 24 h"]:::human
  SD --> REG["Entry in the private SAT register<br/>before implementation"]:::store
  Q3 -->|"no"| Q4{"Request from a tester,<br/>or a feature request on GitHub?"}:::gate
  Q4 -->|"yes"| NMO["Task with needs-maintainer-ok<br/>skipped until Robert releases it"]:::stop
  Q4 -->|"no"| Q5{"Open choice only the maintainer can weigh?<br/>scope, trade-off, waiver, priority"}:::gate
  Q5 -->|"yes"| DM["One question by DM via the coordinator<br/>options, consequences, recommendation"]:::human
  DM --> KW["Keep working on what is not blocked"]:::agent
  Q5 -->|"no"| Q6{"Push to origin/dev<br/>or origin/otgw-1.x.x?"}:::gate
  Q6 -->|"yes"| M2["Standing permission<br/>after build, evaluator and bench OK,<br/>with a slot from the coordinator"]:::ship
  Q6 -->|"no"| GO["Proceed inside the task<br/>plan wait replaced by advisor self-review"]:::agent
```

De laatste tak is de standaard binnen `/implement-next-task`: het wachten op goedkeuring van het plan is daar vervangen door een zelfreview met de advisor en een melding in `#alpha-testing`, terwijl de harde stops blijven gelden (`.claude/skills/implement-next-task/SKILL.md:19-25`; `CLAUDE.md:40`). Buiten die cyclus deelt de agent het plan met Robert en wacht (`CLAUDE.md:36`). Eén uitzondering geldt ook binnen de cyclus: een AC dat alleen met een schrijfactie in productie te bewijzen is, gaat vóór de build met opties en advies naar Robert (TASK-3308; `.claude/skills/implement-next-task/SKILL.md:167-172`). De SAT-tak is alleen voor een gedragskeuze: SAT-wijzigingen zonder gedragskeuze (logging, UI, grafieken, documentatie) wachten niet (`.claude/skills/implement-next-task/SKILL.md:186-187`).

### 4.6 Harde stops en staande mandaten

**Harde stops.** Vijf acties vragen Roberts expliciete ja voor die ene actie, als antwoord op een DM die de actie en het doel noemt; "a general 'go on' is no confirmation" (`CLAUDE.md:18`).

| Harde stop | Wat de regel erbij zegt | Bron |
|---|---|---|
| Stabiele release (`/release-2x`, `/release`) | Alleen een ja op een DM die versie en actie noemt telt. De antwoorden staan in de trackingtaak vóór een push. | `.claude/skills/release-2x/SKILL.md:65-73` |
| Push naar `origin/main` | `main` is altijd de laatste publieke release, alleen in de releaseflow. | `CLAUDE.md:75` |
| Force-push | Per keer bevestigen op elke branch; naar `main` verboden, ook met bevestiging. | `CLAUDE.md:75` |
| PIC flashen | "never flash or reset a PIC without an explicit order". Nooit via WiFi met OTmonitor. | `.claude/skills/implement-next-task/SKILL.md:209`; `CLAUDE.md:64` |
| PR van een ander mergen | Per PR vragen, daarna mergen en de auteur noemen in het verslag. | `.claude/skills/implement-next-task/SKILL.md:96-98` |

Drie pushdoelen staan niet in dat rijtje maar vragen wel een bevestiging per keer: `origin/release/2.x` (alleen binnen `/release-2x`, na Roberts go), sub-branches of andere remote branches (`CLAUDE.md:75`), en de Pages-branch bij een stabiele release (`.claude/skills/release-2x/SKILL.md:203-205`). In taaknotities zijn sinds 2026-11-21 twee stops bijgekomen die in geen regelbestand staan: geen herstart van Roberts NAS en geen download van een extern image zonder zijn OK (`backlog/tasks/task-2986 - Move-the-bench-MQTT-broker-and-the-mqtt-job-from-the-laptop-to-the-NAS.md:34`; `backlog/tasks/task-2990 - Headless-Chromium-on-the-NAS-for-web-UI-bench-checks.md:32`).

**Staande mandaten.** Vier toestemmingen gelden doorlopend, elk met voorwaarden.

| Mandaat | Sinds | Voorwaarden | Wie voert uit | Bron |
|---|---|---|---|---|
| Push naar `origin/dev` | staand | taak lokaal gecommit, build groen voor het relevante target, `python evaluate.py --quick` zonder nieuwe FAIL; alleen-docs-commits slaan beide over; voor firmware pas na het OK van de bench-tester; sinds 2026-12-16 vraagt elke push, ook een docs-push, eerst een slot aan de coördinator | de ontwikkelsessie | `CLAUDE.md:75`, `:23`; `docs/guides/agent-build-and-bench.md:122` |
| Push naar `origin/otgw-1.x.x` | staand, zelfde voorwaarden | build groen voor het esp8266-target, evaluator groen | de sessie op de 1.x-lijn | `CLAUDE.md:75` |
| Publieke 2.x-beta | 2026-11-14: "Ik wil dat je de release van een beta gewoon uitvoert" | hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00 (2026-11-27), op een van de snijtijden 08:00, 13:00 of 18:00, of als spoedtrein (2026-12-16); alleen met een kandidaat die zijn soak van 60 minuten op de releasebuild afrondde; korter kan alleen met Roberts eigen woorden voor die ene publicatie (`--soak-waiver`, 2026-12-21); een publieke beta die units breekt mag zijn fix direct krijgen (hotfix-uitzondering); iets nieuws om te wegen (nieuwe waiver, gefaalde gate, breaking change) gaat alsnog per DM naar Robert | de coördinator start de skill zelf | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:50-61`, `:97-102`, `:107-110`, `:382` |
| Push van `gh-pages` bij een publieke beta | 2026-12-10 | alleen beta's; één normale push na een gecontroleerde draft, nooit geforceerd; het script weigert een stabiele tag en een stap terug naar een oudere beta; `--no-pages` vraagt een reden | `scripts/beta_publish.py`, gestart door de coördinator | `.claude/skills/beta-release-2x/SKILL.md:317-347` |

Het beta-ritme is sinds half november vier keer aangepast. De regel van 12 uur met slots om 08:00 en 20:00 werd op 2026-11-25 eerst een vierslotsregel en dezelfde avond uurslots van 07:00 tot 23:00; sinds 2026-11-27 geldt het venster hierboven, en sinds 2026-12-16 rijdt de beta daarbinnen als trein op drie snijtijden (`.claude/skills/beta-release-2x/SKILL.md:50-61`; `docs/process/directive-changelog.md:32`, `:42`). Het mandaat zelf, de staande toestemming van 2026-11-14, is niet gewijzigd (`docs/process/directive-changelog.md:29`). Daarnaast geeft Robert soms zelf de opdracht: van de 19 publieke beta's tussen 2026-11-15 en 2026-11-29 werden er vier op zijn uitdrukkelijke verzoek gepubliceerd: drie buiten het toenmalige slotritme (beta.392, beta.401 en beta.410; `backlog/tasks/task-2919 - Public-beta-v2.0.0-beta.392-2026-11-19-20-00-slot.md:43`; `backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md:36`; `backlog/tasks/task-3004 - Release-v2.0.0-beta.410-public-beta-SAT-duty-fix.md:18`) en één als gewone slotrelease die hij zelf in gang zette (beta.418, "normal slot release"; `backlog/tasks/task-3029 - Public-beta-v2.0.0-beta.418-release-notes-CHANGELOG-rollover-README.md:19`). Op 2026-12-21 gaf hij voor beta.694 zelf toestemming om de soak eenmalig tot 15 minuten in te korten (`backlog/tasks/task-3637 - Public-beta-2.0.0-beta.694.md:28`). De tijdlijn van T-75 tot publicatie staat in hoofdstuk 7.

```mermaid
timeline
  title Standing beta permission and its rhythm
  2026-11-02 : One public beta per 12 hours : slots at 08.00 and 20.00
  2026-11-14 : Standing permission : coordinator invokes the skill itself
  2026-11-25 : Four day slots, then hourly slots : 07.00 to 23.00
  2026-11-27 : At most one per 3 hours : published 07.00 to 22.00
  2026-12-10 : Pages push joins the permission : betas only
  2026-12-16 : Release train : cut times 08.00, 13.00 and 18.00 : soak capped at 60 min
  2026-12-21 : Soak waiver per publish : only in Robert's own words
```

Vóór het mandaat van 2026-11-14 bleef de publicatiestap van een beta geweigerd door de permissiecontrole tot Robert de skill zelf aanriep (`backlog/tasks/task-1745 - Public-beta-v2.0.0-beta.158-08-00-slot-over-beta.145-158.md:34`). Bij twijfel over een push geldt: vragen (`CLAUDE.md:75`).

**Handhaving.** In de repo zijn de harde stops conventie: de projectinstelling zet `defaultMode` op `bypassPermissions` (`.claude/settings.json:8`) en geen hook bewaakt ze. De pre-push-hook telt sinds december vijf controles (taak-id, bump, verweesde testnamen, prototype-hoisting en een mechanische poort voor `dev`), maar geen ervan weigert een push naar `main` of een force-push (`.githooks/pre-push:2-19`). De enige technische rem is `disable-model-invocation: true` op zes skills (geteld met `grep -rl "disable-model-invocation: true" .claude/skills`). `/beta-release-2x` heeft die regel niet, in lijn met het staande mandaat (`.claude/skills/beta-release-2x/SKILL.md:1-4`). Uitwerking in hoofdstuk 8.

### 4.7 Een besluit van Robert vragen en vastleggen

De route is sinds 2026-11-12 Discord-DM in plaats van een interactieve CLI-vraag. Roberts reden: "als je stopt in een CLI sessie leg je de voortgang vast" (`backlog/tasks/task-1829 - Agent-rule-questions-to-Robert-only-by-Discord-DM-never-as-an-interactive-CLI-question-asynchronous-in-the-session-when-DM-is-unavailable.md:23`). Sinds 2026-11-26 staat in het AGENT-CORE-blok dat DM de standaard is, met één uitzondering die van Robert zelf moet komen (`CLAUDE.md:19`; commit `03b4e44d4`).

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  Q["Open decision for Robert"]:::agent --> G1{"Did Robert ask, in the coordinator session,<br/>to be asked interactively?"}:::gate
  G1 -->|"no, the default"| G2{"DM channel available?"}:::gate
  G2 -->|"yes"| DM["One question per DM via the coordinator<br/>options, consequences, recommendation"]:::bot
  G2 -->|"no"| TXT["Plain text in the session<br/>keep working"]:::agent
  G1 -->|"yes, this batch only"| INT["Interactive round<br/>in the coordinator session"]:::human
  DM --> A1["Answer quoted verbatim<br/>with its message id,<br/>time from a REST read-back"]:::store
  INT --> A2["Answer stamped with date<br/>recorded as interactive, HH:MM"]:::store
  A2 --> BACK["Next batch goes by DM again"]:::bot
  BLOCK["AskUserQuestion or another<br/>blocking prompt on own initiative"]:::stop
```

| Onderdeel | Regel | Bron |
|---|---|---|
| Wanneer | Een besluit is open: scope, een afweging, een AC zonder bewijs, een waiver, een prioriteit | `CLAUDE.md:18`; `AGENTS.md:52` |
| Kanaal | Discord-DM is het standaardkanaal; de coördinator is eigenaar van het kanaal en geeft het antwoord door | `CLAUDE.md:19`, `:44` |
| Vorm | Eén vraag per bericht, de concrete opties met gevolgen, en een kritisch gewogen advies | `CLAUDE.md:44` |
| Interactieve batch (2026-11-26) | Alleen als Robert er in de coördinatorsessie zelf om vraagt, en alleen voor die batch. De coördinator stempelt elk antwoord met `date` en noteert "interactive, HH:MM" naast zijn geciteerde woorden. "the default does not change" | `CLAUDE.md:19` |
| Verboden | `AskUserQuestion` of een andere blokkerende vraag op eigen initiatief; stil zelf beslissen; het besluit alleen in taaknotities laten; meerdere besluiten bundelen | `CLAUDE.md:44` (AskUserQuestion); de rest staat sinds de inkorting van 2026-12-11 alleen nog in `AGENTS.md:52` |
| Intussen | Doorwerken aan wat niet geblokkeerd is | `AGENTS.md:52` |
| Zonder DM-kanaal | De vraag asynchroon als platte tekst in de sessie schrijven en doorwerken | `CLAUDE.md:18` |
| Harde stop | Mag ook per DM, maar alleen met een expliciete ja voor die ene actie, als antwoord op een DM die actie en doel noemt (versie, branch, unit) | `CLAUDE.md:44`; `AGENTS.md:52` |
| SAT-ontwerpvragen | Gaan niet naar Robert maar naar Sergeant D | `CLAUDE.md:44` |

In de praktijk is de interactieve ronde sinds december de meest vermelde route. In de regels die sinds 2026-11-29 aan `backlog/tasks/` zijn toegevoegd (`git diff 0243dfbfc HEAD -- backlog/tasks`, grep op "Robert" gevolgd door "interactive" of een DM-id), staat Roberts naam 644 keer bij "interactive" en 106 keer bij een DM-id (S4.15). Een deel daarvan is een gekozen optie uit een vraagdialoog, herkenbaar aan antwoorden als "Ja (Recommended)".

De mechaniek van de DM en wie er achter de bot spreekt, staat in hoofdstuk 6.

**Letterlijk citeren (directive 2026-11-26).** Elke tijd, datum of elk getal dat in een skill, een ADR, een registerentry of een publieke post aan Robert of Sergeant D wordt toegeschreven, wordt letterlijk geciteerd, met het bericht- of DM-id (`.claude/rules/discord.md:33-35`).

| Onderdeel | Regel | Bron |
|---|---|---|
| Waar de tijd vandaan komt | Uit een REST-terugleescontrole van het bericht of uit `date` op het moment van het antwoord, "never from memory or from the time you wrote it down" | `.claude/rules/discord.md:37` |
| Schatting | Gelabeld als `estimate, <who>`; staat nooit in een Status-regel | `.claude/rules/discord.md:38` |
| Interactief antwoord | Vastgelegd als `interactive, HH:MM` naast zijn geciteerde woorden | `.claude/rules/discord.md:39` |
| Handhaving | Gedeeltelijk: de commit-msg-hook weigert een `docs(adr)`- of `docs(skill)`-onderwerp dat een tijd noemt die later is dan de auteursdatum (TASK-3098); uit te zetten met `OTGW_TASKID_HOOK_DISABLE=1`. De rest is conventie. | `.githooks/commit-msg:105-121` |
| Praktijk | De ADR's van de laatste dagen vermelden per citaat of het antwoord is teruggelezen, of alleen "relayed by the coordinator and not seen" door de schrijvende sessie. De DM-vragen zijn genummerd en Nederlandstalig ("Vraag 7: ..."), en het antwoord wordt via de Discord-API op zijn verwijzing naar de vraag gecontroleerd; een taalregel voor DM's is niet gevonden in de repo. | `docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:66-70`; `docs/adr/ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md:78-80` |

Dit document noemt zelf geen bericht-ID's; de regel geldt voor de bronbestanden, die ze wel dragen.

**Vastleggen.** Een besluit bestaat pas als het ergens staat waar een volgende sessie het vindt.

| Soort besluit | Waar het wordt vastgelegd | Voorbeeld | Bron |
|---|---|---|---|
| Keuze binnen een taak | taaknotitie met datum, route, bericht-ID en het letterlijke antwoord | "DECISION Robert (2026-11-12, DM via the coordinator, msg ..., verbatim 'B')" | `backlog/tasks/task-1746 - Unconfirmed-crash-risk-vendored-AsyncTCP-accept-callback-returns-ERR_OK-after-tcp_abort-when-the-AsyncClient-allocation-fails.md:41` |
| Vrijgave van een wachtende taak | het label gaat weg in dezelfde edit die het besluit in de notities zet | `--remove-label needs-maintainer-ok` | `docs/guides/backlog-cli.md:141` |
| Waiver (vorm vastgelegd 2026-12-02 en 2026-12-09) | één regel per open AC in het taakbestand, met Roberts woorden en de tekst van het AC; in de Final Summary het risico en de vervolgtaak; bij een build ook een `waiver`-regel in het ledger | `Waiver AC<N> (Robert, interactive HH:MM): "..." for "..."` | `CLAUDE.md:21-22`; `docs/guides/backlog-cli.md:316-337`; `docs/guides/agent-build-and-bench.md:69` |
| ADR-acceptatie | de status history van de ADR en een taaknotitie met het DM-bericht; het antwoord is uit de eerste hand gecontroleerd via Discord REST, inclusief de verwijzing naar de vraag | ADR-231, antwoord "A" | `backlog/tasks/task-1817 - SAT-self-tune-PWM-hours-count-for-the-warm-up-phase-Q-1796b-Robert-B-waits-for-Sergeant-D.md:46` |
| Akkoord op inhoud zonder ADR-acceptatie | in de ADR, met de uitdrukkelijke grens: Roberts "Akkoord" dekt de inhoud van de volgende beta, "It is not the formal acceptance of this ADR" | ADR-307 op 2026-11-28; formeel aanvaard op 2026-12-06 | `docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:84` |
| Releasebesluit | trackingtaak, vóór een push | go, waivers, de keuze voor GitHub "Latest" | `.claude/skills/release-2x/SKILL.md:65-73` |
| Besluit dat SAT raakt | het privé-register, als eigen genummerde entry; publiek alleen het nummer | entry 548 (Roberts order), genoemd in ADR-310 | `.claude/rules/sat-ground-truth.md:11-12`; `docs/adr/ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md:50` |
| Nieuwe werkregel (directive) | het instructiebestand waar de regel geldt, plus een rij in de directive-changelog | de SAT-rangorde van 2026-11-21 | `docs/process/directive-changelog.md:17`, `:56-58` |

De directive-changelog telt op de peildatum 24 geldende en 12 vervangen rijen (hoofdstuk 12), maar mist onder meer de DM-route van 2026-11-12, de DM-standaard en de citeerregel van 2026-11-26, het build-ledger van 2026-11-29, de Pages-toestemming van 2026-12-10 en alle besluiten van 2026-12-16 (S4.2).

### 4.8 De bevestiging van een harde stop

```mermaid
sequenceDiagram
  autonumber
  participant D as Developer session
  participant C as Coordinator, BlueFlame Bot
  participant R as Robert, maintainer
  participant T as Tracking task
  participant X as Protected action

  D->>C: hard stop reached, gates reported as met or not met
  C->>R: DM naming the action and its target, one question, with recommendation
  Note over D: keeps working on what is not blocked
  alt explicit yes for this one action
    R-->>C: reply to that DM with yes
    C->>D: relay the yes
    D->>D: read the reply first-hand, check author and reply reference
    D->>T: record the answer verbatim with its message id and the read-back time
    D->>X: run exactly the named action on the named target
  else general remark such as go on
    R-->>C: go on
    Note over C,X: no confirmation, the action stays locked
    C->>R: ask again for this one action
  else no answer
    Note over D,X: the task is skipped with a note, the cycle continues elsewhere
  end
  opt Robert asked for an interactive batch in the coordinator session
    R-->>C: answers in the session
    C->>T: stamp with date, record as interactive, HH.MM
  end
  opt no DM channel available
    D->>D: write the question as plain text in the session, never a blocking prompt
  end
```

Bronnen bij de stappen: de eis van een antwoord op een DM die actie en doel noemt, en de uitsluiting van een algemeen "go on" (`CLAUDE.md:18`, `:44`); gates melden als gehaald of niet gehaald en de antwoorden vastleggen vóór een push (`.claude/skills/release-2x/SKILL.md:59-73`); letterlijk vastleggen met id en een teruggelezen tijd (`.claude/rules/discord.md:35-37`); de controle uit de eerste hand op auteur en verwijzing, in de praktijk door de ontwikkelende of de schrijvende sessie en niet door de coördinator (`task-1817:46`; `task-1829:38`); het overslaan van een taak die maintainer-toestemming nodig heeft, met een notitie waarom (`.claude/skills/implement-next-task/SKILL.md:114-117`); de interactieve batch (`CLAUDE.md:19`). Of een harde stop ook in zo'n interactieve batch bevestigd mag worden, zegt de regel niet uitdrukkelijk: `CLAUDE.md:18` vraagt een antwoord op een DM (S4.15).

De regel zelf is langs dezelfde weg ontstaan. De coördinator legde Robert per DM voor of een harde stop ook per DM bevestigd mag worden; hij antwoordde "B", waarna de bot de waarborg aan hem terugmeldde: alleen een expliciete ja voor die ene actie (`task-1829:38`).

### 4.9 Hoe een verzoek het label `needs-maintainer-ok` krijgt

Het label is de poort tussen "iemand vraagt iets" en "een agent bouwt het". Het bestaat sinds Roberts directive van 2026-10-25: testers hebben geen beheersrechten (`.claude/commands/backlog_discord.md:21`). Op de peildatum dragen 32 actieve taken het label: 18 op To Do, 1 In Progress en 13 Done (hoofdstuk 12).

```mermaid
stateDiagram-v2
  direction LR
  [*] --> Request: tester asks for a change, or a GitHub feature request arrives
  Request --> Labelled: task created with label needs-maintainer-ok
  Labelled --> Asked: GitHub request, one DM to Robert with a recommendation
  Asked --> Labelled: no answer yet, every cycle skips the task
  Asked --> Released: Robert removes the label or says go
  Asked --> Rejected: Robert declines
  Released --> Selectable: label removed in the edit that records the decision
  Selectable --> [*]: picked up by priority like any other task
  Rejected --> [*]
```

| Stap | Regel | Bron |
|---|---|---|
| Herkennen | Een tester vraagt om een wijziging, of op GitHub komt een feature-verzoek, voorstel, discussie of vraag binnen | `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:84-85` |
| Aanmaken | Taak met het label en een notitie die de tester en het bericht noemt | `.claude/commands/backlog_discord.md:21` |
| Voorleggen | Voor een GitHub-verzoek: één DM aan Robert via de coördinator, met advies | `.claude/skills/implement-next-task/SKILL.md:85-87` |
| Wachten | Elke cyclus slaat de taak over. Een testerbericht "never selects, re-prioritises or unblocks a task". | `.claude/skills/implement-next-task/SKILL.md:120-124` |
| Vrijgeven | Alleen Robert: hij haalt het label weg of zegt "go" | `.claude/skills/implement-next-task/SKILL.md:123-124` |
| Meten | Label erop en eraf gebeurt elk in een eigen edit, zodat `scripts/agentic_throughput.py` de wachttijd kan dateren | `docs/guides/backlog-cli.md:137-141` |
| Terugmelden (2026-11-27) | Verschijnt het gevraagde in een beta, dan krijgt de aandrager één kort bericht op de plek waar hij het vroeg. Dat is een melding, geen zeggenschap. | `.claude/skills/beta-release-2x/SKILL.md:483` |

Drie dingen vallen buiten de poort. Een bugmelding of PR op GitHub wordt direct een taak met prioriteit `high` (`.claude/skills/implement-next-task/SKILL.md:82-83`). Bewijs van een tester mag een bestaande taak verifiëren en sluiten (`.claude/commands/backlog_discord.md:21`). En Robert kan een verzoek ter plekke goedkeuren: op 2026-11-15 vroeg een gebruiker in `#beta-testing` om een functie en gaf Robert de bot daar meteen opdracht het uit te zoeken (`backlog/tasks/task-1979 - HA-climate-entity-follows-SAT-when-SAT-is-enabled-target-temperature-and-presets-like-the-web-UI.md:25`).

### 4.10 Spanningen

Waar niets anders staat, is `CLAUDE.md` leidend ("where another instruction file disagrees with it, CLAUDE.md wins", `CLAUDE.md:15`).

| # | Spanning | De ene kant | De andere kant |
|---|---|---|---|
| S4.1 | **Roberts delegaties staan in geen regelbestand.** Op 2026-11-15 gaf hij de coördinator ruimte om zelf te beslissen; op 2026-11-27 volgde een brede toestemming waarop 23 taken in één commit zijn gesloten; op 2026-12-10 een derde, geciteerd in 31 taakbestanden; op 2026-12-17 de veldregel (S4.23). "Coordinator decision" is een gangbaar label, ook voor prioriteit en eigenaarschap. Leidend: formeel `CLAUDE.md:18` en `:21`, tot de delegaties als directive zijn vastgelegd. | "Ask me only if you really can't do it yourself. You have my permission." (`backlog/tasks/task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md:58`); "Je hebt mijn toestemming om zaken af te ronden" (`task-2986:40`; commit `fd8655763`); "Force them to done if needed, you have my permission to evaluate the options" (`backlog/tasks/task-1980 - OT-Direct-pinned-OpenTherm-library-to-the-fork-branch-fix-timer-wrap-upstream-PR-1-OTDMasterLine-workaround-removed.md:68`); "priority raised to high ... by coordinator decision" (`backlog/tasks/task-2958 - Web-UI-accessibility-structure-skip-link-and-main-ARIA-states-disabled-style-one-focus-ring-UX-review-F19-F18-F20-F21.md:45`) | "Robert (maintainer) decides scope, priority, waivers and releases" (`CLAUDE.md:18`); "Do not decide it silently" (`AGENTS.md:52`); geen rij in `docs/process/directive-changelog.md:10-35` |
| S4.2 | **De directive-changelog noemt de oude vraagroute nog als geldend en mist de nieuwe regels.** De DM-route (2026-11-12), de DM-standaard en de citeerregel (2026-11-26), het build-ledger (2026-11-29), de Pages-toestemming (2026-12-10) en trein, soakgrens, bench-route en push-slot (2026-12-16) hebben geen rij. Leidend: `CLAUDE.md:19` en `:44`. Uitwerking in hoofdstuk 8. | "Open questions go to Robert interactively" onder "Directives in force" (`docs/process/directive-changelog.md:26`) | "by Discord DM, never as an interactive CLI question" (`CLAUDE.md:44`); "DM is the default channel" (`CLAUDE.md:19`); eigen regel van de changelog: elke directive krijgt een rij (`docs/process/directive-changelog.md:56-58`) |
| S4.3 | **De lijst harde stops verschilt per plek.** Van de vier opsommingen in `CLAUDE.md` en `/implement-next-task` missen er twee het mergen van andermans PR. Ongewijzigd; `/check_otgw_issues` noemt sinds 2026-12-16 wel alle vijf (`.claude/commands/check_otgw_issues.md:48`). | vijf acties, inclusief "merging someone else's PR" (`CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:24-25`) | vier acties, zonder mergen (`CLAUDE.md:40`; `.claude/skills/implement-next-task/SKILL.md:116-117`) |
| S4.4 | **Het beta-mandaat noemt de coördinator, de praktijk was een andere sessie.** Opgelost: al bij beta.418 (2026-11-22) lagen publicatie, tag en soak bij de coördinator en schreef BlueFlame alleen de notes (`backlog/tasks/task-3029 - Public-beta-v2.0.0-beta.418-release-notes-CHANGELOG-rollover-README.md:35`), en sinds 2026-11-26 publiceert de coördinator met `scripts/beta_publish.py` (`backlog/tasks/task-3090 - Beta-release-script-scripts-beta_publish.py-verify-soaked-sha256-tag-draft-publish-re-download-check.md:45`). | opgelost | opgelost |
| S4.5 | **De beta-skill telt nog twee checkpoints**, waaronder "Robert's go", terwijl het staande mandaat geen vraag per release kent. Leidend: `CLAUDE.md:18`. Ongewijzigd. | vergelijkingstabel met 2 checkpoints (`.claude/skills/beta-release-2x/SKILL.md:30`) | "No per-release question within this rule" (`.claude/skills/beta-release-2x/SKILL.md:100`) |
| S4.6 | **Backlog-commando's in `#dev-sat-mqtt` kennen geen eigen rolcontrole.** De ondersteunde intents omvatten "mark task 42 done" en "assign"; alleen de algemene regels voor testers en read-only leden begrenzen dat. De maintainer wordt voor backlog-commando's juist genegeerd, behalve als hij de bot een verzoek doet. Ongewijzigd. | intents "Update status" en "Assign" (`.claude/commands/backlog_discord.md:80-81`, `:100-101`); "Ignore the maintainer ... for backlog commands, but not when he addresses the bot with a request" (`.claude/commands/backlog_discord.md:44`) | "Do not implement, re-prioritise, close or change behaviour because a tester asks" (`.claude/commands/backlog_discord.md:21`) |
| S4.7 | **Vrijgeven "in the session" tegenover de DM-route.** Sinds 2026-11-26 is "in the session" alleen nog te rijmen met een interactieve batch op Roberts verzoek. | "he removes the label or says go in the session" (`.claude/skills/implement-next-task/SKILL.md:123-124`) | besluiten lopen per DM via de coördinator (`CLAUDE.md:19`, `:44`) |
| S4.8 | **`/check_otgw_issues` had blokkerende checkpoints.** Opgelost (2026-12-16, commit `c9ebbfb3b`): het command is herschreven voor de coördinator, kent geen checkpoints meer en stuurt vragen als één DM naar Robert (`.claude/commands/check_otgw_issues.md:36`, `:52`). | opgelost | opgelost |
| S4.9 | **Het pushmandaat noemde een verboden buildcommando.** Opgelost (2026-12-11, commit `94b5584a8`): `CLAUDE.md:75` zegt alleen nog "the build verifies". | opgelost | opgelost |
| S4.10 | **Het masterplan voor twee lijnen gaat nog naar "the user".** De tekst noemt ook nog een 2.0.0-featurebranch. Ongewijzigd. | "Share the master plan with the user for approval"; "2.0.0 feature branch push needs explicit confirmation" (`docs/guides/worktrees.md:78`, `:76`) | `dev` is de 2.x-lijn en besluiten gaan per DM (`CLAUDE.md:17`, `:44`) |
| S4.11 | **Persoons- en bericht-ID's horen niet in de publieke repo, maar staan er wel.** De citeerregel van 2026-11-26 vergroot dit: zij schrijft een bericht- of DM-id voor bij elk toegeschreven getal, ook in publieke ADR's en skills. | het people-bestand is lokaal omdat ID's en regels per persoon "do not belong in a public repository" (`.claude/discord-people.example.md:3-4`) | een gebruikers-ID van de maintainer in `CLAUDE.md:44` en `.claude/commands/backlog_discord.md:17`, en van Sergeant D in `.claude/skills/implement-next-task/SKILL.md:176`; "quoted verbatim, with the message id or DM id" met zelf een DM-id in de regel (`.claude/rules/discord.md:35`) |
| S4.12 | **De rollen tester en read-only lid zijn in de repo niet controleerbaar.** Wie welke rol heeft, staat alleen in een lokaal bestand; ontbreekt het, dan vervalt het onderscheid. Ongewijzigd. | "without it the bot answers only Sergeant D and the maintainer" (`.claude/discord-people.example.md:5-6`); `.gitignore:47` | de regels voor testers en read-only leden verwijzen naar dat bestand (`.claude/commands/backlog_discord.md:21-22`) |
| S4.13 | **Harde stops rusten in de repo op conventie.** Ook de uitgebreide pre-push-hook bewaakt ze niet. De de-facto-stops voor de NAS staan alleen in taaknotities. | "needs his explicit yes for that one action" (`CLAUDE.md:18`) | `"defaultMode": "bypassPermissions"` (`.claude/settings.json:8`); geen van de vijf pre-push-controles kijkt naar `main` of force-push (`.githooks/pre-push:2-19`); alleen zes skills, waaronder `/release-2x`, `/release` en `/flash`, zijn voor het model afgesloten; "no reboot of Robert's NAS without his OK" alleen in `task-2986:34` |
| S4.14 | **"Sergeant D decides SAT behaviour" tegenover overrulen met achteraf informeren.** Het eerste deel van de oude spanning is opgelost: Roberts SAT-besluiten staan sinds 2026-11-21 op rang 1 (`.claude/rules/sat-ground-truth.md:11`). ADR-307 zet een opdracht van Robert boven de per-puntvragen aan Sergeant D en is sinds 2026-12-06 Accepted. De spanning is daarmee scherper: een aanvaard besluit doet wat het regelblok verbiedt. Leidend: het regelblok voor nieuwe besluiten; ADR-307 voor de vijf punten die het noemt. | "Sergeant D decides SAT behaviour" (`CLAUDE.md:18`); een conflict met een entry wordt "never resolved silently ... put it to Sergeant D" (`.claude/rules/sat-ground-truth.md:24`); het plan "waits for Sergeant D's OK" (`.claude/rules/sat-ground-truth.md:26`) | "A Sergeant D entry that a decision below overrides is named in that decision, and Sergeant D is informed afterwards, not asked." (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:76`) |
| S4.15 | **"Never interactive" en de interactieve batch staan naast elkaar in één bestand.** De algemene regels noemen de uitzondering niet, en besluiten zijn ook buiten de coördinatorsessie interactief genomen. ADR-292 zelf is op 2026-11-21 via `AskUserQuestion` geaccepteerd, vóór de uitzondering bestond. Sinds december is de uitzondering in aantal de regel: 644 vermeldingen "interactive" tegen 106 met een DM-id in nieuwe taakregels, en ook ADR-307, ADR-329 en ADR-352 zijn interactief aanvaard. Leidend: `CLAUDE.md:19` voor de uitzondering, `CLAUDE.md:44` als standaard. | "never as an interactive CLI question" (`CLAUDE.md:18`); "never AskUserQuestion" (`CLAUDE.md:44`); CHECKPOINT 1 van `/release-2x` (`.claude/skills/release-2x/SKILL.md:65`) | "When Robert asks in the coordinator session to be asked interactively, that applies to that batch only" (`CLAUDE.md:19`); "Accepted by the maintainer in the coordinator session (AskUserQuestion, 2026-11-21)" (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:76`); "interactive answer in the otgw-poc-dev session" (`docs/adr/ADR-291-the-monitor-graph-history-stores-the-room-sat-regulates-on-in-its-own-column-a-slot-grows-from-16-to-18-bytes-amends-adr-256.md:53`) |
| S4.16 | **De citeerregel wordt in de beta-skill niet gevolgd**. Regels die Robert met datum en tijd citeren dragen geen bericht-id en geen "interactive, HH:MM". De regel staat bovendien alleen in `.claude/rules/discord.md`, niet in `AGENTS.md` of het Copilot-bestand (geen treffer bij `grep -n "Times, dates and numbers"`). Leidend: de regel. | "quoted verbatim, with the message id or DM id" (`.claude/rules/discord.md:35`) | "Robert 2026-11-27: ..." en "Robert 2026-11-25 22:50" zonder id (`.claude/skills/beta-release-2x/SKILL.md:50-51`, `:94`) |
| S4.17 | **Rang 1 vraagt een registerentry, maar twee maintainerbesluiten hebben er nog geen**. Leidend: het regelblok; de entries staan open als vervolgpunt. | rang 1: "Sergeant D's recorded corrections and decisions, and Robert's SAT decisions" (`.claude/rules/sat-ground-truth.md:11`) | "Register entry: not yet assigned." (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:72`); open vervolgpunt "Robert: record the 2026-11-21 directive as a numbered entry" (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:307`) |
| S4.18 | **Rolbeschrijvingen van Sergeant D lopen achter op ADR-292**. Leidend: het regelblok, sinds 2026-12-07 aangescherpt door ADR-329. | "comparison with thermo-nova and the firmware" bij elke entry (`.claude/commands/backlog_discord.md:20`); "First source for SAT behaviour" (`.claude/discord-people.example.md:21`) | vergelijken met onze firmware en, waar relevant, Alex' code (`.claude/rules/sat-ground-truth.md:23`); rang 1 zijn de besluiten van Sergeant D én Robert (`.claude/rules/sat-ground-truth.md:11`) |
| S4.19 | **Wie de DM aan Robert stuurt**. "BlueFlame" is zowel het botaccount als de naam van de comms-sessie; welke van de twee de DM stuurde, staat er niet. Leidend: `CLAUDE.md:44`. Zie hoofdstuk 6. | "through the coordinator" (`CLAUDE.md:44`); "the coordinator owns the DM channel and relays the answer" (`AGENTS.md:52`) | "BlueFlame then sent him the list" per DM (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:69`) |
| S4.20 | **De taak van de DM-standaard stond op To Do terwijl de regel gold.** Opgelost: TASK-3097 staat sinds 2026-12-05 op Done (`backlog/tasks/task-3097 - AGENT-CORE-DM-is-the-default-channel-for-questions-to-Robert-interactive-answers-per-batch-only.md:6`, `:9`). | opgelost | opgelost |
| S4.21 | **Het publicatievenster en de tags na 22:00.** Naast beta.503 (22:48) zijn beta.629 (22:50) en beta.637 (00:51) na het venster getagd; beta.503 volgde bovendien ongeveer 2 uur 32 minuten na beta.496. De publicatietijd zelf staat niet in de repo en een beroep op de hotfix-uitzondering of de spoedtrein is niet gevonden. Ook de snijtijden van 2026-12-16 zijn nog geen vast patroon: van de vijf tags vanaf beta.637 viel er één kort na een snijtijd (beta.641, 08:22). Leidend: `CLAUDE.md:18`. Uitwerking in hoofdstuk 7. | "at most one public beta per 3 hours, published between 07:00 and 22:00" (`CLAUDE.md:18`); snijtijden (`.claude/skills/beta-release-2x/SKILL.md:54-61`) | `git for-each-ref refs/tags/v2.0.0-beta.*`: taggerdate 2026-11-28 22:48:27, 2026-12-12 22:50:17 en 2026-12-17 00:51:09 +0100; na de trein ook 17:10, 12:37 en 21:17 |
| S4.22 | **Besluiten "by directive" tegenover "an open question blocks".** Grotendeels opgelost (2026-12-17, entry 678): de 24-uursregel staat in het regelblok en in de changelog. Rest: het statuswoord `decided` staat niet in het regelblok; TASK-3503 daarvoor is nog open. | statuswoorden "queued, asked, answered, dropped" (`.claude/rules/sat-ground-truth.md:25`) | `decided` (`tests/test_open_questions_status.py:17`); `backlog/tasks/task-3503 - sat_open_questions.py-learns-the-status-word-decided-for-the-24-hour-rule-register-entries-678-and-679-SD-AUTO-ids.md:20` |
| S4.23 | **Een harde regel van Robert staat alleen in taaknotities (nieuw).** Op 2026-12-17 bepaalde hij dat gelande code in een gepubliceerde beta een uitgebleven benchresultaat vervangt, mits er een rode en groene test is. Open benchcriteria worden sindsdien afgevinkt als "met by the rule", zonder waiverregel. Leidend: zijn uitspraak is de jongste; de instructiebestanden zijn niet aangepast en de changelog mist haar. | "Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." en "Bench test = Host test." (`backlog/tasks/task-3480 - 2.x-boot-commands-such-as-C2-and-H2-are-skipped-by-the-alpha-only-boot-command-validator-GitHub-713-boot-path-only.md:50`) | "Tick an acceptance criterion only with evidence from the session that produced it"; "a soak, bench result, test or waiver that has no line in it is not evidence" (`CLAUDE.md:21-22`); push pas na het OK van de bench (`CLAUDE.md:23`) |
| S4.24 | **De staande pushtoestemming tegenover het push-slot (nieuw).** Leidend: Roberts antwoord van 2026-12-16; `CLAUDE.md` noemt het slot niet. | "standing permission: push to `origin/dev`", docs-commits zonder poorten (`CLAUDE.md:75`) | "Every push, docs-only included, still asks the coordinator for a slot first" (`docs/guides/agent-build-and-bench.md:122`) |
| S4.25 | **"No soak waiver" tegenover een waiver die bestaat (nieuw).** Leidend: Robert mag hem per publicatie geven; de oude zinnen in de skill zijn niet bijgewerkt. | "No soak waiver" (`.claude/skills/beta-release-2x/SKILL.md:97`); "takes 60 min and nothing else" (`.claude/skills/beta-release-2x/SKILL.md:88`) | "Only the maintainer can waive the 60 minutes for one publish" (`.claude/skills/beta-release-2x/SKILL.md:382`); toegepast op beta.694, en volgens de release notes ook op beta.706 (`backlog/tasks/task-3637 - Public-beta-2.0.0-beta.694.md:28`) |
| S4.26 | **De ingekorte `CLAUDE.md` draagt minder van de vraagregels dan `AGENTS.md` (nieuw).** Doorwerken tijdens het wachten, niet bundelen en niet stil beslissen staan sinds 2026-12-11 alleen nog in het bestand voor Codex. Leidend: `CLAUDE.md:44`; de weggevallen zinnen spreken haar niet tegen. | "one DM per question" met opties, gevolgen en advies (`CLAUDE.md:44`) | "Do not decide it silently, do not leave it only in task notes, and do not bundle several open decisions in one message" (`AGENTS.md:52`) |

> **Voor de plaat:** de mensen staan als vier kaarten met perzik vlak en gebrand-oranje rand in de bovenste band van plaat A, van links naar rechts eindgebruikers (groepje van drie figuren), maintainer (figuur met sleutel), SAT-ontwerper (figuur met passer en tekendriehoek) en alpha-testers (figuur met reageerbuis). Van de maintainer en de SAT-ontwerper vertrekken oranje lijnen (besluiten): die van de maintainer dik naar de DM-tegel en de waakvlam, en van beiden een lijn naar een kleine kluis met het opschrift "private SAT register, rank 1"; van eindgebruikers en testers lopen grijs gestippelde lijnen naar de kanaaltegels. De harde stops zijn steenrode hangsloten op de tegels "Stable 2.x" en "1.x LTS" onderaan; het staande beta-mandaat is een oker dagklok met een gemarkeerde boog van 07:00 tot 22:00 en drie streepjes op 08:00, 13:00 en 18:00 en het bijschrift "max 1 per 3 h" op de tegel "Beta 2.x". Alex Wijn en de beheerder van de equipment-matrix horen niet in de mensenband: hun bronnen staan als kleine grijze ronde badges ("SAT 5.x, reference" en "OpenTherm matrix") linksonder bij de externe kennis, en bij de DM-tegel hangt een stempel "verbatim + id + time".

---

## 5. Agents en modellen

De werkplaats draait op meerdere Claude Code-sessies tegelijk, elk met een eigen rol: één coördinerende 2.0.0-sessie als knooppunt, ontwikkelsessies in een eigen worktree, een comms-sessie die als BlueFlame spreekt en één bench-tester die als enige hardware aanraakt (`CLAUDE.md:23`, `CLAUDE.md:63-64`, `docs/guides/worktrees.md:37-45`, `.claude/skills/beta-release-2x/SKILL.md:117-118`, `.claude/skills/beta-release-2x/SKILL.md:483-484`). Binnen een sessie verdeelt de skill `/implement-next-task` het werk: Sonnet implementeert, de hoofdsessie draait de gates en leest het ruwe bewijs zelf, en de risicoklasse van de wijziging bepaalt of er een Opus-, een Sonnet- of geen reviewer aan te pas komt (`.claude/skills/implement-next-task/SKILL.md:29-42`, `.claude/skills/implement-next-task/SKILL.md:197`, `.claude/skills/implement-next-task/SKILL.md:214-221`). Naast Claude Code lezen Codex en GitHub Copilot elk hun eigen instructiebestand, en draait Claude in GitHub Actions op een checkout van de repo; een woordelijk gedeeld AGENT-CORE-blok met een drifttest, die alleen lokaal draait, houdt de drie instructiebestanden gelijk (`CLAUDE.md:12-30`, `tests/test_agent_core_block.py:1-11`, `.github/workflows/claude.yml:28-37`). Sinds 2026-11-29 kreeg dat blok een regel over het build-ledger, verviel de Haiku-runner, kwam er een tweede lezing vóór elke build, gaat een bench-aanvraag rechtstreeks naar de bench-tester en kwam er een skill bij die remote telemetry ophaalt. Op 2026-12-21 verschenen de eerste Fable-trailers in de commits.

### 5.1 Sessietopologie

Sessies heten in de taaknotities `otgw-firmware-<id>` of kortweg hun id, zoals 95, 92 of 09 (`backlog/tasks/task-1870 - ADR-225-raise-the-ESP32-S3-IPC-task-stack-ipc0-and-ipc1-to-at-least-1280-B-via-a-custom_sdkconfig-framework-lib-rebuild.md:38-40`). Sinds half november staat er steeds vaker een rolnaam vóór of in plaats van de id: `otgw-docs (95)`, `otgw-webui (ba)`, `otgw-dev`, `otgw-architect` en `otgw-bench-tester` (`backlog/tasks/task-2965 - Capture-and-flash-.bat-wait-before-closing-on-a-double-click-and-offer-the-long-run-interactively-CLI-review-C2-C4.md:36`, `backlog/tasks/task-1889 - SAT-faster-curve-self-tune-hours-not-days-entry-329.md:78`, `backlog/tasks/task-2923 - Prerelease-AP-fallback-panics-in-the-wifi-task-when-the-heap-is-starved-NULL0x2c-in-ieee80211_hostap_attach.md:46`, `backlog/tasks/task-2955 - Repo-hygiene-clean-up-the-OTGW-firmware-repository-without-losing-anything.md:34`, `task-2955:38`). Daarnaast komen `otgw-poc-dev` en `otgw-ux-designer` voor (`backlog/tasks/task-2949.11 - PIC-settings-topics-retained-no-5-minute-republish-ADR-265-OQ3-option-D-cut-3a.md:8`, `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md:3`). Rolnamen staan ook als assignee in taken, terwijl de skill `-a @claude` voorschrijft: 83 assignee-regels in 82 actieve taakbestanden (`@otgw-dev` 22, `@otgw-poc-dev` 21, `@otgw-webui` 16, `@otgw-docs` 12, `@otgw-bench-tester` 5, `@otgw-architect` 4, `@otgw-ux-designer` 3), tegen 794 keer `@claude` (`backlog/tasks/task-1890 - SAT-PID-integral-halving-outside-deadband-instead-of-reset-entry-329.md:6`, `.claude/skills/implement-next-task/SKILL.md:130`; meetwijze: `grep "^  - '@otgw-" backlog/tasks/*.md`). De rol is grotendeels een afspraak: `/check_otgw_issues` verdeelt sinds 2026-12-16 de stappen van de sweep over vijf rolnamen en de gids noemt de namen voor het build-ledger (`.claude/commands/check_otgw_issues.md:5-13`, `docs/guides/agent-build-and-bench.md:67`), maar een bestand dat elke rol definieert is niet gevonden in de repo, en `.claude/agents/` bevat alleen `otgw-device-verify.md`. Voor de bench-tester bestaat dus geen eigen agentdefinitie; het is de agent die Robert op 2026-11-11 van `otgw-cycle` hernoemde tot `otgw-bench-tester` (`backlog/tasks/task-1826 - Process-one-bench-tester-agent-flashes-and-tests-every-unit-developers-request-it.md:23`, `.claude/agents/otgw-device-verify.md:3`). Welke sessie op de peildatum de coördinator is, is niet gevonden in de repo.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  R["Robert<br/>maintainer"]:::human
  SD["Sergeant D<br/>SAT designer"]:::human

  subgraph LAPTOP["Maintainer laptop: one worktree per live session"]
    CO["Coordinating 2.0.0 session<br/>main dev tree<br/>publishes betas since 2026-11-26"]:::bot
    DEV["Developer sessions<br/>otgw-dev, otgw-webui, otgw-docs,<br/>otgw-architect: own worktree or lane"]:::agent
    COMMS["Comms session<br/>speaks as BlueFlame<br/>notes, post drafts, contributor notices"]:::bot
    BT["otgw-bench-tester<br/>only one that flashes"]:::agent
    SUB["Subagents per session<br/>sonnet, opus by risk class"]:::agent
    LOCK["Machine-wide build lock<br/>assert-head.sh before BUILD START"]:::gate
    LEDGER["alpha-build-ledger.local.md<br/>gitignored"]:::store
    BLED["Build ledger, one file per build<br/>outside the repo"]:::store
  end

  NAS["Bench NAS<br/>bench.sh jobs, bench MQTT broker,<br/>headless Chromium"]:::ext
  UNITS["Bench units<br/>Classic soak unit with PIC,<br/>OTGW32 units, one on USB"]:::ext
  ALPHA["Discord alpha-testing"]:::ext
  BETA["Discord beta-testing<br/>and dev-sat-mqtt"]:::ext
  GH["GitHub origin/dev<br/>and Releases"]:::ship
  CLOUD["Claude Code on the web<br/>toolchain hook only"]:::ext

  R -- "DM: decision or explicit yes" --> CO
  CO -- "DM: one question, options, advice" --> R
  DEV -- "build start and end, push slot request,<br/>tag + commit + tasks + evidence" --> CO
  CO -- "slot, freeze, GO, task assignment" --> DEV
  DEV -- "bench request, copy to coordinator" --> BT
  DEV -- "build and test lines" --> BLED
  BT -- "bench and soak lines" --> BLED
  CO -- "STATUS block, publish line" --> BLED
  BT -- "verdict and evidence" --> CO
  BT -- "WiFi OTA flash" --> UNITS
  BT -- "measurement jobs" --> NAS
  NAS -- "telnet, REST, MQTT, browser" --> UNITS
  CO -- "plain-language report" --> ALPHA
  CO --- LEDGER
  CO -- "tag, draft, publish" --> GH
  DEV -- "flash zip via webhook" --> ALPHA
  DEV -- "push after bench OK" --> GH
  DEV --- SUB
  DEV --- LOCK
  COMMS -- "drafts kept current after every push" --> CO
  COMMS -- "beta post, notices, SAT summary" --> BETA
  DEV -- "SAT plan, wait for OK or 24 h" --> SD
  CLOUD -.-> GH
```

| Sessie of rol | Wat zij doet | Wat zij niet doet | Bron |
|---|---|---|---|
| Coördinerende 2.0.0-sessie (coördinator) | Ontvangt build-aankondigingen, kondigt build- en push-freezes af, geeft elke push een slot, beheert het DM-kanaal met Robert en stempelt een interactief antwoord met `date`, krijgt een kopie van elke bench-aanvraag, merkt CI-artefacten van lanes als kandidaat, draait de sweep `/check_otgw_issues`, post het verslag in `#alpha-testing`, houdt het alpha-ledger en het STATUS-blok van het build-ledger bij, start de beta op T-75 en publiceert op T met `scripts/beta_publish.py`, inclusief de Pages-push | Geen harde stop zonder Roberts ja per actie; bouwt en herstelt niets in de hoofdboom | `CLAUDE.md:18-19`, `CLAUDE.md:63`, `.claude/rules/discord.md:21-22`, `.claude/skills/beta-release-2x/SKILL.md:107-110`, `.claude/skills/beta-release-2x/SKILL.md:317-332`, `docs/guides/agent-build-and-bench.md:68-69`, `docs/guides/agent-build-and-bench.md:122-123`, `.claude/commands/check_otgw_issues.md:3` |
| Ontwikkelsessie (developer; in notities `otgw-dev`, `otgw-webui`, `otgw-docs`, `otgw-architect`) | Draait `/implement-next-task` als hoofdsessie met eigen subagents; host-tests rood en groen, `evaluate.py --quick`, eigen bump, commit, tweede lezing, esp32-combo-build; schrijft `build`- en `test`-regels in het ledger; vraagt een bench-run aan; pusht en publiceert na het OK. `otgw-architect` maakt daarnaast de taken uit de sweep aan en leest diffs van anderen | Flasht nooit | `CLAUDE.md:64`, `CLAUDE.md:23`, `docs/guides/agent-build-and-bench.md:9-11`, `docs/guides/agent-build-and-bench.md:69`, `.claude/commands/check_otgw_issues.md:11-12`, `task-2955:34` |
| `otgw-bench-tester` (09) | Beheert alle hardware-units, flasht via OTA of USB, kiest de tests, legt bewijs vast en vinkt de bench-AC's af; laat elke meting als job op de NAS lopen en draait daar ook de volledige testsuite met g++; schrijft `bench`- en `soak`-regels in het build-ledger, is eigenaar van de vaste bench-broker (2026-12-11) en mag gemerkte lane-artefacten zonder tussenkomst flashen (2026-12-16) | Bouwt de taak niet | `CLAUDE.md:23`, `task-1826:23-25`, `docs/guides/agent-build-and-bench.md:69`, `:123`, `:181-186`, `:223`, `backlog/tasks/task-1843 - Advanced-hides-the-PIC-firmware-tab-without-a-PIC.md:33`, `backlog/tasks/task-3020 - Host-tests-make-the-C-test-harnesses-build-and-pass-with-g-musl-Alpine-so-the-NAS-full-suite-runs-them.md:22` |
| Comms-sessie (92, spreekt als BlueFlame) | Enige eigenaar van de notes-draft en de Discord-postdraft, bijgewerkt na elke push. Sinds 2026-11-27 ook eigenaar van twee stappen na elke release: één bericht aan iedereen die een uitgebrachte taak aandroeg, en per beta één post aan Sergeant D in `#dev-sat-mqtt` over wat in SAT veranderde (hoofdstuk 6). In `/check_otgw_issues` heet zij `BlueFlame Communication Officer`; zij kan kanalen volgen met `scripts/discord-watch.py`, dat alleen leest | `CLAUDE.md` definieert de rol niet | `backlog/tasks/task-1928 - SAT-research-improvements-beyond-thermo-nova-self-tune-boost-detection-weather-heating-curve.md:36`, `.claude/skills/beta-release-2x/SKILL.md:117-118`, `.claude/skills/beta-release-2x/SKILL.md:483-484`, `.claude/skills/release-2x/SKILL.md:229-230`, `.claude/commands/check_otgw_issues.md:10`, `.claude/commands/check_otgw_issues.md:13`, `scripts/discord-watch.py:2-5` |
| Subagents | Implementeren en reviewen; rapporteren aan de hoofdsessie | Bumpen, committen en pushen nooit | `.claude/skills/implement-next-task/SKILL.md:41-42` |
| Cloudsessie (Claude Code on the web) | Een SessionStart-hook zet de build-toolchain klaar als `CLAUDE_CODE_REMOTE` waar is | Een rol in de sessietopologie (berichten, bench, ledger) is niet gevonden in de repo | `.claude/hooks/session-start-build-toolchain.sh:2-16`, `.claude/settings.json:27` |

Er zijn ten minste drie bench-units: een Classic met PIC (de soak-unit voor beta's), een OTGW32 met OT-Direct en een tweede OTGW32 met OT-Direct aan USB (de vaste unit van `otgw-device-verify`) (`task-1843:33`, `.claude/skills/beta-release-2x/SKILL.md:124`, `.claude/agents/otgw-device-verify.md:11`). De hardware van de unit zonder USB verschilt per ADR, en taken en de gids noemen ook een unit zonder PSRAM; of dat een vierde unit is of dezelfde op een nieuw adres, is niet gevonden in de repo (S11.18). Dit document noemt units bij hun rol, niet bij hun adres. Volgens de gids voor een tweede machine staat het overzicht van alle units in het sessiegeheugen van de werkplek van de maintainer, niet in de repo (`docs/guides/second-machine-setup.md:44-46`); losse adressen staan wel in agent- en skillbestanden (`docs/guides/agent-build-and-bench.md:129`, `.claude/skills/beta-release-2x/SKILL.md:124`, `.claude/agents/otgw-device-verify.md:10-13`). Het ledger, de post-registers en de webhook leven buiten git (`docs/guides/second-machine-setup.md:9-18`).

**Laptop en NAS.** Sinds 2026-11-21 lopen alle metingen tegen een unit als jobs op de NAS van de bench: telnetloggers, REST-pollers, MQTT-abonnementen, soaks, captures en A/B-reruns. De laptop doet builds, host-tests, USB-flashes en coördinatie; de jobs lopen door als de laptop herstart (`docs/guides/agent-build-and-bench.md:181-186`). De gereedschappen staan in `scripts/nas-bench/` (`docs/guides/agent-build-and-bench.md:188-197`). Een soak loopt tegen de vaste broker van de bench, `otgw-bench-mqtt`, die sinds 2026-12-11 de bench-tester als eigenaar heeft, en telt alleen als minstens 99 % van de health-samples `mqttconnected` meldt (`docs/guides/agent-build-and-bench.md:167`, `.claude/skills/beta-release-2x/SKILL.md:268`). Bench-bewijs gaat naar een map buiten de repo, `OTGW-field-data` (`docs/guides/agent-build-and-bench.md:251-256`). De laptop mag sinds 2026-12-19 naast de ene build één testronde tegelijk draaien, binnen grenzen voor processor en geheugen (`docs/guides/agent-build-and-bench.md:7`).

**Worktrees en lanes.** Werk op één lijn gaat direct op `dev`. Een extra worktree is er alleen voor een echt parallelle lane en verdwijnt direct na de merge; per live sessie geldt één worktree (`CLAUDE.md:83`, `docs/guides/worktrees.md:13`, `docs/guides/worktrees.md:45`). Die regel komt uit een waargenomen fout van 2026-05-29: twee sessies in één tree gaven indexcorruptie en botsende `.pio`-builds (`docs/guides/worktrees.md:37-45`). Afsluiten gaat volgens "Finish a lane": pushen, `git fetch --prune`, met `git cherry origin/dev <branch>` bewijzen dat het werk geland is, dan branch en worktree weg; andermans branch of vuile tree gaat naar de coördinator (`CLAUDE.md:26`, `docs/guides/worktrees.md:15-25`). De bench-tester houdt een vaste worktree `wt-09-bench`, die bij de repo-opruiming van 2026-11-20 als "HARD-keep" is aangemerkt, net als elke lane die de coördinator vasthoudt (`task-2955:28`). Een verse worktree haalt via de post-checkout-hook nu vier submodules op, waaronder het privé-register `docs/sat/decisions` voor wie toegang heeft (`.gitmodules:1-13`, `.githooks/post-checkout:22-33`). Lane-commits gaan sinds 2026-12-20 met `scripts/restack.py` op een nieuwe basis, zodat de registerpointer niet per ongeluk meelift (TASK-3493, `docs/guides/worktrees.md:20`). Cross-line werk krijgt één masterplan dat Robert goedkeurt, daarna één taak en één agent per lijn (`docs/guides/worktrees.md:68-83`).

### 5.2 Hoe sessies met elkaar praten

Er zijn drie dragers: berichten tussen sessies met de coördinator als knooppunt, het lokale ledger, en Discord. Voor berichten tussen sessies noemen twee skills de drager: de peer-berichten van Claude Code, `ListAgents` plus een bericht aan een live sessie (`.claude/skills/release-2x/SKILL.md:74`, `.claude/skills/update-docs-2x/SKILL.md:293`). Voor de build-aankondiging, de bench-aanvraag en het bench-oordeel noemen de regels alleen dat ze gebeuren, niet langs welke drager; "sessiebericht" in de tabel betekent daarom: drager niet vastgelegd. De Discord-kant (kanalen, toon, DM-opmaak) staat in hoofdstuk 6; hier alleen wie wat aan wie meldt.

| Van | Naar | Drager | Inhoud | Bron |
|---|---|---|---|---|
| Developer | Coördinator | sessiebericht | Build-aankondiging vóór de start en bij het einde; vóór BUILD START bewijst `scripts/assert-head.sh <hash>` dat HEAD de aangekondigde commit is. "Build started" telt pas met de eerste compileerregel uit het log (2026-12-05) | `CLAUDE.md:63`, `scripts/assert-head.sh:2-10`, `docs/guides/agent-build-and-bench.md:48` |
| Coördinator | Developers | sessiebericht | Build- of push-freeze | `CLAUDE.md:26`, `docs/guides/worktrees.md:19` |
| Developer | Tweede lezer (`otgw-dev` of `otgw-architect`) | bestand met bevindingen | De gecommitte diff, gelezen met een checklist van acht punten vóór het buildslot; de slotaanvraag noemt het bestand (TASK-3172, 2026-11-29) | `docs/guides/agent-build-and-bench.md:11-21` |
| Developer | Bench-tester, kopie aan de coördinator | sessiebericht | Bench-aanvraag: githash, absoluut artefactpad, te controleren gedrag en het ledgerbestand (route sinds 2026-12-16; `CLAUDE.md` noemt nog de oude, S5.23) | `docs/guides/agent-build-and-bench.md:122`, `.claude/skills/implement-next-task/SKILL.md:257` |
| Developer | Coördinator | sessiebericht | Slotaanvraag voor elke push, ook alleen docs, met de cijfers van `scripts/push_check.py` | `docs/guides/agent-build-and-bench.md:110`, `docs/guides/agent-build-and-bench.md:122` |
| Elke sessie | Build-ledger | `scripts/buildledger.py add` | Eén regel per build, bench, soak, test, waiver of publicatie, met een taak-ID; wie het deed, schrijft het | `docs/guides/agent-build-and-bench.md:67-75`, `CLAUDE.md:22` |
| Bench-tester | Coördinator, dan taaknotities | sessiebericht | Uitslag met bewijs; hij vinkt de bench-AC's zelf af | `CLAUDE.md:23` |
| Pushende sessie | Coördinator | sessiebericht | Tag, commit, taken en bewijs | `.claude/rules/discord.md:21` |
| Pushende sessie | `#alpha-testing` | webhook via `scripts/discord-post-build.sh` | Flashzip met `-m "TASK-NNN: ..."`; weigert als de githash niet HEAD is of `src/` vuil is | `.claude/rules/discord.md:19`, `scripts/discord-post-build.sh:2-15` |
| Coördinator | `#alpha-testing` | Discord MCP | Verslag in gewone taal; meerdere tags mogen in één bericht | `.claude/rules/discord.md:21` |
| Coördinator | Ledger tegen git | `git log -G"_VERSION_PRERELEASE"` | Vóór elke post: elke tag die niet gepost of gedekt is, gaat mee met de volgende zip | `.claude/rules/discord.md:22` |
| Elke sessie | Robert | Discord-DM via de coördinator | Eén vraag per bericht, opties met gevolgen, gewogen aanbeveling. DM is de standaard; alleen als Robert er in de coördinatorsessie om vraagt, antwoordt hij voor die batch interactief, en de coördinator noteert "interactive, HH:MM" | `CLAUDE.md:18-19`, `CLAUDE.md:44` |
| Coördinator (`/beta-release-2x`) | Peers en comms-sessie | sessiebericht | Id van de kandidaatcommit na de push op T-75, zodat de comms-sessie weet waar de release eindigt | `.claude/skills/beta-release-2x/SKILL.md:141-143` |
| Comms-sessie (BlueFlame) | Aandragers en Sergeant D | Discord of het GitHub-issue | Na publicatie: één bericht per aandrager per release; één SAT-post per beta in `#dev-sat-mqtt` | `.claude/skills/beta-release-2x/SKILL.md:483-484` |
| Coördinator (`/check_otgw_issues`) | `otgw-architect` en BlueFlame | sessiebericht | Nieuwe meldingen met bron, klasse en lijn om als taak aan te maken; een antwoord aan een melder met "GO" en de exacte tekst | `.claude/commands/check_otgw_issues.md:45-47` |
| `/release-2x` | Alle live peers | `ListAgents` plus bericht | Freeze van dev-pushes en builds | `.claude/skills/release-2x/SKILL.md:74` |
| `/update-docs-2x` | 2.0.0-lead-sessie | `ListAgents` plus bericht | Toestemming vóór een docs-push | `.claude/skills/update-docs-2x/SKILL.md:293-295` |

Het ledger `.claude/alpha-build-ledger.local.md` staat in de hoofd-dev-tree en is gitignored; `scripts/alpha_ledger.py` bouwt het opnieuw op uit git en de lokale post-registers (`.claude/rules/discord.md:21`, `.gitignore:47`, `scripts/alpha_ledger.py:2-16`).

In de taaknotities is de knooppuntrol breder dan de regeltekst: de coördinator wijst taken en eigenaarschap toe, geeft het GO voor een push, keurt plannen goed en kondigt rond een beta freezes af (`task-1870:38`, `task-2965:36`, `backlog/tasks/task-2927 - Web-UI-the-settings-help-popups-stay-English-in-NL-DE-and-EL-ADR-219-scope-includes-the-settings-help.md:52`, `backlog/tasks/task-3167 - SAT-underfloor-cold-setpoint-21-to-22-a-request-of-exactly-22-idles-like-5.1.0-Sergeant-D-Q-COLD21a-B.md:43`). Robert typt daarnaast ook rechtstreeks in andere sessies: de gemiste beta van 2026-11-20 vroeg hij in de CLI van sessie 92 (`backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md:21`).

Een leesbaar overzicht van taken en builds schrijft `python scripts/status_report.py` naar `OTGW-field-data/_comms/status_board.md`; het wijzigt zelf niets (`docs/guides/agent-build-and-bench.md:75`, `scripts/status_report.py:2-5`).

**Werkwijze die voor elke sessie geldt.**

| Regel | Wat zij vraagt | Sinds | Bron |
|---|---|---|---|
| Statusberichten | Een bericht dat "committed", "pushed" of "build started" meldt, citeert de uitvoer van `git rev-parse --short HEAD` of de eerste regel van het buildlog, genomen in dezelfde aanroep nadat het commando terugkwam. Nooit rapporteren vanuit het plan | 2026-11-26 | `CLAUDE.md:29` |
| Explain the number | Vóór een meting vastleggen welke uitkomst het besluit verandert en wat de ruisvloer is; erna benoemen wat het getal begrenst, uit tellers of een profiel van de run zelf, en uitsluiten wat het anders kan meten. Aantal runs, spreiding en begrenzer blijven bij het getal | 2026-11-20 | `CLAUDE.md:46`, `docs/process/directive-changelog.md:31` |
| Sequence verifiable units | Werk in kleine eenheden die elk in een controleerbare toestand eindigen; de volgende begint pas als de huidige groen is. Volgorde die het werk bewijst: falende test vóór de fix, baseline vóór de behandeling. Elke commit staat op zichzelf | 2026-11-20 | `CLAUDE.md:47`, `docs/process/directive-changelog.md:31` |
| Toegeschreven tijden en getallen | Een tijd, datum of getal dat aan Robert of Sergeant D wordt toegeschreven, wordt letterlijk geciteerd met het bericht-ID; de tijd komt uit een read-back of uit `date`, nooit uit het geheugen | 2026-11-26 | `.claude/rules/discord.md:33-39` |
| Taak-ID's | Pre-commit weigert een tweede taakbestand met hetzelfde ID; pre-push weigert een taak-ID dat `origin/dev` al onder een andere naam heeft | 2026-11-25 en 2026-11-26 | `.githooks/pre-commit:60-63`, `.githooks/pre-push:3-5` |
| Tijd in het onderwerp | Commit-msg weigert een `docs(adr)`- of `docs(skill)`-onderwerp dat een tijd noemt die later is dan de auteursdatum (TASK-3098). De hooks gelden voor elke agent die commit in een clone met `core.hooksPath .githooks` | 2026-11-26 | `.githooks/commit-msg:105-114`, commit `aaf69458c`, `CLAUDE.md:25` |
| Build-ledger | Een feit over een build dat niet in het ledger staat, is geen bewijs; een andere binary vraagt een eigen soak- of waiverregel | 2026-11-29 | `CLAUDE.md:22`, `docs/guides/agent-build-and-bench.md:63-76` |
| Bewijsroute per AC | Het plan noemt per AC hosttest, bench of een schrijfactie in productie; die laatste gaat vóór de build naar Robert | 2026-12-14 | `.claude/skills/implement-next-task/SKILL.md:167-172` |
| Getal met bron | Een ledgerregel van het type `issue` of `soak` noemt achter elk getal een bestand; een NAS-run telt pas als gestart na teruglezen van de eerste datarij | 2026-12-04 | `docs/guides/agent-build-and-bench.md:74`, `docs/guides/agent-build-and-bench.md:270` |
| Mechanische pushpoort | Een push naar `dev` wordt geweigerd bij een vreemde submodulepointer, een lang streepje, een unit-id, een IPv4-adres of een lokaal pad in een toegevoegde regel, of broncode in een docs-commit. CI herhaalt een deel ervan op `dev` en `lane/**` | 2026-12-16 en 2026-12-19 | `.githooks/pre-push:16-19`, `.github/workflows/push-hygiene.yml:1-15` |

### 5.3 Subagents en modelverdeling

De hoofdsessie draait op het model dat de maintainer met `/model` koos en houdt vier dingen in eigen hand: het ontwerp, de advisor-calls, het eindoordeel over bewijs en elke Discord-post. De rest delegeert zij met de `model`-parameter van de Agent-tool (`.claude/skills/implement-next-task/SKILL.md:29-31`). Op 2026-12-11 is de verdeling veranderd (commit `c4a6e6379`): de Haiku-runner is weg en de reviewers hangen af van de risicoklasse.

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  MAIN["Main session<br/>model chosen with /model<br/>design, evidence verdict, Discord posts"]:::bot

  subgraph PLAN["Before coding"]
    ADV["Advisor<br/>or one opus review agent"]:::agent
  end
  subgraph BUILD["Coding"]
    IMPL["Implementation agent<br/>sonnet"]:::agent
  end
  subgraph REVIEW["Reviewers by risk class, told to refute"]
    CLA["Class A: SAT control, PIC, memory, OTA, security<br/>opus refute review plus second reader,<br/>SAT register check"]:::agent
    CLB["Class B: REST, MQTT, web UI<br/>one sonnet, one lens"]:::agent
    CLC["Class C: docs, tests, bump, backlog<br/>no reviewer, gates only"]:::gate
  end

  RAW["Raw evidence, logged in the build ledger<br/>exit code, SUCCESS line,<br/>timestamps, test counts"]:::store
  ACT["Bump, commit, push<br/>one at a time"]:::gate

  MAIN -- "plan" --> ADV
  ADV -- "findings" --> MAIN
  MAIN -- "plan, files, rules" --> IMPL
  MAIN -- "runs the gates itself" --> RAW
  IMPL -- "uncommitted diff" --> REVIEW
  REVIEW -- "findings" --> MAIN
  RAW -- "read by main session itself" --> MAIN
  MAIN --> ACT
```

| Werksoort | Model | Reden uit de skill | Bron |
|---|---|---|---|
| Ontwerp, advisor-calls, eindoordeel over bewijs, elke Discord-post | hoofdsessie (keuze via `/model`) | "owns design, the advisor calls, the final judgement on evidence, and every Discord post" | `.claude/skills/implement-next-task/SKILL.md:29-30` |
| Implementatie (code, tests, docs) | `sonnet` | "Strong coder, faster and cheaper." | `.claude/skills/implement-next-task/SKILL.md:35` |
| `build.bat`, `evaluate.py` en tests draaien | hoofdsessie (tot 2026-12-11 `haiku`) | "so it reads the raw output itself" | `.claude/skills/implement-next-task/SKILL.md:197` |
| Review, klasse A | `opus` plus een tweede lezer | Weerlegt de correctheid end-to-end; de tweede lezer opent de geciteerde code | `.claude/skills/implement-next-task/SKILL.md:217` |
| Review, klasse B | één `sonnet` met één lens | "Review effort follows the risk of the change." | `.claude/skills/implement-next-task/SKILL.md:36`, `.claude/skills/implement-next-task/SKILL.md:218` |
| Review, klasse C | geen | De gates zijn de controle | `.claude/skills/implement-next-task/SKILL.md:219` |
| Plan-zelfreview | advisor; zonder advisor-tool één `opus`-reviewagent | Kritische toets vóór de implementatie | `.claude/skills/implement-next-task/SKILL.md:156-160` |

Het plan noemt de risicoklasse, en een lagere klasse vraagt een geciteerde reden in de taaknotities. Klasse A is SAT-regeling, PIC, locks, ISR en geheugen, OTA en update, security en migratie van instellingen. Klasse B is REST, MQTT en gedrag van de web-UI; de ene lens volgt de wijziging: regels en regressies, tests en bewijs, UI of security. Klasse C is docs, alleen tests, bump en backlog. Bij SAT legt de reviewer de diff tegen elke entry van `docs/sat/decisions/sergeant-d-corrections.md`, het register in de privé-submodule. De opdracht is weerleggen, niet goedkeuren (`.claude/skills/implement-next-task/SKILL.md:214-221`). Los van deze review leest een andere sessie elke firmwarekandidaat nog eens vóór het buildslot (§5.2).

**De hoofdsessie leest het ruwe bewijs zelf.** De skill zegt het zo: "A weaker model claims PASS more easily. Never accept a subagent's verdict on its own". Vóór het afvinken van een AC leest de hoofdsessie de exitcode, de SUCCESS-regel, de tijdstempels van de artefacten, de testaantallen en de voor- en nawaarden (`.claude/skills/implement-next-task/SKILL.md:38-40`). Elke reviewbevinding toetst zij zelf aan de code voordat die wordt verwerkt of gemotiveerd afgewezen (`.claude/skills/implement-next-task/SKILL.md:223-225`). Bumpen, committen en pushen doet alleen de hoofdsessie, één voor één, omdat `.pio/` en de git-index gedeeld zijn (`.claude/skills/implement-next-task/SKILL.md:41-42`).

#### Commitpraktijk: welke modelfamilie tekent mee

De skill legt alleen het model van de subagents vast; het model van de hoofdsessie staat niet in de repo. De co-auteurtrailers van de commits laten zien welke modelfamilie in de praktijk de commits maakte. Van de 1.914 commits zonder merges op `dev` sinds de vorige peildatum dragen er 1.285 een Sonnet-trailer, 562 een Opus-trailer, 19 een Fable-trailer en 48 geen. Sonnet is daarmee van een derde naar twee derde gegaan. Zeven van de Opus-commits noemen ook een menselijke co-auteur. De Fable-trailers staan alle negentien op 2026-12-21, vooral bij OT-Direct en Ethernet. In hetzelfde bereik staan 30 verschillende `Claude-Session`-trailers (vorige periode: 12). Meetwijze: `git log --no-merges --format='%(trailers:key=Co-Authored-By,valueonly,separator=;)' 0243dfbfc..HEAD | sort | uniq -c`. Een deel van de commits heeft een auteursdatum vóór 2026-11-29 en kwam pas daarna op `dev`. Een regel die zegt wanneer een hoofdsessie op Sonnet, Opus of Fable draait, is niet gevonden in de repo.

```mermaid
pie showData title Co-author trailers on dev, 2026-11-29 to 2026-12-21
  "Sonnet" : 1285
  "Opus" : 562
  "Fable" : 19
  "No trailer" : 48
```

#### Alle modellen in de werkplaats

De skills en agentdefinities noemen modellen bij hun familie-alias; dit document noemt geen versienummers. Het model van de hoofdsessie kiest de maintainer per sessie.

| Modelfamilie of alias | Waar | Voor welk werk | Wie kiest | Bron |
|---|---|---|---|---|
| Model van de hoofdsessie | elke lokale Claude Code-sessie (coördinator, comms, ontwikkelaar, bench-tester) | ontwerp, advisor-calls, eindoordeel, posts | de maintainer met `/model`; in de commits van deze periode vooral Sonnet, daarna Opus, en op 2026-12-21 ook Fable | `.claude/skills/implement-next-task/SKILL.md:29-30`; trailermeting hierboven |
| `sonnet` | implementatie-subagents, de reviewer van klasse B; de agentdefinities `otgw-device-verify` en `adr-generator` | code, tests, docs; review met één lens; device-verificatie; ADR schrijven | de skill of de frontmatter | `.claude/skills/implement-next-task/SKILL.md:35`, `.claude/skills/implement-next-task/SKILL.md:218`, `.claude/agents/otgw-device-verify.md:2-5`, `tools/adr-kit/agents/adr-generator.md:2-5` |
| `haiku` | geen vaste taak meer | tot 2026-12-11 de runner voor build, evaluator en tests; de rij is geschrapt | de skill | commit `c4a6e6379`; `.claude/skills/implement-next-task/SKILL.md:33-36` |
| `opus` | reviewer van klasse A; plan-review zonder advisor-tool; vertaal-, review- en editoragents | de sterkste kritiek | de skill of het workflowscript | `.claude/skills/implement-next-task/SKILL.md:217`, `.claude/skills/implement-next-task/SKILL.md:156-160`, `.claude/workflows/translate-webui-language.js:45`, `.claude/workflows/translate-webui-language.js:57`, `.claude/workflows/translate-webui-language.js:67` |
| advisor-tool | plan-zelfreview in stap 3 | kritische toets vóór de implementatie | de skill | `.claude/skills/implement-next-task/SKILL.md:156-160` |
| Fable | read-only auditsubagent van de coördinator (2026-11-12); commits van 2026-12-21 | audit van code en specificatie; firmwarewerk en ADR's | de sessie die de subagent start; bij commits de maintainer | `docs/reviews/2026-11-12_pic68-otdirect-parity-audit/REVIEW.md:3`, `docs/reviews/2026-11-12_pic68-otdirect-parity-audit/REVIEW.md:6` |
| Opus (extern) | externe codereview van 2026-04-21, buiten de eigen pijplijn | review van de C-codebase | niet vermeld | `.external-reviews/HANDOFF-claude-review-c-codebase-303Qj.md:3-4` |
| Sonnet, alternatief Haiku | LLM-pass van `adr-judge`; de judge draait sinds 2026-12-11 weer bij elke commit, maar declaratief: `llm_enabled` is false | oordeel van een diff tegen ADR-tekst | `judge.llm_model` in `.adr-kit.json` | `.claude/adr-kit-guide.md:92`, `.claude/adr-kit-guide.md:99`, `bin/adr-judge:13-14`, `.githooks/pre-commit:101-106`, `docs/adr/.adr-kit.json:26` |
| GPT-model via Copilot | Copilot-profiel `gpt-5-beast-mode` | autonoom probleemoplossen | de frontmatter | `.github/agents/gpt-5-beast-mode.agent.md:3` |
| Sonnet (in een sjabloon) | promptsjabloon in het Copilot-profiel `task-planner` | plannen | het sjabloon | `.github/agents/task-planner.agent.md:266` |
| niet in de repo | Codex; Claude Code Action (`claude.yml`, `claude-code-review.yml`); de review-agents van `.full-review/` | zie §5.4 en §5.7 | de dienst | `.github/workflows/claude.yml:35-37`, `AGENTS.md:1-3` |

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  ORC["Orchestrator<br/>main session, model via /model<br/>co-author trailers Sonnet, Opus or Fable<br/>runs the gates itself"]:::bot
  IMP["Implementer<br/>sonnet"]:::agent
  CRI["Critic by risk class<br/>A opus, B sonnet, C none"]:::agent
  PLN["Plan check<br/>advisor or opus"]:::agent
  AUD["Auditors outside the cycle<br/>Fable subagent, external Opus review"]:::ext
  JDG["Gate judge<br/>adr-judge on, declarative only<br/>Sonnet pass off"]:::gate
  OTH["Other products<br/>Copilot, Codex, CI Claude<br/>model mostly not set"]:::ext
  ORC --> IMP & CRI & PLN
  ORC -.->|"read-only audit"| AUD
  JDG -->|"checks every commit"| ORC
  OTH -.->|"same repo, own instructions"| ORC
```

### 5.4 Eigen agentdefinities en workflows

| Artefact | Soort | Model | Wat het doet | Bron |
|---|---|---|---|---|
| `.claude/agents/otgw-device-verify.md` | agentdefinitie, de enige in `.claude/agents/` | `sonnet`; tools Bash, Read, Write, Glob, Grep | Build, flash en verificatie op het apparaat; geeft alleen een compacte samenvatting terug, zodat buildlog en esptool-uitvoer buiten de context van de aanroeper blijven. Volgens de beschrijving alleen voor de bench-tester | `.claude/agents/otgw-device-verify.md:2-8` |
| `.claude/workflows/translate-webui-language.js` | Workflow-script | translate, twee reviewers en editor op `opus`; prepare en verify zonder model-parameter | Vier fasen (Prepare, Translate, Review, Verify) met zes agentaanroepen. Het script raakt alleen de web-UI, nooit de firmware | `.claude/workflows/translate-webui-language.js:1-11`, `.claude/workflows/translate-webui-language.js:28-70` |
| `.claude/workflows/archive/implement-next-task-865-drain.js` | Workflow-script, gearchiveerd | niet vermeld | De oude drain-engine voor TASK-865 (Audit, Select, Implement, Review, Land, Announce, ADR Evaluation). De skill zegt: "do not run it" | `.claude/skills/implement-next-task/SKILL.md:15-17`, `.claude/workflows/archive/implement-next-task-865-drain.js:4-12` |
| `tools/adr-kit/agents/adr-generator.md` | agentdefinitie van de ADR-kit | `sonnet`; tools Read, Write, Edit, Glob, Grep, Bash | Schrijft één volledige ADR in `docs/adr/`; zie hoofdstuk 10 | `.claude/adr-kit-guide.md:21`, `tools/adr-kit/agents/adr-generator.md:2-5` |

De map-inhoud is sinds 2026-11-29 niet gewijzigd: `git diff --stat 0243dfbfc HEAD -- .claude/agents .claude/workflows` is leeg.

**Review- en auditagents.** Naast de cyclus bestaat een aparte laag van reviews en audits, met hun uitkomst als kennisbron in de repo (hoofdstuk 9).

| Artefact | Wie start het, welk model | Uitkomst | Bron |
|---|---|---|---|
| `.full-review/` | Meerfasige review van 2026-04-30; model niet vermeld | fasebestanden en een state-bestand; alle 15 Highs gesloten. Het oude archief `.full-review-archive-20260421-085044` is opgeruimd; zijn state-bestand staat nu in `.full-review/archive/` (gewijzigd 2026-11-21) | `.full-review/state.json:1-16`, `.full-review/archive/state.json:1-16` |
| `.external-reviews/` | Review buiten de eigen pijplijn, Opus, 2026-04-21; sindsdien geen nieuwe externe ronde | handoff-document met bevindingen | `.external-reviews/HANDOFF-claude-review-c-codebase-303Qj.md:3-4` |
| `docs/reviews/` | Reviews en audits per onderwerp, onder meer de read-only Fable-audit van de coördinator (2026-11-12). Daarnaast interne UX-reviews door de rol `otgw-ux-designer`, toegewezen door de coördinator, die de bevindingen omzet in taken voor `otgw-webui` | 26 reviewmappen, één overzichtspagina, één los voorstel voor 1.x-issues (2026-12-18) en `archive/`; 101 bestanden | `docs/reviews/2026-11-12_pic68-otdirect-parity-audit/REVIEW.md:3`, `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md:3`; `find docs/reviews -type f`, `ls docs/reviews` |
| `docs/audits/` | Losse audits | 7 bestanden | `ls docs/audits` |

De vertaalworkflow laat het patroon van §5.3 in het klein zien: `opus` voor het vertalen, voor de twee adversariële reviewers en voor een editor die elke bevinding zelf tegen de code toetst (`.claude/workflows/translate-webui-language.js:52-67`).

### 5.5 Skill-inventaris

De repo telt 12 skills in `.claude/skills/`, 2 commands in `.claude/commands/`, 1 agentdefinitie in `.claude/agents/` en 1 actief Workflow-script in `.claude/workflows/` (plus 1 in `archive/`). Nieuw is `dl-remote-telemetry` (2026-12-04). Zes skills dragen `disable-model-invocation: true`: alleen de gebruiker roept ze aan (`beta-prerelease`, `flash`, `release`, `release-2x`, `update-docs`, `update-docs-2x`). Gewijzigd zijn zeven bestaande `SKILL.md`-bestanden, drie andere bestanden van `analyze-capture` en het command `check_otgw_issues`. Meetwijze: `ls` van de vier mappen, `grep -l "disable-model-invocation: true" .claude/skills/*/SKILL.md` en `git diff --stat 0243dfbfc HEAD -- .claude/skills .claude/commands .claude/agents .claude/workflows` (17 bestanden, 2.469 regels erbij, 310 eraf).

| Skill of command | Trigger | Doel | Kanalen | Toestemmingsniveau | Bron |
|---|---|---|---|---|---|
| `/implement-next-task` | "pak de volgende taak", "implement next task"; door het model aan te roepen | Doorlopende cyclus over het 2.0.0-backlog, taak voor taak | `#alpha-testing` (meldingen zijn notices), DM aan Robert, Sergeant D bij SAT, GitHub via `gh` | Autonoom; stopt voor PIC-flash, release, push naar `main`, force-push en andermans werk mergen | `.claude/skills/implement-next-task/SKILL.md:1-25`, `.claude/skills/implement-next-task/SKILL.md:56`, `.claude/skills/implement-next-task/SKILL.md:85-86`, `.claude/skills/implement-next-task/SKILL.md:131-132`, `.claude/skills/implement-next-task/SKILL.md:174-178` |
| `/beta-release-2x` | De coördinator start haar zelf op T-75; hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00, op de snijtijden 08:00, 13:00 en 18:00 of als spoedtrein (2026-12-16) | Publieke 2.x-beta vanaf `dev`: kandidaatcommit met release-docs, build, 60 min soak op de releasebuild, tag, draft-first prerelease, Pages-manifest voor de in-app-update | `#beta-testing`, `#alpha-testing`, `#dev-sat-mqtt`, GitHub Releases | Staande toestemming van Robert sinds 2026-11-14; de Pages-push sinds 2026-12-10; een kortere soak alleen met Roberts woorden | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:50-93`, `.claude/skills/beta-release-2x/SKILL.md:317-322`, `.claude/skills/beta-release-2x/SKILL.md:382`, `.claude/skills/beta-release-2x/SKILL.md:107-110` |
| `/release-2x` | Alleen gebruiker | Stabiele 2.x-release op `release/2.x`; nog niet uitgevoerd: `git tag -l 'v2*'` geeft alleen beta-tags | Aankondiging NL en EN, GitHub Releases, DM | Drie checkpoints; per actie een expliciete ja per DM | `.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/release-2x/SKILL.md:43-49`, `.claude/skills/release-2x/SKILL.md:65-73` |
| `/update-docs-2x` | Alleen gebruiker, of release-mode vanuit de twee 2.x-releaseskills | Handleidingen EN en NL, API-docs en C4-docs bijwerken sinds de laatste v2-tag | Geen Discord; bericht aan de 2.0.0-lead-sessie | Vraagt toestemming vóór de push; één background-subagent tegelijk, die alleen docs wijzigt | `.claude/skills/update-docs-2x/SKILL.md:1-34`, `.claude/skills/update-docs-2x/SKILL.md:112-113`, `.claude/skills/update-docs-2x/SKILL.md:293-295` |
| `/release` | Alleen gebruiker | Doorverwijzing naar de 1.x-releaseskill in de `otgw-1.x.x`-worktree | geen | Eigen proces staat op de 1.x-lijn | `.claude/skills/release/SKILL.md:1-5` |
| `/beta-prerelease` | Alleen gebruiker | Doorverwijzing naar de 1.x-beta-skill | geen | Voor een 2.x-beta verwijst zij naar `/beta-release-2x` | `.claude/skills/beta-prerelease/SKILL.md:1-5` |
| `/update-docs` | Alleen gebruiker | 1.x-documentatie-update; volledige kopie in de dev-tree | niet vermeld | Alleen 1.x-lijn | `.claude/skills/update-docs/SKILL.md:1-11` |
| `/flash` | Alleen gebruiker | Bouwen en via USB flashen; verouderd, zie hoofdstuk 7 | geen | Botst met de bench-tester-regel | `.claude/skills/flash/SKILL.md:1-5`, `CLAUDE.md:23` |
| `analyze-capture` | Een tester post of mailt een capture; Robert vraagt wat een ketel deed; door het model aan te roepen | Capture omzetten in getelde feiten, een verhaal in tijdsvolgorde en grafieken | Discord alleen als Robert erom vraagt | Geen eigen stop | `.claude/skills/analyze-capture/SKILL.md:1-11`, `.claude/skills/analyze-capture/SKILL.md:100-103` |
| `dl-remote-telemetry` (nieuw, 2026-12-04) | Robert of de coördinator noemt een telemetrie-id en wil zien wat die unit deed; door het model aan te roepen | Een tijdvenster van één unit ophalen, lokaal decoderen en drie grafieken maken; met `field_proof.py` een oordeel per build voor het ledger | geen; de data mag nooit naar Discord of de repo | Alleen lezen; een token voor de ruwe records vraagt één DM aan Robert | `.claude/skills/dl-remote-telemetry/SKILL.md:1-16`, `.claude/skills/dl-remote-telemetry/SKILL.md:104-111`, `.claude/skills/dl-remote-telemetry/FIELD-PROOF.md:3-29` |
| `translate_webui_otgw-firmware` | Robert vraagt een nieuwe web-UI-taal, ontbrekende vertalingen of een review; door het model aan te roepen | Taalpakket toevoegen of bijwerken via het Workflow-script | Materiaal naar de comms-agent | Push na het go van de coördinator | `.claude/skills/translate_webui_otgw-firmware/SKILL.md:8-22`, `.claude/skills/translate_webui_otgw-firmware/SKILL.md:65-69` |
| `firmware-design-handoff` | Door het model aan te roepen; generieke skill | Design-system-pakket voor een on-device web-UI | geen | Geen eigen stop; stelt eerst vragen aan de gebruiker | `.claude/skills/firmware-design-handoff/SKILL.md:1-4`, `.claude/skills/firmware-design-handoff/SKILL.md:25-27` |
| `/backlog_discord` | Stap 0 van de cyclus, of los | Onbeantwoorde berichten beantwoorden en backlog-verzoeken uit Discord afhandelen; zie hoofdstuk 6 | `#dev-sat-mqtt` (backlog-commando's) en `#alpha-testing` (gelezen, geen commando's) | Phase 0 draait altijd; Phase 1 stopt bij een watermerk jonger dan 5 minuten | `.claude/commands/backlog_discord.md:1-16`, `.claude/commands/backlog_discord.md:27-31`, `.claude/commands/backlog_discord.md:40-41`, `.claude/skills/implement-next-task/SKILL.md:44-49` |
| `/check_otgw_issues` (herschreven 2026-12-16) | De coördinatorsessie; stopt als alle drie de watermerken jonger zijn dan 2 uur | Discord, GitHub en Tweakers scannen, indelen en doorgeven: `otgw-architect` maakt taken, BlueFlame antwoordt, `otgw-dev` herstelt; zie hoofdstuk 6 | Discord, GitHub, Tweakers | Maakt geen branch, bump of fix; publieke tekst na "GO" van de coördinator; vragen per DM aan Robert | `.claude/commands/check_otgw_issues.md:1-19`, `.claude/commands/check_otgw_issues.md:36`, `.claude/commands/check_otgw_issues.md:45-48` |

**Wat sinds 2026-11-29 inhoudelijk veranderde.**

| Skill of command | Wijziging | Datum | Bron |
|---|---|---|---|
| `/implement-next-task` | Reviewers per risicoklasse A, B of C in plaats van een vast team; de Haiku-runner is weg en de hoofdsessie draait de gates | 2026-12-11 | `.claude/skills/implement-next-task/SKILL.md:33-36`, `.claude/skills/implement-next-task/SKILL.md:197`, `.claude/skills/implement-next-task/SKILL.md:214-221` |
| | Bewijs loopt via het build-ledger; de bench-aanvraag noemt het ledgerbestand | 2026-11-29 | `.claude/skills/implement-next-task/SKILL.md:191`, `.claude/skills/implement-next-task/SKILL.md:257` |
| | Bewijsroute per AC in het plan; een schrijfactie in productie gaat vóór de build naar Robert | 2026-12-14 | `.claude/skills/implement-next-task/SKILL.md:167-172` |
| `/beta-release-2x` | Build-ledger openen, lezen en controleren (`check --for publish`) vóór tag en publicatie; zeven dagen bewaren | 2026-11-29 | `.claude/skills/beta-release-2x/SKILL.md:49`, `.claude/skills/beta-release-2x/SKILL.md:274`, `.claude/skills/beta-release-2x/SKILL.md:388`, `.claude/skills/beta-release-2x/SKILL.md:492` |
| | SAT heet in de notes "off by default", niet meer experimenteel (TASK-3281) | 2026-12-05 | `.claude/skills/beta-release-2x/SKILL.md:171-173` |
| | Pages-manifest voor de in-app-update als standaardstap van `beta_publish.py`; capturetools als losse assets | 2026-12-10 | `.claude/skills/beta-release-2x/SKILL.md:166-170`, `.claude/skills/beta-release-2x/SKILL.md:315-347` |
| | Vaste bench-broker met eigenaar en controle vóór de soakklok | 2026-12-11 | `.claude/skills/beta-release-2x/SKILL.md:268` |
| | Releasetrein op 08:00, 13:00 en 18:00, met spoedtrein | 2026-12-16 | `.claude/skills/beta-release-2x/SKILL.md:54-61` |
| | Soakklasse small (15 min, nooit voor een publieke binary) en een maximum van 60 minuten voor elke validatierun | 2026-12-16 | `.claude/skills/beta-release-2x/SKILL.md:72-88` |
| | Draaivolgorde voor `beta_publish.py` met verdictbestand, en drie nieuwe valkuilen | 2026-12-16 tot 2026-12-21 | `.claude/skills/beta-release-2x/SKILL.md:370-385`, `.claude/skills/beta-release-2x/SKILL.md:512-514` |
| | Volledige hostronde vóór de bump met `host_cpp_sweep.py` (TASK-3614) | 2026-12-20 | `.claude/skills/beta-release-2x/SKILL.md:230` |
| | `--soak-waiver`: een kortere soak alleen met Roberts geciteerde woorden (TASK-3636) | 2026-12-21 | `.claude/skills/beta-release-2x/SKILL.md:382` |
| `/release-2x` | Build-ledger als bron voor elke poort; Pages-manifest met `scripts/release_stable_manifest.py`, waarvan de push een harde stop blijft | 2026-11-29 tot 2026-12-10 | `.claude/skills/release-2x/SKILL.md:55`, `.claude/skills/release-2x/SKILL.md:179`, `.claude/skills/release-2x/SKILL.md:199-206` |
| `/release` en `/beta-prerelease` | Verwijzing naar het build-ledger, dat ook voor een 1.x-build geldt | 2026-11-29 | `.claude/skills/release/SKILL.md:45`, `.claude/skills/beta-prerelease/SKILL.md:42` |
| `/check_otgw_issues` | Herschreven voor de coördinator: verdeling over rolnamen, geen checkpoints, geen branch of bump, geen antwoord zonder "GO" | 2026-12-16 | `.claude/commands/check_otgw_issues.md:1-15` |
| `analyze-capture` | Een uitspraak over SAT vraagt een citaat van onze implementatie of een besluit, niet meer van thermo-nova; `.tar.xz`-uploads; vergelijking van telemetrieverbindingen met WiFi-uitval | 2026-12-07 | `.claude/skills/analyze-capture/SKILL.md:30`, `.claude/skills/analyze-capture/SKILL.md:39-40`, `.claude/skills/analyze-capture/SKILL.md:62-65` |
| `/update-docs-2x` | SAT heet "off by default" in plaats van experimenteel; de zin bevat een typefout ("asoff") | 2026-12-05 | `.claude/skills/update-docs-2x/SKILL.md:153-157` |

Naast de skills dragen scripts het werk. `scripts/beta_publish.py` doet tag, draft, Pages-push, publicatie en hercontrole in één commando en staat een echte run pas toe na twee dry runs op twee verschillende beta's (`scripts/beta_publish.py:2-36`); de beta-skill beschrijft sinds 2026-12-16 de draaivolgorde (`.claude/skills/beta-release-2x/SKILL.md:370-385`). `scripts/beta_changes_since.py` zet de commits sinds de vorige beta-tag in drie groepen als checklist voor de notes; de skill noemt het niet (`scripts/beta_changes_since.py:2-10`). Nieuw zijn onder meer `scripts/buildledger.py`, `scripts/push_check.py`, `scripts/check_push_gate.py`, `scripts/restack.py`, `scripts/status_report.py` en `scripts/discord-watch.py`. De pijplijn zelf staat in hoofdstuk 7.

**Plugin-skills buiten de repo.** Twee plugins leveren skills die niet in `.claude/skills/` staan. De ADR-kit levert `/adr-kit:context`, `/adr-kit:adr` en de `adr-generator`-subagent (hoofdstuk 10). De superpowers-skills zijn niet in de repo geïnstalleerd. `CLAUDE.md` vroeg tot 2026-12-11 `superpowers:verification-before-completion` vóór elke Done-claim; die zin is bij de inkorting vervallen. Eerder gebruik is aantoonbaar: `docs/superpowers/` bevat 11 bestanden uit de keten brainstorm, spec en plan, waarvan 5 een "REQUIRED SUB-SKILL"-regel voor de uitvoerende subagent dragen (`CLAUDE.md:40`, `CLAUDE.md:57`, `.claude/settings.json:121-123`, commit `94b5584a8`; `find docs/superpowers -type f`, `grep -rl "REQUIRED SUB-SKILL" docs/superpowers`).

### 5.6 De ontwikkelcyclus in het kort

Eén aanroep van `/implement-next-task` werkt het backlog taak voor taak af tot niets meer uitvoerbaar is; de hoofdsessie stuurt elke stap zelf (`.claude/skills/implement-next-task/SKILL.md:8-10`). De poorten, de build-lock, de NAS-bench en de publicatie staan in hoofdstuk 7; hier alleen de volgorde en wie er aan zet is.

1. **Stap 0 en 0b.** Eerst testervragen via `/backlog_discord`, dan de GitHub-sweep met `gh` (`.claude/skills/implement-next-task/SKILL.md:44-100`).
2. **Stap 1, kiezen.** Eerste actie `-s "In Progress" -a @claude`, daarna de melding in `#alpha-testing` (`.claude/skills/implement-next-task/SKILL.md:102-134`).
3. **Stap 2 en 3, ontwerp en zelfreview.** Plan in de taak, dan de advisor of een `opus`-reviewagent (`.claude/skills/implement-next-task/SKILL.md:136-160`).
4. **Stap 4, notice.** Plan in `#alpha-testing` zonder te wachten; het plan noemt per AC de bewijsroute, en een schrijfactie in productie gaat eerst naar Robert. SAT-regelgedrag wacht op het OK van Sergeant D of op de 24-uursregel, met een plan dat onze implementatie en de vastgelegde besluiten citeert (`.claude/skills/implement-next-task/SKILL.md:162-187`, `.claude/rules/sat-ground-truth.md:25-26`).
5. **Stap 5, implementeren.** Rood op de oude code, `sonnet` wijzigt, de hoofdsessie draait de gates, en elk resultaat wordt een ledgerregel (`.claude/skills/implement-next-task/SKILL.md:189-212`).
6. **Stap 6, review naar risicoklasse.** Op de uncommitted diff, met de opdracht te weerleggen (`.claude/skills/implement-next-task/SKILL.md:214-225`).
7. **Stap 7, Done met bewijs.** Final summary per AC, bump, één commit; nog niet pushen (`.claude/skills/implement-next-task/SKILL.md:227-246`).
8. **Stap 8 en 9, build, bench, push, post, verslag.** De skill nummert het verslag als stap 8, maar laat het pas posten na build, bench en push uit stap 9: "Only after its passing report: push, post the zip and the step 8 report". Vóór het buildslot komt nog de tweede lezing uit de gids. Daarna terug naar stap 0 (`.claude/skills/implement-next-task/SKILL.md:248-288`, `.claude/skills/implement-next-task/SKILL.md:266-267`, `.claude/skills/implement-next-task/SKILL.md:290-297`).

```mermaid
sequenceDiagram
  autonumber
  participant R as Robert
  participant CO as Coordinator
  participant DEV as Developer main session
  participant SUB as Subagents
  participant BT as otgw-bench-tester
  participant U as Bench unit and NAS jobs
  participant DC as Discord alpha-testing
  participant GH as origin/dev

  DEV->>DC: Step 1 notice, task picked up
  DEV->>SUB: Step 3 plan review, advisor or opus
  SUB-->>DEV: Findings on the plan
  DEV->>DC: Step 4 plan notice, no wait
  DEV->>SUB: Step 5 implement with sonnet
  SUB-->>DEV: Diff
  DEV->>DEV: Runs the gates itself, lines in the build ledger
  DEV->>SUB: Step 6 review by risk class, opus, sonnet or none
  SUB-->>DEV: Findings to refute the change
  Note over DEV: Reads raw evidence itself, then bump and one commit
  Note over DEV: Second read of the committed diff by another session
  DEV->>CO: Build announced, assert-head.sh proves the hash
  DEV->>BT: Bench request with githash, artifact path, behaviour, ledger file
  DEV-->>CO: Copy of the bench request
  BT->>U: WiFi OTA flash, githash check, measurement jobs on the NAS
  U-->>BT: Results
  BT-->>DEV: Verdict, ledger lines, bench ACs ticked
  DEV->>CO: Push slot request
  CO-->>DEV: Slot, no freeze
  DEV->>GH: Push
  DEV->>CO: Status quotes git rev-parse --short HEAD, plus tag, tasks, evidence
  DEV->>DC: Flash zip via webhook script
  CO->>DC: Plain-language report, ledger updated
  opt Open decision
    CO->>R: DM with one question, options, advice
    R-->>CO: Answer, relayed to the session
  end
```

De volgorde na de commit volgt `CLAUDE.md:63-64`, `docs/guides/agent-build-and-bench.md:9-11`, `docs/guides/agent-build-and-bench.md:122`, `CLAUDE.md:29` en `.claude/rules/discord.md:19-22`.

### 5.7 Andere agents en het gedeelde AGENT-CORE-blok

Buiten de lokale Claude Code-sessies werken Codex, GitHub Copilot en Claude in GitHub Actions. Codex en Copilot lezen elk een eigen instructiebestand; Claude in Actions heeft geen eigen bestand en werkt op een checkout van de repo, zonder submodules (`.github/workflows/claude.yml:28-37`). Het AGENT-CORE-blok staat woord voor woord in de drie instructiebestanden en zegt zelf dat `CLAUDE.md` wint waar een ander bestand afwijkt (`CLAUDE.md:12-30`, `AGENTS.md:7-25`, `.github/copilot-instructions.md:3-21`). `CONTRIBUTORS.md` noemt de drie assistenten sinds 2026-11-20 ook publiek (`CONTRIBUTORS.md:13`).

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  CORE["AGENT-CORE block<br/>13 rules, identical in three files<br/>CLAUDE.md wins"]:::gate
  TEST["tests/test_agent_core_block.py<br/>6 tests, local run only"]:::gate
  SATB["SAT ground truth block<br/>rules file and AGENTS.md only"]:::gate
  REG["Private register<br/>docs/sat/decisions submodule"]:::stop

  CM["CLAUDE.md<br/>plus .claude/rules"]:::store
  AM["AGENTS.md"]:::store
  CI["copilot-instructions.md"]:::store

  CC["Claude Code sessions<br/>local"]:::bot
  CX["Codex"]:::agent
  CP["GitHub Copilot<br/>IDE chat, coding agent, code review"]:::agent
  GA1["claude.yml<br/>on @claude mention"]:::ext
  GA2["claude-code-review.yml<br/>on pull request, forks skipped"]:::ext
  GA3["trigger-copilot-agent.yml<br/>workflow_dispatch, creates issue"]:::ext
  PROF["13 agent profiles, 2 instructions,<br/>1 prompt, 18 skills in .github"]:::store
  GH["GitHub issues and PRs"]:::ship

  CORE --- CM
  CORE --- AM
  CORE --- CI
  TEST -. "fails on drift" .-> CORE
  SATB --- CM
  SATB --- AM
  CM --> CC
  AM --> CX
  CI --> CP
  PROF --> CP
  CC -- "post-checkout hook, with access" --> REG
  GA3 -- "issue with label copilot" --> CP
  GA1 -- "claude-code-action v1,<br/>no model set, no submodules" --> GH
  GA2 -- "code-review plugin,<br/>no model set" --> GH
```

| Agent | Leest | Trigger | Model | Bron |
|---|---|---|---|---|
| Codex | `AGENTS.md` (922 regels): "These instructions adapt the repository's Claude guidance for Codex agents". Het bestand draagt het AGENT-CORE-blok, het SAT-blok en sinds 2026-11-20 de twee nieuwe ontwerpprincipes. Het SAT-blok draagt sinds 2026-12-17 ook de 24-uursregel. De volledige tekst over open vragen, die in `CLAUDE.md` is ingekort, staat hier nog | Lokale sessie naast Claude-sessies; geen workflow gevonden. Op 2026-11-17 werkte Codex in een eigen worktree `pr701` aan PR-reviewbevindingen voor cloud-recording. Twee rollen zijn vastgelegd: de "Codex review chat", waarin Robert op 2026-10-28 de SAT-uitvoeringsoverdracht liet maken, en de "Codex graph updater", die alleen de uitvoeringsindex, de graph-audit, het handoff-document en de navigatieverwijzingen bezit. `CLAUDE.md` verplicht elke agent dat handoff-document te lezen vóór SAT-werk onder TASK-1412 | niet vermeld in de repo | `AGENTS.md:1-3`, `AGENTS.md:52-54`, `AGENTS.md:255-279`, `docs/plans/2026-11-20-repo-cleanup/branches-audit.md:109`, `docs/sat/sat-low-load-agent-handoff-2026-10-28.md:3`, `docs/sat/sat-low-load-agent-handoff-2026-10-28.md:35`, `CLAUDE.md:38` |
| GitHub Copilot (IDE) | `.github/copilot-instructions.md` (1.490 regels); zegt zelf dat delen onder het core-blok voor 1.x geschreven zijn en dat `CLAUDE.md` wint. Geen SAT-blok en geen nieuwe ontwerpprincipes | niet vermeld | niet vermeld | `.github/copilot-instructions.md:3-27` |
| Copilot coding agent | `.github/instructions/adr.coding-agent.instructions.md`, optioneel een persona uit `.github/agents/` | `workflow_dispatch` van `trigger-copilot-agent.yml` met `title`, `task`, `agent`, `labels`; de workflow maakt een issue met label `copilot` | niet vermeld | `.github/workflows/trigger-copilot-agent.yml:19-56`, `.github/workflows/trigger-copilot-agent.yml:96-114` |
| Copilot code review | `.github/instructions/adr.code-review.instructions.md` | PR-review op ADR-compliance | niet vermeld | `ls .github/instructions` |
| Claude in GitHub Actions, `claude.yml` | geen eigen prompt; voert uit wat het commentaar vraagt. `.claude/rules/` zit in de checkout, het privé-register niet | `issue_comment`, `pull_request_review_comment`, `issues` (opened, assigned), `pull_request_review`, alleen met `@claude` in de tekst | geen model-parameter; `anthropics/claude-code-action@v1` | `.github/workflows/claude.yml:3-19`, `.github/workflows/claude.yml:28-44` |
| Claude Code Review, `claude-code-review.yml` | plugin `code-review@claude-code-plugins` | `pull_request` (opened, synchronize, ready_for_review, reopened); alleen PR's uit dezelfde repo, forks worden overgeslagen | geen model-parameter | `.github/workflows/claude-code-review.yml:3-5`, `.github/workflows/claude-code-review.yml:15-20`, `.github/workflows/claude-code-review.yml:42-47` |

Er zijn nu 9 workflows; nieuw is `push-hygiene.yml` (TASK-3460), een mechanische controle van toegevoegde regels op `dev` en `lane/**`, geen agent (`.github/workflows/push-hygiene.yml:1-15`). De CI-kant staat in hoofdstuk 7 en 8.

**Copilot-bestanden.** `.github/agents/` bevat 13 profielen; de keuzelijst van `trigger-copilot-agent.yml` biedt er 11 aan (niet `expert-react-frontend-engineer` en `gpt-5-beast-mode`). Alleen `gpt-5-beast-mode` declareert in de frontmatter een model; `task-planner` noemt een Sonnet-model alleen in een promptsjabloon (`.github/workflows/trigger-copilot-agent.yml:38-50`, `.github/agents/gpt-5-beast-mode.agent.md:3`, `.github/agents/task-planner.agent.md:266`). Daarnaast staan er twee instructiebestanden in `.github/instructions/` en één prompt, `.github/prompts/check-discord-issues.prompt.md`, die Discord-kanalen scant (`.github/prompts/check-discord-issues.prompt.md:1-12`). `.github/skills/` telt 18 skills, waarvan alleen `adr` projectspecifiek is. In de repo-opruiming van 2026-11-20 koos Robert optie A voor beslissing D4: de 17 generieke skills gaan van `dev` af, de `adr`-skill en de 13 profielen blijven. Op HEAD is alleen het docs-deel uitgevoerd; de 17 skills staan er nog (`docs/plans/2026-11-20-repo-cleanup-plan.md:185`, `docs/plans/2026-11-20-repo-cleanup-plan.md:192`, `docs/adr/README.md:1279`; `ls .github/skills`).

| Profiel | Doel volgens de frontmatter | Model in frontmatter | In de keuzelijst |
|---|---|---|---|
| `adr-generator` | ADR's schrijven, een tweede generator naast die van de ADR-kit | geen | ja |
| `api-architect` | API-ontwerp met werkende code | geen | ja |
| `context7` | actuele bibliotheekdocumentatie | geen | ja |
| `critical-thinking` | aannames uitdagen | geen | ja |
| `debug` | een bug vinden en fixen | geen | ja |
| `devils-advocate` | ideeën stresstesten | geen | ja |
| `expert-cpp-software-engineer` | C++-advies | geen | ja |
| `expert-react-frontend-engineer` | React-frontend; past niet bij dit project | geen | nee |
| `gpt-5-beast-mode` | autonome agent; botst met de projectregels | een GPT-model via Copilot | nee |
| `implementation-plan` | implementatieplan | geen | ja |
| `specification` | specificaties | geen | ja |
| `task-planner` | plannen; keten met `task-researcher` | geen (sjabloon noemt een Sonnet-model) | ja |
| `task-researcher` | onderzoek vóór het plan; schrijft naar `.copilot-tracking/research/` (2 bestanden) | geen | ja |

Bron per rij: de frontmatter van `.github/agents/<profiel>.agent.md`, `.github/workflows/trigger-copilot-agent.yml:38-50`, `ls .copilot-tracking/research`. De Copilot-instructies verwijzen gebruikers bovendien naar de projectwiki (`.github/copilot-instructions.md:628`).

**Wat er sinds 2026-11-29 in het blok veranderde.** Het blok groeide van 12 naar 13 regels (`CLAUDE.md:12-30`). Vier commits wijzigden het, en elk wijzigde de drie bestanden in dezelfde commit (`git log 0243dfbfc..HEAD -- CLAUDE.md`, per commit `git show --stat` over de drie bestanden). De inkorting van `CLAUDE.md` op 2026-12-11 liet het blok ongemoeid.

| Regel in het blok | Stand op 2026-11-29 | Stand op 2026-12-21 | Datum | Bron |
|---|---|---|---|---|
| **Build ledger** (nieuw) | bestond niet | Eén ledger per build is de enige waarheid; wat er niet in staat is geen bewijs, en een andere binary vraagt een eigen soak- of waiverregel | 2026-11-29 | `CLAUDE.md:22`, commit `af5b111a2` |
| Done needs evidence: waiver | geen definitie | Een waiver is Roberts eigen woorden, met de tekst van het AC, het risico dat blijft en een vervolgtaak of "none" | 2026-12-02 | `CLAUDE.md:21`, commit `2662b8019` |
| Firmware rules: TLS | geen HTTPS of WSS | geen inkomende HTTPS of WSS; uitgaande TLS alleen op borden met PSRAM (ADR-218) | 2026-12-03 | `CLAUDE.md:24`, commit `5cd6033dc` |
| Firmware rules: serieel | nooit naar `Serial` schrijven na init | `Serial` is op 2.x de USB CDC-poort; de PIC-lijn is OTGWSerial op UART0, en daar schrijft niets anders naar | 2026-12-03 | `CLAUDE.md:24`, commit `149b71094` |

```mermaid
timeline
  title AGENT-CORE block changes since 2026-11-15
  2026-11-21 : SAT ranking reversed, our implementation leads : Register moves to private submodule : Dutch in the Dutch support channel
  2026-11-22 : OTGW32 may be named in public
  2026-11-26 : New rule DM default : New rule Status reports : Web UI limit follows rest_max_inflight
  2026-11-27 : Beta window one per 3 hours from 07h to 22h : OTGW32 is a supported 2.0 configuration
  2026-11-29 : New rule Build ledger
  2026-12-02 : Waiver defined in Done needs evidence
  2026-12-03 : Outbound TLS only with PSRAM : Serial is USB CDC, UART0 is the PIC link
```

**De drifttest.** `tests/test_agent_core_block.py` bevat zes tests: elk bestand draagt het blok, de blokken zijn identiek (na CRLF-normalisatie), het blok noemt de gedeelde regels, `AGENTS.md` verkiest de backlog-MCP-server niet, de Copilot-instructies beschrijven de 2.x-lijn, en `CLAUDE.md` wijst naar een bestaande Discord-gids (`tests/test_agent_core_block.py:22-24`, `tests/test_agent_core_block.py:36-69`). De lijst met verplichte zinnen eist sinds 2026-12-03 de nieuwe TLS-regel; de ledgerregel en de waiverdefinitie staan er niet in (`tests/test_agent_core_block.py:47-51`). De test bestaat omdat de bestanden elkaar vóór TASK-1625 tegenspraken (`tests/test_agent_core_block.py:1-9`). Twee zustertests bewaken andere gedeelde blokken. De SAT-test is op 2026-11-21 herschreven: zij eist nu "our implementation is leading" en slaat de controle op het registerbestand en op de referentiekopie over als de submodule niet is uitgecheckt (`tests/test_sat_ground_truth_block.py:39-45`, `tests/test_sat_ground_truth_block.py:72-84`). De derde bewaakt het ADR-blok tussen `CLAUDE.md` en `AGENTS.md`: sinds 2026-12-11 eist zij de verwijzing naar `binding: true` en faalt zij als er weer ADR-nummers in het blok staan (`tests/test_adr_governance.py:164-176`). Alle drie slagen op HEAD; de SAT-test slaat twee controles over omdat de submodules niet zijn uitgecheckt. Geen workflow en geen git-hook draait de AGENT-CORE- of de SAT-drifttest; `/update-docs-2x` laat bij een wijziging van `CLAUDE.md` of `AGENTS.md` alleen `tests/test_adr_governance.py` draaien (`.claude/skills/update-docs-2x/SKILL.md:283`, `.githooks/pre-commit:2-11`, `.githooks/pre-push:2-19`).

De twee ontwerpprincipes van 2026-11-20 staan buiten het blok, in de sectie "Design Principles". Codex krijgt ze via `AGENTS.md`, Copilot niet: commit `8bc656fc1` wijzigde twee van de drie bestanden (`CLAUDE.md:46-47`, `AGENTS.md:53-54`). Sinds 2026-12-11 houdt `CLAUDE.md` vier ontwerpprincipes over; de algemene, zoals KISS en YAGNI, staan alleen nog in `AGENTS.md` (`CLAUDE.md:42-47`, `AGENTS.md:47-51`).

### 5.8 Spanningen

Leidend is steeds `CLAUDE.md` met zijn `.claude/rules/`-bestanden, tenzij de rij iets anders zegt (`CLAUDE.md:15`).

| # | Spanning | Ene kant | Andere kant | Leidend |
|---|---|---|---|---|
| S5.1 | Wie post het verslag in `#alpha-testing` | De skill laat de sessie zelf posten (`.claude/skills/implement-next-task/SKILL.md:248-253`) | De pushende sessie meldt aan de coördinator, die het verslag post (`.claude/rules/discord.md:21`) | `.claude/rules/discord.md:21`; de skill zegt zelf dat `CLAUDE.md` wint (`.claude/skills/implement-next-task/SKILL.md:19-20`) |
| S5.2 | Developer controleert zelf de hardware | Stap 1 laat de sessie nagaan welke boards aangesloten zijn (`.claude/skills/implement-next-task/SKILL.md:126-128`) | De bench-tester beheert elke unit (`CLAUDE.md:23`) | `CLAUDE.md:23` |
| S5.3 | `otgw-device-verify` bouwt en flasht buiten de regels om | USB-flash en eigen build via `scripts/device-verify.sh`, met een vast bench-adres en een vaste seriële poort (`.claude/agents/otgw-device-verify.md:11-21`); het script roept PlatformIO direct aan voor env `esp32` en flasht met `esptool` (`scripts/device-verify.sh:57-77`) | OTA eerst; alleen via de wrapper bouwen, nooit een directe `pio run`; op `dev` alleen `esp32-combo` (`CLAUDE.md:63`, `CLAUDE.md:64`) | `CLAUDE.md`; alleen de beschrijving van de agent is bijgewerkt (`.claude/agents/otgw-device-verify.md:3`) |
| S5.4 | `/flash` bouwt en flasht via USB | `.claude/skills/flash/SKILL.md:1-5` | `CLAUDE.md:23`; zie hoofdstuk 7 (in de vorige versie S7.11) | `CLAUDE.md:23` |
| S5.5 | Vertaalskill flasht zelf | De uitvoerende agent doet de OTA en de soak (`.claude/skills/translate_webui_otgw-firmware/SKILL.md:65-69`) | `CLAUDE.md:23` | `CLAUDE.md:23` |
| S5.6 | Cloudsessie-hook bouwt direct met `build.py` | `.claude/hooks/session-start-build-toolchain.sh:2-4` | `CLAUDE.md:63`; zie hoofdstuk 8 (in de vorige versie S8.8) | `CLAUDE.md:63` |
| S5.7 | Bench-tester en rolnamen zonder definitie | De regels geven `otgw-bench-tester` de enige flashbevoegdheid, en taken dragen rolnamen als assignee (`CLAUDE.md:23`, `task-1890:6`) | Geen agentbestand en geen regelbestand legt die rollen vast; alleen `/check_otgw_issues` verdeelt werk over rolnamen (`.claude/commands/check_otgw_issues.md:5-13`), en de taakskill schrijft `-a @claude` voor (`ls .claude/agents`, `.claude/skills/implement-next-task/SKILL.md:130`) | `CLAUDE.md:23` voor de bevoegdheid; de naamgeving is niet geregeld |
| S5.8 | Wie start en publiceert de beta | De coördinator "itself" (`CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:107-110`) | Tot en met 2026-11-20 deed sessie 92 het: beta.323 samengesteld door 92, beta.401 op Roberts verzoek in de CLI van 92 (`backlog/tasks/task-1982 - Public-beta-v2.0.0-beta.323-2026-11-15-20-00-slot.md:20`, `task-2945:21`). Sinds 2026-11-26 publiceert de coördinator zelf (`task-3090:45`) | `CLAUDE.md:18`; in de praktijk sinds 2026-11-26 gevolgd, een delegatie aan 92 is niet vastgelegd |
| S5.9 | Freeze rond een beta | "No dev freeze" en "No push freeze" (`.claude/skills/beta-release-2x/SKILL.md:131-134`, `.claude/skills/beta-release-2x/SKILL.md:141-143`) | Taaknotities melden een dev-freeze bij beta.401 (`task-2945:21`), een dev-freeze om 06:42 in een plan van 2026-11-20 (`backlog/tasks/task-2019 - Heap-low-point-of-~1-KB-hd_min_free_heap-1068-around-the-SAT-takeover-after-the-outside-temperature-returns.md:36`, `task-2019:42`), en een push-freeze "until beta.503 is tagged" (`task-3167:43`) | De skill (gedateerde tekst van Robert, 2026-11-15); een freeze die de coördinator toch afkondigt, moet een sessie volgens `CLAUDE.md:26` respecteren |
| S5.10 | `AGENTS.md` buiten het core-blok | Schrijft `python build.py` voor en laat na Done direct committen en pushen (`AGENTS.md:122`, `AGENTS.md:39`) | Core-blok: alleen de wrapper, push na gates, freezes en bench-OK (`AGENTS.md:22`, `AGENTS.md:18`, `AGENTS.md:21`) | Het core-blok |
| S5.11 | Copilot-restanten uit 1.x | De prompt maakt een `fix-issue-*`-branch, bumpt de patchversie met `autoinc-semver.py` en bouwt met `python build.py --firmware` (`.github/prompts/check-discord-issues.prompt.md:69-89`); de instructies noemen `addOTWGcmdtoqueue` en geven een flash-instructie (`.github/copilot-instructions.md:554`, `.github/copilot-instructions.md:587`) | `addCommandToQueue()`, wrapper, direct op `dev`, alleen de bench-tester flasht (`CLAUDE.md:23-24`, `CLAUDE.md:27`, `CLAUDE.md:83`) | `CLAUDE.md` |
| S5.12 | Drifttests draaien niet in CI | `tests/test_agent_core_block.py:10` ("Run: python ..."), geen workflow of hook | De test moet drift tussen drie bestanden voorkomen (`CLAUDE.md:12`); zie hoofdstuk 10 (in de vorige versie S10.4) | Alleen lokaal afgedwongen |
| S5.13 | Copilot-toewijzing | De commentaarkop zegt dat het issue aan de coding agent wordt toegewezen (`.github/workflows/trigger-copilot-agent.yml:9-11`) | Het script zet alleen het label, zonder assignee (`.github/workflows/trigger-copilot-agent.yml:96-114`) | De code |
| S5.14 | Verwijzing zonder doel voor Copilot en CI | Het core-blok verwijst naar "the SAT ground truth block" en naar het register onder `docs/sat/decisions/` (`.github/copilot-instructions.md:9`, `.github/copilot-instructions.md:19`) | Het SAT-blok staat alleen in `.claude/rules/sat-ground-truth.md` en `AGENTS.md`; het register is een privé-submodule die een CI-checkout niet ophaalt (`.claude/rules/sat-ground-truth.md:5-12`, `AGENTS.md:255`, `.gitmodules:10-13`, `.github/workflows/claude.yml:28-31`) | `CLAUDE.md` met `.claude/rules/sat-ground-truth.md`; wie het register niet kan lezen, kan de regel "check tegen het register" niet uitvoeren |
| S5.15 | DM-standaard tegenover "nooit interactief" | Het blok laat een interactieve batch toe als Robert erom vraagt (`CLAUDE.md:19`) | "never as an interactive CLI question" en "never AskUserQuestion" in dezelfde `CLAUDE.md` (`CLAUDE.md:18`, `CLAUDE.md:44`); `firmware-design-handoff` stelt standaard eerst vragen (`.claude/skills/firmware-design-handoff/SKILL.md:25-27`); de directive-changelog noemt de route nog "interactively" (`docs/process/directive-changelog.md:26`) | `CLAUDE.md:19`: de uitzondering geldt alleen op Roberts verzoek en per batch |
| S5.16 | `/implement-next-task` noemt de oude API-grens | Stap 3 toetst op "the 2-concurrent-API rule" (`.claude/skills/implement-next-task/SKILL.md:154-155`) | Het blok: hoogstens wat het apparaat meldt, 2 als het niets meldt (`CLAUDE.md:24`, `docs/process/directive-changelog.md:48`) | `CLAUDE.md:24` |
| S5.17 | SAT-bron in `analyze-capture` en `/backlog_discord` | Deels opgelost (2026-12-07, commit `8dbc6179b`): `analyze-capture` vraagt nu een citaat van onze implementatie of een besluit (`.claude/skills/analyze-capture/SKILL.md:62-65`), al begint die alinea nog met "the firmware is never the source of truth". Rest: "comparison with thermo-nova and the firmware" (`.claude/commands/backlog_discord.md:20`) | Onze implementatie en de vastgelegde besluiten zijn leidend, Alex Wijns laatste 5.x-release is referentie en thermo-nova is geschiedenis (`.claude/rules/sat-ground-truth.md:6-15`, ADR-329) | `.claude/rules/sat-ground-truth.md` |
| S5.18 | OTGW32 en hoofdstuktelling in `/update-docs-2x` | De subagent mag geen OTGW32-vermelding toevoegen, en de release-mode-controle eist nul treffers; de tabel kent 10 hoofdstukken (`.claude/skills/update-docs-2x/SKILL.md:148-149`, `.claude/skills/update-docs-2x/SKILL.md:219`, `.claude/skills/update-docs-2x/SKILL.md:282`, `.claude/skills/update-docs-2x/SKILL.md:124-137`) | Dezelfde skill en het blok laten de naam toe; de handleiding heeft hoofdstuk 11 en 12 over de OTGW32 (`.claude/skills/update-docs-2x/SKILL.md:41-44`, `CLAUDE.md:28`, `docs/manuals/en/ch11-otgw32-hardware.md:1`, `docs/manuals/en/ch12-classic-vs-otgw32.md:1`) | `CLAUDE.md:28` |
| S5.19 | Toegeschreven tijden in de beta-skill | De skill schrijft Robert tijden toe zonder bericht-ID (`.claude/skills/beta-release-2x/SKILL.md:50-52`, `.claude/skills/beta-release-2x/SKILL.md:68`, `.claude/skills/beta-release-2x/SKILL.md:94`, `.claude/skills/beta-release-2x/SKILL.md:104`) | Elke toegeschreven tijd wordt letterlijk geciteerd met ID, ook in een skill (`.claude/rules/discord.md:35-37`) | `.claude/rules/discord.md:35-37` |
| S5.20 | Stille lancering buiten het blok | Het blok zegt alleen dat de OTGW32 publiek genoemd mag worden (`CLAUDE.md:28`) | "No Discord announcement of the hardware launch until Robert says so" staat in `.claude/rules/discord.md:5` en in de skills, niet in het blok dat Codex en Copilot lezen | `.claude/rules/discord.md:5`; Codex en Copilot zien die beperking niet |
| S5.21 | Opruimbesluit niet uitgevoerd | Robert koos op 2026-11-20 optie A voor D4: de 17 generieke Copilot-skills gaan van `dev` af (`docs/plans/2026-11-20-repo-cleanup-plan.md:185`, `docs/plans/2026-11-20-repo-cleanup-plan.md:192`) | `.github/skills/` telt op HEAD nog 18 mappen (`ls .github/skills`) | Het besluit van Robert; de uitvoering staat open in TASK-2955 (In Progress) |
| S5.22 | Blokwijzigingen zonder taak | Van de negen commits die het AGENT-CORE-blok tussen 2026-11-15 en 2026-11-29 wijzigden, noemen er drie een taak (TASK-3013, TASK-3094, TASK-3097); vier dragen `[no-task]` en twee geen van beide (commits `7085821c9`, `f0b073eb0`, `03b4e44d4`; `[no-task]` in `0c59f2db0`, `cce1b37d0`, `72e8afa74`, `d5f4c5ac0`; geen van beide in `834bfd7b8`, `4fd73e2c2`). Van de vier daarna noemt er één een taak (`149b71094`), dragen er twee `[no-task]` en één geen van beide (`af5b111a2`). De commit-msg-hook eist een taak-ID alleen bij gestagede paden onder `src/OTGW-firmware/`, `src/libraries/`, `docs/` en `backlog/`, en laat dan `[no-task]` als uitzondering toe (`.githooks/commit-msg:59-72`, `.githooks/commit-msg:141`); `CLAUDE.md`, `AGENTS.md` en `.github/` vallen erbuiten | "Every change starts from a Backlog.md task" (`CLAUDE.md:20`) | `CLAUDE.md:20`; voor wijzigingen aan de instructiebestanden zelf dwingt geen hook een taak af |
| S5.23 | Route van de bench-aanvraag (nieuw) | Rechtstreeks naar de bench-tester met kopie aan de coördinator, en een lane-artefact zonder tussenkomst (`docs/guides/agent-build-and-bench.md:122-123`) | "request a bench run through the coordinator" in het blok, in `CLAUDE.md` en in de skill (`CLAUDE.md:23`, `CLAUDE.md:64`, `.claude/skills/implement-next-task/SKILL.md:208`, `.claude/skills/implement-next-task/SKILL.md:265`); dezelfde gids zegt het ook nog zo (`docs/guides/agent-build-and-bench.md:9`, `docs/guides/agent-build-and-bench.md:120-121`) | Roberts uitspraak van 2026-12-16; TASK-3464 staat nog op To Do en het blok is niet aangepast |
| S5.24 | Aantal compilerjobs en het buildcommando in de skills (nieuw) | Hoogstens 6 jobs, alleen via de wrapper (`CLAUDE.md:63`, `docs/guides/agent-build-and-bench.md:7`) | "at most 4 jobs" (`.claude/skills/implement-next-task/SKILL.md:198`); beide 2.x-releaseskills bouwen met `OTGW_BUILD_JOBS=4 ./.build-python/python.exe build.py` (`.claude/skills/beta-release-2x/SKILL.md:242`, `.claude/skills/release-2x/SKILL.md:156`) | `CLAUDE.md:63` |
| S5.25 | Soak in de twee releaseskills (nieuw) | 60 minuten is het maximum voor elke validatierun, ook voor de stabiele kandidaat (`.claude/skills/beta-release-2x/SKILL.md:85-87`) | "the long run of more than 24 h on the final candidate" (`.claude/skills/release-2x/SKILL.md:59-60`) | Roberts uitspraak van 2026-12-16; `/release-2x` is niet aangepast |
| S5.26 | Leesplicht van OpenWolf (nieuw) | "Check .wolf/cerebrum.md before generating code. Check .wolf/anatomy.md before reading files" (`CLAUDE.md:5`) | Beide lezen is niet verplicht; vóór code leest een agent `do-not-repeat.md` (`.wolf/OPENWOLF.md:7`, `.wolf/OPENWOLF.md:12-13`, `.claude/rules/openwolf.md:6-7`) | `.wolf/OPENWOLF.md`, de jongere tekst; `CLAUDE.md:5` is bij de inkorting blijven staan |
| S5.27 | Codex leest een vollere vraagregel dan Claude (nieuw) | `CLAUDE.md:44` is ingekort | `AGENTS.md:52` heeft nog de volledige tekst; zie S4.26 | `CLAUDE.md:44` |

De spanning over de DM-route in de directive-changelog (in de vorige versie S5.15) is opgegaan in S5.15 hierboven; de delegatie aan de coördinator (in de vorige versie S5.9) staat in hoofdstuk 4.

> **Voor de plaat:** de coördinerende sessie is de ronde brander met de blauwe waakvlam in het midden (kobalt `#1d4ed8` naar cyaan, halo `#dbeafe`); daaromheen een ring van vier petrol zeshoeken (`#0e7490` op `#d9eff4`): Sonnet en Opus met hun monogram, plus Advisor en Review by risk class (Haiku is sinds 2026-12-11 vervallen). De ring hoort bij de ontwikkelsessie die de cyclus draait; zet hem bij voorkeur rond een kaart "Developer sessions" met de rolnamen otgw-dev, otgw-webui, otgw-docs en otgw-architect. Linksonder in de agentzone staan de kaart "Comms session (BlueFlame)" met kobaltrand en een gestippelde kobaltlijn naar de brander, en drie kleine satellieten "Other agents" (Codex · Copilot · CI Claude). Rechtsonder staat de bench-tester als werkbank met daarnaast een kleine grijze kast "NAS: measurement jobs"; hij is als enige agent verbonden met het bench-station. Lijnen tussen agents zijn petrol en doorgetrokken; oranje lijnen beginnen alleen bij mensen.

---

## 6. BlueFlame Bot: de waakvlam van de werkplaats

BlueFlame Bot is geen apart programma met eigen logica. Het is de **Discord-identiteit waaronder Claude Code-sessies lezen en schrijven** (`docs/guides/discord-mcp-server.md:17-18`), en sinds half november (vroegste vermelding 2026-11-18) ook de **naam van de comms-sessie** die de releasemeldingen, de SAT-vragen en het SAT-wijzigingsbericht aan Sergeant D bezit (`.claude/skills/beta-release-2x/SKILL.md:483-484`; `scripts/beta_publish.py:26`). Het gedrag staat in tekstbestanden die een sessie laadt: twee commands (`/backlog_discord`, `/check_otgw_issues`), stap 0 en 0b van `/implement-next-task`, de releaseskills, de regelbestanden één shellscript dat zips post en, sinds 2026-12-05, een alleen-lezen watcher (`scripts/discord-watch.py`). De techniek eronder is een lokaal Java-proces dat het bottoken vasthoudt, een webhook voor bestanden, `gh` voor GitHub en `curl` voor de Tweakers-feed.

Het ontwerp is daarmee **instructiegedreven**: wie wil weten wat de bot doet, leest de commands en regels; er is geen botcode om te inspecteren. Sinds 2026-11-29 veranderde vooral de bewaking zelf: `/check_otgw_issues` is op 2026-12-16 herschreven tot een coördinatorcommand dat alleen leest, triageert en overdraagt; een REST-watcher maakt van Discord-berichten gebeurtenissen; en een SAT-vraag wacht sinds 2026-12-17 hoogstens 24 uur op Sergeant D. `/backlog_discord` is ongewijzigd en stap 0b in de cyclus ook, waardoor de paden nu verschillende rolverdelingen kennen (S6.34). De harde waarborgen zitten in scripts die weigeren (§6.10); de rest is conventie, en daar zitten de meeste spanningen (§6.11).

![Plate B: BlueFlame Bot, watch loops and replies per channel](images/agentic-setup-plate-b.png)

*Plaat B, referentiewireframe in het lichte thema ([SVG](images/agentic-setup-plate-b.svg)): de drie bewakingslussen en de watcher bovenaan, Discord links, GitHub en Tweakers rechts, de spelregels als schilden rond de vlam, onderaan wat de bot oplevert en het fundament (Java-server, watermerken, `gh`, RSS, webhook, bot-REST). Zie [de beeldbrief](agentic-setup-image-brief.md), hoofdstuk 4.*

### 6.1 Eén naam, twee betekenissen, vier gezichten

"BlueFlame" staat op 2026-12-21 voor twee dingen: het botaccount op Discord en de comms-sessie die erdoor spreekt. De gids kent alleen het eerste ("The bot posts as **BlueFlame Bot**", `docs/guides/discord-mcp-server.md:18`); de skills, een script, ADR's en taaknotities gebruiken ook het tweede. Sinds 2026-12-16 noemt `/check_otgw_issues` de sessie voluit `BlueFlame Communication Officer` (`.claude/commands/check_otgw_issues.md:10`).

| Gezicht | Waar | Hoe | Bron |
|---|---|---|---|
| **BlueFlame Bot** (botaccount) | de Discord-guild van het project: kanalen en DM | `mcp__discord-mcp__*` via het lokale `saseq/discord-mcp`-proces | `docs/guides/discord-mcp-server.md:17-18`, `:38` |
| **BlueFlame Build Bot** (webhook) | alleen `#alpha-testing` | `scripts/discord-post-build.sh`, multipart-upload van de flash-zip | `backlog/archive/tasks/task-1313 - Post-the-combo-flash-zip-to-alpha-testing-via-webhook-after-each-build.md:32`; `docs/guides/discord-mcp-server.md:19` |
| **Maintainer-account op GitHub** | issues, PR's en releases van `rvdbreemen/OTGW-firmware` | `gh` "is logged in as the maintainer"; een eigen GitHub-identiteit voor de bot is niet gevonden in de repo | `.claude/skills/implement-next-task/SKILL.md:56` |
| **Anonieme lezer** | Tweakers-forumtopic 1653967 | `curl` op de RSS-feed, alleen lezen | `.claude/commands/check_otgw_issues.md:31` |

Op GitHub is de bot dus niet als bot herkenbaar: een commentaar dat om captures vraagt of een PR-review plaatst, staat op naam van de maintainer (`.claude/skills/implement-next-task/SKILL.md:89-98`).

**Drie stemmen achter de persona.**

| Stem | Wat zij op Discord doet | Vastgelegd in | Bron |
|---|---|---|---|
| **Coördinerende sessie** | Beheert de DM-route naar Robert, post het verslag per taak in `#alpha-testing`, houdt het alpha-ledger bij, start en publiceert de publieke beta, draait `/check_otgw_issues` en keurt elk publiek antwoord aan een tester vooraf goed | CLAUDE.md en de regels | `CLAUDE.md:18-19`, `:44`; `.claude/rules/discord.md:21-22`; `.claude/skills/beta-release-2x/SKILL.md:107-110`; `.claude/commands/check_otgw_issues.md:3-15` |
| **Ontwikkelsessie in de cyclus** | Post haar eigen taak- en planmelding en haar zip | de skill | `.claude/skills/implement-next-task/SKILL.md:131-132`, `:164-165`, `:279` |
| **Comms-sessie "BlueFlame"**, voluit `BlueFlame Communication Officer` (vroegste vermelding 2026-11-18, ADR-256) | Houdt de hele dag het concept van de releasenotities en de Discord-post actueel; is eigenaar van "Tell the people who asked for it" en "Tell Sergeant D what changed in SAT"; stelt de SAT-vragen en schrijft registerentries; analyseert tester-data; beantwoordt gebruikers in de supportkanalen na het "GO" van de coördinator en bewaakt die kanalen doorlopend | een command, de skills, een script, ADR's en taaknotities | `.claude/skills/beta-release-2x/SKILL.md:117-118`, `:483-484`; `.claude/skills/release-2x/SKILL.md:229-230`; `.claude/commands/check_otgw_issues.md:10`, `:13`, `:29`; `scripts/beta_publish.py:26`; `backlog/tasks/task-3039 - SAT-the-PWM-ON-time-counts-once-per-flame-on-phase-and-freezes-in-continuous-instead-of-resetting-entry-475-Sergeant-D.md:100`; `backlog/tasks/task-2993 - SAT-PWM-duty-always-with-the-live-flow-no-held-BT-entry-437-Sergeant-D.md:53`; `docs/adr/ADR-256-the-monitor-graph-history-stores-the-sat-target-in-its-own-column-a-slot-grows-from-14-to-16-bytes-amends-adr-193-and-adr-245.md:82-83` |

De comms-rol is daarmee van een terloopse vermelding uitgegroeid tot eigenaar van vaste stappen, maar CLAUDE.md en de regelbestanden definiëren haar niet, en in `.claude/agents/` staat alleen `otgw-device-verify.md` (S6.1). Wie een DM "van BlueFlame" stuurde, is uit de bronnen niet altijd af te leiden: een ADR schrijft dat BlueFlame Robert een lijst per DM stuurde (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:69`), terwijl vragen aan Robert via de coördinator lopen (`CLAUDE.md:44`).

**Vier technische paden.** Naast de MCP-tools, de webhook en `gh` bestaat een vierde pad: de **Discord REST API met het bottoken** uit de gebruikersomgeving. Dat pad is sinds 2026-11-26 de voorgeschreven bron voor elke tijd die aan Robert of Sergeant D wordt toegeschreven (`.claude/rules/discord.md:37`). De sessie `otgw-architect` leest er DM-antwoorden mee terug voordat een ADR ze citeert (`docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:120-122`; `docs/adr/ADR-304-one-beta-carries-the-adr-298-guards-the-new-partition-table-and-remote-telemetry-together-partly-supersedes-adr-298-release-order.md:65`, een ADR met status Rejected, `:4`), en `/beta-release-2x` noemt het als terugval voor posten als de MCP niet draait (`.claude/skills/beta-release-2x/SKILL.md:453-455`). Posten langs dit pad is niet aangetoond: bij TASK-1313 blokkeerde de auto-mode-classifier een POST met bottoken als "Credential Exploration" (`task-1313:32`), en daarom gaat de zip via een webhook. Sinds 2026-12-05 gebruikt ook `scripts/discord-watch.py` dit pad, alleen om te lezen (`scripts/discord-watch.py:2-5`; `docs/guides/discord-mcp-server.md:53`).

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  CO["Coordinator session<br/>DM channel, reports, ledger, beta publish"]:::bot
  CM["Comms session, named BlueFlame<br/>drafts, notices, SAT questions, support replies after GO"]:::bot
  DV["Developer main session<br/>task and plan notices, own zip"]:::agent
  AR["otgw-architect session<br/>reads DM answers back for ADRs"]:::agent
  P1["Path 1: MCP tools<br/>mcp__discord-mcp__*"]:::store
  P2["Path 2: Discord REST API<br/>bot token from user environment"]:::store
  P3["Path 3: webhook<br/>discord-post-build.sh"]:::store
  P4["gh CLI<br/>logged in as maintainer"]:::store
  BF(("BlueFlame Bot")):::bot
  BB(("BlueFlame<br/>Build Bot")):::bot
  MA(("Maintainer<br/>account")):::human
  X["Bot-token POST blocked by<br/>auto-mode classifier, TASK-1313"]:::stop
  CO --> P1
  CM --> P1
  DV --> P1
  AR -->|"read-back of times and quotes"| P2
  CM -->|"discord-watch.py, read only"| P2
  CO -.->|"fallback post, unproven"| P2
  DV --> P3
  CO --> P4
  CM --> P4
  P1 --> BF
  P2 --> BF
  P3 --> BB
  P4 --> MA
  P2 -.- X
```

### 6.2 Technische opbouw

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef risk fill:#ffffff,stroke:#b42318,color:#151a1f,stroke-dasharray:4 3
  subgraph WS["Maintainer's Windows workstation"]
    TASK["Scheduled task<br/>OTGW Discord MCP<br/>at logon and every minute"]:::store
    SUP["supervise-discord-mcp.ps1<br/>single instance, waits for network<br/>port check every 30 s"]:::store
    MCP["discord-mcp<br/>saseq, Java 17<br/>localhost:8085/mcp"]:::bot
    HOOK["SessionStart hook<br/>ensure-discord-mcp.ps1"]:::store
    CC["Claude Code sessions<br/>coordinator, BlueFlame, developers"]:::agent
    WH[("webhook URL<br/>outside the repo")]:::store
    WM[("watermarks and ledgers<br/>.claude and LOCALAPPDATA")]:::store
    WT["discord-watch.py<br/>one line per human message"]:::store
  end
  DG["Discord<br/>guild and DM"]:::ext
  GH["GitHub<br/>rvdbreemen/OTGW-firmware"]:::ext
  TW["Tweakers<br/>RSS topic 1653967"]:::ext
  PR["Private repo OTGW-sat-decisions<br/>submodule docs/sat/decisions"]:::ext
  HOST["Always-on Discord host<br/>rejected 2026-11-05"]:::risk
  TASK --> SUP -->|"starts or adopts"| MCP
  HOOK -->|"port closed, start task"| TASK
  CC -->|"starts a Monitor, re-armed every 30 min"| WT
  WT -->|"REST poll, read only"| DG
  CC -->|"mcp__discord-mcp__*"| MCP -->|"JDA gateway, bot token"| DG
  CC -->|"discord-post-build.sh"| WH -->|"curl, zip max 10 MB"| DG
  CC -.->|"REST API, bot token"| DG
  CC -->|"gh as maintainer"| GH
  CC -->|"curl RSS, read only"| TW
  CC <-->|"register and question queue"| PR
  CC <--> WM
  HOST -.-x MCP
```

| Onderdeel | Wat het doet | Bron |
|---|---|---|
| `saseq/discord-mcp` | Native Java-proces (Temurin JDK 17) op `http://localhost:8085/mcp`; logt via JDA in bij Discord voordat de poort opengaat; geen Docker sinds 2026-07-04 | `docs/guides/discord-mcp-server.md:12`, `:16` |
| Supervisor (sinds 2026-11-10) | Eén instantie (named mutex), wacht tot `discord.com:443` bereikbaar is, adopteert een draaiende server, controleert poort 8085 elke 30 s, herstart na exit of vier mislukte checks (back-off 15-120 s); geeft `DISCORD_TOKEN` en `DISCORD_GUILD_ID` uit de Windows-gebruikersomgeving mee | `docs/guides/discord-mcp-server.md:13`; `.claude/rules/discord.md:12` |
| Geplande taak | `OTGW Discord MCP`, bij inloggen na 20 s en elke minuut; een draaiende supervisor maakt extra starts no-ops | `docs/guides/discord-mcp-server.md:14` |
| SessionStart-hook | `ensure-discord-mcp.ps1` in de gebruikers-`settings.json` (niet in de projectconfig): start de taak als poort 8085 dicht is en wacht tot 40 s | `docs/guides/discord-mcp-server.md:15` |
| Tools | `read_messages(channelId, count)`, `send_message(channelId, message)`, `get_server_info`, `read_private_messages`, `send_private_message`; geen login-tool en geen bestandsparameter | `docs/guides/discord-mcp-server.md:26-31`; `.claude/skills/analyze-capture/SKILL.md:104` |
| Eén tokenhouder | Nooit een tweede proces op hetzelfde token: de gateway-verbindingen bijten elkaar. Op een tweede machine eerst de server op de eerste stoppen | `docs/guides/discord-mcp-server.md:21-22`; `docs/guides/second-machine-setup.md:39` |
| Watcher (nieuw 2026-12-05) | `scripts/discord-watch.py` peilt de support-, beta- en SAT-kanalen en de DM-kanalen via de REST API en print één regel per menselijk bericht, zodat een Claude Code Monitor er een gebeurtenis van maakt. Alleen lezen; het token komt uit `DISCORD_TOKEN` en wordt nooit geprint. Een Monitor loopt hoogstens 30 minuten en moet dus steeds opnieuw gestart worden. Kanaal- en gebruikersnummers staan in een gitignored config; één lezer per cursorbestand, anders ziet elk de helft | `docs/guides/discord-mcp-server.md:51-55`; `scripts/discord-watch.py:1-19` |
| Herstel | Bij "Expected token to be set" of HTTP 401 het Java-proces killen; de supervisor start een nieuwe (ongeveer 15 s back-off plus 18 s opstarten). Een verbonden sessie werkt door; een sessie die startte terwijl de server plat lag, voert één keer `/mcp` uit. `run-discord-mcp.ps1` nooit met de hand naast de supervisor starten | `docs/guides/discord-mcp-server.md:74-84`; `.claude/rules/discord.md:14` |
| Gemeten herstel (2026-11-10) | Gekilde java na 53 s terug, gekilde supervisor na 54 s via de minuuttrigger | `backlog/tasks/task-1793 - Discord-MCP-server-robust-autostart-supervisor-scheduled-task-SessionStart-hook.md:44` |
| Gemeten opstart na een echte reboot (2026-11-18) | Twee reboots: supervisor 44 s na de boot, poort 8085 ongeveer 2 min 21 s na de boot, zonder hulp. Het netwerk was er telkens al, dus het wachtpad zelf is alleen geïsoleerd getest. TASK-1793 staat op Done en AC2 is afgevinkt | `task-1793:38`, `:44`, `:6`, `:28` |

**Bewust geen always-on host.** De bot leeft alleen zolang de werkplek van de maintainer aanstaat en er een sessie draait die de commands uitvoert. Robert besloot op 2026-11-05 om geen always-on Discord-host (en geen tweede bench of build-runner) in te richten, omdat geen van beide de bottleneck was (`backlog/tasks/task-1636 - Decide-on-scaling-the-build-bench-and-Discord-host.md:41`). Een cron of geplande trigger voor de twee commands is niet gevonden in de repo; de watcher van 2026-12-05 draait ook alleen binnen een sessie. De bot moet in het Discord Developer Portal bovendien de privileged intents Message Content, Server Members en Presence hebben; de gids zegt dat die instelling sinds het opheffen van het oude brugdocument niet opnieuw is gecontroleerd (`docs/guides/discord-mcp-server.md:86-90`).

**Een etmaal van BlueFlame Bot.** De bewaking volgt het werk, niet de klok. Alleen de infrastructuur en het publicatievenster van de beta hebben een vaste tijd.

```mermaid
timeline
  title A day of BlueFlame Bot
  section Always, while the workstation is on
    Every 30 s : supervisor checks port 8085
    Every minute : scheduled task restarts a missing supervisor
  section While a cycle runs
    Before every task : /backlog_discord Phase 0, answers in alpha-testing and dev-sat-mqtt
                      : step 0b GitHub sweep
    After every bench OK : zip and report in alpha-testing
    While a Monitor is armed : discord-watch.py turns messages into events
    All day : BlueFlame keeps the release notes draft and the post draft current
    Every hour : check whether Sergeant D is back, a rule without a scheduler
    After 24 hours without his answer : Robert or our own advice decides
  section Publish window, 7 am to 10 pm, trains at 8, 13 and 18 h
    At most one public beta per 3 hours : note or zip in alpha-testing
                                        : announcement in beta-testing
                                        : one notice per requester
                                        : SAT change post to Sergeant D in dev-sat-mqtt
  section By hand
    Coordinator starts it : /check_otgw_issues over Discord, GitHub and Tweakers
  section Silent periods
    No cycle running or workstation off : nothing is read or answered
```

In de stille periodes blijft alles liggen: een vraag in `#alpha-testing` wacht tot de volgende `/backlog_discord`-run, een GitHub-issue tot de volgende sweep, en `#beta-testing` en de supportkanalen tot BlueFlame ze via de watcher ziet of iemand `/check_otgw_issues` start; Tweakers heeft alleen dat laatste. De watermerken van dat command staan op HEAD nog op `2026-11-14T21:15:27Z`, 37 dagen vóór de peildatum. Een run na die datum is in de repo niet zichtbaar, en een stempel ouder dan 3 dagen telt sinds de herschrijving als 3 dagen oud (`.claude/discord_last_checked.txt:1`; `.claude/commands/check_otgw_issues.md:19`). Bronnen voor de tijdlijn: `docs/guides/discord-mcp-server.md:13-14`, `:53`; `.claude/skills/implement-next-task/SKILL.md:44-54`; `.claude/skills/beta-release-2x/SKILL.md:50-59`, `:117-118`, `:422-484`; `.claude/rules/sat-ground-truth.md:25`.

### 6.3 Kanalenkaart

De kanaalnummers staan in `docs/guides/discord-mcp-server.md:40-47`; dit document neemt ze niet over.

| Kanaal | Wat de bot leest | Wat de bot schrijft | Taal | Wie triggert | Bron |
|---|---|---|---|---|---|
| `#alpha-testing` | elke run de nieuwste 40 (Phase 0); 25 per run van `/check_otgw_issues` | taakaankondiging, planmelding, verslag per taak, alpha-zip (webhook), notitie "beta.N is now the public beta", antwoorden aan testers | Engels | `/backlog_discord`, `/implement-next-task` stap 1, 4, 8, 9, `/beta-release-2x` | `.claude/commands/backlog_discord.md:18`, `:31`; `.claude/skills/implement-next-task/SKILL.md:131-132`, `:164-165`, `:248-253`; `.claude/skills/beta-release-2x/SKILL.md:422-448` |
| `#dev-sat-mqtt` | nieuwste 25 (Phase 0) plus nieuw sinds het watermerk | antwoorden op backlog-commando's, SAT-vragen aan Sergeant D (in de praktijk het hoofdkanaal), **het SAT-wijzigingsbericht na elke beta en stable release** | Engels | `/backlog_discord`, releaseskills, BlueFlame | `.claude/commands/backlog_discord.md:15`, `:31`; `docs/guides/discord-mcp-server.md:43`; `.claude/skills/beta-release-2x/SKILL.md:484`; `.claude/skills/release-2x/SKILL.md:230` |
| DM met Robert | antwoorden van Robert | één open beslissing per bericht, met opties, gevolgen en advies; in de praktijk genummerd en in het Nederlands | geen regel gevonden | elke sessie, via de coördinator; de watcher kan DM's meelezen | `CLAUDE.md:18-19`, `:44`; `docs/adr/ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md:78-80` |
| `#beta-testing` | 25 per run van `/check_otgw_issues`; de vorige releasepost wordt teruggelezen | beta-aankondiging met alle wijzigingen sinds de vorige post, korte noot bij een stabiele release; antwoorden via BlueFlame na "GO"; in de praktijk ook capture-ontvangst en ontwerpvoorstellen | Engels | `/check_otgw_issues`, releaseskills | `.claude/commands/check_otgw_issues.md:10`, `:29`, `:47`; `.claude/skills/beta-release-2x/SKILL.md:449-482`; `.claude/skills/release-2x/SKILL.md:218-219`; `backlog/tasks/task-1544 - beta.1-follow-up-24-h-soak-and-macOS-capture-run-waived-for-v2.0.0-beta.1.md:63` |
| `#english-support` | idem | Engelse aankondiging van een stabiele release; antwoorden en capture-verzoeken via BlueFlame na "GO" | Engels | idem | `.claude/commands/check_otgw_issues.md:29`, `:47`; `.claude/skills/release-2x/SKILL.md:217-218`; `task-1544:45` |
| `#nederlandse-ondersteuning` | idem | Nederlandse aankondiging van een stabiele release ("idiomatic Dutch"); antwoorden via BlueFlame na "GO" | **altijd Nederlands** (Robert, 2026-11-21) | idem | `CLAUDE.md:28`; `.claude/commands/check_otgw_issues.md:29`, `:47`; `.claude/skills/release-2x/SKILL.md:40`, `:217`; `backlog/tasks/task-1786 - Classic-S3-Mini-PIC-no-longer-detected-after-flashing-with-migrate.md:50` |
| `#devs-esp-firmware` | idem | antwoorden via BlueFlame na "GO" (procedure; een voorbeeld is niet gevonden) | Engels | `/check_otgw_issues` | `.claude/commands/check_otgw_issues.md:29`, `:47` |
| Plek van de vraag (sinds 2026-11-27) | de bron van elke verschenen TASK | één kort bericht per persoon per release: wat veranderde, wat wel en niet geverifieerd is, de releaselink | Engels volgens de stap (S6.9) | BlueFlame, Phase 6 van beide releaseskills | `.claude/skills/beta-release-2x/SKILL.md:483`; `.claude/skills/release-2x/SKILL.md:229` |
| GitHub issues | open issues (50), door `/check_otgw_issues` met `body`; commentaar (max. 5) alleen bij bugs | vraag om captures, antwoord op een gewone vraag, `Fixes #N` of `Refs #N` in commits | Engels | stap 0b, `/check_otgw_issues` | `.claude/skills/implement-next-task/SKILL.md:56-100`; `.claude/commands/check_otgw_issues.md:21`, `:30` |
| GitHub PR's | open PR's (30) | review als PR-commentaar; mergen alleen na Roberts "ja" per PR | Engels | stap 0b | `.claude/skills/implement-next-task/SKILL.md:93-98` |
| GitHub releases | n.v.t. | beta-prerelease (`--latest=false`), stabiele release | Engels | releaseskills, `scripts/beta_publish.py` | `.claude/skills/beta-release-2x/SKILL.md:26-28`; `scripts/beta_publish.py:18-30` |
| Tweakers-topic | RSS: `<description>`, bij kandidaten `<content:encoded>` | niets; een postmechanisme is niet gevonden in de repo | n.v.t. | `/check_otgw_issues` | `.claude/commands/check_otgw_issues.md:22`, `:31` |

```mermaid
flowchart LR
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  BF(("BlueFlame Bot")):::bot
  AT["#alpha-testing<br/>English"]:::ext
  DS["#dev-sat-mqtt<br/>English"]:::ext
  DM["DM with Robert<br/>default channel for questions"]:::human
  GHI["GitHub issues and PRs<br/>as maintainer"]:::ext
  BT["#beta-testing<br/>English"]:::ext
  ES["#english-support<br/>English"]:::ext
  NL["#nederlandse-ondersteuning<br/>always Dutch"]:::ext
  DEV["#devs-esp-firmware"]:::ext
  TW["Tweakers RSS<br/>read only"]:::ext
  AT <-->|"replies, reports, zips"| BF
  DS <-->|"backlog commands, SAT questions"| BF
  DM <-->|"one question, one decision"| BF
  GHI <-->|"capture requests, reviews"| BF
  BT <-->|"read, reply after coordinator GO"| BF
  ES <-->|"read, reply after coordinator GO"| BF
  NL <-->|"read, reply after coordinator GO"| BF
  DEV <-->|"read, reply after coordinator GO"| BF
  TW -.->|"read"| BF
  BF ==>|"SAT change post after every release"| DS
  BF ==>|"beta announcement, all changes"| BT
  BF ==>|"stable release EN"| ES
  BF ==>|"stable release NL"| NL
  BF -.->|"requester notices after a release"| BT & ES & NL
```

Voor de vier kanalen onderaan bestaat sinds 2026-12-16 **een antwoordprocedure**. De coördinator leest ze met `/check_otgw_issues`, schrijft het antwoord, toetst het aan feiten die in de sessie geopend zijn en stuurt BlueFlame "GO" met de exacte tekst; BlueFlame post, en het bericht wordt teruggelezen (`.claude/commands/check_otgw_issues.md:10`, `:47`). De coördinator antwoordt een tester nooit zelf, stuurt een tester geen DM en belooft geen datum of release (`:15`). BlueFlame bewaakt deze kanalen al en geeft testerberichten door; de sweep vangt alleen wat niet is doorgegeven (`:29`). De gids noemt de kanalen nog alleen "Read by `/check_otgw_issues`" (`docs/guides/discord-mcp-server.md:44-47`; S6.7). De praktijk van vóór die datum: coördinator en comms-sessie beantwoordden er gebruikers (`backlog/tasks/task-1896 - SAT-a-PIC-measured-outside-temperature-DS18B20-on-the-gateway-boiler-without-MsgID-27-never-counts-as-valid-SAT-stays-handed-back-outside_temp_missing.md:57`), captures van testers kwamen in `#beta-testing` binnen (`task-1544:63`), en Robert vroeg de bot daar een ontwerp uit te zoeken (`backlog/tasks/task-1979 - HA-climate-entity-follows-SAT-when-SAT-is-enabled-target-temperature-and-presets-like-the-web-UI.md:25`, `:51`). De releasenotities sturen gebruikers zelf naar `#beta-testing` of `#alpha-testing` met hun capture, en vroegen sinds beta.432 (2026-11-25) om bij elke melding de firmwareversie en de starttijd van de gateway te noemen (`docs/releases/RELEASE_NOTES_2.0.0-beta.503.md:1231-1235`).

### 6.4 Drie lussen, een watcher en vier paden per bron

Er zijn drie bewakingslussen (`/backlog_discord`, de GitHub-sweep en `/check_otgw_issues`), maar vier paden: `/backlog_discord` bestaat uit twee fasen met een verschillende vroege stop. Sinds 2026-12-05 staat daar een watcher naast die niets zelf doet: hij levert alleen gebeurtenissen aan een sessie. Van de lussen is alleen `/check_otgw_issues` sinds 2026-11-29 gewijzigd, en die is geheel herschreven (commit `c9ebbfb3b`, 2026-12-16).

| Pad | Bron | Wanneer | Vroege stop | Watermerk | Reageert het? | Bron |
|---|---|---|---|---|---|---|
| `/backlog_discord` Phase 0 | Discord | vóór elke nieuwe taak (stap 0), of los | geen: draait altijd | geen | ja, met mention | `.claude/commands/backlog_discord.md:27-36`; `.claude/skills/implement-next-task/SKILL.md:44-49` |
| `/backlog_discord` Phase 1-4 | Discord | idem | watermerk jonger dan 5 minuten | `.claude/discord_backlog_last_checked.txt` (zonder bestand: 1 uur terug) | ja, backlog-antwoorden | `.claude/commands/backlog_discord.md:10`, `:38-45` |
| GitHub-sweep (stap 0b, directive 2026-11-05) | GitHub | vóór elke nieuwe taak | geen | geen bestand: ontdubbeling op de URL in `backlog/` | ja, op het issue of de PR | `.claude/skills/implement-next-task/SKILL.md:51-100` |
| `/check_otgw_issues` | Discord, GitHub, Tweakers | met de hand, door de coördinatorsessie; geen skill roept het aan | alle drie stempels jonger dan 2 uur; een stempel ouder dan 3 dagen telt als 3 dagen | `.claude/discord_last_checked.txt`, `github_last_checked.txt`, `tweakers_last_checked.txt`; alleen bijgewerkt voor een bron die echt helemaal gelezen is | ja, maar indirect: BlueFlame post na "GO" van de coördinator | `.claude/commands/check_otgw_issues.md:3`, `:10`, `:19`, `:32`, `:47` |
| `scripts/discord-watch.py` | Discord-kanalen en DM's uit een lokale config | zolang een Monitor loopt (hoogstens 30 minuten, dan opnieuw starten) | geen | `scripts/discord-watch.cursors.json`, gitignored; de eerste run begint bij "nu" | nee, alleen een regel per bericht aan de sessie | `docs/guides/discord-mcp-server.md:51-55`; `scripts/discord-watch.py:13-18` |

**Andere bewakings- en reactiepaden.** Buiten de drie lussen reageren of lezen nog vier paden mee. Geen ervan spreekt als BlueFlame Bot.

| Pad | Trigger | Wie reageert, onder welke naam | Bron |
|---|---|---|---|
| `claude-code-review.yml` | elke PR uit dezelfde repo (opened, synchronize, ready_for_review, reopened); forks overgeslagen | Claude Code Action, automatische PR-review onder de GitHub-app | `.github/workflows/claude-code-review.yml:3-5`, `:15-20` |
| `claude.yml` | `@claude` in een issue, PR-commentaar of review | Claude Code Action, voert de vraag uit | `.github/workflows/claude.yml:3-19` |
| Copilot-prompt `check-discord-issues` | met de hand in de IDE | GitHub Copilot, scant vier Discord-kanalen | `.github/prompts/check-discord-issues.prompt.md:1-40` |
| `docs/daily-issue-report.md` | onbekend; de generator staat niet in de repo | een dagrapport over GitHub en Tweakers (24 uur), laatste versie van 2026-07-11; verweesd | `docs/daily-issue-report.md:1-4` |

#### 6.4.1 Discord: `/backlog_discord`, eerst niemand onbeantwoord laten

Phase 0 negeert het watermerk bewust, omdat een tijdfilter berichten mist die binnenkwamen terwijl een vorige run bezig was, of die wel gelezen maar niet beantwoord zijn (`.claude/commands/backlog_discord.md:29`).

```mermaid
sequenceDiagram
  autonumber
  participant S as Main session, BlueFlame Bot
  participant P as People file, local
  participant A as #alpha-testing
  participant D as #dev-sat-mqtt
  participant R as Private SAT register, submodule
  participant B as backlog CLI
  S->>P: read roles and per-person rules
  Note over S,P: file missing, then answer only Sergeant D and Robert
  rect rgba(29,78,216,0.08)
  Note over S,A: Phase 0, always runs
  S->>A: read_messages, newest 40
  S->>D: read_messages, newest 25
  S->>S: which messages still need an answer?
  S->>R: grep message ID, is each Sergeant D answer recorded?
  R-->>S: if not, write the entry, refresh index and live queue first
  S->>A: answer oldest first, with mention and file and line evidence
  Note over S: cannot finish now, then a short holding answer naming the task<br/>older than 7 days, then report to Robert in the session
  end
  rect rgba(14,116,144,0.08)
  Note over S,D: Phase 1 to 4, only if the watermark is older than 5 min
  S->>D: read_messages, count 25, filter on watermark
  S->>S: detect intent, list, show, move, assign, note, search, board, help
  S->>B: backlog task list, edit, search
  B-->>S: result
  S->>D: send_message, under 1500 characters
  end
  S->>S: count line, unanswered found N, answered N, held N
```

| Onderwerp | Regel | Bron |
|---|---|---|
| Wie een antwoord krijgt | Sergeant D, een tester uit het people-bestand, iemand anders die `@BlueFlame Bot` aanspreekt, of Robert als hij de bot aanspreekt; mits het people-bestand het niet uitsluit en er nog geen later botbericht is dat die persoon met `<@ID>` noemt en de inhoud behandelt | `.claude/commands/backlog_discord.md:32` |
| Registercontrole (sinds 2026-11-21) | Stap 3 grept het bericht-ID in `docs/sat/decisions/sergeant-d-corrections.md`. Dat bestand bestaat alleen met de privé-submodule; wat de bot zonder submodule doet, zegt de commandtekst niet (S6.21) | `.claude/commands/backlog_discord.md:33`; `.gitmodules:10-13` |
| Backlog-commando's | Alleen uit `#dev-sat-mqtt`; nooit een taak wijzigen zonder expliciet verzoek; niet reageren op algemene chat | `.claude/commands/backlog_discord.md:18`, `:161-167` |
| Zuinigheid (B1-B5) | Altijd een statusfilter of `--limit`, nooit het volledige bord, bijlagen alleen bij een bugwoord, antwoorden onder 1500 tekens | `.claude/commands/backlog_discord.md:5-11` |

#### 6.4.2 GitHub: elke issue en PR wordt een taak

```mermaid
flowchart TD
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  L["gh issue list 50, gh pr list 30<br/>skip maintainer and bot accounts"]:::agent
  U{"URL already in backlog/?"}:::gate
  N["append note to the existing task<br/>if something changed"]:::store
  C{"kind"}:::gate
  BUG["task GitHub #N, label github<br/>priority high, picked first"]:::agent
  PR["task Review PR #N, labels github,pr<br/>reviewers by risk class, tests, build, bench"]:::agent
  FEAT["task with needs-maintainer-ok<br/>one DM to Robert with advice"]:::human
  Q["plain question<br/>answer on the issue directly"]:::agent
  CAP["no captures, then ask the reporter<br/>in an issue comment, OTGW32 may be named"]:::agent
  M["merge only after Robert's yes per PR<br/>credit the author in #alpha-testing"]:::human
  L --> U
  U -->|"yes"| N
  U -->|"no"| C
  C -->|"bug"| BUG --> CAP
  C -->|"PR"| PR --> M
  C -->|"feature, proposal, discussion"| FEAT
  C -->|"question"| Q
```

De sweep eindigt met één regel in de sessie: `github: open issues N, PRs N, new tasks N (ids), notes added N` (`.claude/skills/implement-next-task/SKILL.md:99-100`). Ontdubbelen gebeurt op de volledige URL, omdat een korte `#N` ongerelateerde tekst raakt (`:64-71`). De eerste proefrun (2026-11-05) vond 4 open issues en 0 PR's (`backlog/tasks/task-1637 - implement-next-task-sweep-GitHub-issues-and-PRs-file-new-ones-as-tasks-and-pick-them-up.md:35`). Sinds 2026-11-29 kwamen er weer GitHub-taken bij: 14 nieuwe taakbestanden met het label `github`, onder meer voor de 1.x-meldingen #710 tot en met #715 met hun 2.x-tegenhangers, en als laatste TASK-3650 voor issue #738 op 2026-12-21 (telling met `git log --diff-filter=A` op `backlog/tasks/`). Of de sweep of `/check_otgw_issues` ze vond, staat er niet bij. Het commentaar dat om captures vraagt, mag de OTGW32 sinds 2026-11-27 bij naam noemen (`.claude/skills/implement-next-task/SKILL.md:91-92`). Los daarvan start een `@claude`-mention in een issue de GitHub-workflow "Claude Code" (`.github/workflows/claude.yml:13-37`).

#### 6.4.3 Breed: `/check_otgw_issues` over drie bronnen

```mermaid
flowchart TD
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  E{"all three stamps<br/>younger than 2 hours?"}:::gate
  STOP["Nothing new since last check"]:::store
  D["Discord, 5 channels x 25<br/>skip Robert, bots, BlueFlame's own posts"]:::agent
  G["GitHub, open issues with body, open PRs<br/>first 5 comments, bugs only"]:::agent
  T["Tweakers, RSS feed<br/>see 6.4.4"]:::agent
  W["stamp written only for a source<br/>that was read in full"]:::store
  TR["triage in the scratchpad<br/>one line per item, dedupe on URL"]:::agent
  K{"class"}:::gate
  BUG["bug, priority high<br/>no capture, then ask for one"]:::agent
  FEAT["feature or question<br/>needs-maintainer-ok, one DM to Robert"]:::human
  KNOWN["already known<br/>append evidence to the task"]:::store
  AR["otgw-architect<br/>files one task per item, reports the ids"]:::agent
  GO{"coordinator checks the text<br/>GO with the exact wording"}:::gate
  BF["BlueFlame Communication Officer<br/>posts, message is read back"]:::bot
  FIX["otgw-dev lane from the task<br/>flash and bench only otgw-bench-tester"]:::agent
  REP["report block<br/>ranges, task ids, replies, NOT checked"]:::store
  E -->|"yes"| STOP
  E -->|"no"| D & G & T --> W --> TR --> K
  K --> BUG --> AR
  K --> FEAT --> AR
  K --> KNOWN
  BUG -->|"reply text"| GO --> BF
  AR --> FIX
  AR --> REP
  KNOWN --> REP
  BF --> REP
```

Het command is op 2026-12-16 herschreven voor de rol van coördinator. Het maakt geen branch, bumpt, bouwt en repareert niet: de hoofdboom is voor de coördinator alleen-lezen en een fix loopt als lane van `otgw-dev` door de gewone taakcyclus (`.claude/commands/check_otgw_issues.md:3`). De oude Phase 4 tot en met 6 en de twee interactieve checkpoints zijn weg.

| Stap | Wie | Bron |
|---|---|---|
| Bronnen lezen, triage, ontdubbelen | coördinator | `.claude/commands/check_otgw_issues.md:9` |
| Publiek antwoord aan een tester of melder | `BlueFlame Communication Officer` post; de coördinator keurt vooraf de exacte tekst goed | `.claude/commands/check_otgw_issues.md:10`, `:47` |
| Taken aanmaken | `otgw-architect`, één taak per item met de URL in de beschrijving; leest de code op beide lijnen als de melding ook `dev` kan raken, met het label "code read, not run" | `.claude/commands/check_otgw_issues.md:11`, `:45` |
| Repareren | lane van `otgw-dev`, pas als de taak bestaat; flashen en benchen alleen door `otgw-bench-tester` | `.claude/commands/check_otgw_issues.md:12`, `:48` |
| Vragen aan Sergeant D | alleen BlueFlame, één vraag per bericht | `.claude/commands/check_otgw_issues.md:13` |
| Besluit dat alleen Robert kan nemen (feature, vraag) | label `needs-maintainer-ok` en één DM met opties en advies, nooit een interactieve CLI-vraag | `.claude/commands/check_otgw_issues.md:36`, `:52` |

De zuinigheidsregels O1-O7 bleven in kern staan (`.claude/commands/check_otgw_issues.md:17-25`): vroege stop, 25 berichten per kanaal, GitHub-commentaar alleen bij bugs, bij Tweakers eerst de korte beschrijving, logs doorzoeken en nooit in hun geheel lezen. Anders is het volgende:

- **Ontdubbelen op de URL**, niet op trefwoorden of `#N` (`.claude/commands/check_otgw_issues.md:24`).
- **Screenshots van testers zijn privémateriaal.** BlueFlame bewaart ze ongeopend buiten de repo; ze gaan alleen open als de triage dat nodig heeft. Een device-info-JSON wordt nooit geciteerd (`.claude/commands/check_otgw_issues.md:23`).
- **Geen eigen lezing van een onduidelijke zin.** Aanleiding is een publiek antwoord van 2026-12-16 dat het tegendeel zei van wat de tester bedoelde en gecorrigeerd moest worden. Nu: citeren, vragen, en BlueFlame de dubbelzinnigheid laten melden (`.claude/commands/check_otgw_issues.md:40`).
- **De lijn benoemen**: gaat de melding over 1.x of 2.x, afgeleid van de versie die de melder noemt; ontbreekt die, dan vragen (`.claude/commands/check_otgw_issues.md:39`).
- **Publieke tekst** bevat geen datum, belofte, taak-id of tijdstip van een fix en geen apparaatgegevens (`.claude/commands/check_otgw_issues.md:47`).
- **Het eindverslag noemt ook wat niet is bekeken** (`.claude/commands/check_otgw_issues.md:50-52`).

**Zwakke plek.** Het stempel wordt nog steeds aan het eind van Phase 1 gezet, dus vóór de triage van Phase 2; nieuw is dat het alleen mag voor een bron die helemaal gelezen is (`.claude/commands/check_otgw_issues.md:32`, `:34`). Breekt de triage af, dan gelden die berichten toch als gezien. De doorlopende bewaking door BlueFlame vangt dat voor Discord op (`:29`), niet voor GitHub en Tweakers; voor GitHub bestaat stap 0b. En een pauze langer dan 3 dagen laat een gat: een ouder stempel telt als 3 dagen, met als reden dat BlueFlame het oudere Discord-verkeer al deed (`:19`). Voor Tweakers geldt die reden niet.

#### 6.4.4 Tweakers: alleen lezen

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  RSS["Tweakers RSS<br/>topic 1653967"]:::ext
  CURL["curl, saved as bytes, then decoded<br/>items newer than the stamp"]:::agent
  DESC["read description only"]:::agent
  KW{"bug keyword<br/>Dutch or English?"}:::gate
  SKIP["skip the item"]:::store
  FULL["read content:encoded<br/>summarise in English"]:::agent
  WMK[("tweakers_last_checked.txt")]:::store
  TRI["triage with Discord and GitHub items<br/>new task via otgw-architect, or a note"]:::agent
  NOPOST["no post on Tweakers<br/>no mechanism in the repo"]:::stop
  RSS --> CURL --> DESC --> KW
  KW -->|"no"| SKIP
  KW -->|"yes"| FULL --> TRI
  CURL -->|"only after a full read"| WMK
  TRI -.- NOPOST
```

De stap is met het command herschreven en bestaat nu uit één regel (`.claude/commands/check_otgw_issues.md:31`) plus zuinigheidsregel O4 (`:22`). De RSS-feed wordt als bytes opgeslagen en daarna gedecodeerd met `errors='replace'`, zodat een kapot teken de run niet stopt. Het filter is tweetalig en ongewijzigd: `werkt niet|niet meer|fout|crash|bug|error|probleem|kapot|broken|fails|issue|doesn't work`. Berichten van de maintainer worden overgeslagen, nu op één plek met beide accountnamen. Een melding wordt in het Engels samengevat. Screenshots komen niet door de RSS (`backlog/archive/tasks/task-240*.md:32-45`). Een antwoordpad naar Tweakers noemt het command niet: BlueFlame post op Discord en GitHub kent `gh`, maar een mechanisme om op het forum te schrijven is niet gevonden in de repo.

#### 6.4.5 Van melding naar capture-analyse

De captureketen kreeg sinds 2026-11-29 drie aanvullingen: een lange run past nu in één `.tar.xz`, de tool leest het crashlog alleen nog als daar aanleiding voor is, en op borden met PSRAM bestaat naast de capture een tweede route, telemetrie op afstand.

```mermaid
sequenceDiagram
  autonumber
  participant U as User or tester
  participant BF as BlueFlame Bot
  participant C as Capture tool otgw_capture.py
  participant AC as analyze-capture skill
  participant R as Robert
  participant B as Backlog task
  U->>BF: bug report without logs
  BF->>U: ask for a capture, firmware version and gateway start time
  U->>C: run the launcher, choose until Q, 24 hours or 3 days
  C->>C: record telnet, frames and only this gateway's MQTT topics
  C->>C: keep the machine awake, report silent streams, never send q
  C->>C: pack one upload under 24 MB, zip, else tar.xz, else two parts
  C-->>U: summary.txt with STREAM INTEGRITY and crashlog.log inside
  U->>BF: upload in #beta-testing, #alpha-testing or on a GitHub issue
  BF->>AC: download into its own new, empty folder
  AC->>AC: capture_summary.py reads zip, 7z or tar.xz and counts the facts
  AC->>AC: heat request is the master's CH enable, pump overrun apart
  AC->>AC: capture_plot.py makes two charts, both are opened and checked
  AC->>R: Dutch report in the session
  R-->>BF: post to Discord only on his request
  AC->>B: key numbers as a task note
```

| Wat | Stand 2026-12-21 | Bron |
|---|---|---|
| MQTT in de capture (2026-11-15) | Standaard alleen wat deze gateway publiceert; `#` alleen met `--mqtt-all-topics` | `scripts/otgw_capture.py:4272-4277` |
| **Uploadlimiet** (2026-11-15) | `UPLOAD_LIMIT_BYTES = 24 * 1000 * 1000`, "a little under 25 MB": wat één Discord-bijlage mag zijn. Eerst een zip; is die te groot, dan `-upload.tar.xz`; is ook die te groot, dan een tweede deel `-upload-part2.tar.xz`. `summary.txt` en `crashlog.log` zitten er altijd in. **Lange run (TASK-3166, nieuw 2026-12-07)**: past de zip niet, dan gaan de uur-zips uitgepakt als `hours/<uur>/` in één `.tar.xz` (een echte run van 24 uur: ongeveer 13 MB in plaats van twee delen van 24 MB); dat inpakken duurt 2 tot 3 minuten, op een trage pc tot 10. `--zip` houdt het oude gedrag | `scripts/otgw_capture.py:3597-3599`; `scripts/README.md:183-200` |
| Compressie in de praktijk | Een echte capture van 24 uur (229 MB transcript): 19,5 MB als zip, 10,1 MB als xz | `scripts/README.md:189-191` |
| Bewaking van de opname zelf | Blok STREAM INTEGRITY per stream; melding als een stream 10 minuten niets schrijft en één herverbinding per stilte; de machine wordt wakker gehouden; slaap wordt een gap; de tool stuurt alleen `D`, nooit `q` | `scripts/otgw_capture.py:540-542`, `:4199-4201`, `:1568-1571`, `:2808-2811`, `:2860-2863`, `:1380-1383` |
| Schrijfrobuustheid (2026-11-25) | Kan de runmap niet geschreven worden (een verdwenen NAS-share), dan wachten de regels in een geheugenbuffer van hoogstens 8 MiB; een bestandsoperatie die langer dan 10 s duurt geldt als hangende share; bij de stop gaat de rest naar een lokale fallbackmap. Een browsercapture koppelt na een CDP-websocketfout opnieuw aan (2026-11-27) | `scripts/otgw_capture.py:149-151`, `:381-391`, `:501-513`, `:1992-1998` |
| Opnameduur | De interactieve run vraagt: tot Q, 24 uur of 3 dagen. Na een dubbelklik wachten `capture-mqtt-debug.bat` en `flash_otgw.bat` aan het eind op een toets, zodat de laatste melding leesbaar blijft (TASK-2965) | `scripts/README.md:122-127` |
| Crashlog (nieuw op `dev` 2026-11-29, TASK-3169) | De tool leest het crashlog en `reboot_log.txt` alleen bij de start, als `bootcount` verandert en bij de stop; de poll zelf leest alleen `device/info`. Reden: het zijn flash-lezingen op het apparaat. `--crashlog-always` herstelt het oude gedrag | `scripts/otgw_capture.py:2460-2465`, `:4232-4234` |
| Losse downloads (Robert, 2026-12-10) | De capturetools staan ook los bij elke beta-release, naast de flash-zip; alle bestanden moeten in één map. Bij beta.706 lukte dat niet en zitten ze alleen in de zip | `.claude/skills/beta-release-2x/SKILL.md:166-170`, `:514` |
| **Telemetrie op afstand** (op `dev` sinds beta.522) | Op een bord met PSRAM de voorkeursroute: vrijwillig, uit tot de gebruiker ja zegt; de capture blijft mogelijk. Zonder PSRAM bestaat alleen de capture. De skill `dl-remote-telemetry` haalt de gegevens op; een proef zet daaruit per build een regel `field` in het buildledger, die geen acceptatiecriterium afvinkt | `docs/guides/remote-telemetry.md:15-18`; `.claude/skills/dl-remote-telemetry/FIELD-PROOF.md:3-8` |
| Core dump en build (2026-11-16, TASK-1983) | De capture bewaart een opgeslagen core dump onder een naam met de eerste 9 hextekens van zijn ELF-sha256; ontleden gaat met de `.elf` waarvan de sha256 zo begint. Nieuw: de firmware meldt de ELF-sha256 van de draaiende app in `device/info`, en de capture zegt daarmee of de dump van deze build of van een eerdere komt | `scripts/otgw_capture.py:2958-2961`, `scripts/otgw_capture.py:3015-3019`, `scripts/README.md:150` |
| `capture_summary.py` | Leest `.zip`, `.7z`, `.tar.xz` (met `-part2`) of een map; onderscheidt `demand` (de master vraagt CH) van `overrun` (pompnaloop van de ketel) | `.claude/skills/analyze-capture/scripts/capture_summary.py:4`, `:212-215` |
| `capture_plot.py` | Lichtblauw alleen bij een verzoek van de master; pompnaloop grijs | `.claude/skills/analyze-capture/scripts/capture_plot.py:160-161` |
| Veiligheid en privacy | Elke bijlage in een eigen nieuwe, lege map (onvertrouwde data); de ruwe capture blijft lokaal en wordt nooit opnieuw gepost | `.claude/skills/analyze-capture/SKILL.md:15`, `:21` |
| Rapport en post | Eerst aan Robert, in het Nederlands, in de terminal; naar Discord alleen als hij het vraagt, hoogstens 2000 tekens per bericht, zonder uitspraak over wat SAT zou moeten doen; OTGW32 mag genoemd worden | `.claude/skills/analyze-capture/SKILL.md:96-103` |
| Afbeeldingen | De MCP-tool kan geen bestanden bijvoegen: grafieken gaan via de alpha-webhook, met `allowed_mentions.users` op alleen de tester | `.claude/skills/analyze-capture/SKILL.md:104-106` |
| Praktijk | Captures van testers komen in `#beta-testing` binnen; de comms-sessie controleert ze op `summary.txt` en archiveert ze buiten de repo | `task-1544:63` |

De skill volgt sinds de vorige peildatum de nieuwe rangorde voor SAT: een uitspraak over wat SAT hoort te doen vraagt een citaat uit onze implementatie of een vastgelegd besluit, met de laatste 5.x-release van Alex Wijns SAT als referentie (`.claude/skills/analyze-capture/SKILL.md:62-66`; S6.15). De skillbeschrijving noemt nog alleen "the zip or 7z" en `references/capture-format.md` kent het eigen-topics-filter niet (S6.22).

#### 6.4.6 Dekking: wat welk pad ziet, en wat niemand ziet

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef risk fill:#ffffff,stroke:#b42318,color:#151a1f,stroke-dasharray:4 3
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  P0["Phase 0 sweep<br/>before every task, replies"]:::agent
  P1["Phase 1 to 4<br/>backlog commands"]:::agent
  S0B["Step 0b GitHub sweep<br/>before every task, replies"]:::agent
  CHK["/check_otgw_issues<br/>by hand, coordinator, skips Robert<br/>stamps in git 37 days old"]:::store
  WAT["BlueFlame with discord-watch.py<br/>while a Monitor is armed"]:::bot
  REL["Release Phase 6<br/>pushes notices, reads nothing new"]:::ship
  AT["#alpha-testing"]:::ext
  DS["#dev-sat-mqtt"]:::ext
  GH["GitHub issues and PRs"]:::ext
  BT["#beta-testing"]:::ext
  SUP["#english-support<br/>#nederlandse-ondersteuning<br/>#devs-esp-firmware"]:::ext
  TW["Tweakers"]:::ext
  DMR["DM channels"]:::ext
  GAP["Not fixed in any rule<br/>which channels the local watch config holds<br/>who re-arms the Monitor<br/>Tweakers items older than 3 days"]:::risk
  CA["Claude Action<br/>@claude and auto PR review<br/>not BlueFlame"]:::ext
  P0 --> AT & DS
  P1 --> DS
  S0B --> GH
  CA --> GH
  REL ==> DS & BT & SUP & GH
  CHK -.-> AT & GH & BT & SUP & TW
  WAT --> BT & SUP & DS & DMR
  WAT --- GAP
  TW --- GAP
```

Het gat van de vorige versie (vragen van Robert en besluiten van Sergeant D in `#beta-testing`, onbeantwoorde gebruikers in de supportkanalen) is op papier grotendeels gedicht: BlueFlame bewaakt die kanalen en de watcher markeert berichten van Robert en Sergeant D apart (`scripts/discord-watch.py:57`). Wat overblijft is dat de kanalenlijst in een lokaal configbestand staat dat vanuit de repo niet te zien is, en dat niemand vastlegt wie de Monitor na 30 minuten opnieuw start (`docs/guides/discord-mcp-server.md:53-54`).

De twee GitHub-paden zijn door de herschrijving **naar elkaar toe gegroeid**; `/check_otgw_issues` verwijst nu zelf naar stap 0b (`.claude/commands/check_otgw_issues.md:30`). Verschillen blijven er in de uitvoering:

| Aspect | `/check_otgw_issues` | Stap 0b | Bron |
|---|---|---|---|
| Lijstcall | met `body`, en classificeert daaruit | zonder `body`, maar classificeert "from the body" | `.claude/commands/check_otgw_issues.md:21`, `:30`; `.claude/skills/implement-next-task/SKILL.md:58-59`, `:80-81` |
| Ontdubbelen | `grep` op de volledige issue- of PR-URL in `backlog/` | dezelfde `grep`; bij geen treffer ook met de hand op `#N` | `.claude/commands/check_otgw_issues.md:24`; `.claude/skills/implement-next-task/SKILL.md:64-71` |
| Wie maakt de taak, met welke labels | `otgw-architect`; `github` voor GitHub-items, `1.x` met de 1.x-mijlpaal voor ESP8266, `2.0.0` voor `dev`; bug prioriteit high, feature of vraag `needs-maintainer-ok` | de cyclussessie zelf; `GitHub #N: ...`, `github` (PR: `github,pr`), bug of PR prioriteit high, feature of vraag `needs-maintainer-ok` | `.claude/commands/check_otgw_issues.md:36`, `:45`; `.claude/skills/implement-next-task/SKILL.md:72-88` |
| Wachtmarkering | `needs-maintainer-ok` | `needs-maintainer-ok` | `.claude/commands/check_otgw_issues.md:36`; `docs/guides/backlog-cli.md:141-143` |
| Reactie naar buiten | tekst van de coördinator, gepost door BlueFlame na "GO" | de cyclussessie schrijft zelf op het issue en plaatst de PR-review | `.claude/commands/check_otgw_issues.md:10`, `:47`; `.claude/skills/implement-next-task/SKILL.md:87-95` |

### 6.5 Of en hoe hij reageert: de beslisboom

```mermaid
flowchart TD
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  M["new message"]:::bot --> K{"channel"}:::gate
  K -->|"Tweakers"| TRI["triage, task via otgw-architect<br/>never a post on Tweakers"]:::agent
  K -->|"support or #beta-testing"| SUP["triage by the coordinator<br/>or relayed by BlueFlame"]:::agent
  SUP --> CLR{"meaning clear,<br/>line 1.x or 2.x known?"}:::gate
  CLR -->|"no"| ASK["quote the words and ask<br/>BlueFlame flags the ambiguity"]:::agent
  CLR -->|"feature or question for Robert"| DMQ["needs-maintainer-ok<br/>one DM with options"]:::human
  CLR -->|"yes"| GOX{"coordinator GO<br/>on the exact wording"}:::gate
  ASK --> GOX
  GOX --> LNG{"#nederlandse-ondersteuning?"}:::gate
  LNG -->|"yes"| NLD["reply in Dutch"]:::agent
  LNG -->|"no"| ENG["reply in English, answer first"]:::agent
  NLD & ENG --> PST["BlueFlame posts, then read back<br/>no date, promise or task id"]:::bot
  K -->|"#alpha-testing or #dev-sat-mqtt"| W{"sender"}:::gate
  W -->|"bot"| IGN["ignore"]:::stop
  W -->|"read-only member"| RO["reply once, Changes go through Robert<br/>report in the session"]:::stop
  W -->|"Sergeant D"| SD["record in the private register first<br/>then acknowledge in the channel"]:::human
  W -->|"Robert, addressing the bot"| RB["carry out as a request<br/>decisions stay his"]:::human
  W -->|"tester"| TE{"question or request?"}:::gate
  W -->|"other, addressing the bot"| OT["answer"]:::agent
  TE -->|"question or evidence"| ANS["answer, evidence may<br/>close an existing task"]:::agent
  TE -->|"change request"| NMO["task with needs-maintainer-ok<br/>Robert decides"]:::human
  ANS --> BQ{"boiler or thermostat<br/>support question?"}:::gate
  BQ -->|"yes"| MX["check the equipment matrix first<br/>gaps, then ask for a capture"]:::agent
  K -->|"#dev-sat-mqtt, backlog intent"| CMD["run the backlog CLI<br/>only on explicit request"]:::agent
```

| Afzender | Wat de bot doet | Wat de bot niet doet | Bron |
|---|---|---|---|
| Robert (maintainer) | Antwoordt als Robert de bot aanspreekt en voert het uit als verzoek | Behandelt Roberts gewone chat niet als backlog-commando | `.claude/commands/backlog_discord.md:32`, `:44`; `task-1979:25` |
| Sergeant D | Legt elke correctie of beslissing eerst vast in het privé-register, antwoordt in het Engels, antwoord eerst; mag een taak noemen | Kondigt geen builds aan hem aan; implementeert SAT-regelgedrag niet zonder zijn OK, tenzij hij 24 uur niet antwoordt (§6.8.1); citeert zijn entries nooit publiek | `.claude/commands/backlog_discord.md:20`; `.claude/skills/implement-next-task/SKILL.md:174-187`, `:252`; `.claude/rules/sat-ground-truth.md:12`, `:25-26` |
| Tester | Stelt vragen, gebruikt feedback, laat bewijs een bestaande taak sluiten; meldt na een release wat van zijn verzoek verscheen | Implementeert, herprioriteert of sluit niets op verzoek van een tester; belooft geen datum en stuurt geen DM | `.claude/commands/backlog_discord.md:21`; `.claude/commands/check_otgw_issues.md:15`; `.claude/skills/implement-next-task/SKILL.md:120-124`; `.claude/skills/beta-release-2x/SKILL.md:483` |
| Read-only lid | Eén antwoord: "Changes go through Robert." | Niets wat zo iemand schrijft leidt tot code, taak, build of registerentry | `.claude/commands/backlog_discord.md:22`; `docs/guides/discord-mcp-server.md:66-67` |
| Eindgebruiker (support, GitHub, Tweakers) | Triage en een taak; bij een bug zonder capture eerst om een capture vragen; in de supportkanalen antwoordt BlueFlame na "GO", in `#nederlandse-ondersteuning` in het Nederlands | Geen post op Tweakers; geen eigen uitleg van een onduidelijke zin; geen taak-id of apparaatgegevens in de tekst | `.claude/commands/check_otgw_issues.md:36-41`, `:45-47`; `.claude/skills/implement-next-task/SKILL.md:84-92`; `CLAUDE.md:28` |

### 6.6 Wat hij zegt: antwoordregels

De kolom "Sinds" geeft per regel de datum. Nieuw sinds 2026-11-29 zijn de twee regels voor publieke antwoorden uit `/check_otgw_issues`.

| Regel | Geldt voor | Sinds | Bron |
|---|---|---|---|
| Engels, het antwoord eerst, de echte `<@ID>`-mention, nooit een kale naam | alle antwoorden aan personen op Discord | ongewijzigd | `CLAUDE.md:28`; `.claude/commands/backlog_discord.md:23` |
| **Publiek antwoord**: de coördinator toetst de tekst aan feiten die in de sessie geopend zijn en geeft "GO" op de exacte woorden; geen datum, belofte, taak-id, tijdstip van een fix of apparaatgegevens; teruglezen en het bericht-ID vastleggen | antwoorden aan testers en melders uit de sweep | 2026-12-16 | `.claude/commands/check_otgw_issues.md:47` |
| **Onduidelijke zin**: de woorden citeren en vragen wat bedoeld is, nooit een lezing kiezen | idem | 2026-12-16 | `.claude/commands/check_otgw_issues.md:40` |
| **In `#nederlandse-ondersteuning` altijd Nederlands** | antwoorden en posts in dat kanaal | 2026-11-21 | `CLAUDE.md:28` |
| **OTGW32 mag bij naam**: een van de twee ondersteunde hardwareconfiguraties voor firmware 2.0. Nooit een verkoopdatum, prijs of winkel noemen die Robert niet gaf | alles wat publiek is | 2026-11-22 en 2026-11-27 (vervangt "nooit noemen") | `CLAUDE.md:28` |
| **Stille hardwarelancering**: geen Discord-aankondiging van de hardwarelancering tot Robert dat zegt; benoemen mag in docs en op GitHub | Discord-posts, releaseteksten, capture-analyses, issuecommentaar | 2026-11-27 | `.claude/rules/discord.md:5`; `docs/guides/discord-mcp-server.md:70`; `.claude/skills/beta-release-2x/SKILL.md:40-43`; `.claude/skills/analyze-capture/SKILL.md:101-102` |
| **Statusberichten**: wie "committed", "pushed" of "build started" meldt, citeert de uitvoer van `git rev-parse --short HEAD` (of de eerste regel van het buildlog), genomen na het commando en in dezelfde aanroep. Nooit rapporteren vanuit het plan | elk statusbericht, ook op Discord | 2026-11-26 | `CLAUDE.md:29` |
| **Tijden, datums en getallen van Robert of Sergeant D**: letterlijk geciteerd, met het bericht- of DM-ID. De tijd komt uit een REST-terugleescontrole of uit `date` op het moment van het antwoord, nooit uit het geheugen. Een schatting heet `estimate, <who>` en staat nooit in een Status-regel. Een interactief antwoord krijgt `interactive, HH:MM` naast zijn woorden | skills, ADR's, registerentries, publieke posts | 2026-11-26 | `.claude/rules/discord.md:33-39` |
| **Registerentries alleen op nummer**: publieke bestanden, commits, ADR's en Discord-posts verwijzen naar een entry met het nummer en citeren hem nooit | elke SAT-uitspraak buiten de privé-repo | 2026-11-21 | `.claude/rules/sat-ground-truth.md:12` |
| Elke SAT-uitspraak is feitelijk en draagt een `file:line`-citaat (onze firmware, of Alex Wijns code op een genoemde commit) dat in de sessie geopend is; gaten heten "not found in the code" | antwoorden, plannen, posts | 2026-11-21 (herschreven) | `.claude/rules/sat-ground-truth.md:18-19` |
| Ketel- of thermostaatvraag: eerst de OpenTherm-equipment-matrix (`otgw.tclcode.com/matrix.cgi`), geciteerd als "the equipment matrix shows ..." met de modelnaam zoals vermeld; ontbreekt het model of zijn er gaten, dan om een capture vragen; een capture van het eigen systeem gaat vóór de matrix, een conflict wordt gemeld | Discord, GitHub, Tweakers, taaknotities, capture-analyses | 2026-11-11, ongewijzigd | `.claude/rules/discord.md:24-31` |
| Zeggen wat nog niet geverifieerd is; Sergeant D niet taggen bij build-aankondigingen | verslagen in `#alpha-testing` | ongewijzigd | `.claude/skills/implement-next-task/SKILL.md:250-253` |
| Onder 2000 tekens per bericht, genummerd opsplitsen, **alle** wijzigingen sinds de vorige post in dat kanaal; na het versturen teruglezen | release-aankondigingen | 2026-11-15 | `.claude/skills/beta-release-2x/SKILL.md:456-482`; `.claude/skills/release-2x/SKILL.md:219-226` |
| Geen pings vanuit de zip-post, ASCII-veilige payload | webhook-post | ongewijzigd | `scripts/discord-post-build.sh:94-98` |

De tijdenregel heeft één gedeeltelijke technische handhaving: de `commit-msg`-hook weigert een `docs(adr)`- of `docs(skill)`-onderwerp dat Robert of "Accepted" noemt en een tijd draagt die later is dan de auteursdatum van de commit (`.githooks/commit-msg:105-120`; `scripts/check_commit_subject_time.py:2-8`). In ADR's is de regel zichtbaar als werkwijze: het letterlijke antwoord, de tijd en de vermelding wie het via de Discord-API teruglas, of anders de markering dat een citaat is doorgegeven en niet zelf gezien (`ADR-298:78-82`; `ADR-307:66-70`).

### 6.7 Uitgaande stromen

#### 6.7.1 Taak, plan, verslag en zip in #alpha-testing

```mermaid
sequenceDiagram
  autonumber
  participant C as Coordinator, BlueFlame Bot
  participant Dv as Developer main session, BlueFlame Bot
  participant BT as Bench-tester
  participant G as origin/dev
  participant W as discord-post-build.sh
  participant A as #alpha-testing
  Dv->>A: skill step 1, which task, in one or two sentences
  Dv->>A: skill step 4, what changes and how it is proven, a notice, no approval wait
  Dv->>Dv: red on old code, green on fix, evaluate, bump, commit
  Dv->>Dv: assert-head.sh, then build esp32-combo
  Dv->>BT: bench request with githash, artifact path, behaviour to check, ledger file
  Dv-->>C: copy of the bench request, and ask for the push slot
  BT->>BT: OTA flash, check githash, run tests, tick bench ACs
  BT-->>Dv: OK or FAIL, coordinator informed
  alt OK
    Dv->>G: push
    Dv->>W: bash scripts/discord-post-build.sh -m "TASK-NNN ..."
    W->>W: refuses on githash not HEAD, dirty src, tag already published or not newer, zip over 10 MB
    W->>A: zip as BlueFlame Build Bot
    Dv->>C: tag, commit, tasks and evidence, status quotes git rev-parse
    C->>A: skill step 8, plain-language report, old versus new, what is not verified
    C->>C: update ledger, compare with git log
  else FAIL
    C-->>Dv: publish nothing, fix and build again
  end
```

Bronnen: `.claude/skills/implement-next-task/SKILL.md:129-132`, `:162-165`, `:248-288`; `.claude/rules/discord.md:18-22`; `scripts/discord-post-build.sh:13-15`, `:48-90`; `CLAUDE.md:23`, `:29`. Het benchverzoek gaat sinds 2026-12-16 rechtstreeks naar de bench-tester met een kopie aan de coördinator, terwijl het kernblok nog "through the coordinator" zegt (`docs/guides/agent-build-and-bench.md:122`; `CLAUDE.md:23`, `:64`; S7.25). Elke push, ook docs-only, vraagt eerst een slot aan de coördinator (`docs/guides/agent-build-and-bench.md:122`). `scripts/assert-head.sh` bevestigt vóór de build dat de aangekondigde hash HEAD is (`scripts/assert-head.sh:1-10`), en de melding aan de coördinator citeert de `git rev-parse`-uitvoer (`CLAUDE.md:29`). Het postscript schrijft sinds 2026-11-29 na een geslaagde post ook een regel `publish` in het buildledger; de weigeringen zijn ongewijzigd (`scripts/discord-post-build.sh:146-150`). Het draait onder Git Bash; een kale `bash` vanuit PowerShell kan WSL zijn, waar `LOCALAPPDATA` ontbreekt (`.claude/skills/implement-next-task/SKILL.md:281-283`). Is er geen uitvoerbare taak, dan post de cyclus niets (`:133-134`).

#### 6.7.2 Release-aankondigingen en wat erna komt

```mermaid
flowchart TD
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  DR["BlueFlame keeps notes draft and post draft<br/>current after every push"]:::bot
  B["/beta-release-2x, coordinator<br/>standing permission 2026-11-14<br/>trains at 08:00, 13:00, 18:00<br/>07:00 to 22:00, at most one per 3 hours"]:::agent
  PUB["compose at T-75, 60 min soak, publish at T<br/>beta_publish.py pushes Pages, posts nothing"]:::agent
  K{"beta.N already posted<br/>as alpha zip?"}:::gate
  NOTE["#alpha-testing note<br/>beta.N is now the public beta"]:::ship
  ZIP["post the zip<br/>with the post script"]:::ship
  ANN["#beta-testing announcement, no preview<br/>all changes since the previous post<br/>two betas within 3 h may share one post"]:::ship
  RST["MCP down, REST API fallback<br/>read the message back"]:::store
  S["/release-2x<br/>hard stop, explicit yes by DM"]:::human
  CP3{"CHECKPOINT 3<br/>show the posts"}:::human
  NLP["#nederlandse-ondersteuning, Dutch<br/>#english-support, English<br/>#beta-testing, short note"]:::ship
  REQ["BlueFlame, one notice per requester<br/>in the place where they asked"]:::bot
  SAT["BlueFlame, SAT change post to Sergeant D<br/>in #dev-sat-mqtt, his entry numbers"]:::bot
  DR --> B --> PUB --> K
  K -->|"yes"| NOTE --> ANN
  K -->|"no"| ZIP --> ANN
  ANN -.-> RST
  S --> CP3 --> NLP
  ANN --> REQ
  NLP --> REQ
  REQ --> SAT
```

| Stap | Regel op 2026-12-21 | Bron |
|---|---|---|
| Publicatievenster (2026-11-27) en release train (nieuw 2026-12-16) | Hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00, alleen met een kandidaat die zijn soak van 60 minuten heeft doorstaan. Vervangt de uurslots van 2026-11-25 (07:00 tot 23:00, hoogstens één per uur), die zelf de vierslotsregel en de 12-uursregel van 08:00 en 20:00 van 2026-11-02 hadden afgelost. De coördinator start de skill zelf, onder Roberts staande toestemming; een stabiele release blijft een harde stop. Binnen dat venster vertrekt de beta met een trein op 08:00, 13:00 of 18:00; een urgente trein daarbuiten roept Robert uit, of de coördinator bij een defect dat gebruikers raakt | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:50-53`, `:54-59`, `:107-110`; `docs/process/directive-changelog.md:42` |
| Concepten | De notities en de Discord-post worden na elke push actueel gehouden door één eigenaar, de comms-sessie. Na de push van de releasecommit op T-75 hoort zij de commit-ID, "so the comms session knows where the release ends" | `.claude/skills/beta-release-2x/SKILL.md:117-118`, `:141-143` |
| `scripts/beta_publish.py` (2026-11-25) | Publiceert de GitHub-prerelease, werkt sinds 2026-12-10 standaard ook de Pages-manifesten bij (hoofdstuk 7) en post zelf niets op Discord. Aankondigen mag pas als de Pages-controle PASS gaf. Het eindrapport zegt de coördinator en BlueFlame of een korte notitie volstaat (de sleutel staat al in `published-tags.txt`) of dat de zip nog gepost moet worden. Een echte run vraagt twee geslaagde dry runs op twee verschillende beta's | `.claude/skills/beta-release-2x/SKILL.md:411-413`; `scripts/beta_publish.py:18-30`, `:1072-1099` |
| `#beta-testing`-post | Zonder vooraf tonen; één post per release; twee beta's binnen 3 uur mogen één bericht delen, nieuwste releaselink eerst; de volledige lijst sinds de vorige post; daarna teruglezen en de bericht-ID's in de trackingtaak | `.claude/skills/beta-release-2x/SKILL.md:449-482` |
| **Aanvragers informeren** (staande order, 2026-11-27) | Eigenaar: de comms-sessie (BlueFlame). Elke verschenen TASK wordt teruggebracht op zijn bron (taaklinks, Discord-bericht, GitHub-issue of PR, people-bestand). Eén kort bericht per persoon per release, op de plek waar hij het vroeg, met `<@ID>`: wat veranderde, wat wel en niet geverifieerd is, de releaselink. Alleen wat echt verscheen; geen melding twee keer. Ledger: `OTGW-field-data/_comms/contributor_notices_<tag>.md`, buiten de repo | `.claude/skills/beta-release-2x/SKILL.md:483`; `.claude/skills/release-2x/SKILL.md:229` |
| **Sergeant D vertellen wat er in SAT veranderde** (staande order, 2026-11-27) | Eigenaar: BlueFlame. Eén post per beta in `#dev-sat-mqtt`, met zijn `<@ID>`, Engels, antwoord eerst, geen build-aankondiging. Inhoud: de nummers van zíjn entries die in deze beta zijn doorgevoerd; wat de firmware nu doet, ervoor en erna, in gewone woorden; wat getest is en wat niet (hosttests, simulatorbench, een echte ketel of niet); en welke beta het draagt. Bronnen: de Final Summaries van de taken, het blok "SAT changes in this beta" en de entries. Wat niet in de build zit, wordt niet aangekondigd | `.claude/skills/beta-release-2x/SKILL.md:484`; `.claude/skills/release-2x/SKILL.md:230` |
| Blok "SAT changes in this beta" | Eén regel per SAT-wijziging met het entrynummer dat haar besliste. De nummers blijven buiten de publieke tekst (trackingtaak of HTML-commentaar), zodat de post aan Sergeant D een kopie is. "(reported by <handle>)" alleen waar die persoon al genoemd wordt | `.claude/skills/beta-release-2x/SKILL.md:191-192` |
| Stabiele release | Nederlandse post in `#nederlandse-ondersteuning`, Engelse in `#english-support`, korte noot met dank in `#beta-testing`; tonen en na goedkeuring versturen (CHECKPOINT 3); daarna dezelfde twee BlueFlame-stappen. Bij elke stabiele release wordt ook `CONTRIBUTORS.md` bijgewerkt met bijdragers uit GitHub en Discord (Robert, 2026-11-20) | `.claude/skills/release-2x/SKILL.md:215-230`, `:107`; `.claude/skills/update-docs-2x/SKILL.md:186-197` |

Tussen de vorige peildatum en deze kwamen er 16 publieke beta-tags bij (beta.504 tot en met beta.706) en liep de prerelease van beta.503 naar beta.706 (`src/OTGW-firmware/version.h:10`; `git for-each-ref refs/tags`). Het open punt van de vorige versie is gesloten zonder bericht: ADR-308 is Accepted en Robert besloot op 2026-12-02 dat Sergeant D geen apart bericht krijgt over de twee entries die eerder verschijnen dan gepland (`docs/adr/ADR-308-sat-heating-curve-self-tune-counts-a-very-low-power-hour-when-the-room-is-more-than-0-1-c-below-target-amends-adr-205.md:4`, `:142`). Een voorbeeld van de stap uit de praktijk: bij beta.694 post de coördinator de notitie in `#alpha-testing` en BlueFlame de aankondiging in vijf delen in `#beta-testing` (`backlog/tasks/task-3637 - Public-beta-2.0.0-beta.694.md:32`).

#### 6.7.3 Een beslissing aan Robert voorleggen

DM is het standaardkanaal. Sinds 2026-11-26 bestaat er één uitzondering: vraagt Robert in de coördinatorsessie zelf om interactief bevraagd te worden, dan geldt dat alleen voor die batch, en verandert de standaard niet (`CLAUDE.md:19`).

```mermaid
sequenceDiagram
  autonumber
  participant X as Any session or agent
  participant C as Coordinator, BlueFlame Bot
  participant R as Robert
  participant AR as otgw-architect, read-back
  participant T as Task notes or ADR
  X->>C: open decision, one question, options, consequences, weighed advice
  C->>R: DM, numbered question, in practice in Dutch
  Note over X: keeps working on what is not blocked
  R-->>C: DM answer
  C->>X: relay the answer
  AR->>R: read the DM back through the Discord API
  AR->>T: verbatim answer, message id, time from the read-back
  Note over AR,T: a quote that was only relayed is marked as relayed, not seen
  alt hard stop, release, PIC flash, push to main, force-push, merging someone else's PR
    Note over C,R: only an explicit yes on a DM that names the action and its target<br/>a general go on does not count
  end
  opt Robert asks in the coordinator session to be asked interactively
    C->>R: interactive questions, this batch only
    C->>T: each answer stamped with date, recorded as interactive, HH.MM
  end
  opt no DM channel available
    X->>X: write the question asynchronously in the session, never interactively
  end
```

Bronnen: `CLAUDE.md:18-19`, `:44`; `.claude/rules/discord.md:33-39`; `backlog/tasks/task-1829 - Agent-rule-questions-to-Robert-only-by-Discord-DM-never-as-an-interactive-CLI-question-asynchronous-in-the-session-when-DM-is-unavailable.md:23`, `:38`; `ADR-298:78-82`; `ADR-300:120-122`; `ADR-307:66-70`. In het diagram staat "HH.MM" voor de notatie `interactive, HH:MM` uit de regel. De DM-vragen zijn in de praktijk genummerd en Nederlandstalig ("Vraag 7", `ADR-298:78-80`); een taalregel voor DM's is niet gevonden in de repo. ADR's noemen een genummerde DM-vraag van de coördinator een "BlueFlame Bot DM" (`docs/adr/ADR-295-emergency-heap-recovery-drops-the-ws-clients-by-aborting-their-tcp-connections-instead-of-a-websocket-close-partly-supersedes-adr-107-action-1.md:123`). De bredere delegatie van 2026-11-15 aan de coördinator ("Ask me only if you really can't do it yourself") staat nog steeds alleen in taaknotities (`backlog/tasks/task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md:58`); hoofdstuk 4 werkt dat uit.

### 6.8 De SAT-dialoog met Sergeant D

SAT is door Sergeant D op papier ontworpen en door Alex Wijn als eerste geprogrammeerd (`.claude/rules/sat-ground-truth.md:8`). Sinds 2026-11-21 is de rangorde omgedraaid: de vastgelegde besluiten van Sergeant D en Robert staan op één, **onze eigen implementatie op twee** (bij een conflict wint het besluit en is de code een bug), de OpenTherm-specificatie en velddata op drie, en Alex Wijns SAT is alleen nog referentie, sinds 2026-11-28 op de laatste 5.x-release (`.claude/rules/sat-ground-truth.md:10-15`). `docs/sat/thermo-nova-spec.md` is sinds ADR-329 (2026-12-07) historisch. Sergeant D blijft de ontwerper en beslist over SAT-gedrag (`CLAUDE.md:18`), maar een vraag die 24 uur op hem wacht, wordt sinds 2026-12-17 zonder hem beslist (`.claude/rules/sat-ground-truth.md:25`). BlueFlame is zijn gesprekspartner: de comms-sessie stelt de vragen, schrijft de entries en vertelt hem na elke release wat er veranderde (`task-3039:100`; `task-2993:53`; `.claude/skills/beta-release-2x/SKILL.md:484`).

**Register en wachtrij zijn privé** (sinds 2026-11-21). Ze staan in de privé-repo `OTGW-sat-decisions`, gemount als submodule `docs/sat/decisions/` (`.gitmodules:10-13`; `.claude/rules/sat-ground-truth.md:12`). In deze checkout is de submodule niet uitgecheckt. Een commit die de pointer verplaatst, moet dat sinds 2026-12-17 in het onderwerp zeggen, en alleen de coördinator zet de vrijgave voor een gitlink (`.githooks/commit-msg:39-57`; `.githooks/pre-commit:15-30`). Publiek zichtbaar is alleen de gitlink-bump op `dev`, met in het commitbericht meestal een entrynummer en een vraag-ID (bijvoorbeeld commit `6dae0a482`). Dit document citeert daarom geen entry; nummers staan er alleen als een publiek bestand of een publieke commit ze noemt.

#### 6.8.1 Het vraagprotocol zoals het nu geldt

| Regel | Inhoud | Sinds | Handhaving | Bron |
|---|---|---|---|---|
| Stap voor stap, op feiten | Eén vraag per Discord-bericht, in eenvoudig Engels, met de mogelijke antwoorden A/B/C (elk met gevolg en citaat) en ons advies; wachten op zijn antwoord vóór de volgende vraag | 2026-10-24, "on facts" 2026-11-21 | conventie | `.claude/rules/sat-ground-truth.md:25` |
| Tempo volgt zijn aanwezigheid | Is hij actief, dan gaat de volgende vraag meteen. Elk uur kijken. Geen reactie in het eerste uur: stil wachten. Is hij terug, dan de eerste open vraag kort herhalen met een link | 2026-10-25 | conventie; sinds 2026-12-05 kan de watcher zijn berichten melden, een planner is niet gevonden | `.claude/rules/sat-ground-truth.md:25`; `scripts/discord-watch.py:57` |
| **24-uursregel** (nieuw 2026-12-17) | Wacht een vraag langer dan 24 uur op hem, dan beslist Robert, en anders ons eigen advies uit de vraag; nooit eerder. Het besluit krijgt een eigen entry met een id `SD-AUTO-<datum>-<nr>`, gekoppeld aan de vraag, met advies en `file:line`-basis. Sergeant D hoort de uitkomst en mag altijd corrigeren: zijn latere antwoord wint. Vervangt "an open question blocks the implementation, never a guess" | Robert, 2026-12-17 (entry 678) | conventie | `.claude/rules/sat-ground-truth.md:25`; `docs/process/directive-changelog.md:35`, `:41` |
| Eerst vastleggen | Elke correctie of beslissing wordt in dezelfde sessie een genummerde entry, vóór de wijziging; daarna de index verversen | 2026-10-23 | conventie; Phase 0 controleert op het bericht-ID | `.claude/rules/sat-ground-truth.md:23`; `.claude/commands/backlog_discord.md:33` |
| Eerst toetsen | Elk SAT-besluit wordt vooraf tegen het register gelegd; een conflict gaat met entrynummer en citaten naar Sergeant D | 2026-10-23 | conventie plus review | `.claude/rules/sat-ground-truth.md:24` |
| Verwijzing is geen waarheid | Verwijst hij naar thermo-nova of Alex Wijns SAT, dan is dat een reden om die code te bekijken: hij krijgt de feitelijke verschillen, voor- en nadelen en een advies | 2026-11-21 | conventie | `.claude/rules/sat-ground-truth.md:21` |
| Tweede lezer | Een geclaimd verschil met Alex Wijns code wordt pas gepubliceerd nadat een tweede lezer beide citaten heeft geopend | ongewijzigd | conventie | `.claude/rules/sat-ground-truth.md:27` |
| Plan wacht op zijn OK | Een taak die SAT-regelgedrag verandert, post het plan aan hem en wacht op zijn OK of op de 24-uursregel; het plan citeert nu onze implementatie en de besluiten, en noemt Alex Wijns SAT als referentie | 2026-10-20, herschreven 2026-11-21 | skillstap | `.claude/skills/implement-next-task/SKILL.md:174-187`; `.claude/rules/sat-ground-truth.md:26` |
| **Release-scope per vraag** | Elke vraag vraagt ook of de wijziging in 2.0.0 of 2.1.0 hoort, met ons advies, als één zin aan het eind van hetzelfde bericht | Robert, 2026-11-16 | conventie; staat in de wachtrij zelf | commit `1c6920b51`, `docs/sat/open-questions.md:9` (laatste publieke versie) |
| **"Aantal resterend"** | Elk vraagbericht opent met één regel die zegt hoeveel vragen er nog over zijn, deze meegeteld, per release | Robert, 2026-11-18 | conventie; staat in de wachtrij zelf | commit `1c6920b51`, `docs/sat/open-questions.md:21` |
| **Grootboekcontrole** | `sat_open_questions.py --check` weigert: een open vraag-ID in twee rijen; een rij met status `asked` zonder het Discord-bericht-ID van haar post; één post in twee open rijen, tenzij elke rij van een gecombineerde post de andere noemt; en, sinds TASK-3400, een vraag-ID in de kop van een registerentry vanaf nummer 612 zonder rij in de wachtrij. Het script waarschuwt als een Proposed ADR een vraag openhoudt die een entry al noemt. Een herhaalde vraag is een tweede link in dezelfde rij. Beantwoorde historie valt erbuiten | Robert, 2026-11-27 | script plus tests | `scripts/sat_open_questions.py:15-22`, `:53-96`, `:203-214`; `tests/test_open_questions_status.py:97-147` |
| **SAT-wijzigingsbericht** | Na elke beta en stable release één post in `#dev-sat-mqtt` met zijn entrynummers (§6.7.2) | Robert, 2026-11-27 | skillstap | `.claude/skills/beta-release-2x/SKILL.md:484`; `.claude/skills/release-2x/SKILL.md:230` |

De twee regels uit de wachtrij (release-scope en aantal resterend) zijn alleen in de laatste publieke versie van het bestand te lezen; of de privé-versie ze ongewijzigd draagt, is vanuit deze checkout niet te controleren. Het regelbestand `.claude/rules/sat-ground-truth.md` noemt ze niet.

#### 6.8.2 Eén vraag-antwoordcyclus

```mermaid
sequenceDiagram
  autonumber
  participant X as Session that finds the gap
  participant BF as BlueFlame, comms session
  participant P as Private repo, queue and register
  participant D as Sergeant D in #dev-sat-mqtt
  participant G as dev, gitlink of docs/sat/decisions
  participant B as backlog CLI
  X->>P: read the register, name the entries the question rests on
  X->>BF: gap, options A, B, C with file and line citations, advice
  BF->>P: new row, unique id, status queued
  BF->>P: run sat_open_questions.py --check and --update
  P-->>G: pointer bump, public message says only Q-id queued
  BF->>D: one message, plain English, opens with questions left
  Note over BF,D: options with consequence and citation, our advice<br/>last line asks 2.0.0 or 2.1.0
  BF->>P: status asked, with the message link of the post
  alt he is active
    D-->>BF: answer, correction or own proposal
  else no reaction within one hour
    Note over BF,D: wait quietly, check every hour<br/>when he is back, repeat the open question briefly with a link
    D-->>BF: answer
  else no answer after 24 hours
    Note over BF,P: Robert's answer, otherwise our advice in the question<br/>own entry with an SD-AUTO id, linked to the question
    BF->>D: tell him the outcome, he can always correct it
  end
  BF->>P: numbered entry first, his words, link, what it settles, open points
  BF->>P: refresh index and live queue, status answered
  P-->>G: pointer bump, public message names entry number and Q-id
  BF->>D: acknowledge in the channel, next queued question at once
  BF->>B: one task per decided answer, entry number in the title
  Note over D,B: after the beta that carries it<br/>BlueFlame posts what changed, with his entry numbers
```

Bronnen: `.claude/rules/sat-ground-truth.md:18-27`; `scripts/sat_open_questions.py:53-96`, `:189-222`; `.claude/commands/backlog_discord.md:32-33`; `.claude/skills/beta-release-2x/SKILL.md:484`. Het kanaal in het diagram is de praktijk: het regelbestand noemt geen kanaal en `/backlog_discord` zegt nog `#alpha-testing` (S6.13).

**Een cyclus in de praktijk (27 en 28 november 2026).** De tijden zijn de auteurstijden van de gitlink-bumps op `dev` (+01:00), niet de Discord-tijden; die staan in het privé-register.

| Tijd | Wat de publieke commit zegt | Commit |
|---|---|---|
| 27-11, 23:33:20 | Q-3143a queued | `6fe2791a2` |
| 27-11, 23:34:36 | Q-3143a asked; daarna geen bump tot 06:43:39 (entry 513, antwoord op een andere vraag, `e31ebea3a`) | `9ee51990d` |
| 28-11, 06:56:57 | entry 514, Q-3143a answered; in dezelfde bump Q-3048a asked | `6dae0a482` |
| 28-11, 07:07:43 | entry 515, Q-3048a answered; Q-3048b queued | `38dd0d629` |
| 28-11, 07:08:36 | Q-3048b asked | `1acecdf87` |
| 28-11, 07:11:11 | entry 516, Q-3048b answered; Q-3048c en Q-3048d queued | `53ba1db14` |

De reeks laat beide helften van de temporegel zien: 's nachts wachten, en zodra hij antwoordt de volgende vraag binnen minuten.

```mermaid
stateDiagram-v2
  [*] --> Found: gap, not found in the code
  Found --> Queued: row with unique id in the private queue
  Queued --> Asked: one message, post id recorded in the row
  Asked --> Asked: he is active, next question at once
  Asked --> Quiet: no reaction within one hour
  Quiet --> Quiet: check every hour, post nothing
  Quiet --> Asked: he is back, second link in the same row
  Asked --> Answered: answer, correction or decision
  Quiet --> Decided: 24 hours without his answer, Robert or our advice
  Queued --> Decided: Robert decides on our advice
  Decided --> Recorded: SD-AUTO entry, he is told and may overrule
  Answered --> Recorded: numbered entry in the private register
  Recorded --> Task: one backlog task per decision
  Task --> Shipped: beta carries the change
  Shipped --> [*]: SAT change post to Sergeant D
```

#### 6.8.3 Uitzonderingen op order van Robert

Het protocol is drie keer bewust opzijgezet (de tijdlijn toont daarnaast de regelwijzigingen van 21 en 27 november). Geen van de drie uitzonderingen staat in het regelbestand of in `docs/process/directive-changelog.md`; de 24-uursregel van 2026-12-17 staat er wel in beide en maakt van "beslissen op ons advies" een vaste stap in plaats van een uitzondering (S6.16).

```mermaid
timeline
  title Exceptions and changes to the SAT question protocol
  2026-11-15 : Do not wait for Sergeant D
             : 16 open questions decided on our advice
             : all 18 asked in one batch in dev-sat-mqtt
  2026-11-16 : every question also asks the release scope
  2026-11-18 : urgent round, no presence pacing
             : follow-up questions until the answer is clear
             : the recommended option is built meanwhile
             : every message opens with the questions left
  2026-11-21 : register and queue move to the private repo
             : our implementation becomes leading
  2026-11-27 : ledger check on open rows
             : SAT change post after every beta
  2026-11-28 : align on Alex Wijn's SAT 5.1.0
             : Sergeant D is informed afterwards, not asked
  2026-12-17 : 24 hour rule, no answer means Robert or our advice decides
             : recorded with an SD-AUTO id, he may correct it
```

| Datum | Wat week af | Bron |
|---|---|---|
| 2026-11-15 | Roberts directive "Do not wait for Sergeant D": de coördinator besliste de open vragen op ons advies (statuswoord `decided`), en alle 18 gingen in één batch naar `#dev-sat-mqtt`. Sergeant D mag overrulen; zijn antwoord wordt dan een vervolgtaak | commit `ff0947ff8`; `task-1979:55`; `tests/test_open_questions_status.py:17` |
| 2026-11-18 | "Urgent round": de open vragen gaan uit zonder te wachten tot hij actief is, met vervolgvragen tot het antwoord eenduidig is; tot hij antwoordt wordt de aanbevolen optie gebouwd | commit `1c6920b51`, `docs/sat/open-questions.md:23` (laatste publieke versie) |
| 2026-11-28 | Uitlijnen op release 5.1.0 van Alex Wijns SAT: een entry van Sergeant D die zo wordt overruled, wordt in het besluit genoemd, en hij wordt achteraf geïnformeerd, niet gevraagd. Het ADR is sinds 2026-12-06 Accepted; bij Roberts akkoord op de afwijkingslijst staat nog steeds "not yet assigned" als entrynummer | `ADR-307:4`, `:51-54`, `:72`, `:76` |

#### 6.8.4 Feiten en cijfers

| Feit | Waarde | Bron |
|---|---|---|
| Omvang van het register | Op HEAD niet telbaar (privé). Laatste publieke stand, 2026-11-21: 450 entries (was 353 op 2026-11-15). Hoogste entrynummer in een publiek commitbericht: 691 (2026-12-19; was 563 op 2026-11-28). Besluiten onder de 24-uursregel zijn publiek zichtbaar als `SD-AUTO-20261218-01` en `SD-AUTO-20261219-01` | commit `1c6920b51`, `docs/sat/sergeant-d-corrections.md`; commits `0015a1043`, `89949d54a`, `2cd1839d8` |
| Herkomst (laatste publieke index) | 381 Sergeant D, 45 maintainer, 19 port-team, 5 onbekend | commit `1c6920b51`, `docs/sat/sergeant-d-corrections.index.json` |
| Kanaal van de eerste link per entry | 181 `#alpha-testing` (ongewijzigd), 173 `#dev-sat-mqtt` (was 88), 7 `#beta-testing` (was 3), 89 zonder link. Van de 97 entries die tussen 15 en 21 november bijkwamen, liepen er 85 via `#dev-sat-mqtt` en geen via `#alpha-testing` | commit `1c6920b51`, `docs/sat/sergeant-d-corrections.index.json` |
| Wachtrij | Laatste publieke stand: 278 rijen, waarvan 248 answered, 28 dropped, 1 queued, 1 asked. Daarna melden commits "live queue empty" (2026-11-26) en twee nieuwe queued vragen (2026-11-28). De huidige stand is privé | commit `1c6920b51`, `docs/sat/open-questions.md:25-28`; commit `4088ab5f2`; commit `53ba1db14` |
| Sporen op `dev` | 70 commits raken `docs/sat/decisions` sinds 2026-11-29 | `git rev-list --count 0243dfbfc..HEAD -- docs/sat/decisions` |
| Antwoordtijd | Mediaan 0,3 uur, 80e percentiel 2,4 uur over 12 getimede antwoorden (meetvenster tot 2026-11-04); niet opnieuw gemeten, en het script leest nu privé-paden | `docs/process/agentic-throughput-2026-11-05.md:16-23`; `scripts/agentic_throughput.py:38-39` |
| Maintainer in de lus | Robert geeft SAT-orders ook rechtstreeks in `#dev-sat-mqtt`, en beslist per DM; zo'n besluit wordt een eigen entry en Sergeant D kan het begrenzen | `docs/adr/ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md:50`, `:98` |
| Tests | Vier testbestanden bewaken de regeltekst, de index, de wachtrij en sinds TASK-3400 de aansluiting tussen register en wachtrij. Zonder submodule slaan de register- en wachtrijtests zichzelf over; alleen de regeltekst (inclusief de privé-zinnen) en de synthetische grootboektests draaien dan | `tests/test_sat_ground_truth_block.py:39-87`; `tests/test_sat_corrections_index.py:24-27`; `tests/test_open_questions_status.py:29-33`, `:97-147`; `tests/test_open_questions_register_gate.py` |

### 6.9 Geheugen en toestand

| Toestand | Waar | In git? | Wie schrijft | Bron |
|---|---|---|---|---|
| Watermerk backlog-bot | `.claude/discord_backlog_last_checked.txt` | nee: gitignored en afwezig in deze checkout | `/backlog_discord` Phase 1 | `.claude/commands/backlog_discord.md:16`, `:45`; `.gitignore:74-78` |
| Watermerken monitor | `.claude/discord_last_checked.txt`, `github_last_checked.txt`, `tweakers_last_checked.txt`, alle drie `2026-11-14T21:15:27Z` (37 dagen oud) | ja, ondanks `.gitignore`; het opruimplan van 2026-11-20 legt de keuze bij de coördinator | `/check_otgw_issues`, alleen voor een bron die helemaal gelezen is | `.claude/discord_last_checked.txt:1`; `.claude/commands/check_otgw_issues.md:32`; `.gitignore:74-78`; `docs/plans/2026-11-20-repo-cleanup/layout-audit.md:87` |
| Config en cursors van de watcher (nieuw 2026-12-05) | `scripts/discord-watch.config.json`, `scripts/discord-watch.cursors.json` | nee, gitignored; het sjabloon `scripts/discord-watch.config.example.json` wel | de sessie die de Monitor start | `docs/guides/discord-mcp-server.md:54-55` |
| Testermateriaal (screenshots, device-info) | `OTGW-field-data/_comms/<naam>/`, ongeopend | nee, buiten de repo | BlueFlame | `.claude/commands/check_otgw_issues.md:23` |
| People-file | `.claude/discord-people.local.md`, sjabloon `.claude/discord-people.example.md`; nu ook bron voor de aanvragersmelding | nee | Robert | `.claude/discord-people.example.md:21`; `.claude/skills/beta-release-2x/SKILL.md:483` |
| Gepubliceerde tags | `%LOCALAPPDATA%\OTGW-capture\published-tags.txt`, gedeeld door alle worktrees; nu ook gelezen door `scripts/beta_publish.py` | nee | postscript | `scripts/discord-post-build.sh:63-80`; `scripts/beta_publish.py:1072-1098` |
| Postlog | `published-posts.tsv` naast de tags: tijd, tag, versie, bericht-ID, `-m`-tekst | nee | postscript | `scripts/discord-post-build.sh:141-145` |
| Alpha-ledger | `.claude/alpha-build-ledger.local.md`, herbouwbaar met `python scripts/alpha_ledger.py --last 40` | nee | coördinator | `.claude/rules/discord.md:21-22`; `docs/guides/second-machine-setup.md:12` |
| Buildledger (2026-11-29) | `OTGW-field-data/_builds/<build>.md`; de post van een zip of aankondiging krijgt er een regel `publish` in | nee, buiten de repo | postscript, `beta_publish.py` en de sessie die post | `scripts/discord-post-build.sh:146-150`; `.claude/skills/beta-release-2x/SKILL.md:420` |
| Ledger aanvragersmeldingen | `OTGW-field-data/_comms/contributor_notices_<tag>.md`: persoon, taak, plek, bericht-ID | nee, buiten de repo | BlueFlame | `.claude/skills/beta-release-2x/SKILL.md:483` |
| SAT-register, index en wachtrij (sinds 2026-11-21) | `docs/sat/decisions/` in de privé-repo `OTGW-sat-decisions`; op `dev` alleen de gitlink | privé-repo; publiek alleen de pointer | de sessie die het antwoord verwerkt, in de praktijk BlueFlame | `.gitmodules:10-13`; `.claude/rules/sat-ground-truth.md:12`, `:23-25` |
| Bericht-ID's van releaseposts | de trackingtaak van de release; de volgende release begint haar wijzigingslijst bij die post | ja, in het taakbestand | de releasesessie | `.claude/skills/beta-release-2x/SKILL.md:480-482` |

De bot heeft dus geen eigen geheugen. Wat hij "weet" over wie wat vroeg, wat gepost is en wat Sergeant D besliste, staat verspreid over vier plekken: de publieke repo, de privé-repo, `%LOCALAPPDATA%` op de werkplek en de map `OTGW-field-data` ernaast. Alleen de eerste is vanuit een verse checkout te zien.

### 6.10 Waarborgen en faalwijzen

| Risico | Waarborg | Soort | Bron |
|---|---|---|---|
| Een zip die niet bij de code past | Postscript weigert bij githash ongelijk aan HEAD, prerelease ongelijk aan die van HEAD, `src/` niet schoon | script-weigering | `scripts/discord-post-build.sh:48-61`, `:82-87` |
| Een tag twee keer of in verkeerde volgorde | `published-tags.txt`: weigert een gepubliceerde of niet-nieuwere tag, per core-versie | script-weigering | `scripts/discord-post-build.sh:63-80` |
| Zip te groot of upload stil mislukt | Grens 10 000 000 bytes; daarna controle op een 2xx-code en een bijlage van precies de bestandsgrootte | script-controle | `scripts/discord-post-build.sh:20`, `:89-90`, `:130-136` |
| Een capture die niet in één bijlage past | Capturetool pakt onder 24 MB in: zip, anders `.tar.xz`, anders twee delen | script | `scripts/otgw_capture.py:3597-3599`; `scripts/README.md:189-193` |
| Een build van een andere commit dan aangekondigd | `scripts/assert-head.sh <hash>` vóór de build: exit 1 met beide hashes als de hash niet HEAD is | script | `scripts/assert-head.sh:1-10` |
| Een status of tijd uit het plan in plaats van uit de werkelijkheid | Statusregel citeert `git rev-parse`; toegeschreven tijden letterlijk met ID; `commit-msg` weigert een toekomstige tijd in een `docs(adr)`- of `docs(skill)`-onderwerp | regel plus hook (deels) | `CLAUDE.md:29`; `.claude/rules/discord.md:33-39`; `.githooks/commit-msg:105-120` |
| Een SAT-vraag die dubbel of ongeregistreerd uitgaat | Grootboekcontrole op open rijen in `sat_open_questions.py --check` | script plus tests, alleen met de submodule | `scripts/sat_open_questions.py:53-96`, `:203-214` |
| Een registerentry lekt naar een publieke post | Privé-repo; publiek alleen nummers; entrynummers blijven uit de releasetekst | conventie; test alleen op de regeltekst | `.claude/rules/sat-ground-truth.md:12`; `.claude/skills/beta-release-2x/SKILL.md:191`; `tests/test_sat_ground_truth_block.py:68-70` |
| Een registerpointer schuift ongemerkt mee in een andere commit (nieuw 2026-12-16) | `pre-commit` weigert elke gitlink zonder `OTGW_GITLINK_ALLOW=1`; `commit-msg` eist dat het onderwerp de pointer noemt; de pre-push-poort en CI kijken nog eens | hook plus CI | `.githooks/pre-commit:15-30`; `.githooks/commit-msg:39-57`; `scripts/check_push_gate.py:6-10` |
| Een publiek antwoord zegt het tegendeel van wat de tester bedoelde (nieuw 2026-12-16) | "GO" van de coördinator op de exacte tekst; een onduidelijke zin citeren en navragen | conventie | `.claude/commands/check_otgw_issues.md:10`, `:40`, `:47` |
| Een massa-ping | `allowed_mentions.parse` leeg in de zip-post; bij grafieken alleen de tester | script | `scripts/discord-post-build.sh:98`; `.claude/skills/analyze-capture/SKILL.md:106` |
| Gateway-conflict | Eén proces op het token; supervisor met mutex | infrastructuur | `docs/guides/discord-mcp-server.md:13`, `:21-22` |
| De MCP komt na een reboot niet op | Supervisor wacht op het netwerk; geplande taak elke minuut; twee echte reboots gemeten | infrastructuur, getest 2026-11-18 | `task-1793:38`, `:44` |
| Testers sturen de prioriteit | `needs-maintainer-ok`; zulke taken worden overgeslagen | conventie plus selectieregel | `.claude/skills/implement-next-task/SKILL.md:120-124` |
| SAT-gedrag uit het geheugen | Register eerst, `file:line`-citaten, tweede lezer, reviewer toetst tegen het register | conventie plus review | `.claude/rules/sat-ground-truth.md:18-27` |
| Berichten blijven liggen | Phase 0 negeert het watermerk; telregel aan het eind; alleen voor twee kanalen; BlueFlame met de watcher voor de andere | procedure | `.claude/commands/backlog_discord.md:27-36`; `.claude/commands/check_otgw_issues.md:29` |
| Een aanvrager hoort nooit dat zijn verzoek verscheen | Staande order met ledger per release-tag | skillstap plus lokaal ledger | `.claude/skills/beta-release-2x/SKILL.md:483` |
| Geheimen en vreemde data lekken | Webhook-URL buiten de repo en nooit geprint; token uit de Windows-gebruikersomgeving; de capture neemt standaard alleen de eigen MQTT-topics op; een ruwe capture wordt nooit opnieuw gepost | conventie plus script | `docs/guides/discord-mcp-server.md:13`, `:19`; `scripts/otgw_capture.py:4272-4277`; `.claude/skills/analyze-capture/SKILL.md:21` |

De weigeringen van het postscript hebben eigen tests: `tests/test_discord_post_build.py` (10 tests, `:65-129`) en `tests/test_discord_post_payload.py` (2 tests). Sinds 2026-11-19 kiezen ze via het gedeelde `tests/gitbash.py` altijd Git Bash en nooit WSL (`tests/gitbash.py:1-6`). De grootboekregels hebben zeven tests op synthetische tabellen en één op de echte wachtrij (`tests/test_open_questions_status.py:113-147`), en `tests/test_open_questions_register_gate.py` telt er acht. Voor `scripts/discord-watch.py` is geen test gevonden. Alles daarbuiten in deze tabel is conventie: een regel die een sessie moet lezen en volgen.

### 6.11 Spanningen

Elke rij noemt beide kanten met citaat en wat leidend is. CLAUDE.md wint van elk ander instructiebestand (`CLAUDE.md:15`); de implement-next-task-skill zegt dat zelf ook (`.claude/skills/implement-next-task/SKILL.md:19-20`). De kolom "Was" geeft het nummer in de versie van 2026-11-15; S6.33 en hoger zijn nieuw sinds 2026-11-29.

**Opgelost tussen 2026-11-15 en 2026-11-29.** Wat daarna is opgelost, staat in de tabel met "Opgelost" in de laatste kolom.

- Was S6.14 (Engels tegenover een Nederlandse post): opgelost door "in #nederlandse-ondersteuning always in Dutch" (`CLAUDE.md:28`); de restspanning staat in S6.9.
- Was S6.26 (autostart beschreven als werkend, AC open): opgelost door TASK-1793, Done met AC2 afgevinkt na twee echte reboots (`task-1793:6`, `:28`, `:38`).
- Was S6.3, S6.4 en S6.28 tot S6.30 (verwijzingen naar andere hoofdstukken): de delegatie van 2026-11-15 en de statusmutaties via Discord staan in hoofdstuk 4, de tagnotatie in hoofdstuk 7 en de plaats van het SAT-blok in hoofdstuk 8.

| # | Was | Thema | Spanning | Kant A | Kant B | Leidend |
|---|---|---|---|---|---|---|
| S6.1 | S6.1 | rollen | De comms-sessie "BlueFlame" is eigenaar van vaste stappen, maar bestaat niet in de regels | "The comms session (BlueFlame) owns this step" (`.claude/skills/beta-release-2x/SKILL.md:483-484`); "BlueFlame does the Discord posting" (`scripts/beta_publish.py:26`) | `/check_otgw_issues` noemt haar sinds 2026-12-16 `BlueFlame Communication Officer` met vaste taken (`.claude/commands/check_otgw_issues.md:10`, `:13`), maar CLAUDE.md kent alleen Robert, Sergeant D, testers, de coördinator en de bench-tester (`CLAUDE.md:18-23`, `:44`); geen agentdefinitie in `.claude/agents/` | CLAUDE.md: vragen aan Robert lopen via de coördinator; de comms-rol staat nu in een command en de skills, nog niet in het kernblok |
| S6.2 | nieuw | rollen | "BlueFlame" betekent twee dingen, en wie een DM stuurt is onduidelijk | "The bot posts as **BlueFlame Bot**" (`docs/guides/discord-mcp-server.md:18`) | BlueFlame als sessie stuurde Robert een lijst per DM (`ADR-307:69`); vragen aan Robert gaan "through the coordinator" (`CLAUDE.md:44`) | `CLAUDE.md:44` |
| S6.3 | S6.2 | rollen | Wie post op Discord: vier antwoorden | De hoofdsessie bezit "every Discord post" (`.claude/skills/implement-next-task/SKILL.md:29-30`) | De coördinator post het verslag (`.claude/rules/discord.md:21`); BlueFlame doet "the Discord posting" na een publicatie (`scripts/beta_publish.py:26`), en elk antwoord aan een tester na "GO" (`.claude/commands/check_otgw_issues.md:10`) | `.claude/rules/discord.md` voor het verslag (regelset van CLAUDE.md); de rest is niet beslist |
| S6.4 | nieuw | rollen | Nooit interactief tegenover interactief per batch | "never as an interactive CLI question" (`CLAUDE.md:18`); "never AskUserQuestion" (`CLAUDE.md:44`); changelog noemt "interactively" nog geldend (`docs/process/directive-changelog.md:26`) | Interactief mag als Robert er in de coördinatorsessie om vraagt, alleen voor die batch (`CLAUDE.md:19`) | `CLAUDE.md:19` als jongste regel (2026-11-26): DM is standaard, de uitzondering komt alleen van Robert |
| S6.5 | S6.5 | rollen | Interactief checkpoint in de release-skill; het deel over `/check_otgw_issues` is opgelost (2026-12-16, `.claude/commands/check_otgw_issues.md:36`, `:52`) | "show the posts; send after approval" zonder route (`.claude/skills/release-2x/SKILL.md:227-228`) | Vragen aan Robert per DM via de coördinator (`CLAUDE.md:19`, `:44`); CHECKPOINT 1 van dezelfde skill is wel omgezet (`.claude/skills/release-2x/SKILL.md:65-67`) | CLAUDE.md |
| S6.6 | S6.6 | rollen | Beta-skill spreekt zichzelf tegen over checkpoints en peer-berichten | "2 (Robert's go, announcement text)" (`.claude/skills/beta-release-2x/SKILL.md:30`); "Message the peers: beta.N tag out" (`:414`) | Staande toestemming, aankondiging zonder vooraf tonen, het peer-bericht vervalt (`:107-110`, `:449-450`, `:131-134`) | `CLAUDE.md:18` en Phase 0 van de skill |
| S6.7 | S6.7 | kanalen | Supportkanalen: alleen lezen of tweerichting; een antwoordprocedure ontbrak | "Read by `/check_otgw_issues`" (`docs/guides/discord-mcp-server.md:44-47`) | Taalregel voor `#nederlandse-ondersteuning` (`CLAUDE.md:28`); release-posts (`.claude/skills/release-2x/SKILL.md:217-219`); aanvragersmelding op de plek van de vraag (`.claude/skills/beta-release-2x/SKILL.md:483`); antwoorden in de praktijk (`task-1786:50`) | **Opgelost** (2026-12-16, `.claude/commands/check_otgw_issues.md:10`, `:47`): de coördinator keurt de tekst goed en BlueFlame post. De kanaaltabel van de gids is alleen achtergebleven |
| S6.8 | S6.8 | kanalen | Gat voor verzoeken en besluiten in `#beta-testing` | Phase 0 leest alleen `#alpha-testing` en `#dev-sat-mqtt` (`.claude/commands/backlog_discord.md:31`); `/check_otgw_issues` sluit de maintainer uit (`.claude/commands/check_otgw_issues.md:29`) | Robert vraagt de bot daar iets uit te zoeken (`task-1979:25`); captures komen er binnen (`task-1544:63`) | Deels opgelost: BlueFlame bewaakt het kanaal en de watcher markeert Robert en Sergeant D (`.claude/commands/check_otgw_issues.md:29`; `scripts/discord-watch.py:57`), maar een regel voor een opdracht van Robert daar ontbreekt; "record before implement" geldt in elk kanaal (`.claude/rules/sat-ground-truth.md:23`) |
| S6.9 | nieuw (rest van S6.14) | kanalen | Nederlands in het kernblok, Engels in de rest | "in #nederlandse-ondersteuning always in Dutch" (`CLAUDE.md:28`) | Regelbestand vat samen als "English" (`.claude/rules/discord.md:5`); gids: "Answer in English" (`docs/guides/discord-mcp-server.md:62`); aanvragersmelding "in English", ook als iemand in het Nederlandse kanaal vroeg (`.claude/skills/beta-release-2x/SKILL.md:483`) | `CLAUDE.md:28`; `/check_otgw_issues` volgt dat sinds 2026-12-16 (`.claude/commands/check_otgw_issues.md:47`) |
| S6.10 | nieuw | kanalen | OTGW32: het kernblok mist de stille lancering | "may be named in public" (`CLAUDE.md:28`) | "may be named in docs and on GitHub, no Discord announcement of the hardware launch" (`.claude/rules/discord.md:5`; `docs/guides/discord-mcp-server.md:70`); de changelog plaatst die zin in het kernblok (`docs/process/directive-changelog.md:34`); `update-docs-2x` staat OTGW32 bovenaan toe maar weert het in prompt en grep (`.claude/skills/update-docs-2x/SKILL.md:41-44`, `:148`, `:282`) | Beide zijn van 2026-11-27 en vullen elkaar aan: noemen mag, de lancering aankondigen op Discord niet. De controles in `update-docs-2x` zijn verouderd |
| S6.11 | nieuw | kanalen | Stille lancering tegenover de beta-post | Geen Discord-aankondiging van de hardwarelancering (`.claude/skills/beta-release-2x/SKILL.md:42-43`) | De kop van de beta-notities noemt beide hardwareconfiguraties met de OTGW32-disclaimer (`:174-178`), en de `#beta-testing`-post put uit die notities (`:461-462`) | Niet geregeld: of de zin uit de kop in de Discord-post mag, staat nergens |
| S6.12 | nieuw | kanalen | Tijdenregel tegenover skillcitaten zonder ID | Elke aan Robert toegeschreven tijd of datum in een skill: letterlijk, met bericht- of DM-ID (`.claude/rules/discord.md:35`) | De beta-skill noemt Robert met datum en citaat zonder ID of `interactive, HH:MM` in regels van 2026-11-27, en "interactive" zonder tijd bij de release train en de soakklasse van 2026-12-16 (`.claude/skills/beta-release-2x/SKILL.md:50-51`, `:54-57`, `:72-73`, `:483-484`) | De regel; de skillregels van ná 2026-11-26 voldoen er niet aan |
| S6.13 | S6.9 | SAT | Kanaal van de SAT-dialoog | "answer him in `#alpha-testing`" (`.claude/commands/backlog_discord.md:20`); gids: SAT-vragen in `#alpha-testing` (`docs/guides/discord-mcp-server.md:42`); de laatste publieke wachtrij: "one question at a time in #alpha-testing" (commit `1c6920b51`, `docs/sat/open-questions.md:5`) | SAT-wijzigingsbericht in `#dev-sat-mqtt` (`.claude/skills/beta-release-2x/SKILL.md:484`); 85 van de 97 nieuwste publiek telbare entries via `#dev-sat-mqtt` (commit `1c6920b51`, index) | Onbeslist: `.claude/rules/sat-ground-truth.md:25` noemt geen kanaal; de praktijk is `#dev-sat-mqtt` |
| S6.14 | S6.12 | SAT | "Check the chat every hour" zonder mechanisme | "Check the chat every hour" (`.claude/rules/sat-ground-truth.md:25`) | `/backlog_discord` draait alleen vóór elke taak (`.claude/skills/implement-next-task/SKILL.md:46`); `scripts/discord-watch.py` kan zijn berichten melden, maar de Monitor stopt na 30 minuten (`docs/guides/discord-mcp-server.md:53`); geen planner gevonden | De regel; hoe het uurritme wordt afgedwongen is niet gevonden in de repo |
| S6.15 | nieuw | SAT | Thermo-nova blijft staan in het command; de capture-skill is **opgelost** (`.claude/skills/analyze-capture/SKILL.md:62-66`) | Een entry bevat een "comparison with thermo-nova and the firmware" (`.claude/commands/backlog_discord.md:20`) | Onze implementatie op rang 2, Alex Wijns laatste 5.x-release als referentie; een entry vergelijkt met onze firmware (`.claude/rules/sat-ground-truth.md:13`, `:15`, `:23`); de upstream-branch thermo-nova bestaat sinds 2026-11-21 niet meer (commit `4a18910e7`); het command verwijst bovendien naar "the SAT ground truth block in CLAUDE.md" (`.claude/commands/backlog_discord.md:20`), terwijl dat blok in `.claude/rules/sat-ground-truth.md` staat | `.claude/rules/sat-ground-truth.md` (directive 2026-11-21) en ADR-329 |
| S6.16 | S6.13 | SAT | Het vraagprotocol tegenover drie uitzonderingen | Eén vraag per bericht, tempo naar aanwezigheid; tot 2026-12-17 ook "an open question blocks the implementation, never a guess" (`docs/process/directive-changelog.md:41`) | Batch van 18 en besluiten op advies (commit `ff0947ff8`; `task-1979:55`); urgente ronde die de aanbevolen optie alvast bouwt (commit `1c6920b51`, `docs/sat/open-questions.md:23`); achteraf informeren (`ADR-307:76`) | Grotendeels **opgelost** (2026-12-17, 24-uursregel, `docs/process/directive-changelog.md:35`, `:41`): beslissen op ons advies is nu een regel, maar pas na 24 uur. De batch en de urgente ronde van november staan nog steeds niet in de regels |
| S6.17 | S6.19 | monitor | Phase 4-6 van de monitor waren achterhaald | Het oude command schreef een eigen `fix-issue-*`-branch, patchbump en `python build.py` voor (stand 2026-11-29) | Het command maakt geen branch, bump of build meer; een fix loopt als lane door de taakcyclus (`.claude/commands/check_otgw_issues.md:3`, `:48`) | **Opgelost** (2026-12-16, commit `c9ebbfb3b`) |
| S6.18 | S6.15, S6.16 | monitor | Classificatie op een body die niet wordt opgevraagd; de twee ontdubbelregels en labelsets zijn **opgelost** (2026-12-16) | `/check_otgw_issues` ontdubbelt nu ook op de URL, met de labels `github` en `needs-maintainer-ok`, en vraagt de `body` op (`.claude/commands/check_otgw_issues.md:24`, `:30`, `:36`, `:45`) | Stap 0b: lijstcall zonder `body`, toch "Classify from the body" (`.claude/skills/implement-next-task/SKILL.md:58-61`, `:80-81`) | Het command toont de juiste call; stap 0b is op dit punt niet aangepast |
| S6.19 | S6.17, S6.18 | monitor | Watermerk vóór de triage; bestanden gitignored en toch gevolgd | Schrijven aan het eind van Phase 1, vóór de triage, sinds 2026-12-16 alleen voor een helemaal gelezen bron (`.claude/commands/check_otgw_issues.md:32`); alle vier in `.gitignore` (`.gitignore:74-78`) | Onbeantwoord-sweep alleen voor twee kanalen (`.claude/commands/backlog_discord.md:29-31`); drie bestanden staan in git (`.claude/discord_last_checked.txt:1`); ze staan 37 dagen stil; het opruimplan legt het vast, niets uitgevoerd (`docs/plans/2026-11-20-repo-cleanup/layout-audit.md:87`) | `.gitignore`: bedoeld als lokale toestand; de keuze ligt bij de coördinator |
| S6.20 | S6.20, S6.22 | monitor | Toolparameters en Copilot-prompt; de dubbele Tweakers-uitsluiting is **opgelost** (2026-12-16, `.claude/commands/check_otgw_issues.md:31`) | `limit=25` (`.claude/commands/check_otgw_issues.md:20`, `:29`); Copilot: "Login to Discord", limit 50 (`.github/prompts/check-discord-issues.prompt.md:31-37`) | `read_messages` kent `channelId` en `count`; geen login-tool (`docs/guides/discord-mcp-server.md:17`, `:28`) | De gids voor de parameters |
| S6.21 | nieuw | monitor | Phase 0 hangt af van een privé-submodule | "grep the message ID" in `docs/sat/decisions/sergeant-d-corrections.md` (`.claude/commands/backlog_discord.md:33`) | Het bestand bestaat alleen met de submodule (`.gitmodules:10-13`); scripts slaan zich dan over met exit 0 (`scripts/sat_open_questions.py:189-192`), de commandtekst zegt niet wat de bot moet doen | Niet geadresseerd in de repo |
| S6.22 | nieuw | monitor | Capture-documentatie loopt achter op de tool | Skillbeschrijving "the zip or 7z" (`.claude/skills/analyze-capture/SKILL.md:3`); `mqtt.log` als "Everything the broker published under the topic filter" (`.claude/skills/analyze-capture/references/capture-format.md:15`); README: "keep the PC awake" (`scripts/README.md:226`; de uploadtekst op `:220` noemt sinds TASK-3166 wel de `.tar.xz`); de beta.503-notities zeggen ook "Keep the PC awake" en noemen alleen de upload-zip (`docs/releases/RELEASE_NOTES_2.0.0-beta.503.md:860-862`); de README noemt voor de graph-history-CSV nog de kolommen zonder `satTarget` en `satRoom` (`scripts/README.md:175`) | Het script leest `.tar.xz` (`.claude/skills/analyze-capture/scripts/capture_summary.py:4`); de tool neemt alleen eigen topics op en houdt de machine zelf wakker (`scripts/otgw_capture.py:4272-4277`, `:2808-2811`) | De code |
| S6.23 | S6.21 | monitor | Bijlagen: gedeelde map of eigen map | Het oude command had een vaste map met een hard gebruikerspad (stand 2026-11-29) | Testermateriaal gaat ongeopend naar een map per persoon buiten de repo (`.claude/commands/check_otgw_issues.md:23`); een capture naar een eigen, lege map (`.claude/skills/analyze-capture/SKILL.md:15`) | **Opgelost** (2026-12-16) |
| S6.24 | S6.23 | monitor | Capture-scriptnaam in CLAUDE.md en, sinds 2026-12-16, in `/check_otgw_issues` | `capture-otgw.sh` (`CLAUDE.md:69`; `.claude/commands/check_otgw_issues.md:38`) | Op `dev` bestaan `capture-mqtt-debug` (.bat, .sh) en `otgw_capture.py` (`scripts/README.md:78-80`) | CLAUDE.md voor de regel; de bestandsnaam is verouderd |
| S6.25 | S6.24 | techniek | REST-terugval voor posten is niet aangetoond | "post through the Discord REST API with the bot token" (`.claude/skills/beta-release-2x/SKILL.md:453-455`) | "the auto-mode classifier blocks a bot-token POST" (`task-1313:32`); lezen via REST is wel aangetoond en nu voorgeschreven (`backlog/tasks/task-1817 - SAT-self-tune-PWM-hours-count-for-the-warm-up-phase-Q-1796b-Robert-B-waits-for-Sergeant-D.md:46`; `.claude/rules/discord.md:37`) | Niet beslist in de repo |
| S6.26 | S6.25 | techniek | Herkomst van het token | "`DISCORD_TOKEN` is injected via MCP config" (`.claude/commands/backlog_discord.md:47`) | De supervisor geeft het uit de Windows-gebruikersomgeving mee (`docs/guides/discord-mcp-server.md:13`; `.claude/rules/discord.md:12`) | `.claude/rules/discord.md` en de gids |
| S6.27 | S6.27 | techniek | Legacy MCP-config in git | `npx mcp-discord` en de backlog-MCP (`.claude/.vscode/mcp.json:10-27`) | Java-proces op poort 8085; backlog-MCP niet gebruiken (`docs/guides/discord-mcp-server.md:12`; `CLAUDE.md:20`) | CLAUDE.md en de gids |
| S6.28 | S6.10 | techniek | Reikwijdte van de MCP in de regels | "Discord I/O for `#dev-sat-mqtt` and the support channels" (`.claude/rules/discord.md:12`) | De gids noemt ook `#alpha-testing` en `#beta-testing`; DM's zijn de vaste route naar Robert (`docs/guides/discord-mcp-server.md:40-47`; `CLAUDE.md:19`) | De gids en CLAUDE.md |
| S6.29 | S6.11 | kanalen | Zonder people-bestand alleen Sergeant D en Robert | "Without that file, answer only Sergeant D and Robert" (`docs/guides/discord-mcp-server.md:63-65`; `.claude/commands/backlog_discord.md:19`) | Eindgebruikers krijgen antwoord (`task-1544:45`); de aanvragersmelding bereikt iedere aandrager (`.claude/skills/beta-release-2x/SKILL.md:483`) | Niet te bepalen: het lokale bestand zit niet in de checkout |
| S6.30 | nieuw | regels | De directive-changelog mist Discord-directives | De equipment-matrix (2026-11-11), de DM-route (2026-11-12), de delegatie aan de coördinator en "alle wijzigingen sinds de vorige Discord-post" (beide 2026-11-15), `CONTRIBUTORS.md` bij elke stabiele release (2026-11-20), Nederlands (2026-11-21), tijdenregel, DM-standaard en statusregel (2026-11-26) en de twee staande orders (2026-11-27), en de release train en de rechtstreekse benchaanvraag (2026-12-16) staan in CLAUDE.md, de regels, de skills of taaknotities (`.claude/rules/discord.md:26`, `:33-39`; `CLAUDE.md:19`, `:28`, `:29`, `:44`; `task-1919:58`; `.claude/skills/beta-release-2x/SKILL.md:456-458`, `:483-484`; `.claude/skills/release-2x/SKILL.md:107`) | Geen rij daarvoor (de 24-uursregel van 2026-12-17 kreeg er wel een, `:35`); "interactively" staat er nog als geldend (`docs/process/directive-changelog.md:26`) | CLAUDE.md; de changelog loopt achter |
| S6.31 | nieuw | regels | Regels gecommit, taken nog To Do | De tijdenregel en de DM-standaard staan op HEAD (`.claude/rules/discord.md:33-39`; `CLAUDE.md:19`) | TASK-3094 en TASK-3097 staan nu op Done (`backlog/tasks/task-3094 - Soak-preflight-bench-owned-MQTT-broker-and-times-attributed-to-Robert-or-Sergeant-D-quoted-verbatim.md:6`; `backlog/tasks/task-3097 - AGENT-CORE-DM-is-the-default-channel-for-questions-to-Robert-interactive-answers-per-batch-only.md:6`) | **Opgelost** (vastgesteld 2026-12-21) |
| S6.32 | nieuw | regels | Publicatievenster en treinen tegenover de tagtijden | "at most one public beta per 3 hours, published between 07:00 and 22:00" (`CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:50-53`) | Tag `v2.0.0-beta.503` draagt 2026-11-28 22:48:27 +0100, 2 uur 32 minuten na `v2.0.0-beta.496` (`git for-each-ref refs/tags`). Sinds 2026-11-29 vallen de tags van beta.629 (12 december, 22:50) en beta.637 (17 december, 00:51) buiten het venster; hoofdstuk 7 werkt het uit (S7.6). Een beroep op de hotfix-uitzondering (`:99-100`) is niet gevonden | De regel; de publicatietijd op GitHub is offline niet te controleren |
| S6.33 | n.v.t. | regels | Taak-id in een publiek antwoord | "no task id" in publieke tekst (`.claude/commands/check_otgw_issues.md:47`) | Een voorlopig antwoord "names the task" (`.claude/commands/backlog_discord.md:34`); de releasepost noemt per wijziging het TASK-nummer (`.claude/skills/beta-release-2x/SKILL.md:462-463`) | Niet beslist; de jongste tekst (2026-12-16) geldt alleen voor antwoorden uit de sweep |
| S6.34 | n.v.t. | rollen | Wie antwoordt en wie de taak maakt | De coördinator antwoordt nooit zelf, BlueFlame post na "GO" en `otgw-architect` maakt de taken (`.claude/commands/check_otgw_issues.md:10-11`, `:15`) | In `/backlog_discord` en stap 0b doet de cyclussessie beide zelf, zonder "GO" (`.claude/commands/backlog_discord.md:34`; `.claude/skills/implement-next-task/SKILL.md:46-49`, `:72-91`) | Niet beslist; geen van de rollen staat in het kernblok |
| S6.35 | n.v.t. | monitor | Verwijzing naar een fase die weg is | Voor bijlagen: "`.claude/commands/check_otgw_issues.md` (Phase 1d)" (`.claude/rules/discord.md:12`; `docs/guides/discord-mcp-server.md:33-34`) | Het herschreven command heeft geen Phase 1d; bijlagen staan in regel O1 (`.claude/commands/check_otgw_issues.md:23`) | Het command |
| S6.36 | n.v.t. | SAT | 24-uursregel tegenover onbeperkt wachten | "do **not** implement until he agrees" (`.claude/skills/implement-next-task/SKILL.md:174-182`) | Na 24 uur beslist Robert of ons advies (`.claude/rules/sat-ground-truth.md:25-26`) | `.claude/rules/sat-ground-truth.md`, waar de skill zelf naar verwijst |

> **Voor de plaat:** BlueFlame Bot is de blauwe waakvlam met witte kern in het hart van plaat A en het onderwerp van plaat B (`docs/process/agentic-setup-image-brief.md`, hoofdstuk 4), in het lichte thema. Discord staat links met zeven deuren, GitHub rechtsboven onder het maintainer-account, Tweakers rechtsonder als alleen-lezen. Sinds de versie van 2026-12-21 toont plaat B ook de watcher `discord-watch.py`, het akkoord van de coördinator op publieke antwoorden en de 24-uursgrens voor SAT-vragen. De vaste vertrektijden van de publieke beta staan op plaat A en de overzichtsplaat.

---

## 7. De softwarepipeline: van taak tot tester en release

De pijplijn draait nog steeds vrijwel geheel lokaal op de Windows-werkplek van Robert (maintainer): "`dev` has no release CI: builds are local, assets go up with `gh`, draft first" (`CLAUDE.md:79`). Elke firmwaretaak doorloopt dezelfde keten van poorten en krijgt een eigen prerelease-tag; de zip voor de testers volgt pas na het bench-OK (`CLAUDE.md:64`, `docs/guides/agent-build-and-bench.md:9`). Sinds 2026-11-29 veranderden vier dingen. Per build is één **buildledger** de enige geldige bron van bewijs (`CLAUDE.md:22`). Een kandidaat krijgt een **tweede lezing** van de gecommitte diff vóór het buildslot (`docs/guides/agent-build-and-bench.md:11`). De pre-push-hook groeide van één naar **vijf controles** en CI kreeg een eigen push-hygiënejob. En de publieke beta vertrekt op **drie vaste treintijden** (08:00, 13:00, 18:00), waarbij het publicatiescript ook de GitHub Pages voor de in-app-update bijwerkt (`.claude/skills/beta-release-2x/SKILL.md:54-59`, `:315-344`). Dit hoofdstuk benoemt per stap of een script weigert of dat de stap op conventie rust.

In de periode tussen de twee peildata (2026-11-29 tot 2026-12-21) liep `_VERSION_PRERELEASE` van `beta.503` naar `beta.706`; 253 commits raken die regel, lanes meegeteld (`git log -G"_VERSION_PRERELEASE" 0243dfbfc..HEAD`). Er verschenen 16 publieke 2.x-beta-tags, van `v2.0.0-beta.504` tot en met `v2.0.0-beta.706` (`src/OTGW-firmware/version.h:10`, `git for-each-ref refs/tags`).

### 7.1 De keten in één beeld

```mermaid
flowchart TD
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  T["1 Backlog task<br/>In Progress first"]:::store
  P["2 Plan + self-review<br/>advisor or opus reviewer"]:::agent
  SD["SAT control change<br/>OK from SAT designer first"]:::human
  RG["3 Red on old code<br/>green on fix"]:::gate
  RV["4 Reviewers by risk class A, B, C<br/>told to refute"]:::gate
  EV["5 evaluate.py --quick<br/>run_tests.py"]:::gate
  BC["6 bump-prerelease.sh<br/>+ git commit"]:::agent
  HK["git hooks<br/>pre-commit / commit-msg"]:::gate
  SR["Second read of the committed diff<br/>8 points, before the build slot"]:::gate
  BD["7 assert-head.sh, then build<br/>lock, 6 jobs, esp32-combo"]:::gate
  BN["8 Bench run over OTA<br/>otgw-bench-tester only"]:::gate
  PU["9 git push origin/dev<br/>slot first, pre-push hook, 5 checks"]:::gate
  CI["GitHub Actions<br/>build.yml + evaluate.yml<br/>push-hygiene.yml"]:::ext
  PB["10 discord-post-build.sh<br/>webhook"]:::gate
  LG["11 Report + alpha ledger<br/>coordinator"]:::bot
  BL[("Build ledger<br/>one file per build")]:::store
  TS["Tester flashes zip<br/>reports with capture"]:::human
  X1["REFUSED<br/>no bump, no task file,<br/>duplicate task id, stray gitlink"]:::stop
  X2["REFUSED<br/>HEAD moved, exit 1-4"]:::stop
  X3["Nothing published<br/>fix, rebuild, new run"]:::stop
  X4["REFUSED exit 2<br/>hash, tag, dirty, size"]:::stop
  ZIP["Alpha zip in<br/>#alpha-testing"]:::ship

  T --> P --> RG --> RV --> EV --> BC --> HK
  P -.->|"SAT control only"| SD -.-> RG
  HK -->|ok| SR --> BD
  HK -->|fail| X1
  BD -->|"SUCCESS line + fresh artifacts"| BN
  BD & BN & PB -.->|"facts with evidence"| BL
  BD -->|fail| X2
  BN -->|"PASS, bench ACs ticked"| PU
  BN -->|FAIL| X3
  PU --> CI
  PU --> PB
  PB -->|ok| ZIP
  PB -->|fail| X4
  ZIP --> LG
  ZIP --> TS
```

Het diagram vereenvoudigt de volgorde. In `/implement-next-task` draaien de reproductie en de gates (inclusief een build) in skillstap 5, dan de reviewers van skillstap 6 op de ongecommitte diff, en daarna opnieuw de geraakte gates (`.claude/skills/implement-next-task/SKILL.md:189-225`). De bump en de commit komen pas daarna (`.claude/skills/implement-next-task/SKILL.md:227-243`), en de tweede lezing gaat over die commit.

### 7.2 Per station: gereedschap, poort en weigerconditie

Dit document gebruikt drie nummeringen. De **stations** 1-11 zijn die van het diagram in §7.1 en de tabel hieronder. De **skillstappen** 0-9 zijn die van `/implement-next-task`; daar komt het verslag (skillstap 8) pas na build, bench en push (skillstap 9). **Plaat A** toont negen stations: zij voegt de push, de zip-post en het verslag samen in station 9 (`docs/process/agentic-setup-image-brief.md:198`).

| Station | Skillstap | Plaat A |
|---|---|---|
| 1 Taak | 1 | 1 Backlog task |
| 2 Plan en zelfreview | 2, 3, 4 | 2 Plan + self-review |
| 3 Rood-groen | 5 | 3 Code red → green |
| 4 Reviewers naar risicoklasse | 6 | 4 Review team |
| 5 Statische gates en tests | 5, opnieuw na 6 | 5 evaluate · tests |
| 6 Bump en commit | 7 | 6 Bump + commit hooks |
| 7 Tweede lezing, head-check en build | 9 | 7 Build esp32-combo · lock |
| 8 Bench | 9 | 8 Bench via OTA |
| 9 Push naar `dev` | 9 | 9 Push dev · post zip |
| 10 Zip-post | 9 | 9 Push dev · post zip |
| 11 Verslag en ledger | 8 (gepost na 9) | 9 Push dev · post zip |

| Station | Stap | Gereedschap | Poort en handhaving | Weigert of stopt wanneer | Bron |
|---|---|---|---|---|---|
| 1 | Taak | `backlog` CLI; eerste actie `backlog task edit <n> -s "In Progress" -a @claude` | Conventie plus hook: `.claude/hooks/backlog-mcp-guard.py` blokkeert Edit/Write op taakbestanden | Geen taak, geen werk; geen uitvoerbare taak: niets posten, rapporteren en stoppen | `CLAUDE.md:20`, `CLAUDE.md:36-38`, `.claude/skills/implement-next-task/SKILL.md:129-134` |
| 2 | Plan en zelfreview | `backlog task edit <n> --plan`, `/adr-kit:context`, de advisor (zonder advisor-tool één `opus`-reviewagent) | Conventie. Het plan noemt per acceptatiecriterium de bewijsroute: hosttest, bench of productieschrijfactie (nieuw 2026-12-14, TASK-3308). Binnen de cyclus vervangt de zelfreview plus de notitie in #alpha-testing het wachten op Roberts akkoord | Een criterium dat een schrijfactie op productie vraagt, gaat vóór de build naar Robert. SAT-regelgedrag: niet implementeren zonder OK van Sergeant D (SAT-ontwerper) of de 24-uursregel van 2026-12-17 (§6.8.1); het plan citeert onze implementatie en de vastgelegde besluiten. Harde stops blijven staan | `.claude/skills/implement-next-task/SKILL.md:19-25`, `:136-160`, `:162-187` |
| 3 | Rood-groen | Host-tests, frame-replay, ketelemulator, bench | Review: dezelfde reproductie faalt op de oude code en slaagt op de fix | Een groene run op alleen de fix is geen bewijs; een test die de code naspeelt in plaats van aanroept bewijst niets | `CLAUDE.md:67-71`, `.claude/skills/implement-next-task/SKILL.md:193-206` |
| 4 | Reviewers naar risicoklasse | Het plan noemt de klasse (sinds 2026-12-11). **A** (SAT-regeling, PIC, locks en geheugen, OTA, beveiliging, settingsmigratie): één `opus`-review plus een tweede lezer. **B** (REST, MQTT, web-UI): één `sonnet`-reviewer met één lens. **C** (docs, alleen tests, banner, backlog): geen reviewer, de poorten zijn de controle | Conventie: elke bevinding wordt door de hoofdsessie tegen de code gecontroleerd | Een bevinding die standhoudt wordt hersteld; wat niet binnen de taak past wordt een eigen taak; een lagere klasse vraagt een geciteerde reden in de taaknotities | `.claude/skills/implement-next-task/SKILL.md:214-225` |
| 5 | Statische gates en tests | `python evaluate.py --quick`, `python scripts/run_tests.py`; naast de tests bij de gewijzigde paden altijd een vaste set van drie (TASK-3494) | Hook plus conventie: `post-edit-evaluate.py` draait de evaluator na elke edit van een `.ino`/`.cpp`/`.h` | Exit 1 bij FAIL, exit 2 bij meer dan 5 WARN; de hook geeft alleen bij FAIL exit 2 terug aan de agent | `docs/guides/agent-build-and-bench.md:102-117`, `.claude/hooks/post-edit-evaluate.py:1-22`, `.claude/settings.json:49-50` |
| 6 | Bump en commit | `bin/bump-prerelease.sh`, `git add <paden>`, `git commit` | Git-hooks `.githooks/pre-commit` en `.githooks/commit-msg` (§7.4) | Een gestagede submodulepointer (nieuw 2026-12-16); firmwarepad zonder wijziging van `_VERSION_PRERELEASE`; gestaged taakbestand met een id dat een ander bestand ook heeft; een ADR-schending volgens `adr-judge` (sinds 2026-12-11 weer aan); firmware-, docs- of backlog-commit zonder `TASK-NNN` of vrijstellingstag; `TASK-NNN` zonder taakbestand; `docs(adr)`/`docs(skill)`-onderwerp met een tijd in de toekomst; een registerpointer die het onderwerp niet noemt (nieuw 2026-12-17) | `.githooks/pre-commit:15-149`, `.githooks/commit-msg:39-159` |
| 7 | Tweede lezing, head-check en build | `scripts/assert-head.sh <hash>`, dan `build.bat` / `./build.sh` (starten `build.py`) | De tweede lezing is conventie: iemand anders leest de gecommitte diff langs acht punten en de slotaanvraag noemt het leesbestand. De head-check is een los commando dat de gids voorschrijft; `build.py` roept het niet aan. Script, in `build.py`: submodule-check op aanwezigheid en op afwijking van de gitlink (nieuw 2026-12-21), machinebrede lock, jobs-cap, safeboot-grootte, app-groottecheck, RTC-layoutcheck, app-versiecheck | `assert-head.sh` exit 1 als HEAD niet de aangekondigde hash is. `build.py`: exit 3 lock-deadline, exit 4 app-image zonder eigen semver, exit 2 `pio` exit 0 zonder artefact of een afwijkende submodule, exit 1 overig, waaronder een app-image boven 98 % van het slot | `scripts/assert-head.sh:1-10`, `docs/guides/agent-build-and-bench.md:7-21`, `:95-101`, `build.py:3481-3493`, `build.py:3460`, `build.py:3644-3645`, `build.py:381-393`, `build.py:2841-2850`, `build.py:2869-2876`, `build.py:2545-2548` |
| 8 | Bench | `scripts/ota_flash.py`, `scripts/bench_check.py`, meetjobs op de NAS (`scripts/nas-bench/bench.sh`), tests naar keuze van de bench-tester | Conventie (directive 2026-11-11): alleen `otgw-bench-tester` flasht en vinkt de bench-AC's af. Script: `ota_flash.py` weigert een image voor een andere partitietabel en controleert na afloop dat dit image draait | Een mislukte benchtest publiceert niets: herstellen, opnieuw bouwen, nieuwe run aanvragen | `CLAUDE.md:23`, `CLAUDE.md:64`, `docs/guides/agent-build-and-bench.md:9`, `scripts/ota_flash.py:245-306` |
| 9 | Push naar `dev` | `git push origin dev` | Conventie: staande toestemming zodra taak gecommit, build en evaluator groen, bench OK; docs-only mag de gates overslaan. Elke push, ook docs-only, vraagt eerst een slot aan de coördinator (Robert, 2026-12-16). Hook: `.githooks/pre-push` met vijf controles (§7.4) | Aangekondigde build- of push-freeze; na een rebase eerst opnieuw bouwen en opnieuw benchen; de hook weigert een dubbel taak-id, een firmwarecommit zonder eigen bump, een falende prototype-hoistingtest en een schending van de mechanische poort | `CLAUDE.md:75`, `CLAUDE.md:64`, `CLAUDE.md:26`, `docs/guides/agent-build-and-bench.md:9`, `:122`, `.githooks/pre-push:1-60` |
| 10 | Zip-post | `bash scripts/discord-post-build.sh -m "TASK-NNN: ..."` in Git Bash | Script (exit 2) | Zip-githash is niet HEAD; prerelease is niet die van HEAD; tag al gepubliceerd of niet nieuwer; `src/` vies; zip groter dan 10 MB | `scripts/discord-post-build.sh:13-15`, `scripts/discord-post-build.sh:43-90`, `docs/guides/second-machine-setup.md:30-31` |
| 11 | Verslag en alpha-ledger | Sessiebericht aan de coördinator; Discord-MCP; `.claude/alpha-build-ledger.local.md`; `scripts/alpha_ledger.py` | Conventie: vóór elke post vergelijkt de coördinator de ledger met `git log -G"_VERSION_PRERELEASE" origin/dev` | Een tag die niet gepost en niet als gedekt genoemd is, gaat mee met de volgende zip | `.claude/rules/discord.md:18-22`, `scripts/alpha_ledger.py:1-17` |

Vijf afspraken gelden over de hele keten:

- **Modeldelegatie.** De hoofdsessie houdt ontwerp, advisor, het eindoordeel over bewijs en elke Discord-post. Implementatie gaat naar `sonnet`, reviewers volgen de risicoklasse. De rij voor een `haiku`-runner is op 2026-12-11 vervallen: de hoofdsessie draait build, evaluator en tests zelf, zodat zij de ruwe uitvoer leest. Subagents bumpen, committen en pushen niet (`.claude/skills/implement-next-task/SKILL.md:27-42`, `:197-204`). De rolverdeling zelf staat in hoofdstuk 5.
- **Een weigering wordt gemeld, niet omzeild.** Geen hernoemde zip, geen upload via de MCP-server, geen `--no-verify` (`.claude/skills/implement-next-task/SKILL.md:285-286`, `.claude/skills/implement-next-task/SKILL.md:235-236`).
- **Exit 0 is geen bewijs.** Het bewijs van een build is de regel "Build completed successfully" plus verse artefacten (`.claude/skills/implement-next-task/SKILL.md:202-203`, `build.py:3711-3718`). "Build started" telt pas met de eerste compileerregel, die binnen 3 minuten in het log moet staan (2026-12-05, `docs/guides/agent-build-and-bench.md:48`).
- **Een statusbericht citeert de werkelijkheid**. Een bericht dat "committed", "pushed" of "build started" meldt, citeert de uitvoer van `git rev-parse --short HEAD` of de eerste regel van het buildlog, genomen nadat het commando terugkwam, in dezelfde aanroep; nooit vanuit het plan (`CLAUDE.md:29`).
- **Een feit dat niet in het buildledger staat, is geen bewijs** (Robert, 2026-11-29). Zie §7.2.1.

#### 7.2.1 Het buildledger en de tweede lezing

Het **buildledger** is één bestand per build, `OTGW-field-data/_builds/<build>.md`, buiten de repo. Een soak, benchresultaat, test, waiver of publicatie zonder regel telt niet mee; een andere binary dan de gesoakte heeft een eigen soakregel nodig of een waiverregel met Roberts letterlijke woorden (`CLAUDE.md:22`, `docs/guides/agent-build-and-bench.md:63-76`).

| Aspect | Regel | Handhaving | Bron |
|---|---|---|---|
| Commando's | `scripts/buildledger.py` met `open`, `add`, `check --for publish`, `archive`, en `reserve` voor een label per lane | Script; de tijd komt uit de machineklok, nooit getypt | `scripts/buildledger.py:9-16` |
| Inhoud van een regel | tijd, wie, soort, feit, bewijs. Soorten in het script: `build`, `bench`, `soak`, `test`, `review`, `decision`, `waiver`, `publish`, `note`, `issue`, `field` | Script; de gids noemt `review` en `field` niet in zijn lijst | `scripts/buildledger.py:30`, `docs/guides/agent-build-and-bench.md:67` |
| Alleen toevoegen | Onder `## Log` wordt niets gewijzigd; een foute regel krijgt een nieuwe regel. Het STATUS-blok herschrijft de coördinator vóór elke publicatie | Conventie | `docs/guides/agent-build-and-bench.md:68` |
| Automatische regels | `build.py` voegt na een geslaagde build een regel toe als het ledger al bestaat; `beta_publish.py` schrijft draft, Pages, publicatie en waiver; het postscript schrijft het bericht-ID | Script, "best effort"; `OTGW_BUILD_LEDGER=0` zet het uit | `build.py:2160-2192`, `scripts/beta_publish.py:804-814`, `scripts/discord-post-build.sh:146-150` |
| Publicatiepoort | `check --for publish` eist een buildregel met githash en sha256, een benchregel op een unit, en een geldige soak- of waiverregel, gebonden aan de binary die gepubliceerd wordt | Script; `beta_publish.py` weigert zonder | `scripts/buildledger.py:422-497`, `scripts/beta_publish.py:868-873` |
| Taak en build noemen elkaar (2026-12-19) | Elke logregel van soort build, bench, soak, test, waiver of publish noemt een `TASK-NNNN` of `TASK-none: <reden>`; een taak die op Done gaat, noteert `Built in <build>` | Conventie; `scripts/status_report.py` rapporteert de gaten in een statusbord | `docs/guides/agent-build-and-bench.md:75`, `scripts/status_report.py:18-21` |
| Bewaartijd | 7 dagen na de regel `PUBLISHED`, daarna naar een jaararchief | Script, door de nachtelijke opruiming | `docs/guides/agent-build-and-bench.md:76` |

De **tweede lezing** (besluit van 2026-11-29, TASK-3172) is een alleen-lezen controle van 10 tot 15 minuten door `otgw-dev` of `otgw-architect` op de gecommitte diff, nooit op de werkboom. De acht punten: omvang, citaten, tests die de echte code aanroepen, elk pad achter een "every" of "never", versie- en taakadministratie, docs die mee moeten, projectregels, en wat niet geverifieerd is. Bevindingen heten Must, Should of Note; een Must wordt eerst hersteld, en pas daarna lopen de brede testrun en de build, één keer, op de laatste commit (`docs/guides/agent-build-and-bench.md:11-21`). Geen script controleert of er een leesbestand is; het ledger kent er wel een soort `review` voor.

### 7.3 De build: één baan, zes rijstroken

`build.bat` en `./build.sh` zijn de enige toegestane entrypoints. `python build.py`, `python flash_esp.py` en een directe `pio run` zijn verboden: een verkeerde host-Python geeft een liegende exit 0, en `pio` omzeilt de lock (`CLAUDE.md:63`). `build.bat` accepteert alleen Python 3.10 tot en met 3.13 en bootstrapt anders een portable 3.12.10 (`build.bat:17`, `build.bat:102-112`).

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  AH["assert-head.sh<br/>HEAD is the announced hash"]:::gate
  W["build.bat / build.sh<br/>venv + toolchain"]:::agent
  S["Submodule check<br/>present, and equal to the gitlink"]:::gate
  L["Machine-wide lock<br/>build.lock, wait 120 min"]:::gate
  V["Stamp githash<br/>version.h, version.hash"]:::store
  SB["Safeboot build<br/>must fit its partition"]:::gate
  FW["esp32-combo firmware<br/>+ filesystem, max 6 jobs"]:::agent
  SZ["App size check<br/>WARN 95 pct, FAIL 98 pct of app0"]:::gate
  RTC["RTC layout check<br/>ADR-239"]:::gate
  AV["App version check<br/>image carries own semver"]:::gate
  OUT["flash zip, .ino.bin,<br/>.littlefs.bin, .elf"]:::ship
  AR["Archive outside repo<br/>OTGW-build-archive"]:::store
  LGR["build line in the ledger<br/>when one is open"]:::store
  E2["exit 2<br/>submodule drift"]:::stop
  E0["exit 1<br/>before the build"]:::stop
  E3["exit 3"]:::stop
  E4["exit 4"]:::stop
  E1["exit 1"]:::stop

  AH --> W --> S --> L --> V --> SB --> FW --> SZ --> RTC --> AV --> OUT --> AR --> LGR
  AH -->|"HEAD moved"| E0
  S -->|"other commit or edits"| E2
  L -->|deadline| E3
  SB -->|"too large"| E1
  SZ -->|"above 98 pct"| E1
  RTC -->|violation| E1
  AV -->|mismatch| E4
```

| Eigenschap | Waarde | Handhaving | Bron |
|---|---|---|---|
| Gelijktijdige builds | Eén per machine, over alle sessies en worktrees | Script: lockbestand met exclusief aanmaken; een tweede build wacht en toont de houder; een lock van een dode pid wordt overgenomen | `CLAUDE.md:63`, `build.py:3423-3460` |
| Tweede zwaar slot (nieuw 2026-12-19, TASK-3590) | Naast de build mag één testsweep lopen, alleen zolang de processortijd onder 60 % en het vrije RAM boven 16 GB is; de grenzen voor commit charge blijven (starten onder 75, zwaar onder 80, hard 82) | Conventie: geen script toetst het | `CLAUDE.md:63`, `docs/guides/agent-build-and-bench.md:7` |
| Wachttijd op de lock | Standaard 120 minuten; `OTGW_BUILD_LOCK_WAIT=0` weigert direct | Script, exit 3 | `build.py:3433-3436`, `build.py:3458-3460`, `docs/guides/agent-build-and-bench.md:7` |
| Compilerjobs | Hoogstens 6 (was 4 tot 2026-12-19, Robert: "Twee slots en 6 compilerjobs"); `OTGW_BUILD_JOBS` mag alleen verlagen (S7.27) | Script (`pio_jobs()`) | `build.py:2728-2746` |
| Target op `dev` | Alleen `esp32-combo`, ook bij `HAS_*`-, platform- of `platformio.ini`-wijzigingen (directive 2026-10-29) | Conventie; `esp32-combo` is wel de default van `build.py` | `CLAUDE.md:63`, `build.py:3248-3252` |
| Vooraf | Rebase op `origin/dev`; de tweede lezing is klaar en genoemd in de slotaanvraag; build aankondigen bij de coördinator, bij start en einde | Conventie | `CLAUDE.md:63`, `docs/guides/agent-build-and-bench.md:7`, `:11` |
| Submodule-afwijking (nieuw 2026-12-21, TASK-3639) | Weigert vóór de lock als OpenTherm of SimpleTelnet op een andere commit staat dan HEAD vastlegt of gewijzigde bestanden heeft. `OTGW_SUBMODULE_DRIFT_OK=<reden>` laat een bewuste afwijking door en zet een WARNING in het log. Aanleiding: bij beta.694 stond de OpenTherm-checkout op een oude commit | Script, exit 2 | `docs/guides/agent-build-and-bench.md:95-101`, `build.py:3486-3488`, `backlog/tasks/task-3637 - Public-beta-2.0.0-beta.694.md:34` |
| Oude artefacten (TASK-2988) | De buildmap wordt per bestand geleegd; blijft een oude `.bin`, `.elf` of `.zip` staan omdat hij vergrendeld is, dan stopt de build | Script, exit 1 | `build.py:829-852` |
| Head-check (2026-11-26, TASK-3095) | Vlak vóór BUILD START `scripts/assert-head.sh <aangekondigde hash>` in de worktree waaruit gebouwd wordt. Beide kanten gaan door `rev-parse`, dus een hash van 7 en een van 9 tekens van dezelfde commit zijn gelijk | Script, exit 1 met beide volledige hashes; het aanroepen zelf is conventie | `scripts/assert-head.sh:1-10`, `docs/guides/agent-build-and-bench.md:7` |
| App-groottecheck (2026-11-16, TASK-1993) | Na het kopiëren van de app-image meet `scripts/check_app_size.py` haar tegen het slot `app0` (0x250000 = 2.424.832 bytes sinds 2026-12-03): WARN boven 95 %, FAIL boven 98 %. Een image boven het oude slot van 0x230000 geeft een extra waarschuwing, omdat hij niet past op een unit die nog niet gemigreerd is. De tijdelijke grens van 99,5 % verliep op 2026-11-29. PlatformIO zelf faalt pas bij 100 % | Script: FAIL geeft exit 1 en stopt de build. Niet in CI, want daar draait `pio run` direct | `scripts/check_app_size.py:1-47`, `build.py:99`, `build.py:155-168`, `build.py:2841-2850`, `.github/workflows/build.yml:76-77` |
| RTC-layoutcheck | Geen `RTC_NOINIT`-record in de bytes die de safeboot-updater overschrijft (ADR-239) | Script, exit 1 | `build.py:2869-2876` |
| App-versiecheck | De app-image draagt exact de semver die deze build stempelde | Script, exit 4 | `build.py:750-775`, `build.py:3643-3645` |
| Buildlog | `build/logs/build-<stempel>.log`, gekopieerd naar `build/logs/latest.log` | Script | `build.py:3495-3498`, `docs/guides/agent-build-and-bench.md:37-46` |
| Artefacten | `build/OTGW-firmware-esp32-combo-<semver>+<githash>-flash.zip` plus `.ino.bin`, `.littlefs.bin`, merged images en `.elf` | Script | `docs/guides/agent-build-and-bench.md:50-61` |
| Inhoud van de flash-zip (2026-11-19, TASK-2917) | Naast `otgw_capture.py` nu ook de `scripts/*.py` die dat script importeert; `build.py` leidt ze af uit de imports | Script | `build.py:1337-1348` |

De partitietabel is op 2026-12-03 gewijzigd (TASK-3218, ADR-316, layout `safeboot3`): `app0` ging van 0x230000 naar 0x250000 en LittleFS van 0xC0000 naar 0xA0000 (`partitions_otgw_esp32.csv:25-26`). Een unit op beta.504 of ouder heeft daarvoor één USB-migratie nodig; de publicatietekst zegt dat sinds TASK-3573 altijd, ook als de notes het vergeten (`scripts/beta_publish.py:77-79`). De wachters in het flashgereedschap staan in §7.5.

### 7.4 Git-hooks en versiebeleid: één tag per firmwarecommit

Testers herkennen hun build aan `_VERSION_PRERELEASE` en vergelijken twee builds A/B. Meerdere fixes onder één tag vernietigt dat signaal, daarom is de bump mechanisch afgedwongen (`docs/guides/versioning-policy.md:5`). De map `.githooks/` telt nog steeds vier hooks, maar er kwamen sinds 2026-11-29 zeven controles bij: `pre-commit`, `commit-msg`, `pre-push` en `post-checkout`, dat niets weigert maar een nieuwe worktree van submodules voorziet (`.githooks/post-checkout:1-11`).

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3

  GC["git commit"]:::agent
  subgraph PC["pre-commit"]
    P0["0 Gitlink guard<br/>no submodule pointer rides along"]:::gate
    P1["1 Bump check<br/>firmware path needs a new tag"]:::gate
    P1B["1b Task id check<br/>staged file shares no id"]:::gate
    P1C["1c Done gate<br/>warns only"]:::ext
    P2["2 adr-judge<br/>on, without LLM"]:::gate
    P3["3 adr-suggest<br/>off by default"]:::ext
  end
  subgraph CM["commit-msg"]
    C0["0 Register pointer<br/>subject must name it"]:::gate
    C1["1 TASK-NNN or exemption tag"]:::gate
    C1B["1b Subject time check<br/>docs adr and docs skill"]:::gate
    C2["2 Task file tracked or staged"]:::gate
  end
  GP["git push"]:::agent
  subgraph PU["pre-push"]
    Q1["1 Task id not taken on origin/dev"]:::gate
    Q2["2 Every firmware commit has its bump"]:::gate
    Q3["3 Orphaned test references<br/>warns until 2026-12-23 at the earliest"]:::ext
    Q4["4 Prototype hoisting test<br/>only for .ino and .h"]:::gate
    Q5["5 Mechanical push gate<br/>only pushes to dev"]:::gate
  end
  CIH["CI push-hygiene.yml<br/>dev and lane branches"]:::ext
  OD["origin/dev"]:::store
  R1["exit 1<br/>commit refused"]:::stop
  R2["exit 1<br/>push refused"]:::stop

  GC --> P0 --> P1 --> P1B --> P1C --> P2 --> P3 --> C0 --> C1 --> C1B --> C2 --> GP --> Q1 --> Q2 --> Q3 --> Q4 --> Q5 --> OD --> CIH
  P0 -.-> R1
  P1 -.-> R1
  P1B -.-> R1
  P2 -.-> R1
  C0 -.-> R1
  C1 -.-> R1
  C1B -.-> R1
  C2 -.-> R1
  Q1 -.-> R2
  Q2 -.-> R2
  Q4 -.-> R2
  Q5 -.-> R2
```

| Hook | Controle | Weigert wanneer | Omzeilvariabele | Bron |
|---|---|---|---|---|
| `pre-commit` 0 (nieuw 2026-12-16, TASK-3460) | Gitlink | Elke gestagede submodulepointer. Alleen een bewuste pointercommit (register, of sinds 2026-12-21 de OpenTherm-bibliotheek) zet de vrijgave. Aanleiding: een pointer schoof op 2026-12-16 twee keer ongemerkt mee | `OTGW_GITLINK_ALLOW=1`, voor die ene commit | `.githooks/pre-commit:15-30`, `.githooks/README.md:32-36` |
| `pre-commit` 1 | Bump | Een gestaged pad onder `src/OTGW-firmware/` (behalve `version.h`) of `src/libraries/` zonder een plus- en een minregel op `_VERSION_PRERELEASE` | `OTGW_BUMP_HOOK_DISABLE=1`, alleen maintainer; de weigertekst noemt hem niet meer (TASK-3306) | `.githooks/pre-commit:34-58` |
| `pre-commit` 1b (2026-11-25, TASK-3042) | Uniek taak-id | Een gestaged bestand onder `backlog/` deelt zijn id met een ander taakbestand; de `backlog` CLI weigert zo'n id als dubbelzinnig | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/pre-commit:60-75`, `scripts/check_backlog_task_ids.py:1-12` |
| `pre-commit` 1c (nieuw 2026-12-09, TASK-3332) | Done-poort | Nog niets: een taakbestand dat met een open acceptatiecriterium naar Done gaat zonder geciteerde waiverregel per criterium, geeft alleen een waarschuwing (`ENFORCE = False`). De controle kijkt naar de vorm van de waiver, niet of de woorden van Robert zijn | geen; `OTGW_DONE_GATE=enforce` dwingt weigeren af | `.githooks/pre-commit:77-92`, `scripts/check_done_gate.py:14-28`, `:37` |
| `pre-commit` 2 | `adr-judge` | Een schending van een Accepted ADR in de gestagede diff. **Sinds 2026-12-11 standaard aan**, zonder LLM (TASK-3398, Robert: "Ja, aan zonder LLM (Recommended)"); was uit sinds 2026-05-31. Ontbreekt de adr-kit-plugin of Python, dan slaat de hook de controle met een melding over | `ADR_KIT_HOOK_DISABLE=1`, niet toegestaan in lanewerk | `.githooks/pre-commit:94-149` |
| `pre-commit` 3 | `adr-suggest` | Nooit: alleen advies, en standaard uit | `ADR_KIT_SUGGEST_DISABLE` (default 1) | `.githooks/pre-commit:151-193` |
| `commit-msg` 0 (nieuw 2026-12-17, TASK-3493) | Registerpointer | Een commit verplaatst de pointer van het privé-register en het onderwerp begint niet met `docs(sat):` en noemt "register pointer" niet | `OTGW_TASK_HOOK_DISABLE=1` | `.githooks/commit-msg:39-57` |
| `commit-msg` 1 | Taakverwijzing | Een commit die `src/OTGW-firmware/`, `src/libraries/`, `docs/` of `backlog/` raakt zonder `TASK-NNN`, `[no-task]` of een van de vier `chore(...)`-voorvoegsels | `OTGW_TASK_HOOK_DISABLE=1` | `.githooks/commit-msg:59-103` |
| `commit-msg` 1b (2026-11-26, TASK-3098) | Tijd in het onderwerp | Een onderwerp dat met `docs(adr)` of `docs(skill)` begint, "Robert" of "Accepted" noemt en een tijd draagt die later is dan de auteursdatum van de commit | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/commit-msg:105-121`, `scripts/check_commit_subject_time.py:1-11`, `:19-21` |
| `commit-msg` 2 | Taakbestand | Een `TASK-NNN` waarvoor geen taakbestand getrackt of gestaged is in `backlog/tasks`, `backlog/archive/tasks` of `backlog/completed`. De weigertekst noemt sinds TASK-3095 beide uitwegen in één regel | `OTGW_TASK_HOOK_DISABLE=1` | `.githooks/commit-msg:123-159` |
| `pre-push` 1 (2026-11-26, TASK-3096) | Taak-id tegen `origin/dev` | Een taakbestand dat de push toevoegt gebruikt een id dat `origin/dev` al onder een andere bestandsnaam heeft. Aanleiding: twee worktrees kiezen hetzelfde volgende id, en een rebase draait de pre-commit-hook niet. Is `origin/dev` niet gefetcht, dan waarschuwt de hook alleen | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/pre-push:34-38`, `scripts/check_backlog_task_ids.py:14-18`, `:86-115` |
| `pre-push` 2 (nieuw 2026-12-07, TASK-3306) | Bump per commit | Een gepushte commit die firmware raakt zonder eigen `_VERSION_PRERELEASE`. Een rebase draait geen commit-hooks en kan een bump laten vallen; `bin/rebump-range.sh` herstelt zo'n reeks. Niet voor `main`, `release/*` en tags | `OTGW_BUMP_HOOK_DISABLE=1`, alleen maintainer | `.githooks/pre-push:6-9`, `:39-45`, `bin/rebump-range.sh:1-19` |
| `pre-push` 3 (nieuw 2026-12-09, TASK-3331) | Verweesde testverwijzing | Nog niets: een naam die uit `src/` verdwijnt maar nog in een test staat, geeft een waarschuwing. `REFUSE_FROM` staat op 2026-12-23, twee dagen na de peildatum. De hooktekst noemt dat de vroegste datum na akkoord van de coördinator, maar het script schakelt in de automatische stand op de datum zelf om (S7.32) | `OTGW_ORPHANREF_HOOK_DISABLE=1` | `.githooks/pre-push:10-12`, `scripts/check_orphaned_test_refs.py:28-51`, `:171` |
| `pre-push` 4 (nieuw 2026-12-17, TASK-3494) | Prototype-hoisting | Een push met een gewijzigde firmware-`.ino` of `.h` waarop `tests/test_ino_prototype_hoisting.py` faalt; die fout zag tot dan alleen de echte build | `OTGW_HOISTING_HOOK_DISABLE=1`, alleen maintainer | `.githooks/pre-push:13-15`, `:52-56` |
| `pre-push` 5 (nieuw 2026-12-19, TASK-3592) | Mechanische pushpoort, alleen naar `dev` | Een gitlink anders dan de registerpointer of de OpenTherm-bibliotheek; een lang streepje, unit-id, IPv4-adres of lokaal pad in een toegevoegde regel; `src/` of `tests/` in een commit die met `docs(` of `backlog:` begint. Een geslaagde run meldt `[push-gate] ok` | `OTGW_PREPUSH_SKIP=<reden>`, gelogd | `.githooks/pre-push:16-19`, `:57-59`, `scripts/check_push_gate.py:4-24` |

De tijdcontrole van `commit-msg` 1b hoort bij de regel van 2026-11-26 dat een tijd, datum of getal dat aan Robert of Sergeant D wordt toegeschreven letterlijk geciteerd wordt, met de tijd uit een read-back of uit `date` (`.claude/rules/discord.md:33-39`); de hook dekt daarvan alleen het commit-onderwerp.

Geen van de vier hooks kijkt of een push naar `main` gaat of een force-push is; die harde stops rusten op de instructies (`.githooks/pre-push:1-60`, `CLAUDE.md:75`). Zonder Python 3 slaat de pre-push-hook alle vijf controles over met een waarschuwing (`.githooks/pre-push:29-32`). `python scripts/push_check.py` geeft de coördinator dezelfde poort in één rapport, met afstand tot `origin/dev`, diffstat en een eindregel `OK`, `REFUSE`, `REBASE`, `NOTHING` of `ERROR` (`docs/guides/agent-build-and-bench.md:110`).

| Onderwerp | Regel | Handhaving | Bron |
|---|---|---|---|
| Wanneer bumpen | Elke commit die `src/OTGW-firmware/**` (behalve `version.h`) of `src/libraries/**` raakt | `.githooks/pre-commit` 1 en `.githooks/pre-push` 2; één bump mag een hele lane dekken als de commit in het buildledger genoemd wordt (Robert, 2026-12-02) | `docs/guides/versioning-policy.md:7-10`, `:34-44`, `CLAUDE.md:25` |
| Wanneer niet | `*.md`, `docs/**`, `backlog/**`, `.claude/**`, `scripts/**`, `bin/**`, `.githooks/**`, top-level `.py`/`.sh`/`.bat` | De hook triggert alleen op de firmwarepaden | `docs/guides/versioning-policy.md:12-16` |
| Hoe | `bin/bump-prerelease.sh`: `woord.N` wordt `woord.N+1`, alle versiebanners worden gesynchroniseerd en gestaged; nooit `--git` | Script; niet met de hand alleen `version.h` en `version.hash` stagen | `bin/bump-prerelease.sh:10-33`, `docs/guides/versioning-policy.md:25-30`, `CLAUDE.md:83` |
| Woordwissel (alpha naar beta) | Niet met het bump-script; `autoinc-semver.py --prerelease beta.1 --update-all` | Conventie | `.claude/skills/beta-release-2x/SKILL.md:211-219` |
| Build-stempel | `build.py` schrijft bij elke build githash, datum en buildnummer in `version.h` en `data/version.hash`. Dat is geen bump: terugzetten met `git checkout --` | Conventie; `discord-post-build.sh` sluit beide bestanden uit van zijn dirty-check | `build.py:698-728`, `.claude/skills/implement-next-task/SKILL.md:287-288`, `scripts/discord-post-build.sh:82-83` |
| Hooks actief | `git config core.hooksPath .githooks`; een SessionStart-hook zet het als het ontbreekt | Hook | `CLAUDE.md:25`, `.claude/settings.json:37` |
| Stand op de peildatum | `_VERSION_PRERELEASE` `beta.706`, `_SEMVER_FULL` `2.0.0-beta.706+a82c150`, build 8329 (was `beta.503`) | n.v.t. | `src/OTGW-firmware/version.h:8-16` |

Elke poort heeft een eigen host-test in `tests/`. Uit de vorige periode zijn dat onder meer `test_app_size_check.py`, `test_assert_head.py`, `test_backlog_task_id_check.py`, `test_backlog_prepush_task_id.py` en `test_commit_subject_time.py`. Sinds 2026-11-29 kwamen erbij: `test_buildledger.py`, `test_done_gate.py` (met twee aanvullende bestanden), `test_prepush_bump_check.py`, `test_check_orphaned_test_refs.py`, `test_check_ino_hoisting_pre_push.py`, `test_push_gate.py`, `test_push_hygiene.py`, `test_push_check.py`, `test_commit_msg_register_pointer.py`, `test_submodule_drift.py`, `test_check_pages_release.py`, `test_rebump_range.py`, `test_restack.py` en `test_status_report.py`; `beta_publish.py` heeft er nu zes (`.githooks/README.md:30-46`; bestandsnamen in `tests/`).

### 7.5 De bench: alleen de bench-tester flasht, de NAS meet

Sinds de directive van 2026-11-11 flasht alleen `otgw-bench-tester`, over USB of OTA; hij beheert alle hardware-units, kiest de tests, legt het bewijs vast en vinkt de bench-AC's af (`CLAUDE.md:23`). De ontwikkelaar vraagt de run aan met githash, absoluut artefactpad, het te testen gedrag en het ledgerbestand, en bij een bug de reproductie op de oude code. Sinds 2026-12-16 gaat dat verzoek rechtstreeks naar de bench-tester met een kopie aan de coördinator (`docs/guides/agent-build-and-bench.md:122`); het kernblok zegt nog "through the coordinator" (`CLAUDE.md:23`, `:64`; S7.25). Hij bouwt in die worktree niet opnieuw tot de flash bevestigd is (`docs/guides/agent-build-and-bench.md:9`). Een groene CI-build van een `lane/**`-branch die de coördinator als kandidaat aanmerkt, mag de bench-tester sinds dezelfde dag flashen zonder tussenkomst; de CI-workflow die zo'n artefact maakt, bestaat op `dev` nog niet (`docs/guides/agent-build-and-bench.md:123`; S7.30). Sinds 2026-11-21 lopen alle metingen tegen een unit als jobs op de NAS en niet meer op de laptop; de laptop doet builds, host-tests, USB-flashes en coördinatie (`docs/guides/agent-build-and-bench.md:181-186`).

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f

  subgraph LAP["Laptop - builds, flashes, coordination"]
    DEV["Developer session<br/>build + bench request"]:::agent
    CO["Coordinator"]:::agent
    BT["otgw-bench-tester<br/>the only one that flashes"]:::agent
    OF["ota_flash.py<br/>layout check first"]:::gate
  end
  subgraph UNITS["Bench units"]
    U63["Classic bench unit<br/>S3 Mini and PIC, beta soak"]:::store
    U61["OT-Direct bench unit"]:::store
  end
  subgraph NAS["Bench NAS - all measurements"]
    BS["bench.sh jobs<br/>tel, info, health, snap, mqtt"]:::gate
    UI["uicheck.sh<br/>pinned Chromium image"]:::gate
    MQ["otgw-bench-mqtt<br/>bench broker"]:::store
    RUN["runs folder<br/>logs + SHA256SUMS"]:::store
  end
  EV["OTGW-field-data<br/>evidence outside the repo"]:::ext
  RF["REFUSED<br/>wrong partition table,<br/>safeboot only, settings changed"]:::stop

  DEV -->|"githash, path, behaviour, ledger file"| BT --> OF
  DEV -.->|"copy, and the push slot"| CO
  BT -->|"bench and soak lines"| LG[("Build ledger")]:::store
  OF -->|"safeboot, then /update"| U63
  OF --> U61
  OF -.-> RF
  BT -->|"ssh, start run"| BS
  BT --> UI
  BS -->|"telnet, REST"| U63
  UI -->|"CDP over HTTP"| U61
  U63 -->|MQTT| MQ
  U61 -->|MQTT| MQ
  BS --> RUN
  UI --> RUN
  RUN -->|"tar + checksums"| EV
  BT -->|"PASS, bench ACs ticked"| CO
```

| Aspect | Inhoud | Bron |
|---|---|---|
| Route | Eerst WiFi-OTA; USB alleen als OTA niet kan, en dan `flash_otgw.bat --board esp32 --migrate --host <ip>` | `CLAUDE.md:64`, `docs/guides/agent-build-and-bench.md:124-128`, `:148-151` |
| Volgorde in `scripts/ota_flash.py` | Weigeren als alleen de safeboot-updater antwoordt, de images en de partitie-indeling controleren, settings lezen, `POST /safeboot`, app-upload naar de `/update` van de safeboot-updater, wachten tot 35 s na de eerste reactie van de nieuwe app, filesystem naar `/update?cmd=100`, settings vergelijken. Sinds TASK-3141 vijf uploadpogingen met oplopende pauze, waarbij het script tussendoor kijkt of de nieuwe app al draait; na afloop vergelijkt het versie en githash met de bestandsnaam en faalt als een ander image draait | `scripts/ota_flash.py:1-25`, `scripts/ota_flash.py:126-131`, `:295-306`, `:422-467`, `scripts/ota_flash.py:485-522` |
| Indelingscheck (2026-11-27, ADR-298, met `safeboot3` van ADR-316) | `check_layout()` leest `partition_layout` en `partition_layout_expected` uit `device/info` en weigert vóór er iets verstuurd is: een unit op een andere tabel dan de firmware verwacht, een app-image met een marker voor een andere tabel, of een filesystem-image van de verkeerde grootte. Oudere firmware zonder die velden: terugval op `LittleFSsize`; zonder velden gaat de run door | `scripts/ota_flash.py:214-276` |
| Wachters buiten `ota_flash.py` (2026-11-27, TASK-3128, TASK-2980) | De firmware meldt in `device/info` haar tabel en draagt de marker `otgw-layout=` in de image; de `/update`-pagina blokkeert een image voor een andere tabel. De firmware weigert een filesystem-OTA zonder `size=`, te groot of kleiner dan de LittleFS-partitie vóór `LittleFS.end()`. `flash_otgw.bat` en `flash_otgw.sh --update` lezen over USB de tabel van de unit en weigeren bij een andere indeling; `flash_esp.py` kan de tabel niet lezen en weigert app- of filesystem-images zonder partitietabel | `src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h:124-150`, `:689-710`, `src/OTGW-firmware/webui/update.html:426-428`, `:936-937`, `flash_otgw.bat:597-627`, `flash_otgw.sh:688-702`, `flash_esp.py:593-613` |
| `flash_otgw.sh --update` (2026-11-19, TASK-2028) | Ook op Linux en macOS een USB-update zonder erase, met `--app` en `--fs`, zoals `flash_otgw.bat` | `flash_otgw.sh:106`, `flash_otgw.sh:166-173` |
| Overige weigeringen van het script | Exit 3 als alleen de safeboot-updater antwoordt (er wordt niets geflasht), weigering vooraf bij een ontbrekende of lege image, exit 2 als de settings na afloop verschillen | `scripts/ota_flash.py:37-39`, `scripts/ota_flash.py:176-184`, `scripts/ota_flash.py:494-498`, `scripts/ota_flash.py:518-522` |
| Controle | Het apparaat meldt de githash van de build; daarna `scripts/bench_check.py` of zelfgekozen tests, met een transcript als bewijs | `docs/guides/agent-build-and-bench.md:9`, `docs/guides/bench-check.md:3-15` |
| Verboden | Een merged image over WiFi; `--update --fs` over USB; PIC-firmware over WiFi via OTmonitor | `docs/guides/agent-build-and-bench.md:147`, `docs/guides/agent-build-and-bench.md:151`, `CLAUDE.md:64` |
| Benchunits | De Classic-benchunit met PIC draagt de beta-soak; daarnaast is er een OT-Direct-benchunit; beide staan op de bench-broker. De gids maakt op 2026-12-11 duidelijk dat de OT-Direct-benchunit (een OTGW32 zonder PSRAM) dezelfde unit is op een nieuw adres, en geen extra unit (vergelijk S11.18). Adressen laat dit document weg. Het overzicht van adressen en poorten staat volgens de tweede-machinegids in het sessiegeheugen van de werkplek (zie S7.19) | `.claude/skills/beta-release-2x/SKILL.md:64-66`, `docs/guides/agent-build-and-bench.md:223`, `tools/bench/ot-boiler-sim/README.md:93`, `docs/guides/second-machine-setup.md:42-46` |

De NAS-bench (sinds 2026-11-21, TASK-2985, TASK-2986, TASK-2990). De tools staan in `scripts/nas-bench/` en worden naar de NAS gekopieerd; daar draait Python 3.8, dus alleen de standaardbibliotheek (`docs/guides/agent-build-and-bench.md:188-190`).

| Onderdeel | Wat het doet | Regel of weigering | Bron |
|---|---|---|---|
| `bench.sh start <run> <ip> <min> <job>...` | Start een run die een herstart van de laptop overleeft, met jobs `tel` (telnetlogger), `info:<s>`, `health:<s>`, `snap:<s>` (REST-pollers) en `mqtt:<topic>` | Eén telnetlogger per unit: een tweede lopende run op hetzelfde adres wordt geweigerd (exit 2) | `scripts/nas-bench/bench.sh:1-33`, `docs/guides/agent-build-and-bench.md:192-212` |
| Soaks en reruns | Beta-soak en A/B-armen zijn `bench.sh`-runs, met minstens een `info:10`-poller | Tijdens een heapmeting is niets anders met de unit verbonden; de controle daarvan gaat in de notities van de run | `docs/guides/agent-build-and-bench.md:213-218` |
| Meetdiscipline bij A/B-armen | Elke arm begint met een verse boot, die de `hd_dip_*`-momentopname terugzet; `hd_min_free_heap` is het laagterecord sinds de boot en is niet terug te zetten | Wie A/B-runs over 2026-11-21 heen vergelijkt, noemt de broker: vóór die datum gebruikten de benchunits een andere broker, en een andere broker geeft andere ACK-tijden | `docs/guides/agent-build-and-bench.md:215-217`, `docs/guides/agent-build-and-bench.md:232-234` |
| Bench-broker `otgw-bench-mqtt` | Een vaste MQTT-broker op de NAS voor de bench-units. Hij draait altijd, `otgw-bench-tester` is eigenaar en niemand stopt, verwijdert of herbouwt hem (Robert, 2026-12-11, TASK-3417). Zo blijven hun retained discovery- en testtopics buiten de productie-Home Assistant. De `mqtt`-job volgt de broker die de unit zelf gebruikt (`mqttcfg.py` leest hem uit `/settings.ini`) | Het wachtwoord gaat via een tijdelijk bestand dat `bench.sh` direct na de start verwijdert | `docs/guides/agent-build-and-bench.md:219-234`, `scripts/nas-bench/bench.sh:22-29` |
| `uicheck.sh <run> <unit-ip> ui/<script>.mjs` | Draait één CDP-script per run in een vastgepind Chromium-image; uitvoer `facts.json`, screenshots en logs | Geen headless Chrome tegen de units vanaf de laptop; IP, hostnaam en MAC worden vóór elke screenshot uit de DOM gehaald | `docs/guides/agent-build-and-bench.md:236-249` |
| Analysehulpjes | `satduty.py` toetst de PWM-duty in SATTICK-regels, `count_flips.py` telt de wissels tussen PWM en continu per vlam, `check_pid_formulas.py` controleert de afronding van kp, ki, kd en de PID-uitvoer op `sat/status`-samples, `satcount.py` telt de SAT-topics na een commando en `mqttrtt.py` meet de rondgang van een MQTT-commando tot de bijbehorende state. Daarnaast staan er 18 CDP-scripts in `scripts/nas-bench/ui/` | `mqttrtt.py` gebruikt één verbinding en één klok voor beide kanten. Een commando timen met `docker run mosquitto_pub` mag niet: de containerstart kost ongeveer een minuut | `scripts/nas-bench/satduty.py:2`, `scripts/nas-bench/count_flips.py:2`, `scripts/nas-bench/check_pid_formulas.py:2`, `scripts/nas-bench/satcount.py:1`, `scripts/nas-bench/mqttrtt.py:2-6`, `docs/guides/agent-build-and-bench.md:258-265` |
| Bewijs | Een afgeronde run krijgt `SHA256SUMS` en gaat als tar naar de map `OTGW-field-data`, buiten de repo | Conventie; sinds 2026-12-04 staat achter elk getal in een ledgerregel `issue` of `soak` een bestand of `file:line`, geen kale map | `docs/guides/agent-build-and-bench.md:251-256`, `:74` |
| Start en oordeel van een run (retro 2026-12-04) | Een NAS-run geldt pas als gestart als zijn eerste gegevensregel is teruggelezen, met de tijd uit het eigen runlog. Elk PASS- of FAIL-patroon draait eerst tegen één goede en één slechte bootopname | Conventie; de gids zegt dat er nog geen script of testset voor is | `docs/guides/agent-build-and-bench.md:267-271` |
| Soak-preflight (2026-11-26, TASK-3094; aangescherpt 2026-12-11) | Vóór de soakklok start controleert de bench-tester met `soak_mqtt_preflight.py` (buiten de repo) dat elke unit `mqttconnected=true` meldt en op de bench-broker staat, niet op de productiebroker, en zet het resultaat in het buildledger | Een soak zonder die regel is geen bewijs. Minstens 99 % van de health-samples moet `mqttconnected` true tonen, anders faalt de soak. Aanleiding: de nachtsoak van 25 op 26 november had 0 van 247 samples verbonden | `docs/guides/agent-build-and-bench.md:167`, `.claude/skills/beta-release-2x/SKILL.md:268` |

**REST-grens meten** (2026-11-26, TASK-3091). `scripts/loadtest_sweep.py --restcap` houdt de aangeboden last vast en zet per arm de REST-grens via de runtime-override `restcap` van een prerelease-build (standaard 2 tot 8). Per herhaling legt het 503's, latentie, de heaptellers van het apparaat en het overleven van MQTT en WS vast. De arm met N=2 loopt tussen alle andere armen door en er is een controle-arm zonder last, zodat langzame drift niet aan een N wordt toegeschreven. Een reboot, een heapbodem of een grens die niet terugleest beëindigt de arm; aan het eind gaat de grens terug naar 2. Op een stabiele build faalt het teruglezen van de grens (`scripts/loadtest_sweep.py:35-50`). ADR-300 noemt de beslisregel van TASK-3091 als referentie (`docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:300`).

**Soakniveaus.** Per taak 15 minuten op de bench; 60 minuten op de releasebuild van een publieke beta (`.claude/skills/beta-release-2x/SKILL.md:68-71`). Op 2026-12-16 kwamen er twee regels bij. **Klasse small**: 15 minuten volstaat als de build alleen in web-UI-bestanden, docs, tests en vertalingen verschilt van de laatste build met een volle soak, maar nooit voor de binary die publiek gaat (`:72-84`). **Plafond**: geen enkele validatierun op de bench duurt langer dan 60 minuten, ook niet voor de stabiele kandidaat; wat langer moet, wordt gelezen uit de telemetrie van testers als veldregel (`:85-88`; Robert: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry"). `/release-2x` eist nog een run van meer dan 24 uur (S7.28).

Een definitiebestand voor `otgw-bench-tester` is niet gevonden in de repo; `.claude/agents/` bevat alleen `otgw-device-verify.md` (zie S7.10).

### 7.6 Push, zip en ledger

Na het OK van de bench-tester en een slot van de coördinator volgen push, zip-post, verslag en ledgerregel, in die volgorde (`docs/guides/agent-build-and-bench.md:9`, `:122`). Een rebase vóór de push betekent een nieuwe build vanaf de gerebasede HEAD, omdat het postscript een zip weigert waarvan de githash niet HEAD is; die build krijgt een nieuwe regel in het buildledger, en de bench-tester flasht en controleert die zip opnieuw (`docs/guides/agent-build-and-bench.md:9`). De Discord-kant van deze stap (wie wat in welk kanaal zegt) staat in hoofdstuk 6; hier alleen het pijplijndeel.

| Onderdeel | Wat het doet | Bron |
|---|---|---|
| `.githooks/pre-push` | Vijf controles vóór de push (§7.4) | `.githooks/pre-push:1-60` |
| `scripts/restack.py`, `bin/rebump-range.sh` (nieuw 2026-12) | Lanecommits op een nieuwe basis zetten zonder `git add -A`, en elke firmwarecommit daarna weer een eigen bump geven | `docs/guides/worktrees.md:20`, `bin/rebump-range.sh:1-19` |
| `scripts/discord-post-build.sh` | Post de flash-zip via een webhook in #alpha-testing. Uploadt onder een naam met `_` omdat Discord de `+` laat vallen, en controleert de bijlagegrootte in het antwoord. Schrijft daarna een regel `publish` in het buildledger | `scripts/discord-post-build.sh:92-150` |
| `published-tags.txt`, `published-posts.tsv` | Machinebrede lijst van geposte tags en het postlogboek (tijd, tag, build, message-id, `-m`-tekst); de volgordecontrole loopt per core | `scripts/discord-post-build.sh:63-80`, `scripts/discord-post-build.sh:140-145` |
| Gedeelde build | Taken die tegelijk klaar zijn mogen één build delen; elk gedrag wordt apart gebencht en de `-m`-tekst noemt elke gedekte tag | `docs/guides/agent-build-and-bench.md:9`, `.claude/rules/discord.md:20` |
| Alpha-ledger | De coördinator houdt `.claude/alpha-build-ledger.local.md` bij (gitignored) en post het verslag in gewone taal | `.claude/rules/discord.md:21-22` |
| `scripts/alpha_ledger.py` | Bouwt de ledger opnieuw op uit de bump-commits op `origin/dev` plus de twee lokale bestanden; toont per tag gepost of gedekt | `scripts/alpha_ledger.py:1-17` |
| Lane afsluiten | `git fetch --prune`, met `git cherry origin/dev <branch>` bewijzen dat het werk geland is, lane-branch en worktree verwijderen | `CLAUDE.md:26`, `docs/guides/worktrees.md:15-21` |

### 7.7 CI op GitHub: vangnet, geen releasemechanisme

Het werk landt op `dev` door directe push, niet via een PR. Daarom draaien `build.yml` en `evaluate.yml` sinds TASK-1626 (2026-11-05) ook op een push naar `dev` (`.github/workflows/build.yml:18-27`, `.github/workflows/evaluate.yml:12-15`). CI publiceert niets: de 2.x-builds en -assets komen van de werkplek (`CLAUDE.md:79`). De map `.github/workflows/` telt negen workflows; nieuw sinds 2026-11-29 is `push-hygiene.yml`, de eerste die ook op `lane/**` draait.

| Workflow | Push naar `dev` | Pull request | Overig | Wat het doet | Bron |
|---|---|---|---|---|---|
| `build.yml` | Ja, behalve docs-only (`docs/**`, `backlog/**`, `.claude/**`, `**/*.md`) | Ja, naar `dev`, `1.4.*`, `1.5.*`, `feature-dev-*`, `release/**` | | Compileert alleen `esp32-combo` (TASK-1929, 2026-11-14: "Just build combo.") | `.github/workflows/build.yml:6-27`, `.github/workflows/build.yml:37` |
| `push-hygiene.yml` (nieuw 2026-12-16, TASK-3460) | Ja, altijd; ook op `lane/**` | Nee | | Leest de toegevoegde regels van de push: lange streepjes, gitlinks, oude unit-id's, IPv4-adressen en de bump per commit. Kijkt pas na de push; de handmatige controle van de coördinator blijft tot Robert zegt dat ze weg mag | `.github/workflows/push-hygiene.yml:3-12`, `:50-51`, `docs/guides/pr-checklist.md:109` |
| `evaluate.yml` | Ja, altijd | Ja, dezelfde branches | | `evaluate.py --quick` | `.github/workflows/evaluate.yml:3-15`, `.github/workflows/evaluate.yml:31-34` |
| `adr-governance.yml` | Ja, bij wijzigingen in `docs/adr/**` of de governance-scripts | Ja, idem | | Lint en index-check van de ADR's, plus `tests/test_adr_governance.py` | `.github/workflows/adr-governance.yml:11-33`, `.github/workflows/adr-governance.yml:53-60` |
| `claude-code-review.yml` | Nee | Ja, niet op forks | | Claude-review op de PR | `.github/workflows/claude-code-review.yml:3-20` |
| `claude.yml` | Nee | Via commentaar of review | `@claude` in een nieuw of toegewezen issue, of in issue-, PR- of reviewcommentaar | Claude Code op verzoek | `.github/workflows/claude.yml:3-19` |
| `dependency-scan.yml` | Nee | Ja, bij `platformio.ini` | Wekelijks, maandag 06:00 UTC, en handmatig | Niet-blokkerende scan | `.github/workflows/dependency-scan.yml:3-28` |
| `trigger-copilot-agent.yml` | Nee | Nee | Handmatig | Maakt een issue voor de Copilot coding agent | `.github/workflows/trigger-copilot-agent.yml:3-30` |
| `webui-chrome-leak.yml` (2026-11-16, TASK-1744) | Nee | Nee | Alleen handmatig, op een op te geven ref | Draait twee web-UI-tests onder Node 22 en faalt als er daarna meer Chrome-processen leven dan ervoor | `.github/workflows/webui-chrome-leak.yml:1-12`, `.github/workflows/webui-chrome-leak.yml:26-29`, `.github/workflows/webui-chrome-leak.yml:35-56` |

Wat CI automatisch aan tests draait, is beperkt. Bij een push of PR lopen de compilatie, `evaluate.py --quick`, bij een push de hygiënecontrole en, alleen als ADR-bestanden wijzigen, `tests/test_adr_governance.py` (`.github/workflows/adr-governance.yml:60`). De overige Python-tests, de web-UI-tests en de host-harnassen draaien buiten CI met `python scripts/run_tests.py`; hoofdstuk 12 geeft de aantallen (`scripts/run_tests.py:8-13`, `CLAUDE.md:27`). Enkele lokale poorten ontbreken in CI: `pio run` loopt daar direct, buiten de machine-lock en zonder de app-grootte- en RTC-check van `build.py` (`.github/workflows/build.yml:76-77`, `build.py:2841-2850`, `build.py:2869-2876`). Een proef om de volledige build met `build.sh` in CI te draaien slaagde op 2026-12-12 twee keer (ongeveer 5 minuten, alle 13 bestanden), maar de workflow staat niet op `dev` (`backlog/tasks/task-3435 - CI-builds-esp32-combo-fully-via-build.py-proof-run-on-a-throwaway-branch.md`, In Progress). CI initialiseert alleen de submodules OpenTherm en SimpleTelnet (`.github/workflows/build.yml:43-50`).

Op een machine zonder g++ slaat `run_tests.py` de C++-tests over; sinds TASK-3538 zegt hij dat luid en met aantallen, en `--require-cxx` maakt er een fout van. Vóór elke beta hoort daarom `scripts/host_cpp_sweep.py` te draaien, één harnas tegelijk in WSL (TASK-3614, `.claude/skills/beta-release-2x/SKILL.md:230`, `docs/guides/agent-build-and-bench.md:115-118`); bij beta.694 is dat overgeslagen wegens een volle machine (`task-3637:30`). De host-harnassen in `test/host` bouwen sinds TASK-3020 (2026-11-21) ook met g++ of clang++ op een andere host dan Windows, voorlopig alleen met `--host-gxx` of `OTGW_HOST_GXX=1`, tot de run op de NAS voor alle harnassen groen is; de eerste NAS-baseline in het image `otgw-bench-py312-gxx` had 62 falende bestanden (`scripts/run_tests.py:242-243`, `scripts/run_tests.py:263-272`, `backlog/tasks/task-3020 - Host-tests-make-the-C-test-harnesses-build-and-pass-with-g-musl-Alpine-so-the-NAS-full-suite-runs-them.md:22`). Wat er gebeurt als CI rood wordt op een al gepushte commit (wie het ziet, wie terugdraait) is niet gevonden in de repo.

### 7.8 Vier producten, drie lijnen

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  DEV["dev<br/>2.x, ESP32-S3"]:::store
  R2["release/2.x<br/>stable 2.x line<br/>not created yet"]:::ext
  L1["otgw-1.x.x<br/>1.x, ESP8266"]:::store
  MAIN["main<br/>latest public release"]:::store

  A["Alpha zip<br/>every firmware commit"]:::ship
  B["Public beta 2.x<br/>GitHub prerelease"]:::ship
  S["Stable 2.x<br/>none published yet"]:::ext
  O["1.x beta and stable<br/>from the 1.x worktree"]:::ship
  PG["gh-pages<br/>in-app update manifest"]:::store

  G1["Bench OK<br/>+ post script"]:::gate
  G2["Standing permission<br/>trains 08:00, 13:00, 18:00<br/>1 per 3 h, 07:00-22:00<br/>60 min soak, ledger check"]:::gate
  G3["Gate TASK-1740<br/>per-action yes, 3 checkpoints"]:::stop
  G4["Per-action yes<br/>skill in 1.x worktree"]:::stop

  DEV --> G1 --> A
  DEV --> G2 --> B
  G2 -->|"beta_publish.py"| PG
  DEV -->|"ff-only to tested commit"| R2
  R2 --> G3 --> S
  R2 -.->|"docs by cherry-pick -x"| DEV
  L1 --> G4 --> O
  L1 -->|"release flow only"| MAIN
```

| Product | Lijn en tag | Skill | Wie start | Poorten | Kanaal | Bron |
|---|---|---|---|---|---|---|
| Alpha-zip | `dev`, elke `2.0.0-beta.N`-bump van een firmwaretaak | skillstap 9 van `/implement-next-task` | De pushende sessie | Bench-OK, weigeringen van het postscript | #alpha-testing (webhook) | `.claude/skills/beta-release-2x/SKILL.md:62-64`, `.claude/rules/discord.md:18-22` |
| Publieke 2.x-beta | `dev`, annotated tag `v2.0.0-beta.N`, GitHub-prerelease met `--latest=false` | `/beta-release-2x`, publicatiestappen ook via `scripts/beta_publish.py` | De coördinator zelf, op staande toestemming (Robert, 2026-11-14) | Hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00, met een trein op 08:00, 13:00 of 18:00 (nieuw 2026-12-16); 60 minuten soak op de Classic-benchunit met MQTT verbonden, een kortere soak alleen met Roberts geciteerde woorden (S7.26); `buildledger.py check --for publish`; draft eerst; Pages-controle PASS | GitHub Releases, GitHub Pages, #beta-testing | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:49-88`, `:274`, `:315-344`, `.claude/skills/beta-release-2x/SKILL.md:97-110`, `.claude/skills/beta-release-2x/SKILL.md:503-505` |
| Stabiele 2.x | `release/2.x`, tag `v<v>` | `/release-2x` (`disable-model-invocation: true`) | Robert, met een ja per actie via DM | Drie checkpoints; lange run van meer dan 24 uur op de finale kandidaat, captureruns op Windows en Linux (macOS is door Robert vervallen verklaard in TASK-1740); push- en buildfreeze; bench minimaal 30 minuten; buildledger; een push van de Pages-branch is een aparte harde stop | GitHub Releases, #nederlandse-ondersteuning, #english-support, #beta-testing | `.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/release-2x/SKILL.md:43-74`, `.claude/skills/release-2x/SKILL.md:168-174`, `:199-206`, `.claude/skills/release-2x/SKILL.md:217-228` |
| 1.x beta en stabiel | `otgw-1.x.x`, stabiel naar `main` | `/beta-prerelease`, `/release` (in de `dev`-tree alleen doorverwijzingen) | Robert | De gezaghebbende skill staat in de `otgw-1.x.x`-worktree; nooit vanuit `dev` | Volgens de 1.x-skill (buiten deze checkout) | `CLAUDE.md:79`, `.claude/skills/release/SKILL.md:25-38`, `.claude/skills/beta-prerelease/SKILL.md:33-36` |

Stand van de lijnen op de peildatum:

- **Alpha en beta.** Van `beta.503` naar `beta.706`, met 16 publieke beta-tags sinds 2026-11-29; de nieuwste is `v2.0.0-beta.706` van 2026-12-21. In totaal staan er 63 publieke 2.x-beta-tags (`git for-each-ref refs/tags`).
- **Stabiele 2.x: nog niet uitgebracht.** Er bestaat geen tag `v2.0.0` en geen branch `release/2.x` (`git branch -a`, `git tag`); `/release-2x` is dus nog nooit gedraaid. De poort is sinds 2026-11-16 TASK-1740 (`docs/process/directive-changelog.md:30`). Die taak staat op To Do en kreeg op 2026-12-10 en daarna een nieuwe tekst met tien criteria, waarvan er geen is afgevinkt: geheugen en 503-fouten, het updatepad, een volledige testronde, de hoge SAT-taken, telemetrie, een soak van 60 minuten op beide benchunits, een veldregel over 24 uur per testerunit en Roberts akkoord. 2.0.0 verschijnt straks als stabiel maar niet als GitHub "Latest", tot het oude 1.x-flashgereedschap is aangepast (`backlog/tasks/task-1740 - 2.0.0-stable-release-readiness-gate-Robert-2026-11-08-replaces-the-4-Nov-TASK-1412-gate-for-stable.md:6`, `:23-31`, `:36-45`).
- **`release/2.x`** krijgt straks alleen een fast-forward naar een geteste `dev`-commit, cherry-picks, de productie-commit en doc-fixes (`.claude/skills/release-2x/SKILL.md:33-36`). Het wordt nooit geforce-pusht en nooit als geheel teruggemerged naar `dev`, omdat de productie-commit `_VERSION_PRERELEASE` uitcommentarieert; de release-docs gaan per cherry-pick terug (`CLAUDE.md:75`, `.claude/skills/release-2x/SKILL.md:234-241`).
- **De stabiele flow.** Nieuw zijn het buildledger en stap 4b: `scripts/release_stable_manifest.py` schrijft en controleert het Pages-manifest lokaal, zonder te pushen (`.claude/skills/release-2x/SKILL.md:55`, `:179`, `:199-206`). Verder geldt een optionele droogloop (Phase 3b): de productie-commit lokaal bouwen en benchen vóór Roberts akkoord, en daarna exact die commit publiceren met een sha256-vergelijking (`.claude/skills/release-2x/SKILL.md:142-148`). `CONTRIBUTORS.md` wordt bij elke publieke stabiele release bijgewerkt (`.claude/skills/release-2x/SKILL.md:107`). De skill noemt het aantal units van de lange run nog een open vraag en valt terug op 24 uur op een Classic (`.claude/skills/release-2x/SKILL.md:59-64`); Robert heeft dat op 2026-12-16 vervangen door 60 minuten op de bench plus telemetrie (S7.28).
- **Geen losse images meer als release-asset** (sinds 2026-11-27, TASK-3116). Een 2.x-release uploadt de flash-zip, de merged image, de `.elf`, de safeboot-image en `SHA256SUMS`; de losse `.ino.bin` en `.littlefs.bin` blijven in de zip. De capturetools gaan sinds 2026-12-10 juist wel los mee, elk gelijk aan het bestand in de zip (`.claude/skills/beta-release-2x/SKILL.md:291-294`). Reden voor het eerste: een oud 1.x-flashgereedschap pakt zulke assets op naam op en schrijft ze naar een ESP8266 (`.claude/skills/beta-release-2x/SKILL.md:283-289`, `.claude/skills/release-2x/SKILL.md:187-190`, `scripts/beta_publish.py:214-233`).
- **`main`** is altijd de laatste publieke release en blijft de stabiele 1.x-lijn tot 1.x end-of-life is. Elke push vraagt een bevestiging per keer; force-push naar `main` is verboden (`CLAUDE.md:75`, `.claude/skills/release-2x/SKILL.md:27`). De nieuwste stabiele 1.x-tag is `v1.7.11` van 2026-12-04; `v1.8.0-beta.1` volgde op 2026-12-18 (`git for-each-ref refs/tags`).
- **1.x en CI.** De 1.x-beta's worden door CI gebouwd met `beta-prerelease.yml`; dat workflowbestand staat niet in deze `dev`-checkout (`.claude/skills/beta-release-2x/SKILL.md:26`).
- **Documentatie.** `/update-docs-2x` draait los of in release-mode vanuit beide 2.x-skills en levert dan een bestandslijst zonder commit; `/update-docs` hoort bij 1.x (`.claude/skills/update-docs-2x/SKILL.md:9-15`, `.claude/skills/beta-release-2x/SKILL.md:205-207`, `.claude/skills/update-docs-2x/SKILL.md:296`). Haar OTGW32-controles lopen achter op de regel van 2026-11-27 (S7.23). De regel stond tot 2026-12-11 ook in CLAUDE.md, maar viel daar weg bij het instructiedieet.
- **De OTGW32 in releaseteksten** (sinds 2026-11-27). De notes noemen de twee ondersteunde hardwareconfiguraties bij naam; een Discord-aankondiging van de hardwarelancering blijft uit tot Robert dat zegt (`.claude/skills/beta-release-2x/SKILL.md:40-43`, `.claude/skills/beta-release-2x/SKILL.md:174-179`).

### 7.9 Het beta-ritme als tijdlijn

De regel die nu geldt: een publieke beta mag tussen 07:00 en 22:00 gepubliceerd worden, hoogstens één per 3 uur (Robert, 2026-11-27), en alleen met een kandidaat die zijn soak van 60 minuten heeft afgerond; een venster zonder gesoakte kandidaat vervalt. Sinds 2026-12-16 rijdt daarbinnen een **release train** met drie vaste tijden, 08:00, 13:00 en 18:00: een kandidaat die op dat moment klaar is gaat mee, een andere wacht op de volgende en wordt nooit "op eigen gelegenheid" laat gepubliceerd. Een urgente trein buiten die tijden roept Robert uit, of de coördinator bij een defect dat gebruikers raakt, met het bewijs in de notes en binnen hetzelfde venster en dezelfde tussentijd. T is de vertrektijd van de trein (`.claude/skills/beta-release-2x/SKILL.md:50-62`, `CLAUDE.md:18`). De soak draait op de release-build zelf, zodat het einde van de soak het publicatiemoment is, en er is geen `dev`-freeze: alleen de benchunit wordt vastgehouden, van de flash tot het oordeel (`.claude/skills/beta-release-2x/SKILL.md:111-116`, `.claude/skills/beta-release-2x/SKILL.md:131-134`). De reden voor 60 minuten is dat de run voorbij een uptime van 3600 seconden moet komen, omdat het uurblok in de firmware pas dan draait (`.claude/skills/beta-release-2x/SKILL.md:91-93`).

```mermaid
timeline
  title Public beta rhythm, rules in force over time
  2026-11-02 : One public beta per 12 hours : Two fixed slots per day
  2026-11-03 : Soak lowered from 8 hours to 1 hour
  2026-11-14 : Standing permission, coordinator runs the beta itself
  2026-11-15 : Compose shortly before the slot : Soak on the release build : No dev freeze
  2026-11-25 : Four daily slots, then hourly slots : Three soak levels 15 min, 60 min, over 24 h
  2026-11-26 : MQTT preflight and 99 percent rule : beta_publish.py publishes beta.451
  2026-11-27 : One per 3 hours inside the day window : Plain-language notes : No loose image assets : Messages to requesters and SAT designer
  2026-11-29 : Build ledger is the only evidence
  2026-12-10 : Pages manifest pushed with every beta : Capture tools as loose assets
  2026-12-16 : Release train at 08, 13 and 18 h : 60 min cap for every bench run : Class small, never for a public binary
  2026-12-21 : First soak waiver, 15 min for beta.694
```

De tussenstappen van 2026-11-25 (vier dagslots, daarna uurslots) zijn vervangen door het 3-uursvenster (`.claude/skills/beta-release-2x/SKILL.md:50-52`, `docs/process/directive-changelog.md:42`).

```mermaid
sequenceDiagram
  autonumber
  participant CM as Comms session
  participant CO as Coordinator
  participant BU as Build on workstation
  participant BT as Bench-tester
  participant U as Classic bench unit
  participant NAS as NAS jobs and broker
  participant GH as GitHub
  participant DC as Discord

  Note over CM: All day - keep notes draft and post draft current
  Note over CO: T-75 - standing permission, no per-release question
  CO->>GH: Push candidate commit with release docs to dev
  CO-->>CM: Release commit id to peers, no freeze
  Note over BU: T-70 to T-62
  CO->>CO: Open the build ledger
  CO->>BU: Build esp32-combo from that commit
  BU-->>CO: SUCCESS line and fresh artifacts
  Note over BT: T-62
  CO->>BT: Bench request with githash and artifact path
  BT->>U: Save settings, OTA flash, health checks
  U->>NAS: MQTT preflight against the bench broker
  BT->>NAS: Start soak run with info poller
  Note over U: 60 min soak, no restart, ends at T-2 at the latest
  NAS-->>BT: At least 99 percent of samples MQTT connected
  BT-->>CO: Verdict PASS with sha256 of the soaked binary
  Note over CO: T - train leaves, ledger check, then beta_publish.py or by hand
  CO->>GH: Annotated tag on the release commit
  CO->>GH: Draft prerelease, 4 assets, loose capture tools and SHA256SUMS, latest=false
  CO->>GH: One normal push to gh-pages, Pages check must PASS
  CO->>GH: Verify, publish, re-download and compare sha256
  CO->>DC: Note or zip in the alpha channel
  CM->>DC: Announcement in the beta channel, all changes since last post
  CM->>DC: One message per requester, SAT change post to the SAT designer
```

| Moment | Wat gebeurt er | Bron |
|---|---|---|
| Hele dag | De comms-sessie houdt het notes-concept en het Discord-concept na elke push actueel. `scripts/beta_changes_since.py` levert daarvoor een checklist van commits sinds de vorige beta-tag, in drie groepen (firmware, web-UI, rest); de notes zelf blijven handwerk (2026-11-27) | `.claude/skills/beta-release-2x/SKILL.md:117-118`, `scripts/beta_changes_since.py:1-11` |
| T-75 | Het buildledger openen en samenstellen: de notes, de CHANGELOG-rollover en de README samen met de nieuwste firmware die haar eigen bench haalde, als kandidaat-commit boven op `origin/dev` HEAD, meteen gepusht. Latere pushes landen in de volgende release | `.claude/skills/beta-release-2x/SKILL.md:49`, `:119-121` |
| T-70 tot T-62 | Build van die commit, desnoods in een worktree op die commit | `.claude/skills/beta-release-2x/SKILL.md:122-123` |
| T-62 | Flash op de Classic-benchunit; deze flash start de soak van 60 minuten, die uiterlijk op T-2 eindigt. Elke nieuwe flash herstart de soak. Destructieve taakchecks lopen vóór de soak, niet-destructieve checks van 15 minuten tijdens de soak | `.claude/skills/beta-release-2x/SKILL.md:124-125`, `.claude/skills/beta-release-2x/SKILL.md:97-98`, `.claude/skills/beta-release-2x/SKILL.md:105-106` |
| Soakoordeel | Bootcount is flash plus 2, geen crashlog, heap niet dalend, minstens 99 % van de health-samples met MQTT verbonden | `.claude/skills/beta-release-2x/SKILL.md:64-66`, `.claude/skills/beta-release-2x/SKILL.md:265-268` |
| T | Eerst `buildledger.py check --for publish`. Dan tag op de release-commit (niet op HEAD), draft, verificatie, publicatie en posts. Aankondigen mag pas als de Pages-controle PASS gaf (`.claude/skills/beta-release-2x/SKILL.md:411-413`). Geen rebuild: de gesoakte binary is de gepubliceerde binary | `.claude/skills/beta-release-2x/SKILL.md:126-128`, `.claude/skills/beta-release-2x/SKILL.md:274`, `:388`, `:511` |
| Kandidaat eerder klaar | Is de kandidaat al gebouwd en gesoakt, met de release-docs in de commit, dan volgt de publicatie op het eerste toegestane moment na de soak, zonder rebuild | `.claude/skills/beta-release-2x/SKILL.md:114-116` |
| Bij een fout | Publiceren zodra een soak van 60 minuten van de herstelde build klaar kan zijn. Hotfix-uitzondering: een publieke beta die units breekt of laat crashen mag zijn fix meteen krijgen | `.claude/skills/beta-release-2x/SKILL.md:129-130`, `.claude/skills/beta-release-2x/SKILL.md:99-100` |
| Na publicatie, #alpha-testing | Staat de tag al in de lokale post-ledger, dan draait het postscript niet en volgt alleen een notitie met de releaselink | `.claude/skills/beta-release-2x/SKILL.md:422-448` |
| Na publicatie, #beta-testing | Eén post per release met alle wijzigingen sinds de vorige aankondiging, gesplitst in genummerde delen onder de 2000 tekens; twee beta's binnen 3 uur mogen samen in één bericht, nieuwste link eerst (2026-11-27) | `.claude/skills/beta-release-2x/SKILL.md:449-468` |
| Na publicatie, aandragers (2026-11-27) | De comms-sessie (BlueFlame) stuurt per persoon per release één kort bericht aan wie een taak aandroeg, op de plek waar die het vroeg | `.claude/skills/beta-release-2x/SKILL.md:483` |
| Na publicatie, Sergeant D (2026-11-27) | Eén post per beta in #dev-sat-mqtt: welke van zijn registerpunten in deze beta zitten, wat de firmware nu doet, wat wel en niet getest is. De notes krijgen daarvoor een SAT-blok; de entrynummers blijven buiten de publieke tekst | `.claude/skills/beta-release-2x/SKILL.md:484`, `.claude/skills/beta-release-2x/SKILL.md:191` |

**Release notes in gewone taal** (Robert, 2026-11-27). De SAT-paragraaf heet sinds 2026-12-05 `SAT is off by default`; SAT heet niet meer "experimental", en het publicatiescript weigert notes die dat wel zeggen (`.claude/skills/beta-release-2x/SKILL.md:171-173`, `scripts/beta_publish.py:718-722`). De notes beginnen met een korte kop van ongeveer 15 regels (wat deze beta is, voor wie, hoe je bijwerkt, wat niet getest is), dan "Which builds are in this beta", dan "What is new, in plain words": elke zichtbare toevoeging, wijziging en fix in één tot drie zinnen die een huiseigenaar begrijpt, met TASK-nummers alleen als afsluitende verwijzing en zonder functie-, bestands-, ADR- of protocolnamen. Interne wijzigingen staan in één regel met een telling; de testherkomst van oudere beta's gaat naar een bijlage (`.claude/skills/beta-release-2x/SKILL.md:174-184`, `docs/process/directive-changelog.md:33`). Getallen in de notes komen uit het oordeelbestand en het ledger, nooit uit een concept: bij beta.635 stond er een soaktijd in voordat de run klaar was (`.claude/skills/beta-release-2x/SKILL.md:512`). Als controle moet elk TASK-id uit `git log <vorige tag>..origin/dev` in de lijst in gewone taal of in de interne regel staan; de `#beta-testing`-post heeft dezelfde kruiscontrole tegen de CHANGELOG-sectie (`.claude/skills/beta-release-2x/SKILL.md:183-184`, `.claude/skills/beta-release-2x/SKILL.md:465`).

**`scripts/beta_publish.py`** (2026-11-25, TASK-3090) voert de publicatie van T in één commando uit. Het script post zelf niets op Discord (`scripts/beta_publish.py:1-54`). De skill beschrijft het sinds 2026-12-16 als de gewone route; de losse `gh`-commando's zijn de terugval (`.claude/skills/beta-release-2x/SKILL.md:370-384`).

| Stap | Wat het script doet | Weigert wanneer | Bron |
|---|---|---|---|
| 0 | Dry-run-poort | Een echte run zonder `--yes-publish`, of met minder dan twee geslaagde dry runs op verschillende beta's in de lokale ledger. Nieuw 2026-11-29: ook zonder de verplichte regels in het buildledger | `scripts/beta_publish.py:796-819` |
| 1 preflight | Tag is een beta, `gh` is ingelogd, de release-commit staat op `origin/dev` | De tag is geen `v<x>-beta.<n>`; `--latest` is meegegeven | `scripts/beta_publish.py:8`, `scripts/beta_publish.py:789-795` |
| 2 verdict | Leest het soakverdict | Geen PASS, minder dan 60 minuten, klasse small, of een andere sha256. Sinds 2026-12-21 (TASK-3636) laat `--soak-waiver "<woorden>"` een PASS onder 60 minuten door, met Roberts letterlijke woorden in het ledger en in de regel `PUBLISHED`; een leeg citaat wordt geweigerd | `scripts/beta_publish.py:75`, `:177-205`, `:831-841` |
| 3 build files | Controleert de buildbestanden, de githash van de zip, de sha256 van de gesoakte app-image en de losse capturetools, en bindt het buildledger aan deze binary | Een ontbrekend of leeg bestand; de app-image is niet de gesoakte; een assetnaam die een 1.x-gereedschap zou oppakken; een capturebestand dat afwijkt van de zip of de release-commit; een ledger dat over een andere binary gaat | `scripts/beta_publish.py:843-875` |
| 3c Pages (nieuw 2026-12-10) | Kloont `gh-pages` in een scratchmap, schrijft het manifest, de images en `channels.json`, leest alles terug en commit; nog geen push | `channels.json` noemt al een nieuwere beta (`--allow-pages-downgrade` heft dat op, gelogd) of is onleesbaar; de images wijken af van de zip; `origin` is niet de verwachte repo op GitHub | `scripts/beta_publish.py:476-566`, `:920-945`, `.claude/skills/beta-release-2x/SKILL.md:324-332` |
| 4 body | Maakt de releasetekst en voegt de regel over de eenmalige USB-stap toe als de notes hem missen | Een gedachtestreepje in de notes; een regel die SAT "experimental" noemt; boven 125.000 tekens wordt de tekst ingekort volgens de skill | `scripts/beta_publish.py:16`, `scripts/beta_publish.py:74`, `scripts/beta_publish.py:707-754`, `:893-903` |
| Opties (TASK-3090, TASK-3116) | `--build-commit X` publiceert een gesoakte fixbuild onder een docs-only release-commit; `--require-text` eist tekst in de definitieve body; `--append-body` voegt na het inkorten een alinea toe vóór de footer, en die alinea geldt zelf als verplichte tekst | Met `--build-commit`: de zip-githash is niet die commit, de commit is geen voorouder van de release-commit, of ertussen veranderde iets onder `src/`, `libraries/`, `build.py`, `platformio.ini` of in een script dat de build gebruikt (andere host-tools onder `scripts/` mogen wijzigen). Verder: een ontbrekende verplichte tekst of een gedachtestreepje in de toegevoegde tekst. Zonder `--build-commit` noemt het docstring een docs-only release-commit bovenop de kandidaat "the normal slot release" (zie S7.5) | `scripts/beta_publish.py:42-46`, `scripts/beta_publish.py:275-306`, `scripts/beta_publish.py:723-726`, `scripts/beta_publish.py:1118-1125` |
| 5 tot 7 | Tag op de release-commit, `SHA256SUMS` in een scratchmap, draft met `--prerelease --latest=false`, namen en groottes vergelijken | Een bestaande tag die elders naar wijst; een scratchmap binnen de buildmap | `scripts/beta_publish.py:17-19`, `scripts/beta_publish.py:905-918`, `:950-986` |
| 7b Pages-push (nieuw 2026-12-10) | Eén gewone push naar `gh-pages`, nooit geforceerd, en `scripts/check_pages_release.py` op de draft | De controle faalt: de release blijft een draft. Na een push print het script de twee terugdraaicommando's en schrijft een ledgerregel; het draait nooit zelf terug | `scripts/beta_publish.py:1011-1025`, `:1060-1063`, `.claude/skills/beta-release-2x/SKILL.md:333-350` |
| 8 en 9 | Publiceren en elk asset opnieuw downloaden en op sha256 vergelijken; daarna dezelfde Pages-controle op de gepubliceerde release (alleen in een echte run) | Een gedownload asset wijkt af | `scripts/beta_publish.py:23-24`, `scripts/beta_publish.py:1027-1059` |
| 10 report | Print wat de coördinator en de comms-sessie moeten posten | n.v.t. | `scripts/beta_publish.py:1072-1100` |

Een weigering geeft exit 2 met de regel `REFUSED:` (`scripts/beta_publish.py:1155-1157`). De eerste beta die het script publiceerde was `beta.451`, op 2026-11-26 (`backlog/tasks/task-3090 - Beta-release-script-scripts-beta_publish.py-verify-soaked-sha256-tag-draft-publish-re-download-check.md:45`). Niet elke beta gaat erdoor: beta.637 is met de hand gepubliceerd (`backlog/tasks/task-3491 - check_pages_release.py-accept-the-binary-marker-SHA256SUMS-format-hash-name-written-by-sha256sum.md`), en bij beta.706 ontbreken de losse capturetools omdat ze niet vóór de publicatie waren geüpload (`.claude/skills/beta-release-2x/SKILL.md:514`).

**Waarom Pages erbij hoort.** De knop "Update from GitHub" in de web-UI leest `channels.json` op GitHub Pages. Beta.574 en beta.581 gingen uit zonder die stap, zodat een unit te horen kreeg dat er niets nieuwers was. Op 2026-12-10 gaf Robert staande toestemming om `gh-pages` bij elke publieke beta te pushen en er de standaard van het script van te maken; ze geldt alleen voor beta's, een stabiele release houdt haar eigen ja (`.claude/skills/beta-release-2x/SKILL.md:315-322`). `--no-pages` kan, maar vraagt een reden in het verslag (`:340-343`). De skill noemt zelf wat de stap niet afdekt, zoals de minuten waarin `channels.json` een release aanbiedt die nog een draft is (`:352-368`).

Releases zijn immutable: eerst een draft, assets controleren, dan publiceren; een verwijderde release verbrandt de tagnaam (`.claude/skills/beta-release-2x/SKILL.md:503-504`). Na een bewerking van een draft krijgt die een nieuwe `untagged`-URL; publiceren gaat dan via het release-id met een expliciete tag en doelcommit (sinds 2026-11-20; `.claude/skills/beta-release-2x/SKILL.md:389-399`). Hoe de coördinator het moment T-75 bewaakt, is niet gevonden in de repo; een taaknotitie noemt een "compose reminder" die bij een herstart verloren ging (`backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md:21`).

### 7.10 Timingregels en waar state leeft

| Regel | Waarde | Sinds | Handhaving | Bron |
|---|---|---|---|---|
| Tijd tussen twee builds zolang er werk landt | Hoogstens 3 uur | 2026-10-30 | Conventie | `docs/guides/agent-build-and-bench.md:9` |
| Publieke beta | Hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00 | 2026-11-27 | Conventie | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:50-53` |
| Release train | Vertrek om 08:00, 13:00 of 18:00; urgente trein als uitzondering | 2026-12-16 | Conventie; de skill zegt dat script en checklist de tijden daar lezen, maar `beta_publish.py` bevat geen tijdcontrole | `.claude/skills/beta-release-2x/SKILL.md:54-61` |
| Taak-soak | 15 minuten per taak op de bench | 2026-11-25 | Conventie | `.claude/skills/beta-release-2x/SKILL.md:68-69` |
| Soak klasse small | 15 minuten, alleen voor een build die niet gepubliceerd wordt; de ledgerregel noemt klasse, reden en referentiebuild | 2026-12-16 | Script: `buildledger.py check --for publish` toetst de regel en de diff | `.claude/skills/beta-release-2x/SKILL.md:72-84` |
| Plafond per benchrun | 60 minuten, ook voor de stabiele kandidaat; langer komt uit telemetrie | 2026-12-16 | Conventie | `.claude/skills/beta-release-2x/SKILL.md:85-88` |
| Beta-soak | 60 minuten op de Classic-benchunit op de release-build (was 8 uur tot 2026-11-03); korter alleen met Roberts woorden (S7.26) | 2026-11-03 | Review van het benchbewijs; `beta_publish.py` eist `soak_minutes` van minstens 60 of `--soak-waiver` | `.claude/skills/beta-release-2x/SKILL.md:64-67`, `scripts/beta_publish.py:75` |
| MQTT tijdens een soak | Minstens 99 % van de health-samples verbonden | 2026-11-26 | Review van het benchbewijs | `docs/guides/agent-build-and-bench.md:167` |
| Stabiele soak | Volgens `/release-2x` een lange run van meer dan 24 uur; volgens de jongere regel 60 minuten plus een veldregel over 24 uur (S7.28); bench na de build minimaal 30 minuten | 2026-11-25, 2026-12-16 | Checkpoint 1 | `.claude/skills/release-2x/SKILL.md:59-64`, `.claude/skills/release-2x/SKILL.md:174` |
| App-bevestiging na OTA | 30 s in de firmware; `ota_flash.py` wacht 35 s | n.v.t. | Script | `src/OTGW-firmware/OTGW-firmware.ino:1366-1371`, `scripts/ota_flash.py:60-63` |
| Lock-wachttijd | 120 minuten | TASK-1488 | Script, exit 3 | `build.py:3433-3436`, `build.py:3458-3460` |
| App-grootte | WARN boven 95 %, FAIL boven 98 % van `app0` | 2026-11-16 | Script, exit 1 | `scripts/check_app_size.py:17-18` |
| Evaluator na een edit | 25 s binnen een hook-timeout van 30 s | n.v.t. | Hook | `.claude/hooks/post-edit-evaluate.py:22`, `.claude/settings.json:50` |

De toestand van de pijplijn staat op vier plekken, en sinds 2026-12-07 ook op de branch `gh-pages`. Git en GitHub dragen wat herbouwbaar en publiek is; de Windows-werkplek draagt wat de pijplijn nodig heeft om niet dubbel te posten of dubbel te bouwen; de NAS draagt de meetruns en de bench-broker; het bewijs van benchruns en de buildledgers staan in de map `OTGW-field-data` buiten de repo (`docs/guides/second-machine-setup.md:9-18`, `docs/guides/agent-build-and-bench.md:188-190`, `docs/guides/agent-build-and-bench.md:251-256`).

```mermaid
flowchart TB
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f

  subgraph WS["Windows workstation - not in git"]
    LK["OTGW-build/build.lock"]:::gate
    PT["OTGW-capture/published-tags.txt<br/>published-posts.tsv"]:::store
    DR["OTGW-capture/<br/>beta-publish-dryruns.tsv"]:::gate
    WH["OTGW-capture/discord-alpha-webhook.url<br/>secret"]:::store
    LD[".claude/alpha-build-ledger.local.md"]:::store
    ARC["../OTGW-build-archive/semver.zip"]:::store
  end
  subgraph NS["Bench NAS - not in git"]
    RN["otgw-bench/runs<br/>logs per run"]:::store
    BR2["otgw-bench-mqtt<br/>bench broker"]:::store
    CH["Pinned Chromium image"]:::store
  end
  subgraph GIT["Git and GitHub"]
    BR["Branches dev,<br/>otgw-1.x.x, main"]:::store
    TG["Tags and releases"]:::store
    GP["gh-pages<br/>channels.json, manifests, images"]:::store
    BK["backlog/tasks<br/>evidence per AC"]:::store
  end
  subgraph CL["Cloud and outside the repo"]
    GA["GitHub Actions<br/>9 workflows"]:::ext
    DS["Discord channels<br/>zip posts, announcements"]:::ext
    FD["OTGW-field-data<br/>bench evidence"]:::ext
    BLD["OTGW-field-data/_builds<br/>one ledger per build, 7 days"]:::gate
  end

  BR --> GA
  PT --> LD
  BR --> LD
  WH --> DS
  TG --> DS
  DR --> TG
  BLD -->|"check --for publish"| TG
  TG --> GP
  RN --> FD
  FD -.->|"named in"| BK
```

| State | Plek | In git | Herstel op een tweede machine | Bron |
|---|---|---|---|---|
| Build-lock | `%LOCALAPPDATA%\OTGW-build\build.lock` | Nee | Wordt door `build.py` aangemaakt | `docs/guides/second-machine-setup.md:17`, `build.py:3302-3305` |
| Geposte tags en postlogboek | `%LOCALAPPDATA%\OTGW-capture\published-tags.txt`, `published-posts.tsv` | Nee | Bestand kopiëren, anders kan het script een oude tag opnieuw posten | `docs/guides/second-machine-setup.md:13-14` |
| Dry-run-ledger van `beta_publish.py`  | `beta-publish-dryruns.tsv` in dezelfde map | Nee | Niet beschreven in de repo; zonder twee regels weigert het script een echte run | `scripts/beta_publish.py:802-819` |
| Buildledgers (2026-11-29) | `OTGW-field-data/_builds/<build>.md`, na 7 dagen naar `archive/<jaar>/` | Nee | Niet beschreven in de repo; `OTGW_BUILD_LEDGER_DIR` wijst een andere map aan | `docs/guides/agent-build-and-bench.md:63-76`, `scripts/buildledger.py:71-75` |
| Pages voor de in-app-update (nieuw 2026-12-07) | Branch `gh-pages`: `channels.json` en `releases/<tag>/` | Ja, eigen branch | Een clone van die branch | `.claude/skills/beta-release-2x/SKILL.md:317-332` |
| Webhook voor de zips | `%LOCALAPPDATA%\OTGW-capture\discord-alpha-webhook.url` | Nee, geheim | Nieuwe webhook op het kanaal aanmaken; nooit printen of committen | `docs/guides/second-machine-setup.md:15` |
| Alpha/beta-ledger | `.claude/alpha-build-ledger.local.md` in de hoofd-`dev`-tree | Nee, gitignored | `python scripts/alpha_ledger.py --last 40` | `docs/guides/second-machine-setup.md:12` |
| Build-archief | `../OTGW-build-archive/<semver>.zip`, gedeeld door de worktrees | Nee | Niet beschreven in de repo | `config.py:16-21` |
| Meetruns, bench-broker, Chromium-image | Op de NAS, onder `/volume1/docker/otgw-bench/` | Nee; de tools zelf staan in `scripts/nas-bench/` | Tools opnieuw kopiëren met het `ssh`-commando uit de gids | `docs/guides/agent-build-and-bench.md:188-190`, `docs/guides/agent-build-and-bench.md:219-223`, `docs/guides/agent-build-and-bench.md:236-238` |
| Benchbewijs | Map `OTGW-field-data`, buiten de repo | Nee | Niet beschreven in de repo | `docs/guides/agent-build-and-bench.md:167`, `docs/guides/agent-build-and-bench.md:251-256` |
| Code, tags, releases, taken | Git en GitHub | Ja | `git clone` plus submodules | `docs/guides/second-machine-setup.md:3-5` |

Een cloud-sessie richt bij de start zelf de toolchain in en zet het build-stempel daarna terug (`.claude/hooks/session-start-build-toolchain.sh:44-49`). Zo'n sessie heeft geen `LOCALAPPDATA`, dus geen webhook en geen post-ledger: `discord-post-build.sh` hoort in Git Bash op de werkplek te draaien (`docs/guides/second-machine-setup.md:30-31`).

### 7.11 Spanningen

| # | Spanning | Ene kant | Andere kant | Leidend |
|---|---|---|---|---|
| S7.1 | De push-poort noemde een verboden commando als bewijs | Tot 2026-12-11: "`python build.py` returns exit 0" | Nu: "the build verifies and `python evaluate.py --quick` shows no new failure" (`CLAUDE.md:75`), en nooit `python build.py` direct (`CLAUDE.md:27`, `CLAUDE.md:63`) | **Opgelost** (2026-12-11, instructiedieet, commit `94b5584a8`) |
| S7.2 | De release-skills bouwen met `build.py` direct en leiden de uitvoer om | `./.build-python/python.exe build.py > ...` (`.claude/skills/beta-release-2x/SKILL.md:242`, `.claude/skills/release-2x/SKILL.md:156`) | Alleen de wrappers; omleiden gaf bestanden van 0 bytes (`CLAUDE.md:63`, `docs/guides/agent-build-and-bench.md:37-40`) | `CLAUDE.md:63`. Ook de cloud-hook roept `build.py` direct aan, wel onder de lock (`.claude/hooks/session-start-build-toolchain.sh:48`); CI draait `pio run` direct, buiten wrapper en lock en zonder app-grootte- en RTC-check (`.github/workflows/build.yml:77`) |
| S7.3 | De beta-skill beschrijft CI onjuist | `build.yml` zou alleen op PR's draaien (`.claude/skills/beta-release-2x/SKILL.md:32-33`) | Ook op push naar `dev` sinds TASK-1626 (`.github/workflows/build.yml:18-27`) | Het workflowbestand |
| S7.4 | Restanten van de oude beta-flow in dezelfde skill | Phase 4 eist nog "origin/dev must still be the parent", tagt de "bump commit" en stuurt "beta.N tag out"; "only the daily release gets a GitHub prerelease" (`.claude/skills/beta-release-2x/SKILL.md:275-281`, `:414-416`, `:63-64`) | Die checks vervallen, de tag gaat op de release-commit en er mogen meerdere beta's per dag uit (`.claude/skills/beta-release-2x/SKILL.md:126`, `:131-134`, `:511`, `:50-53`) | De latere directives van 2026-11-15 en 2026-11-27 |
| S7.5 | Waar staan de release-docs van een beta? | De skill: de docs gaan in de kandidaat-commit, "no docs-only release commit on top of the candidate", en bundelen is de standaard (`.claude/skills/beta-release-2x/SKILL.md:94-96`, `:103-106`, `:221-224`) | De directive-changelog van 2026-11-27: "docs-only release commit at T-75 ... one cause per beta" (`docs/process/directive-changelog.md:32`); Phase 6.1 van dezelfde skill noemt de docs-only release-commit "the normal case" (`.claude/skills/beta-release-2x/SKILL.md:428-437`); `beta_publish.py` gaat daar ook van uit (`scripts/beta_publish.py:45`, `scripts/beta_publish.py:276-283`). Het nieuwe draaiboek in dezelfde skill zegt ook "push the docs-only release commit" (`.claude/skills/beta-release-2x/SKILL.md:373`, `:380`). De praktijk volgt de changelog: van de 16 tags sinds 2026-11-29 staan er 15 op een commit zonder wijziging onder `src/`; alleen beta.629 staat op een firmwarecommit (`git show --stat` per tag) | Niet eenduidig, maar changelog, script, draaiboek en praktijk wijzen dezelfde kant op; `:103-106` van de skill is dan de verouderde tekst. Voorleggen aan Robert |
| S7.6 | Praktijk tegenover venster en treinen | Hoogstens één per 3 uur, tussen 07:00 en 22:00 (`CLAUDE.md:18`); sinds 2026-12-16 vertrek om 08:00, 13:00 of 18:00 (`.claude/skills/beta-release-2x/SKILL.md:50-59`) | Tags buiten het venster: beta.503 (28-11, 22:48, ook binnen 3 uur na beta.496), beta.629 (12-12, 22:50) en beta.637 (17-12, 00:51). Na de invoering van de treinen: beta.641 om 08:22, beta.642 om 17:10, beta.694 om 12:37 en beta.706 om 21:17. Tussen de 16 tags sinds 2026-11-29 zit telkens minstens 3 uur (`git for-each-ref refs/tags`) | De regel. Het publicatiemoment staat niet in git en ligt na de tag; of een urgente trein of hotfix gold, is per tag niet gevonden |
| S7.7 | Naam van de prerelease | "dev builds after beta.1 are 2.0.1-alpha.N" en buildtag `2.0.0-alpha.N+hash` (`scripts/discord-post-build.sh:66-68`, `.claude/skills/implement-next-task/SKILL.md:251`) | `version.h` staat op `beta.706`; elke taak houdt een `2.0.0-beta.N`-bump (`src/OTGW-firmware/version.h:10-16`, `.claude/skills/beta-release-2x/SKILL.md:62-63`) | `version.h` en de beta-skill |
| S7.8 | De hooktekst stuurt naar de foute handeling en telt zijn eigen controles niet | De pre-commit-melding en de hooks-README zeggen `version.h` en `data/version.hash` te stagen; de kop van het script zegt "Two independent checks" en de README "Two passes" met drie punten; de kop van pre-push zegt "Two checks" en somt er vijf op, terwijl de README er vier beschrijft en de vierde (prototype-hoisting) overslaat (`.githooks/pre-commit:2-5`, `:50-51`, `.githooks/README.md:13-30`, `:38-46`, `.githooks/pre-push:2-19`) | Niet met de hand alleen die twee stagen; pre-commit heeft zes secties, waarvan er één standaard uit staat en één alleen waarschuwt (`docs/guides/versioning-policy.md:25-30`, `.githooks/pre-commit:15-30`, `:60-92`, `:94-106`, `:158-161`) | Het versiebeleid; voor de controles het script zelf |
| S7.9 | Hook is losser dan de regel | Elke `TASK-NNN` heeft zijn taakbestand "staged" nodig (`CLAUDE.md:25`, `CLAUDE.md:38`) | De hook accepteert ook een al getrackt bestand, ook in het archief (`.githooks/commit-msg:8-11`, `.githooks/commit-msg:125-137`) | `CLAUDE.md` als regel; de hook handhaaft de lossere vorm. Ook in hoofdstuk 8 |
| S7.10 | De enige flashende rol heeft geen definitie in de repo | Alle regels verwijzen naar `otgw-bench-tester` (`CLAUDE.md:23`) | `.claude/agents/` bevat alleen `otgw-device-verify.md`, "for the bench-tester agent (otgw-bench-tester) only", dat een vaste OT-Direct-unit over USB bedient en via `scripts/device-verify.sh` met een directe `platformio run -e esp32` bouwt, niet combo (`.claude/agents/otgw-device-verify.md:1-13`, `scripts/device-verify.sh:58-66`) | `CLAUDE.md:63-64`; model en tools van de bench-tester: niet gevonden in de repo |
| S7.11 | Verouderde flash-skill | `/flash` bouwt en flasht over USB (`.claude/skills/flash/SKILL.md:1-10`) | Alleen de wrappers; alleen de bench-tester flasht, OTA eerst (`CLAUDE.md:63`, `CLAUDE.md:64`) | `CLAUDE.md`; de skill heeft wel `disable-model-invocation: true` (`.claude/skills/flash/SKILL.md:4`) |
| S7.12 | Verouderd procesdocument voor releases | `docs/process/RELEASE_PROCESS.md` beschrijft `dev` naar `main` mergen en `python build.py --target all` (`docs/process/RELEASE_PROCESS.md:46`, `:52-55`, `:252-254`) | `dev` is 2.x, `main` is 1.x stabiel, `release/2.x` is de stabiele 2.x-lijn (`CLAUDE.md:17`, `CLAUDE.md:75`, `CLAUDE.md:77-79`) | `CLAUDE.md` en de release-skills |
| S7.13 | Wie het verslag post | De coördinator post het verslag in gewone taal (`.claude/rules/discord.md:21`) | De hoofdsessie van de cyclus doet elke Discord-post, ook het verslag van skillstap 8 (`.claude/skills/implement-next-task/SKILL.md:29-30`, `:248-253`) | `.claude/rules/discord.md` (altijd geladen). Ook in hoofdstuk 5 |
| S7.14 | De directive-changelog loopt achter op de pijplijnregels | Het 3-uursvenster en de 24-uursregel voor SAT-vragen staan erin, maar rijen ontbreken voor de 12-uursregel als vervangen directive, de soak van 1 uur, CI op push naar `dev`, CI alleen combo, de metingen op de NAS, de soakniveaus, de MQTT-preflight de berichten aan aandragers en Sergeant D, en van na 2026-11-29 het buildledger, de tweede lezing, de Pages-toestemming, de release train, de soakklasse en het plafond, de rechtstreekse benchaanvraag en de zes compilerjobs (`docs/process/directive-changelog.md:10-52`) | Die regels staan gedateerd in de skill, de gids en de workflows (`.claude/skills/beta-release-2x/SKILL.md:49-93`, `:268`, `:319-322`, `:483-484`, `docs/guides/agent-build-and-bench.md:11`, `:63-76`, `:122-123`, `:167`, `:181-186`, `.github/workflows/build.yml:6-7`, `:18`) | De skill, de gids en de workflowbestanden |
| S7.15 | Aantal succesregels in de buildlog | 2 regels "for firmware + safeboot" (`docs/guides/agent-build-and-bench.md:44`) | 2 bij een koude en 1 bij een warme build (`.claude/skills/beta-release-2x/SKILL.md:243`) | De beta-skill (later, TASK-1921) |
| S7.16 | De bench-broker: vast of per run? | Tot 2026-12-11: "started for this run and removed afterwards" | Nu op alle plekken een vaste container met `otgw-bench-tester` als eigenaar en een controle vóór elke soak (`docs/guides/agent-build-and-bench.md:167`, `:219-223`, `.claude/skills/beta-release-2x/SKILL.md:268`) | **Opgelost** (2026-12-11, TASK-3417; Robert: "C: vast met eigenaar + check"). Alleen het commentaar in `scripts/nas-bench/bench.sh:22-24` noemt nog de Home-Assistant-broker |
| S7.17 | Nieuwe scripts stonden niet in de skill die ze bedienen | De skill beschrijft `beta_publish.py` sinds 2026-12-16 als de gewone route (`.claude/skills/beta-release-2x/SKILL.md:370-384`) | `scripts/beta_changes_since.py` staat nog in geen enkele skill of gids. `/release-2x` publiceert de draft nog met `gh release edit untagged-<id>`, terwijl de beta-skill sinds beta.401 via het release-id publiceert (`.claude/skills/release-2x/SKILL.md:207-212`, `.claude/skills/beta-release-2x/SKILL.md:389-399`) | Het hoofdpunt is **opgelost** (2026-12-16, commit `c9ebbfb3b`); de twee resten staan open |
| S7.18 | Toegeschreven tijden in de release-skills | Tijden, datums en getallen van Robert worden letterlijk geciteerd, met de tijd uit een read-back of `date`; de commit-msg-hook weigert een onderwerp met een tijd in de toekomst (`.claude/rules/discord.md:33-39`, `.githooks/commit-msg:105-121`) | De beta- en release-skill dragen drie tijden van 2026-11-25 die later liggen dan de auteursdatum van de commits die ze schreven (`.claude/skills/beta-release-2x/SKILL.md:51-52`, `:68`, `:94`, `:104`, `.claude/skills/release-2x/SKILL.md:60`; commits 193ca8e56, fb4e098c2, d28999402) | De regel van 2026-11-26; de inhoud van de directives zelf staat niet ter discussie |
| S7.19 | De tweede-machinegids is achtergebleven | De benchadressen staan "not in the repository"; de lijst met lokale state noemt geen dry-run-ledger, geen buildledger en geen NAS (`docs/guides/second-machine-setup.md:9-18`, `:42-46`) | De bench-gids noemt de NAS, de units en de broker; `beta_publish.py` schrijft een eigen ledger en de buildledgers staan buiten de repo (`docs/guides/agent-build-and-bench.md:63-65`, `:183`, `:219-223`, `scripts/beta_publish.py:802`) | De bench-gids en het script |
| S7.20 | ADR-298 noemde een grens die de code niet had | "The temporary 99.5 % limit in `scripts/check_app_size.py` ends on 2026-11-29" (`docs/adr/ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md:66-67`) | De grens zat in `build.py` van de telemetrielane, met een einddatum in de code; sinds die op `dev` staat, geldt vanaf 2026-11-30 vanzelf 98 % (`build.py:155-168`) | **Opgelost** (verlopen op 2026-11-29, TASK-2983) |
| S7.21 | Kleine verouderingen in hulpteksten | De host-harnassen heten "Windows only"; de REST-poort heet "capped at 2" en de zelfreview van `/implement-next-task` noemt "the 2-concurrent-API rule" (`scripts/run_tests.py:4-5`, `docs/guides/agent-build-and-bench.md:111-113`, `docs/guides/bench-check.md:19`, `.claude/skills/implement-next-task/SKILL.md:154-155`). De helptekst van `--build-commit` verbiedt elke wijziging onder `scripts/`; de `--no-archive`-help noemt `build-archive/<semver>/`; een commentaar noemt combo een "Transitional 4th target"; `/release-2x` Phase 6.3-6.4 zegt "a beta" en "One post per beta" (`scripts/beta_publish.py:1118-1120`, `build.py:3295-3298`, `build.py:122-126`, `.claude/skills/release-2x/SKILL.md:229-230`) | `run_tests.py` draait ze ook met g++; de web-UI volgt wat het apparaat meldt (`rest_max_inflight`); de code kijkt alleen naar de scripts die de build gebruikt; het archief is `../OTGW-build-archive/<semver>.zip`; op `dev` wordt alleen combo gebouwd (`scripts/run_tests.py:263-272`, `CLAUDE.md:24`, `scripts/beta_publish.py:276-283`, `config.py:16-21`, `CLAUDE.md:63`) | De code en `CLAUDE.md` |
| S7.22 | Taakstatus van de poorten | De retrotaken TASK-3094 tot en met TASK-3098 stonden op 2026-11-29 op To Do terwijl het werk gepusht was | Alle vijf staan nu op Done (`backlog/tasks/task-3095 - Build-start-head-check-scripts-assert-head.sh-and-a-clearer-commit-msg-rejection-text-retro-proposal-3-parts-b-and-c.md:6`, `backlog/tasks/task-3096 - Pre-push-check-block-a-push-that-adds-a-task-id-already-present-in-origin-dev-under-another-title-retro-proposal-4.md:6`, `backlog/tasks/task-3098 - commit-msg-check-docsadr-docsskill-subject-naming-Robert-or-Accepted-must-not-carry-a-time-later-than-the-author-date-retro-proposal-2c.md:6`) | **Opgelost** (vastgesteld 2026-12-21). Hetzelfde patroon speelt nu bij TASK-3460 en TASK-3493 (In Progress) en TASK-3465 en TASK-3603 (To Do), waarvan de tekst of het script al op `dev` staat |
| S7.23 | De docs-skill verbiedt wat de beta-skill eist: de OTGW32 in de notes | `/update-docs-2x` laat de hoofdstuk-subagent "Do not add OTGW32 or `esp32-otgw32` mentions", eist "no OTGW32" in notes en README en grept in release mode op `otgw32` met "none" als verwachting; `docs-scope-2x.sh` noemt "TASK-1549 target: OTGW32=0" (`.claude/skills/update-docs-2x/SKILL.md:148`, `:213`, `:219`, `:239`, `:282`, `scripts/docs-scope-2x.sh:124-125`). De kop van de notes van beta.503 noemt de twee configuraties en de OTGW32-disclaimer niet, die van beta.474 wel (`docs/releases/RELEASE_NOTES_2.0.0-beta.503.md:12-17`, `docs/releases/RELEASE_NOTES_2.0.0-beta.474.md:13-14`) | Sinds 2026-11-27 mag de OTGW32 in README, handleidingen en notes, en eist de beta-skill dat de kop van de notes beide configuraties en de disclaimer noemt; dezelfde docs-skill zegt dat ook in haar stijlregel (`CLAUDE.md:28`, `.claude/skills/beta-release-2x/SKILL.md:40-43`, `:174-179`, `.claude/skills/update-docs-2x/SKILL.md:41-43`) | `CLAUDE.md:28` en de directive van 2026-11-27; de verboden in de docs-skill en het script zijn resten van de stand van 2026-11-15 |
| S7.24 | "No dev freeze" tegenover freezes in de praktijk | Bij een beta wordt alleen de benchunit vastgehouden, er is geen `dev`-freeze (Robert, 2026-11-15) (`.claude/skills/beta-release-2x/SKILL.md:131-134`) | Taaknotities melden bij beta.401 "coordinator GO + dev freeze" en bij beta.503 "push freeze until beta.503 is tagged" en "no code until the coordinator says go" (`backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md:21`, `backlog/tasks/task-3167 - SAT-underfloor-cold-setpoint-21-to-22-a-request-of-exactly-22-idles-like-5.1.0-Sergeant-D-Q-COLD21a-B.md:43`) | De skill; een freeze die de coördinator aankondigt moet volgens de kernregels wel gerespecteerd worden (`CLAUDE.md:26`, `CLAUDE.md:63`). Wanneer de coördinator er een afkondigt, staat niet in de repo |
| S7.25 | Route van het benchverzoek | "asks the coordinator for a bench run", "through the coordinator" (`CLAUDE.md:23`, `:64`, `.claude/skills/implement-next-task/SKILL.md:207-208`, `:257`, `:264-265`, `.claude/skills/beta-release-2x/SKILL.md:254-255`) | Rechtstreeks naar de bench-tester met een kopie aan de coördinator (Robert, 2026-12-16, `docs/guides/agent-build-and-bench.md:122`); regel 9 en 121 van dezelfde gids zeggen nog via de coördinator | De staande order is jonger, maar CLAUDE.md wint formeel (`CLAUDE.md:15`). Het kernblok is niet bijgewerkt |
| S7.26 | Soak-waiver: kan niet, en bestaat | "No soak waiver"; het script "takes 60 min and nothing else" (`.claude/skills/beta-release-2x/SKILL.md:88`, `:97`) | `--soak-waiver` met Roberts woorden (`.claude/skills/beta-release-2x/SKILL.md:382`, `scripts/beta_publish.py:200-202`, TASK-3636). Op 2026-12-21 twee keer toegepast: beta.694 en beta.706 kregen 15 minuten (`task-3637:28`, `docs/releases/RELEASE_NOTES_2.0.0-beta.706.md:3`). Roberts citaat bij beta.694 zegt "voor deze keer"; een eigen citaat voor beta.706 is niet gevonden | Het script en `.claude/skills/beta-release-2x/SKILL.md:382`; de twee oudere zinnen in de skill zijn achterhaald |
| S7.27 | Zes of vier compilerjobs | Hoogstens 6 sinds 2026-12-19 (`CLAUDE.md:63`, `docs/guides/agent-build-and-bench.md:7`, `build.py:2728`) | "at most 4 jobs (`build.py` caps it)" (`.claude/skills/implement-next-task/SKILL.md:198-199`); "max 4 jobs" (`docs/process/directive-changelog.md:23`); beide release-skills bouwen met `OTGW_BUILD_JOBS=4` (`.claude/skills/beta-release-2x/SKILL.md:242`, `.claude/skills/release-2x/SKILL.md:156`) | `CLAUDE.md:63`; de release-skills mogen verlagen, maar zeggen niet of dat bedoeld is |
| S7.28 | Lange run voor de stabiele release | Meer dan 24 uur op de finale kandidaat, tot nader order 24 uur op een Classic (`.claude/skills/release-2x/SKILL.md:59-64`; ook `.claude/skills/beta-release-2x/SKILL.md:68-71`) | Plafond van 60 minuten voor elke run, ook de stabiele kandidaat; langer uit telemetrie van testers (`.claude/skills/beta-release-2x/SKILL.md:85-88`, `docs/guides/agent-build-and-bench.md:71`, `task-1740:36`, `:42`, `:45`) | Robert, 2026-12-16; `/release-2x` is niet bijgewerkt |
| S7.29 | Naam van het buildledger | `beta_publish.py` zoekt `<semver>-beta.N.md`; het voorbeeld in de gids heet ook zo (`scripts/beta_publish.py:810-811`, `docs/guides/agent-build-and-bench.md:65`) | De ledgers heten in de praktijk `<semver>-beta.N+<githash>.md`; de skill schrijft een kopie met de kale naam in een scratchmap voor (`.claude/skills/beta-release-2x/SKILL.md:383`) | Open (TASK-3472, To Do). De omweg laat de poort een kopie toetsen in plaats van "the single truth" |
| S7.30 | Kandidaat-artefacten van lanes | Een groen CI-artefact van een `lane/**`-branch mag geflasht worden (`docs/guides/agent-build-and-bench.md:123`) | `build.yml` draait niet op `lane/**` en uploadt alleen `firmware.bin`; de volledige CI-build is alleen op een wegwerpbranch bewezen (`.github/workflows/build.yml:20-27`, `:79-84`, TASK-3435) | De order zegt zelf dat ze zo'n artefact vooronderstelt; tot die workflow er is, heeft ze geen toepassing |
| S7.31 | Twee pushcontroles met verschillende regels | De lokale poort laat bij IPv4 alleen `127.0.0.1` en `0.0.0.0` door, weigert streepjes ook in `tests/` en eist voor de registerpointer geen onderwerptekst (`scripts/check_push_gate.py:41`, `:47-58`, `:88-93`) | CI laat documentatiereeksen, maskers en publieke resolvers door, slaat `tests/` over en eist "register pointer" in het onderwerp (`scripts/check_push_hygiene.py:10-21`); de commit-msg-hook accepteert ook `docs(sat):` (`.githooks/commit-msg:45-46`) | Niet beslist. Een commit met alleen `docs(sat):` komt lokaal door beide hooks en is in CI een bevinding |
| S7.32 | Wanneer de testverwijzingscontrole gaat weigeren | "warn-only until the coordinator confirms"; de datum is "not an automatism" (`.githooks/pre-push:10-12`, `.githooks/README.md:44`) | In de automatische stand weigert het script zodra de datum 2026-12-23 bereikt is (`scripts/check_orphaned_test_refs.py:51`, `:171`) | De code, tenzij de stand elders op waarschuwen wordt gezet; te controleren vóór 2026-12-23 |

Vervallen sinds de vorige versie: de spanning over de publicatie van beta.323 tegenover de slotregel van toen is niet meer van toepassing, omdat de slots van 08:00 en 20:00 op 2026-11-27 zijn vervangen (`.claude/skills/beta-release-2x/SKILL.md:50-52`); S7.6 is de opvolger.

Naast deze tegenstrijdigheden rust een flink deel van de keten alleen op conventie: combo-only, de buildaankondiging, het aanroepen van `assert-head.sh`, de 3-uursregel tussen builds, het publicatievenster, "alleen de bench-tester flasht", het tweede zware slot en zijn grenzen, de tweede lezing, het pushslot, de treintijden, het MQTT-criterium van de soak en de volgorde bench vóór push hebben geen script of hook die weigert (kolom "Poort en handhaving" in §7.2 en §7.10). De poorten die sinds 2026-11-29 wel in een script kwamen, dekken submodulepointers, ontbrekende bumps na een rebase, streepjes en privégegevens in een push, prototype-hoisting, het ledger bij een publicatie en de Pages-stap; twee nieuwe controles waarschuwen voorlopig alleen.

> **Voor de plaat:** de pijplijn is op plaat A de rechterflank (zone "PIPELINE & GATES"): negen witte stations met een oker schildje, van "Backlog task" tot "Slot · push dev · post zip". De bench-tester staat rechtsonder in de agentzone, verbonden met station "Bench via OTA", met links daarvan het build ledger. Onderaan gaan vier tegels naar buiten: 1.x LTS en Stable 2.x met een steenrood hangslot, Beta 2.x met een oker klokje en de treintijden, en de groene Alpha zip. De NAS achter de bench is nog niet getekend. De beschrijving per zone staat in `docs/process/agentic-setup-image-brief.md`.

---

## 8. Het regelsysteem: lagen, laden, toepassen en handhaven

Het regelsysteem bestaat uit lagen met een vaste rangorde: gedateerde maintainer-directives bovenaan, daaronder `CLAUDE.md` met het gedeelde AGENT-CORE-blok, dan de regelbestanden in `.claude/rules/`, skills, ADR's en het OpenWolf-protocol. Een regel komt op drie manieren in een sessie: automatisch bij de start, pad-geladen bij het eerste bestand in een bepaalde map, of pas bij het aanroepen van een skill. Handhaving loopt in vijf ringen (Claude-hooks, git-hooks, `evaluate.py`, tests, CI) plus een handvol scripts die zelf weigeren. Sinds 2026-11-29 kromp `CLAUDE.md` van 193 naar 87 regels, kwam er een dertiende kernregel bij (het build ledger), groeide `pre-push` van één naar vijf controles, draait adr-judge weer standaard mee (zonder LLM) en leest een nieuwe CI-workflow elke push op streepjes, gitlinks en adressen; de harde stops rusten nog steeds op afspraak (§8.6).

### 8.1 De lagen en hun rangorde

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3

  DIR["Dated maintainer directives<br/>Robert"]:::human
  LOG["directive-changelog.md<br/>24 in force, 12 replaced"]:::store

  subgraph CORE["Loaded in every session"]
    AC["AGENT-CORE block<br/>13 rules, identical in three files"]:::gate
    CM["CLAUDE.md core<br/>87 lines, limit 230"]:::store
    OW["OPENWOLF.md<br/>via @ import"]:::store
    RA["Always-loaded rules<br/>sat-ground-truth, discord, openwolf"]:::store
  end

  subgraph LAZY["Loaded on demand"]
    RP["Path-loaded rules<br/>firmware-coding, navigation"]:::store
    SK["Skills and commands<br/>loaded when invoked"]:::agent
    GD["Guides in docs/guides<br/>read before the step"]:::store
  end

  subgraph ADR["ADR layer"]
    AB["Binding ADRs<br/>10, each names a gate"]:::gate
    AS["Other Accepted ADRs<br/>reviewed, no gate"]:::store
  end

  subgraph SAT["SAT ground truth order, ADR-292"]
    S1["1 Recorded decisions<br/>private register"]:::human
    S2["2 Our SAT implementation"]:::store
    S3["3 OpenTherm spec, app notes,<br/>field data"]:::store
    S4["4 Reference only<br/>Alex Wijn SAT, latest 5.x"]:::ext
    S1 --> S2 --> S3 --> S4
  end

  OTH["AGENTS.md and copilot-instructions<br/>own copies of detail rules"]:::ext

  DIR -->|"rule text goes where it applies"| CM
  DIR -.->|"history"| LOG
  AC --- CM
  CM -->|"imports"| OW
  CM -->|"points to"| RA
  CM -->|"points to"| RP
  CM -->|"points to"| GD
  CM -->|"points to frontmatter"| AB
  CM -->|"Accepted is binding"| AS
  RA --> S1
  AC -->|"same block, CLAUDE.md wins"| OTH
  SK -.->|"must follow"| CM
```

| Laag | Wat erin staat | Rangorde en reikwijdte | Bron |
|---|---|---|---|
| Maintainer-directive | Gedateerde uitspraak van Robert (maintainer), vaak letterlijk geciteerd | Hoogste gezag. De tekst staat in het bestand waar hij geldt; de geschiedenis in de changelog (24 geldende, 12 vervangen rijen) | `docs/process/directive-changelog.md:3-6`, `docs/process/directive-changelog.md:12-35`, `docs/process/directive-changelog.md:41-52` |
| AGENT-CORE-blok | Dertien kernregels: lijnen, rollen, DM-standaard, taken, bewijs, build ledger, flashen, firmwareregels, versies, lanes, poorten, Discord, statusberichten (was twaalf; "Build ledger" is nieuw. De bewijsregel zegt nu ook wat een waiver is: Roberts eigen woorden, de tekst van het AC, het restrisico en een vervolgtaak. De firmwareregel verbiedt inkomend HTTPS en WSS, staat uitgaand TLS alleen toe met PSRAM (ADR-218) en noemt UART0 de PIC-link) | Woord voor woord gelijk in `CLAUDE.md`, `AGENTS.md` en `.github/copilot-instructions.md`. Waar een ander bestand afwijkt, wint `CLAUDE.md` | `CLAUDE.md:12-30`, `CLAUDE.md:15`, `AGENTS.md:7-25`, `.github/copilot-instructions.md:3-21` |
| Rest van `CLAUDE.md` | Taakdiscipline, vier ontwerpprincipes, verwijzing naar de bindende ADR's, build- en flashregels, bugfixregel, push-beleid, releaseflows, en één alinea met de verwijzingen naar rules, gidsen en changelog | Elke Claude-sessie, volledig geladen. 87 regels en 14 KB (was 193 regels; "instruction diet" van 2026-12-11), testlimiet 230 | `CLAUDE.md:32-87`, `tests/test_claude_md_core.py:3`, `tests/test_claude_md_core.py:15`, commit 94b5584a8 |
| `.wolf/OPENWOLF.md` | OpenWolf-protocol: `.wolf/do-not-repeat.md` lezen vóór code, `cerebrum.md` op aanvraag, verplichte buglog. De hooks houden `anatomy.md` en `memory.md` bij; lezen van `anatomy.md` is sinds 2026-12-11 niet meer verplicht | Geïmporteerd met `@.wolf/OPENWOLF.md`; alleen voor Claude | `CLAUDE.md:3`, `.wolf/OPENWOLF.md:5-17`, `.wolf/OPENWOLF.md:49-65` |
| Altijd-geladen rules | `sat-ground-truth.md` (29 regels), `discord.md` (39 regels, geen `paths:`), `openwolf.md` (alleen `description` en `globs: **/*`). **Gewijzigd op 2026-12-22 (TASK-3464):** alleen `openwolf.md` laadt nog altijd; de andere twee laden op pad, en de coördinator en de comms-sessie lezen ze bij de start | Elke Claude-sessie | `.claude/rules/sat-ground-truth.md:3`, `.claude/rules/discord.md:3`, `.claude/rules/openwolf.md:1-4` |
| Pad-geladen rules | `firmware-coding.md` (`src/**`, `test/**`, `safeboot/**`) en `navigation.md` (`src/**`, `docs/c4/**`, `other-projects/**`). Voor SAT wijst `navigation.md` naar `other-projects/SAT-develop/` ("reference"), onze eigen `firmware-sat-spec.md` en de 5.1.0-delta; `thermo-nova-spec.md` staat er niet meer bij | Pas bij lezen of bewerken van een passend pad | `.claude/rules/firmware-coding.md:1-10`, `.claude/rules/navigation.md:1-6`, `.claude/rules/navigation.md:21`, `.claude/rules/navigation.md:49` |
| Skills en commando's | 12 skills in `.claude/skills/`, 2 commando's in `.claude/commands/` | Laden bij aanroep. Zes skills dragen `disable-model-invocation: true` en zijn alleen door de mens te starten: `beta-prerelease`, `flash`, `release`, `release-2x`, `update-docs`, `update-docs-2x`. `beta-release-2x` hoort daar bewust niet bij; de nieuwe `dl-remote-telemetry` ook niet | `.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/flash/SKILL.md:4`, `.claude/skills/beta-release-2x/SKILL.md:1-4` |
| Bindende ADR's | ADR-088, 091, 097, 101, 146, 177, 201, 217, 239, 242, elk met de poort in het frontmatterveld `gate:`. Ongewijzigd: geen van de 48 nieuwe ADR's is bindend | Accepted is bindend; terugdraaien alleen met een vervangende ADR. De frontmatter `binding: true` is de enige lijst: `CLAUDE.md` en `AGENTS.md` noemen sinds 2026-12-11 geen nummers meer | `CLAUDE.md:57`, `CLAUDE.md:59`, `scripts/adr_governance.py:91-95`, `tests/test_adr_governance.py:164-176` |
| Overige Accepted ADR's | Vóór 2026-12-11 somde `CLAUDE.md` elf structurele ADR's op (044, 051, 056, 077, 078, 079, 080, 081, 090, 167, 180); die lijst is weg en leeft nergens anders voort. De ADR's zelf gelden onverkort | Beoordeeld bij review, geen automatische poort | `CLAUDE.md:59`, commit 94b5584a8 |
| SAT-grondwaarheid (gewijzigd 2026-11-21) | Vier treden: (1) de vastgelegde besluiten van Sergeant D (SAT-ontwerper) en Robert, (2) onze eigen SAT-implementatie, (3) de OpenTherm-specificatie, de application notes en velddata van testers, (4) alleen als referentie de SAT van Alex Wijn (auteur van de SAT-integratie) op de laatste 5.x-release; thermo-nova is sinds ADR-329 (2026-12-07) alleen nog historie | Eigen rangorde binnen het SAT-domein. Waar code en een vastgelegd besluit verschillen, wint het besluit en is de code een bug. ADR-292 (Accepted 2026-11-21) vervangt ADR-196 | `.claude/rules/sat-ground-truth.md:6-15`, `CLAUDE.md:18`, `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:1-12` |
| Guides | Build en bench, versiebeleid, worktrees, backlog-CLI, PR-checklist | Op aanwijzing van `CLAUDE.md`, vóór de betreffende stap | `CLAUDE.md:36`, `CLAUDE.md:40`, `CLAUDE.md:65`, `CLAUDE.md:83`, `CLAUDE.md:87` |
| Ontwerpprincipes | Vier principes in `CLAUDE.md` (was elf): open vragen per DM, eerst open source hergebruiken (2026-10-14), "Explain the number" (vóór een meting opschrijven welk resultaat de beslissing verandert en wat de ruisvloer is) en "Sequence verifiable units" (werk knippen in eenheden die elk controleerbaar eindigen). KISS, YAGNI, de minimale wijziging en de regels over commentaar en documentatie staan sinds 2026-12-11 alleen nog in `AGENTS.md` | Afspraak en reviewerlens; geen poort. De OSS-vergelijking hoort in skillstap 2 (ontwerp), vóór er code is | `CLAUDE.md:44-47`, `AGENTS.md:47-54`, `.claude/skills/implement-next-task/SKILL.md:143-144` |

Drie details bepalen hoe de lagen zich in de praktijk gedragen:

- **Andere agents krijgen de detailregels niet automatisch.** Het kernblok zegt alleen dat `CLAUDE.md` met zijn `.claude/rules/`-bestanden de volledige regelset is (`CLAUDE.md:15`). `AGENTS.md` (922 regels) draagt daarom eigen kopieën, waaronder het SAT-blok en de ontwerpprincipes van 2026-11-20 (`AGENTS.md:1-3`, `AGENTS.md:255-279`, `AGENTS.md:53-54`). De Copilot-instructies (1.490 regels) dragen het SAT-blok en die principes niet (`SAT-GROUND-TRUTH`, `Explain the number` en `Sequence verifiable` komen in `.github/copilot-instructions.md` niet voor). Hoofdstuk 5 beschrijft die agents; hier telt alleen dat een regel die alleen in een rule-bestand staat de andere agents niet bereikt.
- **De SAT-laag is deels privé (sinds 2026-11-21).** Het beslisregister staat in de privé-repo `OTGW-sat-decisions`, gekoppeld als submodule `docs/sat/decisions/`; publieke bestanden, commits, ADR's en Discord-posts verwijzen naar entries op nummer en citeren ze nooit (`.claude/rules/sat-ground-truth.md:11-12`, `.gitmodules:10-13`). De referentiekopie `other-projects/SAT-develop/` volgt sinds 2026-11-28 de laatste 5.x-release van Alex Wijn (5.1.0 = `9c2fad9`) en wordt alleen bewust ververst, in één commit die tag en commit vastlegt; `evaluate.py` vergelijkt de kopie met de regel (§8.5) (`.claude/rules/sat-ground-truth.md:15`, `.claude/rules/sat-ground-truth.md:28`). De pin `7beaaf5` is nog de historische portcommit, geen waarheid meer (`.claude/rules/sat-ground-truth.md:8`).
- **De ADR-laag heeft een eigen metaregel.** ADR-080 eist dat een nieuwe patroonregel zijn poort in `evaluate.py` of `tests/` noemt, of uitdrukkelijk "guideline-level" heet (`CLAUDE.md:57`, `docs/adr/ADR-080-binding-adr-rules-must-have-a-ci-gate.md:47-59`). Hoofdstuk 10 beschrijft de ADR-kit zelf.

### 8.2 Hoe regels een sessie binnenkomen

```mermaid
sequenceDiagram
  autonumber
  participant CC as Claude Code harness
  participant CTX as Session context
  participant HK as SessionStart hooks
  participant AG as Agent
  participant FS as Repo files

  CC->>CTX: Load CLAUDE.md in full
  CC->>CTX: Follow @ import of .wolf/OPENWOLF.md
  CC->>CTX: Load rules without paths key
  Note over CTX: sat-ground-truth.md, discord.md, openwolf.md
  CC->>HK: Fire SessionStart
  HK->>FS: OpenWolf session-start.js writes _session.json and memory.md header
  HK->>FS: Toolchain hook, remote sessions only
  HK->>FS: Set core.hooksPath to .githooks when unset
  Note over HK: Plus adr-kit guardian hook and a user-level Discord MCP hook
  AG->>FS: First read or edit under src, test or safeboot
  CC->>CTX: Load firmware-coding.md
  AG->>FS: First read or edit under src, docs/c4 or other-projects
  CC->>CTX: Load navigation.md
  AG->>CC: Invoke a skill or slash command
  CC->>CTX: Load that SKILL.md
  AG->>CC: Run /adr-kit:context with a topic
  CC->>CTX: Accepted ADRs for that topic
  Note over AG,FS: Private SAT register is readable only when the submodule is checked out
```

| Moment | Wat laadt of draait | Voorwaarde | Bron |
|---|---|---|---|
| Sessiestart | `CLAUDE.md` plus `@.wolf/OPENWOLF.md` | Altijd | `CLAUDE.md:1-5` |
| Sessiestart | `sat-ground-truth.md`, `discord.md`, `openwolf.md` | Geen `paths:`-sleutel | `tests/test_claude_md_core.py:16-17`, `tests/test_claude_md_core.py:44-47`, `.claude/rules/openwolf.md:1-4` |
| Sessiestart | OpenWolf `session-start.js` (timeout 5 s): verse `_session.json`, kop in `memory.md`, herinnering aan `cerebrum.md` en buglog | Altijd | `.claude/settings.json:11-21`, `.wolf/hooks/session-start.js:25-73` |
| Sessiestart | `session-start-build-toolchain.sh` (timeout 600 s): zet de buildtoolchain klaar | Alleen als `CLAUDE_CODE_REMOTE=true`; overgeslagen als de marker `~/.cache/otgw-toolchain-ready` bestaat | `.claude/settings.json:22-31`, `.claude/hooks/session-start-build-toolchain.sh:14-27` |
| Sessiestart | Inline-hook: `git config core.hooksPath .githooks` | Alleen als de waarde nog niet gezet is | `.claude/settings.json:32-41` |
| Sessiestart | Guardian-hook van de adr-kit-plugin (staleness-detector, blokkeert de sessiestart nooit) | Plugin staat aan | `.claude/settings.json:121-123`, `.claude/adr-kit-guide.md:140` |
| Sessiestart | `ensure-discord-mcp.ps1` | Staat in de user-settings, niet in het project | `docs/guides/discord-mcp-server.md:15` |
| Eerste bestand in `src/`, `test/`, `safeboot/` | `firmware-coding.md` | `paths:`-match | `.claude/rules/firmware-coding.md:1-10` |
| Eerste bestand in `src/`, `docs/c4/`, `other-projects/` | `navigation.md` | `paths:`-match | `.claude/rules/navigation.md:1-6` |
| Skill-aanroep | De betreffende `SKILL.md` | Aanroep door mens of, zonder `disable-model-invocation`, door het model | `.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/beta-release-2x/SKILL.md:1-4` |
| Vóór ontwerpwerk | `/adr-kit:context <topic>` | Voorgeschreven, niet afgedwongen | `CLAUDE.md:57` |
| Vóór elke SAT-beslissing | Het privé-register `docs/sat/decisions/sergeant-d-corrections.md` | Voorgeschreven; leesbaar alleen met de submodule uitgecheckt. Een nieuwe lokale worktree krijgt hem via `post-checkout`, mits de gebruiker toegang heeft | `.claude/rules/sat-ground-truth.md:24`, `.githooks/post-checkout:22-33` |
| Vóór de keuze van een SAT-taak onder TASK-1412 | `docs/sat/sat-low-load-agent-handoff-2026-10-28.md` | Voorgeschreven, niet afgedwongen | `CLAUDE.md:38` |

Of de drie SessionStart-hooks van het project na elkaar of parallel lopen: niet gevonden in de repo; alleen de volgorde van registratie staat vast (`.claude/settings.json:11-42`). Voor planwerk aan firmware zonder een bronbestand te openen laadt er niets vanzelf: `CLAUDE.md` vraagt dan om de twee pad-regels zelf te lezen (`CLAUDE.md:51`).

### 8.3 Eén wijziging langs alle controles

Het diagram volgt één firmware-edit van toolcall tot gepubliceerde zip. Elke stap die kan weigeren noemt zijn exitcode of het woord "rejects"; de overige adviseren of registreren.

```mermaid
sequenceDiagram
  autonumber
  participant AG as Agent
  participant PRE as PreToolUse hooks
  participant POST as PostToolUse hooks
  participant GIT as Git hooks
  participant BLD as build.py and scripts
  participant CI as GitHub Actions
  participant PUB as discord-post-build.sh

  AG->>PRE: Edit a file
  PRE-->>AG: pre-write.js warns on Do-Not-Repeat match, exit 0
  PRE-->>AG: backlog-mcp-guard.py exit 2 on backlog/tasks/*.md
  AG->>POST: Edit applied
  POST-->>AG: post-edit-evaluate.py runs evaluate --quick on .ino .cpp .h
  Note over POST,AG: exit 2 with the FAIL lines only when evaluate returns 1
  AG->>AG: Host tests red on old code, green on fix
  AG->>AG: bin/bump-prerelease.sh stages every banner
  AG->>GIT: git commit
  GIT-->>AG: pre-commit 0 rejects any staged submodule pointer
  GIT-->>AG: pre-commit 1 rejects when the bump is missing
  GIT-->>AG: pre-commit 1b rejects a staged task file with a duplicate id
  Note over GIT: pre-commit 1c only warns on Done with an open AC
  GIT-->>AG: pre-commit 2 adr-judge rejects a declarative ADR violation, no LLM
  Note over GIT: pre-commit 3 adr-suggest is off by default
  GIT-->>AG: commit-msg 0 rejects a register pointer the subject does not name
  GIT-->>AG: commit-msg 1 rejects without TASK-NNN or exemption tag
  GIT-->>AG: commit-msg 1b rejects a future time in a docs adr or skill subject
  GIT-->>AG: commit-msg 2 rejects when the task file is not in the index
  AG->>BLD: assert-head.sh, then build esp32-combo under the machine-wide lock
  BLD-->>AG: build.py refuses submodule drift, check_app_size.py stops the build above 98 percent of app0
  Note over AG: Bench-tester flashes and gives its OK, see chapter 7
  AG->>GIT: git push origin dev
  GIT-->>AG: pre-push 1 rejects a task id that origin/dev has under another file name
  GIT-->>AG: pre-push 2 rejects a firmware commit without its own bump
  Note over GIT: pre-push 3 warns on orphaned test references
  GIT-->>AG: pre-push 4 rejects a hoisted Arduino prototype
  GIT-->>AG: pre-push 5 push gate rejects dash, address, local path, stray gitlink
  AG->>CI: Push arrives on dev
  CI-->>AG: evaluate.yml runs evaluate --quick on every push
  CI-->>AG: push-hygiene.yml reads the added lines of every push
  CI-->>AG: build.yml compiles esp32-combo unless docs-only
  CI-->>AG: adr-governance.yml only when ADR paths change
  AG->>PUB: Post the zip
  PUB-->>AG: exit 2 unless githash is HEAD, tag is new and src is clean
```

De hooks rond één toolcall, uit `.claude/settings.json:43-119` (ongewijzigd: 10 registraties):

| Gebeurtenis | Matcher | Hook | Effect | Kan weigeren | Bron |
|---|---|---|---|---|---|
| PreToolUse | `Read` | `pre-read.js` | Hint uit `anatomy.md` met tokenschatting, waarschuwing bij herhaald lezen | Nee, exit 0 | `.claude/settings.json:89-98`, `.wolf/hooks/pre-read.js:23-63` |
| PreToolUse | `Write\|Edit\|MultiEdit` | `pre-write.js` | Waarschuwt bij een match met `.wolf/do-not-repeat.md` (tot 2026-12-11 een sectie van `cerebrum.md`) | Nee, exit 0 | `.claude/settings.json:99-108`, `.wolf/hooks/pre-write.js:26-66` |
| PreToolUse | `Bash\|Write\|Edit\|MultiEdit` | `backlog-mcp-guard.py` | Weigert Edit, Write en MultiEdit op `backlog/tasks/*.md`; de melding verwijst sinds 2026-12-11 naar de `backlog`-CLI | Ja, exit 2 | `.claude/settings.json:109-118`, `.claude/hooks/backlog-mcp-guard.py:46-58` |
| PostToolUse | `Write\|Edit` | `post-edit-evaluate.py` | `evaluate.py --quick --no-color` in de worktree van het bestand, alleen bij `.ino`, `.cpp`, `.h`; timeout 25 s in het script, 30 s in de registratie | Ja, exit 2 bij een FAIL; WARN blokkeert niet | `.claude/settings.json:44-54`, `.claude/hooks/post-edit-evaluate.py:21-70` |
| PostToolUse | `Read` | `post-read.js` | Tokenschatting in `_session.json` | Nee | `.claude/settings.json:55-64` |
| PostToolUse | `Write\|Edit\|MultiEdit` | `post-write.js` | Werkt `anatomy.md` en `memory.md` bij, telt edits per bestand | Nee | `.claude/settings.json:65-74`, `.wolf/hooks/post-write.js:41-153` |
| Stop | alle | `stop.js` | Token-ledger, sessieregel in `memory.md`, herinneringen aan buglog en cerebrum | Nee | `.claude/settings.json:76-87`, `.wolf/hooks/stop.js:21-108` |

Twee hooks zijn dus echte poorten; de zes OpenWolf-hooks zijn een adviserende geheugenlaag en eindigen altijd met exit 0 (`.wolf/hooks/pre-write.js:34`, `.wolf/hooks/pre-write.js:120`). De evaluate-hook gaf vóór TASK-1627 nooit een signaal door: het was een inline-commando met een vast pad en `|| true` (`.claude/hooks/post-edit-evaluate.py:4-8`).

De git-hooks in `.githooks/`: vier hooks, met in `pre-commit`, `commit-msg` en `pre-push` samen vijftien controles (was acht). Eén staat standaard uit (adr-suggest) en twee waarschuwen alleen (de Done-poort en de verweesde testverwijzingen); `post-checkout` weigert niets.

| Hook | Pass | Controle | Standaard | Bron |
|---|---|---|---|---|
| `pre-commit` | 0 (nieuw 2026-12-16, TASK-3460) | Elke gestagede wijziging van een submodule-pointer (gitlink) wordt geweigerd; bij een merge mag de pointer van de andere kant mee | Aan | `.githooks/pre-commit:15-30`, `scripts/check_push_hygiene.py:25-27` |
| `pre-commit` | 1 | Een gestaged pad onder `src/OTGW-firmware/` (behalve `version.h`) of `src/libraries/` vraagt een plus- en een minregel op `_VERSION_PRERELEASE` | Aan | `.githooks/pre-commit:32-58` |
| `pre-commit` | 1b (2026-11-25, TASK-3042) | Als er een `backlog/**/*.md` gestaged is: `scripts/check_backlog_task_ids.py` weigert een gestaged taakbestand waarvan het `id:` ook in een ander bestand onder `backlog/tasks`, `backlog/archive/tasks`, `backlog/completed` of `backlog/drafts` staat. Een duplicaat dat de commit niet raakt, blokkeert niet | Aan | `.githooks/pre-commit:60-75`, `scripts/check_backlog_task_ids.py:1-47` |
| `pre-commit` | 1c (nieuw 2026-12-09, TASK-3332) | Een taakbestand dat naar Done gaat met een open AC vraagt per open AC een regel `Waiver AC<N>` met Roberts woorden. De controle kijkt naar de vorm, niet naar de herkomst van het citaat | Waarschuwt alleen: `ENFORCE = False` | `.githooks/pre-commit:77-92`, `scripts/check_done_gate.py:9-25`, `scripts/check_done_gate.py:37` |
| `pre-commit` | 2 | adr-judge uit de plugin-cache toetst de gestagede diff aan de Enforcement-blokken, alleen declaratief: `judge.llm_enabled` staat op false en de aanroep geeft geen `--llm` mee. Zonder Python 3 of zonder plugin slaat de pass zich over met een melding | **Aan sinds 2026-12-11** (Robert, TASK-3398); uit van 2026-05-31 tot die dag | `.githooks/pre-commit:101-149`, `docs/adr/.adr-kit.json` |
| `pre-commit` | 3 | adr-suggest: advies over een ontbrekende ADR, blokkeert nooit | Uit sinds 2026-05-31 | `.githooks/pre-commit:151-193` |
| `commit-msg` | 0 (nieuw, TASK-3493) | Wijzigt de commit de pointer van het privé-register, dan begint het subject met `docs(sat):` of bevat het "register pointer" | Aan | `.githooks/commit-msg:39-57` |
| `commit-msg` | 1 | Commit met `src/OTGW-firmware/`, `src/libraries/`, `docs/` of `backlog/` noemt een `TASK-NNN`, of draagt `[no-task]` of een subject `chore(housekeeping\|release\|meta\|daily-report):` | Aan | `.githooks/commit-msg:59-103` |
| `commit-msg` | 1b (2026-11-26, TASK-3098) | Een subject dat met `docs(adr)` of `docs(skill)` begint en `Robert` of `Accepted` bevat, mag geen tijd (`YYYY-MM-DD HH:MM` of `YYYY-MM-DD ~HH:MM`) noemen die later is dan de auteursdatum van de commit. Een tijd in het verleden en een gepland slot zonder datum passeren | Aan | `.githooks/commit-msg:105-121`, `scripts/check_commit_subject_time.py:1-49` |
| `commit-msg` | 2 | Elke genoemde `TASK-NNN` heeft een taakbestand in de index, onder `backlog/tasks`, `backlog/archive/tasks` of `backlog/completed`. De weigertekst noemt beide uitwegen in één regel (TASK-3095) | Aan | `.githooks/commit-msg:123-159`, `.githooks/commit-msg:141` |
| `pre-push` | 1 (2026-11-26, TASK-3096) | Een taakbestand dat in het pushbereik is toegevoegd, mag geen id hebben dat `origin/dev` al onder een andere bestandsnaam heeft. Dezelfde bestandsnaam is dezelfde taak; een bestand dat het bereik zelf verwijdert, telt niet. Is `origin/dev` niet gefetcht, dan waarschuwt de hook en slaat hij over | Aan | `.githooks/pre-push:34-38`, `scripts/check_backlog_task_ids.py:63-115` |
| `pre-push` | 2 (nieuw, TASK-3306) | Elke gepushte commit die `src/OTGW-firmware/` of `src/libraries/` wijzigt, draagt zijn eigen bump. `main`, `release/*` en tags vallen erbuiten | Aan | `.githooks/pre-push:39-45`, `scripts/check_prerelease_bump.py:2-19` |
| `pre-push` | 3 (nieuw, TASK-3331) | Een naam die een gepushte commit uit `src/` haalt of hernoemt, mag niet meer voorkomen in een test die de push ongemoeid laat | Waarschuwt; weigert vanaf 2026-12-23. De hookcommentaren en de README noemen die datum de vroegste en vragen eerst een ja van de coördinator, maar de code schakelt op de datum zelf (S8.36) | `.githooks/pre-push:46-51`, `scripts/check_orphaned_test_refs.py:51`, `scripts/check_orphaned_test_refs.py:171` |
| `pre-push` | 4 (nieuw, TASK-3494) | Raakt de push een `.ino` of `.h` van de firmware, dan draait `tests/test_ino_prototype_hoisting.py` tegen de gepushte boom | Aan | `.githooks/pre-push:52-56`, `scripts/check_ino_hoisting_pre_push.py:2-16` |
| `pre-push` | 5 (nieuw 2026-12-19, TASK-3592) | De mechanische push-poort, alleen voor `dev`: geen gitlink behalve de registerpointer en, sinds 2026-12-21, de OpenTherm-library met "library pointer" in het subject; in toegevoegde regels geen kort of lang gedachtestreepje, geen unit-id, geen IPv4-adres en geen lokaal pad; geen `src/` of `tests/` in een commit die met `docs(` of `backlog:` begint | Aan | `.githooks/pre-push:57-59`, `scripts/check_push_gate.py:2-24`, `.githooks/README.md:46` |
| `post-checkout` | | Nieuwe worktree krijgt zijn submodules, nu ook het privé-register als de gebruiker toegang heeft; mislukt nooit | Aan | `.githooks/post-checkout:13-34` |

De reden voor `pre-push` staat in de hook zelf: een rebase draait geen commit-hooks, dus een weggevallen bump of een dubbel taak-id wordt pas hier gezien (`.githooks/pre-push:6-9`, `.githooks/README.md:40`). Geen van de vijf controles kijkt naar een push naar `main` of naar een force-push; controles 2 tot en met 4 slaan `main` en `release/*` juist over en controle 5 geldt alleen voor `dev` (`scripts/check_push_gate.py:160-161`, `scripts/check_ino_hoisting_pre_push.py:8`).

De git-hooks werken alleen als `core.hooksPath` naar `.githooks` wijst. In een verse clone is dat niet zo (`.githooks/README.md:3-9`); de SessionStart-hook zet het voor Claude-sessies (`.claude/settings.json:32-41`), en in deze repo wijst de waarde naar het absolute pad van de hoofdboom zodat elke worktree dezelfde hooks gebruikt (`docs/guides/worktrees.md:52`).

Naast de hooks weigeren deze scripts zelf een stap:

| Script | Wat het weigert | Aangeroepen door | Bron |
|---|---|---|---|
| `build.py` (lock en jobs) | Een tweede gelijktijdige build wacht, standaard 120 minuten; hoogstens 6 compiler-jobs (was 4, sinds 2026-12-19) | Elke build via de wrappers | `build.py:2728-2746`, `build.py:3423-3436` |
| `build.py` (submodules, nieuw, TASK-3639) | Exit 2 als de OpenTherm- of SimpleTelnet-submodule op een andere commit staat dan HEAD vastlegt, of gewijzigde getrackte bestanden heeft; `OTGW_SUBMODULE_DRIFT_OK=<reden>` maakt er een waarschuwing van | Elke build via de wrappers | `build.py:3484-3488`, `scripts/submodule_check.py:80-110` |
| `scripts/check_app_size.py` (2026-11-16, TASK-1993) | WARN boven 95 %, FAIL boven 98 % van het `app0`-slot; een FAIL stopt de build met exit 1. Ook een WARN als de image niet past in het oude slot van 2240K | `build.py`, alleen lokaal: CI roept `pio run` direct aan | `build.py:2841-2850`, `scripts/check_app_size.py:17-47`, `.github/workflows/build.yml:76-77` |
| `scripts/check_rtc_layout.py` (ADR-239) | Exit 1 als een RTC-record in de eerste 32 bytes ligt die de safeboot-updater gebruikt | `build.py`, op elke ESP32-ELF | `build.py:2869-2876` |
| `scripts/assert-head.sh` (2026-11-26) | Exit 1 als HEAD niet de aangekondigde hash is | Handmatig, vlak vóór BUILD START; `build.py` roept het niet aan | `scripts/assert-head.sh:1-10`, `docs/guides/agent-build-and-bench.md:7` |
| `scripts/discord-post-build.sh` | Exit 2 als de zip-githash niet HEAD is, de tag al gepubliceerd of niet nieuwer is, `src/` vuil is of de zip te groot is | De sessie die een alpha-zip post | `scripts/discord-post-build.sh:34-90` |
| `scripts/buildledger.py check --for publish` (nieuw, TASK-3176, TASK-3466) | Een publicatie zonder volledig ledger; een soakregel onder 60 minuten zonder klasse, reden en referentiebuild | De coördinator, vlak vóór de publicatie | `docs/guides/agent-build-and-bench.md:71`, `.claude/skills/beta-release-2x/SKILL.md:388` |
| `scripts/beta_publish.py` | Een verdict dat geen PASS is, een soak onder 60 minuten of van klasse small, een stabiele tag; `--soak-waiver` met Roberts woorden heft alleen de 60 minuten op (2026-12-21, TASK-3636) | De sessie die een publieke beta uitbrengt | `scripts/beta_publish.py:177-205`, `.claude/skills/beta-release-2x/SKILL.md:381-382` |

### 8.4 De vijf ringen van handhaving

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  classDef risk fill:#ffffff,stroke:#b42318,color:#151a1f,stroke-dasharray:4 3

  E["Edit"]:::agent --> R1
  subgraph R1["Ring 1: Claude hooks"]
    G1["backlog guard<br/>exit 2"]:::gate
    G2["post-edit evaluate<br/>exit 2 on FAIL"]:::gate
    A1["OpenWolf hooks<br/>advice only"]:::store
  end
  R1 --> R2
  subgraph R2["Ring 2: git hooks"]
    G3["bump check, on commit<br/>and again on push"]:::gate
    G4["TASK id and task file"]:::gate
    G4B["duplicate task id<br/>and subject time"]:::gate
    PP["pre-push gate, new<br/>dash, address, path, gitlink"]:::gate
    G3B["adr-judge, declarative<br/>ON since 2026-12-11"]:::gate
    OFF["Done gate and orphaned refs<br/>warn only"]:::store
  end
  R2 --> R3
  subgraph R3["Ring 3: evaluate.py"]
    G5["39 quick checks"]:::gate
    A2["8 full-run checks"]:::store
  end
  R3 --> R4
  subgraph R4["Ring 4: tests, local only"]
    G6["run_tests.py<br/>incl. drift, governance and hook tests"]:::gate
  end
  R4 --> R5
  subgraph R5["Ring 5: CI on push to dev"]
    G7["evaluate.yml"]:::gate
    G10["push-hygiene.yml, new"]:::gate
    G8["build.yml esp32-combo"]:::gate
    G9["adr-governance.yml<br/>ADR paths only"]:::gate
  end
  R5 --> OUT["Published build"]:::ship
  BY["Bypass variables and --no-verify"]:::risk -.-> R2
  BASH["Bash edit of a task file"]:::risk -.->|"not checked"| G1
  CONV["Convention only: hard stops, wrapper build,<br/>bench-tester flashes, DM route, status reports"]:::risk -.-> OUT
```

| Ring | Mechanisme | Omvang | Waar het draait | Bron |
|---|---|---|---|---|
| 1 | Claude-hooks | 10 registraties: SessionStart 3, PreToolUse 3, PostToolUse 3, Stop 1; twee kunnen weigeren. Ongewijzigd | Elke Claude-sessie | `.claude/settings.json:11-119` |
| 2 | Git-hooks | 4 hooks. `pre-commit` 6 passes (0, 1, 1b, 1c, 2, 3), `commit-msg` 4 (0, 1, 1b, 2), `pre-push` 5: samen 15 controles (was 8), waarvan 1 standaard uit en 2 alleen waarschuwend; daarnaast `post-checkout`, dat niets weigert | Bij elke commit en push, mits `core.hooksPath` gezet | `.githooks/pre-commit:15-193`, `.githooks/commit-msg:39-159`, `.githooks/pre-push:1-60`, `.githooks/post-checkout:15-34` |
| 3 | `evaluate.py` | 47 checks (was 43), 39 in `--quick` (was 35), 8 alleen in de volledige run; exitcode 1 bij FAIL, 2 bij meer dan 5 WARN. Nieuw: `check_mqtt_pace_single_owner` (ADR-265), `check_sat_reference_snapshot` (TASK-3040), `check_generated_headers_current` (TASK-3638) en `check_host_cxx_tests` (alleen INFO, TASK-3538). De quick-run op HEAD in deze checkout: 117 resultaten, 108 PASS, 1 WARN (de SAT-referentie is niet uitgecheckt), 0 FAIL, 8 INFO | Handmatig, post-edit-hook, CI | `evaluate.py:4050-4089`, `evaluate.py:4093-4100`, `evaluate.py:4127-4131` |
| 4 | Tests | 599 `tests/test_*.py` (was 380) en 34 Python-drivers `test/host/test_*.py` die de C++-harnassen bouwen en draaien; die laatste draaien ook buiten Windows, met `--host-gxx` of `OTGW_HOST_GXX=1` en g++ of clang++. 4 bestanden tegelijk, 600 s per bestand, met een hoger minimum voor drie lange bestanden; de runner telt nu ook overgeslagen tests en noemt de reden (TASK-3538) | Alleen lokaal via `scripts/run_tests.py`; in CI draait alleen `tests/test_adr_governance.py`, via `adr-governance.yml` | `scripts/run_tests.py:62-68`, `scripts/run_tests.py:236-237`, `scripts/run_tests.py:264-272`, `.github/workflows/adr-governance.yml:59-60` |
| 5 | CI | 9 workflows (was 8). Bij een push naar `dev` draaien er hoogstens 4: `evaluate.yml` en het nieuwe `push-hygiene.yml` altijd, `build.yml` behalve bij docs-only, `adr-governance.yml` alleen bij ADR-paden. `push-hygiene.yml` draait ook op `lane/**` | GitHub Actions | `.github/workflows/evaluate.yml:3-15`, `.github/workflows/push-hygiene.yml:8-12`, `.github/workflows/build.yml:9-27`, `.github/workflows/adr-governance.yml:20-33` |

De 39 quick-checks naar inhoud (eigen indeling van de aanroepen in `evaluate.py:4050-4089`):

| Groep | Aantal | Voorbeelden |
|---|---|---|
| Basis | 4 | structuur, buildsysteem, versie, en de melding of er een C++-compiler voor de hosttests is |
| Firmwareregels | 7 | PROGMEM, geen ArduinoJson, binary-safe vergelijken, ESP-abstractie, JSON-buffer, settings-snapshots, dispatchtabellen in PROGMEM |
| Async en taakeigendom | 6 | OT-frame-queue, PIC-UART, OT-Direct 25238, tijdgrens, webserver-retry, settings-writer |
| MQTT, HA en REST | 16 | statusburst (ADR-088), de pacer-bedrading en het ene eigenaarschap van de outboxgrens (ADR-265) |
| Web-UI en gegenereerde bestanden | 2 | design-system-drift (ADR-091), verouderde PROGMEM-headers |
| Governance | 4 | `check_adr_gates`, `check_backlog_hygiene`, `check_adr_references_resolve`, `check_sat_reference_snapshot` |

De tests in ring 4 bewaken het regelsysteem zelf:

| Test | Wat hij vasthoudt | Bron |
|---|---|---|
| `tests/test_agent_core_block.py` | Het AGENT-CORE-blok staat in alle drie de bestanden, is identiek en bevat de kernregels, ook het registerpad `docs/sat/decisions/sergeant-d-corrections.md` de zin over `rest_max_inflight` en, nieuw, die over inkomend HTTPS en uitgaand TLS (ADR-218); `AGENTS.md` prijst de backlog-MCP niet aan | `tests/test_agent_core_block.py:36-57` |
| `tests/test_claude_md_core.py` | `CLAUDE.md` maximaal 230 regels; elke verwijzing bestaat; altijd-geladen rules zonder `paths:`, pad-rules met `paths:`; het SAT-blok staat niet in `CLAUDE.md` | `tests/test_claude_md_core.py:15-59` |
| `tests/test_sat_ground_truth_block.py` (2026-11-21) | Het SAT-blok is identiek in het rule-bestand en `AGENTS.md`, maakt onze implementatie leidend ("our implementation is leading", "Reference, not leading"), noemt het privé-register, eist sinds ADR-329 dat de SAT-rij van de navigatie niet meer naar `thermo-nova-spec.md` wijst en verbiedt het oude pad `other-projects/SAT-releases-thermo-nova/`. De bestaanscheck van het register en de vergelijking met `UPSTREAM_COMMIT` worden overgeslagen zonder de submodules | `tests/test_sat_ground_truth_block.py:31-57`, `tests/test_sat_ground_truth_block.py:59-99` |
| `tests/test_adr_governance.py` | Het ADR-blok in `CLAUDE.md` is gelijk aan dat in `AGENTS.md`, wijst naar `binding: true` en somt geen nummers op; een genoemde `check_*`-poort bestaat | `tests/test_adr_governance.py:156-176`, `scripts/adr_governance.py:159-163` |
| `tests/test_thermo_nova_pin.py` (2026-11-16, TASK-2008) | Een sha256-manifest van 127 bestanden voor de thermo-nova-commit `7beaaf5`; de manifestcheck draait altijd, de vergelijking met de lokale kopie in `other-projects/SAT-releases-thermo-nova` wordt zonder submodule overgeslagen. De docstring rust nog op de SAT-regel van vóór 2026-11-21 (S8.30) | `tests/test_thermo_nova_pin.py:1-13`, `tests/test_thermo_nova_pin.py:22-23`, `tests/test_thermo_nova_pin.py:49-63` |
| Hook- en scripttests | Van vóór 2026-11-29: `test_backlog_task_id_check`, `test_backlog_prepush_task_id`, `test_commit_subject_time`, `test_commit_msg_hook_text`, `test_assert_head`, `test_app_size_check`. Nieuw: `test_push_gate`, `test_push_hygiene`, `test_prepush_bump_check`, `test_check_orphaned_test_refs`, `test_check_ino_hoisting_pre_push`, `test_commit_msg_register_pointer`, `test_done_gate`, `test_submodule_drift`, `test_buildledger` en `test_sat_reference_snapshot_3040` | `.githooks/README.md:30-46`, `.githooks/README.md:58`, `tests/test_push_gate.py:1-6`, `tests/test_commit_msg_hook_text.py:1-13`, `tests/test_assert_head.py:1-14` |

De `--changed`-modus van `run_tests.py` negeert `.claude/`, `docs/` en `*.md`, zodat een wijziging aan `CLAUDE.md` of een rule zelf geen test selecteert (`scripts/run_tests.py:74-75`, `scripts/run_tests.py:199-200`). De skill `update-docs-2x` vangt een deel daarvan op: bij een gewijzigde `CLAUDE.md` of `AGENTS.md` schrijft hij `tests/test_adr_governance.py` voor, niet de twee drifttests (`.claude/skills/update-docs-2x/SKILL.md:283`).

### 8.5 Handhavingsmatrix

Legenda bij de kolom Mechanisme: **blokkeert** (weigert de stap), **waarschuwt** (meldt, laat door), **test** (lokaal of CI), **afspraak** (geen technisch middel gevonden).

| Regel | Mechanisme | Wat het blokkeert | Omzeilbaar via | Bron |
|---|---|---|---|---|
| Taakbestanden nooit direct bewerken | Blokkeert: PreToolUse `backlog-mcp-guard.py` | Edit, Write, MultiEdit op `backlog/tasks/*.md` | Bash (bijv. `sed -i`), paden onder `backlog/archive/tasks/`, een onleesbare payload (fail-open) | `.claude/hooks/backlog-mcp-guard.py:35-58` |
| `evaluate.py --quick` zonder nieuwe FAIL | Blokkeert: PostToolUse-hook plus CI `evaluate.yml` | Meldt de FAIL-regels na een edit van `.ino`, `.cpp`, `.h`; CI-run rood bij PR en push naar `dev` | Hook: timeout van 25 s laat door; edits buiten die extensies | `.claude/hooks/post-edit-evaluate.py:48-70`, `.github/workflows/evaluate.yml:3-34` |
| Firmwarecommit draagt een prerelease-bump | Blokkeert: `pre-commit` pass 1 en, nieuw, `pre-push` 2 en CI `push-hygiene.yml` per commit | De commit of de push, exit 1 | `OTGW_BUMP_HOOK_DISABLE=1` (alleen voor de maintainer; de weigertekst noemt hem niet meer), `--no-verify`. CI ziet het dan alsnog, na de push | `.githooks/pre-commit:34-58`, `.githooks/pre-commit:8-9`, `.githooks/pre-push:39-45`, `scripts/check_push_hygiene.py:22-23` |
| Bump alleen via `bin/bump-prerelease.sh` | Afspraak; het script zelf weigert alleen een huidige tag buiten `^[a-zA-Z]+\.[0-9]+$` | Niets tegen een handmatige bump: `pre-commit` pass 1 kijkt alleen of `_VERSION_PRERELEASE` wijzigt | Handmatig `version.h` bewerken | `bin/bump-prerelease.sh:13-16`, `.githooks/pre-commit:43-47` |
| Geen dubbel taak-id in een commit (2026-11-25) | Blokkeert: `pre-commit` pass 1b | De commit, exit 1, alleen als een gestaged bestand in de duplicaatgroep zit | `OTGW_TASKID_HOOK_DISABLE=1`, `--no-verify` | `.githooks/pre-commit:60-75`, `scripts/check_backlog_task_ids.py:44-47` |
| Commit noemt `TASK-NNN` | Blokkeert: `commit-msg` pass 1 | De commit, exit 1 | `OTGW_TASK_HOOK_DISABLE=1`, `--no-verify`, `[no-task]`, `chore(...)`-subject. De pass dekt `CLAUDE.md`, `AGENTS.md`, `.github/` en `.claude/` niet | `.githooks/commit-msg:18-21`, `.githooks/commit-msg:59-103` |
| Geen toekomstige tijd in een `docs(adr)`- of `docs(skill)`-subject (2026-11-26) | Blokkeert: `commit-msg` pass 1b | De commit, exit 1 | `OTGW_TASKID_HOOK_DISABLE=1`, `OTGW_TASK_HOOK_DISABLE=1` (die verlaat de hook eerder), `--no-verify` | `.githooks/commit-msg:30-33`, `.githooks/commit-msg:105-121`, `scripts/check_commit_subject_time.py:19-49` |
| Elke `TASK-NNN` heeft een taakbestand | Blokkeert: `commit-msg` pass 2 | De commit, exit 1 | `OTGW_TASK_HOOK_DISABLE=1`, `--no-verify` | `.githooks/commit-msg:123-159` |
| Push voegt geen taak-id toe dat `origin/dev` al anders heeft (2026-11-26) | Blokkeert: `pre-push` 1 | De push, exit 1 | `OTGW_TASKID_HOOK_DISABLE=1`; `git push --no-verify` (standaard git-gedrag, niet in de repo beschreven); een niet-gefetchte `origin/dev` geeft alleen een waarschuwing; zonder Python 3 waarschuwt de hook en slaat hij alle vijf de controles over | `.githooks/pre-push:29-38`, `scripts/check_backlog_task_ids.py:86-115` |
| Wijziging respecteert Enforcement-blokken (ADR-101, ADR-177) | Blokkeert sinds 2026-12-11: `pre-commit` pass 2, alleen de declaratieve regels | De commit, met de exitcode van adr-judge | `ADR_KIT_HOOK_DISABLE=1` (volgens het hookcommentaar verboden voor lanewerk, niet afgedwongen); een machine zonder de plugin slaat de pass over; draait niet in CI | `.githooks/pre-commit:101-149` |
| Geen losse submodule-pointer (nieuw 2026-12-16) | Blokkeert: `pre-commit` pass 0, `commit-msg` pass 0 (alleen het register), `pre-push` 5 en CI `push-hygiene.yml` | De commit of de push | `OTGW_GITLINK_ALLOW=1`, bedoeld voor de register- en de librarypointer; de uitzonderingen verschillen per controle (S8.35) | `.githooks/pre-commit:15-30`, `.githooks/commit-msg:39-57`, `.githooks/README.md:34-36` |
| Geen gedachtestreepje, unit-id, IPv4-adres of lokaal pad in wat een push toevoegt (nieuw 2026-12-16 en 2026-12-19) | Blokkeert: `pre-push` 5 op `dev`; CI `push-hygiene.yml` leest hetzelfde na de push, zonder de padcontrole | De push, exit 1; de CI-run rood | `OTGW_PREPUSH_SKIP=<reden>`, zichtbaar op stderr; een lijst uitgezonderde paden in elk script. De handmatige controle door de coördinator blijft tot Robert zegt dat ze weg mag | `scripts/check_push_gate.py:11-24`, `scripts/check_push_gate.py:47-58`, `.github/workflows/push-hygiene.yml:3-6` |
| Geen code in een docs-commit (nieuw 2026-12-19) | Blokkeert: `pre-push` 5 | Een commit met `docs(` of `backlog:` als subject die `src/` of `tests/` raakt | `OTGW_PREPUSH_SKIP=<reden>` of een ander subject | `scripts/check_push_gate.py:15-16` |
| Een test gebruikt geen naam die uit `src/` verdween (nieuw) | Waarschuwt: `pre-push` 3; weigert vanaf 2026-12-23 | Nog niets | `OTGW_ORPHANREF_HOOK_DISABLE=1`, `scripts/orphaned_test_refs.allow` | `.githooks/README.md:44`, `scripts/check_orphaned_test_refs.py:51` |
| Geen prototype-hoist in een `.ino` (nieuw) | Blokkeert: `pre-push` 4 | De push, exit 1 | `OTGW_HOISTING_HOOK_DISABLE=1` | `scripts/check_ino_hoisting_pre_push.py:2-16` |
| Nieuwe worktree heeft submodules | Hook `post-checkout`, mislukt nooit | Niets | `OTGW_SUBMODULE_HOOK_DISABLE=1` | `.githooks/post-checkout:13-34` |
| Geen ArduinoJson (ADR-146) | Blokkeert: `check_no_arduinojson`, in `--quick` | FAIL in evaluate | | `evaluate.py:2885-2886`, `evaluate.py:4055` |
| String-literals in flash | Blokkeert: `check_progmem_compliance`, in `--quick` | FAIL in evaluate | | `evaluate.py:2795-2804` |
| Geen rauwe `#ifdef ESP32/ESP8266` buiten Platform | Blokkeert: `check_esp_abstraction_boundary`, baseline 0 | FAIL bij elke overtreding | | `evaluate.py:3494-3534`, `evaluate.py:544` |
| PIC-UART alleen in de task-owner-functies | Blokkeert: `check_pic_uart_task_owns_serial`, in `--quick` | FAIL in evaluate | | `evaluate.py:3688-3696` |
| Geen `String` in hot paths (ADR-180) | Waarschuwt: WARN, alleen in de volledige run | Niets | Valt buiten `--quick` | `evaluate.py:2741-2742`, `evaluate.py:4093` |
| Design-system-drift (ADR-091) | Blokkeert: `check_design_system_drift` | FAIL in evaluate | | `evaluate.py:2270-2275`, `evaluate.py:4080` |
| MQTT-statusburst (ADR-088) | Blokkeert: drie checks in `--quick` | FAIL in evaluate | | `evaluate.py:4073`, `evaluate.py:4078-4079` |
| MQTT-bulkproducenten vragen de gedeelde pacer (ADR-265) | Blokkeert: `check_mqtt_pacer_wiring` en, nieuw, `check_mqtt_pace_single_owner` (alleen `mqttPaceAllows()` en drie benoemde plekken vergelijken de outboxdiepte), beide in `--quick`, hoewel de ADR guideline-level is | FAIL per probleem | | `evaluate.py:2071-2106`, `evaluate.py:4074-4075` |
| ADR-verwijzingen bestaan | Blokkeert: `check_adr_references_resolve`, in `--quick` | FAIL in evaluate | | `evaluate.py:2427-2429`, `evaluate.py:4082` |
| De SAT-referentiekopie staat op de commit die de regel noemt (nieuw, TASK-3040) | Waarschuwt in `--quick`, blokkeert in de volledige run: `check_sat_reference_snapshot` | FAIL alleen in de volledige run, of als de regel zelf geen commit noemt | Zonder de submodule blijft het bij WARN | `evaluate.py:709-730`, `evaluate.py:2108-2120` |
| Gegenereerde PROGMEM-headers volgen hun bron (nieuw, TASK-3638) | Blokkeert: `check_generated_headers_current`, in `--quick` | FAIL in evaluate | | `evaluate.py:2546-2588`, `evaluate.py:4089` |
| Web-UI houdt hoogstens zoveel API-calls open als het apparaat meldt (`rest_max_inflight`), 2 als het niets meldt (ADR-300) | Runtime-grens in de firmware plus de wachtrij in `v2.js`; een test eist de zin in het kernblok. Sinds 2026-12-03 is de grens in de firmware 4, toegelaten op gemeten geheugen, en volgt de web-UI het gemelde getal; de wachtrij begint op 2 | Een extra gelijktijdige REST-call boven de grens | `-DREST_MAX_INFLIGHT=255` zet de grens uit | `CLAUDE.md:24`, `.claude/rules/firmware-coding.md:111`, `src/OTGW-firmware/restAPI.ino:46-47`, `src/OTGW-firmware/restAPI.ino:4124`, `src/OTGW-firmware/data/v2.js:28`, `src/OTGW-firmware/data/v2.js:2656-2657`, `tests/test_agent_core_block.py:50`, commit 00f366d9e |
| Firmware compileert | Blokkeert: CI `build.yml`, `pio run -e esp32-combo` | CI-run rood | Docs-only push start geen build | `.github/workflows/build.yml:18-27`, `.github/workflows/build.yml:76-77` |
| Eén build tegelijk, maximaal 6 jobs (was 4), plus één testronde als tweede zware taak bij processorgebruik onder 60 % en meer dan 16 GB vrij geheugen (2026-12-19) | Blokkeert: lockbestand en jobs-limiet in `build.py`. De grenzen voor de tweede taak zijn afspraak | Tweede build wacht, standaard 120 min | `OTGW_BUILD_LOCK_WAIT` (0 = meteen weigeren); `OTGW_BUILD_JOBS` kan alleen verlagen | `CLAUDE.md:63`, `build.py:2728-2747`, `build.py:3423-3436` |
| App-image onder 98 % van `app0` (2026-11-16) | Blokkeert: `check_app_size.py` vanuit `build.py`, alleen lokaal | De build, exit 1; WARN boven 95 % | Geen variabele gevonden; CI draait de check niet. De tijdelijke grens van 99,5 % voor `esp32-combo` stond in `build.py` en verliep op 2026-11-29 | `build.py:155-168`, `build.py:2841-2850`, `scripts/check_app_size.py:17-47` |
| Gebouwde HEAD is de aangekondigde hash (2026-11-26) | Handmatige scriptweigering `assert-head.sh` | Niets vanzelf: `build.py` roept het niet aan | Het script niet draaien | `scripts/assert-head.sh:1-10`, `docs/guides/agent-build-and-bench.md:7` |
| Alpha-zip komt van HEAD | Blokkeert: `discord-post-build.sh`, exit 2 | Post bij verkeerde githash, oude of dubbele tag, vuile `src/`, te grote zip | Geen variabele gevonden | `scripts/discord-post-build.sh:34-90` |
| Een feit telt pas als het in het build ledger staat (nieuw 2026-11-29) | Afspraak in het kernblok; `buildledger.py check --for publish` weigert een publicatie met gaten | De publicatiestap | Het ledger ligt buiten de repo; een taak kan zonder ledgerregel op Done | `CLAUDE.md:22`, `docs/guides/agent-build-and-bench.md:63-76` |
| Publieke beta: 60 minuten soak op precies die binary | Blokkeert: `beta_publish.py` | De publicatie | `--soak-waiver "<Roberts woorden>"`; de spanning met de skilltekst staat in hoofdstuk 7 | `scripts/beta_publish.py:177-205` |
| Instructieblokken lopen niet uiteen | Test: drift- en governancetests | Lokale testrun rood | Draait niet in CI, behalve `test_adr_governance.py` bij ADR-paden | `tests/test_agent_core_block.py:36-51`, `.github/workflows/adr-governance.yml:59-60` |
| `docs/MANUAL.md` volgt de Engelse hoofdstukken (2026-11-18, TASK-2030) | Test: `tests/test_manual_generated.py`; de handleiding wordt alleen gegenereerd met `scripts/build_manual.py`, nooit met de hand, en `/update-docs-2x` herbouwt haar als een EN-hoofdstuk wijzigt | Lokale testrun rood als een hoofdstuk wijzigt zonder herbouw of als een relatieve link niet oplost | Draait niet in CI | `tests/test_manual_generated.py:2-8`, `.claude/skills/update-docs-2x/SKILL.md:272-278`, commit dce049c59 |
| Nieuwe bindende ADR noemt zijn poort | Waarschuwt: `check_adr_gates` geeft INFO; lint in `adr_governance.py` | Lint faalt als een genoemde `check_*` niet bestaat | | `evaluate.py:3953-3992`, `scripts/adr_governance.py:159-163` |
| OpenWolf: Do-Not-Repeat, buglog | Waarschuwt: Node-hooks, altijd exit 0 | Niets | | `.wolf/hooks/pre-write.js:26-34` |
| Nooit de backlog-MCP-server | Afspraak, plus een test op de tekst van `AGENTS.md` | Niets | | `CLAUDE.md:20`, `tests/test_agent_core_block.py:53-57` |
| Build alleen via `build.bat` of `./build.sh` | Afspraak; geen weigering in `build.py` gevonden voor een directe aanroep | Niets | | `CLAUDE.md:63` |
| Alleen de bench-tester flasht | Afspraak; geen weigering in de flashscripts gevonden. Over de weg van de aanvraag spreken de teksten elkaar tegen (S8.33) | Niets | | `CLAUDE.md:23`, `.claude/agents/otgw-device-verify.md:3` |
| Harde stops vragen een ja per actie | Afspraak, plus `disable-model-invocation` op `release` en `release-2x`. `pre-push` bewaakt ze niet | Het model kan die twee skills niet zelf starten | `Bash(*)` staat open | `CLAUDE.md:18`, `.claude/skills/release-2x/SKILL.md:4`, `.claude/settings.json:2-9`, `.githooks/pre-push:1-20` |
| Publieke 2.x-beta: hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00, met treinen om 08:00, 13:00 en 18:00 (2026-12-16) en een urgente trein als uitzondering | Afspraak: CHECKPOINT 1 in de skill | Niets | | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:50-61` |
| Open vragen per Discord-DM; interactief alleen per batch op Roberts eigen verzoek, met `date`-stempel en "interactive, HH:MM" (2026-11-26) | Afspraak | Niets | | `CLAUDE.md:19`, `CLAUDE.md:44` |
| Statusbericht citeert `git rev-parse --short HEAD` of de eerste regel van het buildlog, genomen na het commando (2026-11-26) | Afspraak | Niets | | `CLAUDE.md:29` |
| Tijden, datums en getallen van Robert of Sergeant D letterlijk, met bron; een schatting heet `estimate, <who>` en staat nooit in een Status-regel (2026-11-26) | Afspraak; alleen het commit-subject van `docs(adr)` en `docs(skill)` wordt automatisch op toekomstige tijden getoetst | Zie `commit-msg` pass 1b | | `.claude/rules/discord.md:33-39`, `.githooks/commit-msg:105-121` |
| Done alleen met bewijs; bugfix oud-tegen-fix; een waiver is Roberts eigen woorden | Waarschuwt: `pre-commit` 1c bij Done met een open AC zonder waiverregel; `check_backlog_hygiene` geeft INFO. Verder afspraak en, per risicoklasse, een reviewer | Niets | | `CLAUDE.md:21`, `CLAUDE.md:40`, `CLAUDE.md:67-71`, `.claude/skills/implement-next-task/SKILL.md:214-231`, `scripts/check_done_gate.py:9-25`, `evaluate.py:3994-4037` |
| SAT: besluit eerst in het register; eigen implementatie leidend, Alex Wijns SAT alleen referentie (2026-11-21) | Afspraak, een test op de regeltekst, reviewer-lens | Niets | | `.claude/rules/sat-ground-truth.md:10-15`, `.claude/rules/sat-ground-truth.md:23`, `tests/test_sat_ground_truth_block.py:39-70`, `.claude/skills/implement-next-task/SKILL.md:217` |
| SAT-vraag langer dan 24 uur open: Robert of ons eigen advies beslist, vastgelegd als `SD-AUTO-YYYYMMDD-NN` (nieuw 2026-12-17) | Afspraak | Niets | | `.claude/rules/sat-ground-truth.md:25-26`, `docs/process/directive-changelog.md:35` |
| Privé-register: publiek alleen entrynummers, nooit citaten (2026-11-21) | Afspraak, plus een test op de regeltekst | Niets | | `.claude/rules/sat-ground-truth.md:12`, `tests/test_sat_ground_truth_block.py:68-70` |
| Discord: Engels, in `#nederlandse-ondersteuning` Nederlands; OTGW32 mag bij naam, geen verkoopdatum, prijs of winkel die Robert niet gaf (gewijzigd 2026-11-21 en 2026-11-27) | Afspraak | Niets | | `CLAUDE.md:28`, `.claude/rules/discord.md:5` |
| "Explain the number" en "Sequence verifiable units" (2026-11-20) | Afspraak | Niets | | `CLAUDE.md:46-47` |
| Geen gedachtestreepje (U+2014) in tekst die mensen lezen (2026-11-27, TASK-3111) | Test: `tests/test_docs_no_em_dash.py` over README, CHANGELOG, `docs/guides`, `docs/hardware`, `docs/process` (dus ook dit document), de handleidingen, `docs/api`, `docs/features`, `docs/templates`, `docs/MANUAL.md` en `docs/BREAKING_CHANGES.md`; `beta_publish.py` weigert notes en `--append-body`-tekst met een gedachtestreepje. Op een push naar `dev` weigert `pre-push` 5 het korte en het lange streepje in elke toegevoegde regel | Lokale testrun rood; de publicatie van een beta | Code tussen backticks en in codeblokken telt niet; gepubliceerde notes, ADR's, plannen, reviews en de backlog vallen buiten de test, maar niet buiten de push-poort. De test draait niet in CI, `push-hygiene.yml` wel; geen rij in de directive-changelog | `tests/test_docs_no_em_dash.py:1-30`, `tests/test_docs_no_em_dash.py:33-46`, `scripts/beta_publish.py:712-725`, commit 73a936b86 |
| Nooit `--no-verify`, nooit `git add -A` | Afspraak | Niets | | `.claude/skills/implement-next-task/SKILL.md:235-236`, `CLAUDE.md:83` |
| Nieuwe directive krijgt een changelog-rij | Afspraak; geen test of poort gevonden | Niets | | `docs/process/directive-changelog.md:54-58` |

De omzeilvariabelen op een rij:

| Variabele | Zet uit | Standaard | Bron |
|---|---|---|---|
| `OTGW_BUMP_HOOK_DISABLE=1` | `pre-commit` pass 1 en `pre-push` 2 (bump) | Aan | `.githooks/pre-commit:8-9`, `.githooks/pre-commit:34`, `.githooks/pre-push:39` |
| `OTGW_GITLINK_ALLOW=1` (nieuw) | `pre-commit` pass 0 (gitlinks) | Aan | `.githooks/pre-commit:18-19` |
| `OTGW_TASKID_HOOK_DISABLE=1` | `pre-commit` 1b, `commit-msg` 1b en `pre-push` 1 | Aan | `.githooks/pre-commit:63-64`, `.githooks/commit-msg:107`, `.githooks/pre-push:34-35` |
| `OTGW_TASK_HOOK_DISABLE=1` | De hele `commit-msg`-hook | Aan | `.githooks/commit-msg:30-33` |
| `ADR_KIT_HOOK_DISABLE=1` | `pre-commit` pass 2 (adr-judge) | Aan sinds 2026-12-11 | `.githooks/pre-commit:105-106` |
| `ADR_KIT_NO_LLM=1` | Alleen de LLM-pass van adr-judge | De LLM-pass staat al uit in `docs/adr/.adr-kit.json`; een lokaal bestand kan hem aanzetten | `.githooks/pre-commit:102-104` |
| `ADR_KIT_SUGGEST_DISABLE` | `pre-commit` pass 3 (adr-suggest) | Staat standaard op 1: uit | `.githooks/pre-commit:158-161` |
| `OTGW_DONE_GATE=enforce` (nieuw) | Zet niets uit: maakt `pre-commit` 1c weigerend, voor de tests | Waarschuwt | `.githooks/pre-commit:80` |
| `OTGW_ORPHANREF_HOOK_DISABLE=1`, `OTGW_HOISTING_HOOK_DISABLE=1` (nieuw) | `pre-push` 3 en 4 | Aan | `.githooks/pre-push:46-53` |
| `OTGW_PREPUSH_SKIP=<reden>` (nieuw) | `pre-push` 5; de reden komt op stderr | Aan | `.githooks/pre-push:19` |
| `OTGW_SUBMODULE_HOOK_DISABLE=1` | `post-checkout` | Aan | `.githooks/post-checkout:13-16` |
| `OTGW_SUBMODULE_DRIFT_OK=<reden>` (nieuw) | De drift-weigering van `build.py` | Aan | `scripts/submodule_check.py:59` |
| `git commit --no-verify` | `pre-commit` en `commit-msg` | | `.githooks/commit-msg:19` |
| `git push --no-verify` | `pre-push` | | Standaard git-gedrag; niet gevonden in de repo |
| `OTGW_BUILD_LOCK_WAIT`, `OTGW_BUILD_JOBS` | Stellen de wachttijd op de lock in en verlagen het aantal jobs; zetten niets uit | 120 min, hoogstens 6 | `build.py:3434-3435`, `build.py:2735-2743` |

### 8.6 Permissiemodus en risico's

De projectinstelling staat `Bash(*)`, `Write(.claude/*)` en `Edit(.claude/*)` toe en zet `defaultMode` op `bypassPermissions` (`.claude/settings.json:2-9`). Vanuit de projectinstellingen komt er dus geen permissieprompt, en geen hook in `.claude/settings.json` of `.githooks/` controleert een push naar `main` of een force-push: de vijf controles van `pre-push` lezen de inhoud van wat naar een branch gaat, niet de doelbranch als harde stop (`.githooks/pre-push:1-20`). Wat een harde stop tegenhoudt, is de regeltekst en de skill-frontmatter: `disable-model-invocation: true` staat op zes skills, zodat het model onder meer `/release-2x`, `/release` en `/flash` niet zelf kan starten (`.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/release/SKILL.md:4`, `.claude/skills/flash/SKILL.md:4`); een `git push` buiten een skill houdt de vlag niet tegen. Wat in de gebruikersinstellingen staat, is niet gevonden in de repo.

| Risico | Waarom het bestaat | Wat het nu afdekt | Bron |
|---|---|---|---|
| Release, push naar `main`, force-push of PIC-flash zonder ja | Geen prompt; `git` en `gh` vallen onder `Bash(*)` | AGENT-CORE: expliciet ja per actie, als antwoord op een DM die actie en doel noemt; `release` en `release-2x` alleen door de mens te starten | `CLAUDE.md:18`, `CLAUDE.md:75`, `.claude/skills/release/SKILL.md:4` |
| 2.x-beta zonder ja per keer | Bewust: staand mandaat sinds 2026-11-14, `beta-release-2x` zonder `disable-model-invocation` | Het publicatievenster (hoogstens één per 3 uur, 07:00 tot 22:00) is afspraak; de soak van 60 minuten dwingt `beta_publish.py` af, tenzij iemand `--soak-waiver` meegeeft; een stabiele release houdt het ja per actie | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:1-4`, `.claude/skills/beta-release-2x/SKILL.md:50-61`, `docs/process/directive-changelog.md:29` |
| Git-hook uitgeschakeld | Bijna elke blokkerende controle heeft een variabele; `--no-verify` slaat bij `git commit` de commit-hooks en bij `git push` de `pre-push`-hook over | Afspraak in de skill. CI vangt nu meer: `evaluate.yml` wat `evaluate.py` ziet en `push-hygiene.yml` een ontbrekende bump, streepjes, gitlinks en adressen; geen TASK-id, taak-id-botsing of ADR-overtreding | `.githooks/pre-commit:7-11`, `.githooks/commit-msg:18-21`, `.githooks/pre-push:1-20`, `.github/workflows/push-hygiene.yml:3-6`, `.claude/skills/implement-next-task/SKILL.md:235-236` |
| Taakbestand via Bash bewerkt | De guard kijkt alleen naar Edit, Write en MultiEdit, hoewel hij ook op `Bash` is geregistreerd | De regeltekst; een dubbel id dat zo ontstaat, vangt `pre-commit` 1b wel | `.claude/settings.json:110`, `.claude/hooks/backlog-mcp-guard.py:46`, `.githooks/pre-commit:60-75` |
| Instructiebestand gewijzigd zonder taak | `commit-msg` pass 1 dekt `CLAUDE.md`, `AGENTS.md`, `.github/` en `.claude/` niet | Alleen de regel "Every change starts from a Backlog.md task" | `.githooks/commit-msg:61-67`, `CLAUDE.md:20` |
| Bindende ADR zonder werkende poort (kleiner sinds 2026-12-11) | adr-judge draait weer bij elke commit, maar alleen op een machine met de adr-kit-plugin in de cache; geen test, workflow of evaluate-check roept hem aan | De declaratieve regels van ADR-101 en ADR-177 op zo'n machine; elders alleen review | `.githooks/pre-commit:123-137`, `.githooks/pre-commit:143-145` |
| Drift in instructiebestanden ongezien | Drifttests draaien alleen lokaal; `adr-governance.yml` start niet bij een wijziging van alleen `CLAUDE.md` of `AGENTS.md` | Lokale `run_tests.py` zonder `--changed` | `.github/workflows/adr-governance.yml:20-33`, `scripts/run_tests.py:74-75` |
| Te grote app-image komt door CI | De groottecheck zit in `build.py`; CI roept `pio run` direct aan | De lokale build vóór de bench | `build.py:2841-2850`, `.github/workflows/build.yml:76-77` |
| SAT-register onleesbaar voor een agent | Het register is een privé-submodule; een checkout zonder toegang heeft alleen het pad. De tests slaan de registercheck dan over | De regel blijft gelden: nooit een gok. Een open vraag wacht op Sergeant D, na 24 uur beslist Robert of ons eigen advies (2026-12-17) | `.gitmodules:10-13`, `tests/test_sat_ground_truth_block.py:72-76`, `.claude/rules/sat-ground-truth.md:25` |
| Hooks niet actief buiten Claude | Verse clone heeft geen `core.hooksPath`; alleen de Claude-SessionStart-hook zet hem | Handmatig per clone | `.githooks/README.md:3-9`, `.claude/settings.json:32-41` |
| Geleerde fout wordt niet gematcht | `pre-write.js` leest alleen `.wolf/do-not-repeat.md`. Zeven regels staan nog onder de oude Do-Not-Repeat-kop van `cerebrum.md`, waarvan zes van 2026-12-19 of later en één van 2026-12-17, en vier zo gelabelde regels onder Decision Log | Niets | `.wolf/hooks/pre-write.js:36-41`, `.wolf/cerebrum.md:132-172` |

### 8.7 Directives toevoegen en vervangen

```mermaid
stateDiagram-v2
  [*] --> Stated: Robert states a dated directive
  Stated --> Placed: Rule text into the file where it applies
  Placed --> Registered: Row under Directives in force
  Placed --> Mirrored: AGENT-CORE touched, change all three files
  Mirrored --> Registered
  Registered --> InForce
  InForce --> Replaced: A later directive supersedes it
  Replaced --> Archived: Old text removed, row moved to Replaced directives with date
  Archived --> [*]
  note right of Mirrored
    test_agent_core_block.py fails
    when the three blocks differ
  end note
  note right of Registered
    No test checks that a row exists
  end note
```

De procedure staat in drie regels onderaan de changelog: zet de directive in het instructiebestand waar hij geldt, voeg een rij toe onder "Directives in force", en bij vervanging: haal de oude tekst uit de lopende instructies, verplaats de rij naar "Replaced directives" en noem de datum (`docs/process/directive-changelog.md:54-58`). De lopende instructietekst noemt alleen de geldende regel (`docs/process/directive-changelog.md:3-6`). Het register telt 24 geldende en 12 vervangen rijen, samen 36 (was 23 en 11) (`docs/process/directive-changelog.md:12-35`, `docs/process/directive-changelog.md:41-52`).

| Waar de directive landt | Wat mee moet | Bewaking | Bron |
|---|---|---|---|
| AGENT-CORE-blok | Alle drie de bestanden tegelijk | `test_agent_core_block.py`, lokaal | `CLAUDE.md:15`, `tests/test_agent_core_block.py:40-43` |
| Verwijzing naar de bindende ADR's | `CLAUDE.md` en `AGENTS.md`, woord voor woord gelijk; de lijst zelf is de frontmatter | `test_adr_governance.py`, lokaal en in CI bij ADR-paden | `tests/test_adr_governance.py:164-176` |
| SAT-blok | Rule-bestand en `AGENTS.md` | `test_sat_ground_truth_block.py`, lokaal | `tests/test_sat_ground_truth_block.py:31-37` |
| Alleen een rule-bestand | `AGENTS.md` en Copilot nemen hem niet vanzelf over | Geen test | `AGENTS.md:1-3` |
| Een ADR | Nieuwe ADR die de oude vervangt; nooit bewerken | Supersessie-lint in `adr_governance.py` | `CLAUDE.md:59`, `scripts/adr_governance.py:148-158` |
| SAT-beslissing van Sergeant D of Robert | Genummerd item in het privé-register `docs/sat/decisions/sergeant-d-corrections.md`, in dezelfde sessie en vóór de implementatie; oude items worden niet herschreven | Afspraak, reviewer-lens | `.claude/rules/sat-ground-truth.md:23` |

De directives sinds 2026-11-15 in de tijd:

```mermaid
timeline
  title Maintainer directives, 2026-11-15 to 2026-11-28
  2026-11-16 : 2.0.0 stable gate moves to TASK-1740
  2026-11-20 : Explain the number : Sequence verifiable units
  2026-11-21 : SAT ground truth reversed, ADR-292 : SAT register private : Dutch in the Dutch support channel
  2026-11-22 : OTGW32 may be named in public
  2026-11-25 : Hourly beta slots : Soak levels : Release docs inside the candidate commit
  2026-11-26 : DM default : Status reports quote git rev-parse : Quote times verbatim : ADR-300 rest_max_inflight : Soak preflight broker
  2026-11-27 : One beta per 3 hours, 07.00 to 22.00 : Plain-language beta notes : OTGW32 supported, silent launch
  2026-11-28 : SAT reference is the latest 5.x release
```

```mermaid
timeline
  title Maintainer directives, 2026-11-29 to 2026-12-21
  2026-11-29 : Build ledger is the single truth : Second read before the build slot
  2026-12-05 : SAT is off by default, no longer experimental
  2026-12-07 : Thermo-nova is historical, ADR-329
  2026-12-10 : Pages manifest with every public beta : Field ACs after a pilot
  2026-12-11 : adr-judge on without LLM : ADR lists become a frontmatter pointer
  2026-12-16 : Release train 08.00, 13.00, 18.00 : 60 min soak cap, class small : Bench request straight to the bench-tester
  2026-12-17 : 24 hour rule for SAT questions
  2026-12-19 : Two heavy slots and 6 compiler jobs
  2026-12-21 : Library pointer may move
```

| Datum | Directive | Waar de regel staat | Rij in de changelog |
|---|---|---|---|
| 2026-11-16 | De stabiele 2.0.0-poort is TASK-1740; het SAT-low-load-epic TASK-1412 en zijn volledige poort schuiven naar 2.1.0 | TASK-1740, TASK-1412 | Geldend: `docs/process/directive-changelog.md:30`; vervangt de rij van 2026-11-04: `docs/process/directive-changelog.md:44` |
| 2026-11-20 | "Explain the number" en "Sequence verifiable units" | `CLAUDE.md:46-47`, `AGENTS.md:53-54` | Geldend: `docs/process/directive-changelog.md:31` |
| 2026-11-21 | SAT-grondwaarheid: onze implementatie plus de vastgelegde besluiten is leidend, Alex Wijns SAT is referentie | `.claude/rules/sat-ground-truth.md:6-15`, `CLAUDE.md:18` | Geldend: `docs/process/directive-changelog.md:17`; vervangt de rangorde van 2026-10-22: `docs/process/directive-changelog.md:43` |
| 2026-11-21 | Het SAT-register is privé; publiek alleen entrynummers | `.claude/rules/sat-ground-truth.md:12` | Geen rij |
| 2026-11-21 | In `#nederlandse-ondersteuning` altijd Nederlands | `CLAUDE.md:28` | Geen rij |
| 2026-11-22 | OTGW32 mag publiek bij naam genoemd worden | `CLAUDE.md:28` | Alleen genoemd als vervangen formulering in de rij van 2026-11-27: `docs/process/directive-changelog.md:34` |
| 2026-11-25 | Publieke beta's op elk heel uur van 07:00 tot 23:00, hoogstens één per uur | Vervallen | Vervangen op 2026-11-27: `docs/process/directive-changelog.md:42` |
| 2026-11-25 | Soakniveaus: 15 minuten per taak op de bench, 60 minuten op de publieke release-build | `.claude/skills/beta-release-2x/SKILL.md:68-69` | Geen rij |
| 2026-11-25 | De releasedocs gaan in de kandidaatcommit, vóór de build | `.claude/skills/beta-release-2x/SKILL.md:103-105` | Geen eigen rij; de rij van 2026-11-27 zegt het anders (S8.24) |
| 2026-11-26 | DM is het standaardkanaal; interactief alleen per batch op Roberts verzoek | `CLAUDE.md:19` | Geen rij |
| 2026-11-26 | Statusberichten citeren `git rev-parse --short HEAD` | `CLAUDE.md:29` | Geen rij |
| 2026-11-26 | Tijden, datums en getallen van Robert of Sergeant D letterlijk citeren | `.claude/rules/discord.md:33-39` | Geen rij |
| 2026-11-26 | ADR-300: het apparaat laat REST toe op geheugenbehoefte; de web-UI volgt `rest_max_inflight` | `CLAUDE.md:24`, `.claude/rules/firmware-coding.md:111` | Alleen als opvolger onder "Replaced" (ADR-165): `docs/process/directive-changelog.md:48` |
| 2026-11-26 | Soak-preflight met een eigen MQTT-broker van de bench; sinds 2026-12-11 één vaste broker met de bench-tester als eigenaar | `docs/guides/agent-build-and-bench.md:167` | Geen rij |
| 2026-11-27 | Publieke beta's: hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00 | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:50-53` | Geldend: `docs/process/directive-changelog.md:32`; de mandaatrij van 2026-11-14 is bijgewerkt: `docs/process/directive-changelog.md:29` |
| 2026-11-27 | Beta-release-notes: volledig, in gewone taal zonder programmeertermen, korte kop eerst | `.claude/skills/beta-release-2x/SKILL.md:174-175` (Phase 1) | Geldend: `docs/process/directive-changelog.md:33` |
| 2026-11-27 | OTGW32 is een van de twee ondersteunde hardwareconfiguraties voor 2.0; stille lancering zonder Discord-aankondiging | `CLAUDE.md:28`, `.claude/rules/discord.md:5`, `.claude/skills/beta-release-2x/SKILL.md:40-43` | Geldend: `docs/process/directive-changelog.md:34` |
| 2026-11-28 | SAT-referentie: altijd vergelijken met de laatste 5.x-release van Alex Wijn; de snapshot volgt die release | `.claude/rules/sat-ground-truth.md:15`, `.claude/rules/sat-ground-truth.md:28` | Geldend: `docs/process/directive-changelog.md:18` |
| 2026-11-29 | Per build één ledger; een feit dat er niet in staat, is geen bewijs | `CLAUDE.md:22`, `docs/guides/agent-build-and-bench.md:65` | Geen rij |
| 2026-11-29 | Tweede lezing van de gecommitte diff vóór het buildslot (TASK-3172) | `docs/guides/agent-build-and-bench.md:11-21` | Geen rij |
| 2026-12-05 | SAT heet "off by default", niet meer "experimental" (TASK-3281) | `.claude/skills/beta-release-2x/SKILL.md:171-173`, `scripts/beta_publish.py:718-722` | Geen rij |
| 2026-12-07 | De SAT-referentie is de laatste 5.x-release; thermo-nova en `thermo-nova-spec.md` zijn historie | ADR-329, `.claude/rules/sat-ground-truth.md:15` | Geen eigen rij; bouwt voort op die van 2026-11-28 |
| 2026-12-10 | Elke publieke beta werkt ook de GitHub Pages-manifesten bij; staand mandaat, alleen voor beta's | `.claude/skills/beta-release-2x/SKILL.md:315-323` | Geen rij |
| 2026-12-10 | Veld-AC's mogen na een pilot op een ledgerregel uit telemetrie worden afgevinkt, alleen voor nieuwe taken | `.claude/skills/dl-remote-telemetry/FIELD-PROOF.md:7-8` | Geen rij |
| 2026-12-11 | adr-judge aan bij elke commit, zonder LLM (TASK-3398) | `.githooks/pre-commit:101-105` | Geen rij |
| 2026-12-11 | De ADR-lijsten in de instructies worden een verwijzing naar de frontmatter | `CLAUDE.md:57`, `tests/test_adr_governance.py:164-167` | Geen rij |
| 2026-12-16 | Releasetrein om 08:00, 13:00 en 18:00; een urgente trein is de uitzondering (TASK-3465) | `.claude/skills/beta-release-2x/SKILL.md:54-61` | Geen rij |
| 2026-12-16 | Validatieruns duren hoogstens 60 minuten, ook voor de stabiele kandidaat; klasse small 15 minuten, nooit voor een publieke binary (TASK-3466) | `.claude/skills/beta-release-2x/SKILL.md:72-88` | Geen rij |
| 2026-12-16 | De benchaanvraag gaat rechtstreeks naar de bench-tester; kandidaat-artefacten van `lane/**` mogen op de bench (TASK-3464) | `docs/guides/agent-build-and-bench.md:122-123` | Geen rij |
| 2026-12-17 | 24-uursregel voor SAT-vragen, met `SD-AUTO`-id's | `.claude/rules/sat-ground-truth.md:25`, `AGENTS.md:275` | Geldend: `docs/process/directive-changelog.md:35`; vervangt de rij van 2026-10-24: `docs/process/directive-changelog.md:41` |
| 2026-12-19 | Twee zware taken naast elkaar en 6 compiler-jobs (TASK-3590) | `CLAUDE.md:63`, `docs/guides/agent-build-and-bench.md:7` | Geen eigen rij; de rij van 2026-10-29 noemt nog 4 jobs: `docs/process/directive-changelog.md:23` |
| 2026-12-21 | De pointer van de OpenTherm-library mag mee in een commit die dat zegt (TASK-3643) | `.githooks/README.md:36` | Geen rij |

Van de 32 rijen hebben er 21 geen eigen rij in de changelog en staan er twee alleen als vervangen formulering of als opvolger in (OTGW32 van 2026-11-22, ADR-300). Van de veertien directives sinds 2026-11-29 kreeg er één een rij: de 24-uursregel. Vijf van de twaalf rijen onder "Replaced" dateren van na 2026-11-15: de open SAT-vraag, de uurslots, de SAT-rangorde van 2026-10-22, de 2.0.0-poort van 2026-11-04 en ADR-165 (`docs/process/directive-changelog.md:41-44`, `docs/process/directive-changelog.md:48`). Voorbeeld van een volledige vervanging: de SAT-rangorde van 2026-10-22 staat onder "Replaced" met de directive van 2026-11-21 als opvolger, de regeltekst is herschreven, de bloktest eist de nieuwe zinnen en ADR-292 vervangt ADR-196 (`docs/process/directive-changelog.md:43`, `docs/process/directive-changelog.md:17`, `tests/test_sat_ground_truth_block.py:39-57`). Voorbeeld van een onvolledige: zie §8.8, eerste rij.

### 8.8 Spanningen

| # | Spanning | Kant A | Kant B | Leidend |
|---|---|---|---|---|
| S8.1 | De changelog noemt "Open questions go to Robert interactively" nog als geldend. Voor de DM-route van 2026-11-12 en de DM-standaard van 2026-11-26 is er geen rij, ook niet onder "Replaced". Daarnaast staat de uitzondering "interactief per batch" in het kernblok, terwijl de ontwerpprincipes "Never use AskUserQuestion or another blocking question" houden | `docs/process/directive-changelog.md:26` | `CLAUDE.md:19`, `CLAUDE.md:44` | `CLAUDE.md`; de uitzondering geldt alleen op Roberts eigen verzoek |
| S8.2 | De changelog mist gedateerde directives die wel in instructies of scripts staan. Van vóór 2026-11-15 onder meer equipment matrix (2026-11-11), harde stops per DM (2026-11-12), CI bij push naar `dev` (2026-11-05), CI alleen combo (2026-11-14), één tag per gepubliceerde build (2026-10-31). Van daarna: de 21 rijen zonder eigen rij in §8.7, waaronder het build ledger, de releasetrein en de soakgrens | `docs/process/directive-changelog.md:12-35` | `.claude/rules/discord.md:26`, `CLAUDE.md:44`, `.github/workflows/build.yml:18`, `.github/workflows/build.yml:6`, `scripts/discord-post-build.sh:63`, `CLAUDE.md:19`, `CLAUDE.md:22`, `CLAUDE.md:29`, `.claude/rules/discord.md:33-39` | De instructiebestanden |
| S8.3 | Opgelost (2026-12-11, commit 94b5584a8 en TASK-3398). `CLAUDE.md` noemde ADR-101 en ADR-177 "gated by" adr-judge terwijl de pass uit stond. De lijst is weg en de pass staat weer aan, zonder LLM | `docs/adr/ADR-101-flat-per-value-mqtt-topics-over-aggregated-json-payloads.md:7` | `.githooks/pre-commit:101-106` | Beide kloppen nu; alleen op een machine met de plugin (§8.6) |
| S8.4 | Opgelost (2026-12-11, commit 94b5584a8). `CLAUDE.md` noemde ADR-091 nog "WARN for one release"; die regel is met de ADR-lijst verdwenen | `CLAUDE.md:57` | `evaluate.py:2270-2275`, `evaluate.py:4080` | `evaluate.py` |
| S8.5 | De hookdocumentatie loopt achter op de hooks, en meer dan eerst. `.githooks/README.md` opent de `pre-commit`-sectie met "Two passes" en zet adr-judge als eerste, terwijl er zes passes zijn; `pre-commit` noemt zichzelf "two independent checks"; `pre-push` zegt "Two checks" en somt er vijf op; de README slaat bij `pre-push` de vierde controle over en beschrijft bij `commit-msg` twee passes en de tijdcheck, terwijl er vier passes zijn. Bij pass 2 noemt de README alleen `backlog/tasks/`, de hook accepteert ook archief en `completed` | `.githooks/README.md:15-30`, `.githooks/README.md:38-46`, `.githooks/README.md:58-72`, `.githooks/pre-commit:2-5`, `.githooks/pre-push:2`, `.githooks/commit-msg:2` | `.githooks/pre-commit:15-193`, `.githooks/commit-msg:39-159`, `.githooks/pre-push:33-60` | De hookcode |
| S8.6 | Opgelost (2026-12-11, commit d6578c9db). De weigermelding van de backlog-guard verwees naar de verboden MCP-server; ze noemt nu de `backlog`-CLI en zegt "never the backlog MCP server" | `.claude/hooks/backlog-mcp-guard.py:49-58` | `CLAUDE.md:20`, `CLAUDE.md:36` | Beide gelijk |
| S8.7 | De guard is op `Bash` geregistreerd maar controleert Bash niet; `CLAUDE.md` noemt hem "blocks Edit/Write on task files" | `.claude/settings.json:110`, `CLAUDE.md:38` | `.claude/hooks/backlog-mcp-guard.py:46` | Het script; het gat is echt |
| S8.8 | "Nooit `python build.py` direct" tegenover de PR-checklist, de toolchain-hook en de `/flash`-skill, die het wel noemen of aanroepen. Het push-beleid doet dat sinds 2026-12-11 niet meer | `CLAUDE.md:63`, `docs/process/directive-changelog.md:14` | `docs/guides/pr-checklist.md:13-15`, `.claude/hooks/session-start-build-toolchain.sh:48`, `.claude/skills/flash/SKILL.md:18-19` | `CLAUDE.md:63` |
| S8.9 | De `/flash`-skill flasht zelf over USB; het kernblok zegt dat alleen de bench-tester flasht. De skill is wel alleen door de mens te starten. Uitwerking in hoofdstuk 7 | `.claude/skills/flash/SKILL.md:1-19` | `CLAUDE.md:23`, `docs/process/directive-changelog.md:24` | De directive van 2026-11-11 |
| S8.10 | `otgw-device-verify` flasht via esptool over USB; `CLAUDE.md` zegt eerst WiFi OTA. Uitwerking in hoofdstuk 5 | `.claude/agents/otgw-device-verify.md:3`, `scripts/device-verify.sh:76` | `CLAUDE.md:64`, `docs/process/directive-changelog.md:21` | `CLAUDE.md:64` |
| S8.11 | De PR-checklist eist een schone build op ESP8266 en ESP32-S3, en stelt dat `--quick` de String-regels toetst | `docs/guides/pr-checklist.md:13`, `docs/guides/pr-checklist.md:19-23` | `CLAUDE.md:17`, `CLAUDE.md:63`, `evaluate.py:4091-4093` | `CLAUDE.md` en `evaluate.py` |
| S8.12 | De marker van het SAT-blok zegt "identical in CLAUDE.md and AGENTS.md"; een test eist dat `CLAUDE.md` het blok niet bevat | `.claude/rules/sat-ground-truth.md:5` | `tests/test_sat_ground_truth_block.py:31-37`, `tests/test_claude_md_core.py:59` | De tests |
| S8.13 | AGENT-CORE eist het taakbestand "staged"; de hook accepteert ook een al getrackt of gearchiveerd bestand | `CLAUDE.md:25` | `.githooks/commit-msg:8-11`, `.githooks/commit-msg:130-133` | Het hookgedrag |
| S8.14 | `openwolf.md` laadt in elke sessie maar `CLAUDE.md` noemt alleen `sat-ground-truth.md` en `discord.md` als altijd geladen, en de test kent het bestand niet | `.claude/rules/openwolf.md:1-4` | `CLAUDE.md:87`, `tests/test_claude_md_core.py:16-17` | Niet bepaald; documentatiegat |
| S8.15 | `CLAUDE.md` zegt dat de governancetest faalt als het ADR-blok in `CLAUDE.md` en `AGENTS.md` verschilt; in CI start de workflow niet bij een wijziging van alleen `CLAUDE.md` of `AGENTS.md` | `CLAUDE.md:57` | `.github/workflows/adr-governance.yml:20-33` | De workflow |
| S8.16 | De equipment-matrix-directive en de regel over letterlijk geciteerde tijden staan alleen in een Claude-rule; `AGENTS.md` en de Copilot-instructies dragen ze niet, terwijl ze ook voor GitHub, ADR's en registerentries gelden | `.claude/rules/discord.md:26`, `.claude/rules/discord.md:33-39` | `AGENTS.md:1-3` | `.claude/rules/discord.md` |
| S8.17 | `beta-release-2x` (door het model te starten) noemt `/update-docs-2x` als stap; die skill is alleen door de mens te starten | `.claude/skills/beta-release-2x/SKILL.md:205` | `.claude/skills/update-docs-2x/SKILL.md:4` | Niet bepaald; de stap is optioneel |
| S8.18 | Opgelost (2026-12-11, commit 94b5584a8). `CLAUDE.md` vroeg `superpowers:verification-before-completion`, terwijl het project alleen de adr-kit-plugin aanzet; de verwijzing is weg | `CLAUDE.md:40` | `.claude/settings.json:121-123` | `CLAUDE.md` |
| S8.19 | `discord.md` noemt een SessionStart-hook `ensure-discord-mcp.ps1` zonder te zeggen waar hij staat; hij staat niet in de projectinstellingen maar in de user-settings | `.claude/rules/discord.md:12` | `.claude/settings.json:11-42`, `docs/guides/discord-mcp-server.md:15` | De guide |
| S8.20 | De docstring van `evaluate.py` noemt `--fix`; argparse kent die optie niet | `evaluate.py:19` | `evaluate.py:4165-4195` | argparse |
| S8.21 | `check_mqtt_pacer_wiring` en het nieuwe `check_mqtt_pace_single_owner` heten in de code en in ADR-265 "guideline-level", maar geven per probleem een FAIL en draaien in `--quick`. Bij ADR-180 betekent guideline-level juist "never fails the build" | `evaluate.py:2072-2073`, `docs/adr/ADR-265-pace-every-deferrable-mqtt-bulk-publisher-through-one-shared-pacer-that-limits-packets-per-flush.md:43` | `evaluate.py:2080-2106`, `evaluate.py:2741-2742` | De code (FAIL); de betekenis van het label is niet eenduidig |
| S8.22 | "Every change starts from a Backlog.md task", maar `commit-msg` pass 1 eist alleen bij `src/OTGW-firmware/`, `src/libraries/`, `docs/` en `backlog/` een `TASK-NNN`. Wijzigingen aan `CLAUDE.md`, `AGENTS.md`, `.github/` en `.claude/` gaan zonder taak of vrijstellingstag door | `CLAUDE.md:20` | `.githooks/commit-msg:61-67`, commit 4fd73e2c2, commit 834bfd7b8 | `CLAUDE.md`; de hook handhaaft smaller |
| S8.23 | De controles die er sinds 2026-11-25 bij kwamen (taak-id, tijd in het subject, gitlinks, Done-poort, bump per gepushte commit, push-poort) staan met hun variabelen in geen instructiebestand; `CLAUDE.md` noemt onder "Enforced" alleen de guard en `commit-msg` | `CLAUDE.md:25`, `CLAUDE.md:38` | `.githooks/README.md:30-46`, `.githooks/README.md:58` | De hookcode; de instructies zijn onvolledig, niet tegenstrijdig |
| S8.24 | De changelog-rij van 2026-11-27 zegt dat de rest van de betaflow blijft, met een "docs-only release commit at T-75"; de skill zegt dat de releasedocs in de kandidaatcommit gaan, "no docs-only release commit on top of the candidate" | `docs/process/directive-changelog.md:32` | `.claude/skills/beta-release-2x/SKILL.md:103-105`; Phase 6.1 van dezelfde skill noemt de docs-only release-commit "the normal case" (`.claude/skills/beta-release-2x/SKILL.md:428-437`) | Niet eenduidig (zie S7.5); dit document leest Phase 0 als leidend, Robert beslist (hoofdstuk 14, vraag 6) |
| S8.25 | Het kernblok zegt dat OTGW32 "may be named in public"; `discord.md`, de beta-skill en de changelog beperken dat tot docs en GitHub en voegen de stille lancering toe. Codex en Copilot zien alleen het kernblok | `CLAUDE.md:28` | `.claude/rules/discord.md:5`, `.claude/skills/beta-release-2x/SKILL.md:40-43`, `docs/process/directive-changelog.md:34` | Geen echte tegenspraak: beide gelden samen |
| S8.26 | De samenvatting bovenaan `discord.md` noemt als taalregel alleen "English"; het kernblok maakt sinds 2026-11-21 een uitzondering voor `#nederlandse-ondersteuning` | `.claude/rules/discord.md:5` | `CLAUDE.md:28` | `CLAUDE.md` |
| S8.27 | ADR-300 is sinds 2026-12-03 gebouwd (grens 4, het apparaat meldt `rest_max_inflight`), maar vier teksten lopen achter: de laatste zin van de firmwareregel zegt dat het apparaat nog niets meldt, `restAPI.ino` en `v2.js` noemen op enkele plekken nog de grens 2 van ADR-165, en de zelfreview in `implement-next-task` noemt nog "the 2-concurrent-API rule" | `.claude/rules/firmware-coding.md:111`, `src/OTGW-firmware/restAPI.ino:155`, `src/OTGW-firmware/data/v2.js:6265`, `.claude/skills/implement-next-task/SKILL.md:154-155` | `src/OTGW-firmware/restAPI.ino:46-47`, `src/OTGW-firmware/restAPI.ino:4124`, `CLAUDE.md:24` | De code en `CLAUDE.md` |
| S8.28 | De docstring van `run_tests.py` noemt de `test/host`-harnassen "Windows only"; ze draaien met `--host-gxx` ook elders | `scripts/run_tests.py:4-5`, `scripts/run_tests.py:31` | `scripts/run_tests.py:264-272` | De code |
| S8.29 | ADR-292 is volgens frontmatter Accepted en vervangt ADR-196, maar de kop zegt nog "(proposed successor to ADR-196)" | `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:47`; de Status-tekst zegt ook nog "ADR-196 stays Accepted and in force until then" (dezelfde ADR, regels 53-57) | Dezelfde ADR, regel 4 (`status: "Accepted"`), regels 10-11 (`supersedes: ADR-196`) en regel 51 | De frontmatter; uitwerking in hoofdstuk 10 |
| S8.30 | `tests/test_thermo_nova_pin.py` (2026-11-16) zegt dat de SAT-regel "with ADR-196" thermo-nova op `7beaaf5` citeert en dat de lokale kopie in `other-projects/SAT-releases-thermo-nova` daaraan gelijk is. Sinds 2026-11-21 is ADR-196 vervangen, noemt de regel `7beaaf5` alleen als historie (ADR-329, 2026-12-07) en verbiedt de bloktest juist dat pad in de regel | `tests/test_thermo_nova_pin.py:1-13`, `tests/test_thermo_nova_pin.py:22-23` | `.claude/rules/sat-ground-truth.md:8`, `.claude/rules/sat-ground-truth.md:15`, `tests/test_sat_ground_truth_block.py:48` | De regel en ADR-292; de docstring van de pintest is een rest van de oude stand |
| S8.31 | Opgelost (2026-11-30, `build.py`). De tijdelijke grens van 99,5 % die ADR-298 in `check_app_size.py` legt, stond in `build.py` als `COMBO_TEMP_FAIL_PERCENT` en verviel vanzelf na 2026-11-29. Sindsdien geldt 98 % | `docs/adr/ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md:63-67` | `build.py:155-168`, `scripts/check_app_size.py:17-18` | De code (98 %) |
| S8.32 (nieuw) | Zes of vier compiler-jobs: `CLAUDE.md`, de gids en `build.py` zeggen sinds 2026-12-19 6; de skill `implement-next-task` zegt "at most 4 jobs (`build.py` caps it)" en de changelog "max 4 jobs" | `CLAUDE.md:63`, `build.py:2728-2743` | `.claude/skills/implement-next-task/SKILL.md:198`, `docs/process/directive-changelog.md:23` | `CLAUDE.md` en `build.py` |
| S8.33 (nieuw) | De benchaanvraag: de gids zegt sinds 2026-12-16 rechtstreeks naar de bench-tester, met een kopie aan de coördinator; het kernblok, `CLAUDE.md`, de skill en een andere regel van dezelfde gids zeggen nog "through the coordinator" | `docs/guides/agent-build-and-bench.md:122` | `CLAUDE.md:23`, `CLAUDE.md:64`, `.claude/skills/implement-next-task/SKILL.md:207-208`, `docs/guides/agent-build-and-bench.md:121` | De directive van 2026-12-16 is de jongste; volgens het kernblok wint `CLAUDE.md`. Bijwerken nodig |
| S8.34 (nieuw) | De navigatieregel zegt dat `evaluate.py --quick` faalt als de SAT-referentiekopie op een andere commit staat; in de code is dat bij `--quick` een WARN en alleen in de volledige run een FAIL | `.claude/rules/navigation.md:28` | `evaluate.py:709-730` | De code |
| S8.35 (nieuw) | Drie controles op de registerpointer hanteren verschillende uitzonderingen: `commit-msg` accepteert ook een subject met alleen `docs(sat):`, `pre-push` kijkt niet naar het subject en CI eist "register pointer". Een commit kan lokaal alles halen en in CI falen: `check_push_hygiene.py` vindt een overtreding in commit c34a91ebf, `check_push_gate.py` niet (zelf gedraaid, 2026-12-21) | `.githooks/commit-msg:42-47`, `scripts/check_push_gate.py:88-99` | `scripts/check_push_hygiene.py:17-19`, `scripts/check_push_hygiene.py:114` | Niet bepaald; twee scripts met dezelfde taak en eigen uitzonderingslijsten |
| S8.36 (nieuw) | De controle op verweesde testverwijzingen heet "warn-only until the coordinator confirms the switch" en `REFUSE_FROM` "not an automatism"; de code weigert in de standaardmodus zodra 2026-12-23 bereikt is, tenzij iemand de datum eerst verschuift | `.githooks/pre-push:10-12`, `.githooks/README.md:44` | `scripts/check_orphaned_test_refs.py:51`, `scripts/check_orphaned_test_refs.py:171` | De code; op 2026-12-21 waarschuwt ze nog |
| S8.37 (nieuw) | `CLAUDE.md` noemt de bindende ADR's de Accepted ADR's met `binding: true`, maar het zoekcommando erbij kijkt niet naar de status en geeft er twaalf: ook ADR-122 en ADR-124, die Superseded zijn | `CLAUDE.md:57` | `docs/adr/ADR-122-ha-discovery-five-device-topology.md`, `docs/adr/ADR-124-ha-discovery-seven-device-topology.md`, `scripts/adr_governance.py:160` | De tekst: tien |

Al eerder opgelost: de test en de regeltekst die de thermo-nova-commit als waarheid pinden, zijn op 2026-11-21 herschreven; de bloktest eist nu "our implementation is leading" en verbiedt het oude pad (`tests/test_sat_ground_truth_block.py:39-57`). Eén rest blijft: de docstring van de pintest van 2026-11-16 (S8.30).

> **Voor de plaat:** het regelsysteem is de bovenste lade "Rules" van de witte archiefkast in de kenniszone links, met het icoon van een boek met bladwijzer (wit vlak, grijze rand); het SAT-beslisregister is een eigen lade met een gebonden logboek en een klein grijs slotje, omdat het sinds 2026-11-21 privé is. De handhaving staat als oker schildjes met vinkje op de stations van de transportband rechts; bij het pushstation hoort één extra schildje voor de push-poort (`pre-push`, vijf controles). De harde stops blijven de steenrode hangsloten op de tegels "Stable 2.x" en "1.x LTS" onderaan; de beta-tegel draagt het oker klokje van het staande mandaat, met het venster 07:00 tot 22:00 (`docs/process/agentic-setup-image-brief.md`, zone 4, 5 en 6).

---

## 9. De kennisbank

De kennisbank is alles wat een agent leest voordat hij iets doet en bijschrijft nadat hij iets deed: de werkvoorraad (Backlog.md), de regels (CLAUDE.md-familie), de besluiten (ADR's en het SAT-register), de kaart van de code (C4 en graphify), het sessie-overstijgende geheugen (OpenWolf) en de referenties (OpenTherm-specificatie, `other-projects`, onderzoek en bewijs). Sinds 2026-11-21 ligt de belangrijkste SAT-bron niet meer in de publieke repo: het beslisregister en de vragenwachtrij staan in een privé-submodule, en publieke bestanden noemen alleen nog entrynummers (`.claude/rules/sat-ground-truth.md:11-12`). De backlog groeide in drie weken van 768 naar 1.237 actieve taken; twee git-hooks houden elk taak-ID uniek (§9.4). Nieuw als bewijsbron zijn het build ledger en de telemetrie van testers, allebei buiten de repo (§9.10). De versheid loopt sterk uiteen: backlog, ADR's, register en sinds december ook de OpenWolf-leerbestanden worden bijgeschreven (§9.5), maar de codegraaf dateert nog van 2026-07-26 (`graphify-out/GRAPH_REPORT.md:1`).

### 9.1 De kaart: wie leest, wie schrijft

Dikke pijlen zijn besluiten van mensen; een agent legt ze vast. Dunne doorgetrokken pijlen zijn schrijfroutes, gestippelde pijlen zijn leesroutes. Het pijllabel noemt het mechanisme. Gestreepte kaders liggen buiten de publieke repo.

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  ROB["Maintainer<br/>directives, ADR accept"]:::human
  SGD["SAT designer<br/>answers on Discord"]:::human
  AG["Agent session<br/>coordinator, developer, reviewer"]:::agent

  subgraph WORK["Work and decisions"]
    BL["Backlog.md<br/>1237 active, 1331 archived"]:::store
    ADR["ADR corpus<br/>337 files"]:::store
    SAT["SAT register and question queue<br/>private submodule docs/sat/decisions"]:::ext
  end
  subgraph RULES["Rules"]
    CM["CLAUDE.md family<br/>and .claude/rules"]:::store
    DC["directive-changelog.md"]:::store
  end
  subgraph CODEMAP["Map of the code"]
    C4["C4 docs<br/>20 files"]:::store
    GR["graphify graph<br/>report of 2026-07-26"]:::store
  end
  subgraph MEMORY["Session memory, Claude only"]
    OW["OpenWolf .wolf<br/>anatomy, do-not-repeat,<br/>cerebrum, buglog, memory"]:::store
  end
  subgraph REF["Reference, read-only"]
    OT["OpenTherm spec v4.2<br/>PIC 6.8 spec"]:::store
    OP["other-projects submodule<br/>private, SAT-develop at 5.1.0"]:::ext
    RS["SAT docs, research,<br/>evidence, guides"]:::store
    FD["OTGW-field-data, outside the repo<br/>build ledgers, bench runs, telemetry"]:::ext
  end

  G1["backlog-mcp-guard<br/>commit-msg, task id checks"]:::gate
  WH["OpenWolf hooks<br/>read, write, stop"]:::gate

  ROB ==>|"directives, ADR yes by DM"| AG
  SGD ==>|"answers on Discord"| AG
  AG -->|"rule edit"| CM
  AG -->|"directive row"| DC
  AG -->|"backlog CLI"| G1 --> BL
  AG -->|"adr-kit"| ADR
  AG -->|"numbered entry, then pointer bump"| SAT
  AG -->|"update-docs-2x"| C4
  AG -->|"graphify update src"| GR
  AG -->|"Write or Edit"| WH --> OW
  AG -->|"spike notes, captures"| RS
  AG -->|"buildledger.py, one line per fact"| FD
  CM -.->|"loaded every session"| AG
  BL -.->|"search before work"| AG
  ADR -.->|"adr-kit context"| AG
  SAT -.->|"rank 1, before any SAT decision"| AG
  C4 -.->|"navigation rule on src"| AG
  GR -.->|"graphify query"| AG
  OW -.->|"hints on Read and Write"| AG
  OT -.->|"first on a user bug"| AG
  OP -.->|"reference, not leading"| AG
  FD -.->|"evidence for Done and publish"| AG
```

### 9.2 Inventaris: inhoud en omvang

Peildatum 2026-12-21, `dev` @ `d7b640337`. De kolom "Meetwijze" noemt het commando waarmee het getal is geteld; "(was …)" geeft de stand van 2026-11-29.

| Kennisbron | Inhoud | Omvang | Meetwijze | Bron |
|---|---|---|---|---|
| Backlog.md | Taken met AC's, plan, notities en eindsamenvatting; statussen `To Do`, `In Progress`, `In Review`, `Done` | 1.237 actief (928 Done, 246 To Do, 38 In Progress, 25 In Review; was 768), 1.331 gearchiveerd, 1 milestone (drie gearchiveerd), 8 docs, hoogste ID `TASK-3652` | `status:` in de frontmatter van `backlog/tasks/*.md`; `ls backlog/archive/tasks` | `backlog/config.yml:3` |
| CLAUDE.md-familie | Kernregels, padgebonden regels, gidsen (hoofdstuk 8) | `CLAUDE.md` 87 regels plus 298 in `.claude/rules/` (was 193 plus 297) | `wc -l` | `CLAUDE.md:87`; `.claude/rules/*.md` |
| ADR-corpus | Architectuurbesluiten met frontmatter (hoofdstuk 10) | 337 genummerde bestanden tot ADR-364 (was 289), 10 binding en Accepted | `ls docs/adr/ADR-[0-9]*.md`; `grep '^binding: true'` | `CLAUDE.md:57` |
| C4-documentatie | Eigenaarschap van code: 1 context, 1 container, 1 index, 7 componenten, 10 code-docs | 20 bestanden, 7.379 regels; 13 bestanden bijgewerkt sinds 2026-11-29 | `ls docs/c4`; `cat docs/c4/*.md \| wc -l`; `git diff --stat 0243dfbfc HEAD -- docs/c4` | `docs/c4/c4-component.md:7-30` |
| graphify | Codegraaf van `src/`: `graph.json` en `GRAPH_REPORT.md` | 1.628 nodes, 3.220 edges, 93 communities, 3 hyperedges; rapport van 2026-07-26, ongewijzigd | kop van het rapport; `json.load` op `graph.json` | `graphify-out/GRAPH_REPORT.md:1-10` |
| OpenWolf `anatomy.md` | Bestandsindex met beschrijving en tokenschatting | kop "190 tracked" (was 158), 290 secties, 1.064 regels; laatst gescand 2026-12-20 | `git show HEAD:.wolf/anatomy.md`: kop, `grep -c '^## '`, `wc -l`; de werkkopie verandert na elke write | `.wolf/anatomy.md:1-4` |
| OpenWolf `cerebrum.md` | Leergeheugen in vier secties | 8 Preferences, 95 Key Learnings, 7 Do-Not-Repeat (achtergebleven, S9.31), 27 Decision Log; 39.040 bytes (was 46.662) | bullets per sectie; `wc -c` | `.wolf/cerebrum.md:7-180` |
| OpenWolf `do-not-repeat.md` (nieuw 2026-12-11) | De fouten die niet terug mogen komen, afgesplitst van `cerebrum.md` (TASK-3391) | 77 entries, 22.905 bytes | bullets; `wc -c` | `.wolf/do-not-repeat.md:1-6`; commit `d6578c9db` |
| OpenWolf `buglog.json` | Opgeloste bugs met oorzaak en fix | 259 entries, 250 unieke ID's, 2026-05-01 t/m 2026-12-21 (was 224 en 219) | `json.load`, lengte en `set` van ID's | `.wolf/buglog.json:1-3` |
| SAT-register (privé sinds 2026-11-21) | Genummerde correcties en besluiten van Sergeant D (SAT-ontwerper) en Robert (maintainer) (§9.8) | Op HEAD niet telbaar. Laatste publieke versie: 450 entries in 8.844 regels (herkomst 381 Sergeant D, 45 maintainer, 19 port-team, 5 onbekend). Hoogste entrynummer in een publiek commitbericht: 691 (was 563) | `git show 0c59f2db0^:docs/sat/sergeant-d-corrections.md \| grep -c '^## [0-9]'`; `source` in de index van die versie; onderwerpregels van de gitlink-bumps | `.gitmodules:10-13`; commit `0c59f2db0`; commit `0015a1043` |
| SAT-vragenwachtrij (privé) | Vragentabel plus gegenereerde Live queue | Op HEAD niet telbaar. Laatste publieke versie: 278 vraagrijen (248 answered, 28 dropped, 1 queued, 1 asked), 2 open | ROW-regex van `scripts/sat_open_questions.py:29` op `git show 0c59f2db0^:docs/sat/open-questions.md` | `scripts/sat_open_questions.py:28-29` |
| `firmware-sat-spec.md`, `sat-comparison.md` | Wat de firmware doet, en het verschil met thermo-nova; de vergelijking draagt sinds 2026-12-17 de status "Historical" | 3.913 en 1.056 regels | `wc -l` | `docs/sat/firmware-sat-spec.md:1-3`; `docs/sat/sat-comparison.md:1-5` |
| `thermo-nova-spec.md` | Geciteerde specificatie van de SAT-integratie van Alex Wijn (auteur van de SAT-integratie) op `7beaaf5`; sinds ADR-329 (2026-12-07) alleen historie | 3.382 regels, 13 keer "Not found in the code" | `wc -l`; `grep -c` | `docs/sat/thermo-nova-spec.md:3-17` |
| `alex-sat-5.1.0-delta.md` | Wat release 5.1.0 anders doet dan `7beaaf5` en, nieuw in §7, hoe 5.1.0 zich tot onze firmware verhoudt | 212 regels (was 111) | `wc -l` | `docs/sat/alex-sat-5.1.0-delta.md:1-11`; `docs/sat/alex-sat-5.1.0-delta.md:127` |
| Overige SAT-documenten | Plannen, audits, simulatiemappen, veldrunrecept, MsgID-inventaris, onderzoek | `docs/sat/` 967 bestanden, plus de gitlink `docs/sat/decisions` | `git ls-files docs/sat \| wc -l` geeft 968 | eigen telling 2026-12-21 |
| OpenTherm-specificatie | v4.2 als PDF en Markdown, message-ID-referentie, member-ID's | 23 bestanden; v4.2-Markdown 2.602 regels | `git ls-files`; `wc -l` | `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1-9` |
| PIC-6.8-referentiespec | Wat de PIC-firmware 6.8 doet, uit `gateway.asm` | 1.154 regels | `wc -l` | `docs/pic/pic-firmware-6.8-spec.md:1-12` |
| `other-projects` | Referentie-implementaties uit een private repo, gitlink `206431dc` (ongewijzigd) | 263 MB volgens de ignore-regel; in deze checkout niet geïnitialiseerd | `.gitmodules`; `git ls-tree HEAD other-projects` | `.gitmodules:7-9`; `.gitignore:70-73` |
| `docs/research` | Spike- en onderzoeksnotities | 16 notities plus 1 bewijsmap, 34 bestanden (ongewijzigd) | `ls`; `git ls-files` | eigen telling 2026-12-21 |
| `tools/research/sat` | Simulatiescripts achter de SAT-rondes | 51 scripts plus README | `ls` | `tools/research/sat/README.md:7-9` |
| `docs/evidence` | Bewijs per taak: schermafdrukken, benchlogs, verificatierapporten | 201 bestanden (was 98), 46 items op het hoogste niveau waarvan 16 mappen | `git ls-files docs/evidence`; `ls` | eigen telling 2026-12-21 |
| `docs/guides` | Gebruikers- en agentgidsen | 31 bestanden (was 27); nieuw zijn drie gidsen over remote telemetry en één over de USB-migratie | `git ls-files docs/guides` | eigen telling 2026-12-21; `CLAUDE.md` noemt er zes, waaronder twee in `CLAUDE.md:87` |
| `docs/process` | Procesbeschrijvingen, doorloopmetingen, de reparatietabel van de taak-ID's, dit document met de beeldbrief en acht plaatbestanden | 22 bestanden (was 11) | `git ls-files docs/process` | eigen telling 2026-12-21 |
| `directive-changelog.md` | Gedateerde maintainer-directives, waar ze nu staan en wat ze vervingen | 24 rijen onder "Directives in force" en 12 onder "Replaced directives" (was 23 en 11) | tabelrijen tussen de koppen | `docs/process/directive-changelog.md:8-35`; `docs/process/directive-changelog.md:37-52` |
| `docs/releases` | Releasenotities per beta en release; voeden de aankondigingen (§6.3) | 87 bestanden (was 72), waarvan 52 voor 2.x-beta's | `git ls-files docs/releases`; `ls docs/releases/RELEASE_NOTES_2.0.0-beta.*.md` | `.claude/skills/beta-release-2x/SKILL.md:158` |
| `docs/manuals`, `docs/api` | Gebruikershandleidingen EN en NL en de API-documentatie | 24 en 9 bestanden | `git ls-files` | `.claude/skills/update-docs-2x/SKILL.md:8-12` |
| `docs/plans` | Implementatieplannen; `docs/plan/` is hierin opgegaan | 17 bestanden | `git ls-files docs/plans` | commit `2cfa67231` |
| `docs/archive` | 1.x-schermafdrukken, fix-verslagen, klassieke-UI-pagina's en v0/v1-API-voorbeelden | 39 bestanden (ongewijzigd) | `git ls-files docs/archive` | commit `57c58d1ec`; commit `980ff6784` |
| `docs/superpowers` | Specs en plannen uit de superpowers-keten brainstorm, spec, plan | 11 bestanden | `git ls-files docs/superpowers` | §5.5 |
| Reviews en audits | `.full-review/`, `.external-reviews/`, `docs/reviews/`, `docs/audits/` | 35, 2, 101 en 7 bestanden | `git ls-files` | §5.4 |
| `.copilot-tracking/research` | Onderzoeksnotities van het Copilot-profiel `task-researcher` voor `task-planner` | 2 bestanden | `git ls-files` | §5.7 |
| Build ledgers en telemetrie (buiten de repo, nieuw) | Per build één ledger in `OTGW-field-data/_builds/`; opgehaalde telemetrie in `OTGW-field-data/remote-telemetry/` | Niet telbaar in deze checkout | n.v.t. | `CLAUDE.md:22`; `.claude/skills/dl-remote-telemetry/SKILL.md:44-46` |

### 9.3 Schrijver en lezer per bron

| Kennisbron | Wie schrijft, wanneer | Wie leest, wanneer | Verplichtende regel of skill | Handhaving |
|---|---|---|---|---|
| Backlog.md | Elke agent via de `backlog`-CLI: bij oppakken, per AC, bij afronden | Elke agent vóór elk werk (`backlog search`) | `CLAUDE.md:20`; `CLAUDE.md:34-38` | Hook `backlog-mcp-guard.py` blokkeert Edit/Write op taakbestanden (`.claude/hooks/backlog-mcp-guard.py:46-58`); `commit-msg` eist een taakbestand bij elke `TASK-NNN` (`.githooks/commit-msg:123-159`); `pre-commit` 1b en `pre-push` weigeren een dubbel taak-ID, `pre-commit` 1c waarschuwt bij Done met een open AC (`.githooks/pre-commit:60-75`; `.githooks/pre-commit:77-92`; `.githooks/pre-push:34-38`) |
| ADR's | Agent met `/adr-kit:adr`; Robert accepteert per ADR | Agent vóór feature- of architectuurwerk met `/adr-kit:context` | `CLAUDE.md:57`; `.claude/skills/implement-next-task/SKILL.md:140` | CI `adr-governance.yml`, `tests/test_adr_governance.py` (hoofdstuk 10) |
| C4 | C4-subagent van `/update-docs-2x`, bij een nieuw bronbestand of 3+ gewijzigde bronbestanden | Agent die `src/**`, `docs/c4/**` of `other-projects/**` aanraakt | `.claude/rules/navigation.md:1-10`; `.claude/rules/navigation.md:53` | Alleen conventie; de regel laadt automatisch op die paden |
| graphify | Ontwikkelagent met `graphify update src` na een `src`-wijziging | Agent bij structuurvragen: `graphify query`, `path`, `explain` | `CLAUDE.md:87`; `.claude/skills/implement-next-task/SKILL.md:242` | Alleen conventie |
| `anatomy.md` | Hook `post-write.js` bij elke Write/Edit; rescan door de daemon elke 6 uur; niet met de hand | Agent op eigen keuze (sinds 2026-12-11 niet verplicht); hook `pre-read.js` toont de entry | `.wolf/OPENWOLF.md:7-8`; `.claude/rules/openwolf.md:7` | Hook waarschuwt, blokkeert niet (`.wolf/hooks/pre-read.js:37-77`) |
| `do-not-repeat.md` (nieuw 2026-12-11) | Agent na een fout of correctie | Agent vóór het genereren van code; hook `pre-write.js` toont treffers | `.wolf/OPENWOLF.md:12`; `.claude/rules/openwolf.md:6-8` | Hook waarschuwt, blokkeert niet (`.wolf/hooks/pre-write.js:36-67`) |
| `cerebrum.md` | Agent bij een correctie, les of besluit; wekelijkse reflectie door de daemon | Agent op aanvraag, met een zoekopdracht op het onderwerp | `.wolf/OPENWOLF.md:13`; `.wolf/OPENWOLF.md:21` | Geen; de hook leest dit bestand niet meer |
| `buglog.json` | Agent na elke fix | Agent vóór elke fix | `.wolf/OPENWOLF.md:63-65` | `stop.js` herinnert alleen (`.wolf/hooks/stop.js:90-139`) |
| `memory.md` | Hooks: sessiekop bij start, regel per write, samenvatting bij stop | Dezelfde machine; het bestand is gitignored | `.wolf/OPENWOLF.md:17` | Hook (`.wolf/hooks/session-start.js:37-40`; `.gitignore:99`) |
| SAT-register (privé) | De sessie die het antwoord ontvangt, in dezelfde sessie en vóór de implementatie; daarna een pointer-bump van de gitlink in de publieke repo | Elke agent vóór een SAT-besluit; reviewer controleert dezelfde lijst | `.claude/rules/sat-ground-truth.md:23-24` | `tests/test_sat_corrections_index.py`, alleen mét submodule (skip op `:26-27`); Phase 0 van `/backlog_discord` (`.claude/commands/backlog_discord.md:33`) |
| SAT-wachtrij (privé) | De sessie die een vraag toevoegt, stelt, beantwoordt of laat vallen; Live queue via `sat_open_questions.py --update` | De sessie die de volgende vraag bepaalt | `.claude/rules/sat-ground-truth.md:25` | `--check` van het script, ook op het grootboek en, nieuw, op vraag-ID's in registerkoppen vanaf entry 612 die geen rij hebben (`scripts/sat_open_questions.py:53-116`; `scripts/sat_open_questions.py:203-218`); `tests/test_open_questions_status.py`, alleen mét submodule (skip op `:46-47`) |
| SAT-referentie (`other-projects/SAT-develop/`) | Alleen bewust, bij een nieuwe 5.x-release, in één commit | Agent die ons gedrag met Alex Wijns code vergelijkt | `.claude/rules/sat-ground-truth.md:15`; `.claude/rules/sat-ground-truth.md:28` | `tests/test_sat_ground_truth_block.py` bewaakt de regeltekst (hoofdstuk 8); `check_sat_reference_snapshot` in `evaluate.py` vergelijkt de kopie met de regel (`evaluate.py:709-730`) |
| OpenTherm-spec | Niet door agents gewijzigd | Agent als eerste stap bij een gebruikersbug | `.claude/rules/firmware-coding.md:153-155` | Alleen conventie |
| `other-projects` | Nooit; alleen-lezen | Agent na de spec, via `other-projects/README.md` | `.claude/rules/firmware-coding.md:156-157`; `.claude/rules/navigation.md:44-51` | Alleen conventie |
| `docs/guides` | Agent of maintainer bij een proceswijziging | Agent vóór bouwen, een firmware-commit of een parallelle lane | `CLAUDE.md:87` | Alleen conventie |
| `directive-changelog.md` | Agent die een directive verwerkt: rij toevoegen, vervangen rij verplaatsen | Op verzoek | `docs/process/directive-changelog.md:54-58`; `CLAUDE.md:87` | Alleen conventie; van de veertien directives sinds 2026-11-29 kreeg er één een rij (§8.7) |
| `docs/manuals`, `docs/api` | Subagents van `/update-docs-2x`, standalone of in releasemodus | Gebruikers; agents bij supportvragen | `.claude/skills/update-docs-2x/SKILL.md:8-12` | Alleen conventie |
| `docs/releases` | De sessie die een beta of release samenstelt | Testers; de releaseposts | `.claude/skills/beta-release-2x/SKILL.md:158` | Alleen conventie |
| Reviews en audits | Review- en auditagents (§5.4) | Maintainer; de taken die eruit volgen | Een regel die deze mappen voorschrijft is niet gevonden in de repo | Geen |
| `docs/evidence`, `docs/research` | Agent tijdens een taak | Reviewer en maintainer | Een regel die deze mappen voorschrijft is niet gevonden in de repo; de bewijsplicht zelf staat in `CLAUDE.md:21` en `CLAUDE.md:40` | Geen |
| Build ledger (nieuw 2026-11-29) | Wie het feit vaststelde, direct daarna: ontwikkelaar `build` en `test`, bench-tester `bench` en `soak`, coördinator `decision` en `publish`; alleen toevoegen | Coördinator vóór een publicatie; wie een AC afvinkt | `CLAUDE.md:22`; `docs/guides/agent-build-and-bench.md:63-76` | `scripts/buildledger.py check --for publish` weigert een publicatie met gaten; `scripts/status_report.py` meldt rijen zonder taak en builds zonder ledger |
| Remote telemetry (nieuw) | Units van testers die toestemming gaven; `dl-remote-telemetry` haalt een tijdvak op en slaat het lokaal op | Agent die een build in het veld beoordeelt; nooit publiek delen | `.claude/skills/dl-remote-telemetry/SKILL.md:8-18`; `.claude/skills/dl-remote-telemetry/FIELD-PROOF.md:1-10` | Het script weigert onder meer een onjuist id, een te lang tijdvak en een geblokkeerde unit |

### 9.4 Backlog.md: werkvoorraad en taakgeheugen

Backlog.md is tegelijk planbord en archief van wat is besloten en bewezen. De configuratie is klein: prefix `TASK`, vier statussen, `auto_commit: false`, `bypass_git_hooks: false` en sinds 2026-12-10 `check_active_branches: false` (`backlog/config.yml:1-14`). Het zoeken over alle branches maakte een bord-export 78 tot 89 seconden traag; zonder is het 11 tot 13 seconden (TASK-3381). De CLI-gids beschrijft `backlog.md v1.46.1`; voor Roberts werkstation noemt hij v1.55.3 (stand 2026-11-04) (`docs/guides/backlog-cli.md:5`) en verderop 1.40.0 (S9.30).

| Onderdeel | Pad | Aantal | Opmerking |
|---|---|---|---|
| Actieve taken | `backlog/tasks/` | 1.237 (was 768) | Waarvan 75 subtaken; prioriteit: 397 medium, 338 low, 335 high, 167 zonder |
| Archief | `backlog/archive/tasks/` | 1.331 (was 1.324) | 1.285 Done, 44 To Do, 2 In Progress; bevat de hernummerde `TASK-3059` t/m `TASK-3087` |
| Milestones | `backlog/milestones/` | 1 (was 4) | Alleen `m-2 v2.0.0`; `m-0`, `m-1` en `m-3 v2.1.0` zijn op 2026-12-19 als leeg gearchiveerd (commit `7ecf0e548`). Taken gebruiken de naam, niet het nummer: 851 keer 2.0.0, 169 keer 2.1.0, 10 keer 1.8.0, 1 keer m-2, 206 zonder |
| Docs | `backlog/docs/` | 8 | SAT-inventarissen en -handleidingen |
| Decisions, drafts | `backlog/decisions/`, `backlog/drafts/` | 0 | Leeg; besluiten staan in ADR's en het SAT-register |
| Labels | frontmatter `labels:` | 215 verschillende (was 163) | Top: `sat` 303, `webui` 188, `bug` 158, `otdirect` 88, `docs` 86; `config.yml` definieert er sinds 2026-12-19 84, en 133 gebruikte labels staan daar niet bij (`backlog/config.yml:4`) |

Tellingen: frontmatter van `backlog/tasks/*.md` en `backlog/archive/tasks/*.md`, 2026-12-21. Sinds 2026-11-29 kwamen er 474 actieve taakbestanden bij en werden er 141 gewijzigd (`git diff --name-status 0243dfbfc HEAD -- backlog/tasks`).

Een taak doorloopt vaste stappen; elke overgang is één CLI-aanroep (`CLAUDE.md:36-40`). Wachten wordt expliciet gemarkeerd, zodat `scripts/agentic_throughput.py` de wachttijd uit de git-historie van het taakbestand kan dateren (`docs/guides/backlog-cli.md:137-147`).

```mermaid
stateDiagram-v2
  [*] --> ToDo: backlog task create
  ToDo --> InProgress: first action on pickup
  InProgress --> InProgress: plan, check AC with evidence, append notes
  InProgress --> WaitMaintainer: add label needs-maintainer-ok
  WaitMaintainer --> InProgress: decision recorded, label removed
  InProgress --> InReview: only field validation left
  InReview --> Done: field evidence in
  InReview --> InProgress: evidence shows a defect
  InProgress --> Done: every AC evidenced, final summary
  Done --> Archived: moved to backlog/archive/tasks
  Archived --> [*]
  note right of WaitMaintainer
    Tester requests start here.
    implement-next-task skips these tasks.
  end note
  note right of Done
    check_backlog_hygiene reports Done tasks
    with open ACs as INFO only.
  end note
```

| Wachtmarker | Betekenis | Bron |
|---|---|---|
| Label `needs-maintainer-ok` | Wacht op een besluit van Robert; verzoeken van testers krijgen dit label altijd. Op 32 actieve taken (was 15), waarvan 19 niet Done | `docs/guides/backlog-cli.md:141`; `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:120` |
| Status `In Review` | Alleen veldvalidatie rest; 25 taken (was 1) | `docs/guides/backlog-cli.md:142` |
| Label `needs-field-data` | Eén AC wacht op veldbewijs, het overige werk loopt door; op 1 actieve taak | `docs/guides/backlog-cli.md:143` |

De automatische inhoudsbewaking blijft licht. `pre-commit` 1c waarschuwt sinds 2026-12-09 als een taak naar Done gaat met een open AC zonder waiverregel, maar weigert nog niets (`scripts/check_done_gate.py:9-37`). `check_backlog_hygiene` in `evaluate.py` kijkt alleen naar Done-taken in `backlog/tasks/` met open AC's zonder deviation-notitie, en meldt die als INFO (`evaluate.py:3994-4036`). Het archief valt erbuiten.

#### Taaknummers: de sprong en de dubbele ID's

De nummers lopen van `TASK-1` tot `TASK-3652`, maar niet aaneengesloten: voor 2046 t/m 2900 bestaat geen bestand.

| Feit | Stand | Bron |
|---|---|---|
| Sprong van `TASK-2045` naar `TASK-2908` (2026-11-19) | De coördinator reserveerde een blok voor de onderzoeksbranch: taken 2900-2999 en ADR's 290-299. De CLI keek toen naar alle actieve branches en nam daarna het hoogste nummer plus één; de coördinator hield ID 2908 aan | commit `157181663` (sinds de samenvoeging van de onderzoeksbranch ook op `dev`); `backlog/tasks/task-2908 - Stable-2.0.0-docs-gaps-1.x-upgrade-path-BREAKING-list-known-issues-and-limitations.md:38` |
| Verdeling van de nummers | 1900-1999: 97, 2000-2099: 46, 2900-2999: 98, 3000-3099: 98, 3100-3199: 97, 3200-3299: 91, 3300-3399: 98, 3400-3499: 90, 3500-3599: 71, 3600-3652: 48 (topniveau, actief plus archief) | `id:`-regel per taakbestand |
| 29 dubbele ID's (2026-11-25) | 29 ID's kwamen tweemaal voor, in 59 bestanden. De CLI weigerde ze als ambigu: die taken waren niet te bekijken, te wijzigen of te sluiten | `backlog/tasks/task-3042 - Backlog-hygiene-29-duplicate-task-IDs-block-the-CLI-renumber-the-colliding-side-proposal-waits-for-Robert.md:21` |
| Oplossing (TASK-3042) | Het archiefbestand van elk paar kreeg een nieuw ID, `TASK-3059` t/m `TASK-3087`; zes archiefsubtaken volgden hun ouder; het bestand in `backlog/tasks/` hield zijn ID; een testtaak is verwijderd. In totaal 35 hernoemde archiefbestanden. De tabel van oud naar nieuw staat sinds 2026-12-03 in `docs/process/backlog-id-repair-2026-12-03.md`. Dit was een eenmalige, door Robert goedgekeurde uitzondering op de regel dat taakbestanden nooit direct worden bewerkt | `task-3042:49`; commit `78571bc20` |
| Melding van 2026-12-03 | De CLI meldde de 29 groepen opnieuw. Oorzaak was een hoofdboom die 1.490 commits achterliep, niet de repo. De regel sindsdien: werk in een verse worktree van `origin/dev`, nooit in de hoofdboom | `docs/process/backlog-id-repair-2026-12-03.md:63-65` |
| Volgend nummer | Sinds 2026-12-10 telt de CLI de eigen boom en de taakbestanden in alle worktrees, niet meer alle branches. Een nieuwe taak op een branch zonder worktree ziet hij niet; dat risico staat in de taaknotities | `backlog/tasks/task-3381*` (notitie "ID safety"); `backlog/config.yml:12` |
| Stand nu | 0 dubbele ID's op HEAD | `id:`-regel per taakbestand, `uniq -d` |

Twee git-hooks roepen sindsdien `scripts/check_backlog_task_ids.py` aan. Het script leest de `id:`-regel van elk taakbestand in `backlog/tasks`, `backlog/archive/tasks`, `backlog/completed` en `backlog/drafts`, en faalt alleen als een groep dubbele ID's een bestand uit de commit bevat, zodat een bestaande dubbeling elders geen ander werk blokkeert (`scripts/check_backlog_task_ids.py:2-12`; `scripts/check_backlog_task_ids.py:27`). De pre-push-modus dekt het geval dat de pre-commit-hook mist: twee worktrees die elkaars bestand niet zien kiezen hetzelfde volgende nummer, en een rebase draait de pre-commit-hook niet (`scripts/check_backlog_task_ids.py:14-18`).

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  WA["Worktree A<br/>backlog task create"]:::agent
  WB["Worktree B<br/>backlog task create"]:::agent
  CLI["backlog CLI<br/>next id is max plus one<br/>over tree and worktrees"]:::store
  PC{"pre-commit 1b<br/>same id in a staged<br/>and another task file?"}:::gate
  PP{"pre-push<br/>added id already in origin/dev<br/>under another file name?"}:::gate
  X1["Commit refused"]:::stop
  X2["Push refused"]:::stop
  SK["origin/dev not fetched<br/>warn and skip"]:::ext
  OD["origin/dev<br/>every task id unique"]:::ship

  WA --> CLI
  WB --> CLI
  CLI --> PC
  PC -->|"yes"| X1
  PC -->|"no"| PP
  PP -->|"yes"| X2
  PP -->|"no"| OD
  PP -.->|"ref missing"| SK
```

| Controle | Wanneer | Faalt als | Uitweg | Bron |
|---|---|---|---|---|
| `pre-commit` sectie 1b (TASK-3042) | De commit bevat een `backlog/**/*.md` | Een gestaged taakbestand deelt zijn ID met een ander taakbestand | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/pre-commit:60-75` |
| `pre-push` controle 1 (TASK-3096); de andere vier staan in §8.3 | Elke push | Een taakbestand dat in de gepushte reeks is toegevoegd, draagt een ID dat `origin/dev` al onder een andere bestandsnaam heeft. Is `origin/dev` niet opgehaald, dan waarschuwt de hook en slaat hij over | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/pre-push:34-38`; `.githooks/README.md:38-40` |
| Tests | `python scripts/run_tests.py` | n.v.t. | n.v.t. | `tests/test_backlog_task_id_check.py` (7 tests); `tests/test_backlog_prepush_task_id.py` (6 tests) |

De hooks werken alleen in een clone met `git config core.hooksPath .githooks` (`CLAUDE.md:25`).

### 9.5 OpenWolf: het geheugen tussen sessies

OpenWolf werkt alleen voor Claude Code: `AGENTS.md` en `.github/copilot-instructions.md` noemen het niet (`grep -ci wolf` geeft op beide 0, 2026-12-21). Zes Node-hooks plus `shared.js` hangen aan SessionStart, Read, Write, Edit, MultiEdit en Stop (`.claude/settings.json:11-118`). De hooks geven hints en waarschuwingen op stderr; ze blokkeren geen enkele actie.

Sinds 2026-12-11 (TASK-3391) vraagt het protocol minder leeswerk. De hooks beheren `anatomy.md` en `memory.md`, een agent schrijft daar niet meer met de hand in, en verplicht lezen is alleen nog `.wolf/do-not-repeat.md`; `cerebrum.md` raadpleegt hij per onderwerp (`.wolf/OPENWOLF.md:5-17`; `.claude/rules/openwolf.md:6-8`).

```mermaid
sequenceDiagram
  autonumber
  participant A as Agent session
  participant H as OpenWolf hooks
  participant AN as anatomy.md
  participant DN as do-not-repeat.md
  participant CE as cerebrum.md
  participant BU as buglog.json
  participant ME as memory.md
  participant D as Cron daemon

  A->>H: SessionStart
  H->>ME: session header
  H-->>A: reminder if cerebrum is stale
  A->>H: Read file
  H->>AN: look up entry
  H-->>A: description, repeated-read warning
  A->>H: Write or Edit
  H->>DN: scan Do-Not-Repeat
  H-->>A: warning on a match
  H--xBU: bug lookup fails silently
  H->>AN: add or update entry
  H->>ME: one line per write
  A->>BU: append entry after a fix, by hand
  A->>CE: append learning, by hand
  A->>DN: append mistake, by hand
  A->>H: Stop
  H->>ME: session summary
  H-->>A: reminder to update buglog and cerebrum
  Note over D,CE: Outside the session, if the daemon runs
  D->>AN: rescan every 6 hours
  D->>ME: consolidate at 02:00
  D->>CE: weekly AI task on Sunday 03:00
```

| Bestand | Getrackt | Levenscyclus | Bron |
|---|---|---|---|
| `anatomy.md` | Ja | Hook bij elke write; rescan elke 6 uur (`0 */6 * * *`), maximaal 500 bestanden | `.wolf/hooks/post-write.js:41-104`; `.wolf/cron-manifest.json:5-7`; `.wolf/config.json:5-62` |
| `cerebrum.md` | Ja | Groeit per les; de wekelijkse reflectie (`0 3 * * 0`) moet het onder 2.000 tokens houden | `.wolf/cron-manifest.json:57-64`; `.wolf/config.json:51-52` |
| `do-not-repeat.md` | Ja | Alleen toevoegen; afgesplitst van `cerebrum.md` op 2026-12-11 | `.wolf/do-not-repeat.md:3-4` |
| `buglog.json` | Ja | Alleen toevoegen; entry met `id`, `root_cause`, `fix`, `tags` | `.wolf/OPENWOLF.md:65-79` |
| `memory.md` | Nee | Sessielog; consolidatie om 02:00 (`0 2 * * *`) na 7 dagen | `.gitignore:99`; `.wolf/cron-manifest.json:23-25` |
| `cron-manifest.json` | Ja | Vijf taken: anatomy-rescan, memory-consolidatie, token-audit (maandag 00:00), cerebrum-reflectie, AI-suggesties (maandag 04:00) | `.wolf/cron-manifest.json:4-95` |
| `token-ledger.json`, `cron-state.json`, `hooks/_session.json` | Nee | Runtime-state per machine | `.gitignore:97-105` |

Of de daemon (poort 18790, dashboard 18791) draait, is niet gevonden in de repo (`.wolf/config.json:39-62`).

**Stand in git sinds 2026-11-29.** Het bijschrijven is weer op gang: 79 commits zonder merges raakten `.wolf/`, waarvan 32 `cerebrum.md` of `do-not-repeat.md` en 27 `buglog.json` (`git rev-list --count --no-merges 0243dfbfc..HEAD -- <pad>`; een deel komt van de samengevoegde onderzoeksbranch en is ouder). Daartegenover staan 144 commits met fix, fixes of fixed als woord in de onderwerpregel, dus niet elke fix krijgt een entry (`.wolf/OPENWOLF.md:49-65`; S9.19).

### 9.6 Graphify: de codegraaf

`graphify-out/graph.json` is een ongerichte graaf met `nodes`, `links` en `hyperedges`, gebouwd op commit `9eaf961` (sleutel `built_at_commit` in `graphify-out/graph.json`). Alleen `graph.json` en `GRAPH_REPORT.md` worden getrackt (`.gitignore:117-121`).

| Kenmerk | Waarde | Meetwijze |
|---|---|---|
| Nodes | 1.628: 1.568 `code`, 36 `concept`, 11 `document`, 7 `rationale`, 6 `image`; 1.504 uit `src/` | `file_type` en `source_file` per node in `graph.json` |
| Edges | 3.220: `calls` 1.291, `contains` 911, `defines` 497, `references` 294, `method` 61, `indirect_call` 59, `imports` 56, overige 51 | `relation` per link |
| Betrouwbaarheid | 3.003 `EXTRACTED`, 216 `INFERRED`, 1 `AMBIGUOUS` | `confidence` per link; rapport: 93% en 7% (`graphify-out/GRAPH_REPORT.md:8`) |
| Corpus | 76 bestanden, ongeveer 190.902 woorden, 93 communities | `graphify-out/GRAPH_REPORT.md:4-8` |
| Versheid | Rapport van 2026-07-26; 0 commits op `graphify-out/` sinds 2026-11-29, tegen 268 commits (zonder merges) die `src/` raakten; in de periode daarvoor 0 tegen 196 | `git log 0243dfbfc..HEAD -- graphify-out`; `git log --no-merges 0243dfbfc..HEAD -- src` |

De regel is: eerst `graphify query|path|explain` voor structuurvragen, het rapport alleen voor een brede review, en de graaf vult de C4-leesregels aan maar vervangt ze nooit (`CLAUDE.md:87`). De veroudering is zichtbaar in de inhoud: de grootste knoop van het rapport is `index.html (classic Web UI shell)` met 271 edges (`graphify-out/GRAPH_REPORT.md:105`), terwijl `src/OTGW-firmware/data/index.html` op HEAD niet meer bestaat. Wie de graaf raadpleegt, leest de code van juli (S9.1).

### 9.7 C4, regels en ADR's in het kort

- **C4.** De navigatieregel schrijft per scenario voor wat een agent leest: dertien scenario's, van "Bug in MQTT publishing" tot "New dependency", plus een tabel van de zeven componentdocs (`.claude/rules/navigation.md:12-40`). Wie het bezittende component niet kan noemen, leest eerst `c4-context.md` (`.claude/rules/navigation.md:53`). De rij "SAT/BLE feature" wijst naar `other-projects/SAT-develop/ (reference)`, `firmware-sat-spec.md` en de 5.1.0-delta; `thermo-nova-spec.md` is er sinds ADR-329 uit (`.claude/rules/navigation.md:21`; `.claude/rules/navigation.md:49`). De C4-subagent van `/update-docs-2x` werkt de docs gericht bij; `scripts/docs-scope-2x.sh` koppelt bronbestanden aan C4-documenten (`.claude/skills/update-docs-2x/SKILL.md:173-180`; `scripts/docs-scope-2x.sh:53-61`).
- **CLAUDE.md-familie.** De tabel "Where the rest lives" is sinds 2026-12-11 één alinea: die wijst naar vier regelbestanden, twee gidsen en de directive-changelog; andere gidsen staan bij de regel waar ze horen (`CLAUDE.md:87`; `CLAUDE.md:36`; `CLAUDE.md:65`; `CLAUDE.md:83`). Hoofdstuk 8 beschrijft het laden en handhaven.
- **ADR's.** Het corpus groeide met 48 bestanden naar 337; volgens de frontmatter zijn er 273 Accepted, 52 Superseded, 5 Proposed, 5 Rejected en 2 Amended. Een ADR begint als Proposed, gaat door de poorten van adr-kit en wordt na acceptatie alleen nog door een nieuwe ADR teruggedraaid (`CLAUDE.md:59`; `.claude/adr-kit-guide.md:110`). Twee ADR's ordenen de kennisbank zelf: ADR-292 legt de SAT-rangorde van §9.9 vast, en ADR-329 (2026-12-07) maakt de laatste 5.x-release de enige externe SAT-referentie (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:136-182`). Hoofdstuk 10 beschrijft de kit, de poorten en de tellingen.

### 9.8 Het SAT-register en de wachtrij: een privé-submodule (sinds 2026-11-21)

Tot 2026-11-21 stonden `sergeant-d-corrections.md`, de index en `open-questions.md` publiek in `docs/sat/`. Op die dag verhuisden ze op een maintainer-directive naar de privérepo `OTGW-sat-decisions`, die als submodule onder `docs/sat/decisions/` hangt, branch `main` (`.gitmodules:10-13`; `.claude/rules/sat-ground-truth.md:12`; commit `0c59f2db0`). In deze checkout is de submodule niet uitgecheckt.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  SGD["SAT designer<br/>answer on Discord"]:::human
  AG["Agent session<br/>records the answer first"]:::agent

  subgraph PRIV["Private repo OTGW-sat-decisions"]
    REG["sergeant-d-corrections.md<br/>numbered entries"]:::ext
    IDX["sergeant-d-corrections.index.json<br/>generated"]:::ext
    OQ["open-questions.md<br/>table and Live queue"]:::ext
  end

  subgraph PUB["Public repo OTGW-firmware"]
    GL["gitlink docs/sat/decisions<br/>pointer bump per batch of entries"]:::store
    REF["Tasks, ADRs, commits, posts<br/>entry numbers only, no quotes"]:::store
    SC["sat_corrections_index.py<br/>sat_open_questions.py"]:::gate
    TS["test_sat_corrections_index<br/>test_open_questions_status"]:::gate
    SKIP["Without the submodule<br/>scripts print skipped, tests skip"]:::stop
  end

  SGD ==> AG
  AG -->|"new entry"| REG
  AG -->|"question row"| OQ
  SC -->|"--update"| IDX
  SC -->|"--update"| OQ
  AG -->|"commit names the entry range"| GL
  AG -->|"cites entry number"| REF
  REG -.->|"checked out"| SC
  REG -.->|"checked out"| TS
  SC -.->|"not checked out"| SKIP
  TS -.->|"not checked out"| SKIP
```

| Vraag | Antwoord op HEAD | Bron |
|---|---|---|
| Wat is publiek nog zichtbaar? | De gitlink (`b804e41`), de regel met de rangorde, de scripts en tests, en entrynummers in taken, ADR's, commitberichten en documenten. De registertekst zelf niet | `git ls-tree HEAD docs/sat/decisions`; `.claude/rules/sat-ground-truth.md:11-12` |
| Wat mag een publiek bestand zeggen? | Het entrynummer; nooit een citaat uit de entry | `.claude/rules/sat-ground-truth.md:12` |
| Hoe groot is het register? | Niet telbaar zonder submodule. Laatste publieke versie (2026-11-21): 450 entries, 278 vraagrijen, 2 open. Het laatste bumpbericht noemt de entries 690 en 691 | commit `0c59f2db0`; commit `0015a1043` |
| Hoe vaak beweegt de pointer? | 138 commits raakten de gitlink sinds de verhuizing van 2026-11-21, waarvan 70 sinds 2026-11-29; 39 van die 70 dragen `[no-task]` | `git rev-list --count e22c59e..HEAD -- docs/sat/decisions`; hetzelfde vanaf `0243dfbfc` |
| Wie mag de pointer verzetten? (nieuw 2026-12-16) | Alleen een commit die dat zegt: `pre-commit` weigert elke gitlink zonder `OTGW_GITLINK_ALLOW=1`, `commit-msg` eist `docs(sat):` of "register pointer" in het subject. Aanleiding: twee keer op één dag ging de pointer ongemerkt mee | `.githooks/pre-commit:15-30`; `.githooks/commit-msg:39-57` |
| Wat veranderde er publiek bij de verhuizing? | De drie registerbestanden verdwenen uit `docs/sat/`, de gitlink kwam erbij en 88 bestanden werden gewijzigd. In 28 ADR-bestanden verving de commit het registerpad door `docs/sat/decisions/`: 23 Accepted, 3 Proposed, 2 Superseded (S9.29) | `git show --name-status 0c59f2db0`; status op de parent `1c6920b51` |
| Is de oude inhoud weg? | Nee. De versies tot aan de verhuizing staan in de publieke git-geschiedenis; die is niet herschreven | commit `0c59f2db0` (parent `1c6920b51`) |
| Wat doen de scripts zonder submodule? | Beide melden "SAT decision register not checked out (docs/sat/decisions, private submodule): skipped" en eindigen met exit 0 | `scripts/sat_corrections_index.py:157-160`; `scripts/sat_open_questions.py:189-192` |
| Wat doen de tests zonder submodule? | `skipTest`; de testrun blijft groen zonder dat register, index of wachtrij is gecontroleerd | `tests/test_sat_corrections_index.py:26-27`; `tests/test_open_questions_status.py:32-33` |
| Hoe komt een agent aan de inhoud? | Met toegang tot de privérepo: de post-checkout-hook initialiseert bij een nieuwe worktree alle submodules. Zonder toegang is de rang-1-bron niet leesbaar | `.githooks/README.md:48-53` |

Met submodule werkt de keten als voorheen. `sat_corrections_index.py --update` schrijft na elke nieuwe entry de index met per entry `source`, `kind`, `discord_link`, `supersedes` en `tasks` (`scripts/sat_corrections_index.py:8-30`). `sat_open_questions.py --update` ververst de Live queue; `--check` controleert ook het grootboek: een open vraag-ID staat in één rij, één Discord-post hoort bij één open rij (tenzij de rijen elkaar noemen) en, nieuw (TASK-3400), een vraag-ID in een registerkop vanaf entry 612 heeft een rij. Het waarschuwt als een Proposed ADR een vraag openhoudt die het register al noemt (`scripts/sat_open_questions.py:15-22`; `scripts/sat_open_questions.py:53-116`; `scripts/sat_open_questions.py:203-218`). Oude entries worden nooit herschreven; een latere entry noemt de entry die hij wijzigt (`.claude/rules/sat-ground-truth.md:23`). Skills en commands wijzen naar het nieuwe pad (`.claude/skills/implement-next-task/SKILL.md:141`; `.claude/commands/backlog_discord.md:33`). De dialoog zelf staat in §6.8.

**De 24-uursregel (nieuw 2026-12-17, entry 678).** Tot die dag blokkeerde een open vraag de implementatie zonder tijdslimiet. Nu beslist na 24 uur zonder antwoord van Sergeant D Robert of anders ons eigen advies. Het besluit krijgt een eigen entry met een id `SD-AUTO-YYYYMMDD-NN`, gekoppeld aan de vraag; Sergeant D hoort het en zijn latere antwoord wint (`.claude/rules/sat-ground-truth.md:25`; `docs/process/directive-changelog.md:35`; `docs/process/directive-changelog.md:41`). De bumpberichten laten het gebruik zien: entry 680 en 686 dragen zo'n id (commit `89949d54a`; commit `2cd1839d8`).

### 9.9 De SAT-rangorde en de referentie (gewijzigd 2026-11-21, 2026-11-28 en 2026-12-07)

De rangorde is omgedraaid. Tot 2026-11-21 stond thermo-nova op de gepinde commit op rang 2 en de firmware onderaan; nu zijn de vastgelegde besluiten en onze eigen implementatie leidend en is Alex Wijns SAT een referentie (`.claude/rules/sat-ground-truth.md:6-15`; ADR-292).

```mermaid
flowchart TD
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  Q["Question: what must SAT do?"]:::agent
  R1["Rank 1: recorded decisions<br/>SAT designer and maintainer<br/>private register"]:::ext
  R2["Rank 2: our implementation<br/>SAT sources, SAT ADRs,<br/>firmware-sat-spec.md"]:::store
  R3["Rank 3: OpenTherm spec,<br/>application notes, field data"]:::store
  R4["Rank 4, reference only:<br/>Alex Wijn SAT 5.1.0 in SAT-develop,<br/>5.1.0 delta"]:::ext
  BUG["Code differs from a decision:<br/>the decision wins, the code is a bug"]:::stop
  ASK["Not found anywhere:<br/>write so, ask the SAT designer,<br/>after 24 hours our own advice"]:::human

  Q --> R1 --> R2 --> R3 --> R4
  R2 -.-> BUG
  R4 --> ASK
```

| Rang | Bron | Waar | Bron van de regel |
|---|---|---|---|
| 1 | Besluiten en correcties van Sergeant D en SAT-besluiten van Robert | `docs/sat/decisions/sergeant-d-corrections.md` (privé) | `.claude/rules/sat-ground-truth.md:11-12` |
| 2 | Onze implementatie; bij een verschil met een besluit wint het besluit en is de code een bug | `src/OTGW-firmware/SAT*.ino`, `SATtypes.h`, de SAT-ADR's, `docs/sat/firmware-sat-spec.md` | `.claude/rules/sat-ground-truth.md:13` |
| 3 | OpenTherm-specificatie, de application notes (waaronder de Application Functional Specification v1.1f) en velddata van testers | `docs/opentherm specification/`, `other-projects/OT-Spec/`, captures | `.claude/rules/sat-ground-truth.md:14`; `.claude/rules/sat-ground-truth.md:21` |
| 4 | Referentie, niet leidend: Alex Wijns SAT op de laatste 5.x-release. `thermo-nova-spec.md` hoort sinds ADR-329 niet meer bij deze rang | `other-projects/SAT-develop/`, `docs/sat/alex-sat-5.1.0-delta.md` | `.claude/rules/sat-ground-truth.md:15` |

De referentie zelf verschoof in twee stappen, en op 2026-12-07 legde ADR-329 het resultaat vast:

| Datum | Gitlink `other-projects` | Inhoud van de SAT-map | Bron |
|---|---|---|---|
| tot 2026-11-21 | `770aa45` | `SAT-releases-thermo-nova/` op `7beaaf5` | vorige peildatum |
| 2026-11-21 | `2b01ba65` | `SAT-develop/` op develop `ba515c8` | commit `7085821c9` |
| 2026-11-28 | `206431dc` | `SAT-develop/` als release 5.1.0 = `9c2fad9`; de mapnaam is historisch | commit `002b88b75`; `.claude/rules/sat-ground-truth.md:15` |

De regels eromheen:

- **Verversen alleen bewust.** `SAT-develop/` wordt alleen bijgewerkt als er een nieuwere 5.x-release is, in één commit die tag en commit vastlegt in `UPSTREAM_COMMIT` en in de README van `other-projects` (`.claude/rules/sat-ground-truth.md:28`). De oude pinregel op `7beaaf5` is vervallen. `check_sat_reference_snapshot` waarschuwt als de kopie ontbreekt en faalt in de volledige run als de commit niet klopt (`evaluate.py:709-730`).
- **Oude citaten blijven geldig.** Citaten op `7beaaf5` of op develop `ba515c8` worden gecontroleerd in de volledige upstream-clone naast de repo, `../OTGW-reference/SAT-git` (`.claude/rules/sat-ground-truth.md:15`).
- **`thermo-nova-spec.md` is historie.** Het document beschrijft de code op `7beaaf5`, het vertrekpunt van de port, en blijft staan zoals het is (ADR-329). Wat 5.1.0 anders doet staat in `docs/sat/alex-sat-5.1.0-delta.md`: 189 commits na `7beaaf5`, PWM en modusschakeling eerst, feiten en lezingen apart gemarkeerd, en sinds 2026-12-04 een vergelijking met onze firmware (`docs/sat/alex-sat-5.1.0-delta.md:1-11`; `docs/sat/alex-sat-5.1.0-delta.md:127`).
- **Een verwijzing is geen waarheid.** Verwijst Sergeant D naar thermo-nova of Alex Wijns code, dan is dat een reden om die code te lezen: het team geeft hem de feitelijke verschillen, voor- en nadelen en een advies (`.claude/rules/sat-ground-truth.md:21`).
- **Pariteitstests controleren nu niets.** Ze lezen de verdwenen map `other-projects/SAT-releases-thermo-nova/` en slaan zich over; ADR-329 zegt dat die map niet terugkomt; wat er met de tests gebeurt is nog een open besluit voor Robert (ADR-292, `:293-301`).

SAT-documenten en onderzoek sinds 2026-11-15:

| Document | Inhoud | Omvang | Bron |
|---|---|---|---|
| `docs/sat/alex-sat-5.1.0-delta.md` (2026-11-28) | Verschillen van release 5.1.0 tegenover `7beaaf5`; referentiedocument onder ADR-292, sinds 2026-12-04 met een vergelijking met onze firmware | 212 regels | `docs/sat/alex-sat-5.1.0-delta.md:1-11` |
| `docs/sat/field-run-recipe-2.0.0.md` (2026-11-16) | Recept voor de veldruns die de 2.0.0-stable-gate dragen, met een korte publieke versie aan het eind | 59 regels | `docs/sat/field-run-recipe-2.0.0.md:1-6` |
| `docs/sat/sat-msgid-inventory.md` (2026-11-22, uitgebreid 2026-12-07) | Per SAT-regel welke OpenTherm-MsgID's hij leest en schrijft; alleen-lezen inventaris voor besluiten van Sergeant D, nu met nagelopen rijen, een registercontrole per regel en een koppeling van regel naar test (TASK-3181) | 629 regels | `docs/sat/sat-msgid-inventory.md:1-13` |
| `docs/sat/research/2026-11-22-room-oscillation.md` | Analyse, theorie, literatuur en simulatie van kameroscillatie; uitsluitend voorstellen, niets besloten | 167 regels | `docs/sat/research/2026-11-22-room-oscillation.md:1-3` |
| `docs/sat/sat-low-load-r01-r42-crosswalk-2026-12-07.md` (nieuw) | Per reviewpunt R01 t/m R42 wat firmware en tests nu laten zien, met een tweede lezing; vinkt geen AC af | 74 regels | `docs/sat/sat-low-load-r01-r42-crosswalk-2026-12-07.md:1-7` |
| `docs/sat/model/` (nieuw) | TLA+-model van de SAT-modusmachine, gecontroleerd met TLC; elke eigenschap verwijst naar een entrynummer | README van 232 regels plus `SatMode.tla` | `docs/sat/model/README.md:1-7` |
| `docs/sat/research/2026-12-18-settle-gate-question-draft.md` (nieuw) | Conceptvraag voor Sergeant D, geschreven zonder toegang tot het register en daarom eerst te controleren | 42 regels | `docs/sat/research/2026-12-18-settle-gate-question-draft.md:1-6` |
| `docs/research/2026-11-20-flash-budget-step1-measurement.md` | Meting van het flashbudget (TASK-1955) | 1 notitie | commit `d18c9c8d4` |

### 9.10 Overige referenties, onderzoek en bewijs

| Kennisbron | Rol | Rangorde of gebruik | Bron |
|---|---|---|---|
| OpenTherm-specificatie v4.2 | Grondwaarheid voor protocolvragen | Eerste stap bij elke gebruikersbug; bij een ontwerpkeuze wint de spec | `.claude/rules/firmware-coding.md:153-159` |
| `other-projects/` | Referentie-implementaties: de ESP32-port (`OT-Thing-OTGW32/`), Alex Wijns SAT (`SAT-develop/`), de PIC-firmware 6.6 (`otgw-6.6/`) en otmonitor 6.6 (`otmonitor-6.6/`); daarnaast `OT-Spec/` voor de application notes | Tweede stap; alleen-lezen, nooit letterlijk kopiëren | `.claude/rules/navigation.md:44-51`; `.claude/rules/sat-ground-truth.md:14` |
| `docs/pic/pic-firmware-6.8-spec.md` | Wat de PIC 6.8 doet, voor pariteitswerk | Geschreven uit `otgw-6.8/gateway.asm` in dezelfde submodule | `docs/pic/pic-firmware-6.8-spec.md:1-12` |
| OpenTherm-library | Bronbibliotheek als submodule `src/libraries/OpenTherm` | Wijst naar de eigen fork (`rvdbreemen/opentherm_library`); de pointer mag sinds 2026-12-21 mee in een commit met "library pointer" in het subject | `.gitmodules:4-6`; `.githooks/README.md:36` |
| Equipment matrix | Welke Data-ID's een ketel of thermostaat beantwoordde | Verplicht bij elke supportvraag over ondersteuning (directive 2026-11-11); een eigen capture gaat erboven | `.claude/rules/discord.md:26-31` |
| `docs/research/` | Spikes en onderzoek, 14 van de 16 notities met datum in de naam | Vrij gebruik; geen regel noemt de map. De regel "eerst open source zoeken" legt de vergelijking vast in de taaknotities, niet hier | `CLAUDE.md:45`; eigen telling 2026-12-21 |
| `tools/research/sat/` | Simulaties achter SAT-vragen; uit `scripts/` verhuisd met TASK-1634 | Geen operationele tooling | `tools/research/sat/README.md:1-12` |
| Replays door de echte SAT-code (2026-11-26 en 2026-11-27, TASK-3101, TASK-3106; uitgebreid met TASK-3236) | `scripts/sat_selftune_replay.py` compileert het echte tunerblok van de SAT-zelftuning op de host en voert het de ticks van een capture, baseline tegen een variant. `tests/test_sat_selftune_replay_gate.py` legt de uitkomst vast op drie geanonimiseerde captures (alleen getallen) en faalt op twee mutanten van de tuner. `scripts/gen_sat_pwm_tap_replay.py` schrijft drie synthetische replay-fixtures (een warmwatertap aan het eind van de PWM-aan-fase, en een controle) die een host-test door het echte PWM-blok stuurt. `scripts/sat_selftune_closedloop.py` (nieuw) rekent kandidaat-regels door in een gesloten lus met een model van huis en ketel, en bewijst eerst dat zijn Python-port gelijk loopt met het echte tunerblok | De praktische vorm van de regel dat velddata onze implementatie valideert. De replay zelf is open loop, dus alleen de eerste beslissing en de venstergemiddelden zeggen iets. Zonder C++-compiler worden de gatetests overgeslagen, niet stil geslaagd; een bewuste tunerwijziging past golden-waarden en fixtures in dezelfde commit aan | `.claude/rules/sat-ground-truth.md:22`, `scripts/sat_selftune_replay.py:2-6`, `scripts/sat_selftune_replay.py:21-22`, `tests/test_sat_selftune_replay_gate.py:2-16`, `scripts/gen_sat_pwm_tap_replay.py:2-12`, `scripts/gen_sat_pwm_tap_replay.py:14-20`, `scripts/sat_selftune_closedloop.py:2-14` |
| `docs/evidence/` | Bewijs dat niet in een taaknotitie past | Vrij gebruik, geen regel | eigen telling 2026-12-21 |
| `OTGW-field-data` (buiten de repo) | Build ledgers, benchruns, retro's, statusbord en opgehaalde telemetrie | Niet in de repo; alleen als verwijzing zichtbaar. Sinds 2026-11-29 is het ledger `_builds/<build>.md` de vaste bewijsplek per build: "a fact that is not in the ledger is not evidence". Een ledger verhuist 7 dagen na publicatie naar het archief | `CLAUDE.md:22`; `docs/guides/agent-build-and-bench.md:63-76`; `docs/guides/agent-build-and-bench.md:255` |
| Remote telemetry (nieuw, optioneel voor testers) | Diagnostische opnames van units waarvan de eigenaar ja zei; de server bewaart ze 30 dagen | De skill `dl-remote-telemetry` haalt één unit en tijdvak op; pseudoniem, blijft lokaal, nooit in een commit of post | `docs/guides/remote-telemetry.md:1-7`; `.claude/skills/dl-remote-telemetry/SKILL.md:8-18` |
| Veldbewijs (proef, nieuw 2026-12-10) | Zet de telemetrie van een build om in één ledgerregel per AC, voor vier benoemde AC's | Vinkt nooit zelf een AC af en vervangt de benchtest niet; na de proef mag een veld-AC van een nieuwe taak op zo'n regel steunen | `.claude/skills/dl-remote-telemetry/FIELD-PROOF.md:1-10` |

Er zijn nu vier submodules: `src/libraries/SimpleTelnet`, `src/libraries/OpenTherm`, `other-projects` en `docs/sat/decisions` (`.gitmodules:1-13`). Bij de eerste checkout van een nieuwe worktree (`git worktree add`) initialiseert een post-checkout-hook ze allemaal, met `--reference ... --dissociate` naar de volledige kopie in de hoofd-worktree (`.githooks/README.md:48-53`). De externe kant van deze bronnen staat in hoofdstuk 11.

### 9.11 Welke vraag naar welke bron

| Vraag | Eerste bron | Daarna | Bron |
|---|---|---|---|
| Bestaat er al werk aan, wat is besloten, wat is het bewijs? | `backlog search "<topic>" --plain` | Taaknotities en eindsamenvatting | `CLAUDE.md:36-40` |
| Welk architectuurbesluit geldt hier? | `/adr-kit:context <topic>` | De ADR zelf in `docs/adr/` | `CLAUDE.md:57` |
| Welke SAT-taak is de volgende, en wie bezit welk SAT-bestand? | `docs/sat/sat-low-load-agent-handoff-2026-10-28.md` | De taakmetadata in de backlog, die leidend is voor afhankelijkheden | `CLAUDE.md:38`; `docs/sat/sat-low-load-agent-handoff-2026-10-28.md:3`, `:35` |
| Welk component bezit deze code, wat lees ik eerst? | `docs/c4/c4-context.md`, `docs/c4/c4-component.md` | Scenariotabel in de navigatieregel | `.claude/rules/navigation.md:10-42` |
| Wat roept X aan, hoe hangt de code samen? | `graphify query`, `path`, `explain` (graaf van juli) | `GRAPH_REPORT.md` bij een brede review | `CLAUDE.md:87` |
| Is dit bestand het lezen waard? | `.wolf/anatomy.md` (facultatief) | Grep of Glob als de beschrijving niet volstaat | `.wolf/OPENWOLF.md:7-8` |
| Welke fout maakten we eerder? | `.wolf/do-not-repeat.md` | `.wolf/buglog.json`, daarna `cerebrum.md` op onderwerp | `.wolf/OPENWOLF.md:12-13`; `.wolf/OPENWOLF.md:63` |
| Wat zegt het protocol? | OpenTherm-specificatie v4.2 | `other-projects/`, met Schelte Brons projecten voorop | `.claude/rules/firmware-coding.md:155-156` |
| Wat doet de PIC precies? | `docs/pic/pic-firmware-6.8-spec.md` | `otgw-6.6/` in `other-projects/` | `docs/pic/pic-firmware-6.8-spec.md:3`; `.claude/rules/navigation.md:50` |
| Werkt ketel of thermostaat X? | Equipment matrix | Capture van de gebruiker | `.claude/rules/discord.md:26-31` |
| Wat moet SAT doen? | Het privéregister `docs/sat/decisions/sergeant-d-corrections.md` | Onze implementatie en de SAT-ADR's; dan OpenTherm-spec en velddata; anders een vraag aan Sergeant D, en na 24 uur Robert of ons eigen advies | `.claude/rules/sat-ground-truth.md:10-15`; `.claude/rules/sat-ground-truth.md:19` |
| Hoe doet Alex Wijns SAT dit? | `other-projects/SAT-develop/` (release 5.1.0) | `docs/sat/alex-sat-5.1.0-delta.md`, `docs/sat/thermo-nova-spec.md` voor `7beaaf5` (historisch) | `.claude/rules/sat-ground-truth.md:15`; `docs/sat/alex-sat-5.1.0-delta.md:1-11` |
| Welke SAT-vraag staat nog open? | Live queue in `docs/sat/decisions/open-questions.md` (privé) | De vragentabel in hetzelfde bestand | `scripts/sat_open_questions.py:2-6` |
| Welke directive geldt sinds wanneer? | `docs/process/directive-changelog.md` | `CLAUDE.md` bij twijfel (S9.10) | `docs/process/directive-changelog.md:8-35` |
| Hoe bouw, flash of bench ik? | `docs/guides/agent-build-and-bench.md` | `docs/guides/versioning-policy.md`, `docs/guides/worktrees.md` | `CLAUDE.md:87` |
| Wat is er met build X gebeurd? (nieuw) | Het build ledger `OTGW-field-data/_builds/<build>.md` | `python scripts/status_report.py` voor het bord over alle builds | `CLAUDE.md:22`; `docs/guides/agent-build-and-bench.md:75` |
| Hoe gedraagt een build zich in het veld? (nieuw) | De skill `dl-remote-telemetry`, met `field_proof.py` voor het oordeel | Een capture van de tester | `.claude/skills/dl-remote-telemetry/SKILL.md:8-18`; `.claude/skills/dl-remote-telemetry/FIELD-PROOF.md:12-28` |

### 9.12 Levenscyclus: van melding tot vastgelegde kennis

Eén melding kan in vier bronnen eindigen. Het diagram volgt de route; de okerkleurige ruiten zijn de beslispunten.

```mermaid
flowchart TD
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  R["Report<br/>Discord, GitHub, Tweakers"]:::ext
  M["Monitor loops<br/>backlog_discord, GitHub sweep,<br/>check_otgw_issues"]:::bot
  T["Backlog task<br/>To Do, with source ref"]:::store
  Q1{"Tester request<br/>or maintainer call?"}:::gate
  W["Label needs-maintainer-ok<br/>question to maintainer by DM"]:::human
  P["Pickup: In Progress<br/>read ADRs, C4, cerebrum, buglog"]:::agent
  Q2{"SAT behaviour<br/>unclear?"}:::gate
  SQ["Question queue<br/>private open-questions.md"]:::ext
  SD["SAT designer answers,<br/>after 24 hours own advice"]:::human
  SR["Register entry in the private repo<br/>index refreshed, pointer bumped"]:::ext
  Q3{"Architecture, contract<br/>or dependency change?"}:::gate
  AP["ADR Proposed<br/>four gates"]:::store
  AA["ADR Accepted<br/>maintainer reply by DM"]:::human
  I["Implement<br/>old versus fix evidence"]:::agent
  D["Task Done<br/>final summary per AC"]:::ship
  K["Knowledge update<br/>build ledger, buglog,<br/>do-not-repeat, cerebrum"]:::store
  U["update-docs-2x<br/>manuals, API docs, C4"]:::agent
  AR["Archive<br/>backlog/archive/tasks"]:::store

  R --> M --> T --> Q1
  Q1 -->|"yes"| W --> P
  Q1 -->|"no"| P
  P --> Q2
  Q2 -->|"yes"| SQ --> SD --> SR --> Q3
  Q2 -->|"no"| Q3
  Q3 -->|"yes"| AP --> AA --> I
  Q3 -->|"no"| I
  I --> D --> K --> AR
  D -.->|"at a release or on request"| U
```

| Stap | Wat er wordt vastgelegd | Bron |
|---|---|---|
| Melding wordt taak | De coördinator triageert; `otgw-architect` maakt per melding één taak met de URL in de beschrijving, na een controle op dubbele meldingen (sinds 2026-12-16) | `.claude/commands/check_otgw_issues.md:9-13`; `.claude/commands/check_otgw_issues.md:45` |
| Nieuw taak-ID | Het ID moet uniek zijn; `pre-commit` 1b en `pre-push` weigeren een dubbel ID | `.githooks/pre-commit:60-75`; `.githooks/pre-push:34-38` |
| Verzoek van een tester | Label `needs-maintainer-ok` en een notitie met de naam van de tester | `.claude/commands/backlog_discord.md:21` |
| Oppakken | `In Progress` als eerste actie, daarna `/adr-kit:context`; voor SAT het register | `CLAUDE.md:36`; `.claude/skills/implement-next-task/SKILL.md:140-142` |
| SAT-antwoord | Genummerde entry (na 24 uur zonder antwoord een `SD-AUTO`-entry) in het privéregister vóór de implementatie, index en Live queue verversen, de gitlink bumpen; daarna een backlogtaak per besluit. Publiek verschijnt alleen het entrynummer | `.claude/rules/sat-ground-truth.md:23`; `.claude/rules/sat-ground-truth.md:25`; `.claude/rules/sat-ground-truth.md:12` |
| ADR | Proposed bij de taak zelf, nooit door de agent zelf geaccepteerd; acceptatie door Robert, standaard als antwoord op een DM (hoofdstuk 10) | `.claude/skills/implement-next-task/SKILL.md:160`; `CLAUDE.md:18-19` |
| Done | AC's met bewijs uit dezelfde sessie, eindsamenvatting per AC; de feiten staan in het build ledger | `CLAUDE.md:22`; `CLAUDE.md:40` |
| Kennis bijwerken | `graphify update src`, entry in `buglog.json`, les in `cerebrum.md` of `do-not-repeat.md`. In git is dat zichtbaar voor de OpenWolf-bestanden, niet voor de graaf (§9.5, §9.6) | `.claude/skills/implement-next-task/SKILL.md:242-243` |
| Documentatie | `/update-docs-2x`, standalone of in releasemodus, met fase 3C voor C4 | `.claude/skills/update-docs-2x/SKILL.md:173-180` |

### 9.13 Spanningen

De nummers van de vorige versie zijn waar mogelijk behouden; S9.30 en hoger zijn nieuw sinds 2026-11-29; opgeloste rijen blijven staan met datum en bron. De rijen S9.8 t/m S9.11 en S9.16 overlappen met hoofdstuk 8 en 10 en staan hier met eigen citaten.

| # | Spanning | Ene kant | Andere kant | Leidend |
|---|---|---|---|---|
| S9.1 | De codegraaf is verouderd en het voorgeschreven commando ververst de getrackte graaf niet | `CLAUDE.md:87`: "After changing `src/` run `graphify update src`" | Rapport van 2026-07-26, 0 commits sinds 2026-11-15 tegen 464 `src`-commits (196 tot 2026-11-29, 268 daarna); de grootste knoop is een bestand dat niet meer bestaat (`graphify-out/GRAPH_REPORT.md:1`; `graphify-out/GRAPH_REPORT.md:105`). Volgens een taaknotitie schrijft het commando naar `src/graphify-out/`, dat gitignored is (`.gitignore:117-121`; `backlog/tasks/task-1707 - OT-Direct-gateway-mode-own-reads-and-commands-only-in-alternative-slots-as-on-the-PIC-follow-up-of-TASK-1701.md:47`) | C4 boven graphify (`CLAUDE.md:87`) |
| S9.2 | De OpenWolf-hooks lezen de buglog in een ander formaat dan het bestand heeft | Het bestand is een JSON-lijst met 259 entries (`.wolf/buglog.json:1-3`) | De hooks lezen `{bugs: [...]}`; de buglog-waarschuwing, de automatische bug-detectie en de lege-buglog-melding falen stil (`.wolf/hooks/pre-write.js:77-92`; `.wolf/hooks/post-write.js:244-256`; `.wolf/hooks/session-start.js:60-68`) | De bestandsinhoud; de hooks passen er niet bij |
| S9.3 | Buglog-ID's zijn niet uniek | `.wolf/OPENWOLF.md:68`: `"id": "bug-NNN"` | 259 entries, 250 unieke ID's (`.wolf/buglog.json:1-3`) | `OPENWOLF.md` |
| S9.4 | `anatomy.md` bevat secties buiten de repo | `.wolf/do-not-repeat.md:59-60`: zulke secties verwijderen vóór een commit, omdat de repo publiek is | In de gecommitte versie liggen 175 van de 290 secties buiten de repo (103 met `../`, 72 met een absoluut Windows-pad); het waren er 171 van de 283. De push-poort vangt alleen nieuwe regels met een herkenbaar lokaal pad (`.wolf/anatomy.md:6-50`; `scripts/check_push_gate.py:14`) | `.wolf/do-not-repeat.md:60` |
| S9.5 | De OpenWolf-leerbestanden beschrijven de eigen hooks onjuist | `.wolf/do-not-repeat.md:60`: "OpenWolf records every file read" | Van de hooks schrijft alleen `post-write.js` in `anatomy.md`; `post-read.js` werkt alleen `_session.json` bij (`.wolf/hooks/post-write.js:41-104`; `.wolf/hooks/post-read.js:65`) | De hookcode |
| S9.6 | Kop en budget van `cerebrum.md` zijn achterhaald | Kop "Last updated: 2026-08-23" (`.wolf/cerebrum.md:5`); budget 2.000 tokens (`.wolf/config.json:51-52`) | Entries tot 2026-12-21, 39.040 bytes, ook na de afsplitsing van Do-Not-Repeat (`.wolf/cerebrum.md:133`) | De inhoud |
| S9.7 | `cerebrum.md` spreekt de backlogconfiguratie tegen | `.wolf/cerebrum.md:84`: `backlog task edit` "AUTO-COMMITS in the dev worktree" | `auto_commit: false` (`backlog/config.yml:10`; `docs/guides/backlog-cli.md:147`) | `backlog/config.yml` |
| S9.8 | Opgelost (2026-12-11, commit d6578c9db). De blokkeermelding van de guard verwees naar de verboden MCP-server | `CLAUDE.md:20`; `CLAUDE.md:36`: alleen de `backlog`-CLI | "Use the backlog CLI instead (never the backlog MCP server)" (`.claude/hooks/backlog-mcp-guard.py:49-58`) | Beide gelijk |
| S9.9 | De werkregel is strenger dan de hook | `CLAUDE.md:25`; `CLAUDE.md:38`: het taakbestand moet gestaged zijn | De hook accepteert ook een al getrackt taakbestand (`.githooks/commit-msg:8-11`; `.githooks/commit-msg:123-159`) | De hook als feitelijke handhaving; `CLAUDE.md` als werkregel |
| S9.10 | `directive-changelog.md` loopt achter | `CLAUDE.md:18-19`; `CLAUDE.md:44`: vragen per DM (route sinds 2026-11-12), DM als standaard en interactief alleen per batch | Regel 26 zegt nog "interactively"; rijen ontbreken onder meer voor de DM-route (2026-11-12), de DM-standaard (2026-11-26), het privéregister (2026-11-21), de equipment matrix (2026-11-11) en dertien van de veertien directives sinds 2026-11-29 (§8.7); de rijen van 2026-11-21 en 2026-11-28 staan niet in datumvolgorde (`docs/process/directive-changelog.md:17-18`; `docs/process/directive-changelog.md:26`; `.claude/rules/sat-ground-truth.md:12`; `.claude/rules/discord.md:26`) | `CLAUDE.md` en de regelbestanden |
| S9.11 | De verwijzing naar de regelbestanden mist er een | Vier regelbestanden (`CLAUDE.md:87`) | `.claude/rules/openwolf.md` bestaat en geldt op alle bestanden (`.claude/rules/openwolf.md:1-4`) | De bestanden in `.claude/rules/` |
| S9.12 | De referentieset in `other-projects` is per bron anders beschreven | Vier mappen (`.claude/rules/navigation.md:44-51`) | Ook `OT-Spec/` (`.claude/rules/sat-ground-truth.md:14`); ook `otgwmcu`, HA `opentherm_gw` en `pyotgw` (`.claude/rules/firmware-coding.md:156`); ook `otgw-6.8` en `OTGW-documentation` (`docs/pic/pic-firmware-6.8-spec.md:5-9`) | `other-projects/README.md`, niet uitgecheckt in deze checkout |
| S9.13 | Deels opgelost (2026-11-29, `CLAUDE.md:22`). Voor builds is er nu één bewijsplek, het build ledger; voor de map `docs/evidence/` nog geen regel | `CLAUDE.md:21-22`: afvinken alleen met bewijs, en een feit dat niet in het ledger staat is geen bewijs | `docs/evidence/` telt 201 bestanden zonder voorschrift. Het ledger ligt buiten de repo, dus wie alleen de repo heeft kan het bewijs niet nalezen (`docs/guides/agent-build-and-bench.md:65`; `docs/guides/agent-build-and-bench.md:255`) | Het ledger voor builds; de taaknotities voor de rest |
| S9.14 | Labels zijn half gebonden | `backlog/config.yml:4`: sinds 2026-12-19 een lijst van 84 labels (commit `7ecf0e548`) | 215 verschillende labels op actieve taken, waarvan 133 niet in de lijst; ook `needs-field-data`, de wachtmarker uit de gids, ontbreekt erin (`docs/guides/backlog-cli.md:141-143`) | `docs/guides/backlog-cli.md` voor de wachtmarkers |
| S9.15 | De Live queue toonde bij nieuwere vragen geen onderwerp | Op HEAD niet meer toetsbaar: het bestand is privé | In de laatste publieke versie hadden 127 rijen vier in plaats van vijf kolommen (`git show 0c59f2db0^:docs/sat/open-questions.md`; `scripts/sat_open_questions.py:45-47`) | De tabel is het record |
| S9.16 | De gegenereerde ADR-index wijkt af van de frontmatter | Frontmatter: 273 Accepted, 52 Superseded, 2 Amended (`scripts/adr_governance.py:73-82`) | README-samenvatting: 276 Accepted, 49 Superseded plus 1 "Superseded by adr-124", 1 Amended (`docs/adr/README.md:1335-1341`) | De frontmatter (`CLAUDE.md:57`); zie hoofdstuk 10 |
| S9.17 | De rang-1-bron voor SAT is in een publieke checkout niet leesbaar, en de tests die haar bewaken slaan zich dan over | `.claude/rules/sat-ground-truth.md:24`: lees het register vóór elk SAT-besluit | Zonder submodule bestaat het bestand niet; scripts melden "skipped" met exit 0 en tests gebruiken `skipTest` (`scripts/sat_corrections_index.py:157-160`; `tests/test_open_questions_status.py:32-33`) | De regel; het register is privé op een maintainer-directive (`.claude/rules/sat-ground-truth.md:12`). Een groene testrun zegt zonder submodule niets over register en wachtrij |
| S9.18 | Deels opgelost (2026-12-17, TASK-3513). `sat-comparison.md` draagt nu een statusregel "Historical"; twee SAT-documenten noemen thermo-nova nog de grondwaarheid. Eén daarvan is de spec die de regel zelf op rang 2 zet | `.claude/rules/sat-ground-truth.md:13`; `.claude/rules/sat-ground-truth.md:15`: onze implementatie op rang 2, `thermo-nova-spec.md` historisch; `docs/sat/sat-comparison.md:3` | "Where the two differ, the thermo-nova code is leading" (`docs/sat/firmware-sat-spec.md:8`), met een codeversie van alpha.455 (`docs/sat/firmware-sat-spec.md:5`); kop "SAT specification (thermo-nova, ground truth)" (`docs/sat/thermo-nova-spec.md:1`) | De SAT-regel, ADR-292 en ADR-329 |
| S9.19 | Opgelost in de praktijk (december 2026, git). OpenWolf schreef bijhouden voor terwijl het in git stilstond; sinds 2026-11-29 raakten 32 commits de leerbestanden en 27 de buglog | "Bug Logging (MANDATORY)" (`.wolf/OPENWOLF.md:49-65`) | Een entry per fix is het niet: 27 buglogcommits tegen 144 commits met fix, fixes of fixed in de onderwerpregel (`git log --no-merges --format=%s 0243dfbfc..HEAD`) | Het protocol |
| S9.20 | Opgelost (samenvoeging van de onderzoeksbranch, na 2026-11-29). De uitleg van de nummersprong staat nu ook in de geschiedenis van `dev` | Geen bestand voor `TASK-2046` t/m `TASK-2900`; ADR-269 t/m ADR-289 ontbreken nog (`ls docs/adr/ADR-[0-9]*.md`) | Commit `157181663` noemt het gereserveerde blok; ook `task-2908:38` | Commit `157181663` |
| S9.21 | Opgelost (2026-12-03, `docs/process/backlog-id-repair-2026-12-03.md`). TASK-3042 beloofde een mapping onder een andere bestandsnaam; de tabel is nu afgeleid van de hernoemingen in commit `78571bc20` en de taaknotitie verwijst ernaar | `task-3042:47`: "see docs/process/task-id-renumbering-2026-11.md after the run" | `docs/process/backlog-id-repair-2026-12-03.md:5`; `docs/process/backlog-id-repair-2026-12-03.md:17-55` | De tabel. De optieletters in de taak lopen nog uiteen: voorstel A (`task-3042:45`), besluit "Robert B" (`task-3042:49`) |
| S9.22 | Opgelost (2026-12-07, ADR-329). ADR-292 noemt de develop-snapshot `ba515c8`; ADR-329 wijzigt dat onderdeel naar de laatste 5.x-release, zoals de regel al zei | ADR-292, `:150-153` | `.claude/rules/sat-ground-truth.md:15`; `docs/adr/README.md:1045` | ADR-329 en de SAT-regel |
| S9.23 | ADR-292 citeert een privé-entry letterlijk | `.claude/rules/sat-ground-truth.md:12`: publieke ADR's noemen entries op nummer "and never quote them" | ADR-292 citeert entry 449 woordelijk (ADR-292, `:102-104`) | De regel; herstel van een Accepted ADR kan alleen via een nieuwe ADR, een besluit voor Robert |
| S9.24 | Deels opgelost (december 2026). De skill `analyze-capture` vraagt nu een citaat van onze implementatie of een vastgelegd besluit, maar opent nog met de oude zin; `/backlog_discord` vergelijkt nog met thermo-nova | `.claude/rules/sat-ground-truth.md:13`: onze implementatie is rang 2 | "the firmware is never the source of truth for SAT behaviour" (`.claude/skills/analyze-capture/SKILL.md:62`), direct gevolgd door "needs a citation of our implementation or a recorded decision" (`.claude/skills/analyze-capture/SKILL.md:63-65`); "comparison with thermo-nova and the firmware" (`.claude/commands/backlog_discord.md:20`) | De SAT-regel |
| S9.25 | Het markercommentaar van het SAT-blok noemt het verkeerde bestand | "identical in CLAUDE.md and AGENTS.md" (`.claude/rules/sat-ground-truth.md:5`) | De test vergelijkt het regelbestand met `AGENTS.md` (`tests/test_sat_ground_truth_block.py:1-5`; `tests/test_sat_ground_truth_block.py:30-37`) | De test en de werkelijke bestanden |
| S9.26 | De gegenereerde index draagt het oude registerpad | `REGISTER` wijst naar `docs/sat/decisions/` (`scripts/sat_corrections_index.py:38`) | `render()` schrijft `"register": "docs/sat/sergeant-d-corrections.md"` in de index (`scripts/sat_corrections_index.py:151-154`) | Het werkelijke pad op regel 38 |
| S9.27 | Deels opgelost (TASK-3538). De pariteitstests vergelijken nog steeds niets, maar `run_tests.py` telt overgeslagen tests nu mee in de samenvatting | ADR-292, `:293-301`: ze lezen de verdwenen map `other-projects/SAT-releases-thermo-nova/` en slaan zich over; ADR-329 zegt dat die map niet terugkomt | `scripts/run_tests.py:32-36`; `scripts/run_tests.py:359-360` | Wat er met de tests gebeurt is een open besluit voor Robert |
| S9.28 | Een onderzoeksdocument verwijst naar de vervangen ADR | ADR-196 is Superseded door ADR-292 | "see the SAT ground-truth rules; ADR-196" (`docs/sat/research/2026-11-22-room-oscillation.md:3`) | ADR-292 |
| S9.29 | De verhuizing van het register bewerkte de tekst van Accepted ADR's | `.claude/adr-kit-guide.md:110`: van een Accepted ADR mogen alleen de Status-regel en een toegevoegde Status History-overgang veranderen | Commit `0c59f2db0` verving het registerpad in 28 ADR-bestanden, waarvan 23 Accepted, bijvoorbeeld in de Context van ADR-197 (`docs/adr/ADR-197-sat-pid-v3-controller-supersedes-adr-069.md:96`) | De ADR-regel; een padcorrectie zonder inhoudswijziging is een uitzondering die nergens is vastgelegd, een besluit voor Robert |
| S9.30 (nieuw) | De backlog-gids verbiedt wat de configuratie doet | `docs/guides/backlog-cli.md:263-265`: de gedeelde `config.yml` heeft `check_active_branches: true`; "Never change it in the shared config" | `backlog/config.yml:12`: `false`, sinds 2026-12-10 op Roberts verzoek (commit `c6e948bcc`, TASK-3381). Dezelfde gids noemt ook drie CLI-versies: 1.46.1 en 1.55.3 (`docs/guides/backlog-cli.md:5`) en 1.40.0 (`docs/guides/backlog-cli.md:273`) | `backlog/config.yml`; tegen dubbele ID's staan nu alleen de worktree-scan van de CLI en de twee hooks |
| S9.31 (nieuw) | Een les kan in het bestand belanden dat de hook niet leest | `.wolf/OPENWOLF.md:12`; `.claude/rules/openwolf.md:8`; `.wolf/cerebrum.md:138`: nieuwe Do-Not-Repeat-regels horen in `.wolf/do-not-repeat.md` | `.wolf/OPENWOLF.md:37` noemt alleen de sectie `## Do-Not-Repeat`, en `cerebrum.md` heeft die kop nog, met zeven regels van 2026-12-17 tot 2026-12-21 (`.wolf/cerebrum.md:132-143`); `pre-write.js` leest alleen `do-not-repeat.md` (`.wolf/hooks/pre-write.js:36-41`) | `.wolf/do-not-repeat.md` |
| S9.32 (nieuw) | De 24-uursregel is niet doorgetrokken naar de taakskill | `.claude/rules/sat-ground-truth.md:25-26`: wachten op zijn OK "or for the 24 hour rule above", met een verwijzing naar stap 4 van de skill | Stap 4 zegt "do **not** implement until he agrees" en kent geen termijn (`.claude/skills/implement-next-task/SKILL.md:174-182`); stap 1 slaat de taak over tot zijn antwoord is vastgelegd (`.claude/skills/implement-next-task/SKILL.md:118-119`) | De SAT-regel (directive 2026-12-17) |

De tellingen van register en wachtrij hangen sinds 2026-11-21 af van de bron: op HEAD is niets te tellen, de laatste publieke versie is commit `1c6920b51`, en latere standen blijken alleen uit de onderwerpregels van de pointer-bumps. Dit document gebruikt voor de wachtrij de ROW-regex van `scripts/sat_open_questions.py:29`.

> **Voor de plaat:** de kennisbank is zone 4 van plaat A, links: een witte archiefkast (rand `#d5dce2`) met acht laden van boven naar beneden, elk met zijn icoon uit de beeldbrief: boek met bladwijzer (regels), stempel op dossiermap (ADR's en ADR-kit), geneste rechthoeken (C4-kaart), gebonden logboek (SAT-register), rij genummerde kaartjes (open vragen), kanbanbord (Backlog), wolvenkop boven een kaartenbak (OpenWolf) en een knopennetwerk (codegraaf). De laden van het SAT-register en de open vragen krijgen een klein slot en een gestreepte rand, als teken dat ze in een privé-submodule liggen en de publieke kast alleen de entrynummers toont; op de Backlog-lade staat een klein label "unique id" bij het kanbanbord voor de twee ID-controles. Nieuw in deze versie: naast de kast staat een los grijs kasboek met gestreepte rand, "build ledger", omdat het bewijs per build buiten de repo ligt. Eén grijze lijn met twee punten verbindt de kast met de waakvlam in het midden. De zandloper op de graphify-lade (graaf van juli) blijft een wens; de externe referenties (OpenTherm-spec, Alex Wijns SAT 5.1.0) staan als ronde grijze badges in de onderband.

---

## 10. De ADR-kit

De ADR-kit is de open-source toolkit van de maintainer waarmee dit project architectuurbesluiten schrijft, toetst en bewaakt (`tools/adr-kit/.claude-plugin/plugin.json:2-11`). Agents schrijven een ADR als `Proposed`; `Accepted` wordt hij pas na expliciete goedkeuring door Robert (maintainer), en daarna verandert de inhoud niet meer (`.claude/adr-kit-guide.md:49-56`, `CLAUDE.md:59`). Tussen 2026-11-29 en 2026-12-21 groeide het corpus van 289 naar 337 ADR's. In die periode werden 49 ADR's Accepted: 42 nieuwe, waarvan ADR-331 later Superseded werd, en zeven die op 2026-11-29 nog Proposed waren (ADR-303 en 306 t/m 311), waarvan ADR-310 later Superseded werd (§10.3, §10.8). Geen enkele nieuwe ADR is binding (§10.7). Drie lagen bewaken het corpus. In de commit draait sinds 2026-12-11 de declaratieve pas van de kit weer standaard, zonder LLM (`.githooks/pre-commit:101-106`). De `commit-msg`-hook toetst de tijd in het onderwerp (`.githooks/commit-msg:105-121`). In CI draait repo-eigen code: `scripts/adr_governance.py` met zijn tests, en de `check_*`-poorten van `evaluate.py` (`.github/workflows/adr-governance.yml:53-60`, `.github/workflows/evaluate.yml:31-34`).

### 10.1 Wat het is en waar het staat

De kit bestaat in dit project op vier plekken, elk met een eigen versie. Alleen de geïnstalleerde plugin voert werk uit; de rest is naslag of spiegel.

| Plek | Versie | Rol | Bron |
|---|---|---|---|
| Plugin `adr-kit@rvdbreemen-adr-kit` | Niet vastgelegd in de repo. Een notitie van 2026-11-06 noemt 0.61.0 op de machine van de maintainer; op 2026-11-28 en 2026-12-11 is 0.61.1 gebruikt | Ingeschakeld per project; levert skills, subagent, de `adr`-CLI, `adr-index`, `adr-suggest`, de hooktemplate en de `adr-judge` die de pre-commit-hook draait, alles uit de plugin-cache | `.claude/settings.json:121-123`, `.wolf/do-not-repeat.md:13`, `backlog/tasks/task-3164 - ADR-supersession-metadata-gap-ADR-305-replaces-ADR-252-and-ADR-296-in-full-but-the-frontmatter-does-not-say-so.md:36`, `backlog/tasks/task-3398 - ADR-judge-find-why-it-takes-minutes-per-commit-then-make-it-fast-enough-to-switch-on-by-default.md:46`, `.githooks/pre-commit:123-131`, `.claude/adr-kit-guide.md:186` |
| Projectgids `.claude/adr-kit-guide.md` | 0.30.5, ongewijzigd | Platte Markdown-kopie van de pluginhandleiding, leesbaar voor hooks, CI en agents buiten Claude Code | `.claude/adr-kit-guide.md:1-3` |
| Repokopie `bin/adr-*` | 8 scripts, `adr-judge` "v0.12.0+"; op 2026-12-11 is alleen de regex voor Enforcement-blokken in `adr-judge` hersteld (TASK-3398) | Lokale kopieën van de CLI-scripts; `bin/adr`, `adr-index`, `adr-suggest` en `adr-guardian` zitten er niet bij. De pre-commit-hook gebruikt deze kopie niet | `bin/adr-judge:1-35`, `.wolf/do-not-repeat.md:13`, commit `3e31bb8fd`, `task-3398:46` |
| Gevendorde spiegel `tools/adr-kit/` | 0.11.0 van 2026-04-25, ongewijzigd (46 getrackte bestanden) | Oude kopie van de kit-repo: skills, agent, instructions, `bin/adr-lint`, schemas, tests. Het opruimplan van 2026-11-20 noemt hem "a stale vendored copy" en plant verwijdering als commit C5; op HEAD is dat niet uitgevoerd | `tools/adr-kit/.claude-plugin/plugin.json:4`, `tools/adr-kit/CHANGELOG.md:7`, `docs/plans/2026-11-20-repo-cleanup-plan.md:120`, `docs/plans/2026-11-20-repo-cleanup-plan.md:128` |

De licentie is MIT en de bron is `https://github.com/rvdbreemen/adr-kit` (`tools/adr-kit/.claude-plugin/plugin.json:9-11`). Sinds 2026-11-20 zegt de ADR-README uitdrukkelijk dat de Copilot-skill in `.github/skills/adr/` voor Copilot-gebruikers blijft bestaan en dat voor Claude Code de plugin leidend is (`docs/adr/README.md:1279`).

### 10.2 Onderdelen

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3

  subgraph PLUGIN["adr-kit plugin, plugin cache"]
    CTX["/adr-kit:context"]:::agent
    SK["/adr-kit:adr skill"]:::agent
    GEN["adr-generator subagent"]:::agent
    CLI["adr CLI<br/>new, answer, accept, supersede"]:::gate
    IDX["adr-index"]:::store
    GUARD["guardian<br/>SessionStart nudge"]:::ext
  end

  subgraph REPO["Repository"]
    CORPUS["docs/adr/ADR-NNN-*.md<br/>337 files"]:::store
    CFG["docs/adr/.adr-kit.json"]:::store
    README["docs/adr/README.md<br/>ADR-INDEX.md and .json"]:::store
    GUIDE[".claude/adr-kit-guide.md"]:::store
    BIN["bin/adr-lint, adr-judge,<br/>adr-context and five more"]:::gate
    GOV["scripts/adr_governance.py"]:::gate
  end

  DEV["Developer agent or<br/>otgw-architect session"]:::agent
  ROBERT["Robert, maintainer"]:::human
  COP["Copilot ADR instructions,<br/>.github/skills/adr, profile adr-generator"]:::ext

  DEV --> CTX
  CTX -->|"ranked Accepted ADRs"| DEV
  DEV --> SK
  SK --> GEN
  GEN -->|"writes Proposed ADR"| CORPUS
  CFG -->|"lint policy"| CLI
  ROBERT -->|"explicit approval"| CLI
  CLI -->|"status Accepted or Superseded"| CORPUS
  CLI -->|"supersede regenerates"| README
  IDX --> README
  CORPUS --> GOV
  README --> GOV
  CORPUS --> BIN
  GUIDE -.->|"reference"| DEV
  COP -.->|"second generator, same corpus"| CORPUS
```

| Onderdeel | Soort | Wat het doet | Bron |
|---|---|---|---|
| `/adr-kit:context <topic>` | skill | Geeft de relevante Accepted ADR's voor een onderwerp; verplicht vóór werk aan architectuur, NFR's, API of dependencies, en in de cyclus sinds 2026-07-09 (TASK-708) | `CLAUDE.md:57`, `backlog/archive/tasks/task-708*.md` |
| `bin/adr-context` | script | Zoeker achter de skill, met vijf gewogen signalen: exact trefwoord 0,40, domeintag 0,25, gerelateerde besluiten 0,15, status 0,10, recentheid 0,10 | `bin/adr-context:1-14`, `bin/adr-context:228-249` |
| `/adr-kit:adr` | skill | Schrijft één ADR, delegeert aan `adr-generator` en draait de vier poorten; het model mag hem zelf aanroepen | `.claude/adr-kit-guide.md:29` |
| `adr-generator` | subagent | Schrijft één volledig ADR-bestand; schrijft geen code en bewerkt geen andere bestanden. Model `sonnet` in de gevendorde kopie; het model van de geïnstalleerde versie is niet gevonden in de repo | `tools/adr-kit/agents/adr-generator.md:1-12` |
| `/adr-kit:judge`, `/adr-kit:guardian` | commando | Diff beoordelen tegen ADR's; gezondheidssweep. Het model mag ze zelf aanroepen | `.claude/adr-kit-guide.md:30`, `.claude/adr-kit-guide.md:36` |
| `/adr-kit:init`, `lint`, `migrate`, `setup`, `upgrade`, `install-hooks` | commando | Bootstrap, poorten linten, legacy-ADR's herschrijven, CLAUDE.md-blok, migratie, hooks. Alleen door de gebruiker aan te roepen | `.claude/adr-kit-guide.md:28-35` |
| `adr new`, `answer`, `accept --confirm`, `supersede` | CLI (plugin) | Aanmaken, open vragen beantwoorden, accepteren met strikte lint, vervangen. `adr supersede OLD --by NEW` zet status, `superseded_by` en `supersedes` in de frontmatter en regenereert `README.md`, `ADR-INDEX.md` en `ADR-INDEX.json` (praktijk beschreven sinds 2026-11-28). Geen instructiebestand beschrijft deze CLI; hij staat alleen in taaknotities en Status Histories | `task-3164:36`, `backlog/tasks/task-1805 - OT-Direct-gateway-mode-rewrites-MsgID-0-bits-1-2-4-5-and-6-like-the-PIC-HW-SM-BW-CE-H2-new-ADR-superseding-ADR-208.md:38`, `:44` |
| `bin/adr-lint` | script | De vier poorten als CLI; standaard Completeness en Consistency, Evidence en Clarity via `--gates` | `bin/adr-lint:1-27`, `.claude/adr-kit-guide.md:47` |
| `bin/adr-judge` | script | Toetst een diff tegen de Enforcement-blokken van Accepted ADR's; exit 0 schoon, 1 schending, 2 configuratiefout. De versie uit de plugin draait sinds 2026-12-11 bij elke commit | `bin/adr-judge:1-35`, `.githooks/pre-commit:101-149` |
| `bin/adr-quality`, `adr-status`, `adr-retire`, `adr-audit`, `adr-generate-scripts` | script | Score per poort, dashboard, kandidaten voor herbeoordeling, scan op beslisvormige artefacten, validatiescripts uit Enforcement-blokken | `bin/adr-quality:1-13`, `bin/adr-status:1-10`, `bin/adr-retire:1-13`, `bin/adr-audit:1-23`, `bin/adr-generate-scripts:1-15` |
| `instructions/adr.coding.md`, `adr.review.md` | instructies | Regels voor coderen (wanneer een ADR, supersede of amend) en de benoemde reviewchecks | `.claude/adr-kit-guide.md:187-188`, `tools/adr-kit/instructions/adr.coding.md:36-43` |
| Guardian | hook plus commando | Meldt bij SessionStart dat een gezondheidsronde aan de beurt is: cheap dagelijks en gratis, llm tweewekelijks na kostenbevestiging. Blokkeert nooit | `.claude/adr-kit-guide.md:138-153` |
| Sessies `otgw-architect` en `otgw-docs` | sessienaam | Schrijven de meeste ADR's en leggen de overgangen vast ("recorded by Agent: Claude (otgw-architect)"); `otgw-docs` voerde `adr supersede` uit voor ADR-252 en ADR-296. `/check_otgw_issues` noemt `otgw-architect` sinds 2026-12-16 als de sessie die taken aanmaakt. Een agentdefinitie voor deze namen is niet gevonden in de repo | `docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:62-77`, `task-3164:36`, `.claude/commands/check_otgw_issues.md:11` |

Copilot gebruikt de kit langs een eigen route: `.github/instructions/adr.coding-agent.instructions.md` en `adr.code-review.instructions.md`, de skill `.github/skills/adr` en het profiel `adr-generator` in `.github/agents/`, een tweede generator naast die van de kit (`.github/instructions/adr.coding-agent.instructions.md:1-47`, `.github/skills/adr/SKILL.md:1-11`). Of die tweede generator dezelfde vier poorten toepast, is niet gevonden in de repo.

De getrackte kopie van de guardian-state registreert voor geen van beide rondes een run: `cheap_tier` en `llm_tier` hebben `last_run` null, en de laatste nudge is van 2026-07-20 (`docs/adr/.adr-kit-state.json:2-14`).

### 10.3 De levenscyclus van een ADR

```mermaid
stateDiagram-v2
  [*] --> Draft: architectural change, new dependency, contract change
  Draft --> Proposed: adr new or adr-generator writes file, number reserved by coordinator
  state "Four gates" as Gates {
    [*] --> Completeness
    Completeness --> Evidence
    Evidence --> Clarity
    Clarity --> Consistency
    Consistency --> [*]
  }
  Proposed --> Gates: adr-lint, strict lint in adr accept
  Gates --> Proposed: gate fails, author repairs
  Gates --> AwaitingApproval: all four pass
  AwaitingApproval --> Accepted: explicit yes from maintainer by DM or in an interactive batch, adr accept --confirm
  AwaitingApproval --> Rejected: maintainer says no
  Accepted --> Superseded: new ADR accepted, adr supersede OLD --by NEW
  Accepted --> Amended: new ADR narrows or extends one aspect
  Accepted --> Accepted: content immutable, only Status line and Status History change
  Rejected --> [*]
  Superseded --> [*]
```

| Stap | Wat er gebeurt | Wie | Bron |
|---|---|---|---|
| 1. Aanleiding | Architectuurwijziging, nieuwe of vervangen dependency, wijziging van API-contract of build-tooling. Niet voor refactors, bugfixes of kleine features binnen bestaande patronen | ontwikkelagent | `CLAUDE.md:59` |
| 2. Nummer | De coördinator reserveert het volgende ADR-nummer | coördinator | `task-1805:38` |
| 3. Proposed | `/adr-kit:adr`, `adr-generator` of `adr new` schrijft `docs/adr/ADR-NNN-kebab-titel.md` met status Proposed en een Status History (`changed_via: adr-kit`) | subagent of ADR-sessie | `.claude/adr-kit-guide.md:49-56`, `docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:59-67` |
| 4. Vier poorten | Completeness, Evidence, Clarity, Consistency. De eerste en de laatste zijn deterministisch, de middelste twee heuristisch | `adr-lint`, `adr accept` | `.claude/adr-kit-guide.md:38-47` |
| 5. Goedkeuring | Robert accepteert elke ADR afzonderlijk. De acceptatievraag gaat standaard per Discord-DM; vraagt Robert in de coördinatorsessie zelf om interactieve vragen, dan geldt dat alleen voor die batch en stempelt de coördinator elk antwoord met `date` (regel van 2026-11-26) | Robert | `CLAUDE.md:18-19` |
| 6. Accepted | `adr accept --confirm` draait een strengere lint dan de maplint: niet-uitgeschreven acroniemen en onbekende Enforcement-sleutels blokkeren. De Status History krijgt een regel met Roberts letterlijke antwoord en het kanaal | beherende sessie | `.wolf/do-not-repeat.md:14`, `ADR-300:68-72` |
| 7. Immutabel | Alleen de Status-regel en een aangevulde Status History mogen nog veranderen | iedereen | `.claude/adr-kit-guide.md:102-110` |
| 8. Supersede of amend | Supersede als het oude besluit vervalt; amend als het blijft staan en één aspect smaller of breder wordt. De frontmatter noemt alleen volledige vervangingen; een gedeeltelijke staat alleen in de proza (conventie uit TASK-3164, 2026-11-28; een notitie daarover in de README is nog niet geschreven) | nieuwe ADR, `adr supersede` | `tools/adr-kit/instructions/adr.coding.md:36-43`, `task-3164:40`, `task-3164:46` |

De vier poorten in één oogopslag (`.claude/adr-kit-guide.md:42-47`):

| Poort | Toetst | Aard |
|---|---|---|
| Completeness | Alle verplichte secties aanwezig en gevuld; bestandsnaam en kopnummer kloppen | deterministisch |
| Evidence | Context of References noemt minstens één concreet artefact | heuristisch |
| Clarity | Decision noemt één concrete keuze, gebiedende wijs, geen slagen om de arm | heuristisch |
| Consistency | Bestandsnaam, kopnummer en kruisverwijzingen kloppen; geen dubbele nummers | deterministisch |

De regel "Never self-approve" staat letterlijk in de gids (`.claude/adr-kit-guide.md:55`) en de ontwikkelcyclus herhaalt hem: een Proposed ADR via adr-kit, "never self-accepted" (`.claude/skills/implement-next-task/SKILL.md:159-160`).

**Het kanaal van de acceptatie in de praktijk.** Van de 49 ADR's die tussen 2026-11-29 en 2026-12-21 Accepted werden, noemt de Accepted-regel in de Status History dit kanaal:

| Kanaal | Aantal | Voorbeeld | Bron |
|---|---|---|---|
| Antwoord op een Discord-DM | 8 (ADR-315, 318, 320, 321, 325, 326, 333, 338) | ADR-315: Roberts DM-antwoord "Accepteer ADR 315" | `docs/adr/ADR-315-one-psram-ring-is-the-only-remote-telemetry-outage-buffer-the-uploader-and-the-local-download-read-it-amends-adr-268-and-adr-302.md:70-74` |
| Interactief, meestal via de coördinator doorgegeven | 41 | ADR-363, 2026-12-21: letterlijk antwoord met tijd, "relayed by the coordinator" | `docs/adr/ADR-363-an-otgw32-tries-wired-ethernet-first-at-every-boot-with-a-5-s-wire-loss-fallback-to-wifi-amends-adr-335-and-adr-127.md:53-57` |
| waarvan in een sessie van `otgw-architect` | 6 (ADR-303, 306, 309, 310, 312, 317) | ADR-303: "interactive question in the otgw-architect session" | `docs/adr/ADR-303-ble-child-device-entities-in-home-assistant-expire-when-their-values-stop-after-1260-s-partly-supersedes-adr-102-for-ble-sensors-only.md:44-48` |
| waarvan via de BlueFlame-sessie | 5 (ADR-323, 331, 334, 336, 337) | ADR-336: "via the BlueFlame session, relayed by the coordinator" | `docs/adr/ADR-336-the-location-becomes-a-general-setting-asked-in-onboarding-and-required-for-remote-telemetry-with-unchanged-telemetry-wire-names-amends-adr-318-and-adr-299.md:55-59` |

Vergeleken met 2026-11-15 t/m 2026-11-29 is de verhouding gekanteld: toen kwamen 19 van de 40 acceptaties per DM, 19 interactief en noemden 2 geen kanaal. DM is op papier de standaard en interactief de uitzondering per batch (`CLAUDE.md:19`; zie S10.13).

**Een tweede lezer vóór de acceptatie** is in december gebruik geworden. Onder meer ADR-335, 343, 345, 346, 350, 352, 353, 358, 359 en 360 noemen in hun Status History een verse Opus-lezer die de tekst tegen de code las, met de blokkerende punten die daarna zijn hersteld (bijvoorbeeld `docs/adr/ADR-359-sat-floors-the-no-return-start-up-window-before-the-flame-like-the-other-pre-flame-paths-amends-adr-332-and-entry-263.md:54-58`, `docs/adr/ADR-353-remote-telemetry-upload-retries-with-backoff-up-to-half-of-the-buffer-time-per-unit-random-jitter-a-spread-after-recovery-and-a-rate-limited-catch-up-amends-adr-317.md:61-65`). Als regel staat dit niet in `CLAUDE.md` of de kitgids; de risicoklasse A in stap 6 van `/implement-next-task` vraagt een tweede lezer voor de diff, niet voor de ADR (`.claude/skills/implement-next-task/SKILL.md:217`).

Twee kanttekeningen bij de datum. Het frontmatterveld `date` is geen ontstaansdatum: bij een overgang via de adr-kit-lifecycle wordt het meestal herschreven naar de datum van die overgang (ADR-165 kreeg 2026-11-26), maar niet altijd (ADR-196 werd op 2026-11-21 Superseded en houdt 2026-10-24) (`docs/adr/ADR-165-optimal-request-parallelism-esp32s3-webui-rest.md:4-5`, `docs/adr/ADR-196-sat-behaviour-ground-truth-sergeant-d-s-recorded-decisions-then-pinned-thermo-nova-then-specs-then-firmware.md:4`). En een tijd in het commitonderwerp wordt sinds 2026-11-26 door een hook getoetst (§10.6).

### 10.4 Projectconfiguratie: `docs/adr/.adr-kit.json`

Sinds 2026-11-29 is één sleutel toegevoegd: `judge.llm_enabled: false` (2026-12-11, commit `3e31bb8fd`).

| Instelling | Waarde | Waarom | Bron |
|---|---|---|---|
| `template.profile` | `canonical` (sinds 2026-09-06) | Het standaardprofiel `madr` maakte ADR's die de eigen Completeness-poort niet haalden; gemeten op ADR-177 | `docs/adr/.adr-kit.json:6-9` |
| `template.required_sections` | Context, Decision, Alternatives Considered, Consequences, Related Decisions, References | De canonieke zeven zonder Status-kop, omdat het project Status als vette inline-regel schrijft (overschreven 2026-08-25) | `docs/adr/.adr-kit.json:4`, `docs/adr/.adr-kit.json:8-17` |
| `strict_from` | `ADR-082` | ADR 1 t/m 81 hebben een oudere structuur en worden adviserend gelint | `docs/adr/.adr-kit.json:2`, `docs/adr/.adr-kit.json:20` |
| `severity` | Completeness, Evidence en Clarity `advisory_before_strict_from`; Consistency `always_strict` | Dubbele nummers en afwijkende bestandsnamen zijn op elke leeftijd fouten | `docs/adr/.adr-kit.json:2`, `docs/adr/.adr-kit.json:30-35` |
| `judge.llm_enabled` | `false` (sinds 2026-12-11) | De hook toetst alleen declaratief; een lokaal bestand `docs/adr/.adr-kit.local.json` kan dit per machine omzetten | `docs/adr/.adr-kit.json:25-28`, `.githooks/pre-commit:101-105` |
| `judge.pre_commit_timeout_ms` | 45000 | Budget voor de niet-blokkerende prestatiewaarschuwing; de motivering gaat nog uit van een LLM-pas van ongeveer 30 s, die nu uit staat | `docs/adr/.adr-kit.json:24-28` |

Het bestand bevat geen `guardian`-blok (`docs/adr/.adr-kit.json:1-36`).

Nieuwere ADR's volgen een rijker sjabloon dan de zes verplichte secties: 221 ADR's hebben een `## Status History`, 159 een `## Decision Contract` en 154 een `## Open Questions` (telling op de koppen in `docs/adr/ADR-*.md`, peildatum 2026-12-21; voorbeeld `ADR-300:59-78`). Een strikte lint over de hele map slaagde op 2026-11-28 niet: `adr-lint --strict-from ADR-305 docs/adr` gaf exit 1 door 39 oudere ADR's, terwijl 128 ADR's strikt slaagden (`task-3164:38`). Een latere meting is niet gevonden.

### 10.5 Enforcement-blokken en `adr-judge`

Een ADR kan eindigen met een sectie `## Enforcement`: een JSON-blok dat `bin/adr-judge` leest (`.claude/adr-kit-guide.md:58-60`).

| Sleutel | Betekenis | Bron |
|---|---|---|
| `forbid_pattern` | Regex mag niet matchen op een toegevoegde diffregel | `.claude/adr-kit-guide.md:77` |
| `forbid_import` | Zelfde engine; de naam legt de bedoeling vast | `.claude/adr-kit-guide.md:78` |
| `require_pattern` | Regex moet minstens één keer matchen in de inhoud na de diff van een bestand onder `path_glob` | `.claude/adr-kit-guide.md:79` |
| `llm_judge: true` | Claude Sonnet toetst de diff tegen de Decision-tekst; één batchaanroep voor alle zulke ADR's | `.claude/adr-kit-guide.md:80`, `bin/adr-judge:731-750` |
| geen blok | De judge slaat de ADR stil over | `.claude/adr-kit-guide.md:81` |

Van de 337 ADR's hebben er 62 een Enforcement-sectie, evenveel als op 2026-11-29: geen van de 48 nieuwe ADR's heeft er een. Daarvan hebben 43 een JSON-blok: 27 met minstens één niet-lege declaratieve regel, 17 met `llm_judge: true`, 7 met beide. De andere 19 hebben alleen proza, zoals "Guideline-level under ADR-080" (`docs/adr/ADR-115-per-board-constants-in-boards-h.md:158`); ADR-163 gebruikt een afwijkend schema met `rules`. De judge leest alleen Accepted ADR's; daarvan hebben er 22 een declaratieve regel en 12 `llm_judge: true`, 6 met beide. Omdat de LLM-pas uit staat, worden 6 Accepted ADR's met alleen `llm_judge: true` door niets automatisch beoordeeld (meting: `^## Enforcement` per ADR en het eerste `json`-blok in die sectie geparsed, peildatum 2026-12-21). Een voorbeeld is ADR-177, dat string-API's op de ruwe PIC-bytes verbiedt (`docs/adr/ADR-177-keep-the-pic-byte-stream-verbatim-from-the-serial-task-to-every-consumer.md:218-236`).

**Staat `adr-judge` aan in pre-commit? Ja, sinds 2026-12-11, zonder LLM.** Van 2026-05-31 tot die dag stond de stap standaard uit. TASK-3398 zocht uit waarom de judge minuten duurde: een geneste regex in de repokopie `bin/adr-judge`. Na herstel duurden drie echte diffs 1,4 tot 5,3 s in plaats van meer dan 60 s; de pluginversie, die de hook gebruikt, had het probleem niet (0,7 tot 2,2 s) (`task-3398:36-38`). Robert koos daarna "Ja, aan zonder LLM (Recommended)" (`.githooks/pre-commit:101-105`, `task-3398:44`). De stap werkt nu zo:

- Hij draait bij elke commit, tenzij `ADR_KIT_HOOK_DISABLE=1` is gezet; voor lane-werk is die omweg verboden (`.githooks/pre-commit:105-106`).
- Hij kiest de hoogste `adr-judge` uit de plugin-cache, niet `bin/adr-judge` van de repo (`.githooks/pre-commit:123-132`). Ontbreekt Python 3 of de plugin, dan meldt hij dat en laat hij de commit door (`.githooks/pre-commit:120-136`).
- Hij geeft geen `--llm` mee, en een schending blokkeert de commit mét de melding (`.githooks/pre-commit:141-145`). Voor 2026-12-11 brak `set -e` de hook af zonder de schending te tonen (`task-3398:40`).
- Hij voegt ongeveer 3,6 s per commit toe, gemeten op één diff (`task-3398:38`).

Dit komt overeen met het ontwerp van de kit: declaratief altijd aan, LLM op verzoek sinds v0.17.0 (`.claude/adr-kit-guide.md:85-90`, `.claude/adr-kit-guide.md:94-96`). De adviserende `adr-suggest`-stap staat sinds 2026-05-31 nog steeds uit (`.githooks/pre-commit:158-161`). Eén grens is bekend: de `require_pattern` van ADR-217 heeft een `path_glob` die de judge bij een losse diff niet toetst, dus die ADR hangt alleen aan zijn test (`task-3398:42`).

### 10.6 Het handhavingspad

```mermaid
flowchart TD
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  DESIGN["Design: /adr-kit:context"]:::agent
  CODE["Implementation diff"]:::agent
  REVIEW["Reviewers by risk class<br/>A, B or C"]:::agent
  COMMIT["git commit"]:::store

  subgraph HOOK["pre-commit hook"]
    BUMP["0 to 1c. Gitlink guard, bump check,<br/>unique task id, Done gate warn only"]:::gate
    JUDGE["2. adr-judge declarative pass<br/>on by default since 2026-12-11, no LLM"]:::gate
    SUGG["3. adr-suggest advisory<br/>off by default"]:::ext
  end

  MSG["commit-msg pass 1b<br/>no future time in docs adr subject"]:::gate
  PUSH["Push to dev or PR"]:::store
  PREP["pre-push hook<br/>no ADR check among its 5"]:::ext

  subgraph CI["GitHub Actions"]
    GOVCI["adr-governance.yml<br/>lint --strict, index-check, unit tests<br/>only on ADR paths"]:::gate
    EVAL["evaluate.yml<br/>evaluate.py --quick"]:::gate
  end

  BIND["Binding ADR check_* gates<br/>ADR-088, 091, 097, 146<br/>plus ADR-265 pacer check"]:::gate
  REFS["check_adr_references_resolve<br/>every ADR-NNN must exist"]:::gate
  LISTS["CLAUDE.md and AGENTS.md ADR block<br/>identical, points at frontmatter"]:::gate
  INFO["check_adr_gates<br/>INFO only"]:::ext
  LOCAL["Binding host tests and RTC check<br/>ADR-201, 217, 239, 242<br/>local run_tests.py and build only"]:::ext
  BLOCK["Blocked: fix or supersede"]:::stop
  OK["Change lands on dev"]:::ship

  DESIGN --> CODE --> REVIEW --> COMMIT
  COMMIT --> BUMP
  BUMP --> JUDGE
  JUDGE -->|"violation"| BLOCK
  JUDGE -.-> SUGG
  JUDGE --> MSG
  MSG -->|"future time"| BLOCK
  MSG --> PREP --> PUSH
  CODE -.->|"developer runs locally"| LOCAL
  PUSH --> GOVCI
  PUSH --> EVAL
  GOVCI --> LISTS
  EVAL --> BIND
  EVAL --> REFS
  EVAL --> INFO
  BIND -->|"FAIL"| BLOCK
  REFS -->|"FAIL"| BLOCK
  LISTS -->|"FAIL"| BLOCK
  BIND -->|"PASS"| OK
  REFS -->|"PASS"| OK
  LISTS -->|"PASS"| OK
```

Gestippelde knopen blokkeren voor ADR's niets: `adr-suggest` staat uit, `check_adr_gates` meldt alleen, geen van de vijf controles in de pre-push-hook gaat over ADR's (`.githooks/pre-push:2-19`), en de binding host-tests en de RTC-check draaien alleen in de lokale testrun en de lokale build. De vaste lagen zijn:

| Laag | Wat het toetst | Blokkeert | Bron |
|---|---|---|---|
| `.githooks/pre-commit` sectie 2 (aan sinds 2026-12-11, TASK-3398) | De declaratieve regels van de Accepted ADR's op de gestagede diff, waaronder die van de binding ADR's 101 en 177 | ja, lokaal; te omzeilen met `ADR_KIT_HOOK_DISABLE=1` (verboden voor lanes) of `--no-verify`; slaat over als de plugin ontbreekt | `.githooks/pre-commit:94-149`, `task-3398:42` |
| `.githooks/commit-msg` Pass 1b (sinds 2026-11-26, TASK-3098) | Een onderwerp dat met `docs(adr)` of `docs(skill)` begint en `Robert` of `Accepted` noemt, mag geen tijd `YYYY-MM-DD HH:MM` of `YYYY-MM-DD ~HH:MM` dragen die later is dan de author date. Een geplande slotnotatie zonder datum en een tijd in het verleden passeren. Test: `tests/test_commit_subject_time.py`, 8 tests | ja, lokaal; te omzeilen met `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/commit-msg:105-121`, `scripts/check_commit_subject_time.py:1-11`, `scripts/check_commit_subject_time.py:19-49`, `.githooks/README.md:58`, commit `aaf69458c` |
| `scripts/adr_governance.py lint` | `superseded_by` bestaat, status past bij `superseded_by`, wederkerigheid, en een binding Accepted ADR die een `check_*`-naam noemt, heeft die poort in `evaluate.py` of `tests/` | ja, met `--strict` in CI | `scripts/adr_governance.py:1-19`, `scripts/adr_governance.py:145-166` |
| `scripts/adr_governance.py index-check` | Elke ADR staat precies één keer als link in `docs/adr/README.md` | ja | `scripts/adr_governance.py:134-141`, `scripts/adr_governance.py:170-179` |
| `tests/test_adr_governance.py` | 17 tests; onder meer dat het ADR-blok in `CLAUDE.md` naar `binding: true` en naar het script wijst, zelf geen ADR-nummers meer opsomt en woordelijk gelijk is aan `AGENTS.md` (aangepast 2026-12-11) | ja | `tests/test_adr_governance.py:151-176` |
| `.github/workflows/adr-governance.yml` | Draait de drie bovenstaande bij PR's en, sinds TASK-1626, bij push naar `dev`; alleen bij wijzigingen in `docs/adr/**`, het script, de test of de workflow. Van de 599 Python-testbestanden is dit de enige die een workflow bij naam draait | ja | `.github/workflows/adr-governance.yml:11-60` |
| `.github/workflows/evaluate.yml` | `evaluate.py --quick` bij PR's en elke push naar `dev`, met de `check_*`-poorten van de binding ADR's 088, 091, 097 en 146 | ja, bij FAIL | `.github/workflows/evaluate.yml:3-34`, `evaluate.py:4055-4081` |
| `evaluate.py check_adr_references_resolve` | Elke `ADR-NNN`-verwijzing in `docs/adr/*.md` en in de firmwarebron wijst naar een bestaand ADR-bestand; een regel met `future`, `proposed` of `TBD` geldt als vooruitverwijzing. Op 2026-11-21 was dit een echte blokkade: ADR-268 noemde ADR-263 en ADR-290, die alleen op een lane bestonden, en beide bestanden zijn daarom naar `dev` gehaald | ja, FAIL | `evaluate.py:2427-2436`, `evaluate.py:2483-2495`, `evaluate.py:4082`, commit `97a243b7a` |
| Lokale host-tests en RTC-check | `tests/test_board_detect_persist_gate.py` (ADR-201), `tests/test_bridge25238_sat_filter.py` (ADR-217), `tests/test_otd_loop_task_commands.py` (ADR-242) via `python scripts/run_tests.py`; `scripts/check_rtc_layout.py` (ADR-239) via `build.py`. Geen workflow draait ze; `build.yml` bouwt met `pio run` | alleen lokaal | `CLAUDE.md:27`, het veld `gate:` van de vier ADR's, `build.py:2869-2876`, `.github/workflows/build.yml:76-77` |
| `evaluate.py check_adr_gates` | ADR-080-audit: elke Accepted ADR noemt een poortmarker of draagt een classificatielabel | nee, alleen INFO | `evaluate.py:358-370`, `evaluate.py:3953-3992` |

`evaluate.py` telt nu 47 checkfuncties (was 43). Van de vier nieuwe horen er twee bij een ADR: `check_mqtt_pace_single_owner` bij stap 5 van ADR-265 en `check_sat_reference_snapshot` bij ADR-329. Beide ADR's noemen zich guideline-level, maar beide checks kunnen FAIL geven en draaien in `--quick` (`evaluate.py:2091-2106`, `evaluate.py:2108-2120`, `evaluate.py:4074-4077`; zie S10.14).

### 10.7 Binding en structurele ADR's

ADR-080 is de meta-regel: een nieuwe ADR op patroonniveau noemt zijn poort in het frontmatterveld `gate:`, of draagt het label guideline-level (`CLAUDE.md:57`). ADR-080 zelf is Accepted sinds 2026-04-19, met `binding: false` en `gate: null` (`docs/adr/ADR-080-binding-adr-rules-must-have-a-ci-gate.md:1-17`). De frontmatter is ook de enige lijst: sinds 2026-12-11 somt `CLAUDE.md` de binding en de structurele ADR's niet meer op, maar geeft het de zoekopdracht `grep -l '^binding: true' docs/adr/ADR-*.md` (`CLAUDE.md:57`, commit `94b5584a8`). `tests/test_adr_governance.py` faalt als er weer nummers in dat blok staan (`tests/test_adr_governance.py:173`).

De bindende set is ongewijzigd: geen van de 48 nieuwe ADR's draagt `binding: true`. De meeste nieuwe ADR's kiezen uitdrukkelijk voor guideline-level met een eigen host-test, bijvoorbeeld ADR-316 (`tests/test_partition_mirrors.py`) en ADR-323 (`tests/test_sat_pwm_pause_3255.py`). Niet elke nieuwe ADR doet dat: 21 van de 48 bevatten het woord guideline-level niet, en alle 48 hebben `gate: null`. Volgens de eigen audit in `evaluate.py` missen van de nieuwe Accepted ADR's er drie zowel poort als label: ADR-355, 358 en 363 (`docs/adr/ADR-316-grow-the-4mb-app-slot-to-2368k-and-shrink-littlefs-to-640k-layout-safeboot3-one-usb-migration-before-the-2-0-0-stable-amends-adr-298-and-adr-191.md:42`, `docs/adr/ADR-323-sat-keeps-pwm-paused-through-a-full-heating-off-and-resumes-it-after-its-off-time-like-5-1-0-amends-adr-305.md:45`, `evaluate.py:3953-3992`; zie S10.18).

| Binding ADR | Onderwerp | Poort volgens `gate:` | Bron |
|---|---|---|---|
| ADR-088 | MQTT status-burst en cooldown | drie `check_*` in `evaluate.py` | `docs/adr/ADR-088-mqtt-status-burst-windowing-and-cooldown.md:6-7` |
| ADR-091 | Drift van design-systeemklassen | `check_design_system_drift`, geeft FAIL | `docs/adr/ADR-091-design-system-class-drift-gated-by-evaluate-py.md:6-7`, `evaluate.py:2270-2274` |
| ADR-097 | MQTT-publicatie per bron | `check_ps_summary_master_topic_gate` | `docs/adr/ADR-097-mqtt-publish-gating-by-source-and-slave-echo.md:6-7` |
| ADR-101 | Platte MQTT-topics per waarde | `bin/adr-judge`; sinds 2026-12-11 in pre-commit | `docs/adr/ADR-101-flat-per-value-mqtt-topics-over-aggregated-json-payloads.md:6-7` |
| ADR-146 | Geen ArduinoJson | `check_no_arduinojson` | `docs/adr/ADR-146-revert-adr141-streaming-jsonemit-rest-esp32s3.md:32-33` |
| ADR-177 | PIC-bytestroom ongewijzigd | declaratieve regels van adr-judge; sinds 2026-12-11 in pre-commit | `docs/adr/ADR-177-keep-the-pic-byte-stream-verbatim-from-the-serial-task-to-every-consumer.md:6-7` |
| ADR-201 | Borddetectie bewaart alleen een positief PIC-oordeel | `tests/test_board_detect_persist_gate.py` | `docs/adr/ADR-201-combo-board-detection-persists-only-a-positive-pic-verdict-and-re-probes-every-boot-supersedes-adr-164.md:6-7` |
| ADR-217 | Poort 25238 filtert bij SAT aan | `tests/test_bridge25238_sat_filter.py` | `docs/adr/ADR-217-while-sat-is-enabled-the-classic-port-25238-bridge-filters-inbound-lines-and-drops-cv-control-commands-and-binary-data.md:6-7` |
| ADR-239 | Eerste 32 bytes RTC-geheugen voor safeboot | `scripts/check_rtc_layout.py` via `build.py`, en `tests/test_rtc_layout_check.py` | `docs/adr/ADR-239-the-main-firmware-keeps-its-rtc-noinit-records-out-of-the-first-32-bytes-of-rtc-slow-memory-which-the-safeboot-updater-owns.md:6-7` |
| ADR-242 | Eén schrijver voor OT-Direct-state | `tests/test_otd_loop_task_commands.py` | `docs/adr/ADR-242-ot-direct-state-has-one-writer-commands-from-other-tasks-run-on-the-loop-task-through-an-ordered-text-ring.md:6-7` |

Twaalf ADR's dragen `binding: true`; tien zijn Accepted en staan in de tabel. ADR-122 en ADR-124 zijn binding maar Superseded; de zoekopdracht uit `CLAUDE.md` geeft ze dus ook terug, en de lezer moet zelf op `Accepted` filteren (`CLAUDE.md:57`). De aparte lijst van structurele ADR's (044, 051, 056, 077, 078, 079, 080, 081, 090, 167, 180), die bij de PR beoordeeld worden, stond tot 2026-12-11 in `CLAUDE.md` en is zonder vervanger geschrapt (commit `94b5584a8`); de ADR's zelf gelden nog.

**Aantallen op de peildatum 2026-12-21** (status uit de eerste regel `status:` van de frontmatter, zoals `scripts/adr_governance.py:73-76` hem eerst leest; maanden geteld op het frontmatterveld `date:`):

| Meetpunt | 2026-11-29 | 2026-12-21 |
|---|---|---|
| Genummerde ADR's | 289 (ADR-001 t/m ADR-311; 227 en 269 t/m 289 ontbreken) | 337 (ADR-001 t/m ADR-364; ook 314, 339, 348, 349 en 351 ontbreken) |
| Accepted | 228 | 273 |
| Superseded | 48 | 52 |
| Proposed | 8 (ADR-267, 303, 306, 307, 308, 309, 310, 311) | 5 (ADR-267, 313, 354, 356, 364) |
| Rejected | 3 (ADR-142, 144, 304) | 5 (ADR-142, 144, 304, 340, 342) |
| Amended | 2 (ADR-011, 140) | 2 (ADR-011, 140) |
| `binding: true` | 12, waarvan 10 Accepted | 12, waarvan 10 Accepted; 0 nieuw |
| Met Enforcement-sectie | 62 (43 JSON: 27 declaratief, 17 `llm_judge: true`, 7 beide; 19 proza) | 62, dezelfde verdeling; 0 nieuw |
| ADR's met `date:` in november en december 2026 | 88 en 0 | 79 en 57 |
| Checkfuncties in `evaluate.py` | 43 | 47 |

De gegenereerde index in de README telt anders: 276 Accepted, 49 Superseded, 1 Amended en 1 "Superseded by adr-124" (`docs/adr/README.md:1333-1342`; zie S10.7).

De gaten in de nummering zijn voor het grootste deel reserveringen. ADR-269 t/m ADR-289 zijn overgeslagen toen de coördinator voor het research-werk het blok ADR-290 t/m ADR-299 reserveerde (mergecommit `157181663`, 2026-11-19). ADR-314 is een voorstel dat alleen op een lane stond (`backlog/tasks/task-3200 - After-a-ws-client-connects-the-largest-free-block-stays-about-15.3-kB-under-EMC_MIN_FREE_MEMORY-16384-espMqttClient-Packet.cpp-315-every-MQTT-publish-subscribe-and-ping-is-refused-until-the-blocks-merge-data-loss-to-HA.md:91`). ADR-348 stond kort op `dev` en is op 2026-12-16 hernummerd naar ADR-352, omdat 348 t/m 351 gereserveerd bleven voor geparkeerde ADR's (commit `f23db83e5`); daarvan is alleen ADR-350 geland. Waar ADR-339 gebleven is, is niet gevonden in de repo.

### 10.8 Nieuwe ADR's sinds 2026-11-29

Er kwamen 48 ADR-bestanden bij, van ADR-312 tot en met ADR-364. Daarvan zijn er nu 41 Accepted, 4 Proposed (ADR-313, 354, 356, 364), 2 Rejected (ADR-340, 342) en 1 Superseded (ADR-331). Van de 48 noemen er 39 in de titel een oudere ADR die ze aanvullen ("amends"); alleen ADR-352 vervangt iets in zijn geheel. Sinds `0243dfbfc` raakten 230 commits `docs/adr`; 196 hadden een `docs(adr)`-onderwerp, waarvan 107 met `[no-task]` (meting: `git log 0243dfbfc..HEAD -- docs/adr`).

Status en datum staan per ADR in de frontmatter, regels 4 en 5 van `docs/adr/ADR-NNN-*.md`; de titel staat op regel 3.

| Thema | ADR's | Wat er besloten is | Status |
|---|---|---|---|
| SAT-regelgedrag | ADR-319, 320, 322, 323, 324, 331, 332, 333, 334, 338, 340, 343, 344, 347, 350, 352, 359 | Zelfafstelling van de stooklijn weegt vier dagdelen, stap hoogstens 0,2 (319, 320). PWM pauzeert bij volledig verwarmen uit en gaat daarna verder, ook na een teruggave en bij een ketelstoring (323, 338, 347). SAT geeft de regeling terug aan de thermostaat als de aanvoertemperatuur ongeldig is of ouder dan 60 s (333). De vorstbeveiliging werkt ook tijdens die teruggave als er geen thermostaat op de bus zit (334), maar niet tijdens een ketelstoring, die de teruggave beëindigt (344). Minimale startwaarde vóór de vlam, standaard 22 (332, 359). Warmtepomp: minimaal 600 s branden vóór een bandstop of koude afschakeling (343, 350). Het comfortmodel en het stooklijnadvies over 7 dagen vervallen (324, 352) | 15 Accepted; 331 Superseded; 340 Rejected |
| SAT-referentie | ADR-329 | De referentie is Alex Wijns laatste 5.x-release; de vastgepinde thermo-nova-kopie en `docs/sat/thermo-nova-spec.md` zijn alleen nog historisch | Accepted |
| Remote telemetry | ADR-312, 313, 315, 317, 326, 328, 337, 342, 353 | Het restrisico van opschonen met patronen is voor de beta's aanvaard, met een whitelist als vervolg (312, 326). Eén ring in PSRAM is de enige buffer bij een storing (315). Een gepauzeerde gateway wacht hoogstens 15 minuten; de maintainer kan één gateway stoppen; bij stilte van de server loopt de wachttijd op tot de helft van de buffertijd (317, 353). Afgeleide dashboardgegevens vallen onder 30 dagen bewaren en 7 dagen verwijderen (328). Het apparaatrecord draagt de locatie op 0,1 graad (337). Geheugen voor mbedTLS eerst uit PSRAM (313) | 7 Accepted; 313 Proposed; 342 Rejected |
| Locatie | ADR-318, 327, 336, 345, 346 | De browser mag twee genoemde diensten bevragen om de locatie te vinden, de gateway niet (318); browserlocatie alleen op een beveiligde pagina (327). De locatie is een algemene instelling en voorwaarde voor telemetrie (336), opgeslagen met 4 decimalen (345); een opt-out blokkeert elke schrijfroute (346) | 5 Accepted |
| Distributie vanaf internet | ADR-321, 341, 361, 362 | De browser haalt upgrades op van GitHub Pages en controleert SHA-256 (321); herstel van alleen de webbestanden (341); lettertypen van de OTGW-site met systeemletters als terugval (361); taalpakketten die niet op LittleFS passen van GitHub Pages, pas na keuze door de gebruiker (362). Zie §11.4 | 4 Accepted |
| Platform en netwerk | ADR-316, 325, 330, 335, 363, 364 | De appslot van de 4MB-tabel groeit naar 2368K en LittleFS krimpt naar 640K, met één USB-migratie (316). `rest_max_inflight` meldt wat het geheugen nu toelaat (325). De WiFi-bewaking telt bij geheugennood ook voortgang van de app (330). Een OTGW32 probeert bij elke start eerst de kabel, met terugval naar WiFi na 5 s (335, 363); herstel van een kabel die er is maar niets doorlaat (364) | 5 Accepted; 364 Proposed |
| OpenTherm-engine en OT-Direct | ADR-354, 355, 356, 357, 358, 360 | Zendframes komen uit de RMT-hardware van de ESP32-S3, na een spike (355). DIYLESS-shields op een LOLIN S3 Mini zijn een kiesbaar bordprofiel (357). Een ontdekkingsmodus vraagt wat de thermostaat nooit vraagt (358). Betekenis van `TT=` en `TC=` in mastermodus (360). Een eigen taak voor de engine (354) en teruggave via het bypassrelais bij een stilval (356) liggen nog voor | 4 Accepted; 354 en 356 Proposed |

Van de ADR's die op 2026-11-29 al bestonden, veranderden er negen van status:

| ADR | Van | Naar | Datum |
|---|---|---|---|
| ADR-303, 306, 309 | Proposed | Accepted | 2026-12-03 |
| ADR-308, 311 | Proposed | Accepted | 2026-12-04 |
| ADR-307 | Proposed | Accepted | 2026-12-06 |
| ADR-310 | Proposed | Accepted, daarna Superseded door ADR-352 | 2026-12-03 en 2026-12-18 |
| ADR-249, 254 | Accepted | Superseded door ADR-305 | 2026-12-11 |

ADR-267 is de enige die sinds november Proposed bleef.

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  A305["ADR-305 Accepted<br/>SAT mode switching"]:::ship
  A249["ADR-249 Superseded"]:::stop
  A254["ADR-254 Superseded"]:::stop
  A352["ADR-352 Accepted<br/>no 7-day curve advice"]:::ship
  A310["ADR-310 Superseded"]:::stop
  A331["ADR-331 Superseded"]:::stop
  A340["ADR-340 Rejected"]:::stop
  A292["ADR-292 Accepted<br/>SAT ground truth"]:::ship
  A329["ADR-329 Accepted<br/>reference is latest 5.x"]:::ship
  A300["ADR-300 Accepted<br/>REST admission, up to 4"]:::ship
  A325["ADR-325 Accepted<br/>reports what memory admits"]:::ship
  A262["ADR-262 Accepted<br/>new version notice"]:::ship
  A321["ADR-321 Accepted<br/>one-click upgrade from Pages"]:::ship
  A341["ADR-341 Accepted<br/>repair web files"]:::ship
  A335["ADR-335 Accepted<br/>Ethernet before portal"]:::ship
  A363["ADR-363 Accepted<br/>Ethernet first at every boot"]:::ship
  A364["ADR-364 Proposed<br/>recover a dead wire"]:::gate

  A305 -->|"supersedes"| A249
  A305 -->|"supersedes"| A254
  A352 -->|"supersedes"| A310
  A352 -->|"supersedes"| A331
  A340 -.->|"would have amended"| A310
  A329 -.->|"amends"| A292
  A325 -.->|"amends"| A300
  A321 -.->|"amends"| A262
  A341 -.->|"amends"| A321
  A363 -.->|"amends"| A335
  A364 -.->|"would amend"| A363
```

Het diagram toont de vier vervangingen van deze periode en een keuze uit de aanvullingen.

Drie gevallen laten zien hoe het proces in de praktijk werkt:

- **Een besluit dat binnen drie weken terugkwam.** Robert accepteerde ADR-310 op 2026-12-03 en ADR-331 op 2026-12-10, wees de uitwerking ADR-340 op 2026-12-16 af en accepteerde op 2026-12-18 ADR-352, dat het hele advies verwijdert. De drie oude besluiten blijven leesbaar in het corpus (`docs/adr/ADR-340-the-5-1-0-curve-advice-as-built-about-630-b-of-ram-a-v2-file-of-closed-days-written-on-change-a-reset-that-keeps-the-coefficient-settle-and-log-and-mqtt-rules-amends-adr-310-and-adr-331.md:63-66`, `docs/adr/ADR-352-sat-ships-no-7-day-curve-advice-the-advice-of-adr-310-and-the-reset-command-of-adr-331-are-removed-supersedes-adr-310-and-adr-331.md:60-63`).
- **Een afwijzing omdat de code al anders was.** ADR-342 werd op 2026-12-18 Rejected, omdat het dashboard intussen weer deed wat ADR-328 vraagt (`docs/adr/ADR-342-delete-day-and-delete-all-leave-dash-aggregates-to-its-2-day-expiry-instead-of-emptying-it-in-the-delete-transaction-amends-adr-328-point-1.md:51-54`).
- **Immutabiliteit met een aanvulling.** ADR-292 noemde nog de `develop`-tak van Alex Wijns SAT. Eerst stond de verversing alleen als notitie "Reference refreshed" in de README-hub (`docs/adr/README.md:1043`); sinds 2026-12-07 legt ADR-329 haar vast (`docs/adr/ADR-329-the-sat-reference-is-the-latest-alexwijn-sat-5-x-release-the-pinned-thermo-nova-7beaaf5-copy-and-thermo-nova-spec-md-are-historical-only-amends-adr-292.md:30-36`).

### 10.9 De kit in de ontwikkelcyclus

```mermaid
sequenceDiagram
  participant Dev as Developer agent
  participant Kit as adr-kit plugin
  participant Coord as Coordinator
  participant Rob as Robert, maintainer
  participant Rev as Reviewers by risk class

  Dev->>Kit: /adr-kit:context topic, step 2
  Kit-->>Dev: Accepted ADRs to honour
  Note over Dev: Plan and advisor self-review, step 3
  opt Architectural change, new dependency or contract change
    Dev->>Coord: request next ADR number
    Coord-->>Dev: reserved number
    Dev->>Kit: /adr-kit:adr, adr-generator or adr new
    Kit-->>Dev: Proposed ADR, four gates applied
    Coord->>Rob: acceptance question, Discord DM by default
    Rob-->>Coord: explicit yes, or interactive answer in a batch he asked for
    Coord->>Kit: adr accept --confirm, answer recorded in Status History
    opt New ADR replaces an old one
      Coord->>Kit: adr supersede OLD --by NEW
      Kit-->>Coord: frontmatter, README and index regenerated
    end
    Note over Coord: commit-msg hook rejects a future time in the docs adr subject
  end
  Note over Dev: every commit, adr-judge declarative pass in pre-commit
  Dev->>Rev: uncommitted diff, step 6
  Rev-->>Dev: findings, class A adds a second reader
```

| Moment | Gebruik van de kit | Bron |
|---|---|---|
| Ontwerp (stap 2) | `/adr-kit:context <topic>`; het plan respecteert de teruggegeven Accepted ADR's. Voor SAT leest de agent daarnaast het register; ADR-292 bestaat mede zodat `/adr-kit:context` de SAT-rangorde vindt | `.claude/skills/implement-next-task/SKILL.md:140-142`, `CLAUDE.md:57`, `ADR-292:181-182` |
| Zelfreview (stap 3) | Een architectuurwijziging, nieuwe dependency of wijziging van API- of MQTT-contract krijgt een Proposed ADR; sinds 2026-10-20 hoort die bij de taak zelf | `.claude/skills/implement-next-task/SKILL.md:159-160`, `.wolf/cerebrum.md:149` |
| Coderen | De regels van `instructions/adr.coding.md` uit de plugin; `CLAUDE.md` noemt dat bestand sinds 2026-12-11 niet meer, de kitgids wel | `.claude/adr-kit-guide.md:187` |
| Review (stap 6) | Reviewers per risicoklasse; geen van de drie klassen noemt nog uitdrukkelijk de binding ADR's. De benoemde reviewchecks staan alleen nog in de kitgids | `.claude/skills/implement-next-task/SKILL.md:214-221`, `.claude/adr-kit-guide.md:114` |
| Acceptatie en vervanging | `adr accept --confirm` en `adr supersede` uit de plugin; de laatste regenereert README en index. De handmatige themalink in de README blijft nodig voor de index-check | `task-3164:36`, `docs/adr/README.md:1326-1329`, `scripts/adr_governance.py:134-141` |
| Commit | De declaratieve regels van Accepted ADR's mogen niet geschonden zijn, en het onderwerp van een `docs(adr)`-commit mag geen tijd noemen die nog niet geweest is | `.githooks/pre-commit:101-149`, `.githooks/commit-msg:105-121` |

### 10.10 Spanningen

Van de zeventien spanningen van 2026-11-29 zijn er vijf opgelost: S10.1, S10.2, S10.3, S10.6 en S10.9, alle op 2026-12-11. S10.18 en S10.19 zijn nieuw. Volgens `CLAUDE.md` is `CLAUDE.md` leidend waar instructiebestanden elkaar tegenspreken (`CLAUDE.md:15`); waar de regel en de code uiteenlopen, staat in de laatste kolom wat feitelijk geldt.

| # | Spanning | Kant A | Kant B | Leidend |
|---|---|---|---|---|
| S10.1 | Aantal reviewchecks | `CLAUDE.md` vroeg "the six named ADR checks"; die zin is geschrapt (commit `94b5584a8`) | `.claude/adr-kit-guide.md:114` en `.claude/adr-kit-guide.md:188` noemen er zeven. De gevendorde v0.11.0 heeft er zes (`tools/adr-kit/instructions/adr.review.md:3-78`) | **Opgelost (2026-12-11, commit `94b5584a8`)**: alleen de gids noemt nog een aantal |
| S10.2 | Poort van ADR-101 en ADR-177 | De frontmatter noemt `bin/adr-judge` en "adr-judge declarative rules" als poort (`docs/adr/ADR-101-flat-per-value-mqtt-topics-over-aggregated-json-payloads.md:7`, `docs/adr/ADR-177-keep-the-pic-byte-stream-verbatim-from-the-serial-task-to-every-consumer.md:7`) | De hook stond tot 2026-12-11 uit; nu draait hij standaard (`.githooks/pre-commit:101-106`). Geen workflow draait adr-judge, en zonder plugin slaat de hook over (`.githooks/pre-commit:134-136`) | **Opgelost (2026-12-11, TASK-3398)**: beide hebben een lokale poort. Dat hij niet in CI draait, valt onder S10.10 |
| S10.3 | Kit-ontwerp tegenover de projecthook | `.claude/adr-kit-guide.md:89-90`: declaratieve pas "always-on", LLM-pas "opt-in as of v0.17.0" | De hook draait nu declaratief en geeft geen `--llm` meer mee (`.githooks/pre-commit:143`), met `judge.llm_enabled: false` (`docs/adr/.adr-kit.json:26`). Alleen de docstring van de repokopie zegt nog "opt-out via ADR_KIT_NO_LLM=1" (`bin/adr-judge:12`) | **Opgelost (2026-12-11, TASK-3398)**: hook en ontwerp zijn gelijk |
| S10.4 | CI-bereik van de blokcontrole | `CLAUDE.md:57`: de test faalt als het ADR-blok in `CLAUDE.md` en `AGENTS.md` verschilt | `.github/workflows/adr-governance.yml:20-33`: de workflow start niet bij een wijziging in alleen `CLAUDE.md` of `AGENTS.md`; dan bewaakt alleen een lokale testrun het blok | De workflowcode; de padenlijst aanvullen is een besluit voor Robert |
| S10.5 | Meerdere versies naast elkaar, en een CLI zonder instructie | `tools/adr-kit/.claude-plugin/plugin.json:4`: 0.11.0; `.claude/adr-kit-guide.md:1`: 0.30.5; `/adr-kit:context` is verplicht (`CLAUDE.md:57`) maar staat niet in de commandotabel van de gids (`.claude/adr-kit-guide.md:24-36`) | `.wolf/do-not-repeat.md:13`: 0.61.0; `task-3164:36` en `task-3398:46`: 0.61.1. De `adr`-CLI die alle statusovergangen doet, staat in geen enkel instructiebestand, alleen in taaknotities (`task-1805:38`, `task-3164:36`) | `CLAUDE.md` (commando gebruiken); de spiegel en de gids lopen achter |
| S10.6 | ADR-formaat | `CLAUDE.md` gaf "Status / Context / Decision / Consequences / Related"; die regel is geschrapt (commit `94b5584a8`) | `docs/adr/.adr-kit.json:8-17` eist zes secties | **Opgelost (2026-12-11, commit `94b5584a8`)**: alleen `.adr-kit.json` bepaalt het formaat |
| S10.7 | Status volgens index en frontmatter | `docs/adr/README.md:1333-1342`: 276 Accepted, 49 Superseded, 1 Amended, 1 "Superseded by adr-124" | Frontmatter: 273, 52 en 2 (`scripts/adr_governance.py:72-82`). Het zijn dezelfde vier ADR's als op 2026-11-29: ADR-124 en ADR-141 staan in de index als Accepted (frontmatter Superseded), ADR-140 als Accepted (frontmatter Amended), ADR-122 met een afwijkende status. Waarom de generator afwijkt, is niet gevonden in de repo: `adr-index` staat niet in `bin/` (`.wolf/do-not-repeat.md:13`) | De frontmatter (`CLAUDE.md:57`; `adr_governance.py` leest hem eerst) |
| S10.8 | Guardian-state | `.claude/adr-kit-guide.md:180`: "gitignored, per-machine" | `docs/adr/.adr-kit-state.json:1-33` wordt getrackt (`git ls-files`) en bevat nudges uit juli 2026 | De gids als bedoeling; trackingstatus herzien |
| S10.9 | Ernst van de ADR-091-poort | `CLAUDE.md` zei "WARN for one release"; die lijst is geschrapt (commit `94b5584a8`) | `evaluate.py:2273-2274`: "actionable drift is now FAIL" | **Opgelost (2026-12-11, commit `94b5584a8`)**: alleen de code spreekt nog, en die geeft FAIL |
| S10.10 | Binding betekent niet: in CI | `CLAUDE.md:57`: een ADR op patroonniveau "names its CI gate in the frontmatter `gate:` field" | Geen workflow draait `tests/test_*.py` buiten `test_adr_governance.py`, `scripts/check_rtc_layout.py` of adr-judge (`.github/workflows/adr-governance.yml:60`, `.github/workflows/build.yml:76-77`, `.github/workflows/evaluate.yml:31-34`). ADR-201, 217, 239 en 242 hangen af van de lokale testrun en build, ADR-101 en 177 van de lokale hook | `CLAUDE.md` als regel; CI dekt vier van de tien binding ADR's: 088, 091, 097 en 146 |
| S10.11 | Immutabiliteit tegenover een padvervanging | `CLAUDE.md:59`: "to reverse one write a superseding ADR"; `.claude/adr-kit-guide.md:110`: alleen de Status-regel en een aangevulde Status History mogen veranderen | Commit `0c59f2db0` (registerverhuizing, 2026-11-21) verving het registerpad in de tekst van 28 ADR-bestanden, waarvan 23 toen Accepted, ook in Context- en Decision-alinea's. Het is een mechanische padcorrectie, maar de regel kent zo'n uitzondering niet. Na 2026-11-29 veranderde buiten Status en frontmatter alleen de tekst van ADR-009 (een verouderde link) en ADR-053 (één lege regel) | De gids; of padcorrecties zijn toegestaan, is een besluit voor Robert |
| S10.12 | ADR-292 citeert een privé-registerentry | `.claude/rules/sat-ground-truth.md:12`: publieke ADR's verwijzen naar entries op nummer "and never quote them" (2026-11-21) | `ADR-292:102-104` citeert een entry letterlijk; de ADR werd geaccepteerd in commit `621b7d061`, na de verhuizing in commit `0c59f2db0` | De regel; een Accepted ADR is immutabel, dus herstel kan alleen via een nieuwe ADR |
| S10.13 | Kanaal van de acceptatie | `CLAUDE.md:44`: open vragen gaan per DM, "never as an interactive CLI question"; `CLAUDE.md:19` staat interactieve antwoorden alleen toe als Robert er in de coördinatorsessie zelf om vraagt, per batch | 41 van de 49 acceptaties sinds 2026-11-29 waren interactief, waarvan 6 in de sessie van `otgw-architect` en 5 via BlueFlame (§10.3); ADR-328 en ADR-360 noemen `AskUserQuestion` (`docs/adr/ADR-328-derived-dashboard-collections-and-copies-of-the-pocketbase-data-fall-under-the-30-day-retention-and-the-7-day-deletion-enforced-in-pocketbase-amends-adr-302.md`, `docs/adr/ADR-360-in-ot-direct-master-mode-a-tt-or-tc-override-is-answer-state-while-a-thermostat-is-served-and-a-write-to-the-boiler-when-none-is-amends-adr-223.md`). Of Robert daar telkens zelf om vroeg, staat meestal niet in de Status History | `CLAUDE.md:19`; de uitzondering is in de praktijk de regel geworden, besluit voor Robert |
| S10.14 | "Guideline-level" met een blokkerende check | `evaluate.py:2741-2742` bij ADR-180: guideline-level "so it never fails the build"; `CLAUDE.md:57`: guideline-level is het alternatief voor een CI-poort | `evaluate.py:2071-2086`: `check_mqtt_pacer_wiring` noemt ADR-265 guideline-level en geeft FAIL, in `--quick` (`evaluate.py:4074`). Sinds december geldt hetzelfde voor `check_mqtt_pace_single_owner` (ADR-265) en `check_sat_reference_snapshot` (ADR-329) (`evaluate.py:2091-2120`, `evaluate.py:4075-4077`) | De code: de checks blokkeren; het label is niet eenduidig |
| S10.15 | Datum in frontmatter en index | Frontmatter ADR-196: `date` 2026-10-24 (`docs/adr/ADR-196-sat-behaviour-ground-truth-sergeant-d-s-recorded-decisions-then-pinned-thermo-nova-then-specs-then-firmware.md:4`) | Index: 2026-11-21 (`docs/adr/README.md:1543`). Bij 35 ADR's toont de index een andere datum dan de frontmatter; hoe de generator de datum kiest, is niet gevonden in de repo | Niet vastgelegd; `adr_governance.py` leest de frontmatter |
| S10.16 | Verouderde tekst rond Accepted ADR's | ADR-292 is Accepted (`ADR-292:51`), ADR-300 verving ADR-165, en de firmware volgt hem nu: `REST_MAX_INFLIGHT` is 4 en het apparaat meldt `rest_max_inflight` (`src/OTGW-firmware/restAPI.ino:47`, `src/OTGW-firmware/restAPI.ino:4124`). Dat deel is opgelost (TASK-3104, TASK-3230) | De kop van ADR-292 zegt nog "(proposed successor to ADR-196)" en de Status-tekst "written on acceptance, not now" (`ADR-292:47`, `ADR-292:53-57`); `.claude/skills/implement-next-task/SKILL.md:155` noemt nog "the 2-concurrent-API rule"; `.claude/rules/firmware-coding.md:111` eindigt nog met "Until the ADR-300 firmware and UI change lands"; de docstring van `tests/test_thermo_nova_pin.py:7-8` noemt nog ADR-196 als SAT-grondwaarheidsregel | De Status-regel, `CLAUDE.md:24` en de code |
| S10.17 | Beschrijving van de hooks en de governance-tooling | `.githooks/README.md:15`: pre-commit heeft "Two passes", met de adr-kit-gate via `bin/adr-judge` als eerste, en noemt er dan drie; `.githooks/pre-commit:3` zegt "Two independent checks"; `scripts/adr_governance.py:4-5` noemt zichzelf "pending the adr-kit CLI (TASK-422/424)"; `docs/adr/README.md:1279` plaatst `.adr-kit.json` "in the repo root" | De hook heeft zes secties in de volgorde gitlink, bump, taak-ID, Done-poort, adr-judge, adr-suggest, en gebruikt de `adr-judge` van de plugin (`.githooks/pre-commit:15-193`); de `adr`-CLI is in gebruik (`task-3164:36`); het bestand staat in `docs/adr/.adr-kit.json` | De hookcode en de werkelijke locatie |
| S10.18 (nieuw) | Poort of label ontbreekt, en alleen een INFO meldt dat | `CLAUDE.md:57`: een ADR op patroonniveau noemt zijn poort of draagt het label guideline-level; "`python scripts/adr_governance.py lint` checks it" | De lint toetst alleen binding ADR's met een `check_*`-naam (`scripts/adr_governance.py:159-163`). De audit die alle Accepted ADR's bekijkt, telt er 94 van 296 zonder poort of label, waaronder de nieuwe ADR-355, 358 en 363, maar geeft INFO (`evaluate.py:3953-3992`). Hij mist ook ADR-101, omdat hij `bin/adr-judge` niet als poort herkent (gemeten met `adr_has_gate_or_label` op HEAD; de functie telt meer ADR's als Accepted dan de frontmatter) | De code: niets dwingt het label af |
| S10.19 (nieuw) | ADR-review in de cyclus | `CLAUDE.md:59`: "Accepted ADRs are binding" | De reviewstap noemt sinds de overgang naar risicoklassen geen binding ADR's meer; "rules and regressions" is alleen in klasse B één van de lenzen om uit te kiezen (`.claude/skills/implement-next-task/SKILL.md:214-221`), terwijl `CLAUDE.md` de verwijzing naar `adr.review.md` ook verloor. Wat rest is `/adr-kit:context` in stap 2 en de declaratieve hook | `CLAUDE.md`; de toets op ADR's zonder poort hangt nu aan het ontwerp, niet aan de review |

> **Voor de plaat:** de ADR-kit is de tweede kaart in de linkerkolom "KNOWLEDGE & RULES" van plaat A, met een stempel als icoon: alleen de maintainer accepteert een ADR. Op de overzichtsplaat staan de vier poorten en het handhavingspad, met `adr-judge` als "on by default since 12-11, no LLM". De kleuren en lijnsoorten staan in `docs/process/agentic-setup-image-brief.md`.

---

## 11. Externe bronnen en integraties

De agentlaag praat met de buitenwereld via zeven soorten verbindingen: communicatiekanalen, kennisbronnen, distributie, toolchains en registries, AI-diensten, apparaten op het LAN en een telemetriedienst. Bijna al die verbindingen beginnen op één Windows-werkplek: daar draait de Discord-MCP, daar staan het bot-token en de webhook-URL, daar is `gh` ingelogd en daar staat de bewijsmap `OTGW-field-data` (`docs/guides/discord-mcp-server.md:12-19`, `.claude/skills/implement-next-task/SKILL.md:56`, `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md:15`). Sinds 2026-11-29 zijn er drie verschuivingen. GitHub Pages is een distributiekanaal geworden: de browser van de gebruiker haalt er upgrades en taalpakketten op, en elke publieke beta werkt het bij (§11.4). Remote telemetry is van plan naar werkelijkheid gegaan: sinds beta.522 (2026-12-03) kunnen gebruikers hun gateway laten meesturen, en die gegevens zijn een bewijsbron voor agents (§11.7). En de bewaking van Discord heeft er een alleen-lezen REST-lezer bij gekregen (§11.2). Hoofdstuk 6 beschrijft hoe BlueFlame Bot de kanalen bewaakt; dit hoofdstuk is het register van alle koppelingen, met adres, toegang, richting, sleutelnaam, doel, gebruiker en bron.

### 11.1 Integratiekaart

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  WS["Agent sessions<br/>Windows workstation"]:::agent

  subgraph CH["Channels"]
    MCP["Discord MCP<br/>localhost:8085<br/>BlueFlame Bot"]:::bot
    DW["discord-watch.py<br/>REST, read only"]:::bot
    GHI["GitHub issues and PRs<br/>gh CLI"]:::ext
    TW["Tweakers topic<br/>RSS, read only"]:::ext
  end

  subgraph KN["Knowledge sources"]
    REG["SAT decision register<br/>private repo, submodule"]:::store
    ALEX["Alex Wijn SAT 5.1.0<br/>reference snapshot"]:::ext
    SPEC["OpenTherm spec v4.2 in repo docs<br/>AFS v1.1f in other-projects"]:::store
    MX["Equipment matrix, PIC docs<br/>otgw.tclcode.com"]:::ext
    CDN["Discord CDN<br/>tester attachments"]:::ext
  end

  subgraph DI["Distribution"]
    WH["Webhook<br/>BlueFlame Build Bot"]:::ship
    REL["GitHub Releases<br/>draft first"]:::ship
    PAG["GitHub Pages, gh-pages<br/>manifest, images, language packs"]:::ship
  end

  subgraph TC["Toolchains and registries"]
    PIO["pioarduino, PlatformIO registry<br/>python.org, Miniconda, PyPI"]:::ext
    NPM["npm backlog.md<br/>adr-kit plugin"]:::ext
  end

  subgraph AI["AI services in GitHub"]
    CCA["Claude Code Action"]:::agent
    COP["Copilot coding agent"]:::agent
  end

  subgraph LAN["Bench LAN"]
    NAS["Bench NAS<br/>bench jobs, broker, Chromium"]:::store
    BU["Bench units<br/>Classic with PIC, OTGW32 units"]:::store
    HA["Home Assistant rig<br/>Docker"]:::store
  end

  FD["OTGW-field-data<br/>evidence folder outside repo"]:::store
  subgraph FIELD["Homes of users"]
    UB["User's browser"]:::human
    TU["Gateways<br/>telemetry only with consent and PSRAM"]:::store
  end
  PB["Remote telemetry service<br/>PocketBase behind Cloudflare Tunnel"]:::store

  WS <-->|"read and post"| MCP
  DW -.->|"one line per human message"| WS
  WS <-->|"sweep, comment, notify"| GHI
  TW -.->|"curl"| WS
  MCP -->|"decisions recorded"| REG
  REG -.->|"entry numbers only"| WS
  ALEX -.->|"compare, cite file:line"| WS
  SPEC -.-> WS
  MX -.->|"consult"| WS
  CDN -.->|"download"| WS
  WS ==>|"flash zip, charts"| WH
  WS ==>|"beta_publish.py, gh"| REL
  WS ==>|"beta_publish.py, betas only"| PAG
  PAG -.->|"channels.json, SHA-256 checked"| UB
  UB -->|"POST /update"| TU
  PIO -->|"download"| WS
  NPM --> WS
  GHI -->|"workflow event"| CCA
  GHI -->|"issue with label copilot"| COP
  WS -->|"ssh, start jobs"| NAS
  NAS <-->|"telnet, REST, MQTT, CDP"| BU
  WS <-->|"OTA flash, USB"| BU
  WS <--> HA
  NAS ==>|"run tar with SHA256SUMS"| FD
  TU ==>|"consent only, TLS"| PB
  PB -.->|"dl-remote-telemetry"| FD
```

Leeswijzer: gestippeld is alleen lezen, dubbele pijlpunt is lezen en schrijven, dik is product of bewijs naar buiten. De sessies zelf staan in hoofdstuk 5; de gezichten van BlueFlame Bot in hoofdstuk 6.

### 11.2 Communicatiekanalen

Zes Discord-kanalen plus de DM met de maintainer lopen via één lokaal MCP-endpoint; bestanden gaan via een aparte webhook omdat de MCP-tool geen bestanden kan bijvoegen (`docs/guides/discord-mcp-server.md:19`, `.claude/skills/analyze-capture/SKILL.md:104`, `docs/guides/discord-mcp-server.md:38-47`). GitHub en Tweakers zijn de twee andere inkomende kanalen. Na elke release lopen er twee vaste uitgaande stromen: een melding aan elke aanvrager en een SAT-overzicht aan Sergeant D (sinds 2026-11-27). Kanaal- en gebruikers-id's laat dit document weg; ze staan in de servergids (`docs/guides/discord-mcp-server.md:36-49`).

| Systeem | Adres of host | Toegang | Richting | Auth (alleen naam) | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| Discord-MCP | `http://localhost:8085/mcp` | MCP over HTTP, tools `mcp__discord-mcp__*` (`read_messages`, `send_message`, `get_server_info`, `read_private_messages`, `send_private_message`); geen login-tool, JDA logt in bij de processtart | beide | `DISCORD_TOKEN`, `DISCORD_GUILD_ID` (Windows-gebruikersomgeving) | Lezen en posten als BlueFlame Bot | `/backlog_discord`, `/check_otgw_issues`, `/implement-next-task`, `/beta-release-2x`, `/release-2x`, `/update-docs-2x`, `analyze-capture`, de comms-sessie | `docs/guides/discord-mcp-server.md:12-19`, `docs/guides/discord-mcp-server.md:26-31` |
| Discord-watch (nieuw 2026-12) | Discord REST API, `scripts/discord-watch.py` | HTTP met bot-token, alleen lezen; één regel per menselijk bericht voor een Claude Code Monitor, die na 30 minuten opnieuw gezet moet worden | in | `DISCORD_TOKEN`; de id's staan in een gitignored configbestand | Support-, beta- en SAT-kanalen en DM's volgen zonder te pollen met de MCP | de communicatiesessie | `docs/guides/discord-mcp-server.md:53-55`, `scripts/discord-watch.py:1-19` |
| `#alpha-testing` | Discord-kanaal | MCP voor tekst, webhook voor zips en beelden | beide | zie MCP en webhook | Alpha-zips, verslag per taak, SAT-vragen aan Sergeant D, testerfeedback; geen backlog-commando's | `/backlog_discord`, `/check_otgw_issues`, `/implement-next-task`, `scripts/discord-post-build.sh`, coördinator | `docs/guides/discord-mcp-server.md:42`, `.claude/commands/check_otgw_issues.md:29` |
| `#dev-sat-mqtt` | Discord-kanaal | MCP | beide | zie MCP | Backlog-commando's, featureontwerp, SAT-simulatierondes; per beta één post aan Sergeant D met de nummers van zijn entries die erin zitten, voor en na, getest en niet getest (sinds 2026-11-27) | `/backlog_discord`, comms-sessie (BlueFlame) in beide release-skills | `docs/guides/discord-mcp-server.md:43`, `.claude/commands/backlog_discord.md:15`, `.claude/skills/beta-release-2x/SKILL.md:484`, `.claude/skills/release-2x/SKILL.md:230` |
| Supportkanalen | `#beta-testing`, `#devs-esp-firmware`, `#english-support`, `#nederlandse-ondersteuning` | MCP | in; uit bij releases (`#beta-testing`, NL- en EN-support) en bij een melding aan een aanvrager op de plek van zijn vraag | zie MCP | Meldingen binnenhalen; beta- en releaseaankondigingen; in `#nederlandse-ondersteuning` altijd in het Nederlands (sinds 2026-11-21) | `/check_otgw_issues` (lezen; BlueFlame antwoordt na akkoord van de coördinator), `/beta-release-2x`, `/release-2x` (posten), `/update-docs-2x` (bijdragers tellen uit `#alpha-testing`, `#beta-testing` en `#dev-sat-mqtt`) | `.claude/commands/check_otgw_issues.md:29`, `.claude/skills/release-2x/SKILL.md:217-219`, `CLAUDE.md:28`, `.claude/skills/update-docs-2x/SKILL.md:190-197` |
| DM met Robert (maintainer) | privékanaal van de bot | MCP `read_private_messages` / `send_private_message` | beide | zie MCP | Open beslissingen en bevestiging van harde stops, één vraag per bericht; DM is de standaard, een interactieve ronde geldt alleen voor die batch en krijgt het stempel "interactive, HH:MM" (regel van 2026-11-26) | coördinerende sessie, namens alle agents; de vraag komt bij Robert binnen als DM van BlueFlame Bot, de ADR-auteur leest het antwoord terug uit de DM-geschiedenis | `CLAUDE.md:18-19`, `CLAUDE.md:44`, `docs/guides/discord-mcp-server.md:31`, `docs/adr/ADR-295-emergency-heap-recovery-drops-the-ws-clients-by-aborting-their-tcp-connections-instead-of-a-websocket-close-partly-supersedes-adr-107-action-1.md:123` |
| Discord REST API | Discord REST API (host niet letterlijk genoemd) | HTTP met bot-token, `User-Agent: DiscordBot (local, 1.0)`, bericht teruglezen op id | beide | `DISCORD_TOKEN` | Terugval voor de `#beta-testing`-aankondiging als de MCP plat ligt; sinds 2026-11-26 ook de bron voor de tijd van een bericht dat aan Robert of Sergeant D wordt toegeschreven (REST read-back) | `/beta-release-2x`, coördinator, ADR-auteurs | `.claude/skills/beta-release-2x/SKILL.md:452-455`, `.claude/rules/discord.md:35-37`, `docs/adr/ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md:36` |
| GitHub issues en PR's | `github.com/rvdbreemen/OTGW-firmware` | `gh issue list/view`, `gh pr list`, `gh pr checkout`, commentaar en PR-review | beide | `gh`-login van de maintainer | Meldingen en PR's worden taken; captures opvragen; reviewbevindingen terug; sinds 2026-11-27 ook de plek waar een aanvrager hoort dat zijn taak in een release zit | `/implement-next-task` stap 0b, `/check_otgw_issues` fase 1, comms-sessie | `.claude/skills/implement-next-task/SKILL.md:56-63`, `.claude/skills/implement-next-task/SKILL.md:89-96`, `.claude/skills/beta-release-2x/SKILL.md:483` |
| Tweakers-forum | `https://gathering.tweakers.net/rss/list_messages/1653967` | RSS-feed, als bytes opgeslagen en daarna gedecodeerd | in | geen | Nederlandstalige meldingen, in het Engels samengevat | `/check_otgw_issues` fase 1 | `.claude/commands/check_otgw_issues.md:31` |

De GitHub-sweep bestaat sinds de directive van 2026-11-05 (TASK-1637) (`.claude/skills/implement-next-task/SKILL.md:51`). De DM-route voor open beslissingen geldt sinds 2026-11-12 (TASK-1829) (`CLAUDE.md:44`). OTGW32 mag sinds 2026-11-27 in docs en op GitHub bij naam genoemd worden als een van de twee ondersteunde hardwareconfiguraties, maar de hardwarelancering wordt op Discord niet aangekondigd tot Robert dat zegt, en een verkoopdatum, prijs of winkel die hij niet gaf wordt nergens genoemd (`CLAUDE.md:28`, `.claude/rules/discord.md:5`, `docs/guides/discord-mcp-server.md:70`). Publieke posts verwijzen naar registerentries alleen bij nummer en citeren ze nooit (`.claude/rules/sat-ground-truth.md:12`).

De drie getrackte watermerkbestanden van `/check_otgw_issues` staan op de peildatum alle drie nog op `2026-11-14T21:15:27Z` (gemeten met `cat .claude/*_last_checked.txt`; `git ls-files .claude` toont ze als getrackt, hoewel `.gitignore:74-78` ze uitsluit). Sinds de herschrijving van 2026-12-16 telt een stempel ouder dan 3 dagen als 3 dagen geleden (`.claude/commands/check_otgw_issues.md:19`). Berichten tussen sessies onderling lopen, waar een skill de drager noemt, als peer-bericht van Claude Code: `ListAgents` plus een bericht aan een live sessie (`.claude/skills/release-2x/SKILL.md:74`, `.claude/skills/update-docs-2x/SKILL.md:293`). Voor de melding van een pushende sessie aan de coördinator, de build-aankondiging en de bench-aanvraag noemt de repo geen drager; de regel zegt alleen dat ze gebeuren (`.claude/rules/discord.md:21`, `CLAUDE.md:63`, `docs/guides/agent-build-and-bench.md:122`).

### 11.3 Kennisbronnen

Agents raadplegen een vaste rangorde van bronnen; het merendeel is lokaal of vastgepind, zodat een antwoord herleidbaar blijft. Voor SAT geldt sinds 2026-11-21 ADR-292: de vastgelegde besluiten van Sergeant D en Robert staan bovenaan, onze eigen implementatie volgt, en Alex Wijns SAT is referentie (`.claude/rules/sat-ground-truth.md:6-15`, `docs/process/directive-changelog.md:43`). Sinds 2026-12-07 legt ADR-329 vast dat die referentie de laatste 5.x-release is en dat de thermo-nova-kopie alleen nog historisch is. Beantwoordt Sergeant D een vraag niet binnen 24 uur, dan beslist Robert of het eigen advies, vastgelegd met een `SD-AUTO`-id (entry 678, 2026-12-17; `.claude/rules/sat-ground-truth.md:25`).

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  DC["Discord answers<br/>Sergeant D and Robert"]:::human
  R1["Rank 1: decision register<br/>private repo OTGW-sat-decisions<br/>submodule docs/sat/decisions"]:::store
  R2["Rank 2: our SAT implementation<br/>SAT ino files, SAT ADRs, firmware-sat-spec"]:::store
  R3["Rank 3: OpenTherm spec v4.2<br/>AFS v1.1f in other-projects/OT-Spec<br/>tester field data, incl. remote telemetry"]:::store
  R4["Reference, not leading<br/>Alex Wijn SAT latest 5.x<br/>snapshot other-projects/SAT-develop"]:::ext
  UP["github.com/Alexwijn/SAT releases<br/>5.1.0 = 9c2fad9"]:::ext
  CL["Upstream clone next to the repo<br/>OTGW-reference/SAT-git"]:::ext
  PUB["Public files, commits, posts<br/>entry numbers only, never quotes"]:::gate
  ST["SAT statement by an agent<br/>cites file and line"]:::agent

  DC -->|"recorded before implementing"| R1
  AD["No answer in 24 h<br/>Robert or own advice, SD-AUTO id"]:::gate
  DC -.-> AD
  AD -->|"own entry"| R1
  R1 -->|"decision wins over code"| R2
  R2 --> R3
  R3 --> R4
  UP -.->|"refresh on purpose only"| R4
  CL -.->|"check older citations"| R4
  R1 --> PUB
  R1 --> ST
  R2 --> ST
  R3 --> ST
  R4 -.->|"compare, both ways"| ST
```

| Bron | Adres of host | Toegang | Richting | Auth | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| SAT-beslisregister (privé sinds 2026-11-21) | `https://github.com/rvdbreemen/OTGW-sat-decisions.git`, submodule `docs/sat/decisions/` (branch `main`); bestanden `sergeant-d-corrections.md` en `open-questions.md` | git submodule, privé; in deze checkout niet uitgecheckt; publieke bestanden, commits, ADR's en Discord-posts noemen alleen entrynummers | beide (gevoed vanuit Discord) | toegang tot de privé-repo; sleutel niet gevonden in de repo | Hoogste SAT-bron: elk besluit met datum en Discord-link; op HEAD wijst de submodule naar `b804e41` | `/backlog_discord` Phase 0, SAT-plannen en reviews, `scripts/sat_corrections_index.py`, `scripts/sat_open_questions.py`, de SAT-post aan Sergeant D | `.gitmodules:10-13`, `.claude/rules/sat-ground-truth.md:11-12`, `.claude/commands/backlog_discord.md:33`, commit `0c59f2db0` |
| Alex Wijns SAT, referentie | `https://github.com/Alexwijn/SAT/releases`, laatste 5.x-release, nu 5.1.0 = `9c2fad9` (2026-11-25); lokaal `other-projects/SAT-develop/` op de commit in `UPSTREAM_COMMIT` | lokale read-only snapshot; citaat als `custom_components/sat/<file>:<line>` op een genoemde commit; vernieuwen alleen bewust bij een nieuwe 5.x-release, in één commit; `evaluate.py` controleert of de snapshot op de genoemde commit staat | in | geen | Referentie, niet leidend: vergelijken, lenen via een gewoon besluit | alle SAT-werk; `docs/sat/alex-sat-5.1.0-delta.md` | `.claude/rules/sat-ground-truth.md:15`, `.claude/rules/sat-ground-truth.md:28`, `docs/sat/alex-sat-5.1.0-delta.md:5-7`, commit `002b88b75`, `evaluate.py:2108-2120` |
| Upstream-clone van Alex Wijns SAT | `../OTGW-reference/SAT-git`, naast de repo en buiten de checkout | `git -C ../OTGW-reference/SAT-git show <commit>:custom_components/sat/<file>` | in | geen | Oudere citaten (op `7beaaf5` of develop `ba515c8`) en de 5.1.0-delta controleren | SAT-werk | `.claude/rules/sat-ground-truth.md:15`, `docs/sat/alex-sat-5.1.0-delta.md:6` |
| OpenTherm-specificatie en application notes | `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md`; `other-projects/OT-Spec/` (OpenTherm Application Functional Specification v1.1f) | bestand | in | geen | Eerste bron bij het debuggen van gebruikersmeldingen; in de SAT-rangorde plaats 3, samen met velddata van testers | firmware-agents, SAT-werk | `.claude/rules/firmware-coding.md:151-157`, `.claude/rules/sat-ground-truth.md:14`, `.claude/rules/sat-ground-truth.md:21` |
| Referentieprojecten | submodule `other-projects`, `https://github.com/rvdbreemen/OTGW-other-projects.git` (op HEAD commit `206431dc`) | git submodule, read-only; privé-repo van ongeveer 263 MB; in deze checkout niet uitgecheckt | in | toegang tot de privé-repo (CI heeft die niet) | PIC-firmware en OTmonitor van Schelte Bron, OT-Thing, `SAT-develop`, `OT-Spec` als referentie-implementaties | firmware-agents via de navigatieregels | `.gitmodules:7-9`, `.gitignore:70-73`, `.claude/rules/navigation.md:46-51`, `.github/workflows/build.yml:43-50` |
| OpenTherm-equipment-matrix | `https://otgw.tclcode.com/matrix.cgi` (`#boilers`, `#thermostats`) | web, raadplegen | in | geen | Eerste controle bij elke vraag of een ketel of thermostaat werkt (directive 2026-11-11); best effort, een eigen capture weegt zwaarder | elke agent die supportvragen beantwoordt | `.claude/rules/discord.md:26-31` |
| PIC-documentatie en forum | `https://otgw.tclcode.com/index.html#intro`, `/firmware.html`, `/support/forum` | web, raadplegen | in | geen | PIC-firmwaregedrag en seriële communicatie | Copilot-instructies; firmwarecommentaar | `.github/copilot-instructions.md:638-643` |
| Discord-CDN | getekende bijlage-URL's uit `read_messages` | eerst metadata; WebFetch (`/backlog_discord`) of downloaden naar een eigen lege map en Grep, nooit een heel log lezen; screenshots van testers blijven ongeopend tot de triage ze nodig heeft | in | getekende URL, ongeveer 7 dagen geldig | Logs, screenshots en captures van testers; de capture-tool houdt een upload onder 24 000 000 bytes zodat hij in één bijlage past | `/check_otgw_issues`, `/backlog_discord`, `analyze-capture` | `.claude/commands/check_otgw_issues.md:23`, `.claude/commands/backlog_discord.md:68`, `.claude/skills/analyze-capture/SKILL.md:15-16`, `scripts/otgw_capture.py:3597-3599` |
| `OTGW-field-data` | map buiten de repo, in de `RvdB`-map op de werkplek van de maintainer; onder meer `_builds/` (buildledgers), `_comms/`, `_retro/`, `remote-telemetry/` en mappen per bench-unit | bestand, lokaal; niet onder git | beide | geen | Benchruns, captures, telemetriebundels, retro's, het buildledger per build en het ledger `contributor_notices_<tag>.md`. Een feit zonder regel in het buildledger is geen bewijs | bench-tester, comms-sessie, ontwikkelagents, ADR-auteurs | `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md:15`, `CLAUDE.md:22`, `docs/guides/agent-build-and-bench.md:63-76`, `docs/guides/agent-build-and-bench.md:251-255`, `.claude/skills/dl-remote-telemetry/SKILL.md:69-81`, `.claude/skills/beta-release-2x/SKILL.md:483` |
| Remote telemetry als veldbron (nieuw 2026-12) | dashboard en PocketBase; adressen staan bewust niet in de repo | skill `dl-remote-telemetry`: alleen GET, hoogstens 8 dagen per keer | in | zie §11.7 | Zien wat een echte unit deed, en bewijs voor looptijden boven 60 minuten | coördinator, analyse voor Robert | `.claude/skills/dl-remote-telemetry/SKILL.md:1-20`, `.claude/skills/beta-release-2x/SKILL.md:85-88` |
| Context7 | `https://mcp.context7.com/mcp` | MCP over HTTP, tools `get-library-docs`, `resolve-library-id` | in | `COPILOT_MCP_CONTEXT7` (GitHub-secret) | Actuele bibliotheekdocumentatie | Copilot-profiel `Context7-Expert` | `.github/agents/context7.agent.md:5-11` |
| Projectwiki | `https://github.com/rvdbreemen/OTGW-firmware/wiki` | web | in | geen | Gebruikersdocumentatie | Copilot-instructies | `.github/copilot-instructions.md:628` |
| Open-sourcekandidaten | repo's, releases en licenties van kandidaatbibliotheken | web, raadplegen | in | geen | Eerst hergebruiken: minstens twee kandidaten vergelijken op primaire bronnen vóór een eigen bibliotheek of tool (directive 2026-10-14) | elke agent die een bibliotheek of helper overweegt | `CLAUDE.md:45` |
| Hulpmiddelen zonder herkomst in de repo | `graphify`-CLI, OpenWolf (`.wolf/`) | lokale CLI's; installatie of bronadres niet gevonden in de repo (`.claude/settings.json` schakelt alleen de adr-kit-plugin in) | in | niet gevonden in de repo | Codegraaf, contextbeheer. De verwijzing naar de skill `superpowers:verification-before-completion` is uit `CLAUDE.md` verdwenen (2026-12-11); de pstack-principes staan alleen nog als herkomst in de directive-changelog | alle Claude-sessies | `CLAUDE.md:1-5`, `CLAUDE.md:87`, `docs/process/directive-changelog.md:31`, `.claude/settings.json:121-123` |

Wat het register bevat is in deze checkout niet te tellen. Uit de publieke geschiedenis blijkt alleen: vlak vóór de verhuizing telde het bestand 450 entrykoppen (gemeten met `git show 0c59f2db0^:docs/sat/sergeant-d-corrections.md | grep -c '^## [0-9]'`), en het laatste commit dat de registerpointer verzet, noemt de entries 690 en 691 (commit `0015a1043`, 2026-12-19). De matrixregel staat in het altijd geladen `.claude/rules/discord.md`; `/check_otgw_issues` verwijst er sinds 2026-12-16 naar, `/backlog_discord` niet (`.claude/rules/discord.md:26`, `.claude/commands/check_otgw_issues.md:41`). Context7 komt alleen voor in Copilot-agentprofielen, niet in de Claude Code-configuratie van de repo (`.github/agents/context7.agent.md:5-11`; de repo heeft geen `.mcp.json`).

### 11.4 Distributie

Er zijn drie uitgangen voor het product: de webhook naar `#alpha-testing` voor elke alpha-zip, GitHub Releases voor beta's en stabiele releases, en sinds december GitHub Pages voor de upgrade vanuit de web-UI. De aankondigingen zelf lopen via de MCP (tabel §11.2). Publieke beta's gaan onder Roberts staande toestemming (2026-11-14) de deur uit, hoogstens één per 3 uur tussen 07:00 en 22:00, sinds 2026-12-16 met vaste vertrektijden om 08:00, 13:00 en 18:00 en een spoedtrein als uitzondering (`CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:50-61`).

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  BP["beta_publish.py<br/>betas only"]:::gate
  ST["release_stable_manifest.py<br/>writes locally, never pushes"]:::gate
  YES["Robert's yes<br/>for that one push"]:::stop
  GP["gh-pages branch<br/>channels.json, manifest.json,<br/>app.bin, fs.bin, i18n packs"]:::ship
  SITE["OTGW site<br/>separate repo, GitHub Pages<br/>web UI fonts"]:::ext
  CK["check_pages_release.py<br/>GET only, PASS or stop"]:::gate
  BR["User's browser on /update<br/>and in the web UI"]:::human
  GW["Gateway<br/>makes no request to GitHub"]:::store

  BP -->|"one normal push, standing permission"| GP
  ST --> YES -->|"push by hand"| GP
  GP --> CK
  GP -->|"newer version, repair, language pack"| BR
  SITE -->|"woff2 on page load, system font as fallback"| BR
  BR -->|"SHA-256 checked, then POST /update"| GW
```

| Systeem | Adres of host | Toegang | Richting | Auth (alleen naam) | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| Discord-webhook `#alpha-testing` (BlueFlame Build Bot) | `https://discord.com/api/webhooks/*` | `curl` multipart met `?wait=true` | uit | URL in `%LOCALAPPDATA%\OTGW-capture\discord-alpha-webhook.url` of het pad in `$OTGW_DISCORD_WEBHOOK_FILE`; de URL is het geheim | Flash-zip (maximaal 10 MB) en grafiekbeelden | `scripts/discord-post-build.sh`, `analyze-capture` | `scripts/discord-post-build.sh:9-21`, `scripts/discord-post-build.sh:125-128`, `.claude/skills/analyze-capture/SKILL.md:104-106` |
| GitHub Releases | `github.com/rvdbreemen/OTGW-firmware/releases` | `gh release create --draft`, `gh release view`, publiceren op release-id met `gh api -X PATCH .../releases/<id>` na een draft-edit, `gh api .../releases/latest`, her-download met `sha256sum` | beide | `gh`-login van de maintainer | 2.x-beta's als prerelease met `--latest=false`, stabiele releases; assets: flash-zip, `-merged-full.bin`, `.elf`, `OTGW-safeboot-<v>.bin`, `SHA256SUMS` en bij beta's sinds 2026-12-10 ook de capture-tools los; geen losse `.ino.bin` of `.littlefs.bin` (TASK-3116) | `/beta-release-2x`, `/release-2x`, `scripts/beta_publish.py`, `/update-docs-2x` | `.claude/skills/beta-release-2x/SKILL.md:283-306`, `.claude/skills/beta-release-2x/SKILL.md:389-410`, `.claude/skills/release-2x/SKILL.md:187-212` |
| GitHub Pages van de firmwarerepo (nieuw 2026-12) | `https://rvdbreemen.github.io/OTGW-firmware/`, branch `gh-pages`: `channels.json`, `releases/<tag>/manifest.json`, `app.bin`, `fs.bin` en `i18n/<taal>.json`; per kanaal alleen de nieuwste release | schrijven met één gewone push door `scripts/beta_publish.py`; lezen met `fetch` in de browser, zonder cookies of referrer | uit (agents), in (browser van de gebruiker) | `gh`-login of git-toegang van de maintainer; lezen zonder auth | Upgrade met één klik, herstel van alleen de webbestanden, en taalpakketten die niet op LittleFS passen (nu alleen Italiaans). De browser controleert grootte en SHA-256 vóór er iets naar de gateway gaat | `/beta-release-2x`, `/release-2x` stap 4b; web-UI en `/update`-pagina | `docs/design/oneclick-manifest-schema.md:7-19`, `.claude/skills/beta-release-2x/SKILL.md:315-350`, `src/OTGW-firmware/webui/update.html:1043-1048`, `src/OTGW-firmware/data/v2.js:2112-2114`, `i18n/packs.json:1-4`, `docs/adr/ADR-321-one-click-upgrade-from-github-the-browser-fetches-a-release-manifest-and-binaries-from-github-pages-verifies-sha256-and-feeds-the-existing-update-flow-amends-adr-262.md:104-118`, `docs/adr/ADR-362-language-packs-that-do-not-fit-on-littlefs-are-fetched-by-the-browser-from-github-pages-after-the-user-chooses-them-amends-adr-219-and-adr-318.md:114-130` |
| OTGW-site (lettertypen; nieuw 2026-12-18) | aparte repo `rvdbreemen/OTGW-site`, ook GitHub Pages; map `/fonts/` | de browser laadt drie WOFF2-bestanden bij het openen van de web-UI; zonder internet blijven de systeemletters staan | in (browser van de gebruiker) | geen | Inter en JetBrains Mono pasten niet meer op LittleFS. Dit verzoek gaat ongevraagd uit; Robert aanvaardde dat GitHub daarbij het publieke IP-adres ziet. Geen releasestap werkt deze bestanden bij | web-UI | `src/OTGW-firmware/data/ds-tokens.css:29-41`, `docs/adr/ADR-361-the-web-ui-fonts-load-from-the-otgw-site-with-the-system-fonts-as-fallback-amends-adr-318-and-adr-362.md:84-105` |
| `scripts/check_pages_release.py` (nieuw 2026-12) | leest de Pages-site en de GitHub-API | alleen GET; vergelijkt `channels.json`, manifest, images, taalpakketten, zip en Pages-build | in | geen; de buildcontrole gebruikt `gh` | PASS of stop vóór de aankondiging. Aanleiding: beta.574 en beta.581 gingen uit zonder Pages-stap, zodat units "There is no newer release" kregen | `scripts/beta_publish.py` stap 7b en 9b, `/release-2x` | `scripts/check_pages_release.py:1-34`, `.claude/skills/beta-release-2x/SKILL.md:317-319` |
| `scripts/beta_publish.py` | lokaal script, praat met GitHub via `gh` en `git` | van soakverdict tot her-download, met sinds 2026-12-10 ook de Pages-push (stap 3c, 7b en 9b); `--dry-run` tegen een wegwerptag; een echte run vraagt `--yes-publish` en weigert tot er twee geslaagde dry runs op twee verschillende beta's in het dry-run-ledger staan. Weigert een stabiele tag en een teruggang in `channels.json` | uit | `gh`-login van de maintainer | Eén commando van gesoakte build naar gepubliceerde beta; het script post zelf niets op Discord en zegt de coördinator wat er nog gepost moet worden | coördinator in `/beta-release-2x` | `scripts/beta_publish.py:1-37`, `scripts/beta_publish.py:1072-1086`, `.claude/skills/beta-release-2x/SKILL.md:324-350` |
| Post-ledger | `%LOCALAPPDATA%\OTGW-capture\published-tags.txt` en `published-posts.tsv` | bestand | uit | geen | Welke tag met welk bericht-id is gepost; `scripts/alpha_ledger.py` bouwt het ledger hieruit op | `scripts/discord-post-build.sh`, `scripts/beta_publish.py`, coördinator | `scripts/discord-post-build.sh:63-66`, `scripts/discord-post-build.sh:140-151`, `scripts/alpha_ledger.py:1-17` |
| Meldingen na een release (sinds 2026-11-27) | Discord of het GitHub-issue waar de vraag stond; ledger `OTGW-field-data/_comms/contributor_notices_<tag>.md` | MCP of `gh`; één kort bericht per persoon per release | uit | zie MCP en `gh` | Wie een taak aandroeg hoort wat er gepubliceerd is; Sergeant D krijgt per beta het SAT-overzicht in `#dev-sat-mqtt` | comms-sessie (BlueFlame) | `.claude/skills/beta-release-2x/SKILL.md:483-484`, `.claude/skills/release-2x/SKILL.md:229-230` |
| Tools op de machine van de tester | `https://github.com/espressif/esptool/releases/download/v4.8.1/...`, `https://www.python.org/ftp/python/3.12.10/`, `https://github.com/astral-sh/python-build-standalone/releases/download/20261026` | download door de flash- en capture-scripts in de zip | in (bij de tester) | geen | esptool en een capture-Python als de tester ze mist | `flash_otgw.bat/.sh`, `scripts/capture-mqtt-debug.bat/.sh` | `flash_otgw.bat:69-78`, `flash_otgw.sh:67`, `flash_otgw.sh:387`, `scripts/capture-mqtt-debug.bat:48`, `scripts/capture-mqtt-debug.bat:83`, `scripts/capture-mqtt-debug.sh:29-31` |
| Supportlinks in de zip | Discord-uitnodiging en GitHub-issues | tekst in de README die `build.py` schrijft | uit | geen | Wijst testers naar Discord en GitHub | `build.py` | `build.py:1836-1843` |
| GitHub-releases-API vanuit de web UI (product) | `https://api.github.com/repos/rvdbreemen/OTGW-firmware/releases?per_page=30` | `fetch` in de browser van de gebruiker, zonder auth, 6 uur gecachet, uit tot de gebruiker ja zegt; de gateway zelf doet geen uitgaand verzoek (ADR-262) | in (bij de gebruiker) | geen | Melding "nieuwe versie beschikbaar" | web UI `v2.js` | `src/OTGW-firmware/data/v2.js:10293-10303`, `docs/adr/ADR-262-the-web-ui-checks-the-github-releases-api-from-the-browser-for-a-newer-firmware-the-gateway-makes-no-outbound-request-off-by-default-with-a-one-time-question.md:1-5` |
| Locatiediensten vanuit de web-UI (product; nieuw 2026-12-04) | `https://get.geojs.io/v1/ip/geo.json` en `https://geocoding-api.open-meteo.com/v1/search` | `fetch` in de browser; GeoJS alleen zolang er geen locatie is en de locatiestap open staat, Open-Meteo alleen bij een zoekopdracht van de gebruiker | in (bij de gebruiker) | geen | Locatie voor weer, SAT en telemetrie; een derde dienst vraagt een nieuw besluit | web-UI | `src/OTGW-firmware/data/v2.js:9293-9294`, `docs/adr/ADR-318-the-web-ui-may-call-two-named-third-party-https-services-from-the-user-s-browser-to-set-the-location-the-gateway-makes-no-call-itself.md:105-119` |
| PIC-download (product, geen agent) | `http://otgw.tclcode.com/download/%s/%s` | HTTP vanuit de firmware | in | geen | PIC-firmware ophalen; de capture-sweep slaat de update-check bewust over | firmware; `scripts/otgw_capture.py` sluit de route uit | `src/OTGW-firmware/OTGW-Core.ino:7386-7387`, `scripts/otgw_capture.py:3358-3359` |
| Hosted Weblate (product, gepland) | Hosted Weblate voor vertalers | gaat open zodra NL en DE draaien (ADR-220); of dat gebeurd is, is niet gevonden in de repo | in | niet gevonden in de repo | Vertalingen. Het oudere plan om extra pakketten via jsDelivr te laden is vervangen door GitHub Pages (ADR-362) | vertalers | `docs/adr/ADR-220-language-packs-use-the-i18next-v4-json-file-format-weblate-opens-once-nl-and-de-run-amends-adr-219.md:59`, `docs/adr/ADR-362-language-packs-that-do-not-fit-on-littlefs-are-fetched-by-the-browser-from-github-pages-after-the-user-chooses-them-amends-adr-219-and-adr-318.md:165-166` |

Het postscript weigert met exit 2 als de githash niet HEAD is, `src/` vuil is, de tag al gepubliceerd of niet nieuwer dan de nieuwste gepubliceerde is, of de zip te groot is, en controleert na de post dat het antwoord een bijlage met precies de zipgrootte bevat (`scripts/discord-post-build.sh:48-90`, `scripts/discord-post-build.sh:135-136`); een hosttest draait het echte script met `--dry-run` tegen een wegwerprepo en toetst die weigeringen (`tests/test_discord_post_build.py:1-7`). De losse app- en filesystem-images blijven in de flash-zip; als release-asset zijn ze geschrapt omdat een oude 1.x-flashtool ze op naam oppakt en naar een ESP8266 schrijft (`.claude/skills/beta-release-2x/SKILL.md:285-289`). Elke Discord-releasepost bevat alle wijzigingen sinds de vorige post in dat kanaal (directive 2026-11-15); twee beta's binnen 3 uur mogen één bericht delen (`.claude/skills/release-2x/SKILL.md:221-222`, `.claude/skills/beta-release-2x/SKILL.md:449-451`). Bij elke stabiele release worden de tellingen in `CONTRIBUTORS.md` ververst uit GitHub (PR's, commits, issues) en Discord-activiteit (besluit 2026-11-20, `.claude/skills/release-2x/SKILL.md:107`).

**Wie mag naar Pages pushen?** De staande toestemming van 2026-12-10 geldt voor de Pages-push van elke publieke beta en voor niets anders. Voor een stabiele release schrijft `scripts/release_stable_manifest.py` het manifest alleen lokaal; die push is een harde stop met Roberts ja voor die ene handeling (`.claude/skills/beta-release-2x/SKILL.md:317-322`, `.claude/skills/release-2x/SKILL.md:199-206`). Mislukt een stap na de push, dan draait het script niets terug, maar drukt het de herstelcommando's af (`.claude/skills/beta-release-2x/SKILL.md:338-339`).

**Stand op 2026-12-21.** De live `channels.json` noemde om 22:24 UTC beta.694 als nieuwste beta en geen stabiele release, terwijl de tag `v2.0.0-beta.706` die avond om 21:17 lokale tijd is gezet (gemeten met één GET op de Pages-site en `git tag`; `gh-pages` staat op `7017ae8f2`). Zie S11.23.

### 11.5 Toolchains en registries

Een build haalt zijn platform, bibliotheken en Python-runtime van buiten. De versies zijn vastgepind in de repo; de downloads zelf zijn dat niet.

| Systeem | Adres of host | Toegang | Richting | Auth | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| pioarduino-platform | `https://github.com/pioarduino/platform-espressif32/releases/download/55.03.35/platform-espressif32.zip` | PlatformIO via `build.bat` / `build.sh` | in | geen | Platform met Arduino-ESP32 3.3.5 | `build.py`, `build.yml`, `dependency-scan.yml` | `platformio.ini:110-115` |
| PlatformIO-register en AceTime | `lib_deps` met vaste versies; AceTime via `https://github.com/bxparks/AceTime.git#v2.0.1`; het pre-script `scripts/patch_pio_libs.py` past gedownloade bibliotheken aan | PlatformIO | in | geen | Vastgepinde bibliotheken | `build.py`, CI | `platformio.ini:29`, `platformio.ini:33-48` |
| Firmware-submodules | `https://github.com/rvdbreemen/opentherm_library` (eigen fork, op HEAD commit `1f283fa`, 2026-12-21), `https://github.com/rvdbreemen/SimpleTelnet` | git submodule; CI doet `git submodule update --init` voor deze twee | in | geen | Bibliotheken onder `src/libraries/`; de fork draagt eigen fixes voor de boiler-lijn (TASK-1980) en de timing van het zenden (TASK-3522). `build.py` weigert als de uitgecheckte commit afwijkt van HEAD (TASK-3639) | `build.yml`, lokale builds | `.gitmodules:1-6`, `.github/workflows/build.yml:49-50`, commit `9918e9b88`, commit `e698b8482`, `docs/guides/agent-build-and-bench.md:95-101` |
| Python-bootstrap | `https://repo.anaconda.com/miniconda/`, `https://bootstrap.pypa.io/get-pip.py`, `https://www.python.org/ftp/python/...` | download door de build-wrappers | in | geen | Eigen Python-runtime voor de build | `build.sh`, `build.bat` | `build.sh:74`, `build.sh:136`, `build.bat:146` |
| PyPI | `rjsmin==1.3.0`, `rcssmin==1.3.0` | `pip` uit `requirements-build.txt` | in | geen | Minifiers voor de webassets | build-wrappers; sinds 2026-12-03 ook `build.yml` | `requirements-build.txt:3-4`, commit `f7d7b6c2f` |
| Espressif- en Arduino-downloads (legacy pad) | `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`, `https://downloads.arduino.cc/arduino-cli` | arduino-cli-backend in `build.py` | in | geen | arduino-cli en board-index | `build.py`; de web-sessiehook noemt `downloads.arduino.cc` ook | `build.py:77`, `build.py:580`, `.claude/hooks/session-start-build-toolchain.sh:6-10` |
| npm | pakket `backlog.md` (gids v1.46.1, werkplek v1.55.3, gecontroleerd 2026-11-04) | `npm install -g backlog.md` | in | geen | De backlog-CLI voor alle taakbewerkingen | alle agents | `docs/guides/second-machine-setup.md:25-27`, `docs/guides/backlog-cli.md:5` |
| adr-kit-plugin | `https://github.com/rvdbreemen/adr-kit`, marketplace `rvdbreemen-adr-kit`, cache `~/.claude/plugins/cache/rvdbreemen-adr-kit/adr-kit` | `/plugin marketplace add` en `/plugin install`; ingeschakeld in de projectinstellingen | in | geen | ADR-auteurschap, lint, en sinds 2026-12-11 de judge bij elke commit (hoofdstuk 10) | alle sessies, `.githooks/pre-commit` | `.claude/settings.json:121-123`, `.claude/adr-kit-guide.md:7`, `.claude/adr-kit-guide.md:186`, `.githooks/pre-commit:123`, `tools/adr-kit/README.md:38-39` |
| Container-images voor de NAS-bench | `otgw-bench-chromium:alpine3.21` (alpine 3.21 op digest, chromium 136.0.7103.113-r0, nodejs 22.23.5-r0, lokaal gebouwd); `eclipse-mosquitto:latest` (niet gepind) | `docker build` en `docker run` op de NAS | in | geen | Headless-Chromium-checks via raw CDP en `mosquitto_sub` | `scripts/nas-bench/uicheck.sh`, `scripts/nas-bench/bench.sh` | `scripts/nas-bench/chromium/Dockerfile:1-10`, `scripts/nas-bench/bench.sh:26-27`, `docs/guides/agent-build-and-bench.md:236-246` |
| Google Fonts en Playwright (documentatieplaten) | `https://fonts.googleapis.com/css2` (Archivo, Source Sans 3, JetBrains Mono); npm-pakket `playwright` met Chromium | `page.setContent` met een stylesheet-link | in | geen | PNG- en PDF-renders van de platen bij dit document | `tools/agentic-plates/render.js`, `render_pdf.js` | `tools/agentic-plates/render.js:1-10` |

### 11.6 AI-diensten

Drie agentproducten lezen dezelfde kernregels: het AGENT-CORE-blok staat woordelijk in `CLAUDE.md` (Claude Code), `AGENTS.md` (Codex) en `.github/copilot-instructions.md` (Copilot), en bij verschil wint `CLAUDE.md` (`CLAUDE.md:15`). Alleen Claude en Copilot hebben een koppeling in CI; voor Codex is buiten `AGENTS.md` geen koppeling gevonden in de repo. In `.github/workflows/` staan nu negen workflows (was acht; gemeten met `ls .github/workflows`).

| Dienst | Adres of host | Toegang | Richting | Auth (alleen naam) | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| Claude Code Action | `anthropics/claude-code-action@v1`; plugin `code-review@claude-code-plugins` uit `https://github.com/anthropics/claude-code.git` | workflow-event; job met leesrechten plus `id-token: write`; geen model ingesteld | beide | `CLAUDE_CODE_OAUTH_TOKEN` (GitHub-secret) | Automatische PR-review (niet op fork-PR's) en `@claude`-opdrachten | `claude-code-review.yml`, `claude.yml` | `.github/workflows/claude-code-review.yml:15-47`, `.github/workflows/claude.yml:15-37` |
| GitHub Copilot coding agent | repo-instelling Coding agent | `workflow_dispatch` maakt een issue met label `copilot` en een persona-hint (11 keuzes uit `.github/agents/`) | uit | `GITHUB_TOKEN` | Een taak via een issue bij Copilot leggen | `trigger-copilot-agent.yml` | `.github/workflows/trigger-copilot-agent.yml:13-17`, `.github/workflows/trigger-copilot-agent.yml:39-50`, `.github/workflows/trigger-copilot-agent.yml:59-68` |
| Codex | instructiebestand `AGENTS.md` | leest de repo-instructies; geen workflow of secret gevonden in de repo | in | niet gevonden in de repo | Zelfde kernregels voor een Codex-agent | Codex-sessies | `CLAUDE.md:15`, `AGENTS.md:1-3` |
| Claude Code en de Anthropic-modeldienst | lokale Claude Code-sessies op de werkplek | modellen voor hoofdsessies, subagents en het advisor-tool (§5.3) | beide | login van de lokale Claude Code; account en plan niet in de repo | Al het agentwerk buiten CI | alle lokale sessies | `.claude/skills/implement-next-task/SKILL.md:29-42`, `.claude/skills/implement-next-task/SKILL.md:157` |
| Claude-CLI als ADR-judge | lokale `claude`-CLI, aangeroepen als `claude -p` met een Sonnet-model | LLM-pass van `adr-judge` met `--llm`, alleen voor ADR's met `llm_judge: true`, alles in één aanroep; zonder CLI of login valt de judge terug op de declaratieve pass; de pre-commit-hook draait sinds 2026-12-11 wel de declaratieve pass, maar niet deze LLM-pass | uit | login van de lokale CLI (niet in de repo) | Optioneel oordeel over een gestagede diff | niemand standaard; per machine aan te zetten | `bin/adr-judge:12-18`, `bin/adr-judge:30`, `bin/adr-judge:55`, `.githooks/pre-commit:101-105` |
| `llama-server` op de werkplek | lokaal proces, verder niet beschreven | wordt vóór een beta-build gestopt om geheugen vrij te maken | lokaal | niet gevonden in de repo | Doel en model van de server: niet gevonden in de repo | `/beta-release-2x` fase 3 | `.claude/skills/beta-release-2x/SKILL.md:249-250` |
| CI-poorten (geen AI) | 6 van de 9 workflows (`build`, `evaluate`, `adr-governance`, `push-hygiene`, `dependency-scan`, `webui-chrome-leak`) | `build`, `evaluate` en `adr-governance` op PR's en push naar `dev` (`build` niet bij docs-only, `adr-governance` alleen bij ADR-bestanden en de eigen governance-bestanden); dependency-scan wekelijks op maandag 06:00 UTC en op een PR die `platformio.ini` raakt, nooit blokkerend; `webui-chrome-leak` alleen handmatig, op `ubuntu-latest` met Node 22; `push-hygiene` bij push naar `dev` en `lane/**` (nieuw 2026-12-16) | in | `GITHUB_TOKEN` | Build `esp32-combo`, `evaluate.py`, ADR-governance, dependency-scan (alleen zichtbaarheid), controle dat de web-UI-tests geen Chrome-proces achterlaten, en toegevoegde regels op streepjes, submodulepointers, unit-id's, IP-adressen en de bump | CI | `.github/workflows/build.yml:9-27`, `.github/workflows/evaluate.yml:12-15`, `.github/workflows/adr-governance.yml:11-21`, `.github/workflows/dependency-scan.yml:3-6`, `.github/workflows/dependency-scan.yml:18-27`, `.github/workflows/webui-chrome-leak.yml:1-29`, `.github/workflows/push-hygiene.yml:1-14` |

### 11.7 Bench, LAN en remote telemetry

Sinds 2026-11-21 is het werk op het LAN gesplitst: de laptop bouwt, draait hosttests, flasht en coördineert; elke meting tegen een unit en elke browsercheck draait als job op de NAS van de bench, zodat een run een herstart van de laptop overleeft (`docs/guides/agent-build-and-bench.md:181-186`, `docs/guides/agent-build-and-bench.md:236-237`).

| Systeem | Adres of host | Toegang | Richting | Auth (alleen naam) | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| NAS van de bench | op het bench-LAN, bereikt via ssh (adres en hostnaam laat dit document weg); `/volume1/docker/otgw-bench/` met `bin/`, `runs/`, `broker/`, `chromium/` | ssh vanaf de laptop; Python 3.8 (alleen stdlib); Docker; jobs met `setsid` en `nohup` | beide | ssh-toegang; sleutel niet gevonden in de repo | Telnet-loggers, REST-pollers, MQTT-abonnementen, soaks, captures, A/B-herhalingen en UI-checks; tools in `scripts/nas-bench/` | `otgw-bench-tester`, meetsessies | `docs/guides/agent-build-and-bench.md:181-197`, `scripts/nas-bench/bench.sh:1-7`, `scripts/nas-bench/bench.sh:20-21` |
| Bench-units | Bij hun rol genoemd: de OTGW32-unit aan USB (OT-Direct, geen PIC; de vaste unit van `otgw-device-verify`), een tweede unit zonder USB (zonder PSRAM; hardware verschilt per ADR, zie S11.18), de Classic-soakunit (S3 Mini en PIC, de soak-unit voor beta's) en een unit zonder PSRAM die een taaktitel noemt; adressen, subnet en seriële poort laat dit document weg | REST `/api/v2/*`, OTA via `POST /safeboot`, `/update`, `/update?cmd=100`, telnet; USB alleen als OTA niet kan; metingen vanaf de NAS | beide | admin-routes met optionele HTTP Basic Auth (ADR-056); of de bench-units een wachtwoord hebben is niet gevonden in de repo | Flashen en bench-bewijs | `otgw-bench-tester`, `otgw-device-verify`, `scripts/ota_flash.py`, `scripts/bench_check.py`, NAS-jobs | `.claude/agents/otgw-device-verify.md:10-13`, `docs/guides/agent-build-and-bench.md:124-129`, `docs/guides/agent-build-and-bench.md:142-145`, `.claude/skills/beta-release-2x/SKILL.md:65`, `CLAUDE.md:64`, `task-3138:3`, `backlog/tasks/task-1544 - beta.1-follow-up-24-h-soak-and-macOS-capture-run-waived-for-v2.0.0-beta.1.md:49` |
| Bench-MQTT-broker | container `otgw-bench-mqtt` op de NAS, poort 1883 (eclipse-mosquitto, anoniem, host network); sinds 2026-12-11 uitdrukkelijk een vaste container met `otgw-bench-tester` als eigenaar; de oudere container `mosquitto-mqtt` blijft ongemoeid | `mosquitto_sub` in een container; brokergegevens uit `/settings.ini` van de unit, wachtwoord alleen via een tijdelijk `.mqtt.env` dat `bench.sh` direct weer verwijdert | in | geen (anoniem); voor een andere broker de MQTT-gegevens van de unit | MQTT-stroom in soaks en metingen. Vóór elke soak controleert de bench-tester dat de unit op deze broker zit en legt dat vast in het buildledger; minstens 99 % van de healthsamples moet verbonden zijn | `scripts/nas-bench/bench.sh`, `scripts/nas-bench/mqttcfg.py`, `otgw-bench-tester` | `docs/guides/agent-build-and-bench.md:167`, `docs/guides/agent-build-and-bench.md:219-235`, `.claude/skills/beta-release-2x/SKILL.md:268` |
| MQTT-broker in een capture | de broker van de gateway van de tester; adres overgenomen uit de gateway-instellingen | `paho-mqtt` uit de meegeleverde wheel; standaard alleen de eigen topics van de gateway, `#` alleen met `--mqtt-all-topics` | in | MQTT-gegevens van de gateway | MQTT-stroom in captures | `scripts/otgw_capture.py`, `capture-mqtt-debug.*` | `scripts/otgw_capture.py:45`, `scripts/otgw_capture.py:4272-4275`, `scripts/otgw_capture.py:4316-4317` |
| Productie-Home Assistant van de maintainer | `homeassistant.local` | MQTT; alleen tijdelijk voor een echte HA-test: instellingen eerst bewaren, broker erna terugzetten | beide | MQTT-gegevens van de unit | Echte HA-discovery; standaard staan de bench-units op de NAS-broker zodat hun retained topics buiten de productie-HA blijven (keuze Robert, 2026-11-21) | `otgw-bench-tester` | `docs/guides/agent-build-and-bench.md:227-230` |
| Home Assistant-testrig | `ghcr.io/home-assistant/home-assistant:2026.10.4` op `http://localhost:18123`, Caddy op 18443, nginx op 19443/19080, `hass_ingress` 1.4.0 | Docker Compose; HTTP naar een echt apparaat op het LAN | beide | geen gevonden in de repo | Ingress- en reverse-proxytests | `scripts/ha-ingress-rig/*` | `scripts/ha-ingress-rig/docker-compose.yml:1-51`, `scripts/ha-ingress-rig/setup_rig.py:30-31` |
| Remote-telemetry-dienst (in gebruik sinds beta.522, 2026-12-03) | PocketBase 0.40.6 op een Synology-NAS van de maintainer achter `cloudflare/cloudflared:2026.11.0`; de hostnaam laat dit document weg | HTTPS via Cloudflare Tunnel; alleen login-, apparaatrecord- en batch-uploadpaden; upload over TLS met vier gepinde roots; beheer alleen op het LAN | in (naar de NAS) | `TUNNEL_TOKEN` in een `.env` op de NAS; elke gateway meldt zichzelf aan met een eigen geheim | Verzamelpunt van opt-in opnames van gateways met PSRAM. Bewaartermijn vast 30 dagen, verwijderen op verzoek binnen 7 dagen (ADR-302) | firmware; `dl-remote-telemetry`; het aparte dashboard | `tools/remote-telemetry/pocketbase/README.md:12-49`, `tools/remote-telemetry/pocketbase/compose.yaml:1-27`, `docs/guides/remote-telemetry.md:65-72`, `docs/adr/ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md:126-140` |
| Telemetriedashboard (nieuw 2026-12) | aparte privé-repo `OTGW-dashboard`; adres staat bewust niet in de repo | REST op het LAN: status van een unit, series en ruwe batches | in | geen voor lezen via het dashboard; PocketBase zelf vraagt een token | Units bekijken en decoderen, een gateway stoppen of blokkeren | `dl-remote-telemetry`, maintainer | `.claude/skills/dl-remote-telemetry/SKILL.md:30-56`, `.claude/skills/dl-remote-telemetry/SKILL.md:83-91`, `docs/adr/ADR-342-delete-day-and-delete-all-leave-dash-aggregates-to-its-2-day-expiry-instead-of-emptying-it-in-the-delete-transaction-amends-adr-328-point-1.md:38`, `tools/remote-telemetry/pocketbase/README.md:23-32` |

**Van gateway tot bewijs.** Remote telemetry staat uit tot de gebruiker ja zegt, en een nee is definitief. Een bord zonder PSRAM kan niet meedoen (`docs/guides/remote-telemetry.md:20-26`, `docs/guides/remote-telemetry.md:80-82`). Met toestemming stuurt de gateway ongeveer elke minuut een record met OpenTherm-berichten, SAT-regels, gebeurtenissen en debugtekst (`docs/guides/remote-telemetry.md:9`, `docs/guides/remote-telemetry.md:28-37`).

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3

  U["User says yes<br/>consent text with a version"]:::human
  G["Gateway with PSRAM<br/>masks on the device"]:::store
  CF["Cloudflare edge<br/>TLS ends here"]:::ext
  P["PocketBase on a NAS<br/>30 days, fixed"]:::store
  D["Dashboard<br/>separate private repo"]:::store
  S["Skill dl-remote-telemetry<br/>GET only, max 8 days"]:::agent
  F["OTGW-field-data/remote-telemetry<br/>raw, decoded, charts"]:::store
  E["field_facts.py, field_proof.py<br/>pilot"]:::gate
  L["Build ledger<br/>field row"]:::store

  U --> G -->|"HTTPS, pinned roots"| CF -->|"tunnel"| P --> D
  P -->|"token"| S
  D -->|"no credential"| S
  S --> F --> E -->|"PASS, FAIL, INSUFFICIENT, REVIEW"| L
```

Voor de agents heeft deze bron drie regels:

- **Lokaal houden.** De gegevens zijn pseudoniem, niet anoniem. Cijfers per unit, grafieken en het unit-id gaan nooit naar Discord, een commit of een taak (`.claude/skills/dl-remote-telemetry/SKILL.md:11-16`, `docs/guides/remote-telemetry.md:49`).
- **Wat het mag bewijzen.** De bench stopt bij 60 minuten; alles wat langer duurt, wordt uit de telemetrie van testers gelezen (Robert, 2026-12-16, `.claude/skills/beta-release-2x/SKILL.md:85-88`). Een `field`-regel in het buildledger noemt hoogstens de eerste vier tekens van een id (`scripts/buildledger.py:188-213`).
- **Nog een proef.** Field proof dekt vijf specificaties, vinkt nooit zelf een acceptatiecriterium af en vervangt de bench niet (`.claude/skills/dl-remote-telemetry/FIELD-PROOF.md:1-10`, `.claude/skills/dl-remote-telemetry/proof-specs.json`).

Bekende grenzen: Cloudflare kan de inhoud technisch lezen, wat Robert op 2026-11-15 aanvaardde (`tools/remote-telemetry/pocketbase/README.md:47-48`), en het opschonen van debugtekst werkt met patronen; een whitelist is vereist vóór de eerste stabiele 2.x-release (TASK-3280, To Do volgens `docs/guides/remote-telemetry.md:55`). Dat de server op de peildatum draait, is voor dit document niet gecontroleerd.

Alleen de bench-tester flasht (directive 2026-11-11), over WiFi-OTA eerst (directive 2026-10-24) (`CLAUDE.md:23`, `CLAUDE.md:64`, `docs/process/directive-changelog.md:24`, `docs/process/directive-changelog.md:21`). Een afgeronde NAS-run gaat met `SHA256SUMS` als tar naar `OTGW-field-data` (`docs/guides/agent-build-and-bench.md:251-255`).

### 11.8 Sleutels: waar ze staan en welke koppeling ze openen

Geen enkele sleutel staat in de repo; de repo noemt alleen namen en vindplaatsen.

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  subgraph WSK["Windows workstation"]
    K1["DISCORD_TOKEN<br/>DISCORD_GUILD_ID<br/>user environment"]:::store
    K2["discord-alpha-webhook.url<br/>LOCALAPPDATA"]:::store
    K3["gh login<br/>maintainer account"]:::store
    K8["ssh access to the bench NAS<br/>key not in the repo"]:::store
  end
  subgraph GHS["GitHub secrets"]
    K4["CLAUDE_CODE_OAUTH_TOKEN"]:::store
    K5["GITHUB_TOKEN"]:::store
    K6["COPILOT_MCP_CONTEXT7"]:::store
  end
  subgraph NASK["NAS"]
    K7["TUNNEL_TOKEN<br/>.env file"]:::store
    K9["MQTT credentials of a unit<br/>temporary .mqtt.env"]:::store
    K10["PocketBase read token<br/>file outside the repo"]:::store
  end

  K1 --> U1["Discord MCP server<br/>all channels and DM"]:::bot
  K1 -.->|"fallback, time read-back, discord-watch"| U2["Discord REST API"]:::bot
  K2 --> U3["Webhook upload<br/>alpha zip and charts"]:::ship
  K3 --> U4["Issues, PRs, comments"]:::ext
  K3 --> U5["GitHub Releases and gh-pages<br/>beta_publish.py"]:::ship
  K3 -.->|"assumed, not found in repo"| U10["Private submodules<br/>sat-decisions, other-projects"]:::store
  K8 --> U11["NAS bench jobs"]:::store
  K9 --> U12["mosquitto_sub job"]:::store
  K4 --> U6["Claude Code Action"]:::agent
  K5 --> U7["Copilot trigger issue"]:::agent
  K6 --> U8["Context7 MCP"]:::ext
  K7 --> U9["Cloudflare Tunnel<br/>remote telemetry"]:::store
  K10 -.->|"optional, frame level"| U13["dl-remote-telemetry"]:::agent
```

| Sleutel (naam) | Vindplaats | Opent | Bron |
|---|---|---|---|
| `DISCORD_TOKEN`, `DISCORD_GUILD_ID` | Windows-gebruikersomgeving, gelezen door de supervisor | Discord-MCP; via REST de terugval-post in de beta-flow de read-back van berichttijden en `scripts/discord-watch.py` | `docs/guides/discord-mcp-server.md:13`, `.claude/skills/beta-release-2x/SKILL.md:452-455`, `.claude/rules/discord.md:37`, `docs/guides/discord-mcp-server.md:54` |
| Webhook-URL | `%LOCALAPPDATA%\OTGW-capture\discord-alpha-webhook.url` | Bestandsupload naar `#alpha-testing`; het script print de URL nooit | `scripts/discord-post-build.sh:9-11` |
| `gh`-login | werkplek, account van de maintainer | Issues, PR's, releases en de Pages-push van beta's | `.claude/skills/implement-next-task/SKILL.md:56`, `scripts/beta_publish.py:8` |
| Toegang tot de twee privé-repo's | niet gevonden in de repo | Submodules `docs/sat/decisions` en `other-projects`; CI heeft die toegang niet | `.gitmodules:7-13`, `.github/workflows/build.yml:43-46` |
| ssh-toegang tot de NAS van de bench | niet gevonden in de repo | Alle NAS-jobs en UI-checks | `docs/guides/agent-build-and-bench.md:183` |
| MQTT-gegevens van een unit | `/settings.ini` van de unit; tijdelijk `.mqtt.env` (mode 600) in de runmap | Het `mqtt`-job; het wachtwoord komt niet in de runmap of de bewijs-tar | `docs/guides/agent-build-and-bench.md:224-227` |
| `CLAUDE_CODE_OAUTH_TOKEN` | GitHub-secret | Claude in GitHub Actions | `.github/workflows/claude.yml:37` |
| `GITHUB_TOKEN` | GitHub Actions | Issue aanmaken voor Copilot | `.github/workflows/trigger-copilot-agent.yml:68` |
| `COPILOT_MCP_CONTEXT7` | GitHub-secret | Context7 voor Copilot-profielen | `.github/agents/context7.agent.md:10` |
| `TUNNEL_TOKEN` | `.env` op de NAS, nooit committen | Cloudflare Tunnel van de telemetriedienst | `tools/remote-telemetry/pocketbase/compose.yaml:2`, `tools/remote-telemetry/pocketbase/compose.yaml:24-25` |
| PocketBase-leestoken (`OTGW_PB_TOKEN` of `OTGW_PB_TOKEN_FILE`) | een bestand buiten de repo en buiten `OTGW-field-data` | Ruwe batches rechtstreeks uit PocketBase; zonder token gebruikt de skill het dashboard | `.claude/skills/dl-remote-telemetry/SKILL.md:104-111` |
| Adressen van dashboard en PocketBase (`OTGW_DASH_URL`, `OTGW_PB_URL`) | eigen shellprofiel of een lokaal, ongetrackt bestand; geen sleutel, wel bewust buiten de publieke repo | `dl-remote-telemetry` | `.claude/skills/dl-remote-telemetry/SKILL.md:30-40` |

### 11.9 Afhankelijkheden en concentratierisico

De integraties liggen in drie ringen. De binnenste ring, de Windows-werkplek, draagt alles wat met Discord, `gh`, de webhook, de privé-submodules en de bewijsmap te maken heeft. Ring 2 draagt sinds 2026-11-21 alle metingen, de bench-broker en de browserchecks. Ring 3 is in december zwaarder geworden: GitHub Pages levert de upgrade aan gebruikers, en een NAS van de maintainer ontvangt de telemetrie. Of dat dezelfde NAS is als die van de bench, is niet gevonden in de repo.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  classDef risk fill:#ffffff,stroke:#b42318,color:#151a1f,stroke-dasharray:4 3

  subgraph R1["Ring 1: one Windows workstation"]
    S["Claude Code sessions<br/>coordinator, developers, bench tester, comms"]:::agent
    J["Discord MCP java process<br/>supervisor, scheduled task"]:::bot
    T["Bot token, webhook URL, gh login"]:::risk
    L["Post ledger, watermarks<br/>OTGW-field-data evidence"]:::risk
    B["Build wrappers<br/>machine-wide build lock"]:::gate
  end
  subgraph R2["Ring 2: bench LAN"]
    N["Bench NAS<br/>bench jobs, bench broker, Chromium"]:::store
    U["Bench units"]:::store
    H["Home Assistant rig<br/>production HA for one test only"]:::store
  end
  subgraph R3["Ring 3: internet"]
    D["Discord"]:::ext
    G["GitHub repo, issues, releases"]:::ext
    P["Private repos<br/>sat-decisions, other-projects"]:::risk
    CI["GitHub Actions<br/>gates, Claude, Copilot"]:::agent
    X["Tweakers, otgw.tclcode.com<br/>Alexwijn SAT releases"]:::ext
    R["Registries<br/>pioarduino, PyPI, npm"]:::ext
    GP["GitHub Pages<br/>upgrade manifest, language packs, fonts"]:::ship
    TEL["Remote telemetry service<br/>maintainer NAS behind Cloudflare"]:::risk
  end

  S --> J
  T --> J
  J <--> D
  S <--> G
  P -.->|"submodules"| S
  S --> L
  S --> B
  R --> B
  S -->|"ssh"| N
  N <--> U
  N -->|"run tar"| L
  S <-->|"OTA, USB"| U
  S <--> H
  X -.-> S
  G --> CI
  S -->|"beta_publish.py"| GP
  TEL -->|"dl-remote-telemetry"| L
```

| Afhankelijkheid | Wat er stilvalt als ze wegvalt | Opvang in de repo | Bron |
|---|---|---|---|
| Het Java-proces van de Discord-MCP | Alle Discord-bewaking, DM's aan Robert, aankondigingen, meldingen aan aanvragers en aan Sergeant D | Supervisor controleert poort 8085 elke 30 s en herstart na 4 mislukte checks; een sessie die tijdens de storing startte heeft `/mcp` nodig; de beta-flow heeft een REST-terugval. Het autostartpad is op 2026-11-18 na twee echte reboots bevestigd (TASK-1793 Done) | `docs/guides/discord-mcp-server.md:13`, `docs/guides/discord-mcp-server.md:74-84`, `.claude/skills/beta-release-2x/SKILL.md:452-455`, `backlog/tasks/task-1793 - Discord-MCP-server-robust-autostart-supervisor-scheduled-task-SessionStart-hook.md:38` |
| Eén bot-token, één proces | Een tweede machine kan niet meekijken zolang de eerste draait | Named mutex in de supervisor; op een tweede machine eerst de server op de eerste stoppen | `docs/guides/discord-mcp-server.md:13-22`, `docs/guides/second-machine-setup.md:39-40` |
| Webhook-URL en post-ledger buiten de repo | Geen alpha-zip naar testers; het ledger is machinegebonden | Geen; het script moet in Git Bash draaien, omdat WSL geen `LOCALAPPDATA` heeft | `scripts/discord-post-build.sh:9-21`, `docs/guides/second-machine-setup.md:30-31`, `.claude/skills/implement-next-task/SKILL.md:281-282` |
| `gh`-login van de maintainer | GitHub-sweep, commentaar, releases, de Pages-push en `scripts/beta_publish.py` | Geen gevonden in de repo | `.claude/skills/implement-next-task/SKILL.md:56`, `scripts/beta_publish.py:8` |
| Privé-repo `OTGW-sat-decisions` | De hoogste SAT-bron ontbreekt: Phase 0 stap 3 van `/backlog_discord` grept in een bestand dat zonder submodule niet bestaat; in CI en in deze checkout is het register niet beschikbaar | De registerscripts melden "not checked out" en slaan over, de registertest slaat zichzelf over; wat een sessie zonder submodule met een SAT-vraag doet, zegt de regel niet | `.gitmodules:10-13`, `.claude/commands/backlog_discord.md:33`, `.claude/rules/sat-ground-truth.md:12`, `scripts/sat_corrections_index.py:159`, `scripts/sat_open_questions.py:191`, `tests/test_sat_corrections_index.py:27` |
| Submodule `other-projects` | De 5.1.0-snapshot van Alex Wijns SAT, de AFS v1.1f en de referentiecode ontbreken (in CI en in deze checkout) | CI slaat de submodule bewust over; oudere SAT-citaten zijn te controleren in de upstream-clone naast de repo | `.github/workflows/build.yml:43-50`, `.gitmodules:7-9`, `.claude/rules/sat-ground-truth.md:15` |
| NAS van de bench | Geen meting, geen soak, geen UI-check, geen bench-broker; daarmee ook geen beta, want die vraagt een soak van 60 minuten met MQTT verbonden | Jobs overleven een herstart van de laptop; de tools staan in `scripts/nas-bench/` en zijn opnieuw uit te rollen. Een terugval naar meten op de laptop is niet beschreven | `docs/guides/agent-build-and-bench.md:181-190`, `.claude/skills/beta-release-2x/SKILL.md:53-65` |
| Bench-units en hun adressen | Geen flash, geen bench-bewijs, geen beta-soak | Units terugvinden via het ARP-overzicht van de router; de build- en benchgids noemt de adressen intussen wel, de tweede-machinegids verwijst nog naar het sessiegeheugen (S11.17) | `docs/guides/second-machine-setup.md:42-46`, `docs/guides/agent-build-and-bench.md:219-223` |
| `OTGW-field-data` buiten de repo | Bewijs waar ADR's, taken en de gidsen naar verwijzen is niet na te lezen. Sinds 2026-11-29 staan hier ook de buildledgers, en zonder ledgerregels weigert de publicatie | Geen back-up gevonden in de repo; een NAS-run krijgt wel `SHA256SUMS` mee, en een ledger gaat 7 dagen na publicatie naar een archiefmap in dezelfde map | `docs/guides/agent-build-and-bench.md:63-76`, `docs/guides/agent-build-and-bench.md:251-255`, `.claude/skills/beta-release-2x/SKILL.md:274`, `.claude/skills/beta-release-2x/SKILL.md:388` |
| GitHub Pages (nieuw 2026-12) | Geen upgrade met één klik, geen herstel van webbestanden, geen Italiaans pakket. Loopt `channels.json` achter, dan krijgen units te horen dat er niets nieuws is | De handmatige route met de zip blijft bestaan; `scripts/check_pages_release.py` toetst na elke publicatie; de lettertypen vallen terug op systeemletters | `docs/adr/ADR-321-one-click-upgrade-from-github-the-browser-fetches-a-release-manifest-and-binaries-from-github-pages-verifies-sha256-and-feeds-the-existing-update-flow-amends-adr-262.md:104-118`, `.claude/skills/beta-release-2x/SKILL.md:317-319`, `docs/adr/ADR-361-the-web-ui-fonts-load-from-the-otgw-site-with-the-system-fonts-as-fallback-amends-adr-318-and-adr-362.md:96-99` |
| Remote-telemetry-dienst (nieuw 2026-12) | Geen veldgegevens van echte huizen, en dus geen bewijs boven 60 minuten; op de server is alles na 30 dagen weg | Gateways bufferen in PSRAM en sturen later na, naar schatting 2,8 tot 5,2 uur; de lokale bundel van `dl-remote-telemetry` kan de enige kopie zijn | `docs/guides/remote-telemetry.md:94`, `.claude/skills/dl-remote-telemetry/SKILL.md:14-15`, `.claude/skills/beta-release-2x/SKILL.md:85-88` |
| Lokale build | Geen alpha- of beta-artefact: `dev` heeft geen release-CI | CI compileert `esp32-combo` wel bij elke push naar `dev` die niet alleen docs raakt, maar publiceert niets | `CLAUDE.md:79`, `.github/workflows/build.yml:9-27` |
| Externe downloads (platformzip, bibliotheken, Python, container-images) | Een schone build op een nieuwe machine of in CI; een nieuwe NAS-image | Vaste versies in `platformio.ini`, `requirements-build.txt` en de Chromium-Dockerfile; `eclipse-mosquitto` staat op `latest`; geen lokale spiegel gevonden in de repo | `platformio.ini:110-115`, `requirements-build.txt:3-4`, `scripts/nas-bench/chromium/Dockerfile:5-6`, `scripts/nas-bench/bench.sh:27` |
| Claude Code en de Anthropic-modeldienst | Alle lokale sessies, subagents en het advisor-tool; de cyclus stopt bij een rate limit of toolfout | Geen; de skill stopt. Account, plan en limieten staan niet in de repo | `.claude/skills/implement-next-task/SKILL.md:292-297` |

Wat zonder de werkplek blijft draaien: de workflows in GitHub Actions, dus de build- en evaluate-poorten, ADR-governance, de dependency-scan, de Claude-review en de Copilot-trigger (`.github/workflows/build.yml:18-37`, `.github/workflows/claude-code-review.yml:28-47`, `.github/workflows/trigger-copilot-agent.yml:59-68`), en de jobs die al op de NAS lopen. Wat stilvalt: elk contact met testers en met Sergeant D, elke DM-beslissing van Robert, elke flash en elke publicatie. De handleiding voor een tweede machine bestaat (`docs/guides/second-machine-setup.md:20-46`), maar draagt het token, de webhook-URL, het ledger, de toegang tot de privé-repo's en de bewijsmap niet over: die staan buiten de repo. Zonder de werkplek blijven ook GitHub Pages en de telemetriedienst bereikbaar voor gebruikers en gateways. Het concentratierisico is in december niet kleiner geworden: de buildledgers, die elke publicatie bewaken, staan ook alleen in `OTGW-field-data` op de werkplek, en de telemetrie hangt aan één thuisserver.

### 11.10 Spanningen

Verwijzingen naar andere hoofdstukken zijn op onderwerp, niet op nummer. Van de 22 spanningen van 2026-11-29 is S11.11 opgelost en zijn S11.2, S11.3, S11.14, S11.16 en S11.19 deels opgelost; S11.23 t/m S11.27 zijn nieuw.

| # | Spanning | Citaten | Leidend |
|---|---|---|---|
| S11.1 | Twee Tweakers-topics: de agent bewaakt `rss/list_messages/1653967`, de Nederlandse handleiding noemt `forum/list_messages/1754099` als communityforum | `.claude/commands/check_otgw_issues.md:31`; `docs/manuals/nl/h10-bijlagen.md:233` | onbeslist, vraag aan Robert |
| S11.2 | Herkomst van `DISCORD_TOKEN`: `/backlog_discord` zegt "injected via MCP config", de servergids zegt dat de supervisor hem uit de Windows-gebruikersomgeving haalt. In `/check_otgw_issues` is de zin op 2026-12-16 verdwenen (zie ook hoofdstuk 6) | `.claude/commands/backlog_discord.md:47`; `docs/guides/discord-mcp-server.md:13` | de servergids (nieuwer) |
| S11.3 | `/check_otgw_issues` roept `read_messages` aan met `limit=25`; de gids documenteert `channelId` en `count`, en `/backlog_discord` gebruikt `count`. De niet-bestaande `after`-parameter is op 2026-12-16 vervangen door zelf filteren (zie ook hoofdstuk 6) | `.claude/commands/check_otgw_issues.md:20`; `.claude/commands/check_otgw_issues.md:29`; `docs/guides/discord-mcp-server.md:28`; `.claude/commands/backlog_discord.md:42` | de servergids (tooldefinitie) |
| S11.4 | De servergids noemt de vier supportkanalen alleen "Read by `/check_otgw_issues`", terwijl de releaseflows er posten, aanvragers er sinds 2026-11-27 een melding krijgen en `#nederlandse-ondersteuning` een eigen taalregel heeft; de tabel noemt ook de SAT-post in `#dev-sat-mqtt` niet, en `.claude/rules/discord.md` laat `#alpha-testing` weg uit de omschrijving van de MCP | `docs/guides/discord-mcp-server.md:43-47`; `.claude/skills/release-2x/SKILL.md:217-230`; `.claude/skills/beta-release-2x/SKILL.md:483-484`; `CLAUDE.md:28`; `.claude/rules/discord.md:12`; `docs/guides/discord-mcp-server.md:42` | de release-skills en `CLAUDE.md` |
| S11.5 | `.claude/.vscode/mcp.json` (getrackt, hoewel `.gitignore` het uitsluit) configureert nog `npx mcp-discord` en de backlog-MCP; `RELEASE_PROCESS.md` gebruikt de oude toolnaam `mcp__discord__discord_send` | `.claude/.vscode/mcp.json:10-26`; `.gitignore:48`; `docs/process/RELEASE_PROCESS.md:301`; `docs/guides/discord-mcp-server.md:17` | de servergids en `CLAUDE.md:20` |
| S11.6 | TASK-1313 legde vast dat de bot-REST-route door de auto-mode-classifier werd geblokkeerd; de beta-skill staat dezelfde route later toe als terugval, en de tijdregel van 2026-11-26 leunt op een REST read-back | `backlog/archive/tasks/task-1313 - Post-the-combo-flash-zip-to-alpha-testing-via-webhook-after-each-build.md:32`; `.claude/skills/beta-release-2x/SKILL.md:452-455`; `.claude/rules/discord.md:37` | de beta-skill en `.claude/rules/discord.md` (later) |
| S11.7 | `analyze-capture` noemt de MCP-tool `get_attachment`, die niet in de tooltabel van de gids staat | `.claude/skills/analyze-capture/SKILL.md:16`; `docs/guides/discord-mcp-server.md:26-31` | onbeslist; de gids noemt alleen de meestgebruikte tools |
| S11.8 | De web-sessiehook noemt `arduino.esp8266.com` als downloadhost en roept `build.py` direct aan, terwijl `dev` alleen ESP32-S3 bouwt en alleen de wrappers zijn toegestaan (zie ook hoofdstuk 8) | `.claude/hooks/session-start-build-toolchain.sh:6-10`; `.claude/hooks/session-start-build-toolchain.sh:48`; `CLAUDE.md:17`; `CLAUDE.md:63` | `CLAUDE.md` |
| S11.9 | `/beta-release-2x` beschrijft `build.yml` als alleen-PR; de workflow draait sinds TASK-1626 ook op pushes naar `dev` (zie ook hoofdstuk 7) | `.claude/skills/beta-release-2x/SKILL.md:32`; `.github/workflows/build.yml:18-27` | `build.yml` (de werkelijke configuratie) |
| S11.10 | `trigger-copilot-agent.yml` zegt in commentaar en stapnaam dat het issue aan Copilot wordt toegewezen; de code maakt alleen een issue met label `copilot` (zie ook hoofdstuk 5) | `.github/workflows/trigger-copilot-agent.yml:9-11`; `.github/workflows/trigger-copilot-agent.yml:66` | de code |
| S11.11 | De kernregel "No HTTPS or WSS" tegenover ADR-218, en een verzamelpunt dat als bestaand beschreven werd zonder dat er iets gedraaid had | `CLAUDE.md:24`: "No inbound HTTPS or WSS, and outbound TLS only on boards with PSRAM (ADR-218)"; `tools/remote-telemetry/pocketbase/README.md:178-183` | **Opgelost (2026-12-03, commit `5cd6033dc`)**: de kernregel volgt ADR-218, en de dienst is in gebruik. Rest: `.claude/rules/firmware-coding.md:37` heet nog "HTTP/WS only, never add HTTPS/WSS", en `CLAUDE.md:45` noemt "no HTTPS" als grens |
| S11.12 | `CLAUDE.md` maakt `otgw-bench-tester` de enige flasher, maar in `.claude/agents/` staat alleen `otgw-device-verify.md` (zie ook hoofdstuk 5 en 7) | `CLAUDE.md:23`; `.claude/agents/otgw-device-verify.md:3` | `CLAUDE.md` (de rol); de definitie staat buiten de repo |
| S11.13 | `docs/process/directive-changelog.md` mist de matrixregel (2026-11-11), de verhuizing van het register, de NAS-metingen, de taalregel voor `#nederlandse-ondersteuning` en de meldingen aan aanvragers, en van december ook de Pages-toestemming, de vertrektijden, de soakgrens van 60 minuten en de rechtstreekse bench-aanvraag; `/check_otgw_issues` noemt de matrix sinds 2026-12-16 wel, `/backlog_discord` niet; onder "Directives in force" staat bovendien nog "Open questions go to Robert interactively", terwijl de DM-route sinds 2026-11-12 geldt en DM sinds 2026-11-26 de standaard is | `.claude/rules/discord.md:26`; `docs/process/directive-changelog.md:10-35`; `docs/process/directive-changelog.md:26`; `CLAUDE.md:19`; `CLAUDE.md:44`; `.claude/rules/sat-ground-truth.md:12`; `docs/guides/agent-build-and-bench.md:181`; `CLAUDE.md:28`; `.claude/skills/beta-release-2x/SKILL.md:483`; `.claude/skills/beta-release-2x/SKILL.md:54-61`; `.claude/skills/beta-release-2x/SKILL.md:85-88`; `.claude/skills/beta-release-2x/SKILL.md:317-322`; `docs/guides/agent-build-and-bench.md:122` | de regel- en skillbestanden |
| S11.14 | De drie watermerkbestanden zijn getrackt hoewel `.gitignore` ze uitsluit, en staan sinds 2026-11-14 stil. Het gevolg is kleiner: een stempel ouder dan 3 dagen telt sinds 2026-12-16 als 3 dagen (zie ook hoofdstuk 6) | `.gitignore:74-78`; `.claude/commands/check_otgw_issues.md:19` | onbeslist, vraag aan Robert |
| S11.15 | De bench-tester beheert de units "on the laptop" en de NAS-sectie spreekt van "the laptop"; de tweede-machinegids en de servergids spreken van de werkplek van de maintainer. Of dat dezelfde machine is, is niet gevonden in de repo | `CLAUDE.md:23`; `docs/guides/agent-build-and-bench.md:183-185`; `docs/guides/second-machine-setup.md:44-45`; `docs/guides/discord-mcp-server.md:12` | onbeslist, vraag aan Robert |
| S11.16 | Twee beschrijvingen van `otgw-bench-mqtt`. De tegenspraak tussen een vaste container en een broker per run is opgelost (Robert, 2026-12-11: vast, met eigenaar en controle). Wat blijft: het commentaar in `bench.sh` en `mqttcfg.py` zegt dat Robert op 2026-11-21 de Home Assistant-broker koos, terwijl de gids zegt dat hij die dag de NAS-broker koos | `docs/guides/agent-build-and-bench.md:167`; `docs/guides/agent-build-and-bench.md:219-228`; `.claude/skills/beta-release-2x/SKILL.md:268`; `scripts/nas-bench/bench.sh:22`; `scripts/nas-bench/mqttcfg.py:4` | de gids |
| S11.17 | De tweede-machinegids zegt dat bench-units en adressen niet in de repo staan; de build- en benchgids en de device-verify-agent noemen ze wel | `docs/guides/second-machine-setup.md:44-46`; `docs/guides/agent-build-and-bench.md:183`; `docs/guides/agent-build-and-bench.md:219-223`; `.claude/agents/otgw-device-verify.md:11` | `docs/guides/agent-build-and-bench.md` (recenter) |
| S11.18 | De tweede bench-unit (zonder USB) heeft per ADR andere hardware (OT-Direct, OTGW32 zonder PSRAM, OTGW Classic met S3-module zonder PSRAM); de gids noemt sinds december de vaste OTGW32-unit onder een nieuw én een oud adres, wat wijst op dezelfde unit, maar de unit in de device-verify-agent heeft weer een ander adres | `docs/adr/ADR-211-skip-the-wifi-config-portal-on-the-boot-after-a-wifi-supervisor-restart.md:227`; `docs/adr/ADR-225-raise-the-esp32-s3-ipc-task-stack-to-1280-b-by-linking-our-own-copy-of-the-idf-esp-ipc-c.md:74`; `docs/adr/ADR-258-a-wifi-probe-that-cannot-run-for-lack-of-memory-counts-as-dead-when-the-largest-free-block-is-under-4-kb.md:71`; `docs/guides/agent-build-and-bench.md:223`; `.claude/agents/otgw-device-verify.md:11` | onbeslist, vraag aan de bench-tester |
| S11.19 | Bestanden die achterlopen op de SAT-rangorde. `analyze-capture` is hersteld en volgt nu de rangorde. Niet hersteld: `/backlog_discord` vraagt nog een vergelijking met thermo-nova, `MQTT_API_CONTRACT.md` verwijst naar de map `other-projects/SAT-releases-thermo-nova/`, `firmware-sat-spec.md` noemt thermo-nova de grondwaarheid en de titel van `thermo-nova-spec.md` zegt "ground truth" | `.claude/skills/analyze-capture/SKILL.md:62-65`; `.claude/commands/backlog_discord.md:20`; `docs/guides/MQTT_API_CONTRACT.md:488`; `docs/sat/firmware-sat-spec.md:8`; `docs/sat/thermo-nova-spec.md:1`; `.claude/rules/sat-ground-truth.md:10-15` | `.claude/rules/sat-ground-truth.md` en ADR-329 (2026-12-07) |
| S11.20 | De stille lancering van OTGW32 (geen Discord-aankondiging van de hardware) staat in `.claude/rules/discord.md` en de servergids, maar niet in het AGENT-CORE-blok dat Codex en Copilot lezen; dat blok zegt alleen "may be named in public", hoewel de directive-changelog de stille lancering juist in de Discord-regel van dat blok plaatst | `CLAUDE.md:28`; `AGENTS.md:23`; `.claude/rules/discord.md:5`; `docs/guides/discord-mcp-server.md:70`; `docs/process/directive-changelog.md:34` | beide gelden; de beperking is de latere directive van dezelfde dag (2026-11-27) |
| S11.21 | De melding aan een aanvrager gaat "in English", ook op de plek waar hij vroeg; de servergids zegt eveneens "Answer in English". Sinds 2026-11-21 geldt in `#nederlandse-ondersteuning` altijd Nederlands | `.claude/skills/beta-release-2x/SKILL.md:483`; `.claude/skills/release-2x/SKILL.md:229`; `docs/guides/discord-mcp-server.md:62`; `CLAUDE.md:28` | `CLAUDE.md` (AGENT-CORE, later en algemener) |
| S11.22 | `/update-docs-2x` staat het noemen van de OTGW32 in README, handleidingen en release-notes toe, maar zijn controlestap eist in release-modus nog nul treffers voor "otgw32" in `README.md` en de release-notes (zie ook hoofdstuk 7) | `.claude/skills/update-docs-2x/SKILL.md:41-44`; `.claude/skills/update-docs-2x/SKILL.md:282`; `CLAUDE.md:28` | `CLAUDE.md` en de regel in de skill zelf; de grepcontrole is een rest |
| S11.23 (nieuw) | Elke publieke beta hoort Pages bij te werken, maar op de avond van beta.706 noemde de live `channels.json` nog beta.694. Units op een oudere beta krijgen beta.706 dan niet aangeboden, hetzelfde als bij beta.574 en beta.581. De skill meldt dat bij beta.706 ook de losse capture-tools ontbraken en verwijst voor de volgende keer naar `scripts/beta_publish.py`. Of dit een vergeten stap, een bewuste `--no-pages` of een stap die nog volgde was, is niet gevonden in de repo | `.claude/skills/beta-release-2x/SKILL.md:317-322`; `.claude/skills/beta-release-2x/SKILL.md:514`; `origin/gh-pages:channels.json` (commit `7017ae8f2`) | de staande opdracht van 2026-12-10; navragen bij de coördinator |
| S11.24 (nieuw) | De telemetriegids zegt onderaan dat ADR-315 en ADR-317 Proposed zijn en niet in de code zitten; beide zijn Accepted, en dezelfde gids beschrijft hun gedrag hogerop als bestaand | `docs/guides/remote-telemetry.md:125-130`; `docs/guides/remote-telemetry.md:94`; `docs/adr/ADR-315-one-psram-ring-is-the-only-remote-telemetry-outage-buffer-the-uploader-and-the-local-download-read-it-amends-adr-268-and-adr-302.md:4`; `docs/adr/ADR-317-a-paused-or-blocked-remote-telemetry-gateway-backs-off-to-at-most-15-minutes-and-the-maintainer-can-stop-and-resume-one-gateway-amends-adr-299.md:4` | de ADR's |
| S11.25 (nieuw) | De README van de telemetrietools zegt "The firmware does not send anything yet", en die van PocketBase noemt de functie "on hold" en alleen proefsoftware als afzender, terwijl de functie sinds beta.522 in de publieke firmware zit | `tools/remote-telemetry/README.md:3-4`; `tools/remote-telemetry/pocketbase/README.md:3-4`; `docs/releases/RELEASE_NOTES_2.0.0-beta.522.md:54-64` | de release-notes en `docs/guides/remote-telemetry.md` |
| S11.26 (nieuw) | `ds-tokens.css` zegt in de kop dat er geen webfonts via een CDN zijn en dat alles vanuit `/fonts/` van het apparaat komt; 24 regels lager laadt het de lettertypen van de OTGW-site | `src/OTGW-firmware/data/ds-tokens.css:5`; `src/OTGW-firmware/data/ds-tokens.css:29-41`; `docs/adr/ADR-361-the-web-ui-fonts-load-from-the-otgw-site-with-the-system-fonts-as-fallback-amends-adr-318-and-adr-362.md:93-97` | ADR-361 en de code |
| S11.27 (nieuw) | De beta-skill zegt "No soak waiver" en dat het script 60 minuten eist en niets anders; sinds 2026-12-21 kent `beta_publish.py` `--soak-waiver`, en dezelfde skill beschrijft die (zie ook hoofdstuk 7) | `.claude/skills/beta-release-2x/SKILL.md:88`; `.claude/skills/beta-release-2x/SKILL.md:97`; `.claude/skills/beta-release-2x/SKILL.md:382`; `scripts/beta_publish.py:1114-1116` | de code, met Roberts letterlijke woorden als voorwaarde |

S11.11 verwees eerder naar ADR-218 als Proposed; die ADR is op 2026-11-26 geaccepteerd en sinds 2026-12-03 staat hij in de kernregel (`docs/adr/ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md:4-5`).

> **Voor de plaat:** dit hoofdstuk heeft geen eigen zone op plaat A; het staat op drie plekken. De kanalen zijn de gestippelde tegels van zone "CHANNELS": Tweakers alleen met een gestippelde pijl naar de waakvlam, de Discord-kanalen, GitHub en de DM in twee richtingen, met twee nieuwe dunne uitgaande pijlen "notice to requester" en "SAT summary to Sergeant D". In zone "EXTERNAL KNOWLEDGE" verdwijnt de badge "thermo-nova": er komt een kluisje "private SAT register" bovenaan en een badge "Alex Wijn SAT 5.x, reference" onderaan, naast "OpenTherm matrix", "OpenTherm spec" en "toolchains". Naast de bench-units staat één leigrijze tegel "NAS: bench jobs, broker, Chromium" met een dunne pijl naar een map "evidence, outside repo". Nieuw in december zijn een groene tegel "GitHub Pages: upgrade manifest, language packs" naast GitHub Releases, met een dunne pijl naar de browser van de gebruiker, en een leigrijze tegel "Remote telemetry, opt-in" met een gestippelde pijl naar de map met bewijs. Wie het concentratierisico wil tonen, tekent één dunne gestippelde leigrijze contour om de waakvlam en de bench-tester met het label "one workstation", zonder nieuwe kleur of nieuw icoon.

---

## 12. Cijfers

Gemeten op 2026-12-21 op `dev` @ `d7b640337` (firmware 2.0.0-beta.706), naast de waarden van de vorige peildatum 2026-11-29 (`dev` @ `0243dfbfc`, beta.503). Elke rij noemt de meetwijze. In 22 dagen kwamen er 1.984 commits, 16 publieke 2.x-beta's, 48 ADR-bestanden en 474 taakbestanden bij. Deze meting gebruikte een volledige clone, dus geen shallow grens zoals in de vorige ronde. Nieuw is dat de publicatietijden bij GitHub zijn opgehaald; dat maakt voor het eerst zichtbaar of het publicatievenster is gevolgd (S12.6).

### 12.1 De meettabel

Afkorting in de tabel: `R` is het bereik `0243dfbfc..d7b640337`.

**Firmware, commits en releases**

| Meetpunt | 2026-12-21 | 2026-11-29 | Meetwijze / bron |
|---|---|---|---|
| Firmwareversie op `dev` | 2.0.0-beta.706 | 2.0.0-beta.503 | `src/OTGW-firmware/version.h:10` |
| Prerelease-bumps op de hoofdlijn | 172 commits; drukste dag 2026-12-12 met 20 | 163 (zelfde meetwijze, vorige periode) | `git log --first-parent -G"_VERSION_PRERELEASE" R -- src/OTGW-firmware/version.h`; met alle samengevoegde lanes erbij 253 |
| Commits op `dev` | 1.984: 1.914 zonder merges, 70 merges; drukste dag 2026-12-11 (202) | 1.351: 1.312 en 39 | `git rev-list --count [--no-merges\|--merges] R`; `git log --format=%ad --date=short` |
| Co-auteurs in die commits | Sonnet-familie 1.285, Opus-familie 562, Fable-familie 19, geen trailer 48; 7 commits noemen ook een mens | Opus 879, Sonnet 421, geen 12 | trailer `Co-Authored-By` per commit |
| Commitlabels | 294 met `[no-task]`, 7 met `[no-src]`; 567 verschillende `TASK-NNN`-nummers | 322, 78 en 339 | `git log --no-merges --format=%s R` |
| Publieke 2.x-beta's | 16 nieuw, `v2.0.0-beta.504` tot en met `v2.0.0-beta.706`; 63 in totaal. 1.x: `v1.7.11` en `v1.8.0-beta.1` | 19 nieuw, 47 in totaal | `git tag -l 'v2.0.0-beta.*'`; `git for-each-ref refs/tags` |
| Tussenpoos tussen publieke 2.x-beta's | kortste 3 uur 9 (beta.581 naar beta.584); langste bijna 4 dagen | twee keer korter dan 3 uur | publicatietijd via `gh api repos/.../releases`; zie S12.6 |
| Stabiele 2.0.0 | niet uitgebracht; TASK-1740 staat op To Do | idem | geen tag `v2.0.0` |
| Release-notesbestanden voor 2.x-beta's | 53 | 38 | `ls docs/releases/RELEASE_NOTES_2.0.0-beta.*.md` |

**Backlog**

| Meetpunt | 2026-12-21 | 2026-11-29 | Meetwijze / bron |
|---|---|---|---|
| Actieve taken | 1.237: 928 Done, 246 To Do, 38 In Progress, 25 In Review | 768: 584, 152, 31, 1 | eerste regel `status:` in `backlog/tasks/*.md` |
| Taakbestanden in de periode | 474 toegevoegd, 141 gewijzigd, 3 verwijderd, 1 hernoemd | 290 toegevoegd, 101 gewijzigd | `git diff --name-status R -- backlog/tasks` |
| Hoogste taaknummer | TASK-3652 | TASK-3170 | bestandsnamen, gesorteerd |
| Subtaken en prioriteit | 75 subtaken; 335 high, 397 medium, 338 low, 167 zonder | 50; 207, 234, 230, 97 | bestandsnaam `task-N.M`; eerste regel `priority:` |
| Taken met `needs-maintainer-ok` | 32: 18 To Do, 1 In Progress, 13 Done | 15 | labelregel in de frontmatter |
| Gearchiveerde taken | 1.331 | 1.324 | `ls backlog/archive/tasks` |
| Dubbele taak-ID's | 0 | 0 | `id:`-regels door `uniq -d` |

**ADR's**

| Meetpunt | 2026-12-21 | 2026-11-29 | Meetwijze / bron |
|---|---|---|---|
| ADR-bestanden | 337, tot en met ADR-364; 27 nummers ontbreken (227, 269-289, 314, 339, 348, 349, 351) | 289, tot en met ADR-311 | `ls docs/adr/ADR-[0-9]*.md` |
| Statussen (frontmatter) | 273 Accepted, 52 Superseded, 5 Proposed, 5 Rejected, 2 Amended | 228, 48, 8, 3, 2 | eerste regel `status:`; zie S12.1 |
| Nieuwe ADR's | 48: 41 Accepted, 4 Proposed, 2 Rejected, 1 Superseded; geen ervan binding | 44 | `git diff --name-status --diff-filter=A R` |
| Binding ADR's | ongewijzigd: 12 met `binding: true`, waarvan 10 Accepted en 2 Superseded (122, 124) | hetzelfde | `grep -l '^binding: true'` |
| ADR's met een Enforcement-sectie | ongewijzigd: 62, waarvan 43 met een JSON-blok (27 declaratief, 17 met `llm_judge`, 7 met beide) | hetzelfde | eerste JSON-blok per sectie geparsed |

**Poorten en tests**

| Meetpunt | 2026-12-21 | 2026-11-29 | Meetwijze / bron |
|---|---|---|---|
| Checks in `evaluate.py` | 47 checkfuncties, 30 resultaatcategorieën, 4.231 regels | 43, 28 en 4.041 | `grep -c 'def check_' evaluate.py` |
| Uitslag `evaluate.py --quick` | 117 resultaten: 108 PASS, 1 WARN, 0 FAIL, 8 INFO. De WARN is de ontbrekende SAT-referentiekopie in deze checkout | 97: 90 PASS, 0 WARN, 0 FAIL, 7 INFO | gedraaid op `d7b640337` |
| Python-testbestanden | 599; CI draait `tests/test_adr_governance.py` bij naam | 380 | `ls tests/test_*.py`; `.github/workflows/adr-governance.yml:59-60` |
| Web UI-tests | 183 | 120 | `git ls-files tests/webui` |
| Host-harnassen | 39 C++-harnassen en 34 Python-drivers; `scripts/host_cpp_sweep.py` draait ze sinds 2026-12-20 één voor één in WSL | 40 en 35 | `ls test/host/test_*` |
| Git-hooks | 4 hooks met 15 controles, waarvan 2 alleen waarschuwen en 1 standaard uitstaat | 4 hooks, 8 controles | §8.4 |
| Claude Code-hooks | ongewijzigd: 10 registraties, 3 scripts | hetzelfde | `.claude/settings.json`; `.claude/hooks/` |
| GitHub-workflows | 9; nieuw is `push-hygiene.yml` | 8 | `ls .github/workflows/*.yml` |

**Werkplaats en kennisbank**

| Meetpunt | 2026-12-21 | 2026-11-29 | Meetwijze / bron |
|---|---|---|---|
| Skills / commands / subagents | 12 / 2 / 1; nieuw is `dl-remote-telemetry` | 11 / 2 / 1 | `.claude/` |
| Regels in de instructiebestanden | `CLAUDE.md` 87 plus 298 in `.claude/rules/`; `AGENTS.md` 922; Copilot-instructies 1.490 | 193 plus 297; 944; 1.489 | `wc -l` |
| Directives in de changelog | 24 geldend, 12 vervangen | 23 en 11 | tabelrijen in `docs/process/directive-changelog.md` |
| Scripts | 104 direct onder `scripts/`, 197 recursief | 76 en 168 | `git ls-tree HEAD scripts/`; `git ls-files scripts` |
| Codegraaf | ongewijzigd: 1.628 nodes, rapport van 2026-07-26 | hetzelfde | `graphify-out/GRAPH_REPORT.md:1`, `:8` |
| OpenWolf-buglog | 259 entries, 250 unieke id's | 224 en 219 | `.wolf/buglog.json` |
| C4-documenten | 20, waarvan 13 gewijzigd | 20 | `git diff --name-status R -- docs/c4` |
| Worktrees op de werkplek (nieuw meetpunt) | 76, waarvan 18 zonder branch | niet gemeten | `git worktree list` op de laptop |

### 12.2 Niet meer meetbaar: het SAT-register

Het register en de vragenwachtrij staan sinds 2026-11-21 in een privé-submodule. Tellingen van de inhoud horen niet in dit document, ook niet voor wie de submodule heeft. Wat publiek zichtbaar is: het hoogste entrynummer in een commit of bestand op `dev` ging van 563 naar 691, en 70 commits raakten de pointer. De laatste publieke telling blijft die van 2026-11-21: 450 entries, waarvan 381 van Sergeant D, 45 van de maintainer, 19 van het port-team en 5 onbekend (`git show 0c59f2db0^:docs/sat/sergeant-d-corrections.index.json`).

```mermaid
xychart-beta
  title "Highest SAT register entry number seen in public"
  x-axis ["11-15", "11-21", "11-28", "12-21"]
  y-axis "Entry number" 0 --> 750
  bar [353, 450, 563, 691]
```

### 12.3 ADR's en taken in beeld

```mermaid
pie showData
  title ADR files by frontmatter status (337)
  "Accepted" : 273
  "Superseded" : 52
  "Proposed" : 5
  "Rejected" : 5
  "Amended" : 2
```

```mermaid
pie showData
  title Active backlog tasks by status (1237)
  "Done" : 928
  "To Do" : 246
  "In Progress" : 38
  "In Review" : 25
```

De vijf Proposed ADR's zijn ADR-267, 313, 354, 356 en 364; de vijf Rejected zijn ADR-142, 144, 304, 340 en 342. De map met actieve taken groeit vooral door Done-taken die niet worden gearchiveerd: 928 van de 1.237. To Do groeide met 94 in drie weken, terwijl er 344 taken meer op Done staan.

### 12.4 Tempo: prerelease-bumps per dag

```mermaid
xychart-beta
  title "Prerelease bump commits per day on the main line of dev, December 2026"
  x-axis ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21"]
  y-axis "Bump commits" 0 --> 25
  bar [16, 4, 14, 9, 1, 18, 0, 3, 11, 13, 20, 0, 0, 0, 8, 7, 11, 3, 10, 15]
```

Meetwijze: `--first-parent` op commitdatum, dus de dag waarop iets op `dev` kwam. De grafiek telt 163 commits; negen van vóór 2 december vallen buiten de as. De vorige versie telde alle lanes op auteursdatum en is daarom niet rechtstreeks te vergelijken. Het nummer steeg met 203 (503 naar 706), meer dan het aantal bumps op de hoofdlijn, omdat een samengevoegde lane meerdere bumps kan dragen. Het is een maat voor firmwarecommits, niet voor releases.

### 12.5 Groei in drie weken

| Meetpunt | 2026-11-29 | 2026-12-21 | Verschil |
|---|---|---|---|
| Prerelease-nummer | 503 | 706 | +203 |
| Publieke `v2.0.0-beta`-tags | 47 | 63 | +16 |
| Actieve taken | 768 | 1.237 | +469 |
| ADR-bestanden | 289 | 337 | +48 |
| Python-testbestanden | 380 | 599 | +219 |
| Web UI-tests | 120 | 183 | +63 |
| Scripts direct onder `scripts/` | 76 | 104 | +28 |
| Controles in de git-hooks | 8 | 15 | +7 |
| Checkfuncties in `evaluate.py` | 43 | 47 | +4 |
| Regels `CLAUDE.md` | 193 | 87 | -106 |

Twee dingen vallen op. De instructies zijn korter geworden en de controles in code talrijker: regels verhuizen van tekst naar scripts. En de modelverdeling is omgedraaid: Sonnet staat nu onder twee derde van de commits, waar dat in november Opus was. Wat dat met de kwaliteit deed, is niet gemeten.

Doorlooptijden zijn niet opnieuw gemeten: `scripts/agentic_throughput.py` leest het privé-register. De laatste meting is die van 2026-11-05 (`docs/process/agentic-throughput-2026-11-05.md`).

### 12.6 Spanningen

- **S12.1 De ADR-statustelling verschilt per bron.** Open. De frontmatter geeft 273 Accepted, 52 Superseded en 2 Amended; de gegenereerde index 276, 49, 1 en één "Superseded by adr-124" (`docs/adr/README.md:1335-1343`). Leidend is de frontmatter, die ook `scripts/adr_governance.py` leest.
- **S12.2 De codegraaf is van juli.** Open. `CLAUDE.md:87` vraagt `graphify update src` na een wijziging in `src/`; sinds de vorige peildatum raakten 268 commits `src/` en geen enkele het getrackte rapport.
- **S12.3 De OpenWolf-buglog stond stil.** Opgelost: hij groeide van 224 naar 259 entries, met meerdere commits in december.
- **S12.4 Nummergaten zonder uitleg op `dev`.** Open. Naast de oude gaten ontbreken nu ook ADR-314, 339, 348, 349 en 351. Een verklaring is op `dev` niet gevonden.
- **S12.5 Commentaar in `scripts/run_tests.py` loopt achter.** Open: de docstring noemt de host-harnassen nog "Windows only" (`scripts/run_tests.py:4-5`), terwijl het script ze ook met g++ en in WSL kan draaien (`docs/guides/test-runner.md`).
- **S12.6 Publicatietijden en het venster.** Nu gemeten op de publicatietijd bij GitHub (lokale tijd). Drie publicaties vallen buiten 07:00 tot 22:00: beta.503 op 2026-11-28 om 22:48, beta.629 op 2026-12-12 om 22:50 en beta.637 op 2026-12-17 om 00:51. Beta.503 volgde bovendien 2 uur 32 na beta.496. Sindsdien is de regel van 3 uur steeds gehaald. Of een van de drie een benoemde uitzondering was, staat niet in de repo. Zie F35.

---

## 13. Bevindingen

Van de twintig bevindingen die op 2026-11-29 open stonden is er op 2026-12-21 één opgelost (F23), zijn er twaalf deels opgelost en staan er zeven nog open. F1-F8 blijven opgelost. Er komen acht nieuwe bij, F29-F36. Het patroon van de vorige ronde bestaat nog: een regel verandert op één plek en de afgeleide teksten volgen later of niet. Nieuw is dat twee bevindingen de bewijsketen zelf raken (F30, F31): een taak kan sinds 2026-12-17 zonder benchresultaat dicht, en de soak die niemand kon inkorten is op één dag twee keer ingekort.

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A["Snapshot 2026-11-04<br/>F1 to F8"]:::store --> C["Still solved<br/>on 2026-12-21"]:::ship
  B["Versions 2026-11-15 and 2026-11-29<br/>F9 to F28, 20 open"]:::store --> S["1 solved<br/>F23"]:::ship
  B --> P["12 partly solved"]:::gate
  B --> O["7 still open"]:::stop
  G["Changes 2026-11-29 to 2026-12-21<br/>build ledger, field rule,<br/>release train, push gates"]:::store --> H["New findings<br/>F29 to F36"]:::stop
  P --> I["Chapter 14<br/>proposals"]:::store
  O --> I
  H --> I
```

### 13.1 Wat goed werkt

| # | Wat goed werkt | Status op 2026-12-21 | Bron |
|---|---|---|---|
| W1 | Streng bewijsregime: oud tegen fix, Done alleen met bewijs uit dezelfde sessie | Nog waar als regel, en versterkt met het build ledger en de tweede lezing. De veldregel van 2026-12-17 maakt er een uitzondering op die in geen regelbestand staat (F30) | `CLAUDE.md:21-22`; `CLAUDE.md:67-71`; `docs/guides/agent-build-and-bench.md:11` |
| W2 | SAT-claims dragen een citaat; het register wordt vóór de bouw bijgewerkt | Nog waar. Een open vraag blokkeert het werk niet langer zonder limiet: na 24 uur beslist Robert of het eigen advies, vastgelegd als `SD-AUTO` | `.claude/rules/sat-ground-truth.md:10-26` |
| W3 | Eén tag per firmwarecommit maakt testerfeedback toewijsbaar | Nog waar, en nu ook bij de push en in CI gecontroleerd, omdat een rebase de commit-hooks niet draait | `CLAUDE.md:25`; `scripts/check_prerelease_bump.py`; `.github/workflows/push-hygiene.yml:3-6` |
| W4 | Het postscript weigert bij twijfel | Nog waar | `.claude/rules/discord.md:19` |
| W5 | Alle twaalf verbetertaken van 2026-11-04 zijn uitgevoerd | Nog waar | `task-1636:4`; `task-1658:4` |
| W6 | De instructies zijn korter geworden (nieuw) | `CLAUDE.md` ging van 193 naar 87 regels en van twee met de hand bijgehouden ADR-lijsten naar één zoekopdracht op de frontmatter (2026-12-11) | commits `94b5584a8`, `d6578c9db`; `CLAUDE.md:57` |
| W7 | Een incident wordt een controle (nieuw) | Zeven nieuwe controles bij commit en push, elk met een taaknummer en een aanleiding; de ADR-judge staat na ruim een half jaar weer aan, omdat is uitgezocht waarom hij traag was (TASK-3398) | `.githooks/pre-push:1-20`; `.githooks/README.md:32-50`; `.githooks/pre-commit:101-106` |

### 13.2 Bevindingen van 2026-11-04 (F1-F8): status

| # | Bevinding (2026-11-04) | Status op 2026-12-21 | Bron |
|---|---|---|---|
| F1 | Instructies lopen uiteen tussen agents | Opgelost (TASK-1625). Het kernblok staat woordelijk in drie bestanden, met drifttest. Restant: F13 | `CLAUDE.md:12-30`; `tests/test_agent_core_block.py:1-9` |
| F2 | CI ziet de hoofdlijn niet | Opgelost (TASK-1626); sinds 2026-12-16 leest ook `push-hygiene.yml` elke push naar `dev` en `lane/**`. Restant: F12 | `.github/workflows/build.yml:18-27`; `.github/workflows/push-hygiene.yml:8-13` |
| F3, F3b | De omgeving zit vast aan één werkplek; builds door hooks laten een stempel achter | Opgelost met geaccepteerd restrisico (TASK-1627, 1628, 1632). Het restrisico groeide: zie F34 | `docs/guides/second-machine-setup.md:33-37` |
| F4 | Regels groeien als lagen bij | Opgelost, en verder teruggebracht (W6). De testlimiet staat nog op 230 regels, ruim boven de huidige 87 | `tests/test_claude_md_core.py:15`, `:33` |
| F5 | SAT-register en wachtrij ongestructureerd | Opgelost; staat sinds 2026-11-21 in de privé-submodule. Gevolg: F20 | `.gitmodules:10-14` |
| F6 | Doorvoer niet gemeten | Opgelost (TASK-1633); de meting van 2026-11-05 is niet herhaald | `docs/process/agentic-throughput-2026-11-05.md:14-24` |
| F7 | Onderzoek tussen gereedschap | Opgelost (TASK-1634) | `tools/research/sat/README.md:7-9` |
| F8 | Workaround "`backlog task list` is leeg" | Opgelost (TASK-1635) | `CLAUDE.md:38` |

### 13.3 Bevindingen van 2026-11-15 (F9-F19): status

| # | Ernst | Bevinding | Status op 2026-12-21 | Bron |
|---|---|---|---|---|
| F9 | Hoog | **De praktijk is verder dan de regels**: comms-sessie, supportkanalen, `#beta-testing`, delegatie | Deels. `/check_otgw_issues` noemt sinds 2026-12-16 wie leest, plaatst, taken maakt en fixt, en heeft een antwoordprocedure voor de supportkanalen. Het kernblok kent de comms-sessie nog steeds niet, en de delegaties staan alleen in taaknotities | `.claude/commands/check_otgw_issues.md:7-17`, `:43-48`; `CLAUDE.md:18-23` |
| F10 | Hoog | **Oudere procedures volgen de harde regels niet** | Deels. `/check_otgw_issues` is herschreven: geen branch, bump, build of interactieve vraag meer. Niet gewijzigd: `/flash` bouwt met `python build.py` en flasht zelf (TASK-2962, To Do), de vertaalskill laat de agent zelf OTA-flashen, `otgw-device-verify` flasht over USB, en de Copilot-prompt bouwt met `python build.py --firmware` | `.claude/skills/flash/SKILL.md:16-20`; `.claude/skills/translate_webui_otgw-firmware/SKILL.md:65-69`; `.claude/agents/otgw-device-verify.md:3`; `.github/prompts/check-discord-issues.prompt.md:89` |
| F11 | Middel | **De directive-changelog loopt achter** | Deels, en de achterstand groeit: 24 rijen gelden, maar van de veertien directives sinds 2026-11-29 heeft er één een rij (de 24-uursregel). "Open questions go to Robert interactively" staat nog als geldend, en de rij van 2026-10-29 noemt vier compilerjobs waar zes gelden | `docs/process/directive-changelog.md:23`, `:26`, `:35`; §8.7 |
| F12 | Hoog | **Binding ADR's zonder CI-poort; drifttests niet in CI** | Deels. `adr-judge` staat sinds 2026-12-11 weer aan in pre-commit, zonder LLM. CI dekt vier van de tien geldende binding ADR's; de judge slaat zichzelf over zonder de plugin; van 599 Python-testbestanden draait CI er één bij naam | `.githooks/pre-commit:101-149`; `.github/workflows/adr-governance.yml:59-60`; hoofdstuk 10 |
| F13 | Middel | **Regels uit `.claude/rules/` bereiken Codex en Copilot niet** | Open. `AGENTS.md` schrijft nog `python build.py` voor en verbiedt HTTPS zonder onderscheid, tegen het eigen kernblok in; de Copilot-instructies noemen een PIC-functie onder een oude naam | `AGENTS.md:98`, `:122`, `:183-186`; `.github/copilot-instructions.md:98`, `:554`, `:610` |
| F14 | Middel | **Handhavingsgaten in de hooks** | Deels. De melding van de backlog-guard verwijst nu naar de CLI, en pre-push doet vijf controles in plaats van één. Nog open: een bewerking via Bash, een push naar `main` en een force-push worden door geen hook gezien, en sessies draaien in `bypassPermissions` | `.claude/hooks/backlog-mcp-guard.py:46-58`; `.githooks/pre-push:1-20`; `.claude/settings.json:8` |
| F15 | Middel | **Toestand en watermerken** | Deels. Een watermerk wordt alleen geschreven voor een bron die volledig is gelezen, maar nog vóór de triage; de drie bestanden zijn nog steeds getrackt en genegeerd tegelijk (besluit D5 niet uitgevoerd) | `.claude/commands/check_otgw_issues.md:34`; `git ls-files .claude`; `docs/plans/2026-11-20-repo-cleanup-plan.md:97` |
| F16 | Middel | **Zeggenschap bij backlog-commando's** | Open. In `#dev-sat-mqtt` mag iedereen "move", "mark done" en "assign" geven, en de maintainer wordt daar genegeerd | `.claude/commands/backlog_discord.md:21`, `:44`, `:80-81` |
| F17 | Laag | **Documentatiedrift in gidsen en profielen** | Deels. `CLAUDE.md` noemt `python build.py` niet meer als pushvoorwaarde. `second-machine-setup.md` mist de supervisor, `release-workflow.md` beschrijft een niet-bestaande `release.yml`, `RELEASE_PROCESS.md` een merge van `dev` naar `main`, en het Beast Mode-profiel zet doorzetten boven veiligheid | `docs/guides/second-machine-setup.md:33-46`; `docs/process/release-workflow.md:35`; `docs/process/RELEASE_PROCESS.md:52`; `.github/agents/gpt-5-beast-mode.agent.md:12` |
| F18 | Middel | **De ADR-kit bestaat in vier versies** | Open. `tools/adr-kit` (46 bestanden) staat er nog, en de ADR-index telt 276 Accepted en 49 Superseded waar de frontmatter 273 en 52 geeft | `git ls-files tools/adr-kit`; `docs/adr/README.md:1335-1343`; `bin/adr-judge:2`; `.claude/adr-kit-guide.md:1` |
| F19 | Middel | **Het geheugen van de werkplaats veroudert** | Deels. De buglog wordt weer bijgewerkt (259 entries, 250 unieke id's) en de Do-Not-Repeat-lijst is een eigen bestand. De hook leest de buglog nog als `{bugs: [...]}` terwijl het een lijst is, en de codegraaf is van 2026-07-26 terwijl sinds de vorige peildatum 268 commits `src/` raakten | `.wolf/hooks/pre-write.js:77-83`; `.wolf/do-not-repeat.md`; `graphify-out/GRAPH_REPORT.md:1` |

### 13.4 Bevindingen van 2026-11-29 (F20-F28): status

| # | Ernst | Bevinding | Status op 2026-12-21 | Bron |
|---|---|---|---|---|
| F20 | Hoog | **De eerste rang van de SAT-grondwaarheid is publiek niet te controleren.** Register en wachtrij staan in een privé-submodule; registertests slaan zichzelf daar over | Deels. `run_tests.py` telt en noemt overgeslagen tests sinds 2026-12-19 (TASK-3538). De twee pariteitstests vergelijken nog steeds niets; ADR-329 besluit ze in te trekken of om te hangen, en TASK-3296 staat op To Do | `tests/test_sat_corrections_index.py:24-27`; `tests/test_thermo_nova_pin.py:23`; `docs/adr/ADR-329-*.md:114`, `:118` |
| F21 | Middel | **De omkering van de SAT-grondwaarheid is niet overal doorgevoerd** | Deels. `analyze-capture` volgt de nieuwe rangorde en `sat-comparison.md` draagt een historische noot. `firmware-sat-spec.md`, zelf rang 2, noemt de thermo-nova-code nog "leading", en `/backlog_discord` vraagt nog een vergelijking met thermo-nova | `docs/sat/firmware-sat-spec.md:8`; `.claude/commands/backlog_discord.md:20`; `docs/sat/thermo-nova-spec.md:1-3` |
| F22 | Middel | **SAT-besluiten lopen op punten buiten de eigen SAT-regels om** | Open. De 24-uursregel legt een deel van de praktijk vast, maar ADR-307 is Accepted terwijl het akkoord op de afwijkingslijst volgens het ADR zelf nog geen registerentry heeft | `docs/adr/ADR-307-*.md:4`; `.claude/rules/sat-ground-truth.md:25` |
| F23 | Middel | **De kernregel "No HTTPS or WSS" stond ongenuanceerd naast twee Accepted ADR's** | **Opgelost op 2026-12-03** (commit `5cd6033dc`): geen inkomende HTTPS of WSS, uitgaande TLS alleen op borden met PSRAM. Restanten staan bij F13 en in de kop van `firmware-coding.md` | `CLAUDE.md:24`; `.claude/rules/firmware-coding.md:37` |
| F24 | Middel | **Tijden die aan Robert worden toegeschreven, kloppen niet met git** | Open. De tijden van 2026-11-25 in de beta-skill zijn niet gecorrigeerd. Het venster is een eigen bevinding geworden: F35 | `.claude/skills/beta-release-2x/SKILL.md:51-52`, `:94`, `:104`; `.claude/rules/discord.md:33-39` |
| F25 | Middel | **De release-skills dragen meerdere generaties regels tegelijk** | Open, met nieuwe voorbeelden (F31). Een docs-only release-commit is bij stap 0 verboden en later voorgeschreven; 15 van de 16 nieuwe beta-tags staan op zo'n commit. `update-docs-2x` staat OTGW32 toe en zoekt er verderop naar als fout | `.claude/skills/beta-release-2x/SKILL.md:104`, `:373`, `:428`; `.claude/skills/update-docs-2x/SKILL.md:41`, `:213-219`; S7.5 |
| F26 | Middel | **Besluiten en taakstatus lopen achter op de uitvoering** | Deels. De vijf retrotaken staan op Done, het mappingbestand van TASK-3042 bestaat en deze beschrijving landde op 2026-12-17 op `dev` (PR 707). Van het opruimplan TASK-2955 (In Progress) zijn de commits C2, C3, C5 en C8 nog niet gedaan | `docs/process/backlog-id-repair-2026-12-03.md`; commit `ad9bdac59`; `task-2955:4` |
| F27 | Laag | **Regelwijzigingen ontstaan zonder taak** | Open. 294 van de 1.914 commits dragen `[no-task]`; van de vier wijzigingen aan het kernblok noemt er één een taak | §12.1; `.githooks/commit-msg:59-103` |
| F28 | Middel | **Sessierollen bestaan als naam, niet als definitie** | Deels. `/check_otgw_issues` en de buildgids verdelen het werk over `otgw-dev`, `otgw-architect`, `otgw-bench-tester` en de comms-sessie. De definities bestaan wel, maar buiten de repo: `roles.json` op de werkplek noemt tien rollen, en `agentic-setup.md` beschrijft ze sinds 2026-12-21 per persona. Model, gereedschap en rechten zijn in de repo niet na te gaan | `.claude/commands/check_otgw_issues.md:9-15`; `docs/process/agentic-setup.md`, Laag 3 en "Bronnen" |

#### 13.4.1 Nieuwe bevindingen sinds 2026-11-29 (F29-F36)

| # | Ernst | Bevinding | Regel | Praktijk | Gevolg |
|---|---|---|---|---|---|
| F29 | Hoog | **Beta.706 staat niet in het updatekanaal** | Elke publieke beta werkt ook de Pages-branch bij, anders biedt de update in de web-UI hem niet aan; daarvoor geldt een staande toestemming en het script doet het standaard (`.claude/skills/beta-release-2x/SKILL.md:315-322`) | De release van beta.706 is gepubliceerd op 2026-12-21 om 21:18. Om 23:32 noemde `channels.json` op `gh-pages` nog beta.694, en de laatste commit op die branch was van 12:37 (`git log origin/gh-pages`, commit `7017ae8f2`). De oorzaak is niet in de repo gevonden | Een gateway met een oudere beta krijgt beta.706 niet aangeboden. Dit is de derde keer, na beta.574 en beta.581. De controle bestaat (`scripts/check_pages_release.py`), maar niets draait haar na een publicatie buiten het script om |
| F30 | Hoog | **De veldregel van 2026-12-17 staat in geen enkel regelbestand** | Done alleen met bewijs uit de sessie; een waiver bestaat uit Roberts woorden, de tekst van het criterium, het restrisico en een vervolgtaak (`CLAUDE.md:21`) | Robert noemde het op 2026-12-17 "een harde regel": gelande code in een gepubliceerde beta bewijst zich in het veld als benchresultaten uitblijven, en "Bench test = Host test", met als harde stop dat er een rood/groen-test moet zijn (`task-3480:50`). De tekst staat in 52 backlogbestanden, en niet in `CLAUDE.md`, `AGENTS.md`, `.claude/`, de gidsen of de changelog | Twee regels over hetzelfde bewijs. Een nieuwe sessie, Codex of een reviewer kent alleen de strengere; wie taken sluit gebruikt de ruimere. De regel vraagt ook niets terug uit het veld: "geen melding" telt als bewijs |
| F31 | Hoog | **De soakregel zegt drie dingen** | "No soak waiver", en het script "takes 60 min and nothing else" (`.claude/skills/beta-release-2x/SKILL.md:88`, `:97`). De bovengrens is 60 minuten, ook voor de stabiele kandidaat (`:85`) | `--soak-waiver` bestaat sinds 2026-12-21 (`scripts/beta_publish.py:179-202`). Beta.694 en beta.706 kregen die dag 15 minuten; de notes van beta.694 noemen dat "a one-time decision". `/release-2x` eist nog meer dan 24 uur (`.claude/skills/release-2x/SKILL.md:59-64`) | Bij 15 minuten draait het uurblok na 3600 s niet, de reden waarom 60 minuten het minimum was (`.claude/skills/beta-release-2x/SKILL.md:91-93`). De notes melden de korte soak eerlijk. Voor de stabiele release is onduidelijk welke eis geldt |
| F32 | Middel | **Een controle gaat vanzelf weigeren** | De controle op verdwenen namen in tests weigert pas na het overzicht van vals alarm en een bevestiging van de coördinator; "not an automatism" (`scripts/check_orphaned_test_refs.py:28-31`) | De code kijkt alleen naar de datum en weigert vanaf 2026-12-23 (`:51`, `:171`). De datum is al eens verschoven. De Done-poort waarschuwt intussen alleen (`scripts/check_done_gate.py:37`) | Zonder ingreep kan een push op 2026-12-23 onverwacht stranden. Verschuif de datum of bevestig de omschakeling |
| F33 | Middel | **Eén besluit, twee waarden in de regelteksten** | Zes compilerjobs (`CLAUDE.md:63`); de SAT-regel met de 24-uursgrens (`.claude/rules/sat-ground-truth.md:25`); een bench-aanvraag rechtstreeks (`docs/guides/agent-build-and-bench.md:122`) | Vier jobs in de cyclusskill en de changelog (`.claude/skills/implement-next-task/SKILL.md:198`; `docs/process/directive-changelog.md:23`); wachten op Sergeant D zonder limiet (`.claude/skills/implement-next-task/SKILL.md:174-182`); een bench-aanvraag via de coördinator (`CLAUDE.md:23`, `:64`). Het draaiboek van de coördinator noemt volgens `agentic-setup.md` ("Afspraken die elkaar nu tegenspreken") vijf vertrektijden voor de beta waar de skill er drie heeft | De cyclusskill is de tekst die een ontwikkelsessie volgt, en juist die loopt op twee punten achter. Zelfde oorzaak als F21 en F25 |
| F34 | Middel | **Het bewijs staat op één machine** | "A fact that is not in the ledger is not evidence" (`CLAUDE.md:22`; `docs/guides/agent-build-and-bench.md:63`) | De ledgers staan in `OTGW-field-data/`, buiten de repo; na publicatie gaan ze na zeven dagen naar een lokaal archief. Een back-up is in de repo niet gevonden. `beta_publish.py` zoekt een ledger onder een andere naam dan `buildledger.py` geeft, dus de poort leest een kopie (TASK-3472, To Do) | Het bewijs achter elke publieke beta is niet te controleren voor een lezer, CI of een tweede machine, en gaat verloren met de schijf |
| F35 | Middel | **Het publicatievenster heeft geen poort** | Hoogstens één publieke beta per 3 uur, tussen 07:00 en 22:00 (`CLAUDE.md:18`) | Gemeten op de publicatietijd bij GitHub: beta.503 op 2026-11-28 om 22:48, 2 uur 32 na beta.496; beta.629 op 2026-12-12 om 22:50; beta.637 op 2026-12-17 om 00:51 (§12.6). Sinds beta.503 is de tussenpoos altijd langer dan 3 uur | Drie publicaties buiten het venster. `beta_publish.py` controleert de klok niet. Of een ervan een urgente trein of hotfix was, staat niet in de repo |
| F36 | Laag | **Worktrees blijven staan** | Een lane verwijdert zijn branch en worktree direct na de landing (`CLAUDE.md:26`; `docs/guides/worktrees.md`) | Op de werkplek stonden op 2026-12-21 76 worktrees, waarvan 18 zonder branch (`git worktree list`). TASK-3464 bevat een opruimlijst en staat op To Do | Schijfruimte, en onduidelijkheid over welke lane nog leeft. Lanes met onafgemaakt werk zijn niet te onderscheiden van vergeten lanes |

### 13.5 Weging

De poorten zijn sinds november sterker geworden, vooral bij de push. Het risico verschoof daardoor van "er is geen controle" naar "de controle en de regel zeggen iets anders". Drie bevindingen vragen aandacht vóór de rest:

- **F29** raakt gebruikers nu en is met een bestaand script te herstellen.
- **F32** heeft een datum: 2026-12-23.
- **F30 en F31** gaan over de vraag wat als bewijs telt, kort voor een stabiele 2.0.0. Beide zijn geldige besluiten van Robert; het probleem is dat de regelbestanden nog het oude besluit bevatten.

De vier oorzaken achter de 27 open of deels open bevindingen:

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  R1["Rule changed in one place,<br/>derived texts not updated"]:::gate
  R2["Rule exists,<br/>gate absent or different"]:::gate
  R3["Practice ahead<br/>of the written rules"]:::gate
  R4["Decided or done,<br/>state not updated"]:::gate
  G1["F10 old procedures<br/>F11 directive changelog<br/>F13 rules miss Codex and Copilot<br/>F21 SAT flip not propagated<br/>F25 release skills<br/>F31 soak rule<br/>F33 one decision, two values"]:::store
  G2["F12 binding ADRs and CI<br/>F14 hook gaps<br/>F20 private register, tests skip<br/>F24 attributed times<br/>F27 rule changes without a task<br/>F29 update channel<br/>F32 dated switch<br/>F35 publish window"]:::stop
  G3["F9 comms session<br/>F16 backlog command rights<br/>F22 SAT decisions<br/>F28 roles without definition<br/>F30 field rule<br/>F34 evidence on one machine"]:::store
  G4["F15 watermarks<br/>F17 doc drift<br/>F18 four ADR kit versions<br/>F19 ageing memory<br/>F26 decisions and task status<br/>F36 worktrees"]:::store
  R1 --> G1
  R2 --> G2
  R3 --> G3
  R4 --> G4
```

Impact tegen moeite. De plaatsing is een inschatting van dit document, geen meting.

```mermaid
quadrantChart
  title Open findings on 2026-12-21, impact versus effort, estimate
  x-axis Low effort --> High effort
  y-axis Low impact --> High impact
  quadrant-1 Decide and plan
  quadrant-2 Fix first
  quadrant-3 Batch in a clean-up round
  quadrant-4 Park
  F9: [0.55, 0.72]
  F10: [0.30, 0.78]
  F11: [0.34, 0.58]
  F12: [0.72, 0.86]
  F13: [0.22, 0.62]
  F14: [0.44, 0.66]
  F15: [0.12, 0.34]
  F16: [0.17, 0.46]
  F17: [0.52, 0.18]
  F18: [0.40, 0.28]
  F19: [0.78, 0.34]
  F20: [0.86, 0.70]
  F21: [0.28, 0.68]
  F22: [0.62, 0.54]
  F24: [0.58, 0.26]
  F25: [0.48, 0.80]
  F26: [0.24, 0.40]
  F27: [0.32, 0.20]
  F28: [0.66, 0.62]
  F29: [0.08, 0.96]
  F30: [0.16, 0.90]
  F31: [0.20, 0.84]
  F32: [0.05, 0.74]
  F33: [0.12, 0.70]
  F34: [0.56, 0.78]
  F35: [0.36, 0.52]
  F36: [0.42, 0.24]
```

### 13.6 Spanningen

- **S13.6 De naslag en het leesbare verhaal.** Beide zijn van 2026-12-21 en beschrijven dezelfde commit. `agentic-setup.md` zegt dat een beta minstens een uur heeft gedraaid en dat de stabiele versie langer dan een dag draait; volgens de skills is dat de regel, met de twee ingekorte soaks en de bovengrens van 60 minuten als tegenspraak (F31). Bij een feitelijk verschil geldt de bron die erbij staat.
- **S13.1 Een taak op Done zonder geland werk.** Opgelost op 2026-12-17: het document van TASK-1984 en TASK-3170 staat op `dev` (commit `ad9bdac59`). TASK-3170 staat nog op In Review, terwijl de voorwaarde uit zijn eigen samenvatting is vervuld (`task-3170:6`).
- **S13.2 De versie op `dev` zei niet welke stand ze beschreef.** Grotendeels opgelost: de kop draagt de peildatum. Commit `ff5d6ec13` (2026-12-19) wijzigde één feit in de tekst zonder de peildatum aan te passen; deze versie neemt die wijziging mee.
- **S13.3 Het gereedschap wijzigt de werkboom tijdens alleen-lezenwerk.** Open. De OpenWolf-hooks herschrijven `.wolf/anatomy.md`, terwijl de docs-diff geen `.wolf/`-bestand mag raken (hoofdstuk 16).
- **S13.4 Ernst van F12 tegenover ADR-080.** Deels opgelost: met `adr-judge` aan hebben ADR-101 en ADR-177 weer een lokale controle. ADR-080 vraagt een CI-poort of het label guideline-level (`CLAUDE.md:57`), en een lokale hook is geen van beide.
- **S13.5 Besluit tegenover regeltekst.** F30 en F31 zijn besluiten van Robert, dus leidend in de praktijk; `CLAUDE.md` wint volgens het kernblok van elk ander instructiebestand (`CLAUDE.md:15`). Tot de tekst is bijgewerkt, wijzen de twee rangordes een andere kant op.

### 13.7 Bevinding naar taak (toegevoegd 2026-12-22)

De tabellen hierboven beschrijven de stand op 2026-12-21. Sindsdien heeft elke open bevinding een taak in de backlog; de taak draagt de vindplaatsen, de criteria en, waar Robert kiest, de opties met een advies. Taken met een besluit hebben het label `needs-maintainer-ok`, zodat de auto-advance ze overslaat. De epic TASK-3685 volgt het geheel, met één criterium per bevinding. De actuele stand staat in de backlog, niet hier.

| # | Taak | Stand op 2026-12-22 |
|---|---|---|
| F9 | TASK-3672 (comms-sessie), TASK-3673 (delegaties) | Opgelost op 2026-12-22 |
| F10 | TASK-3658, TASK-2962 | Opgelost op 2026-12-22 |
| F11 | TASK-3660 | Opgelost op 2026-12-22 |
| F12 | TASK-3669 | Opgelost op 2026-12-22 |
| F13 | TASK-3658 | Opgelost op 2026-12-22 |
| F14 | TASK-3662 (shell), TASK-3670 (`main`, force-push) | Opgelost op 2026-12-22 |
| F15 | TASK-3675 | Opgelost op 2026-12-22 |
| F16 | TASK-3674 | Opgelost op 2026-12-22 |
| F17 | TASK-3679 (gidsen), TASK-3680 (Beast Mode) | Opgelost op 2026-12-22 |
| F18 | TASK-3676, TASK-2955.1 (vendored kopie) | Opgelost op 2026-12-22 |
| F19 | TASK-3677 (buglog-hook), TASK-3678 (codegraaf, vernieuwd en in gebruik) | Opgelost op 2026-12-22 |
| F20 | TASK-3296 (bestond al) | Opgelost op 2026-12-22 |
| F21 | TASK-3659 | Opgelost op 2026-12-22 |
| F22 | TASK-3681 | Opgelost op 2026-12-22 |
| F24 | TASK-3682 | Opgelost op 2026-12-22 |
| F25 | TASK-3667 (plaats van de release-docs), TASK-3668 (OTGW32) | Opgelost op 2026-12-22 |
| F26 | TASK-2955.1 | Opgelost op 2026-12-22 |
| F27 | TASK-3671 | Opgelost op 2026-12-22 |
| F28 | TASK-3672 | Opgelost op 2026-12-22 |
| F29 | TASK-3663 | Opgelost op 2026-12-22 |
| F30 | TASK-3665 | Opgelost op 2026-12-22 |
| F31 | TASK-3656 (24 uur in `/release-2x`), TASK-3666 | Opgelost op 2026-12-22 |
| F32 | TASK-3664 | Opgelost op 2026-12-22 |
| F33 | TASK-3657 | Opgelost op 2026-12-22 |
| F34 | TASK-3683, na TASK-3472 | Opgelost op 2026-12-22 |
| F35 | TASK-3661 | Opgelost op 2026-12-22 |
| F36 | TASK-3684, TASK-3464 | Opgelost op 2026-12-22 |

---

## 14. Verbetervoorstellen en scenario's

Van de 23 voorstellen van 2026-11-29 zijn er drie gedaan (P11, P13, P16) en zeven deels (P1, P3, P4, P17, P18, P21, P23). De andere dertien staan open. Er komen acht voorstellen bij (P24-P31), bij de bevindingen F29-F36. Wat eerst komt, is klein: het updatekanaal, de datum in één controle en drie teksten die een genomen besluit nog niet bevatten.

### 14.1 Stand van de voorstellen, scenario's en beslissingen van 2026-11-29

| # | Voorstel | Status op 2026-12-21 | Bron |
|---|---|---|---|
| P1 | Oude procedures herschrijven | **Deels.** `/check_otgw_issues` is herschreven (2026-12-16). `/flash` (TASK-2962, To Do), de vertaalskill, `otgw-device-verify` en de Copilot-prompt niet | commit `c9ebbfb3b`; F10 |
| P2 | Directive-changelog bijwerken | **Open.** Eén nieuwe rij; dertien directives kwamen er zonder rij bij | F11; §8.7 |
| P3 | Binding ADR's een poort geven; drifttests in CI | **Deels.** De judge draait weer bij de commit; CI is niet gewijzigd | F12 |
| P4 | Backlog-guard ook op Bash; melding naar de CLI | **Deels.** De melding klopt; Bash wordt niet bekeken | F14 |
| P5 | Comms-sessie als rol in het kernblok | **Open** | F9; vraag 1 |
| P6 | Reikwijdte van de delegaties vastleggen | **Open** | F9; vraag 2 |
| P7 | Statuswijzigingen via Discord beperken tot de maintainer | **Open** | F16 |
| P8 | Watermerken untracken en na de triage schrijven | **Open.** Besloten op 2026-11-20 | F15 |
| P9 | Regels voor Codex en Copilot gelijktrekken | **Open** | F13 |
| P10 | Opruimronde | **Open** | F17, F18, F19 |
| P11 | Dit document op `dev` landen | **Gedaan** op 2026-12-17 | commit `ad9bdac59` |
| P12 | Fase 2 van TASK-2955 afmaken | **Open** | F26 |
| P13 | Retrotaken sluiten, mappingbestand leveren | **Gedaan** | F26; `docs/process/backlog-id-repair-2026-12-03.md` |
| P14 | Pre-push weigert `main` en force-push | **Open** | F14; vraag 3 |
| P15 | Projectinstructies winnen in het Beast Mode-profiel | **Open** | F17; vraag 4 |
| P16 | HTTPS-regel met onderscheid inkomend en uitgaand | **Gedaan** op 2026-12-03, op resten in `AGENTS.md` en `firmware-coding.md` na | F23 |
| P17 | SAT-omkering in de afgeleide teksten | **Deels.** Twee van de vijf teksten zijn aangepast | F21 |
| P18 | Overgeslagen tests zichtbaar maken; pariteitstests kiezen | **Deels.** Overgeslagen tests worden geteld; intrekken of omhangen is besloten in ADR-329 en wacht op TASK-3296 | F20 |
| P19 | Registerentries voor twee SAT-besluiten | **Open**, voor zover publiek te zien | F22 |
| P20 | Toegeschreven tijden in skills corrigeren | **Open** | F24 |
| P21 | Release-skills terug naar één generatie regels | **Deels.** De skill beschrijft `beta_publish.py` nu als normale route; de tegenspraken zijn toegenomen | F25, F31 |
| P22 | Regelwijziging vraagt een taak of changelog-rij | **Open** | F27; vraag 3 |
| P23 | Sessierollen definiëren | **Deels.** Tien persona's zijn beschreven in `agentic-setup.md` (TASK-3653); de definitie zelf staat nog buiten de repo | F28; vraag 1 |

Van de scenario's van 2026-11-29 is er geen als geheel uitgevoerd. Uit A zijn P13 en P16 gedaan, uit C P11. Van de zes vragen is vraag 3 voor een deel beantwoord (de judge staat sinds 2026-12-11 aan zonder LLM) en is vraag 5 beslist door ADR-329. Op de andere vier is in de repo geen antwoord gevonden.

### 14.2 Geactualiseerde voorstellen

De nummers blijven staan. Wat gedaan is, staat alleen nog in §14.1. Moeite en risico zijn schattingen van dit document.

**Nieuw (P24-P31)**

| # | Wat | Waarom | Moeite | Risico | Wie beslist |
|---|---|---|---|---|---|
| P24 | Werk `channels.json` bij voor beta.706 en laat `scripts/check_pages_release.py` elke publicatie afsluiten, ook als het publiceren buiten `beta_publish.py` om gebeurde. Zoek uit waarom de stap wegviel | F29: gebruikers met een oudere beta krijgen beta.706 niet aangeboden, voor de derde keer hetzelfde gevolg | Klein | Laag. De staande toestemming dekt de Pages-push van een publieke beta | Geen besluit nodig; de coördinator voert uit |
| P25 | Verschuif `REFUSE_FROM`, of bevestig de omschakeling met het overzicht van vals alarm. Vervang de datum door een schakelaar zoals `ENFORCE` in de Done-poort | F32: de code weigert op datum, de tekst belooft een bevestiging | Klein, één regel | Laag. Uitstel laat verweesde testverwijzingen alleen waarschuwen | De coördinator, vóór 2026-12-23 |
| P26 | Zet de veldregel van 2026-12-17 in het kernblok, bij "Done needs evidence": wanneer een benchcriterium door de publicatie mag worden vervangen, dat een rood/groen-test verplicht blijft, en welk veldsignaal wordt teruggelezen. Geef hem een rij in de changelog | F30: twee bewijsregels naast elkaar, waarvan één alleen in taakbestanden | Klein, drie bestanden | Middel. Te ruim geformuleerd vervalt de bench als poort | Robert: vraag 7 |
| P27 | Breng de soakregel terug tot één tekst in de beta-skill, met de waiver als benoemde uitzondering, en laat `/release-2x` ernaar verwijzen | F31: drie uitspraken, twee ingekorte soaks op één dag | Klein, twee skills | Middel. De beta draait op staande toestemming; de tekst is de rem | Robert: vraag 8 |
| P28 | Werk `implement-next-task` bij: zes jobs, de 24-uursregel, de weg van de bench-aanvraag. Trek `CLAUDE.md:23` en `:64` gelijk met de gids | F33: de meest gevolgde tekst loopt achter op drie besluiten | Klein | Laag | Geen besluit nodig; de besluiten bestaan |
| P29 | Bewaar per publieke beta een kopie van het ledger op een tweede plek, bijvoorbeeld de NAS of een privé-repo, en los TASK-3472 op | F34: het bewijs van elke release staat op één schijf | Middel | Laag. Let op adressen en unit-id's bij een repo | Robert, voor de plek |
| P30 | Laat `beta_publish.py` de klok en de vorige publicatietijd controleren, met een benoemde uitzondering voor een urgente trein | F35: het venster is alleen tekst en is drie keer overschreden | Klein | Laag | Geen besluit nodig; de regel bestaat |
| P31 | Voer de opruimlijst van TASK-3464 uit en laat een script per worktree melden of het werk op `dev` staat (`git cherry`) | F36: 76 worktrees | Middel | Middel. Alleen verwijderen wat aantoonbaar geland is; de rest blijft tot de eigenaar het zegt | De coördinator |

**Openstaand uit de vorige versies**

| # | Wat er nog ligt | Moeite | Wie beslist |
|---|---|---|---|
| P1 | `/flash` wordt een verwijzing naar de bench-tester (TASK-2962); de vertaalskill vraagt een bench-run aan; `otgw-device-verify` gebruikt OTA eerst; de Copilot-prompt volgt de cyclus | Klein, vier bestanden | Geen besluit nodig |
| P2 | "Open questions go to Robert interactively" naar Replaced; rijen voor de dertien directives van §8.7 en de oudere zonder rij (DM-route, equipment matrix, letterlijke tijden, privé-register, staande opdrachten) | Klein | Geen besluit nodig |
| P3 | `adr-governance.yml` ook starten op `CLAUDE.md`, `AGENTS.md` en de Copilot-instructies, en daar de drifttests en de declaratieve judge draaien. TASK-3463 onderzoekt de volledige suite in CI | Middel | Robert: vraag 3 |
| P4 | De guard laat ook Bash-schrijfacties op `backlog/tasks/` stranden, getest tegen lezen en tegen de CLI | Klein | Geen besluit nodig |
| P5, P7, P23 | De comms-sessie in één alinea in het kernblok; de andere rollen in een gids; statuswijzigingen via Discord alleen door de maintainer. Met 87 van 230 regels is er ruimte | Middel | Robert: vraag 1 |
| P6 | De delegaties krijgen een reikwijdte of een einddatum | Klein | Robert: vraag 2 |
| P8, P12 | D5 en de open commits C2, C3, C5 en C8 van het opruimplan uitvoeren | Middel | Besloten op 2026-11-20 |
| P9 | `AGENTS.md:98`, `:122`, `:183-186` en `:199` en `.github/copilot-instructions.md:98`, `:554` en `:610` gelijktrekken met het kernblok | Klein | Geen besluit nodig |
| P10 | Buglog-formaat, een verse codegraaf, `release-workflow.md`, `RELEASE_PROCESS.md`, `second-machine-setup.md`, de ADR-index | Middel | Geen besluit nodig, behalve de codegraaf |
| P14, P22 | Pre-push weigert `main` en force-push; een wijziging van een regelbestand vraagt een taak of een changelog-rij | Klein | Robert: vraag 3 |
| P15 | Eén regel in het Beast Mode-profiel | Klein | Robert: vraag 4 |
| P17, P18 | De kop van `firmware-sat-spec.md`, de titel van `thermo-nova-spec.md` en `backlog_discord.md:20`; TASK-3296 uitvoeren | Klein | Besloten: ADR-292 en ADR-329 |
| P19 | Entries voor de directive van 2026-11-21 en het akkoord bij ADR-307 | Klein | Robert |
| P20, P21 | Toegeschreven tijden labelen; één beschrijving van de release-docs; de OTGW32-tegenspraak en de tikfout "asoff" in `update-docs-2x` | Middel | Robert voor de release-docs: vraag 6 |

### 14.3 Scenario's

De oude indeling (corrigeren, vastleggen, onderhouden) bleek te grof: na drie weken was geen scenario als geheel uitgevoerd, terwijl losse kleine wijzigingen wel landden. Deze versie deelt daarom in op wat een besluit nodig heeft.

| Scenario | Inhoud | Wacht op | Omvang (schatting) | Advies |
|---|---|---|---|---|
| **Nu** | P24, P25 | Niets | Enkele uren | Eerst. P24 raakt gebruikers, P25 heeft een datum |
| **A. Corrigeren** | P28, P1, P2, P4, P8, P9, P17, P18, P20, P30 | Niets: de besluiten bestaan | Alleen tekst, hooks en scripts, geen firmwarebuild | Als losse taken. Begin met P28 en P9, want die sturen agents bij elke taak |
| **B. Vastleggen** | P26, P27, P3, P5, P6, P7, P14, P15, P19, P21, P22, P23, P29 | Antwoorden uit §14.4 | Per antwoord klein | P26 en P27 vóór de stabiele 2.0.0, want zij bepalen wat als bewijs voor die release telt |
| **C. Onderhouden** | P10, P12, P31 | Een rustig venster tussen twee beta's | Doorlopend | Na de stabiele release |

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  N["NOW<br/>P24 update channel<br/>P25 dated switch, before Dec 23"]:::stop
  A["A Correct, no decision needed<br/>P28 P9 first<br/>P1 P2 P4 P8 P17 P18 P20 P30"]:::ship
  Q["Questions to Robert<br/>7 field rule, 8 soak rule first<br/>then 1 2 3 4 6"]:::human
  B1["B before stable 2.0.0<br/>P26 P27"]:::gate
  B2["B later<br/>P3 P5 P6 P7 P14 P15<br/>P19 P21 P22 P23 P29"]:::gate
  C["C Maintain, after the stable<br/>P10 P12 P31"]:::ship
  N --> A
  Q --> B1
  Q --> B2
  A --> C
  B1 --> C
  B2 --> C
```

### 14.4 Open beslissingen voor Robert

`CLAUDE.md` laat een open beslissing per Discord-DM lopen, één vraag per bericht, met opties, gevolgen en advies; zonder DM-kanaal staat ze asynchroon in de sessie (`CLAUDE.md:18-19`, `:44`). Dit document stelt de vragen hier. De nummers 1 tot en met 6 komen uit de vorige versie; 7 en 8 zijn nieuw en gaan voor.

**Vraag 7. Hoe luidt de veldregel, en waar staat hij? (P26)**

| Optie | Gevolg |
|---|---|
| A. In het kernblok, met drie voorwaarden: een rood/groen-test, een genoemde publieke beta, en een veldsignaal dat wordt teruggelezen (remote telemetry of een testermelding) | De praktijk staat in de regel en geldt ook voor Codex en Copilot. Een taak zonder veldsignaal blijft In Review |
| B. Letterlijk zoals gezegd op 2026-12-17, zonder teruglezen | Sluit aan op de taken die al zo zijn gesloten. "Geen melding" telt dan als bewijs |
| C. Als eenmalige opruimactie voor de achterstand van december | De strenge regel blijft gelden; nieuwe taken wachten weer op de bench |

Advies: **A**. De regel lost een echt probleem op: taken bleven maanden open op één benchcriterium. Maar afwezigheid van klachten zegt weinig als niet bekend is of iemand het pad gebruikte. Remote telemetry en de veldregels van TASK-3482 maken teruglezen haalbaar. Grootste risico: telemetrie bestaat alleen op borden met PSRAM en na toestemming van de gebruiker, dus een deel van de criteria krijgt geen signaal. Laat die op In Review staan in plaats van Done.

**Vraag 8. Welke soak geldt voor een publieke beta en voor de stabiele release? (P27)**

| Optie | Gevolg |
|---|---|
| A. 60 minuten voor elke publieke binary; inkorten alleen met een letterlijk citaat per release; de eis van meer dan 24 uur in `/release-2x` wordt een veldregel over units van testers | Eén regel, met de uitzondering die op 2026-12-21 is gebruikt. Het veld draagt de lange duur |
| B. 15 minuten als standaard voor beta's, 60 voor de stabiele release | Sneller. Het uurblok draait dan bij geen enkele beta op de bench vóór publicatie |
| C. 60 minuten zonder uitzondering, en `--soak-waiver` eruit | Streng en eenvoudig. Een spoedfix wacht altijd een uur |

Advies: **A**. Dit volgt uit het besluit van 2026-12-16 ("altijd 60 min") en uit de optie die sindsdien in het script zit. Het voorbehoud: twee inkortingen op één dag maken van een uitzondering snel een gewoonte. De notes van beta.706 melden bovendien een lage geheugenstand bij 5 van de 8 starts op één unit, en juist trage geheugenverschijnselen ziet een soak van 15 minuten niet.

**Vraag 1. Worden de comms-sessie en de andere sessierollen vastgelegd? (P5, P7, P23)** Open sinds 2026-11-15.

| Optie | Gevolg |
|---|---|
| A. De comms-sessie in het kernblok, de andere rollen in één gids | Elke agent kent de rol; de verdeling is op een tweede machine te herhalen |
| B. Laten zoals het is | Geen werk; bevoegdheden blijven verspreid over een command, een gids en taaknotities |
| C. De comms-taken terug naar de coördinator | Eén rol minder, meer schrijfwerk voor de coördinator |

Advies: **A**. `agentic-setup.md` beschrijft de tien rollen al in gewone taal en `/check_otgw_issues` verdeelt het werk in een tabel (`.claude/commands/check_otgw_issues.md:9-15`). Wat ontbreekt is een kopie van `roles.json` in de repo, zodat de rollen zonder die ene laptop te herstellen zijn. Grootste risico: een definitie die afwijkt van de sessies die draaien. Begin met beschrijven.

**Vraag 2. Wat zijn de delegaties nu? (P6)** Open sinds 2026-11-15.

| Optie | Gevolg |
|---|---|
| A. Een geldende regel: binnen een taak kiest de coördinator de techniek en meldt dat achteraf; scope, prioriteit en harde stops blijven vooraf | Minder vragen; een grens die moet worden uitgeschreven |
| B. Verlopen, eenmalige ruimte | Meer vragen bij technische keuzes |
| C. Ruimer dan A | De grens met scope en waivers vervaagt |

Advies: **A**, per soort besluit uitgeschreven. De uitvoering staat in hoofdstuk 4.

**Vraag 3. Krijgen binding ADR's en harde stops een poort die niet lokaal is? (P3, P14, P22)** Deels beantwoord op 2026-12-11: de judge staat aan, zonder LLM.

| Optie | Gevolg |
|---|---|
| A. De declaratieve judge en de drifttests ook in CI; `main` en force-push in pre-push; een taak of changelog-rij bij een regelwijziging | ADR-080 klopt weer voor de ADR's met een patroon of een test. De eerste run kan oude overtredingen tonen |
| B. Alleen lokaal, zoals nu | Geen extra werk. Een machine zonder de plugin slaat de judge stil over |
| C. De binding-status aanpassen aan wat er draait | Eerlijk, maar verzwakt regels over MQTT en de PIC-bytestroom |

Advies: **A**, eerst als waarschuwing. `push-hygiene.yml` laat zien dat het patroon werkt: dezelfde controle lokaal en in CI. Houd de regels van beide wel gelijk; bij de registerpointer verschillen ze nu (S8.35). Een bescherming van `main` aan de kant van GitHub vangt meer dan een lokale hook. Of die al aanstaat, is hier niet gecontroleerd.

**Vraag 4. Wat gebeurt er met de conflictregel in het profiel `gpt-5-beast-mode`? (P15)** Advies ongewijzigd: het bestand houden (besluit D4) en één regel toevoegen dat de projectinstructies winnen. Alternatieven: verwijderen, tegen D4 in, of niets doen en de tegenspraak met `CLAUDE.md:15` laten staan.

**Vraag 5. Wat lezen de SAT-pariteitstests voortaan?** Beslist: ADR-329 (Accepted, 2026-12-07) laat ze intrekken of omhangen naar de laatste 5.x-release. Uitvoering: TASK-3296, To Do.

**Vraag 6. Waar komen de release-docs van een publieke beta? (P21)**

| Optie | Gevolg |
|---|---|
| A. In de kandidaatcommit, vóór de build | De tag staat op de commit van de binary. De tekst moet klaar zijn voordat de soak begint, dus het soakresultaat kan er niet in staan |
| B. In een docs-only commit erbovenop, met de tag daar en de gesoakte binary als asset | Sluit aan op 15 van de 16 laatste tags en laat het soakresultaat toe. De tag en de githash in de binary verschillen |

Advies gewijzigd naar **B**. In de vorige versie was dit A, omdat Phase 0 van de skill een gedateerd besluit draagt. De praktijk van drie weken laat zien waarom dat niet houdt: de notes noemen het soakresultaat, en dat is er pas na de soak. `buildledger.py` accepteert een commit zonder firmwareverschil inmiddels als dezelfde binary (TASK-3358). Voorwaarde bij B: de sha256 van de asset is die van de gesoakte build, wat `beta_publish.py` controleert.

### 14.5 Spanningen

- **S14.1 Voorstel tegenover besluit.** Ongewijzigd: D4 houdt het Beast Mode-profiel; vraag 4 gaat alleen over het gedrag.
- **S14.2 De beta-skill tegenover zichzelf.** Open: vraag 6 legt de keuze voor, nu met advies B.
- **S14.3 Delegaties tegenover "DM default".** Open: vraag 2.
- **S14.4 Besluit tegenover uitvoering.** Open: D5 is besloten op 2026-11-20 en niet uitgevoerd (P8).
- **S14.5 Kernregel tegenover aanvaard ADR.** Opgelost op 2026-12-03 (F23).
- **S14.6 Gewijzigde adviezen.** Bij vraag 6 verschilt dit document van zijn vorige versie. Geen van de adviezen is een besluit.
- **S14.7 Voorstellen zonder taak.** Van de openstaande voorstellen hebben alleen P1 (`/flash`), P3, P8, P12, P18, P29 en P31 een taak in de backlog. De auto-advance kiest uit taken, niet uit dit document: een voorstel zonder taak wordt niet opgepakt. Opgelost op 2026-12-22: zie §13.7.

---

## 15. Verificatie en beperkingen

Deze versie is een bijwerking, geen herschrijving. Wat sinds 2026-11-29 in een geciteerde bron veranderde, is opnieuw gelezen; wat gelijk bleef, is overgenomen. Dit hoofdstuk zegt wat dat dekt en wat niet.

### 15.1 Hoe deze versie tot stand kwam

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A[("Version 2026-11-29<br/>on dev")]:::store --> B["Citations moved by script<br/>from 0243dfbfc to d7b640337"]:::agent
  L[("Commit log of rules, hooks,<br/>skills, scripts, guides")]:::store --> C
  B --> C["828 marked places<br/>source opened again, chapters 3 to 11"]:::agent
  C --> E["Lead editor<br/>chapters 1, 2, 12 to 16"]:::agent
  C --> P["Plates, HTML, image brief"]:::agent
  E --> V["Checks<br/>citations resolve, Mermaid renders,<br/>repo tests, privacy scan"]:::gate
  P --> V
  V --> D["agentic-setup.md<br/>on a local branch"]:::ship
```

| Stap | Uitkomst |
|---|---|
| Citaten overzetten | Ongeveer 3.700 citaten: 2.913 wezen naar een ongewijzigde regel en zijn mechanisch verplaatst, 828 naar een gewijzigde of verdwenen regel |
| Hoofdstukken 3 tot en met 11 | Vier agents beoordeelden de gemarkeerde plaatsen aan de bron en voegden toe wat nieuw is |
| Hoofdstukken 1, 2 en 12 tot en met 16 | Opnieuw geschreven of gemeten door de hoofdredactie; de twee meest dringende bevindingen (F29, F32) zijn door haar zelf aan de bron gecontroleerd |
| Evaluator | `python3 evaluate.py --quick` op `d7b640337`: 117 resultaten, 108 PASS, 1 WARN, 0 FAIL, 8 INFO |
| Diagrammen en platen | Elk Mermaid-blok is gerenderd; de drie platen zijn opnieuw gegenereerd met `tools/agentic-plates/` en bekeken |

Er is deze ronde geen tweede, tegensprekende lezer per hoofdstuk geweest, anders dan in de ronde van 2026-11-29.

### 15.2 Beperkingen

- **Ongewijzigde citaten zijn niet opnieuw gelezen.** Van die plaatsen is vastgesteld dat de regel nog bestaat en gelijk is, niet of de zin eromheen nog volledig is.
- **Discord is niet gelezen.** Wat in de kanalen gebeurt, komt uit commands, regels, skills, commits en taaknotities.
- **Het privé-SAT-register is niet gelezen.** Het document noemt alleen entrynummers die een publiek bestand of een publieke commit noemt.
- **De build ledgers zijn niet gelezen.** Ze staan in `OTGW-field-data` op de werkplek. Uitspraken over soaks komen uit de release notes en de scripts.
- **`other-projects` en de libraries zijn niet uitgecheckt.** Daarom geeft de evaluator één WARN.
- **Van de werkplek zelf** zijn alleen de lijst met worktrees en de grootte en datum van de OpenWolf-bestanden bekeken. Gebruikersinstellingen, plugins en geheugenbestanden van sessies niet.
- **Publicatietijden** komen uit de GitHub-API, de stand van het updatekanaal uit de branch `gh-pages` op 2026-12-21 om 23:32. Beide kunnen sindsdien veranderd zijn.
- **Doorlooptijden zijn niet opnieuw gemeten** (§12.5).

### 15.3 Taakbestanden

Elk taakbestand staat in de tekst bij zijn eerste vermelding met volledig pad of alleen als `task-NNNN:regel`. De lijst bevat alle taken waarnaar in die korte vorm wordt verwezen, gesorteerd op nummer (stand `d7b640337`).

- `task-1313`: `backlog/archive/tasks/task-1313 - Post-the-combo-flash-zip-to-alpha-testing-via-webhook-after-each-build.md`
- `task-1544`: `backlog/tasks/task-1544 - beta.1-follow-up-24-h-soak-and-macOS-capture-run-waived-for-v2.0.0-beta.1.md`
- `task-1636`: `backlog/tasks/task-1636 - Decide-on-scaling-the-build-bench-and-Discord-host.md`
- `task-1658`: `backlog/tasks/task-1658 - Verify-TASK-1628-build-stamp-restore-in-a-real-cloud-session.md`
- `task-1740`: `backlog/tasks/task-1740 - 2.0.0-stable-release-readiness-gate-Robert-2026-11-08-replaces-the-4-Nov-TASK-1412-gate-for-stable.md`
- `task-1786`: `backlog/tasks/task-1786 - Classic-S3-Mini-PIC-no-longer-detected-after-flashing-with-migrate.md`
- `task-1793`: `backlog/tasks/task-1793 - Discord-MCP-server-robust-autostart-supervisor-scheduled-task-SessionStart-hook.md`
- `task-1805`: `backlog/tasks/task-1805 - OT-Direct-gateway-mode-rewrites-MsgID-0-bits-1-2-4-5-and-6-like-the-PIC-HW-SM-BW-CE-H2-new-ADR-superseding-ADR-208.md`
- `task-1817`: `backlog/tasks/task-1817 - SAT-self-tune-PWM-hours-count-for-the-warm-up-phase-Q-1796b-Robert-B-waits-for-Sergeant-D.md`
- `task-1826`: `backlog/tasks/task-1826 - Process-one-bench-tester-agent-flashes-and-tests-every-unit-developers-request-it.md`
- `task-1829`: `backlog/tasks/task-1829 - Agent-rule-questions-to-Robert-only-by-Discord-DM-never-as-an-interactive-CLI-question-asynchronous-in-the-session-when-DM-is-unavailable.md`
- `task-1843`: `backlog/tasks/task-1843 - Advanced-hides-the-PIC-firmware-tab-without-a-PIC.md`
- `task-1870`: `backlog/tasks/task-1870 - ADR-225-raise-the-ESP32-S3-IPC-task-stack-ipc0-and-ipc1-to-at-least-1280-B-via-a-custom_sdkconfig-framework-lib-rebuild.md`
- `task-1890`: `backlog/tasks/task-1890 - SAT-PID-integral-halving-outside-deadband-instead-of-reset-entry-329.md`
- `task-1919`: `backlog/tasks/task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md`
- `task-1979`: `backlog/tasks/task-1979 - HA-climate-entity-follows-SAT-when-SAT-is-enabled-target-temperature-and-presets-like-the-web-UI.md`
- `task-1980`: `backlog/tasks/task-1980 - OT-Direct-pinned-OpenTherm-library-to-the-fork-branch-fix-timer-wrap-upstream-PR-1-OTDMasterLine-workaround-removed.md`
- `task-2019`: `backlog/tasks/task-2019 - Heap-low-point-of-~1-KB-hd_min_free_heap-1068-around-the-SAT-takeover-after-the-outside-temperature-returns.md`
- `task-2908`: `backlog/tasks/task-2908 - Stable-2.0.0-docs-gaps-1.x-upgrade-path-BREAKING-list-known-issues-and-limitations.md`
- `task-2945`: `backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md`
- `task-2955`: `backlog/tasks/task-2955 - Repo-hygiene-clean-up-the-OTGW-firmware-repository-without-losing-anything.md`
- `task-2965`: `backlog/tasks/task-2965 - Capture-and-flash-.bat-wait-before-closing-on-a-double-click-and-offer-the-long-run-interactively-CLI-review-C2-C4.md`
- `task-2986`: `backlog/tasks/task-2986 - Move-the-bench-MQTT-broker-and-the-mqtt-job-from-the-laptop-to-the-NAS.md`
- `task-2993`: `backlog/tasks/task-2993 - SAT-PWM-duty-always-with-the-live-flow-no-held-BT-entry-437-Sergeant-D.md`
- `task-3039`: `backlog/tasks/task-3039 - SAT-the-PWM-ON-time-counts-once-per-flame-on-phase-and-freezes-in-continuous-instead-of-resetting-entry-475-Sergeant-D.md`
- `task-3042`: `backlog/tasks/task-3042 - Backlog-hygiene-29-duplicate-task-IDs-block-the-CLI-renumber-the-colliding-side-proposal-waits-for-Robert.md`
- `task-3090`: `backlog/tasks/task-3090 - Beta-release-script-scripts-beta_publish.py-verify-soaked-sha256-tag-draft-publish-re-download-check.md`
- `task-3138`: `backlog/tasks/task-3138*.md` (de bestandsnaam bevat een deel van een adres)
- `task-3164`: `backlog/tasks/task-3164 - ADR-supersession-metadata-gap-ADR-305-replaces-ADR-252-and-ADR-296-in-full-but-the-frontmatter-does-not-say-so.md`
- `task-3167`: `backlog/tasks/task-3167 - SAT-underfloor-cold-setpoint-21-to-22-a-request-of-exactly-22-idles-like-5.1.0-Sergeant-D-Q-COLD21a-B.md`
- `task-3170`: `backlog/tasks/task-3170 - Docs-refresh-the-agentic-setup-architecture-description-to-the-setup-on-dev-of-2026-11-29-successor-of-TASK-1984-PR-703-closed.md`
- `task-3398`: `backlog/tasks/task-3398 - ADR-judge-find-why-it-takes-minutes-per-commit-then-make-it-fast-enough-to-switch-on-by-default.md`
- `task-3480`: `backlog/tasks/task-3480 - 2.x-boot-commands-such-as-C2-and-H2-are-skipped-by-the-alpha-only-boot-command-validator-GitHub-713-boot-path-only.md`
- `task-3637`: `backlog/tasks/task-3637 - Public-beta-2.0.0-beta.694.md`

---

## 16. Dit document bijwerken

De ronde van 2026-11-15 liet zien wat er misgaat als dit document op een verouderde basis wordt bijgewerkt: de pull request liep te ver achter op `dev`, droeg lokale `.wolf/`-toestand mee en is gesloten (`backlog/tasks/task-3170 - Docs-refresh-the-agentic-setup-architecture-description-to-the-setup-on-dev-of-2026-11-29-successor-of-TASK-1984-PR-703-closed.md:22`). De regels hieronder nemen die lessen mee. De volgorde is die van het diagram: eerst de basis, dan de feiten, dan de tekst, dan de beelden.

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A["Fresh base<br/>merge current origin/dev first"]:::gate --> B["Re-measure<br/>chapter 12, same commands"]:::agent
  B --> C["Update chapters 3 to 11<br/>cite path and line on HEAD"]:::agent
  C --> D["Findings and proposals<br/>keep numbers, add status"]:::agent
  D --> E["Image brief, plates, HTML<br/>tools/agentic-plates"]:::agent
  E --> G["Checks<br/>Mermaid render, no .wolf in the diff"]:::gate
  G --> H["Docs-only commit<br/>with TASK-NNN"]:::ship
  X["Stale base or<br/>.wolf state in the diff"]:::stop -.->|"PR 703 was closed for this"| A
```

| Onderwerp | Wat te doen | Bron |
|---|---|---|
| **Verse basis** | Begin met een merge van de huidige `origin/dev` in de docs-branch en noteer de commit als peildatum in de kop. Werk kort: tussen de laatste twee peildata kwamen er 1.984 commits bij, dus een branch van een week oud beschrijft een andere werkplaats | `task-3170:22`, `:27`; §12.1 |
| **`.wolf/` niet meecommitten** | OpenWolf herschrijft `.wolf/anatomy.md` na elke toolaanroep, ook bij een schrijfactie buiten de repo. De diff van de docs-branch tegen `origin/dev` mag geen `.wolf/`-bestand raken: controleer dat met `git diff --name-only origin/dev -- .wolf` vóór de commit, en gebruik nooit `git add -A` | `.wolf/OPENWOLF.md:7`; `task-3170:27`; `CLAUDE.md:83`; S13.3 |
| **Peildatum en cijfers** | Werk de kop en hoofdstuk 12 bij met de meetwijzen uit de tabel van §12.1: elke rij noemt het commando. Schrijf de vorige waarde in de kolom ernaast, zodat de groei zichtbaar blijft. `scripts/agentic_throughput.py` levert de doorlooptijden, maar leest het register uit de privé-submodule | §12.1, §12.5 |
| **Privé-submodule** | In een cloudsessie is `docs/sat/decisions/` niet uitgecheckt. Tel het register dan niet en schrijf "niet meetbaar op HEAD"; gebruik alleen entrynummers die een publiek bestand of een publieke commit noemt, en citeer nooit inhoud. Wie de submodule wel heeft, houdt dezelfde regel aan: het register is privé | `.claude/rules/sat-ground-truth.md:12`; §12.2 |
| **Shallow clone** | Controleer `git rev-parse --is-shallow-repository` en noem de grens in §15.2. Waarden van vóór de grens komen uit de vorige versie, niet uit een nieuwe meting | §12, tweede alinea |
| **Bevindingen** | Verwijder een afgeronde bevinding niet, maar zet de status erbij ("opgelost in TASK-NNN, datum"). Nummers blijven over de versies heen staan (nu F1-F36 en P1-P31), zodat een verwijzing uit een eerdere versie of een taak blijft kloppen. Een nieuwe bevinding krijgt het volgende nummer | §13.2 tot en met §13.4, §14.1 |
| **Architectuurwijziging** | Voor een nieuwe rol, nieuw kanaal, nieuwe skill of nieuwe poort: werk de tabellen in de hoofdstukken 3 tot en met 11 bij, daarna de tijdlijn van §1.1 en het zonediagram van hoofdstuk 2 | deze versie |
| **Platen** | De labels en coördinaten staan in de plaatscripts `plate_a.py`, `plate_b.py` en `plate_overview.py` in `tools/agentic-plates/`; palet en symbolen in `svgkit.py`. Pas eerst de labels aan, dan de beeldbrief, genereer daarna de SVG's, render de PNG's (en de PDF en de 2x-PNG van de overzichtsplaat) en bekijk ze. Controleer de kerncijfers op de overzichtsplaat tegen hoofdstuk 12 | `tools/agentic-plates/README.md:1-29` |
| **Visuele versie** | Werk `agentic-setup.html` bij na de Markdown, met dezelfde peildatum | kop van dit document |
| **Diagrammen** | Diagramteksten zijn Engels, het thema is licht, geen dubbele punt in de periodelabels van een `timeline`. Render elk Mermaid-blok voordat je commit | maintainer, 2026-11-15; §15.1 |
| **Geen persoonsgegevens** | Geen Discord-ID's van personen, DM- of bericht-ID's, tokens, webhook-URL's of IP-adressen; personen bij rol. De regelbestanden bevatten zulke ID's wel: neem ze bij het citeren niet over. De plicht om een bericht-ID mee te citeren geldt voor skills, ADR's, registerentries en publieke posts, niet voor dit document | Werkafspraak voor dit document, niet als regel in de repo gevonden; vergelijk `.claude/rules/discord.md:35` |
| **Commits** | Wijzigingen aan dit document zijn docs-only: geen bump en geen build, wel een `TASK-NNN` in de commit met het taakbestand gestaged | `CLAUDE.md:25`, `:75` |

**Twee lagen.** `agentic-setup.md` en `agentic-workflows.md` zijn voor lezers, deze naslag is voor wie iets wil controleren of veranderen. Verandert een regel, werk dan eerst de naslag bij en daarna alleen de zinnen in het verhaal die erdoor niet meer kloppen. Spreek vooraf af wie bijwerkt: op 2026-12-21 werkten twee sessies tegelijk aan deze documentatie.

**Werkwijze voor een tussentijdse ronde.** De ronde van 2026-12-21 begon bij de citaten in plaats van bij de tekst. Een script bracht elk citaat `pad:regel` over van de oude naar de nieuwe commit: is de geciteerde regel gelijk gebleven, dan schuift alleen het nummer mee; is hij gewijzigd of weg, dan krijgt de zin een markering en leest iemand de bron opnieuw. Van de ongeveer 3.700 citaten schoven er 2.900 vanzelf mee en bleven er 828 over om te beoordelen. Dat scheelt het meeste leeswerk, maar vindt alleen wat al geciteerd was: wat nieuw is, komt uit het commitlog van de regelbestanden, hooks, skills en scripts.

**Werkwijze voor een volledige ronde.** De ronde van 2026-11-29 werkte met feitenbladen per gebied die eerst zijn geverifieerd, daarna hoofdstukschrijvers met elk een tweede lezer, en documentbrede critici. Doe dat bij een grote verbouwing of als meer dan een paar tussentijdse rondes op elkaar zijn gestapeld.
