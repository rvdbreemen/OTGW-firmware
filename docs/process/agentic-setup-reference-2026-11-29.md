# OTGW agentic werkplaats: functionele architectuur van de ontwikkelomgeving

> **Naslag met peildatum 2026-11-29.** Dit is de uitgebreide technische beschrijving zoals die toen gold; regelnummers en aantallen zijn sindsdien verschoven. Het actuele, leesbare verhaal staat in [`agentic-setup.md`](agentic-setup.md) en gaat voor.

| | |
|---|---|
| Status | Bijgewerkte architectuurbeschrijving. Vervangt de momentopname van 2026-11-15 (die landde niet op `dev`: PR #703 is op 2026-11-29 gesloten) en die van 2026-11-04 (de versie die nu op `dev` staat) |
| Peildatum | 2026-11-29, `dev` @ `0243dfbfc`, firmware 2.0.0-beta.503 (vorige peildata: 2026-11-15, `dev` @ `e22c59e`, beta.327; en 2026-11-04, beta.79) |
| Taak | TASK-3170 (vorige versies TASK-1984 en TASK-1624) |
| Visuele versie | [`agentic-setup.html`](agentic-setup.html): Engelstalige web-asset met visualisaties, ook voor wie het project niet kent. Open het bestand lokaal in een browser (de platen staan ernaast in `images/`) |
| Platen | [Overzichtsplaat "architecture at a glance"](images/agentic-setup-overview.png) (downloads: [PDF](images/agentic-setup-overview.pdf), [PNG 5120 × 2880](images/agentic-setup-overview-2x.png), [SVG](images/agentic-setup-overview.svg)), [plaat A, de zones](images/agentic-setup-plate-a.png) en [plaat B, BlueFlame Bot](images/agentic-setup-plate-b.png), licht thema, Engelse labels; SVG-bronnen en generator in [`tools/agentic-plates/`](../../tools/agentic-plates/README.md) |
| Beeldbrief | [`agentic-setup-image-brief.md`](agentic-setup-image-brief.md): compositie en prompts voor een image generator |
| Taal | Lopende tekst Nederlands; alle diagrammen Engels (maintainer, 2026-11-15) |
| Opgesteld door | Claude Code (cloudsessie) in opdracht van Robert (maintainer). Gebaseerd op twaalf geverifieerde feitenbladen, met per hoofdstuk een schrijver en een adversariële reviewer, en daarna documentbrede critici (hoofdstuk 15) |
| Citaten | `pad:regel`, relatief aan de repo-root; een feit dat alleen uit de geschiedenis blijkt als `commit <hash>`. Taakbestanden staan bij hun eerste vermelding met volledig pad en daarna als `task-NNNN:regel`; alle volledige paden staan in §15.3. Spanningen heten `S<hoofdstuk>.<n>` (S7.3), bevindingen `F1`-`F28` (hoofdstuk 13) |

Dit document beschrijft hoe het OTGW-firmwareproject wordt ontwikkeld. Het behandelt:

- welke mensen en agents erbij betrokken zijn, en welke modelfamilies die agents gebruiken;
- langs welke kanalen informatie binnenkomt en naar buiten gaat, inclusief de externe bronnen die geraadpleegd worden;
- welke regels gelden, hoe ze in een sessie terechtkomen en hoe ze worden gehandhaafd;
- welke kennis wordt bijgehouden, waaronder de ADR-kit;
- welke poorten een wijziging passeert op weg naar testers en gebruikers.

Hoofdstuk 6 gaat in detail over BlueFlame Bot: de persona die Discord, GitHub en Tweakers bewaakt en per kanaal anders reageert.

Het document beschrijft wat er nu is, met bronvermelding. Waar de praktijk verder is dan de regels, staat dat er expliciet bij. Afwijkingen tussen bestanden staan als "spanningen" aan het eind van elk hoofdstuk, en de belangrijkste zijn samengevat als bevindingen in hoofdstuk 13. Wat sinds de vorige peildatum veranderde, staat in §1.1.

**Het project in vijf zinnen.** De OpenTherm Gateway (OTGW) zit tussen de kamerthermostaat en de cv-ketel of warmtepomp en leest en stuurt het OpenTherm-verkeer daartussen. Deze repo bevat de firmware voor de ESP32-S3 in de gateway: web-UI, MQTT, REST-API, Home Assistant-koppeling en een seriële brug (`CLAUDE.md:72`). Firmware 2.0 ondersteunt twee hardwareconfiguraties: de OTGW32, waarin de ESP32-S3 zelf OpenTherm spreekt (OT-Direct), en de OTGW Classic met een ESP32-S3-module, waarin een PIC-coprocessor met eigen firmware van Schelte Bron het protocol afhandelt; beide draaien op één image, `esp32-combo` (`CLAUDE.md:17`, `:27`, `:72`; `.claude/rules/discord.md:28`). SAT (Smart Autotune Thermostat) is een regelalgoritme dat begon als port van de Home Assistant-integratie van Alex Wijn; sinds 2026-11-21 is de eigen implementatie met de vastgelegde besluiten van Sergeant D (SAT-ontwerper) en Robert leidend en is Alex Wijns SAT een referentie (`.claude/rules/sat-ground-truth.md:6-15`). Bouwen, testen en publiceren gebeurt door een groep AI-agents rond één maintainer, en dat is het onderwerp van dit document.

**Leeswijzer.** Wie tien minuten heeft: hoofdstuk 1 en de platen in hoofdstuk 2 en 6. Wie de vorige versie kent: §1.1. Wie de bot wil begrijpen: hoofdstuk 6. Wie iets wil veranderen: hoofdstuk 8 (regels), 13 (bevindingen) en 14 (voorstellen en de open beslissingen voor Robert). De termen staan in hoofdstuk 3, de cijfers met hun meetwijze in hoofdstuk 12.

---

## 1. Kernpunten

De werkplaats is in twee weken niet van vorm veranderd, wel van inhoud: dezelfde sessies, skills en bewakingslussen, maar een omgedraaide SAT-grondwaarheid, een privé-register, een nieuw beta-ritme en een handvol nieuwe poorten. De twaalf punten hieronder beschrijven de stand van 2026-11-29; §1.1 zet de wijzigingen sinds 2026-11-15 op een rij.

1. **Een coördinerende sessie is het knooppunt; ontwikkelsessies draaien de cyclus** (hoofdstuk 5).
   - De coördinator legt beslissingen per Discord-DM aan Robert (maintainer) voor, geeft bench-aanvragen door en start de publieke beta's (`CLAUDE.md:18`, `:22`, `:117-118`). Volgens de taaknotities wijst hij ook taken toe en geeft hij het GO voor een push; dat staat in geen regelbestand (§5.2).
   - Ontwikkelsessies draaien `/implement-next-task` in een eigen worktree; één bench-tester is de enige die hardware flasht (`CLAUDE.md:22`).
   - Sessies dragen sinds half november rolnamen zoals `otgw-dev`, `otgw-architect` en `otgw-docs`. Die namen staan in taken en ADR's, maar niet als definitie in een regelbestand (§5.1, F28).
2. **Het werk is verdeeld per modelfamilie** (§5.3). Sonnet implementeert, Haiku draait de gates, Opus zoekt de fout en de hoofdsessie leest het ruwe bewijs zelf (`.claude/skills/implement-next-task/SKILL.md:29-43`). In de 1.312 commits zonder merges sinds de vorige peildatum dragen 879 een co-auteurtrailer van de Opus-familie en 421 een van de Sonnet-familie (§12.1).
3. **BlueFlame Bot is de stem van de werkplaats, geen apart programma** (hoofdstuk 6).
   - Het is de Discord-identiteit waaronder sessies lezen en schrijven (`docs/guides/discord-mcp-server.md:17-18`), en sinds eind november ook de naam van de comms-sessie die de meldingen na een release bezit (`.claude/skills/beta-release-2x/SKILL.md:360-361`).
   - De drie bewakingslussen (`/backlog_discord`, de GitHub-sweep en `/check_otgw_issues`) zijn niet gewijzigd; wat veranderde is wat de bot zegt en aan wie (§6.6, §6.7). `#nederlandse-ondersteuning` krijgt altijd Nederlands, en de OTGW32 mag sinds 2026-11-22 publiek bij naam genoemd worden, zonder verkoopdatum, prijs of winkel en zonder Discord-aankondiging van de hardware tot Robert dat zegt (`CLAUDE.md:27`; `.claude/rules/discord.md:5`).
4. **Mensen beslissen, agents voeren uit** (hoofdstuk 4). Robert beslist over scope, prioriteit, waivers en releases; Sergeant D (SAT-ontwerper) over SAT-gedrag; testers leveren input en bewijs, en hun verzoeken worden taken met `needs-maintainer-ok` (`CLAUDE.md:18`). Vijf acties zijn een harde stop die per keer Roberts expliciete ja vraagt; drie staande mandaten (push naar `dev`, push naar `otgw-1.x.x`, publieke 2.x-beta) lopen zonder vraag door (§4.6).
5. **De SAT-grondwaarheid is omgedraaid** (§9.9, gewijzigd 2026-11-21). De vastgelegde besluiten van Sergeant D en Robert en de eigen implementatie zijn leidend; Alex Wijns SAT is referentie, sinds 2026-11-28 op de laatste 5.x-release (`.claude/rules/sat-ground-truth.md:6-15`; `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:3-5`).
6. **Het SAT-register is privé** (§9.8, gewijzigd 2026-11-21). Register en vragenwachtrij staan in de submodule `docs/sat/decisions/`; publieke bestanden noemen entries alleen op nummer (`.claude/rules/sat-ground-truth.md:12`; `.gitmodules:10-13`). Gevolg: de eerste rang van de grondwaarheid is in een publieke checkout niet te controleren, en de bijbehorende tests slaan zichzelf over (F20).
7. **Vragen aan Robert gaan per DM, en wat hij zei wordt letterlijk aangehaald** (§4.7, §6.6). DM is de standaard, met een interactieve uitzondering per batch (`CLAUDE.md:19`). Tijden, datums en getallen die aan Robert of Sergeant D worden toegeschreven, komen uit een read-back of uit `date` (`.claude/rules/discord.md:33-39`). Een statusbericht citeert de uitvoer van `git rev-parse --short HEAD` of de eerste regel van het buildlog (`CLAUDE.md:28`).
8. **Kwaliteit zit in poorten die weigeren, en er kwamen er bij** (hoofdstuk 7 en 8). Naast de bestaande git-hooks, `evaluate.py` (43 checkfuncties), de build-lock en het postscript zijn er nu een taak-id-controle in pre-commit (`.githooks/pre-commit:43-58`), een pre-push-hook (`.githooks/pre-push:1-23`), een tijdcontrole in commit-msg (`.githooks/commit-msg:85-101`) en een head-check vóór de build (`scripts/assert-head.sh:1-5`). De metingen rond een benchrun draaien op de NAS (`docs/guides/agent-build-and-bench.md:135-140`).
9. **Publieke beta's volgen een venster, geen slots** (§7.9). Hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00, alleen met een kandidaat die zijn soak van 60 minuten afrondde (`.claude/skills/beta-release-2x/SKILL.md:49-52`). Tussen de peildata verschenen 19 publieke beta-tags, van beta.339 tot en met beta.503 (§12.1). Na elke release licht de comms-sessie de aanvragers in en vertelt zij Sergeant D wat er in SAT veranderde (`.claude/skills/beta-release-2x/SKILL.md:360-361`).
10. **De harde stops rusten op afspraak** (§4.6, §8.6). De projectinstelling zet `defaultMode` op `bypassPermissions` (`.claude/settings.json:8`) en geen hook bewaakt een push naar `main` of een force-push; de nieuwe pre-push-hook controleert alleen taak-id's (`.githooks/pre-push:1-6`).
11. **De kennisbank groeit ongelijk** (hoofdstuk 9, 10 en 12). De backlog ging van 477 naar 768 actieve taken en het ADR-corpus van 245 naar 289 bestanden. De codegraaf is van 2026-07-26 (`graphify-out/GRAPH_REPORT.md:1`) en de getrackte OpenWolf-buglog staat stil op 224 entries (S12.2, S12.3).
12. **De risico's zitten in wat van een gewijzigde regel is afgeleid** (hoofdstuk 13 en 14). F1-F8 blijven opgelost; van F9-F19 is geen enkele volledig opgelost (F11 deels); er zijn negen nieuwe bevindingen, F20-F28. Het patroon: de kernregel is gewijzigd, maar skills, documenten, tests en taakstatus volgen niet, en geen poort ziet dat verschil (hoofdstuk 13, eerste alinea). Hoofdstuk 14 geeft 23 voorstellen en zes vragen voor Robert.

### 1.1 Wat veranderde sinds 2026-11-15

Tussen de twee peildata kwamen er op `dev` 1.351 commits, 171 prerelease-bumps (beta.327 naar beta.503), 44 ADR-bestanden en 290 taakbestanden bij (§12.1). De tijdlijn toont de wijzigingen die de werkplaats zelf raken: regels, rollen, kanalen en poorten.

```mermaid
timeline
  title Workshop changes between 2026-11-15 and 2026-11-29
  section Scope and principles
    Nov 16 : 2.0.0 stable gate redefined : App size check in the build : Manual CI workflow for web UI leak test
    Nov 20 : Principles Explain the number and Sequence verifiable units : Repo clean-up questions D1 to D7 decided
  section SAT and channels
    Nov 21 : SAT ground truth flipped by ADR-292 : SAT register moved to a private submodule : Dutch in the Dutch support channel : Measurements run on the NAS
    Nov 22 : OTGW32 may be named in public
  section Gates and releases
    Nov 25 : 29 duplicate task ids renumbered, pre-commit check added : One command beta publish script : Release docs inside the candidate commit
    Nov 26 : DM default and status report rules in the core block : Verbatim times rule : Pre-push hook, commit time check, head check : ADR-300 replaces ADR-165
    Nov 27 : Beta window, one per 3 hours from 07.00 to 22.00 : Standing orders to notify requesters and Sergeant D : OTGW32 silent launch rule
    Nov 28 : SAT reference follows the latest 5.x release : Tag beta.503
    Nov 29 : PR 703 closed, this refresh starts as TASK-3170
```

| Datum | Wijziging | Gevolg voor de werkplaats | Bron |
|---|---|---|---|
| 2026-11-16 | De poort voor 2.0.0 stable is TASK-1740; het SAT-low-load-epic TASK-1412 gaat naar 2.1.0 | Een kleinere set taken blokkeert de stabiele release | `docs/process/directive-changelog.md:30`, `:42` |
| 2026-11-16 | App-groottecheck in de build; achtste GitHub-workflow `webui-chrome-leak.yml`, alleen handmatig | De build weigert een te groot image; de workflow is geen poort (§7.3, §7.7) | commit `1083bc80e`; `.github/workflows/webui-chrome-leak.yml:1-12` |
| 2026-11-20 | Ontwerpprincipes "Explain the number" en "Sequence verifiable units" | Elke meting noemt vooraf wat het besluit zou veranderen en achteraf wat het getal begrenst; werk in kleine, toetsbare eenheden (hoofdstuk 8) | `CLAUDE.md:65-66`; `docs/process/directive-changelog.md:31` |
| 2026-11-20 | Robert beslist de opruimvragen D1-D7 van TASK-2955 | Besloten, maar deels niet uitgevoerd: de watermerken zijn nog getrackt (F15, F26) | `docs/plans/2026-11-20-repo-cleanup-plan.md:185` |
| 2026-11-21 | SAT-grondwaarheid omgedraaid: ADR-292 vervangt ADR-196 | Eigen implementatie en vastgelegde besluiten leidend, Alex Wijns SAT referentie; skills, documenten en tests volgen nog niet overal (§9.9, F21) | `.claude/rules/sat-ground-truth.md:6-15`; `docs/process/directive-changelog.md:17`, `:41` |
| 2026-11-21 | SAT-register en vragenwachtrij naar de privé-submodule `docs/sat/decisions/` | Publieke bestanden noemen alleen entrynummers; tellingen van het register zijn op HEAD niet meer meetbaar (§9.8, §12.2, F20) | `.claude/rules/sat-ground-truth.md:12`; `.gitmodules:10-13`; commit `0c59f2db0` |
| 2026-11-21 | `#nederlandse-ondersteuning` altijd in het Nederlands | Eén kanaal wijkt af van "Answer in English" (§6.6) | `CLAUDE.md:27` |
| 2026-11-21 | Alle metingen tegen een unit draaien op de NAS; host-harnassen bouwen ook buiten Windows | De laptop flasht, de NAS meet; de tools staan in `scripts/nas-bench/` (§7.5, §11.7) | `docs/guides/agent-build-and-bench.md:135-142`; `scripts/run_tests.py:192-193` |
| 2026-11-22 en 2026-11-27 | OTGW32 mag publiek bij naam; stille lancering: geen Discord-aankondiging van de hardware tot Robert dat zegt | Docs, release notes en GitHub noemen de OTGW32; geen verkoopdatum, prijs of winkel (§6.6) | `CLAUDE.md:27`; `.claude/rules/discord.md:5`; `docs/process/directive-changelog.md:34` |
| 2026-11-25 | 29 dubbele taak-ID's opgelost door 35 archiefbestanden te hernummeren; pre-commit weigert een tweede bestand met hetzelfde id | De backlog-CLI weigert geen ID meer als dubbelzinnig (§9.4) | commit `78571bc20`; `.githooks/pre-commit:43-58` |
| 2026-11-25 | `scripts/beta_publish.py`: één commando van gesoakte build tot gepubliceerde beta; release-docs in de kandidaatcommit | De gesoakte binary is de gepubliceerde binary; het script post zelf niets op Discord (§7.9) | `scripts/beta_publish.py:1-18`; `.claude/skills/beta-release-2x/SKILL.md:76-77` |
| 2026-11-26 | Kernregels "DM default" en "Status reports" in het AGENT-CORE-blok | Het blok geldt woordelijk voor Claude, Codex en Copilot (§5.7, §8.1) | `CLAUDE.md:19`, `:28` |
| 2026-11-26 | Tijden, datums en getallen van Robert of Sergeant D alleen letterlijk, met bron | Geldt voor skills, ADR's, registerentries en publieke posts; de beta-skill voldoet er zelf niet aan (F24) | `.claude/rules/discord.md:33-39` |
| 2026-11-26 | Pre-push-hook, tijdcontrole in commit-msg en `scripts/assert-head.sh` (retro) | Vier git-hooks in plaats van drie; de harde stops bewaken ze niet (§8.4, F14) | `.githooks/pre-push:1-23`; `.githooks/commit-msg:85-101`; `scripts/assert-head.sh:1-5` |
| 2026-11-26 | ADR-300 vervangt ADR-165: de web-UI houdt hoogstens zoveel API-calls open als het apparaat meldt (`rest_max_inflight`), 2 als het niets meldt. Dezelfde dag kwam er een evaluate-check bij voor ADR-265, `check_mqtt_pacer_wiring` | Kernregel en drifttest aangepast; in firmware en frontend staat de grens op HEAD nog op 2 (§8.5). `evaluate.py` telt 43 checkfuncties (§10.8) | `CLAUDE.md:23`; `docs/process/directive-changelog.md:46`; `evaluate.py:1976` |
| 2026-11-27 | Publieke beta's: hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00; vervangt de vierslotsregel en de uurslots van 2026-11-25 en de slots van 08:00 en 20:00 | Het staande mandaat van 2026-11-14 blijft; het ritme is een venster (§4.6, §7.9) | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:49-52`; `docs/process/directive-changelog.md:32`, `:40` |
| 2026-11-27 | Twee staande opdrachten: aanvragers inlichten bij publicatie, en Sergeant D vertellen wat er in SAT veranderde | De comms-sessie (BlueFlame) bezit twee stappen in beide release-skills; `CLAUDE.md` kent de rol niet (§6.7, F9) | `.claude/skills/beta-release-2x/SKILL.md:360-361`; `.claude/skills/release-2x/SKILL.md:217-218` |
| 2026-11-27 | Release notes van een beta in gewone taal, volledig, met de herkomst van de tests in een bijlage | Releaseteksten zijn leesbaar voor testers (§6.6) | `docs/process/directive-changelog.md:33` |
| 2026-11-28 | SAT-referentie: altijd vergelijken met Alex Wijns laatste 5.x-release (lokale kopie op 5.1.0) | De pin op een oude commit vervalt als maatstaf (§9.9) | `.claude/rules/sat-ground-truth.md:15`; `docs/process/directive-changelog.md:18` |
| 2026-11-29 | PR #703 met de versie van 2026-11-15 gesloten; deze versie start vanaf de huidige `dev` | F9-F19 en P1-P10 stonden nooit op `dev` (hoofdstuk 13, 14) | `backlog/tasks/task-3170 - Docs-refresh-the-agentic-setup-architecture-description-to-the-setup-on-dev-of-2026-11-29-successor-of-TASK-1984-PR-703-closed.md:22` |

Wat niet veranderde: het aantal skills (11), commands (2), eigen agentdefinities (1) en Copilot-profielen (13), de drie bewakingslussen van de bot, en de regel dat alleen de bench-tester flasht (§12.1, §6.4, `CLAUDE.md:22`).

---

## 2. Het geheel in één beeld

Drie platen en één diagram tonen de werkplaats als geheel. De overzichtsplaat zet alles op één blad, plaat A is de eenvoudigere kaart van de zones, plaat B (hoofdstuk 6) zoomt in op BlueFlame Bot. Alle drie dragen de peildatum 2026-11-29 in de kop; het zonediagram hieronder is de versie die in elke Markdown-weergave leesbaar is.

![Overview plate: OTGW agentic workshop, architecture at a glance](images/agentic-setup-overview.png)

*Overzichtsplaat "architecture at a glance" (2560 × 1440, [SVG](images/agentic-setup-overview.svg); kop: "as of 2026-11-29 · dev 0243dfbfc · firmware 2.0.0-beta.503"). Van boven naar beneden:*

- *Mensen en kanalen. Vijf groepen (eindgebruikers, alleen-lezen-leden, alpha-testers, Sergeant D, Robert) boven zes kanalen (Tweakers, GitHub, Discord-support, `#alpha-testing`, `#dev-sat-mqtt`, de DM met de maintainer). Rechts de matrix "who decides what", met de rij voor de publieke 2.x-beta als "max 1 per 3 h, 07-22 h" onder staande toestemming en de harde stops als "per-action yes via DM".*
- *Midden: BlueFlame Bot als "a persona, not a program", met links zijn drie bewakingslussen en rechts de spelregels, waaronder "English, Dutch in #nederlandse-ondersteuning", "OTGW32 may be named · no date, price, shop" en "SAT claim: our code + recorded decisions, cited". Daaronder de sessies (ontwikkellanes, coördinator, bench-tester, comms-sessie), de subagents per modelfamilie en de andere agents met hetzelfde kernblok.*
- *Links: de regellagen naast wat een wijziging echt tegenhoudt. Een gevuld schild met "REFUSES" is een poort die weigert (Claude-hooks, git-hooks, `evaluate.py`, scripts); "LOCAL ONLY", "AFTER PUSH", "JUDGEMENT" en "NO GATE" markeren tests, CI, review en afspraak. Onder het blok staat dat de harde stops in de repo conventie zijn.*
- *Rechts: de kennisbank met omvang (SAT-register en open vragen als privé-submodule), de ADR-kit met de vier poorten en het handhavingspad, waarin `adr-judge` in pre-commit als "currently off by default" staat.*
- *Onder: de pijplijn van backlogtaak tot zip en ledger met onder elke stap wat hem laat weigeren, de vier producten (alpha-zip, beta 2.x, stable 2.x, 1.x LTS), de externe bronnen en de kerncijfers (503, 19 publieke beta's, 43 checks, 380 Python-tests, 11 + 2 skills en commands, 8 workflows, 1.351 commits).*

*De plaat telt 766 backlogtaken: dat is de stand op `dev`; deze checkout telt er 768, met de twee taakbestanden van de docs-branch (§12.1). De overige cijfers staan met hun meetwijze in hoofdstuk 12.*

![Plate A: reference wireframe of the agentic workshop](images/agentic-setup-plate-a.png)

*Plaat A, referentiewireframe in het lichte thema ([SVG](images/agentic-setup-plate-a.svg)). Bovenaan vier groepen mensen en zes kanalen; links kennis en regels (regels, ADR's en ADR-kit met "289 decisions · 10 binding", C4, het SAT-register als "private submodule · record first", de open vragen, Backlog.md, OpenWolf, graphify); in het midden de agentlaag met de vlam, zeven skills en commands, de subagents en daaronder de comms-sessie ("named BlueFlame"), de andere agents en de bench-tester; rechts de pijplijn in negen genummerde stappen; onderaan de externe kennis (waaronder "Alex Wijn SAT 5.x") en wat naar buiten gaat (beta 2.x als "max 1 per 3 h · 07-22 h"). De plaat tekent de subagents en de pijl "executes" naar de pijplijn bij de vlam; volgens de skill horen die bij de ontwikkelsessie die de cyclus draait (§5.3), zoals het diagram hieronder laat zien. Bedoeld als layoutbasis voor een image generator, zie [de beeldbrief](agentic-setup-image-brief.md). Plaat B over BlueFlame Bot staat aan het begin van hoofdstuk 6.*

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
  SUB["SUBAGENTS<br/>Sonnet · Haiku · Opus · advisor"]:::agent
  BT["BENCH TESTER<br/>the only one that flashes<br/>measurements run on the NAS"]:::agent
  OA["OTHER AGENTS<br/>Codex · Copilot · CI Claude"]:::agent
  KN["KNOWLEDGE AND RULES<br/>rules · ADRs and ADR kit · C4<br/>Backlog.md · OpenWolf · graphify"]:::store
  REG["SAT REGISTER AND QUEUE<br/>private submodule<br/>public files cite entry numbers only"]:::store
  EXT["EXTERNAL KNOWLEDGE<br/>OpenTherm matrix · OpenTherm spec<br/>Alex Wijn SAT 5.x as reference · toolchains"]:::ext
  P["PIPELINE AND GATES<br/>task · plan · red to green · review<br/>gates · bump · build · bench · push<br/>GitHub Actions CI on push"]:::gate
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

Twee dingen staan anders in beeld dan op 2026-11-15. Het SAT-register is een eigen knoop geworden: het staat sinds 2026-11-21 in een privé-submodule en is de eerste rang van de SAT-grondwaarheid (`.claude/rules/sat-ground-truth.md:11-12`). En Alex Wijns SAT staat bij de externe kennis als referentie in plaats van als tweede waarheid (`.claude/rules/sat-ground-truth.md:15`). Op plaat A staan kennis en regels links, de pijplijn rechts, de externe kennis linksonder en wat naar buiten gaat rechtsonder.

---

## 3. Definities

Dit hoofdstuk legt de projecteigen termen vast die de rest van het document gebruikt, in de betekenis die op 2026-11-29 geldt. Waar het project zelf een term definieert (`CLAUDE.md`, de regelbestanden onder `.claude/rules/`, skills, ADR's, scripts), volgt de definitie die bron en staat de vindplaats in de laatste kolom. Sinds de vorige peildatum (2026-11-15) zijn vijf dingen veranderd die veel definities raken: de SAT-grondwaarheid is omgedraaid (ADR-292, 2026-11-21), het beslisregister is een privé-submodule geworden (2026-11-21), het beta-ritme is een venster in plaats van twee slots (2026-11-27), DM is de standaard met een interactieve uitzondering per batch (2026-11-26), en de OTGW32 mag publiek bij naam genoemd worden (2026-11-22 en 2026-11-27). Termen die alleen in de praktijk bestaan en in geen regelbestand staan (rolnamen, de delegaties van Robert) zijn als zodanig gemarkeerd.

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
  SM["Standing mandate<br/>one beta per 3 h, 07:00 to 22:00"]:::gate
  REG[("Decision register<br/>private submodule")]:::store
  ZIP["Alpha zip<br/>BlueFlame Build Bot webhook"]:::ship
  LED[("Alpha ledger<br/>posted or covered")]:::store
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
  DV -->|"bench request via coordinator"| BT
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
| **Maintainer** | Robert: beslist over scope, prioriteit, waivers en releases, en legt samen met Sergeant D de SAT-besluiten vast. Open vragen gaan per Discord-DM via de coördinator. | `CLAUDE.md:18`, `:62`; `.claude/rules/sat-ground-truth.md:11` |
| **SAT-ontwerper** | Sergeant D: ontwierp SAT op papier, "stays the SAT designer and decides SAT behaviour". Zijn vastgelegde besluiten staan samen met die van Robert op rang 1 van de grondwaarheid (gewijzigd 2026-11-21). | `CLAUDE.md:18`; `.claude/rules/sat-ground-truth.md:8`, `:11` |
| **Alex Wijn** | Auteur van de SAT-integratie voor Home Assistant, de eerste implementatie van SAT in code. Onze firmware begon als port daarvan; zijn code is nu referentie, niet leidend (gewijzigd 2026-11-21). | `.claude/rules/sat-ground-truth.md:8`, `:15` |
| **Tester** | Alpha- of betatester die builds flasht en captures levert; levert input en bewijs, nooit besluiten. Een verzoek wordt een taak met het label `needs-maintainer-ok`. | `CLAUDE.md:18`; `.claude/commands/backlog_discord.md:21` |
| **Read-only lid** | Discord-lid dat één antwoord krijgt: "Changes go through Robert." | `docs/guides/discord-mcp-server.md:60-61` |
| **Eindgebruiker** | Melder in een supportkanaal, op GitHub of op Tweakers; bewaakt door `/check_otgw_issues`. | `.claude/commands/check_otgw_issues.md:24`, `:46`, `:62`, `:83` |
| **Aanvrager** (nieuw sinds 2026-11-15) | Gebruiker of tester die een idee, feature of taak aandroeg. Krijgt bij publicatie één korte melding per release, op de plek waar hij het vroeg (staande opdracht van Robert, 2026-11-27). | `.claude/skills/beta-release-2x/SKILL.md:360`; `.claude/skills/release-2x/SKILL.md:217` |
| **People-bestand** | `.claude/discord-people.local.md`: namen, ID's en regels per persoon. Lokaal en gitignored; de repo bevat alleen het sjabloon. | `.claude/commands/backlog_discord.md:19`; `.gitignore:47`; `docs/guides/second-machine-setup.md:11` |

### 3.3 Rollen: agents en persona's

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **BlueFlame Bot** | De Discord-identiteit (botaccount) waaronder een Claude Code-sessie leest en schrijft, via de lokale `discord-mcp`-server. Geen programma met eigen logica: het gedrag staat in commands, skills en regelbestanden. Ook de genummerde DM-vragen aan Robert gaan onder deze naam ("BlueFlame Bot DM" in ADR-tekst). Zie hoofdstuk 6. | `docs/guides/discord-mcp-server.md:18`; `.claude/rules/discord.md:12`; `docs/adr/ADR-295-emergency-heap-recovery-drops-the-ws-clients-by-aborting-their-tcp-connections-instead-of-a-websocket-close-partly-supersedes-adr-107-action-1.md:123` |
| **BlueFlame** (als agentnaam; nieuw sinds 2026-11-15) | In de release-skills en in `scripts/beta_publish.py` de naam van de comms-sessie: "The comms session (BlueFlame)", "BlueFlame does the Discord posting". Hetzelfde woord betekent dus het botaccount en één sessie (S3.3). | `.claude/skills/beta-release-2x/SKILL.md:360-361`; `scripts/beta_publish.py:18` |
| **BlueFlame Build Bot** | De webhook op `#alpha-testing` waarmee `scripts/discord-post-build.sh` de flash-zip post. Een aparte afzender naast het botaccount; de webhook-URL staat buiten de repo en wordt nooit afgedrukt. | `backlog/archive/tasks/task-1313 - Post-the-combo-flash-zip-to-alpha-testing-via-webhook-after-each-build.md:32`; `scripts/discord-post-build.sh:2`, `:9-11` |
| **Coördinator** (coördinerende 2.0.0-sessie) | De sessie die het knooppunt tussen sessies en maintainer vormt. Zij beheert het DM-kanaal met Robert, stempelt een interactief antwoord met `date`, krijgt elke build-aankondiging, kondigt build- en push-freezes af, geeft bench-aanvragen door, post het verslag in `#alpha-testing`, houdt het alpha-ledger bij, en start en publiceert de publieke beta. Welke sessie de rol op de peildatum draagt: niet gevonden in de repo. | `CLAUDE.md:18-19`, `:62`, `:117`; `.claude/rules/discord.md:21-22`; `.claude/skills/beta-release-2x/SKILL.md:79-82`; `docs/guides/worktrees.md:19` |
| **Comms-sessie** | Eén eigenaar van het concept van de releasenotities en van de Discord-post, bijgewerkt na elke push. Sinds de staande opdrachten van 2026-11-27 ook eigenaar van twee stappen na elke release: de aanvragersmelding en het SAT-wijzigingsbericht. In taaknotities stelt zij ook de SAT-vragen aan Sergeant D en legt zij registerentries vast (hoofdstuk 6). `CLAUDE.md` definieert de rol niet (S3.2). | `.claude/skills/beta-release-2x/SKILL.md:89-90`, `:113-114`, `:360-361`; `.claude/skills/release-2x/SKILL.md:217-218`; `backlog/tasks/task-3039 - SAT-the-PWM-ON-time-counts-once-per-flame-on-phase-and-freezes-in-continuous-instead-of-resetting-entry-475-Sergeant-D.md:100`; `backlog/tasks/task-2993 - SAT-PWM-duty-always-with-the-live-flow-no-held-BT-entry-437-Sergeant-D.md:53` |
| **Bench-tester** (`otgw-bench-tester`) | De enige agent die een unit flasht (USB of OTA) en benchtests draait, sinds de directive van 2026-11-11; daarvoor heette hij `otgw-cycle`. Beheert elke hardware-unit "on the laptop", kiest de tests, legt het bewijs vast en vinkt de bench-AC's af. `.claude/agents/` bevat alleen `otgw-device-verify.md`: een agentdefinitie voor de bench-tester is niet gevonden in de repo. | `CLAUDE.md:22`, `:119`; `docs/guides/agent-build-and-bench.md:74-76`; `backlog/tasks/task-1826 - Process-one-bench-tester-agent-flashes-and-tests-every-unit-developers-request-it.md:23` |
| **Ontwikkelsessie** (developer) | Sessie die een taak implementeert: hosttests rood op de oude code en groen op de fix, `python evaluate.py --quick`, eigen bump, commit en een esp32-combo-build; daarna een bench-aanvraag via de coördinator en pas na het OK een push. | `CLAUDE.md:118` |
| **Hoofdsessie** | De sessie die `/implement-next-task` draait en elke stap aanstuurt: ontwerp, advisor-aanroepen, het eindoordeel over bewijs en elke Discord-post. Zij vraagt de bench-run aan "through the coordinator" en meldt aan "the coordinating session": hoofdsessie en coördinator zijn verschillende rollen. | `.claude/skills/implement-next-task/SKILL.md:9`, `:29-30`, `:255`, `:259` |
| **Subagent** | Door de hoofdsessie gestarte agent met een smalle opdracht: implementeren (`sonnet`), poorten draaien en output letterlijk citeren (`haiku`), reviewen (`sonnet` per lens plus één `opus` op correctheid). Bumpt, commit en pusht niet. | `.claude/skills/implement-next-task/SKILL.md:35-37`, `:42` |
| **Rolnaam** (praktijk; nieuw sinds 2026-11-15) | Naam waarmee een sessie in taaknotities en ADR's tekent, zoals `otgw-architect`, `otgw-docs` en `otgw-bench-tester`. In geen regelbestand vastgelegd; alleen de bench-tester staat in `CLAUDE.md`. | `backlog/tasks/task-2955 - Repo-hygiene-clean-up-the-OTGW-firmware-repository-without-losing-anything.md:34`, `:38`; `docs/sat/alex-sat-5.1.0-delta.md:11` |
| **Andere agents** | Codex (`AGENTS.md`) en GitHub Copilot (`.github/copilot-instructions.md`). Ze delen het AGENT-CORE-blok met `CLAUDE.md`; waar ze afwijken, wint `CLAUDE.md`. | `CLAUDE.md:15`; `tests/test_agent_core_block.py:3-7` |

### 3.4 Zeggenschap: stops, mandaten en labels

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **Harde stop** | Actie die Roberts expliciete ja voor die ene actie vraagt, als antwoord op een DM die actie en doel noemt: release, PIC flashen, push naar `main`, force-push, andermans PR mergen. Een algemeen "go on" telt niet. | `CLAUDE.md:18`, `:62` |
| **Staand mandaat** | Doorlopende toestemming met voorwaarden. Drie bestaan: push naar `origin/dev`, push naar `origin/otgw-1.x.x`, en sinds 2026-11-14 de publieke 2.x-beta via `/beta-release-2x` in haar publicatievenster. Een stabiele release houdt het ja per actie. | `CLAUDE.md:144-149`, `:18`; `docs/process/directive-changelog.md:29` |
| **Publicatievenster** (gewijzigd 2026-11-27; vervangt het beta-slot van 08:00 en 20:00) | Hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00, en alleen met een kandidaat die zijn soak van 60 minuten heeft afgerond; een venster zonder gesoakte kandidaat vervalt. Uitzondering: een fix voor een publieke beta die units breekt of laat crashen mag meteen uit. De uurslots van 2026-11-25 en de 12-uursregel van 2026-11-02 (08:00 en 20:00) zijn vervangen. De tag van `beta.503` viel om 22:48, na het venster (S3.18). | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:49-52`, `:70-71`; `docs/process/directive-changelog.md:32`, `:40`; `git for-each-ref refs/tags/v2.0.0-beta.503` |
| **DM-standaard** (nieuw sinds 2026-11-15, directive 2026-11-26) | DM is het standaardkanaal voor vragen aan Robert. Vraagt hij in de coördinatorsessie om interactief bevraagd te worden, dan geldt dat alleen voor die batch; de coördinator stempelt elk antwoord met `date` en noteert "interactive, HH:MM" naast zijn woorden. De standaard verandert niet. | `CLAUDE.md:19`; `.claude/rules/discord.md:39` |
| **Delegaties van Robert** (praktijk) | Twee uitspraken die de coördinator ruimte geven: "Ask me only if you really can't do it yourself. You have my permission." (2026-11-15) en "Je hebt mijn toestemming om zaken af te ronden" (2026-11-27), waarop taken zijn gesloten met veld- en benchcriteria als waiver. Beide staan alleen in taaknotities, niet in een regelbestand (S3.4). | `backlog/tasks/task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md:58`; `backlog/tasks/task-2986 - Move-the-bench-MQTT-broker-and-the-mqtt-job-from-the-laptop-to-the-NAS.md:40` |
| **`needs-maintainer-ok`** | Label op een taak die pas mag worden opgepakt na vrijgave door Robert. Het komt op wijzigingsverzoeken van testers; `/implement-next-task` slaat elke taak met dit label over. Op de peildatum dragen 15 actieve taken het label, waarvan 4 niet Done (hoofdstuk 12). | `CLAUDE.md:18`; `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:86`, `:121` |
| **Plan-checkpoint** | Het moment waarop het plan met Robert wordt gedeeld en op akkoord wacht. Binnen `/implement-next-task` vervangen een advisor-zelfreview en een melding in `#alpha-testing` die wachtstap. Harde stops blijven de cyclus stoppen, en een wijziging van hoe SAT de ketel regelt wacht op het OK van Sergeant D. | `CLAUDE.md:41`, `:52`; `.claude/skills/implement-next-task/SKILL.md:19-25`, `:168-176`; `.claude/rules/sat-ground-truth.md:26` |
| **Freeze** (build of push) | Door de coördinator afgekondigde periode waarin niet gebouwd of gepusht wordt. Een lane pusht pas als de poorten en de afgekondigde freezes het toelaten. Rond een publieke beta schrijft de skill juist geen freeze voor: alleen de bench-unit wordt vastgehouden. | `CLAUDE.md:25`, `:117`; `docs/guides/worktrees.md:19`; `.claude/skills/beta-release-2x/SKILL.md:103-104`, `:113` |
| **2.0.0-stabielpoort** (nieuw sinds 2026-11-15, directive 2026-11-16) | De poort voor de stabiele 2.0.0 is `TASK-1740` (met het entry-386-criterium); zij vervangt de eis van 2026-11-04 dat 2.0.0 wacht op veldvalidatie van SAT low-load. De taak staat op To Do, milestone 2.0.0; de stabiele 2.x is nog niet uitgebracht. | `docs/process/directive-changelog.md:30`, `:42`; `backlog/tasks/task-1740 - 2.0.0-stable-release-with-SAT-still-experimental-readiness-gate-Robert-2026-11-08-replaces-the-4-Nov-TASK-1412-gate-for-stable.md:6`, `:12` |
| **SAT low-load naar 2.1.0** (nieuw sinds 2026-11-15, directive 2026-11-16) | Het epic `TASK-1412` en zijn volledige poort verhuizen naar 2.1.0; 2.0.0 houdt alleen `TASK-1412.24`, `TASK-1412.25` en het host-LL-contract. Het taakbestand draagt milestone 2.1.0. | `docs/process/directive-changelog.md:30`, `:42`; `backlog/tasks/task-1412 - SAT-low-load-remediation-epic-ordered-implementation-bench-acceptance-and-field-proof.md:16` |

### 3.5 Werkeenheden en bewijs

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **Backlog-taak** | De eenheid van werk in Backlog.md (`TASK-NNN`). Elke wijziging begint met een taak. Lezen en schrijven gaat alleen via de `backlog`-CLI: nooit de MCP-server, nooit een directe bewerking van `backlog/tasks/*.md`. | `CLAUDE.md:20`, `:35`, `:48` |
| **AC / DoD** | Acceptatiecriteria en Definition of Done per taak. Een AC wordt alleen afgevinkt met bewijs uit de sessie die het produceerde: build-output, testrun, capture, screenshot. De bench-AC's vinkt de bench-tester af. | `CLAUDE.md:21`, `:22`, `:50` |
| **Oud-tegen-fix-bewijs** | Dezelfde reproductie faalt op de oude code en slaagt op de fix. Een groene run op alleen de fix is geen bewijs; een hosttest die de code nabouwt in plaats van aanroept, bewijst niets over die code. | `CLAUDE.md:21`, `:131-138` |
| **"Explain the number"** (nieuw sinds 2026-11-15, directive 2026-11-20) | Ontwerpprincipe voor metingen. Vooraf: welke uitkomst verandert het besluit, en wat is de ruisvloer. Achteraf: wat begrenst het getal, uit tellers of een profiel van de run zelf, en wat het anders kan meten (fouten, overgeslagen of gecachet werk, code die niet draaide, een bench-artefact, ruis). Aantal runs, spreiding en begrenzer blijven bij het getal. | `CLAUDE.md:65`; `docs/process/directive-changelog.md:31` |
| **"Sequence verifiable units"** (nieuw sinds 2026-11-15, directive 2026-11-20) | Ontwerpprincipe voor meerstapswerk: kleine eenheden die elk in een controleerbare toestand eindigen, en de volgende pas als de huidige groen is. De volgorde bewijst het werk: de falende test vóór de fix, de baseline vóór de behandeling. Elke commit staat op zichzelf. | `CLAUDE.md:66`; `docs/process/directive-changelog.md:31` |
| **Statusrapport** (nieuw sinds 2026-11-15, directive 2026-11-26) | Een bericht dat "committed", "pushed" of "build started" zegt, citeert de uitvoer van `git rev-parse --short HEAD` of de eerste regel van het buildlog, genomen nadat het commando terugkwam, in dezelfde aanroep. Nooit rapporteren vanuit het plan. `scripts/assert-head.sh <hash>` controleert vóór BUILD START dat de aangekondigde hash HEAD is. | `CLAUDE.md:28`; `scripts/assert-head.sh:2-5` |
| **Citeerregel voor toegeschreven tijden** (nieuw sinds 2026-11-15, directive 2026-11-26) | Elke tijd, datum of elk getal dat in een skill, ADR, registerentry of publieke post aan Robert of Sergeant D wordt toegeschreven, staat er letterlijk, met het bericht-ID. De tijd komt uit een REST-read-back of uit `date`, nooit uit het geheugen; een schatting heet `estimate, <who>`. | `.claude/rules/discord.md:33-39` |
| **Capture** | De diagnose-opname die een gebruiker draait met `capture-mqtt-debug.bat` of `.sh`: telnet, MQTT, browser, crashlog en ruwe OT-frames, met geheimen weggelakt. Sinds 2026-11-15 neemt de tool standaard alleen de eigen MQTT-topics van de gateway op (alles alleen met `--mqtt-all-topics`) en past de upload in één Discord-bijlage (grens 24 MB). Zonder capture wordt een bug niet gefixt; voor het eigen systeem van de gebruiker gaat een capture boven de equipment matrix. | `scripts/otgw_capture.py:2-14`, `:86`, `:3520-3522`, `:4048-4052`; `CLAUDE.md:124-127`; `.claude/rules/discord.md:31` |
| **Poort** (gate) | Geautomatiseerde controle die een stap kan weigeren: de git-hooks in `.githooks/`, `python evaluate.py --quick` zonder nieuwe FAIL, `python scripts/run_tests.py`, en de weigercontroles van het postscript en van `scripts/beta_publish.py`. | `CLAUDE.md:24`, `:26`; `scripts/discord-post-build.sh:13-15`; `scripts/beta_publish.py:5-9` |
| **Git-hooks** (uitgebreid sinds 2026-11-15) | Vier hooks in `.githooks/`. `pre-commit`: bumpcontrole en sinds 2026-11-25 pass 1b, die een dubbel taak-ID weigert. `commit-msg`: Pass 1 (TASK-NNN vereist), sinds 2026-11-26 Pass 1b (geen tijd in een `docs(adr)`- of `docs(skill)`-onderwerp die later is dan de auteursdatum), Pass 2 (taakbestand aanwezig). `post-checkout`: haalt submodules binnen in een nieuwe worktree. De adr-kit-controle en het adr-suggest-advies in `pre-commit` staan sinds 2026-05-31 standaard uit (`ADR_KIT_HOOK_DISABLE` en `ADR_KIT_SUGGEST_DISABLE` met standaardwaarde 1). | `.githooks/pre-commit:14-29`, `:43-47`, `:67-70`, `:121-123`; `.githooks/commit-msg:39`, `:85`, `:103`; `.githooks/post-checkout:2-6` |
| **Pre-push-hook** (nieuw sinds 2026-11-15, 2026-11-26) | `.githooks/pre-push` weigert een push waarin een toegevoegd taakbestand een ID hergebruikt dat `origin/dev` al onder een andere bestandsnaam heeft: twee worktrees kiezen hetzelfde volgende ID, en een rebase draait de pre-commit-hook niet. De hook roept `scripts/check_backlog_task_ids.py --pre-push` aan; omzeilen kan met `OTGW_TASKID_HOOK_DISABLE=1`. | `.githooks/pre-push:2-6`, `:23` |
| **Bench** | De fysieke testunits aan de werkplek van de maintainer, beheerd door de bench-tester. Flashen gaat eerst over WiFi-OTA (app via de safeboot-updater, filesystem via `/update?cmd=100`); USB alleen als OTA niet kan. | `CLAUDE.md:22`, `:119`; `docs/guides/agent-build-and-bench.md:77-79`, `:101-102` |
| **Bench-aanvraag** | Het verzoek van een ontwikkelsessie aan de coördinator om een benchrun, met de githash, het absolute artefactpad en het te controleren gedrag. | `CLAUDE.md:22`; `.claude/skills/implement-next-task/SKILL.md:259` |
| **NAS-bench** (nieuw sinds 2026-11-15, directive 2026-11-21) | Alle metingen tegen een unit draaien als jobs op de NAS (`terradisk`), nooit op de laptop: telnetloggers, REST-pollers, MQTT-abonnementen, soaks, captures, A/B-reruns en browserchecks. De hulpmiddelen staan in `scripts/nas-bench/` (`bench.sh`, `uicheck.sh`) en de jobs overleven een herstart van de laptop. | `docs/guides/agent-build-and-bench.md:135-144`, `:190-195` |
| **Bench-broker** (nieuw sinds 2026-11-15) | `otgw-bench-mqtt`: de MQTT-broker van de bench op de NAS (sinds 2026-11-21). Soak-preflight (2026-11-26): vóór de soakklok start meldt de unit `mqttconnected=true` tegen een broker die de bench bezit, en minstens 99 % van de health-samples moet dat tonen. De gids beschrijft de broker twee keer verschillend: als vaste container met `--restart unless-stopped` en als broker die per soakrun wordt gestart en weer verwijderd (S3.19). | `docs/guides/agent-build-and-bench.md:120-125`, `:173-176` |
| **Soak en soakniveaus** (gewijzigd 2026-11-25) | Duurloop zonder herstart als poort. Drie niveaus: 15 minuten per taak op de bench, 60 minuten op de releasebuild van een publieke beta (het einde van de soak is het publicatiemoment), en meer dan 24 uur vóór de stabiele release. Waarom 60 minuten: het uurblok draait pas boven een uptime van 3600 s. Een soak-waiver bestaat niet. | `.claude/skills/beta-release-2x/SKILL.md:59-65`, `:69`; `.claude/skills/release-2x/SKILL.md:58-62` |
| **Lane** | Een parallelle werklijn: een sub-branch voor echt parallel werk. Enkelvoudig werk commit direct op `dev`. Een lane wordt afgesloten zodra `git cherry origin/dev <branch>` laat zien dat het werk is geland: branch lokaal en remote weg, worktree weg. | `CLAUDE.md:25`, `:174`; `docs/guides/worktrees.md:13`, `:19-25` |
| **Worktree** | Een eigen git-werkmap per lopende sessie (`wt-<topic>`). Twee live sessies delen nooit een werkmap. Een achtergebleven map verhuist naar `RvdB/OTGW-worktree-leftovers/` en wordt niet blind verwijderd. Een nieuwe worktree krijgt zijn submodules van de `post-checkout`-hook. | `CLAUDE.md:25`, `:174`; `docs/guides/worktrees.md:25`, `:37`, `:45`; `.githooks/post-checkout:2-6` |
| **Build-lock** | Machinebrede vergrendeling in `build.py`: één build tegelijk over alle sessies en worktrees, hoogstens 6 compilerjobs (sinds 2026-12-19, TASK-3590), op `dev` alleen `esp32-combo`. Bouwen gaat alleen via `build.bat` of `./build.sh`. | `CLAUDE.md:116-117`; `docs/guides/agent-build-and-bench.md:7` |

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
  PUB["T publish<br/>tag the release commit, draft, verify, publish"]:::ship
  BP["beta_publish.py<br/>verdict and sha256 gates"]:::gate
  N1["Notices to requesters"]:::bot
  N2["SAT change post<br/>#dev-sat-mqtt"]:::bot

  D --> T75 --> T70 --> T62 --> SK --> PUB
  BP -.->|"runs phases 4 to 5"| PUB
  PUB --> N1
  PUB --> N2
```

| Term | Definitie | Vastgelegd in |
|---|---|---|
| **Lijnen** | `dev` is de 2.x-lijn (alleen ESP32-S3, async en FreeRTOS). `otgw-1.x.x` is de 1.x-onderhoudslijn (ESP8266). `main` is de laatste publieke release en wordt alleen in de releaseflow gepusht. `release/2.x` is de stabiele 2.x-lijn (besluit 2026-11-01) en merget nooit als geheel terug naar `dev`. | `CLAUDE.md:17`, `:152` |
| **OTGW32** (gewijzigd 2026-11-22 en 2026-11-27) | De OpenTherm Gateway OTGW32: een van de twee ondersteunde hardwareconfiguraties voor firmware 2.0, naast de OTGW Classic met een ESP32-S3-module. Mag publiek bij naam genoemd worden; een verkoopdatum, prijs of winkel die Robert niet gaf, wordt nooit genoemd. Het oude verbod om het bord publiek te noemen is vervallen. | `CLAUDE.md:17`, `:27`; `.claude/skills/beta-release-2x/SKILL.md:40-43` |
| **Stille hardwarelancering** (nieuw sinds 2026-11-15, 2026-11-27) | Noemen van de OTGW32 mag in docs en op GitHub, maar er komt geen Discord-aankondiging van de hardwarelancering tot Robert dat zegt. Staat in het regelbestand, de gids en de skill, niet in het AGENT-CORE-blok (S3.6). | `.claude/rules/discord.md:5`; `docs/guides/discord-mcp-server.md:64`; `docs/process/directive-changelog.md:34` |
| **Alpha-tag** (prerelease-tag) | De waarde van `_VERSION_PRERELEASE` waaraan een tester zijn build herkent; op `dev` nu `2.0.0-beta.N`. Elke commit die `src/OTGW-firmware/**` of `src/libraries/**` raakt, draagt een eigen bump via `bin/bump-prerelease.sh`; de pre-commit-hook controleert dat. Elke tag op `dev` wordt gepubliceerd (directive 2026-10-29). | `CLAUDE.md:24`, `:172`; `docs/guides/versioning-policy.md:5`; `.githooks/pre-commit:14-29`; `.claude/rules/discord.md:18` |
| **Build-stempel** | Wijzigingen die een build zelf in `version.h` en `version.hash` zet. Geen bump: terugzetten. Het postscript negeert ze bij zijn controle op een schone `src/`. | `CLAUDE.md:172`; `scripts/discord-post-build.sh:13-14` |
| **Alpha-zip** | `build/OTGW-firmware-esp32-combo-*-flash.zip`, de complete flashset van één build. Het postscript weigert als de githash van de zip niet HEAD is, als `src/` niet schoon is of als de zip groter is dan 10 MB. | `scripts/discord-post-build.sh:5`, `:13-15`; `docs/guides/agent-build-and-bench.md:44` |
| **Gedekte tag** (covered) | Een tag zonder eigen zip, die meelift op de volgende geposte zip; die post en zijn `-m`-regel noemen elke gedekte tag. | `.claude/rules/discord.md:20`; `scripts/alpha_ledger.py:15-16` |
| **Published-tags** | `published-tags.txt` en `published-posts.tsv` in `%LOCALAPPDATA%\OTGW-capture`, machinebreed gedeeld door elke worktree en sessie. Eén tag per geposte build; het script weigert een al gepubliceerde of niet-nieuwere tag. | `scripts/discord-post-build.sh:63-79`, `:143`; `docs/guides/second-machine-setup.md:13-14` |
| **Alpha-ledger** | `.claude/alpha-build-ledger.local.md` in de hoofd-dev-tree, gitignored, met de hand bijgehouden door de coördinator: welke tag is gepost of gedekt. Vóór elke post vergeleken met `git log -G"_VERSION_PRERELEASE"`; herbouwbaar met `scripts/alpha_ledger.py`. | `.claude/rules/discord.md:21-22`; `scripts/alpha_ledger.py:2-16`; `docs/guides/second-machine-setup.md:12` |
| **Alpha-track en publieke beta** | Elke firmwaretaak houdt haar eigen `2.0.0-beta.N`-bump en haar zip in `#alpha-testing` (alpha-track). Alleen de release in het venster krijgt een GitHub-prerelease (`--latest=false`) en een post in `#beta-testing`. Tussen de twee peildata verschenen 19 publieke beta-tags, `beta.339` tot en met `beta.503` (hoofdstuk 12). | `.claude/skills/beta-release-2x/SKILL.md:53-55`; `CLAUDE.md:161` |
| **T-75, kandidaatcommit en releasecommit** (gewijzigd 2026-11-25) | T is het publicatiemoment. Op T-75 stelt de coördinator de release samen en pusht de kandidaatcommit direct naar `dev`. De release-docs (notes, CHANGELOG, README-link) gaan ín die commit, vóór de build: geen docs-only releasecommit erbovenop, geen tweede build en geen tweede soak. De tag komt op die commit, niet op HEAD; de gesoakte binary is de gepubliceerde binary (sha256 gelijk). | `.claude/skills/beta-release-2x/SKILL.md:75-77`, `:91-100` |
| **`beta_publish.py`** (nieuw sinds 2026-11-15) | Eén commando voor Phase 4 tot 5 van de beta-skill, in tien stappen: preflight, soakverdict (PASS, minstens 60 minuten), buildbestanden en sha256, body, tag, SHA256SUMS, draft, publiceren, opnieuw downloaden, rapport. Een echte run vraagt `--yes-publish` en weigert tot twee dry runs op twee verschillende beta's in het dry-run-ledger staan. Het script post niets op Discord. | `scripts/beta_publish.py:2-22` |
| **Release notes in gewone taal** (nieuw sinds 2026-11-15, directive 2026-11-27) | Structuurregel voor de beta-notes: eerst een korte kop in gewone taal, dan "Which builds are in this beta", dan "What is new, in plain words": elke zichtbare toevoeging, wijziging en fix in één tot drie zinnen die een huiseigenaar begrijpt. TASK-nummers alleen als "(ref: TASK-NNN)", geen functie-, bestands-, ADR- of protocolnamen; interne zaken in één regel met een telling. | `.claude/skills/beta-release-2x/SKILL.md:136-146`; `docs/process/directive-changelog.md:33` |
| **Aanvragersmelding** (nieuw sinds 2026-11-15, staande opdracht 2026-11-27) | Na publicatie krijgt elke aanvrager één kort bericht per release, op de plek van zijn vraag: wat veranderde, wat wel en niet geverifieerd is, en de releaselink. Eigenaar: de comms-sessie; een ledger buiten de repo voorkomt dubbele meldingen. | `.claude/skills/beta-release-2x/SKILL.md:360`; `.claude/skills/release-2x/SKILL.md:217` |
| **Dry run vóór de go** (stabiele release; nieuw sinds 2026-11-15) | Optionele Phase 3b van `/release-2x`: de productiecommit lokaal bouwen en benchen zonder push of tag. Na Roberts go gaat exact dezelfde commit door, met een sha256-controle per asset; elke gewijzigde commit betekent opnieuw bouwen en benchen. | `.claude/skills/release-2x/SKILL.md:141-147` |
| **Watermerk** | Tijdstempelbestand `.claude/*_last_checked.txt` waarmee een command bepaalt wat nieuw is en of een run kan worden overgeslagen. `/backlog_discord` gebruikt `discord_backlog_last_checked.txt`; `/check_otgw_issues` gebruikt `discord_`, `github_` en `tweakers_last_checked.txt`. | `.claude/commands/backlog_discord.md:10`, `:16`; `.claude/commands/check_otgw_issues.md:24`; `.gitignore:74-78` |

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
| **AGENT-CORE-blok** | Het blok kernregels tussen de markers `AGENT-CORE START` en `END`, woordelijk gelijk in `CLAUDE.md`, `AGENTS.md` en `.github/copilot-instructions.md`. Een test bewaakt de gelijkheid; wijzigen gebeurt in alle drie tegelijk. Sinds 2026-11-26 telt het 12 punten (was 10): "DM default" en "Status reports" zijn nieuw. | `CLAUDE.md:12-29`; `tests/test_agent_core_block.py:1-11`; commits `03b4e44d4`, `f0b073eb0` |
| **Regelbestand** | Bestand onder `.claude/rules/`; er zijn er vijf (geteld met `ls .claude/rules/`). Drie zonder `paths:`-frontmatter laden in elke sessie (SAT ground truth, Discord, OpenWolf), twee alleen bij het lezen of bewerken van bestanden onder bepaalde paden (firmware-coding, navigation). De tabel in `CLAUDE.md` noemt `openwolf.md` niet (S3.12). | `CLAUDE.md:183-188`; `.claude/rules/firmware-coding.md:1-6`; `.claude/rules/navigation.md:1-6` |
| **Directive** | Gedateerde uitspraak van de maintainer die een regel wordt. Het overzicht van geldende en vervangen directives is `docs/process/directive-changelog.md`: 23 rijen onder "Directives in force" en 11 onder "Replaced directives" (hoofdstuk 12). De changelog is niet volledig: onder meer de DM-standaard en de soakniveaus hebben geen eigen rij (S3.17, → zie S8.1). | `CLAUDE.md:192`; `docs/process/directive-changelog.md:8-34`, `:36-50` |
| **Binding ADR** | Architectuurbesluit op patroonniveau met een geautomatiseerde poort in `evaluate.py` of `tests/` (ADR-080). De frontmatter `binding: true` is de bron van waarheid; `tests/test_adr_governance.py` faalt als de lijst in `CLAUDE.md` daarvan afwijkt. Ongewijzigd: 10 in de lijst; 12 ADR-bestanden dragen `binding: true`, waarvan ADR-122 en ADR-124 de status Superseded hebben (`grep -l '^binding: true' docs/adr/*.md`). | `CLAUDE.md:80-90`, `:112`; `scripts/adr_governance.py:91-95` |
| **Structurele ADR** | Architectuurbesluit dat bij review wordt gecontroleerd, zonder geautomatiseerde poort. | `CLAUDE.md:92` |
| **`rest_max_inflight`** (nieuw sinds 2026-11-15, ADR-300, 2026-11-26) | De grens voor gelijktijdige API-calls die het apparaat zelf meldt in `GET /api/v2/health`. De web-UI houdt hoogstens dat aantal calls in de lucht, en 2 als het apparaat niets meldt. ADR-300 vervangt ADR-165 (vaste grens 2). | `CLAUDE.md:23`; `docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:10-11`, `:133`; `docs/process/directive-changelog.md:46` |
| **ADR-kit** | Claude Code-plugin voor het schrijven, linten en bewaken van ADR's. `/adr-kit:context <topic>` gaat vooraf aan een architectuurwijziging; `/adr-kit:adr` schrijft een ADR. Een ADR gaat alleen van Proposed naar Accepted door vier poorten (Completeness, Evidence, Clarity, Consistency) en is daarna onveranderlijk: vervangen, niet bewerken. | `CLAUDE.md:178`; `.claude/adr-kit-guide.md:13`, `:42-47`; `.claude/settings.json:121-122` |
| **Enforcement-blok** | Optionele sectie `## Enforcement` aan het eind van een ADR: een JSON-blok dat `bin/adr-judge` leest. Declaratieve regels worden tegen de diff gecontroleerd; `llm_judge: true` laat een model de diff tegen de Decision-tekst beoordelen als de LLM-pass aan staat. Een ADR zonder blok slaat de judge stil over. In de pre-commit-hook van dit project staat die judge sinds 2026-05-31 standaard uit. | `.claude/adr-kit-guide.md:58-60`, `:80-81`; `.githooks/pre-commit:67-70` |
| **Grondwaarheid (SAT, ground truth)** (gewijzigd 2026-11-21, ADR-292 vervangt ADR-196) | De rangorde voor SAT-gedrag: (1) de vastgelegde correcties en besluiten van Sergeant D en de SAT-besluiten van Robert; (2) onze SAT-implementatie met de SAT-ADR's en `docs/sat/firmware-sat-spec.md`, waarbij een besluit wint van afwijkende code en die code een bug is; (3) de OpenTherm-specificatie, de application notes en velddata van testers; (4) als referentie, niet leidend: Alex Wijns SAT. Elke uitspraak citeert `file:line` en is in de huidige sessie geopend. | `.claude/rules/sat-ground-truth.md:6`, `:10-15`, `:18`; `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:4`, `:10-11` |
| **thermo-nova** (gewijzigd 2026-11-21) | De branch `releases/thermo-nova` van Alex Wijns SAT, waarvan commit `7beaaf5` (2026-03-18) het startpunt van onze port was. Niet langer een rang in de grondwaarheid: de rangorde van 2026-10-22 met de gepinde thermo-nova-code op rang 2 is vervangen. `docs/sat/thermo-nova-spec.md` (geschreven vanaf `7beaaf5`) is referentie; oudere citaten op `7beaaf5` blijven geldig. De pinregel (de pin alleen met opzet verplaatsen) is vervangen door de ververs-regel voor `SAT-develop/`. Een rest: `tests/test_thermo_nova_pin.py` bewaakt nog een sha256-manifest van `7beaaf5` voor de lokale kopie `other-projects/SAT-releases-thermo-nova` en noemt in zijn docstring ADR-196 als bron (S3.11). | `.claude/rules/sat-ground-truth.md:8`, `:15`, `:28`; `docs/process/directive-changelog.md:41`; `tests/test_thermo_nova_pin.py:2-7` |
| **Referentie-implementatie: Alex Wijns SAT 5.x en `SAT-develop`** (gewijzigd 2026-11-28) | Vergelijkingen gebruiken Alex Wijns laatste 5.x-release. De lokale kopie is `other-projects/SAT-develop/` op de commit in haar `UPSTREAM_COMMIT` (release 5.1.0 = `9c2fad9`); de mapnaam is historisch. Verversen gebeurt alleen met opzet, in één commit die tag en commit vastlegt. `docs/sat/alex-sat-5.1.0-delta.md` beschrijft wat 5.1.0 anders doet dan `7beaaf5`. In deze checkout is `other-projects` niet uitgecheckt. | `.claude/rules/sat-ground-truth.md:15`, `:28`; `docs/process/directive-changelog.md:18`; `docs/sat/alex-sat-5.1.0-delta.md:1-5`; `.claude/rules/navigation.md:21`, `:47` |
| **Vergelijkingsregel** (nieuw sinds 2026-11-15, 2026-11-21) | Verwijst Sergeant D naar thermo-nova of naar Alex Wijns SAT, dan is dat een reden om die code te bekijken, geen grondwaarheid. Hij krijgt de feitelijke verschillen, de voor- en nadelen en een aanbeveling; de vergelijking volgt het bewijs in beide richtingen. Een geclaimd verschil wordt pas gepubliceerd nadat een tweede lezer beide citaten heeft geopend. | `.claude/rules/sat-ground-truth.md:21`, `:27` |
| **Beslisregister** (pad gewijzigd 2026-11-21) | `docs/sat/decisions/sergeant-d-corrections.md`: één genummerde entry per correctie of besluit, vastgelegd in dezelfde sessie en vóór de wijziging waartoe het leidt. Oude entries worden nooit herschreven. Het oude pad `docs/sat/sergeant-d-corrections.md` is vervallen; het bestand bestaat niet meer op HEAD. | `.claude/rules/sat-ground-truth.md:11`, `:23`; `CLAUDE.md:27`; commit `0c59f2db0` |
| **Privé-submodule `docs/sat/decisions`** (nieuw sinds 2026-11-15, directive 2026-11-21) | Het register en de open-vragenwachtrij staan in de privérepo `OTGW-sat-decisions`, gemount als submodule; een van de 4 submodules van de repo. Publieke bestanden, commits, ADR's en Discord-posts verwijzen naar entries op nummer en citeren ze nooit. In een checkout zonder toegang is de map leeg en is het aantal entries niet te meten (hoofdstuk 12). | `.claude/rules/sat-ground-truth.md:12`; `.gitmodules:10-13` |
| **Open-vragenwachtrij** (pad gewijzigd 2026-11-21) | `docs/sat/decisions/open-questions.md`: de SAT-vragen voor Sergeant D met de status queued, asked, answered of dropped. Eén vraag per Discord-bericht, in het tempo van zijn aanwezigheid; een open vraag blokkeert de implementatie. | `.claude/rules/sat-ground-truth.md:25` |
| **SAT-wijzigingsbericht** (nieuw sinds 2026-11-15, staande opdracht 2026-11-27) | Na elke beta en stabiele release één post aan Sergeant D in `#dev-sat-mqtt`: de nummers van zijn entries die in deze release zijn doorgevoerd, wat de firmware nu doet (voor en na, in gewone taal), wat wel en niet getest is, en welke beta het draagt. Alleen wat werkelijk in de build zit. Eigenaar: BlueFlame. | `.claude/skills/beta-release-2x/SKILL.md:361`; `.claude/skills/release-2x/SKILL.md:218` |
| **Taalregel Discord** (gewijzigd 2026-11-21) | Antwoorden in het Engels, antwoord eerst, met de echte `<@ID>`-mention; in `#nederlandse-ondersteuning` altijd in het Nederlands. | `CLAUDE.md:27` |
| **Equipment matrix** | De OpenTherm Gateway-matrix van Schelte Bron (auteur van de PIC-firmware), opgebouwd uit OTmonitor-logs van gebruikers. Sinds de directive van 2026-11-11 de eerste bron bij elke vraag of een ketel of thermostaat werkt. "Best effort, not a guarantee"; ontbreekt een model, dan volgt een captureverzoek. | `.claude/rules/discord.md:26-31` |
| **C4-documentatie** | `docs/c4/`: context, componenten en code per onderdeel. Bepaalt welk component welke code bezit; wie dat niet kan noemen, leest eerst `docs/c4/c4-context.md`. | `CLAUDE.md:74`; `.claude/rules/navigation.md:10` |
| **OpenWolf** | Contextlaag in `.wolf/`: `anatomy.md` (bestandsindex), `cerebrum.md` (lessen en Do-Not-Repeat), `buglog.json`, `memory.md`. Hooks rond sessiestart, Read, Write en Stop houden haar bij. | `CLAUDE.md:1-5`; `.wolf/OPENWOLF.md:7-9`, `:13`, `:19`; `.claude/settings.json:17`, `:60`, `:70`, `:82` |
| **graphify** | Kennisgraaf van `src/` voor structuurvragen (`graphify query`, `path`, `explain`). Vult de C4-leesregels aan en vervangt ze niet. | `CLAUDE.md:179` |

### 3.8 Spanningen

Leidend is steeds `CLAUDE.md` met zijn regelbestanden (`CLAUDE.md:15`), tenzij de rij iets anders zegt.

| # | Spanning | De ene kant | De andere kant |
|---|---|---|---|
| S3.1 | **"Coördinator" heeft geen eigen definitie.** De rol draagt DM-kanaal, freezes, ledger en beta-publicatie, maar bestaat alleen als verwijzing in losse regels. | "by Discord DM (via the coordinator)"; "the coordinator owns the DM channel" (`CLAUDE.md:18`, `:62`) | geen sectie of agentbestand dat de rol beschrijft: niet gevonden in de repo; `CLAUDE.md:183-193` noemt geen bestand ervoor |
| S3.2 | **"Comms-sessie" heeft vaste stappen, maar geen regel.** Het onderdeel "wie de beta start" uit de vorige versie is opgelost: de coördinator start en publiceert zelf (`.claude/skills/beta-release-2x/SKILL.md:79-82`; `scripts/beta_publish.py:18`). → zie S6.1 | "The comms session (BlueFlame) owns this step" (`.claude/skills/beta-release-2x/SKILL.md:360`) | `CLAUDE.md` noemt de rol niet: niet gevonden in `CLAUDE.md:12-29` |
| S3.3 | **"BlueFlame" betekent twee dingen (nieuw).** → zie S6.2 | "The bot posts as **BlueFlame Bot**" (`docs/guides/discord-mcp-server.md:18`) | "Owner: BlueFlame" voor een sessie (`.claude/skills/beta-release-2x/SKILL.md:361`) |
| S3.4 | **De delegaties van Robert staan in geen regelbestand.** → zie S4.1 | "Ask me only if you really can't do it yourself" en de afrondwaiver van 2026-11-27, alleen in taaknotities (`task-1919:58`; `task-2986:40`) | Robert beslist over waivers (`CLAUDE.md:18`); de changelog heeft voor geen van beide een rij (`docs/process/directive-changelog.md:8-34`) |
| S3.5 | **"DM-standaard" staat naast "nooit interactief" (nieuw).** Het kernblok laat een interactieve batch toe; dezelfde `CLAUDE.md` verbiedt elders elke interactieve vraag. → zie S4.15 | "When Robert asks in the coordinator session to be asked interactively, that applies to that batch only" (`CLAUDE.md:19`) | "never as an interactive CLI question" (`CLAUDE.md:18`, `:62`) |
| S3.6 | **"OTGW32 publiek noembaar" tegenover de stille lancering (nieuw).** Beide gelden samen; het kernblok noemt de beperking niet. → zie S8.25 | "may be named in public" (`CLAUDE.md:27`) | "may be named in docs and on GitHub, no Discord announcement of the hardware launch until Robert says so" (`.claude/rules/discord.md:5`) |
| S3.7 | **"T-75" heeft twee beschrijvingen (nieuw).** Niet eenduidig: Phase 0 van de skill zet de release-docs in de kandidaatcommit; Phase 6.1 van dezelfde skill (`.claude/skills/beta-release-2x/SKILL.md:305-306`), de changelog-rij en de tags van beta.451, beta.452, beta.496 en beta.503 kennen een docs-only release-commit. Dit document leest Phase 0 als leidend en legt dat aan Robert voor (S7.5; hoofdstuk 14, vraag 6). → zie S8.24 | "docs-only release commit at T-75" (`docs/process/directive-changelog.md:32`) | "no docs-only release commit on top of the candidate" (`.claude/skills/beta-release-2x/SKILL.md:76-77`) |
| S3.8 | **"Harde stop" telt vijf of vier acties.** → zie S4.3 | vijf, met "merging someone else's PR" (`CLAUDE.md:18`) | vier: "PIC flash, release, push to `main` and force-push" (`CLAUDE.md:52`) |
| S3.9 | **"Alpha-tag" heet alpha, maar is nu een beta-nummer.** → zie S7.7 | "Every alpha tag on `dev` is published" (`.claude/rules/discord.md:18`) | "its own `2.0.0-beta.N` bump and its #alpha-testing zip (alpha track)" (`.claude/skills/beta-release-2x/SKILL.md:53-54`) |
| S3.10 | **`main` heeft twee definities.** | "`main` is the latest public release" (`CLAUDE.md:17`) | "`main` stays the 1.x stable line until 1.x is end-of-life" (`CLAUDE.md:152`) |
| S3.11 | **"Grondwaarheid" is omgedraaid, maar thermo-nova staat nog als eis in een skill en een command (nieuw).** → zie S5.17 en S9.24. De rang-1-bron is bovendien in een publieke checkout niet leesbaar. → zie S9.17 | onze implementatie op rang 2, Alex Wijns SAT als referentie (`.claude/rules/sat-ground-truth.md:13`, `:15`) | "the firmware is never the source of truth for SAT behaviour" en "needs a thermo-nova citation" (`.claude/skills/analyze-capture/SKILL.md:59-60`); "comparison with thermo-nova and the firmware" (`.claude/commands/backlog_discord.md:20`); de pintest noemt ADR-196 (`tests/test_thermo_nova_pin.py:6-7`, → zie S8.30) |
| S3.12 | **`CLAUDE.md` mist een regelbestand in zijn laadtabel.** → zie S8.14 | vier regelbestanden in de tabel (`CLAUDE.md:185-188`) | `.claude/rules/openwolf.md` bestaat en laadt in elke sessie |
| S3.13 | **De bench-tester heeft een naam maar geen definitie; rolnamen evenmin.** → zie S7.10 en S5.7 | "Only the bench-tester agent (`otgw-bench-tester`) flashes a unit" (`CLAUDE.md:22`) | `.claude/agents/` bevat alleen `otgw-device-verify.md` |
| S3.14 | **"Freeze" bestaat als begrip, de beta-skill schrijft er geen voor (nieuw).** → zie S5.9 | "announced freezes" (`CLAUDE.md:25`) | "No dev freeze"; "No push freeze" (`.claude/skills/beta-release-2x/SKILL.md:103`, `:113`) |
| S3.15 | **De watermerken staan in `.gitignore` en zijn toch getrackt.** → zie S6.19 | `.claude/discord_last_checked.txt`, `github_` en `tweakers_last_checked.txt` staan in `.gitignore:76-78` | dezelfde drie bestanden zijn getrackt (`git ls-files .claude`) |
| S3.16 | **Het pushmandaat definieert "build verifies" met een verboden commando.** → zie S7.1 en S8.8 | "`python build.py` returns exit 0" (`CLAUDE.md:148`) | "never `python build.py`" (`CLAUDE.md:116`) |
| S3.17 | **De directive-changelog definieert de vraagroute nog interactief.** → zie S8.1 | "Open questions go to Robert interactively" (`docs/process/directive-changelog.md:26`) | "DM is the default channel" (`CLAUDE.md:19`) |
| S3.18 | **"Publicatievenster" tegenover de tag van `beta.503` (nieuw).** De skill is leidend; de publicatietijd zelf staat niet in de repo. → zie S4.21 en S7.6 | "published 07:00 to 22:00" (`.claude/skills/beta-release-2x/SKILL.md:49-51`) | tag `v2.0.0-beta.503` op 2026-11-28 22:48:27 (`git for-each-ref refs/tags/v2.0.0-beta.503`) |
| S3.19 | **"Bench-broker" heeft twee definities (nieuw).** → zie S7.16 | "`otgw-bench-mqtt`, started for this run and removed afterwards" (`docs/guides/agent-build-and-bench.md:121`) | "Container `otgw-bench-mqtt` (eclipse-mosquitto, `--restart unless-stopped`" (`docs/guides/agent-build-and-bench.md:173-174`) |
| S3.20 | **"OTGW32 noembaar" tegenover oude verboden in de docs-skill (nieuw).** De directive van 2026-11-27 is leidend (`docs/process/directive-changelog.md:34`). → zie S5.18 en S7.23 | "may be named in the README, manuals and release notes" (`.claude/skills/update-docs-2x/SKILL.md:41`); `CLAUDE.md:27` | "no OTGW32" en een grep op `OTGW32` in de notes (`.claude/skills/update-docs-2x/SKILL.md:214`, `:220`, `:240`); doel "OTGW32=0" (`scripts/docs-scope-2x.sh:124-125`) |

Vervallen sinds de vorige versie: de term "beta-slot" (08:00 en 20:00, hoogstens één per 12 uur) is vervangen door het publicatievenster (`.claude/skills/beta-release-2x/SKILL.md:49-51`; `docs/process/directive-changelog.md:32`, `:40`), en de definitie van de grondwaarheid met thermo-nova op rang 2 is vervangen door ADR-292 (`docs/process/directive-changelog.md:41`).

---

## 4. Mensen, rollen en zeggenschap

Mensen beslissen, agents voeren uit. Twee personen hebben beslismacht: Robert (maintainer) over scope, prioriteit, waivers en releases, en Sergeant D (SAT-ontwerper) over SAT-gedrag (`CLAUDE.md:18`). Sinds 2026-11-21 is daarbij vastgelegd wat als SAT-waarheid geldt: onze eigen implementatie met de vastgelegde besluiten van Sergeant D én Robert is leidend, en de SAT van Alex Wijn is alleen nog referentie (`CLAUDE.md:18`; `.claude/rules/sat-ground-truth.md:6-15`). Alle anderen leveren input en bewijs. Vijf acties zitten op slot en vragen per keer Roberts expliciete ja; daarnaast lopen drie staande mandaten waarbinnen de agents zonder vraag doorwerken.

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

Een dikke lijn is een besluit van een mens, een gestippelde lijn is input. Geen enkele lijn uit het blok "Input and evidence" bereikt de backlog als uitvoerbaar werk zonder een poort of een triageregel. Nieuw sinds 2026-11-15: Robert heeft een eigen dikke lijn naar het register, en de lijn van Alex Wijn loopt niet meer naar het register maar naar de vergelijking die de agents voor Sergeant D maken (§4.4).

### 4.2 De rollen

| Rol | Wie | Zeggenschap | Bron |
|---|---|---|---|
| **Maintainer** | Robert | Beslist over scope, prioriteit, waivers en releases. Geeft elke harde stop per actie vrij. Accepteert ADR's: een agent maakt alleen een Proposed ADR, "never self-accepted". Keurt het masterplan voor werk over beide lijnen goed. Zijn SAT-besluiten staan sinds 2026-11-21 naast die van Sergeant D op rang 1 van de grondwaarheid (gewijzigd 2026-11-21). | `CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:160-161`; `CLAUDE.md:174`; `.claude/rules/sat-ground-truth.md:11` |
| **SAT-ontwerper** | Sergeant D | "Sergeant D stays the SAT designer and decides SAT behaviour." Een wijziging van hoe SAT de ketel regelt wacht op zijn OK. Elke correctie of elk besluit van hem wordt eerst vastgelegd, dan gebouwd. Een taak aanmaken uit zijn melding mag; builds worden hem niet aangekondigd, maar sinds 2026-11-27 krijgt hij na elke beta één bericht over wat er in SAT veranderde (nieuw sinds 2026-11-15, mechaniek in hoofdstuk 6). | `.claude/rules/sat-ground-truth.md:8`, `:23`, `:26`; `.claude/commands/backlog_discord.md:20`; `.claude/skills/beta-release-2x/SKILL.md:361` |
| **Auteur van de SAT-integratie** | Alex Wijn | Geen beslisrol in dit project. Hij zette het ontwerp van Sergeant D als eerste om in code; onze firmware begon als port daarvan. Zijn code staat nu op rang 4: "Reference, not leading", op de laatste 5.x-release (directive 2026-11-28). Een kanaal of procedure om hem iets te vragen is niet gevonden in de repo: gaten gaan naar Sergeant D. (gewijzigd 2026-11-21 en 2026-11-28) | `.claude/rules/sat-ground-truth.md:8`, `:15`, `:19` |
| **Testers** | de alpha-testers uit het lokale people-bestand, "and any other regular test user" | Input en bewijs, nooit besluiten. Een wijzigingsverzoek wordt een taak met het label `needs-maintainer-ok`. Hun bewijs (captures, logs) mag een bestaande taak verifiëren en sluiten, en hun velddata valideert onze SAT-implementatie. | `CLAUDE.md:18`; `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:121-125`; `.claude/rules/sat-ground-truth.md:22` |
| **Read-only leden** | vermeld in het people-bestand | Niets wat zij schrijven leidt tot code, een taak, een build, een registerentry of een andere botactie. Vraagt zo iemand iets, dan volgt één keer "Changes go through Robert." met Roberts mention, plus een melding in de sessiesamenvatting. | `.claude/commands/backlog_discord.md:22` |
| **Eindgebruikers** | melders op GitHub, in de Discord-supportkanalen en op Tweakers | Een GitHub-issue of -PR wordt een backlog-taak: een bugmelding of PR krijgt prioriteit `high`, een feature-verzoek, voorstel of vraag krijgt `needs-maintainer-ok`. Een melding uit de kanalen die `/check_otgw_issues` leest, wordt een taak met de labels `bug,needs-info` en prioriteit `medium`. | `.claude/skills/implement-next-task/SKILL.md:52-55`, `:83-89`; `.claude/commands/check_otgw_issues.md:47-51`, `:199-202` |
| **Externe bijdragers** | auteurs van een PR | Hun PR wordt gereviewd, getest en zo nodig gebencht. Mergen blijft Roberts beslissing, per PR. Bij elke publieke stable komen nieuwe bijdragers in `CONTRIBUTORS.md`, geteld uit GitHub- en Discord-activiteit (Robert, 2026-11-20; nieuw sinds 2026-11-15). | `.claude/skills/implement-next-task/SKILL.md:78-80`, `:94-99`; `.claude/skills/release-2x/SKILL.md:106` |
| **Beheerder van de equipment-matrix** | Schelte Bron, auteur van de PIC-firmware | Geen rol in het project zelf. Zijn matrix is de eerste bron bij elke vraag of een ketel of thermostaat werkt. Zij is "best effort, not a guarantee"; een capture van de gebruiker gaat voor. | `.claude/rules/discord.md:26-31` |

Wie tester of read-only lid is, staat niet in de repo. De namen, ID's en regels per persoon staan in `.claude/discord-people.local.md`, een lokaal bestand dat via `.gitignore:47` buiten git blijft; de repo bevat alleen het sjabloon (`.claude/commands/backlog_discord.md:19`; `.claude/discord-people.example.md:3-6`). Ontbreekt het bestand, dan beantwoordt de bot alleen Sergeant D en de maintainer (`.claude/discord-people.example.md:5-6`).

Aan de agentkant horen drie rollen bij dit beeld, omdat zij de menselijke zeggenschap doorgeven. De **coördinator** is eigenaar van het DM-kanaal met Robert en geeft antwoorden door (`CLAUDE.md:62`). De **bench-tester** is de enige die een unit flasht en benchtests draait, sinds Roberts directive van 2026-11-11 (`CLAUDE.md:22`, `:119`). De **comms-sessie**, in de skills "BlueFlame" genoemd, is sinds 2026-11-27 eigenaar van de meldingen aan aandragers en aan Sergeant D na een release (`.claude/skills/beta-release-2x/SKILL.md:360-361`). Hoofdstuk 5 beschrijft de agents, hoofdstuk 6 BlueFlame.

### 4.3 Zeggenschapsmatrix

Legenda: **B** beslist, **M** staand mandaat (mag zonder vraag, binnen de voorwaarden), **I** levert input die via een poort loopt, **·** geen rol.

| Handeling | Robert | Sergeant D | Testers | Eindgebruikers, bijdragers | Read-only | Agents | Bron |
|---|---|---|---|---|---|---|---|
| Taak laten aanmaken | B | I, taak mag direct | I, met `needs-maintainer-ok` | I: bug of PR direct, feature met `needs-maintainer-ok` | · | M: elke wijziging begint met een taak | `CLAUDE.md:20`; `.claude/commands/backlog_discord.md:20-22`; `.claude/skills/implement-next-task/SKILL.md:83-89` |
| Prioriteren en vrijgeven | B | · | · | · | · | volgen de vaste selectievolgorde | `CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:111-125` |
| SAT-gedrag bepalen | B voor zijn eigen SAT-besluiten, zie §4.4 | **B** | I: velddata als toets | · | · | · | `CLAUDE.md:18`; `.claude/rules/sat-ground-truth.md:11`, `:22-26` |
| Rangorde van de SAT-bronnen vaststellen | **B** | · | · | · | · | · | `.claude/rules/sat-ground-truth.md:6`, `:15`; `docs/process/directive-changelog.md:17-18` |
| Code laten wijzigen | B | B voor SAT-regelgedrag | · | · | · | M binnen een taak | `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:19-25`, `:168-181` |
| ADR accepteren | B | · | · | · | · | alleen Proposed | `.claude/skills/implement-next-task/SKILL.md:160-161` |
| Waiver verlenen | B | · | · | · | · | · | `CLAUDE.md:18`, `:62` |
| Pushen naar `origin/dev` en `origin/otgw-1.x.x` | B | · | · | · | · | **M** | `CLAUDE.md:144-149` |
| Bench-unit flashen | B | · | · | · | · | alleen de bench-tester | `CLAUDE.md:22`, `:119` |
| Publieke 2.x-beta | B | · | · | · | · | **M**, hoogstens één per 3 uur, tussen 07:00 en 22:00 (gewijzigd 2026-11-27) | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:49-52`, `:79-82` |
| Stabiele release | **B, harde stop** | · | · | · | · | · | `CLAUDE.md:18`; `.claude/skills/release-2x/SKILL.md:64-72` |
| Push naar `main`, force-push | **B, harde stop** | · | · | · | · | · | `CLAUDE.md:18`, `:150-151` |
| PIC flashen | **B, harde stop** | · | · | · | · | · | `CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:201` |
| PR van een ander mergen | **B, harde stop** | · | · | I: dient de PR in | · | review en test | `CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:97-99` |
| OTGW32: lancering op Discord aankondigen, verkoopdatum, prijs of winkel noemen (nieuw sinds 2026-11-15) | **B** | · | · | · | · | M: de OTGW32 bij naam noemen in docs en op GitHub; niets wat Robert niet gaf | `CLAUDE.md:27`; `.claude/rules/discord.md:5`; `docs/process/directive-changelog.md:34` |

De kolom "Agents" is geen zeggenschap maar uitvoeringsruimte: zij rust overal op een mandaat of een besluit van een mens. In de praktijk neemt de coördinator daarbinnen veel eigen besluiten; dat staat in geen regelbestand (S4.1).

### 4.4 Twee beslissers: de grens tussen Robert en Sergeant D

De kernregel is sinds 2026-11-21 langer dan één zin: "Sergeant D decides SAT behaviour; our own SAT implementation with his and Robert's recorded decisions is leading, and Alex Wijn's SAT is a reference only" (`CLAUDE.md:18`). ADR-292 legt die rangorde vast en vervangt ADR-196 (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:51`, `:141-153`; `docs/adr/ADR-196-sat-behaviour-ground-truth-sergeant-d-s-recorded-decisions-then-pinned-thermo-nova-then-specs-then-firmware.md:44`).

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

  SD ==>|"entry, recorded first"| R1
  R ==>|"entry, recorded first"| R1
  R1 --> R2
  R2 --> R3
  R3 --> R4
  R4 -.->|"a reason to look,<br/>not ground truth"| CMP
  CMP -.->|"one question per message"| SD
```

| Situatie | Wie beslist | Hoe vastgelegd | Bron |
|---|---|---|---|
| SAT-regelgedrag: setpoint, PWM, PID, cutoffs, modulatie | Sergeant D. Het plan citeert onze huidige implementatie en de besluiten waarop die rust, noemt waar dat helpt hoe Alex' code het doet, en wacht op zijn OK. (gewijzigd 2026-11-21: voorheen thermo-nova-citaten) | genummerde entry in `docs/sat/decisions/sergeant-d-corrections.md`, vóór de implementatie | `.claude/skills/implement-next-task/SKILL.md:168-181`; `.claude/rules/sat-ground-truth.md:23`, `:26` |
| Code en een vastgelegd besluit spreken elkaar tegen | Het besluit wint; de code is een bug. Geen nieuwe vraag nodig. (nieuw sinds 2026-11-15) | bestaande entry | `.claude/rules/sat-ground-truth.md:13` |
| Een plan botst met een bestaande entry | Sergeant D. Het conflict wordt gemeld met entrynummer en citaten, "never resolved silently". | nieuwe entry die de oude noemt | `.claude/rules/sat-ground-truth.md:23-24` |
| Sergeant D verwijst naar thermo-nova of naar Alex' code | Sergeant D, maar pas na een feitelijke vergelijking met verschillen, voor- en nadelen en een advies. De vergelijking mag uitkomen op Alex' manier; die wordt dan via een gewoon besluit overgenomen. (nieuw sinds 2026-11-15) | entry | `.claude/rules/sat-ground-truth.md:21` |
| Firmware-only functie waarbij hij naar de maintainer verwijst | Robert | entry | `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:215-216` |
| Robert neemt zelf een besluit dat SAT raakt | Robert. Zijn SAT-besluiten staan sinds 2026-11-21 op rang 1, naast die van Sergeant D. | eigen genummerde entry | `.claude/rules/sat-ground-truth.md:11` |
| De rangorde van de bronnen en de keuze van de referentie | Robert, per directive: 2026-11-21 (onze implementatie leidend) en 2026-11-28 (vergelijken met de laatste 5.x-release) | ADR-292, het regelblok, de directive-changelog | `.claude/rules/sat-ground-truth.md:6`, `:15`; `docs/process/directive-changelog.md:17-18`, `:41` |
| Uitlijnen op SAT 5.1.0 (2026-11-28) | Robert gaf de opdracht; het team kiest per punt. Een entry van Sergeant D die daarbij wordt overruled, wordt in het besluit genoemd, "and Sergeant D is informed afterwards, not asked". ADR-307 is nog Proposed. (nieuw sinds 2026-11-15) | ADR-307; entry 542 gaat daarin boven de per-puntvragen van entry 540 | `docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:38`, `:69`, `:187`, `:206` |

Vier voorbeelden uit publieke ADR's, taken en commits tonen hoe de grens sinds de vorige peildatum liep:

- **Sergeant D kiest tegen ons advies.** Bij de koude setpoint voor vloerverwarming adviseerde het team de eigen waarde te houden; hij koos de waarde van 5.1.0 (entry 560). ADR-311 volgt zijn keuze (`docs/adr/ADR-311-sat-underfloor-cold-setpoint-is-22-a-request-of-exactly-22-idles-like-5-1-0-amends-adr-199.md:56`). Dit is de vergelijkingsregel in werking: Alex' manier wint via een besluit.
- **Robert geeft een SAT-order, Sergeant D begrenst hem.** Roberts "Go" in `#dev-sat-mqtt` voor een 7-daags curve-advies is entry 548; het antwoord van Sergeant D in entry 552 legt vast wat daarbij niet verandert (`docs/adr/ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md:46`, `:77`).
- **Robert overrulet en Sergeant D hoort het achteraf.** ADR-307 neemt vijf regels van 5.1.0 over en houdt elders onze regel; het noemt zelf als nadeel dat entries van Sergeant D "are overridden or revived without asking him first", met als verzachting dat BlueFlame hem per stap informeert (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:206`). Dat botst met de kernregel (S4.14).
- **Robert laat niet meer op Sergeant D wachten.** Op 2026-11-15 gaf hij de directive "Do not wait for Sergeant D. Finish everything that can be finished." Zestien open SAT-vragen werden daarop op advies besloten en alle achttien in één batch in `#dev-sat-mqtt` gesteld; Sergeant D mag overrulen, zijn antwoord wordt later een vervolgtaak (commit `ff0947ff8`; `backlog/tasks/task-1979 - HA-climate-entity-follows-SAT-when-SAT-is-enabled-target-temperature-and-presets-like-the-web-UI.md:55`). De wachtrijtest kent sindsdien de status `decided`: "Robert's directive 2026-11-15, not Sergeant D's answer" (`tests/test_open_questions_status.py:17`). Het regelblok kent die status niet (S4.22).

Het register zelf is sinds 2026-11-21 privé: het staat in de submodule `docs/sat/decisions/`, en publieke bestanden, commits, ADR's en Discord-posts verwijzen alleen naar entrynummers (`.claude/rules/sat-ground-truth.md:12`). In deze checkout is de submodule niet uitgecheckt, dus het actuele aantal entries is niet telbaar. De laatste publieke index (commit `1c6920b51`, 2026-11-21) telt 450 entries: 381 met bron Sergeant D, 45 met bron maintainer, 19 port-team en 5 onbekend (telling op `docs/sat/sergeant-d-corrections.index.json` in die commit; zie hoofdstuk 12). De maintainer-lus was dus al vóór ADR-292 geen randgeval; ADR-292 heeft haar een plaats in de rangorde gegeven.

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
  Q1 -->|"yes"| Q2{"2.x public beta in its publish window?<br/>07:00 to 22:00, 3 hours after the last one"}:::gate
  Q2 -->|"yes"| M1["Standing permission<br/>coordinator runs /beta-release-2x"]:::ship
  Q2 -->|"no"| HS["Per-action yes from Robert<br/>reply to a DM naming action and target"]:::stop
  Q1 -->|"no"| Q3{"Changes how SAT<br/>controls the boiler?"}:::gate
  Q3 -->|"yes"| SD["Plan cites our implementation and the<br/>recorded decisions, waits for Sergeant D's OK"]:::human
  SD --> REG["Entry in the private SAT register<br/>before implementation"]:::store
  Q3 -->|"no"| Q4{"Request from a tester,<br/>or a feature request on GitHub?"}:::gate
  Q4 -->|"yes"| NMO["Task with needs-maintainer-ok<br/>skipped until Robert releases it"]:::stop
  Q4 -->|"no"| Q5{"Open choice only the maintainer can weigh?<br/>scope, trade-off, waiver, priority"}:::gate
  Q5 -->|"yes"| DM["One question by DM via the coordinator<br/>options, consequences, recommendation"]:::human
  DM --> KW["Keep working on what is not blocked"]:::agent
  Q5 -->|"no"| Q6{"Push to origin/dev<br/>or origin/otgw-1.x.x?"}:::gate
  Q6 -->|"yes"| M2["Standing permission<br/>after build, evaluator and bench OK"]:::ship
  Q6 -->|"no"| GO["Proceed inside the task<br/>plan wait replaced by advisor self-review"]:::agent
```

De laatste tak is de standaard binnen `/implement-next-task`: het wachten op goedkeuring van het plan is daar vervangen door een zelfreview met de advisor en een melding in `#alpha-testing`, terwijl de harde stops blijven gelden (`.claude/skills/implement-next-task/SKILL.md:19-25`; `CLAUDE.md:52`). Buiten die cyclus deelt de agent het plan met Robert en wacht (`CLAUDE.md:41`). De SAT-tak is alleen voor een gedragskeuze: SAT-wijzigingen zonder gedragskeuze (logging, UI, grafieken, documentatie) wachten niet (`.claude/skills/implement-next-task/SKILL.md:180-181`).

### 4.6 Harde stops en staande mandaten

**Harde stops.** Vijf acties vragen Roberts expliciete ja voor die ene actie, als antwoord op een DM die de actie en het doel noemt; "a general 'go on' is no confirmation" (`CLAUDE.md:18`).

| Harde stop | Wat de regel erbij zegt | Bron |
|---|---|---|
| Stabiele release (`/release-2x`, `/release`) | Alleen een ja op een DM die versie en actie noemt telt. De antwoorden staan in de trackingtaak vóór een push. | `.claude/skills/release-2x/SKILL.md:64-72` |
| Push naar `origin/main` | `main` is altijd de laatste publieke release, alleen in de releaseflow. | `CLAUDE.md:150` |
| Force-push | Per keer bevestigen op elke branch; naar `main` verboden, ook met bevestiging. | `CLAUDE.md:151` |
| PIC flashen | "never flash or reset a PIC without an explicit order". Nooit via WiFi met OTmonitor. | `.claude/skills/implement-next-task/SKILL.md:201`; `CLAUDE.md:119` |
| PR van een ander mergen | Per PR vragen, daarna mergen en de auteur noemen in het verslag. | `.claude/skills/implement-next-task/SKILL.md:97-99` |

Twee pushdoelen staan niet in dat rijtje maar vragen wel een bevestiging per keer: `origin/release/2.x` (alleen binnen `/release-2x`, na Roberts go) en sub-branches of andere remote branches (`CLAUDE.md:152-153`). In taaknotities zijn sinds 2026-11-21 twee stops bijgekomen die in geen regelbestand staan: geen herstart van Roberts NAS en geen download van een extern image zonder zijn OK (`backlog/tasks/task-2986 - Move-the-bench-MQTT-broker-and-the-mqtt-job-from-the-laptop-to-the-NAS.md:34`; `backlog/tasks/task-2990 - Headless-Chromium-on-the-NAS-for-web-UI-bench-checks.md:32`).

**Staande mandaten.** Drie toestemmingen gelden doorlopend, elk met voorwaarden.

| Mandaat | Sinds | Voorwaarden | Wie voert uit | Bron |
|---|---|---|---|---|
| Push naar `origin/dev` | staand, als het "logical" is | taak lokaal gecommit, build groen voor het relevante target, `python evaluate.py --quick` zonder nieuwe FAIL; alleen-docs-commits slaan beide over; voor firmware pas na het OK van de bench-tester | de ontwikkelsessie | `CLAUDE.md:144-148`, `:22` |
| Push naar `origin/otgw-1.x.x` | staand, zelfde voorwaarden | build groen voor het esp8266-target, evaluator groen | de sessie op de 1.x-lijn | `CLAUDE.md:149` |
| Publieke 2.x-beta | 2026-11-14: "Ik wil dat je de release van een beta gewoon uitvoert" | hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00 (2026-11-27); alleen met een kandidaat die zijn soak van 60 minuten op de releasebuild afrondde; geen soak-waiver; een publieke beta die units breekt mag zijn fix direct krijgen (hotfix-uitzondering); iets nieuws om te wegen (nieuwe waiver, gefaalde gate, breaking change) gaat alsnog per DM naar Robert | de coördinator start de skill zelf | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:49-52`, `:69-74`, `:79-82` |

Het beta-ritme is sinds de vorige peildatum drie keer aangepast. De regel van 12 uur met slots om 08:00 en 20:00 werd op 2026-11-25 eerst een vierslotsregel en dezelfde avond uurslots van 07:00 tot 23:00; sinds 2026-11-27 geldt het venster hierboven (`.claude/skills/beta-release-2x/SKILL.md:49-52`; `docs/process/directive-changelog.md:32`, `:40`). Het mandaat zelf, de staande toestemming van 2026-11-14, is niet gewijzigd (`docs/process/directive-changelog.md:29`). Daarnaast geeft Robert soms zelf de opdracht: van de 19 publieke beta's sinds 2026-11-15 werden er vier op zijn uitdrukkelijke verzoek gepubliceerd: drie buiten het toenmalige slotritme (beta.392, beta.401 en beta.410; `backlog/tasks/task-2919 - Public-beta-v2.0.0-beta.392-2026-11-19-20-00-slot.md:43`; `backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md:36`; `backlog/tasks/task-3004 - Release-v2.0.0-beta.410-public-beta-SAT-duty-fix.md:18`) en één als gewone slotrelease die hij zelf in gang zette (beta.418, "normal slot release"; `backlog/tasks/task-3029 - Public-beta-v2.0.0-beta.418-release-notes-CHANGELOG-rollover-README.md:19`). De tijdlijn van T-75 tot publicatie staat in hoofdstuk 7.

```mermaid
timeline
  title Standing beta permission and its rhythm
  2026-11-02 : One public beta per 12 hours : slots at 08.00 and 20.00
  2026-11-14 : Standing permission : coordinator invokes the skill itself
  2026-11-25 : Four day slots, then hourly slots : 07.00 to 23.00
  2026-11-27 : At most one per 3 hours : published 07.00 to 22.00
```

Vóór het mandaat van 2026-11-14 bleef de publicatiestap van een beta geweigerd door de permissiecontrole tot Robert de skill zelf aanriep (`backlog/tasks/task-1745 - Public-beta-v2.0.0-beta.158-08-00-slot-over-beta.145-158.md:34`). Bij twijfel of een push "logical" is, geldt: vragen (`CLAUDE.md:155`).

**Handhaving.** In de repo zijn de harde stops conventie: de projectinstelling zet `defaultMode` op `bypassPermissions` (`.claude/settings.json:8`) en geen hook bewaakt ze. De nieuwe pre-push-hook van 2026-11-26 controleert alleen taak-id's, niet de doelbranch of een force-push (`.githooks/pre-push:1-23`). De enige technische rem is `disable-model-invocation: true` op zes skills (geteld met `grep -rl "disable-model-invocation: true" .claude/skills`). `/beta-release-2x` heeft die regel niet, in lijn met het staande mandaat (`.claude/skills/beta-release-2x/SKILL.md:1-4`). Uitwerking in hoofdstuk 8.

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
| Wanneer | Een besluit is open: scope, een afweging, een AC zonder bewijs, een waiver, een prioriteit | `CLAUDE.md:62` |
| Kanaal | Discord-DM is het standaardkanaal; de coördinator is eigenaar van het kanaal en geeft het antwoord door | `CLAUDE.md:19`, `:62` |
| Vorm | Eén vraag per bericht, de concrete opties met gevolgen, en een kritisch gewogen advies | `CLAUDE.md:62` |
| Interactieve batch (nieuw, 2026-11-26) | Alleen als Robert er in de coördinatorsessie zelf om vraagt, en alleen voor die batch. De coördinator stempelt elk antwoord met `date` en noteert "interactive, HH:MM" naast zijn geciteerde woorden. "the default does not change" | `CLAUDE.md:19` |
| Verboden | `AskUserQuestion` of een andere blokkerende vraag op eigen initiatief; stil zelf beslissen; het besluit alleen in taaknotities laten; meerdere besluiten bundelen | `CLAUDE.md:62` |
| Intussen | Doorwerken aan wat niet geblokkeerd is | `CLAUDE.md:62` |
| Zonder DM-kanaal | De vraag asynchroon als platte tekst in de sessie schrijven en doorwerken | `CLAUDE.md:18`, `:62` |
| Harde stop | Mag ook per DM, maar alleen met een expliciete ja voor die ene actie, als antwoord op een DM die actie en doel noemt (versie, branch, unit) | `CLAUDE.md:62` |
| SAT-ontwerpvragen | Gaan niet naar Robert maar naar Sergeant D | `CLAUDE.md:62` |

De mechaniek van de DM en wie er achter de bot spreekt, staat in hoofdstuk 6.

**Letterlijk citeren (directive 2026-11-26, nieuw sinds 2026-11-15).** Elke tijd, datum of elk getal dat in een skill, een ADR, een registerentry of een publieke post aan Robert of Sergeant D wordt toegeschreven, wordt letterlijk geciteerd, met het bericht- of DM-id (`.claude/rules/discord.md:33-35`).

| Onderdeel | Regel | Bron |
|---|---|---|
| Waar de tijd vandaan komt | Uit een REST-terugleescontrole van het bericht of uit `date` op het moment van het antwoord, "never from memory or from the time you wrote it down" | `.claude/rules/discord.md:37` |
| Schatting | Gelabeld als `estimate, <who>`; staat nooit in een Status-regel | `.claude/rules/discord.md:38` |
| Interactief antwoord | Vastgelegd als `interactive, HH:MM` naast zijn geciteerde woorden | `.claude/rules/discord.md:39` |
| Handhaving | Gedeeltelijk: de commit-msg-hook weigert een `docs(adr)`- of `docs(skill)`-onderwerp dat een tijd noemt die later is dan de auteursdatum (TASK-3098); uit te zetten met `OTGW_TASKID_HOOK_DISABLE=1`. De rest is conventie. | `.githooks/commit-msg:85-101` |
| Praktijk | De ADR's van de laatste dagen vermelden per citaat of het antwoord is teruggelezen, of alleen "relayed by the coordinator and not seen" door de schrijvende sessie. De DM-vragen zijn genummerd en Nederlandstalig ("Vraag 7: ..."), en het antwoord wordt via de Discord-API op zijn verwijzing naar de vraag gecontroleerd; een taalregel voor DM's is niet gevonden in de repo. | `docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:59-63`; `docs/adr/ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md:78-80` |

Dit document noemt zelf geen bericht-ID's; de regel geldt voor de bronbestanden, die ze wel dragen.

**Vastleggen.** Een besluit bestaat pas als het ergens staat waar een volgende sessie het vindt.

| Soort besluit | Waar het wordt vastgelegd | Voorbeeld | Bron |
|---|---|---|---|
| Keuze binnen een taak | taaknotitie met datum, route, bericht-ID en het letterlijke antwoord | "DECISION Robert (2026-11-12, DM via the coordinator, msg ..., verbatim 'B')" | `backlog/tasks/task-1746 - Unconfirmed-crash-risk-vendored-AsyncTCP-accept-callback-returns-ERR_OK-after-tcp_abort-when-the-AsyncClient-allocation-fails.md:41` |
| Vrijgave van een wachtende taak | het label gaat weg in dezelfde edit die het besluit in de notities zet | `--remove-label needs-maintainer-ok` | `docs/guides/backlog-cli.md:141` |
| ADR-acceptatie | de status history van de ADR en een taaknotitie met het DM-bericht; het antwoord is uit de eerste hand gecontroleerd via Discord REST, inclusief de verwijzing naar de vraag | ADR-231, antwoord "A" | `backlog/tasks/task-1817 - SAT-self-tune-PWM-hours-count-for-the-warm-up-phase-Q-1796b-Robert-B-waits-for-Sergeant-D.md:46` |
| Akkoord op inhoud zonder ADR-acceptatie | in de ADR, met de uitdrukkelijke grens: Roberts "Akkoord" dekt de inhoud van de volgende beta, "It is not the formal acceptance of this ADR" | ADR-307, nog Proposed | `docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:77` |
| Releasebesluit | trackingtaak, vóór een push | go, waivers, de keuze voor GitHub "Latest" | `.claude/skills/release-2x/SKILL.md:64-72` |
| Besluit dat SAT raakt | het privé-register, als eigen genummerde entry; publiek alleen het nummer | entry 548 (Roberts order), genoemd in ADR-310 | `.claude/rules/sat-ground-truth.md:11-12`; `docs/adr/ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md:46` |
| Nieuwe werkregel (directive) | het instructiebestand waar de regel geldt, plus een rij in de directive-changelog | de SAT-rangorde van 2026-11-21 | `docs/process/directive-changelog.md:17`, `:54-56` |

De directive-changelog telt op de peildatum 23 geldende en 11 vervangen rijen (hoofdstuk 12), maar mist onder meer de DM-route van 2026-11-12, de DM-standaard en de citeerregel van 2026-11-26 (S4.2).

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

Bronnen bij de stappen: de eis van een antwoord op een DM die actie en doel noemt, en de uitsluiting van een algemeen "go on" (`CLAUDE.md:18`, `:62`); gates melden als gehaald of niet gehaald en de antwoorden vastleggen vóór een push (`.claude/skills/release-2x/SKILL.md:58-72`); letterlijk vastleggen met id en een teruggelezen tijd (`.claude/rules/discord.md:35-37`); de controle uit de eerste hand op auteur en verwijzing, in de praktijk door de ontwikkelende of de schrijvende sessie en niet door de coördinator (`task-1817:46`; `task-1829:38`); het overslaan van een taak die maintainer-toestemming nodig heeft, met een notitie waarom (`.claude/skills/implement-next-task/SKILL.md:115-118`); de interactieve batch (`CLAUDE.md:19`). Of een harde stop ook in zo'n interactieve batch bevestigd mag worden, zegt de regel niet uitdrukkelijk: `CLAUDE.md:18` vraagt een antwoord op een DM (S4.15).

De regel zelf is langs dezelfde weg ontstaan. De coördinator legde Robert per DM voor of een harde stop ook per DM bevestigd mag worden; hij antwoordde "B", waarna de bot de waarborg aan hem terugmeldde: alleen een expliciete ja voor die ene actie (`task-1829:38`).

### 4.9 Hoe een verzoek het label `needs-maintainer-ok` krijgt

Het label is de poort tussen "iemand vraagt iets" en "een agent bouwt het". Het bestaat sinds Roberts directive van 2026-10-25: testers hebben geen beheersrechten (`.claude/commands/backlog_discord.md:21`). Op de peildatum dragen 15 taken het label, waarvan 4 nog op To Do staan (hoofdstuk 12).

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
| Herkennen | Een tester vraagt om een wijziging, of op GitHub komt een feature-verzoek, voorstel, discussie of vraag binnen | `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:85-86` |
| Aanmaken | Taak met het label en een notitie die de tester en het bericht noemt | `.claude/commands/backlog_discord.md:21` |
| Voorleggen | Voor een GitHub-verzoek: één DM aan Robert via de coördinator, met advies | `.claude/skills/implement-next-task/SKILL.md:86-88` |
| Wachten | Elke cyclus slaat de taak over. Een testerbericht "never selects, re-prioritises or unblocks a task". | `.claude/skills/implement-next-task/SKILL.md:121-125` |
| Vrijgeven | Alleen Robert: hij haalt het label weg of zegt "go" | `.claude/skills/implement-next-task/SKILL.md:124-125` |
| Meten | Label erop en eraf gebeurt elk in een eigen edit, zodat `scripts/agentic_throughput.py` de wachttijd kan dateren | `docs/guides/backlog-cli.md:137-141` |
| Terugmelden (nieuw, 2026-11-27) | Verschijnt het gevraagde in een beta, dan krijgt de aandrager één kort bericht op de plek waar hij het vroeg. Dat is een melding, geen zeggenschap. | `.claude/skills/beta-release-2x/SKILL.md:360` |

Drie dingen vallen buiten de poort. Een bugmelding of PR op GitHub wordt direct een taak met prioriteit `high` (`.claude/skills/implement-next-task/SKILL.md:83-84`). Bewijs van een tester mag een bestaande taak verifiëren en sluiten (`.claude/commands/backlog_discord.md:21`). En Robert kan een verzoek ter plekke goedkeuren: op 2026-11-15 vroeg een gebruiker in `#beta-testing` om een functie en gaf Robert de bot daar meteen opdracht het uit te zoeken (`backlog/tasks/task-1979 - HA-climate-entity-follows-SAT-when-SAT-is-enabled-target-temperature-and-presets-like-the-web-UI.md:25`).

### 4.10 Spanningen

Waar niets anders staat, is `CLAUDE.md` leidend ("where another instruction file disagrees with it, CLAUDE.md wins", `CLAUDE.md:15`).

| # | Spanning | De ene kant | De andere kant |
|---|---|---|---|
| S4.1 | **Roberts delegaties staan in geen regelbestand.** Op 2026-11-15 gaf hij de coördinator ruimte om zelf te beslissen; op 2026-11-27 volgde een tweede brede toestemming, waarop 23 taken in één commit zijn gesloten met veld- en benchcriteria als waiver. Sindsdien is "coordinator decision" een gangbaar label, ook voor prioriteit en eigenaarschap. Leidend: formeel `CLAUDE.md:18` en `:62`, tot de delegaties als directive zijn vastgelegd. | "Ask me only if you really can't do it yourself. You have my permission." (`backlog/tasks/task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md:58`); "Je hebt mijn toestemming om zaken af te ronden" (`task-2986:40`; commit `fd8655763`); "priority raised to high ... by coordinator decision" (`backlog/tasks/task-2958 - Web-UI-accessibility-structure-skip-link-and-main-ARIA-states-disabled-style-one-focus-ring-UX-review-F19-F18-F20-F21.md:45`); rond beta.503 keurt de coördinator plannen goed: "coordinator approved the plan" (`backlog/tasks/task-3167 - SAT-underfloor-cold-setpoint-21-to-22-a-request-of-exactly-22-idles-like-5.1.0-Sergeant-D-Q-COLD21a-B.md:43`) | "Robert (maintainer) decides scope, priority, waivers and releases" en "Do not decide it silently" (`CLAUDE.md:18`, `:62`); geen rij in `docs/process/directive-changelog.md:10-34` |
| S4.2 | **De directive-changelog noemt de oude vraagroute nog als geldend en mist de nieuwe regels.** De DM-route (2026-11-12), de DM-standaard en de citeerregel (2026-11-26) hebben geen rij. Leidend: `CLAUDE.md:19` en `:62`. Uitwerking in hoofdstuk 8. | "Open questions go to Robert interactively" onder "Directives in force" (`docs/process/directive-changelog.md:26`) | "by Discord DM, never as an interactive CLI question" (`CLAUDE.md:62`); "DM is the default channel" (`CLAUDE.md:19`); eigen regel van de changelog: elke directive krijgt een rij (`docs/process/directive-changelog.md:54-56`) |
| S4.3 | **De lijst harde stops verschilt per plek.** Van de vier opsommingen in `CLAUDE.md` en `/implement-next-task` missen er twee het mergen van andermans PR. Ongewijzigd sinds 2026-11-15. | vijf acties, inclusief "merging someone else's PR" (`CLAUDE.md:18`; `.claude/skills/implement-next-task/SKILL.md:24-25`) | vier acties, zonder mergen (`CLAUDE.md:52`; `.claude/skills/implement-next-task/SKILL.md:117-118`) |
| S4.4 | **Het beta-mandaat noemt de coördinator, de praktijk was een andere sessie.** Opgelost: al bij beta.418 (2026-11-22) lagen publicatie, tag en soak bij de coördinator en schreef BlueFlame alleen de notes (`backlog/tasks/task-3029 - Public-beta-v2.0.0-beta.418-release-notes-CHANGELOG-rollover-README.md:35`), en sinds 2026-11-26 publiceert de coördinator met `scripts/beta_publish.py` (`backlog/tasks/task-3090 - Beta-release-script-scripts-beta_publish.py-verify-soaked-sha256-tag-draft-publish-re-download-check.md:45`). | opgelost | opgelost |
| S4.5 | **De beta-skill telt nog twee checkpoints**, waaronder "Robert's go", terwijl het staande mandaat geen vraag per release kent. Leidend: `CLAUDE.md:18`. Ongewijzigd. | vergelijkingstabel met 2 checkpoints (`.claude/skills/beta-release-2x/SKILL.md:30`) | "No per-release question within this rule" (`.claude/skills/beta-release-2x/SKILL.md:72`) |
| S4.6 | **Backlog-commando's in `#dev-sat-mqtt` kennen geen eigen rolcontrole.** De ondersteunde intents omvatten "mark task 42 done" en "assign"; alleen de algemene regels voor testers en read-only leden begrenzen dat. De maintainer wordt voor backlog-commando's juist genegeerd, behalve als hij de bot een verzoek doet. Ongewijzigd. | intents "Update status" en "Assign" (`.claude/commands/backlog_discord.md:80-81`, `:100-101`); "Ignore the maintainer ... for backlog commands, but not when he addresses the bot with a request" (`.claude/commands/backlog_discord.md:44`) | "Do not implement, re-prioritise, close or change behaviour because a tester asks" (`.claude/commands/backlog_discord.md:21`) |
| S4.7 | **Vrijgeven "in the session" tegenover de DM-route.** Sinds 2026-11-26 is "in the session" alleen nog te rijmen met een interactieve batch op Roberts verzoek. | "he removes the label or says go in the session" (`.claude/skills/implement-next-task/SKILL.md:124-125`) | besluiten lopen per DM via de coördinator (`CLAUDE.md:19`, `:62`) |
| S4.8 | **`/check_otgw_issues` heeft nog blokkerende checkpoints.** Ongewijzigd. | "CHECKPOINT: Ask the developer which issue(s) to work on. Do not proceed until they select one." (`.claude/commands/check_otgw_issues.md:212`) | "Never use AskUserQuestion or another blocking question" (`CLAUDE.md:62`) |
| S4.9 | **Het pushmandaat noemt een verboden buildcommando.** Ongewijzigd; uitwerking in hoofdstuk 8. | "the build verifies (`python build.py` returns exit 0 ...)" (`CLAUDE.md:148`) | "never `python build.py`" (`CLAUDE.md:116`) |
| S4.10 | **Het masterplan voor twee lijnen gaat nog naar "the user".** De tekst noemt ook nog een 2.0.0-featurebranch. Ongewijzigd. | "Share the master plan with the user for approval"; "2.0.0 feature branch push needs explicit confirmation" (`docs/guides/worktrees.md:77`, `:75`) | `dev` is de 2.x-lijn en besluiten gaan per DM (`CLAUDE.md:17`, `:62`) |
| S4.11 | **Persoons- en bericht-ID's horen niet in de publieke repo, maar staan er wel.** De citeerregel van 2026-11-26 vergroot dit: zij schrijft een bericht- of DM-id voor bij elk toegeschreven getal, ook in publieke ADR's en skills. | het people-bestand is lokaal omdat ID's en regels per persoon "do not belong in a public repository" (`.claude/discord-people.example.md:3-4`) | een gebruikers-ID van de maintainer in `CLAUDE.md:62` en `.claude/commands/backlog_discord.md:17`, en van Sergeant D in `.claude/skills/implement-next-task/SKILL.md:170`; "quoted verbatim, with the message id or DM id" met zelf een DM-id in de regel (`.claude/rules/discord.md:35`) |
| S4.12 | **De rollen tester en read-only lid zijn in de repo niet controleerbaar.** Wie welke rol heeft, staat alleen in een lokaal bestand; ontbreekt het, dan vervalt het onderscheid. Ongewijzigd. | "without it the bot answers only Sergeant D and the maintainer" (`.claude/discord-people.example.md:5-6`); `.gitignore:47` | de regels voor testers en read-only leden verwijzen naar dat bestand (`.claude/commands/backlog_discord.md:21-22`) |
| S4.13 | **Harde stops rusten in de repo op conventie.** De nieuwe pre-push-hook bewaakt ze niet. De de-facto-stops voor de NAS staan alleen in taaknotities. | "needs his explicit yes for that one action" (`CLAUDE.md:18`) | `"defaultMode": "bypassPermissions"` (`.claude/settings.json:8`); pre-push kijkt alleen naar taak-id's (`.githooks/pre-push:1-23`); alleen zes skills, waaronder `/release-2x`, `/release` en `/flash`, zijn voor het model afgesloten; "no reboot of Robert's NAS without his OK" alleen in `task-2986:34` |
| S4.14 | **"Sergeant D decides SAT behaviour" tegenover overrulen met achteraf informeren.** Het eerste deel van de oude spanning is opgelost: Roberts SAT-besluiten staan sinds 2026-11-21 op rang 1 (`.claude/rules/sat-ground-truth.md:11`). Nieuw is dat ADR-307 (Proposed) een opdracht van Robert boven de per-puntvragen aan Sergeant D zet. Leidend: de kernregel en het regelblok; ADR-307 is niet geaccepteerd. | "Sergeant D decides SAT behaviour" (`CLAUDE.md:18`); een conflict met een entry wordt "never resolved silently ... put it to Sergeant D" (`.claude/rules/sat-ground-truth.md:24`); het plan "waits for Sergeant D's OK" (`.claude/rules/sat-ground-truth.md:26`) | "A Sergeant D entry that a decision below overrides is named in that decision, and Sergeant D is informed afterwards, not asked." (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:69`) |
| S4.15 | **"Never interactive" en de interactieve batch staan naast elkaar in één bestand** (nieuw). De algemene regels noemen de uitzondering niet, en besluiten zijn ook buiten de coördinatorsessie interactief genomen. ADR-292 zelf is op 2026-11-21 via `AskUserQuestion` geaccepteerd, vóór de uitzondering bestond. Leidend: `CLAUDE.md:19` voor de uitzondering, `CLAUDE.md:62` als standaard. | "never as an interactive CLI question" (`CLAUDE.md:18`); "Never use AskUserQuestion or another blocking question" (`CLAUDE.md:62`); CHECKPOINT 1 van `/release-2x` (`.claude/skills/release-2x/SKILL.md:64`) | "When Robert asks in the coordinator session to be asked interactively, that applies to that batch only" (`CLAUDE.md:19`); "Accepted by the maintainer in the coordinator session (AskUserQuestion, 2026-11-21)" (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:76`); "interactive answer in the otgw-poc-dev session" (`docs/adr/ADR-291-the-monitor-graph-history-stores-the-room-sat-regulates-on-in-its-own-column-a-slot-grows-from-16-to-18-bytes-amends-adr-256.md:53`) |
| S4.16 | **De citeerregel wordt in de beta-skill niet gevolgd** (nieuw). Regels die Robert met datum en tijd citeren dragen geen bericht-id en geen "interactive, HH:MM". De regel staat bovendien alleen in `.claude/rules/discord.md`, niet in `AGENTS.md` of het Copilot-bestand (geen treffer bij `grep -n "Times, dates and numbers"`). Leidend: de regel. | "quoted verbatim, with the message id or DM id" (`.claude/rules/discord.md:35`) | "Robert 2026-11-27: ..." en "Robert 2026-11-25 22:50" zonder id (`.claude/skills/beta-release-2x/SKILL.md:49-50`, `:66`) |
| S4.17 | **Rang 1 vraagt een registerentry, maar twee maintainerbesluiten hebben er nog geen** (nieuw). Leidend: het regelblok; de entries staan open als vervolgpunt. | rang 1: "Sergeant D's recorded corrections and decisions, and Robert's SAT decisions" (`.claude/rules/sat-ground-truth.md:11`) | "Register entry: not yet assigned." (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:65`); open vervolgpunt "Robert: record the 2026-11-21 directive as a numbered entry" (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:307`) |
| S4.18 | **Rolbeschrijvingen van Sergeant D lopen achter op ADR-292** (nieuw). Leidend: het regelblok. | "comparison with thermo-nova and the firmware" bij elke entry (`.claude/commands/backlog_discord.md:20`); "First source for SAT behaviour" (`.claude/discord-people.example.md:21`) | vergelijken met onze firmware en, waar relevant, Alex' code (`.claude/rules/sat-ground-truth.md:23`); rang 1 zijn de besluiten van Sergeant D én Robert (`.claude/rules/sat-ground-truth.md:11`) |
| S4.19 | **Wie de DM aan Robert stuurt** (nieuw). "BlueFlame" is zowel het botaccount als de naam van de comms-sessie; welke van de twee de DM stuurde, staat er niet. Leidend: `CLAUDE.md:62`. Zie hoofdstuk 6. | "the coordinator owns the DM channel and relays the answer" (`CLAUDE.md:62`) | "BlueFlame then sent him the list" per DM (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:62`) |
| S4.20 | **De taak van de DM-standaard staat op To Do terwijl de regel geldt** (nieuw). Leidend: de regel op HEAD. | `status: To Do` (`backlog/tasks/task-3097 - AGENT-CORE-DM-is-the-default-channel-for-questions-to-Robert-interactive-answers-per-batch-only.md:6`) | de regel staat in het AGENT-CORE-blok (`CLAUDE.md:19`; commit `03b4e44d4`) |
| S4.21 | **Het publicatievenster en de tag van beta.503** (nieuw). De tag is gezet om 22:48 lokale tijd, ongeveer 2 uur 32 minuten na die van beta.496; de publicatietijd zelf staat niet in de repo en een beroep op de hotfix-uitzondering is niet gevonden. Leidend: `CLAUDE.md:18`. Uitwerking in hoofdstuk 7. | "at most one public beta per 3 hours, published between 07:00 and 22:00" (`CLAUDE.md:18`) | `git for-each-ref refs/tags/v2.0.0-beta.496 refs/tags/v2.0.0-beta.503` (taggerdate 20:16:28 en 22:48:27 +0100 op 2026-11-28) |
| S4.22 | **Besluiten "by directive" tegenover "an open question blocks"** (nieuw). Sinds Roberts directive van 2026-11-15 kan een open SAT-vraag op advies worden besloten zonder antwoord van Sergeant D; het regelblok kent die route en de status `decided` niet. Leidend: het regelblok, tot de route er als directive in staat; de directive zelf heeft geen rij in de directive-changelog. | "Take the time: an open question blocks the implementation, never a guess."; statuswoorden "queued, asked, answered, dropped" (`.claude/rules/sat-ground-truth.md:25`) | `decided`: "Robert's directive 2026-11-15, not Sergeant D's answer" (`tests/test_open_questions_status.py:17`); "16 open SAT questions decided by directive" (commit `ff0947ff8`); "Do not wait for Sergeant D" (`task-1979:55`) |

> **Voor de plaat:** de mensen staan als vier kaarten met perzik vlak en gebrand-oranje rand in de bovenste band van plaat A, van links naar rechts eindgebruikers (groepje van drie figuren), maintainer (figuur met sleutel), SAT-ontwerper (figuur met passer en tekendriehoek) en alpha-testers (figuur met reageerbuis). Van de maintainer en de SAT-ontwerper vertrekken oranje lijnen (besluiten): die van de maintainer dik naar de DM-tegel en de waakvlam, en van beiden een lijn naar een kleine kluis met het opschrift "private SAT register, rank 1"; van eindgebruikers en testers lopen grijs gestippelde lijnen naar de kanaaltegels. De harde stops zijn steenrode hangsloten op de tegels "Stable 2.x" en "1.x LTS" onderaan; het staande beta-mandaat is een oker dagklok met een gemarkeerde boog van 07:00 tot 22:00 en het bijschrift "max 1 per 3 h" op de tegel "Beta 2.x". Alex Wijn en de beheerder van de equipment-matrix horen niet in de mensenband: hun bronnen staan als kleine grijze ronde badges ("SAT 5.x, reference" en "OpenTherm matrix") linksonder bij de externe kennis, en bij de DM-tegel hangt een stempel "verbatim + id + time".

---

## 5. Agents en modellen

De werkplaats draait op meerdere Claude Code-sessies tegelijk, elk met een eigen rol: één coördinerende 2.0.0-sessie als knooppunt, ontwikkelsessies in een eigen worktree, een comms-sessie die als BlueFlame spreekt en één bench-tester die als enige hardware aanraakt (`CLAUDE.md:22`, `CLAUDE.md:117-118`, `CLAUDE.md:174`, `.claude/skills/beta-release-2x/SKILL.md:89-90`, `.claude/skills/beta-release-2x/SKILL.md:360-361`). Binnen een sessie verdeelt de skill `/implement-next-task` het werk over subagents per modelfamilie: Sonnet implementeert, Haiku draait de gates, Opus zoekt de fout, en de hoofdsessie leest het ruwe bewijs zelf (`.claude/skills/implement-next-task/SKILL.md:29-43`). Naast Claude Code lezen Codex en GitHub Copilot elk hun eigen instructiebestand, en draait Claude in GitHub Actions op een checkout van de repo; een woordelijk gedeeld AGENT-CORE-blok met een drifttest, die alleen lokaal draait, houdt de drie instructiebestanden gelijk (`CLAUDE.md:12-29`, `tests/test_agent_core_block.py:1-11`, `.github/workflows/claude.yml:28-37`). Sinds 2026-11-15 kreeg dat blok twee regels erbij (DM als standaardkanaal, statusberichten met `git rev-parse`), kregen sessies rolnamen, verhuisden alle metingen naar de NAS en verschijnen er naast Opus- ook Sonnet-trailers in de commits.

### 5.1 Sessietopologie

Sessies heten in de taaknotities `otgw-firmware-<id>` of kortweg hun id, zoals 95, 92 of 09 (`backlog/tasks/task-1870 - ADR-225-raise-the-ESP32-S3-IPC-task-stack-ipc0-and-ipc1-to-at-least-1280-B-via-a-custom_sdkconfig-framework-lib-rebuild.md:38-40`). Sinds half november staat er steeds vaker een rolnaam vóór de id: `otgw-docs (95)`, `otgw-webui (ba)`, `otgw-dev`, `otgw-architect` en `otgw-bench-tester` (nieuw sinds 2026-11-15; `backlog/tasks/task-2965 - Capture-and-flash-.bat-wait-before-closing-on-a-double-click-and-offer-the-long-run-interactively-CLI-review-C2-C4.md:36`, `backlog/tasks/task-1889 - SAT-faster-curve-self-tune-hours-not-days-entry-329.md:78`, `backlog/tasks/task-2923 - Prerelease-AP-fallback-panics-in-the-wifi-task-when-the-heap-is-starved-NULL0x2c-in-ieee80211_hostap_attach.md:46`, `backlog/tasks/task-2955 - Repo-hygiene-clean-up-the-OTGW-firmware-repository-without-losing-anything.md:34`, `task-2955:38`). Daarnaast komen `otgw-poc-dev` en `otgw-ux-designer` voor (`backlog/tasks/task-2949.11 - PIC-settings-topics-retained-no-5-minute-republish-ADR-265-OQ3-option-D-cut-3a.md:8`, `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md:3`). Rolnamen staan ook als assignee in taken, terwijl de skill `-a @claude` voorschrijft: 43 assignee-regels in 41 actieve taakbestanden (`@otgw-dev` 21, `@otgw-poc-dev` 12, `@otgw-bench-tester` 3, `@otgw-docs` 3, `@otgw-architect` 2, `@otgw-ux-designer` 1, `@otgw-webui` 1), tegen 551 keer `@claude` (`backlog/tasks/task-1890 - SAT-PID-integral-halving-outside-deadband-instead-of-reset-entry-329.md:6`, `.claude/skills/implement-next-task/SKILL.md:131`; meetwijze: `grep "^  - '@otgw-" backlog/tasks/*.md`). De rol is een afspraak, geen bestand: een regelbestand dat de rolnamen vastlegt is niet gevonden in de repo, en `.claude/agents/` bevat alleen `otgw-device-verify.md`. Voor de bench-tester bestaat dus geen eigen agentdefinitie; het is de agent die Robert op 2026-11-11 van `otgw-cycle` hernoemde tot `otgw-bench-tester` (`backlog/tasks/task-1826 - Process-one-bench-tester-agent-flashes-and-tests-every-unit-developers-request-it.md:23`, `.claude/agents/otgw-device-verify.md:3`). Welke sessie op de peildatum de coördinator is, is niet gevonden in de repo.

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
    SUB["Subagents per session<br/>sonnet, haiku, opus"]:::agent
    LOCK["Machine-wide build lock<br/>assert-head.sh before BUILD START"]:::gate
    LEDGER["alpha-build-ledger.local.md<br/>gitignored"]:::store
  end

  NAS["Bench NAS<br/>bench.sh jobs, bench MQTT broker,<br/>headless Chromium"]:::ext
  UNITS["Bench units<br/>Classic soak unit with PIC,<br/>OTGW32 units, one on USB"]:::ext
  ALPHA["Discord alpha-testing"]:::ext
  BETA["Discord beta-testing<br/>and dev-sat-mqtt"]:::ext
  GH["GitHub origin/dev<br/>and Releases"]:::ship
  CLOUD["Claude Code on the web<br/>toolchain hook only"]:::ext

  R -- "DM: decision or explicit yes" --> CO
  CO -- "DM: one question, options, advice" --> R
  DEV -- "build start and end, bench request,<br/>tag + commit + tasks + evidence" --> CO
  CO -- "freeze, GO, task assignment" --> DEV
  CO -- "bench brief" --> BT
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
  DEV -- "SAT plan, wait for OK" --> SD
  CLOUD -.-> GH
```

| Sessie of rol | Wat zij doet | Wat zij niet doet | Bron |
|---|---|---|---|
| Coördinerende 2.0.0-sessie (coördinator) | Ontvangt build-aankondigingen, kondigt build- en push-freezes af, beheert het DM-kanaal met Robert en stempelt een interactief antwoord met `date`, geeft bench-aanvragen door, post het verslag in `#alpha-testing`, houdt het ledger bij, start de beta op T-75 en publiceert op T. Sinds 2026-11-26 publiceert hij beta's ook zelf: beta.438 met de hand, beta.451 met `scripts/beta_publish.py` (nieuw sinds 2026-11-15) | Geen harde stop zonder Roberts ja per actie | `CLAUDE.md:18-19`, `CLAUDE.md:117`, `.claude/rules/discord.md:21-22`, `.claude/skills/beta-release-2x/SKILL.md:79-82`, `backlog/tasks/task-3090 - Beta-release-script-scripts-beta_publish.py-verify-soaked-sha256-tag-draft-publish-re-download-check.md:45` |
| Ontwikkelsessie (developer; in notities `otgw-dev`, `otgw-webui`, `otgw-docs`, `otgw-architect`) | Draait `/implement-next-task` als hoofdsessie met eigen subagents; host-tests rood en groen, `evaluate.py --quick`, eigen bump, commit, esp32-combo-build; vraagt een bench-run aan; pusht en publiceert na het OK | Flasht nooit | `CLAUDE.md:118`, `CLAUDE.md:22`, `task-2955:34` |
| `otgw-bench-tester` (09) | Beheert alle hardware-units, flasht via OTA of USB, kiest de tests, legt bewijs vast en vinkt de bench-AC's af; laat sinds 2026-11-21 elke meting als job op de NAS lopen en draait daar ook de volledige testsuite met g++ (nieuw sinds 2026-11-15) | Bouwt de taak niet | `CLAUDE.md:22`, `task-1826:23-25`, `docs/guides/agent-build-and-bench.md:135-140`, `backlog/tasks/task-1843 - Advanced-hides-the-PIC-firmware-tab-without-a-PIC.md:33`, `backlog/tasks/task-3020 - Host-tests-make-the-C-test-harnesses-build-and-pass-with-g-musl-Alpine-so-the-NAS-full-suite-runs-them.md:22` |
| Comms-sessie (92, spreekt als BlueFlame) | Enige eigenaar van de notes-draft en de Discord-postdraft, bijgewerkt na elke push. Sinds 2026-11-27 ook eigenaar van twee stappen na elke release: één bericht aan iedereen die een uitgebrachte taak aandroeg, en per beta één post aan Sergeant D in `#dev-sat-mqtt` over wat in SAT veranderde (hoofdstuk 6) | `CLAUDE.md` definieert de rol niet | `backlog/tasks/task-1928 - SAT-research-improvements-beyond-thermo-nova-self-tune-boost-detection-weather-heating-curve.md:36`, `.claude/skills/beta-release-2x/SKILL.md:89-90`, `.claude/skills/beta-release-2x/SKILL.md:360-361`, `.claude/skills/release-2x/SKILL.md:217-218` |
| Subagents | Implementeren, draaien gates, reviewen; rapporteren aan de hoofdsessie | Bumpen, committen en pushen nooit | `.claude/skills/implement-next-task/SKILL.md:42-43` |
| Cloudsessie (Claude Code on the web) | Een SessionStart-hook zet de build-toolchain klaar als `CLAUDE_CODE_REMOTE` waar is | Een rol in de sessietopologie (berichten, bench, ledger) is niet gevonden in de repo | `.claude/hooks/session-start-build-toolchain.sh:2-16`, `.claude/settings.json:27` |

Er zijn ten minste drie bench-units: een Classic met PIC (de soak-unit voor beta's), een OTGW32 met OT-Direct en een tweede OTGW32 met OT-Direct aan USB (de vaste unit van `otgw-device-verify`) (`task-1843:33`, `.claude/skills/beta-release-2x/SKILL.md:96`, `.claude/agents/otgw-device-verify.md:11`). De hardware van de unit zonder USB verschilt per ADR, en sinds 2026-11-27 noemen een taaktitel en commits ook een unit zonder PSRAM; of dat een vierde unit is of dezelfde op een nieuw adres, is niet gevonden in de repo (S11.18). Dit document noemt units bij hun rol, niet bij hun adres. Volgens de gids voor een tweede machine staat het overzicht van alle units in het sessiegeheugen van de werkplek van de maintainer, niet in de repo (`docs/guides/second-machine-setup.md:44-46`); losse adressen staan wel in agent- en skillbestanden (`docs/guides/agent-build-and-bench.md:82`, `.claude/skills/beta-release-2x/SKILL.md:96`, `.claude/agents/otgw-device-verify.md:10-13`). Het ledger, de post-registers en de webhook leven buiten git (`docs/guides/second-machine-setup.md:9-18`).

**Laptop en NAS (nieuw sinds 2026-11-15).** Sinds 2026-11-21 lopen alle metingen tegen een unit als jobs op de NAS van de bench: telnetloggers, REST-pollers, MQTT-abonnementen, soaks, captures en A/B-reruns. De laptop doet builds, host-tests, USB-flashes en coördinatie; de jobs lopen door als de laptop herstart (`docs/guides/agent-build-and-bench.md:135-140`). De gereedschappen staan in `scripts/nas-bench/` (`docs/guides/agent-build-and-bench.md:142-151`). Een soak loopt sinds 2026-11-26 tegen een broker van de bench zelf, `otgw-bench-mqtt`, en telt alleen als minstens 99 % van de health-samples `mqttconnected` meldt (`docs/guides/agent-build-and-bench.md:120-125`, `.claude/skills/beta-release-2x/SKILL.md:227-230`). Bench-bewijs gaat naar een map buiten de repo, `OTGW-field-data` (`docs/guides/agent-build-and-bench.md:205-210`).

**Worktrees en lanes.** Werk op één lijn gaat direct op `dev`. Een extra worktree is er alleen voor een echt parallelle lane en verdwijnt direct na de merge; per live sessie geldt één worktree (`CLAUDE.md:174`). Die regel komt uit een waargenomen fout van 2026-05-29: twee sessies in één tree gaven indexcorruptie en botsende `.pio`-builds (`docs/guides/worktrees.md:37-45`). Afsluiten gaat volgens "Finish a lane": pushen, `git fetch --prune`, met `git cherry origin/dev <branch>` bewijzen dat het werk geland is, dan branch en worktree weg; andermans branch of vuile tree gaat naar de coördinator (`CLAUDE.md:25`, `docs/guides/worktrees.md:15-25`). De bench-tester houdt een vaste worktree `wt-09-bench`, die bij de repo-opruiming van 2026-11-20 als "HARD-keep" is aangemerkt, net als elke lane die de coördinator vasthoudt (`task-2955:28`). Een verse worktree haalt via de post-checkout-hook nu vier submodules op, waaronder het privé-register `docs/sat/decisions` voor wie toegang heeft (gewijzigd 2026-11-21; `.gitmodules:1-13`, `.githooks/post-checkout:22-33`). Cross-line werk krijgt één masterplan dat Robert goedkeurt, daarna één taak en één agent per lijn (`CLAUDE.md:174`, `docs/guides/worktrees.md:67-82`).

### 5.2 Hoe sessies met elkaar praten

Er zijn drie dragers: berichten tussen sessies met de coördinator als knooppunt, het lokale ledger, en Discord. Voor berichten tussen sessies noemen twee skills de drager: de peer-berichten van Claude Code, `ListAgents` plus een bericht aan een live sessie (`.claude/skills/release-2x/SKILL.md:73`, `.claude/skills/update-docs-2x/SKILL.md:294`). Voor de build-aankondiging, de bench-aanvraag en het bench-oordeel noemen de regels alleen dat ze gebeuren, niet langs welke drager; "sessiebericht" in de tabel betekent daarom: drager niet vastgelegd. De Discord-kant (kanalen, toon, DM-opmaak) staat in hoofdstuk 6; hier alleen wie wat aan wie meldt.

| Van | Naar | Drager | Inhoud | Bron |
|---|---|---|---|---|
| Developer | Coördinator | sessiebericht | Build-aankondiging vóór de start en bij het einde; vóór BUILD START bewijst `scripts/assert-head.sh <hash>` dat HEAD de aangekondigde commit is (nieuw sinds 2026-11-15) | `CLAUDE.md:117`, `scripts/assert-head.sh:2-10` |
| Coördinator | Developers | sessiebericht | Build- of push-freeze | `CLAUDE.md:117`, `CLAUDE.md:25` |
| Developer | Coördinator, dan bench-tester | sessiebericht | Bench-aanvraag: githash, absoluut artefactpad, te controleren gedrag | `CLAUDE.md:22`, `docs/guides/agent-build-and-bench.md:9` |
| Bench-tester | Coördinator, dan taaknotities | sessiebericht | Uitslag met bewijs; hij vinkt de bench-AC's zelf af | `CLAUDE.md:22` |
| Pushende sessie | Coördinator | sessiebericht | Tag, commit, taken en bewijs | `.claude/rules/discord.md:21` |
| Pushende sessie | `#alpha-testing` | webhook via `scripts/discord-post-build.sh` | Flashzip met `-m "TASK-NNN: ..."`; weigert als de githash niet HEAD is of `src/` vuil is | `.claude/rules/discord.md:19`, `scripts/discord-post-build.sh:2-15` |
| Coördinator | `#alpha-testing` | Discord MCP | Verslag in gewone taal; meerdere tags mogen in één bericht | `.claude/rules/discord.md:21` |
| Coördinator | Ledger tegen git | `git log -G"_VERSION_PRERELEASE"` | Vóór elke post: elke tag die niet gepost of gedekt is, gaat mee met de volgende zip | `.claude/rules/discord.md:22` |
| Elke sessie | Robert | Discord-DM via de coördinator | Eén vraag per bericht, opties met gevolgen, gewogen aanbeveling. DM is de standaard; alleen als Robert er in de coördinatorsessie om vraagt, antwoordt hij voor die batch interactief, en de coördinator noteert "interactive, HH:MM" (gewijzigd 2026-11-26) | `CLAUDE.md:18-19`, `CLAUDE.md:62` |
| Coördinator (`/beta-release-2x`) | Peers en comms-sessie | sessiebericht | Id van de kandidaatcommit na de push op T-75, zodat de comms-sessie weet waar de release eindigt | `.claude/skills/beta-release-2x/SKILL.md:113-115` |
| Comms-sessie (BlueFlame) | Aandragers en Sergeant D | Discord of het GitHub-issue | Na publicatie: één bericht per aandrager per release; één SAT-post per beta in `#dev-sat-mqtt` (nieuw sinds 2026-11-15) | `.claude/skills/beta-release-2x/SKILL.md:360-361` |
| `/release-2x` | Alle live peers | `ListAgents` plus bericht | Freeze van dev-pushes en builds | `.claude/skills/release-2x/SKILL.md:73` |
| `/update-docs-2x` | 2.0.0-lead-sessie | `ListAgents` plus bericht | Toestemming vóór een docs-push | `.claude/skills/update-docs-2x/SKILL.md:294-296` |

Het ledger `.claude/alpha-build-ledger.local.md` staat in de hoofd-dev-tree en is gitignored; `scripts/alpha_ledger.py` bouwt het opnieuw op uit git en de lokale post-registers (`.claude/rules/discord.md:21`, `.gitignore:47`, `scripts/alpha_ledger.py:2-16`).

In de taaknotities is de knooppuntrol breder dan de regeltekst: de coördinator wijst taken en eigenaarschap toe, geeft het GO voor een push, keurt plannen goed en kondigt rond een beta freezes af (`task-1870:38`, `task-2965:36`, `backlog/tasks/task-2927 - Web-UI-the-settings-help-popups-stay-English-in-NL-DE-and-EL-ADR-219-scope-includes-the-settings-help.md:52`, `backlog/tasks/task-3167 - SAT-underfloor-cold-setpoint-21-to-22-a-request-of-exactly-22-idles-like-5.1.0-Sergeant-D-Q-COLD21a-B.md:43`). Robert typt daarnaast ook rechtstreeks in andere sessies: de gemiste beta van 2026-11-20 vroeg hij in de CLI van sessie 92 (`backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md:21`).

**Werkwijze die voor elke sessie geldt (nieuw sinds 2026-11-15).**

| Regel | Wat zij vraagt | Sinds | Bron |
|---|---|---|---|
| Statusberichten | Een bericht dat "committed", "pushed" of "build started" meldt, citeert de uitvoer van `git rev-parse --short HEAD` of de eerste regel van het buildlog, genomen in dezelfde aanroep nadat het commando terugkwam. Nooit rapporteren vanuit het plan | 2026-11-26 | `CLAUDE.md:28` |
| Explain the number | Vóór een meting vastleggen welke uitkomst het besluit verandert en wat de ruisvloer is; erna benoemen wat het getal begrenst, uit tellers of een profiel van de run zelf, en uitsluiten wat het anders kan meten. Aantal runs, spreiding en begrenzer blijven bij het getal | 2026-11-20 | `CLAUDE.md:65`, `docs/process/directive-changelog.md:31` |
| Sequence verifiable units | Werk in kleine eenheden die elk in een controleerbare toestand eindigen; de volgende begint pas als de huidige groen is. Volgorde die het werk bewijst: falende test vóór de fix, baseline vóór de behandeling. Elke commit staat op zichzelf | 2026-11-20 | `CLAUDE.md:66`, `docs/process/directive-changelog.md:31` |
| Toegeschreven tijden en getallen | Een tijd, datum of getal dat aan Robert of Sergeant D wordt toegeschreven, wordt letterlijk geciteerd met het bericht-ID; de tijd komt uit een read-back of uit `date`, nooit uit het geheugen | 2026-11-26 | `.claude/rules/discord.md:33-39` |
| Taak-ID's | Pre-commit weigert een tweede taakbestand met hetzelfde ID; pre-push weigert een taak-ID dat `origin/dev` al onder een andere naam heeft | 2026-11-25 en 2026-11-26 | `.githooks/pre-commit:43-46`, `.githooks/pre-push:2-6` |
| Tijd in het onderwerp | Commit-msg weigert een `docs(adr)`- of `docs(skill)`-onderwerp dat een tijd noemt die later is dan de auteursdatum (TASK-3098). De hooks gelden voor elke agent die commit in een clone met `core.hooksPath .githooks` | 2026-11-26 | `.githooks/commit-msg:85-94`, commit `aaf69458c`, `CLAUDE.md:24` |

### 5.3 Subagents en modelverdeling

De hoofdsessie draait op het model dat de maintainer met `/model` koos en houdt vier dingen in eigen hand: het ontwerp, de advisor-calls, het eindoordeel over bewijs en elke Discord-post. De rest delegeert zij met de `model`-parameter van de Agent-tool (`.claude/skills/implement-next-task/SKILL.md:29-31`). Deze verdeling is sinds 2026-11-15 niet gewijzigd.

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
  subgraph BUILD["Coding and running"]
    IMPL["Implementation agent<br/>sonnet"]:::agent
    RUN["Runner<br/>haiku"]:::agent
  end
  subgraph REVIEW["Reviewer team, parallel, told to refute"]
    OPUS["Correctness end to end<br/>opus"]:::agent
    RULES["Project rules and regressions<br/>sonnet"]:::agent
    TESTS["Tests and evidence<br/>sonnet"]:::agent
    EXTRA["Extra lens: security, UI<br/>sonnet"]:::agent
    SATL["SAT register check<br/>private decisions register"]:::agent
  end

  RAW["Raw evidence<br/>exit code, SUCCESS line,<br/>timestamps, test counts"]:::store
  ACT["Bump, commit, push<br/>one at a time"]:::gate

  MAIN -- "plan" --> ADV
  ADV -- "findings" --> MAIN
  MAIN -- "plan, files, rules" --> IMPL
  MAIN -- "run gates" --> RUN
  RUN -- "verbatim output" --> RAW
  IMPL -- "uncommitted diff" --> REVIEW
  REVIEW -- "findings" --> MAIN
  RAW -- "read by main session itself" --> MAIN
  MAIN --> ACT
```

| Werksoort | Model | Reden uit de skill | Bron |
|---|---|---|---|
| Ontwerp, advisor-calls, eindoordeel over bewijs, elke Discord-post | hoofdsessie (keuze via `/model`) | "owns design, the advisor calls, the final judgement on evidence, and every Discord post" | `.claude/skills/implement-next-task/SKILL.md:29-30` |
| Implementatie (code, tests, docs) | `sonnet` | "Strong coder, faster and cheaper." | `.claude/skills/implement-next-task/SKILL.md:35` |
| `build.bat`, `evaluate.py`, tests en bench-scripts draaien en de ruwe output melden | `haiku` | "Mechanical; must quote output verbatim." | `.claude/skills/implement-next-task/SKILL.md:36` |
| Reviewteam | `sonnet` per lens plus één `opus` op correctheid | "Diverse lenses, one strong critic." | `.claude/skills/implement-next-task/SKILL.md:37` |
| Plan-zelfreview | advisor; zonder advisor-tool één `opus`-reviewagent | Kritische toets vóór de implementatie | `.claude/skills/implement-next-task/SKILL.md:157-161` |

De reviewlenzen zijn: correctheid end-to-end (`opus`); projectregels en regressies (`sonnet`); tests en bewijs, met de vraag of de test de echte code aanroept (`sonnet`); een extra lens waar de wijziging erom vraagt, zoals security bij auth of OTA en UI bij webwijzigingen; en bij SAT een reviewer die de diff tegen elke entry van `docs/sat/decisions/sergeant-d-corrections.md` legt, het register in de privé-submodule (gewijzigd 2026-11-21). De opdracht is weerleggen, niet goedkeuren (`.claude/skills/implement-next-task/SKILL.md:206-217`).

**De hoofdsessie leest het ruwe bewijs zelf.** De skill zegt het zo: "A weaker model claims PASS more easily. Never accept a subagent's verdict on its own". Vóór het afvinken van een AC leest de hoofdsessie de exitcode, de SUCCESS-regel, de tijdstempels van de artefacten, de testaantallen en de voor- en nawaarden (`.claude/skills/implement-next-task/SKILL.md:39-41`). Elke reviewbevinding toetst zij zelf aan de code voordat die wordt verwerkt of gemotiveerd afgewezen (`.claude/skills/implement-next-task/SKILL.md:219-221`). Bumpen, committen en pushen doet alleen de hoofdsessie, één voor één, omdat `.pio/` en de git-index gedeeld zijn (`.claude/skills/implement-next-task/SKILL.md:42-43`).

#### Commitpraktijk: welke modelfamilie tekent mee (nieuw sinds 2026-11-15)

De skill legt alleen het model van de subagents vast; het model van de hoofdsessie staat niet in de repo. De co-auteurtrailers van de commits laten zien welke modelfamilie in de praktijk de commits maakte. Van de 1.312 commits zonder merges op `dev` sinds de vorige peildatum dragen er 879 een Opus-trailer, 421 een Sonnet-trailer en 12 geen trailer. Sonnet-trailers verschijnen vanaf 2026-11-24 (2 commits), daarna 88, 64, 167 en 98 per dag en 2 op 2026-11-29. In hetzelfde bereik staan 12 verschillende `Claude-Session`-trailers. Meetwijze: `git log --no-merges --format='%(trailers:key=Co-Authored-By,valueonly)' e22c59e..0243dfbfc | sort | uniq -c`, per dag met `--date=short`; in deze ronde herhaald met dezelfde uitkomst. Een regel die zegt wanneer een hoofdsessie op Sonnet draait, is niet gevonden in de repo.

```mermaid
pie showData title Co-author trailers on dev, 2026-11-15 to 2026-11-29
  "Opus" : 879
  "Sonnet" : 421
  "No trailer" : 12
```

#### Alle modellen in de werkplaats

De skills en agentdefinities noemen modellen bij hun familie-alias; dit document noemt geen versienummers. Het model van de hoofdsessie kiest de maintainer per sessie.

| Modelfamilie of alias | Waar | Voor welk werk | Wie kiest | Bron |
|---|---|---|---|---|
| Model van de hoofdsessie | elke lokale Claude Code-sessie (coördinator, comms, ontwikkelaar, bench-tester) | ontwerp, advisor-calls, eindoordeel, posts | de maintainer met `/model`; in de commits van deze periode Opus en, sinds 2026-11-24, ook Sonnet | `.claude/skills/implement-next-task/SKILL.md:29-30`; trailermeting hierboven |
| `sonnet` | implementatie-subagents, reviewlenzen; de agentdefinities `otgw-device-verify` en `adr-generator` | code, tests, docs; review per lens; device-verificatie; ADR schrijven | de skill of de frontmatter | `.claude/skills/implement-next-task/SKILL.md:35`, `.claude/skills/implement-next-task/SKILL.md:37`, `.claude/agents/otgw-device-verify.md:2-5`, `tools/adr-kit/agents/adr-generator.md:2-5` |
| `haiku` | runner-subagents | build, evaluator, tests en bench-scripts draaien, uitvoer letterlijk citeren | de skill | `.claude/skills/implement-next-task/SKILL.md:36` |
| `opus` | één reviewer op correctheid; plan-review zonder advisor-tool; vertaal-, review- en editoragents | de sterkste kritiek | de skill of het workflowscript | `.claude/skills/implement-next-task/SKILL.md:37`, `.claude/skills/implement-next-task/SKILL.md:157-161`, `.claude/workflows/translate-webui-language.js:45`, `.claude/workflows/translate-webui-language.js:57`, `.claude/workflows/translate-webui-language.js:67` |
| advisor-tool | plan-zelfreview in stap 3 | kritische toets vóór de implementatie | de skill | `.claude/skills/implement-next-task/SKILL.md:157-161` |
| Fable | read-only auditsubagent van de coördinator (2026-11-12) | audit van code en specificatie | de sessie die de subagent start | `docs/reviews/2026-11-12_pic68-otdirect-parity-audit/REVIEW.md:3`, `docs/reviews/2026-11-12_pic68-otdirect-parity-audit/REVIEW.md:6` |
| Opus (extern) | externe codereview van 2026-04-21, buiten de eigen pijplijn | review van de C-codebase | niet vermeld | `.external-reviews/HANDOFF-claude-review-c-codebase-303Qj.md:3-4` |
| Sonnet, alternatief Haiku | LLM-pass van `adr-judge`; staat sinds 2026-05-31 standaard uit | oordeel van een diff tegen ADR-tekst | `judge.llm_model` in `.adr-kit.json` | `.claude/adr-kit-guide.md:92`, `.claude/adr-kit-guide.md:99`, `bin/adr-judge:13-14`, `.githooks/pre-commit:67-70` |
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
  ORC["Orchestrator<br/>main session, model via /model<br/>co-author trailers Opus or Sonnet"]:::bot
  IMP["Implementer<br/>sonnet"]:::agent
  RUN["Runner<br/>haiku"]:::agent
  CRI["Critic<br/>opus plus sonnet lenses"]:::agent
  PLN["Plan check<br/>advisor or opus"]:::agent
  AUD["Auditors outside the cycle<br/>Fable subagent, external Opus review"]:::ext
  JDG["Gate judge<br/>Sonnet pass of adr-judge, off"]:::gate
  OTH["Other products<br/>Copilot, Codex, CI Claude<br/>model mostly not set"]:::ext
  ORC --> IMP & RUN & CRI & PLN
  ORC -.->|"read-only audit"| AUD
  JDG -.->|"would judge commits"| ORC
  OTH -.->|"same repo, own instructions"| ORC
```

### 5.4 Eigen agentdefinities en workflows

| Artefact | Soort | Model | Wat het doet | Bron |
|---|---|---|---|---|
| `.claude/agents/otgw-device-verify.md` | agentdefinitie, de enige in `.claude/agents/` | `sonnet`; tools Bash, Read, Write, Glob, Grep | Build, flash en verificatie op het apparaat; geeft alleen een compacte samenvatting terug, zodat buildlog en esptool-uitvoer buiten de context van de aanroeper blijven. Volgens de beschrijving alleen voor de bench-tester | `.claude/agents/otgw-device-verify.md:2-8` |
| `.claude/workflows/translate-webui-language.js` | Workflow-script | translate, twee reviewers en editor op `opus`; prepare en verify zonder model-parameter | Vier fasen (Prepare, Translate, Review, Verify) met zes agentaanroepen. Het script raakt alleen de web-UI, nooit de firmware | `.claude/workflows/translate-webui-language.js:1-11`, `.claude/workflows/translate-webui-language.js:28-70` |
| `.claude/workflows/archive/implement-next-task-865-drain.js` | Workflow-script, gearchiveerd | niet vermeld | De oude drain-engine voor TASK-865 (Audit, Select, Implement, Review, Land, Announce, ADR Evaluation). De skill zegt: "do not run it" | `.claude/skills/implement-next-task/SKILL.md:15-17`, `.claude/workflows/archive/implement-next-task-865-drain.js:4-12` |
| `tools/adr-kit/agents/adr-generator.md` | agentdefinitie van de ADR-kit | `sonnet`; tools Read, Write, Edit, Glob, Grep, Bash | Schrijft één volledige ADR in `docs/adr/`; zie hoofdstuk 10 | `CLAUDE.md:178`, `tools/adr-kit/agents/adr-generator.md:2-5` |

De map-inhoud is sinds 2026-11-15 niet gewijzigd: `git diff --stat e22c59e HEAD -- .claude/agents .claude/workflows` is leeg.

**Review- en auditagents.** Naast de cyclus bestaat een aparte laag van reviews en audits, met hun uitkomst als kennisbron in de repo (hoofdstuk 9).

| Artefact | Wie start het, welk model | Uitkomst | Bron |
|---|---|---|---|
| `.full-review/` | Meerfasige review van 2026-04-30; model niet vermeld | fasebestanden en een state-bestand; alle 15 Highs gesloten. Het oude archief `.full-review-archive-20260421-085044` is opgeruimd; zijn state-bestand staat nu in `.full-review/archive/` (gewijzigd 2026-11-21) | `.full-review/state.json:1-16`, `.full-review/archive/state.json:1-16` |
| `.external-reviews/` | Review buiten de eigen pijplijn, Opus, 2026-04-21; sinds 2026-11-15 geen nieuwe externe ronde | handoff-document met bevindingen | `.external-reviews/HANDOFF-claude-review-c-codebase-303Qj.md:3-4` |
| `docs/reviews/` | Reviews en audits per onderwerp, onder meer de read-only Fable-audit van de coördinator (2026-11-12). Nieuw sinds 2026-11-15: interne UX-reviews door de rol `otgw-ux-designer`, toegewezen door de coördinator, die de bevindingen omzet in taken voor `otgw-webui` | 25 reviewmappen, één overzichtspagina en `archive/`; 99 bestanden | `docs/reviews/2026-11-12_pic68-otdirect-parity-audit/REVIEW.md:3`, `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md:3`; `find docs/reviews -type f`, `ls docs/reviews` |
| `docs/audits/` | Losse audits | 7 bestanden | `ls docs/audits` |

De vertaalworkflow laat het patroon van §5.3 in het klein zien: `opus` voor het vertalen, voor de twee adversariële reviewers en voor een editor die elke bevinding zelf tegen de code toetst (`.claude/workflows/translate-webui-language.js:52-67`).

### 5.5 Skill-inventaris

De repo telt 11 skills in `.claude/skills/`, 2 commands in `.claude/commands/`, 1 agentdefinitie in `.claude/agents/` en 1 actief Workflow-script in `.claude/workflows/` (plus 1 in `archive/`); die aantallen zijn gelijk aan 2026-11-15. Zes skills dragen `disable-model-invocation: true`: alleen de gebruiker roept ze aan (`beta-prerelease`, `flash`, `release`, `release-2x`, `update-docs`, `update-docs-2x`). Inhoudelijk gewijzigd zijn vijf `SKILL.md`-bestanden, twee scripts van `analyze-capture` en het command `backlog_discord`. Meetwijze: `ls` van de vier mappen, `grep -l "disable-model-invocation: true" .claude/skills/*/SKILL.md` en `git diff --stat e22c59e HEAD -- .claude/skills .claude/commands .claude/agents .claude/workflows` (8 bestanden, 262 regels erbij, 74 eraf).

| Skill of command | Trigger | Doel | Kanalen | Toestemmingsniveau | Bron |
|---|---|---|---|---|---|
| `/implement-next-task` | "pak de volgende taak", "implement next task"; door het model aan te roepen | Doorlopende cyclus over het 2.0.0-backlog, taak voor taak | `#alpha-testing` (meldingen zijn notices), DM aan Robert, Sergeant D bij SAT, GitHub via `gh` | Autonoom; stopt voor PIC-flash, release, push naar `main`, force-push en andermans werk mergen | `.claude/skills/implement-next-task/SKILL.md:1-25`, `.claude/skills/implement-next-task/SKILL.md:57`, `.claude/skills/implement-next-task/SKILL.md:86-87`, `.claude/skills/implement-next-task/SKILL.md:132-133`, `.claude/skills/implement-next-task/SKILL.md:168-172` |
| `/beta-release-2x` | De coördinator start haar zelf op T-75; hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00 (gewijzigd 2026-11-27) | Publieke 2.x-beta vanaf `dev`: kandidaatcommit met release-docs, build, 60 min soak op de releasebuild, tag, draft-first prerelease | `#beta-testing`, `#alpha-testing`, `#dev-sat-mqtt`, GitHub Releases | Staande toestemming van Robert sinds 2026-11-14; geen soak-waiver | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:49-58`, `.claude/skills/beta-release-2x/SKILL.md:69`, `.claude/skills/beta-release-2x/SKILL.md:79-82` |
| `/release-2x` | Alleen gebruiker | Stabiele 2.x-release op `release/2.x`; nog niet uitgevoerd: `git tag -l 'v2*'` geeft alleen beta-tags | Aankondiging NL en EN, GitHub Releases, DM | Drie checkpoints; per actie een expliciete ja per DM | `.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/release-2x/SKILL.md:43-49`, `.claude/skills/release-2x/SKILL.md:64-72` |
| `/update-docs-2x` | Alleen gebruiker, of release-mode vanuit de twee 2.x-releaseskills | Handleidingen EN en NL, API-docs en C4-docs bijwerken sinds de laatste v2-tag | Geen Discord; bericht aan de 2.0.0-lead-sessie | Vraagt toestemming vóór de push; één background-subagent tegelijk, die alleen docs wijzigt | `.claude/skills/update-docs-2x/SKILL.md:1-34`, `.claude/skills/update-docs-2x/SKILL.md:112-113`, `.claude/skills/update-docs-2x/SKILL.md:294-296` |
| `/release` | Alleen gebruiker | Doorverwijzing naar de 1.x-releaseskill in de `otgw-1.x.x`-worktree | geen | Eigen proces staat op de 1.x-lijn | `.claude/skills/release/SKILL.md:1-5` |
| `/beta-prerelease` | Alleen gebruiker | Doorverwijzing naar de 1.x-beta-skill | geen | Voor een 2.x-beta verwijst zij naar `/beta-release-2x` | `.claude/skills/beta-prerelease/SKILL.md:1-5` |
| `/update-docs` | Alleen gebruiker | 1.x-documentatie-update; volledige kopie in de dev-tree | niet vermeld | Alleen 1.x-lijn | `.claude/skills/update-docs/SKILL.md:1-5`, `CLAUDE.md:164` |
| `/flash` | Alleen gebruiker | Bouwen en via USB flashen; verouderd, zie hoofdstuk 7 | geen | Botst met de bench-tester-regel | `.claude/skills/flash/SKILL.md:1-5`, `CLAUDE.md:22` |
| `analyze-capture` | Een tester post of mailt een capture; Robert vraagt wat een ketel deed; door het model aan te roepen | Capture omzetten in getelde feiten, een verhaal in tijdsvolgorde en grafieken | Discord alleen als Robert erom vraagt | Geen eigen stop | `.claude/skills/analyze-capture/SKILL.md:1-11`, `.claude/skills/analyze-capture/SKILL.md:96-99` |
| `translate_webui_otgw-firmware` | Robert vraagt een nieuwe web-UI-taal, ontbrekende vertalingen of een review; door het model aan te roepen | Taalpakket toevoegen of bijwerken via het Workflow-script | Materiaal naar de comms-agent | Push na het go van de coördinator | `.claude/skills/translate_webui_otgw-firmware/SKILL.md:8-22`, `.claude/skills/translate_webui_otgw-firmware/SKILL.md:65-69` |
| `firmware-design-handoff` | Door het model aan te roepen; generieke skill | Design-system-pakket voor een on-device web-UI | geen | Geen eigen stop; stelt eerst vragen aan de gebruiker | `.claude/skills/firmware-design-handoff/SKILL.md:1-4`, `.claude/skills/firmware-design-handoff/SKILL.md:25-27` |
| `/backlog_discord` | Stap 0 van de cyclus, of los | Onbeantwoorde berichten beantwoorden en backlog-verzoeken uit Discord afhandelen; zie hoofdstuk 6 | `#dev-sat-mqtt` (backlog-commando's) en `#alpha-testing` (gelezen, geen commando's) | Phase 0 draait altijd; Phase 1 stopt bij een watermerk jonger dan 5 minuten | `.claude/commands/backlog_discord.md:1-16`, `.claude/commands/backlog_discord.md:27-31`, `.claude/commands/backlog_discord.md:40-41`, `.claude/skills/implement-next-task/SKILL.md:45-50` |
| `/check_otgw_issues` | Handmatig | Discord, GitHub en Tweakers scannen op meldingen; zie hoofdstuk 6 | Discord, GitHub, Tweakers | Fixes pas na goedkeuring van de ontwikkelaar | `.claude/commands/check_otgw_issues.md:1-3`, `.claude/commands/check_otgw_issues.md:227` |

**Wat sinds 2026-11-15 inhoudelijk veranderde.**

| Skill of command | Wijziging | Datum | Bron |
|---|---|---|---|
| `analyze-capture` | Het registerpad wijst naar de privé-submodule `docs/sat/decisions/`; de OTGW32 mag bij naam, zonder Discord-aankondiging van de hardware. De scripts tellen de warmtevraag van de master nu apart van de pompnadraai en lezen `.tar.xz`-uploads in delen | 2026-11-15 tot 2026-11-27 | `.claude/skills/analyze-capture/SKILL.md:59-62`, `.claude/skills/analyze-capture/SKILL.md:96-99`, `.claude/skills/analyze-capture/scripts/capture_summary.py:164-167`, `.claude/skills/analyze-capture/scripts/capture_summary.py:4`, `.claude/skills/analyze-capture/scripts/capture_summary.py:65-66` |
| `/beta-release-2x` | Publicatievenster: hoogstens één beta per 3 uur tussen 07:00 en 22:00, T is het publicatiemoment (vervangt de slots 08:00/20:00 en de tussenregels van 2026-11-25) | 2026-11-27 | `.claude/skills/beta-release-2x/SKILL.md:49-53` |
| | Drie soakniveaus: 15 min per taak, 60 min op de beta-releasebuild, meer dan 24 uur vóór de stabiele release; reden voor 60 min is het uurblok na 3600 s uptime | 2026-11-25 | `.claude/skills/beta-release-2x/SKILL.md:59-65` |
| | Soak tegen een broker van de bench zelf, met minstens 99 % `mqttconnected` | 2026-11-26 | `.claude/skills/beta-release-2x/SKILL.md:227-230` |
| | Release-docs gaan volgens de skill ín de kandidaatcommit, vóór de build; bundelen is de standaard, met één commit per taak en een halveringsterugval | 2026-11-25 | `.claude/skills/beta-release-2x/SKILL.md:66-68`, `.claude/skills/beta-release-2x/SKILL.md:75-78` |
| | Release notes in gewone taal: korte kop, "Which builds are in this beta", "What is new, in plain words"; TASK-nummers alleen als verwijzing | 2026-11-27 | `.claude/skills/beta-release-2x/SKILL.md:136-146` |
| | Geen losse `.ino.bin` of `.littlefs.bin` als release-asset (TASK-3116) | 2026-11-27 | `.claude/skills/beta-release-2x/SKILL.md:244-250` |
| | Eén `#beta-testing`-post per release; na publicatie meldt BlueFlame de wijziging aan elke aandrager en aan Sergeant D; in de notes een SAT-blok waarvan de entrynummers buiten de publieke tekst blijven | 2026-11-27 | `.claude/skills/beta-release-2x/SKILL.md:153-154`, `.claude/skills/beta-release-2x/SKILL.md:326-328`, `.claude/skills/beta-release-2x/SKILL.md:360-361` |
| | De OTGW32 mag in docs en op GitHub bij naam, als een van de twee ondersteunde configuraties | 2026-11-27 | `.claude/skills/beta-release-2x/SKILL.md:40-43` |
| `/implement-next-task` | SAT-uitzondering van stap 4: het plan citeert onze implementatie en de vastgelegde besluiten en noemt Alex Wijns SAT (`other-projects/SAT-develop/`) als referentie, niet meer de thermo-nova-code op een vastgepinde commit; registerpad naar `docs/sat/decisions/` in stap 2, 3, 4 en 6 | 2026-11-21 | `.claude/skills/implement-next-task/SKILL.md:141-143`, `.claude/skills/implement-next-task/SKILL.md:168-181` |
| | De OTGW32 mag bij naam in issue-commentaar en in het `#alpha-testing`-verslag; cyclus en modeltabel zijn ongewijzigd | 2026-11-22 en 2026-11-27 | `.claude/skills/implement-next-task/SKILL.md:92-93`, `.claude/skills/implement-next-task/SKILL.md:247-249` |
| `/release-2x` | Poort: een long run van meer dan 24 uur op de exacte productiebinary, die velddata mag zijn; het aantal units is een open vraag voor Robert | 2026-11-25 | `.claude/skills/release-2x/SKILL.md:58-63` |
| | Phase 3b: optionele dry run vóór de go, lokaal bouwen en benchen zonder push of tag; daarna exact dezelfde commit publiceren met sha256-controle | 2026-11-25 | `.claude/skills/release-2x/SKILL.md:141-147` |
| | Stap 3b: `CONTRIBUTORS.md` bijwerken en het About-scherm gelijktrekken; geen losse binaire assets; meldingen aan aandragers en aan Sergeant D | 2026-11-20 en 2026-11-27 | `.claude/skills/release-2x/SKILL.md:106`, `.claude/skills/release-2x/SKILL.md:183-186`, `.claude/skills/release-2x/SKILL.md:217-218` |
| `/update-docs-2x` | `docs/MANUAL.md` wordt gegenereerd met `scripts/build_manual.py`; `tests/test_manual_generated.py` faalt als het bestand achterloopt | 2026-11-18 | `.claude/skills/update-docs-2x/SKILL.md:273-279` |
| | Hoofdstuk 5 (SAT) leest het register in `docs/sat/decisions/`; een uitspraak over wat SAT hoort te doen citeert een vastgelegd besluit of onze firmware, Alex Wijns SAT is referentie | 2026-11-21 | `.claude/skills/update-docs-2x/SKILL.md:153-158` |
| | De OTGW32 mag in README, handleidingen en release notes | 2026-11-27 | `.claude/skills/update-docs-2x/SKILL.md:41-44` |
| `/backlog_discord` | Alleen het registerpad: besluiten van Sergeant D worden vastgelegd in `docs/sat/decisions/sergeant-d-corrections.md` | 2026-11-21 | `git diff e22c59e HEAD -- .claude/commands/backlog_discord.md` (2 regels) |

Naast de skills kwamen er scripts die het releasewerk dragen maar die de beta-skill nog niet noemt in Phase 4 en 5: `scripts/beta_publish.py` doet tag, draft, publicatie en hercontrole in één commando en staat een echte run pas toe na twee dry runs op twee verschillende beta's (`scripts/beta_publish.py:2-22`). De skill noemt het script alleen bij de assetcontrole (`.claude/skills/beta-release-2x/SKILL.md:249-250`). `scripts/beta_changes_since.py` zet de commits sinds de vorige beta-tag in drie groepen als checklist voor de notes; de skill noemt het niet (`scripts/beta_changes_since.py:2-10`). De pijplijn zelf staat in hoofdstuk 7.

**Plugin-skills buiten de repo.** Twee plugins leveren skills die niet in `.claude/skills/` staan. De ADR-kit levert `/adr-kit:context`, `/adr-kit:adr` en de `adr-generator`-subagent (hoofdstuk 10). De superpowers-skills zijn niet in de repo geïnstalleerd, maar hun gebruik is aantoonbaar: `CLAUDE.md` vraagt `superpowers:verification-before-completion` vóór elke Done-claim, en `docs/superpowers/` bevat 11 bestanden uit de keten brainstorm, spec en plan, waarvan 5 een "REQUIRED SUB-SKILL"-regel voor de uitvoerende subagent dragen (`CLAUDE.md:50`, `CLAUDE.md:178`, `.claude/settings.json:121-123`; `find docs/superpowers -type f`, `grep -rl "REQUIRED SUB-SKILL" docs/superpowers`).

### 5.6 De ontwikkelcyclus in het kort

Eén aanroep van `/implement-next-task` werkt het backlog taak voor taak af tot niets meer uitvoerbaar is; de hoofdsessie stuurt elke stap zelf (`.claude/skills/implement-next-task/SKILL.md:8-10`). De poorten, de build-lock, de NAS-bench en de publicatie staan in hoofdstuk 7; hier alleen de volgorde en wie er aan zet is.

1. **Stap 0 en 0b.** Eerst testervragen via `/backlog_discord`, dan de GitHub-sweep met `gh` (`.claude/skills/implement-next-task/SKILL.md:45-101`).
2. **Stap 1, kiezen.** Eerste actie `-s "In Progress" -a @claude`, daarna de melding in `#alpha-testing` (`.claude/skills/implement-next-task/SKILL.md:103-135`).
3. **Stap 2 en 3, ontwerp en zelfreview.** Plan in de taak, dan de advisor of een `opus`-reviewagent (`.claude/skills/implement-next-task/SKILL.md:137-161`).
4. **Stap 4, notice.** Plan in `#alpha-testing` zonder te wachten; alleen SAT-regelgedrag wacht op het OK van Sergeant D, met een plan dat onze implementatie en de vastgelegde besluiten citeert (gewijzigd 2026-11-21; `.claude/skills/implement-next-task/SKILL.md:163-181`).
5. **Stap 5, implementeren.** Rood op de oude code, `sonnet` wijzigt, gates in de hoofdsessie of via `haiku` (`.claude/skills/implement-next-task/SKILL.md:183-204`).
6. **Stap 6, reviewteam.** Parallel op de uncommitted diff (`.claude/skills/implement-next-task/SKILL.md:206-221`).
7. **Stap 7, Done met bewijs.** Final summary per AC, bump, één commit; nog niet pushen (`.claude/skills/implement-next-task/SKILL.md:223-242`).
8. **Stap 8 en 9, build, bench, push, post, verslag.** De skill nummert het verslag als stap 8, maar laat het pas posten na build, bench en push uit stap 9: "Only after its passing report: push, post the zip and the step 8 report". Daarna terug naar stap 0 (`.claude/skills/implement-next-task/SKILL.md:244-282`, `.claude/skills/implement-next-task/SKILL.md:260-261`, `.claude/skills/implement-next-task/SKILL.md:284-291`).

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
  DEV->>SUB: Step 5 implement with sonnet, run gates with haiku
  SUB-->>DEV: Diff and verbatim gate output
  DEV->>SUB: Step 6 reviewer team, opus plus sonnet lenses
  SUB-->>DEV: Findings to refute the change
  Note over DEV: Reads raw evidence itself, then bump and one commit
  DEV->>CO: Build announced, assert-head.sh proves the hash
  DEV->>CO: Bench request with githash, artifact path, behaviour
  CO->>BT: Bench brief
  BT->>U: WiFi OTA flash, githash check, measurement jobs on the NAS
  U-->>BT: Results
  BT-->>CO: Verdict, bench ACs ticked
  CO-->>DEV: Bench OK, no freeze
  DEV->>GH: Push
  DEV->>CO: Status quotes git rev-parse --short HEAD, plus tag, tasks, evidence
  DEV->>DC: Flash zip via webhook script
  CO->>DC: Plain-language report, ledger updated
  opt Open decision
    CO->>R: DM with one question, options, advice
    R-->>CO: Answer, relayed to the session
  end
```

De volgorde na de commit volgt `CLAUDE.md:117-118`, `docs/guides/agent-build-and-bench.md:9`, `CLAUDE.md:28` en `.claude/rules/discord.md:19-22`.

### 5.7 Andere agents en het gedeelde AGENT-CORE-blok

Buiten de lokale Claude Code-sessies werken Codex, GitHub Copilot en Claude in GitHub Actions. Codex en Copilot lezen elk een eigen instructiebestand; Claude in Actions heeft geen eigen bestand en werkt op een checkout van de repo, zonder submodules (`.github/workflows/claude.yml:28-37`). Het AGENT-CORE-blok staat woord voor woord in de drie instructiebestanden en zegt zelf dat `CLAUDE.md` wint waar een ander bestand afwijkt (`CLAUDE.md:12-29`, `AGENTS.md:7-24`, `.github/copilot-instructions.md:3-20`). `CONTRIBUTORS.md` noemt de drie assistenten sinds 2026-11-20 ook publiek (`CONTRIBUTORS.md:13`).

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

  CORE["AGENT-CORE block<br/>12 rules, identical in three files<br/>CLAUDE.md wins"]:::gate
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
| Codex | `AGENTS.md` (944 regels): "These instructions adapt the repository's Claude guidance for Codex agents". Het bestand draagt het AGENT-CORE-blok, het SAT-blok en sinds 2026-11-20 de twee nieuwe ontwerpprincipes. Het SAT-blok noemt sinds 2026-11-21 de OpenTherm Application Functional Specification v1.1f als low-load-note en sinds 2026-11-28 Alex Wijns laatste 5.x-release als referentie | Lokale sessie naast Claude-sessies; geen workflow gevonden. Op 2026-11-17 werkte Codex in een eigen worktree `pr701` aan PR-reviewbevindingen voor cloud-recording (nieuw sinds 2026-11-15). Twee rollen zijn vastgelegd: de "Codex review chat", waarin Robert op 2026-10-28 de SAT-uitvoeringsoverdracht liet maken, en de "Codex graph updater", die alleen de uitvoeringsindex, de graph-audit, het handoff-document en de navigatieverwijzingen bezit. `CLAUDE.md` verplicht elke agent dat handoff-document te lezen vóór SAT-werk onder TASK-1412 | niet vermeld in de repo | `AGENTS.md:1-3`, `AGENTS.md:52-53`, `AGENTS.md:277-301`, `AGENTS.md:287`, `AGENTS.md:293`, `docs/plans/2026-11-20-repo-cleanup/branches-audit.md:109`, `docs/sat/sat-low-load-agent-handoff-2026-10-28.md:3`, `docs/sat/sat-low-load-agent-handoff-2026-10-28.md:35`, `CLAUDE.md:48` |
| GitHub Copilot (IDE) | `.github/copilot-instructions.md` (1.489 regels); zegt zelf dat delen onder het core-blok voor 1.x geschreven zijn en dat `CLAUDE.md` wint. Geen SAT-blok en geen nieuwe ontwerpprincipes | niet vermeld | niet vermeld | `.github/copilot-instructions.md:3-26` |
| Copilot coding agent | `.github/instructions/adr.coding-agent.instructions.md`, optioneel een persona uit `.github/agents/` | `workflow_dispatch` van `trigger-copilot-agent.yml` met `title`, `task`, `agent`, `labels`; de workflow maakt een issue met label `copilot` | niet vermeld | `.github/workflows/trigger-copilot-agent.yml:19-56`, `.github/workflows/trigger-copilot-agent.yml:96-114` |
| Copilot code review | `.github/instructions/adr.code-review.instructions.md` | PR-review op ADR-compliance | niet vermeld | `ls .github/instructions` |
| Claude in GitHub Actions, `claude.yml` | geen eigen prompt; voert uit wat het commentaar vraagt. `.claude/rules/` zit in de checkout, het privé-register niet | `issue_comment`, `pull_request_review_comment`, `issues` (opened, assigned), `pull_request_review`, alleen met `@claude` in de tekst | geen model-parameter; `anthropics/claude-code-action@v1` | `.github/workflows/claude.yml:3-19`, `.github/workflows/claude.yml:28-44` |
| Claude Code Review, `claude-code-review.yml` | plugin `code-review@claude-code-plugins` | `pull_request` (opened, synchronize, ready_for_review, reopened); alleen PR's uit dezelfde repo, forks worden overgeslagen | geen model-parameter | `.github/workflows/claude-code-review.yml:3-5`, `.github/workflows/claude-code-review.yml:15-20`, `.github/workflows/claude-code-review.yml:42-47` |

Er zijn nu 8 workflows; nieuw is `webui-chrome-leak.yml`, een handmatige controle op achtergebleven Chrome-processen (TASK-1744), geen agent (`.github/workflows/webui-chrome-leak.yml:1-12`). De CI-kant staat in hoofdstuk 7 en 8.

**Copilot-bestanden.** `.github/agents/` bevat 13 profielen; de keuzelijst van `trigger-copilot-agent.yml` biedt er 11 aan (niet `expert-react-frontend-engineer` en `gpt-5-beast-mode`). Alleen `gpt-5-beast-mode` declareert in de frontmatter een model; `task-planner` noemt een Sonnet-model alleen in een promptsjabloon (`.github/workflows/trigger-copilot-agent.yml:38-50`, `.github/agents/gpt-5-beast-mode.agent.md:3`, `.github/agents/task-planner.agent.md:266`). Daarnaast staan er twee instructiebestanden in `.github/instructions/` en één prompt, `.github/prompts/check-discord-issues.prompt.md`, die Discord-kanalen scant (`.github/prompts/check-discord-issues.prompt.md:1-12`). `.github/skills/` telt 18 skills, waarvan alleen `adr` projectspecifiek is. In de repo-opruiming van 2026-11-20 koos Robert optie A voor beslissing D4: de 17 generieke skills gaan van `dev` af, de `adr`-skill en de 13 profielen blijven. Op HEAD is alleen het docs-deel uitgevoerd; de 17 skills staan er nog (`docs/plans/2026-11-20-repo-cleanup-plan.md:185`, `docs/plans/2026-11-20-repo-cleanup-plan.md:192`, `docs/adr/README.md:1145`; `ls .github/skills`).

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

Bron per rij: de frontmatter van `.github/agents/<profiel>.agent.md`, `.github/workflows/trigger-copilot-agent.yml:38-50`, `ls .copilot-tracking/research`. De Copilot-instructies verwijzen gebruikers bovendien naar de projectwiki (`.github/copilot-instructions.md:627`).

**Wat er sinds 2026-11-15 in het blok bijkwam.** Het blok groeide van 10 naar 12 regels (in het bestand van 16 naar 18 regels, `CLAUDE.md:12-29`). Negen commits wijzigden het, en elk wijzigde de drie bestanden in dezelfde commit (`git log e22c59e..0243dfbfc -- CLAUDE.md`, per commit `git show --stat` over de drie bestanden).

| Regel in het blok | Stand op 2026-11-15 | Stand op 2026-11-29 | Datum | Bron |
|---|---|---|---|---|
| **DM default** (nieuw) | bestond niet | DM is het standaardkanaal voor vragen aan Robert; interactief alleen voor een batch waar hij in de coördinatorsessie om vraagt, met `date`-stempel en "interactive, HH:MM" | 2026-11-26 | `CLAUDE.md:19`, commit `03b4e44d4` |
| **Status reports** (nieuw) | bestond niet | Statusbericht citeert `git rev-parse --short HEAD` of de eerste regel van het buildlog | 2026-11-26 | `CLAUDE.md:28`, commit `f0b073eb0` |
| Roles: beta-uitzondering | beta in het slot 08:00 of 20:00 | hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00 | 2026-11-27 | `CLAUDE.md:18`, commit `834bfd7b8` |
| Roles: SAT | "Sergeant D decides SAT behaviour", met alleen een verwijzing naar het SAT-blok; daar stond de thermo-nova-code op de vastgepinde commit tweede en onze firmware vierde | Sergeant D beslist; onze SAT-implementatie met zijn en Roberts vastgelegde besluiten is leidend, Alex Wijns SAT alleen referentie | 2026-11-21 | `CLAUDE.md:18`, commit `7085821c9`; oude stand: `git show e22c59e:CLAUDE.md`, `git show e22c59e:.claude/rules/sat-ground-truth.md` |
| Firmware rules: web-UI | hoogstens 2 API-calls in vlucht | hoogstens wat het apparaat meldt (`rest_max_inflight`), 2 als het niets meldt (ADR-300) | 2026-11-26 | `CLAUDE.md:23`, commit `d5f4c5ac0` |
| Discord: taal | altijd Engels | in `#nederlandse-ondersteuning` altijd Nederlands | 2026-11-21 | `CLAUDE.md:27`, commit `cce1b37d0` |
| Discord: OTGW32 | het board nooit publiek noemen | OTGW32 mag bij naam en is een van de twee ondersteunde configuraties voor 2.0; nooit een verkoopdatum, prijs of winkel die Robert niet gaf | 2026-11-22 en 2026-11-27 | `CLAUDE.md:27`, commits `72e8afa74`, `4fd73e2c2` |
| Discord: register | `docs/sat/sergeant-d-corrections.md` | `docs/sat/decisions/sergeant-d-corrections.md` (privé-submodule) | 2026-11-21 | `CLAUDE.md:27`, commit `0c59f2db0` |

```mermaid
timeline
  title AGENT-CORE block changes since 2026-11-15
  2026-11-21 : SAT ranking reversed, our implementation leads : Register moves to private submodule : Dutch in the Dutch support channel
  2026-11-22 : OTGW32 may be named in public
  2026-11-26 : New rule DM default : New rule Status reports : Web UI limit follows rest_max_inflight
  2026-11-27 : Beta window one per 3 hours from 07h to 22h : OTGW32 is a supported 2.0 configuration
```

**De drifttest.** `tests/test_agent_core_block.py` bevat zes tests: elk bestand draagt het blok, de blokken zijn identiek (na CRLF-normalisatie), het blok noemt de gedeelde regels, `AGENTS.md` verkiest de backlog-MCP-server niet, de Copilot-instructies beschrijven de 2.x-lijn, en `CLAUDE.md` wijst naar een bestaande Discord-gids (`tests/test_agent_core_block.py:22-24`, `tests/test_agent_core_block.py:36-69`). De lijst met verplichte zinnen eist sinds deze periode ook het registerpad `docs/sat/decisions/sergeant-d-corrections.md` en de `rest_max_inflight`-zin (`tests/test_agent_core_block.py:47-51`). De test bestaat omdat de bestanden elkaar vóór TASK-1625 tegenspraken (`tests/test_agent_core_block.py:1-9`). Twee zustertests bewaken andere gedeelde blokken. De SAT-test is op 2026-11-21 herschreven: zij eist nu "our implementation is leading" en slaat de controle op het registerbestand en op de referentiekopie over als de submodule niet is uitgecheckt (`tests/test_sat_ground_truth_block.py:39-45`, `tests/test_sat_ground_truth_block.py:72-84`). De derde bewaakt de lijst met binding ADR's tussen `CLAUDE.md` en `AGENTS.md` (`tests/test_adr_governance.py:166-172`). Geen workflow en geen git-hook draait de AGENT-CORE- of de SAT-drifttest; `/update-docs-2x` laat bij een wijziging van `CLAUDE.md` of `AGENTS.md` alleen `tests/test_adr_governance.py` draaien (`.claude/skills/update-docs-2x/SKILL.md:284`, `.githooks/pre-commit:43-46`, `.githooks/pre-commit:67-70`).

De nieuwe ontwerpprincipes staan buiten het blok, in de sectie "Design Principles". Codex krijgt ze via `AGENTS.md`, Copilot niet: commit `8bc656fc1` wijzigde twee van de drie bestanden (`CLAUDE.md:65-66`, `AGENTS.md:52-53`).

### 5.8 Spanningen

Leidend is steeds `CLAUDE.md` met zijn `.claude/rules/`-bestanden, tenzij de rij iets anders zegt (`CLAUDE.md:15`).

| # | Spanning | Ene kant | Andere kant | Leidend |
|---|---|---|---|---|
| S5.1 | Wie post het verslag in `#alpha-testing` | De skill laat de sessie zelf posten (`.claude/skills/implement-next-task/SKILL.md:244-249`) | De pushende sessie meldt aan de coördinator, die het verslag post (`.claude/rules/discord.md:21`) | `.claude/rules/discord.md:21`; de skill zegt zelf dat `CLAUDE.md` wint (`.claude/skills/implement-next-task/SKILL.md:19-20`) |
| S5.2 | Developer controleert zelf de hardware | Stap 1 laat de sessie nagaan welke boards aangesloten zijn (`.claude/skills/implement-next-task/SKILL.md:127-129`) | De bench-tester beheert elke unit (`CLAUDE.md:22`) | `CLAUDE.md:22` |
| S5.3 | `otgw-device-verify` bouwt en flasht buiten de regels om | USB-flash en eigen build via `scripts/device-verify.sh`, met een vast bench-adres en een vaste seriële poort (`.claude/agents/otgw-device-verify.md:11-21`); het script roept PlatformIO direct aan voor env `esp32` en flasht met `esptool` (`scripts/device-verify.sh:57-77`) | OTA eerst; alleen via de wrapper bouwen, nooit een directe `pio run`; op `dev` alleen `esp32-combo` (`CLAUDE.md:116-117`, `CLAUDE.md:119`) | `CLAUDE.md`; alleen de beschrijving van de agent is bijgewerkt (`.claude/agents/otgw-device-verify.md:3`) |
| S5.4 | `/flash` bouwt en flasht via USB | `.claude/skills/flash/SKILL.md:1-5` | `CLAUDE.md:22`; zie hoofdstuk 7 (in de vorige versie S7.11) | `CLAUDE.md:22` |
| S5.5 | Vertaalskill flasht zelf | De uitvoerende agent doet de OTA en de soak (`.claude/skills/translate_webui_otgw-firmware/SKILL.md:65-69`) | `CLAUDE.md:22` | `CLAUDE.md:22` |
| S5.6 | Cloudsessie-hook bouwt direct met `build.py` | `.claude/hooks/session-start-build-toolchain.sh:2-4` | `CLAUDE.md:116`; zie hoofdstuk 8 (in de vorige versie S8.8) | `CLAUDE.md:116` |
| S5.7 | Bench-tester en rolnamen zonder definitie | De regels geven `otgw-bench-tester` de enige flashbevoegdheid, en taken dragen rolnamen als assignee (`CLAUDE.md:22`, `task-1890:6`) | Geen agentbestand en geen regelbestand legt die rollen vast; de skill schrijft `-a @claude` voor (`ls .claude/agents`, `.claude/skills/implement-next-task/SKILL.md:131`) | `CLAUDE.md:22` voor de bevoegdheid; de naamgeving is niet geregeld |
| S5.8 | Wie start en publiceert de beta | De coördinator "itself" (`CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:79-82`) | Tot en met 2026-11-20 deed sessie 92 het: beta.323 samengesteld door 92, beta.401 op Roberts verzoek in de CLI van 92 (`backlog/tasks/task-1982 - Public-beta-v2.0.0-beta.323-2026-11-15-20-00-slot.md:20`, `task-2945:21`). Sinds 2026-11-26 publiceert de coördinator zelf (`task-3090:45`) | `CLAUDE.md:18`; in de praktijk sinds 2026-11-26 gevolgd, een delegatie aan 92 is niet vastgelegd |
| S5.9 | Freeze rond een beta | "No dev freeze" en "No push freeze" (`.claude/skills/beta-release-2x/SKILL.md:103-106`, `.claude/skills/beta-release-2x/SKILL.md:113-115`) | Taaknotities melden een dev-freeze bij beta.401 (`task-2945:21`), een dev-freeze om 06:42 in een plan van 2026-11-20 (`backlog/tasks/task-2019 - Heap-low-point-of-~1-KB-hd_min_free_heap-1068-around-the-SAT-takeover-after-the-outside-temperature-returns.md:36`, `task-2019:42`), en een push-freeze "until beta.503 is tagged" (`task-3167:43`) | De skill (gedateerde tekst van Robert, 2026-11-15); een freeze die de coördinator toch afkondigt, moet een sessie volgens `CLAUDE.md:25` respecteren |
| S5.10 | `AGENTS.md` buiten het core-blok | Schrijft `python build.py` voor en laat na Done direct committen en pushen (`AGENTS.md:121`, `AGENTS.md:38`) | Core-blok: alleen de wrapper, push na gates, freezes en bench-OK (`AGENTS.md:21`, `AGENTS.md:17`, `AGENTS.md:20`) | Het core-blok |
| S5.11 | Copilot-restanten uit 1.x | De prompt maakt een `fix-issue-*`-branch, bumpt de patchversie met `autoinc-semver.py` en bouwt met `python build.py --firmware` (`.github/prompts/check-discord-issues.prompt.md:69-89`); de instructies noemen `addOTWGcmdtoqueue` en geven een flash-instructie (`.github/copilot-instructions.md:553`, `.github/copilot-instructions.md:586`) | `addCommandToQueue()`, wrapper, direct op `dev`, alleen de bench-tester flasht (`CLAUDE.md:22-23`, `CLAUDE.md:26`, `CLAUDE.md:174`) | `CLAUDE.md` |
| S5.12 | Drifttests draaien niet in CI | `tests/test_agent_core_block.py:10` ("Run: python ..."), geen workflow of hook | De test moet drift tussen drie bestanden voorkomen (`CLAUDE.md:12`); zie hoofdstuk 10 (in de vorige versie S10.4) | Alleen lokaal afgedwongen |
| S5.13 | Copilot-toewijzing | De commentaarkop zegt dat het issue aan de coding agent wordt toegewezen (`.github/workflows/trigger-copilot-agent.yml:9-11`) | Het script zet alleen het label, zonder assignee (`.github/workflows/trigger-copilot-agent.yml:96-114`) | De code |
| S5.14 | Verwijzing zonder doel voor Copilot en CI | Het core-blok verwijst naar "the SAT ground truth block" en naar het register onder `docs/sat/decisions/` (`.github/copilot-instructions.md:9`, `.github/copilot-instructions.md:18`) | Het SAT-blok staat alleen in `.claude/rules/sat-ground-truth.md` en `AGENTS.md`; het register is een privé-submodule die een CI-checkout niet ophaalt (`.claude/rules/sat-ground-truth.md:5-12`, `AGENTS.md:277`, `.gitmodules:10-13`, `.github/workflows/claude.yml:28-31`) | `CLAUDE.md` met `.claude/rules/sat-ground-truth.md`; wie het register niet kan lezen, kan de regel "check tegen het register" niet uitvoeren |
| S5.15 | DM-standaard tegenover "nooit interactief" (nieuw) | Het blok laat een interactieve batch toe als Robert erom vraagt (`CLAUDE.md:19`) | "never as an interactive CLI question" en "Never use AskUserQuestion" in dezelfde `CLAUDE.md` (`CLAUDE.md:18`, `CLAUDE.md:62`); `firmware-design-handoff` stelt standaard eerst vragen (`.claude/skills/firmware-design-handoff/SKILL.md:25-27`); de directive-changelog noemt de route nog "interactively" (`docs/process/directive-changelog.md:26`) | `CLAUDE.md:19`: de uitzondering geldt alleen op Roberts verzoek en per batch |
| S5.16 | `/implement-next-task` noemt de oude API-grens (nieuw) | Stap 3 toetst op "the 2-concurrent-API rule" (`.claude/skills/implement-next-task/SKILL.md:155-156`) | Het blok: hoogstens wat het apparaat meldt, 2 als het niets meldt (`CLAUDE.md:23`, `docs/process/directive-changelog.md:46`) | `CLAUDE.md:23` |
| S5.17 | SAT-bron in `analyze-capture` en `/backlog_discord` (nieuw) | "needs a thermo-nova citation" en "comparison with thermo-nova and the firmware" (`.claude/skills/analyze-capture/SKILL.md:59-62`, `.claude/commands/backlog_discord.md:20`) | Onze implementatie en de vastgelegde besluiten zijn leidend, Alex Wijns SAT is referentie (`.claude/rules/sat-ground-truth.md:6-15`) | `.claude/rules/sat-ground-truth.md` |
| S5.18 | OTGW32 en hoofdstuktelling in `/update-docs-2x` (nieuw) | De subagent mag geen OTGW32-vermelding toevoegen, en de release-mode-controle eist nul treffers; de tabel kent 10 hoofdstukken (`.claude/skills/update-docs-2x/SKILL.md:148-149`, `.claude/skills/update-docs-2x/SKILL.md:220`, `.claude/skills/update-docs-2x/SKILL.md:283`, `.claude/skills/update-docs-2x/SKILL.md:124-137`) | Dezelfde skill en het blok laten de naam toe; de handleiding heeft hoofdstuk 11 en 12 over de OTGW32 (`.claude/skills/update-docs-2x/SKILL.md:41-44`, `CLAUDE.md:27`, `docs/manuals/en/ch11-otgw32-hardware.md:1`, `docs/manuals/en/ch12-classic-vs-otgw32.md:1`) | `CLAUDE.md:27` |
| S5.19 | Toegeschreven tijden in de beta-skill (nieuw) | De skill schrijft Robert tijden toe zonder bericht-ID (`.claude/skills/beta-release-2x/SKILL.md:49-51`, `.claude/skills/beta-release-2x/SKILL.md:59`, `.claude/skills/beta-release-2x/SKILL.md:66`, `.claude/skills/beta-release-2x/SKILL.md:76`) | Elke toegeschreven tijd wordt letterlijk geciteerd met ID, ook in een skill (`.claude/rules/discord.md:35-37`) | `.claude/rules/discord.md:35-37` |
| S5.20 | Stille lancering buiten het blok (nieuw) | Het blok zegt alleen dat de OTGW32 publiek genoemd mag worden (`CLAUDE.md:27`) | "No Discord announcement of the hardware launch until Robert says so" staat in `.claude/rules/discord.md:5` en in de skills, niet in het blok dat Codex en Copilot lezen | `.claude/rules/discord.md:5`; Codex en Copilot zien die beperking niet |
| S5.21 | Opruimbesluit niet uitgevoerd (nieuw) | Robert koos op 2026-11-20 optie A voor D4: de 17 generieke Copilot-skills gaan van `dev` af (`docs/plans/2026-11-20-repo-cleanup-plan.md:185`, `docs/plans/2026-11-20-repo-cleanup-plan.md:192`) | `.github/skills/` telt op HEAD nog 18 mappen (`ls .github/skills`) | Het besluit van Robert; de uitvoering staat open in TASK-2955 |
| S5.22 | Blokwijzigingen zonder taak (nieuw) | Van de negen commits die het AGENT-CORE-blok wijzigden, noemen er drie een taak (TASK-3013, TASK-3094, TASK-3097); vier dragen `[no-task]` en twee geen van beide (commits `7085821c9`, `f0b073eb0`, `03b4e44d4`; `[no-task]` in `0c59f2db0`, `cce1b37d0`, `72e8afa74`, `d5f4c5ac0`; geen van beide in `834bfd7b8`, `4fd73e2c2`). De commit-msg-hook eist een taak-ID alleen bij gestagede paden onder `src/OTGW-firmware/`, `src/libraries/`, `docs/` en `backlog/`, en laat dan `[no-task]` als uitzondering toe (`.githooks/commit-msg:39-52`, `.githooks/commit-msg:121`); `CLAUDE.md`, `AGENTS.md` en `.github/` vallen erbuiten | "Every change starts from a Backlog.md task" (`CLAUDE.md:20`) | `CLAUDE.md:20`; voor wijzigingen aan de instructiebestanden zelf dwingt geen hook een taak af |

De spanning over de DM-route in de directive-changelog (in de vorige versie S5.15) is opgegaan in S5.15 hierboven; de delegatie aan de coördinator (in de vorige versie S5.9) staat in hoofdstuk 4.

> **Voor de plaat:** de coördinerende sessie is de ronde brander met de blauwe waakvlam in het midden (kobalt `#1d4ed8` naar cyaan, halo `#dbeafe`); daaromheen een ring van vijf petrol zeshoeken (`#0e7490` op `#d9eff4`): Sonnet, Haiku en Opus met hun monogram, plus Advisor en Review lenses. De ring hoort bij de ontwikkelsessie die de cyclus draait; zet hem bij voorkeur rond een kaart "Developer sessions" met de rolnamen otgw-dev, otgw-webui, otgw-docs en otgw-architect. Linksonder in de agentzone staan de kaart "Comms session (BlueFlame)" met kobaltrand en een gestippelde kobaltlijn naar de brander, en drie kleine satellieten "Other agents" (Codex · Copilot · CI Claude). Rechtsonder staat de bench-tester als werkbank met daarnaast een kleine grijze kast "NAS: measurement jobs"; hij is als enige agent verbonden met het bench-station. Lijnen tussen agents zijn petrol en doorgetrokken; oranje lijnen beginnen alleen bij mensen.

---

## 6. BlueFlame Bot: de waakvlam van de werkplaats

BlueFlame Bot is geen apart programma met eigen logica. Het is de **Discord-identiteit waaronder Claude Code-sessies lezen en schrijven** (`docs/guides/discord-mcp-server.md:17-18`), en sinds half november (vroegste vermelding 2026-11-18) ook de **naam van de comms-sessie** die de releasemeldingen, de SAT-vragen en het SAT-wijzigingsbericht aan Sergeant D bezit (`.claude/skills/beta-release-2x/SKILL.md:360-361`; `scripts/beta_publish.py:18`). Het gedrag staat in tekstbestanden die een sessie laadt: twee commands (`/backlog_discord`, `/check_otgw_issues`), stap 0 en 0b van `/implement-next-task`, de releaseskills, de regelbestanden en één shellscript dat zips post. De techniek eronder is een lokaal Java-proces dat het bottoken vasthoudt, een webhook voor bestanden, `gh` voor GitHub en `curl` voor de Tweakers-feed.

Het ontwerp is daarmee **instructiegedreven**: wie wil weten wat de bot doet, leest de commands en regels; er is geen botcode om te inspecteren. Sinds 2026-11-15 veranderde vooral wát hij zegt en aan wie: Nederlands in `#nederlandse-ondersteuning`, OTGW32 mag bij naam, tijden en getallen van Robert of Sergeant D alleen letterlijk, statusberichten met de echte `git rev-parse`-uitvoer, een bericht aan iedere aanvrager en aan Sergeant D na elke release, en een SAT-register dat nu privé is. De bewakingslussen zelf zijn niet gewijzigd. De harde waarborgen zitten in scripts die weigeren (§6.10); de rest is conventie, en daar zitten de meeste spanningen (§6.11).

![Plate B: BlueFlame Bot, watch loops and replies per channel](images/agentic-setup-plate-b.png)

*Plaat B, referentiewireframe in het lichte thema ([SVG](images/agentic-setup-plate-b.svg)): de drie bewakingslussen bovenaan, Discord links, GitHub en Tweakers rechts, de spelregels als schilden rond de vlam, onderaan wat de bot oplevert en het fundament (Java-server, watermerken, `gh`, RSS, webhook, bot-REST). Zie [de beeldbrief](agentic-setup-image-brief.md), hoofdstuk 4.*

### 6.1 Eén naam, twee betekenissen, vier gezichten

"BlueFlame" staat op 2026-11-29 voor twee dingen: het botaccount op Discord en de comms-sessie die erdoor spreekt. De gids kent alleen het eerste ("The bot posts as **BlueFlame Bot**", `docs/guides/discord-mcp-server.md:18`); de skills, een script, ADR's en taaknotities gebruiken ook het tweede (nieuw sinds 2026-11-15).

| Gezicht | Waar | Hoe | Bron |
|---|---|---|---|
| **BlueFlame Bot** (botaccount) | Discord-guild `812969634638725140`: kanalen en DM | `mcp__discord-mcp__*` via het lokale `saseq/discord-mcp`-proces | `docs/guides/discord-mcp-server.md:17-18`, `:38` |
| **BlueFlame Build Bot** (webhook) | alleen `#alpha-testing` | `scripts/discord-post-build.sh`, multipart-upload van de flash-zip | `backlog/archive/tasks/task-1313 - Post-the-combo-flash-zip-to-alpha-testing-via-webhook-after-each-build.md:32`; `docs/guides/discord-mcp-server.md:19` |
| **Maintainer-account op GitHub** | issues, PR's en releases van `rvdbreemen/OTGW-firmware` | `gh` "is logged in as the maintainer"; een eigen GitHub-identiteit voor de bot is niet gevonden in de repo | `.claude/skills/implement-next-task/SKILL.md:57` |
| **Anonieme lezer** | Tweakers-forumtopic 1653967 | `curl` op de RSS-feed, alleen lezen | `.claude/commands/check_otgw_issues.md:84-92` |

Op GitHub is de bot dus niet als bot herkenbaar: een commentaar dat om captures vraagt of een PR-review plaatst, staat op naam van de maintainer (`.claude/skills/implement-next-task/SKILL.md:90-99`).

**Drie stemmen achter de persona.**

| Stem | Wat zij op Discord doet | Vastgelegd in | Bron |
|---|---|---|---|
| **Coördinerende sessie** | Beheert de DM-route naar Robert, post het verslag per taak in `#alpha-testing`, houdt het alpha-ledger bij, start en publiceert de publieke beta | CLAUDE.md en de regels | `CLAUDE.md:18-19`, `:62`; `.claude/rules/discord.md:21-22`; `.claude/skills/beta-release-2x/SKILL.md:79-82` |
| **Ontwikkelsessie in de cyclus** | Post haar eigen taak- en planmelding en haar zip | de skill | `.claude/skills/implement-next-task/SKILL.md:132-133`, `:165-166`, `:273` |
| **Comms-sessie "BlueFlame"** (naam nieuw sinds 2026-11-15; vroegste vermelding 2026-11-18, ADR-256) | Houdt de hele dag het concept van de releasenotities en de Discord-post actueel; is eigenaar van "Tell the people who asked for it" en "Tell Sergeant D what changed in SAT"; stelt de SAT-vragen en schrijft registerentries; analyseert tester-data; beantwoordt gebruikers in de supportkanalen | alleen de skills, een script, ADR's en taaknotities | `.claude/skills/beta-release-2x/SKILL.md:89-90`, `:360-361`; `.claude/skills/release-2x/SKILL.md:217-218`; `scripts/beta_publish.py:18`; `backlog/tasks/task-3039 - SAT-the-PWM-ON-time-counts-once-per-flame-on-phase-and-freezes-in-continuous-instead-of-resetting-entry-475-Sergeant-D.md:100`; `backlog/tasks/task-2993 - SAT-PWM-duty-always-with-the-live-flow-no-held-BT-entry-437-Sergeant-D.md:53`; `docs/adr/ADR-256-the-monitor-graph-history-stores-the-sat-target-in-its-own-column-a-slot-grows-from-14-to-16-bytes-amends-adr-193-and-adr-245.md:82-83` |

De comms-rol is daarmee van een terloopse vermelding uitgegroeid tot eigenaar van vaste stappen, maar CLAUDE.md en de regelbestanden definiëren haar niet, en in `.claude/agents/` staat alleen `otgw-device-verify.md` (S6.1). Wie een DM "van BlueFlame" stuurde, is uit de bronnen niet altijd af te leiden: een ADR schrijft dat BlueFlame Robert een lijst per DM stuurde (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:62`), terwijl de coördinator het DM-kanaal bezit (`CLAUDE.md:62`).

**Drie technische paden.** Naast de MCP-tools en de webhook bestaat een derde pad: de **Discord REST API met het bottoken** uit de gebruikersomgeving. Dat pad is sinds 2026-11-26 de voorgeschreven bron voor elke tijd die aan Robert of Sergeant D wordt toegeschreven (`.claude/rules/discord.md:37`). De sessie `otgw-architect` leest er DM-antwoorden mee terug voordat een ADR ze citeert (`docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:118-120`; `docs/adr/ADR-304-one-beta-carries-the-adr-298-guards-the-new-partition-table-and-remote-telemetry-together-partly-supersedes-adr-298-release-order.md:65`, een ADR met status Rejected, `:4`), en `/beta-release-2x` noemt het als terugval voor posten als de MCP niet draait (`.claude/skills/beta-release-2x/SKILL.md:330-332`). Posten langs dit pad is niet aangetoond: bij TASK-1313 blokkeerde de auto-mode-classifier een POST met bottoken als "Credential Exploration" (`task-1313:32`), en daarom gaat de zip via een webhook.

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  CO["Coordinator session<br/>DM channel, reports, ledger, beta publish"]:::bot
  CM["Comms session, named BlueFlame<br/>drafts, notices, SAT questions, support replies"]:::bot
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
  end
  DG["Discord<br/>guild and DM"]:::ext
  GH["GitHub<br/>rvdbreemen/OTGW-firmware"]:::ext
  TW["Tweakers<br/>RSS topic 1653967"]:::ext
  PR["Private repo OTGW-sat-decisions<br/>submodule docs/sat/decisions"]:::ext
  HOST["Always-on Discord host<br/>rejected 2026-11-05"]:::risk
  TASK --> SUP -->|"starts or adopts"| MCP
  HOOK -->|"port closed, start task"| TASK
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
| Tools | `read_messages(channelId, count)`, `send_message(channelId, message)`, `get_server_info`, `read_private_messages`, `send_private_message`; geen login-tool en geen bestandsparameter | `docs/guides/discord-mcp-server.md:26-31`; `.claude/skills/analyze-capture/SKILL.md:100` |
| Eén tokenhouder | Nooit een tweede proces op hetzelfde token: de gateway-verbindingen bijten elkaar. Op een tweede machine eerst de server op de eerste stoppen | `docs/guides/discord-mcp-server.md:21-22`; `docs/guides/second-machine-setup.md:39` |
| Herstel | Bij "Expected token to be set" of HTTP 401 het Java-proces killen; de supervisor start een nieuwe (ongeveer 15 s back-off plus 18 s opstarten). Een verbonden sessie werkt door; een sessie die startte terwijl de server plat lag, voert één keer `/mcp` uit. `run-discord-mcp.ps1` nooit met de hand naast de supervisor starten | `docs/guides/discord-mcp-server.md:68-78`; `.claude/rules/discord.md:14` |
| Gemeten herstel (2026-11-10) | Gekilde java na 53 s terug, gekilde supervisor na 54 s via de minuuttrigger | `backlog/tasks/task-1793 - Discord-MCP-server-robust-autostart-supervisor-scheduled-task-SessionStart-hook.md:44` |
| Gemeten opstart na een echte reboot (2026-11-18, gewijzigd) | Twee reboots: supervisor 44 s na de boot, poort 8085 ongeveer 2 min 21 s na de boot, zonder hulp. Het netwerk was er telkens al, dus het wachtpad zelf is alleen geïsoleerd getest. TASK-1793 staat op Done en AC2 is afgevinkt | `task-1793:38`, `:44`, `:6`, `:28` |

**Bewust geen always-on host.** De bot leeft alleen zolang de werkplek van de maintainer aanstaat en er een sessie draait die de commands uitvoert. Robert besloot op 2026-11-05 om geen always-on Discord-host (en geen tweede bench of build-runner) in te richten, omdat geen van beide de bottleneck was (`backlog/tasks/task-1636 - Decide-on-scaling-the-build-bench-and-Discord-host.md:41`). Een cron of geplande trigger voor de twee commands is niet gevonden in de repo. De bot moet in het Discord Developer Portal bovendien de privileged intents Message Content, Server Members en Presence hebben; de gids zegt dat die instelling sinds het opheffen van het oude brugdocument niet opnieuw is gecontroleerd (`docs/guides/discord-mcp-server.md:80-84`).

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
    All day : BlueFlame keeps the release notes draft and the post draft current
    Every hour : check whether Sergeant D is back, a rule without a scheduler
  section Publish window, 7 am to 10 pm
    At most one public beta per 3 hours : note or zip in alpha-testing
                                        : announcement in beta-testing
                                        : one notice per requester
                                        : SAT change post to Sergeant D in dev-sat-mqtt
  section By hand
    When Robert asks : /check_otgw_issues over Discord, GitHub and Tweakers
  section Silent periods
    No cycle running or workstation off : nothing is read or answered
```

In de stille periodes blijft alles liggen: een vraag in `#alpha-testing` wacht tot de volgende `/backlog_discord`-run, een GitHub-issue tot de volgende sweep, en `#beta-testing`, de supportkanalen en Tweakers tot iemand `/check_otgw_issues` start. De watermerken van dat command staan op HEAD nog op `2026-11-14T21:15:27Z`, 15 dagen vóór de peildatum; een run na die datum is in de repo niet zichtbaar (`.claude/discord_last_checked.txt:1`; commit `2cadd9925`). Bronnen voor de tijdlijn: `docs/guides/discord-mcp-server.md:13-14`; `.claude/skills/implement-next-task/SKILL.md:45-55`; `.claude/skills/beta-release-2x/SKILL.md:49-52`, `:89-90`, `:299-361`; `.claude/rules/sat-ground-truth.md:25`.

### 6.3 Kanalenkaart

| Kanaal | ID | Wat de bot leest | Wat de bot schrijft | Taal | Wie triggert | Bron |
|---|---|---|---|---|---|---|
| `#alpha-testing` | `1514720723980259460` | elke run de nieuwste 40 (Phase 0) | taakaankondiging, planmelding, verslag per taak, alpha-zip (webhook), notitie "beta.N is now the public beta", antwoorden aan testers | Engels | `/backlog_discord`, `/implement-next-task` stap 1, 4, 8, 9, `/beta-release-2x` | `.claude/commands/backlog_discord.md:18`, `:31`; `.claude/skills/implement-next-task/SKILL.md:132-133`, `:165-166`, `:244-249`; `.claude/skills/beta-release-2x/SKILL.md:299-325` |
| `#dev-sat-mqtt` | `1105556725714649128` | nieuwste 25 (Phase 0) plus nieuw sinds het watermerk | antwoorden op backlog-commando's, SAT-vragen aan Sergeant D (in de praktijk het hoofdkanaal), **het SAT-wijzigingsbericht na elke beta en stable release** (nieuw sinds 2026-11-27) | Engels | `/backlog_discord`, releaseskills, BlueFlame | `.claude/commands/backlog_discord.md:15`, `:31`; `docs/guides/discord-mcp-server.md:43`; `.claude/skills/beta-release-2x/SKILL.md:361`; `.claude/skills/release-2x/SKILL.md:218` |
| DM met Robert | n.v.t. | antwoorden van Robert | één open beslissing per bericht, met opties, gevolgen en advies; in de praktijk genummerd en in het Nederlands | geen regel gevonden | elke sessie, via de coördinator | `CLAUDE.md:18-19`, `:62`; `docs/adr/ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md:78-80` |
| `#beta-testing` | `914498730001072149` | 25 per run van `/check_otgw_issues`; de vorige releasepost wordt teruggelezen | beta-aankondiging met alle wijzigingen sinds de vorige post, korte noot bij een stabiele release; in de praktijk ook antwoorden, capture-ontvangst en ontwerpvoorstellen | Engels | `/check_otgw_issues`, releaseskills | `.claude/commands/check_otgw_issues.md:10`, `:48`; `.claude/skills/beta-release-2x/SKILL.md:326-359`; `.claude/skills/release-2x/SKILL.md:206-207`; `backlog/tasks/task-1544 - beta.1-follow-up-24-h-soak-and-macOS-capture-run-waived-for-v2.0.0-beta.1.md:63` |
| `#english-support` | `931267109726593116` | idem | Engelse aankondiging van een stabiele release; in de praktijk ook antwoorden en capture-verzoeken | Engels | idem | `.claude/commands/check_otgw_issues.md:50`; `.claude/skills/release-2x/SKILL.md:205-206`; `task-1544:45` |
| `#nederlandse-ondersteuning` | `815561033036333076` | idem | Nederlandse aankondiging van een stabiele release ("idiomatic Dutch"); in de praktijk ook antwoorden | **altijd Nederlands** (Robert, 2026-11-21) | idem | `CLAUDE.md:27`; `.claude/commands/check_otgw_issues.md:51`; `.claude/skills/release-2x/SKILL.md:40`, `:205`; `backlog/tasks/task-1786 - Classic-S3-Mini-PIC-no-longer-detected-after-flashing-with-migrate.md:50` |
| `#devs-esp-firmware` | `924989767966425158` | idem | niets gevonden in de repo | n.v.t. | `/check_otgw_issues` | `.claude/commands/check_otgw_issues.md:49` |
| Plek van de vraag (nieuw sinds 2026-11-27) | elk kanaal, elke thread of het GitHub-issue | de bron van elke verschenen TASK | één kort bericht per persoon per release: wat veranderde, wat wel en niet geverifieerd is, de releaselink | Engels volgens de stap (S6.9) | BlueFlame, Phase 6 van beide releaseskills | `.claude/skills/beta-release-2x/SKILL.md:360`; `.claude/skills/release-2x/SKILL.md:217` |
| GitHub issues | `rvdbreemen/OTGW-firmware` | open issues (50); commentaar (max. 5) alleen bij bugs | vraag om captures, antwoord op een gewone vraag, `Fixes #N` of `Refs #N` in commits | Engels | stap 0b, `/check_otgw_issues` | `.claude/skills/implement-next-task/SKILL.md:57-101`; `.claude/commands/check_otgw_issues.md:60-77` |
| GitHub PR's | idem | open PR's (30) | review als PR-commentaar; mergen alleen na Roberts "ja" per PR | Engels | stap 0b | `.claude/skills/implement-next-task/SKILL.md:94-99` |
| GitHub releases | idem | n.v.t. | beta-prerelease (`--latest=false`), stabiele release | Engels | releaseskills, `scripts/beta_publish.py` | `.claude/skills/beta-release-2x/SKILL.md:26-28`; `scripts/beta_publish.py:14-22` |
| Tweakers-topic | topic `1653967` | RSS: `<description>`, bij kandidaten `<content:encoded>` | niets; een postmechanisme is niet gevonden in de repo | n.v.t. | `/check_otgw_issues` | `.claude/commands/check_otgw_issues.md:81-103` |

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
  BT -.->|"read"| BF
  ES -.->|"read"| BF
  NL -.->|"read"| BF
  DEV -.->|"read"| BF
  TW -.->|"read"| BF
  BF ==>|"SAT change post after every release"| DS
  BF ==>|"beta announcement, all changes"| BT
  BF ==>|"stable release EN"| ES
  BF ==>|"stable release NL"| NL
  BF -.->|"requester notices and replies, in practice"| BT & ES & NL
```

Voor de vier kanalen onderaan lopen **procedure en praktijk nog steeds uiteen**. Volgens de commands zijn het luisterposten met een aankondigingsfunctie: `/check_otgw_issues` leest ze en post nergens (`.claude/commands/check_otgw_issues.md:155-212`, `:271-277`), en de gids noemt ze alleen "Read by `/check_otgw_issues`" (`docs/guides/discord-mcp-server.md:44-47`). In de praktijk antwoorden coördinator en comms-sessie er gebruikers (`backlog/tasks/task-1896 - SAT-a-PIC-measured-outside-temperature-DS18B20-on-the-gateway-boiler-without-MsgID-27-never-counts-as-valid-SAT-stays-handed-back-outside_temp_missing.md:57`), komen captures van testers in `#beta-testing` binnen (`task-1544:63`), en vraagt Robert de bot daar een ontwerp uit te zoeken (`backlog/tasks/task-1979 - HA-climate-entity-follows-SAT-when-SAT-is-enabled-target-temperature-and-presets-like-the-web-UI.md:25`, `:51`). De releasenotities sturen gebruikers zelf naar `#beta-testing` of `#alpha-testing` met hun capture, en vragen sinds beta.432 (2026-11-25) om bij elke melding de firmwareversie en de starttijd van de gateway te noemen (`docs/releases/RELEASE_NOTES_2.0.0-beta.503.md:1231-1235`). Nieuw is dat de regels nu wel een taal voor `#nederlandse-ondersteuning` voorschrijven en een aanvragersmelding "in the place where they asked", terwijl nog geen command een antwoordstap voor deze kanalen heeft (S6.7).

### 6.4 Drie lussen, vier paden per bron

Er zijn drie bewakingslussen (`/backlog_discord`, de GitHub-sweep en `/check_otgw_issues`), maar vier paden: `/backlog_discord` bestaat uit twee fasen met een verschillende vroege stop. Geen van de drie bestanden kreeg sinds 2026-11-15 nieuwe logica; alleen het registerpad in `/backlog_discord` en de OTGW32-zin in stap 0b veranderden.

| Pad | Bron | Wanneer | Vroege stop | Watermerk | Reageert het? | Bron |
|---|---|---|---|---|---|---|
| `/backlog_discord` Phase 0 | Discord | vóór elke nieuwe taak (stap 0), of los | geen: draait altijd | geen | ja, met mention | `.claude/commands/backlog_discord.md:27-36`; `.claude/skills/implement-next-task/SKILL.md:45-50` |
| `/backlog_discord` Phase 1-4 | Discord | idem | watermerk jonger dan 5 minuten | `.claude/discord_backlog_last_checked.txt` (zonder bestand: 1 uur terug) | ja, backlog-antwoorden | `.claude/commands/backlog_discord.md:10`, `:38-45` |
| GitHub-sweep (stap 0b, directive 2026-11-05) | GitHub | vóór elke nieuwe taak | geen | geen bestand: ontdubbeling op de URL in `backlog/` | ja, op het issue of de PR | `.claude/skills/implement-next-task/SKILL.md:52-101` |
| `/check_otgw_issues` | Discord, GitHub, Tweakers | met de hand; geen skill roept het aan | alle drie watermerken jonger dan 2 uur | `.claude/discord_last_checked.txt`, `github_last_checked.txt`, `tweakers_last_checked.txt` (zonder bestand: 7 dagen terug) | nee, alleen triage en taken | `.claude/commands/check_otgw_issues.md:9`, `:19-38`, `:46` |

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
| Registercontrole (gewijzigd 2026-11-21) | Stap 3 grept het bericht-ID in `docs/sat/decisions/sergeant-d-corrections.md`. Dat bestand bestaat alleen met de privé-submodule; wat de bot zonder submodule doet, zegt de commandtekst niet (S6.21) | `.claude/commands/backlog_discord.md:33`; `.gitmodules:10-13` |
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
  PR["task Review PR #N, labels github,pr<br/>reviewer team, tests, build, bench"]:::agent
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

De sweep eindigt met één regel in de sessie: `github: open issues N, PRs N, new tasks N (ids), notes added N` (`.claude/skills/implement-next-task/SKILL.md:100-101`). Ontdubbelen gebeurt op de volledige URL, omdat een korte `#N` ongerelateerde tekst raakt (`:65-72`). De eerste proefrun (2026-11-05) vond 4 open issues en 0 PR's (`backlog/tasks/task-1637 - implement-next-task-sweep-GitHub-issues-and-PRs-file-new-ones-as-tasks-and-pick-them-up.md:35`). Sinds 2026-11-15 leverde de sweep in de repo geen nieuwe "GitHub #N"- of "Review PR #N"-taak op; de laatste taak met het label `github` is TASK-1973 van die dag (`backlog/tasks/task-1973 - OT-Direct-PIC-readable-text-for-manufacturer-OEM-fault-codes-and-TSP-FHB-entries-per-brand-tables.md:1-12`). Het commentaar dat om captures vraagt, mag de OTGW32 sinds 2026-11-27 bij naam noemen (`.claude/skills/implement-next-task/SKILL.md:92-93`). Los daarvan start een `@claude`-mention in een issue de GitHub-workflow "Claude Code" (`.github/workflows/claude.yml:13-37`).

#### 6.4.3 Breed: `/check_otgw_issues` over drie bronnen

```mermaid
flowchart TD
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef risk fill:#ffffff,stroke:#b42318,color:#151a1f,stroke-dasharray:4 3
  E{"all three watermarks<br/>younger than 2 hours?"}:::gate
  STOP["Nothing new since last check"]:::store
  D["Discord, 4 channels x 25<br/>skip maintainer and bots"]:::agent
  G["GitHub, 50 open issues with body<br/>comments max 5, bugs only"]:::agent
  T["Tweakers, RSS feed<br/>see 6.4.4"]:::agent
  W["watermark written right after each read<br/>before triage"]:::risk
  A["attachments in two passes<br/>metadata, then WebFetch or Grep, never a full log"]:::agent
  TR["triage to .tmp/triage_result.json<br/>one item per report, sources merged"]:::store
  BL["backlog task list -l bug, match locally<br/>note, or new task Fix ... with bug,needs-info"]:::agent
  CP1{"checkpoint 1<br/>which issue to pick up?"}:::human
  CP2{"checkpoint 2<br/>plan approved?"}:::human
  FIX["Phase 4 to 6, branch, bump, build<br/>outdated, see S6.17"]:::risk
  E -->|"yes"| STOP
  E -->|"no"| D & G & T
  D & G & T --> W --> A --> TR --> BL --> CP1 --> CP2 --> FIX
```

De zuinigheidsregels O1-O7 (`.claude/commands/check_otgw_issues.md:5-15`) bepalen het karakter: vroege stop, 25 berichten per kanaal, GitHub-commentaar alleen bij bugs, bij Tweakers eerst alleen de korte beschrijving, bijlagen lui laden (grens 50 KB, `:113-122`), één bulkquery op de backlog en triage-uitvoer in een bestand. Een melding is "ready" bij een reproduceerbare beschrijving, bekende code-context en minstens één melder die kan valideren; anders blijft `needs-info` staan (`:209-210`). Het command zelf is sinds 2026-11-15 niet gewijzigd.

**Zwakke plek.** Elk watermerk wordt direct na het lezen van de bron geschreven, dus vóór de triage (`.claude/commands/check_otgw_issues.md:54`, `:77`, `:102`). Breekt een run halverwege af, dan gelden die berichten toch als gezien. Een compenserende onbeantwoord-sweep bestaat alleen voor `#alpha-testing` en `#dev-sat-mqtt` (`.claude/commands/backlog_discord.md:29-31`).

#### 6.4.4 Tweakers: alleen lezen

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  RSS["Tweakers RSS<br/>topic 1653967"]:::ext
  CURL["curl, timeout 10 s<br/>items newer than the watermark"]:::agent
  DESC["read description only<br/>50 to 200 characters"]:::agent
  KW{"bug keyword<br/>Dutch or English?"}:::gate
  SKIP["skip the item"]:::store
  FULL["read content:encoded<br/>translate NL to EN for the task"]:::agent
  WMK[("tweakers_last_checked.txt")]:::store
  TRI["triage with Discord and GitHub items<br/>task or note"]:::agent
  NOPOST["no post on Tweakers<br/>no mechanism in the repo"]:::stop
  RSS --> CURL --> DESC --> KW
  KW -->|"no"| SKIP
  KW -->|"yes"| FULL --> TRI
  CURL --> WMK
  TRI -.- NOPOST
```

Het filter is tweetalig: `werkt niet|niet meer|fout|crash|bug|error|probleem|kapot|broken|fails|issue|doesn't work` (`.claude/commands/check_otgw_issues.md:100`). Berichten van de maintainer worden overgeslagen, met twee accountnamen in de leesstap en één in de slotregel (`:99`, `:291`, S6.20). Screenshots komen niet door de RSS (`backlog/archive/tasks/task-240*.md:32-45`). De hele stap staat op `.claude/commands/check_otgw_issues.md:81-103` en is ongewijzigd.

#### 6.4.5 Van melding naar capture-analyse (sterk gewijzigd)

De captureketen is het deel van de bewaking dat sinds 2026-11-15 het meest veranderde: de tool neemt minder vreemde data op, de upload past altijd in één Discord-bijlage en de analyse telt een warmteverzoek anders.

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

| Wat | Stand 2026-11-29 | Bron |
|---|---|---|
| MQTT in de capture (nieuw 2026-11-15) | Standaard alleen wat deze gateway publiceert; `#` alleen met `--mqtt-all-topics` | `scripts/otgw_capture.py:4141-4146` |
| **Uploadlimiet** (nieuw 2026-11-15) | `UPLOAD_LIMIT_BYTES = 24 * 1000 * 1000`, "a little under 25 MB": wat één Discord-bijlage mag zijn. Eerst een zip; is die te groot, dan `-upload.tar.xz`; is ook die te groot, dan een tweede deel `-upload-part2.tar.xz`. `summary.txt` en `crashlog.log` zitten er altijd in | `scripts/otgw_capture.py:3520-3522`; `scripts/README.md:183-193` |
| Compressie in de praktijk | Een echte capture van 24 uur (229 MB transcript): 19,5 MB als zip, 10,1 MB als xz | `scripts/README.md:189-191` |
| Bewaking van de opname zelf | Blok STREAM INTEGRITY per stream; melding als een stream 10 minuten niets schrijft en één herverbinding per stilte; de machine wordt wakker gehouden; slaap wordt een gap; de tool stuurt alleen `D`, nooit `q` | `scripts/otgw_capture.py:540-542`, `:4074-4076`, `:1568-1571`, `:2745-2748`, `:2797-2800`, `:1380-1383` |
| Schrijfrobuustheid (nieuw 2026-11-25) | Kan de runmap niet geschreven worden (een verdwenen NAS-share), dan wachten de regels in een geheugenbuffer van hoogstens 8 MiB; een bestandsoperatie die langer dan 10 s duurt geldt als hangende share; bij de stop gaat de rest naar een lokale fallbackmap. Een browsercapture koppelt na een CDP-websocketfout opnieuw aan (2026-11-27) | `scripts/otgw_capture.py:149-151`, `:381-391`, `:501-513`, `:1989-1995` |
| Opnameduur | De interactieve run vraagt: tot Q, 24 uur of 3 dagen. Na een dubbelklik wachten `capture-mqtt-debug.bat` en `flash_otgw.bat` aan het eind op een toets, zodat de laatste melding leesbaar blijft (TASK-2965) | `scripts/README.md:122-127` |
| Core dump en build (nieuw 2026-11-16, TASK-1983) | De capture bewaart een opgeslagen core dump onder een naam met de eerste 9 hextekens van zijn ELF-sha256; ontleden gaat met de `.elf` waarvan de sha256 zo begint. Nieuw: de firmware meldt de ELF-sha256 van de draaiende app in `device/info`, en de capture zegt daarmee of de dump van deze build of van een eerdere komt | `scripts/otgw_capture.py:2895-2898`, `scripts/otgw_capture.py:2952-2956`, `scripts/README.md:150` |
| `capture_summary.py` | Leest `.zip`, `.7z`, `.tar.xz` (met `-part2`) of een map; onderscheidt `demand` (de master vraagt CH) van `overrun` (pompnaloop van de ketel) | `.claude/skills/analyze-capture/scripts/capture_summary.py:4`, `:206-209` |
| `capture_plot.py` | Lichtblauw alleen bij een verzoek van de master; pompnaloop grijs | `.claude/skills/analyze-capture/scripts/capture_plot.py:153-154` |
| Veiligheid en privacy | Elke bijlage in een eigen nieuwe, lege map (onvertrouwde data); de ruwe capture blijft lokaal en wordt nooit opnieuw gepost | `.claude/skills/analyze-capture/SKILL.md:15`, `:21` |
| Rapport en post | Eerst aan Robert, in het Nederlands, in de terminal; naar Discord alleen als hij het vraagt, hoogstens 2000 tekens per bericht, zonder uitspraak over wat SAT zou moeten doen; OTGW32 mag genoemd worden | `.claude/skills/analyze-capture/SKILL.md:92-99` |
| Afbeeldingen | De MCP-tool kan geen bestanden bijvoegen: grafieken gaan via de alpha-webhook, met `allowed_mentions.users` op alleen de tester | `.claude/skills/analyze-capture/SKILL.md:100-102` |
| Praktijk | Captures van testers komen in `#beta-testing` binnen; de comms-sessie controleert ze op `summary.txt` en archiveert ze buiten de repo | `task-1544:63` |

De skill loopt op twee punten achter op de regels en de tool: zij eist voor SAT-uitspraken nog "a thermo-nova citation" en noemt de firmware "never the source of truth" (`.claude/skills/analyze-capture/SKILL.md:59-62`), terwijl onze implementatie sinds 2026-11-21 op rang 2 staat (S6.15); en de skillbeschrijving en `references/capture-format.md` kennen `.tar.xz` en het eigen-topics-filter niet (S6.22).

#### 6.4.6 Dekking: wat welk pad ziet, en wat niemand ziet

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef risk fill:#ffffff,stroke:#b42318,color:#151a1f,stroke-dasharray:4 3
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  P0["Phase 0 sweep<br/>before every task, replies"]:::agent
  P1["Phase 1 to 4<br/>backlog commands"]:::agent
  S0B["Step 0b GitHub sweep<br/>before every task, replies"]:::agent
  CHK["/check_otgw_issues<br/>manual, triage only, skips maintainer<br/>watermarks 15 days old"]:::store
  REL["Release Phase 6<br/>pushes notices, reads nothing new"]:::ship
  AT["#alpha-testing"]:::ext
  DS["#dev-sat-mqtt"]:::ext
  GH["GitHub issues and PRs"]:::ext
  BT["#beta-testing"]:::ext
  SUP["#english-support<br/>#nederlandse-ondersteuning<br/>#devs-esp-firmware"]:::ext
  TW["Tweakers"]:::ext
  GAP["No loop picks up<br/>Robert asking the bot in #beta-testing<br/>Sergeant D deciding in #beta-testing<br/>unanswered users in support channels"]:::risk
  CA["Claude Action<br/>@claude and auto PR review<br/>not BlueFlame"]:::ext
  P0 --> AT & DS
  P1 --> DS
  S0B --> GH
  CA --> GH
  REL ==> DS & BT & SUP & GH
  CHK -.-> GH & BT & SUP & TW
  BT --- GAP
  SUP --- GAP
```

De twee GitHub-paden hanteren **verschillende regels voor hetzelfde issue** (ongewijzigd):

| Aspect | `/check_otgw_issues` | Stap 0b | Bron |
|---|---|---|---|
| Lijstcall | met `body` | zonder `body`, maar classificeert "from the body" | `.claude/commands/check_otgw_issues.md:65-66`; `.claude/skills/implement-next-task/SKILL.md:59-60`, `:81-82` |
| Ontdubbelen | lokaal op trefwoorden tegen `backlog task list -l bug` | `grep` op de volledige issue- of PR-URL in `backlog/` | `.claude/commands/check_otgw_issues.md:191-196`; `.claude/skills/implement-next-task/SKILL.md:65-72` |
| Taaktitel en labels | `Fix: ...`, `bug,needs-info`, prioriteit medium | `GitHub #N: ...`, `github` (PR: `github,pr`), bug of PR prioriteit high, feature of vraag `needs-maintainer-ok` | `.claude/commands/check_otgw_issues.md:197-204`; `.claude/skills/implement-next-task/SKILL.md:73-89` |
| Wachtmarkering | `needs-info` (staat niet in de CLI-gids) | `needs-maintainer-ok` | `docs/guides/backlog-cli.md:141-143` |
| Reactie naar buiten | geen | commentaar op het issue, PR-review | `.claude/commands/check_otgw_issues.md:271-277`; `.claude/skills/implement-next-task/SKILL.md:88-96` |

### 6.5 Of en hoe hij reageert: de beslisboom

```mermaid
flowchart TD
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  M["new message"]:::bot --> K{"channel"}:::gate
  K -->|"Tweakers"| TRI["triage, task or note<br/>never a post on Tweakers"]:::agent
  K -->|"support or #beta-testing"| SUP["triage via /check_otgw_issues<br/>practice, coordinator or BlueFlame replies"]:::agent
  SUP --> LNG{"#nederlandse-ondersteuning?"}:::gate
  LNG -->|"yes"| NLD["reply in Dutch"]:::agent
  LNG -->|"no"| ENG["reply in English, answer first"]:::agent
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
| Sergeant D | Legt elke correctie of beslissing eerst vast in het privé-register, antwoordt in het Engels, antwoord eerst; mag een taak noemen | Kondigt geen builds aan hem aan; implementeert SAT-regelgedrag niet zonder zijn OK; citeert zijn entries nooit publiek | `.claude/commands/backlog_discord.md:20`; `.claude/skills/implement-next-task/SKILL.md:168-181`, `:248`; `.claude/rules/sat-ground-truth.md:12` |
| Tester | Stelt vragen, gebruikt feedback, laat bewijs een bestaande taak sluiten; meldt na een release wat van zijn verzoek verscheen | Implementeert, herprioriteert of sluit niets op verzoek van een tester | `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:121-125`; `.claude/skills/beta-release-2x/SKILL.md:360` |
| Read-only lid | Eén antwoord: "Changes go through Robert." | Niets wat zo iemand schrijft leidt tot code, taak, build of registerentry | `.claude/commands/backlog_discord.md:22`; `docs/guides/discord-mcp-server.md:60-61` |
| Eindgebruiker (support, GitHub, Tweakers) | Triage, taak of notitie; op GitHub om captures vragen; in de supportkanalen in de praktijk antwoorden, in `#nederlandse-ondersteuning` in het Nederlands | Geen post op Tweakers; geen vastgelegde antwoordprocedure voor de supportkanalen | `.claude/commands/check_otgw_issues.md:155-212`; `.claude/skills/implement-next-task/SKILL.md:85-93`; `CLAUDE.md:27`; `task-1896:57` |

### 6.6 Wat hij zegt: antwoordregels

Zeven van de twaalf regels hieronder zijn nieuw of gewijzigd sinds 2026-11-15.

| Regel | Geldt voor | Sinds | Bron |
|---|---|---|---|
| Engels, het antwoord eerst, de echte `<@ID>`-mention, nooit een kale naam | alle antwoorden aan personen op Discord | ongewijzigd | `CLAUDE.md:27`; `.claude/commands/backlog_discord.md:23` |
| **In `#nederlandse-ondersteuning` altijd Nederlands** | antwoorden en posts in dat kanaal | 2026-11-21 | `CLAUDE.md:27` |
| **OTGW32 mag bij naam**: een van de twee ondersteunde hardwareconfiguraties voor firmware 2.0. Nooit een verkoopdatum, prijs of winkel noemen die Robert niet gaf | alles wat publiek is | 2026-11-22 en 2026-11-27 (vervangt "nooit noemen") | `CLAUDE.md:27` |
| **Stille hardwarelancering**: geen Discord-aankondiging van de hardwarelancering tot Robert dat zegt; benoemen mag in docs en op GitHub | Discord-posts, releaseteksten, capture-analyses, issuecommentaar | 2026-11-27 | `.claude/rules/discord.md:5`; `docs/guides/discord-mcp-server.md:64`; `.claude/skills/beta-release-2x/SKILL.md:40-43`; `.claude/skills/analyze-capture/SKILL.md:97-98` |
| **Statusberichten**: wie "committed", "pushed" of "build started" meldt, citeert de uitvoer van `git rev-parse --short HEAD` (of de eerste regel van het buildlog), genomen na het commando en in dezelfde aanroep. Nooit rapporteren vanuit het plan | elk statusbericht, ook op Discord | 2026-11-26 | `CLAUDE.md:28` |
| **Tijden, datums en getallen van Robert of Sergeant D**: letterlijk geciteerd, met het bericht- of DM-ID. De tijd komt uit een REST-terugleescontrole of uit `date` op het moment van het antwoord, nooit uit het geheugen. Een schatting heet `estimate, <who>` en staat nooit in een Status-regel. Een interactief antwoord krijgt `interactive, HH:MM` naast zijn woorden | skills, ADR's, registerentries, publieke posts | 2026-11-26 | `.claude/rules/discord.md:33-39` |
| **Registerentries alleen op nummer**: publieke bestanden, commits, ADR's en Discord-posts verwijzen naar een entry met het nummer en citeren hem nooit | elke SAT-uitspraak buiten de privé-repo | 2026-11-21 | `.claude/rules/sat-ground-truth.md:12` |
| Elke SAT-uitspraak is feitelijk en draagt een `file:line`-citaat (onze firmware, of Alex Wijns code op een genoemde commit) dat in de sessie geopend is; gaten heten "not found in the code" | antwoorden, plannen, posts | 2026-11-21 (herschreven) | `.claude/rules/sat-ground-truth.md:18-19` |
| Ketel- of thermostaatvraag: eerst de OpenTherm-equipment-matrix (`otgw.tclcode.com/matrix.cgi`), geciteerd als "the equipment matrix shows ..." met de modelnaam zoals vermeld; ontbreekt het model of zijn er gaten, dan om een capture vragen; een capture van het eigen systeem gaat vóór de matrix, een conflict wordt gemeld | Discord, GitHub, Tweakers, taaknotities, capture-analyses | 2026-11-11, ongewijzigd | `.claude/rules/discord.md:24-31` |
| Zeggen wat nog niet geverifieerd is; Sergeant D niet taggen bij build-aankondigingen | verslagen in `#alpha-testing` | ongewijzigd | `.claude/skills/implement-next-task/SKILL.md:246-249` |
| Onder 2000 tekens per bericht, genummerd opsplitsen, **alle** wijzigingen sinds de vorige post in dat kanaal; na het versturen teruglezen | release-aankondigingen | 2026-11-15 | `.claude/skills/beta-release-2x/SKILL.md:333-359`; `.claude/skills/release-2x/SKILL.md:207-214` |
| Geen pings vanuit de zip-post, ASCII-veilige payload | webhook-post | ongewijzigd | `scripts/discord-post-build.sh:94-98` |

De tijdenregel heeft één gedeeltelijke technische handhaving: de `commit-msg`-hook weigert een `docs(adr)`- of `docs(skill)`-onderwerp dat Robert of "Accepted" noemt en een tijd draagt die later is dan de auteursdatum van de commit (`.githooks/commit-msg:85-100`; `scripts/check_commit_subject_time.py:2-8`). In ADR's is de regel zichtbaar als werkwijze: het letterlijke antwoord, de tijd en de vermelding wie het via de Discord-API teruglas, of anders de markering dat een citaat is doorgegeven en niet zelf gezien (`ADR-298:78-82`; `ADR-307:59-63`).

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
  Dv->>C: bench request with githash, artifact path, behaviour to check
  C->>BT: bench run
  BT->>BT: OTA flash, check githash, run tests, tick bench ACs
  BT-->>C: OK or FAIL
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

Bronnen: `.claude/skills/implement-next-task/SKILL.md:130-133`, `:163-166`, `:244-282`; `.claude/rules/discord.md:18-22`; `scripts/discord-post-build.sh:13-15`, `:48-90`; `CLAUDE.md:22`, `:28`. Nieuw sinds 2026-11-26 zijn twee stappen: `scripts/assert-head.sh` bevestigt vóór de build dat de aangekondigde hash HEAD is (`scripts/assert-head.sh:1-10`), en de melding aan de coördinator citeert de `git rev-parse`-uitvoer (`CLAUDE.md:28`). Het postscript zelf is ongewijzigd. Het draait onder Git Bash; een kale `bash` vanuit PowerShell kan WSL zijn, waar `LOCALAPPDATA` ontbreekt (`.claude/skills/implement-next-task/SKILL.md:275-277`). Is er geen uitvoerbare taak, dan post de cyclus niets (`:134-135`).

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
  B["/beta-release-2x, coordinator<br/>standing permission 2026-11-14<br/>07:00 to 22:00, at most one per 3 hours"]:::agent
  PUB["compose at T-75, 60 min soak, publish at T<br/>beta_publish.py posts nothing"]:::agent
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

| Stap | Regel op 2026-11-29 | Bron |
|---|---|---|
| Publicatievenster (gewijzigd 2026-11-27) | Hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00, alleen met een kandidaat die zijn soak van 60 minuten heeft doorstaan. Vervangt de uurslots van 2026-11-25 (07:00 tot 23:00, hoogstens één per uur), die zelf de vierslotsregel en de 12-uursregel van 08:00 en 20:00 van 2026-11-02 hadden afgelost. De coördinator start de skill zelf, onder Roberts staande toestemming; een stabiele release blijft een harde stop | `CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:49-52`, `:79-82`; `docs/process/directive-changelog.md:40` |
| Concepten | De notities en de Discord-post worden na elke push actueel gehouden door één eigenaar, de comms-sessie. Na de push van de releasecommit op T-75 hoort zij de commit-ID, "so the comms session knows where the release ends" | `.claude/skills/beta-release-2x/SKILL.md:89-90`, `:113-115` |
| `scripts/beta_publish.py` (nieuw 2026-11-25) | Publiceert de GitHub-prerelease en post zelf niets. Het eindrapport zegt de coördinator en BlueFlame of een korte notitie volstaat (de sleutel staat al in `published-tags.txt`) of dat de zip nog gepost moet worden. Een echte run vraagt twee geslaagde dry runs op twee verschillende beta's | `scripts/beta_publish.py:14-22`, `:514-525` |
| `#beta-testing`-post | Zonder vooraf tonen; één post per release; twee beta's binnen 3 uur mogen één bericht delen, nieuwste releaselink eerst; de volledige lijst sinds de vorige post; daarna teruglezen en de bericht-ID's in de trackingtaak | `.claude/skills/beta-release-2x/SKILL.md:326-359` |
| **Aanvragers informeren** (staande order, 2026-11-27) | Eigenaar: de comms-sessie (BlueFlame). Elke verschenen TASK wordt teruggebracht op zijn bron (taaklinks, Discord-bericht, GitHub-issue of PR, people-bestand). Eén kort bericht per persoon per release, op de plek waar hij het vroeg, met `<@ID>`: wat veranderde, wat wel en niet geverifieerd is, de releaselink. Alleen wat echt verscheen; geen melding twee keer. Ledger: `OTGW-field-data/_comms/contributor_notices_<tag>.md`, buiten de repo | `.claude/skills/beta-release-2x/SKILL.md:360`; `.claude/skills/release-2x/SKILL.md:217` |
| **Sergeant D vertellen wat er in SAT veranderde** (staande order, 2026-11-27) | Eigenaar: BlueFlame. Eén post per beta in `#dev-sat-mqtt`, met zijn `<@ID>`, Engels, antwoord eerst, geen build-aankondiging. Inhoud: de nummers van zíjn entries die in deze beta zijn doorgevoerd; wat de firmware nu doet, ervoor en erna, in gewone woorden; wat getest is en wat niet (hosttests, simulatorbench, een echte ketel of niet); en welke beta het draagt. Bronnen: de Final Summaries van de taken, het blok "SAT changes in this beta" en de entries. Wat niet in de build zit, wordt niet aangekondigd | `.claude/skills/beta-release-2x/SKILL.md:361`; `.claude/skills/release-2x/SKILL.md:218` |
| Blok "SAT changes in this beta" | Eén regel per SAT-wijziging met het entrynummer dat haar besliste. De nummers blijven buiten de publieke tekst (trackingtaak of HTML-commentaar), zodat de post aan Sergeant D een kopie is. "(reported by <handle>)" alleen waar die persoon al genoemd wordt | `.claude/skills/beta-release-2x/SKILL.md:153-154` |
| Stabiele release | Nederlandse post in `#nederlandse-ondersteuning`, Engelse in `#english-support`, korte noot met dank in `#beta-testing`; tonen en na goedkeuring versturen (CHECKPOINT 3); daarna dezelfde twee BlueFlame-stappen. Bij elke stabiele release wordt ook `CONTRIBUTORS.md` bijgewerkt met bijdragers uit GitHub en Discord (Robert, 2026-11-20) | `.claude/skills/release-2x/SKILL.md:203-218`, `:106`; `.claude/skills/update-docs-2x/SKILL.md:187-198` |

Tussen de vorige peildatum en deze kwamen er 19 publieke beta-tags bij (beta.339 tot en met beta.503) en liep de prerelease van beta.327 naar beta.503 (`src/OTGW-firmware/version.h:10`; telling in hoofdstuk 12). Een eerste open punt staat al klaar voor de nieuwe SAT-stap: een Proposed ADR noteert dat Sergeant D na de beta te horen krijgt dat twee van zijn entries eerder verschijnen dan gepland, met BlueFlame als eigenaar, via de coördinator (`docs/adr/ADR-308-sat-heating-curve-self-tune-counts-a-very-low-power-hour-when-the-room-is-more-than-0-1-c-below-target-amends-adr-205.md:136`). Een ander ADR wijst de `#beta-testing`-aankondiging van de nieuwe partitietabel toe aan "BlueFlame or otgw-docs" (`ADR-298:174-175`).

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

Bronnen: `CLAUDE.md:18-19`, `:62`; `.claude/rules/discord.md:33-39`; `backlog/tasks/task-1829 - Agent-rule-questions-to-Robert-only-by-Discord-DM-never-as-an-interactive-CLI-question-asynchronous-in-the-session-when-DM-is-unavailable.md:23`, `:38`; `ADR-298:78-82`; `ADR-300:118-120`; `ADR-307:59-63`. In het diagram staat "HH.MM" voor de notatie `interactive, HH:MM` uit de regel. De DM-vragen zijn in de praktijk genummerd en Nederlandstalig ("Vraag 7", `ADR-298:78-80`); een taalregel voor DM's is niet gevonden in de repo. ADR's noemen een genummerde DM-vraag van de coördinator een "BlueFlame Bot DM" (`docs/adr/ADR-295-emergency-heap-recovery-drops-the-ws-clients-by-aborting-their-tcp-connections-instead-of-a-websocket-close-partly-supersedes-adr-107-action-1.md:123`). De bredere delegatie van 2026-11-15 aan de coördinator ("Ask me only if you really can't do it yourself") staat nog steeds alleen in taaknotities (`backlog/tasks/task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md:58`); hoofdstuk 4 werkt dat uit.

### 6.8 De SAT-dialoog met Sergeant D

SAT is door Sergeant D op papier ontworpen en door Alex Wijn als eerste geprogrammeerd (`.claude/rules/sat-ground-truth.md:8`). Sinds 2026-11-21 is de rangorde omgedraaid: de vastgelegde besluiten van Sergeant D en Robert staan op één, **onze eigen implementatie op twee** (bij een conflict wint het besluit en is de code een bug), de OpenTherm-specificatie en velddata op drie, en Alex Wijns SAT is alleen nog referentie, sinds 2026-11-28 op de laatste 5.x-release (`.claude/rules/sat-ground-truth.md:10-15`). Sergeant D blijft de ontwerper en beslist over SAT-gedrag (`CLAUDE.md:18`). BlueFlame is zijn gesprekspartner: de comms-sessie stelt de vragen, schrijft de entries en vertelt hem na elke release wat er veranderde (`task-3039:100`; `task-2993:53`; `.claude/skills/beta-release-2x/SKILL.md:361`).

**Register en wachtrij zijn privé** (sinds 2026-11-21). Ze staan in de privé-repo `OTGW-sat-decisions`, gemount als submodule `docs/sat/decisions/` (`.gitmodules:10-13`; `.claude/rules/sat-ground-truth.md:12`). In deze checkout is de submodule niet uitgecheckt. Publiek zichtbaar is alleen de gitlink-bump op `dev`, met in het commitbericht meestal een entrynummer en een vraag-ID (bijvoorbeeld commit `6dae0a482`). Dit document citeert daarom geen entry; nummers staan er alleen als een publiek bestand of een publieke commit ze noemt.

#### 6.8.1 Het vraagprotocol zoals het nu geldt

| Regel | Inhoud | Sinds | Handhaving | Bron |
|---|---|---|---|---|
| Stap voor stap, op feiten | Eén vraag per Discord-bericht, in eenvoudig Engels, met de mogelijke antwoorden A/B/C (elk met gevolg en citaat) en ons advies; wachten op zijn antwoord vóór de volgende vraag | 2026-10-24, "on facts" 2026-11-21 | conventie | `.claude/rules/sat-ground-truth.md:25` |
| Tempo volgt zijn aanwezigheid | Is hij actief, dan gaat de volgende vraag meteen. Elk uur kijken. Geen reactie in het eerste uur: stil wachten. Is hij terug, dan de eerste open vraag kort herhalen met een link | 2026-10-25 | conventie, geen planner gevonden | `.claude/rules/sat-ground-truth.md:25` |
| Eerst vastleggen | Elke correctie of beslissing wordt in dezelfde sessie een genummerde entry, vóór de wijziging; daarna de index verversen | 2026-10-23 | conventie; Phase 0 controleert op het bericht-ID | `.claude/rules/sat-ground-truth.md:23`; `.claude/commands/backlog_discord.md:33` |
| Eerst toetsen | Elk SAT-besluit wordt vooraf tegen het register gelegd; een conflict gaat met entrynummer en citaten naar Sergeant D | 2026-10-23 | conventie plus review | `.claude/rules/sat-ground-truth.md:24` |
| Verwijzing is geen waarheid (nieuw) | Verwijst hij naar thermo-nova of Alex Wijns SAT, dan is dat een reden om die code te bekijken: hij krijgt de feitelijke verschillen, voor- en nadelen en een advies | 2026-11-21 | conventie | `.claude/rules/sat-ground-truth.md:21` |
| Tweede lezer | Een geclaimd verschil met Alex Wijns code wordt pas gepubliceerd nadat een tweede lezer beide citaten heeft geopend | ongewijzigd | conventie | `.claude/rules/sat-ground-truth.md:27` |
| Plan wacht op zijn OK | Een taak die SAT-regelgedrag verandert, post het plan aan hem en wacht; het plan citeert nu onze implementatie en de besluiten, en noemt Alex Wijns SAT als referentie | 2026-10-20, herschreven 2026-11-21 | skillstap | `.claude/skills/implement-next-task/SKILL.md:168-181`; `.claude/rules/sat-ground-truth.md:26` |
| **Release-scope per vraag** (nieuw) | Elke vraag vraagt ook of de wijziging in 2.0.0 of 2.1.0 hoort, met ons advies, als één zin aan het eind van hetzelfde bericht | Robert, 2026-11-16 | conventie; staat in de wachtrij zelf | commit `1c6920b51`, `docs/sat/open-questions.md:9` (laatste publieke versie) |
| **"Aantal resterend"** (nieuw) | Elk vraagbericht opent met één regel die zegt hoeveel vragen er nog over zijn, deze meegeteld, per release | Robert, 2026-11-18 | conventie; staat in de wachtrij zelf | commit `1c6920b51`, `docs/sat/open-questions.md:21` |
| **Grootboekcontrole** (nieuw) | `sat_open_questions.py --check` weigert: een open vraag-ID in twee rijen; een rij met status `asked` zonder het Discord-bericht-ID van haar post; één post in twee open rijen. Een herhaalde vraag is een tweede link in dezelfde rij. Beantwoorde historie valt erbuiten | Robert, 2026-11-27 | script plus tests | `scripts/sat_open_questions.py:39-48`, `:113-118`; `tests/test_open_questions_status.py:97-137` |
| **SAT-wijzigingsbericht** (nieuw) | Na elke beta en stable release één post in `#dev-sat-mqtt` met zijn entrynummers (§6.7.2) | Robert, 2026-11-27 | skillstap | `.claude/skills/beta-release-2x/SKILL.md:361`; `.claude/skills/release-2x/SKILL.md:218` |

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
  end
  BF->>P: numbered entry first, his words, link, what it settles, open points
  BF->>P: refresh index and live queue, status answered
  P-->>G: pointer bump, public message names entry number and Q-id
  BF->>D: acknowledge in the channel, next queued question at once
  BF->>B: one task per decided answer, entry number in the title
  Note over D,B: after the beta that carries it<br/>BlueFlame posts what changed, with his entry numbers
```

Bronnen: `.claude/rules/sat-ground-truth.md:18-27`; `scripts/sat_open_questions.py:39-48`, `:97-119`; `.claude/commands/backlog_discord.md:32-33`; `.claude/skills/beta-release-2x/SKILL.md:361`. Het kanaal in het diagram is de praktijk: het regelbestand noemt geen kanaal en `/backlog_discord` zegt nog `#alpha-testing` (S6.13).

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
  Queued --> Decided: Robert decides on our advice
  Decided --> Asked: still put to Sergeant D, he may overrule
  Answered --> Recorded: numbered entry in the private register
  Recorded --> Task: one backlog task per decision
  Task --> Shipped: beta carries the change
  Shipped --> [*]: SAT change post to Sergeant D
```

#### 6.8.3 Uitzonderingen op order van Robert

Het protocol is drie keer bewust opzijgezet (de tijdlijn toont daarnaast de regelwijzigingen van 21 en 27 november). Geen van de drie uitzonderingen staat in het regelbestand of in `docs/process/directive-changelog.md` (S6.16).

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
```

| Datum | Wat week af | Bron |
|---|---|---|
| 2026-11-15 | Roberts directive "Do not wait for Sergeant D": de coördinator besliste de open vragen op ons advies (statuswoord `decided`), en alle 18 gingen in één batch naar `#dev-sat-mqtt`. Sergeant D mag overrulen; zijn antwoord wordt dan een vervolgtaak | commit `ff0947ff8`; `task-1979:55`; `tests/test_open_questions_status.py:17` |
| 2026-11-18 | "Urgent round": de open vragen gaan uit zonder te wachten tot hij actief is, met vervolgvragen tot het antwoord eenduidig is; tot hij antwoordt wordt de aanbevolen optie gebouwd | commit `1c6920b51`, `docs/sat/open-questions.md:23` (laatste publieke versie) |
| 2026-11-28 | Uitlijnen op release 5.1.0 van Alex Wijns SAT: een entry van Sergeant D die zo wordt overruled, wordt in het besluit genoemd, en hij wordt achteraf geïnformeerd, niet gevraagd. Het ADR is nog Proposed; Roberts akkoord op de afwijkingslijst had op de peildatum nog geen entrynummer | `ADR-307:4`, `:65`, `:69` |

#### 6.8.4 Feiten en cijfers

| Feit | Waarde | Bron |
|---|---|---|
| Omvang van het register | Op HEAD niet telbaar (privé). Laatste publieke stand, 2026-11-21: 450 entries (was 353 op 2026-11-15). Hoogste entrynummer in een publiek commitbericht: 563 (2026-11-28) | commit `1c6920b51`, `docs/sat/sergeant-d-corrections.md`; commit `937b939cb` |
| Herkomst (laatste publieke index) | 381 Sergeant D, 45 maintainer, 19 port-team, 5 onbekend | commit `1c6920b51`, `docs/sat/sergeant-d-corrections.index.json` |
| Kanaal van de eerste link per entry | 181 `#alpha-testing` (ongewijzigd), 173 `#dev-sat-mqtt` (was 88), 7 `#beta-testing` (was 3), 89 zonder link. Van de 97 entries die tussen 15 en 21 november bijkwamen, liepen er 85 via `#dev-sat-mqtt` en geen via `#alpha-testing` | commit `1c6920b51`, `docs/sat/sergeant-d-corrections.index.json` |
| Wachtrij | Laatste publieke stand: 278 rijen, waarvan 248 answered, 28 dropped, 1 queued, 1 asked. Daarna melden commits "live queue empty" (2026-11-26) en twee nieuwe queued vragen (2026-11-28). De huidige stand is privé | commit `1c6920b51`, `docs/sat/open-questions.md:25-28`; commit `4088ab5f2`; commit `53ba1db14` |
| Sporen op `dev` | 68 commits raken `docs/sat/decisions` sinds de vorige peildatum, waarvan 65 pointer-bumps | `git rev-list` op `docs/sat/decisions` (hoofdstuk 12) |
| Antwoordtijd | Mediaan 0,3 uur, 80e percentiel 2,4 uur over 12 getimede antwoorden (meetvenster tot 2026-11-04); niet opnieuw gemeten, en het script leest nu privé-paden | `docs/process/agentic-throughput-2026-11-05.md:16-23`; `scripts/agentic_throughput.py:38-39` |
| Maintainer in de lus | Robert geeft SAT-orders ook rechtstreeks in `#dev-sat-mqtt`, en beslist per DM; zo'n besluit wordt een eigen entry en Sergeant D kan het begrenzen | `docs/adr/ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md:46`, `:77` |
| Tests | Drie tests bewaken de regeltekst, de index en de wachtrij. Zonder submodule slaan de register- en wachtrijtests zichzelf over; alleen de regeltekst (inclusief de privé-zinnen) en de synthetische grootboektests draaien dan | `tests/test_sat_ground_truth_block.py:39-87`; `tests/test_sat_corrections_index.py:24-27`; `tests/test_open_questions_status.py:29-33`, `:97-137` |

### 6.9 Geheugen en toestand

| Toestand | Waar | In git? | Wie schrijft | Bron |
|---|---|---|---|---|
| Watermerk backlog-bot | `.claude/discord_backlog_last_checked.txt` | nee: gitignored en afwezig in deze checkout | `/backlog_discord` Phase 1 | `.claude/commands/backlog_discord.md:16`, `:45`; `.gitignore:74-78` |
| Watermerken monitor | `.claude/discord_last_checked.txt`, `github_last_checked.txt`, `tweakers_last_checked.txt`, alle drie `2026-11-14T21:15:27Z` (15 dagen oud) | ja, ondanks `.gitignore`; het opruimplan van 2026-11-20 legt de keuze bij de coördinator | `/check_otgw_issues` | `.claude/discord_last_checked.txt:1`; `.gitignore:74-78`; `docs/plans/2026-11-20-repo-cleanup/layout-audit.md:87` |
| People-file | `.claude/discord-people.local.md`, sjabloon `.claude/discord-people.example.md`; nu ook bron voor de aanvragersmelding | nee | Robert | `.claude/discord-people.example.md:21`; `.claude/skills/beta-release-2x/SKILL.md:360` |
| Gepubliceerde tags | `%LOCALAPPDATA%\OTGW-capture\published-tags.txt`, gedeeld door alle worktrees; nu ook gelezen door `scripts/beta_publish.py` | nee | postscript | `scripts/discord-post-build.sh:63-80`; `scripts/beta_publish.py:514-524` |
| Postlog | `published-posts.tsv` naast de tags: tijd, tag, versie, bericht-ID, `-m`-tekst | nee | postscript | `scripts/discord-post-build.sh:141-145` |
| Alpha-ledger | `.claude/alpha-build-ledger.local.md`, herbouwbaar met `python scripts/alpha_ledger.py --last 40` | nee | coördinator | `.claude/rules/discord.md:21-22`; `docs/guides/second-machine-setup.md:12` |
| Ledger aanvragersmeldingen (nieuw) | `OTGW-field-data/_comms/contributor_notices_<tag>.md`: persoon, taak, plek, bericht-ID | nee, buiten de repo | BlueFlame | `.claude/skills/beta-release-2x/SKILL.md:360` |
| SAT-register, index en wachtrij (gewijzigd 2026-11-21) | `docs/sat/decisions/` in de privé-repo `OTGW-sat-decisions`; op `dev` alleen de gitlink | privé-repo; publiek alleen de pointer | de sessie die het antwoord verwerkt, in de praktijk BlueFlame | `.gitmodules:10-13`; `.claude/rules/sat-ground-truth.md:12`, `:23-25` |
| Bericht-ID's van releaseposts | de trackingtaak van de release; de volgende release begint haar wijzigingslijst bij die post | ja, in het taakbestand | de releasesessie | `.claude/skills/beta-release-2x/SKILL.md:357-359` |

De bot heeft dus geen eigen geheugen. Wat hij "weet" over wie wat vroeg, wat gepost is en wat Sergeant D besliste, staat verspreid over vier plekken: de publieke repo, de privé-repo, `%LOCALAPPDATA%` op de werkplek en de map `OTGW-field-data` ernaast. Alleen de eerste is vanuit een verse checkout te zien.

### 6.10 Waarborgen en faalwijzen

| Risico | Waarborg | Soort | Bron |
|---|---|---|---|
| Een zip die niet bij de code past | Postscript weigert bij githash ongelijk aan HEAD, prerelease ongelijk aan die van HEAD, `src/` niet schoon | script-weigering | `scripts/discord-post-build.sh:48-61`, `:82-87` |
| Een tag twee keer of in verkeerde volgorde | `published-tags.txt`: weigert een gepubliceerde of niet-nieuwere tag, per core-versie | script-weigering | `scripts/discord-post-build.sh:63-80` |
| Zip te groot of upload stil mislukt | Grens 10 000 000 bytes; daarna controle op een 2xx-code en een bijlage van precies de bestandsgrootte | script-controle | `scripts/discord-post-build.sh:20`, `:89-90`, `:130-136` |
| Een capture die niet in één bijlage past (nieuw) | Capturetool pakt onder 24 MB in: zip, anders `.tar.xz`, anders twee delen | script | `scripts/otgw_capture.py:3520-3522`; `scripts/README.md:189-193` |
| Een build van een andere commit dan aangekondigd (nieuw) | `scripts/assert-head.sh <hash>` vóór de build: exit 1 met beide hashes als de hash niet HEAD is | script | `scripts/assert-head.sh:1-10` |
| Een status of tijd uit het plan in plaats van uit de werkelijkheid (nieuw) | Statusregel citeert `git rev-parse`; toegeschreven tijden letterlijk met ID; `commit-msg` weigert een toekomstige tijd in een `docs(adr)`- of `docs(skill)`-onderwerp | regel plus hook (deels) | `CLAUDE.md:28`; `.claude/rules/discord.md:33-39`; `.githooks/commit-msg:85-100` |
| Een SAT-vraag die dubbel of ongeregistreerd uitgaat (nieuw) | Grootboekcontrole op open rijen in `sat_open_questions.py --check` | script plus tests, alleen met de submodule | `scripts/sat_open_questions.py:39-48`, `:113-118` |
| Een registerentry lekt naar een publieke post (nieuw) | Privé-repo; publiek alleen nummers; entrynummers blijven uit de releasetekst | conventie; test alleen op de regeltekst | `.claude/rules/sat-ground-truth.md:12`; `.claude/skills/beta-release-2x/SKILL.md:153`; `tests/test_sat_ground_truth_block.py:68-70` |
| Een massa-ping | `allowed_mentions.parse` leeg in de zip-post; bij grafieken alleen de tester | script | `scripts/discord-post-build.sh:98`; `.claude/skills/analyze-capture/SKILL.md:102` |
| Gateway-conflict | Eén proces op het token; supervisor met mutex | infrastructuur | `docs/guides/discord-mcp-server.md:13`, `:21-22` |
| De MCP komt na een reboot niet op | Supervisor wacht op het netwerk; geplande taak elke minuut; twee echte reboots gemeten | infrastructuur, getest 2026-11-18 | `task-1793:38`, `:44` |
| Testers sturen de prioriteit | `needs-maintainer-ok`; zulke taken worden overgeslagen | conventie plus selectieregel | `.claude/skills/implement-next-task/SKILL.md:121-125` |
| SAT-gedrag uit het geheugen | Register eerst, `file:line`-citaten, tweede lezer, reviewer toetst tegen het register | conventie plus review | `.claude/rules/sat-ground-truth.md:18-27` |
| Berichten blijven liggen | Phase 0 negeert het watermerk; telregel aan het eind; alleen voor twee kanalen | procedure | `.claude/commands/backlog_discord.md:27-36` |
| Een aanvrager hoort nooit dat zijn verzoek verscheen (nieuw) | Staande order met ledger per release-tag | skillstap plus lokaal ledger | `.claude/skills/beta-release-2x/SKILL.md:360` |
| Geheimen en vreemde data lekken | Webhook-URL buiten de repo en nooit geprint; token uit de Windows-gebruikersomgeving; de capture neemt standaard alleen de eigen MQTT-topics op; een ruwe capture wordt nooit opnieuw gepost | conventie plus script | `docs/guides/discord-mcp-server.md:13`, `:19`; `scripts/otgw_capture.py:4141-4146`; `.claude/skills/analyze-capture/SKILL.md:21` |

De weigeringen van het postscript hebben eigen tests: `tests/test_discord_post_build.py` (10 tests, `:65-129`) en `tests/test_discord_post_payload.py` (2 tests). Sinds 2026-11-19 kiezen ze via het gedeelde `tests/gitbash.py` altijd Git Bash en nooit WSL (`tests/gitbash.py:1-6`). De grootboekregels hebben vijf tests op synthetische tabellen en één op de echte wachtrij (`tests/test_open_questions_status.py:113-137`). Alles daarbuiten in deze tabel is conventie: een regel die een sessie moet lezen en volgen.

### 6.11 Spanningen

Elke rij noemt beide kanten met citaat en wat leidend is. CLAUDE.md wint van elk ander instructiebestand (`CLAUDE.md:15`); de implement-next-task-skill zegt dat zelf ook (`.claude/skills/implement-next-task/SKILL.md:19-20`). De kolom "Was" geeft het nummer in de versie van 2026-11-15.

**Opgelost sinds 2026-11-15.**

- Was S6.14 (Engels tegenover een Nederlandse post): opgelost door "in #nederlandse-ondersteuning always in Dutch" (`CLAUDE.md:27`); de restspanning staat in S6.9.
- Was S6.26 (autostart beschreven als werkend, AC open): opgelost door TASK-1793, Done met AC2 afgevinkt na twee echte reboots (`task-1793:6`, `:28`, `:38`).
- Was S6.3, S6.4 en S6.28 tot S6.30 (verwijzingen naar andere hoofdstukken): de delegatie van 2026-11-15 en de statusmutaties via Discord staan in hoofdstuk 4, de tagnotatie in hoofdstuk 7 en de plaats van het SAT-blok in hoofdstuk 8.

| # | Was | Thema | Spanning | Kant A | Kant B | Leidend |
|---|---|---|---|---|---|---|
| S6.1 | S6.1 | rollen | De comms-sessie "BlueFlame" is eigenaar van vaste stappen, maar bestaat niet in de regels | "The comms session (BlueFlame) owns this step" (`.claude/skills/beta-release-2x/SKILL.md:360-361`); "BlueFlame does the Discord posting" (`scripts/beta_publish.py:18`) | CLAUDE.md kent alleen Robert, Sergeant D, testers, de coördinator en de bench-tester (`CLAUDE.md:18-22`, `:62`); geen agentdefinitie in `.claude/agents/` | CLAUDE.md: de coördinator is eigenaar van het DM-kanaal; de comms-rol is praktijk en skilltekst, geen regel |
| S6.2 | nieuw | rollen | "BlueFlame" betekent twee dingen, en wie een DM stuurt is onduidelijk | "The bot posts as **BlueFlame Bot**" (`docs/guides/discord-mcp-server.md:18`) | BlueFlame als sessie stuurde Robert een lijst per DM (`ADR-307:62`); de coördinator bezit het DM-kanaal (`CLAUDE.md:62`) | `CLAUDE.md:62` |
| S6.3 | S6.2 | rollen | Wie post op Discord: nu drie antwoorden | De hoofdsessie bezit "every Discord post" (`.claude/skills/implement-next-task/SKILL.md:29-30`) | De coördinator post het verslag (`.claude/rules/discord.md:21`); BlueFlame doet "the Discord posting" na een publicatie (`scripts/beta_publish.py:18`) | `.claude/rules/discord.md` voor het verslag (regelset van CLAUDE.md); de rest is niet beslist |
| S6.4 | nieuw | rollen | Nooit interactief tegenover interactief per batch | "never as an interactive CLI question" (`CLAUDE.md:18`); "Never use AskUserQuestion" (`CLAUDE.md:62`); changelog noemt "interactively" nog geldend (`docs/process/directive-changelog.md:26`) | Interactief mag als Robert er in de coördinatorsessie om vraagt, alleen voor die batch (`CLAUDE.md:19`) | `CLAUDE.md:19` als jongste regel (2026-11-26): DM is standaard, de uitzondering komt alleen van Robert |
| S6.5 | S6.5 | rollen | Interactieve checkpoints in command en skill | "Ask the developer which issue(s) to work on", "Wait for developer approval" (`.claude/commands/check_otgw_issues.md:212`, `:227`); "show the posts; send after approval" zonder route (`.claude/skills/release-2x/SKILL.md:215-216`) | Vragen aan Robert per DM via de coördinator (`CLAUDE.md:19`, `:62`); CHECKPOINT 1 van dezelfde skill is wel omgezet (`.claude/skills/release-2x/SKILL.md:64-66`) | CLAUDE.md |
| S6.6 | S6.6 | rollen | Beta-skill spreekt zichzelf tegen over checkpoints en peer-berichten | "2 (Robert's go, announcement text)" (`.claude/skills/beta-release-2x/SKILL.md:30`); "Message the peers: beta.N tag out" (`:293`) | Staande toestemming, aankondiging zonder vooraf tonen, het peer-bericht vervalt (`:79-82`, `:326-327`, `:103-106`) | `CLAUDE.md:18` en Phase 0 van de skill |
| S6.7 | S6.7 | kanalen | Supportkanalen: alleen lezen of tweerichting | "Read by `/check_otgw_issues`" (`docs/guides/discord-mcp-server.md:44-47`); het command post nergens (`.claude/commands/check_otgw_issues.md:271-277`) | Taalregel voor `#nederlandse-ondersteuning` (`CLAUDE.md:27`); release-posts (`.claude/skills/release-2x/SKILL.md:205-207`); aanvragersmelding op de plek van de vraag (`.claude/skills/beta-release-2x/SKILL.md:360`); antwoorden in de praktijk (`task-1786:50`) | CLAUDE.md en de skills: de kanalen zijn tweerichting; alleen de monitorlezing is alleen-lezen. Een antwoordprocedure ontbreekt |
| S6.8 | S6.8 | kanalen | Gat voor verzoeken en besluiten in `#beta-testing` | Phase 0 leest alleen `#alpha-testing` en `#dev-sat-mqtt` (`.claude/commands/backlog_discord.md:31`); `/check_otgw_issues` sluit de maintainer uit (`.claude/commands/check_otgw_issues.md:48-53`) | Robert vraagt de bot daar iets uit te zoeken (`task-1979:25`); captures komen er binnen (`task-1544:63`) | Niet geregeld in de repo; "record before implement" geldt in elk kanaal (`.claude/rules/sat-ground-truth.md:23`) |
| S6.9 | nieuw (rest van S6.14) | kanalen | Nederlands in het kernblok, Engels in de rest | "in #nederlandse-ondersteuning always in Dutch" (`CLAUDE.md:27`) | Regelbestand vat samen als "English" (`.claude/rules/discord.md:5`); gids: "Answer in English" (`docs/guides/discord-mcp-server.md:56`); aanvragersmelding "in English", ook als iemand in het Nederlandse kanaal vroeg (`.claude/skills/beta-release-2x/SKILL.md:360`) | `CLAUDE.md:27` |
| S6.10 | nieuw | kanalen | OTGW32: het kernblok mist de stille lancering | "may be named in public" (`CLAUDE.md:27`) | "may be named in docs and on GitHub, no Discord announcement of the hardware launch" (`.claude/rules/discord.md:5`; `docs/guides/discord-mcp-server.md:64`); de changelog plaatst die zin in het kernblok (`docs/process/directive-changelog.md:34`); `update-docs-2x` staat OTGW32 bovenaan toe maar weert het in prompt en grep (`.claude/skills/update-docs-2x/SKILL.md:41-44`, `:148`, `:283`) | Beide zijn van 2026-11-27 en vullen elkaar aan: noemen mag, de lancering aankondigen op Discord niet. De controles in `update-docs-2x` zijn verouderd |
| S6.11 | nieuw | kanalen | Stille lancering tegenover de beta-post | Geen Discord-aankondiging van de hardwarelancering (`.claude/skills/beta-release-2x/SKILL.md:42-43`) | De kop van de beta-notities noemt beide hardwareconfiguraties met de OTGW32-disclaimer (`:136-140`), en de `#beta-testing`-post put uit die notities (`:338-339`) | Niet geregeld: of de zin uit de kop in de Discord-post mag, staat nergens |
| S6.12 | nieuw | kanalen | Tijdenregel tegenover skillcitaten zonder ID | Elke aan Robert toegeschreven tijd of datum in een skill: letterlijk, met bericht- of DM-ID (`.claude/rules/discord.md:35`) | De beta-skill noemt Robert met datum en citaat zonder ID of `interactive, HH:MM` in regels van 2026-11-27 (`.claude/skills/beta-release-2x/SKILL.md:49-50`, `:360-361`) | De regel; de skillregels van ná 2026-11-26 voldoen er niet aan |
| S6.13 | S6.9 | SAT | Kanaal van de SAT-dialoog | "answer him in `#alpha-testing`" (`.claude/commands/backlog_discord.md:20`); gids: SAT-vragen in `#alpha-testing` (`docs/guides/discord-mcp-server.md:42`); de laatste publieke wachtrij: "one question at a time in #alpha-testing" (commit `1c6920b51`, `docs/sat/open-questions.md:5`) | SAT-wijzigingsbericht in `#dev-sat-mqtt` (`.claude/skills/beta-release-2x/SKILL.md:361`); 85 van de 97 nieuwste publiek telbare entries via `#dev-sat-mqtt` (commit `1c6920b51`, index) | Onbeslist: `.claude/rules/sat-ground-truth.md:25` noemt geen kanaal; de praktijk is `#dev-sat-mqtt` |
| S6.14 | S6.12 | SAT | "Check the chat every hour" zonder mechanisme | "Check the chat every hour" (`.claude/rules/sat-ground-truth.md:25`) | `/backlog_discord` draait alleen vóór elke taak (`.claude/skills/implement-next-task/SKILL.md:47`); geen planner gevonden | De regel; hoe het uurritme wordt afgedwongen is niet gevonden in de repo |
| S6.15 | nieuw | SAT | Thermo-nova blijft staan in command en skill | Een entry bevat een "comparison with thermo-nova and the firmware" (`.claude/commands/backlog_discord.md:20`); "needs a thermo-nova citation", de firmware "never the source of truth" (`.claude/skills/analyze-capture/SKILL.md:59-62`) | Onze implementatie op rang 2, Alex Wijns laatste 5.x-release als referentie; een entry vergelijkt met onze firmware (`.claude/rules/sat-ground-truth.md:13`, `:15`, `:23`); de upstream-branch thermo-nova bestaat sinds 2026-11-21 niet meer (commit `4a18910e7`); het command verwijst bovendien naar "the SAT ground truth block in CLAUDE.md" (`.claude/commands/backlog_discord.md:20`), terwijl dat blok in `.claude/rules/sat-ground-truth.md` staat | `.claude/rules/sat-ground-truth.md` (directive 2026-11-21) |
| S6.16 | S6.13 | SAT | Het vraagprotocol tegenover drie uitzonderingen | Eén vraag per bericht, tempo naar aanwezigheid, "an open question blocks the implementation, never a guess" (`.claude/rules/sat-ground-truth.md:25`) | Batch van 18 en besluiten op advies (commit `ff0947ff8`; `task-1979:55`); urgente ronde die de aanbevolen optie alvast bouwt (commit `1c6920b51`, `docs/sat/open-questions.md:23`); achteraf informeren (`ADR-307:69`) | De regel; de uitzonderingen kwamen van Robert, maar staan niet in het regelbestand of de changelog |
| S6.17 | S6.19 | monitor | Phase 4-6 van de monitor zijn achterhaald | `fix-issue-*`-branch, `_VERSION_PATCH`, `addOTWGcmdtoqueue()`, `python build.py --firmware`, "Do NOT push" (`.claude/commands/check_otgw_issues.md:231-277`) | Direct op `dev`, `bin/bump-prerelease.sh`, `addCommandToQueue()`, alleen `build.bat` of `./build.sh`, bench-run, push na de gates (`CLAUDE.md:22-26`, `:116`) | CLAUDE.md |
| S6.18 | S6.15, S6.16 | monitor | Twee ontdubbelregels en labelsets voor GitHub; classificatie op een body die niet wordt opgevraagd | Trefwoorden, labels `bug,needs-info` (`.claude/commands/check_otgw_issues.md:191-204`) | URL-grep, labels `github` en `needs-maintainer-ok` (`.claude/skills/implement-next-task/SKILL.md:65-89`); lijstcall zonder `body`, toch "Classify from the body" (`:59-60`, `:81-82`) | Stap 0b (directive 2026-11-05); het body-punt is niet geadresseerd |
| S6.19 | S6.17, S6.18 | monitor | Watermerk vóór de triage; bestanden gitignored en toch gevolgd | Schrijven direct na het lezen (`.claude/commands/check_otgw_issues.md:54`, `:77`, `:102`); alle vier in `.gitignore` (`.gitignore:74-78`) | Onbeantwoord-sweep alleen voor twee kanalen (`.claude/commands/backlog_discord.md:29-31`); drie bestanden staan in git (`.claude/discord_last_checked.txt:1`); het opruimplan legt het vast, niets uitgevoerd (`docs/plans/2026-11-20-repo-cleanup/layout-audit.md:87`) | `.gitignore`: bedoeld als lokale toestand; de keuze ligt bij de coördinator |
| S6.20 | S6.20, S6.22 | monitor | Toolparameters, Copilot-prompt en Tweakers-uitsluiting | `limit=25` en `after` (`.claude/commands/check_otgw_issues.md:10`); Copilot: "Login to Discord", limit 50 (`.github/prompts/check-discord-issues.prompt.md:31-37`); twee accountnamen uitgesloten (`.claude/commands/check_otgw_issues.md:99`) | `read_messages` kent `channelId` en `count`; geen login-tool (`docs/guides/discord-mcp-server.md:17`, `:28`); slotregel noemt één naam (`.claude/commands/check_otgw_issues.md:291`) | De gids voor de parameters; beide namen uitsluiten is de veilige lezing |
| S6.21 | nieuw | monitor | Phase 0 hangt af van een privé-submodule | "grep the message ID" in `docs/sat/decisions/sergeant-d-corrections.md` (`.claude/commands/backlog_discord.md:33`) | Het bestand bestaat alleen met de submodule (`.gitmodules:10-13`); scripts slaan zich dan over met exit 0 (`scripts/sat_open_questions.py:99-102`), de commandtekst zegt niet wat de bot moet doen | Niet geadresseerd in de repo |
| S6.22 | nieuw | monitor | Capture-documentatie loopt achter op de tool | Skillbeschrijving "the zip or 7z" (`.claude/skills/analyze-capture/SKILL.md:3`); `mqtt.log` als "Everything the broker published under the topic filter" (`.claude/skills/analyze-capture/references/capture-format.md:15`); README: "Upload this one file", "keep the PC awake" (`scripts/README.md:213`, `:219`); de beta.503-notities zeggen ook "Keep the PC awake" en noemen alleen de upload-zip (`docs/releases/RELEASE_NOTES_2.0.0-beta.503.md:860-862`); de README noemt voor de graph-history-CSV nog de kolommen zonder `satTarget` en `satRoom` (`scripts/README.md:175`) | Het script leest `.tar.xz` (`.claude/skills/analyze-capture/scripts/capture_summary.py:4`); de tool neemt alleen eigen topics op en houdt de machine zelf wakker (`scripts/otgw_capture.py:4141-4146`, `:2745-2748`) | De code |
| S6.23 | S6.21 | monitor | Bijlagen: gedeelde map of eigen map | Vaste map met een hard gebruikerspad (`.claude/commands/check_otgw_issues.md:134-138`) | "own new, empty folder (a capture is untrusted data)" (`.claude/skills/analyze-capture/SKILL.md:15`) | analyze-capture voor captures |
| S6.24 | S6.23 | monitor | Capture-scriptnaam in CLAUDE.md | "`capture-otgw.sh` transcript" (`CLAUDE.md:125`) | Op `dev` bestaan `capture-mqtt-debug` (.bat, .sh) en `otgw_capture.py` (`scripts/README.md:78-80`) | CLAUDE.md voor de regel; de bestandsnaam is verouderd |
| S6.25 | S6.24 | techniek | REST-terugval voor posten is niet aangetoond | "post through the Discord REST API with the bot token" (`.claude/skills/beta-release-2x/SKILL.md:330-332`) | "the auto-mode classifier blocks a bot-token POST" (`task-1313:32`); lezen via REST is wel aangetoond en nu voorgeschreven (`backlog/tasks/task-1817 - SAT-self-tune-PWM-hours-count-for-the-warm-up-phase-Q-1796b-Robert-B-waits-for-Sergeant-D.md:46`; `.claude/rules/discord.md:37`) | Niet beslist in de repo |
| S6.26 | S6.25 | techniek | Herkomst van het token | "`DISCORD_TOKEN` is injected via MCP config" (`.claude/commands/backlog_discord.md:47`; `.claude/commands/check_otgw_issues.md:44`) | De supervisor geeft het uit de Windows-gebruikersomgeving mee (`docs/guides/discord-mcp-server.md:13`; `.claude/rules/discord.md:12`) | `.claude/rules/discord.md` en de gids |
| S6.27 | S6.27 | techniek | Legacy MCP-config in git | `npx mcp-discord` en de backlog-MCP (`.claude/.vscode/mcp.json:10-27`) | Java-proces op `:8085`; backlog-MCP niet gebruiken (`docs/guides/discord-mcp-server.md:12`; `CLAUDE.md:20`) | CLAUDE.md en de gids |
| S6.28 | S6.10 | techniek | Reikwijdte van de MCP in de regels | "Discord I/O for `#dev-sat-mqtt` and the support channels" (`.claude/rules/discord.md:12`) | De gids noemt ook `#alpha-testing` en `#beta-testing`; DM's zijn de vaste route naar Robert (`docs/guides/discord-mcp-server.md:40-47`; `CLAUDE.md:19`) | De gids en CLAUDE.md |
| S6.29 | S6.11 | kanalen | Zonder people-bestand alleen Sergeant D en Robert | "Without that file, answer only Sergeant D and Robert" (`docs/guides/discord-mcp-server.md:57-59`; `.claude/commands/backlog_discord.md:19`) | Eindgebruikers krijgen antwoord (`task-1544:45`); de aanvragersmelding bereikt iedere aandrager (`.claude/skills/beta-release-2x/SKILL.md:360`) | Niet te bepalen: het lokale bestand zit niet in de checkout |
| S6.30 | nieuw | regels | De directive-changelog mist de Discord-directives van deze periode | De equipment-matrix (2026-11-11), de DM-route (2026-11-12), de delegatie aan de coördinator en "alle wijzigingen sinds de vorige Discord-post" (beide 2026-11-15), `CONTRIBUTORS.md` bij elke stabiele release (2026-11-20), Nederlands (2026-11-21), tijdenregel, DM-standaard en statusregel (2026-11-26) en de twee staande orders (2026-11-27) staan in CLAUDE.md, de regels, de skills of taaknotities (`.claude/rules/discord.md:26`, `:33-39`; `CLAUDE.md:19`, `:27`, `:28`, `:62`; `task-1919:58`; `.claude/skills/beta-release-2x/SKILL.md:333-335`, `:360-361`; `.claude/skills/release-2x/SKILL.md:106`) | Geen rij daarvoor; "interactively" staat er nog als geldend (`docs/process/directive-changelog.md:26`) | CLAUDE.md; de changelog loopt achter |
| S6.31 | nieuw | regels | Regels gecommit, taken nog To Do | De tijdenregel en de DM-standaard staan op HEAD (`.claude/rules/discord.md:33-39`; `CLAUDE.md:19`) | Hun taken staan op To Do (`backlog/tasks/task-3094 - Soak-preflight-bench-owned-MQTT-broker-and-times-attributed-to-Robert-or-Sergeant-D-quoted-verbatim.md:6`; `backlog/tasks/task-3097 - AGENT-CORE-DM-is-the-default-channel-for-questions-to-Robert-interactive-answers-per-batch-only.md:6`) | De regels gelden; de taakstatus loopt achter |
| S6.32 | nieuw | regels | Publicatievenster tegenover de tagtijd van beta.503 | "at most one public beta per 3 hours, published between 07:00 and 22:00" (`CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:49-52`) | Tag `v2.0.0-beta.503` draagt 2026-11-28 22:48:27 +0100, 2 uur 32 minuten na `v2.0.0-beta.496` (`git for-each-ref refs/tags`); een beroep op de hotfix-uitzondering (`:71-72`) is niet gevonden | De regel; de publicatietijd op GitHub is offline niet te controleren |

> **Voor de plaat:** BlueFlame Bot is de blauwe waakvlam met witte kern in het hart van plaat A en het onderwerp van plaat B (`docs/process/agentic-setup-image-brief.md`, hoofdstuk 4), in het lichte thema. Drie stralen gaan naar drie buitenposten: Discord links met zeven deuren, GitHub rechtsboven onder het maintainer-account en Tweakers rechtsonder, alleen lezen. Nieuw voor deze versie: een klein Nederlands vlaggetje bij de deur `#nederlandse-ondersteuning`, twee enveloppen die na een release uit de vlam vertrekken (één naar de aanvragers, één naar Sergeant D bij `#dev-sat-mqtt`), een kluisdeur "private register" achter de SAT-dialoog, een dagklok met het venster 07:00 tot 22:00 en een weegschaal "24 MB" bij de captureketen. De oker schilden rond de vlam dragen de nieuwe spelregels als stempels: "OTGW32 may be named, no launch post", "status = git rev-parse" en "verbatim + id + time"; het fundament toont de Java-server met supervisor en een vinkje "reboot tested".

---

## 7. De softwarepipeline: van taak tot tester en release

De pijplijn draait nog steeds vrijwel geheel lokaal op de Windows-werkplek van Robert (maintainer): "`dev` has no release CI: 2.x builds are local (esp32-combo) and assets are uploaded with `gh`, draft first" (`CLAUDE.md:166`). Elke firmwaretaak doorloopt dezelfde keten van poorten en krijgt een eigen prerelease-tag; de zip voor de testers volgt pas na het bench-OK (`CLAUDE.md:118`, `docs/guides/agent-build-and-bench.md:9`). Sinds 2026-11-15 kwamen er poorten bij die in een script of hook weigeren: een app-groottecheck in de build, een head-check vóór de build, een taak-id-controle in pre-commit en in een nieuwe pre-push-hook, en een tijdcontrole in commit-msg. Daarnaast verhuisden de metingen rond een benchrun naar de NAS, en mag een publieke beta sinds 2026-11-27 hoogstens één keer per 3 uur verschijnen, tussen 07:00 en 22:00 (`CLAUDE.md:18`). Dit hoofdstuk benoemt per stap of een script weigert of dat de stap op conventie rust.

In de periode tussen de twee peildata (2026-11-15 tot 2026-11-29) hoogden 171 commits `_VERSION_PRERELEASE` op, van `beta.327` naar `beta.503`, en verschenen 19 publieke 2.x-beta-tags, van `v2.0.0-beta.339` tot en met `v2.0.0-beta.503` (hoofdstuk 12; `src/OTGW-firmware/version.h:10`, `git for-each-ref refs/tags`).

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
  RV["4 Reviewer team<br/>told to refute"]:::gate
  EV["5 evaluate.py --quick<br/>run_tests.py"]:::gate
  BC["6 bump-prerelease.sh<br/>+ git commit"]:::agent
  HK["git hooks<br/>pre-commit / commit-msg"]:::gate
  BD["7 assert-head.sh, then build<br/>lock, 6 jobs, esp32-combo"]:::gate
  BN["8 Bench run over OTA<br/>otgw-bench-tester only"]:::gate
  PU["9 git push origin/dev<br/>pre-push hook"]:::gate
  CI["GitHub Actions<br/>build.yml + evaluate.yml"]:::ext
  PB["10 discord-post-build.sh<br/>webhook"]:::gate
  LG["11 Report + ledger<br/>coordinator"]:::bot
  TS["Tester flashes zip<br/>reports with capture"]:::human
  X1["REFUSED<br/>no bump, no task file,<br/>duplicate task id"]:::stop
  X2["REFUSED<br/>HEAD moved, exit 1-4"]:::stop
  X3["Nothing published<br/>fix, rebuild, new run"]:::stop
  X4["REFUSED exit 2<br/>hash, tag, dirty, size"]:::stop
  ZIP["Alpha zip in<br/>#alpha-testing"]:::ship

  T --> P --> RG --> RV --> EV --> BC --> HK
  P -.->|"SAT control only"| SD -.-> RG
  HK -->|ok| BD
  HK -->|fail| X1
  BD -->|"SUCCESS line + fresh artifacts"| BN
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

Het diagram vereenvoudigt de volgorde. In `/implement-next-task` draaien de reproductie en de gates (inclusief een build) in skillstap 5, dan het reviewerteam van skillstap 6 op de ongecommitte diff, en daarna opnieuw de geraakte gates (`.claude/skills/implement-next-task/SKILL.md:183-221`). De bump en de commit komen pas daarna (`.claude/skills/implement-next-task/SKILL.md:223-239`).

### 7.2 Per station: gereedschap, poort en weigerconditie

Dit document gebruikt drie nummeringen. De **stations** 1-11 zijn die van het diagram in §7.1 en de tabel hieronder. De **skillstappen** 0-9 zijn die van `/implement-next-task`; daar komt het verslag (skillstap 8) pas na build, bench en push (skillstap 9). **Plaat A** toont negen stations: zij voegt de push, de zip-post en het verslag samen in station 9 (`docs/process/agentic-setup-image-brief.md:195`).

| Station | Skillstap | Plaat A |
|---|---|---|
| 1 Taak | 1 | 1 Backlog task |
| 2 Plan en zelfreview | 2, 3, 4 | 2 Plan + self-review |
| 3 Rood-groen | 5 | 3 Code red → green |
| 4 Reviewerteam | 6 | 4 Review team |
| 5 Statische gates en tests | 5, opnieuw na 6 | 5 evaluate · tests |
| 6 Bump en commit | 7 | 6 Bump + commit hooks |
| 7 Head-check en build | 9 | 7 Build esp32-combo · lock |
| 8 Bench | 9 | 8 Bench via OTA |
| 9 Push naar `dev` | 9 | 9 Push dev · post zip |
| 10 Zip-post | 9 | 9 Push dev · post zip |
| 11 Verslag en ledger | 8 (gepost na 9) | 9 Push dev · post zip |

| Station | Stap | Gereedschap | Poort en handhaving | Weigert of stopt wanneer | Bron |
|---|---|---|---|---|---|
| 1 | Taak | `backlog` CLI; eerste actie `backlog task edit <n> -s "In Progress" -a @claude` | Conventie plus hook: `.claude/hooks/backlog-mcp-guard.py` blokkeert Edit/Write op taakbestanden | Geen taak, geen werk; geen uitvoerbare taak: niets posten, rapporteren en stoppen | `CLAUDE.md:20`, `CLAUDE.md:48`, `.claude/skills/implement-next-task/SKILL.md:130-135` |
| 2 | Plan en zelfreview | `backlog task edit <n> --plan`, `/adr-kit:context`, de advisor (zonder advisor-tool één `opus`-reviewagent) | Conventie. Binnen de cyclus vervangt de zelfreview plus de notitie in #alpha-testing het wachten op Roberts akkoord | SAT-regelgedrag: niet implementeren zonder OK van Sergeant D (SAT-ontwerper); het plan citeert onze implementatie en de vastgelegde besluiten (gewijzigd 2026-11-21). Harde stops blijven staan | `.claude/skills/implement-next-task/SKILL.md:19-25`, `:137-161`, `:163-181` |
| 3 | Rood-groen | Host-tests, frame-replay, ketelemulator, bench | Review: dezelfde reproductie faalt op de oude code en slaagt op de fix | Een groene run op alleen de fix is geen bewijs; een test die de code naspeelt in plaats van aanroept bewijst niets | `CLAUDE.md:122-137`, `.claude/skills/implement-next-task/SKILL.md:185-198` |
| 4 | Reviewerteam | Parallelle reviewers op de ongecommitte diff: correctheid (`opus`), projectregels (`sonnet`), tests en bewijs (`sonnet`), zo nodig een extra lens | Conventie: elke bevinding wordt door de hoofdsessie tegen de code gecontroleerd | Een bevinding die standhoudt wordt hersteld; wat niet binnen de taak past wordt een eigen taak | `.claude/skills/implement-next-task/SKILL.md:206-221` |
| 5 | Statische gates en tests | `python evaluate.py --quick`, `python scripts/run_tests.py` | Hook plus conventie: `post-edit-evaluate.py` draait de evaluator na elke edit van een `.ino`/`.cpp`/`.h` | Exit 1 bij FAIL, exit 2 bij meer dan 5 WARN; de hook geeft alleen bij FAIL exit 2 terug aan de agent | `docs/guides/agent-build-and-bench.md:66-73`, `.claude/hooks/post-edit-evaluate.py:1-22`, `.claude/settings.json:49-50` |
| 6 | Bump en commit | `bin/bump-prerelease.sh`, `git add <paden>`, `git commit` | Git-hooks `.githooks/pre-commit` en `.githooks/commit-msg` (§7.4) | Firmwarepad zonder wijziging van `_VERSION_PRERELEASE`; gestaged taakbestand met een id dat een ander bestand ook heeft (nieuw sinds 2026-11-15); firmware-, docs- of backlog-commit zonder `TASK-NNN` of vrijstellingstag; `TASK-NNN` zonder taakbestand; `docs(adr)`/`docs(skill)`-onderwerp met een tijd in de toekomst (nieuw) | `.githooks/pre-commit:16-58`, `.githooks/commit-msg:39-139` |
| 7 | Head-check en build | `scripts/assert-head.sh <hash>`, dan `build.bat` / `./build.sh` (starten `build.py`) | Script. De head-check is een los commando dat de gids voorschrijft; `build.py` roept het niet aan (nieuw sinds 2026-11-15). In `build.py`: submodule-check, machinebrede lock, jobs-cap, safeboot-grootte, app-groottecheck (nieuw), RTC-layoutcheck, app-versiecheck | `assert-head.sh` exit 1 als HEAD niet de aangekondigde hash is. `build.py`: exit 3 lock-deadline, exit 4 app-image zonder eigen semver, exit 2 `pio` exit 0 zonder artefact, exit 1 overig, waaronder een app-image boven 98 % van het slot | `scripts/assert-head.sh:1-10`, `docs/guides/agent-build-and-bench.md:7`, `build.py:3316-3325`, `build.py:3295`, `build.py:3470-3471`, `build.py:346-358`, `build.py:2678-2685`, `build.py:2704-2711`, `build.py:2384-2387` |
| 8 | Bench | `scripts/ota_flash.py`, `scripts/bench_check.py`, meetjobs op de NAS (`scripts/nas-bench/bench.sh`), tests naar keuze van de bench-tester | Conventie (directive 2026-11-11): alleen `otgw-bench-tester` flasht en vinkt de bench-AC's af. Script: `ota_flash.py` weigert een image voor een andere partitietabel (nieuw) | Een mislukte benchtest publiceert niets: herstellen, opnieuw bouwen, nieuwe run aanvragen | `CLAUDE.md:22`, `CLAUDE.md:119`, `docs/guides/agent-build-and-bench.md:9`, `scripts/ota_flash.py:195-226` |
| 9 | Push naar `dev` | `git push origin dev` | Conventie: staande toestemming zodra taak gecommit, build en evaluator groen, bench OK; docs-only mag de gates overslaan. Hook: `.githooks/pre-push` (nieuw sinds 2026-11-15) | Aangekondigde build- of push-freeze; na een rebase eerst opnieuw bouwen en opnieuw benchen; de hook weigert een push die een taak-id toevoegt dat `origin/dev` al onder een andere bestandsnaam heeft | `CLAUDE.md:148`, `CLAUDE.md:118`, `CLAUDE.md:25`, `docs/guides/agent-build-and-bench.md:9`, `.githooks/pre-push:1-23` |
| 10 | Zip-post | `bash scripts/discord-post-build.sh -m "TASK-NNN: ..."` in Git Bash | Script (exit 2) | Zip-githash is niet HEAD; prerelease is niet die van HEAD; tag al gepubliceerd of niet nieuwer; `src/` vies; zip groter dan 10 MB | `scripts/discord-post-build.sh:13-15`, `scripts/discord-post-build.sh:43-90`, `docs/guides/second-machine-setup.md:30-31` |
| 11 | Verslag en ledger | Sessiebericht aan de coördinator; Discord-MCP; `.claude/alpha-build-ledger.local.md`; `scripts/alpha_ledger.py` | Conventie: vóór elke post vergelijkt de coördinator de ledger met `git log -G"_VERSION_PRERELEASE" origin/dev` | Een tag die niet gepost en niet als gedekt genoemd is, gaat mee met de volgende zip | `.claude/rules/discord.md:18-22`, `scripts/alpha_ledger.py:1-17` |

Vier afspraken gelden over de hele keten:

- **Modeldelegatie.** De hoofdsessie houdt ontwerp, advisor, het eindoordeel over bewijs en elke Discord-post. Implementatie gaat naar `sonnet`, het draaien van build, evaluator en tests naar `haiku`. Subagents bumpen, committen en pushen niet (`.claude/skills/implement-next-task/SKILL.md:27-43`). De rolverdeling zelf staat in hoofdstuk 5.
- **Een weigering wordt gemeld, niet omzeild.** Geen hernoemde zip, geen upload via de MCP-server, geen `--no-verify` (`.claude/skills/implement-next-task/SKILL.md:279-280`, `.claude/skills/implement-next-task/SKILL.md:231-232`).
- **Exit 0 is geen bewijs.** Het bewijs van een build is de regel "Build completed successfully" plus verse artefacten (`.claude/skills/implement-next-task/SKILL.md:194-195`, `build.py:3537-3544`).
- **Een statusbericht citeert de werkelijkheid** (nieuw sinds 2026-11-15). Een bericht dat "committed", "pushed" of "build started" meldt, citeert de uitvoer van `git rev-parse --short HEAD` of de eerste regel van het buildlog, genomen nadat het commando terugkwam, in dezelfde aanroep; nooit vanuit het plan (`CLAUDE.md:28`).

### 7.3 De build: één baan, vier rijstroken

`build.bat` en `./build.sh` zijn de enige toegestane entrypoints. `python build.py`, `python flash_esp.py` en een directe `pio run` zijn verboden: een verkeerde host-Python geeft een liegende exit 0, en `pio` omzeilt de lock (`CLAUDE.md:116`). `build.bat` accepteert alleen Python 3.10 tot en met 3.13 en bootstrapt anders een portable 3.12.10 (`build.bat:17`, `build.bat:102-112`).

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  AH["assert-head.sh<br/>HEAD is the announced hash"]:::gate
  W["build.bat / build.sh<br/>venv + toolchain"]:::agent
  S["Submodule check<br/>OpenTherm, SimpleTelnet"]:::gate
  L["Machine-wide lock<br/>build.lock, wait 120 min"]:::gate
  V["Stamp githash<br/>version.h, version.hash"]:::store
  SB["Safeboot build<br/>must fit its partition"]:::gate
  FW["esp32-combo firmware<br/>+ filesystem, max 4 jobs"]:::agent
  SZ["App size check<br/>WARN 95 pct, FAIL 98 pct of app0"]:::gate
  RTC["RTC layout check<br/>ADR-239"]:::gate
  AV["App version check<br/>image carries own semver"]:::gate
  OUT["flash zip, .ino.bin,<br/>.littlefs.bin, .elf"]:::ship
  AR["Archive outside repo<br/>OTGW-build-archive"]:::store
  E0["exit 1<br/>before the build"]:::stop
  E3["exit 3"]:::stop
  E4["exit 4"]:::stop
  E1["exit 1"]:::stop

  AH --> W --> S --> L --> V --> SB --> FW --> SZ --> RTC --> AV --> OUT --> AR
  AH -->|"HEAD moved"| E0
  L -->|deadline| E3
  SB -->|"too large"| E1
  SZ -->|"above 98 pct"| E1
  RTC -->|violation| E1
  AV -->|mismatch| E4
```

| Eigenschap | Waarde | Handhaving | Bron |
|---|---|---|---|
| Gelijktijdige builds | Eén per machine, over alle sessies en worktrees | Script: lockbestand met exclusief aanmaken; een tweede build wacht en toont de houder; een lock van een dode pid wordt overgenomen | `CLAUDE.md:117`, `build.py:3258-3295` |
| Wachttijd op de lock | Standaard 120 minuten; `OTGW_BUILD_LOCK_WAIT=0` weigert direct | Script, exit 3 | `build.py:3268-3271`, `build.py:3293-3295`, `docs/guides/agent-build-and-bench.md:7` |
| Compilerjobs | Hoogstens 4; `OTGW_BUILD_JOBS` mag alleen verlagen | Script (`pio_jobs()`) | `build.py:2565-2583` |
| Target op `dev` | Alleen `esp32-combo`, ook bij `HAS_*`-, platform- of `platformio.ini`-wijzigingen (directive 2026-10-29) | Conventie; `esp32-combo` is wel de default van `build.py` | `CLAUDE.md:117`, `build.py:3083-3087` |
| Vooraf | Rebase op `origin/dev`; build aankondigen bij de coördinator, bij start en einde | Conventie | `CLAUDE.md:117`, `docs/guides/agent-build-and-bench.md:7` |
| Head-check (nieuw, 2026-11-26, TASK-3095) | Vlak vóór BUILD START `scripts/assert-head.sh <aangekondigde hash>` in de worktree waaruit gebouwd wordt. Beide kanten gaan door `rev-parse`, dus een hash van 7 en een van 9 tekens van dezelfde commit zijn gelijk | Script, exit 1 met beide volledige hashes; het aanroepen zelf is conventie | `scripts/assert-head.sh:1-10`, `docs/guides/agent-build-and-bench.md:7` |
| App-groottecheck (nieuw, 2026-11-16, TASK-1993) | Na het kopiëren van de app-image meet `scripts/check_app_size.py` haar tegen het slot `app0` (0x230000 = 2.293.760 bytes): WARN boven 95 %, FAIL boven 98 %. PlatformIO zelf faalt pas bij 100 % | Script: FAIL geeft exit 1 en stopt de build. Niet in CI, want daar draait `pio run` direct | `scripts/check_app_size.py:1-39`, `build.py:98`, `build.py:2678-2685`, `.github/workflows/build.yml:73-74` |
| RTC-layoutcheck | Geen `RTC_NOINIT`-record in de bytes die de safeboot-updater overschrijft (ADR-239) | Script, exit 1 | `build.py:2704-2711` |
| App-versiecheck | De app-image draagt exact de semver die deze build stempelde | Script, exit 4 | `build.py:715-740`, `build.py:3469-3471` |
| Buildlog | `build/logs/build-<stempel>.log`, gekopieerd naar `build/logs/latest.log` | Script | `build.py:3327-3330`, `docs/guides/agent-build-and-bench.md:25-34` |
| Artefacten | `build/OTGW-firmware-esp32-combo-<semver>+<githash>-flash.zip` plus `.ino.bin`, `.littlefs.bin`, merged images en `.elf` | Script | `docs/guides/agent-build-and-bench.md:36-47` |
| Inhoud van de flash-zip (gewijzigd 2026-11-19, TASK-2917) | Naast `otgw_capture.py` nu ook de `scripts/*.py` die dat script importeert; `build.py` leidt ze af uit de imports | Script | `build.py:1224-1235` |

De partitietabel op HEAD is ongewijzigd: `app0` 0x230000 en LittleFS 0xC0000 (`partitions_otgw_esp32.csv:21-22`). ADR-298 (Accepted, 2026-11-26) besluit tot een grotere app-partitie met een eenmalige USB-migratie; de bijbehorende wachters in het flashgereedschap staan in §7.5.

### 7.4 Git-hooks en versiebeleid: één tag per firmwarecommit

Testers herkennen hun build aan `_VERSION_PRERELEASE` en vergelijken twee builds A/B. Meerdere fixes onder één tag vernietigt dat signaal, daarom is de bump mechanisch afgedwongen (`docs/guides/versioning-policy.md:5`). De map `.githooks/` telt vier hooks: `pre-commit`, `commit-msg`, `pre-push` (nieuw sinds 2026-11-15) en `post-checkout`, dat niets weigert maar een nieuwe worktree van submodules voorziet (`.githooks/post-checkout:1-11`).

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3

  GC["git commit"]:::agent
  subgraph PC["pre-commit"]
    P1["1 Bump check<br/>firmware path needs a new tag"]:::gate
    P1B["1b Task id check<br/>staged file shares no id"]:::gate
    P2["2 + 3 adr-kit checks<br/>off by default"]:::ext
  end
  subgraph CM["commit-msg"]
    C1["1 TASK-NNN or exemption tag"]:::gate
    C1B["1b Subject time check<br/>docs adr and docs skill"]:::gate
    C2["2 Task file tracked or staged"]:::gate
  end
  GP["git push"]:::agent
  PP["pre-push<br/>task id not taken on origin/dev"]:::gate
  OD["origin/dev"]:::store
  R1["exit 1<br/>commit refused"]:::stop
  R2["exit 1<br/>push refused"]:::stop

  GC --> P1 --> P1B --> P2 --> C1 --> C1B --> C2 --> GP --> PP --> OD
  P1 -.-> R1
  P1B -.-> R1
  C1 -.-> R1
  C1B -.-> R1
  C2 -.-> R1
  PP -.-> R2
```

| Hook | Controle | Weigert wanneer | Omzeilvariabele | Bron |
|---|---|---|---|---|
| `pre-commit` 1 | Bump | Een gestaged pad onder `src/OTGW-firmware/` (behalve `version.h`) of `src/libraries/` zonder een plus- en een minregel op `_VERSION_PRERELEASE` | `OTGW_BUMP_HOOK_DISABLE=1` | `.githooks/pre-commit:16-41` |
| `pre-commit` 1b (nieuw, 2026-11-25, TASK-3042) | Uniek taak-id | Een gestaged bestand onder `backlog/` deelt zijn id met een ander taakbestand; de `backlog` CLI weigert zo'n id als dubbelzinnig | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/pre-commit:43-58`, `scripts/check_backlog_task_ids.py:1-12` |
| `pre-commit` 2 en 3 | adr-kit: `adr-judge` en `adr-suggest` | Standaard uit sinds 2026-05-31 | `ADR_KIT_HOOK_DISABLE`, `ADR_KIT_SUGGEST_DISABLE` (default 1) | `.githooks/pre-commit:67-70`, `.githooks/pre-commit:121-124` |
| `commit-msg` 1 | Taakverwijzing | Een commit die `src/OTGW-firmware/`, `src/libraries/`, `docs/` of `backlog/` raakt zonder `TASK-NNN`, `[no-task]` of een van de vier `chore(...)`-voorvoegsels | `OTGW_TASK_HOOK_DISABLE=1` | `.githooks/commit-msg:39-83` |
| `commit-msg` 1b (nieuw, 2026-11-26, TASK-3098) | Tijd in het onderwerp | Een onderwerp dat met `docs(adr)` of `docs(skill)` begint, "Robert" of "Accepted" noemt en een tijd draagt die later is dan de auteursdatum van de commit | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/commit-msg:85-101`, `scripts/check_commit_subject_time.py:1-11`, `:19-21` |
| `commit-msg` 2 | Taakbestand | Een `TASK-NNN` waarvoor geen taakbestand getrackt of gestaged is in `backlog/tasks`, `backlog/archive/tasks` of `backlog/completed`. De weigertekst noemt sinds TASK-3095 beide uitwegen in één regel | `OTGW_TASK_HOOK_DISABLE=1` | `.githooks/commit-msg:103-139` |
| `pre-push` (nieuw, 2026-11-26, TASK-3096) | Taak-id tegen `origin/dev` | Een taakbestand dat de push toevoegt gebruikt een id dat `origin/dev` al onder een andere bestandsnaam heeft. Aanleiding: twee worktrees kiezen hetzelfde volgende id, en een rebase draait de pre-commit-hook niet. Is `origin/dev` niet gefetcht, dan waarschuwt de hook alleen | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/pre-push:1-23`, `scripts/check_backlog_task_ids.py:14-18`, `:86-115` |

De tijdcontrole van `commit-msg` 1b hoort bij de regel van 2026-11-26 dat een tijd, datum of getal dat aan Robert of Sergeant D wordt toegeschreven letterlijk geciteerd wordt, met de tijd uit een read-back of uit `date` (`.claude/rules/discord.md:33-39`); de hook dekt daarvan alleen het commit-onderwerp.

| Onderwerp | Regel | Handhaving | Bron |
|---|---|---|---|
| Wanneer bumpen | Elke commit die `src/OTGW-firmware/**` (behalve `version.h`) of `src/libraries/**` raakt | `.githooks/pre-commit` 1 | `docs/guides/versioning-policy.md:7-10`, `CLAUDE.md:24` |
| Wanneer niet | `*.md`, `docs/**`, `backlog/**`, `.claude/**`, `scripts/**`, `bin/**`, `.githooks/**`, top-level `.py`/`.sh`/`.bat` | De hook triggert alleen op de firmwarepaden | `docs/guides/versioning-policy.md:12-16` |
| Hoe | `bin/bump-prerelease.sh`: `woord.N` wordt `woord.N+1`, alle versiebanners worden gesynchroniseerd en gestaged; nooit `--git` | Script; niet met de hand alleen `version.h` en `version.hash` stagen | `bin/bump-prerelease.sh:10-33`, `docs/guides/versioning-policy.md:25-30`, `CLAUDE.md:172` |
| Woordwissel (alpha naar beta) | Niet met het bump-script; `autoinc-semver.py --prerelease beta.1 --update-all` | Conventie | `.claude/skills/beta-release-2x/SKILL.md:173-181` |
| Build-stempel | `build.py` schrijft bij elke build githash, datum en buildnummer in `version.h` en `data/version.hash`. Dat is geen bump: terugzetten met `git checkout --` | Conventie; `discord-post-build.sh` sluit beide bestanden uit van zijn dirty-check | `build.py:663-693`, `CLAUDE.md:172`, `scripts/discord-post-build.sh:82-83` |
| Hooks actief | `git config core.hooksPath .githooks`; een SessionStart-hook zet het als het ontbreekt | Hook | `CLAUDE.md:24`, `.claude/settings.json:37` |
| Stand op de peildatum | `_VERSION_PRERELEASE` `beta.503`, `_SEMVER_FULL` `2.0.0-beta.503+57c9bf8`, build 8111 (was `beta.327`) | n.v.t. | `src/OTGW-firmware/version.h:8-16` |

Elke nieuwe poort heeft een eigen host-test in `tests/`: `test_app_size_check.py`, `test_assert_head.py`, `test_backlog_task_id_check.py`, `test_backlog_prepush_task_id.py`, `test_commit_subject_time.py`, `test_commit_msg_hook_text.py` en `test_beta_publish.py`; voor de tabelwachters van het USB-flashgereedschap kwamen `test_flash_otgw_bat_layout.py` en `test_flash_otgw_sh_update.py` erbij (`.githooks/README.md:30-34`, `.githooks/README.md:46`; bestandsnamen in `tests/`, geen van alle aanwezig op `e22c59e`).

### 7.5 De bench: alleen de bench-tester flasht, de NAS meet

Sinds de directive van 2026-11-11 flasht alleen `otgw-bench-tester`, over USB of OTA; hij beheert alle hardware-units, kiest de tests, legt het bewijs vast en vinkt de bench-AC's af (`CLAUDE.md:22`). De ontwikkelaar vraagt de run aan via de coördinator met githash, absoluut artefactpad en het te testen gedrag, en bij een bug de reproductie op de oude code. Hij bouwt in die worktree niet opnieuw tot de flash bevestigd is (`docs/guides/agent-build-and-bench.md:9`). Sinds 2026-11-21 lopen alle metingen tegen een unit als jobs op de NAS en niet meer op de laptop; de laptop doet builds, host-tests, USB-flashes en coördinatie (`docs/guides/agent-build-and-bench.md:135-140`).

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

  DEV -->|"githash, path, behaviour"| CO --> BT --> OF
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
| Route | Eerst WiFi-OTA; USB alleen als OTA niet kan, en dan `flash_otgw.bat --board esp32 --migrate --host <ip>` | `CLAUDE.md:119`, `docs/guides/agent-build-and-bench.md:77-81`, `:101-104` |
| Volgorde in `scripts/ota_flash.py` | Weigeren als alleen de safeboot-updater antwoordt, de images en de partitie-indeling controleren, settings lezen, `POST /safeboot`, app-upload naar de `/update` van de safeboot-updater, wachten tot 35 s na de eerste reactie van de nieuwe app, filesystem naar `/update?cmd=100`, settings vergelijken | `scripts/ota_flash.py:1-25`, `scripts/ota_flash.py:352-380`, `scripts/ota_flash.py:398-435` |
| Indelingscheck (nieuw, 2026-11-27, ADR-298-brug) | `check_layout()` leest `partition_layout` en `partition_layout_expected` uit `device/info` en weigert vóór er iets verstuurd is: een unit op een andere tabel dan de firmware verwacht, een app-image met een marker voor een andere tabel, of een filesystem-image van de verkeerde grootte. Oudere firmware zonder die velden: terugval op `LittleFSsize`; zonder velden gaat de run door | `scripts/ota_flash.py:164-226` |
| Wachters buiten `ota_flash.py` (nieuw, 2026-11-27, TASK-3128, TASK-2980) | De firmware meldt in `device/info` haar tabel en draagt de marker `otgw-layout=` in de image; de `/update`-pagina blokkeert een image voor een andere tabel. De firmware weigert een filesystem-OTA zonder `size=`, te groot of kleiner dan de LittleFS-partitie vóór `LittleFS.end()`. `flash_otgw.bat` en `flash_otgw.sh --update` lezen over USB de tabel van de unit en weigeren bij een andere indeling; `flash_esp.py` kan de tabel niet lezen en weigert app- of filesystem-images zonder partitietabel | `src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h:124-148`, `:684-705`, `src/OTGW-firmware/webui/update.html:353-355`, `:668-669`, `flash_otgw.bat:460-488`, `flash_otgw.sh:449-463`, `flash_esp.py:584-603` |
| `flash_otgw.sh --update` (nieuw, 2026-11-19, TASK-2028) | Ook op Linux en macOS een USB-update zonder erase, met `--app` en `--fs`, zoals `flash_otgw.bat` | `flash_otgw.sh:103`, `flash_otgw.sh:162-169` |
| Overige weigeringen van het script | Exit 3 als alleen de safeboot-updater antwoordt (er wordt niets geflasht), weigering vooraf bij een ontbrekende of lege image, exit 2 als de settings na afloop verschillen | `scripts/ota_flash.py:37-39`, `scripts/ota_flash.py:126-134`, `scripts/ota_flash.py:407-411`, `scripts/ota_flash.py:431-435` |
| Controle | Het apparaat meldt de githash van de build; daarna `scripts/bench_check.py` of zelfgekozen tests, met een transcript als bewijs | `docs/guides/agent-build-and-bench.md:9`, `docs/guides/bench-check.md:3-15` |
| Verboden | Een merged image over WiFi; `--update --fs` over USB; PIC-firmware over WiFi via OTmonitor | `docs/guides/agent-build-and-bench.md:100`, `docs/guides/agent-build-and-bench.md:104`, `CLAUDE.md:119` |
| Benchunits | De Classic-benchunit met PIC draagt de beta-soak; daarnaast is er een OT-Direct-benchunit; beide staan op de bench-broker. Taaknotities noemen sinds eind november ook een unit op een ander adres, volgens een notitie van de bench-tester een OTGW32 zonder PSRAM; of dat een extra unit is of de OT-Direct-benchunit op een nieuw adres, staat niet in de repo (S11.18). Adressen laat dit document weg. Het overzicht van adressen en poorten staat volgens de tweede-machinegids in het sessiegeheugen van de werkplek (zie S7.19) | `.claude/skills/beta-release-2x/SKILL.md:55-57`, `docs/guides/agent-build-and-bench.md:176-177`, `tools/bench/ot-boiler-sim/README.md:93`, `backlog/tasks/task-3138*.md:3`, `backlog/tasks/task-3122*.md:41` (de volledige bestandsnamen bevatten adresdelen), `docs/guides/second-machine-setup.md:42-46` |

De NAS-bench (nieuw sinds 2026-11-21, TASK-2985, TASK-2986, TASK-2990). De tools staan in `scripts/nas-bench/` en worden naar de NAS gekopieerd; daar draait Python 3.8, dus alleen de standaardbibliotheek (`docs/guides/agent-build-and-bench.md:142-144`).

| Onderdeel | Wat het doet | Regel of weigering | Bron |
|---|---|---|---|
| `bench.sh start <run> <ip> <min> <job>...` | Start een run die een herstart van de laptop overleeft, met jobs `tel` (telnetlogger), `info:<s>`, `health:<s>`, `snap:<s>` (REST-pollers) en `mqtt:<topic>` | Eén telnetlogger per unit: een tweede lopende run op hetzelfde adres wordt geweigerd (exit 2) | `scripts/nas-bench/bench.sh:1-33`, `docs/guides/agent-build-and-bench.md:146-166` |
| Soaks en reruns | Beta-soak en A/B-armen zijn `bench.sh`-runs, met minstens een `info:10`-poller | Tijdens een heapmeting is niets anders met de unit verbonden; de controle daarvan gaat in de notities van de run | `docs/guides/agent-build-and-bench.md:167-172` |
| Meetdiscipline bij A/B-armen | Elke arm begint met een verse boot, die de `hd_dip_*`-momentopname terugzet; `hd_min_free_heap` is het laagterecord sinds de boot en is niet terug te zetten | Wie A/B-runs over 2026-11-21 heen vergelijkt, noemt de broker: vóór die datum gebruikten de benchunits een andere broker, en een andere broker geeft andere ACK-tijden | `docs/guides/agent-build-and-bench.md:169-171`, `docs/guides/agent-build-and-bench.md:186-188` |
| Bench-broker `otgw-bench-mqtt` | Een eigen MQTT-broker op de NAS voor de bench-units, zodat hun retained discovery- en testtopics buiten de productie-Home Assistant blijven. De `mqtt`-job volgt de broker die de unit zelf gebruikt (`mqttcfg.py` leest hem uit `/settings.ini`) | Het wachtwoord gaat via een tijdelijk bestand dat `bench.sh` direct na de start verwijdert | `docs/guides/agent-build-and-bench.md:173-188`, `scripts/nas-bench/bench.sh:22-29` |
| `uicheck.sh <run> <unit-ip> ui/<script>.mjs` | Draait één CDP-script per run in een vastgepind Chromium-image; uitvoer `facts.json`, screenshots en logs | Geen headless Chrome tegen de units vanaf de laptop; IP, hostnaam en MAC worden vóór elke screenshot uit de DOM gehaald | `docs/guides/agent-build-and-bench.md:190-203` |
| Analysehulpjes (nieuw, 2026-11-21 tot 2026-11-25) | `satduty.py` toetst de PWM-duty in SATTICK-regels, `count_flips.py` telt de wissels tussen PWM en continu per vlam, `check_pid_formulas.py` controleert de afronding van kp, ki, kd en de PID-uitvoer op `sat/status`-samples, `satcount.py` telt de SAT-topics na een commando en `mqttrtt.py` meet de rondgang van een MQTT-commando tot de bijbehorende state. Daarnaast staan er 18 CDP-scripts in `scripts/nas-bench/ui/` | `mqttrtt.py` gebruikt één verbinding en één klok voor beide kanten. Een commando timen met `docker run mosquitto_pub` mag niet: de containerstart kost ongeveer een minuut | `scripts/nas-bench/satduty.py:2`, `scripts/nas-bench/count_flips.py:2`, `scripts/nas-bench/check_pid_formulas.py:2`, `scripts/nas-bench/satcount.py:1`, `scripts/nas-bench/mqttrtt.py:2-6`, `docs/guides/agent-build-and-bench.md:212-219` |
| Bewijs | Een afgeronde run krijgt `SHA256SUMS` en gaat als tar naar de map `OTGW-field-data`, buiten de repo | Conventie | `docs/guides/agent-build-and-bench.md:205-210` |
| Soak-preflight (nieuw, 2026-11-26, TASK-3094) | Vóór de soakklok start meldt de unit `mqttconnected=true` tegen een broker van de bench | Minstens 99 % van de health-samples moet `mqttconnected` true tonen, anders faalt de soak. Aanleiding: de nachtsoak van 25 op 26 november had 0 van 247 samples verbonden | `docs/guides/agent-build-and-bench.md:120-125`, `.claude/skills/beta-release-2x/SKILL.md:227-230` |

**REST-grens meten** (nieuw 2026-11-26, TASK-3091). `scripts/loadtest_sweep.py --restcap` houdt de aangeboden last vast en zet per arm de REST-grens via de runtime-override `restcap` van een prerelease-build (standaard 2 tot 8). Per herhaling legt het 503's, latentie, de heaptellers van het apparaat en het overleven van MQTT en WS vast. De arm met N=2 loopt tussen alle andere armen door en er is een controle-arm zonder last, zodat langzame drift niet aan een N wordt toegeschreven. Een reboot, een heapbodem of een grens die niet terugleest beëindigt de arm; aan het eind gaat de grens terug naar 2. Op een stabiele build faalt het teruglezen van de grens (`scripts/loadtest_sweep.py:35-50`). ADR-300 noemt de beslisregel van TASK-3091 als referentie (`docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:298`).

Er gelden sinds 2026-11-25 drie soakniveaus: 15 minuten per taak op de bench, 60 minuten op de releasebuild van een publieke beta, en een lange run van meer dan 24 uur vóór de stabiele release (`.claude/skills/beta-release-2x/SKILL.md:59-62`, `.claude/skills/release-2x/SKILL.md:58-63`).

Een definitiebestand voor `otgw-bench-tester` is niet gevonden in de repo; `.claude/agents/` bevat alleen `otgw-device-verify.md` (zie S7.10).

### 7.6 Push, zip en ledger

Na het OK van de bench-tester volgen push, zip-post, verslag en ledgerregel, in die volgorde (`docs/guides/agent-build-and-bench.md:9`). Een rebase vóór de push betekent een nieuwe build vanaf de gerebasede HEAD, omdat het postscript een zip weigert waarvan de githash niet HEAD is; de bench-tester flasht en controleert die zip opnieuw (`docs/guides/agent-build-and-bench.md:9`). De Discord-kant van deze stap (wie wat in welk kanaal zegt) staat in hoofdstuk 6; hier alleen het pijplijndeel.

| Onderdeel | Wat het doet | Bron |
|---|---|---|
| `.githooks/pre-push` (nieuw) | Controleert vóór de push de toegevoegde taakbestanden tegen `origin/dev` (§7.4) | `.githooks/pre-push:1-23` |
| `scripts/discord-post-build.sh` | Post de flash-zip via een webhook in #alpha-testing. Uploadt onder een naam met `_` omdat Discord de `+` laat vallen, en controleert de bijlagegrootte in het antwoord | `scripts/discord-post-build.sh:92-136` |
| `published-tags.txt`, `published-posts.tsv` | Machinebrede lijst van geposte tags en het postlogboek (tijd, tag, build, message-id, `-m`-tekst); de volgordecontrole loopt per core | `scripts/discord-post-build.sh:63-80`, `scripts/discord-post-build.sh:140-145` |
| Gedeelde build | Taken die tegelijk klaar zijn mogen één build delen; elk gedrag wordt apart gebencht en de `-m`-tekst noemt elke gedekte tag | `docs/guides/agent-build-and-bench.md:9`, `.claude/rules/discord.md:20` |
| Ledger | De coördinator houdt `.claude/alpha-build-ledger.local.md` bij (gitignored) en post het verslag in gewone taal | `.claude/rules/discord.md:21-22` |
| `scripts/alpha_ledger.py` | Bouwt de ledger opnieuw op uit de bump-commits op `origin/dev` plus de twee lokale bestanden; toont per tag gepost of gedekt | `scripts/alpha_ledger.py:1-17` |
| Lane afsluiten | `git fetch --prune`, met `git cherry origin/dev <branch>` bewijzen dat het werk geland is, lane-branch en worktree verwijderen | `CLAUDE.md:25`, `docs/guides/worktrees.md:15-21` |

### 7.7 CI op GitHub: vangnet, geen releasemechanisme

Het werk landt op `dev` door directe push, niet via een PR. Daarom draaien `build.yml` en `evaluate.yml` sinds TASK-1626 (2026-11-05) ook op een push naar `dev` (`.github/workflows/build.yml:18-27`, `.github/workflows/evaluate.yml:12-15`). CI publiceert niets: de 2.x-builds en -assets komen van de werkplek (`CLAUDE.md:166`). De map `.github/workflows/` telt acht workflows; nieuw sinds 2026-11-15 is `webui-chrome-leak.yml`.

| Workflow | Push naar `dev` | Pull request | Overig | Wat het doet | Bron |
|---|---|---|---|---|---|
| `build.yml` | Ja, behalve docs-only (`docs/**`, `backlog/**`, `.claude/**`, `**/*.md`) | Ja, naar `dev`, `1.4.*`, `1.5.*`, `feature-dev-*`, `release/**` | | Compileert alleen `esp32-combo` (TASK-1929, 2026-11-14: "Just build combo.") | `.github/workflows/build.yml:6-27`, `.github/workflows/build.yml:37` |
| `evaluate.yml` | Ja, altijd | Ja, dezelfde branches | | `evaluate.py --quick` | `.github/workflows/evaluate.yml:3-15`, `.github/workflows/evaluate.yml:31-34` |
| `adr-governance.yml` | Ja, bij wijzigingen in `docs/adr/**` of de governance-scripts | Ja, idem | | Lint en index-check van de ADR's, plus `tests/test_adr_governance.py` | `.github/workflows/adr-governance.yml:11-33`, `.github/workflows/adr-governance.yml:53-60` |
| `claude-code-review.yml` | Nee | Ja, niet op forks | | Claude-review op de PR | `.github/workflows/claude-code-review.yml:3-20` |
| `claude.yml` | Nee | Via commentaar of review | `@claude` in een nieuw of toegewezen issue, of in issue-, PR- of reviewcommentaar | Claude Code op verzoek | `.github/workflows/claude.yml:3-19` |
| `dependency-scan.yml` | Nee | Ja, bij `platformio.ini` | Wekelijks, maandag 06:00 UTC, en handmatig | Niet-blokkerende scan | `.github/workflows/dependency-scan.yml:3-28` |
| `trigger-copilot-agent.yml` | Nee | Nee | Handmatig | Maakt een issue voor de Copilot coding agent | `.github/workflows/trigger-copilot-agent.yml:3-30` |
| `webui-chrome-leak.yml` (nieuw, 2026-11-16, TASK-1744) | Nee | Nee | Alleen handmatig, op een op te geven ref | Draait twee web-UI-tests onder Node 22 en faalt als er daarna meer Chrome-processen leven dan ervoor | `.github/workflows/webui-chrome-leak.yml:1-12`, `.github/workflows/webui-chrome-leak.yml:26-29`, `.github/workflows/webui-chrome-leak.yml:35-56` |

Wat CI automatisch aan tests draait, is beperkt. Bij een push of PR lopen de compilatie, `evaluate.py --quick` en, alleen als ADR-bestanden wijzigen, `tests/test_adr_governance.py` (`.github/workflows/adr-governance.yml:60`). De overige Python-tests, de web-UI-tests en de host-harnassen draaien buiten CI met `python scripts/run_tests.py`; hoofdstuk 12 geeft de aantallen (`scripts/run_tests.py:8-13`, `CLAUDE.md:26`). Twee lokale poorten ontbreken in CI: `pio run` loopt daar direct, buiten de machine-lock en zonder de app-grootte- en RTC-check van `build.py` (`.github/workflows/build.yml:73-74`, `build.py:2678-2685`, `build.py:2704-2711`). CI initialiseert alleen de submodules OpenTherm en SimpleTelnet (`.github/workflows/build.yml:43-50`).

De host-harnassen in `test/host` bouwen sinds TASK-3020 (2026-11-21) ook met g++ of clang++ op een andere host dan Windows, voorlopig alleen met `--host-gxx` of `OTGW_HOST_GXX=1`, tot de run op de NAS voor alle harnassen groen is; de eerste NAS-baseline in het image `otgw-bench-py312-gxx` had 62 falende bestanden (`scripts/run_tests.py:192-193`, `scripts/run_tests.py:206-215`, `backlog/tasks/task-3020 - Host-tests-make-the-C-test-harnesses-build-and-pass-with-g-musl-Alpine-so-the-NAS-full-suite-runs-them.md:22`). Wat er gebeurt als CI rood wordt op een al gepushte commit (wie het ziet, wie terugdraait) is niet gevonden in de repo.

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

  G1["Bench OK<br/>+ post script"]:::gate
  G2["Standing permission<br/>1 per 3 h, 07:00-22:00<br/>60 min soak"]:::gate
  G3["Gate TASK-1740<br/>per-action yes, 3 checkpoints"]:::stop
  G4["Per-action yes<br/>skill in 1.x worktree"]:::stop

  DEV --> G1 --> A
  DEV --> G2 --> B
  DEV -->|"ff-only to tested commit"| R2
  R2 --> G3 --> S
  R2 -.->|"docs by cherry-pick -x"| DEV
  L1 --> G4 --> O
  L1 -->|"release flow only"| MAIN
```

| Product | Lijn en tag | Skill | Wie start | Poorten | Kanaal | Bron |
|---|---|---|---|---|---|---|
| Alpha-zip | `dev`, elke `2.0.0-beta.N`-bump van een firmwaretaak | skillstap 9 van `/implement-next-task` | De pushende sessie | Bench-OK, weigeringen van het postscript | #alpha-testing (webhook) | `.claude/skills/beta-release-2x/SKILL.md:53-55`, `.claude/rules/discord.md:18-22` |
| Publieke 2.x-beta | `dev`, annotated tag `v2.0.0-beta.N`, GitHub-prerelease met `--latest=false` | `/beta-release-2x`, publicatiestappen ook via `scripts/beta_publish.py` | De coördinator zelf, op staande toestemming (Robert, 2026-11-14) | Hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00 (gewijzigd 2026-11-27); 60 minuten soak op de Classic-benchunit met MQTT verbonden, geen soak-waiver; draft eerst | GitHub Releases, #beta-testing | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:49-58`, `.claude/skills/beta-release-2x/SKILL.md:69-82`, `.claude/skills/beta-release-2x/SKILL.md:379-381` |
| Stabiele 2.x | `release/2.x`, tag `v<v>` | `/release-2x` (`disable-model-invocation: true`) | Robert, met een ja per actie via DM | Drie checkpoints; lange run van meer dan 24 uur op de finale kandidaat, captureruns op Windows, Linux en macOS; push- en buildfreeze; bench minimaal 30 minuten | GitHub Releases, #nederlandse-ondersteuning, #english-support, #beta-testing | `.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/release-2x/SKILL.md:43-73`, `.claude/skills/release-2x/SKILL.md:165-171`, `.claude/skills/release-2x/SKILL.md:205-216` |
| 1.x beta en stabiel | `otgw-1.x.x`, stabiel naar `main` | `/beta-prerelease`, `/release` (in de `dev`-tree alleen doorverwijzingen) | Robert | De gezaghebbende skill staat in de `otgw-1.x.x`-worktree; nooit vanuit `dev` | Volgens de 1.x-skill (buiten deze checkout) | `CLAUDE.md:162`, `.claude/skills/release/SKILL.md:25-38`, `.claude/skills/beta-prerelease/SKILL.md:33-36` |

Stand van de lijnen op de peildatum:

- **Alpha en beta.** 171 bump-commits en 19 publieke beta-tags sinds 2026-11-15; de nieuwste tag is `v2.0.0-beta.503` van 2026-11-28 (hoofdstuk 12; `git for-each-ref refs/tags`).
- **Stabiele 2.x: nog niet uitgebracht.** Er bestaat geen tag `v2.0.0` en geen branch `release/2.x` (`git branch -a`, `git tag`); `/release-2x` is dus nog nooit gedraaid. De poort is sinds 2026-11-16 TASK-1740 (`docs/process/directive-changelog.md:30`). Die taak staat op To Do; open zijn onder meer de soak van de release-kandidaat op de bench-units, het akkoord van Robert en de poorten van TASK-1544 (`backlog/tasks/task-1740 - 2.0.0-stable-release-with-SAT-still-experimental-readiness-gate-Robert-2026-11-08-replaces-the-4-Nov-TASK-1412-gate-for-stable.md:6`, `task-1740:26-30`).
- **`release/2.x`** krijgt straks alleen een fast-forward naar een geteste `dev`-commit, cherry-picks, de productie-commit en doc-fixes (`.claude/skills/release-2x/SKILL.md:33-36`). Het wordt nooit geforce-pusht en nooit als geheel teruggemerged naar `dev`, omdat de productie-commit `_VERSION_PRERELEASE` uitcommentarieert; de release-docs gaan per cherry-pick terug (`CLAUDE.md:152`, `.claude/skills/release-2x/SKILL.md:222-229`).
- **Wijzigingen in de stabiele flow sinds 2026-11-15.** Een optionele droogloop (Phase 3b): de productie-commit lokaal bouwen en benchen vóór Roberts akkoord, en daarna exact die commit publiceren met een sha256-vergelijking (`.claude/skills/release-2x/SKILL.md:141-147`). `CONTRIBUTORS.md` wordt bij elke publieke stabiele release bijgewerkt (`.claude/skills/release-2x/SKILL.md:106`). Hoeveel units de lange run moet omvatten is een open vraag aan Robert; tot zijn antwoord geldt een soak van 24 uur op een Classic met S3 Mini (`.claude/skills/release-2x/SKILL.md:58-63`).
- **Geen losse images meer als release-asset** (gewijzigd 2026-11-27, TASK-3116). Een 2.x-release uploadt de flash-zip, de merged image, de `.elf`, de safeboot-image en `SHA256SUMS`; de losse `.ino.bin` en `.littlefs.bin` blijven in de zip. Reden: een oud 1.x-flashgereedschap pakt zulke assets op naam op en schrijft ze naar een ESP8266 (`.claude/skills/beta-release-2x/SKILL.md:244-250`, `.claude/skills/release-2x/SKILL.md:183-186`, `scripts/beta_publish.py:137-156`).
- **`main`** is altijd de laatste publieke release en blijft de stabiele 1.x-lijn tot 1.x end-of-life is. Elke push vraagt een bevestiging per keer; force-push naar `main` is verboden (`CLAUDE.md:150-152`). De nieuwste 1.x-tag is `v1.7.10` van 2026-11-20 (`git for-each-ref refs/tags`).
- **1.x en CI.** De 1.x-beta's worden door CI gebouwd met `beta-prerelease.yml`; dat workflowbestand staat niet in deze `dev`-checkout (`.claude/skills/beta-release-2x/SKILL.md:26`).
- **Documentatie.** `/update-docs-2x` draait los of in release-mode vanuit beide 2.x-skills en levert dan een bestandslijst zonder commit; `/update-docs` hoort bij 1.x (`CLAUDE.md:164`, `.claude/skills/beta-release-2x/SKILL.md:167-169`, `.claude/skills/update-docs-2x/SKILL.md:297`). Haar OTGW32-controles lopen achter op de regel van 2026-11-27 (S7.23).
- **De OTGW32 in releaseteksten** (gewijzigd 2026-11-27). De notes noemen de twee ondersteunde hardwareconfiguraties bij naam; een Discord-aankondiging van de hardwarelancering blijft uit tot Robert dat zegt (`.claude/skills/beta-release-2x/SKILL.md:40-43`, `.claude/skills/beta-release-2x/SKILL.md:136-141`).

### 7.9 Het beta-ritme als tijdlijn

De regel die nu geldt (Robert, 2026-11-27): een publieke beta mag op elk moment tussen 07:00 en 22:00 gepubliceerd worden, hoogstens één per 3 uur, en alleen met een kandidaat die zijn soak van 60 minuten heeft afgerond; een venster zonder gesoakte kandidaat vervalt. T is de publicatietijd (`.claude/skills/beta-release-2x/SKILL.md:49-53`, `CLAUDE.md:18`). De soak draait op de release-build zelf, zodat het einde van de soak het publicatiemoment is, en er is geen `dev`-freeze: alleen de benchunit wordt vastgehouden, van de flash tot het oordeel (`.claude/skills/beta-release-2x/SKILL.md:83-88`, `.claude/skills/beta-release-2x/SKILL.md:103-106`). De reden voor 60 minuten is dat de run voorbij een uptime van 3600 seconden moet komen, omdat het uurblok in de firmware pas dan draait (`.claude/skills/beta-release-2x/SKILL.md:63-65`).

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
```

De tussenstappen van 2026-11-25 (vier dagslots, daarna uurslots) zijn vervangen door het 3-uursvenster (`.claude/skills/beta-release-2x/SKILL.md:49-51`, `docs/process/directive-changelog.md:40`).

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
  Note over CO: T - publish at once, by hand or beta_publish.py
  CO->>GH: Annotated tag on the release commit
  CO->>GH: Draft prerelease, 4 assets and SHA256SUMS, latest=false
  CO->>GH: Verify, publish, re-download and compare sha256
  CO->>DC: Note or zip in the alpha channel
  CM->>DC: Announcement in the beta channel, all changes since last post
  CM->>DC: One message per requester, SAT change post to the SAT designer
```

| Moment | Wat gebeurt er | Bron |
|---|---|---|
| Hele dag | De comms-sessie houdt het notes-concept en het Discord-concept na elke push actueel. `scripts/beta_changes_since.py` levert daarvoor een checklist van commits sinds de vorige beta-tag, in drie groepen (firmware, web-UI, rest); de notes zelf blijven handwerk (nieuw, 2026-11-27) | `.claude/skills/beta-release-2x/SKILL.md:89-90`, `scripts/beta_changes_since.py:1-11` |
| T-75 | Samenstellen: de notes, de CHANGELOG-rollover en de README samen met de nieuwste firmware die haar eigen bench haalde, als kandidaat-commit boven op `origin/dev` HEAD, meteen gepusht. Latere pushes landen in de volgende release | `.claude/skills/beta-release-2x/SKILL.md:91-93` |
| T-70 tot T-62 | Build van die commit, desnoods in een worktree op die commit | `.claude/skills/beta-release-2x/SKILL.md:94-95` |
| T-62 | Flash op de Classic-benchunit; deze flash start de soak van 60 minuten, die uiterlijk op T-2 eindigt. Elke nieuwe flash herstart de soak. Destructieve taakchecks lopen vóór de soak, niet-destructieve checks van 15 minuten tijdens de soak | `.claude/skills/beta-release-2x/SKILL.md:96-97`, `.claude/skills/beta-release-2x/SKILL.md:69-70`, `.claude/skills/beta-release-2x/SKILL.md:77-78` |
| Soakoordeel | Bootcount is flash plus 2, geen crashlog, heap niet dalend, minstens 99 % van de health-samples met MQTT verbonden | `.claude/skills/beta-release-2x/SKILL.md:55-57`, `.claude/skills/beta-release-2x/SKILL.md:224-230` |
| T | Tag op de release-commit (niet op HEAD), draft, verificatie, publicatie en posts. Geen rebuild: de gesoakte binary is de gepubliceerde binary | `.claude/skills/beta-release-2x/SKILL.md:98-100`, `.claude/skills/beta-release-2x/SKILL.md:387` |
| Kandidaat eerder klaar | Is de kandidaat al gebouwd en gesoakt, met de release-docs in de commit, dan volgt de publicatie op het eerste toegestane moment na de soak, zonder rebuild | `.claude/skills/beta-release-2x/SKILL.md:86-88` |
| Bij een fout | Publiceren zodra een soak van 60 minuten van de herstelde build klaar kan zijn. Hotfix-uitzondering: een publieke beta die units breekt of laat crashen mag zijn fix meteen krijgen | `.claude/skills/beta-release-2x/SKILL.md:101-102`, `.claude/skills/beta-release-2x/SKILL.md:71-72` |
| Na publicatie, #alpha-testing | Staat de tag al in de lokale post-ledger, dan draait het postscript niet en volgt alleen een notitie met de releaselink | `.claude/skills/beta-release-2x/SKILL.md:299-325` |
| Na publicatie, #beta-testing | Eén post per release met alle wijzigingen sinds de vorige aankondiging, gesplitst in genummerde delen onder de 2000 tekens; twee beta's binnen 3 uur mogen samen in één bericht, nieuwste link eerst (gewijzigd 2026-11-27) | `.claude/skills/beta-release-2x/SKILL.md:326-345` |
| Na publicatie, aandragers (nieuw, 2026-11-27) | De comms-sessie (BlueFlame) stuurt per persoon per release één kort bericht aan wie een taak aandroeg, op de plek waar die het vroeg | `.claude/skills/beta-release-2x/SKILL.md:360` |
| Na publicatie, Sergeant D (nieuw, 2026-11-27) | Eén post per beta in #dev-sat-mqtt: welke van zijn registerpunten in deze beta zitten, wat de firmware nu doet, wat wel en niet getest is. De notes krijgen daarvoor een SAT-blok; de entrynummers blijven buiten de publieke tekst | `.claude/skills/beta-release-2x/SKILL.md:361`, `.claude/skills/beta-release-2x/SKILL.md:153` |

**Release notes in gewone taal** (Robert, 2026-11-27). De notes beginnen met een korte kop van ongeveer 15 regels (wat deze beta is, voor wie, hoe je bijwerkt, wat niet getest is), dan "Which builds are in this beta", dan "What is new, in plain words": elke zichtbare toevoeging, wijziging en fix in één tot drie zinnen die een huiseigenaar begrijpt, met TASK-nummers alleen als afsluitende verwijzing en zonder functie-, bestands-, ADR- of protocolnamen. Interne wijzigingen staan in één regel met een telling; de testherkomst van oudere beta's gaat naar een bijlage (`.claude/skills/beta-release-2x/SKILL.md:136-146`, `docs/process/directive-changelog.md:33`). Als controle moet elk TASK-id uit `git log <vorige tag>..origin/dev` in de lijst in gewone taal of in de interne regel staan; de `#beta-testing`-post heeft dezelfde kruiscontrole tegen de CHANGELOG-sectie (`.claude/skills/beta-release-2x/SKILL.md:145-146`, `.claude/skills/beta-release-2x/SKILL.md:342`).

**`scripts/beta_publish.py`** (nieuw, 2026-11-25, TASK-3090) voert de publicatie van T in één commando uit. Het script post zelf niets op Discord (`scripts/beta_publish.py:1-22`).

| Stap | Wat het script doet | Weigert wanneer | Bron |
|---|---|---|---|
| 0 | Dry-run-poort | Een echte run zonder `--yes-publish`, of met minder dan twee geslaagde dry runs op verschillende beta's in de lokale ledger | `scripts/beta_publish.py:363-370` |
| 1 preflight | Tag is een beta, `gh` is ingelogd, de release-commit staat op `origin/dev` | De tag is geen `v<x>-beta.<n>`; `--latest` is meegegeven | `scripts/beta_publish.py:8`, `scripts/beta_publish.py:356-362` |
| 2 verdict | Leest het soakverdict | Geen PASS, minder dan 60 minuten, of een andere sha256 | `scripts/beta_publish.py:9`, `scripts/beta_publish.py:54`, `scripts/beta_publish.py:382-384` |
| 3 build files | Controleert de buildbestanden, de githash van de zip en de sha256 van de gesoakte app-image | Een ontbrekend of leeg bestand; de app-image is niet de gesoakte; een assetnaam die een 1.x-gereedschap zou oppakken | `scripts/beta_publish.py:386-407` |
| 4 body | Maakt de releasetekst | Een gedachtestreepje in de notes; boven 125.000 tekens wordt de tekst ingekort volgens de skill | `scripts/beta_publish.py:12`, `scripts/beta_publish.py:53`, `scripts/beta_publish.py:409-419` |
| Opties (nieuw 2026-11-26 en 2026-11-27, TASK-3090, TASK-3116) | `--build-commit X` publiceert een gesoakte fixbuild onder een docs-only release-commit; `--require-text` eist tekst in de definitieve body; `--append-body` voegt na het inkorten een alinea toe vóór de footer, en die alinea geldt zelf als verplichte tekst | Met `--build-commit`: de zip-githash is niet die commit, de commit is geen voorouder van de release-commit, of ertussen veranderde iets onder `src/`, `libraries/`, `build.py`, `platformio.ini` of in een script dat de build gebruikt (andere host-tools onder `scripts/` mogen wijzigen). Verder: een ontbrekende verplichte tekst of een gedachtestreepje in de toegevoegde tekst. Zonder `--build-commit` noemt het docstring een docs-only release-commit bovenop de kandidaat "the normal slot release" (zie S7.5) | `scripts/beta_publish.py:28-32`, `scripts/beta_publish.py:198-229`, `scripts/beta_publish.py:290-293`, `scripts/beta_publish.py:538-545` |
| 5 tot 7 | Tag op de release-commit, `SHA256SUMS` in een scratchmap, draft met `--prerelease --latest=false`, namen en groottes vergelijken | Een bestaande tag die elders naar wijst; een scratchmap binnen de buildmap | `scripts/beta_publish.py:13-15`, `scripts/beta_publish.py:421-440` |
| 8 en 9 | Publiceren en elk asset opnieuw downloaden en op sha256 vergelijken (alleen in een echte run) | Een gedownload asset wijkt af | `scripts/beta_publish.py:16-17`, `scripts/beta_publish.py:500-509` |
| 10 report | Print wat de coördinator en de comms-sessie moeten posten | n.v.t. | `scripts/beta_publish.py:514-526` |

Een weigering geeft exit 2 met de regel `REFUSED:` (`scripts/beta_publish.py:555-559`). De eerste beta die het script publiceerde was `beta.451`, op 2026-11-26 (`backlog/tasks/task-3090 - Beta-release-script-scripts-beta_publish.py-verify-soaked-sha256-tag-draft-publish-re-download-check.md:45`). De skill zelf beschrijft in Phase 4 en 5 nog alleen de handmatige route (zie S7.17).

Releases zijn immutable: eerst een draft, assets controleren, dan publiceren; een verwijderde release verbrandt de tagnaam (`.claude/skills/beta-release-2x/SKILL.md:379-380`). Na een bewerking van een draft krijgt die een nieuwe `untagged`-URL; publiceren gaat dan via het release-id met een expliciete tag en doelcommit (gewijzigd 2026-11-20; `.claude/skills/beta-release-2x/SKILL.md:273-283`). Hoe de coördinator het moment T-75 bewaakt, is niet gevonden in de repo; een taaknotitie noemt een "compose reminder" die bij een herstart verloren ging (`backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md:21`).

### 7.10 Timingregels en waar state leeft

| Regel | Waarde | Sinds | Handhaving | Bron |
|---|---|---|---|---|
| Tijd tussen twee builds zolang er werk landt | Hoogstens 3 uur | 2026-10-30 | Conventie | `docs/guides/agent-build-and-bench.md:9` |
| Publieke beta | Hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00 (was: één per 12 uur, om 08:00 of 20:00) | 2026-11-27 | Conventie | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:49-52` |
| Taak-soak | 15 minuten per taak op de bench | 2026-11-25 | Conventie | `.claude/skills/beta-release-2x/SKILL.md:59-60` |
| Beta-soak | 60 minuten op de Classic-benchunit op de release-build (was 8 uur tot 2026-11-03), geen waiver | 2026-11-03 | Review van het benchbewijs; `beta_publish.py` eist `soak_minutes` van minstens 60 | `.claude/skills/beta-release-2x/SKILL.md:55-58`, `scripts/beta_publish.py:54` |
| MQTT tijdens een soak | Minstens 99 % van de health-samples verbonden | 2026-11-26 | Review van het benchbewijs | `docs/guides/agent-build-and-bench.md:120-122` |
| Stabiele soak | Lange run van meer dan 24 uur; bench na de build minimaal 30 minuten | 2026-11-25 | Checkpoint 1 | `.claude/skills/release-2x/SKILL.md:58-63`, `.claude/skills/release-2x/SKILL.md:171` |
| App-bevestiging na OTA | 30 s in de firmware; `ota_flash.py` wacht 35 s | n.v.t. | Script | `src/OTGW-firmware/OTGW-firmware.ino:1207-1212`, `scripts/ota_flash.py:60-63` |
| Lock-wachttijd | 120 minuten | TASK-1488 | Script, exit 3 | `build.py:3268-3271`, `build.py:3293-3295` |
| App-grootte | WARN boven 95 %, FAIL boven 98 % van `app0` | 2026-11-16 | Script, exit 1 | `scripts/check_app_size.py:14-15` |
| Evaluator na een edit | 25 s binnen een hook-timeout van 30 s | n.v.t. | Hook | `.claude/hooks/post-edit-evaluate.py:22`, `.claude/settings.json:50` |

De toestand van de pijplijn staat op vier plekken. Git en GitHub dragen wat herbouwbaar en publiek is; de Windows-werkplek draagt wat de pijplijn nodig heeft om niet dubbel te posten of dubbel te bouwen; de NAS draagt de meetruns en de bench-broker (nieuw sinds 2026-11-21); het bewijs van benchruns gaat naar de map `OTGW-field-data` buiten de repo (`docs/guides/second-machine-setup.md:9-18`, `docs/guides/agent-build-and-bench.md:142-144`, `docs/guides/agent-build-and-bench.md:205-210`).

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
    BK["backlog/tasks<br/>evidence per AC"]:::store
  end
  subgraph CL["Cloud and outside the repo"]
    GA["GitHub Actions<br/>8 workflows"]:::ext
    DS["Discord channels<br/>zip posts, announcements"]:::ext
    FD["OTGW-field-data<br/>bench evidence"]:::ext
  end

  BR --> GA
  PT --> LD
  BR --> LD
  WH --> DS
  TG --> DS
  DR --> TG
  RN --> FD
  FD -.->|"named in"| BK
```

| State | Plek | In git | Herstel op een tweede machine | Bron |
|---|---|---|---|---|
| Build-lock | `%LOCALAPPDATA%\OTGW-build\build.lock` | Nee | Wordt door `build.py` aangemaakt | `docs/guides/second-machine-setup.md:17`, `build.py:3137-3140` |
| Geposte tags en postlogboek | `%LOCALAPPDATA%\OTGW-capture\published-tags.txt`, `published-posts.tsv` | Nee | Bestand kopiëren, anders kan het script een oude tag opnieuw posten | `docs/guides/second-machine-setup.md:13-14` |
| Dry-run-ledger van `beta_publish.py` (nieuw) | `beta-publish-dryruns.tsv` in dezelfde map | Nee | Niet beschreven in de repo; zonder twee regels weigert het script een echte run | `scripts/beta_publish.py:365-369` |
| Webhook voor de zips | `%LOCALAPPDATA%\OTGW-capture\discord-alpha-webhook.url` | Nee, geheim | Nieuwe webhook op het kanaal aanmaken; nooit printen of committen | `docs/guides/second-machine-setup.md:15` |
| Alpha/beta-ledger | `.claude/alpha-build-ledger.local.md` in de hoofd-`dev`-tree | Nee, gitignored | `python scripts/alpha_ledger.py --last 40` | `docs/guides/second-machine-setup.md:12` |
| Build-archief | `../OTGW-build-archive/<semver>.zip`, gedeeld door de worktrees | Nee | Niet beschreven in de repo | `config.py:16-21` |
| Meetruns, bench-broker, Chromium-image (nieuw) | Op de NAS, onder `/volume1/docker/otgw-bench/` | Nee; de tools zelf staan in `scripts/nas-bench/` | Tools opnieuw kopiëren met het `ssh`-commando uit de gids | `docs/guides/agent-build-and-bench.md:142-144`, `docs/guides/agent-build-and-bench.md:173-176`, `docs/guides/agent-build-and-bench.md:190-192` |
| Benchbewijs | Map `OTGW-field-data`, buiten de repo | Nee | Niet beschreven in de repo | `docs/guides/agent-build-and-bench.md:124`, `docs/guides/agent-build-and-bench.md:205-210` |
| Code, tags, releases, taken | Git en GitHub | Ja | `git clone` plus submodules | `docs/guides/second-machine-setup.md:3-5` |

Een cloud-sessie richt bij de start zelf de toolchain in en zet het build-stempel daarna terug (`.claude/hooks/session-start-build-toolchain.sh:44-49`). Zo'n sessie heeft geen `LOCALAPPDATA`, dus geen webhook en geen post-ledger: `discord-post-build.sh` hoort in Git Bash op de werkplek te draaien (`docs/guides/second-machine-setup.md:30-31`).

### 7.11 Spanningen

| # | Spanning | Ene kant | Andere kant | Leidend |
|---|---|---|---|---|
| S7.1 | De push-poort noemt een verboden commando als bewijs | "`python build.py` returns exit 0" (`CLAUDE.md:148`) | Nooit `python build.py` direct; exit 0 kan liegen (`CLAUDE.md:26`, `CLAUDE.md:116`, `docs/guides/agent-build-and-bench.md:13`) | `CLAUDE.md:116`: de wrapper, met de SUCCESS-regel en verse artefacten als bewijs. Ook in hoofdstuk 8 |
| S7.2 | De release-skills bouwen met `build.py` direct en leiden de uitvoer om | `./.build-python/python.exe build.py > ...` (`.claude/skills/beta-release-2x/SKILL.md:201`, `.claude/skills/release-2x/SKILL.md:153`) | Alleen de wrappers; omleiden gaf bestanden van 0 bytes (`CLAUDE.md:116`, `docs/guides/agent-build-and-bench.md:25-28`) | `CLAUDE.md:116`. Ook de cloud-hook roept `build.py` direct aan, wel onder de lock (`.claude/hooks/session-start-build-toolchain.sh:48`); CI draait `pio run` direct, buiten wrapper en lock en zonder app-grootte- en RTC-check (`.github/workflows/build.yml:74`) |
| S7.3 | De beta-skill beschrijft CI onjuist | `build.yml` zou alleen op PR's draaien (`.claude/skills/beta-release-2x/SKILL.md:32-33`) | Ook op push naar `dev` sinds TASK-1626 (`.github/workflows/build.yml:18-27`) | Het workflowbestand |
| S7.4 | Restanten van de oude beta-flow in dezelfde skill | Phase 4 eist nog "origin/dev must still be the parent", tagt de "bump commit" en stuurt "beta.N tag out"; "only the daily release gets a GitHub prerelease" (`.claude/skills/beta-release-2x/SKILL.md:236-242`, `:293-295`, `:54-55`) | Die checks vervallen, de tag gaat op de release-commit en er mogen meerdere beta's per dag uit (`.claude/skills/beta-release-2x/SKILL.md:98`, `:103-106`, `:387`, `:49-52`) | De latere directives van 2026-11-15 en 2026-11-27 |
| S7.5 | Waar staan de release-docs van een beta? (nieuw) | De skill: de docs gaan in de kandidaat-commit, "no docs-only release commit on top of the candidate", en bundelen is de standaard (`.claude/skills/beta-release-2x/SKILL.md:66-68`, `:75-78`, `:183-186`) | De directive-changelog van 2026-11-27: "docs-only release commit at T-75 ... one cause per beta" (`docs/process/directive-changelog.md:32`); Phase 6.1 van dezelfde skill noemt de docs-only release-commit "the normal case" (`.claude/skills/beta-release-2x/SKILL.md:305-314`); `beta_publish.py` gaat daar ook van uit (`scripts/beta_publish.py:31`, `scripts/beta_publish.py:199-206`). De praktijk na de regel van 2026-11-25 volgt de changelog: de tags van beta.451, beta.452, beta.496 en beta.503 staan elk op een commit die alleen CHANGELOG, README, notes of API-docs wijzigt (commits 2bf4b3ab8, 42b40d6a5, 741c073a4, 7bbce9d8f) | Niet eenduidig: de changelog-rij is later gedateerd, de skill is de operationele tekst. Voorleggen aan Robert |
| S7.6 | Praktijk tegenover het publicatievenster (nieuw) | Hoogstens één per 3 uur, tussen 07:00 en 22:00 (`CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:49-52`) | De tag van `v2.0.0-beta.503` is gemaakt op 2026-11-28 om 22:48, 2 uur en 32 minuten na die van `v2.0.0-beta.496` om 20:16, en na het einde van het venster; in de skill komt de publicatie pas na de tag (`git for-each-ref refs/tags/v2.0.0-beta.496 refs/tags/v2.0.0-beta.503`, `.claude/skills/beta-release-2x/SKILL.md:98-99`) | De regel. Het publicatiemoment zelf staat niet in de repo; of de hotfix-uitzondering gold, is niet gevonden |
| S7.7 | Naam van de prerelease | "dev builds after beta.1 are 2.0.1-alpha.N" en buildtag `2.0.0-alpha.N+hash` (`scripts/discord-post-build.sh:66-68`, `.claude/skills/implement-next-task/SKILL.md:247`) | `version.h` staat op `beta.503`; elke taak houdt een `2.0.0-beta.N`-bump (`src/OTGW-firmware/version.h:10-16`, `.claude/skills/beta-release-2x/SKILL.md:53-54`) | `version.h` en de beta-skill |
| S7.8 | De hooktekst stuurt naar de foute handeling en telt zijn eigen controles niet | De pre-commit-melding en de hooks-README zeggen `version.h` en `data/version.hash` te stagen; de kop van het script zegt "Two independent checks" en de README "Two passes" met drie punten (`.githooks/pre-commit:2-5`, `.githooks/pre-commit:32-33`, `.githooks/README.md:15-30`) | Niet met de hand alleen die twee stagen; het script heeft vier secties, waarvan twee standaard uit (`docs/guides/versioning-policy.md:25-30`, `.githooks/pre-commit:43-58`, `:67-70`, `:121-124`) | Het versiebeleid; voor de controles het script zelf |
| S7.9 | Hook is losser dan de regel | Elke `TASK-NNN` heeft zijn taakbestand "staged" nodig (`CLAUDE.md:24`, `CLAUDE.md:48`) | De hook accepteert ook een al getrackt bestand, ook in het archief (`.githooks/commit-msg:8-11`, `.githooks/commit-msg:105-117`) | `CLAUDE.md` als regel; de hook handhaaft de lossere vorm. Ook in hoofdstuk 8 |
| S7.10 | De enige flashende rol heeft geen definitie in de repo | Alle regels verwijzen naar `otgw-bench-tester` (`CLAUDE.md:22`) | `.claude/agents/` bevat alleen `otgw-device-verify.md`, "for the bench-tester agent (otgw-bench-tester) only", dat een vaste OT-Direct-unit over USB bedient en via `scripts/device-verify.sh` met een directe `platformio run -e esp32` bouwt, niet combo (`.claude/agents/otgw-device-verify.md:1-13`, `scripts/device-verify.sh:58-66`) | `CLAUDE.md:116-119`; model en tools van de bench-tester: niet gevonden in de repo |
| S7.11 | Verouderde flash-skill | `/flash` bouwt en flasht over USB (`.claude/skills/flash/SKILL.md:1-10`) | Alleen de wrappers; alleen de bench-tester flasht, OTA eerst (`CLAUDE.md:116`, `CLAUDE.md:119`) | `CLAUDE.md`; de skill heeft wel `disable-model-invocation: true` (`.claude/skills/flash/SKILL.md:4`) |
| S7.12 | Verouderd procesdocument voor releases | `docs/process/RELEASE_PROCESS.md` beschrijft `dev` naar `main` mergen en `python build.py --target all` (`docs/process/RELEASE_PROCESS.md:46`, `:52-55`, `:252-254`) | `dev` is 2.x, `main` is 1.x stabiel, `release/2.x` is de stabiele 2.x-lijn (`CLAUDE.md:17`, `CLAUDE.md:152`, `CLAUDE.md:157-166`) | `CLAUDE.md` en de release-skills |
| S7.13 | Wie het verslag post | De coördinator post het verslag in gewone taal (`.claude/rules/discord.md:21`) | De hoofdsessie van de cyclus doet elke Discord-post, ook het verslag van skillstap 8 (`.claude/skills/implement-next-task/SKILL.md:29-30`, `:244-249`) | `.claude/rules/discord.md` (altijd geladen). Ook in hoofdstuk 5 |
| S7.14 | De directive-changelog loopt achter op de pijplijnregels | Het 3-uursvenster staat erin, maar rijen ontbreken voor de 12-uursregel als vervangen directive, de soak van 1 uur, CI op push naar `dev`, CI alleen combo, de metingen op de NAS, de soakniveaus, de MQTT-preflight en de berichten aan aandragers en Sergeant D (`docs/process/directive-changelog.md:10-50`) | Die regels staan gedateerd in de skill, de gids en de workflows (`.claude/skills/beta-release-2x/SKILL.md:49-65`, `:227-230`, `:360-361`, `docs/guides/agent-build-and-bench.md:120-125`, `:135-140`, `.github/workflows/build.yml:6-7`, `:18`) | De skill, de gids en de workflowbestanden |
| S7.15 | Aantal succesregels in de buildlog | 2 regels "for firmware + safeboot" (`docs/guides/agent-build-and-bench.md:32`) | 2 bij een koude en 1 bij een warme build (`.claude/skills/beta-release-2x/SKILL.md:202`) | De beta-skill (later, TASK-1921) |
| S7.16 | De bench-broker: vast of per run? (nieuw) | De soak-preflight: `otgw-bench-mqtt`, "started for this run and removed afterwards"; de productiebroker op de NAS is geen soak-afhankelijkheid (`docs/guides/agent-build-and-bench.md:120-122`) | Dezelfde gids: `otgw-bench-mqtt` is een vaste container met `--restart unless-stopped` waar beide benchunits op staan; het commentaar in `bench.sh` noemt nog de Home-Assistant-broker (`docs/guides/agent-build-and-bench.md:173-177`, `scripts/nas-bench/bench.sh:22-24`) | Voor de soak de latere directive van 2026-11-26; het `bench.sh`-commentaar is verouderd |
| S7.17 | Nieuwe scripts staan niet in de skill die ze bedienen (nieuw) | `beta_publish.py` is "one command for Phases 4 to 5 of the beta-release-2x skill", met een dry-run-poort; `beta_changes_since.py` levert de checklist voor de notes (`scripts/beta_publish.py:2`, `:20-22`, `scripts/beta_changes_since.py:1-11`) | Phase 4 en 5 van de skill beschrijven alleen de handmatige `gh`-route; de skill noemt het script alleen bij de assetnamen (`.claude/skills/beta-release-2x/SKILL.md:234-292`, `:249-250`). `/release-2x` publiceert de draft nog met `gh release edit untagged-<id>`, terwijl de beta-skill sinds beta.401 via het release-id publiceert (`.claude/skills/release-2x/SKILL.md:195-200`, `.claude/skills/beta-release-2x/SKILL.md:273-283`) | Het script en de latere les in de beta-skill; `/release-2x` is nog nooit gedraaid |
| S7.18 | Toegeschreven tijden in de release-skills (nieuw) | Tijden, datums en getallen van Robert worden letterlijk geciteerd, met de tijd uit een read-back of `date`; de commit-msg-hook weigert een onderwerp met een tijd in de toekomst (`.claude/rules/discord.md:33-39`, `.githooks/commit-msg:85-101`) | De beta- en release-skill dragen drie tijden van 2026-11-25 die later liggen dan de auteursdatum van de commits die ze schreven (`.claude/skills/beta-release-2x/SKILL.md:50-51`, `:59`, `:66`, `:76`, `.claude/skills/release-2x/SKILL.md:59`; commits 193ca8e56, fb4e098c2, d28999402) | De regel van 2026-11-26; de inhoud van de directives zelf staat niet ter discussie |
| S7.19 | De tweede-machinegids is achtergebleven (nieuw) | De benchadressen staan "not in the repository"; de lijst met lokale state noemt geen dry-run-ledger en geen NAS (`docs/guides/second-machine-setup.md:9-18`, `:42-46`) | De bench-gids noemt de NAS, de units en de broker; `beta_publish.py` schrijft een eigen ledger (`docs/guides/agent-build-and-bench.md:137`, `:173-177`, `scripts/beta_publish.py:365`) | De bench-gids en het script |
| S7.20 | ADR-298 noemt een grens die de code niet heeft (nieuw) | "The temporary 99.5 % limit in `scripts/check_app_size.py` ends on 2026-11-29" (`docs/adr/ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md:66-67`) | Het script op `dev` heeft 98 % (`scripts/check_app_size.py:14-15`) | De code op `dev`; waar de 99,5 % gold is niet gevonden in de repo |
| S7.21 | Kleine verouderingen in hulpteksten (nieuw) | De host-harnassen heten "Windows only"; de REST-poort heet "capped at 2" en de zelfreview van `/implement-next-task` noemt "the 2-concurrent-API rule" (`scripts/run_tests.py:4-5`, `docs/guides/agent-build-and-bench.md:69-71`, `docs/guides/bench-check.md:19`, `.claude/skills/implement-next-task/SKILL.md:155-156`). De helptekst van `--build-commit` verbiedt elke wijziging onder `scripts/`; de `--no-archive`-help noemt `build-archive/<semver>/`; een commentaar noemt combo een "Transitional 4th target"; `/release-2x` Phase 6.3-6.4 zegt "a beta" en "One post per beta" (`scripts/beta_publish.py:538-540`, `build.py:3130-3133`, `build.py:121-125`, `.claude/skills/release-2x/SKILL.md:217-218`) | `run_tests.py` draait ze ook met g++; de web-UI volgt wat het apparaat meldt (`rest_max_inflight`); de code kijkt alleen naar de scripts die de build gebruikt; het archief is `../OTGW-build-archive/<semver>.zip`; op `dev` wordt alleen combo gebouwd (`scripts/run_tests.py:206-215`, `CLAUDE.md:23`, `scripts/beta_publish.py:199-206`, `config.py:16-21`, `CLAUDE.md:117`) | De code en `CLAUDE.md` |
| S7.22 | Taakstatus van de nieuwe poorten (nieuw) | De retrotaken TASK-3094 tot en met TASK-3098 staan alle vijf op To Do, ook TASK-3095 (head-check), TASK-3096 (pre-push) en TASK-3098 (tijdcontrole) (`backlog/tasks/task-3095 - Build-start-head-check-scripts-assert-head.sh-and-a-clearer-commit-msg-rejection-text-retro-proposal-3-parts-b-and-c.md:6`, `backlog/tasks/task-3096 - Pre-push-check-block-a-push-that-adds-a-task-id-already-present-in-origin-dev-under-another-title-retro-proposal-4.md:6`, `backlog/tasks/task-3098 - commit-msg-check-docsadr-docsskill-subject-naming-Robert-or-Accepted-must-not-carry-a-time-later-than-the-author-date-retro-proposal-2c.md:6`) | De notities van die drie taken melden het werk als gedaan en gepusht (`task-3095:32`, `task-3096:32`, `task-3098:31`); scripts en hooks staan op `dev` (`scripts/assert-head.sh:1-10`, `.githooks/pre-push:1-23`, `.githooks/commit-msg:85-101`, `:121`) | De code; de taakstatus is achtergebleven ("Done needs evidence", `CLAUDE.md:21`) |
| S7.23 | De docs-skill verbiedt wat de beta-skill eist: de OTGW32 in de notes (nieuw) | `/update-docs-2x` laat de hoofdstuk-subagent "Do not add OTGW32 or `esp32-otgw32` mentions", eist "no OTGW32" in notes en README en grept in release mode op `otgw32` met "none" als verwachting; `docs-scope-2x.sh` noemt "TASK-1549 target: OTGW32=0" (`.claude/skills/update-docs-2x/SKILL.md:148`, `:214`, `:220`, `:240`, `:283`, `scripts/docs-scope-2x.sh:124-125`). De kop van de notes van beta.503 noemt de twee configuraties en de OTGW32-disclaimer niet, die van beta.474 wel (`docs/releases/RELEASE_NOTES_2.0.0-beta.503.md:12-17`, `docs/releases/RELEASE_NOTES_2.0.0-beta.474.md:13-14`) | Sinds 2026-11-27 mag de OTGW32 in README, handleidingen en notes, en eist de beta-skill dat de kop van de notes beide configuraties en de disclaimer noemt; dezelfde docs-skill zegt dat ook in haar stijlregel (`CLAUDE.md:27`, `.claude/skills/beta-release-2x/SKILL.md:40-43`, `:136-141`, `.claude/skills/update-docs-2x/SKILL.md:41-43`) | `CLAUDE.md:27` en de directive van 2026-11-27; de verboden in de docs-skill en het script zijn resten van de stand van 2026-11-15 |
| S7.24 | "No dev freeze" tegenover freezes in de praktijk (nieuw) | Bij een beta wordt alleen de benchunit vastgehouden, er is geen `dev`-freeze (Robert, 2026-11-15) (`.claude/skills/beta-release-2x/SKILL.md:103-106`) | Taaknotities melden bij beta.401 "coordinator GO + dev freeze" en bij beta.503 "push freeze until beta.503 is tagged" en "no code until the coordinator says go" (`backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md:21`, `backlog/tasks/task-3167 - SAT-underfloor-cold-setpoint-21-to-22-a-request-of-exactly-22-idles-like-5.1.0-Sergeant-D-Q-COLD21a-B.md:43`) | De skill; een freeze die de coördinator aankondigt moet volgens de kernregels wel gerespecteerd worden (`CLAUDE.md:25`, `CLAUDE.md:117`). Wanneer de coördinator er een afkondigt, staat niet in de repo |

Vervallen sinds de vorige versie: de spanning over de publicatie van beta.323 tegenover de slotregel van toen is niet meer van toepassing, omdat de slots van 08:00 en 20:00 op 2026-11-27 zijn vervangen (`.claude/skills/beta-release-2x/SKILL.md:49-51`); S7.6 is de opvolger.

Naast deze tegenstrijdigheden rust een flink deel van de keten alleen op conventie: combo-only, de buildaankondiging, het aanroepen van `assert-head.sh`, de 3-uursregel tussen builds, het publicatievenster, "alleen de bench-tester flasht", het MQTT-criterium van de soak en de volgorde bench vóór push hebben geen script of hook die weigert (kolom "Poort en handhaving" in §7.2 en §7.10). De poorten die sinds 2026-11-15 wel in een script kwamen, dekken de app-grootte, dubbele taak-id's, tijden in commit-onderwerpen en de publicatiestappen van een beta.

> **Voor de plaat:** de pijplijn is op plaat A de rechterflank (zone "PIPELINE & GATES"): een verticale transportband met negen witte stations met een oker schildje, van "Backlog task" tot "Push dev · post zip" (`docs/process/agentic-setup-image-brief.md:195`). De bench-tester staat als werkbank met twee printplaatjes en een WiFi-boog rechtsonder in de agentzone en is met station "Bench via OTA" verbonden (`docs/process/agentic-setup-image-brief.md:180`, `:213`); nieuw te tekenen is een kleine kast "NAS" achter die werkbank met meetlijnen naar de units. Onderaan gaan vier tegels naar buiten: 1.x LTS en Stable 2.x met een steenrood hangslot, Beta 2.x met een oker klokje en de groene Alpha zip. Het klokje draagt op plaat A "max 1 per 3 h · 07-22 h" (`tools/agentic-plates/plate_a.py:52`), en de beeldbrief beschrijft hetzelfde dagvenster (`docs/process/agentic-setup-image-brief.md:197`). Alles in het lichte thema, witte kaarten op gebroken wit.

---

## 8. Het regelsysteem: lagen, laden, toepassen en handhaven

Het regelsysteem bestaat uit lagen met een vaste rangorde: gedateerde maintainer-directives bovenaan, daaronder `CLAUDE.md` met het gedeelde AGENT-CORE-blok, dan de regelbestanden in `.claude/rules/`, skills, ADR's en het OpenWolf-protocol. Een regel komt op drie manieren in een sessie: automatisch bij de start, pad-geladen bij het eerste bestand in een bepaalde map, of pas bij het aanroepen van een skill. Handhaving loopt in vijf ringen (Claude-hooks, git-hooks, `evaluate.py`, tests, CI) plus een handvol scripts die zelf weigeren. Sinds 2026-11-15 kwamen er een vierde git-hook (`pre-push`), drie nieuwe hookcontroles, één evaluate-check en twee kernregels bij, en draaide de SAT-rangorde om (ADR-292); de harde stops rusten nog steeds op afspraak (§8.6).

### 8.1 De lagen en hun rangorde

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f,stroke-dasharray:4 3

  DIR["Dated maintainer directives<br/>Robert"]:::human
  LOG["directive-changelog.md<br/>23 in force, 11 replaced"]:::store

  subgraph CORE["Loaded in every session"]
    AC["AGENT-CORE block<br/>12 rules, identical in three files"]:::gate
    CM["CLAUDE.md core<br/>193 lines, limit 230"]:::store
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
    AS["Structural ADRs<br/>reviewed, no gate"]:::store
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
  CM -->|"lists"| AB
  CM -->|"lists"| AS
  RA --> S1
  AC -->|"same block, CLAUDE.md wins"| OTH
  SK -.->|"must follow"| CM
```

| Laag | Wat erin staat | Rangorde en reikwijdte | Bron |
|---|---|---|---|
| Maintainer-directive | Gedateerde uitspraak van Robert (maintainer), vaak letterlijk geciteerd | Hoogste gezag. De tekst staat in het bestand waar hij geldt; de geschiedenis in de changelog (23 geldende, 11 vervangen rijen) | `docs/process/directive-changelog.md:3-6`, `docs/process/directive-changelog.md:12-34`, `docs/process/directive-changelog.md:40-50` |
| AGENT-CORE-blok | Twaalf kernregels: lijnen, rollen, DM-standaard, taken, bewijs, flashen, firmwareregels, versies, lanes, poorten, Discord, statusberichten (was tien; "DM default" en "Status reports" nieuw sinds 2026-11-26) | Woord voor woord gelijk in `CLAUDE.md`, `AGENTS.md` en `.github/copilot-instructions.md`. Waar een ander bestand afwijkt, wint `CLAUDE.md` | `CLAUDE.md:12-29`, `CLAUDE.md:15`, `AGENTS.md:7-24`, `.github/copilot-instructions.md:3-20` |
| Rest van `CLAUDE.md` | Taakdiscipline, ontwerpprincipes, ADR-lijsten, build- en flashregels, bugfixregel, push-beleid, releaseflows, verwijstabel | Elke Claude-sessie, volledig geladen. 193 regels, testlimiet 230 | `CLAUDE.md:1-193`, `tests/test_claude_md_core.py:3`, `tests/test_claude_md_core.py:15` |
| `.wolf/OPENWOLF.md` | OpenWolf-protocol: `anatomy.md` vóór een read, `cerebrum.md` vóór code, verplichte buglog | Geïmporteerd met `@.wolf/OPENWOLF.md`; alleen voor Claude | `CLAUDE.md:3`, `.wolf/OPENWOLF.md:5-135` |
| Altijd-geladen rules | `sat-ground-truth.md` (29 regels), `discord.md` (39 regels, geen `paths:`), `openwolf.md` (alleen `description` en `globs: **/*`) | Elke Claude-sessie | `.claude/rules/sat-ground-truth.md:3`, `.claude/rules/discord.md:3`, `.claude/rules/openwolf.md:1-4` |
| Pad-geladen rules | `firmware-coding.md` (`src/**`, `test/**`, `safeboot/**`) en `navigation.md` (`src/**`, `docs/c4/**`, `other-projects/**`). Sinds 2026-11-21 wijst `navigation.md` voor SAT naar `other-projects/SAT-develop/` als "reference, not leading" | Pas bij lezen of bewerken van een passend pad | `.claude/rules/firmware-coding.md:1-10`, `.claude/rules/navigation.md:1-6`, `.claude/rules/navigation.md:21`, `.claude/rules/navigation.md:47` |
| Skills en commando's | 11 skills in `.claude/skills/`, 2 commando's in `.claude/commands/` | Laden bij aanroep. Zes skills dragen `disable-model-invocation: true` en zijn alleen door de mens te starten: `beta-prerelease`, `flash`, `release`, `release-2x`, `update-docs`, `update-docs-2x`. `beta-release-2x` hoort daar bewust niet bij | `.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/flash/SKILL.md:4`, `.claude/skills/beta-release-2x/SKILL.md:1-4` |
| Bindende ADR's | ADR-088, 091, 097, 101, 146, 177, 201, 217, 239, 242, elk met de poort die het afdwingt. Ongewijzigd: geen van de 44 nieuwe ADR's is bindend | Accepted is bindend; terugdraaien alleen met een vervangende ADR. De frontmatter `binding: true` is de bron van de lijst | `CLAUDE.md:80-90`, `CLAUDE.md:105`, `scripts/adr_governance.py:91-95` |
| Structurele ADR's | ADR-044, 051, 056, 077, 078, 079, 080, 081, 090, 167, 180 | Beoordeeld bij review, geen automatische poort | `CLAUDE.md:92-103` |
| SAT-grondwaarheid (gewijzigd 2026-11-21) | Vier treden: (1) de vastgelegde besluiten van Sergeant D (SAT-ontwerper) en Robert, (2) onze eigen SAT-implementatie, (3) de OpenTherm-specificatie, de application notes en velddata van testers, (4) alleen als referentie de SAT van Alex Wijn (auteur van de SAT-integratie) op de laatste 5.x-release | Eigen rangorde binnen het SAT-domein. Waar code en een vastgelegd besluit verschillen, wint het besluit en is de code een bug. ADR-292 (Accepted 2026-11-21) vervangt ADR-196 | `.claude/rules/sat-ground-truth.md:6-15`, `CLAUDE.md:18`, `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:1-12` |
| Guides | Build en bench, versiebeleid, worktrees, backlog-CLI, PR-checklist | Op aanwijzing van `CLAUDE.md`, vóór de betreffende stap | `CLAUDE.md:181-193` |
| Ontwerpprincipes | Elf principes (was negen): KISS, YAGNI, minimale wijziging, commentaar alleen over het heden, de documentatie fixen en niet de identifier, aannames benoemen, open vragen per DM, verifieerbare doelen, eerst open source hergebruiken (2026-10-14), en nieuw sinds 2026-11-20: "Explain the number" (vóór een meting opschrijven welk resultaat de beslissing verandert en wat de ruisvloer is) en "Sequence verifiable units" (werk knippen in eenheden die elk controleerbaar eindigen) | Afspraak en reviewerlens; geen poort. De OSS-vergelijking hoort in skillstap 2 (ontwerp), vóór er code is | `CLAUDE.md:56-66`, `CLAUDE.md:65-66`, `.claude/skills/implement-next-task/SKILL.md:144-145` |

Drie details bepalen hoe de lagen zich in de praktijk gedragen:

- **Andere agents krijgen de detailregels niet automatisch.** Het kernblok zegt alleen dat `CLAUDE.md` met zijn `.claude/rules/`-bestanden de volledige regelset is (`CLAUDE.md:15`). `AGENTS.md` (944 regels) draagt daarom eigen kopieën, waaronder het SAT-blok en de twee nieuwe ontwerpprincipes (`AGENTS.md:1-3`, `AGENTS.md:277-301`, `AGENTS.md:52-53`). De Copilot-instructies (1.489 regels) dragen het SAT-blok en die principes niet (`SAT-GROUND-TRUTH`, `Explain the number` en `Sequence verifiable` komen in `.github/copilot-instructions.md` niet voor). Hoofdstuk 5 beschrijft die agents; hier telt alleen dat een regel die alleen in een rule-bestand staat de andere agents niet bereikt.
- **De SAT-laag is deels privé (gewijzigd 2026-11-21).** Het beslisregister staat in de privé-repo `OTGW-sat-decisions`, gekoppeld als submodule `docs/sat/decisions/`; publieke bestanden, commits, ADR's en Discord-posts verwijzen naar entries op nummer en citeren ze nooit (`.claude/rules/sat-ground-truth.md:11-12`, `.gitmodules:10-13`). De referentiekopie `other-projects/SAT-develop/` volgt sinds 2026-11-28 de laatste 5.x-release van Alex Wijn (5.1.0 = `9c2fad9`) en wordt alleen bewust ververst, in één commit die tag en commit vastlegt (`.claude/rules/sat-ground-truth.md:15`, `.claude/rules/sat-ground-truth.md:28`). De pin `7beaaf5` is nog de historische portcommit, geen waarheid meer (`.claude/rules/sat-ground-truth.md:8`).
- **De ADR-laag heeft een eigen metaregel.** ADR-080 eist dat een nieuwe patroonregel zijn poort in `evaluate.py` of `tests/` noemt, of uitdrukkelijk "guideline-level" heet (`CLAUDE.md:112`, `docs/adr/ADR-080-binding-adr-rules-must-have-a-ci-gate.md:47-59`). Hoofdstuk 10 beschrijft de ADR-kit zelf.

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
| Vóór ontwerpwerk | `/adr-kit:context <topic>` | Voorgeschreven, niet afgedwongen | `CLAUDE.md:178` |
| Vóór elke SAT-beslissing | Het privé-register `docs/sat/decisions/sergeant-d-corrections.md` | Voorgeschreven; leesbaar alleen met de submodule uitgecheckt. Een nieuwe lokale worktree krijgt hem via `post-checkout`, mits de gebruiker toegang heeft | `.claude/rules/sat-ground-truth.md:24`, `.githooks/post-checkout:22-33` |
| Vóór de keuze van een SAT-taak onder TASK-1412 | `docs/sat/sat-low-load-agent-handoff-2026-10-28.md` | Voorgeschreven, niet afgedwongen | `CLAUDE.md:48` |

Of de drie SessionStart-hooks van het project na elkaar of parallel lopen: niet gevonden in de repo; alleen de volgorde van registratie staat vast (`.claude/settings.json:11-42`). Voor planwerk aan firmware zonder een bronbestand te openen laadt er niets vanzelf: `CLAUDE.md` vraagt dan om de twee pad-regels zelf te lezen (`CLAUDE.md:74`).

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
  GIT-->>AG: pre-commit 1 rejects when the bump is missing
  GIT-->>AG: pre-commit 1b rejects a staged task file with a duplicate id
  Note over GIT: pre-commit 2 adr-judge and 3 adr-suggest are off by default
  GIT-->>AG: commit-msg 1 rejects without TASK-NNN or exemption tag
  GIT-->>AG: commit-msg 1b rejects a future time in a docs adr or skill subject
  GIT-->>AG: commit-msg 2 rejects when the task file is not in the index
  AG->>BLD: assert-head.sh, then build esp32-combo under the machine-wide lock
  BLD-->>AG: check_app_size.py stops the build above 98 percent of app0
  Note over AG: Bench-tester flashes and gives its OK, see chapter 7
  AG->>GIT: git push origin dev
  GIT-->>AG: pre-push rejects a task id that origin/dev has under another file name
  AG->>CI: Push arrives on dev
  CI-->>AG: evaluate.yml runs evaluate --quick on every push
  CI-->>AG: build.yml compiles esp32-combo unless docs-only
  CI-->>AG: adr-governance.yml only when ADR paths change
  AG->>PUB: Post the zip
  PUB-->>AG: exit 2 unless githash is HEAD, tag is new and src is clean
```

De hooks rond één toolcall, uit `.claude/settings.json:43-119` (ongewijzigd sinds 2026-11-15: 10 registraties):

| Gebeurtenis | Matcher | Hook | Effect | Kan weigeren | Bron |
|---|---|---|---|---|---|
| PreToolUse | `Read` | `pre-read.js` | Hint uit `anatomy.md` met tokenschatting, waarschuwing bij herhaald lezen | Nee, exit 0 | `.claude/settings.json:89-98`, `.wolf/hooks/pre-read.js:23-63` |
| PreToolUse | `Write\|Edit\|MultiEdit` | `pre-write.js` | Waarschuwt bij een match met de Do-Not-Repeat-sectie van `cerebrum.md` | Nee, exit 0 | `.claude/settings.json:99-108`, `.wolf/hooks/pre-write.js:26-66` |
| PreToolUse | `Bash\|Write\|Edit\|MultiEdit` | `backlog-mcp-guard.py` | Weigert Edit, Write en MultiEdit op `backlog/tasks/*.md` | Ja, exit 2 | `.claude/settings.json:109-118`, `.claude/hooks/backlog-mcp-guard.py:46-60` |
| PostToolUse | `Write\|Edit` | `post-edit-evaluate.py` | `evaluate.py --quick --no-color` in de worktree van het bestand, alleen bij `.ino`, `.cpp`, `.h`; timeout 25 s in het script, 30 s in de registratie | Ja, exit 2 bij een FAIL; WARN blokkeert niet | `.claude/settings.json:44-54`, `.claude/hooks/post-edit-evaluate.py:21-70` |
| PostToolUse | `Read` | `post-read.js` | Tokenschatting in `_session.json` | Nee | `.claude/settings.json:55-64` |
| PostToolUse | `Write\|Edit\|MultiEdit` | `post-write.js` | Werkt `anatomy.md` en `memory.md` bij, telt edits per bestand | Nee | `.claude/settings.json:65-74`, `.wolf/hooks/post-write.js:41-153` |
| Stop | alle | `stop.js` | Token-ledger, sessieregel in `memory.md`, herinneringen aan buglog en cerebrum | Nee | `.claude/settings.json:76-87`, `.wolf/hooks/stop.js:21-108` |

Twee hooks zijn dus echte poorten; de zes OpenWolf-hooks zijn een adviserende geheugenlaag en eindigen altijd met exit 0 (`.wolf/hooks/pre-write.js:34`, `.wolf/hooks/pre-write.js:120`). De evaluate-hook gaf vóór TASK-1627 nooit een signaal door: het was een inline-commando met een vast pad en `|| true` (`.claude/hooks/post-edit-evaluate.py:4-8`).

De git-hooks in `.githooks/`: vier hooks (was drie), met in `pre-commit`, `commit-msg` en `pre-push` samen acht controles (was vijf), waarvan twee standaard uit; `post-checkout` weigert niets.

| Hook | Pass | Controle | Standaard | Bron |
|---|---|---|---|---|
| `pre-commit` | 1 | Een gestaged pad onder `src/OTGW-firmware/` (behalve `version.h`) of `src/libraries/` vraagt een plus- en een minregel op `_VERSION_PRERELEASE` | Aan | `.githooks/pre-commit:14-41` |
| `pre-commit` | 1b (nieuw 2026-11-25, TASK-3042) | Als er een `backlog/**/*.md` gestaged is: `scripts/check_backlog_task_ids.py` weigert een gestaged taakbestand waarvan het `id:` ook in een ander bestand onder `backlog/tasks`, `backlog/archive/tasks`, `backlog/completed` of `backlog/drafts` staat. Een duplicaat dat de commit niet raakt, blokkeert niet | Aan | `.githooks/pre-commit:43-58`, `scripts/check_backlog_task_ids.py:1-47` |
| `pre-commit` | 2 | adr-judge uit de plugin-cache toetst de gestagede diff aan de Enforcement-blokken, met `--llm` | **Uit sinds 2026-05-31** | `.githooks/pre-commit:67-70`, `.githooks/pre-commit:87-108` |
| `pre-commit` | 3 | adr-suggest: advies over een ontbrekende ADR, blokkeert nooit | Uit sinds 2026-05-31 | `.githooks/pre-commit:114-156` |
| `commit-msg` | 1 | Commit met `src/OTGW-firmware/`, `src/libraries/`, `docs/` of `backlog/` noemt een `TASK-NNN`, of draagt `[no-task]` of een subject `chore(housekeeping\|release\|meta\|daily-report):` | Aan | `.githooks/commit-msg:39-83` |
| `commit-msg` | 1b (nieuw 2026-11-26, TASK-3098) | Een subject dat met `docs(adr)` of `docs(skill)` begint en `Robert` of `Accepted` bevat, mag geen tijd (`YYYY-MM-DD HH:MM` of `YYYY-MM-DD ~HH:MM`) noemen die later is dan de auteursdatum van de commit. Een tijd in het verleden en een gepland slot zonder datum passeren | Aan | `.githooks/commit-msg:85-101`, `scripts/check_commit_subject_time.py:1-49` |
| `commit-msg` | 2 | Elke genoemde `TASK-NNN` heeft een taakbestand in de index, onder `backlog/tasks`, `backlog/archive/tasks` of `backlog/completed`. De weigertekst noemt sinds 2026-11-26 beide uitwegen in één regel (TASK-3095) | Aan | `.githooks/commit-msg:103-139`, `.githooks/commit-msg:121` |
| `pre-push` | (nieuw 2026-11-26, TASK-3096) | Een taakbestand dat in het pushbereik is toegevoegd, mag geen id hebben dat `origin/dev` al onder een andere bestandsnaam heeft. Dezelfde bestandsnaam is dezelfde taak; een bestand dat het bereik zelf verwijdert, telt niet. Is `origin/dev` niet gefetcht, dan waarschuwt de hook en slaat hij over | Aan | `.githooks/pre-push:1-23`, `scripts/check_backlog_task_ids.py:63-115` |
| `post-checkout` | | Nieuwe worktree krijgt zijn submodules, nu ook het privé-register als de gebruiker toegang heeft; mislukt nooit | Aan | `.githooks/post-checkout:13-34` |

De reden voor `pre-push` staat in de hook zelf: twee worktrees kiezen hetzelfde volgende id als ze elkaars bestand niet zien, en een rebase draait de `pre-commit`-hook niet (`.githooks/pre-push:3-5`). De hook kijkt alleen naar taak-id's, niet naar de doelbranch of een force-push (`.githooks/pre-push:1-23`).

De git-hooks werken alleen als `core.hooksPath` naar `.githooks` wijst. In een verse clone is dat niet zo (`.githooks/README.md:3-9`); de SessionStart-hook zet het voor Claude-sessies (`.claude/settings.json:32-41`), en in deze repo wijst de waarde naar het absolute pad van de hoofdboom zodat elke worktree dezelfde hooks gebruikt (`docs/guides/worktrees.md:52`).

Naast de hooks weigeren vier scripts zelf een stap:

| Script | Wat het weigert | Aangeroepen door | Bron |
|---|---|---|---|
| `build.py` (lock en jobs) | Een tweede gelijktijdige build wacht, standaard 120 minuten; hoogstens 4 compiler-jobs | Elke build via de wrappers | `build.py:2565-2583`, `build.py:3258-3271` |
| `scripts/check_app_size.py` (nieuw 2026-11-16, TASK-1993) | WARN boven 95 %, FAIL boven 98 % van het `app0`-slot; een FAIL stopt de build met exit 1 | `build.py`, alleen lokaal: CI roept `pio run` direct aan | `build.py:2678-2685`, `scripts/check_app_size.py:14-39`, `.github/workflows/build.yml:73-74` |
| `scripts/assert-head.sh` (nieuw 2026-11-26) | Exit 1 als HEAD niet de aangekondigde hash is | Handmatig, vlak vóór BUILD START; `build.py` roept het niet aan | `scripts/assert-head.sh:1-10`, `docs/guides/agent-build-and-bench.md:7` |
| `scripts/discord-post-build.sh` | Exit 2 als de zip-githash niet HEAD is, de tag al gepubliceerd of niet nieuwer is, `src/` vuil is of de zip te groot is | De sessie die een alpha-zip post | `scripts/discord-post-build.sh:34-90` |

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
    G3["bump check"]:::gate
    G4["TASK id and task file"]:::gate
    G4B["duplicate task id<br/>and subject time, new"]:::gate
    PP["pre-push task id<br/>collision, new"]:::gate
    OFF["adr-judge<br/>OFF since 2026-05-31"]:::ext
  end
  R2 --> R3
  subgraph R3["Ring 3: evaluate.py"]
    G5["35 quick checks"]:::gate
    A2["8 full-run checks"]:::store
  end
  R3 --> R4
  subgraph R4["Ring 4: tests, local only"]
    G6["run_tests.py<br/>incl. drift, governance and hook tests"]:::gate
  end
  R4 --> R5
  subgraph R5["Ring 5: CI on push to dev"]
    G7["evaluate.yml"]:::gate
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
| 2 | Git-hooks | 4 hooks (was 3). `pre-commit` 4 passes (1, 1b, 2 uit, 3 uit), `commit-msg` 3 (1, 1b, 2), `pre-push` 1: samen 8 controles (was 5), waarvan 2 standaard uit; daarnaast `post-checkout`, dat niets weigert | Bij elke commit en push, mits `core.hooksPath` gezet | `.githooks/pre-commit:14-156`, `.githooks/commit-msg:39-139`, `.githooks/pre-push:1-23`, `.githooks/post-checkout:15-34` |
| 3 | `evaluate.py` | 43 checks (was 42), 35 in `--quick` (was 34), 8 alleen in de volledige run; exitcode 1 bij FAIL, 2 bij meer dan 5 WARN. Nieuw: `check_mqtt_pacer_wiring` (ADR-265) | Handmatig, post-edit-hook, CI | `evaluate.py:3865-3899`, `evaluate.py:3903-3910`, `evaluate.py:3937-3941`, `evaluate.py:1976-1994` |
| 4 | Tests | 380 `tests/test_*.py` (was 274) en 35 Python-drivers `test/host/test_*.py` die de C++-harnassen bouwen en draaien; die laatste draaien sinds TASK-3020 ook buiten Windows, met `--host-gxx` of `OTGW_HOST_GXX=1` en g++ of clang++. 4 bestanden tegelijk, 600 s per bestand, met een hoger minimum voor drie lange bestanden | Alleen lokaal via `scripts/run_tests.py`; in CI draait alleen `tests/test_adr_governance.py`, via `adr-governance.yml` | `scripts/run_tests.py:53-59`, `scripts/run_tests.py:186-187`, `scripts/run_tests.py:205-215`, `.github/workflows/adr-governance.yml:59-60` |
| 5 | CI | 8 workflows (was 7). Bij een push naar `dev` draaien er 3: `evaluate.yml` altijd, `build.yml` behalve bij docs-only, `adr-governance.yml` alleen bij ADR-paden. Nieuw is `webui-chrome-leak.yml`, alleen handmatig | GitHub Actions | `.github/workflows/evaluate.yml:3-15`, `.github/workflows/build.yml:9-27`, `.github/workflows/adr-governance.yml:20-33`, `.github/workflows/webui-chrome-leak.yml:6-12` |

De 35 quick-checks naar inhoud (eigen indeling van de aanroepen in `evaluate.py:3865-3899`):

| Groep | Aantal | Voorbeelden |
|---|---|---|
| Basis | 3 | structuur, buildsysteem, versie |
| Firmwareregels | 7 | PROGMEM, geen ArduinoJson, binary-safe vergelijken, ESP-abstractie, JSON-buffer, settings-snapshots, dispatchtabellen in PROGMEM |
| Async en taakeigendom | 6 | OT-frame-queue, PIC-UART, OT-Direct 25238, tijdgrens, webserver-retry, settings-writer |
| MQTT, HA en REST | 15 | statusburst (ADR-088), nu ook de pacer-bedrading (ADR-265) |
| Web-UI | 1 | design-system-drift (ADR-091) |
| Governance | 3 | `check_adr_gates`, `check_backlog_hygiene`, `check_adr_references_resolve` |

De tests in ring 4 bewaken het regelsysteem zelf:

| Test | Wat hij vasthoudt | Bron |
|---|---|---|
| `tests/test_agent_core_block.py` | Het AGENT-CORE-blok staat in alle drie de bestanden, is identiek en bevat de kernregels, nu ook het registerpad `docs/sat/decisions/sergeant-d-corrections.md` en de zin over `rest_max_inflight`; `AGENTS.md` prijst de backlog-MCP niet aan | `tests/test_agent_core_block.py:36-57` |
| `tests/test_claude_md_core.py` | `CLAUDE.md` maximaal 230 regels; elke verwijzing bestaat; altijd-geladen rules zonder `paths:`, pad-rules met `paths:`; het SAT-blok staat niet in `CLAUDE.md` | `tests/test_claude_md_core.py:15-59` |
| `tests/test_sat_ground_truth_block.py` (herschreven 2026-11-21) | Het SAT-blok is identiek in het rule-bestand en `AGENTS.md`, maakt onze implementatie leidend ("our implementation is leading", "Reference, not leading"), noemt het privé-register en verbiedt het oude pad `other-projects/SAT-releases-thermo-nova/`. De bestaanscheck van het register en de vergelijking met `UPSTREAM_COMMIT` worden overgeslagen zonder de submodules | `tests/test_sat_ground_truth_block.py:31-57`, `tests/test_sat_ground_truth_block.py:59-87` |
| `tests/test_adr_governance.py` | De bindende-ADR-lijst in `CLAUDE.md` volgt de frontmatter en is gelijk aan `AGENTS.md`; een genoemde `check_*`-poort bestaat | `tests/test_adr_governance.py:156-172`, `scripts/adr_governance.py:159-163` |
| `tests/test_thermo_nova_pin.py` (nieuw 2026-11-16, TASK-2008) | Een sha256-manifest van 127 bestanden voor de thermo-nova-commit `7beaaf5`; de manifestcheck draait altijd, de vergelijking met de lokale kopie in `other-projects/SAT-releases-thermo-nova` wordt zonder submodule overgeslagen. De docstring rust nog op de SAT-regel van vóór 2026-11-21 (S8.30) | `tests/test_thermo_nova_pin.py:1-13`, `tests/test_thermo_nova_pin.py:22-23`, `tests/test_thermo_nova_pin.py:49-63` |
| Hook- en scripttests (nieuw sinds 2026-11-15) | `test_backlog_task_id_check`, `test_backlog_prepush_task_id`, `test_commit_subject_time`, `test_commit_msg_hook_text`, `test_assert_head`, `test_app_size_check`: ze draaien de echte hook of het echte script | `.githooks/README.md:30-34`, `.githooks/README.md:46`, `tests/test_commit_msg_hook_text.py:1-13`, `tests/test_assert_head.py:1-14` |

De `--changed`-modus van `run_tests.py` negeert `.claude/`, `docs/` en `*.md`, zodat een wijziging aan `CLAUDE.md` of een rule zelf geen test selecteert (`scripts/run_tests.py:65-66`, `scripts/run_tests.py:149-150`). De skill `update-docs-2x` vangt een deel daarvan op: bij een gewijzigde `CLAUDE.md` of `AGENTS.md` schrijft hij `tests/test_adr_governance.py` voor, niet de twee drifttests (`.claude/skills/update-docs-2x/SKILL.md:284`).

### 8.5 Handhavingsmatrix

Legenda bij de kolom Mechanisme: **blokkeert** (weigert de stap), **waarschuwt** (meldt, laat door), **test** (lokaal of CI), **afspraak** (geen technisch middel gevonden).

| Regel | Mechanisme | Wat het blokkeert | Omzeilbaar via | Bron |
|---|---|---|---|---|
| Taakbestanden nooit direct bewerken | Blokkeert: PreToolUse `backlog-mcp-guard.py` | Edit, Write, MultiEdit op `backlog/tasks/*.md` | Bash (bijv. `sed -i`), paden onder `backlog/archive/tasks/`, een onleesbare payload (fail-open) | `.claude/hooks/backlog-mcp-guard.py:35-60` |
| `evaluate.py --quick` zonder nieuwe FAIL | Blokkeert: PostToolUse-hook plus CI `evaluate.yml` | Meldt de FAIL-regels na een edit van `.ino`, `.cpp`, `.h`; CI-run rood bij PR en push naar `dev` | Hook: timeout van 25 s laat door; edits buiten die extensies | `.claude/hooks/post-edit-evaluate.py:48-70`, `.github/workflows/evaluate.yml:3-34` |
| Firmwarecommit draagt een prerelease-bump | Blokkeert: `pre-commit` pass 1 | De commit, exit 1 | `OTGW_BUMP_HOOK_DISABLE=1`, `--no-verify` | `.githooks/pre-commit:16-41` |
| Bump alleen via `bin/bump-prerelease.sh` | Afspraak; het script zelf weigert alleen een huidige tag buiten `^[a-zA-Z]+\.[0-9]+$` | Niets tegen een handmatige bump: `pre-commit` pass 1 kijkt alleen of `_VERSION_PRERELEASE` wijzigt | Handmatig `version.h` bewerken | `bin/bump-prerelease.sh:13-16`, `.githooks/pre-commit:25-29` |
| Geen dubbel taak-id in een commit (nieuw 2026-11-25) | Blokkeert: `pre-commit` pass 1b | De commit, exit 1, alleen als een gestaged bestand in de duplicaatgroep zit | `OTGW_TASKID_HOOK_DISABLE=1`, `--no-verify` | `.githooks/pre-commit:43-58`, `scripts/check_backlog_task_ids.py:44-47` |
| Commit noemt `TASK-NNN` | Blokkeert: `commit-msg` pass 1 | De commit, exit 1 | `OTGW_TASK_HOOK_DISABLE=1`, `--no-verify`, `[no-task]`, `chore(...)`-subject. De pass dekt `CLAUDE.md`, `AGENTS.md`, `.github/` en `.claude/` niet | `.githooks/commit-msg:18-21`, `.githooks/commit-msg:39-83` |
| Geen toekomstige tijd in een `docs(adr)`- of `docs(skill)`-subject (nieuw 2026-11-26) | Blokkeert: `commit-msg` pass 1b | De commit, exit 1 | `OTGW_TASKID_HOOK_DISABLE=1`, `OTGW_TASK_HOOK_DISABLE=1` (die verlaat de hook eerder), `--no-verify` | `.githooks/commit-msg:30-33`, `.githooks/commit-msg:85-101`, `scripts/check_commit_subject_time.py:19-49` |
| Elke `TASK-NNN` heeft een taakbestand | Blokkeert: `commit-msg` pass 2 | De commit, exit 1 | `OTGW_TASK_HOOK_DISABLE=1`, `--no-verify` | `.githooks/commit-msg:103-139` |
| Push voegt geen taak-id toe dat `origin/dev` al anders heeft (nieuw 2026-11-26) | Blokkeert: `pre-push` | De push, exit 1 | `OTGW_TASKID_HOOK_DISABLE=1`; `git push --no-verify` (standaard git-gedrag, niet in de repo beschreven); een niet-gefetchte `origin/dev` geeft alleen een waarschuwing; zonder Python 3 of zonder het script laat de hook stil door | `.githooks/pre-push:6-11`, `.githooks/pre-push:19-22`, `scripts/check_backlog_task_ids.py:86-115` |
| Wijziging respecteert Enforcement-blokken (ADR-101, ADR-177) | Uit: `pre-commit` pass 2 | Niets, tenzij aangezet | Aanzetten met `ADR_KIT_HOOK_DISABLE=0`; `ADR_KIT_NO_LLM=1` voor alleen declaratief | `.githooks/pre-commit:67-70`, `.githooks/pre-commit:7-10` |
| Nieuwe worktree heeft submodules | Hook `post-checkout`, mislukt nooit | Niets | `OTGW_SUBMODULE_HOOK_DISABLE=1` | `.githooks/post-checkout:13-34` |
| Geen ArduinoJson (ADR-146) | Blokkeert: `check_no_arduinojson`, in `--quick` | FAIL in evaluate | | `evaluate.py:2715-2716`, `evaluate.py:3869` |
| String-literals in flash | Blokkeert: `check_progmem_compliance`, in `--quick` | FAIL in evaluate | | `evaluate.py:2625-2634` |
| Geen rauwe `#ifdef ESP32/ESP8266` buiten Platform | Blokkeert: `check_esp_abstraction_boundary`, baseline 0 | FAIL bij elke overtreding | | `evaluate.py:3310-3350`, `evaluate.py:543` |
| PIC-UART alleen in de task-owner-functies | Blokkeert: `check_pic_uart_task_owns_serial`, in `--quick` | FAIL in evaluate | | `evaluate.py:3504-3512` |
| Geen `String` in hot paths (ADR-180) | Waarschuwt: WARN, alleen in de volledige run | Niets | Valt buiten `--quick` | `evaluate.py:2571-2572`, `evaluate.py:3903` |
| Design-system-drift (ADR-091) | Blokkeert: `check_design_system_drift` | FAIL in evaluate | | `evaluate.py:2144-2149`, `evaluate.py:3891` |
| MQTT-statusburst (ADR-088) | Blokkeert: drie checks in `--quick` | FAIL in evaluate | | `evaluate.py:3887-3890` |
| MQTT-bulkproducenten vragen de gedeelde pacer (ADR-265, nieuw 2026-11-26) | Blokkeert: `check_mqtt_pacer_wiring`, in `--quick`, hoewel de ADR guideline-level is | FAIL per probleem | | `evaluate.py:1976-1994`, `evaluate.py:3888` |
| ADR-verwijzingen bestaan | Blokkeert: `check_adr_references_resolve`, in `--quick` | FAIL in evaluate | | `evaluate.py:2301-2303`, `evaluate.py:3893` |
| Web-UI houdt hoogstens zoveel API-calls open als het apparaat meldt (`rest_max_inflight`), 2 als het niets meldt (ADR-300, gewijzigd 2026-11-26) | Runtime-grens in de firmware plus de wachtrij in `v2.js`; een test eist de zin in het kernblok. Op HEAD staat de grens nog op 2 in firmware en frontend; de firmwareregel zegt zelf dat het apparaat `rest_max_inflight` pas meldt als de ADR-300-wijziging landt | Een extra gelijktijdige REST-call boven de grens | `-DREST_MAX_INFLIGHT=255` zet de grens uit | `CLAUDE.md:23`, `.claude/rules/firmware-coding.md:111`, `src/OTGW-firmware/restAPI.ino:43-44`, `src/OTGW-firmware/data/v2.js:27`, `tests/test_agent_core_block.py:50` |
| Firmware compileert | Blokkeert: CI `build.yml`, `pio run -e esp32-combo` | CI-run rood | Docs-only push start geen build | `.github/workflows/build.yml:18-27`, `.github/workflows/build.yml:73-74` |
| Eén build tegelijk, maximaal 4 jobs | Blokkeert: lockbestand en jobs-limiet in `build.py` | Tweede build wacht, standaard 120 min | `OTGW_BUILD_LOCK_WAIT` (0 = meteen weigeren); `OTGW_BUILD_JOBS` kan alleen verlagen | `build.py:2565-2583`, `build.py:3258-3271` |
| App-image onder 98 % van `app0` (nieuw 2026-11-16) | Blokkeert: `check_app_size.py` vanuit `build.py`, alleen lokaal | De build, exit 1; WARN boven 95 % | Geen variabele gevonden; CI draait de check niet. ADR-298 noemt een tijdelijke grens van 99,5 % die het script niet kent (S8.31) | `build.py:2678-2685`, `scripts/check_app_size.py:14-39` |
| Gebouwde HEAD is de aangekondigde hash (nieuw 2026-11-26) | Handmatige scriptweigering `assert-head.sh` | Niets vanzelf: `build.py` roept het niet aan | Het script niet draaien | `scripts/assert-head.sh:1-10`, `docs/guides/agent-build-and-bench.md:7` |
| Alpha-zip komt van HEAD | Blokkeert: `discord-post-build.sh`, exit 2 | Post bij verkeerde githash, oude of dubbele tag, vuile `src/`, te grote zip | Geen variabele gevonden | `scripts/discord-post-build.sh:34-90` |
| Instructieblokken lopen niet uiteen | Test: drift- en governancetests | Lokale testrun rood | Draait niet in CI, behalve `test_adr_governance.py` bij ADR-paden | `tests/test_agent_core_block.py:36-51`, `.github/workflows/adr-governance.yml:59-60` |
| `docs/MANUAL.md` volgt de Engelse hoofdstukken (nieuw 2026-11-18, TASK-2030) | Test: `tests/test_manual_generated.py`; de handleiding wordt alleen gegenereerd met `scripts/build_manual.py`, nooit met de hand, en `/update-docs-2x` herbouwt haar als een EN-hoofdstuk wijzigt | Lokale testrun rood als een hoofdstuk wijzigt zonder herbouw of als een relatieve link niet oplost | Draait niet in CI | `tests/test_manual_generated.py:2-8`, `.claude/skills/update-docs-2x/SKILL.md:273-279`, commit dce049c59 |
| Nieuwe bindende ADR noemt zijn poort | Waarschuwt: `check_adr_gates` geeft INFO; lint in `adr_governance.py` | Lint faalt als een genoemde `check_*` niet bestaat | | `evaluate.py:3769-3808`, `scripts/adr_governance.py:159-163` |
| OpenWolf: anatomy, cerebrum, buglog | Waarschuwt: Node-hooks, altijd exit 0 | Niets | | `.wolf/hooks/pre-write.js:26-34` |
| Nooit de backlog-MCP-server | Afspraak, plus een test op de tekst van `AGENTS.md` | Niets | | `CLAUDE.md:20`, `tests/test_agent_core_block.py:53-57` |
| Build alleen via `build.bat` of `./build.sh` | Afspraak; geen weigering in `build.py` gevonden voor een directe aanroep | Niets | | `CLAUDE.md:116` |
| Alleen de bench-tester flasht | Afspraak; geen weigering in de flashscripts gevonden | Niets | | `CLAUDE.md:22`, `.claude/agents/otgw-device-verify.md:3` |
| Harde stops vragen een ja per actie | Afspraak, plus `disable-model-invocation` op `release` en `release-2x`. De nieuwe `pre-push`-hook bewaakt ze niet | Het model kan die twee skills niet zelf starten | `Bash(*)` staat open | `CLAUDE.md:18`, `.claude/skills/release-2x/SKILL.md:4`, `.claude/settings.json:2-9`, `.githooks/pre-push:1-23` |
| Publieke 2.x-beta: hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00 (gewijzigd 2026-11-27) | Afspraak: CHECKPOINT 1 in de skill | Niets | | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:49-52` |
| Open vragen per Discord-DM; interactief alleen per batch op Roberts eigen verzoek, met `date`-stempel en "interactive, HH:MM" (aangevuld 2026-11-26) | Afspraak | Niets | | `CLAUDE.md:19`, `CLAUDE.md:62` |
| Statusbericht citeert `git rev-parse --short HEAD` of de eerste regel van het buildlog, genomen na het commando (nieuw 2026-11-26) | Afspraak | Niets | | `CLAUDE.md:28` |
| Tijden, datums en getallen van Robert of Sergeant D letterlijk, met bron; een schatting heet `estimate, <who>` en staat nooit in een Status-regel (nieuw 2026-11-26) | Afspraak; alleen het commit-subject van `docs(adr)` en `docs(skill)` wordt automatisch op toekomstige tijden getoetst | Zie `commit-msg` pass 1b | | `.claude/rules/discord.md:33-39`, `.githooks/commit-msg:85-101` |
| Done alleen met bewijs; bugfix oud-tegen-fix | Afspraak, reviewer-lens in de skill; `check_backlog_hygiene` geeft INFO | Niets | | `CLAUDE.md:21`, `CLAUDE.md:50`, `CLAUDE.md:122-138`, `.claude/skills/implement-next-task/SKILL.md:206-221`, `evaluate.py:3810-3853` |
| SAT: besluit eerst in het register; eigen implementatie leidend, Alex Wijns SAT alleen referentie (gewijzigd 2026-11-21) | Afspraak, een test op de regeltekst, reviewer-lens | Niets | | `.claude/rules/sat-ground-truth.md:10-15`, `.claude/rules/sat-ground-truth.md:23`, `tests/test_sat_ground_truth_block.py:39-70`, `.claude/skills/implement-next-task/SKILL.md:216-217` |
| Privé-register: publiek alleen entrynummers, nooit citaten (nieuw 2026-11-21) | Afspraak, plus een test op de regeltekst | Niets | | `.claude/rules/sat-ground-truth.md:12`, `tests/test_sat_ground_truth_block.py:68-70` |
| Discord: Engels, in `#nederlandse-ondersteuning` Nederlands; OTGW32 mag bij naam, geen verkoopdatum, prijs of winkel die Robert niet gaf (gewijzigd 2026-11-21 en 2026-11-27) | Afspraak | Niets | | `CLAUDE.md:27`, `.claude/rules/discord.md:5` |
| "Explain the number" en "Sequence verifiable units" (nieuw 2026-11-20) | Afspraak | Niets | | `CLAUDE.md:65-66` |
| Geen gedachtestreepje (U+2014) in tekst die mensen lezen (nieuw 2026-11-27, TASK-3111) | Test: `tests/test_docs_no_em_dash.py` over README, CHANGELOG, `docs/guides`, `docs/hardware`, `docs/process` (dus ook dit document), de handleidingen, `docs/api`, `docs/features`, `docs/templates`, `docs/MANUAL.md` en `docs/BREAKING_CHANGES.md`; `beta_publish.py` weigert notes en `--append-body`-tekst met een gedachtestreepje | Lokale testrun rood; de publicatie van een beta | Code tussen backticks en in codeblokken telt niet; gepubliceerde notes, ADR's, plannen, reviews en de backlog worden niet gecontroleerd. Draait niet in CI; geen rij in de directive-changelog | `tests/test_docs_no_em_dash.py:1-30`, `tests/test_docs_no_em_dash.py:33-46`, `scripts/beta_publish.py:286-292`, commit 73a936b86 |
| Nooit `--no-verify`, nooit `git add -A` | Afspraak | Niets | | `.claude/skills/implement-next-task/SKILL.md:231-232`, `CLAUDE.md:174` |
| Nieuwe directive krijgt een changelog-rij | Afspraak; geen test of poort gevonden | Niets | | `docs/process/directive-changelog.md:52-56` |

De omzeilvariabelen op een rij:

| Variabele | Zet uit | Standaard | Bron |
|---|---|---|---|
| `OTGW_BUMP_HOOK_DISABLE=1` | `pre-commit` pass 1 (bump) | Aan | `.githooks/pre-commit:8`, `.githooks/pre-commit:16` |
| `OTGW_TASKID_HOOK_DISABLE=1` (nieuw) | `pre-commit` 1b, `commit-msg` 1b en `pre-push` | Aan | `.githooks/pre-commit:46-47`, `.githooks/commit-msg:87`, `.githooks/pre-push:6-11` |
| `OTGW_TASK_HOOK_DISABLE=1` | De hele `commit-msg`-hook | Aan | `.githooks/commit-msg:30-33` |
| `ADR_KIT_HOOK_DISABLE` | `pre-commit` pass 2 (adr-judge) | Staat standaard op 1: uit | `.githooks/pre-commit:67-70` |
| `ADR_KIT_NO_LLM=1` | Alleen de LLM-pass van adr-judge | n.v.t. zolang pass 2 uit staat | `.githooks/pre-commit:10` |
| `ADR_KIT_SUGGEST_DISABLE` | `pre-commit` pass 3 (adr-suggest) | Staat standaard op 1: uit | `.githooks/pre-commit:121-124` |
| `OTGW_SUBMODULE_HOOK_DISABLE=1` | `post-checkout` | Aan | `.githooks/post-checkout:13-16` |
| `git commit --no-verify` | `pre-commit` en `commit-msg` | | `.githooks/commit-msg:19` |
| `git push --no-verify` | `pre-push` | | Standaard git-gedrag; niet gevonden in de repo |
| `OTGW_BUILD_LOCK_WAIT`, `OTGW_BUILD_JOBS` | Stellen de wachttijd op de lock in en verlagen het aantal jobs; zetten niets uit | 120 min, hoogstens 4 | `build.py:3269-3270`, `build.py:2572-2580` |

### 8.6 Permissiemodus en risico's

De projectinstelling staat `Bash(*)`, `Write(.claude/*)` en `Edit(.claude/*)` toe en zet `defaultMode` op `bypassPermissions` (`.claude/settings.json:2-9`). Vanuit de projectinstellingen komt er dus geen permissieprompt, en geen hook in `.claude/settings.json` of `.githooks/` controleert een push naar `main` of een force-push: de nieuwe `pre-push`-hook kijkt alleen naar taak-id's (`.githooks/pre-push:1-23`). Wat een harde stop tegenhoudt, is de regeltekst en de skill-frontmatter: `disable-model-invocation: true` staat op zes skills, zodat het model onder meer `/release-2x`, `/release` en `/flash` niet zelf kan starten (`.claude/skills/release-2x/SKILL.md:4`, `.claude/skills/release/SKILL.md:4`, `.claude/skills/flash/SKILL.md:4`); een `git push` buiten een skill houdt de vlag niet tegen. Wat in de gebruikersinstellingen staat, is niet gevonden in de repo.

| Risico | Waarom het bestaat | Wat het nu afdekt | Bron |
|---|---|---|---|
| Release, push naar `main`, force-push of PIC-flash zonder ja | Geen prompt; `git` en `gh` vallen onder `Bash(*)` | AGENT-CORE: expliciet ja per actie, als antwoord op een DM die actie en doel noemt; `release` en `release-2x` alleen door de mens te starten | `CLAUDE.md:18`, `CLAUDE.md:150-151`, `.claude/skills/release/SKILL.md:4` |
| 2.x-beta zonder ja per keer | Bewust: staand mandaat sinds 2026-11-14, `beta-release-2x` zonder `disable-model-invocation` | Het publicatievenster (hoogstens één per 3 uur, 07:00 tot 22:00, alleen met een kandidaat die zijn soak van 60 minuten haalde) is afspraak; een stabiele release houdt het ja per actie | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:1-4`, `.claude/skills/beta-release-2x/SKILL.md:49-52`, `docs/process/directive-changelog.md:29` |
| Git-hook uitgeschakeld | Elke blokkerende git-hook heeft een variabele; `--no-verify` slaat bij `git commit` de commit-hooks en bij `git push` de `pre-push`-hook over | Afspraak in de skill; CI `evaluate.yml` vangt alleen wat `evaluate.py` ziet, geen bump, TASK-id of taak-id-botsing | `.githooks/pre-commit:7-10`, `.githooks/commit-msg:18-21`, `.githooks/pre-push:6-11`, `.claude/skills/implement-next-task/SKILL.md:231-232` |
| Taakbestand via Bash bewerkt | De guard kijkt alleen naar Edit, Write en MultiEdit, hoewel hij ook op `Bash` is geregistreerd | De regeltekst; een dubbel id dat zo ontstaat, vangt `pre-commit` 1b wel | `.claude/settings.json:110`, `.claude/hooks/backlog-mcp-guard.py:46`, `.githooks/pre-commit:43-58` |
| Instructiebestand gewijzigd zonder taak | `commit-msg` pass 1 dekt `CLAUDE.md`, `AGENTS.md`, `.github/` en `.claude/` niet | Alleen de regel "Every change starts from a Backlog.md task" | `.githooks/commit-msg:41-47`, `CLAUDE.md:20` |
| Bindende ADR zonder werkende poort | adr-judge staat uit; geen hook, test, workflow of evaluate-check roept `bin/adr-judge` aan | Review; de Enforcement-blokken van ADR-101 en ADR-177 worden door niets automatisch gelezen | `.githooks/pre-commit:67-70`, `.githooks/pre-commit:87-100`, `bin/adr-judge:1-25` |
| Drift in instructiebestanden ongezien | Drifttests draaien alleen lokaal; `adr-governance.yml` start niet bij een wijziging van alleen `CLAUDE.md` of `AGENTS.md` | Lokale `run_tests.py` zonder `--changed` | `.github/workflows/adr-governance.yml:20-33`, `scripts/run_tests.py:65-66` |
| Te grote app-image komt door CI | De groottecheck zit in `build.py`; CI roept `pio run` direct aan | De lokale build vóór de bench | `build.py:2678-2685`, `.github/workflows/build.yml:73-74` |
| SAT-register onleesbaar voor een agent | Het register is een privé-submodule; een checkout zonder toegang heeft alleen het pad. De tests slaan de registercheck dan over | De regel blijft gelden: een open vraag blokkeert de implementatie, nooit een gok | `.gitmodules:10-13`, `tests/test_sat_ground_truth_block.py:72-76`, `.claude/rules/sat-ground-truth.md:25` |
| Hooks niet actief buiten Claude | Verse clone heeft geen `core.hooksPath`; alleen de Claude-SessionStart-hook zet hem | Handmatig per clone | `.githooks/README.md:3-9`, `.claude/settings.json:32-41` |
| Geleerde fout wordt niet gematcht | `pre-write.js` leest de Do-Not-Repeat-sectie tot de volgende kop; vier zo gelabelde regels staan onder Decision Log | Niets | `.wolf/hooks/pre-write.js:36-41`, `.wolf/cerebrum.md:174-201` |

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

De procedure staat in drie regels onderaan de changelog: zet de directive in het instructiebestand waar hij geldt, voeg een rij toe onder "Directives in force", en bij vervanging: haal de oude tekst uit de lopende instructies, verplaats de rij naar "Replaced directives" en noem de datum (`docs/process/directive-changelog.md:52-56`). De lopende instructietekst noemt alleen de geldende regel (`docs/process/directive-changelog.md:3-6`). Het register telt 23 geldende en 11 vervangen rijen, samen 34 (was 17 en 7) (`docs/process/directive-changelog.md:12-34`, `docs/process/directive-changelog.md:40-50`).

| Waar de directive landt | Wat mee moet | Bewaking | Bron |
|---|---|---|---|
| AGENT-CORE-blok | Alle drie de bestanden tegelijk | `test_agent_core_block.py`, lokaal | `CLAUDE.md:15`, `tests/test_agent_core_block.py:40-43` |
| Bindende-ADR-lijst | `CLAUDE.md` en `AGENTS.md`, volgend op de frontmatter | `test_adr_governance.py`, lokaal en in CI bij ADR-paden | `tests/test_adr_governance.py:164-172` |
| SAT-blok | Rule-bestand en `AGENTS.md` | `test_sat_ground_truth_block.py`, lokaal | `tests/test_sat_ground_truth_block.py:31-37` |
| Alleen een rule-bestand | `AGENTS.md` en Copilot nemen hem niet vanzelf over | Geen test | `AGENTS.md:1-3` |
| Een ADR | Nieuwe ADR die de oude vervangt; nooit bewerken | Supersessie-lint in `adr_governance.py` | `CLAUDE.md:105`, `scripts/adr_governance.py:148-158` |
| SAT-beslissing van Sergeant D of Robert | Genummerd item in het privé-register `docs/sat/decisions/sergeant-d-corrections.md`, in dezelfde sessie en vóór de implementatie; oude items worden niet herschreven | Afspraak, reviewer-lens | `.claude/rules/sat-ground-truth.md:23` |

De directives sinds 2026-11-15 in de tijd:

```mermaid
timeline
  title Maintainer directives since 2026-11-15
  2026-11-16 : 2.0.0 stable gate moves to TASK-1740
  2026-11-20 : Explain the number : Sequence verifiable units
  2026-11-21 : SAT ground truth reversed, ADR-292 : SAT register private : Dutch in the Dutch support channel
  2026-11-22 : OTGW32 may be named in public
  2026-11-25 : Hourly beta slots : Soak levels : Release docs inside the candidate commit
  2026-11-26 : DM default : Status reports quote git rev-parse : Quote times verbatim : ADR-300 rest_max_inflight : Soak preflight broker
  2026-11-27 : One beta per 3 hours, 07.00 to 22.00 : Plain-language beta notes : OTGW32 supported, silent launch
  2026-11-28 : SAT reference is the latest 5.x release
```

| Datum | Directive | Waar de regel staat | Rij in de changelog |
|---|---|---|---|
| 2026-11-16 | De stabiele 2.0.0-poort is TASK-1740; het SAT-low-load-epic TASK-1412 en zijn volledige poort schuiven naar 2.1.0 | TASK-1740, TASK-1412 | Geldend: `docs/process/directive-changelog.md:30`; vervangt de rij van 2026-11-04: `docs/process/directive-changelog.md:42` |
| 2026-11-20 | "Explain the number" en "Sequence verifiable units" | `CLAUDE.md:65-66`, `AGENTS.md:52-53` | Geldend: `docs/process/directive-changelog.md:31` |
| 2026-11-21 | SAT-grondwaarheid: onze implementatie plus de vastgelegde besluiten is leidend, Alex Wijns SAT is referentie | `.claude/rules/sat-ground-truth.md:6-15`, `CLAUDE.md:18` | Geldend: `docs/process/directive-changelog.md:17`; vervangt de rangorde van 2026-10-22: `docs/process/directive-changelog.md:41` |
| 2026-11-21 | Het SAT-register is privé; publiek alleen entrynummers | `.claude/rules/sat-ground-truth.md:12` | Geen rij |
| 2026-11-21 | In `#nederlandse-ondersteuning` altijd Nederlands | `CLAUDE.md:27` | Geen rij |
| 2026-11-22 | OTGW32 mag publiek bij naam genoemd worden | `CLAUDE.md:27` | Alleen genoemd als vervangen formulering in de rij van 2026-11-27: `docs/process/directive-changelog.md:34` |
| 2026-11-25 | Publieke beta's op elk heel uur van 07:00 tot 23:00, hoogstens één per uur | Vervallen | Vervangen op 2026-11-27: `docs/process/directive-changelog.md:40` |
| 2026-11-25 | Soakniveaus: 15 minuten per taak op de bench, 60 minuten op de publieke release-build | `.claude/skills/beta-release-2x/SKILL.md:59-60` | Geen rij |
| 2026-11-25 | De releasedocs gaan in de kandidaatcommit, vóór de build | `.claude/skills/beta-release-2x/SKILL.md:75-77` | Geen eigen rij; de rij van 2026-11-27 zegt het anders (S8.24) |
| 2026-11-26 | DM is het standaardkanaal; interactief alleen per batch op Roberts verzoek | `CLAUDE.md:19` | Geen rij |
| 2026-11-26 | Statusberichten citeren `git rev-parse --short HEAD` | `CLAUDE.md:28` | Geen rij |
| 2026-11-26 | Tijden, datums en getallen van Robert of Sergeant D letterlijk citeren | `.claude/rules/discord.md:33-39` | Geen rij |
| 2026-11-26 | ADR-300: het apparaat laat REST toe op geheugenbehoefte; de web-UI volgt `rest_max_inflight` | `CLAUDE.md:23`, `.claude/rules/firmware-coding.md:111` | Alleen als opvolger onder "Replaced" (ADR-165): `docs/process/directive-changelog.md:46` |
| 2026-11-26 | Soak-preflight met een eigen MQTT-broker van de bench | `docs/guides/agent-build-and-bench.md:120` | Geen rij |
| 2026-11-27 | Publieke beta's: hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00 | `CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:49-52` | Geldend: `docs/process/directive-changelog.md:32`; de mandaatrij van 2026-11-14 is bijgewerkt: `docs/process/directive-changelog.md:29` |
| 2026-11-27 | Beta-release-notes: volledig, in gewone taal zonder programmeertermen, korte kop eerst | `.claude/skills/beta-release-2x/SKILL.md:136-137` (Phase 1) | Geldend: `docs/process/directive-changelog.md:33` |
| 2026-11-27 | OTGW32 is een van de twee ondersteunde hardwareconfiguraties voor 2.0; stille lancering zonder Discord-aankondiging | `CLAUDE.md:27`, `.claude/rules/discord.md:5`, `.claude/skills/beta-release-2x/SKILL.md:40-43` | Geldend: `docs/process/directive-changelog.md:34` |
| 2026-11-28 | SAT-referentie: altijd vergelijken met de laatste 5.x-release van Alex Wijn; de snapshot volgt die release | `.claude/rules/sat-ground-truth.md:15`, `.claude/rules/sat-ground-truth.md:28` | Geldend: `docs/process/directive-changelog.md:18` |

Van de achttien rijen hebben er acht geen rij in de changelog en staan er twee alleen als vervangen formulering of als opvolger in (OTGW32 van 2026-11-22, ADR-300). Vier van de elf rijen onder "Replaced" zijn nieuw sinds 2026-11-15: de uurslots, de SAT-rangorde van 2026-10-22, de 2.0.0-poort van 2026-11-04 en ADR-165 (`docs/process/directive-changelog.md:40-42`, `docs/process/directive-changelog.md:46`). Voorbeeld van een volledige vervanging: de SAT-rangorde van 2026-10-22 staat onder "Replaced" met de directive van 2026-11-21 als opvolger, de regeltekst is herschreven, de bloktest eist de nieuwe zinnen en ADR-292 vervangt ADR-196 (`docs/process/directive-changelog.md:41`, `docs/process/directive-changelog.md:17`, `tests/test_sat_ground_truth_block.py:39-57`). Voorbeeld van een onvolledige: zie §8.8, eerste rij.

### 8.8 Spanningen

| # | Spanning | Kant A | Kant B | Leidend |
|---|---|---|---|---|
| S8.1 | De changelog noemt "Open questions go to Robert interactively" nog als geldend. Voor de DM-route van 2026-11-12 en de DM-standaard van 2026-11-26 is er geen rij, ook niet onder "Replaced". Daarnaast staat de uitzondering "interactief per batch" in het kernblok, terwijl de ontwerpprincipes "Never use AskUserQuestion or another blocking question" houden | `docs/process/directive-changelog.md:26` | `CLAUDE.md:19`, `CLAUDE.md:62` | `CLAUDE.md`; de uitzondering geldt alleen op Roberts eigen verzoek |
| S8.2 | De changelog mist gedateerde directives die wel in instructies of scripts staan. Van vóór 2026-11-15 onder meer equipment matrix (2026-11-11), harde stops per DM (2026-11-12), CI bij push naar `dev` (2026-11-05), CI alleen combo (2026-11-14), één tag per gepubliceerde build (2026-10-31). Nieuw ontbrekend: de acht rijen zonder eigen rij in §8.7 | `docs/process/directive-changelog.md:12-34` | `.claude/rules/discord.md:26`, `CLAUDE.md:62`, `.github/workflows/build.yml:18`, `.github/workflows/build.yml:6`, `scripts/discord-post-build.sh:63`, `CLAUDE.md:19`, `CLAUDE.md:28`, `.claude/rules/discord.md:33-39` | De instructiebestanden |
| S8.3 | `CLAUDE.md` noemt ADR-101 en ADR-177 "gated by" adr-judge; de pass staat sinds 2026-05-31 standaard uit en niets roept `bin/adr-judge` automatisch aan. Uitwerking in hoofdstuk 10 | `CLAUDE.md:84`, `CLAUDE.md:86` | `.githooks/pre-commit:67-70`, `bin/adr-judge:1-25` | De hookcode |
| S8.4 | ADR-091 heet in `CLAUDE.md` "WARN for one release, TASK-480 promotes to FAIL"; `evaluate.py` zegt dat de grace-periode voorbij is en drift nu FAIL is | `CLAUDE.md:82` | `evaluate.py:2144-2149`, `evaluate.py:3891` | `evaluate.py` |
| S8.5 | `.githooks/README.md` opent de `pre-commit`-sectie met "Two passes", noemt daarna drie punten en zet de adr-kit-poort als pass 1 met `ADR_KIT_HOOK_DISABLE=1` als omzeiling; de kopcommentaren van `pre-commit` en `commit-msg` noemen twee controles. In de code komt de bump eerst, dan de taak-id-check, staat adr-judge standaard uit en bestaat er een vierde pass. De adr-kit-gids zegt dat elke commit adr-judge draait. De README noemt bij `commit-msg` pass 2 alleen `backlog/tasks/`, de hook accepteert ook archief en `completed` | `.githooks/README.md:15-30`, `.githooks/README.md:57-60`, `.githooks/pre-commit:2-10`, `.githooks/commit-msg:2`, `.claude/adr-kit-guide.md:87` | `.githooks/pre-commit:14-156`, `.githooks/commit-msg:110` | De hookcode |
| S8.6 | De weigermelding van de backlog-guard verwijst naar de Backlog-MCP-server, die verboden is | `.claude/hooks/backlog-mcp-guard.py:49-58` | `CLAUDE.md:20`, `CLAUDE.md:35` | `CLAUDE.md` (de CLI) |
| S8.7 | De guard is op `Bash` geregistreerd maar controleert Bash niet; `CLAUDE.md` noemt hem "blocks Edit/Write on task files" | `.claude/settings.json:110`, `CLAUDE.md:48` | `.claude/hooks/backlog-mcp-guard.py:46` | Het script; het gat is echt |
| S8.8 | "Nooit `python build.py` direct" tegenover het push-beleid, de PR-checklist, de toolchain-hook en de `/flash`-skill, die het wel noemen of aanroepen | `CLAUDE.md:116`, `docs/process/directive-changelog.md:14` | `CLAUDE.md:148`, `docs/guides/pr-checklist.md:13-15`, `.claude/hooks/session-start-build-toolchain.sh:48`, `.claude/skills/flash/SKILL.md:18-19` | `CLAUDE.md:116` |
| S8.9 | De `/flash`-skill flasht zelf over USB; het kernblok zegt dat alleen de bench-tester flasht. De skill is wel alleen door de mens te starten. Uitwerking in hoofdstuk 7 | `.claude/skills/flash/SKILL.md:1-19` | `CLAUDE.md:22`, `docs/process/directive-changelog.md:24` | De directive van 2026-11-11 |
| S8.10 | `otgw-device-verify` flasht via esptool over USB; `CLAUDE.md` zegt eerst WiFi OTA. Uitwerking in hoofdstuk 5 | `.claude/agents/otgw-device-verify.md:3`, `scripts/device-verify.sh:76` | `CLAUDE.md:119`, `docs/process/directive-changelog.md:21` | `CLAUDE.md:119` |
| S8.11 | De PR-checklist eist een schone build op ESP8266 en ESP32-S3, en stelt dat `--quick` de String-regels toetst | `docs/guides/pr-checklist.md:13`, `docs/guides/pr-checklist.md:19-23` | `CLAUDE.md:17`, `CLAUDE.md:117`, `evaluate.py:3901-3903` | `CLAUDE.md` en `evaluate.py` |
| S8.12 | De marker van het SAT-blok zegt "identical in CLAUDE.md and AGENTS.md"; een test eist dat `CLAUDE.md` het blok niet bevat | `.claude/rules/sat-ground-truth.md:5` | `tests/test_sat_ground_truth_block.py:31-37`, `tests/test_claude_md_core.py:59` | De tests |
| S8.13 | AGENT-CORE eist het taakbestand "staged"; de hook accepteert ook een al getrackt of gearchiveerd bestand | `CLAUDE.md:24` | `.githooks/commit-msg:8-11`, `.githooks/commit-msg:110-113` | Het hookgedrag |
| S8.14 | `openwolf.md` laadt in elke sessie maar staat niet in de tabel "Where the rest lives" en valt buiten de test | `.claude/rules/openwolf.md:1-4` | `CLAUDE.md:181-193`, `tests/test_claude_md_core.py:16-17` | Niet bepaald; documentatiegat |
| S8.15 | `CLAUDE.md` zegt dat de governancetest faalt bij een afwijkende ADR-lijst; in CI start de workflow niet bij een wijziging van alleen `CLAUDE.md` of `AGENTS.md` | `CLAUDE.md:80` | `.github/workflows/adr-governance.yml:20-33` | De workflow |
| S8.16 | De equipment-matrix-directive en de nieuwe regel over letterlijk geciteerde tijden staan alleen in een Claude-rule; `AGENTS.md` en de Copilot-instructies dragen ze niet, terwijl ze ook voor GitHub, ADR's en registerentries gelden | `.claude/rules/discord.md:26`, `.claude/rules/discord.md:33-39` | `AGENTS.md:1-3` | `.claude/rules/discord.md` |
| S8.17 | `beta-release-2x` (door het model te starten) noemt `/update-docs-2x` als stap; die skill is alleen door de mens te starten | `.claude/skills/beta-release-2x/SKILL.md:167` | `.claude/skills/update-docs-2x/SKILL.md:4` | Niet bepaald; de stap is optioneel |
| S8.18 | `CLAUDE.md` vraagt `superpowers:verification-before-completion`; de projectinstellingen zetten alleen de adr-kit-plugin aan. Waar superpowers geïnstalleerd is: niet gevonden in de repo | `CLAUDE.md:50` | `.claude/settings.json:121-123` | Niet bepaald |
| S8.19 | `discord.md` noemt een SessionStart-hook `ensure-discord-mcp.ps1` zonder te zeggen waar hij staat; hij staat niet in de projectinstellingen maar in de user-settings | `.claude/rules/discord.md:12` | `.claude/settings.json:11-42`, `docs/guides/discord-mcp-server.md:15` | De guide |
| S8.20 | De docstring van `evaluate.py` noemt `--fix`; argparse kent die optie niet | `evaluate.py:19` | `evaluate.py:3975-4005` | argparse |
| S8.21 (nieuw) | `check_mqtt_pacer_wiring` heet in zijn docstring en in ADR-265 "guideline-level", maar geeft per probleem een FAIL en draait in `--quick`. Bij ADR-180 betekent guideline-level juist "never fails the build" | `evaluate.py:1977-1978`, `docs/adr/ADR-265-pace-every-deferrable-mqtt-bulk-publisher-through-one-shared-pacer-that-limits-packets-per-flush.md:43` | `evaluate.py:1985-1991`, `evaluate.py:2571-2572` | De code (FAIL); de betekenis van het label is niet eenduidig |
| S8.22 (nieuw) | "Every change starts from a Backlog.md task", maar `commit-msg` pass 1 eist alleen bij `src/OTGW-firmware/`, `src/libraries/`, `docs/` en `backlog/` een `TASK-NNN`. Wijzigingen aan `CLAUDE.md`, `AGENTS.md`, `.github/` en `.claude/` gaan zonder taak of vrijstellingstag door | `CLAUDE.md:20` | `.githooks/commit-msg:41-47`, commit 4fd73e2c2, commit 834bfd7b8 | `CLAUDE.md`; de hook handhaaft smaller |
| S8.23 (nieuw) | De nieuwe taak-id-checks en de tijdcheck, met `OTGW_TASKID_HOOK_DISABLE`, staan in geen instructiebestand; `CLAUDE.md` noemt onder "Enforced" alleen de guard en `commit-msg` | `CLAUDE.md:24`, `CLAUDE.md:48` | `.githooks/README.md:30-34`, `.githooks/README.md:46` | De hookcode; de instructies zijn onvolledig, niet tegenstrijdig |
| S8.24 (nieuw) | De changelog-rij van 2026-11-27 zegt dat de rest van de betaflow blijft, met een "docs-only release commit at T-75"; de skill zegt dat de releasedocs in de kandidaatcommit gaan, "no docs-only release commit on top of the candidate" | `docs/process/directive-changelog.md:32` | `.claude/skills/beta-release-2x/SKILL.md:75-77`; Phase 6.1 van dezelfde skill noemt de docs-only release-commit "the normal case" (`.claude/skills/beta-release-2x/SKILL.md:305-314`) | Niet eenduidig (zie S7.5); dit document leest Phase 0 als leidend, Robert beslist (hoofdstuk 14, vraag 6) |
| S8.25 (nieuw) | Het kernblok zegt dat OTGW32 "may be named in public"; `discord.md`, de beta-skill en de changelog beperken dat tot docs en GitHub en voegen de stille lancering toe. Codex en Copilot zien alleen het kernblok | `CLAUDE.md:27` | `.claude/rules/discord.md:5`, `.claude/skills/beta-release-2x/SKILL.md:40-43`, `docs/process/directive-changelog.md:34` | Geen echte tegenspraak: beide gelden samen |
| S8.26 (nieuw) | De samenvatting bovenaan `discord.md` noemt als taalregel alleen "English"; het kernblok maakt sinds 2026-11-21 een uitzondering voor `#nederlandse-ondersteuning` | `.claude/rules/discord.md:5` | `CLAUDE.md:27` | `CLAUDE.md` |
| S8.27 (nieuw) | Het kernblok en de firmwareregel volgen ADR-300 (`rest_max_inflight`); het commentaar in `restAPI.ino` noemt nog ADR-165 als bron van de grens 2, en de zelfreview in `implement-next-task` noemt nog "the 2-concurrent-API rule" | `CLAUDE.md:23`, `.claude/rules/firmware-coding.md:111` | `src/OTGW-firmware/restAPI.ino:44`, `.claude/skills/implement-next-task/SKILL.md:155-156` | `.claude/rules/firmware-coding.md:111`; de grens is op HEAD 2, de verwijzingen zijn verouderd |
| S8.28 (nieuw) | De docstring van `run_tests.py` noemt de `test/host`-harnassen "Windows only"; sinds TASK-3020 draaien ze met `--host-gxx` ook elders | `scripts/run_tests.py:4-5`, `scripts/run_tests.py:30` | `scripts/run_tests.py:207-215` | De code |
| S8.29 (nieuw) | ADR-292 is volgens frontmatter Accepted en vervangt ADR-196, maar de kop zegt nog "(proposed successor to ADR-196)" | `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:47`; de Status-tekst zegt ook nog "ADR-196 stays Accepted and in force until then" (dezelfde ADR, regels 53-57) | Dezelfde ADR, regel 4 (`status: "Accepted"`), regels 10-11 (`supersedes: ADR-196`) en regel 51 | De frontmatter; uitwerking in hoofdstuk 10 |
| S8.30 (nieuw) | `tests/test_thermo_nova_pin.py` (2026-11-16) zegt dat de SAT-regel "with ADR-196" thermo-nova op `7beaaf5` citeert en dat de lokale kopie in `other-projects/SAT-releases-thermo-nova` daaraan gelijk is. Sinds 2026-11-21 is ADR-196 vervangen, noemt de regel `7beaaf5` alleen als historische portcommit en verbiedt de bloktest juist dat pad in de regel | `tests/test_thermo_nova_pin.py:1-13`, `tests/test_thermo_nova_pin.py:22-23` | `.claude/rules/sat-ground-truth.md:8`, `.claude/rules/sat-ground-truth.md:15`, `tests/test_sat_ground_truth_block.py:48` | De regel en ADR-292; de docstring van de pintest is een rest van de oude stand |
| S8.31 (nieuw) | ADR-298 noemt een "temporary 99.5 % limit in `scripts/check_app_size.py`" die op 2026-11-29 afloopt; het script kent alleen 95 % (WARN) en 98 % (FAIL), en een grens van 99,5 % is niet gevonden in de repo | `docs/adr/ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md:63-67` | `scripts/check_app_size.py:14-15` | De code (98 %) |

Opgelost sinds de vorige versie: de test en de regeltekst die de thermo-nova-commit als waarheid pinden, zijn op 2026-11-21 herschreven; de bloktest eist nu "our implementation is leading" en verbiedt het oude pad (`tests/test_sat_ground_truth_block.py:39-57`). Eén rest blijft: de docstring van de pintest van 2026-11-16 (S8.30).

> **Voor de plaat:** het regelsysteem is de bovenste lade "Rules" van de witte archiefkast in de kenniszone links, met het icoon van een boek met bladwijzer (wit vlak, grijze rand); het SAT-beslisregister is een eigen lade met een gebonden logboek en een klein grijs slotje, omdat het sinds 2026-11-21 privé is. De handhaving staat als oker schildjes met vinkje op de stations van de transportband rechts; bij de commit- en pushstations komt één extra schildje voor de taak-id-controle (`pre-commit` 1b en `pre-push`). De harde stops blijven de steenrode hangsloten op de tegels "Stable 2.x" en "1.x LTS" onderaan; de beta-tegel draagt het oker klokje van het staande mandaat, nu met het venster 07:00 tot 22:00 (`docs/process/agentic-setup-image-brief.md`, zone 4, 5 en 6).

---

## 9. De kennisbank

De kennisbank is alles wat een agent leest voordat hij iets doet en bijschrijft nadat hij iets deed: de werkvoorraad (Backlog.md), de regels (CLAUDE.md-familie), de besluiten (ADR's en het SAT-register), de kaart van de code (C4 en graphify), het sessie-overstijgende geheugen (OpenWolf) en de referenties (OpenTherm-specificatie, `other-projects`, onderzoek en bewijs). Sinds 2026-11-21 ligt de belangrijkste SAT-bron niet meer in de publieke repo: het beslisregister en de vragenwachtrij staan in een privé-submodule, en publieke bestanden noemen alleen nog entrynummers (`.claude/rules/sat-ground-truth.md:11-12`). De backlog groeide in twee weken van 477 naar 768 actieve taken en kreeg na 29 dubbele taak-ID's twee git-hooks die elk ID uniek houden (§9.4). De versheid loopt sterk uiteen: backlog, ADR's en register worden dagelijks bijgeschreven, de codegraaf dateert van 2026-07-26 (`graphify-out/GRAPH_REPORT.md:1`) en de OpenWolf-leerbestanden staan in git stil sinds 2026-11-15 (§9.5).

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
    BL["Backlog.md<br/>768 active, 1324 archived"]:::store
    ADR["ADR corpus<br/>289 files"]:::store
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
    OW["OpenWolf .wolf<br/>anatomy, cerebrum, buglog, memory"]:::store
  end
  subgraph REF["Reference, read-only"]
    OT["OpenTherm spec v4.2<br/>PIC 6.8 spec"]:::store
    OP["other-projects submodule<br/>private, SAT-develop at 5.1.0"]:::ext
    RS["SAT docs, research,<br/>evidence, guides"]:::store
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
  CM -.->|"loaded every session"| AG
  BL -.->|"search before work"| AG
  ADR -.->|"adr-kit context"| AG
  SAT -.->|"rank 1, before any SAT decision"| AG
  C4 -.->|"navigation rule on src"| AG
  GR -.->|"graphify query"| AG
  OW -.->|"hints on Read and Write"| AG
  OT -.->|"first on a user bug"| AG
  OP -.->|"reference, not leading"| AG
```

### 9.2 Inventaris: inhoud en omvang

Peildatum 2026-11-29. De kolom "Meetwijze" noemt het commando waarmee het getal is geteld; "(was …)" geeft de stand van 2026-11-15.

| Kennisbron | Inhoud | Omvang | Meetwijze | Bron |
|---|---|---|---|---|
| Backlog.md | Taken met AC's, plan, notities en eindsamenvatting; statussen `To Do`, `In Progress`, `In Review`, `Done` | 768 actief (584 Done, 152 To Do, 31 In Progress, 1 In Review; was 477), 1.324 gearchiveerd, 4 milestones, 8 docs, hoogste ID `TASK-3170` | `status:` in de frontmatter van `backlog/tasks/*.md`; `ls backlog/archive/tasks` | `backlog/config.yml:3` |
| CLAUDE.md-familie | Kernregels, padgebonden regels, gidsen (hoofdstuk 8) | `CLAUDE.md` 193 regels plus 297 in `.claude/rules/` (was 189 plus 287) | `wc -l` | `CLAUDE.md:181-193`; `.claude/rules/*.md` |
| ADR-corpus | Architectuurbesluiten met frontmatter (hoofdstuk 10) | 289 genummerde bestanden tot ADR-311 (was 245), 10 binding en Accepted | `ls docs/adr/ADR-[0-9]*.md`; `grep '^binding: true'` | `CLAUDE.md:80-90` |
| C4-documentatie | Eigenaarschap van code: 1 context, 1 container, 1 index, 7 componenten, 10 code-docs | 20 bestanden, 7.382 regels; 13 bestanden bijgewerkt sinds 2026-11-15 | `ls docs/c4`; `cat docs/c4/*.md \| wc -l`; `git diff --stat e22c59e HEAD -- docs/c4` | `docs/c4/c4-component.md:7-30` |
| graphify | Codegraaf van `src/`: `graph.json` en `GRAPH_REPORT.md` | 1.628 nodes, 3.220 edges, 93 communities, 3 hyperedges; rapport van 2026-07-26, ongewijzigd | kop van het rapport; `json.load` op `graph.json` | `graphify-out/GRAPH_REPORT.md:1-10` |
| OpenWolf `anatomy.md` | Bestandsindex met beschrijving en tokenschatting | kop "158 tracked" (was 165), 283 secties, 1.011 regels; laatst gescand 2026-11-23 | `git show HEAD:.wolf/anatomy.md`: kop, `grep -c '^## '`, `wc -l`; de werkkopie verandert na elke write | `.wolf/anatomy.md:1-4`; commit `9f0ccba38` |
| OpenWolf `cerebrum.md` | Leergeheugen in vier secties | 5 Preferences, 72 Key Learnings, 70 Do-Not-Repeat, 23 Decision Log; 46.662 bytes; ongewijzigd | bullets per sectie; `wc -c` | `.wolf/cerebrum.md:7-204` |
| OpenWolf `buglog.json` | Opgeloste bugs met oorzaak en fix | 224 entries, 219 unieke ID's, 2026-05-01 t/m 2026-11-15; ongewijzigd | `json.load`, lengte en `set` van ID's | `.wolf/buglog.json:1-3` |
| SAT-register (privé, gewijzigd 2026-11-21) | Genummerde correcties en besluiten van Sergeant D (SAT-ontwerper) en Robert (maintainer) (§9.8) | Op HEAD niet telbaar. Laatste publieke versie: 450 entries in 8.844 regels (herkomst 381 Sergeant D, 45 maintainer, 19 port-team, 5 onbekend). Hoogste entrynummer in een publiek commitbericht: 563 | `git show 0c59f2db0^:docs/sat/sergeant-d-corrections.md \| grep -c '^## [0-9]'`; `source` in de index van die versie; onderwerpregels van de gitlink-bumps | `.gitmodules:10-13`; commit `0c59f2db0`; commit `937b939cb` |
| SAT-vragenwachtrij (privé) | Vragentabel plus gegenereerde Live queue | Op HEAD niet telbaar. Laatste publieke versie: 278 vraagrijen (248 answered, 28 dropped, 1 queued, 1 asked), 2 open | ROW-regex van `scripts/sat_open_questions.py:20` op `git show 0c59f2db0^:docs/sat/open-questions.md` | `scripts/sat_open_questions.py:19-20` |
| `firmware-sat-spec.md`, `sat-comparison.md` | Wat de firmware doet, en het verschil met thermo-nova | 3.959 en 1.052 regels | `wc -l` | `docs/sat/firmware-sat-spec.md:1-3`; `docs/sat/sat-comparison.md:1-3` |
| `thermo-nova-spec.md` | Geciteerde specificatie van de SAT-integratie van Alex Wijn (auteur van de SAT-integratie) op `7beaaf5`; nu referentie | 3.378 regels, 13 keer "Not found in the code" | `wc -l`; `grep -c` | `docs/sat/thermo-nova-spec.md:3-12` |
| `alex-sat-5.1.0-delta.md` (nieuw sinds 2026-11-15) | Wat release 5.1.0 anders doet dan `7beaaf5` | 111 regels | `wc -l` | `docs/sat/alex-sat-5.1.0-delta.md:1-11` |
| Overige SAT-documenten | Plannen, audits, simulatiemappen, veldrunrecept, MsgID-inventaris, onderzoek | `docs/sat/` 963 bestanden, plus de gitlink `docs/sat/decisions` | `git ls-files docs/sat \| wc -l` geeft 964 | eigen telling 2026-11-29 |
| OpenTherm-specificatie | v4.2 als PDF en Markdown, message-ID-referentie, member-ID's | 23 bestanden; v4.2-Markdown 2.602 regels | `git ls-files`; `wc -l` | `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1-9` |
| PIC-6.8-referentiespec | Wat de PIC-firmware 6.8 doet, uit `gateway.asm` | 1.154 regels | `wc -l` | `docs/pic/pic-firmware-6.8-spec.md:1-12` |
| `other-projects` | Referentie-implementaties uit een private repo, gitlink `206431dc` (was `770aa45`) | 263 MB volgens de ignore-regel; in deze checkout niet geïnitialiseerd | `.gitmodules`; `git ls-tree HEAD other-projects` | `.gitmodules:7-9`; `.gitignore:70-73` |
| `docs/research` | Spike- en onderzoeksnotities | 16 notities plus 1 bewijsmap, 34 bestanden (was 15 en 33) | `ls`; `git ls-files` | eigen telling 2026-11-29; commit `d18c9c8d4` |
| `tools/research/sat` | Simulatiescripts achter de SAT-rondes | 51 scripts plus README | `ls` | `tools/research/sat/README.md:7-9` |
| `docs/evidence` | Bewijs per taak: schermafdrukken, benchlogs, verificatierapporten | 98 bestanden (was 74), 40 items op het hoogste niveau waarvan 10 mappen | `git ls-files docs/evidence`; `ls` | eigen telling 2026-11-29 |
| `docs/guides` | Gebruikers- en agentgidsen | 27 bestanden | `git ls-files docs/guides` | eigen telling 2026-11-29; vier ervan staan in `CLAUDE.md:189-193` |
| `docs/process` | Procesbeschrijvingen, doorloopmetingen, dit document | 11 bestanden op `dev` @ `0243dfbfc`; 20 op deze docs-branch, met de beeldbrief en de acht plaatbestanden in `docs/process/images/` | `git ls-tree -r --name-only 0243dfbfc -- docs/process` | eigen telling 2026-11-29 |
| `directive-changelog.md` | Gedateerde maintainer-directives, waar ze nu staan en wat ze vervingen | 23 rijen onder "Directives in force" en 11 onder "Replaced directives" (was 17 en 7) | tabelrijen tussen de koppen | `docs/process/directive-changelog.md:8-34`; `docs/process/directive-changelog.md:36-50` |
| `docs/releases` | Releasenotities per beta en release; voeden de aankondigingen (§6.3) | 72 bestanden (was 52), waarvan 38 voor 2.x-beta's | `git ls-files docs/releases`; `ls docs/releases/RELEASE_NOTES_2.0.0-beta.*.md` | `.claude/skills/beta-release-2x/SKILL.md:130` |
| `docs/manuals`, `docs/api` | Gebruikershandleidingen EN en NL en de API-documentatie | 24 en 9 bestanden | `git ls-files` | `.claude/skills/update-docs-2x/SKILL.md:8-12` |
| `docs/plans` (gewijzigd 2026-11-21) | Implementatieplannen; `docs/plan/` is hierin opgegaan | 16 bestanden | `git ls-files docs/plans` | commit `2cfa67231` |
| `docs/archive` | 1.x-schermafdrukken, fix-verslagen, klassieke-UI-pagina's en v0/v1-API-voorbeelden | 39 bestanden (was 5) | `git ls-files docs/archive` | commit `57c58d1ec`; commit `980ff6784` |
| `docs/superpowers` | Specs en plannen uit de superpowers-keten brainstorm, spec, plan | 11 bestanden | `git ls-files docs/superpowers` | §5.5 |
| Reviews en audits | `.full-review/`, `.external-reviews/`, `docs/reviews/`, `docs/audits/` | 35, 2, 99 en 7 bestanden | `git ls-files` | §5.4 |
| `.copilot-tracking/research` | Onderzoeksnotities van het Copilot-profiel `task-researcher` voor `task-planner` | 2 bestanden | `git ls-files` | §5.7 |

### 9.3 Schrijver en lezer per bron

| Kennisbron | Wie schrijft, wanneer | Wie leest, wanneer | Verplichtende regel of skill | Handhaving |
|---|---|---|---|---|
| Backlog.md | Elke agent via de `backlog`-CLI: bij oppakken, per AC, bij afronden | Elke agent vóór elk werk (`backlog search`) | `CLAUDE.md:20`; `CLAUDE.md:33-45` | Hook `backlog-mcp-guard.py` blokkeert Edit/Write op taakbestanden (`.claude/hooks/backlog-mcp-guard.py:46-58`); `commit-msg` eist een taakbestand bij elke `TASK-NNN` (`.githooks/commit-msg:103-139`); `pre-commit` 1b en `pre-push` weigeren een dubbel taak-ID (`.githooks/pre-commit:43-58`; `.githooks/pre-push:1-23`; nieuw sinds 2026-11-15) |
| ADR's | Agent met `/adr-kit:adr`; Robert accepteert per ADR | Agent vóór feature- of architectuurwerk met `/adr-kit:context` | `CLAUDE.md:178`; `.claude/skills/implement-next-task/SKILL.md:141` | CI `adr-governance.yml`, `tests/test_adr_governance.py` (hoofdstuk 10) |
| C4 | C4-subagent van `/update-docs-2x`, bij een nieuw bronbestand of 3+ gewijzigde bronbestanden | Agent die `src/**`, `docs/c4/**` of `other-projects/**` aanraakt | `.claude/rules/navigation.md:1-10`; `.claude/rules/navigation.md:51` | Alleen conventie; de regel laadt automatisch op die paden |
| graphify | Ontwikkelagent met `graphify update src` na een `src`-wijziging | Agent bij structuurvragen: `graphify query`, `path`, `explain` | `CLAUDE.md:179`; `.claude/skills/implement-next-task/SKILL.md:238` | Alleen conventie |
| `anatomy.md` | Hook `post-write.js` bij elke Write/Edit; rescan door de daemon elke 6 uur | Agent vóór elke Read; hook `pre-read.js` toont de entry | `.wolf/OPENWOLF.md:7-9`; `.claude/rules/openwolf.md:6` | Hook waarschuwt, blokkeert niet (`.wolf/hooks/pre-read.js:37-77`) |
| `cerebrum.md` | Agent bij een correctie, les of besluit; wekelijkse reflectie door de daemon | Agent vóór het genereren van code; hook `pre-write.js` toont Do-Not-Repeat-treffers | `.wolf/OPENWOLF.md:13-15`; `.wolf/OPENWOLF.md:25` | Hook waarschuwt, blokkeert niet (`.wolf/hooks/pre-write.js:36-67`) |
| `buglog.json` | Agent na elke fix | Agent vóór elke fix | `.wolf/OPENWOLF.md:67-69` | `stop.js` herinnert alleen (`.wolf/hooks/stop.js:90-139`) |
| `memory.md` | Hooks: sessiekop bij start, regel per write, samenvatting bij stop | Dezelfde machine; het bestand is gitignored | `.wolf/OPENWOLF.md:19` | Hook (`.wolf/hooks/session-start.js:37-40`; `.gitignore:99`) |
| SAT-register (privé) | De sessie die het antwoord ontvangt, in dezelfde sessie en vóór de implementatie; daarna een pointer-bump van de gitlink in de publieke repo | Elke agent vóór een SAT-besluit; reviewer controleert dezelfde lijst | `.claude/rules/sat-ground-truth.md:23-24` | `tests/test_sat_corrections_index.py`, alleen mét submodule (skip op `:26-27`); Phase 0 van `/backlog_discord` (`.claude/commands/backlog_discord.md:33`) |
| SAT-wachtrij (privé) | De sessie die een vraag toevoegt, stelt, beantwoordt of laat vallen; Live queue via `sat_open_questions.py --update` | De sessie die de volgende vraag bepaalt | `.claude/rules/sat-ground-truth.md:25` | `--check` van het script, sinds 2026-11-27 ook op het grootboek (`scripts/sat_open_questions.py:39-74`; `scripts/sat_open_questions.py:113-118`); `tests/test_open_questions_status.py`, alleen mét submodule (skip op `:32-33`) |
| SAT-referentie (`other-projects/SAT-develop/`) | Alleen bewust, bij een nieuwe 5.x-release, in één commit | Agent die ons gedrag met Alex Wijns code vergelijkt | `.claude/rules/sat-ground-truth.md:15`; `.claude/rules/sat-ground-truth.md:28` | `tests/test_sat_ground_truth_block.py` bewaakt de regeltekst (hoofdstuk 8) |
| OpenTherm-spec | Niet door agents gewijzigd | Agent als eerste stap bij een gebruikersbug | `.claude/rules/firmware-coding.md:153-155` | Alleen conventie |
| `other-projects` | Nooit; alleen-lezen | Agent na de spec, via `other-projects/README.md` | `.claude/rules/firmware-coding.md:156-157`; `.claude/rules/navigation.md:42-49` | Alleen conventie |
| `docs/guides` | Agent of maintainer bij een proceswijziging | Agent vóór bouwen, een firmware-commit of een parallelle lane | `CLAUDE.md:189-191` | Alleen conventie |
| `directive-changelog.md` | Agent die een directive verwerkt: rij toevoegen, vervangen rij verplaatsen | Op verzoek | `docs/process/directive-changelog.md:52-56`; `CLAUDE.md:192` | Alleen conventie |
| `docs/manuals`, `docs/api` | Subagents van `/update-docs-2x`, standalone of in releasemodus | Gebruikers; agents bij supportvragen | `.claude/skills/update-docs-2x/SKILL.md:8-12` | Alleen conventie |
| `docs/releases` | De sessie die een beta of release samenstelt | Testers; de releaseposts | `.claude/skills/beta-release-2x/SKILL.md:130` | Alleen conventie |
| Reviews en audits | Review- en auditagents (§5.4) | Maintainer; de taken die eruit volgen | Een regel die deze mappen voorschrijft is niet gevonden in de repo | Geen |
| `docs/evidence`, `docs/research` | Agent tijdens een taak | Reviewer en maintainer | Een regel die deze mappen voorschrijft is niet gevonden in de repo; de bewijsplicht zelf staat in `CLAUDE.md:21` en `CLAUDE.md:50` | Geen |

### 9.4 Backlog.md: werkvoorraad en taakgeheugen

Backlog.md is tegelijk planbord en archief van wat is besloten en bewezen. De configuratie is klein: prefix `TASK`, vier statussen, `auto_commit: false`, `bypass_git_hooks: false` en `check_active_branches: true` over 30 dagen (`backlog/config.yml:1-14`). De CLI-gids beschrijft `backlog.md v1.46.1`; Roberts werkstation draait v1.55.3 (stand 2026-11-04) en de commando's werken op beide (`docs/guides/backlog-cli.md:5`).

| Onderdeel | Pad | Aantal | Opmerking |
|---|---|---|---|
| Actieve taken | `backlog/tasks/` | 768 (was 477) | Waarvan 50 subtaken; prioriteit: 234 medium, 230 low, 207 high, 97 zonder. Op `dev` zelf 766: twee taken horen bij deze docs-branch |
| Archief | `backlog/archive/tasks/` | 1.324 | 1.285 Done, 37 To Do, 2 In Progress; bevat de hernummerde `TASK-3059` t/m `TASK-3087` |
| Milestones | `backlog/milestones/` | 4 | `m-2 v2.0.0` en `m-3 v2.1.0`, plus twee oudere; op actieve taken 520 keer 2.0.0, 81 keer 2.1.0, 1 keer 1.8.0 |
| Docs | `backlog/docs/` | 8 | SAT-inventarissen en -handleidingen |
| Decisions, drafts | `backlog/decisions/`, `backlog/drafts/` | 0 | Leeg; besluiten staan in ADR's en het SAT-register |
| Labels | frontmatter `labels:` | 163 verschillende (was 135) | Top: `sat` 208, `webui` 128, `bug` 107, `otdirect` 86, `mqtt` 63; `config.yml` definieert er geen (`backlog/config.yml:4`) |

Tellingen: frontmatter van `backlog/tasks/*.md` en `backlog/archive/tasks/*.md`, 2026-11-29. Op `dev` kwamen sinds 2026-11-15 290 taakbestanden bij en werden er 101 gewijzigd (`git diff --name-status e22c59e 0243dfbfc -- backlog/tasks`).

Een taak doorloopt vaste stappen; elke overgang is één CLI-aanroep (`CLAUDE.md:37-46`). Wachten wordt expliciet gemarkeerd, zodat `scripts/agentic_throughput.py` de wachttijd uit de git-historie van het taakbestand kan dateren (`docs/guides/backlog-cli.md:137-147`).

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
| Label `needs-maintainer-ok` | Wacht op een besluit van Robert; verzoeken van testers krijgen dit label altijd. Op 15 actieve taken (was 11), waarvan 4 niet Done | `docs/guides/backlog-cli.md:141`; `.claude/commands/backlog_discord.md:21`; `.claude/skills/implement-next-task/SKILL.md:121` |
| Status `In Review` | Alleen veldvalidatie rest; nog 1 taak (was 18) | `docs/guides/backlog-cli.md:142` |
| Label `needs-field-data` | Eén AC wacht op veldbewijs, het overige werk loopt door | `docs/guides/backlog-cli.md:143` |

De automatische inhoudsbewaking is licht: `check_backlog_hygiene` in `evaluate.py` kijkt alleen naar Done-taken in `backlog/tasks/` met open AC's zonder deviation-notitie, en meldt die als INFO (`evaluate.py:3810-3852`). Het archief valt erbuiten.

#### Taaknummers: de sprong en de dubbele ID's (nieuw sinds 2026-11-15)

De nummers lopen van `TASK-1` tot `TASK-3170`, maar niet aaneengesloten: voor 2046 t/m 2907 bestaat geen bestand.

| Feit | Stand | Bron |
|---|---|---|
| Sprong van `TASK-2045` naar `TASK-2908` (2026-11-19) | De coördinator reserveerde een blok voor de onderzoeksbranch: taken 2900-2999 en ADR's 290-299. De CLI kijkt naar alle actieve branches en nam daarna het hoogste nummer plus één; de coördinator hield ID 2908 aan | commit `157181663` (op `origin/research/cloud-recording`); `backlog/tasks/task-2908 - Stable-2.0.0-docs-gaps-1.x-upgrade-path-BREAKING-list-known-issues-and-limitations.md:38`; `backlog/config.yml:12-13` |
| Verdeling van de nieuwe nummers | 1900-1999: 97, 2000-2099: 46, 2900-2999: 88, 3000-3099: 91, 3100-3170: 61 (topniveau, actief plus archief) | `id:`-regel per taakbestand |
| 29 dubbele ID's (2026-11-25) | 29 ID's kwamen tweemaal voor, in 59 bestanden. De CLI weigerde ze als ambigu: die taken waren niet te bekijken, te wijzigen of te sluiten | `backlog/tasks/task-3042 - Backlog-hygiene-29-duplicate-task-IDs-block-the-CLI-renumber-the-colliding-side-proposal-waits-for-Robert.md:21` |
| Oplossing (TASK-3042) | Het archiefbestand van elk paar kreeg een nieuw ID, `TASK-3059` t/m `TASK-3087`; zes archiefsubtaken volgden hun ouder; het bestand in `backlog/tasks/` hield zijn ID; een testtaak is verwijderd. In totaal 35 hernoemde archiefbestanden. Dit was een eenmalige, door Robert goedgekeurde uitzondering op de regel dat taakbestanden nooit direct worden bewerkt | `task-3042:49`; commit `78571bc20` |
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
  CLI["backlog CLI<br/>next id is max plus one<br/>over active branches"]:::store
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
| `pre-commit` sectie 1b (TASK-3042) | De commit bevat een `backlog/**/*.md` | Een gestaged taakbestand deelt zijn ID met een ander taakbestand | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/pre-commit:43-58` |
| `pre-push` (TASK-3096) | Elke push | Een taakbestand dat in de gepushte reeks is toegevoegd, draagt een ID dat `origin/dev` al onder een andere bestandsnaam heeft. Is `origin/dev` niet opgehaald, dan waarschuwt de hook en slaat hij over | `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/pre-push:1-23`; `.githooks/README.md:32-34` |
| Tests | `python scripts/run_tests.py` | n.v.t. | n.v.t. | `tests/test_backlog_task_id_check.py` (7 tests); `tests/test_backlog_prepush_task_id.py` (6 tests) |

De hooks werken alleen in een clone met `git config core.hooksPath .githooks` (`CLAUDE.md:24`).

### 9.5 OpenWolf: het geheugen tussen sessies

OpenWolf werkt alleen voor Claude Code: `AGENTS.md` en `.github/copilot-instructions.md` noemen het niet (`grep -ci wolf` geeft op beide 0, 2026-11-29). Zes Node-hooks plus `shared.js` hangen aan SessionStart, Read, Write, Edit, MultiEdit en Stop (`.claude/settings.json:11-118`). De hooks geven hints en waarschuwingen op stderr; ze blokkeren geen enkele actie.

```mermaid
sequenceDiagram
  autonumber
  participant A as Agent session
  participant H as OpenWolf hooks
  participant AN as anatomy.md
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
  H->>CE: scan Do-Not-Repeat
  H-->>A: warning on a match
  H--xBU: bug lookup fails silently
  H->>AN: add or update entry
  H->>ME: one line per write
  A->>BU: append entry after a fix, by hand
  A->>CE: append learning, by hand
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
| `buglog.json` | Ja | Alleen toevoegen; entry met `id`, `root_cause`, `fix`, `tags` | `.wolf/OPENWOLF.md:69-83` |
| `memory.md` | Nee | Sessielog; consolidatie om 02:00 (`0 2 * * *`) na 7 dagen | `.gitignore:99`; `.wolf/cron-manifest.json:23-25` |
| `cron-manifest.json` | Ja | Vijf taken: anatomy-rescan, memory-consolidatie, token-audit (maandag 00:00), cerebrum-reflectie, AI-suggesties (maandag 04:00) | `.wolf/cron-manifest.json:4-95` |
| `token-ledger.json`, `cron-state.json`, `hooks/_session.json` | Nee | Runtime-state per machine | `.gitignore:97-105` |

Of de daemon (poort 18790, dashboard 18791) draait, is niet gevonden in de repo (`.wolf/config.json:39-62`).

**Stand in git sinds 2026-11-15.** Eén commit raakte `.wolf/`: één anatomy-regel op 2026-11-23 (commit `9f0ccba38`). `cerebrum.md` en `buglog.json` kregen geen enkele commit, terwijl `dev` in dezelfde periode 88 commits zonder merges kreeg met fix, fixes of fixed als woord in de onderwerpregel (34 beginnen ermee) en zowel het protocol als de skill het bijschrijven voorschrijven (`.wolf/OPENWOLF.md:53-69`; `.claude/skills/implement-next-task/SKILL.md:238-239`). Of sessies lokaal wel bijschreven, is niet gevonden in de repo (S9.19).

### 9.6 Graphify: de codegraaf

`graphify-out/graph.json` is een ongerichte graaf met `nodes`, `links` en `hyperedges`, gebouwd op commit `9eaf961` (sleutel `built_at_commit` in `graphify-out/graph.json`). Alleen `graph.json` en `GRAPH_REPORT.md` worden getrackt (`.gitignore:117-121`).

| Kenmerk | Waarde | Meetwijze |
|---|---|---|
| Nodes | 1.628: 1.568 `code`, 36 `concept`, 11 `document`, 7 `rationale`, 6 `image`; 1.504 uit `src/` | `file_type` en `source_file` per node in `graph.json` |
| Edges | 3.220: `calls` 1.291, `contains` 911, `defines` 497, `references` 294, `method` 61, `indirect_call` 59, `imports` 56, overige 51 | `relation` per link |
| Betrouwbaarheid | 3.003 `EXTRACTED`, 216 `INFERRED`, 1 `AMBIGUOUS` | `confidence` per link; rapport: 93% en 7% (`graphify-out/GRAPH_REPORT.md:8`) |
| Corpus | 76 bestanden, ongeveer 190.902 woorden, 93 communities | `graphify-out/GRAPH_REPORT.md:4-8` |
| Versheid | Rapport van 2026-07-26; 0 commits op `graphify-out/` sinds 2026-11-15, tegen 196 commits (zonder merges) die `src/` raakten | `git log e22c59e..HEAD -- graphify-out`; `git log --no-merges e22c59e..0243dfbfc -- src` |

De regel is: eerst `graphify query|path|explain` voor structuurvragen, het rapport alleen voor een brede review, en de graaf vult de C4-leesregels aan maar vervangt ze nooit (`CLAUDE.md:179`). De veroudering is zichtbaar in de inhoud: de grootste knoop van het rapport is `index.html (classic Web UI shell)` met 271 edges (`graphify-out/GRAPH_REPORT.md:105`), terwijl `src/OTGW-firmware/data/index.html` op HEAD niet meer bestaat. Wie de graaf raadpleegt, leest de code van juli (S9.1).

### 9.7 C4, regels en ADR's in het kort

- **C4.** De navigatieregel schrijft per scenario voor wat een agent leest: dertien scenario's, van "Bug in MQTT publishing" tot "New dependency", plus een tabel van de zeven componentdocs (`.claude/rules/navigation.md:12-38`). Wie het bezittende component niet kan noemen, leest eerst `c4-context.md` (`.claude/rules/navigation.md:51`). De rij "SAT/BLE feature" wijst sinds 2026-11-21 naar `other-projects/SAT-develop/ (reference)` in plaats van naar de thermo-nova-kopie (`.claude/rules/navigation.md:21`; `.claude/rules/navigation.md:47`). De C4-subagent van `/update-docs-2x` werkt de docs gericht bij; `scripts/docs-scope-2x.sh` koppelt bronbestanden aan C4-documenten (`.claude/skills/update-docs-2x/SKILL.md:174-181`; `scripts/docs-scope-2x.sh:53-61`).
- **CLAUDE.md-familie.** Voor de kennisbank telt vooral de tabel "Where the rest lives": die wijst van de kernregels naar vier regelbestanden, vier gidsen en de directive-changelog (`CLAUDE.md:181-193`). Hoofdstuk 8 beschrijft het laden en handhaven.
- **ADR's.** Het corpus groeide met 44 bestanden naar 289; volgens de frontmatter zijn er 228 Accepted, 48 Superseded, 8 Proposed, 3 Rejected en 2 Amended. Een ADR begint als Proposed, gaat door vier poorten en is na acceptatie onveranderlijk (`CLAUDE.md:178`). Eén nieuwe ADR ordent de kennisbank zelf: ADR-292 legt de SAT-rangorde van §9.9 vast en vervangt ADR-196 (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:136-182`). Hoofdstuk 10 beschrijft de kit, de poorten en de tellingen.

### 9.8 Het SAT-register en de wachtrij: een privé-submodule (gewijzigd 2026-11-21)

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
| Wat is publiek nog zichtbaar? | De gitlink (`06930bb`), de regel met de rangorde, de scripts en tests, en entrynummers in taken, ADR's, commitberichten en documenten. De registertekst zelf niet | `git ls-tree HEAD docs/sat/decisions`; `.claude/rules/sat-ground-truth.md:11-12` |
| Wat mag een publiek bestand zeggen? | Het entrynummer; nooit een citaat uit de entry | `.claude/rules/sat-ground-truth.md:12` |
| Hoe groot is het register? | Niet telbaar zonder submodule. Laatste publieke versie (2026-11-21): 450 entries, 278 vraagrijen, 2 open. Het laatste bumpbericht noemt de entries 549 t/m 563 | commit `0c59f2db0`; commit `937b939cb` |
| Hoe vaak beweegt de pointer? | 68 commits raakten de gitlink tussen 2026-11-21 en 2026-11-28: de verhuizing, 65 pointer-bumps, een releasecommit en een SAT-codecommit; 60 dragen `[no-task]` | `git rev-list --count e22c59e..0243dfbfc -- docs/sat/decisions` |
| Wat veranderde er publiek bij de verhuizing? | De drie registerbestanden verdwenen uit `docs/sat/`, de gitlink kwam erbij en 88 bestanden werden gewijzigd. In 28 ADR-bestanden verving de commit het registerpad door `docs/sat/decisions/`: 23 Accepted, 3 Proposed, 2 Superseded (S9.29) | `git show --name-status 0c59f2db0`; status op de parent `1c6920b51` |
| Is de oude inhoud weg? | Nee. De versies tot aan de verhuizing staan in de publieke git-geschiedenis; die is niet herschreven | commit `0c59f2db0` (parent `1c6920b51`) |
| Wat doen de scripts zonder submodule? | Beide melden "SAT decision register not checked out (docs/sat/decisions, private submodule): skipped" en eindigen met exit 0 | `scripts/sat_corrections_index.py:157-160`; `scripts/sat_open_questions.py:99-102` |
| Wat doen de tests zonder submodule? | `skipTest`; de testrun blijft groen zonder dat register, index of wachtrij is gecontroleerd | `tests/test_sat_corrections_index.py:26-27`; `tests/test_open_questions_status.py:32-33` |
| Hoe komt een agent aan de inhoud? | Met toegang tot de privérepo: de post-checkout-hook initialiseert bij een nieuwe worktree alle submodules. Zonder toegang is de rang-1-bron niet leesbaar | `.githooks/README.md:36-41` |

Met submodule werkt de keten als voorheen. `sat_corrections_index.py --update` schrijft na elke nieuwe entry de index met per entry `source`, `kind`, `discord_link`, `supersedes` en `tasks` (`scripts/sat_corrections_index.py:8-30`). `sat_open_questions.py --update` ververst de Live queue; `--check` controleert sinds 2026-11-27 ook het grootboek: een open vraag-ID staat in één rij en één Discord-post hoort bij één open rij (`scripts/sat_open_questions.py:39-74`; `scripts/sat_open_questions.py:113-118`). Oude entries worden nooit herschreven; een latere entry noemt de entry die hij wijzigt (`.claude/rules/sat-ground-truth.md:23`). Skills en commands wijzen naar het nieuwe pad (`.claude/skills/implement-next-task/SKILL.md:142`; `.claude/commands/backlog_discord.md:33`). De dialoog zelf staat in §6.8.

### 9.9 De SAT-rangorde en de referentie (gewijzigd 2026-11-21 en 2026-11-28)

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
  R4["Rank 4, reference only:<br/>Alex Wijn SAT 5.1.0 in SAT-develop,<br/>thermo-nova-spec.md, 5.1.0 delta"]:::ext
  BUG["Code differs from a decision:<br/>the decision wins, the code is a bug"]:::stop
  ASK["Not found anywhere:<br/>write so, ask the SAT designer"]:::human

  Q --> R1 --> R2 --> R3 --> R4
  R2 -.-> BUG
  R4 --> ASK
```

| Rang | Bron | Waar | Bron van de regel |
|---|---|---|---|
| 1 | Besluiten en correcties van Sergeant D en SAT-besluiten van Robert | `docs/sat/decisions/sergeant-d-corrections.md` (privé) | `.claude/rules/sat-ground-truth.md:11-12` |
| 2 | Onze implementatie; bij een verschil met een besluit wint het besluit en is de code een bug | `src/OTGW-firmware/SAT*.ino`, `SATtypes.h`, de SAT-ADR's, `docs/sat/firmware-sat-spec.md` | `.claude/rules/sat-ground-truth.md:13` |
| 3 | OpenTherm-specificatie, de application notes (waaronder de Application Functional Specification v1.1f) en velddata van testers | `docs/opentherm specification/`, `other-projects/OT-Spec/`, captures | `.claude/rules/sat-ground-truth.md:14`; `.claude/rules/sat-ground-truth.md:21` |
| 4 | Referentie, niet leidend: Alex Wijns SAT op de laatste 5.x-release, en `thermo-nova-spec.md` | `other-projects/SAT-develop/`, `docs/sat/thermo-nova-spec.md` | `.claude/rules/sat-ground-truth.md:15` |

De referentie zelf verschoof in twee stappen:

| Datum | Gitlink `other-projects` | Inhoud van de SAT-map | Bron |
|---|---|---|---|
| tot 2026-11-21 | `770aa45` | `SAT-releases-thermo-nova/` op `7beaaf5` | vorige peildatum |
| 2026-11-21 | `2b01ba65` | `SAT-develop/` op develop `ba515c8` | commit `7085821c9` |
| 2026-11-28 | `206431dc` | `SAT-develop/` als release 5.1.0 = `9c2fad9`; de mapnaam is historisch | commit `002b88b75`; `.claude/rules/sat-ground-truth.md:15` |

De regels eromheen:

- **Verversen alleen bewust.** `SAT-develop/` wordt alleen bijgewerkt als er een nieuwere 5.x-release is, in één commit die tag en commit vastlegt in `UPSTREAM_COMMIT` en in de README van `other-projects` (`.claude/rules/sat-ground-truth.md:28`). De oude pinregel op `7beaaf5` is vervallen.
- **Oude citaten blijven geldig.** Citaten op `7beaaf5` of op develop `ba515c8` worden gecontroleerd in de volledige upstream-clone naast de repo, `../OTGW-reference/SAT-git` (`.claude/rules/sat-ground-truth.md:15`).
- **`thermo-nova-spec.md` is referentie.** Het document beschrijft de code op `7beaaf5`, het vertrekpunt van de port, en wordt niet opnieuw gedifft. Wat 5.1.0 anders doet staat in `docs/sat/alex-sat-5.1.0-delta.md`: 189 commits na `7beaaf5`, PWM en modusschakeling eerst, feiten en lezingen apart gemarkeerd (`docs/sat/alex-sat-5.1.0-delta.md:1-11`).
- **Een verwijzing is geen waarheid.** Verwijst Sergeant D naar thermo-nova of Alex Wijns code, dan is dat een reden om die code te lezen: het team geeft hem de feitelijke verschillen, voor- en nadelen en een advies (`.claude/rules/sat-ground-truth.md:21`).
- **Pariteitstests controleren nu niets.** Ze lezen de verdwenen map `other-projects/SAT-releases-thermo-nova/` en slaan zich over; wat ermee gebeurt is een open besluit voor Robert (ADR-292, `:293-300`).

Nieuwe SAT-documenten en onderzoek sinds 2026-11-15:

| Document | Inhoud | Omvang | Bron |
|---|---|---|---|
| `docs/sat/alex-sat-5.1.0-delta.md` (2026-11-28) | Verschillen van release 5.1.0 tegenover `7beaaf5`; referentiedocument onder ADR-292, zonder vergelijking met onze firmware | 111 regels | `docs/sat/alex-sat-5.1.0-delta.md:1-11` |
| `docs/sat/field-run-recipe-2.0.0.md` (2026-11-16) | Recept voor de veldruns die de 2.0.0-stable-gate dragen, met een korte publieke versie aan het eind | 59 regels | `docs/sat/field-run-recipe-2.0.0.md:1-6` |
| `docs/sat/sat-msgid-inventory.md` (2026-11-22) | Per SAT-regel welke OpenTherm-MsgID's hij leest en schrijft; alleen-lezen inventaris voor besluiten van Sergeant D | 100 regels | `docs/sat/sat-msgid-inventory.md:1-13` |
| `docs/sat/research/2026-11-22-room-oscillation.md` | Analyse, theorie, literatuur en simulatie van kameroscillatie; uitsluitend voorstellen, niets besloten | 167 regels | `docs/sat/research/2026-11-22-room-oscillation.md:1-3` |
| `docs/research/2026-11-20-flash-budget-step1-measurement.md` | Meting van het flashbudget (TASK-1955) | 1 notitie | commit `d18c9c8d4` |

### 9.10 Overige referenties, onderzoek en bewijs

| Kennisbron | Rol | Rangorde of gebruik | Bron |
|---|---|---|---|
| OpenTherm-specificatie v4.2 | Grondwaarheid voor protocolvragen | Eerste stap bij elke gebruikersbug; bij een ontwerpkeuze wint de spec | `.claude/rules/firmware-coding.md:153-159` |
| `other-projects/` | Referentie-implementaties: de ESP32-port (`OT-Thing-OTGW32/`), Alex Wijns SAT (`SAT-develop/`), de PIC-firmware 6.6 (`otgw-6.6/`) en otmonitor 6.6 (`otmonitor-6.6/`); daarnaast `OT-Spec/` voor de application notes | Tweede stap; alleen-lezen, nooit letterlijk kopiëren | `.claude/rules/navigation.md:42-49`; `.claude/rules/sat-ground-truth.md:14` |
| `docs/pic/pic-firmware-6.8-spec.md` | Wat de PIC 6.8 doet, voor pariteitswerk | Geschreven uit `otgw-6.8/gateway.asm` in dezelfde submodule | `docs/pic/pic-firmware-6.8-spec.md:1-12` |
| OpenTherm-library | Bronbibliotheek als submodule `src/libraries/OpenTherm` | Wijst sinds 2026-11-15 naar de eigen fork (`rvdbreemen/opentherm_library`) | `.gitmodules:4-6`; commit `9918e9b88` |
| Equipment matrix | Welke Data-ID's een ketel of thermostaat beantwoordde | Verplicht bij elke supportvraag over ondersteuning (directive 2026-11-11); een eigen capture gaat erboven | `.claude/rules/discord.md:26-31` |
| `docs/research/` | Spikes en onderzoek, 14 van de 16 notities met datum in de naam | Vrij gebruik; geen regel noemt de map. De regel "eerst open source zoeken" legt de vergelijking vast in de taaknotities, niet hier | `CLAUDE.md:64`; eigen telling 2026-11-29 |
| `tools/research/sat/` | Simulaties achter SAT-vragen; uit `scripts/` verhuisd met TASK-1634 | Geen operationele tooling | `tools/research/sat/README.md:1-12` |
| Replays door de echte SAT-code (nieuw 2026-11-26 en 2026-11-27, TASK-3101, TASK-3106) | `scripts/sat_selftune_replay.py` compileert het echte tunerblok van de SAT-zelftuning op de host en voert het de ticks van een capture, baseline tegen een variant. `tests/test_sat_selftune_replay_gate.py` legt de uitkomst vast op drie geanonimiseerde captures (alleen getallen) en faalt op twee mutanten van de tuner. `scripts/gen_sat_pwm_tap_replay.py` schrijft drie synthetische replay-fixtures (een warmwatertap aan het eind van de PWM-aan-fase, en een controle) die een host-test door het echte PWM-blok stuurt | De praktische vorm van de regel dat velddata onze implementatie valideert. Een replay is open loop, dus alleen de eerste beslissing en de venstergemiddelden zeggen iets. Zonder C++-compiler worden de gatetests overgeslagen, niet stil geslaagd; een bewuste tunerwijziging past golden-waarden en fixtures in dezelfde commit aan | `.claude/rules/sat-ground-truth.md:22`, `scripts/sat_selftune_replay.py:2-6`, `scripts/sat_selftune_replay.py:21-22`, `tests/test_sat_selftune_replay_gate.py:2-16`, `scripts/gen_sat_pwm_tap_replay.py:2-12`, `scripts/gen_sat_pwm_tap_replay.py:14-20` |
| `docs/evidence/` | Bewijs dat niet in een taaknotitie past | Vrij gebruik, geen regel | eigen telling 2026-11-29 |
| `OTGW-field-data` (buiten de repo, nieuw sinds 2026-11-15) | Benchruns, retro's en ledgers die de gidsen en taken als bewijsplek noemen | Niet in de repo; alleen als verwijzing zichtbaar | `docs/guides/agent-build-and-bench.md:124`; `docs/guides/agent-build-and-bench.md:209` |

Er zijn nu vier submodules: `src/libraries/SimpleTelnet`, `src/libraries/OpenTherm`, `other-projects` en `docs/sat/decisions` (`.gitmodules:1-13`). Bij de eerste checkout van een nieuwe worktree (`git worktree add`) initialiseert een post-checkout-hook ze allemaal, met `--reference ... --dissociate` naar de volledige kopie in de hoofd-worktree (`.githooks/README.md:36-41`). De externe kant van deze bronnen staat in hoofdstuk 11.

### 9.11 Welke vraag naar welke bron

| Vraag | Eerste bron | Daarna | Bron |
|---|---|---|---|
| Bestaat er al werk aan, wat is besloten, wat is het bewijs? | `backlog search "<topic>" --plain` | Taaknotities en eindsamenvatting | `CLAUDE.md:37-46` |
| Welk architectuurbesluit geldt hier? | `/adr-kit:context <topic>` | De ADR zelf in `docs/adr/` | `CLAUDE.md:178` |
| Welke SAT-taak is de volgende, en wie bezit welk SAT-bestand? | `docs/sat/sat-low-load-agent-handoff-2026-10-28.md` | De taakmetadata in de backlog, die leidend is voor afhankelijkheden | `CLAUDE.md:48`; `docs/sat/sat-low-load-agent-handoff-2026-10-28.md:3`, `:35` |
| Welk component bezit deze code, wat lees ik eerst? | `docs/c4/c4-context.md`, `docs/c4/c4-component.md` | Scenariotabel in de navigatieregel | `.claude/rules/navigation.md:10-40` |
| Wat roept X aan, hoe hangt de code samen? | `graphify query`, `path`, `explain` (graaf van juli) | `GRAPH_REPORT.md` bij een brede review | `CLAUDE.md:179` |
| Is dit bestand het lezen waard? | `.wolf/anatomy.md` | Grep of Glob als het ontbreekt | `.wolf/OPENWOLF.md:7-9` |
| Welke fout maakten we eerder? | `.wolf/cerebrum.md`, sectie Do-Not-Repeat | `.wolf/buglog.json` | `.wolf/OPENWOLF.md:13-15`; `.wolf/OPENWOLF.md:67` |
| Wat zegt het protocol? | OpenTherm-specificatie v4.2 | `other-projects/`, met Schelte Brons projecten voorop | `.claude/rules/firmware-coding.md:155-156` |
| Wat doet de PIC precies? | `docs/pic/pic-firmware-6.8-spec.md` | `otgw-6.6/` in `other-projects/` | `docs/pic/pic-firmware-6.8-spec.md:3`; `.claude/rules/navigation.md:48` |
| Werkt ketel of thermostaat X? | Equipment matrix | Capture van de gebruiker | `.claude/rules/discord.md:26-31` |
| Wat moet SAT doen? (gewijzigd 2026-11-21) | Het privéregister `docs/sat/decisions/sergeant-d-corrections.md` | Onze implementatie en de SAT-ADR's; dan OpenTherm-spec en velddata; anders een vraag aan Sergeant D | `.claude/rules/sat-ground-truth.md:10-15`; `.claude/rules/sat-ground-truth.md:19` |
| Hoe doet Alex Wijns SAT dit? | `other-projects/SAT-develop/` (release 5.1.0) | `docs/sat/alex-sat-5.1.0-delta.md`, `docs/sat/thermo-nova-spec.md` voor `7beaaf5` | `.claude/rules/sat-ground-truth.md:15`; `docs/sat/alex-sat-5.1.0-delta.md:1-11` |
| Welke SAT-vraag staat nog open? | Live queue in `docs/sat/decisions/open-questions.md` (privé) | De vragentabel in hetzelfde bestand | `scripts/sat_open_questions.py:2-6` |
| Welke directive geldt sinds wanneer? | `docs/process/directive-changelog.md` | `CLAUDE.md` bij twijfel (S9.10) | `docs/process/directive-changelog.md:8-34` |
| Hoe bouw, flash of bench ik? | `docs/guides/agent-build-and-bench.md` | `docs/guides/versioning-policy.md`, `docs/guides/worktrees.md` | `CLAUDE.md:189-191` |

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
  SD["SAT designer answers"]:::human
  SR["Register entry in the private repo<br/>index refreshed, pointer bumped"]:::ext
  Q3{"Architecture, contract<br/>or dependency change?"}:::gate
  AP["ADR Proposed<br/>four gates"]:::store
  AA["ADR Accepted<br/>maintainer reply by DM"]:::human
  I["Implement<br/>old versus fix evidence"]:::agent
  D["Task Done<br/>final summary per AC"]:::ship
  K["Knowledge update<br/>graphify, buglog, cerebrum"]:::store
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
| Melding wordt taak | `backlog task create` met labels `bug,needs-info` en een `--ref` naar de bron | `.claude/commands/check_otgw_issues.md:202-203` |
| Nieuw taak-ID | Het ID moet uniek zijn; `pre-commit` 1b en `pre-push` weigeren een dubbel ID (nieuw sinds 2026-11-15) | `.githooks/pre-commit:43-58`; `.githooks/pre-push:1-23` |
| Verzoek van een tester | Label `needs-maintainer-ok` en een notitie met de naam van de tester | `.claude/commands/backlog_discord.md:21` |
| Oppakken | `In Progress` als eerste actie, daarna `/adr-kit:context`; voor SAT het register | `CLAUDE.md:40`; `.claude/skills/implement-next-task/SKILL.md:141-143` |
| SAT-antwoord | Genummerde entry in het privéregister vóór de implementatie, index en Live queue verversen, de gitlink bumpen; daarna een backlogtaak per besluit. Publiek verschijnt alleen het entrynummer | `.claude/rules/sat-ground-truth.md:23`; `.claude/rules/sat-ground-truth.md:25`; `.claude/rules/sat-ground-truth.md:12` |
| ADR | Proposed bij de taak zelf, nooit door de agent zelf geaccepteerd; acceptatie door Robert, standaard als antwoord op een DM (hoofdstuk 10) | `.claude/skills/implement-next-task/SKILL.md:161`; `CLAUDE.md:18-19` |
| Done | AC's met bewijs uit dezelfde sessie, eindsamenvatting per AC | `CLAUDE.md:50` |
| Kennis bijwerken | `graphify update src`, entry in `buglog.json`, les in `cerebrum.md`; in git is dat sinds 2026-11-15 niet zichtbaar (§9.5, §9.6) | `.claude/skills/implement-next-task/SKILL.md:238-239` |
| Documentatie | `/update-docs-2x`, standalone of in releasemodus, met fase 3C voor C4 | `.claude/skills/update-docs-2x/SKILL.md:174-181` |

### 9.13 Spanningen

De nummers van de vorige versie zijn waar mogelijk behouden; S9.17 en hoger zijn nieuw sinds 2026-11-15. De rijen S9.8 t/m S9.11 en S9.16 overlappen met hoofdstuk 8 en 10 en staan hier met eigen citaten.

| # | Spanning | Ene kant | Andere kant | Leidend |
|---|---|---|---|---|
| S9.1 | De codegraaf is verouderd en het voorgeschreven commando ververst de getrackte graaf niet | `CLAUDE.md:179`: "After changing `src/` run `graphify update src`" | Rapport van 2026-07-26, 0 commits sinds 2026-11-15 tegen 196 `src`-commits; de grootste knoop is een bestand dat niet meer bestaat (`graphify-out/GRAPH_REPORT.md:1`; `graphify-out/GRAPH_REPORT.md:105`). Volgens een taaknotitie schrijft het commando naar `src/graphify-out/`, dat gitignored is (`.gitignore:117-121`; `backlog/tasks/task-1707 - OT-Direct-gateway-mode-own-reads-and-commands-only-in-alternative-slots-as-on-the-PIC-follow-up-of-TASK-1701.md:47`) | C4 boven graphify (`CLAUDE.md:179`) |
| S9.2 | De OpenWolf-hooks lezen de buglog in een ander formaat dan het bestand heeft | Het bestand is een JSON-lijst met 224 entries (`.wolf/buglog.json:1-3`) | De hooks lezen `{bugs: [...]}`; de buglog-waarschuwing, de automatische bug-detectie en de lege-buglog-melding falen stil (`.wolf/hooks/pre-write.js:77-92`; `.wolf/hooks/post-write.js:244-256`; `.wolf/hooks/session-start.js:60-68`) | De bestandsinhoud; de hooks passen er niet bij |
| S9.3 | Buglog-ID's zijn niet uniek | `.wolf/OPENWOLF.md:72`: `"id": "bug-NNN"` | 224 entries, 219 unieke ID's (`.wolf/buglog.json:1-3`) | `OPENWOLF.md` |
| S9.4 | `anatomy.md` bevat secties buiten de repo | `.wolf/cerebrum.md:152-153`: zulke secties verwijderen vóór een commit, omdat de repo publiek is | In de gecommitte versie liggen 171 van de 283 secties buiten de repo (99 met `../`, 72 met een absoluut Windows-pad); de commit van 2026-11-23 voegde één regel toe en liet ze staan (`.wolf/anatomy.md:6-25`; commit `9f0ccba38`) | `.wolf/cerebrum.md:153` |
| S9.5 | `cerebrum.md` beschrijft de eigen hooks onjuist | `.wolf/cerebrum.md:153`: "OpenWolf records every file read" | Van de hooks schrijft alleen `post-write.js` in `anatomy.md`; `post-read.js` werkt alleen `_session.json` bij (`.wolf/hooks/post-write.js:41-104`; `.wolf/hooks/post-read.js:65`) | De hookcode |
| S9.6 | Kop en budget van `cerebrum.md` zijn achterhaald | Kop "Last updated: 2026-08-23" (`.wolf/cerebrum.md:5`); budget 2.000 tokens (`.wolf/config.json:51-52`) | Entries tot 2026-11-15, 46.662 bytes (`.wolf/cerebrum.md:102`) | De inhoud |
| S9.7 | `cerebrum.md` spreekt de backlogconfiguratie tegen | `.wolf/cerebrum.md:60`: `backlog task edit` "AUTO-COMMITS in the dev worktree" | `auto_commit: false` (`backlog/config.yml:10`; `docs/guides/backlog-cli.md:147`) | `backlog/config.yml` |
| S9.8 | De blokkeermelding van de guard verwijst naar de verboden MCP-server | `CLAUDE.md:20`; `CLAUDE.md:35`: alleen de `backlog`-CLI | "Use the Backlog MCP server instead" (`.claude/hooks/backlog-mcp-guard.py:49-58`) | `CLAUDE.md` |
| S9.9 | De werkregel is strenger dan de hook | `CLAUDE.md:24`; `CLAUDE.md:48`: het taakbestand moet gestaged zijn | De hook accepteert ook een al getrackt taakbestand (`.githooks/commit-msg:8-11`; `.githooks/commit-msg:103-139`) | De hook als feitelijke handhaving; `CLAUDE.md` als werkregel |
| S9.10 | `directive-changelog.md` loopt achter | `CLAUDE.md:18-19`; `CLAUDE.md:62`: vragen per DM (route sinds 2026-11-12), DM als standaard en interactief alleen per batch | Regel 26 zegt nog "interactively"; rijen ontbreken voor de DM-route (2026-11-12), de DM-standaard (2026-11-26), het privéregister (2026-11-21) en de equipment matrix (2026-11-11); de rijen van 2026-11-21 en 2026-11-28 staan niet in datumvolgorde (`docs/process/directive-changelog.md:17-18`; `docs/process/directive-changelog.md:26`; `.claude/rules/sat-ground-truth.md:12`; `.claude/rules/discord.md:26`) | `CLAUDE.md` en de regelbestanden |
| S9.11 | De tabel "Where the rest lives" mist een regelbestand | Vier regelbestanden in de tabel (`CLAUDE.md:181-193`) | `.claude/rules/openwolf.md` bestaat en geldt op alle bestanden (`.claude/rules/openwolf.md:1-4`) | De bestanden in `.claude/rules/` |
| S9.12 | De referentieset in `other-projects` is per bron anders beschreven | Vier mappen (`.claude/rules/navigation.md:42-49`) | Ook `OT-Spec/` (`.claude/rules/sat-ground-truth.md:14`); ook `otgwmcu`, HA `opentherm_gw` en `pyotgw` (`.claude/rules/firmware-coding.md:156`); ook `otgw-6.8` en `OTGW-documentation` (`docs/pic/pic-firmware-6.8-spec.md:5-9`) | `other-projects/README.md`, niet uitgecheckt in deze checkout |
| S9.13 | Geen regel voor de bewijsmappen | `CLAUDE.md:21`: afvinken alleen met bewijs | Een voorschrift waar bewijsbestanden horen is niet gevonden in de repo; `docs/evidence/` telt 98 bestanden en een deel van het bewijs staat buiten de repo in `OTGW-field-data` (`docs/guides/agent-build-and-bench.md:209`) | Geen; taaknotities zijn de vaste plek |
| S9.14 | Labels zijn een vrij vocabulaire | `backlog/config.yml:4`: `labels: []` | 163 verschillende labels op actieve taken (was 135); de gids noemt voor de wachtmarkers ook oudere varianten zoals `needs-decision` en `waiting-for-field` (`docs/guides/backlog-cli.md:141-143`) | `docs/guides/backlog-cli.md` voor de wachtmarkers |
| S9.15 | De Live queue toonde bij nieuwere vragen geen onderwerp | Op HEAD niet meer toetsbaar: het bestand is privé | In de laatste publieke versie hadden 127 rijen vier in plaats van vijf kolommen (`git show 0c59f2db0^:docs/sat/open-questions.md`; `scripts/sat_open_questions.py:31-33`) | De tabel is het record |
| S9.16 | De gegenereerde ADR-index wijkt af van de frontmatter | Frontmatter: 228 Accepted, 48 Superseded, 2 Amended (`scripts/adr_governance.py:73-82`) | README-samenvatting: 231 Accepted, 45 Superseded, 1 Amended (`docs/adr/README.md:1201-1207`) | De frontmatter (`CLAUDE.md:80`); zie hoofdstuk 10 |
| S9.17 | De rang-1-bron voor SAT is in een publieke checkout niet leesbaar, en de tests die haar bewaken slaan zich dan over | `.claude/rules/sat-ground-truth.md:24`: lees het register vóór elk SAT-besluit | Zonder submodule bestaat het bestand niet; scripts melden "skipped" met exit 0 en tests gebruiken `skipTest` (`scripts/sat_corrections_index.py:157-160`; `tests/test_open_questions_status.py:32-33`) | De regel; het register is privé op een maintainer-directive (`.claude/rules/sat-ground-truth.md:12`). Een groene testrun zegt zonder submodule niets over register en wachtrij |
| S9.18 | Drie SAT-documenten noemen thermo-nova nog de grondwaarheid | `.claude/rules/sat-ground-truth.md:13`; `.claude/rules/sat-ground-truth.md:15`: onze implementatie op rang 2, thermo-nova-spec als referentie | Kop "SAT specification (thermo-nova, ground truth)" (`docs/sat/thermo-nova-spec.md:1`); "That thermo-nova code is the ground truth" (`docs/sat/firmware-sat-spec.md:8`); "The thermo-nova code is the ground truth" (`docs/sat/sat-comparison.md:1-3`) | De SAT-regel en ADR-292 |
| S9.19 | OpenWolf schrijft bijhouden voor, maar in git staat het stil | "Bug Logging (MANDATORY)" (`.wolf/OPENWOLF.md:53-69`); `.claude/skills/implement-next-task/SKILL.md:238-239` | Geen commit op `cerebrum.md` of `buglog.json` sinds 2026-11-15; één anatomy-regel (commit `9f0ccba38`); 88 commits met fix, fixes of fixed in de onderwerpregel in dezelfde periode (`git log --no-merges --format=%s e22c59e..0243dfbfc`) | Niet te beslissen uit de repo; vastgesteld is alleen dat de getrackte bestanden stilstaan |
| S9.20 | De nummersprong heeft op `dev` geen uitleg | Geen bestand voor `TASK-2046` t/m `TASK-2907`; ADR-269 t/m ADR-289 ontbreken (`ls backlog/tasks`; `ls docs/adr/ADR-[0-9]*.md`) | De reden staat alleen in een commit op de onderzoeksbranch en in één taaknotitie (commit `157181663`; `task-2908:38`) | Commit `157181663` verklaart de sprong; het ontbreken van een vindplaats op `dev` is een documentatiegat |
| S9.21 | TASK-3042 belooft een mapping die niet in de repo staat, en de optieletters lopen uiteen | "see docs/process/task-id-renumbering-2026-11.md after the run" (`task-3042:47`); hernummeren is in het voorstel optie A (`task-3042:45`) | Het bestand bestaat niet in `docs/process/`; de lijst staat buiten de repo. De uitvoeringsnotitie noemt het besluit "Robert B" (`task-3042:49`) | De uitvoeringsnotitie en commit `78571bc20` voor wat er is gedaan |
| S9.22 | ADR-292 noemt een oudere referentie dan de regel | ADR-292: Alex Wijns SAT op `develop`, snapshot op `ba515c8` (`:150-153`) | De regel van 2026-11-28: de laatste 5.x-release, 5.1.0 = `9c2fad9` (`.claude/rules/sat-ground-truth.md:15`); een README-notitie bij de ADR meldt de verversing (`docs/adr/README.md:911`) | De SAT-regel (latere directive); de rangorde is ongewijzigd en een Accepted ADR wordt niet bewerkt |
| S9.23 | ADR-292 citeert een privé-entry letterlijk | `.claude/rules/sat-ground-truth.md:12`: publieke ADR's noemen entries op nummer "and never quote them" | ADR-292 citeert entry 449 woordelijk (`:102-104`) | De regel; herstel van een Accepted ADR kan alleen via een nieuwe ADR, een besluit voor Robert |
| S9.24 | De skill `analyze-capture` en het command `/backlog_discord` volgen nog de oude rangorde | `.claude/rules/sat-ground-truth.md:13`: onze implementatie is rang 2; `.claude/rules/sat-ground-truth.md:21`: vergelijken met Alex Wijns SAT als referentie | "the firmware is never the source of truth for SAT behaviour"; een uitspraak "needs a thermo-nova citation" (`.claude/skills/analyze-capture/SKILL.md:59-61`); de registerentry bevat een "comparison with thermo-nova and the firmware" (`.claude/commands/backlog_discord.md:20`) | De SAT-regel |
| S9.25 | Het markercommentaar van het SAT-blok noemt het verkeerde bestand | "identical in CLAUDE.md and AGENTS.md" (`.claude/rules/sat-ground-truth.md:5`) | De test vergelijkt het regelbestand met `AGENTS.md` (`tests/test_sat_ground_truth_block.py:1-5`; `tests/test_sat_ground_truth_block.py:30-37`) | De test en de werkelijke bestanden |
| S9.26 | De gegenereerde index draagt het oude registerpad | `REGISTER` wijst naar `docs/sat/decisions/` (`scripts/sat_corrections_index.py:38`) | `render()` schrijft `"register": "docs/sat/sergeant-d-corrections.md"` in de index (`scripts/sat_corrections_index.py:151-154`) | Het werkelijke pad op regel 38 |
| S9.27 | Pariteitstests melden groen zonder iets te vergelijken | `run_tests.py` rapporteert ze als geslaagd (ADR-292, `:298`) | Ze lezen de verdwenen map `other-projects/SAT-releases-thermo-nova/` en slaan zich over (ADR-292, `:293-297`) | Open besluit voor Robert volgens ADR-292 |
| S9.28 | Een onderzoeksdocument verwijst naar de vervangen ADR | ADR-196 is Superseded door ADR-292 | "see the SAT ground-truth rules; ADR-196" (`docs/sat/research/2026-11-22-room-oscillation.md:3`) | ADR-292 |
| S9.29 | De verhuizing van het register bewerkte de tekst van Accepted ADR's | `.claude/adr-kit-guide.md:110`: van een Accepted ADR mogen alleen de Status-regel en een toegevoegde Status History-overgang veranderen | Commit `0c59f2db0` verving het registerpad in 28 ADR-bestanden, waarvan 23 Accepted, bijvoorbeeld in de Context van ADR-197 (`docs/adr/ADR-197-sat-pid-v3-controller-supersedes-adr-069.md:96`) | De ADR-regel; een padcorrectie zonder inhoudswijziging is een uitzondering die nergens is vastgelegd, een besluit voor Robert |

De tellingen van register en wachtrij hangen sinds 2026-11-21 af van de bron: op HEAD is niets te tellen, de laatste publieke versie is commit `1c6920b51`, en latere standen blijken alleen uit de onderwerpregels van de pointer-bumps. Dit document gebruikt voor de wachtrij de ROW-regex van `scripts/sat_open_questions.py:20`.

> **Voor de plaat:** de kennisbank is zone 4 van plaat A, links: een witte archiefkast (rand `#d5dce2`) met acht laden van boven naar beneden, elk met zijn icoon uit de beeldbrief: boek met bladwijzer (regels), stempel op dossiermap (ADR's en ADR-kit), geneste rechthoeken (C4-kaart), gebonden logboek (SAT-register), rij genummerde kaartjes (open vragen), kanbanbord (Backlog), wolvenkop boven een kaartenbak (OpenWolf) en een knopennetwerk (codegraaf). Nieuw in deze versie: de laden van het SAT-register en de open vragen krijgen een klein slot en een gestreepte rand, als teken dat ze in een privé-submodule liggen en de publieke kast alleen de entrynummers toont; op de Backlog-lade staat een klein label "unique id" bij het kanbanbord voor de twee nieuwe ID-controles. Eén grijze lijn met twee punten verbindt de kast met de waakvlam in het midden. De zandloper op de graphify-lade (graaf van juli) blijft een wens; de externe referenties (OpenTherm-spec, Alex Wijns SAT 5.1.0) staan als ronde grijze badges in de onderband.

---

## 10. De ADR-kit

De ADR-kit is de open-source toolkit van de maintainer waarmee dit project architectuurbesluiten schrijft, toetst en bewaakt (`tools/adr-kit/.claude-plugin/plugin.json:2-11`). Agents schrijven een ADR als `Proposed`; `Accepted` wordt hij pas na expliciete goedkeuring door Robert (maintainer), en daarna verandert de inhoud niet meer (`.claude/adr-kit-guide.md:49-56`, `CLAUDE.md:178`). Tussen 2026-11-15 en 2026-11-29 groeide het corpus van 245 naar 289 ADR's; 40 ADR's werden in die periode Accepted: 32 nieuwe die nog Accepted zijn, de vijf eerder Proposed ADR-218, 236, 237, 241 en 248, en ADR-252, 290 en 296, die daarna Superseded werden (§10.3, §10.8). Geen enkele nieuwe ADR is binding (§10.7). De automatische bewaking die werkelijk draait, is nog steeds repo-eigen: `scripts/adr_governance.py` met `tests/test_adr_governance.py` in de workflow `adr-governance.yml`, de `check_*`-poorten van `evaluate.py` in `evaluate.yml`, en sinds 2026-11-26 een tijdcontrole in de `commit-msg`-hook (`.github/workflows/adr-governance.yml:53-60`, `.github/workflows/evaluate.yml:31-34`, `.githooks/commit-msg:85-101`). De pre-commit-stap van de kit zelf staat sinds 2026-05-31 standaard uit (`.githooks/pre-commit:67-70`).

### 10.1 Wat het is en waar het staat

De kit bestaat in dit project op vier plekken, elk met een eigen versie. Alleen de geïnstalleerde plugin voert werk uit; de rest is naslag of spiegel.

| Plek | Versie | Rol | Bron |
|---|---|---|---|
| Plugin `adr-kit@rvdbreemen-adr-kit` | Niet vastgelegd in de repo. Een notitie van 2026-11-06 noemt 0.61.0 op de machine van de maintainer; op 2026-11-28 is de CLI gebruikt als 0.61.1 (gewijzigd 2026-11-28) | Ingeschakeld per project; levert skills, subagent, de `adr`-CLI, `adr-index`, `adr-suggest` en de hooktemplate uit de plugin-cache | `.claude/settings.json:121-123`, `.wolf/cerebrum.md:106`, `backlog/tasks/task-3164 - ADR-supersession-metadata-gap-ADR-305-replaces-ADR-252-and-ADR-296-in-full-but-the-frontmatter-does-not-say-so.md:36`, `.claude/adr-kit-guide.md:186` |
| Projectgids `.claude/adr-kit-guide.md` | 0.30.5, ongewijzigd | Platte Markdown-kopie van de pluginhandleiding, leesbaar voor hooks, CI en agents buiten Claude Code | `.claude/adr-kit-guide.md:1-3` |
| Repokopie `bin/adr-*` | 8 scripts, `adr-judge` "v0.12.0+", ongewijzigd | Lokale kopieën van de CLI-scripts; `bin/adr`, `adr-index`, `adr-suggest` en `adr-guardian` zitten er niet bij | `bin/adr-judge:1-35`, `.wolf/cerebrum.md:106` |
| Gevendorde spiegel `tools/adr-kit/` | 0.11.0 van 2026-04-25, ongewijzigd (46 getrackte bestanden) | Oude kopie van de kit-repo: skills, agent, instructions, `bin/adr-lint`, schemas, tests. Het opruimplan van 2026-11-20 noemt hem "a stale vendored copy" en plant verwijdering als commit C5; op HEAD is dat niet uitgevoerd (nieuw sinds 2026-11-15) | `tools/adr-kit/.claude-plugin/plugin.json:4`, `tools/adr-kit/CHANGELOG.md:7`, `docs/plans/2026-11-20-repo-cleanup-plan.md:120`, `docs/plans/2026-11-20-repo-cleanup-plan.md:128` |

De licentie is MIT en de bron is `https://github.com/rvdbreemen/adr-kit` (`tools/adr-kit/.claude-plugin/plugin.json:9-11`). Sinds 2026-11-20 zegt de ADR-README uitdrukkelijk dat de Copilot-skill in `.github/skills/adr/` voor Copilot-gebruikers blijft bestaan en dat voor Claude Code de plugin leidend is (`docs/adr/README.md:1145`).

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
    CORPUS["docs/adr/ADR-NNN-*.md<br/>289 files"]:::store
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
| `/adr-kit:context <topic>` | skill | Geeft de relevante Accepted ADR's voor een onderwerp; in de cyclus sinds 2026-07-09 (TASK-708) | `CLAUDE.md:178`, `backlog/archive/tasks/task-708 - choreadr-kit-adopt-adr-kit-context-once-available-—-wire-into-agent-prompts.md:34` |
| `bin/adr-context` | script | Zoeker achter de skill, met vijf gewogen signalen: exact trefwoord 0,40, domeintag 0,25, gerelateerde besluiten 0,15, status 0,10, recentheid 0,10 | `bin/adr-context:1-14`, `bin/adr-context:228-249` |
| `/adr-kit:adr` | skill | Schrijft één ADR, delegeert aan `adr-generator` en draait de vier poorten; het model mag hem zelf aanroepen | `.claude/adr-kit-guide.md:29` |
| `adr-generator` | subagent | Schrijft één volledig ADR-bestand; schrijft geen code en bewerkt geen andere bestanden. Model `sonnet` in de gevendorde kopie; het model van de geïnstalleerde versie is niet gevonden in de repo | `tools/adr-kit/agents/adr-generator.md:1-12` |
| `/adr-kit:judge`, `/adr-kit:guardian` | commando | Diff beoordelen tegen ADR's; gezondheidssweep. Het model mag ze zelf aanroepen | `.claude/adr-kit-guide.md:30`, `.claude/adr-kit-guide.md:36` |
| `/adr-kit:init`, `lint`, `migrate`, `setup`, `upgrade`, `install-hooks` | commando | Bootstrap, poorten linten, legacy-ADR's herschrijven, CLAUDE.md-blok, migratie, hooks. Alleen door de gebruiker aan te roepen | `.claude/adr-kit-guide.md:28-35` |
| `adr new`, `answer`, `accept --confirm`, `supersede` | CLI (plugin) | Aanmaken, open vragen beantwoorden, accepteren met strikte lint, vervangen. `adr supersede OLD --by NEW` zet status, `superseded_by` en `supersedes` in de frontmatter en regenereert `README.md`, `ADR-INDEX.md` en `ADR-INDEX.json` (praktijk beschreven sinds 2026-11-28). Geen instructiebestand beschrijft deze CLI; hij staat alleen in taaknotities en Status Histories | `task-3164:36`, `backlog/tasks/task-1805 - OT-Direct-gateway-mode-rewrites-MsgID-0-bits-1-2-4-5-and-6-like-the-PIC-HW-SM-BW-CE-H2-new-ADR-superseding-ADR-208.md:38`, `:44` |
| `bin/adr-lint` | script | De vier poorten als CLI; standaard Completeness en Consistency, Evidence en Clarity via `--gates` | `bin/adr-lint:1-27`, `.claude/adr-kit-guide.md:47` |
| `bin/adr-judge` | script | Toetst een diff tegen de Enforcement-blokken van Accepted ADR's; exit 0 schoon, 1 schending, 2 configuratiefout | `bin/adr-judge:1-35` |
| `bin/adr-quality`, `adr-status`, `adr-retire`, `adr-audit`, `adr-generate-scripts` | script | Score per poort, dashboard, kandidaten voor herbeoordeling, scan op beslisvormige artefacten, validatiescripts uit Enforcement-blokken | `bin/adr-quality:1-13`, `bin/adr-status:1-10`, `bin/adr-retire:1-13`, `bin/adr-audit:1-23`, `bin/adr-generate-scripts:1-15` |
| `instructions/adr.coding.md`, `adr.review.md` | instructies | Regels voor coderen (wanneer een ADR, supersede of amend) en de benoemde reviewchecks | `.claude/adr-kit-guide.md:187-188`, `tools/adr-kit/instructions/adr.coding.md:36-43` |
| Guardian | hook plus commando | Meldt bij SessionStart dat een gezondheidsronde aan de beurt is: cheap dagelijks en gratis, llm tweewekelijks na kostenbevestiging. Blokkeert nooit | `.claude/adr-kit-guide.md:138-153` |
| Sessies `otgw-architect` en `otgw-docs` (nieuw sinds 2026-11-15) | sessienaam | Schrijven sinds half november veel ADR's en leggen de overgangen vast ("recorded by Agent: Claude (otgw-architect)"); `otgw-docs` voerde `adr supersede` uit voor ADR-252 en ADR-296. Een agentdefinitie voor deze namen is niet gevonden in de repo | `docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:63-75`, `task-3164:36` |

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
| 1. Aanleiding | Architectuurwijziging, nieuwe of vervangen dependency, wijziging van API-contract of build-tooling. Niet voor refactors, bugfixes of kleine features binnen bestaande patronen | ontwikkelagent | `CLAUDE.md:109-110` |
| 2. Nummer | De coördinator reserveert het volgende ADR-nummer | coördinator | `task-1805:38` |
| 3. Proposed | `/adr-kit:adr`, `adr-generator` of `adr new` schrijft `docs/adr/ADR-NNN-kebab-titel.md` met status Proposed en een Status History (`changed_via: adr-kit`) | subagent of ADR-sessie | `.claude/adr-kit-guide.md:49-56`, `docs/adr/ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md:57-65` |
| 4. Vier poorten | Completeness, Evidence, Clarity, Consistency. De eerste en de laatste zijn deterministisch, de middelste twee heuristisch | `adr-lint`, `adr accept` | `.claude/adr-kit-guide.md:38-47` |
| 5. Goedkeuring | Robert accepteert elke ADR afzonderlijk. De acceptatievraag gaat standaard per Discord-DM; vraagt Robert in de coördinatorsessie zelf om interactieve vragen, dan geldt dat alleen voor die batch en stempelt de coördinator elk antwoord met `date` (gewijzigd 2026-11-26) | Robert | `CLAUDE.md:18-19` |
| 6. Accepted | `adr accept --confirm` draait een strengere lint dan de maplint: niet-uitgeschreven acroniemen en onbekende Enforcement-sleutels blokkeren. De Status History krijgt een regel met Roberts letterlijke antwoord en het kanaal | beherende sessie | `.wolf/cerebrum.md:107`, `ADR-300:66-70` |
| 7. Immutabel | Alleen de Status-regel en een aangevulde Status History mogen nog veranderen | iedereen | `.claude/adr-kit-guide.md:102-110` |
| 8. Supersede of amend | Supersede als het oude besluit vervalt; amend als het blijft staan en één aspect smaller of breder wordt. De frontmatter noemt alleen volledige vervangingen; een gedeeltelijke staat alleen in de proza (conventie uit TASK-3164, 2026-11-28; een notitie daarover in de README is nog niet geschreven) | nieuwe ADR, `adr supersede` | `tools/adr-kit/instructions/adr.coding.md:36-43`, `task-3164:40`, `task-3164:46` |

De vier poorten in één oogopslag (`.claude/adr-kit-guide.md:42-47`):

| Poort | Toetst | Aard |
|---|---|---|
| Completeness | Alle verplichte secties aanwezig en gevuld; bestandsnaam en kopnummer kloppen | deterministisch |
| Evidence | Context of References noemt minstens één concreet artefact | heuristisch |
| Clarity | Decision noemt één concrete keuze, gebiedende wijs, geen slagen om de arm | heuristisch |
| Consistency | Bestandsnaam, kopnummer en kruisverwijzingen kloppen; geen dubbele nummers | deterministisch |

De regel "Never self-approve" staat letterlijk in de gids (`.claude/adr-kit-guide.md:55`) en de ontwikkelcyclus herhaalt hem: een Proposed ADR via adr-kit, "never self-accepted" (`.claude/skills/implement-next-task/SKILL.md:160-161`).

**Het kanaal van de acceptatie in de praktijk.** Van de 40 ADR's die tussen 2026-11-15 en 2026-11-29 Accepted werden, noemt de eerste Accepted-regel in de Status History dit kanaal:

| Kanaal | Aantal | Voorbeeld | Bron |
|---|---|---|---|
| Antwoord op een Discord-DM | 19 | ADR-305: Roberts DM-antwoord op de vraag die de ADR en de commit noemde | `docs/adr/ADR-305-sat-mode-switching-exits-and-the-end-of-cycle-verdict-follow-thermo-nova-start-in-continuous-pwm-after-3-0-c-over-for-60-s-no-fail-safe-and-no-start-gate.md:55-59` |
| Interactief in een sessie, doorgegeven door de coördinator | 17 | ADR-300: "interactive answer to the coordinator, relayed" | `ADR-300:66-70` |
| `AskUserQuestion` in de coördinatorsessie | 2 (ADR-292, ADR-293) | ADR-292, 2026-11-21 | `docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:73-77` |
| Geen kanaal genoemd | 2 (ADR-290, ADR-296) | ADR-290: `changed_via: unrecorded` | `docs/adr/ADR-290-opt-in-cloud-telemetry-from-the-gateway.md:46-50` |

Twee kanttekeningen bij de datum. Het frontmatterveld `date` is geen ontstaansdatum: bij een overgang via de adr-kit-lifecycle wordt het meestal herschreven naar de datum van die overgang (ADR-165 kreeg 2026-11-26), maar niet altijd (ADR-196 werd op 2026-11-21 Superseded en houdt 2026-10-24) (`docs/adr/ADR-165-optimal-request-parallelism-esp32s3-webui-rest.md:4-5`, `docs/adr/ADR-196-sat-behaviour-ground-truth-sergeant-d-s-recorded-decisions-then-pinned-thermo-nova-then-specs-then-firmware.md:4`). En een tijd in het commitonderwerp wordt sinds 2026-11-26 door een hook getoetst (§10.6).

### 10.4 Projectconfiguratie: `docs/adr/.adr-kit.json`

Het bestand is sinds 2026-11-15 ongewijzigd.

| Instelling | Waarde | Waarom | Bron |
|---|---|---|---|
| `template.profile` | `canonical` (sinds 2026-09-06) | Het standaardprofiel `madr` maakte ADR's die de eigen Completeness-poort niet haalden; gemeten op ADR-177 | `docs/adr/.adr-kit.json:6-9` |
| `template.required_sections` | Context, Decision, Alternatives Considered, Consequences, Related Decisions, References | De canonieke zeven zonder Status-kop, omdat het project Status als vette inline-regel schrijft (overschreven 2026-08-25) | `docs/adr/.adr-kit.json:4`, `docs/adr/.adr-kit.json:8-17` |
| `strict_from` | `ADR-082` | ADR 1 t/m 81 hebben een oudere structuur en worden adviserend gelint | `docs/adr/.adr-kit.json:2`, `docs/adr/.adr-kit.json:20` |
| `severity` | Completeness, Evidence en Clarity `advisory_before_strict_from`; Consistency `always_strict` | Dubbele nummers en afwijkende bestandsnamen zijn op elke leeftijd fouten | `docs/adr/.adr-kit.json:2`, `docs/adr/.adr-kit.json:29-34` |
| `judge.pre_commit_timeout_ms` | 45000 | Budget voor de niet-blokkerende prestatiewaarschuwing; de LLM-pas duurt ongeveer 30 s | `docs/adr/.adr-kit.json:24-27` |

Het bestand bevat geen `judge.llm_enabled` en geen `guardian`-blok (`docs/adr/.adr-kit.json:1-35`).

Nieuwere ADR's volgen een rijker sjabloon dan de zes verplichte secties: 173 ADR's hebben een `## Status History`, 115 een `## Decision Contract` en 106 een `## Open Questions` (telling op de koppen in `docs/adr/ADR-*.md`; voorbeeld `ADR-300:57-76`). Een strikte lint over de hele map slaagt niet: op 2026-11-28 gaf `adr-lint --strict-from ADR-305 docs/adr` exit 1 door 39 oudere ADR's, terwijl 128 ADR's strikt slaagden (`task-3164:38`).

### 10.5 Enforcement-blokken en `adr-judge`

Een ADR kan eindigen met een sectie `## Enforcement`: een JSON-blok dat `bin/adr-judge` leest (`.claude/adr-kit-guide.md:58-60`).

| Sleutel | Betekenis | Bron |
|---|---|---|
| `forbid_pattern` | Regex mag niet matchen op een toegevoegde diffregel | `.claude/adr-kit-guide.md:77` |
| `forbid_import` | Zelfde engine; de naam legt de bedoeling vast | `.claude/adr-kit-guide.md:78` |
| `require_pattern` | Regex moet minstens één keer matchen in de inhoud na de diff van een bestand onder `path_glob` | `.claude/adr-kit-guide.md:79` |
| `llm_judge: true` | Claude Sonnet toetst de diff tegen de Decision-tekst; één batchaanroep voor alle zulke ADR's | `.claude/adr-kit-guide.md:80`, `bin/adr-judge:731-750` |
| geen blok | De judge slaat de ADR stil over | `.claude/adr-kit-guide.md:81` |

Van de 289 ADR's hebben er 62 een Enforcement-sectie (was 58). Daarvan hebben 43 een JSON-blok: 27 met minstens één niet-lege declaratieve regel, 17 met `llm_judge: true`, 7 met beide. De andere 19 hebben alleen proza, zoals "Guideline-level under ADR-080" (`docs/adr/ADR-115-per-board-constants-in-boards-h.md:158`); ADR-163 gebruikt een afwijkend schema met `rules`. Nieuw met een Enforcement-sectie sinds 2026-11-15 zijn ADR-234, ADR-255, ADR-262 en ADR-267 (meting: `^## Enforcement` per ADR en het eerste `json`-blok in die sectie geparsed, peildatum 2026-11-29). Een voorbeeld is ADR-177, dat string-API's op de ruwe PIC-bytes verbiedt (`docs/adr/ADR-177-keep-the-pic-byte-stream-verbatim-from-the-serial-task-to-every-consumer.md:218-236`).

**Staat `adr-judge` aan in pre-commit? Nee.** De kit ontwerpt de pre-commit-stap in twee passen: de declaratieve pas altijd aan, de LLM-pas opt-in sinds v0.17.0 via `judge.llm_enabled: true` of `ADR_KIT_LLM=1` (`.claude/adr-kit-guide.md:85-90`, `.claude/adr-kit-guide.md:94-96`). Dit project wijkt daarvan af: de hele judge-stap staat sinds 2026-05-31 standaard uit ("by user request") en draait alleen met `ADR_KIT_HOOK_DISABLE=0 git commit` (`.githooks/pre-commit:67-70`). Staat hij aan, dan kiest de hook de hoogste `adr-judge` uit de plugin-cache, niet `bin/adr-judge` van de repo, en geeft hij `--llm` mee (`.githooks/pre-commit:87-105`). De adviserende `adr-suggest`-stap staat sinds dezelfde datum uit (`.githooks/pre-commit:121-124`). De nieuwe sectie 1b van dezelfde hook (2026-11-25, uniek taak-ID) raakt de ADR-stappen niet (`.githooks/pre-commit:43-58`).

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
  REVIEW["Reviewer team<br/>binding ADRs lens"]:::agent
  COMMIT["git commit"]:::store

  subgraph HOOK["pre-commit hook"]
    BUMP["1 and 1b. Bump check and unique task id<br/>active"]:::gate
    JUDGE["2. adr-judge declarative and LLM pass<br/>off by default since 2026-05-31"]:::ext
    SUGG["3. adr-suggest advisory<br/>off by default"]:::ext
  end

  MSG["commit-msg pass 1b<br/>no future time in docs adr subject<br/>new 2026-11-26"]:::gate
  PUSH["Push to dev or PR"]:::store

  subgraph CI["GitHub Actions"]
    GOVCI["adr-governance.yml<br/>lint --strict, index-check, unit tests<br/>only on ADR paths"]:::gate
    EVAL["evaluate.yml<br/>evaluate.py --quick"]:::gate
  end

  BIND["Binding ADR check_* gates<br/>ADR-088, 091, 097, 146<br/>plus ADR-265 pacer check"]:::gate
  REFS["check_adr_references_resolve<br/>every ADR-NNN must exist"]:::gate
  LISTS["CLAUDE.md and AGENTS.md lists<br/>equal to frontmatter"]:::gate
  INFO["check_adr_gates<br/>INFO only"]:::ext
  LOCAL["Binding host tests and RTC check<br/>ADR-201, 217, 239, 242<br/>local run_tests.py and build only"]:::ext
  BLOCK["Blocked: fix or supersede"]:::stop
  OK["Change lands on dev"]:::ship

  DESIGN --> CODE --> REVIEW --> COMMIT
  COMMIT --> BUMP
  BUMP -.-> JUDGE
  JUDGE -.-> SUGG
  BUMP --> MSG
  MSG -->|"future time"| BLOCK
  MSG --> PUSH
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

Gestippelde knopen blokkeren in CI niets: de judge staat uit, `check_adr_gates` meldt alleen, en de binding host-tests en de RTC-check draaien alleen in de lokale testrun en de lokale build. De vaste lagen zijn:

| Laag | Wat het toetst | Blokkeert | Bron |
|---|---|---|---|
| `.githooks/commit-msg` Pass 1b (nieuw 2026-11-26, TASK-3098) | Een onderwerp dat met `docs(adr)` of `docs(skill)` begint en `Robert` of `Accepted` noemt, mag geen tijd `YYYY-MM-DD HH:MM` of `YYYY-MM-DD ~HH:MM` dragen die later is dan de author date. Aanleiding: een onderwerp "ADR-265 Accepted (Robert, 2026-11-26 ~01:10)" dat om 00:44 geschreven was. Een geplande slotnotatie zonder datum en een tijd in het verleden passeren. Test: `tests/test_commit_subject_time.py`, 8 tests | ja, lokaal; te omzeilen met `OTGW_TASKID_HOOK_DISABLE=1` | `.githooks/commit-msg:85-101`, `scripts/check_commit_subject_time.py:1-11`, `scripts/check_commit_subject_time.py:19-49`, `.githooks/README.md:46`, commit `aaf69458c` |
| `scripts/adr_governance.py lint` | `superseded_by` bestaat, status past bij `superseded_by`, wederkerigheid, en een binding Accepted ADR die een `check_*`-naam noemt, heeft die poort in `evaluate.py` of `tests/` | ja, met `--strict` in CI | `scripts/adr_governance.py:1-19`, `scripts/adr_governance.py:145-166` |
| `scripts/adr_governance.py index-check` | Elke ADR staat precies één keer als link in `docs/adr/README.md` | ja | `scripts/adr_governance.py:134-141`, `scripts/adr_governance.py:170-179` |
| `tests/test_adr_governance.py` | 17 tests; onder meer dat de binding-lijst in `CLAUDE.md` gelijk is aan de frontmatter en woordelijk gelijk aan `AGENTS.md` | ja | `tests/test_adr_governance.py:151-172` |
| `.github/workflows/adr-governance.yml` | Draait de drie bovenstaande bij PR's en, sinds TASK-1626, bij push naar `dev`; alleen bij wijzigingen in `docs/adr/**`, het script, de test of de workflow. Van de 380 Python-tests is dit de enige die CI automatisch draait | ja | `.github/workflows/adr-governance.yml:11-60` |
| `.github/workflows/evaluate.yml` | `evaluate.py --quick` bij PR's en elke push naar `dev`, met de `check_*`-poorten van de binding ADR's 088, 091, 097 en 146 | ja, bij FAIL | `.github/workflows/evaluate.yml:3-34`, `evaluate.py:3869-3892` |
| `evaluate.py check_adr_references_resolve` | Elke `ADR-NNN`-verwijzing in `docs/adr/*.md` en in de firmwarebron wijst naar een bestaand ADR-bestand; een regel met `future`, `proposed` of `TBD` geldt als vooruitverwijzing. Op 2026-11-21 was dit een echte blokkade: ADR-268 noemde ADR-263 en ADR-290, die alleen op een lane bestonden, en beide bestanden zijn daarom naar `dev` gehaald | ja, FAIL | `evaluate.py:2301-2310`, `evaluate.py:2357-2369`, `evaluate.py:3893`, commit `97a243b7a` |
| Lokale host-tests en RTC-check | `tests/test_board_detect_persist_gate.py` (ADR-201), `tests/test_bridge25238_sat_filter.py` (ADR-217), `tests/test_otd_loop_task_commands.py` (ADR-242) via `python scripts/run_tests.py`; `scripts/check_rtc_layout.py` (ADR-239) via `build.py`. Geen workflow draait ze; `build.yml` bouwt met `pio run` | alleen lokaal | `CLAUDE.md:26`, `CLAUDE.md:87-90`, `build.py:2704-2711`, `.github/workflows/build.yml:73-74` |
| `evaluate.py check_adr_gates` | ADR-080-audit: elke Accepted ADR noemt een poortmarker of draagt een classificatielabel | nee, alleen INFO | `evaluate.py:357-369`, `evaluate.py:3769-3808` |

`evaluate.py` telt nu 43 checkfuncties (was 42). De nieuwe, `check_mqtt_pacer_wiring`, hoort bij ADR-265 en noemt zichzelf guideline-level, maar geeft FAIL en draait in `--quick` (`evaluate.py:1976-1994`, `evaluate.py:3888`; zie S10.14).

### 10.7 Binding en structurele ADR's

ADR-080 is de meta-regel: een nieuwe ADR op patroonniveau noemt zijn CI-poort in `evaluate.py` of `tests/`, of draagt in de Status-regel het label guideline-level (`CLAUDE.md:112`). ADR-080 zelf is Accepted sinds 2026-04-19, met `binding: false` en `gate: null` (`docs/adr/ADR-080-binding-adr-rules-must-have-a-ci-gate.md:1-17`). De frontmatter `binding: true` is de bron van waarheid (`CLAUDE.md:80`).

De bindende set is sinds 2026-11-15 ongewijzigd: geen van de 44 nieuwe ADR's draagt `binding: true`. De nieuwe ADR's die een regel voor agents vastleggen, kiezen uitdrukkelijk voor guideline-level: ADR-292 ("no CI gate checks whether a SAT decision followed this rule"), ADR-300 (de host-test onder Verification is de poort, niet `evaluate.py`), ADR-265 en ADR-305 (`ADR-292:59-62`, `ADR-300:53-55`, `docs/adr/ADR-265-pace-every-deferrable-mqtt-bulk-publisher-through-one-shared-pacer-that-limits-packets-per-flush.md:43`, `ADR-305:44`).

| Binding ADR | Onderwerp | Poort volgens `CLAUDE.md` | Bron |
|---|---|---|---|
| ADR-088 | MQTT status-burst en cooldown | drie `check_*` in `evaluate.py` | `CLAUDE.md:81` |
| ADR-091 | Drift van design-systeemklassen | `check_design_system_drift`; `CLAUDE.md` noemt WARN, de code geeft al FAIL (zie S10.9) | `CLAUDE.md:82`, `evaluate.py:2144-2148` |
| ADR-097 | MQTT-publicatie per bron | `check_ps_summary_master_topic_gate` | `CLAUDE.md:83` |
| ADR-101 | Platte MQTT-topics per waarde | `bin/adr-judge` | `CLAUDE.md:84` |
| ADR-146 | Geen ArduinoJson | `check_no_arduinojson` | `CLAUDE.md:85` |
| ADR-177 | PIC-bytestroom ongewijzigd | declaratieve regels van adr-judge | `CLAUDE.md:86` |
| ADR-201 | Borddetectie bewaart alleen een positief PIC-oordeel | `tests/test_board_detect_persist_gate.py` | `CLAUDE.md:87` |
| ADR-217 | Poort 25238 filtert bij SAT aan | `tests/test_bridge25238_sat_filter.py` | `CLAUDE.md:88` |
| ADR-239 | Eerste 32 bytes RTC-geheugen voor safeboot | `scripts/check_rtc_layout.py` en test | `CLAUDE.md:89` |
| ADR-242 | Eén schrijver voor OT-Direct-state | `tests/test_otd_loop_task_commands.py` | `CLAUDE.md:90` |

Twaalf ADR's dragen `binding: true`; tien zijn Accepted en precies die staan in de lijst (`CLAUDE.md:80-90`, afgedwongen door `tests/test_adr_governance.py:164-172`). ADR-122 en ADR-124 zijn binding maar Superseded. De structurele ADR's (044, 051, 056, 077, 078, 079, 080, 081, 090, 167, 180) worden bij de PR beoordeeld en hebben geen automatische poort (`CLAUDE.md:92-103`).

**Aantallen op de peildatum 2026-11-29** (status uit de eerste regel `status:` van de frontmatter, zoals `scripts/adr_governance.py:73-76` hem eerst leest; maanden geteld op het frontmatterveld `date:`):

| Meetpunt | 2026-11-15 | 2026-11-29 |
|---|---|---|
| Genummerde ADR's | 245 (ADR-001 t/m ADR-248; 227, 234 en 243 ontbraken) | 289 (ADR-001 t/m ADR-311; 227 en 269 t/m 289 ontbreken) |
| Accepted | 196 | 228 |
| Superseded | 40 | 48 |
| Proposed | 5 (ADR-218, 236, 237, 241, 248) | 8 (ADR-267, 303, 306, 307, 308, 309, 310, 311) |
| Rejected | 2 (ADR-142, 144) | 3 (ADR-142, 144, 304) |
| Amended | 2 (ADR-011, 140) | 2 (ADR-011, 140) |
| `binding: true` | 12, waarvan 10 Accepted | 12, waarvan 10 Accepted; 0 nieuw |
| Met Enforcement-sectie | 58 (40 JSON: 24 declaratief, 17 `llm_judge: true`, 7 beide; 18 proza) | 62 (43 JSON: 27 declaratief, 17 `llm_judge: true`, 7 beide; 19 proza) |
| ADR's met `date:` in oktober en november 2026 | 40 en 43 (tot de 15e) | 40 en 88 |
| Checkfuncties in `evaluate.py` | 42 | 43 |

De gegenereerde index in de README telt anders: 231 Accepted, 45 Superseded, 1 Amended en 1 "Superseded by adr-124" (`docs/adr/README.md:1199-1209`; zie S10.7).

De sprong van ADR-268 naar ADR-290 is geen vergissing. Een mergecommit van 2026-11-19 op de branch `research/cloud-recording` meldt dat de coördinator voor het research-werk het blok ADR-290 t/m ADR-299 had gereserveerd en hernummert daar de research-ADR 243 naar ADR-290 (commit `157181663`, niet op `dev`). ADR-290 kwam op 2026-11-21 om 03:49 naar `dev` (commit `97a243b7a`); de volgende ADR op `dev` werd ADR-291, dezelfde dag (commit `891bdb32f`), en daarna liep de nummering op `dev` door het gereserveerde blok heen tot ADR-311. Geen getrackt bestand verwijst naar ADR-269 t/m ADR-289.

### 10.8 Nieuwe ADR's sinds 2026-11-15

Er kwamen 44 ADR-bestanden bij: ADR-234 en ADR-243 (op 2026-11-14 en 2026-11-15 geschreven, na de vorige peildatum op `dev` geland; commits `92fc8fec7` en `3d1c59ff3`), ADR-249 t/m ADR-268 en ADR-290 t/m ADR-311. Daarvan zijn er nu 32 Accepted, 8 Proposed, 3 Superseded (ADR-252, 290, 296) en 1 Rejected (ADR-304). Tussen de twee peildata raakten 129 commits `docs/adr`; 106 hadden een `docs(adr)`-onderwerp, waarvan 65 met `[no-task]` (meting: `git log e22c59e..HEAD`).

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f

  A292["ADR-292 Accepted<br/>SAT ground truth"]:::ship
  A196["ADR-196 Superseded"]:::stop
  A300["ADR-300 Accepted<br/>REST admission, up to 4"]:::ship
  A165["ADR-165 Superseded"]:::stop
  A268["ADR-268 Accepted<br/>retire diagRec"]:::ship
  A213["ADR-213 Superseded"]:::stop
  A214["ADR-214 Superseded"]:::stop
  A257["ADR-257 Accepted<br/>no BLE without PSRAM"]:::ship
  A222["ADR-222 Superseded"]:::stop
  A305["ADR-305 Accepted<br/>SAT mode switching"]:::ship
  A252["ADR-252 Superseded"]:::stop
  A296["ADR-296 Superseded"]:::stop
  A218["ADR-218 Accepted"]:::ship
  A290["ADR-290 Superseded"]:::stop
  A306["ADR-306 Proposed"]:::gate
  A307["ADR-307 Proposed"]:::gate

  A292 -->|"supersedes"| A196
  A300 -->|"supersedes"| A165
  A268 -->|"supersedes"| A213
  A268 -->|"supersedes"| A214
  A257 -->|"supersedes"| A222
  A305 -->|"supersedes"| A252
  A305 -->|"supersedes"| A296
  A218 -->|"supersedes"| A290
  A306 -.->|"amends"| A305
  A307 -.->|"amends"| A305
```

De acht vervangingen van deze periode staan in het diagram; ADR-304 is de enige afwijzing: Robert koos een andere releasevolgorde, en ADR-298 bleef zoals geschreven (`docs/adr/ADR-304-one-beta-carries-the-adr-298-guards-the-new-partition-table-and-remote-telemetry-together-partly-supersedes-adr-298-release-order.md:34-35`, commit `3faa9c5a7`).

De belangrijkste nieuwe ADR's. Status en datum komen per rij uit de frontmatter van het ADR-bestand, regels 4-5 (`docs/adr/ADR-NNN-*.md:4-5`); de titel staat op regel 3.

| ADR | Status, datum | Besluit in één regel | Relatie | Kanaal van acceptatie |
|---|---|---|---|---|
| **ADR-292** | Accepted, 2026-11-21 | SAT-grondwaarheid: de vastgelegde besluiten en onze implementatie zijn leidend, de SAT van Alex Wijn (auteur van de SAT-integratie) is referentie. Guideline-level; `tests/test_sat_ground_truth_block.py` bewaakt alleen de tekst van de regel | vervangt ADR-196 | `AskUserQuestion` in de coördinatorsessie (`ADR-292:73-77`) |
| **ADR-300** | Accepted, 2026-11-26 | Het apparaat laat REST-verzoeken toe op gemeten geheugenbehoefte, tot 4 tegelijk; de web-UI houdt hoogstens open wat het apparaat in `rest_max_inflight` meldt, 2 als het niets meldt. De kernregel in `CLAUDE.md:23` volgt deze ADR; de firmware op HEAD houdt `REST_MAX_INFLIGHT` nog op 2 met verwijzing naar ADR-165 en meldt geen `rest_max_inflight` (`src/OTGW-firmware/restAPI.ino:44`; zie S10.16) | vervangt ADR-165, vult ADR-184 aan | interactief, doorgegeven (`ADR-300:66-70`) |
| ADR-305 | Accepted, 2026-11-28 | SAT-modusschakeling, exits en het eindoordeel van een cyclus volgen volgens de titel thermo-nova, een ontlening via een gewoon besluit zoals de SAT-regel toestaat (`.claude/rules/sat-ground-truth.md:21`): start in continu, PWM na 3,0 °C boven de vraag gedurende 60 s. Guideline-level met een testpoort | vervangt ADR-252 en ADR-296 volledig, delen van ADR-249, 254, 236, 297 en 251 (`ADR-305:44`) | DM (`ADR-305:55-59`) |
| **ADR-307** | Proposed, 2026-11-28 | SAT-PWM en modusschakeling volgen op een aantal punten Alex Wijns SAT 5.1.0; de punten die botsen met het register staan als Open Questions (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:38-48`) | vult ADR-305 aan | nog niet geaccepteerd |
| ADR-306 | Proposed, 2026-11-28 | De marge van continu naar PWM is de gebruikersinstelling `satpwmswitchmargin` met standaardwaarde 3,0 | vult ADR-305 aan | nog niet geaccepteerd |
| ADR-308, 310, 311 | Proposed, 2026-11-28 | SAT-reeks: zelfafstelling telt een uur op zeer laag vermogen mee; een alleen-lezen stooklijnadvies over 7 dagen; koud setpoint 22 voor vloerverwarming | 308 vult ADR-205 aan, 311 vult ADR-199 aan | nog niet geaccepteerd |
| ADR-309 | Proposed, 2026-11-28 | `flash_esp.py` weigert een onvolledige imageset; de toestemmingstekst voor telemetrie is in de eerste telemetrie-beta in elk taalpakket Engels | vult ADR-298 en ADR-299 aan | nog niet geaccepteerd |
| ADR-303 | Proposed, 2026-11-27 | BLE-kindapparaten in Home Assistant verlopen na 1260 s zonder waarden | vervangt ADR-102 gedeeltelijk, alleen voor BLE-sensoren | nog niet geaccepteerd |
| ADR-267 | Proposed, 2026-11-20 | Nagle aan voor de WebSocket-socket bij het verbinden | vervangt niets | nog niet geaccepteerd |
| ADR-298 | Accepted, 2026-11-26 | De 4MB-appslot groeit naar 2304K en LittleFS krimpt naar 704K, met een eenmalige USB-migratie | vult ADR-191 aan | interactief, doorgegeven |
| ADR-299, ADR-302 | Accepted, 2026-11-26 en 2026-11-27 | Remote telemetry is opt-in en wordt gevraagd; wat wel en nooit wordt verzameld, toestemming met een versie, 30 dagen bewaren, verwijderen op verzoek | ADR-302 bouwt voort op ADR-299 (`docs/adr/ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md:68`) | 299 interactief; 302 DM |
| ADR-265, ADR-266 | Accepted, 2026-11-26 en 2026-11-25 | Eén gedeelde pacer voor uitstelbare MQTT-bulkpublicaties; Nagle aan voor de espMqttClient-socket. ADR-265 heeft een eigen check in `evaluate.py` | vervangen niets | interactief, doorgegeven (`ADR-265:66-70`) |
| ADR-268 | Accepted, 2026-11-25 | diagRec vervalt; de lokale ring van de remote-telemetry-recorder wordt de ene lokale diagnostische recorder | vervangt ADR-213 en ADR-214 (`docs/adr/ADR-268-retire-diagrec-the-remote-telemetry-recorder-s-local-ring-becomes-the-one-local-diagnostic-recorder.md:43`) | interactief, doorgegeven |
| ADR-264, ADR-301 | Accepted, 2026-11-20 en 2026-11-27 | espMqttClient komt als gevendorde kopie van een gepinde tag uit de eigen fork; ESPAsyncWebServer 3.11.2 krijgt een patch voor een statische recursieve mutex | 264 vervangt ADR-187 gedeeltelijk en vult ADR-186 aan | DM |
| ADR-304 | Rejected, 2026-11-27 | Eén beta met de ADR-298-guards, de nieuwe partitietabel en remote telemetry samen | zou ADR-298 gedeeltelijk vervangen | afgewezen per DM |

De overige nieuwe Accepted ADR's zijn SAT-regelbesluiten (ADR-234, 249, 250, 251, 253, 254, 259, 260, 293, 297), de vorstbeveiliging bij SAT uit (ADR-294), web-UI- en Home Assistant-besluiten (ADR-255, 256, 262, 291), een OT-Direct-besluit (ADR-243) en geheugen- en verbindingsbesluiten (ADR-257, 258, 261, 263, 295) (titels op regel 3 van elk ADR-bestand).

Twee van deze ADR's laten zien hoe immutabiliteit in de praktijk uitpakt. ADR-292 noemt als referentie nog de `develop`-tak van Alex Wijns SAT; sinds de directive van 2026-11-28 is dat de laatste 5.x-release. Omdat de ADR niet meer verandert, staat die verversing als notitie "Reference refreshed" in de handmatige README-hub en in de SAT-regel, met de zin dat de rangorde gelijk blijft (`ADR-292:150-153`, `docs/adr/README.md:911`, `.claude/rules/sat-ground-truth.md:15`). En ADR-259 werd op 2026-11-18 omgezet van "partly supersedes ADR-197" naar "amends ADR-197", om een lintclaim van gelijktijdige vervanging te vermijden (commit `0d8e26b22`).

### 10.9 De kit in de ontwikkelcyclus

```mermaid
sequenceDiagram
  participant Dev as Developer agent
  participant Kit as adr-kit plugin
  participant Coord as Coordinator
  participant Rob as Robert, maintainer
  participant Rev as Reviewer team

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
  Dev->>Rev: uncommitted diff, step 6
  Rev-->>Dev: findings on CLAUDE.md rules and binding ADRs
```

| Moment | Gebruik van de kit | Bron |
|---|---|---|
| Ontwerp (stap 2) | `/adr-kit:context <topic>`; het plan respecteert de teruggegeven Accepted ADR's. Voor SAT leest de agent daarnaast het register; ADR-292 bestaat mede zodat `/adr-kit:context` de SAT-rangorde vindt | `.claude/skills/implement-next-task/SKILL.md:141-143`, `CLAUDE.md:178`, `ADR-292:181-182` |
| Zelfreview (stap 3) | Een architectuurwijziging, nieuwe dependency of wijziging van API- of MQTT-contract krijgt een Proposed ADR; sinds 2026-10-20 hoort die bij de taak zelf | `.claude/skills/implement-next-task/SKILL.md:160-161`, `.wolf/cerebrum.md:178` |
| Coderen | De regels van `instructions/adr.coding.md` | `CLAUDE.md:178` |
| Review (stap 6) | Eén reviewer toetst op projectregels en regressies, waaronder de binding ADR's; `CLAUDE.md` vraagt de benoemde checks van `instructions/adr.review.md` | `.claude/skills/implement-next-task/SKILL.md:211`, `CLAUDE.md:178` |
| Acceptatie en vervanging | `adr accept --confirm` en `adr supersede` uit de plugin; de laatste regenereert README en index. De handmatige themalink in de README blijft nodig voor de index-check | `task-3164:36`, `docs/adr/README.md:1192-1195`, `scripts/adr_governance.py:134-141` |
| Commit | Het onderwerp van een `docs(adr)`-commit mag geen tijd noemen die nog niet geweest is | `.githooks/commit-msg:85-101` |

### 10.10 Spanningen

Alle tien spanningen van de vorige versie bestaan nog; de citaten zijn bijgewerkt. S10.11 t/m S10.17 zijn nieuw sinds 2026-11-15. Volgens `CLAUDE.md` is `CLAUDE.md` leidend waar instructiebestanden elkaar tegenspreken (`CLAUDE.md:15`); waar de regel en de code uiteenlopen, staat in de laatste kolom wat feitelijk geldt.

| # | Spanning | Kant A | Kant B | Leidend |
|---|---|---|---|---|
| S10.1 | Aantal reviewchecks | `CLAUDE.md:178`: "the six named ADR checks of `instructions/adr.review.md`" | `.claude/adr-kit-guide.md:114`: "apply these seven checks (Check 7 added in v0.12)" en `.claude/adr-kit-guide.md:188`. De gevendorde v0.11.0 heeft er zes (`tools/adr-kit/instructions/adr.review.md:3-78`) | `CLAUDE.md` als instructie; de gids beschrijft de nieuwere plugin |
| S10.2 | Poort van ADR-101 en ADR-177 | `CLAUDE.md:84` en `CLAUDE.md:86` noemen `bin/adr-judge` als poort; `.githooks/README.md:17-20` beschrijft de adr-kit-gate als actieve eerste pas | `.githooks/pre-commit:67-70`: "DISABLED 2026-05-31 by user request". Geen workflow draait adr-judge, en `adr_governance.py lint` toetst alleen `check_*`-namen (`scripts/adr_governance.py:159-163`) | Feitelijk de hookcode: deze twee binding ADR's hebben geen automatische poort; besluit voor Robert |
| S10.3 | Kit-ontwerp tegenover de projecthook | `.claude/adr-kit-guide.md:89-90`: declaratieve pas "always-on", LLM-pas "opt-in as of v0.17.0"; de docstring van de repokopie zegt "opt-out via ADR_KIT_NO_LLM=1" (`bin/adr-judge:12`) | `.githooks/pre-commit:70` schakelt beide passen samen uit; staat de stap aan, dan geeft `.githooks/pre-commit:105` altijd `--llm` mee | De hookcode |
| S10.4 | CI-bereik van de lijstcontrole | `CLAUDE.md:80`: de test faalt als de binding-lijst afwijkt | `.github/workflows/adr-governance.yml:20-33`: de workflow start niet bij een wijziging in alleen `CLAUDE.md` of `AGENTS.md`; dan bewaakt alleen een lokale testrun de lijst | De workflowcode; de padenlijst aanvullen is een besluit voor Robert |
| S10.5 | Meerdere versies naast elkaar, en een CLI zonder instructie | `tools/adr-kit/.claude-plugin/plugin.json:4`: 0.11.0; `.claude/adr-kit-guide.md:1`: 0.30.5; `/adr-kit:context` is verplicht (`CLAUDE.md:178`) maar staat niet in de commandotabel van de gids (`.claude/adr-kit-guide.md:24-36`) | `.wolf/cerebrum.md:106`: 0.61.0; `task-3164:36`: 0.61.1. De `adr`-CLI die alle statusovergangen doet, staat in geen enkel instructiebestand, alleen in taaknotities (`task-1805:38`, `task-3164:36`) | `CLAUDE.md` (commando gebruiken); de spiegel en de gids lopen achter |
| S10.6 | ADR-formaat | `CLAUDE.md:107`: "Status / Context / Decision / Consequences / Related" | `docs/adr/.adr-kit.json:8-17` eist zes secties, waaronder Alternatives Considered en References; nieuwere ADR's hebben daarnaast Status History, Decision Contract en Open Questions (`ADR-300:57-76`) | `.adr-kit.json`, omdat `adr accept` die afdwingt |
| S10.7 | Status volgens index en frontmatter | `docs/adr/README.md:1199-1209`: 231 Accepted, 45 Superseded, 1 Amended, 1 "Superseded by adr-124" | Frontmatter: 228, 48 en 2 (`scripts/adr_governance.py:72-82`). ADR-124 en ADR-141 staan in de index als Accepted (frontmatter Superseded), ADR-140 als Accepted (frontmatter Amended), ADR-122 met een afwijkende status. Ook `adr supersede` op 2026-11-28 zette dit niet recht. Waarom de generator afwijkt, is niet gevonden in de repo: `adr-index` staat niet in `bin/` (`.wolf/cerebrum.md:106`) | De frontmatter (`CLAUDE.md:80`; `adr_governance.py` leest hem eerst) |
| S10.8 | Guardian-state | `.claude/adr-kit-guide.md:180`: "gitignored, per-machine" | `docs/adr/.adr-kit-state.json:1-33` wordt getrackt (`git ls-files`) en bevat nudges uit juli 2026 | De gids als bedoeling; trackingstatus herzien |
| S10.9 | Ernst van de ADR-091-poort | `CLAUDE.md:82`: "WARN for one release, TASK-480 promotes to FAIL" | `evaluate.py:2147-2148`: "Grace release complete (TASK-480): actionable drift is now FAIL"; de regel in `CLAUDE.md` en `AGENTS.md` is verouderd | De code (FAIL) |
| S10.10 | Binding betekent niet: in CI | `CLAUDE.md:80`: binding ADR's zijn "enforced by `evaluate.py` or tests" | Geen workflow draait `tests/test_*.py` buiten `test_adr_governance.py`, of `scripts/check_rtc_layout.py` (`.github/workflows/adr-governance.yml:60`, `.github/workflows/build.yml:73-74`, `.github/workflows/evaluate.yml:31-34`); ADR-201, 217, 239 en 242 hangen af van de lokale testrun en build (`CLAUDE.md:26`) | `CLAUDE.md` als regel; CI dekt hem niet |
| S10.11 (nieuw) | Immutabiliteit tegenover een padvervanging | `CLAUDE.md:178`: "immutable: supersede, never edit"; `.claude/adr-kit-guide.md:110`: alleen de Status-regel en een aangevulde Status History mogen veranderen | Commit `0c59f2db0` (registerverhuizing, 2026-11-21) verving het registerpad in de tekst van 28 ADR-bestanden, waarvan 23 toen Accepted, ook in Context- en Decision-alinea's. Het is een mechanische padcorrectie, maar de regel kent zo'n uitzondering niet | `CLAUDE.md:178`; of padcorrecties zijn toegestaan, is een besluit voor Robert |
| S10.12 (nieuw) | ADR-292 citeert een privé-registerentry | `.claude/rules/sat-ground-truth.md:12`: publieke ADR's verwijzen naar entries op nummer "and never quote them" (2026-11-21) | `ADR-292:102-104` citeert een entry letterlijk; de ADR werd geaccepteerd in commit `621b7d061`, na de verhuizing in commit `0c59f2db0` | De regel; een Accepted ADR is immutabel, dus herstel kan alleen via een nieuwe ADR |
| S10.13 (nieuw) | Kanaal van de acceptatie | `CLAUDE.md:62`: "Never use AskUserQuestion or another blocking question"; `CLAUDE.md:19` staat interactieve antwoorden alleen toe als Robert er in de coördinatorsessie zelf om vraagt, per batch (2026-11-26, commit `03b4e44d4`) | ADR-292 en ADR-293 zijn op 2026-11-21 via `AskUserQuestion` geaccepteerd (`ADR-292:73-77`); 13 van de 17 interactief geaccepteerde ADR's dateren van vóór de batchregel. Of Robert daar zelf om vroeg, staat niet in de Status History | `CLAUDE.md:19` als latere regel; de eerdere gevallen liggen vóór die uitzondering |
| S10.14 (nieuw) | "Guideline-level" met een blokkerende check | `evaluate.py:2571-2572` bij ADR-180: guideline-level "so it never fails the build"; `CLAUDE.md:112`: guideline-level is het alternatief voor een CI-poort | `evaluate.py:1976-1991`: `check_mqtt_pacer_wiring` noemt ADR-265 guideline-level en geeft FAIL, in `--quick` (`evaluate.py:3888`) | De code: de check blokkeert; het label is niet eenduidig |
| S10.15 (nieuw) | Datum in frontmatter en index | Frontmatter ADR-196: `date` 2026-10-24 (`docs/adr/ADR-196-sat-behaviour-ground-truth-sergeant-d-s-recorded-decisions-then-pinned-thermo-nova-then-specs-then-firmware.md:4`) | Index: 2026-11-21 (`docs/adr/README.md:1409`). Bij 35 ADR's toont de index een andere datum dan de frontmatter; hoe de generator de datum kiest, is niet gevonden in de repo | Niet vastgelegd; `adr_governance.py` leest de frontmatter |
| S10.16 (nieuw) | Verouderde tekst in en rond Accepted ADR's | ADR-292 is Accepted (`ADR-292:51`) en ADR-300 verving ADR-165 (`CLAUDE.md:23`) | De kop van ADR-292 zegt nog "(proposed successor to ADR-196)" en de Status-tekst "written on acceptance, not now" (`ADR-292:47`, `ADR-292:53-57`); `.claude/skills/implement-next-task/SKILL.md:156` noemt nog "the 2-concurrent-API rule"; de firmware houdt `#define REST_MAX_INFLIGHT 2` met het commentaar "ADR-165: empirically confirmed hard ceiling" en meldt geen `rest_max_inflight` (`src/OTGW-firmware/restAPI.ino:44`; `rest_max_inflight` komt in `src/` niet voor); de docstring van `tests/test_thermo_nova_pin.py:7-8` noemt nog ADR-196 en de pin als SAT-grondwaarheidsregel | De Status-regel en `CLAUDE.md:23`; de code loopt achter op Accepted ADR-300, en zolang het apparaat niets meldt, geldt voor de web-UI de terugval van 2 |
| S10.17 (nieuw) | Beschrijving van de hooks en de governance-tooling | `.githooks/README.md:15`: pre-commit heeft "Two passes", met de adr-kit-gate als eerste; `scripts/adr_governance.py:4-5` noemt zichzelf "pending the adr-kit CLI (TASK-422/424)"; `docs/adr/README.md:1145` plaatst `.adr-kit.json` "in the repo root" | De hook heeft vier secties in de volgorde bump, taak-ID, adr-judge, adr-suggest, en de twee ADR-secties staan uit (`.githooks/pre-commit:14-124`); de `adr`-CLI is in gebruik (`task-3164:36`); het bestand staat in `docs/adr/.adr-kit.json` | De hookcode en de werkelijke locatie |

> **Voor de plaat:** de ADR-kit is de tweede lade van de archiefkast in de linkerkolom "KNOWLEDGE & RULES", met het icoon uit de beeldbrief: een stempel met vinkje op een dossiermap (`docs/process/agentic-setup-image-brief.md:87`, `:182`). Kleur de lade wit met grijze rand zoals de andere kennisbronnen; het stempel staat voor de regel dat alleen de maintainer een ADR accepteert. Voeg geen eigen lijnsoort toe: de lade hangt aan de bestaande grijze lijn met twee punten tussen BlueFlame Bot en "KNOWLEDGE & RULES" (`docs/process/agentic-setup-image-brief.md:211`), en de ADR-poorten vallen onder de okerschildjes van station 5 "evaluate · tests" (`:195`).

---

## 11. Externe bronnen en integraties

De agentlaag praat met de buitenwereld via zeven soorten verbindingen: communicatiekanalen, kennisbronnen, distributie, toolchains en registries, AI-diensten, apparaten op het LAN en een verzamelpunt in de cloud dat besloten maar nog niet op `dev` is. Bijna al die verbindingen beginnen op één Windows-werkplek: daar draait de Discord-MCP, daar staan het bot-token en de webhook-URL, daar is `gh` ingelogd en daar staat de bewijsmap `OTGW-field-data` (`docs/guides/discord-mcp-server.md:12-19`, `.claude/skills/implement-next-task/SKILL.md:57`, `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md:15`). Sinds 2026-11-15 zijn er drie verschuivingen: het SAT-beslisregister staat in een privé-repo (2026-11-21), Alex Wijns SAT is van tweede waarheid naar referentie gegaan (2026-11-21, sinds 2026-11-28 op de laatste 5.x-release), en alle metingen tegen units draaien op een NAS in plaats van op de laptop (2026-11-21) (`.claude/rules/sat-ground-truth.md:11-15`, `docs/guides/agent-build-and-bench.md:135-140`). Hoofdstuk 6 beschrijft hoe BlueFlame Bot de kanalen bewaakt; dit hoofdstuk is het register van alle koppelingen, met adres, toegang, richting, sleutelnaam, doel, gebruiker en bron.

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
  PB["PocketBase behind<br/>Cloudflare Tunnel<br/>decided, not on dev"]:::ext

  WS <-->|"read and post"| MCP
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
  PIO -->|"download"| WS
  NPM --> WS
  GHI -->|"workflow event"| CCA
  GHI -->|"issue with label copilot"| COP
  WS -->|"ssh, start jobs"| NAS
  NAS <-->|"telnet, REST, MQTT, CDP"| BU
  WS <-->|"OTA flash, USB"| BU
  WS <--> HA
  NAS ==>|"run tar with SHA256SUMS"| FD
  BU -.->|"not active"| PB
```

Leeswijzer: gestippeld is alleen lezen, dubbele pijlpunt is lezen en schrijven, dik is product of bewijs naar buiten. De sessies zelf staan in hoofdstuk 5; de gezichten van BlueFlame Bot in hoofdstuk 6.

### 11.2 Communicatiekanalen

Zes Discord-kanalen plus de DM met de maintainer lopen via één lokaal MCP-endpoint; bestanden gaan via een aparte webhook omdat de MCP-tool geen bestanden kan bijvoegen (`docs/guides/discord-mcp-server.md:19`, `.claude/skills/analyze-capture/SKILL.md:100`, `docs/guides/discord-mcp-server.md:38-47`). GitHub en Tweakers zijn de twee andere inkomende kanalen. Sinds 2026-11-27 lopen er twee vaste uitgaande stromen bij: een melding aan elke aanvrager en een SAT-overzicht aan Sergeant D na elke release.

| Systeem | Adres of host | Toegang | Richting | Auth (alleen naam) | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| Discord-MCP | `http://localhost:8085/mcp`, guild `812969634638725140` | MCP over HTTP, tools `mcp__discord-mcp__*` (`read_messages`, `send_message`, `get_server_info`, `read_private_messages`, `send_private_message`); geen login-tool, JDA logt in bij de processtart | beide | `DISCORD_TOKEN`, `DISCORD_GUILD_ID` (Windows-gebruikersomgeving) | Lezen en posten als BlueFlame Bot | `/backlog_discord`, `/check_otgw_issues`, `/implement-next-task`, `/beta-release-2x`, `/release-2x`, `/update-docs-2x`, `analyze-capture`, de comms-sessie | `docs/guides/discord-mcp-server.md:12-19`, `docs/guides/discord-mcp-server.md:26-31` |
| `#alpha-testing` | kanaal `1514720723980259460` | MCP voor tekst, webhook voor zips en beelden | beide | zie MCP en webhook | Alpha-zips, verslag per taak, SAT-vragen aan Sergeant D, testerfeedback; geen backlog-commando's | `/backlog_discord`, `/implement-next-task`, `scripts/discord-post-build.sh`, coördinator | `docs/guides/discord-mcp-server.md:42` |
| `#dev-sat-mqtt` | kanaal `1105556725714649128` | MCP | beide | zie MCP | Backlog-commando's, featureontwerp, SAT-simulatierondes; per beta één post aan Sergeant D met de nummers van zijn entries die erin zitten, voor en na, getest en niet getest (nieuw sinds 2026-11-27) | `/backlog_discord`, comms-sessie (BlueFlame) in beide release-skills | `docs/guides/discord-mcp-server.md:43`, `.claude/commands/backlog_discord.md:15`, `.claude/skills/beta-release-2x/SKILL.md:361`, `.claude/skills/release-2x/SKILL.md:218` |
| Supportkanalen | `#beta-testing` `914498730001072149`, `#devs-esp-firmware` `924989767966425158`, `#english-support` `931267109726593116`, `#nederlandse-ondersteuning` `815561033036333076` | MCP | in; uit bij releases (`#beta-testing`, NL- en EN-support) en bij een melding aan een aanvrager op de plek van zijn vraag | zie MCP | Meldingen binnenhalen; beta- en releaseaankondigingen; in `#nederlandse-ondersteuning` altijd in het Nederlands (gewijzigd 2026-11-21) | `/check_otgw_issues` (lezen), `/beta-release-2x`, `/release-2x` (posten), `/update-docs-2x` (bijdragers tellen uit `#alpha-testing`, `#beta-testing` en `#dev-sat-mqtt`) | `.claude/commands/check_otgw_issues.md:47-51`, `.claude/skills/release-2x/SKILL.md:205-207`, `CLAUDE.md:27`, `.claude/skills/update-docs-2x/SKILL.md:191-198` |
| DM met Robert (maintainer) | privékanaal van de bot | MCP `read_private_messages` / `send_private_message` | beide | zie MCP | Open beslissingen en bevestiging van harde stops, één vraag per bericht; DM is de standaard, een interactieve ronde geldt alleen voor die batch en krijgt het stempel "interactive, HH:MM" (gewijzigd 2026-11-26) | coördinerende sessie, namens alle agents; de vraag komt bij Robert binnen als DM van BlueFlame Bot, de ADR-auteur leest het antwoord terug uit de DM-geschiedenis | `CLAUDE.md:18-19`, `CLAUDE.md:62`, `docs/guides/discord-mcp-server.md:31`, `docs/adr/ADR-295-emergency-heap-recovery-drops-the-ws-clients-by-aborting-their-tcp-connections-instead-of-a-websocket-close-partly-supersedes-adr-107-action-1.md:123` |
| Discord REST API | Discord REST API (host niet letterlijk genoemd) | HTTP met bot-token, `User-Agent: DiscordBot (local, 1.0)`, bericht teruglezen op id | beide | `DISCORD_TOKEN` | Terugval voor de `#beta-testing`-aankondiging als de MCP plat ligt; sinds 2026-11-26 ook de bron voor de tijd van een bericht dat aan Robert of Sergeant D wordt toegeschreven (REST read-back) | `/beta-release-2x`, coördinator, ADR-auteurs | `.claude/skills/beta-release-2x/SKILL.md:329-332`, `.claude/rules/discord.md:35-37`, `docs/adr/ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md:34` |
| GitHub issues en PR's | `github.com/rvdbreemen/OTGW-firmware` | `gh issue list/view`, `gh pr list`, `gh pr checkout`, commentaar en PR-review | beide | `gh`-login van de maintainer | Meldingen en PR's worden taken; captures opvragen; reviewbevindingen terug; sinds 2026-11-27 ook de plek waar een aanvrager hoort dat zijn taak in een release zit | `/implement-next-task` stap 0b, `/check_otgw_issues` Phase 1b, comms-sessie | `.claude/skills/implement-next-task/SKILL.md:57-64`, `.claude/skills/implement-next-task/SKILL.md:90-97`, `.claude/skills/beta-release-2x/SKILL.md:360` |
| Tweakers-forum | `https://gathering.tweakers.net/rss/list_messages/1653967` | `curl` op de RSS-feed naar `.tmp/tweakers_rss.xml` | in | geen | Nederlandstalige meldingen, in het Engels samengevat | `/check_otgw_issues` Phase 1c | `.claude/commands/check_otgw_issues.md:84-103` |

De GitHub-sweep bestaat sinds de directive van 2026-11-05 (TASK-1637) (`.claude/skills/implement-next-task/SKILL.md:52`). De DM-route voor open beslissingen geldt sinds 2026-11-12 (TASK-1829) (`CLAUDE.md:62`). OTGW32 mag sinds 2026-11-27 in docs en op GitHub bij naam genoemd worden als een van de twee ondersteunde hardwareconfiguraties, maar de hardwarelancering wordt op Discord niet aangekondigd tot Robert dat zegt, en een verkoopdatum, prijs of winkel die hij niet gaf wordt nergens genoemd (`CLAUDE.md:27`, `.claude/rules/discord.md:5`, `docs/guides/discord-mcp-server.md:64`). Publieke posts verwijzen naar registerentries alleen bij nummer en citeren ze nooit (`.claude/rules/sat-ground-truth.md:12`).

De drie getrackte watermerkbestanden van `/check_otgw_issues` staan op de peildatum alle drie nog op `2026-11-14T21:15:27Z` (gemeten met `cat .claude/*_last_checked.txt`; `git ls-files .claude` toont ze als getrackt, hoewel `.gitignore:74-78` ze uitsluit). Berichten tussen sessies onderling lopen, waar een skill de drager noemt, als peer-bericht van Claude Code: `ListAgents` plus een bericht aan een live sessie (`.claude/skills/release-2x/SKILL.md:73`, `.claude/skills/update-docs-2x/SKILL.md:294`). Voor de melding van een pushende sessie aan de coördinator, de build-aankondiging en de bench-aanvraag noemt de repo geen drager; de regel zegt alleen dat ze gebeuren (`.claude/rules/discord.md:21`, `CLAUDE.md:117`, `CLAUDE.md:22`).

### 11.3 Kennisbronnen

Agents raadplegen een vaste rangorde van bronnen; het merendeel is lokaal of vastgepind, zodat een antwoord herleidbaar blijft. Voor SAT is die rangorde op 2026-11-21 omgedraaid (ADR-292, vervangt de rangorde van 2026-10-22): de vastgelegde besluiten van Sergeant D en Robert staan bovenaan, onze eigen implementatie volgt, en Alex Wijns SAT is referentie (`.claude/rules/sat-ground-truth.md:6-15`, `docs/process/directive-changelog.md:41`).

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
  R3["Rank 3: OpenTherm spec v4.2<br/>AFS v1.1f in other-projects/OT-Spec<br/>tester field data"]:::store
  R4["Reference, not leading<br/>Alex Wijn SAT latest 5.x<br/>snapshot other-projects/SAT-develop"]:::ext
  UP["github.com/Alexwijn/SAT releases<br/>5.1.0 = 9c2fad9"]:::ext
  CL["Upstream clone next to the repo<br/>OTGW-reference/SAT-git"]:::ext
  PUB["Public files, commits, posts<br/>entry numbers only, never quotes"]:::gate
  ST["SAT statement by an agent<br/>cites file and line"]:::agent

  DC -->|"recorded before implementing"| R1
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
| SAT-beslisregister (privé; gewijzigd 2026-11-21) | `https://github.com/rvdbreemen/OTGW-sat-decisions.git`, submodule `docs/sat/decisions/` (branch `main`); bestanden `sergeant-d-corrections.md` en `open-questions.md` | git submodule, privé; in deze checkout niet uitgecheckt; publieke bestanden, commits, ADR's en Discord-posts noemen alleen entrynummers | beide (gevoed vanuit Discord) | toegang tot de privé-repo; sleutel niet gevonden in de repo | Hoogste SAT-bron: elk besluit met datum en Discord-link | `/backlog_discord` Phase 0, SAT-plannen en reviews, `scripts/sat_corrections_index.py`, `scripts/sat_open_questions.py`, de SAT-post aan Sergeant D | `.gitmodules:10-13`, `.claude/rules/sat-ground-truth.md:11-12`, `.claude/commands/backlog_discord.md:33`, commit `0c59f2db0` |
| Alex Wijns SAT, referentie (gewijzigd 2026-11-21 en 2026-11-28) | `https://github.com/Alexwijn/SAT/releases`, laatste 5.x-release, nu 5.1.0 = `9c2fad9` (2026-11-25); lokaal `other-projects/SAT-develop/` op de commit in `UPSTREAM_COMMIT` | lokale read-only snapshot; citaat als `custom_components/sat/<file>:<line>` op een genoemde commit; vernieuwen alleen bewust bij een nieuwe 5.x-release, in één commit | in | geen | Referentie, niet leidend: vergelijken, lenen via een gewoon besluit | alle SAT-werk; `docs/sat/alex-sat-5.1.0-delta.md` | `.claude/rules/sat-ground-truth.md:15`, `.claude/rules/sat-ground-truth.md:28`, `docs/sat/alex-sat-5.1.0-delta.md:5-7`, commit `002b88b75` |
| Upstream-clone van Alex Wijns SAT (nieuw sinds 2026-11-15) | `../OTGW-reference/SAT-git`, naast de repo en buiten de checkout | `git -C ../OTGW-reference/SAT-git show <commit>:custom_components/sat/<file>` | in | geen | Oudere citaten (op `7beaaf5` of develop `ba515c8`) en de 5.1.0-delta controleren | SAT-werk | `.claude/rules/sat-ground-truth.md:15`, `docs/sat/alex-sat-5.1.0-delta.md:6` |
| OpenTherm-specificatie en application notes | `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md`; `other-projects/OT-Spec/` (OpenTherm Application Functional Specification v1.1f) | bestand | in | geen | Eerste bron bij het debuggen van gebruikersmeldingen; in de SAT-rangorde plaats 3, samen met velddata van testers | firmware-agents, SAT-werk | `.claude/rules/firmware-coding.md:151-157`, `.claude/rules/sat-ground-truth.md:14`, `.claude/rules/sat-ground-truth.md:21` |
| Referentieprojecten | submodule `other-projects`, `https://github.com/rvdbreemen/OTGW-other-projects.git` (op HEAD commit `206431dc`) | git submodule, read-only; privé-repo van ongeveer 263 MB; in deze checkout niet uitgecheckt | in | toegang tot de privé-repo (CI heeft die niet) | PIC-firmware en OTmonitor van Schelte Bron, OT-Thing, `SAT-develop`, `OT-Spec` als referentie-implementaties | firmware-agents via de navigatieregels | `.gitmodules:7-9`, `.gitignore:70-73`, `.claude/rules/navigation.md:44-49`, `.github/workflows/build.yml:43-50` |
| OpenTherm-equipment-matrix | `https://otgw.tclcode.com/matrix.cgi` (`#boilers`, `#thermostats`) | web, raadplegen | in | geen | Eerste controle bij elke vraag of een ketel of thermostaat werkt (directive 2026-11-11); best effort, een eigen capture weegt zwaarder | elke agent die supportvragen beantwoordt | `.claude/rules/discord.md:26-31` |
| PIC-documentatie en forum | `https://otgw.tclcode.com/index.html#intro`, `/firmware.html`, `/support/forum` | web, raadplegen | in | geen | PIC-firmwaregedrag en seriële communicatie | Copilot-instructies; firmwarecommentaar | `.github/copilot-instructions.md:637-642` |
| Discord-CDN | getekende bijlage-URL's uit `read_messages` | WebFetch voor tekst tot 50 KB, anders downloaden naar een eigen lege map en Grep | in | getekende URL, ongeveer 7 dagen geldig | Logs, screenshots en captures van testers; de capture-tool houdt een upload onder 24 000 000 bytes zodat hij in één bijlage past (nieuw sinds 2026-11-15) | `/check_otgw_issues`, `/backlog_discord`, `analyze-capture` | `.claude/commands/check_otgw_issues.md:124-148`, `.claude/commands/backlog_discord.md:68`, `.claude/skills/analyze-capture/SKILL.md:15-16`, `scripts/otgw_capture.py:3520-3522` |
| `OTGW-field-data` (nieuw sinds 2026-11-15) | map buiten de repo, in de `RvdB`-map op de werkplek van de maintainer; submappen `_comms/`, `_retro/`, `webui-screens/` en mappen per bench-unit | bestand, lokaal; niet gecommit | beide | geen | Benchruns, captures, retro's en het ledger `contributor_notices_<tag>.md`; ADR's en skills verwijzen ernaar als bewijs | bench-tester, comms-sessie, ADR-auteurs | `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md:15`, `docs/guides/agent-build-and-bench.md:124`, `docs/guides/agent-build-and-bench.md:205-209`, `.claude/skills/beta-release-2x/SKILL.md:360`, `backlog/tasks/task-1780 - Planned-reboot-probably-publishes-the-MQTT-LWT-offline-no-DISCONNECT-is-pumped-before-restart.md:51` (mappen `bench-otgw32/` en `bench-63/`) |
| Context7 | `https://mcp.context7.com/mcp` | MCP over HTTP, tools `get-library-docs`, `resolve-library-id` | in | `COPILOT_MCP_CONTEXT7` (GitHub-secret) | Actuele bibliotheekdocumentatie | Copilot-profiel `Context7-Expert` | `.github/agents/context7.agent.md:5-11` |
| Projectwiki | `https://github.com/rvdbreemen/OTGW-firmware/wiki` | web | in | geen | Gebruikersdocumentatie | Copilot-instructies | `.github/copilot-instructions.md:627` |
| Open-sourcekandidaten | repo's, releases en licenties van kandidaatbibliotheken | web, raadplegen | in | geen | Eerst hergebruiken: minstens twee kandidaten vergelijken op primaire bronnen vóór een eigen bibliotheek of tool (directive 2026-10-14) | elke agent die een bibliotheek of helper overweegt | `CLAUDE.md:64` |
| Hulpmiddelen zonder herkomst in de repo | `graphify`-CLI, OpenWolf (`.wolf/`), de skill `superpowers:verification-before-completion`, de pstack-principes | lokale CLI's en plugins; installatie of bronadres niet gevonden in de repo (`.claude/settings.json` schakelt alleen de adr-kit-plugin in) | in | niet gevonden in de repo | Codegraaf, contextbeheer, verificatieskill, herkomst van twee ontwerpprincipes (2026-11-20) | alle Claude-sessies | `CLAUDE.md:1-5`, `CLAUDE.md:50`, `CLAUDE.md:65-66`, `CLAUDE.md:179`, `.claude/settings.json:121-123` |

Wat het register bevat is in deze checkout niet te tellen. Uit de publieke geschiedenis blijkt alleen: vlak vóór de verhuizing telde het bestand 450 entrykoppen (gemeten met `git show 0c59f2db0^:docs/sat/sergeant-d-corrections.md | grep -c '^## [0-9]'`), en het laatste bumpcommit noemt de entries 549 tot 563 (commit `937b939cb`). De matrixregel staat alleen in het altijd geladen `.claude/rules/discord.md`; de twee bewakingscommands noemen de matrix niet (`.claude/rules/discord.md:26`). Context7 komt alleen voor in Copilot-agentprofielen, niet in de Claude Code-configuratie van de repo (`.github/agents/context7.agent.md:5-11`; de repo heeft geen `.mcp.json`).

### 11.4 Distributie

Er zijn twee uitgangen voor het product: de webhook naar `#alpha-testing` voor elke alpha-zip, en GitHub Releases voor beta's en stabiele releases. De aankondigingen zelf lopen via de MCP (tabel §11.2). Publieke beta's gaan onder Roberts staande toestemming (2026-11-14) de deur uit, sinds 2026-11-27 hoogstens één per 3 uur en gepubliceerd tussen 07:00 en 22:00 (`CLAUDE.md:18`, `.claude/skills/beta-release-2x/SKILL.md:49-52`).

| Systeem | Adres of host | Toegang | Richting | Auth (alleen naam) | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| Discord-webhook `#alpha-testing` (BlueFlame Build Bot) | `https://discord.com/api/webhooks/*` | `curl` multipart met `?wait=true` | uit | URL in `%LOCALAPPDATA%\OTGW-capture\discord-alpha-webhook.url` of het pad in `$OTGW_DISCORD_WEBHOOK_FILE`; de URL is het geheim | Flash-zip (maximaal 10 MB) en grafiekbeelden | `scripts/discord-post-build.sh`, `analyze-capture` | `scripts/discord-post-build.sh:9-21`, `scripts/discord-post-build.sh:125-128`, `.claude/skills/analyze-capture/SKILL.md:100-102` |
| GitHub Releases | `github.com/rvdbreemen/OTGW-firmware/releases` | `gh release create --draft`, `gh release view`, publiceren op release-id met `gh api -X PATCH .../releases/<id>` na een draft-edit (nieuw sinds 2026-11-20), `gh api .../releases/latest`, her-download met `sha256sum` | beide | `gh`-login van de maintainer | 2.x-beta's als prerelease met `--latest=false`, stabiele releases; assets: flash-zip, `-merged-full.bin`, `.elf`, `OTGW-safeboot-<v>.bin`, `SHA256SUMS`; geen losse `.ino.bin` of `.littlefs.bin` meer (gewijzigd 2026-11-27, TASK-3116) | `/beta-release-2x`, `/release-2x`, `scripts/beta_publish.py`, `/update-docs-2x` | `.claude/skills/beta-release-2x/SKILL.md:244-292`, `.claude/skills/release-2x/SKILL.md:183-200` |
| `scripts/beta_publish.py` (nieuw sinds 2026-11-25) | lokaal script, praat met GitHub via `gh` | tien stappen van soakverdict tot her-download; `--dry-run` tegen een wegwerptag; een echte run vraagt `--yes-publish` en weigert tot er twee geslaagde dry runs op twee verschillende beta's in het dry-run-ledger staan | uit | `gh`-login van de maintainer | Eén commando van gesoakte build naar gepubliceerde beta; het script post zelf niets op Discord en zegt de coördinator wat er nog gepost moet worden | coördinator in `/beta-release-2x` | `scripts/beta_publish.py:1-22`, `scripts/beta_publish.py:514-525` |
| Post-ledger | `%LOCALAPPDATA%\OTGW-capture\published-tags.txt` en `published-posts.tsv` | bestand | uit | geen | Welke tag met welk bericht-id is gepost; `scripts/alpha_ledger.py` bouwt het ledger hieruit op | `scripts/discord-post-build.sh`, `scripts/beta_publish.py`, coördinator | `scripts/discord-post-build.sh:63-66`, `scripts/discord-post-build.sh:140-146`, `scripts/alpha_ledger.py:1-17` |
| Meldingen na een release (nieuw sinds 2026-11-27) | Discord of het GitHub-issue waar de vraag stond; ledger `OTGW-field-data/_comms/contributor_notices_<tag>.md` | MCP of `gh`; één kort bericht per persoon per release | uit | zie MCP en `gh` | Wie een taak aandroeg hoort wat er gepubliceerd is; Sergeant D krijgt per beta het SAT-overzicht in `#dev-sat-mqtt` | comms-sessie (BlueFlame) | `.claude/skills/beta-release-2x/SKILL.md:360-361`, `.claude/skills/release-2x/SKILL.md:217-218` |
| Tools op de machine van de tester | `https://github.com/espressif/esptool/releases/download/v4.8.1/...`, `https://www.python.org/ftp/python/3.12.10/`, `https://github.com/astral-sh/python-build-standalone/releases/download/20261026` | download door de flash- en capture-scripts in de zip | in (bij de tester) | geen | esptool en een capture-Python als de tester ze mist | `flash_otgw.bat/.sh`, `scripts/capture-mqtt-debug.bat/.sh` | `flash_otgw.bat:67-71`, `flash_otgw.sh:66`, `flash_otgw.sh:279`, `scripts/capture-mqtt-debug.bat:48`, `scripts/capture-mqtt-debug.bat:83`, `scripts/capture-mqtt-debug.sh:29-31` |
| Supportlinks in de zip | Discord-uitnodiging en GitHub-issues | tekst in de README die `build.py` schrijft | uit | geen | Wijst testers naar Discord en GitHub | `build.py` | `build.py:1717-1724` |
| GitHub-releases-API vanuit de web UI (product; nieuw sinds 2026-11-19) | `https://api.github.com/repos/rvdbreemen/OTGW-firmware/releases?per_page=30` | `fetch` in de browser van de gebruiker, zonder auth, 6 uur gecachet, uit tot de gebruiker ja zegt; de gateway zelf doet geen uitgaand verzoek (ADR-262) | in (bij de gebruiker) | geen | Melding "nieuwe versie beschikbaar" | web UI `v2.js` | `src/OTGW-firmware/data/v2.js:9046-9056`, `docs/adr/ADR-262-the-web-ui-checks-the-github-releases-api-from-the-browser-for-a-newer-firmware-the-gateway-makes-no-outbound-request-off-by-default-with-a-one-time-question.md:1-5` |
| PIC-download (product, geen agent) | `http://otgw.tclcode.com/download/%s/%s` | HTTP vanuit de firmware | in | geen | PIC-firmware ophalen; de capture-sweep slaat de update-check bewust over | firmware; `scripts/otgw_capture.py` sluit de route uit | `src/OTGW-firmware/OTGW-Core.ino:7110-7111`, `scripts/otgw_capture.py:3281-3282` |
| jsDelivr en Hosted Weblate (product, gepland) | jsDelivr als CDN voor extra taalpakketten; Hosted Weblate voor vertalers | browser-fetch, vastgepind op de firmwareversie (ADR-219); Weblate gaat open zodra NL en DE draaien (ADR-220) | in | niet gevonden in de repo | Taalpakketten buiten NL en DE | web UI | `docs/adr/ADR-219-translate-the-web-ui-with-a-t-helper-english-built-in-nl-and-de-packs-on-littlefs.md:67`, `docs/adr/ADR-220-language-packs-use-the-i18next-v4-json-file-format-weblate-opens-once-nl-and-de-run-amends-adr-219.md:59` |

Het postscript weigert met exit 2 als de githash niet HEAD is, `src/` vuil is, de tag al gepubliceerd of niet nieuwer dan de nieuwste gepubliceerde is, of de zip te groot is, en controleert na de post dat het antwoord een bijlage met precies de zipgrootte bevat (`scripts/discord-post-build.sh:48-90`, `scripts/discord-post-build.sh:135-136`); een hosttest draait het echte script met `--dry-run` tegen een wegwerprepo en toetst die weigeringen (`tests/test_discord_post_build.py:1-7`). De losse app- en filesystem-images blijven in de flash-zip; als release-asset zijn ze geschrapt omdat een oude 1.x-flashtool ze op naam oppakt en naar een ESP8266 schrijft (`.claude/skills/beta-release-2x/SKILL.md:246-250`). Elke Discord-releasepost bevat alle wijzigingen sinds de vorige post in dat kanaal (directive 2026-11-15); twee beta's binnen 3 uur mogen één bericht delen (`.claude/skills/release-2x/SKILL.md:209-210`, `.claude/skills/beta-release-2x/SKILL.md:326-328`). Bij elke stabiele release worden de tellingen in `CONTRIBUTORS.md` ververst uit GitHub (PR's, commits, issues) en Discord-activiteit (besluit 2026-11-20, `.claude/skills/release-2x/SKILL.md:106`).

### 11.5 Toolchains en registries

Een build haalt zijn platform, bibliotheken en Python-runtime van buiten. De versies zijn vastgepind in de repo; de downloads zelf zijn dat niet.

| Systeem | Adres of host | Toegang | Richting | Auth | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| pioarduino-platform | `https://github.com/pioarduino/platform-espressif32/releases/download/55.03.35/platform-espressif32.zip` | PlatformIO via `build.bat` / `build.sh` | in | geen | Platform met Arduino-ESP32 3.3.5 | `build.py`, `build.yml`, `dependency-scan.yml` | `platformio.ini:110-115` |
| PlatformIO-register en AceTime | `lib_deps` met vaste versies; AceTime via `https://github.com/bxparks/AceTime.git#v2.0.1`; het pre-script `scripts/patch_pio_libs.py` past gedownloade bibliotheken aan | PlatformIO | in | geen | Vastgepinde bibliotheken | `build.py`, CI | `platformio.ini:29`, `platformio.ini:33-48` |
| Firmware-submodules (gewijzigd 2026-11-15) | `https://github.com/rvdbreemen/opentherm_library` (eigen fork, op HEAD commit `51aa68e`; was de upstream van Phunkafizer), `https://github.com/rvdbreemen/SimpleTelnet` | git submodule; CI doet `git submodule update --init` voor deze twee | in | geen | Bibliotheken onder `src/libraries/`; de fork draagt de fix voor de boiler-lijn zelf (TASK-1980) | `build.yml`, lokale builds | `.gitmodules:1-6`, `.github/workflows/build.yml:49-50`, commit `9918e9b88` |
| Python-bootstrap | `https://repo.anaconda.com/miniconda/`, `https://bootstrap.pypa.io/get-pip.py`, `https://www.python.org/ftp/python/...` | download door de build-wrappers | in | geen | Eigen Python-runtime voor de build | `build.sh`, `build.bat` | `build.sh:74`, `build.sh:136`, `build.bat:146` |
| PyPI | `rjsmin==1.3.0`, `rcssmin==1.3.0` | `pip` uit `requirements-build.txt` | in | geen | Minifiers voor de webassets | build-wrappers | `requirements-build.txt:3-4` |
| Espressif- en Arduino-downloads (legacy pad) | `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`, `https://downloads.arduino.cc/arduino-cli` | arduino-cli-backend in `build.py` | in | geen | arduino-cli en board-index | `build.py`; de web-sessiehook noemt `downloads.arduino.cc` ook | `build.py:76`, `build.py:545`, `.claude/hooks/session-start-build-toolchain.sh:6-10` |
| npm | pakket `backlog.md` (gids v1.46.1, werkplek v1.55.3, gecontroleerd 2026-11-04) | `npm install -g backlog.md` | in | geen | De backlog-CLI voor alle taakbewerkingen | alle agents | `docs/guides/second-machine-setup.md:25-27`, `docs/guides/backlog-cli.md:5` |
| adr-kit-plugin | `https://github.com/rvdbreemen/adr-kit`, marketplace `rvdbreemen-adr-kit`, cache `~/.claude/plugins/cache/rvdbreemen-adr-kit/adr-kit` | `/plugin marketplace add` en `/plugin install`; ingeschakeld in de projectinstellingen | in | geen | ADR-auteurschap, lint, judge (hoofdstuk 10) | alle sessies, `.githooks/pre-commit` | `.claude/settings.json:121-123`, `.claude/adr-kit-guide.md:7`, `.claude/adr-kit-guide.md:186`, `.githooks/pre-commit:87`, `tools/adr-kit/README.md:38-39` |
| Container-images voor de NAS-bench (nieuw sinds 2026-11-21) | `otgw-bench-chromium:alpine3.21` (alpine 3.21 op digest, chromium 136.0.7103.113-r0, nodejs 22.23.5-r0, lokaal gebouwd); `eclipse-mosquitto:latest` (niet gepind) | `docker build` en `docker run` op de NAS | in | geen | Headless-Chromium-checks via raw CDP en `mosquitto_sub` | `scripts/nas-bench/uicheck.sh`, `scripts/nas-bench/bench.sh` | `scripts/nas-bench/chromium/Dockerfile:1-10`, `scripts/nas-bench/bench.sh:26-27`, `docs/guides/agent-build-and-bench.md:190-200` |
| Google Fonts en Playwright (documentatieplaten; nieuw sinds 2026-11-15) | `https://fonts.googleapis.com/css2` (Archivo, Source Sans 3, JetBrains Mono); npm-pakket `playwright` met Chromium | `page.setContent` met een stylesheet-link | in | geen | PNG- en PDF-renders van de platen bij dit document | `tools/agentic-plates/render.js`, `render_pdf.js` | `tools/agentic-plates/render.js:1-10` |

### 11.6 AI-diensten

Drie agentproducten lezen dezelfde kernregels: het AGENT-CORE-blok staat woordelijk in `CLAUDE.md` (Claude Code), `AGENTS.md` (Codex) en `.github/copilot-instructions.md` (Copilot), en bij verschil wint `CLAUDE.md` (`CLAUDE.md:15`). Alleen Claude en Copilot hebben een koppeling in CI; voor Codex is buiten `AGENTS.md` geen koppeling gevonden in de repo. In `.github/workflows/` staan nu acht workflows (was zeven; gemeten met `ls .github/workflows`).

| Dienst | Adres of host | Toegang | Richting | Auth (alleen naam) | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| Claude Code Action | `anthropics/claude-code-action@v1`; plugin `code-review@claude-code-plugins` uit `https://github.com/anthropics/claude-code.git` | workflow-event; job met leesrechten plus `id-token: write`; geen model ingesteld | beide | `CLAUDE_CODE_OAUTH_TOKEN` (GitHub-secret) | Automatische PR-review (niet op fork-PR's) en `@claude`-opdrachten | `claude-code-review.yml`, `claude.yml` | `.github/workflows/claude-code-review.yml:15-47`, `.github/workflows/claude.yml:15-37` |
| GitHub Copilot coding agent | repo-instelling Coding agent | `workflow_dispatch` maakt een issue met label `copilot` en een persona-hint (11 keuzes uit `.github/agents/`) | uit | `GITHUB_TOKEN` | Een taak via een issue bij Copilot leggen | `trigger-copilot-agent.yml` | `.github/workflows/trigger-copilot-agent.yml:13-17`, `.github/workflows/trigger-copilot-agent.yml:39-50`, `.github/workflows/trigger-copilot-agent.yml:59-68` |
| Codex | instructiebestand `AGENTS.md` | leest de repo-instructies; geen workflow of secret gevonden in de repo | in | niet gevonden in de repo | Zelfde kernregels voor een Codex-agent | Codex-sessies | `CLAUDE.md:15`, `AGENTS.md:1-3` |
| Claude Code en de Anthropic-modeldienst | lokale Claude Code-sessies op de werkplek | modellen voor hoofdsessies, subagents en het advisor-tool (§5.3) | beide | login van de lokale Claude Code; account en plan niet in de repo | Al het agentwerk buiten CI | alle lokale sessies | `.claude/skills/implement-next-task/SKILL.md:30-37`, `.claude/skills/implement-next-task/SKILL.md:158` |
| Claude-CLI als ADR-judge | lokale `claude`-CLI, aangeroepen als `claude -p` met een Sonnet-model | LLM-pass van `adr-judge` met `--llm`, alleen voor ADR's met `llm_judge: true`, alles in één aanroep; zonder CLI of login valt de judge terug op de declaratieve pass; de pre-commit-hook slaat de hele judge standaard over | uit | login van de lokale CLI (niet in de repo) | Optioneel oordeel over een gestagede diff | `bin/adr-judge`, `.githooks/pre-commit` | `bin/adr-judge:12-18`, `bin/adr-judge:30`, `bin/adr-judge:55`, `.githooks/pre-commit:67-70` |
| `llama-server` op de werkplek (nieuw sinds 2026-11-15) | lokaal proces, verder niet beschreven | wordt vóór een beta-build gestopt om geheugen vrij te maken | lokaal | niet gevonden in de repo | Doel en model van de server: niet gevonden in de repo | `/beta-release-2x` fase 3 | `.claude/skills/beta-release-2x/SKILL.md:208-209` |
| CI-poorten (geen AI) | 5 van de 8 workflows (`build`, `evaluate`, `adr-governance`, `dependency-scan`, `webui-chrome-leak`) | `build`, `evaluate` en `adr-governance` op PR's en push naar `dev` (`build` niet bij docs-only, `adr-governance` alleen bij ADR-bestanden en de eigen governance-bestanden); dependency-scan wekelijks op maandag 06:00 UTC en op een PR die `platformio.ini` raakt, nooit blokkerend; `webui-chrome-leak` alleen handmatig, op `ubuntu-latest` met Node 22 (nieuw sinds 2026-11-16) | in | `GITHUB_TOKEN` | Build `esp32-combo`, `evaluate.py`, ADR-governance, dependency-scan (alleen zichtbaarheid), controle dat de web-UI-tests geen Chrome-proces achterlaten | CI | `.github/workflows/build.yml:9-27`, `.github/workflows/evaluate.yml:12-15`, `.github/workflows/adr-governance.yml:11-21`, `.github/workflows/dependency-scan.yml:3-6`, `.github/workflows/dependency-scan.yml:18-27`, `.github/workflows/webui-chrome-leak.yml:1-29` |

### 11.7 Bench, LAN en cloud-recorder

Sinds 2026-11-21 is het werk op het LAN gesplitst: de laptop bouwt, draait hosttests, flasht en coördineert; elke meting tegen een unit en elke browsercheck draait als job op de NAS van de bench, zodat een run een herstart van de laptop overleeft (`docs/guides/agent-build-and-bench.md:135-140`, `docs/guides/agent-build-and-bench.md:190-191`).

| Systeem | Adres of host | Toegang | Richting | Auth (alleen naam) | Doel | Gebruiker | Bron |
|---|---|---|---|---|---|---|---|
| NAS van de bench (nieuw sinds 2026-11-21) | op het bench-LAN, bereikt via ssh (adres en hostnaam laat dit document weg); `/volume1/docker/otgw-bench/` met `bin/`, `runs/`, `broker/`, `chromium/` | ssh vanaf de laptop; Python 3.8 (alleen stdlib); Docker; jobs met `setsid` en `nohup` | beide | ssh-toegang; sleutel niet gevonden in de repo | Telnet-loggers, REST-pollers, MQTT-abonnementen, soaks, captures, A/B-herhalingen en UI-checks; tools in `scripts/nas-bench/` | `otgw-bench-tester`, meetsessies | `docs/guides/agent-build-and-bench.md:135-151`, `scripts/nas-bench/bench.sh:1-7`, `scripts/nas-bench/bench.sh:20-21` |
| Bench-units | Bij hun rol genoemd: de OTGW32-unit aan USB (OT-Direct, geen PIC; de vaste unit van `otgw-device-verify`), een tweede unit zonder USB (zonder PSRAM; hardware verschilt per ADR, zie S11.18), de Classic-soakunit (S3 Mini en PIC, de soak-unit voor beta's) en een unit zonder PSRAM die een taaktitel noemt en die sinds 2026-11-27 in commits voorkomt (commit `74f7e881e`); adressen, subnet en seriële poort laat dit document weg | REST `/api/v2/*`, OTA via `POST /safeboot`, `/update`, `/update?cmd=100`, telnet; USB alleen als OTA niet kan; metingen vanaf de NAS | beide | admin-routes met optionele HTTP Basic Auth (ADR-056); of de bench-units een wachtwoord hebben is niet gevonden in de repo | Flashen en bench-bewijs | `otgw-bench-tester`, `otgw-device-verify`, `scripts/ota_flash.py`, `scripts/bench_check.py`, NAS-jobs | `.claude/agents/otgw-device-verify.md:10-13`, `docs/guides/agent-build-and-bench.md:77-82`, `docs/guides/agent-build-and-bench.md:95-98`, `.claude/skills/beta-release-2x/SKILL.md:56`, `CLAUDE.md:119`, `task-3138:3`, `backlog/tasks/task-1544 - beta.1-follow-up-24-h-soak-and-macOS-capture-run-waived-for-v2.0.0-beta.1.md:49` |
| Bench-MQTT-broker (nieuw sinds 2026-11-21) | container `otgw-bench-mqtt` op de NAS, poort 1883 (eclipse-mosquitto, anoniem, host network); de oudere container `mosquitto-mqtt` op de NAS blijft ongemoeid | `mosquitto_sub` in een container; brokergegevens uit `/settings.ini` van de unit, wachtwoord alleen via een tijdelijk `.mqtt.env` dat `bench.sh` direct weer verwijdert | in | geen (anoniem); voor een andere broker de MQTT-gegevens van de unit | MQTT-stroom in soaks en metingen; sinds 2026-11-26 start een soak pas met `mqttconnected=true` tegen een bench-eigen broker en moet minstens 99 % van de healthsamples verbonden zijn | `scripts/nas-bench/bench.sh`, `scripts/nas-bench/mqttcfg.py`, `otgw-bench-tester` | `docs/guides/agent-build-and-bench.md:120-125`, `docs/guides/agent-build-and-bench.md:173-189`, `.claude/skills/beta-release-2x/SKILL.md:227-230` |
| MQTT-broker in een capture | de broker van de gateway van de tester; adres overgenomen uit de gateway-instellingen | `paho-mqtt` uit de meegeleverde wheel; standaard alleen de eigen topics van de gateway, `#` alleen met `--mqtt-all-topics` (nieuw sinds 2026-11-15) | in | MQTT-gegevens van de gateway | MQTT-stroom in captures | `scripts/otgw_capture.py`, `capture-mqtt-debug.*` | `scripts/otgw_capture.py:45`, `scripts/otgw_capture.py:4141-4144`, `scripts/otgw_capture.py:4185-4186` |
| Productie-Home Assistant van de maintainer | `homeassistant.local` | MQTT; alleen tijdelijk voor een echte HA-test: instellingen eerst bewaren, broker erna terugzetten | beide | MQTT-gegevens van de unit | Echte HA-discovery; standaard staan de bench-units op de NAS-broker zodat hun retained topics buiten de productie-HA blijven (keuze Robert, 2026-11-21) | `otgw-bench-tester` | `docs/guides/agent-build-and-bench.md:181-184` |
| Home Assistant-testrig | `ghcr.io/home-assistant/home-assistant:2026.10.4` op `http://localhost:18123`, Caddy op 18443, nginx op 19443/19080, `hass_ingress` 1.4.0 | Docker Compose; HTTP naar een echt apparaat op het LAN | beide | geen gevonden in de repo | Ingress- en reverse-proxytests | `scripts/ha-ingress-rig/*` | `scripts/ha-ingress-rig/docker-compose.yml:1-51`, `scripts/ha-ingress-rig/setup_rig.py:30-31` |
| Cloud-recorder (besloten, niet op `dev`; gewijzigd 2026-11-26 en 2026-11-27) | PocketBase 0.40.6 op een Synology-NAS achter `cloudflare/cloudflared:2024.12.2`, hostname `rec.<domein>` | HTTPS via Cloudflare Tunnel; alleen login- en batch-uploadpaden; upload over TLS met gepinde roots (ADR-218) | in (naar de NAS) | `TUNNEL_TOKEN`, `RETENTION_DAYS` in een `.env` op de NAS; een login per gateway | Verzamelpunt van opt-in remote telemetry van gateways met PSRAM, 30 dagen bewaard (ADR-302) | `tools/cloud-recorder/pocketbase/test_client.py`; toekomstige firmware | `tools/cloud-recorder/pocketbase/README.md:1-18`, `tools/cloud-recorder/pocketbase/README.md:46`, `tools/cloud-recorder/pocketbase/compose.yaml:2-27`, `docs/adr/ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md:130-134` |

De cloud-recorder is van "voorbereid" naar "besloten" gegaan, maar draait niet. ADR-218 (uitgaande TLS op borden met PSRAM) is op 2026-11-26 geaccepteerd, ADR-299 (opt-in, een nee is definitief) op 2026-11-26 en ADR-302 (wat verzameld wordt en waar) op 2026-11-27 (`docs/adr/ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md:1-6`, `docs/adr/ADR-299-remote-telemetry-is-opt-in-and-asked-off-by-default-a-no-in-the-dialog-is-final-a-switch-off-in-settings-is-asked-again-only-after-a-new-release.md:1-5`, `docs/adr/ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md:1-6`). De telemetriecode staat volgens ADR-302 op een onderzoekslane, de README van de recorder zegt nog dat de firmware niets stuurt en dat het recept nooit gedraaid heeft, en het concept van de volgende release-notes zet de beta met telemetry en de nieuwe flashtabel op HOLD zonder datum (`docs/adr/ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md:75`, `tools/cloud-recorder/pocketbase/README.md:3`, `tools/cloud-recorder/pocketbase/README.md:97-99`, `docs/releases/RELEASE_NOTES_2.0.0-beta.next-draft.md:24`).

Alleen de bench-tester flasht (directive 2026-11-11), over WiFi-OTA eerst (directive 2026-10-24) (`CLAUDE.md:22`, `CLAUDE.md:119`, `docs/process/directive-changelog.md:24`, `docs/process/directive-changelog.md:21`). Een afgeronde NAS-run gaat met `SHA256SUMS` als tar naar `OTGW-field-data` (`docs/guides/agent-build-and-bench.md:205-209`).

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
    K7["TUNNEL_TOKEN<br/>.env file, not active"]:::store
    K9["MQTT credentials of a unit<br/>temporary .mqtt.env"]:::store
  end

  K1 --> U1["Discord MCP server<br/>all channels and DM"]:::bot
  K1 -.->|"fallback and time read-back"| U2["Discord REST API"]:::bot
  K2 --> U3["Webhook upload<br/>alpha zip and charts"]:::ship
  K3 --> U4["Issues, PRs, comments"]:::ext
  K3 --> U5["GitHub Releases<br/>beta_publish.py"]:::ship
  K3 -.->|"assumed, not found in repo"| U10["Private submodules<br/>sat-decisions, other-projects"]:::store
  K8 --> U11["NAS bench jobs"]:::store
  K9 --> U12["mosquitto_sub job"]:::store
  K4 --> U6["Claude Code Action"]:::agent
  K5 --> U7["Copilot trigger issue"]:::agent
  K6 --> U8["Context7 MCP"]:::ext
  K7 -.-> U9["Cloudflare Tunnel"]:::ext
```

| Sleutel (naam) | Vindplaats | Opent | Bron |
|---|---|---|---|
| `DISCORD_TOKEN`, `DISCORD_GUILD_ID` | Windows-gebruikersomgeving, gelezen door de supervisor | Discord-MCP; via REST de terugval-post in de beta-flow en de read-back van berichttijden | `docs/guides/discord-mcp-server.md:13`, `.claude/skills/beta-release-2x/SKILL.md:329-332`, `.claude/rules/discord.md:37` |
| Webhook-URL | `%LOCALAPPDATA%\OTGW-capture\discord-alpha-webhook.url` | Bestandsupload naar `#alpha-testing`; het script print de URL nooit | `scripts/discord-post-build.sh:9-11` |
| `gh`-login | werkplek, account van de maintainer | Issues, PR's en releases | `.claude/skills/implement-next-task/SKILL.md:57`, `scripts/beta_publish.py:8` |
| Toegang tot de twee privé-repo's | niet gevonden in de repo | Submodules `docs/sat/decisions` en `other-projects`; CI heeft die toegang niet | `.gitmodules:7-13`, `.github/workflows/build.yml:43-46` |
| ssh-toegang tot de NAS van de bench | niet gevonden in de repo | Alle NAS-jobs en UI-checks | `docs/guides/agent-build-and-bench.md:137` |
| MQTT-gegevens van een unit | `/settings.ini` van de unit; tijdelijk `.mqtt.env` (mode 600) in de runmap | Het `mqtt`-job; het wachtwoord komt niet in de runmap of de bewijs-tar | `docs/guides/agent-build-and-bench.md:177-180` |
| `CLAUDE_CODE_OAUTH_TOKEN` | GitHub-secret | Claude in GitHub Actions | `.github/workflows/claude.yml:37` |
| `GITHUB_TOKEN` | GitHub Actions | Issue aanmaken voor Copilot | `.github/workflows/trigger-copilot-agent.yml:68` |
| `COPILOT_MCP_CONTEXT7` | GitHub-secret | Context7 voor Copilot-profielen | `.github/agents/context7.agent.md:10` |
| `TUNNEL_TOKEN` | `.env` op de NAS, nooit committen | Cloudflare Tunnel (niet actief) | `tools/cloud-recorder/pocketbase/compose.yaml:2-27` |

### 11.9 Afhankelijkheden en concentratierisico

De integraties liggen in drie ringen. De binnenste ring, de Windows-werkplek, draagt alles wat met Discord, `gh`, de webhook, de privé-submodules en de bewijsmap te maken heeft. Ring 2 is sinds 2026-11-21 zwaarder geworden: de NAS draagt nu alle metingen, de bench-broker en de browserchecks.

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
```

| Afhankelijkheid | Wat er stilvalt als ze wegvalt | Opvang in de repo | Bron |
|---|---|---|---|
| Het Java-proces van de Discord-MCP | Alle Discord-bewaking, DM's aan Robert, aankondigingen, meldingen aan aanvragers en aan Sergeant D | Supervisor controleert poort 8085 elke 30 s en herstart na 4 mislukte checks; een sessie die tijdens de storing startte heeft `/mcp` nodig; de beta-flow heeft een REST-terugval. Het autostartpad is op 2026-11-18 na twee echte reboots bevestigd (TASK-1793 Done) | `docs/guides/discord-mcp-server.md:13`, `docs/guides/discord-mcp-server.md:68-78`, `.claude/skills/beta-release-2x/SKILL.md:329-332`, `backlog/tasks/task-1793 - Discord-MCP-server-robust-autostart-supervisor-scheduled-task-SessionStart-hook.md:38` |
| Eén bot-token, één proces | Een tweede machine kan niet meekijken zolang de eerste draait | Named mutex in de supervisor; op een tweede machine eerst de server op de eerste stoppen | `docs/guides/discord-mcp-server.md:13-22`, `docs/guides/second-machine-setup.md:39-40` |
| Webhook-URL en post-ledger buiten de repo | Geen alpha-zip naar testers; het ledger is machinegebonden | Geen; het script moet in Git Bash draaien, omdat WSL geen `LOCALAPPDATA` heeft | `scripts/discord-post-build.sh:9-21`, `docs/guides/second-machine-setup.md:30-31`, `.claude/skills/implement-next-task/SKILL.md:275-276` |
| `gh`-login van de maintainer | GitHub-sweep, commentaar, releases en `scripts/beta_publish.py` | Geen gevonden in de repo | `.claude/skills/implement-next-task/SKILL.md:57`, `scripts/beta_publish.py:8` |
| Privé-repo `OTGW-sat-decisions` (nieuw sinds 2026-11-21) | De hoogste SAT-bron ontbreekt: Phase 0 stap 3 van `/backlog_discord` grept in een bestand dat zonder submodule niet bestaat; in CI en in deze checkout is het register niet beschikbaar | De registerscripts melden "not checked out" en slaan over, de registertest slaat zichzelf over; wat een sessie zonder submodule met een SAT-vraag doet, zegt de regel niet | `.gitmodules:10-13`, `.claude/commands/backlog_discord.md:33`, `.claude/rules/sat-ground-truth.md:12`, `scripts/sat_corrections_index.py:159`, `scripts/sat_open_questions.py:101`, `tests/test_sat_corrections_index.py:27` |
| Submodule `other-projects` | De 5.1.0-snapshot van Alex Wijns SAT, de AFS v1.1f en de referentiecode ontbreken (in CI en in deze checkout) | CI slaat de submodule bewust over; oudere SAT-citaten zijn te controleren in de upstream-clone naast de repo | `.github/workflows/build.yml:43-50`, `.gitmodules:7-9`, `.claude/rules/sat-ground-truth.md:15` |
| NAS van de bench (nieuw sinds 2026-11-21) | Geen meting, geen soak, geen UI-check, geen bench-broker; daarmee ook geen beta, want die vraagt een soak van 60 minuten met MQTT verbonden | Jobs overleven een herstart van de laptop; de tools staan in `scripts/nas-bench/` en zijn opnieuw uit te rollen. Een terugval naar meten op de laptop is niet beschreven | `docs/guides/agent-build-and-bench.md:135-144`, `.claude/skills/beta-release-2x/SKILL.md:52-56` |
| Bench-units en hun adressen | Geen flash, geen bench-bewijs, geen beta-soak | Units terugvinden via het ARP-overzicht van de router; de build- en benchgids noemt de adressen intussen wel, de tweede-machinegids verwijst nog naar het sessiegeheugen (S11.17) | `docs/guides/second-machine-setup.md:42-46`, `docs/guides/agent-build-and-bench.md:173-177` |
| `OTGW-field-data` buiten de repo (nieuw sinds 2026-11-15) | Bewijs waar ADR's, taken en de gidsen naar verwijzen is niet na te lezen; het ledger van de meldingen aan aanvragers ontbreekt | Geen gevonden in de repo; een NAS-run krijgt wel `SHA256SUMS` mee | `docs/guides/agent-build-and-bench.md:124`, `docs/guides/agent-build-and-bench.md:205-209`, `.claude/skills/beta-release-2x/SKILL.md:360` |
| Lokale build | Geen alpha- of beta-artefact: `dev` heeft geen release-CI | CI compileert `esp32-combo` wel bij elke push naar `dev` die niet alleen docs raakt, maar publiceert niets | `CLAUDE.md:166`, `.github/workflows/build.yml:9-27` |
| Externe downloads (platformzip, bibliotheken, Python, container-images) | Een schone build op een nieuwe machine of in CI; een nieuwe NAS-image | Vaste versies in `platformio.ini`, `requirements-build.txt` en de Chromium-Dockerfile; `eclipse-mosquitto` staat op `latest`; geen lokale spiegel gevonden in de repo | `platformio.ini:110-115`, `requirements-build.txt:3-4`, `scripts/nas-bench/chromium/Dockerfile:5-6`, `scripts/nas-bench/bench.sh:27` |
| Claude Code en de Anthropic-modeldienst | Alle lokale sessies, subagents en het advisor-tool; de cyclus stopt bij een rate limit of toolfout | Geen; de skill stopt. Account, plan en limieten staan niet in de repo | `.claude/skills/implement-next-task/SKILL.md:286-291` |

Wat zonder de werkplek blijft draaien: de workflows in GitHub Actions, dus de build- en evaluate-poorten, ADR-governance, de dependency-scan, de Claude-review en de Copilot-trigger (`.github/workflows/build.yml:18-37`, `.github/workflows/claude-code-review.yml:28-47`, `.github/workflows/trigger-copilot-agent.yml:59-68`), en de jobs die al op de NAS lopen. Wat stilvalt: elk contact met testers en met Sergeant D, elke DM-beslissing van Robert, elke flash en elke publicatie. De handleiding voor een tweede machine bestaat (`docs/guides/second-machine-setup.md:20-46`), maar draagt het token, de webhook-URL, het ledger, de toegang tot de privé-repo's en de bewijsmap niet over: die staan buiten de repo. Het concentratierisico is sinds 2026-11-15 dus niet kleiner geworden maar anders verdeeld: de meetlast is van de werkplek naar de NAS gegaan, terwijl de SAT-kennis en het bewijs juist verder uit de publieke repo zijn geschoven.

### 11.10 Spanningen

Verwijzingen naar andere hoofdstukken zijn op onderwerp, niet op nummer: de nummering van hun spanningen kan in deze ronde verschoven zijn.

| # | Spanning | Citaten | Leidend |
|---|---|---|---|
| S11.1 | Twee Tweakers-topics: de agent bewaakt `rss/list_messages/1653967`, de Nederlandse handleiding noemt `forum/list_messages/1754099` als communityforum | `.claude/commands/check_otgw_issues.md:88`; `docs/manuals/nl/h10-bijlagen.md:233` | onbeslist, vraag aan Robert |
| S11.2 | Herkomst van `DISCORD_TOKEN`: de twee commands zeggen "injected via MCP config", de servergids zegt dat de supervisor hem uit de Windows-gebruikersomgeving haalt (zie ook hoofdstuk 6) | `.claude/commands/check_otgw_issues.md:44`; `.claude/commands/backlog_discord.md:47`; `docs/guides/discord-mcp-server.md:13` | de servergids (nieuwer) |
| S11.3 | `/check_otgw_issues` roept `read_messages` aan met `limit=25` en een `after`-parameter; de gids documenteert `channelId` en `count` (zie ook hoofdstuk 6) | `.claude/commands/check_otgw_issues.md:10`; `.claude/commands/check_otgw_issues.md:47`; `docs/guides/discord-mcp-server.md:28` | de servergids (tooldefinitie) |
| S11.4 | De servergids noemt de vier supportkanalen alleen "Read by `/check_otgw_issues`", terwijl de releaseflows er posten, aanvragers er sinds 2026-11-27 een melding krijgen en `#nederlandse-ondersteuning` een eigen taalregel heeft; de tabel noemt ook de SAT-post in `#dev-sat-mqtt` niet, en `.claude/rules/discord.md` laat `#alpha-testing` weg uit de omschrijving van de MCP | `docs/guides/discord-mcp-server.md:43-47`; `.claude/skills/release-2x/SKILL.md:205-218`; `.claude/skills/beta-release-2x/SKILL.md:360-361`; `CLAUDE.md:27`; `.claude/rules/discord.md:12`; `docs/guides/discord-mcp-server.md:42` | de release-skills en `CLAUDE.md` |
| S11.5 | `.claude/.vscode/mcp.json` (getrackt, hoewel `.gitignore` het uitsluit) configureert nog `npx mcp-discord` en de backlog-MCP; `RELEASE_PROCESS.md` gebruikt de oude toolnaam `mcp__discord__discord_send` | `.claude/.vscode/mcp.json:10-26`; `.gitignore:48`; `docs/process/RELEASE_PROCESS.md:299`; `docs/guides/discord-mcp-server.md:17` | de servergids en `CLAUDE.md:20` |
| S11.6 | TASK-1313 legde vast dat de bot-REST-route door de auto-mode-classifier werd geblokkeerd; de beta-skill staat dezelfde route later toe als terugval, en de tijdregel van 2026-11-26 leunt op een REST read-back | `backlog/archive/tasks/task-1313 - Post-the-combo-flash-zip-to-alpha-testing-via-webhook-after-each-build.md:32`; `.claude/skills/beta-release-2x/SKILL.md:329-332`; `.claude/rules/discord.md:37` | de beta-skill en `.claude/rules/discord.md` (later) |
| S11.7 | `analyze-capture` noemt de MCP-tool `get_attachment`, die niet in de tooltabel van de gids staat | `.claude/skills/analyze-capture/SKILL.md:16`; `docs/guides/discord-mcp-server.md:26-31` | onbeslist; de gids noemt alleen de meestgebruikte tools |
| S11.8 | De web-sessiehook noemt `arduino.esp8266.com` als downloadhost en roept `build.py` direct aan, terwijl `dev` alleen ESP32-S3 bouwt en alleen de wrappers zijn toegestaan (zie ook hoofdstuk 8) | `.claude/hooks/session-start-build-toolchain.sh:6-10`; `.claude/hooks/session-start-build-toolchain.sh:48`; `CLAUDE.md:17`; `CLAUDE.md:116` | `CLAUDE.md` |
| S11.9 | `/beta-release-2x` beschrijft `build.yml` als alleen-PR; de workflow draait sinds TASK-1626 ook op pushes naar `dev` (zie ook hoofdstuk 7) | `.claude/skills/beta-release-2x/SKILL.md:32`; `.github/workflows/build.yml:18-27` | `build.yml` (de werkelijke configuratie) |
| S11.10 | `trigger-copilot-agent.yml` zegt in commentaar en stapnaam dat het issue aan Copilot wordt toegewezen; de code maakt alleen een issue met label `copilot` (zie ook hoofdstuk 5) | `.github/workflows/trigger-copilot-agent.yml:9-11`; `.github/workflows/trigger-copilot-agent.yml:66` | de code |
| S11.11 | Gewijzigd sinds 2026-11-15: ADR-218 is nu Accepted, dus uitgaande TLS op borden met PSRAM mag. De kernregel "No HTTPS or WSS" is ongenuanceerd gebleven, en ADR-302 beschrijft het verzamelpunt als bestaand terwijl de README zegt dat niets gedraaid heeft | `CLAUDE.md:23`; `.claude/rules/firmware-coding.md:37-39`; `docs/adr/ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md:34-36`; `docs/adr/ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md:130-131`; `tools/cloud-recorder/pocketbase/README.md:97-99` | voor uitgaand verkeer ADR-218 (geaccepteerde ADR's zijn bindend, `CLAUDE.md:105`), voor inkomend `CLAUDE.md`; de status van het verzamelpunt is onbeslist, vraag aan Robert |
| S11.12 | `CLAUDE.md` maakt `otgw-bench-tester` de enige flasher, maar in `.claude/agents/` staat alleen `otgw-device-verify.md` (zie ook hoofdstuk 5 en 7) | `CLAUDE.md:22`; `.claude/agents/otgw-device-verify.md:3` | `CLAUDE.md` (de rol); de definitie staat buiten de repo |
| S11.13 | De equipment-matrixregel (2026-11-11) staat alleen in `.claude/rules/discord.md`; de commands die supportvragen afhandelen noemen de matrix niet, en `docs/process/directive-changelog.md` mist deze directive, net als de verhuizing van het register, de NAS-metingen, de taalregel voor `#nederlandse-ondersteuning` en de meldingen aan aanvragers; onder "Directives in force" staat bovendien nog "Open questions go to Robert interactively", terwijl de DM-route sinds 2026-11-12 geldt en DM sinds 2026-11-26 de standaard is | `.claude/rules/discord.md:26`; `docs/process/directive-changelog.md:10-34`; `docs/process/directive-changelog.md:26`; `CLAUDE.md:19`; `CLAUDE.md:62`; `.claude/rules/sat-ground-truth.md:12`; `docs/guides/agent-build-and-bench.md:135`; `CLAUDE.md:27`; `.claude/skills/beta-release-2x/SKILL.md:360` | de regel- en skillbestanden |
| S11.14 | De drie watermerkbestanden zijn getrackt hoewel `.gitignore` ze uitsluit, en staan sinds 2026-11-14 stil (zie ook hoofdstuk 6) | `.gitignore:74-78`; `.claude/commands/check_otgw_issues.md:46` | onbeslist, vraag aan Robert |
| S11.15 | De bench-tester beheert de units "on the laptop" en de NAS-sectie spreekt van "the laptop"; de tweede-machinegids en de servergids spreken van de werkplek van de maintainer. Of dat dezelfde machine is, is niet gevonden in de repo | `CLAUDE.md:22`; `docs/guides/agent-build-and-bench.md:137-139`; `docs/guides/second-machine-setup.md:44-45`; `docs/guides/discord-mcp-server.md:12` | onbeslist, vraag aan Robert |
| S11.16 | Nieuw: twee beschrijvingen van `otgw-bench-mqtt`. De NAS-sectie noemt een vaste container met `--restart unless-stopped`, de soak-preflight een broker die per run start en weer verdwijnt. Daarnaast zegt het commentaar in `bench.sh` en `mqttcfg.py` dat Robert op 2026-11-21 de Home Assistant-broker koos, terwijl de gids zegt dat hij die dag de NAS-broker koos | `docs/guides/agent-build-and-bench.md:173-181`; `docs/guides/agent-build-and-bench.md:120-121`; `.claude/skills/beta-release-2x/SKILL.md:227-228`; `scripts/nas-bench/bench.sh:22`; `scripts/nas-bench/mqttcfg.py:4` | voor soaks de latere directive van 2026-11-26; voor de brokerkeuze de gids |
| S11.17 | Nieuw: de tweede-machinegids zegt dat bench-units en adressen niet in de repo staan; de build- en benchgids en de device-verify-agent noemen ze wel | `docs/guides/second-machine-setup.md:44-46`; `docs/guides/agent-build-and-bench.md:137`; `docs/guides/agent-build-and-bench.md:173-177`; `.claude/agents/otgw-device-verify.md:11` | `docs/guides/agent-build-and-bench.md` (recenter) |
| S11.18 | Nieuw: de tweede bench-unit (zonder USB) heeft per ADR andere hardware (OT-Direct, OTGW32 zonder PSRAM, OTGW Classic met S3-module zonder PSRAM); of de unit zonder PSRAM uit eind november een nieuwe unit is of dezelfde unit op een nieuw adres, is niet gevonden in de repo | `docs/adr/ADR-211-skip-the-wifi-config-portal-on-the-boot-after-a-wifi-supervisor-restart.md:225`; `docs/adr/ADR-225-raise-the-esp32-s3-ipc-task-stack-to-1280-b-by-linking-our-own-copy-of-the-idf-esp-ipc-c.md:74`; `docs/adr/ADR-258-a-wifi-probe-that-cannot-run-for-lack-of-memory-counts-as-dead-when-the-largest-free-block-is-under-4-kb.md:70`; `task-3138:3` | onbeslist, vraag aan de bench-tester |
| S11.19 | Nieuw: drie bestanden lopen achter op de omgedraaide SAT-rangorde. `analyze-capture` eist nog "a thermo-nova citation", `/backlog_discord` vraagt een vergelijking met thermo-nova, en `MQTT_API_CONTRACT.md` verwijst naar de map `other-projects/SAT-releases-thermo-nova/`, die op 2026-11-21 is vervangen door `SAT-develop` | `.claude/skills/analyze-capture/SKILL.md:59-61`; `.claude/commands/backlog_discord.md:20`; `docs/guides/MQTT_API_CONTRACT.md:488`; `.claude/rules/sat-ground-truth.md:10-15`; commit `7085821c9` | `.claude/rules/sat-ground-truth.md` (directives 2026-11-21 en 2026-11-28) |
| S11.20 | Nieuw: de stille lancering van OTGW32 (geen Discord-aankondiging van de hardware) staat in `.claude/rules/discord.md` en de servergids, maar niet in het AGENT-CORE-blok dat Codex en Copilot lezen; dat blok zegt alleen "may be named in public", hoewel de directive-changelog de stille lancering juist in de Discord-regel van dat blok plaatst | `CLAUDE.md:27`; `AGENTS.md:22`; `.claude/rules/discord.md:5`; `docs/guides/discord-mcp-server.md:64`; `docs/process/directive-changelog.md:34` | beide gelden; de beperking is de latere directive van dezelfde dag (2026-11-27) |
| S11.21 | Nieuw: de melding aan een aanvrager gaat "in English", ook op de plek waar hij vroeg; de servergids zegt eveneens "Answer in English". Sinds 2026-11-21 geldt in `#nederlandse-ondersteuning` altijd Nederlands | `.claude/skills/beta-release-2x/SKILL.md:360`; `.claude/skills/release-2x/SKILL.md:217`; `docs/guides/discord-mcp-server.md:56`; `CLAUDE.md:27` | `CLAUDE.md` (AGENT-CORE, later en algemener) |
| S11.22 | Nieuw: `/update-docs-2x` staat het noemen van de OTGW32 in README, handleidingen en release-notes toe, maar zijn controlestap eist in release-modus nog nul treffers voor "otgw32" in `README.md` en de release-notes (zie ook hoofdstuk 7) | `.claude/skills/update-docs-2x/SKILL.md:41-44`; `.claude/skills/update-docs-2x/SKILL.md:283`; `CLAUDE.md:27` | `CLAUDE.md` en de regel in de skill zelf; de grepcontrole is een rest |

De vorige versie verwees in S11.11 naar ADR-218 als Proposed; dat deel is opgelost door de acceptatie op 2026-11-26 (`docs/adr/ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md:4-5`).

> **Voor de plaat:** dit hoofdstuk heeft geen eigen zone op plaat A; het staat op drie plekken. De kanalen zijn de gestippelde tegels van zone "CHANNELS": Tweakers alleen met een gestippelde pijl naar de waakvlam, de Discord-kanalen, GitHub en de DM in twee richtingen, met twee nieuwe dunne uitgaande pijlen "notice to requester" en "SAT summary to Sergeant D". In zone "EXTERNAL KNOWLEDGE" verdwijnt de badge "thermo-nova": er komt een kluisje "private SAT register" bovenaan en een badge "Alex Wijn SAT 5.x, reference" onderaan, naast "OpenTherm matrix", "OpenTherm spec" en "toolchains". Naast de bench-units staat één nieuwe leigrijze tegel "NAS: bench jobs, broker, Chromium" met een dunne pijl naar een map "evidence, outside repo". Wie het concentratierisico wil tonen, tekent één dunne gestippelde leigrijze contour om de waakvlam en de bench-tester met het label "one workstation", zonder nieuwe kleur of nieuw icoon.

---

## 12. Cijfers

Gemeten op 2026-11-29 in deze checkout (`dev` @ `0243dfbfc`, firmware 2.0.0-beta.503), naast de waarden van de vorige peildatum 2026-11-15 (`dev` @ `e22c59e`, beta.327). Elke rij noemt de meetwijze, zodat de volgende versie dezelfde meting kan herhalen. In twee weken kwamen er op `dev` 1.351 commits, 171 prerelease-bumps, 19 publieke 2.x-beta-tags, 44 ADR-bestanden en 290 taakbestanden bij. Drie meetpunten zijn niet meer meetbaar: het SAT-register, de herkomst van de entries en de vragenwachtrij staan sinds 2026-11-21 in een privé-submodule (12.2).

Twee meetgrenzen gelden voor alle rijen. De checkout is een shallow clone met de grens op commit `5b8029d61` (2026-11-15 11:36; `git rev-parse --is-shallow-repository`, `.git/shallow`), dus waarden van voor die datum, zoals de stand van 2026-11-04, zijn hier niet opnieuw te meten. En de taaktellingen gelden voor deze checkout: die bevat twee taakbestanden van de docs-branch (TASK-1984 en TASK-3170) die niet op `dev` staan.

### 12.1 De meettabel

**Firmware, commits en releases**

| Meetpunt | 2026-11-29 | 2026-11-15 | Meetwijze / bron |
|---|---|---|---|
| Firmwareversie op `dev` | 2.0.0-beta.503; `dev`-HEAD staat 18 commits voorbij tag `v2.0.0-beta.503`, zonder nieuwe bump | 2.0.0-beta.327 | `grep _VERSION_PRERELEASE src/OTGW-firmware/version.h` (`src/OTGW-firmware/version.h:10`); `git rev-list --count v2.0.0-beta.503..0243dfbfc` |
| Prerelease-bumps op `dev` sinds `e22c59e` (nieuw meetpunt) | 171 commits wijzigden `_VERSION_PRERELEASE` (beta.327 naar beta.503, +176); drukste dag 2026-11-16 met 28; 0 op 23 en 24 november; ongeveer 12,8 per kalenderdag over 13,4 dagen (berekend) | n.v.t.; de meting van 2026-11-05 gaf 8,7 per kalenderdag over 30 dagen (ander venster) | `git log -G"_VERSION_PRERELEASE" --format=%ad --date=short e22c59e..0243dfbfc -- src/OTGW-firmware/version.h \| sort \| uniq -c`; `docs/process/agentic-throughput-2026-11-05.md:30-31` |
| Commits op `dev` sinds `e22c59e` (nieuw) | 1.351: 1.312 zonder merges, 39 merges; drukste auteursdagen 2026-11-16 (212), 2026-11-27 (198) en 2026-11-21 (164) | n.v.t. | `git rev-list --count [--no-merges\|--merges] e22c59e..0243dfbfc`; `git log --format=%ad --date=short \| uniq -c` |
| Co-auteurs in die commits (nieuw) | 879 met een `Co-Authored-By`-trailer van de Opus-familie, 421 van de Sonnet-familie (vanaf 2026-11-24), 12 zonder trailer; de committer is in alle 1.312 commits de maintainer | n.v.t. | `git log --no-merges --format='%(trailers:key=Co-Authored-By,valueonly)' e22c59e..0243dfbfc \| sort \| uniq -c`; `git log --no-merges --format='%an\|%cn'` |
| Commitlabels in de onderwerpregels (nieuw) | 322 met `[no-task]`, 78 met `[no-src]`; 339 verschillende `TASK-NNN`-nummers | n.v.t. | `git log --no-merges --format=%s e22c59e..0243dfbfc`, geteld met `grep -c` en `grep -oE 'TASK-[0-9]+' \| sort -u` |
| Publieke 2.x-beta-tags (nieuw) | 19 nieuwe tags, `v2.0.0-beta.339` tot en met `v2.0.0-beta.503` (2026-11-16 tot 2026-11-28); in totaal 47 `v2.0.0-beta`-tags; daarnaast 1.x-tag `v1.7.10` (2026-11-20) | 28 `v2.0.0-beta`-tags; laatste was beta.323 | `git for-each-ref --sort=creatordate refs/tags`, tagger-datum na `e22c59e`; `git tag -l 'v2.0.0-beta.*' \| wc -l` |
| Tussenpoos tussen publieke beta-tags (nieuw) | twee keer korter dan 3 uur: beta.438 naar beta.451 in 2 uur 17 (2026-11-26) en beta.496 naar beta.503 in 2 uur 32 (2026-11-28); beta.503 is getagd om 22:48, na het einde van het publicatievenster; zie S12.6 | n.v.t. | tagger-datum per tag uit `git for-each-ref --sort=creatordate refs/tags`; regel in `.claude/skills/beta-release-2x/SKILL.md:49-52` |
| Release-notesbestanden voor 2.x-beta's (nieuw) | 38, inclusief `RELEASE_NOTES_2.0.0-beta.next-draft.md`; 20 nieuw | 18 | `ls docs/releases/RELEASE_NOTES_2.0.0-beta.*.md`; `git diff --name-status e22c59e HEAD -- docs/releases` |

**SAT-register (privé sinds 2026-11-21)**

| Meetpunt | 2026-11-29 | 2026-11-15 | Meetwijze / bron |
|---|---|---|---|
| Entries in het SAT-register | **Niet meetbaar op HEAD.** Laatste publieke stand: 450 entries in 8.844 regels (commit `1c6920b51`, 2026-11-21). Hoogste entrynummer dat een publieke commit noemt: 563 (commit `937b939cb`, 2026-11-28) | 353 (7.376 regels) | `git show 0c59f2db0^:docs/sat/sergeant-d-corrections.md \| grep -c '^## [0-9]'` en `wc -l`; onderwerpregels van de gitlink-bumps; `.claude/rules/sat-ground-truth.md:12` |
| Herkomst volgens de index | **Niet meetbaar op HEAD.** Laatste publieke stand (450): 381 Sergeant D, 45 maintainer, 19 port-team, 5 onbekend | 293 Sergeant D, 41 maintainer, 16 port-team, 3 onbekend | veld `source` in `git show 0c59f2db0^:docs/sat/sergeant-d-corrections.index.json` |
| Vragen in de SAT-wachtrij | **Niet meetbaar op HEAD.** Laatste publieke stand: 278 rijen: 248 answered, 28 dropped, 1 queued, 1 asked | 227: 184 answered, 25 dropped, 14 queued, 4 asked | `ROW`-regex van `scripts/sat_open_questions.py:20` op `git show 0c59f2db0^:docs/sat/open-questions.md`, per statuswoord |
| Commits op de gitlink van het register (nieuw) | 68 commits raken `docs/sat/decisions`, alle vanaf 2026-11-21: 1 verhuiscommit (`0c59f2db0`), 65 pointer-bumps, 1 release-commit, 1 SAT-codecommit; 60 dragen `[no-task]` | n.v.t. (submodule bestond niet) | `git rev-list --count e22c59e..0243dfbfc -- docs/sat/decisions`; `.gitmodules:10-13` |

**Backlog**

| Meetpunt | 2026-11-29 | 2026-11-15 | Meetwijze / bron |
|---|---|---|---|
| Actieve taken | 768: 584 Done, 152 To Do, 31 In Progress, 1 In Review; op `dev` 766 | 477: 357 Done, 58 To Do, 44 In Progress, 18 In Review | eerste regel `status:` in `backlog/tasks/*.md` |
| Nieuwe taakbestanden op `dev` (nieuw) | 290 toegevoegd, 101 gewijzigd, 0 verwijderd | n.v.t. | `git diff --name-status e22c59e 0243dfbfc -- backlog/tasks` |
| Taaknummerbereik (nieuw) | TASK-1 tot TASK-3170 (op `dev` tot TASK-3169); sprong van TASK-2045 naar TASK-2908 | hoogste nummer TASK-1983 | `ls backlog/tasks`, nummers gesorteerd; zie S12.4 |
| Subtaken en prioriteit | 50 subtaken; 207 high, 234 medium, 230 low, 97 zonder | 31 subtaken; 114 high, 159 medium, 164 low, 40 zonder | bestandsnaam `task-N.M` in `ls backlog/tasks`; eerste regel `priority:` |
| Taken met label `needs-maintainer-ok` (nieuw) | 15: 11 Done, 4 To Do | 11 | labelregel `- needs-maintainer-ok` in de frontmatter; de regel staat in `CLAUDE.md:18` |
| Gearchiveerde taken | 1.324; 2 toegevoegd, 1 verwijderd, 35 hernoemd (TASK-3042) | 1.323 | `ls backlog/archive/tasks \| wc -l`; `git diff --name-status -M e22c59e HEAD -- backlog/archive`; commit `78571bc20` |
| Dubbele taak-ID's (nieuw) | 0 op HEAD; op 2026-11-25 waren het 29 ID's, opgelost door 35 archiefbestanden te hernummeren | n.v.t. | `id:`-regel van elk taakbestand door `uniq -d`; commit `78571bc20`; `scripts/check_backlog_task_ids.py:1-12`; `.githooks/pre-commit:43-56` |

**ADR's**

| Meetpunt | 2026-11-29 | 2026-11-15 | Meetwijze / bron |
|---|---|---|---|
| ADR-bestanden | 289 (ADR-001 tot ADR-311; ADR-227 en ADR-269 tot en met ADR-289 ontbreken) | 245 (tot ADR-248) | `ls docs/adr/ADR-[0-9]*.md \| wc -l`; `docs/adr/README.md:1201` |
| ADR-statussen (frontmatter) | 228 Accepted, 48 Superseded, 8 Proposed, 3 Rejected, 2 Amended | 196 Accepted, 40 Superseded, 5 Proposed, 2 Rejected, 2 Amended | eerste regel `status:` per ADR-bestand, zoals `scripts/adr_governance.py:73-75` het leest; zie S12.1 |
| Nieuwe ADR's sinds de vorige peildatum (nieuw) | 44: ADR-234, 243, 249-268 en 290-311; 32 Accepted, 8 Proposed, 3 Superseded, 1 Rejected; geen ervan binding | n.v.t. | `git diff --name-status --diff-filter=A e22c59e HEAD -- 'docs/adr/ADR-[0-9]*.md'` |
| ADR's met `date:` per maand | 40 in oktober, 88 in november (tot de 29e) | 40 in oktober, 43 in november (tot de 15e) | `date:` in de frontmatter |
| Binding ADR's | ongewijzigd: 12 met `binding: true`, waarvan 10 Accepted (088, 091, 097, 101, 146, 177, 201, 217, 239, 242) en 2 Superseded (122, 124) | hetzelfde | `grep -l '^binding: true' docs/adr/ADR-[0-9]*.md`; lijst in `CLAUDE.md:80-90` |
| ADR's met een Enforcement-sectie | 62: 43 met een JSON-blok (27 met een declaratieve regel, 17 met `llm_judge: true`, 7 met beide), 19 alleen proza | 58: 40 JSON (24 / 17 / 7), 18 proza | `^## Enforcement` per ADR, eerste JSON-blok in die sectie geparsed |

**Poorten en tests**

| Meetpunt | 2026-11-29 | 2026-11-15 | Meetwijze / bron |
|---|---|---|---|
| Checks in `evaluate.py` | 43 checkfuncties, 28 resultaatcategorieën, 4.041 regels; nieuw is `check_mqtt_pacer_wiring` (`evaluate.py:1976`). Gedraaid in deze ronde: `python3 evaluate.py --quick` op de docs-branch (HEAD `bf1e609c7`, buiten de docs gelijk aan `dev` `0243dfbfc`), 2026-11-29 09:17 UTC: 97 resultaten, 90 PASS, 0 WARN, 0 FAIL, 7 INFO, exit 0. Laatste eerdere uitslag met telling in een commitbericht: 89 pass, 0 FAIL (commit `91ee5fda8`, 2026-11-27 06:08); later die dag nog "0 failed" zonder telling (commit `2ff191c2e`); op 2026-11-28 meldt een lane 89 pass, 1 FAIL op ADR-verwijzingen die pas op `origin/dev` oplossen (commit `88d15d27e`) | 42 checkfuncties, 28 categorieën | `grep -c 'def check_' evaluate.py`; verschillende eerste argumenten van `EvaluationResult(` |
| Python-tests | 380; in CI draait automatisch alleen `tests/test_adr_governance.py` | 274 | `ls tests/test_*.py \| wc -l`; `.github/workflows/adr-governance.yml:60` |
| Web UI-tests (nieuw) | 120 `tests/webui/*.test.mjs`; lokaal met `python scripts/run_tests.py --webui`; in CI alleen handmatig, twee ervan | 83 | `git ls-files tests/webui \| grep -c '\.test\.mjs$'`; `scripts/run_tests.py:13`; `.github/workflows/webui-chrome-leak.yml:43` |
| Host-harnassen in `test/host` | aantallen ongewijzigd: 40 C++-harnassen plus 35 Python-drivers. Nieuw: ze bouwen ook met g++/clang++; op een niet-Windows-host alleen met `--host-gxx` of `OTGW_HOST_GXX=1` (TASK-3020) | 40 + 35, alleen MSVC op Windows | `ls test/host/test_*` per extensie; `scripts/run_tests.py:192-193`; `scripts/run_tests.py:205-215` |
| Git-hooks en Claude Code-hooks (nieuw) | `.githooks`: 4 hooks (`commit-msg`, `post-checkout`, `pre-commit`, `pre-push`); `.claude/settings.json`: 10 hookregistraties (SessionStart 3, PreToolUse 3, PostToolUse 3, Stop 1) en 3 scripts in `.claude/hooks` | 3 git-hooks; Claude Code-hooks ongewijzigd | `ls .githooks`; `ls .claude/hooks`; `hooks`-sleutel van `.claude/settings.json` geteld; `.githooks/pre-push:1-6` |

**Werkplaats en kennisbank**

| Meetpunt | 2026-11-29 | 2026-11-15 | Meetwijze / bron |
|---|---|---|---|
| Skills / commands / eigen subagents / workflows | ongewijzigd in aantal: 11 / 2 / 1 / 1 (+1 gearchiveerd); inhoudelijk gewijzigd: 5 `SKILL.md`'s en 1 command | 11 / 2 / 1 / 1 (+1) | `.claude/skills/*/SKILL.md`, `.claude/commands`, `.claude/agents`, `.claude/workflows`; `git diff --name-status e22c59e HEAD -- .claude/skills .claude/commands` |
| Copilot-agentprofielen / GitHub-workflows | 13 / 8; nieuw: `webui-chrome-leak.yml` (handmatig) | 13 / 7 | `ls .github/agents/*.md`; `ls .github/workflows/*.yml`; `.github/workflows/webui-chrome-leak.yml:1-12` |
| Scripts | 76 getrackte items direct onder `scripts/` (70 bestanden, 6 mappen), waarvan 8 `sat_*`; 168 bestanden recursief; nieuwe map `scripts/nas-bench` (29 bestanden) | 65, waarvan 6 `sat_*`; 129 recursief | `git ls-tree --name-only HEAD scripts/ \| wc -l`; `git ls-files scripts \| wc -l` |
| Regels in de instructiebestanden | `CLAUDE.md` 193 plus 297 in `.claude/rules/` (discord 39, firmware-coding 163, navigation 51, openwolf 15, sat-ground-truth 29); `AGENTS.md` 944; `.github/copilot-instructions.md` 1.489 | `CLAUDE.md` 189 plus 287; `AGENTS.md` 938; copilot-instructions 1.487 | `wc -l CLAUDE.md AGENTS.md .github/copilot-instructions.md .claude/rules/*.md` |
| Maintainer-directives in de changelog (nieuw) | 23 rijen onder "Directives in force", 11 onder "Replaced directives" | 17 en 7 | tabelrijen in `docs/process/directive-changelog.md:8-35` en `:36-51` |
| Submodules (nieuw) | 4; nieuw is `docs/sat/decisions`. In deze checkout is geen van de vier uitgecheckt (`git submodule status` toont bij alle vier `-`); voor dit document tellen `other-projects` en `docs/sat/decisions` | 3 | `grep -c '^\[submodule' .gitmodules`; `.gitmodules:1-13` |
| Codegraaf | ongewijzigd: 1.628 nodes, 3.220 edges, 93 communities, rapport van 2026-07-26; geen commit op `graphify-out` sinds `e22c59e` | hetzelfde | `graphify-out/GRAPH_REPORT.md:1`; `graphify-out/GRAPH_REPORT.md:8`; `git log e22c59e..HEAD -- graphify-out`; zie S12.2 |
| OpenWolf-buglog | ongewijzigd: 224 entries | 224 | lengte van de JSON-lijst in `.wolf/buglog.json`; zie S12.3 |
| C4-documenten | 20; 13 inhoudelijk gewijzigd | 20 | `ls docs/c4/*.md`; `git diff --name-status e22c59e HEAD -- docs/c4` |
| Doorloop- en wachttijden | geen nieuwe meting; de laatste is van 2026-11-05 | dezelfde meting | `ls docs/process`; `scripts/agentic_throughput.py` in deze ronde niet gedraaid; zie 12.5 |

### 12.2 Niet meer meetbaar: het SAT-register

Het register en de vragenwachtrij staan sinds 2026-11-21 in de privé-repo `OTGW-sat-decisions`, gekoppeld als submodule `docs/sat/decisions/` (`.claude/rules/sat-ground-truth.md:12`; `.gitmodules:10-13`; verhuiscommit `0c59f2db0`). De submodule is in deze checkout niet uitgecheckt. De drie oude meetwijzen vervallen daardoor:

| Vervallen meting | Waarom | Wat nog wel kan |
|---|---|---|
| `grep -c '^## [0-9]' docs/sat/sergeant-d-corrections.md` | het pad bestaat niet meer op HEAD | de publieke geschiedenis tot commit `1c6920b51` (`git show 0c59f2db0^:...`), of entrynummers die een publieke commit noemt |
| `source` in `docs/sat/sergeant-d-corrections.index.json` | idem | idem |
| `ROW`-regex op `docs/sat/open-questions.md` | het script leest nu `docs/sat/decisions/open-questions.md` (`scripts/sat_open_questions.py:19`) en slaat over als de submodule ontbreekt (`scripts/sat_open_questions.py:100-102`) | publieke commits noemen geen totalen meer, alleen losse aanwijzingen |

Wat de publieke commits nog laten zien: een gitlink-bump van 2026-11-27 noemt 504 entries (commit `3c9402436`) en de laatste bump van 2026-11-28 noemt de entries 549 tot 563 (commit `937b939cb`). Inhoud van entries staat niet in dit document.

```mermaid
pie showData
  title SAT register entries by source, last public state 2026-11-21 (450)
  "Sergeant D" : 381
  "Maintainer" : 45
  "Port team" : 19
  "Unknown" : 5
```

```mermaid
xychart-beta
  title "SAT register entries, public evidence only"
  x-axis ["11-15", "11-21 last public", "11-27 commit msg", "11-28 commit msg"]
  y-axis "Entries" 0 --> 600
  bar [353, 450, 504, 563]
```

De eerste twee staven zijn geteld in het bestand zelf (`git show e22c59e:...` en `git show 0c59f2db0^:...`); de laatste twee zijn nummers uit de onderwerpregels van commit `3c9402436` en commit `937b939cb`, geen telling.

### 12.3 ADR's en taken in beeld

```mermaid
pie showData
  title ADR files by frontmatter status (289)
  "Accepted" : 228
  "Superseded" : 48
  "Proposed" : 8
  "Rejected" : 3
  "Amended" : 2
```

```mermaid
pie showData
  title Active backlog tasks by status (768)
  "Done" : 584
  "To Do" : 152
  "In Progress" : 31
  "In Review" : 1
```

De acht Proposed ADR's zijn ADR-267, 303, 306, 307, 308, 309, 310 en 311; de drie Rejected zijn ADR-142, 144 en 304 (frontmatter `status:`). Bij de taken verschoof het zwaartepunt: To Do groeide van 58 naar 152, In Review kromp van 18 naar 1.

### 12.4 Tempo: prerelease-bumps per dag

Elke firmwarecommit draagt een eigen bump van `_VERSION_PRERELEASE` (hoofdstuk 7). Het aantal bump-commits per dag is daarmee een maat voor het firmwaretempo op `dev`.

```mermaid
xychart-beta
  title "Prerelease bump commits per day on dev, e22c59e..0243dfbfc (171)"
  x-axis ["14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28"]
  y-axis "Bump commits" 0 --> 30
  bar [1, 4, 28, 6, 13, 21, 3, 12, 1, 0, 0, 20, 15, 20, 27]
```

De x-as is de dag in november 2026. Meetwijze: `git log -G"_VERSION_PRERELEASE" --format=%ad --date=short e22c59e..0243dfbfc -- src/OTGW-firmware/version.h | sort | uniq -c`, in deze ronde opnieuw gedraaid; de uitkomst is gelijk aan het feitenblad (171 commits).

Wat het getal wel en niet meet:

- Het telt commits die de regel `_VERSION_PRERELEASE` raken, op auteursdatum. Daardoor valt één commit op 2026-11-14, voor de basiscommit: hij is eerder geschreven en later op `dev` geland.
- Het telt ook de merges mee die de regel raken. Met `--first-parent` geeft hetzelfde commando 163.
- 171 commits verhoogden het nummer met 176 (327 naar 503): niet elke bump is precies één stap.
- 23 en 24 november hebben geen bump en ook geen beta-tag (`git for-each-ref --sort=creatordate refs/tags`).
- Het is geen maat voor publieke releases: dat waren er 19 in dezelfde periode.

### 12.5 Groei in twee weken

| Meetpunt | 2026-11-15 | 2026-11-29 | Verschil |
|---|---|---|---|
| Prerelease-nummer | beta.327 | beta.503 | +176 |
| Publieke `v2.0.0-beta`-tags | 28 | 47 | +19 |
| Actieve taken | 477 | 768 | +291 |
| ADR-bestanden | 245 | 289 | +44 |
| Python-tests | 274 | 380 | +106 |
| Web UI-tests | 83 | 120 | +37 |
| Release-notesbestanden 2.x-beta | 18 | 38 | +20 |
| Scripts direct onder `scripts/` | 65 | 76 | +11 |
| Directives in force / replaced | 17 / 7 | 23 / 11 | +6 / +4 |
| Git-hooks | 3 | 4 | +1 |
| GitHub-workflows | 7 | 8 | +1 |
| Checkfuncties in `evaluate.py` | 42 | 43 | +1 |
| Regels `CLAUDE.md` plus `.claude/rules/` | 476 | 490 | +14 |
| Codegraaf, OpenWolf-buglog, skills, Copilot-profielen | 1.628 nodes, 224, 11, 13 | gelijk | 0 |

De bronnen staan in de rijen van 12.1. De groei zit in het werk zelf (taken, ADR's, tests, releases); de werkplaats (skills, agents, profielen) bleef in aantal gelijk en veranderde alleen inhoudelijk.

Doorlooptijden en wachttijden staan niet in deze tabellen: die meet `scripts/agentic_throughput.py`, en dat script is in deze alleen-lezen ronde niet gedraaid. De laatste meting (`docs/process/agentic-throughput-2026-11-05.md`, venster van 30 dagen) gaf 8,7 prerelease-tags per kalenderdag (`:31`) en 80 % van de getimede SAT-antwoorden binnen 2,4 uur (`:22`). De grootste wachttijd zat in de voorraad open taken (`:39`). Op basis daarvan besloot Robert (maintainer) op 2026-11-05 om niet op te schalen (`backlog/tasks/task-1636 - Decide-on-scaling-the-build-bench-and-Discord-host.md:35`). De 12,8 bump-commits per dag uit 12.1 zijn met een andere meetwijze en over een ander venster gemeten en zijn daarmee niet direct vergelijkbaar.

### 12.6 Spanningen

- **S12.1 De ADR-statustelling verschilt per bron.** De frontmatter geeft 228 Accepted, 48 Superseded en 2 Amended; de gegenereerde samenvatting in `docs/adr/README.md:1201-1207` geeft 231 Accepted, 45 Superseded, 1 Amended en 1 "Superseded by adr-124". Een voorbeeld: ADR-124 heeft in de frontmatter `status: "Superseded"` (`docs/adr/ADR-124-ha-discovery-seven-device-topology.md:4`). Leidend is de frontmatter: `scripts/adr_governance.py:73-75` leest die als eerste en `CLAUDE.md:80` noemt de frontmatter de bron van waarheid voor binding. Dit hoofdstuk telt daarom de frontmatter.
- **S12.2 De codegraaf is van juli.** `CLAUDE.md:179` vraagt na een wijziging in `src/` om `graphify update src`, maar het getrackte rapport draagt de datum 2026-07-26 (`graphify-out/GRAPH_REPORT.md:1`) en kreeg sinds `e22c59e` geen commit, terwijl 196 commits zonder merges `src/` raakten. Alleen `graph.json` en `GRAPH_REPORT.md` zijn getrackt (`.gitignore:117-120`); lokale updates komen dus niet in git. Leidend is `CLAUDE.md`; het cijfer in 12.1 beschrijft de graaf van juli.
- **S12.3 De OpenWolf-buglog staat stil.** `.wolf/OPENWOLF.md:53-55` schrijft bug-logging voor, maar de getrackte buglog bleef op 224 entries, terwijl `dev` in dezelfde periode 88 commits kreeg met fix, fixes of fixed in de onderwerpregel (`git log --no-merges --format=%s e22c59e..0243dfbfc | grep -ciE '\bfix(es|ed)?\b'`); sinds `e22c59e` raakte één commit `.wolf/`, en dat was `anatomy.md` (commit `9f0ccba38`). Leidend is `CLAUDE.md`, dat het OpenWolf-protocol elke sessie laat gelden (`CLAUDE.md:3-5`). Of entries lokaal wel geschreven maar niet gecommit worden, is uit de repo niet te meten; vastgesteld is alleen dat het getrackte meetpunt stilstaat.
- **S12.4 Nummergaten zonder uitleg op `dev`.** Taaknummers springen van TASK-2045 naar TASK-2908 en ADR-269 tot en met ADR-289 bestaan niet (`docs/adr/README.md:1201` telt 289 bestanden tot ADR-311). De verklaring, een voor research gereserveerd blok (taken 2900-2999, ADR's 290-299), staat alleen in commit `157181663` op `origin/research/cloud-recording`, en die commit is geen voorouder van `dev` (`git merge-base --is-ancestor`). Op `dev` staat alleen hoe ADR-290 er kwam: commit `97a243b7a` bracht het bestand van de telemetrie-lane mee zodat de verwijzingen van ADR-268 oplossen; de volgende ADR's op `dev` nummerden daarna door vanaf ADR-291. Een tekst over het blok zelf is op `dev` niet gevonden. De tellingen in dit hoofdstuk tellen bestanden, niet het hoogste nummer.
- **S12.5 Commentaar in `scripts/run_tests.py` loopt achter.** De docstring en het commentaar bij `HOST` zeggen nog dat de `test/host`-harnassen alleen op Windows met MSVC draaien (`scripts/run_tests.py:4-5`; `scripts/run_tests.py:30`), terwijl dezelfde file `--host-gxx` en `OTGW_HOST_GXX=1` biedt (`scripts/run_tests.py:192-193`; `scripts/run_tests.py:205-215`). Leidend is de code; de rij "Host-harnassen" in 12.1 volgt de code.
- **S12.6 Tagtijden en het publicatievenster.** Sinds 2026-11-27 geldt hoogstens één publieke beta per 3 uur, gepubliceerd tussen 07:00 en 22:00 (`.claude/skills/beta-release-2x/SKILL.md:49-52`; `CLAUDE.md:18`; `docs/process/directive-changelog.md:32`). Op 2026-11-28 is beta.496 getagd om 20:16 en beta.503 om 22:48 (`git for-each-ref --sort=creatordate refs/tags`; releasecommit `7bbce9d8f` om 22:45). Dat is 2 uur 32 na de vorige tag en na 22:00; de hotfix-uitzondering (`.claude/skills/beta-release-2x/SKILL.md:71-72`) past niet op de inhoud van beta.503 (tagonderwerp "SAT 5.1.0 alignment, self-tune counts very low power hours"). De tagtijd is niet de publicatietijd op GitHub, en die is offline niet te meten. Leidend is de regel in de skill en `CLAUDE.md`; dit hoofdstuk meldt alleen de tagtijden. De eerdere korte tussenpoos van 2026-11-26 (2 uur 17) viel nog onder de uurslots van 2026-11-25 (`docs/process/directive-changelog.md:40`).

---

## 13. Bevindingen

De bevindingen F9-F19 van 2026-11-15 zijn nooit op `dev` geland: Robert (maintainer) sloot PR 703 op 2026-11-29, en op `dev` staat nog de momentopname van 2026-11-04 met alleen F1-F8 (`task-3170:22`; `0243dfbfc:docs/process/agentic-setup.md:6`, `:342-351`). Op 2026-11-29 blijven F1-F8 opgelost, is van F9-F19 geen enkele volledig opgelost (F11 deels) en komen er negen nieuwe bevindingen bij, F20-F28. De nieuwe risico's hebben één patroon: een regel is in de kern gewijzigd, maar wat ervan is afgeleid (skills, documenten, tests, taakstatus) volgt niet, en er is geen poort die dat verschil ziet. Geen van de bevindingen raakt de bewijsketen van een firmwaretaak direct.

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A["Snapshot 2026-11-04<br/>F1 to F8"]:::store --> B["Improvement tasks<br/>TASK-1625 to TASK-1636"]:::ship
  B --> C["F1 to F8 solved<br/>still true on 2026-11-29"]:::ship
  D["Version 2026-11-15<br/>F9 to F19, P1 to P10"]:::store --> E["PR 703 closed 2026-11-29<br/>never landed on dev"]:::stop
  E --> F["F9 to F19 on 2026-11-29<br/>0 solved, 1 partly, 10 open"]:::gate
  G["Changes 2026-11-15 to 2026-11-29<br/>SAT flip, private register,<br/>beta window, retro hooks"]:::store --> H["New findings<br/>F20 to F28"]:::stop
  F --> I["Chapter 14<br/>proposals"]:::store
  H --> I
```

### 13.1 Wat goed werkt

| # | Wat goed werkt | Status op 2026-11-29 | Bron |
|---|---|---|---|
| W1 | Streng bewijsregime: oud tegen fix, Done alleen met bewijs uit dezelfde sessie | Nog waar; de regels staan ongewijzigd in het AGENT-CORE-blok en de bugfixsectie | `CLAUDE.md:21`; `CLAUDE.md:122-138` |
| W2 | SAT-claims dragen een citaat; het register wordt vóór de bouw bijgewerkt | Gewijzigd (2026-11-21). De citaat- en registerplicht blijven. De rangorde is omgedraaid door ADR-292: onze implementatie met de vastgelegde besluiten is leidend, Alex Wijns SAT (nieuwste 5.x) is referentie. Het register is privé en in deze checkout niet uitgecheckt, dus het aantal entries is niet te tellen; de hoogste entry die de commitgeschiedenis noemt, is 563 (op 2026-11-15: 353). Gevolgen: F20 en F21 | `.claude/rules/sat-ground-truth.md:10-15`; `docs/adr/ADR-292-*.md:1-6`; commit `937b939cb` |
| W3 | Eén tag per firmwarecommit maakt testerfeedback toewijsbaar | Nog waar; bump-plicht in de kern en in de pre-commit-hook | `CLAUDE.md:24`; `.githooks/pre-commit:14-41` |
| W4 | Het postscript weigert bij twijfel | Nog waar; het weigert tenzij de zip-githash HEAD is en `src/` schoon | `.claude/rules/discord.md:19` |
| W5 | Alle twaalf verbetertaken van 2026-11-04 zijn uitgevoerd | Nog waar; TASK-1625 tot en met TASK-1636 en TASK-1658 staan op Done | frontmatter `status: Done` in alle dertien taakbestanden, bijvoorbeeld `task-1636:4`; `task-1658:4` |

Nieuw sinds 2026-11-15 in dezelfde lijn: vier lokale poorten. Pre-commit weigert een tweede backlogbestand met hetzelfde id (`.githooks/pre-commit:43-58`; TASK-3042, commit `f00802fce`, 2026-11-25); de andere drie komen uit de retro van 2026-11-26: commit-msg weigert een `docs(adr)`- of `docs(skill)`-onderwerp met een tijd na de auteursdatum (`.githooks/commit-msg:85-101`), pre-push weigert een taak-id dat `origin/dev` onder een andere bestandsnaam heeft (`.githooks/pre-push:1-23`), en `scripts/assert-head.sh` controleert HEAD vóór de build start (commit `e78ec605c`). Ze dichten de gaten van F14 niet.

### 13.2 Bevindingen van 2026-11-04 (F1-F8): status

| # | Ernst | Bevinding (2026-11-04) | Status op 2026-11-29 | Bron |
|---|---|---|---|---|
| F1 | Hoog | Instructies lopen uiteen tussen agents | Opgelost (TASK-1625). Het AGENT-CORE-blok staat woordelijk in drie bestanden, met drifttest. Sinds 2026-11-15 uitgebreid met "DM default" en "Status reports" (2026-11-26) en bijgewerkt voor OTGW32, het beta-venster en `rest_max_inflight`. Restant: F13 | `CLAUDE.md:12-29`; `AGENTS.md:7-24`; `.github/copilot-instructions.md:3-20`; `tests/test_agent_core_block.py:1-9` |
| F2 | Hoog | CI ziet de hoofdlijn niet | Opgelost (TASK-1626). Build, evaluate en ADR-governance draaien op push naar `dev`; build niet bij docs-only; ADR-governance alleen bij ADR-paden. Restant: F12 | `.github/workflows/build.yml:18-27`; `.github/workflows/evaluate.yml:12-15`; `.github/workflows/adr-governance.yml:25-33` |
| F3 | Middel | De omgeving zit vast aan één werkplek | Opgelost met geaccepteerd restrisico (TASK-1627, TASK-1632; besluit van 2026-11-05 om niet op te schalen). Restant: het runbook mist de supervisor (F17) | `docs/guides/second-machine-setup.md:33-37`; `scripts/alpha_ledger.py:2-17`; `task-1636:41` |
| F3b | Middel | Builds door hooks laten een build-stempel achter | Opgelost (TASK-1628, gecontroleerd in TASK-1658). De hook is sinds `e22c59e` niet gewijzigd; dat hij zelf `python3 build.py` aanroept, was al een spanning in de versie van 2026-11-15 | `.claude/hooks/session-start-build-toolchain.sh:31-50`; `task-1658:4` |
| F4 | Middel | Regels groeien als lagen bij | Opgelost (TASK-1631, TASK-1635). `CLAUDE.md` telt nu 193 regels (was 189), testlimiet 230. Restant: F11 | `tests/test_claude_md_core.py:15`, `:31-33`; `docs/process/directive-changelog.md:3-6` |
| F5 | Middel | SAT-register en wachtrij ongestructureerd | Opgelost, verhuisd (2026-11-21). Statusgenerator en index bestaan, maar lezen nu uit de privé-submodule `docs/sat/decisions/`; het oude citaat `docs/sat/sergeant-d-corrections.index.json` vervalt. Gevolg: F20 | `scripts/sat_open_questions.py:19`; `scripts/sat_corrections_index.py:38-39`; `.gitmodules:10-13` |
| F6 | Laag | Doorvoer niet gemeten | Opgelost (TASK-1633, TASK-1636). De meting van 2026-11-05 is niet herhaald; een nieuwere meting is niet gevonden in `docs/process/` | `scripts/agentic_throughput.py:1-3`; `docs/process/agentic-throughput-2026-11-05.md:14-24` |
| F7 | Laag | Onderzoek tussen gereedschap | Opgelost (TASK-1634): SAT-studies in `tools/research/sat/`; de README noemt zes operationele SAT-scripts in `scripts/`, op HEAD zijn het er acht (nieuw: `sat_selftune_fixture.py` en `sat_selftune_replay.py`, TASK-3106, 2026-11-27) | `tools/research/sat/README.md:7-9`; `git ls-tree --name-only HEAD scripts/`; commits `af8745166`, `f7b6d0f4b` |
| F8 | Laag | Workaround "`backlog task list` is leeg" | Opgelost (TASK-1635): vervangen door de `backlog.cmd`-valkuil | `CLAUDE.md:48` |

### 13.3 Bevindingen van 2026-11-15 (F9-F19): status

Robert besliste op 2026-11-20 de opruimvragen D1-D7 van TASK-2955 met "A" (`docs/plans/2026-11-20-repo-cleanup-plan.md:185`). Dat raakt F15, F17 en F18, maar de uitvoering staat stil (zie F26). Van de voorstellen van 2026-11-15 heeft alleen het `/flash`-deel een taak (TASK-2962, To Do; `task-2962:21`).

| # | Ernst | Bevinding (2026-11-15) | Status op 2026-11-29 | Bron |
|---|---|---|---|---|
| F9 | Hoog | **De praktijk is verder dan de regels**: comms-sessie, supportkanalen, `#beta-testing`, delegatie | Nog open, en gegroeid. De comms-sessie bestaat alleen in skills, een script, ADR's en taaknotities (S6.1). Sinds 2026-11-27 leggen twee staande opdrachten van Robert in beide release-skills twee meldstappen bij "the comms session (BlueFlame)": aanvragers inlichten en Sergeant D (SAT-ontwerper) vertellen wat er in SAT veranderde. `CLAUDE.md` kent de rol nog steeds niet. Phase 0 leest alleen `#alpha-testing` en `#dev-sat-mqtt`; `/check_otgw_issues` sluit de maintainer uit. De delegaties van 2026-11-15 (zes taaknotities) en 2026-11-27 (23 taken in één commit gesloten, `task-2986:40`; commit `fd8655763`) staan nergens als directive | `.claude/skills/beta-release-2x/SKILL.md:90`, `:360-361`; `.claude/skills/release-2x/SKILL.md:217-218`; `.claude/commands/backlog_discord.md:31`; `.claude/commands/check_otgw_issues.md:53`; `task-1919:58`; `CLAUDE.md:18-22` |
| F10 | Hoog | **Oudere procedures volgen de harde regels niet** | Nog open; geen van de vijf bestanden is sinds `e22c59e` gewijzigd. `/check_otgw_issues` schrijft interactieve checkpoints, een `fix-issue`-branch, een patchbump, `addOTWGcmdtoqueue()` en `python build.py --firmware` voor; `/flash` bouwt en flasht zelf; de vertaalskill laat de agent zelf OTA-flashen; `otgw-device-verify` (alleen voor de bench-tester) flasht over USB, waar de regel OTA eerst voorschrijft (`CLAUDE.md:119`); de Copilot-prompt herhaalt het oude patroon. Alleen `/flash` heeft een taak (TASK-2962) | `.claude/commands/check_otgw_issues.md:212`, `:227`, `:237`, `:239`, `:258`, `:263`; `.claude/skills/flash/SKILL.md:16-20`; `.claude/skills/translate_webui_otgw-firmware/SKILL.md:65-69`; `.claude/agents/otgw-device-verify.md:3`; `.github/prompts/check-discord-issues.prompt.md:74`, `:77`, `:89`; `CLAUDE.md:22`, `:26` |
| F11 | Middel | **De directive-changelog loopt achter** | Deels. Nieuwe rijen voor SAT-leidend (2026-11-21), SAT 5.x (2026-11-28), het beta-venster en OTGW32 (2026-11-27); ADR-300 staat als vervanger onder "Replaced". Nog steeds staat "Open questions go to Robert interactively" als geldend. Minstens 14 gedateerde directives van 2026-11-05 tot en met 2026-11-27 hebben geen rij, waaronder de DM-route, de DM-default, de equipment matrix, het privé-register, de letterlijke tijden en de twee staande opdrachten. De rij van 2026-11-14 is ter plekke herschreven, tegen de eigen regel "move its row to Replaced directives" in: de 08:00/20:00-regel en de vierslotsregel van 2026-11-25 hebben geen rij onder "Replaced" (alleen de uurslots wel), en evenmin het oude AGENT-CORE-verbod om OTGW32 publiek te noemen (git `e22c59e:CLAUDE.md:26`) | `docs/process/directive-changelog.md:17-18`, `:26`, `:29`, `:32`, `:34`, `:40-46`, `:54-56`; `CLAUDE.md:19`, `:62` |
| F12 | Hoog | **Binding ADR's zonder CI-poort; drifttests niet in CI** | Nog open. `adr-judge` staat in pre-commit standaard uit, terwijl `CLAUDE.md` ADR-101 en ADR-177 "gated by `bin/adr-judge`" noemt. De RTC-check draait alleen in `build.py`; CI bouwt met `pio run`. Van de 380 Python-tests (was 274) draait in CI alleen `tests/test_adr_governance.py`, en die workflow start alleen op ADR-paden. De nieuwe workflow `webui-chrome-leak.yml` is handmatig en dus geen poort. Dat schuurt met ADR-080 | `.githooks/pre-commit:67-70`; `CLAUDE.md:84`, `:86`, `:112`; `build.py:2707`; `.github/workflows/build.yml:73-74`; `.github/workflows/adr-governance.yml:20-33`, `:59-60`; `scripts/run_tests.py:205`; `.github/workflows/webui-chrome-leak.yml:1-12` |
| F13 | Middel | **Regels uit `.claude/rules/` bereiken Codex en Copilot niet** | Nog open, met twee regels erbij. Naast de equipment matrix (2026-11-11) staan ook de letterlijke tijden (2026-11-26) en de stille lancering van OTGW32 (2026-11-27) alleen in `.claude/rules/discord.md` en de skills. Het AGENT-CORE-blok zegt alleen dat OTGW32 genoemd mag worden, terwijl `discord.md` en de changelog zeggen dat de beperking in dat blok staat. `AGENTS.md` schrijft nog `python build.py` voor; de Copilot-instructies noemen `addOTWGcmdtoqueue` | `.claude/rules/discord.md:5`, `:26`, `:33-39`; `CLAUDE.md:27`; `docs/process/directive-changelog.md:34`; `AGENTS.md:121`, `:205-208`; `.github/copilot-instructions.md:553`, `:609` |
| F14 | Middel | **Handhavingsgaten in de hooks** | Nog open. De guard kijkt alleen naar Edit, Write en MultiEdit, ook al matcht de hook Bash, en de sessies draaien standaard in `bypassPermissions`; zijn melding verwijst naar de verboden backlog-MCP. Commit-msg accepteert een al getrackt taakbestand waar `CLAUDE.md` "staged" zegt. Geen hook bewaakt een push naar `main` of een force-push; de nieuwe pre-push controleert alleen taak-id's. In de praktijk: voor TASK-3042 wijzigde een script op 2026-11-25 met eenmalige toestemming van Robert 35 taakbestanden buiten de CLI om, langs een route die de guard niet ziet | `.claude/hooks/backlog-mcp-guard.py:46-58`; `.claude/settings.json:8`, `:110`; `.githooks/commit-msg:8-11`, `:103-117`; `CLAUDE.md:24`; `.githooks/pre-push:1-6`; `task-3042:43`, `:57`; commits `78571bc20` (hernoemen) en `49e37bcdd` (id-regel en notitie) |
| F15 | Middel | **Toestand en watermerken** | Nog open; besluit D5 ("untrack") is niet uitgevoerd. De drie monitorwatermerken staan in `.gitignore` en zijn toch getrackt; ze worden nog vóór de triage geschreven. Correctie op 2026-11-15: het backlog-watermerk valt bij afwezigheid terug op een uur geleden, dus een verse checkout breekt niets | `.gitignore:74-78`; `.claude/commands/check_otgw_issues.md:54`, `:77`, `:102`; `.claude/commands/backlog_discord.md:40`, `:45`; `docs/plans/2026-11-20-repo-cleanup-plan.md:97`, `:193` |
| F16 | Middel | **Zeggenschap bij backlog-commando's** | Nog open. In `#dev-sat-mqtt` mag iedereen "move", "mark done" en "assign" geven; de maintainer wordt voor backlog-commando's genegeerd | `.claude/commands/backlog_discord.md:21`, `:44`, `:80-81`, `:100-101` |
| F17 | Laag | **Documentatiedrift in gidsen en profielen** | Nog open. `second-machine-setup.md` mist de supervisor en laat de lezer zelf OTA-flashen; `release-workflow.md` beschrijft een niet-bestaande `release.yml`; `RELEASE_PROCESS.md` beschrijft "Merge dev to main". `CLAUDE.md` noemt `python build.py` als pushpoort en zes ADR-reviewchecks waar de kitgids er zeven noemt. D4 houdt de generieke Copilot-agents, dus het Beast Mode-profiel blijft; het gedragsbezwaar ("ambitious persistence > safety > correctness") komt in D4 niet ter sprake (interpretatie) | `docs/guides/second-machine-setup.md:33-46`; `docs/process/release-workflow.md:35-37`; `docs/process/RELEASE_PROCESS.md:52`; `CLAUDE.md:26`, `:116`, `:148`, `:178`; `.claude/adr-kit-guide.md:114`; `.github/agents/gpt-5-beast-mode.agent.md:9-12`; `docs/plans/2026-11-20-repo-cleanup-plan.md:192` |
| F18 | Middel | **De ADR-kit bestaat in vier versies** | Nog open. Gevendorde kit 0.11.0, repokopie `adr-judge` "v0.12.0+", gids 0.30.5, plugin nu 0.61.1. Het verwijderen van `tools/adr-kit` (46 bestanden) staat als commit C5 in het opruimplan en is niet uitgevoerd. De ADR-index is bijgewerkt tot ADR-311, maar zegt "Generated by `bin/adr-index`", een tool die niet in `bin/` staat, en telt 231 Accepted en 45 Superseded waar de frontmatter 228 en 48 geeft | `tools/adr-kit/CHANGELOG.md:7`; `bin/adr-judge:2`; `.claude/adr-kit-guide.md:1`; `task-3164:36`; `docs/adr/README.md:1192-1208`; `docs/plans/2026-11-20-repo-cleanup-plan.md:120-128` |
| F19 | Middel | **Het geheugen van de werkplaats veroudert** | Nog open, en het meetpunt staat stil. De OpenWolf-hooks lezen de buglog als `{bugs: [...]}` terwijl het bestand een lijst is; 224 entries met 219 unieke id's (ongewijzigd). Tussen 2026-11-15 en 2026-11-29 landde geen enkele wijziging van `buglog.json` of `cerebrum.md` in git. De codegraaf is van 2026-07-26 en noemt als grootste knoop een `index.html` die niet meer bestaat; intussen raakten 196 commits `src/`. Het opruimplan houdt `.wolf/` en `graphify-out/` getrackt en zet het verversen buiten scope | `.wolf/hooks/pre-write.js:77-83`; `.wolf/hooks/post-write.js:244-246`; `.wolf/buglog.json:1-3`; `.wolf/OPENWOLF.md:53-55`; `graphify-out/GRAPH_REPORT.md:1`, `:105`; `CLAUDE.md:179`; `docs/plans/2026-11-20-repo-cleanup-plan.md:51`, `:165`, `:201` |

### 13.4 Nieuwe bevindingen sinds 2026-11-15 (F20-F28)

Elke bevinding bundelt spanningen uit de hoofdstukken 3 tot en met 11. De kolom "Regel" geeft de kant die volgens `CLAUDE.md` leidend is, tenzij anders vermeld; de kolom "Praktijk" de kant die ervan afwijkt.

| # | Ernst | Bevinding | Regel (citaat) | Praktijk (citaat) | Gevolg |
|---|---|---|---|---|---|
| F20 | Hoog | **De eerste rang van de SAT-grondwaarheid is publiek niet te controleren.** Het register staat sinds 2026-11-21 in een privé-submodule | Rang 1 zijn de vastgelegde besluiten in `docs/sat/decisions/`; publieke bestanden noemen entries op nummer en citeren ze nooit (`.claude/rules/sat-ground-truth.md:11-12`; `.gitmodules:10-13`) | De registertests slaan zichzelf over zonder de submodule (`tests/test_sat_corrections_index.py:24-27`; `tests/test_open_questions_status.py:29-33`). De pariteitstests lezen een verwijderde map en slaan zich ook over, terwijl de testrun groen meldt; ADR-292 noemt dat zelf "Parity tests check nothing now" en legt de keuze bij Robert (`docs/adr/ADR-292-*.md:293-300`, `:310-311`; `tests/test_thermo_nova_pin.py:23`). Publieke bestanden citeren na de verhuizing toch registerinhoud: ADR-292 (Accepted om 18:34, na de verhuizing van 17:39), ADR-305, ADR-307 en de MsgID-inventaris (`docs/adr/ADR-292-*.md:102-104`; `docs/adr/ADR-305-*.md:88`; `docs/adr/ADR-307-*.md:59`; `docs/sat/sat-msgid-inventory.md:50`; commits `0c59f2db0`, `621b7d061`) | Een buitenstaander, CI, Codex of Copilot kan geen SAT-claim tegen rang 1 toetsen. Een groene testrun zegt in een publieke checkout niets over het register. De citeerregel heeft geen poort; een Accepted ADR is onveranderlijk, dus herstel vraagt een besluit |
| F21 | Middel | **De omkering van de SAT-grondwaarheid is niet doorgevoerd in skills, documenten en tests** | Onze implementatie en `docs/sat/firmware-sat-spec.md` staan op rang 2; Alex Wijns SAT en `thermo-nova-spec.md` zijn "Reference, not leading" (`.claude/rules/sat-ground-truth.md:13-15`; `docs/adr/ADR-292-*.md:1-6`) | `analyze-capture` zegt "the firmware is never the source of truth for SAT behaviour" en eist "a thermo-nova citation" (`.claude/skills/analyze-capture/SKILL.md:59-60`). `/backlog_discord` vraagt bij een registerentry een vergelijking met thermo-nova (`.claude/commands/backlog_discord.md:20`). `firmware-sat-spec.md` noemt de thermo-nova-code "the ground truth; this firmware document is not" (`docs/sat/firmware-sat-spec.md:8`); `sat-comparison.md` en `thermo-nova-spec.md` dragen "ground truth" in de titel (`docs/sat/sat-comparison.md:1-3`; `docs/sat/thermo-nova-spec.md:1-3`). De pintest verwijst nog naar ADR-196 en commit `7beaaf5` (`tests/test_thermo_nova_pin.py:4-13`) | Een agent die de capture-skill letterlijk volgt, toetst SAT-gedrag aan de oude referentie. Het document dat rang 2 draagt, verklaart zichzelf niet leidend |
| F22 | Middel | **SAT-besluiten lopen op drie punten buiten de eigen SAT-regels om** | Sergeant D beslist SAT-gedrag; een conflict met een entry gaat naar hem; een plan voor regelgedrag wacht op zijn OK; besluiten staan in het register vóór de bouw (`CLAUDE.md:18`; `.claude/rules/sat-ground-truth.md:11`, `:23-26`). Geen blokkerende vraag aan Robert (`CLAUDE.md:62`) | ADR-307 (Proposed) laat een order van Robert vóór de per-puntvragen gaan en zegt: "Sergeant D is informed afterwards, not asked" (`docs/adr/ADR-307-*.md:69`). Hetzelfde ADR meldt bij Roberts akkoord op de afwijkingslijst "Register entry: not yet assigned" (`docs/adr/ADR-307-*.md:60-65`, `:77`), en ADR-292 noemt de directive van 2026-11-21 zelf nog geen entry (`docs/adr/ADR-292-*.md:305-309`). ADR-292 is aanvaard "in the coordinator session (AskUserQuestion, 2026-11-21)" (`docs/adr/ADR-292-*.md:73-77`), vijf dagen vóór de uitzondering voor een interactieve batch (`CLAUDE.md:19`) | De uitzonderingen zijn gedateerde orders van Robert en dus geldig, maar ze staan niet in de directive-changelog. Wie alleen de regels leest, ziet een proces dat de laatste week niet zo liep |
| F23 | Middel | **De kernregel "No HTTPS or WSS" staat ongenuanceerd naast twee Accepted ADR's** | "No HTTPS or WSS" in het AGENT-CORE-blok en de firmwareregels (`CLAUDE.md:23`; `AGENTS.md:97`; `.claude/rules/firmware-coding.md:37-39`) | ADR-218 (Accepted 2026-11-26) staat uitgaande TLS-clientverzoeken toe op borden met PSRAM; ADR-302 (Accepted 2026-11-27) legt de telemetrie-upload over TLS vast (`docs/adr/ADR-218-*.md:34-36`; `docs/adr/ADR-302-*.md:130-131`) | Leidend voor uitgaand verkeer is ADR-218 ("Accepted ADRs are binding", `CLAUDE.md:105`), voor inkomend de kernregel. Een agent of reviewer die alleen de kern leest, wijst telemetriewerk af; wie alleen het ADR leest, mist de grens bij inkomend verkeer |
| F24 | Middel | **Tijden en feiten die aan Robert worden toegeschreven, kloppen niet met git** | Elke aan Robert of Sergeant D toegeschreven tijd, datum of getal wordt letterlijk geciteerd met bron, uit een read-back of `date`, nooit uit het geheugen (directive 2026-11-26, `.claude/rules/discord.md:33-39`). Publieke beta's: hoogstens één per 3 uur, gepubliceerd tussen 07:00 en 22:00 (`CLAUDE.md:18`; `.claude/skills/beta-release-2x/SKILL.md:48-53`) | De beta-skill noemt voor 2026-11-25 de tijden 22:00, 22:20 en 22:50; de commits die die tekst schreven zijn van 21:52, 21:56 en 22:05 (`.claude/skills/beta-release-2x/SKILL.md:50-51`, `:59`, `:66`, `:76`; commits `193ca8e56`, `fb4e098c2`, `d28999402`). De hook controleert alleen het commit-onderwerp (`.githooks/commit-msg:85-101`). ADR-290 noemt ADR-218 "accepted by Robert 2026-11-20", terwijl ADR-218 zelf 2026-11-26 geeft (`docs/adr/ADR-290-*.md:51-55`; `docs/adr/ADR-218-*.md:34`, `:38`). ADR-298 noemt een tijdelijke grens van 99,5 % in een script dat 98 % hanteert (`docs/adr/ADR-298-*.md:66-67`; `scripts/check_app_size.py:14-15`). De tag `v2.0.0-beta.503` is van 22:48, 2 uur 32 na die van `beta.496` (git-tags) | De werkelijke tijden zijn niet gevonden in de repo; de inhoud van de directives wordt niet betwist. Het publicatiemoment van `beta.503` staat niet in de repo, dus of het venster is overschreden, is niet vastgesteld. De regel van 2026-11-26 is op oudere tekst niet toegepast |
| F25 | Middel | **De release-skills dragen meerdere generaties regels tegelijk** | Phase 0 van de beta-skill: release-docs IN de kandidaatcommit, "no docs-only release commit on top of the candidate"; geen slots meer maar een venster; "No dev freeze" en "No push freeze" (`.claude/skills/beta-release-2x/SKILL.md:48-53`, `:75-78`, `:103`, `:113`). OTGW32 mag in README, handleidingen en release notes (`.claude/skills/update-docs-2x/SKILL.md:41-44`; `CLAUDE.md:27`) | Phase 6.1 van dezelfde skill noemt de docs-only release-commit "the normal case", en de changelog-rij van 2026-11-27 houdt "docs-only release commit at T-75" aan (`.claude/skills/beta-release-2x/SKILL.md:305-314`; `docs/process/directive-changelog.md:32`); `scripts/beta_publish.py` verwacht die commit (`scripts/beta_publish.py:199-206`). De praktijk volgt Phase 6.1: de tags van beta.451, beta.452, beta.496 en beta.503 staan elk op een docs-only release-commit, die van beta.503 (2026-11-28) op commit `7bbce9d8f`, "docs only, no version bump", bovenop de kandidaat `5ec6ca284` (S7.5; commits `2bf4b3ab8`, `42b40d6a5`, `741c073a4`). De skill spreekt nog van slots (`:69-70`, `:86-88`, `:101-102`, `:183`, `:293-295`). Taken noemen een "dev freeze" rond een beta (`task-2945:21`). `scripts/beta_publish.py` noemt zich "one command for Phases 4 to 5", maar de skill beschrijft die fasen nog als losse stappen en noemt het script alleen bij de controle op assetnamen (`scripts/beta_publish.py:2`; `.claude/skills/beta-release-2x/SKILL.md:234-296`, `:249-250`). `update-docs-2x` verbiedt verderop OTGW32 in notes en README (`.claude/skills/update-docs-2x/SKILL.md:148-149`, `:214`, `:220`) | De beta draait op staande toestemming zonder vraag per release, dus de skilltekst is de enige rem. Welke van twee tegenstrijdige zinnen de coördinator volgt, hangt af van welke hij leest. Voor de docs-only-commit is niet eenduidig wat leidend is: voorleggen aan Robert |
| F26 | Middel | **Besluiten en taakstatus lopen achter op de uitvoering** | "Set Done as soon as every AC and DoD item holds with evidence from this session" (`CLAUDE.md:50`). Robert besliste D1-D7 op 2026-11-20 (`docs/plans/2026-11-20-repo-cleanup-plan.md:185`, `:192-193`) | D5 (watermerken untracken) en het skills-deel van D4 zijn niet uitgevoerd: de drie watermerken zijn nog getrackt en `.github/skills/` telt nog 18 mappen (`.gitignore:74-78`; `docs/plans/2026-11-20-repo-cleanup-plan.md:192`). De geplande commits C2, C3, C5 en C8 staan open; TASK-2955 staat op In Progress (`docs/plans/2026-11-20-repo-cleanup-plan.md:88-128`, `:148-152`; `task-2955:4`). De vijf retrotaken TASK-3094 tot en met TASK-3098 staan op To Do, terwijl hun commits geland zijn (`task-3096:6`; `task-3095:6`; commits `f0b073eb0`, `e78ec605c`, `e69d8141d`, `03b4e44d4`, `aaf69458c`). TASK-1984 staat in deze branch op Done, maar noch zijn document noch het taakbestand zelf landde op `dev`: het bestand bestaat alleen op de docs-branch (`task-1984:6`; `task-3170:22`; `git ls-tree 0243dfbfc backlog/` kent geen task-1984). TASK-3042 belooft een mappingbestand `docs/process/task-id-renumbering-2026-11.md` dat niet bestaat (`task-3042:47`) | De backlog is de statusbron voor de auto-advance en voor rapportage; een taak op To Do met geland werk of op Done zonder geland werk maakt beide onbetrouwbaar. Een genomen besluit dat niet is uitgevoerd, wordt door de volgende ronde opnieuw als open gezien |
| F27 | Laag | **Regelwijzigingen ontstaan zonder taak** | "Every change starts from a Backlog.md task" (`CLAUDE.md:20`) | Commit-msg eist een taak alleen bij `src/OTGW-firmware/`, `src/libraries/`, `docs/` en `backlog/`, en staat `[no-task]` toe (`.githooks/commit-msg:41-47`, `:51`). Wijzigingen aan `CLAUDE.md`, `AGENTS.md`, `.github/` en `.claude/` gaan zonder taak door: zes van de negen commits die het AGENT-CORE-blok sinds `e22c59e` wijzigden, noemen geen taak (o.a. commits `834bfd7b8`, `4fd73e2c2`, `0c59f2db0`, `d5f4c5ac0`). Sinds `e22c59e` dragen 322 onderwerpregels `[no-task]` (§12) | De herkomst van een regel is alleen via de commit terug te vinden. Samen met F11 (geen rij in de changelog) heeft een deel van de directives geen taak, geen rij en geen ADR |
| F28 | Middel | **Sessierollen bestaan als naam, niet als definitie** | `CLAUDE.md` noemt Robert, Sergeant D, testers, de coördinator en de bench-tester; alleen de bench-tester flasht en draait bench-tests; een taak wordt opgepakt met `-a @claude` (`CLAUDE.md:18-22`, `:40`) | `.claude/agents/` bevat alleen `otgw-device-verify.md`, dat zich "for the bench-tester agent only" noemt (`.claude/agents/otgw-device-verify.md:3`). Rolnamen als `otgw-dev`, `otgw-poc-dev`, `otgw-architect` en `otgw-docs` staan in 37 taakbestanden als assignee (38 assignee-regels; alle rolnamen samen 43 regels in 41 bestanden, §5.1) en in ADR's als bron van metingen en citaten (`task-3132:8`; `docs/adr/ADR-307-*.md:71`). "BlueFlame" is zowel het botaccount als de comms-sessie (`docs/guides/discord-mcp-server.md:18`; `.claude/skills/beta-release-2x/SKILL.md:360-361`). ADR-266 legt een meting op een bench-unit door `otgw-dev` vast (`docs/adr/ADR-266-*.md:68`) | Model, gereedschap en bevoegdheid van deze rollen zijn niet gevonden in de repo; ze leven in sessies op de werkplek. Een tweede machine of een nieuwe sessie kan ze niet reproduceren, en "wie mag wat" is voor `otgw-dev`, `otgw-poc-dev`, `otgw-architect` en `otgw-docs` niet te toetsen. Verbreedt F9 |

### 13.5 Weging

Hoe zwaar weegt dit? De poorten die echt weigeren (postscript, build-lock, commit-msg, evaluate, lokale tests) werken, en er kwamen er vier bij. Het risico zit in **de volgende agent en de volgende lezer**. De agent leest een skill, command of profiel dat een oudere werkwijze voorschrijft (F10, F13, F21, F25). De lezer van buiten kan de eerste rang van de SAT-grondwaarheid niet zien (F20) en vindt rollen die alleen een naam hebben (F9, F28). F12 en F20 verdienen extra aandacht: daar suggereert een groene run of een regeltekst een automatische controle die er niet is.

De vier oorzaken achter de twintig open bevindingen:

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  R1["Rule changed in the core,<br/>derived texts not updated"]:::gate
  R2["Rule exists,<br/>no automatic gate"]:::gate
  R3["Practice ahead<br/>of the written rules"]:::gate
  R4["Decided or done,<br/>state not updated"]:::gate
  G1["F10 old procedures<br/>F11 directive changelog<br/>F13 rules miss Codex and Copilot<br/>F21 SAT flip not propagated<br/>F23 HTTPS rule versus ADRs<br/>F25 release skills, several generations"]:::store
  G2["F12 binding ADRs without CI gate<br/>F14 hook gaps<br/>F20 private register, tests skip<br/>F24 attributed times versus git<br/>F27 rule changes without a task"]:::stop
  G3["F9 comms session only in skills<br/>F16 backlog command rights<br/>F22 SAT decisions outside the SAT rules<br/>F28 roles without definition"]:::store
  G4["F15 watermarks, D5 not executed<br/>F17 doc drift<br/>F18 four ADR kit versions<br/>F19 ageing memory, graph of July<br/>F26 decisions and task status lag"]:::store
  R1 --> G1
  R2 --> G2
  R3 --> G3
  R4 --> G4
  G1 -.-> N["Next agent follows<br/>an outdated instruction"]:::stop
  G2 -.-> M["Green run or rule text<br/>suggests a check that is absent"]:::stop
  G3 -.-> O["Outside reader cannot<br/>see who decides what"]:::stop
  G4 -.-> Q["Next round reopens<br/>what was already decided"]:::stop
```

Impact tegen moeite. De plaatsing is een inschatting van dit document, geen meting; de ernst komt uit de tabellen hierboven, de moeite uit de omvang van de bestanden die een bevinding raakt.

```mermaid
quadrantChart
  title Open findings on 2026-11-29, impact versus effort, estimate
  x-axis Low effort --> High effort
  y-axis Low impact --> High impact
  quadrant-1 Decide and plan
  quadrant-2 Fix first
  quadrant-3 Batch in a clean-up round
  quadrant-4 Park
  F9: [0.56, 0.86]
  F10: [0.36, 0.93]
  F11: [0.30, 0.56]
  F12: [0.72, 0.95]
  F13: [0.24, 0.64]
  F14: [0.45, 0.68]
  F15: [0.12, 0.42]
  F16: [0.17, 0.52]
  F17: [0.52, 0.20]
  F18: [0.40, 0.34]
  F19: [0.78, 0.38]
  F20: [0.88, 0.82]
  F21: [0.38, 0.74]
  F22: [0.63, 0.60]
  F23: [0.07, 0.76]
  F24: [0.60, 0.46]
  F25: [0.48, 0.80]
  F26: [0.22, 0.40]
  F27: [0.30, 0.24]
  F28: [0.68, 0.70]
```

Leeswijzer bij het kwadrant: linksboven staan de bevindingen die met een tekstwijziging in één of enkele bestanden verdwijnen (F23 is één zin in de kernregel, F13 en F21 zijn verwijzingen bijwerken, F10 is vijf procedures herschrijven). Rechtsboven staan de bevindingen die eerst een besluit van Robert vragen: de comms-rol en de andere rollen (F9, F28), `adr-judge` en tests in CI (F12), en wat een publieke checkout van het register mag zien (F20). De voorstellen staan in hoofdstuk 14.

### 13.6 Spanningen

- **S13.1 Een taak op Done zonder geland werk.** TASK-1984 staat in deze branch op Done (`task-1984:6`), maar het document met F9-F19 is nooit op `dev` geland, en het taakbestand evenmin (het staat alleen op de docs-branch): PR 703 is gesloten (`task-3170:22`). Leidend is de stand op `dev` (commit `0243dfbfc`); TASK-3170 herstelt dit. Zie F26.
- **S13.2 De versie op `dev` zegt niet meer welke stand ze beschrijft.** Ze draagt peildatum 2026-11-04 (`0243dfbfc:docs/process/agentic-setup.md:6`), maar kreeg sinds 2026-11-15 twee puntwijzigingen zonder nieuwe peildatum: het registerpad (commit `0c59f2db0`) en de OTGW32-formulering (commit `428269963`). Leidend is de peildatum van dit document, 2026-11-29.
- **S13.3 Het gereedschap wijzigt de werkboom tijdens alleen-lezenwerk.** OpenWolf herschrijft `.wolf/anatomy.md` na elke toolaanroep, ook bij een schrijfactie buiten de repo (`.wolf/cerebrum.md:152`), terwijl AC 1 van TASK-3170 eist dat de branch-diff geen `.wolf/`-bestand raakt (`task-3170:27`). Leidend is het acceptatiecriterium; de Do-Not-Repeat in `cerebrum.md:152-153` beschrijft de omweg. Zie F19.
- **S13.4 Ernst van F12 tegenover ADR-080.** ADR-080 eist voor elke binding ADR een CI-poort of het etiket guideline-level (`CLAUDE.md:112`); zes van de tien binding ADR's hangen aan een uitgeschakelde `adr-judge` of aan controles die alleen lokaal draaien (`.githooks/pre-commit:67-70`; `.github/workflows/build.yml:73-74`). Leidend is ADR-080; welke kant beweegt (poort erbij of etiket aanpassen), is een besluit voor Robert.

Taakbestanden waarnaar dit hoofdstuk verwijst, met hun volledige pad onder `backlog/tasks/`:

| Kort | Bestand |
|---|---|
| `task-1636` | `task-1636 - Decide-on-scaling-the-build-bench-and-Discord-host.md` |
| `task-1658` | `task-1658 - Verify-TASK-1628-build-stamp-restore-in-a-real-cloud-session.md` |
| `task-1919` | `task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md` |
| `task-1984` | `task-1984 - Docs-architecture-description-of-the-agentic-setup-BlueFlame-Bot-deep-dive-and-an-image-generator-brief.md` |
| `task-2945` | `task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md` |
| `task-2986` | `task-2986 - Move-the-bench-MQTT-broker-and-the-mqtt-job-from-the-laptop-to-the-NAS.md` |
| `task-2955` | `task-2955 - Repo-hygiene-clean-up-the-OTGW-firmware-repository-without-losing-anything.md` |
| `task-2962` | `task-2962 - Retire-the-flash-skill-on-dev-it-runs-python-build.py-and-flash_esp.py.md` |
| `task-3132` | `task-3132 - Remote-telemetry-merge-the-recorder-from-lane-poc-merge-into-dev-normal-build-PSRAM-gate-experimental.md` |
| `task-3042` | `task-3042 - Backlog-hygiene-29-duplicate-task-IDs-block-the-CLI-renumber-the-colliding-side-proposal-waits-for-Robert.md` |
| `task-3095` | `task-3095 - Build-start-head-check-scripts-assert-head.sh-and-a-clearer-commit-msg-rejection-text-retro-proposal-3-parts-b-and-c.md` |
| `task-3096` | `task-3096 - Pre-push-check-block-a-push-that-adds-a-task-id-already-present-in-origin-dev-under-another-title-retro-proposal-4.md` |
| `task-3164` | `task-3164 - ADR-supersession-metadata-gap-ADR-305-replaces-ADR-252-and-ADR-296-in-full-but-the-frontmatter-does-not-say-so.md` |
| `task-3170` | `task-3170 - Docs-refresh-the-agentic-setup-architecture-description-to-the-setup-on-dev-of-2026-11-29-successor-of-TASK-1984-PR-703-closed.md` |

---

## 14. Verbetervoorstellen en scenario's

De voorstellen P1-P10 en de drie vragen van 2026-11-15 hebben `dev` nooit bereikt: de pull request met die versie is op 2026-11-29 gesloten, en op `dev` staat nog de momentopname van 2026-11-04 (`backlog/tasks/task-3170 - Docs-refresh-the-agentic-setup-architecture-description-to-the-setup-on-dev-of-2026-11-29-successor-of-TASK-1984-PR-703-closed.md:22`; commit `0243dfbfc`). Geen van de tien voorstellen is afgerond: P2 is deels gedaan, P1 en P10 zijn deels uitgezet of gepland, P8 is besloten maar niet uitgevoerd, en de andere zes staan open; alleen het `/flash`-deel van P1 heeft een taak. De drie beslissingen staan open. Dit hoofdstuk geeft eerst die stand (§14.1), dan de bijgewerkte lijst van 23 voorstellen (§14.2), drie scenario's met een tijdlijn (§14.3) en zes vragen voor Robert (§14.4).

De nummers F9-F28 verwijzen naar de bevindingen van hoofdstuk 13: F9-F19 van 2026-11-15, F20-F28 nieuw.

### 14.1 Stand van de voorstellen, scenario's en beslissingen van 2026-11-15

| # | Voorstel (2026-11-15) | Status op 2026-11-29 | Bewijs | Bron |
|---|---|---|---|---|
| P1 | Oude procedures herschrijven (`/check_otgw_issues`, `/flash`, vertaalskill, `otgw-device-verify`, Copilot-prompt) | **Deels uitgezet** | Alleen `/flash` heeft een taak: TASK-2962, To Do sinds 2026-11-20. De andere vier bestanden hebben geen taak en geen commit; geen van de vijf is sinds de vorige peildatum gewijzigd | `backlog/tasks/task-2962 - Retire-the-flash-skill-on-dev-it-runs-python-build.py-and-flash_esp.py.md:4`, `:21`; `.claude/commands/check_otgw_issues.md:212-263`; `.claude/skills/flash/SKILL.md:16-20` |
| P2 | Directive-changelog bijwerken | **Deels** | Nieuwe rijen voor SAT-leidend, SAT 5.x, de 2.0.0-poort, Explain the number, het beta-venster, de beta-notes en OTGW32. "Open questions go to Robert interactively" staat nog onder de geldende directives; de DM-route en minstens dertien andere gedateerde directives hebben geen rij | `docs/process/directive-changelog.md:17-18`, `:26`, `:29-34` |
| P3 | ADR-101 en ADR-177 een poort geven; drifttests en `scripts/run_tests.py` in CI | **Open** | De adr-judge-pass staat in pre-commit nog standaard uit; `adr-governance.yml` start alleen op ADR-paden en draait één testbestand; er zijn nu 380 Python-tests (was 274) | `.githooks/pre-commit:67-70`; `.github/workflows/adr-governance.yml:20-33`, `:59-60` |
| P4 | Backlog-guard ook op Bash; melding naar de CLI | **Open** | De guard kijkt alleen naar Edit, Write en MultiEdit en verwijst in zijn melding nog naar de backlog-MCP | `.claude/hooks/backlog-mcp-guard.py:46-58` |
| P5 | Comms-sessie als rol vastleggen; sweep naar `#beta-testing` | **Open, en de rol groeide** | Geen kernregel. Sinds 2026-11-27 is de comms-sessie in beide release-skills ook eigenaar van twee meldstappen | `.claude/skills/beta-release-2x/SKILL.md:360-361`; `.claude/skills/release-2x/SKILL.md:217-218`; `.claude/commands/backlog_discord.md:31` |
| P6 | Delegatie van 2026-11-15 als directive vastleggen | **Open** | Geen rij in de changelog, geen tekst in CLAUDE.md. Op 2026-11-26 kwam de regel "DM default" juist in het AGENT-CORE-blok | `docs/process/directive-changelog.md:10-34`; `CLAUDE.md:19` |
| P7 | Statuswijzigingen via Discord beperken tot de maintainer | **Open** | Intenttabel en commando's ongewijzigd | `.claude/commands/backlog_discord.md:21`, `:44`, `:80-81`, `:100-101` |
| P8 | Watermerken na de triage schrijven; tracken of negeren kiezen | **Deels besloten, niet uitgevoerd** | Robert koos op 2026-11-20 voor untracken (vraag D5 van het opruimplan). De drie bestanden zijn nog getrackt en worden nog vóór de triage geschreven. Correctie: het backlog-watermerk valt bij afwezigheid al terug op een uur geleden, dat onderdeel vervalt | `docs/plans/2026-11-20-repo-cleanup-plan.md:185`, `:193`; `.gitignore:74-78`; `.claude/commands/check_otgw_issues.md:54`; `.claude/commands/backlog_discord.md:40`, `:45` |
| P9 | Regels voor Codex en Copilot (matrix, SAT-verwijzing, buildwrapper) | **Open, en het gat werd groter** | Twee nieuwe regels staan alleen in `.claude/rules/discord.md`: de letterlijke tijden (2026-11-26) en de stille lancering van OTGW32 (2026-11-27) | `.claude/rules/discord.md:5`, `:33-39`; `AGENTS.md:121`, `:205-208`; `.github/copilot-instructions.md:9`, `:553`, `:609` |
| P10 | Opruimronde | **Deels gepland, één onderdeel vervallen** | Het verwijderen van `tools/adr-kit` staat als commit C5 in het opruimplan en is niet uitgevoerd. Het verwijderen van `gpt-5-beast-mode` vervalt: Robert houdt de generieke Copilot-agents (D4). De opruiminventaris houdt de drie release- en machinegidsen; buglog, `anatomy.md` en graphify hebben geen taak | `docs/plans/2026-11-20-repo-cleanup-plan.md:120-128`, `:192`, `:201`; `docs/plans/2026-11-20-repo-cleanup/docs-inventory.md:223`, `:291`, `:301` |

| Scenario of beslissing | Status | Bewijs |
|---|---|---|
| A. Corrigeren (P1, P2, P4, P7, P8, P9; "een dag") | Niet uitgevoerd | Alleen het `/flash`-deel van P1 is als taak uitgezet en P2 is deels gedaan |
| B. Vastleggen (A plus P3, P5, P6) | Niet uitgevoerd | Hing af van de drie beslissingen; die zijn open |
| C. Onderhouden (B plus P10) | Niet als scenario uitgevoerd | Eén P10-onderdeel loopt via TASK-2955 (`backlog/tasks/task-2955 - Repo-hygiene-clean-up-the-OTGW-firmware-repository-without-losing-anything.md:4`, In Progress) |
| B1. Comms-sessie als rol | Open | Geen besluit in de repo gevonden |
| B2. Reikwijdte van de delegaties | Open | Geen besluit gevonden. De delegatie van 2026-11-15 is in zes taken gebruikt; op 2026-11-27 volgde een tweede brede toestemming ("Je hebt mijn toestemming om zaken af te ronden"), waaronder 23 taken in één commit zijn gesloten met veld- en benchcriteria als waiver (`backlog/tasks/task-2986 - Move-the-bench-MQTT-broker-and-the-mqtt-job-from-the-laptop-to-the-NAS.md:40`; commit `fd8655763`; S4.1). Basis voor de zes taken (`backlog/tasks/task-1993 - Build-size-guard-build.py-logs-the-app-image-size-against-the-ota_0-slot-WARN-above-95-FAIL-above-98.md:23`) |
| B3. adr-judge weer aan | Open | Geen besluit gevonden; de pass staat nog uit (`.githooks/pre-commit:67-70`) |

Wat wel besloten is, kwam langs een andere weg. Robert beantwoordde op 2026-11-20 de zeven opruimvragen D1-D7 van TASK-2955 met "A" (`docs/plans/2026-11-20-repo-cleanup-plan.md:185`). Van het uitvoeringsplan zijn de commits C4, C6 en C7 op 2026-11-21 gedaan (`task-2955:40-56`); C2, C3, C5 en C8 niet: hun bestanden, zoals `.codex`, `Makefile`, `otgw_design_package/` en `tools/adr-kit/`, zijn nog getrackt (`docs/plans/2026-11-20-repo-cleanup-plan.md:88-128`, `:148-152`).

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  V["Version of 2026-11-15<br/>P1 to P10, three questions"]:::store
  PR["Pull request closed<br/>2026-11-29"]:::stop
  V --> PR
  PR --> O["Open, no task<br/>P3 P4 P5 P6 P7 P9"]:::stop
  PR --> H["Partly done<br/>P2 changelog rows"]:::gate
  PR --> T["One task filed<br/>P1 flash part, TASK-2962"]:::gate
  PR --> Q["Three questions<br/>never answered"]:::stop
  R["Robert answers D1 to D7<br/>2026-11-20, cleanup plan"]:::human
  R --> D["Decided, not executed<br/>D5 watermarks, C5 adr-kit"]:::gate
  R --> X["Dropped<br/>delete beast-mode profile"]:::store
  D -.-> P8["P8 and P10 partly covered"]:::gate
  O --> N["Refreshed list<br/>P1 to P23, section 14.2"]:::ship
  H --> N
  T --> N
  P8 --> N
  Q --> B["Six questions<br/>section 14.4"]:::human
```

### 14.2 Geactualiseerde voorstellen

De nummers P1-P10 blijven staan, zodat een verwijzing naar de vorige versie blijft kloppen; waar nodig zijn ze herschreven. P11-P23 zijn nieuw en horen bij de bevindingen F20-F28 en bij wat sinds 2026-11-15 aan F9-F19 is toegevoegd. Moeite en risico zijn schattingen van dit document, niet van Robert.

**Bestaande voorstellen, herschreven**

| # | Wat | Waarom | Moeite | Risico | Wie beslist |
|---|---|---|---|---|---|
| P1 | Voer TASK-2962 uit (`/flash` wordt een verwijzing naar de bench-tester). Herschrijf `/check_otgw_issues` fase 4-6 tot een overdracht aan `/implement-next-task`. Laat de vertaalskill een bench-run aanvragen. Laat `otgw-device-verify` OTA eerst gebruiken. Trek de Copilot-Discord-prompt gelijk | F10: wie de tekst letterlijk volgt, bouwt met `python build.py`, flasht zelf en vraagt interactief, tegen `CLAUDE.md:18`, `:22` en `:26` in | Klein, vijf bestanden, alleen tekst | Laag. Wie `/flash` typt krijgt een verwijzing in plaats van een flash; dat is de bedoeling (`docs/plans/2026-11-20-repo-cleanup-plan.md:103`, `:110`) | Geen besluit nodig: de regels bestaan. Uitvoering via een taak |
| P2 | Zet de rij "Open questions go to Robert interactively" (regel 26 van het bestand; "rij N" in dit hoofdstuk is steeds het regelnummer in `docs/process/directive-changelog.md`) onder Replaced. Voeg rijen toe voor de DM-route (2026-11-12), de DM-default (2026-11-26), de equipment matrix en Finish a lane (2026-11-11), CI op push, de GitHub-sweep, de letterlijke tijden, de statusrapporten, Nederlands in `#nederlandse-ondersteuning`, het privé-register, de soakniveaus, "kort van tevoren samenstellen" (2026-11-15) en de staande opdrachten van 2026-11-27. Geef de 08:00/20:00-regel, de vier-slotsregel en het oude OTGW32-verbod een rij onder Replaced; de uurslots hebben er al een (`docs/process/directive-changelog.md:40`). De rij voor de release-docs in de kandidaatcommit en rij 32 volgen het antwoord op vraag 6 | F11: een agent die de changelog als overzicht leest, vindt een vervangen regel als geldend. Rij 29 is ter plekke herschreven, tegen "How to add an entry" in (`docs/process/directive-changelog.md:29`, `:54-56`) | Klein, één bestand | Laag. Elke rij vraagt een datum en een vindplaats; de letterlijke-tijdenregel verbiedt een datum uit het geheugen (`.claude/rules/discord.md:35-37`) | Geen besluit nodig, behalve rij 32 |
| P3 | Zet de declaratieve adr-judge-pass weer aan, in pre-commit en in CI. Laat `adr-governance.yml` ook starten op CLAUDE.md, AGENTS.md en de Copilot-instructies en laat het de drifttests draaien. Draai in CI minstens de host-tests van ADR-201, 217 en 242 en de RTC-layoutcheck van ADR-239 | F12: CLAUDE.md noemt ADR-101 en ADR-177 "gated by" een pass die uit staat (`CLAUDE.md:84`, `:86`); van de 380 Python-tests draait er één bestand in CI | Klein tot middel | Middel. De eerste run kan oude overtredingen tonen, en een rode poort op `dev` houdt pushes op | Robert: vraag 3 |
| P4 | Laat de backlog-guard ook Bash-commando's op `backlog/tasks/` weigeren en laat de melding naar de `backlog` CLI verwijzen. Beschrijf de uitzondering van TASK-3042 als procedure: een script op taakbestanden alleen met Roberts toestemming voor die ene actie | F14: de guard dekt één van de twee routes, en zijn melding stuurt naar een server die de agents niet mogen gebruiken. Voor TASK-3042 zijn op 2026-11-25 met eenmalige toestemming 35 gearchiveerde taakbestanden langs die tweede route hernoemd (commit `78571bc20`), daarna van een nieuwe id-regel en notitie voorzien (commit `49e37bcdd`), en is er één verwijderd (`backlog/tasks/task-3042 - Backlog-hygiene-29-duplicate-task-IDs-block-the-CLI-renumber-the-colliding-side-proposal-waits-for-Robert.md:43`, `:57`) | Klein, één script | Middel. Een te brede Bash-match blokkeert ook lezen (`cat`, `grep`) of de `backlog` CLI zelf; test het patroon tegen beide | Geen besluit nodig voor de guard; de uitzonderingsprocedure legt Robert vast |
| P5 | Leg de comms-sessie als rol vast in het AGENT-CORE-blok: wat zij bezit (postconcepten, release notes, de twee meldstappen van 2026-11-27 en, in de praktijk, de SAT-vragen aan Sergeant D en het vastleggen van registerentries; S6.1) en welke regels gelden voor antwoorden in de supportkanalen en `#beta-testing`. Laat Phase 0 van `/backlog_discord` ook `#beta-testing` lezen | F9: de rol staat in drie skills en in geen kernregel; twee staande opdrachten van Robert hangen eraan | Middel: het blok in drie bestanden tegelijk, plus de drifttest | Laag tot middel. CLAUDE.md telt 193 regels bij een limiet van 230 (`tests/test_claude_md_core.py:15`); de rol moet in één alinea passen | Robert: vraag 1 |
| P6 | Leg vast wat de delegaties van 2026-11-15 en 2026-11-27 nu zijn: een geldende regel met een afgebakende reikwijdte, of een verlopen eenmalige ruimte | F9 en F11: zes taaknotities beroepen zich op de eerste, 23 in één commit gesloten taken op de tweede (`task-2986:40`; commit `fd8655763`); geen instructiebestand noemt ze | Klein | Laag | Robert: vraag 2 |
| P7 | Beperk "move", "mark done" en "assign" via Discord tot de maintainer, of maak er een taak met `needs-maintainer-ok` van | F16: de command geeft iedereen in `#dev-sat-mqtt` statusmutaties, terwijl testers niets mogen sluiten of herprioriteren (`.claude/commands/backlog_discord.md:21`) | Klein, één command | Laag. De maintainer wordt nu voor backlog-commando's genegeerd (`:44`); die regel moet dan mee omdraaien | Robert, omdat het zeggenschap raakt; hoort bij vraag 1 |
| P8 | Voer D5 uit (`git rm --cached` op de drie watermerken). Schrijf het watermerk pas na de triage | F15: een afgebroken run markeert berichten als gezien; de bestanden zijn tegelijk genegeerd en getrackt | Klein | Laag. Elke werkboom houdt daarna zijn eigen stand; twee sessies die dezelfde sweep draaien, zien dezelfde berichten twee keer | D5 is besloten (2026-11-20). Het schrijfmoment vraagt geen besluit |
| P9 | Zet de stille lancering van OTGW32 in de Discord-regel van het AGENT-CORE-blok, waar de changelog zegt dat ze staat. Breng de equipment matrix, de letterlijke tijden en de buildwrapper naar AGENTS.md en de Copilot-instructies, of laat die bestanden naar `.claude/rules/` verwijzen. Geef Copilot het SAT-blok waar het gedeelde blok naar verwijst | F13: Codex en Copilot laden `.claude/rules/` niet. `CLAUDE.md:27` zegt dat OTGW32 genoemd mag worden en zwijgt over "geen aankondiging op Discord" (`docs/process/directive-changelog.md:34`; `.claude/rules/discord.md:5`) | Klein tot middel | Laag. Het blok wijzigt in drie bestanden tegelijk | Geen besluit nodig; de regels bestaan |
| P10 | Opruimen wat geen taak heeft: het buglog-formaat en de dubbele id's, de secties buiten de repo in `anatomy.md`, een verse graphify-run, de niet-bestaande `release.yml` in `release-workflow.md`, de supervisor en de flash-stap in `second-machine-setup.md`, "zes" tegen zeven ADR-reviewchecks, `python build.py` als pushvoorwaarde in `CLAUDE.md:148`, de ADR-index (vier afwijkingen van de frontmatter, generator niet in `bin/`). Vervallen: het profiel `gpt-5-beast-mode` verwijderen (zie P15) | F17, F18, F19 | Middel, veel kleine stappen | Laag. De gidsen blijven bestaan (inventaris: keep); het gaat om de inhoud | Geen besluit nodig, behalve graphify: het opruimplan zet dat buiten scope "if wanted" (`docs/plans/2026-11-20-repo-cleanup-plan.md:201`) |

**Nieuwe voorstellen**

| # | Wat | Waarom | Moeite | Risico | Wie beslist |
|---|---|---|---|---|---|
| P11 | Land deze versie als een smalle wijziging op een verse basis: alleen het document, de HTML, de beeldbrief en de platen, zonder `.wolf/` in de diff. Zet de peildatum in de kop bij elke inhoudelijke wijziging | F26: TASK-1984 staat in de branch van PR 703 op Done, terwijl noch zijn document noch het taakbestand `dev` bereikte; de versie op `dev` draagt peildatum 2026-11-04 en kreeg twee puntwijzigingen zonder nieuwe peildatum (`backlog/tasks/task-1984 - Docs-architecture-description-of-the-agentic-setup-BlueFlame-Bot-deep-dive-and-an-image-generator-brief.md:6`; commits `0c59f2db0`, `428269963`) | Klein, na de inhoudelijke ronde | Middel. `dev` kreeg 1.351 commits in twee weken; een brede of oude branch veroudert opnieuw. OpenWolf herschrijft `.wolf/anatomy.md` na elke toolaanroep, dus ook tijdens leeswerk, terwijl de diff geen `.wolf/`-bestand mag raken (`.wolf/cerebrum.md:152`; `task-3170:22`, `:27`) | Robert: hij sloot de vorige pull request en beslist over deze |
| P12 | Maak fase 2 van TASK-2955 af: C2 met D5, C3, C5 (`tools/adr-kit` en `otgw_design_package/` weg), het skills-deel van D4 en C8 | F26 en F18: de besluiten zijn er, de bestanden ook nog; TASK-2955 is sinds 2026-11-21 niet bijgewerkt (`task-2955:4-8`) | Middel: vier commits, eigenaar otgw-dev | Laag: het plan noemt de verwijderingen laag risico en een archieftag bewaart alles (`docs/plans/2026-11-20-repo-cleanup-plan.md:88-90`, `:103`, `:120`) | Besloten op 2026-11-20; alleen inplannen |
| P13 | Sluit TASK-3094 tot en met TASK-3098 af met bewijs per AC, of noem per taak de AC die nog niet te bewijzen is. Lever bij TASK-3042 het beloofde mappingbestand of schrap de belofte | F26: de vijf retrotaken staan op To Do, terwijl hun commits op `dev` staan; bij TASK-3095, 3096 en 3098 zijn alle AC's al afgevinkt (`backlog/tasks/task-3096 - Pre-push-check-block-a-push-that-adds-a-task-id-already-present-in-origin-dev-under-another-title-retro-proposal-4.md:6`; commits `f0b073eb0`, `e78ec605c`, `e69d8141d`, `03b4e44d4`, `aaf69458c`). TASK-3042 staat op Done en verwijst naar `docs/process/task-id-renumbering-2026-11.md`, dat niet bestaat (`task-3042:47`) | Klein | Laag. Bewijs moet uit de sessie komen die het produceerde (`CLAUDE.md:21`); een afsluitende sessie draait de controles dus opnieuw | Geen besluit nodig |
| P14 | Laat de bestaande pre-push-hook een push naar `main` en een force-push weigeren, tenzij het releaseproces een uitschakelvariabele zet | F14: geen hook bewaakt de twee harde stops; de nieuwe pre-push controleert alleen task-id's (`.githooks/pre-push:1-6`) en de sessies draaien met `bypassPermissions` (`.claude/settings.json:8`) | Klein | Middel. De hook is lokaal en te omzeilen; hij vangt een vergissing, geen opzet. `/release` moet de variabele kennen | Robert: het raakt de harde stops; hoort bij vraag 3 |
| P15 | Zet in het profiel `gpt-5-beast-mode` één regel dat de projectinstructies winnen van de conflictregel van het profiel | F17: het profiel stelt "ambitious persistence > safety > correctness > speed" en laat aannames invullen (`.github/agents/gpt-5-beast-mode.agent.md:9-12`); D4 houdt het bestand en weegt dat gedrag niet | Klein, één regel | Laag | Robert: vraag 4 |
| P16 | Maak van "No HTTPS or WSS" in het AGENT-CORE-blok en de firmwareregels een regel met de grens erbij: inkomend geen TLS; uitgaand alleen een TLS-client volgens ADR-218 | F23: de kernregel staat ongenuanceerd naast ADR-218 (Accepted 2026-11-26, "inbound stays plain HTTP") en ADR-302 (Accepted, telemetrie-upload over TLS) (`CLAUDE.md:23`; `docs/adr/ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md:30-34`; `docs/adr/ADR-302-*.md:4`, `:131`) | Klein: één zin in drie bestanden plus de firmwareregels | Laag. De zin moet het aantal regels in CLAUDE.md niet laten groeien | Geen besluit nodig: het ADR is aanvaard, dit is de tekst gelijktrekken |
| P17 | Voer de omkering van de SAT-grondwaarheid door in de afgeleide teksten: `analyze-capture` ("the firmware is never the source of truth", "a thermo-nova citation"), `/backlog_discord` (vergelijking met thermo-nova), de kop van `firmware-sat-spec.md` en de titels van `sat-comparison.md` en `thermo-nova-spec.md` | F21: een agent die de capture-skill letterlijk volgt, toetst SAT-gedrag aan de oude referentie (`.claude/skills/analyze-capture/SKILL.md:59-60`; `.claude/commands/backlog_discord.md:20`; `docs/sat/firmware-sat-spec.md:8`; `.claude/rules/sat-ground-truth.md:13-15`) | Klein tot middel, vijf bestanden | Middel. Elke uitspraak over SAT-gedrag vraagt een citaat en een toets aan het register (`.claude/rules/sat-ground-truth.md:18`, `:24`); houd de wijziging bij de rangorde en raak geen gedragsbeschrijving aan | Geen besluit nodig: ADR-292 is aanvaard. De pintest hoort bij vraag 5 |
| P18 | Maak zichtbaar wat een publieke checkout niet toetst: laat `scripts/run_tests.py` overgeslagen register- en pariteitstests apart melden in plaats van als groen, en besluit wat de pariteitstests voortaan lezen | F20: de registertests slaan zichzelf over zonder de submodule (`tests/test_sat_corrections_index.py:26-27`); de pariteitstests lezen een verwijderde map, en ADR-292 noemt dat "Parity tests check nothing now" met de keuze bij Robert (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:293-300`, `:310-311`; `tests/test_thermo_nova_pin.py:23`) | Klein voor de melding; middel tot groot voor de pariteitstests | Middel. Een run die door een overgeslagen test rood wordt, blokkeert elke checkout zonder de privé-submodule; meld het daarom apart en laat het de poort niet breken | Robert: vraag 5 (staat al als open vraag in ADR-292) |
| P19 | Geef de SAT-directive van 2026-11-21 en Roberts akkoord op de afwijkingslijst van 2026-11-28 een genummerde registerentry. Geef de werkwijze "Sergeant D is informed afterwards, not asked" een rij in de changelog, of leg haar aan Robert en Sergeant D voor | F22: ADR-307 meldt bij Roberts akkoord "Register entry: not yet assigned" (de vier orders ervoor hebben wel een entry), en ADR-292 vraagt zelf om een entry voor de directive van 2026-11-21; de directive van 2026-11-21 heeft een changelogrij (`:17`); het akkoord op de afwijkingslijst van 2026-11-28 niet, want rij 18 gaat over de 5.x-referentie van die dag (entries 536 en 537) (`docs/adr/ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md:55`, `:60-65`, `:69`; `ADR-292:305-309`; `docs/process/directive-changelog.md:17-18`) | Klein | Laag. Het register is privé en hier niet uitgecheckt: of de entries inmiddels bestaan, is in deze checkout niet vast te stellen | Robert: open vraag in ADR-292. Sergeant D wordt over SAT-besluiten ingelicht |
| P20 | Pas de letterlijke-tijdenregel toe op oudere skilltekst: vervang elke aan Robert toegeschreven tijd door de teruggelezen tijd, of label haar `estimate, <who>` | F24: de beta-skill noemt voor 2026-11-25 tijden die later liggen dan de commits die de tekst schreven; de hook controleert alleen het commit-onderwerp (`.claude/skills/beta-release-2x/SKILL.md:76`; `.githooks/commit-msg:85-101`; `.claude/rules/discord.md:35-39`) | Klein voor de skills. Aanvaarde ADR's zijn onveranderlijk (`CLAUDE.md:105`) en vallen erbuiten | Laag. De werkelijke tijden zijn niet gevonden in de repo; zonder read-back blijft alleen het label over | Geen besluit nodig: de regel van 2026-11-26 bestaat |
| P21 | Breng de release-skills terug tot één generatie regels: het venster in plaats van slots, één beschrijving van waar de release-docs komen, `scripts/beta_publish.py` als de stap voor Phase 4-5, en in `update-docs-2x` één regel over OTGW32 | F25: Phase 0 zegt "no docs-only release commit on top of the candidate", Phase 6.1 noemt die commit "the normal case"; `update-docs-2x` staat OTGW32 toe en verbiedt het verderop; `scripts/beta_publish.py` noemt zich "one command for Phases 4 to 5", de skill beschrijft die fasen als losse stappen (`.claude/skills/beta-release-2x/SKILL.md:75-77`, `:305-306`, `:69-70`, `:249`; `.claude/skills/update-docs-2x/SKILL.md:41-44`, `:148`; `scripts/beta_publish.py:2`) | Middel, twee skills | Middel tot hoog. De beta draait op staande toestemming zonder vraag per release (`CLAUDE.md:18`), dus de skilltekst is de enige rem: een fout in de herschrijving komt in een publieke release terecht. Laat een tweede lezer de diff tegen de directives leggen | Robert voor de docs-only-commit: vraag 6. De rest volgt uit bestaande directives |
| P22 | Laat een wijziging van een regelbestand (CLAUDE.md, AGENTS.md, de Copilot-instructies, `.claude/rules/`) een taak of een changelog-rij meenemen, afgedwongen in commit-msg | F27: commit-msg eist een taak alleen bij `src/`, `docs/` en `backlog/` en staat `[no-task]` toe (`.githooks/commit-msg:41-47`, `:51`); een deel van de directives heeft daardoor geen taak, geen rij en geen ADR | Klein, één hook | Middel. Meer wrijving bij kleine tekstcorrecties; een uitzondering voor spelfouten maakt de regel weer zacht | Robert: het is een procesregel; hoort bij vraag 3 |
| P23 | Leg de sessierollen vast die nu alleen een naam zijn (`otgw-dev`, `otgw-poc-dev`, `otgw-architect`, `otgw-docs`, `otgw-ux-designer`, `otgw-webui`, de bench-tester): per rol het doel, het gereedschap en wat zij wel en niet mag, in `.claude/agents/` of in één gids | F28: `.claude/agents/` bevat alleen `otgw-device-verify.md`, dat zich "for the bench-tester agent only" noemt (`.claude/agents/otgw-device-verify.md:3`; `CLAUDE.md:22`); de rolnamen staan in taken als assignee en in ADR's als bron | Middel | Laag tot middel. Een definitie in de repo die afwijkt van de sessies op de werkplek is slechter dan geen definitie; begin met een beschrijving van wat er draait | Robert: vraag 1 |

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef stop fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  subgraph FA["Open findings"]
    R1["Derived texts not updated<br/>F10 F11 F13 F21 F23 F25"]:::gate
    R2["Rule without a gate<br/>F12 F14 F20 F24 F27"]:::stop
    R3["Practice ahead of rules<br/>F9 F16 F22 F28"]:::gate
    R4["State not updated<br/>F15 F17 F18 F19 F26"]:::gate
  end
  subgraph SA["Scenario A Correct, no decision needed"]
    PA["P1 P2 P4 P8 P9<br/>P13 P16 P17 P20"]:::ship
  end
  subgraph SB["Scenario B Record, after Robert answers"]
    Q["Six questions"]:::human
    PB["P3 P5 P6 P7 P14 P15<br/>P18 P19 P21 P22 P23"]:::ship
  end
  subgraph SC["Scenario C Maintain"]
    PC["P10 P11 P12"]:::ship
  end
  R1 --> PA
  R2 --> PA
  R4 --> PA
  R1 --> PB
  R2 --> PB
  R3 --> PB
  Q --> PB
  R4 --> PC
  PA --> E1["No instruction left that<br/>leads an agent into a breach"]:::store
  PB --> E2["Rules match practice,<br/>gates match claims"]:::store
  PC --> E3["Decided clean-up executed,<br/>document on dev"]:::store
```

### 14.3 Scenario's

De drie scenario's van 2026-11-15 blijven; de inhoud is aangevuld. Doorlooptijden zijn schattingen van dit document. De schatting "een dag" voor scenario A uit de vorige versie is in twee weken niet waargemaakt: de voorstellen stonden alleen in de versie die `dev` niet bereikte, en alleen het `/flash`-deel kreeg een taak (TASK-2962). De nieuwe schatting is groter omdat scenario A nu negen voorstellen telt in plaats van zes.

| Scenario | Inhoud | Wacht op | Doorlooptijd (schatting) | Advies |
|---|---|---|---|---|
| **A. Corrigeren** | P1, P2, P4 (de guard), P8, P9, P13, P16, P17, P20 | Niets: de regels, ADR's en besluiten bestaan al | Drie werkdagen; alleen tekst, hooks en taakstatus, geen firmwarebuild | Nu, als gewone backlogtaken. Elk voorstel haalt een instructie weg die een agent tot een overtreding kan brengen, of maakt een bestaand besluit waar |
| **B. Vastleggen** | P3, P5, P6, P7, P14, P15, P18, P19, P21, P22, P23, en de uitzonderingsprocedure van P4 | De zes antwoorden van §14.4 | Ongeveer zes werkdagen na de antwoorden | Na A. Hiermee lopen de regels weer gelijk met de praktijk, en de poorten met wat CLAUDE.md belooft. P21 buiten een beta-venster |
| **C. Onderhouden** | P10, P11, P12 | P11: Roberts oordeel over de pull request. P12: inplannen bij de eigenaar die het plan noemt | P11 direct na deze ronde; de rest doorlopend | P11 eerst, zodat de bevindingen op `dev` staan. P12 en P10 in een rustig venster tussen twee publieke beta's |

De volgorde volgt het principe "Sequence verifiable units" (`CLAUDE.md:66`): elke eenheid eindigt in een controleerbare toestand. Voor scenario A is dat per voorstel een zoekopdracht die niets meer vindt (bijvoorbeeld `python build.py` in de vijf bestanden van P1, of "thermo-nova citation" in de capture-skill) of een taak op Done met bewijs.

```mermaid
gantt
  title Scenarios A, B and C, estimate from 2026-11-30
  dateFormat YYYY-MM-DD
  axisFormat %d %b
  excludes weekends
  section Decide
  Six questions to Robert, one DM each      :crit, q1, 2026-11-30, 4d
  section A Correct
  P1 old procedures, TASK-2962 first        :a1, 2026-11-30, 2d
  P2 directive changelog                    :a2, 2026-11-30, 1d
  P9 and P16 core block for all agents      :a3, after a2, 1d
  P17 SAT flip in derived texts             :a4, after a3, 1d
  P4 guard on Bash and P8 watermarks        :a5, 2026-11-30, 1d
  P13 retro tasks and P20 attributed times  :a6, after a5, 1d
  section B Record
  P3 P14 P22 gates in hooks and CI          :b1, after q1, 3d
  P5 P7 P23 roles and command rights        :b2, after q1, 3d
  P6 delegation and P15 profile line        :b3, after b2, 1d
  P18 P19 register and parity tests         :b4, after b1, 2d
  P21 release skills, one generation        :b5, after b3, 2d
  section C Maintain
  P11 land this document                    :c1, 2026-11-30, 2d
  P12 finish clean-up phase 2               :c2, after c1, 3d
  P10 small clean-ups, ongoing              :c3, after c2, 5d
```

De balk "Six questions" is een aanname: één vraag per bericht en een antwoord binnen vier werkdagen. Scenario B schuift met de antwoorden mee; scenario A en P11 hangen er niet van af.

### 14.4 Open beslissingen voor Robert

CLAUDE.md schrijft voor dat een open beslissing per Discord-DM naar Robert gaat, één vraag per bericht, met de opties, hun gevolgen en een gewogen advies; zonder DM-kanaal staat de vraag asynchroon in de sessie en loopt het werk door (`CLAUDE.md:18`, `:62`). Dit document heeft geen DM-kanaal en stelt de vragen daarom hier; de coördinator kan ze één voor één doorzetten. Vraag 1, 2 en 3 stonden ook in de versie van 2026-11-15 en zijn niet beantwoord. Vraag 4, 5 en 6 zijn nieuw.

**Vraag 1. Worden de comms-sessie en de andere sessierollen vastgelegd? (P5, P7, P23)**

| Optie | Gevolg |
|---|---|
| A. De comms-sessie in het AGENT-CORE-blok (wat zij bezit, welke regels in de supportkanalen gelden); de andere rollen in één gids of in `.claude/agents/` | Elke agent, ook Codex en Copilot, kent de comms-rol. Eén alinea extra in drie bestanden, bewaakt door de drifttest; de roldefinities zijn reproduceerbaar op een tweede machine |
| B. Laten zoals het is: de rollen bestaan in skills, taken en sessies | Geen werk. Een nieuwe sessie leest in CLAUDE.md niet wie de meldstappen van 2026-11-27 bezit, en "wie mag wat" is voor vier rolnamen niet te toetsen |
| C. De comms-taken terug naar de coördinator | Eén rol minder. De release-skills en de vertaalskill moeten worden herschreven, en de coördinator krijgt het publieke schrijfwerk erbij |

Advies: **A**. Overwogen: de comms-rol is sinds de vorige ronde gegroeid in plaats van verdwenen. Roberts staande opdrachten van 2026-11-27 wijzen haar in beide release-skills twee stappen toe (`.claude/skills/beta-release-2x/SKILL.md:360-361`; `.claude/skills/release-2x/SKILL.md:217-218`). B laat dus een rol met opdrachten van de maintainer buiten de kernregels, en C draait terug wat net is uitgebreid. De afweging is ruimte in CLAUDE.md tegen vindbaarheid; met 193 van 230 regels is die ruimte er voor één alinea, niet voor vijf roldefinities, vandaar de gids. Grootste risico: een definitie in de repo die afwijkt van de sessies op de werkplek. Begin daarom met beschrijven wat er draait.

**Vraag 2. Wat zijn de delegaties van 2026-11-15 en 2026-11-27 nu? (P6)**

| Optie | Gevolg |
|---|---|
| A. Een geldende regel: binnen een taak maakt de coördinator technische keuzes, met een DM achteraf; scope, prioriteit en harde stops blijven vooraf per DM | Minder DM's aan Robert. Een nieuwe uitzondering naast "DM default" van 2026-11-26, die moet worden afgebakend |
| B. Een verlopen, eenmalige ruimte: zij gold voor het werk van 2026-11-15; nu geldt "DM default" | Eén rij in de changelog onder Replaced. De zes taaknotities blijven kloppen als geschiedenis. Meer DM's bij technische keuzes |
| C. Breder dan A | De minste DM's; de grens met scope en waivers wordt moeilijk te trekken |

Advies: **A**, met de afrondwaiver van 2026-11-27 als aparte, eenmalige toestemming. Overwogen: de praktijk liep na 2026-11-15 door. De delegatie van 2026-11-15 is in zes taken gebruikt (`task-1993:23`). Op 2026-11-27 sloot de coördinator onder een tweede brede toestemming van Robert 23 taken in één commit, met veld- en benchcriteria als waiver (`task-2986:40`; commit `fd8655763`), en "coordinator decision" is in taaknotities een gangbaar label, ook voor prioriteit (S4.1). Op 2026-11-26 kwam "DM default" als kernregel, met als enige uitzondering een interactieve batch (`CLAUDE.md:19`); de delegaties staan daar niet in. B zou een praktijk die nog loopt achteraf buiten de regels plaatsen. A legt vast wat al gebeurt en trekt de grens. Grootste risico van A: een tweede uitzondering naast "DM default" die ruimer wordt gelezen dan bedoeld; schrijf de reikwijdte daarom per soort besluit uit.

**Vraag 3. Krijgen de regels die CLAUDE.md "gated" noemt weer een werkende poort? (P3, P14, P22)**

| Optie | Gevolg |
|---|---|
| A. De declaratieve adr-judge-pass aan in pre-commit en CI; de drifttests en de host-tests van de binding ADR's in CI; `main` en force-push in de pre-push-hook; een taak of changelog-rij bij een wijziging van een regelbestand | ADR-080 klopt weer voor ADR-101, 177, 201, 217, 239 en 242, zonder LLM-kosten, mits de hook dan zonder `--llm` draait of `ADR_KIT_NO_LLM=1` zet (`.githooks/pre-commit:10`, `:105`). De eerste run kan oude overtredingen tonen |
| B. Als A, plus de LLM-pass van adr-judge | Vangt ook overtredingen zonder patroon. Niet deterministisch. Op 2026-05-31 is de hele adr-judge-stap op verzoek uitgezet, de declaratieve pass inbegrepen (`.githooks/pre-commit:67-70`); staat de stap aan, dan geeft de hook altijd `--llm` mee (`.githooks/pre-commit:105`; S10.2) |
| C. De claim aanpassen: ADR-101 en ADR-177 als guideline-level markeren | Geen nieuwe poort, geen rode builds. Twee binding ADR's verliezen hun status; een aanvaarde ADR is onveranderlijk, dus dat vraagt een vervangende ADR (`CLAUDE.md:105`, `:112`) |

Advies: **A**. Overwogen: het gat zit niet in de regels maar in de uitvoering. De tests en de judge bestaan; ze draaien alleen niet waar CLAUDE.md zegt dat ze draaien (`CLAUDE.md:84`, `:86`; `.github/workflows/adr-governance.yml:59-60`). A is deterministisch; B haalt terug wat bewust is uitgezet; C is eerlijk maar verzwakt twee regels over MQTT-topics en de PIC-bytestroom. Grootste risico van A: een rode poort op `dev` terwijl een publieke beta klaarstaat. Zet de pass daarom eerst als waarschuwing aan en maak hem daarna blokkerend, buiten een beta-venster. De drie onderdelen zijn los te beantwoorden: de hook op `main` en de taakplicht voor regelbestanden kunnen wachten als de ADR-poorten voorgaan.

**Vraag 4. Wat gebeurt er met de conflictregel in het Copilot-profiel `gpt-5-beast-mode`? (P15)**

| Optie | Gevolg |
|---|---|
| A. Het bestand houden, zoals D4 besloot, en één regel toevoegen dat de projectinstructies winnen | D4 blijft staan. Wie het profiel kiest, leest dat aannames invullen hier niet mag |
| B. Het profiel alsnog verwijderen | Het gedragsbezwaar is weg. Wijkt af van D4, dat de generieke agents houdt |
| C. Niets doen | Het profiel blijft "ambitious persistence > safety > correctness" stellen naast een projectregel die het omgekeerde vraagt |

Advies: **A**. Overwogen: D4 was een opruimbesluit over welke bestanden op `dev` blijven; het gedrag van dit ene profiel komt er niet in ter sprake (`docs/plans/2026-11-20-repo-cleanup-plan.md:192`; dat is een lezing van dit document, geen uitspraak van Robert). A respecteert het besluit en neemt de tegenspraak met "Surface assumptions" en de SAT-regel "never fill a gap" weg (`CLAUDE.md:61`; `.claude/rules/sat-ground-truth.md:19`). CLAUDE.md wint al van andere instructiebestanden (`CLAUDE.md:15`; `.github/copilot-instructions.md:6`), maar het profiel noemt de projectinstructies niet en zet zijn eigen conflictregel erboven (`.github/agents/gpt-5-beast-mode.agent.md:12`). Grootste risico: een overgenomen bestand met een lokale regel wijkt af van zijn bron en raakt die regel bij een verversing kwijt.

**Vraag 5. Wat lezen de SAT-pariteitstests voortaan? (P18)**

Deze vraag staat al als open vraag in ADR-292 (`ADR-292:310-311`); zij is hier opgenomen omdat een antwoord niet in de repo is gevonden.

| Optie | Gevolg |
|---|---|
| A. De lokale kopie `other-projects/SAT-develop/` (release 5.1.0) | De tests vergelijken met de referentie die sinds 2026-11-28 geldt. Het manifest van de pintest en de verwachte uitkomsten moeten opnieuw worden opgebouwd, met de bewuste afwijkingen van ADR-307 als verwachte verschillen |
| B. Een checkout van commit `7beaaf5` | De tests draaien weer zoals ze geschreven zijn. Ze vergelijken met een stand die geen referentie meer is |
| C. De tests intrekken | Geen onderhoud. De vergelijking met Alex Wijns SAT gebeurt dan alleen nog met de hand |

Advies: **A**, met de aparte melding van overgeslagen tests als eerste stap, die geen besluit vraagt. Overwogen: de regel zegt dat vergelijkingen met Alex Wijns code de laatste 5.x-release gebruiken en dat velddata door beide implementaties wordt afgespeeld (`.claude/rules/sat-ground-truth.md:15`, `:22`); B toetst tegen een vervallen pin en C laat die vergelijking zonder geautomatiseerde steun. Afweging: A kost het meeste werk, en hoeveel is hier niet gemeten; de tests zelf zijn voor dit document niet gelezen. Grootste risico: tests die groen worden doordat elk verschil als "bewust" is aangemerkt. Laat elk verwacht verschil daarom naar een registerentry of een ADR verwijzen.

**Vraag 6. Waar komen de release-docs van een publieke beta? (P21, rij 32 van P2)**

| Optie | Gevolg |
|---|---|
| A. In de kandidaatcommit, vóór de build; geen docs-only-commit erbovenop | Het gesoakte binaire bestand is het gepubliceerde. Phase 6.1 van de beta-skill, rij 32 van de changelog en `scripts/beta_publish.py`, dat een docs-only release-commit verwacht (`scripts/beta_publish.py:29-31`, `:199-206`), worden aangepast |
| B. In een docs-only release-commit bovenop de kandidaat | De release-docs kunnen na de soak nog wijzigen zonder nieuwe soak. De release-build van die commit is een tweede build en verschilt in de githash van het gesoakte bestand (`.claude/skills/beta-release-2x/SKILL.md:305-314`). Phase 0 van de skill wordt aangepast |

Advies: **A**. Overwogen: Phase 0 van de skill draagt een gedateerd besluit van Robert met de reden erbij (`.claude/skills/beta-release-2x/SKILL.md:75-77`), terwijl Phase 6.1 en rij 32 de oudere werkwijze als bijzin herhalen (`:305-306`; `docs/process/directive-changelog.md:32`). Rij 32 citeert Roberts woorden alleen over het venster. A is dus waarschijnlijk wat al besloten is; de vraag is een bevestiging, zodat P21 niet op een lezing rust. Grootste risico: dat de praktijk het antwoord voor is. De tags van beta.451, beta.452, beta.496 en beta.503 staan elk op een docs-only release-commit, die van beta.503 (2026-11-28) op commit `7bbce9d8f` bovenop de kandidaat `5ec6ca284` (S7.5; commits `2bf4b3ab8`, `42b40d6a5`, `741c073a4`); zonder antwoord gaat de volgende beta zo verder.

### 14.5 Spanningen

- **S14.1 Voorstel tegenover besluit.** P10 van 2026-11-15 wilde `gpt-5-beast-mode` verwijderen; D4 houdt de generieke Copilot-agents (`docs/plans/2026-11-20-repo-cleanup-plan.md:192`). Leidend is Roberts besluit van 2026-11-20 voor het bestaan van het bestand, en CLAUDE.md voor het gedrag (`CLAUDE.md:15`). Het onderdeel is uit P10 gehaald en als vraag 4 voorgelegd.
- **S14.2 De beta-skill tegenover zichzelf en de changelog.** Phase 0 sluit een docs-only release-commit uit; Phase 6.1 en rij 32 van de changelog noemen hem (`.claude/skills/beta-release-2x/SKILL.md:75-77`, `:305-306`; `docs/process/directive-changelog.md:32`). CLAUDE.md beslist dit niet. Dit document leest Phase 0 als leidend, omdat daar het gedateerde besluit staat; vraag 6 legt dat voor.
- **S14.3 Delegaties tegenover "DM default".** Zes taaknotities van 2026-11-15 beroepen zich op een delegatie aan de coördinator (`task-1993:23`), en de afsluitronde van 2026-11-27 op een tweede (`task-2986:40`; commit `fd8655763`); het AGENT-CORE-blok maakt sinds 2026-11-26 DM de standaard (`CLAUDE.md:19`). Leidend is CLAUDE.md: de kernregel staat in een regelbestand, de delegaties alleen in taaknotities (zo ook S4.1). Vraag 2 legt de keuze voor.
- **S14.4 Besluit tegenover uitvoering.** D5 is op 2026-11-20 besloten (`docs/plans/2026-11-20-repo-cleanup-plan.md:185`, `:193`), en de watermerken zijn nog getrackt (`.gitignore:74-78`). Geen tegenspraak in de regels; P8 en P12 voeren het uit.
- **S14.5 Kernregel tegenover aanvaard ADR.** "No HTTPS or WSS" (`CLAUDE.md:23`) tegenover ADR-218, dat uitgaande TLS-clientverzoeken toestaat (`ADR-218:30-34`). Leidend voor uitgaand verkeer is het ADR ("Accepted ADRs are binding", `CLAUDE.md:105`), voor inkomend de kernregel. P16 trekt de tekst gelijk.
- **S14.6 Advies bij vraag 2 tegenover de vorige versie.** De versie van 2026-11-15 adviseerde optie A; deze versie houdt A aan, maar trekt de grens strakker: de afrondwaiver van 2026-11-27 (S4.1) telt als aparte, eenmalige toestemming. Geen van beide adviezen is een besluit.

---

## 15. Verificatie en beperkingen

Deze versie is geen herschrijving uit het hoofd: elk hoofdstuk is geschreven uit feitenbladen die eerst tegen de repo zijn getoetst, en daarna door een tweede lezer tegengelezen die de citaten opnieuw opende. Dit hoofdstuk zegt hoe dat ging, wat het opleverde en wat deze sessie niet kon zien. De belangrijkste grens: Discord en het privé-SAT-register zijn niet gelezen.

### 15.1 Hoe deze versie tot stand kwam

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef store fill:#ffffff,stroke:#56616c,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  B[("Fact sheets and chapters<br/>of 2026-11-15")]:::store --> U["12 updaters<br/>one per area, against dev of 2026-11-29"]:::agent
  U --> V["12 adversarial verifiers<br/>test changes, sample old claims"]:::gate
  V --> F[("12 verified fact sheets<br/>each with a change list")]:::store
  F --> W["12 chapter writers<br/>chapters 3 to 14"]:::agent
  W --> RV["12 chapter reviewers<br/>reopen the citations"]:::gate
  RV --> E["Lead editor<br/>head, chapters 1, 2, 15, 16"]:::agent
  E --> C["Document-wide critics<br/>and fixers"]:::gate
  C --> M["Mermaid render check<br/>every block"]:::gate
  C --> P["Plates regenerated<br/>and inspected"]:::gate
  M --> D["agentic-setup.md"]:::ship
  P --> D
```

| Stap | Uitkomst |
|---|---|
| Feitenbladen actualiseren | 12 bladen (`bf-discord`, `bf-monitor`, `sat-chain`, `coordinator`, `skills`, `other-agents`, `rules`, `knowledge`, `pipeline`, `external`, `findings`, `cijfers`). 2.207 claims van 2026-11-15 getoetst tegen `dev` van 2026-11-29: 1.399 ongewijzigd, 768 gewijzigd, 32 vervallen; 734 nieuwe claims |
| Adversariële verificatie van de bladen | 482 wijzigingen getoetst en 684 claims als steekproef heropend. 206 correcties: 104 gecorrigeerd, 5 weerlegd, 92 aangevuld, 5 onverifieerbaar |
| Hoofdstukken schrijven en reviewen | 12 hoofdstukken (3 tot en met 14), elk door een schrijver en daarna een adversariële reviewer. Bij de review: 4.973 regels, 76 diagrammen, 663 verwerkte wijzigingen, 2.466 citaten opnieuw geopend, 113 correcties en 63 aanvullingen |
| Evaluator | `python3 evaluate.py --quick` op HEAD `bf1e609c7` (docs-branch; buiten de docs gelijk aan `dev` @ `0243dfbfc`), 2026-11-29 09:17 UTC: 97 resultaten, 90 PASS, 0 WARN, 0 FAIL, 7 INFO, exit 0 |
| Hoofdredactie | Kop, hoofdstuk 1, 2, 15 en 16 geschreven na lezing van de hoofdstukken 3 tot en met 14; de tijdlijn van §1.1 komt uit de wijzigingslijsten van de bladen en de hoofdstukken |
| Documentbrede critici | Na het samenvoegen lazen critici het hele document op consistentie tussen hoofdstukken, waarna fixers hun bevindingen verwerkten. Aantallen zijn hier niet opgenomen |
| Diagrammen en platen | Elk Mermaid-blok is gerenderd met mermaid 11.4.1 in headless Chromium; de drie platen zijn opnieuw gegenereerd met de scripts in `tools/agentic-plates/` en als PNG bekeken |

De statistiek per feitenblad:

| Blad | Oude claims getoetst | Ongewijzigd | Gewijzigd | Vervallen | Nieuw | Correcties van de verificateur |
|---|---|---|---|---|---|---|
| bf-discord | 207 | 135 | 71 | 1 | 50 | 14 |
| bf-monitor | 216 | 174 | 40 | 2 | 70 | 11 |
| sat-chain | 174 | 64 | 101 | 9 | 53 | 14 |
| coordinator | 197 | 132 | 61 | 4 | 84 | 23 |
| skills | 226 | 170 | 55 | 1 | 89 | 18 |
| other-agents | 211 | 118 | 89 | 4 | 57 | 16 |
| rules | 230 | 175 | 54 | 1 | 80 | 20 |
| knowledge | 244 | 150 | 91 | 3 | 68 | 16 |
| pipeline | 201 | 146 | 47 | 2 | 72 | 19 |
| external | 223 | 101 | 121 | 1 | 88 | 21 |
| findings | 41 | 25 | 12 | 2 | 7 | 20 |
| cijfers | 37 | 9 | 26 | 2 | 16 | 14 |
| **Totaal** | **2.207** | **1.399** | **768** | **32** | **734** | **206** |

De statistiek per hoofdstuk, gemeten bij de review:

| Hoofdstuk | Regels | Diagrammen | Verwerkte wijzigingen | Citaten heropend | Correcties | Aangevuld |
|---|---|---|---|---|---|---|
| 3 Definities | 286 | 4 | 153 | 275 | 15 | 11 |
| 4 Mensen | 383 | 7 | 31 | 78 | 3 | 6 |
| 5 Agents | 476 | 7 | 47 | 282 | 10 | 6 |
| 6 BlueFlame Bot | 825 | 17 | 112 | 326 | 7 | 5 |
| 7 Pipeline | 567 | 8 | 29 | 358 | 10 | 7 |
| 8 Regelsysteem | 482 | 6 | 67 | 265 | 10 | 5 |
| 9 Kennisbank | 553 | 7 | 62 | 142 | 6 | 5 |
| 10 ADR-kit | 423 | 5 | 36 | 150 | 7 | 4 |
| 11 Extern | 384 | 4 | 41 | 280 | 11 | 5 |
| 12 Cijfers | 183 | 5 | 36 | 54 | 5 | 2 |
| 13 Bevindingen | 167 | 3 | 27 | 168 | 15 | 2 |
| 14 Voorstellen | 244 | 3 | 22 | 88 | 14 | 5 |
| **Totaal** | **4.973** | **76** | **663** | **2.466** | **113** | **63** |

Wat de getallen wel en niet zeggen (naar het principe "Explain the number", `CLAUDE.md:65`): een heropend citaat is gecontroleerd op bestaan en strekking, niet op volledigheid van het hoofdstuk. De steekproef van de verificateurs dekt een deel van de ongewijzigde claims, niet alle. Regelnummers gelden voor HEAD `bf1e609c7` en verschuiven bij de eerstvolgende wijziging van een geciteerd bestand.

### 15.2 Beperkingen

- **Discord is niet gelezen.** Deze cloudsessie heeft geen Discord-MCP. Wat in de kanalen gebeurt, is afgeleid uit commands, regels, skills, commitberichten en taaknotities. Waar de praktijk afwijkt van de procedure, berust dat op die notities.
- **Het privé-SAT-register is niet gelezen.** De submodule `docs/sat/decisions/` is in deze checkout niet uitgecheckt (`.gitmodules:10-13`; `git submodule status` toont `-`). Het document noemt entrynummers alleen waar een publiek bestand of een publieke commit ze noemt, en citeert geen inhoud. Tellingen van het register komen uit de laatste publieke stand van 2026-11-21 en uit commitonderwerpen (§12.2).
- **Ook `other-projects` is niet uitgecheckt.** De lokale kopie van Alex Wijns SAT (`other-projects/SAT-develop/`) en de OpenTherm-documenten in die submodule waren dus niet aanwezig; wat het document erover zegt, komt uit de regelbestanden en ADR's. De twee bibliotheeksubmodules `src/libraries/OpenTherm` en `src/libraries/SimpleTelnet` zijn evenmin uitgecheckt (`git submodule status` toont bij alle vier `-`); de firmwarecode zelf is in dit document geen onderwerp.
- **Lokale bestanden ontbraken:** het people-bestand, het alpha-ledger, `published-tags.txt` en `published-posts.tsv`, de webhook, de gebruikersinstellingen met de SessionStart-hook voor de Discord-MCP, de lokale ledgers van de comms-sessie en de bewijsmap `OTGW-field-data`.
- **Geïnstalleerde plugins zijn niet zichtbaar.** De geïnstalleerde ADR-kit-versie en de superpowers-skills staan buiten de repo; de versie van de plugin komt uit een taaknotitie (§10.1).
- **Geschiedenis:** de clone is shallow, met de grens op commit `5b8029d61` (2026-11-15 11:36; `.git/shallow`). Alles tussen de twee peildata is meetbaar; waarden van vóór 2026-11-15, zoals de stand van 2026-11-04, zijn hier niet opnieuw gemeten en komen uit de vorige versies en uit `docs/process/agentic-throughput-2026-11-05.md`.
- **Tijden van publicatie zijn niet te meten.** Een tagtijd is geen publicatietijd op GitHub (S12.6); `gh` is in deze ronde niet gebruikt om releases op te vragen.
- **De stand van de bevindingen hangt af van de repo.** Een bevinding is "open" als de repo op HEAD de afwijking nog toont. Wat lokaal op de werkplek van de maintainer al is gedaan maar niet is gecommit, ziet dit document niet (zie S12.3 voor de OpenWolf-buglog).
- **Tellingen** zijn gedaan op bestandsniveau in deze checkout, met de meetwijze per rij in §12.1. De checkout bevat twee taakbestanden van de docs-branch (TASK-1984 en TASK-3170) die niet op `dev` staan.
- **Doorlooptijden zijn niet opnieuw gemeten:** `scripts/agentic_throughput.py` leest het register uit de privé-submodule en is in deze ronde niet gedraaid (§12.5).

### 15.3 Taakbestanden

Elk taakbestand staat in de tekst bij zijn eerste vermelding met volledig pad en daarna als `task-NNNN:regel`. De lijst hieronder bevat alle taken waarnaar de hoofdstukken 3 tot en met 14 in die korte vorm verwijzen, gesorteerd op nummer (`ls backlog/tasks backlog/archive/tasks`, 2026-11-29). Twee bestandsnamen bevatten delen van een adres van een bench-unit; die staan hier, net als in de hoofdstukken, als patroon.

- `task-240`: `backlog/archive/tasks/task-240 - Fix-upgrade-to-v6.6-fails-reported-by-Tomba-on-Tweakers.md`
- `task-708`: `backlog/archive/tasks/task-708 - choreadr-kit-adopt-adr-kit-context-once-available-—-wire-into-agent-prompts.md`
- `task-865`: `backlog/archive/tasks/task-865 - EPIC-2.0.0-ESP32-S3-only-async-FreeRTOS-migration-ADR-123-127-128.md`
- `task-1313`: `backlog/archive/tasks/task-1313 - Post-the-combo-flash-zip-to-alpha-testing-via-webhook-after-each-build.md`
- `task-1412`: `backlog/tasks/task-1412 - SAT-low-load-remediation-epic-ordered-implementation-bench-acceptance-and-field-proof.md`
- `task-1544`: `backlog/tasks/task-1544 - beta.1-follow-up-24-h-soak-and-macOS-capture-run-waived-for-v2.0.0-beta.1.md`
- `task-1636`: `backlog/tasks/task-1636 - Decide-on-scaling-the-build-bench-and-Discord-host.md`
- `task-1637`: `backlog/tasks/task-1637 - implement-next-task-sweep-GitHub-issues-and-PRs-file-new-ones-as-tasks-and-pick-them-up.md`
- `task-1658`: `backlog/tasks/task-1658 - Verify-TASK-1628-build-stamp-restore-in-a-real-cloud-session.md`
- `task-1707`: `backlog/tasks/task-1707 - OT-Direct-gateway-mode-own-reads-and-commands-only-in-alternative-slots-as-on-the-PIC-follow-up-of-TASK-1701.md`
- `task-1740`: `backlog/tasks/task-1740 - 2.0.0-stable-release-with-SAT-still-experimental-readiness-gate-Robert-2026-11-08-replaces-the-4-Nov-TASK-1412-gate-for-stable.md`
- `task-1745`: `backlog/tasks/task-1745 - Public-beta-v2.0.0-beta.158-08-00-slot-over-beta.145-158.md`
- `task-1746`: `backlog/tasks/task-1746 - Unconfirmed-crash-risk-vendored-AsyncTCP-accept-callback-returns-ERR_OK-after-tcp_abort-when-the-AsyncClient-allocation-fails.md`
- `task-1780`: `backlog/tasks/task-1780 - Planned-reboot-probably-publishes-the-MQTT-LWT-offline-no-DISCONNECT-is-pumped-before-restart.md`
- `task-1786`: `backlog/tasks/task-1786 - Classic-S3-Mini-PIC-no-longer-detected-after-flashing-with-migrate.md`
- `task-1793`: `backlog/tasks/task-1793 - Discord-MCP-server-robust-autostart-supervisor-scheduled-task-SessionStart-hook.md`
- `task-1805`: `backlog/tasks/task-1805 - OT-Direct-gateway-mode-rewrites-MsgID-0-bits-1-2-4-5-and-6-like-the-PIC-HW-SM-BW-CE-H2-new-ADR-superseding-ADR-208.md`
- `task-1817`: `backlog/tasks/task-1817 - SAT-self-tune-PWM-hours-count-for-the-warm-up-phase-Q-1796b-Robert-B-waits-for-Sergeant-D.md`
- `task-1826`: `backlog/tasks/task-1826 - Process-one-bench-tester-agent-flashes-and-tests-every-unit-developers-request-it.md`
- `task-1829`: `backlog/tasks/task-1829 - Agent-rule-questions-to-Robert-only-by-Discord-DM-never-as-an-interactive-CLI-question-asynchronous-in-the-session-when-DM-is-unavailable.md`
- `task-1843`: `backlog/tasks/task-1843 - Advanced-hides-the-PIC-firmware-tab-without-a-PIC.md`
- `task-1870`: `backlog/tasks/task-1870 - ADR-225-raise-the-ESP32-S3-IPC-task-stack-ipc0-and-ipc1-to-at-least-1280-B-via-a-custom_sdkconfig-framework-lib-rebuild.md`
- `task-1889`: `backlog/tasks/task-1889 - SAT-faster-curve-self-tune-hours-not-days-entry-329.md`
- `task-1890`: `backlog/tasks/task-1890 - SAT-PID-integral-halving-outside-deadband-instead-of-reset-entry-329.md`
- `task-1896`: `backlog/tasks/task-1896 - SAT-a-PIC-measured-outside-temperature-DS18B20-on-the-gateway-boiler-without-MsgID-27-never-counts-as-valid-SAT-stays-handed-back-outside_temp_missing.md`
- `task-1919`: `backlog/tasks/task-1919 - An-app-image-that-the-bootloader-marked-ABORTED-keeps-running-but-never-confirms-itself-so-the-next-reset-of-any-kind-rolls-back-to-safeboot.md`
- `task-1928`: `backlog/tasks/task-1928 - SAT-research-improvements-beyond-thermo-nova-self-tune-boost-detection-weather-heating-curve.md`
- `task-1973`: `backlog/tasks/task-1973 - OT-Direct-PIC-readable-text-for-manufacturer-OEM-fault-codes-and-TSP-FHB-entries-per-brand-tables.md`
- `task-1979`: `backlog/tasks/task-1979 - HA-climate-entity-follows-SAT-when-SAT-is-enabled-target-temperature-and-presets-like-the-web-UI.md`
- `task-1982`: `backlog/tasks/task-1982 - Public-beta-v2.0.0-beta.323-2026-11-15-20-00-slot.md`
- `task-1984`: `backlog/tasks/task-1984 - Docs-architecture-description-of-the-agentic-setup-BlueFlame-Bot-deep-dive-and-an-image-generator-brief.md`
- `task-1993`: `backlog/tasks/task-1993 - Build-size-guard-build.py-logs-the-app-image-size-against-the-ota_0-slot-WARN-above-95-FAIL-above-98.md`
- `task-2019`: `backlog/tasks/task-2019 - Heap-low-point-of-~1-KB-hd_min_free_heap-1068-around-the-SAT-takeover-after-the-outside-temperature-returns.md`
- `task-2908`: `backlog/tasks/task-2908 - Stable-2.0.0-docs-gaps-1.x-upgrade-path-BREAKING-list-known-issues-and-limitations.md`
- `task-2919`: `backlog/tasks/task-2919 - Public-beta-v2.0.0-beta.392-2026-11-19-20-00-slot.md`
- `task-2923`: `backlog/tasks/task-2923 - Prerelease-AP-fallback-panics-in-the-wifi-task-when-the-heap-is-starved-NULL0x2c-in-ieee80211_hostap_attach.md`
- `task-2927`: `backlog/tasks/task-2927 - Web-UI-the-settings-help-popups-stay-English-in-NL-DE-and-EL-ADR-219-scope-includes-the-settings-help.md`
- `task-2945`: `backlog/tasks/task-2945 - Public-beta-v2.0.0-beta.401-2026-11-20-missed-08-00-slot-Roberts-explicit-request.md`
- `task-2949.11`: `backlog/tasks/task-2949.11 - PIC-settings-topics-retained-no-5-minute-republish-ADR-265-OQ3-option-D-cut-3a.md`
- `task-2955`: `backlog/tasks/task-2955 - Repo-hygiene-clean-up-the-OTGW-firmware-repository-without-losing-anything.md`
- `task-2958`: `backlog/tasks/task-2958 - Web-UI-accessibility-structure-skip-link-and-main-ARIA-states-disabled-style-one-focus-ring-UX-review-F19-F18-F20-F21.md`
- `task-2962`: `backlog/tasks/task-2962 - Retire-the-flash-skill-on-dev-it-runs-python-build.py-and-flash_esp.py.md`
- `task-2965`: `backlog/tasks/task-2965 - Capture-and-flash-.bat-wait-before-closing-on-a-double-click-and-offer-the-long-run-interactively-CLI-review-C2-C4.md`
- `task-2986`: `backlog/tasks/task-2986 - Move-the-bench-MQTT-broker-and-the-mqtt-job-from-the-laptop-to-the-NAS.md`
- `task-2990`: `backlog/tasks/task-2990 - Headless-Chromium-on-the-NAS-for-web-UI-bench-checks.md`
- `task-2993`: `backlog/tasks/task-2993 - SAT-PWM-duty-always-with-the-live-flow-no-held-BT-entry-437-Sergeant-D.md`
- `task-3004`: `backlog/tasks/task-3004 - Release-v2.0.0-beta.410-public-beta-SAT-duty-fix.md`
- `task-3020`: `backlog/tasks/task-3020 - Host-tests-make-the-C-test-harnesses-build-and-pass-with-g-musl-Alpine-so-the-NAS-full-suite-runs-them.md`
- `task-3029`: `backlog/tasks/task-3029 - Public-beta-v2.0.0-beta.418-release-notes-CHANGELOG-rollover-README.md`
- `task-3039`: `backlog/tasks/task-3039 - SAT-the-PWM-ON-time-counts-once-per-flame-on-phase-and-freezes-in-continuous-instead-of-resetting-entry-475-Sergeant-D.md`
- `task-3042`: `backlog/tasks/task-3042 - Backlog-hygiene-29-duplicate-task-IDs-block-the-CLI-renumber-the-colliding-side-proposal-waits-for-Robert.md`
- `task-3090`: `backlog/tasks/task-3090 - Beta-release-script-scripts-beta_publish.py-verify-soaked-sha256-tag-draft-publish-re-download-check.md`
- `task-3094`: `backlog/tasks/task-3094 - Soak-preflight-bench-owned-MQTT-broker-and-times-attributed-to-Robert-or-Sergeant-D-quoted-verbatim.md`
- `task-3095`: `backlog/tasks/task-3095 - Build-start-head-check-scripts-assert-head.sh-and-a-clearer-commit-msg-rejection-text-retro-proposal-3-parts-b-and-c.md`
- `task-3096`: `backlog/tasks/task-3096 - Pre-push-check-block-a-push-that-adds-a-task-id-already-present-in-origin-dev-under-another-title-retro-proposal-4.md`
- `task-3097`: `backlog/tasks/task-3097 - AGENT-CORE-DM-is-the-default-channel-for-questions-to-Robert-interactive-answers-per-batch-only.md`
- `task-3098`: `backlog/tasks/task-3098 - commit-msg-check-docsadr-docsskill-subject-naming-Robert-or-Accepted-must-not-carry-a-time-later-than-the-author-date-retro-proposal-2c.md`
- `task-3122`: `backlog/tasks/task-3122*.md` (de volledige bestandsnaam bevat een adresdeel; zoals in §7.5 en §11.7)
- `task-3132`: `backlog/tasks/task-3132 - Remote-telemetry-merge-the-recorder-from-lane-poc-merge-into-dev-normal-build-PSRAM-gate-experimental.md`
- `task-3138`: `backlog/tasks/task-3138*.md` (de volledige bestandsnaam bevat adresdelen)
- `task-3164`: `backlog/tasks/task-3164 - ADR-supersession-metadata-gap-ADR-305-replaces-ADR-252-and-ADR-296-in-full-but-the-frontmatter-does-not-say-so.md`
- `task-3167`: `backlog/tasks/task-3167 - SAT-underfloor-cold-setpoint-21-to-22-a-request-of-exactly-22-idles-like-5.1.0-Sergeant-D-Q-COLD21a-B.md`
- `task-3170`: `backlog/tasks/task-3170 - Docs-refresh-the-agentic-setup-architecture-description-to-the-setup-on-dev-of-2026-11-29-successor-of-TASK-1984-PR-703-closed.md`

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
| **Verse basis** | Begin met een merge van de huidige `origin/dev` in de docs-branch en noteer de commit als peildatum in de kop. Werk kort: tussen de laatste twee peildata kwamen er 1.351 commits bij, dus een branch van een week oud beschrijft een andere werkplaats | `task-3170:22`, `:27`; §12.1 |
| **`.wolf/` niet meecommitten** | OpenWolf herschrijft `.wolf/anatomy.md` na elke toolaanroep, ook bij een schrijfactie buiten de repo. De diff van de docs-branch tegen `origin/dev` mag geen `.wolf/`-bestand raken: controleer dat met `git diff --name-only origin/dev -- .wolf` vóór de commit, en gebruik nooit `git add -A` | `.wolf/cerebrum.md:152-153`; `task-3170:27`; `CLAUDE.md:174`; S13.3 |
| **Peildatum en cijfers** | Werk de kop en hoofdstuk 12 bij met de meetwijzen uit de tabel van §12.1: elke rij noemt het commando. Schrijf de vorige waarde in de kolom ernaast, zodat de groei zichtbaar blijft. `scripts/agentic_throughput.py` levert de doorlooptijden, maar leest het register uit de privé-submodule | §12.1, §12.5 |
| **Privé-submodule** | In een cloudsessie is `docs/sat/decisions/` niet uitgecheckt. Tel het register dan niet en schrijf "niet meetbaar op HEAD"; gebruik alleen entrynummers die een publiek bestand of een publieke commit noemt, en citeer nooit inhoud. Wie de submodule wel heeft, houdt dezelfde regel aan: het register is privé | `.claude/rules/sat-ground-truth.md:12`; §12.2 |
| **Shallow clone** | Controleer `git rev-parse --is-shallow-repository` en noem de grens in §15.2. Waarden van vóór de grens komen uit de vorige versie, niet uit een nieuwe meting | §12, tweede alinea |
| **Bevindingen** | Verwijder een afgeronde bevinding niet, maar zet de status erbij ("opgelost in TASK-NNN, datum"). Nummers blijven over de versies heen staan (nu F1-F28 en P1-P23), zodat een verwijzing uit een eerdere versie of een taak blijft kloppen. Een nieuwe bevinding krijgt het volgende nummer | §13.2, §13.3, §14.2 |
| **Architectuurwijziging** | Voor een nieuwe rol, nieuw kanaal, nieuwe skill of nieuwe poort: werk de tabellen in de hoofdstukken 3 tot en met 11 bij, daarna de tijdlijn van §1.1 en het zonediagram van hoofdstuk 2 | deze versie |
| **Platen** | De labels en coördinaten staan in de plaatscripts `plate_a.py`, `plate_b.py` en `plate_overview.py` in `tools/agentic-plates/`; palet en symbolen in `svgkit.py`. Pas eerst de labels aan, dan de beeldbrief, genereer daarna de SVG's, render de PNG's (en de PDF en de 2x-PNG van de overzichtsplaat) en bekijk ze. Controleer de kerncijfers op de overzichtsplaat tegen hoofdstuk 12 | `tools/agentic-plates/README.md:1-29` |
| **Visuele versie** | Werk `agentic-setup.html` bij na de Markdown, met dezelfde peildatum | kop van dit document |
| **Diagrammen** | Diagramteksten zijn Engels, het thema is licht, geen dubbele punt in de periodelabels van een `timeline`. Render elk Mermaid-blok voordat je commit | maintainer, 2026-11-15; §15.1 |
| **Geen persoonsgegevens** | Geen Discord-ID's van personen, DM- of bericht-ID's, tokens, webhook-URL's of IP-adressen; personen bij rol. De regelbestanden bevatten zulke ID's wel: neem ze bij het citeren niet over. De plicht om een bericht-ID mee te citeren geldt voor skills, ADR's, registerentries en publieke posts, niet voor dit document | Werkafspraak voor dit document, niet als regel in de repo gevonden; vergelijk `.claude/rules/discord.md:35` |
| **Commits** | Wijzigingen aan dit document zijn docs-only: geen bump en geen build, wel een `TASK-NNN` in de commit met het taakbestand gestaged | `CLAUDE.md:24`, `:148` |

**Werkwijze voor een volledige ronde.** De ronde van 2026-11-29 werkte in vier stappen, elk met een tegenlezer (§15.1): feitenbladen per gebied actualiseren en adversarieel verifiëren, hoofdstukken schrijven en reviewen, hoofdredactie, en documentbrede critici. Houd de feitenbladen aan als tussenproduct: de lijst met wijzigingen sinds de vorige peildatum per blad is de checklist voor de hoofdstukschrijver en de bron voor §1.1.
