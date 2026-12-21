# Beeldbrief: de OTGW agentic werkplaats als overzichtsplaat

| | |
|---|---|
| Doel | Een image generator (of een illustrator) genoeg houvast geven om een mooie, inhoudelijk juiste overzichtsplaat te maken van de agentic werkplaats en van BlueFlame Bot |
| Inhoudelijke bron | [`agentic-setup-reference-2026-12-21.md`](agentic-setup-reference-2026-12-21.md): elke knoop en elke pijl in deze brief staat daar beschreven met bronvermelding |
| Peildatum | 2026-12-21, `dev` @ `d7b640337`, firmware 2.0.0-beta.706 (vorige peildatum: 2026-11-29, `dev` @ `0243dfbfc`) |
| Taak | TASK-3655 (vorige versies TASK-3170 en TASK-1984) |
| Referentiewireframes | [`images/agentic-setup-plate-a.svg`](images/agentic-setup-plate-a.svg) (overzicht), [`images/agentic-setup-plate-b.svg`](images/agentic-setup-plate-b.svg) (BlueFlame Bot), met PNG-versies ernaast. De overzichtsposter [`images/agentic-setup-overview.svg`](images/agentic-setup-overview.svg) gebruikt dezelfde beeldtaal en kleurrollen en dient als controle (kop: "as of 2026-12-21 · dev d7b640337 · firmware 2.0.0-beta.706"); haar labels zijn uitgebreider en noemen ook de namen Robert en Sergeant D, dus neem labels over uit plaat A en B, niet uit de poster. Het kader rechtsonder op de poster ("43 new tensions on file", "rules against rules or practice", "chapters 3 to 11 of agentic-setup-reference-2026-12-21.md") hoort alleen bij de poster en komt niet op plaat A, B of C |
| Thema en taal | Licht thema en Engelse labels (maintainer, 2026-11-15: "light theme voor de plaat", "alle diagrammen in het Engels"). De brief zelf is Nederlands; prompts en labels zijn Engels |
| Generator | [`tools/agentic-plates/`](../../tools/agentic-plates/README.md) maakt de wireframes en de overzichtsposter opnieuw |

Deze brief beschrijft drie platen. **Plaat A** is het overzicht van de hele werkplaats. **Plaat B** zoomt in op BlueFlame Bot: hoe hij Discord, GitHub en Tweakers bewaakt, waar hij antwoordt en wat hij na een release rondstuurt. **Plaat C** is een smalle banner met de pijplijn van taak tot tester. Per plaat staan hier de boodschap, het raster, de zones met hun knopen, de verbindingen, de legenda, een scènebeschrijving en kant-en-klare prompts.

---

## 1. Hoe je deze brief gebruikt

Image generators zijn goed in sfeer, compositie en iconen, en slecht in veel kleine, exacte tekst. Kies daarom bewust een route:

| Route | Wanneer | Werkwijze |
|---|---|---|
| **A. Basis zonder tekst, labels erover** (aanbevolen) | Als de plaat inhoudelijk moet kloppen, bijvoorbeeld voor een presentatie of de README | Genereer de plaat met de prompt uit de sectie "zonder tekst". Leg daarna de labels uit de SVG-wireframe eroverheen in Figma, Inkscape of Affinity. De wireframe heeft dezelfde zones en coördinaten als de prompt. |
| **B. Directe prompt met labels** | Voor een snelle sfeerplaat of een model dat tekst goed rendert | Gebruik de volledige prompt. Houd je aan maximaal ongeveer 25 korte labels per plaat; de rest valt weg of wordt onleesbaar. De volledige prompts voor plaat A en B noemen er meer: laat voor deze route eerst de ondertitels en daarna de kennislades of de skillchips weg, of kies route A. |
| **C. Structuurreferentie** | Bij generators die een referentiebeeld accepteren (image-to-image, structure of layout reference) | Geef de PNG van de wireframe mee als layoutreferentie met lage tot middelhoge sterkte, en de prompt voor stijl en sfeer. |

Werkafspraken:

- **Prompts en labels zijn in het Engels.** Alle diagrammen van dit project zijn Engels (maintainer, 2026-11-15), en de meeste generators volgen Engelse compositie-instructies nauwkeuriger. Hoofdstuk 6 geeft de Engelse labelset; de Nederlandse kolom is alleen ter vertaling.
- **Korte labels.** Maximaal drie woorden per knoop. Details horen in het document, niet op de plaat.
- **Publicatieregels van het project gelden ook voor de plaat.** Zet geen Discord-ID's (van gebruikers, kanalen of berichten), webhook-URL's, tokens of IP-adressen van testunits in beeld, en gebruik voor personen de Engelse rolnamen ("Maintainer", "SAT designer", "Alpha testers"), geen foto-achtige portretten. Twee namen staan wel op de referentieplaten A en B: de schuilnaam "Sergeant D" in de uitvoertegel van plaat B en "Alex Wijn SAT 5.x" als naam van een externe bron. Een mention staat alleen als de letterlijke placeholder `<@ID>` op de plaat.
- **OTGW32 mag genoemd worden, de lancering wordt niet aangekondigd.** Het verbod op de boardnaam is vervallen: OTGW32 is een van de twee ondersteunde hardwareconfiguraties voor firmware 2.0 en mag publiek bij naam (CLAUDE.md, AGENT-CORE, Discord-regel; 2026-11-22 en 2026-11-27). Wat blijft: geen verkoopdatum, prijs of winkel, en geen Discord-aankondiging van de hardwarelancering (`.claude/rules/discord.md`). In beeld hoeft de hardware geen naam: de printplaatjes bij de bench-tester blijven zonder opschrift. De naam staat alleen in het schild "OTGW32 ok, quiet launch" op plaat B (en op de overzichtsposter in de spelregel "OTGW32 may be named · no date, price, shop").
- **Niets uit het privé-SAT-register.** Het SAT-beslisregister en de vragenwachtrij staan sinds 2026-11-21 in de privé-submodule `docs/sat/decisions/`. De plaat toont alleen dat ze bestaan en privé zijn: geen entrynummers, geen aantallen, geen citaten.
- **Geen merklogo's.** Gebruik generieke glyphs voor Discord, GitHub en Tweakers (een spraakwolk, een vertakking, een forumtegel). Generators vervormen logo's, en een vervormd logo oogt slordiger dan een neutraal icoon.
- **Controleer het resultaat** met de lijst in hoofdstuk 7 voordat je het deelt. Een mooie plaat met een pijl de verkeerde kant op is erger dan geen plaat.

---

## 2. Visuele taal (gedeeld door alle platen)

### 2.1 Metafoor

Het project maakt firmware voor een OpenTherm-gateway: het apparaat tussen thermostaat en cv-ketel. De visuele metafoor volgt daaruit. De werkplaats is een **ketelruimte**, en in het hart brandt een **blauwe waakvlam**: BlueFlame Bot, de agent die altijd aan staat, alle kanalen in de gaten houdt en de werkplaats van warmte voorziet. Mensen staan bovenaan, de kennis staat als een archief links, de pijplijn loopt als een transportband rechts, en onderaan gaat het product de deur uit.

### 2.2 Stijl

`light technical infographic on an off-white background, clean flat vector with a slight isometric depth, thin precise dark-grey linework, white cards with soft shadows, a soft blue glow on the central flame only, generous negative space, editorial and calm, no clutter, no photorealism, no 3D render look`

### 2.3 Palet

Het lichte palet van de bestaande visuele versie (`agentic-setup.html`, `:root`), uitgebreid met één blauwe accentkleur voor de vlam. Elke kleur heeft een zachte vulkleur voor vlakken en een volle kleur voor randen, lijnen en iconen.

| Rol | Kleur | Rand / lijn | Vulling | Betekenis |
|---|---|---|---|---|
| Achtergrond | gebroken wit | | `#f4f6f7` | De ruimte |
| Vlak | wit | `#d5dce2` | `#ffffff` | Kaarten en panelen, met een zachte schaduw |
| Tekst | inktzwart | | `#151a1f` | Labels |
| Gedempte tekst en grijze lijnen | leigrijs | `#56616c` | | Subtitels, gestippelde randen van de kanaaltegels, gebruikersinput, de kennislijn (alleen-lezen-pijlen zijn petrol gestippeld) |
| **Mensen en beslismacht** | gebrand oranje | `#c2410c` | `#fde7d9` | Personen, mandaten, besluiten |
| **Agents en AI-werk** | petrol | `#0e7490` | `#d9eff4` | Sessies, subagents, opdrachten tussen agents |
| **BlueFlame Bot** | kobaltblauw naar cyaan, witte kern | `#1d4ed8` → `#06b6d4` | halo `#dbeafe` | Alleen de waakvlam en zijn bewakingsstralen |
| Poorten | oker | `#a15c00` | `#fdf0d5` | Controles die een stap kunnen weigeren |
| Geslaagd, distributie | bosgroen | `#2f7d32` | `#e3f1e4` | Groen licht, product naar buiten |
| Harde stop | steenrood | `#b42318` | `#fde4e1` | Acties die per keer Roberts "ja" nodig hebben |

### 2.4 Typografie

Koppen in **Archivo** (vet, kapitalen met ruime letterafstand voor zonelabels), knooplabels in **Source Sans 3**, commando's en bestandsnamen in **JetBrains Mono**. Dezelfde families als `agentic-setup.html`.

### 2.5 Iconografie

| Element | Icoon |
|---|---|
| Eindgebruikers | groepje van drie eenvoudige figuren |
| Alpha-testers | figuur met reageerbuis of oscilloscoop |
| SAT-ontwerper (Sergeant D) | figuur met passer en tekendriehoek |
| Maintainer (Robert) | figuur met sleutel |
| Discord-kanaal | spraakwolk met hekje (`#`) |
| Direct bericht | gesloten envelop |
| GitHub | vertakkingssymbool (drie bolletjes met lijnen) |
| Tweakers | forumtegel met RSS-boogjes |
| BlueFlame Bot | blauwe vlam in een ronde brander, met drie bewakingsstralen |
| Subagent | kleine zeshoek met een monogram (S en O voor het modeltype; A voor de advisor, R voor review naar risicoklasse) |
| Bench-tester | werkbank met twee printplaatjes en een WiFi-boog |
| Andere agents | drie kleine satellieten |
| Regels | boek met een bladwijzer |
| ADR's en ADR-kit | stempel met vinkje op een dossiermap |
| C4-documentatie | geneste rechthoeken (kaart) |
| SAT-beslisregister | gebonden logboek achter een kleine grijze kluisdeur met een draaiknop (privé-submodule); de regels in het logboek zijn blanco |
| Open-vragenwachtrij | rij blanco kaartjes in dezelfde kluislade (privé) |
| Backlog.md | kanbanbord met drie kolommen |
| OpenWolf | wolvenkop-silhouet boven een kaartenbak |
| graphify | netwerk van knopen en lijnen |
| Poort | schild met vinkje (oker) |
| Harde stop | hangslot (steenrood); de kluisdeur van het SAT-register is grijs en heeft geen hangslot, zodat privé niet op een harde stop lijkt |
| Staand mandaat | klok met een gemarkeerde dagboog van 07:00 tot 22:00 en drie streepjes op 08:00, 13:00 en 18:00, de vertrektijden van de releasetrein |
| Build-ledger | logboek met gestreepte rand (staat buiten de repo) |
| Watcher `discord-watch.py` | tegel met RSS-boogjes; leest alleen |
| Watermerk (laatst gecontroleerd) | zandloper |

### 2.6 Lijnsoorten

| Lijn | Betekenis |
|---|---|
| Doorgetrokken petrol | opdracht of werk tussen agents |
| Gestippeld petrol | alleen lezen, bewaken |
| Blauw | plaat B: brede doorschijnende bewakingsbundel van BlueFlame Bot; plaat A: gestippeld kobalt met twee punten tussen de vlam en de comms-sessie (de tweede stem) |
| Doorgetrokken oranje, dik | besluit of mandaat van een mens |
| Grijs | gestippeld: input van gebruikers naar een kanaal; doorgetrokken met twee punten (plaat A): de vlam leest de kennis en schrijft register en notes |
| Groen met pijlpunt | dik: product gaat naar buiten; dun gestippeld op plaat A: de zip terug naar #alpha-testing; dun op plaat B: aankondiging, of antwoord na het GO van de coördinator, in een supportkanaal |
| Pijl met twee punten | tweerichtingsverkeer (lezen en antwoorden) |

---

## 3. Plaat A: de werkplaats in één beeld

### 3.1 Boodschap

De kijker moet na tien seconden drie dingen begrijpen:

1. **BlueFlame Bot staat in het midden**: de stem van de coördinerende sessie en van de comms-sessie. De vlam verbindt mensen, kanalen, kennis en pijplijn. (`agentic-setup-reference-2026-12-21.md` §6.1 noemt drie stemmen achter de persona: ook een ontwikkelsessie in de cyclus post haar taak- en planmelding als BlueFlame Bot. De platen noemen alleen de twee vaste stemmen.)
2. **Mensen beslissen, agents voeren uit.** Oranje lijnen (besluiten) komen alleen van mensen; petrol lijnen (werk) lopen tussen agents.
3. **Niets gaat naar buiten zonder poorten.** De pijplijn rechts is een reeks controles, en de harde stops zitten op slot.

### 3.2 Formaat en raster

- Liggend **16:9**, bij voorkeur 3840 × 2160 (wireframe: viewBox 1920 × 1080).
- Raster van 12 kolommen en 9 rijen. Coördinaten hieronder in procenten van breedte (x) en hoogte (y).
- Leesrichting van boven naar beneden (mensen → kanalen → agents → wat naar buiten gaat), met links de kennis en rechts de pijplijn als flanken.

```
 x→ 0%                25%                 50%                 75%               100%
 y  ┌──────────────────────────────────────────────────────────────────────────┐
 0% │ PEOPLE   [End users]     [Maintainer]     [SAT designer]   [Alpha testers] │
14% │ CHANNELS [Tweakers][GitHub][Discord support][DM][#dev-sat-mqtt][#alpha-testing] │
    │ ────────────────────────── channel bus ──────────────────────────────────  │
30% ├──────────────┬────────────────────────────────────────┬──────────────────┤
    │ KNOWLEDGE &  │  skill chips          skill chips      │ PIPELINE &       │
    │ RULES        │      ( BlueFlame Bot: pilot flame )    │ GATES            │
    │ [Rules]      │  coordinator and comms session, ring:  │ [1 Task]         │
    │ [ADR kit]    │  Sonnet · Opus · Advisor ·             │ [2 Plan+review]  │
    │ [C4 map]     │  Review by risk class                  │ [3 Red→green]    │
    │ [SAT reg. ▣] │                                        │ [4 Risk class]   │
    │ [Questions ▣]│                                        │ [5 Gates]        │
    │ [Backlog]    │ [Comms][Other agents][Build ledger ┄]  │ [6 Bump+hooks]   │
    │ [OpenWolf]   │                       [Bench tester]   │ [7 Read·build]   │
    │ [graphify]   │                                        │ [8 Bench][9 Push]│
86% ├──────────────┴────────────────────────────────────────┴──────────────────┤
    │ EXTERNAL KNOWLEDGE ○ ○ ○ ○ ○    WHAT SHIPS [1.x LTS 🔒][Stable 2.x 🔒][Beta 2.x ◷][Alpha zip] │
100%└──────────────────────────────────────────────────────────────────────────┘
   ▣ private submodule    ◷ train at 08 · 13 · 18 h    ┄ outside the repo    ○ ○ ○ ○ ○ = OpenTherm matrix · Alex Wijn SAT 5.x · OpenTherm spec · toolchains · telemetry
```

### 3.3 Zones en knopen

**Zone 1, Mensen (y 7-15 %, onder de titelregel, oranje kaarten).** Vier kaarten op gelijke afstand, elk met icoon, label en één regel ondertitel.

| Knoop (label) | Ondertitel | x-midden |
|---|---|---|
| End users | reports and questions | 14 % |
| Maintainer | scope, priority, release | 38 % |
| SAT designer | decides SAT behaviour · 24-hour limit | 62 % |
| Alpha testers | flash, capture, no decisions | 86 % |

**Zone 2, Kanalen (y 18-31 %, gestippelde tegels; de kanaalbus ligt op 31 %).** Zes tegels, met daaronder een dunne petrol "kanaalbus" waarop elk kanaal aansluit.

| Knoop (label) | Ondertitel | Richting t.o.v. BlueFlame Bot |
|---|---|---|
| Tweakers topic | RSS · read only | in |
| GitHub | issues · PRs · releases · Pages | beide |
| Discord support | 4 channels · read · replies after GO | in; uit: aankondigingen en, na het GO van de coördinator op de exacte tekst, antwoorden |
| DM with maintainer | one question per message | beide; DM is het standaardkanaal voor vragen aan de maintainer |
| #dev-sat-mqtt | backlog commands · SAT post | beide; uit: na elke beta en stabiele release één SAT-wijzigingsbericht aan de SAT-ontwerper |
| #alpha-testing | builds · reports · SAT | beide |

**Zone 3, Agentlaag (midden, y 30-85 %, x 24-76 %).**

- **Hart:** een ronde brander met een blauwe vlam, label "BlueFlame Bot", ondertitel "coordinator and comms session". Dit is het visuele zwaartepunt: het enige element met een zachte gloed.
- **Ring eromheen (petrol zeshoeken met een monogram):** "Sonnet · implementation", "Opus · refutes class A", "Advisor · plan self-review", "Review by risk class · A Opus · B Sonnet · C none". Op de referentieplaat staat Sonnet links, Opus linksonder, Advisor rechtsonder en Review by risk class rechts. De Haiku-runner is sinds 2026-12-11 weg: de hoofdsessie draait de poorten zelf. Inhoudelijk hoort deze ring bij de ontwikkelsessie die de cyclus `/implement-next-task` draait, niet bij de coördinator (`agentic-setup-reference-2026-12-21.md` hoofdstuk 2 en §5.3); de plaat tekent hem om de vlam omdat dat compact is. Zie 3.7.
- **Boven de brander:** de skills als chips in twee kolommen: `/implement-next-task`, `/backlog_discord`, `/check_otgw_issues`, `/dl-remote-telemetry` links; `/beta-release-2x`, `/release-2x`, `/update-docs-2x`, `/analyze-capture` rechts.
- **Linksonder in de zone:** twee kaarten naast elkaar: "Comms session" (blauwe rand, "BlueFlame · posts after GO", met een gestippelde blauwe lijn naar de brander, want ook de comms-sessie spreekt als BlueFlame Bot; ze heet in de skills zelf BlueFlame en stuurt na elke release de meldingen aan aanvragers en het SAT-wijzigingsbericht aan de SAT-ontwerper) en "Other agents" (drie kleine satellieten, "Codex · Copilot · CI Claude").
- **Middenonder, recht onder de vlam:** "Build ledger", een kaart met gestreepte grijze rand omdat hij buiten de repo staat, ondertitel "one file per build · the only evidence". Twee petrol pijlen wijzen ernaar: een vanaf de vlam en een vanaf de bench-tester.
- **Rechtsonder in de zone:** "Bench tester" als werkbank met twee printplaatjes en een WiFi-boog, ondertitel "the only one that flashes", verbonden met pijplijnstap 8 "Bench via OTA".

**Zone 4, Kennis en regels (links, y 30-85 %, x 0-22 %).** Een archiefkast met acht laden van boven naar beneden: Regels (CLAUDE.md, AGENTS.md), ADR's + ADR-kit, C4-kaart, SAT-beslisregister, Open vragen, Backlog.md, OpenWolf-geheugen, graphify-codegraaf. De vierde en vijfde lade zijn een privé-kluis: een grijze kluisdeur in plaats van een open lade. (Op de referentieplaat zijn het nog gewone laden met een logboek- en een kaartjesicoon; het privékarakter staat daar alleen in de ondertitel, zie 3.7.)

| Lade (label) | Ondertitel op de plaat |
|---|---|
| Rules | CLAUDE.md · AGENTS.md · rules/ |
| ADRs + ADR kit | 337 decisions · 10 binding |
| C4 map | which component owns which code |
| SAT register | private submodule · record first |
| Open questions | private queue with status |
| Backlog.md | 1,237 active tasks · every change starts here |
| OpenWolf | do-not-repeat · cerebrum · buglog |
| graphify | code graph of src/ |

**Zone 5, Pijplijn en poorten (rechts, y 30-85 %, x 78-100 %).** Een verticale transportband met negen genummerde witte stations van boven naar beneden, elk met een oker schildje: Backlog task, Plan + self-review, Code red → green, Review by risk class, evaluate · tests, Bump + commit hooks, Second read · build · lock, Bench via OTA, Slot · push dev · post zip. Stations 5 tot en met 9 hebben een oker rand (de harde poorten; station 9 door de pre-push-hook met vijf controles), de andere een petrol rand.

**Zone 6, Naar buiten (y 87-100 %, rechterhelft).** Vier tegels van links naar rechts, de alpha-zip direct onder de pijplijn: "1.x LTS" (steenrood hangslot, "otgw-1.x.x → main"), "Stable 2.x" (steenrood hangslot, "release/2.x · after go"), "Beta 2.x" (oker klokje, "train at 08 · 13 · 18 h": staand mandaat, drie vertrektijden binnen het venster van 07:00 tot 22:00 en minstens 3 uur na de vorige), "Alpha zip" (groen, "per tested task", met een gestippelde groene lus langs de rechterrand terug naar #alpha-testing). Links in dezelfde band, klein en grijs: vijf ronde badges voor externe kennisbronnen: "OpenTherm matrix", "Alex Wijn SAT 5.x", "OpenTherm spec", "toolchains", "telemetry" (opnames van units waarvan de eigenaar ja zei). De tweede badge is een referentie, geen grondwaarheid: voor SAT zijn de vastgelegde besluiten en onze eigen implementatie leidend (de laden in zone 4), en Alex Wijns SAT op de laatste 5.x-release is het vergelijkingsmateriaal. "thermo-nova" staat niet meer op de plaat.

### 3.4 Verbindingen

| Van | Naar | Lijn | Label |
|---|---|---|---|
| Eindgebruikers | Tweakers, GitHub, Discord-support | gestippeld grijs | meldingen |
| Alpha-testers | #alpha-testing | gestippeld grijs, twee punten | feedback, captures |
| SAT-ontwerper | #alpha-testing, #dev-sat-mqtt | oranje, twee punten | antwoorden, besluiten; terug naar hem: het SAT-wijzigingsbericht na elke release in #dev-sat-mqtt |
| Maintainer | DM met de maintainer | oranje, dik | standaardkanaal voor vragen; besluiten, "ja" per harde stop |
| Maintainer | BlueFlame Bot | oranje, dik | opdrachten in de sessie |
| Tweakers, Discord-support | BlueFlame Bot | gestippeld petrol | bewaken |
| GitHub, #alpha-testing, #dev-sat-mqtt, DM | BlueFlame Bot | petrol, twee punten | lezen en antwoorden |
| BlueFlame Bot | ring subagents | petrol | opdrachten |
| BlueFlame Bot | Kennis en regels | grijs, twee punten | leest regels, schrijft register en notes |
| BlueFlame Bot | Pijplijn | petrol | voert uit |
| Pijplijnstation 8 "Bench via OTA" | Bench-tester | petrol, twee punten | testverzoek en OK |
| BlueFlame Bot, Bench-tester | Build-ledger | petrol | elk feit over een build krijgt een regel |
| Pijplijnstation 9 "Slot · push dev · post zip" | Alpha-zip | groen, dik | publiceert |
| Alpha-zip | #alpha-testing | groen, dun, gestippeld, lus omhoog langs de rechterrand | naar testers |
| Comms-sessie | BlueFlame Bot | gestippeld kobalt, twee punten | tweede stem van de persona (de sessie heet BlueFlame): posts, antwoorden in de supportkanalen, meldingen aan aanvragers en het SAT-wijzigingsbericht aan de SAT-ontwerper |
| BlueFlame Bot | Discord-support | dun groen, terug | aankondigingen en antwoorden na het GO van de coördinator |

De referentieplaat tekent Discord-support met de gestippelde leeslijn naar de kanaalbus en daarnaast een dunne groene pijl terug: aankondigingen en antwoorden na het GO. Ze tekent de lijnen naar de ring en de pijl "executes" naar de pijplijn vanaf de vlam; in de werkplaats delegeert en voert de ontwikkelsessie uit, en de coördinator wijst taken toe, geeft het GO en de push-slots en start de publieke beta (`agentic-setup-reference-2026-12-21.md` hoofdstuk 2, het zonediagram onder plaat A).

### 3.5 Legenda

Rechtsboven op de titelregel, klein: oranje lijn = besluit van een mens; petrol lijn = werk tussen agents; gestippeld = alleen lezen; groen = gaat naar buiten; oker schild = poort; hangslot = harde stop, alleen met Roberts "ja".

### 3.6 Prompts voor plaat A

**Scènebeschrijving (wat de kijker ziet, van linksboven naar rechtsonder).** Linksboven staat in vette inktzwarte letters de titel "OTGW agentic workshop", met rechts op dezelfde regel een smalle legenda van vier lijntjes, een schildje en een hangslot. Daaronder hangen vier perzikkleurige kaarten met een gebrand-oranje rand als naamborden boven de werkvloer: de eindgebruikers, de maintainer met zijn sleutel, de SAT-ontwerper met zijn passer en de alpha-testers met hun reageerbuis. Dunne grijze stippellijnen en een paar stevige oranje lijnen zakken naar een rij van zes gestippelde kanaaltegels, die allemaal op één dunne petrol leiding uitkomen, als kranen op een verdeelbalk. Vanuit de maintainer valt één dikke oranje lijn dwars door die rij recht omlaag, het hart van de plaat in. Daar brandt, groot en als enige met een zachte gloed, de blauwe waakvlam met witte kern in een ronde lichtblauwe brander; vier petrol zeshoeken staan er als gereedschap omheen en twee kolommen commandochips zweven erboven. Links leunt een witte archiefkast met acht laden, waarvan de vierde en de vijfde achter een kleine grijze kluisdeur zitten; rechts loopt een transportband met negen genummerde stations omlaag, elk met een oker schildje, de stations 5 tot en met 9 met een oker rand. Linksonder in het middenvlak staat de kaart van de comms-sessie met een kobaltblauwe rand, door een gestippelde blauwe lijn met de vlam verbonden en met een paar kleine enveloppen als teken van de meldingen die ze verstuurt, naast drie kleine satellieten en een logboek met gestreepte rand, het build-ledger; rechtsonder staat de werkbank van de bench-tester, die als enige aan station 8 hangt. Helemaal onderaan liggen links vijf grijze ronde badges met externe kennis en rechts vier uitgangstegels: twee zachtrode met een hangslot, een okergele met een klokje waarop 08:00, 13:00 en 18:00 zijn gemarkeerd en een zachtgroene alpha-zip. Uit het laatste station valt een dikke groene pijl in die groene tegel, en een groene stippellijn klimt langs de rechterrand terug omhoog naar #alpha-testing. Het geheel is licht, rustig en ruim: wit op gebroken wit, met kleur alleen waar ze iets betekent.

**Volledig (route B):**

```text
A light technical infographic poster, 16:9, titled "OTGW agentic workshop", with a small legend of line styles, a shield and a padlock at the top right. Off-white background (#f4f6f7), white panels with thin light-grey borders (#d5dce2) and soft shadows, dark ink text (#151a1f). Clean flat vector style with slight isometric depth, calm editorial layout, generous spacing, no clutter.

Top band labelled "PEOPLE": four cards with a pale peach fill (#fde7d9) and a burnt-orange outline (#c2410c), evenly spaced: "End users" (group icon), "Maintainer" (figure with key), "SAT designer" (figure with compass), "Alpha testers" (figure with test tube).

Second band labelled "CHANNELS": six dashed tiles: "Tweakers (RSS)", "GitHub", "Discord support", "DM", "#dev-sat-mqtt", "#alpha-testing", all joined to one thin petrol-blue bus line below them.

Centre: a round burner with a pale blue face (#dbeafe) and a cobalt rim, holding a vivid blue flame (cobalt #1d4ed8 at the base fading to cyan #06b6d4 at the tip) with a white core, labelled "BlueFlame Bot" and "coordinator and comms session". It is the only element with a soft glow. Around it a ring of four small petrol-blue hexagons (#0e7490 outline, #d9eff4 fill): "Sonnet", "Opus", "Advisor", "Review by risk class". Above the flame, two short columns of small monospace command chips. Lower left of the centre: two small cards side by side, "Comms session" with the caption "BlueFlame · posts after GO" (white card with a cobalt outline and a small envelope icon, joined to the flame by a dashed cobalt line with arrowheads at both ends, because it is the second voice of the bot) and "Other agents" (three small satellites). Directly below the flame: a card with a dashed grey outline and a logbook icon, "Build ledger", caption "one file per build · the only evidence", with one petrol arrow from the flame and one from the workbench. Lower right: a workbench with two small circuit boards and a WiFi arc, labelled "Bench tester", connected to the pipeline station "Bench (OTA)".

Left column labelled "KNOWLEDGE & RULES": a filing cabinet with eight drawers: "Rules", "ADRs + ADR kit", "C4 map", "SAT register", "Open questions", "Backlog", "OpenWolf memory", "Code graph". The fourth and fifth drawers, "SAT register" and "Open questions", sit behind a small grey vault door with a dial, captioned "private submodule"; no padlock on it, and no numbers or text on the pages inside.

Right column labelled "PIPELINE & GATES": a vertical conveyor with nine white stations, each with a small ochre shield (#a15c00); stations 5 to 9 have an ochre outline, the others a petrol outline: "Task", "Plan + review", "Red to green", "Review by class", "Gates", "Bump + hooks", "Read + build", "Bench (OTA)", "Slot + push".

Bottom band, right half, labelled "WHAT SHIPS": four tiles from left to right: "1.x LTS" (pale red fill, brick-red padlock #b42318), "Stable 2.x" (pale red fill, brick-red padlock), "Beta 2.x" (pale ochre fill, small ochre clock icon with three marks at 8, 13 and 18 hours, caption "train at 08 · 13 · 18 h"), "Alpha zip" (pale green fill, forest-green outline #2f7d32) directly under the conveyor. Bottom band, left half, labelled "EXTERNAL KNOWLEDGE": five small grey round badges: "OpenTherm matrix", "Alex Wijn SAT 5.x", "OpenTherm spec", "toolchains", "telemetry". The circuit boards on the workbench carry no name or lettering.

Connectors: burnt-orange lines only from people (decisions): two thick ones from "Maintainer", down to "DM" and straight down to the flame, and two double-headed ones from "SAT designer" to "#dev-sat-mqtt" and "#alpha-testing"; thin dashed grey lines from "End users" to "Tweakers", "GitHub" and "Discord support", and a double-headed dashed grey line between "Alpha testers" and "#alpha-testing"; one double-headed solid grey line between the flame and the filing cabinet; petrol-blue lines between agents (work): from the flame to each hexagon, from the flame to the conveyor, and double-headed between "Bench (OTA)" and the workbench; dashed petrol-blue lines for read-only monitoring from "Tweakers" and "Discord support" to the flame, a thin green return arrow from the flame to "Discord support" (announcements, and replies after a go-ahead), a dashed cobalt line between the flame and "Comms session", double-headed petrol-blue arrows between the flame and "GitHub", "#alpha-testing", "#dev-sat-mqtt", "DM", a thick forest-green arrow from "Slot + push" to "Alpha zip", and a thin dashed green line from "Alpha zip" up the right edge to "#alpha-testing".
Typography: Archivo for headings, Source Sans for labels, JetBrains Mono for small code labels. Palette: background #f4f6f7, cards #ffffff, text #151a1f, orange #c2410c, petrol #0e7490, cobalt #1d4ed8, ochre #a15c00, green #2f7d32, brick red #b42318.
```

**Zonder tekst (route A):** gebruik dezelfde prompt, vervang elk label tussen aanhalingstekens door "an empty label plate", en voeg toe: `No text anywhere, no letters, no numbers; leave clean empty label plates for overlay.`

**Kort (generators met een korte promptlimiet):**

```text
Light off-white tech infographic, 16:9: a vivid cobalt-to-cyan pilot flame in a round pale-blue burner at the centre ringed by four small petrol-blue hexagons; a logbook card with a dashed outline directly below it; a small cobalt-outlined card lower left of the flame joined to it by a dashed cobalt line; a workbench with two circuit boards lower right; peach person cards with burnt-orange outlines across the top; dashed channel tiles below them; a white filing cabinet on the left with a small grey vault door over two of its drawers; a vertical conveyor of white stations with ochre shield checkpoints on the right; five small grey round badges bottom left and four output tiles bottom right, two with brick-red padlocks, one with a clock showing three marked departure times, one pale green; thin orange, petrol and green connector lines; flat vector, white cards, soft shadows, calm, precise, generous negative space.
```

**Negatief (waar ondersteund):**

```text
dark background, night mode, photorealism, 3D render, people's faces, brand logos, watermark, lens flare, neon, heavy gradients, clutter, tiny unreadable text, random numbers, gibberish lettering, extra glowing elements besides the central flame, product names or model numbers printed on circuit boards, launch banners, price tags, shop or sale signs, calendar dates, user IDs, numbered ledger entries
```

### 3.7 Nog niet op de render

De prompts vragen op drie punten meer dan de referentieplaat (`plate_a.py`, render van 2026-12-21) laat zien. De prompt is daar leidend. Bij route A teken je die punten zelf bij of laat je ze weg.

- **Kluisdeur.** De laden "SAT register" en "Open questions" zijn op de render gewone witte laden met een logboek- en een kaartjesicoon. Alleen hun ondertitels ("private submodule · record first", "private queue with status") zeggen dat ze privé zijn. De grijze kluisdeur met draaiknop staat er nog niet op.
- **Enveloppen bij de comms-sessie.** De kaart "Comms session" heeft op de render een spraakwolk-icoon in kobalt, geen envelop. Ook de kleine enveloppen voor de meldingen ontbreken.
- **Beta-klok.** "Beta 2.x" heeft op de render een gewone klok. De gemarkeerde dagboog van 07:00 tot 22:00 en de drie streepjes uit 2.5 ontbreken. De treintijden staan er alleen als tekst: "train at 08 · 13 · 18 h".

Daarnaast één inhoudelijke kanttekening, die ook in het bijschrift van plaat A in `agentic-setup-reference-2026-12-21.md` (hoofdstuk 2) staat: de render en de prompt hangen de ring van subagents en de pijl "executes" aan de vlam, terwijl ze bij de ontwikkelsessie horen die de cyclus draait (§5.3). Wie de plaat herziet, zet de ring bij voorkeur om een eigen kaart "Developer sessions" naast de vlam (het blok "Voor de plaat" aan het eind van hoofdstuk 5 noemt de rolnamen otgw-dev, otgw-webui, otgw-docs en otgw-architect) en laat de vlam met een petrol lijn naar die kaart wijzen. Zolang dat niet gebeurt, blijft de compacte tekening toegestaan; de kanttekening hoort dan in het bijschrift.

De blokken "Voor de plaat" in de hoofdstukken 4, 5, 7, 8, 9 en 11 van `agentic-setup-reference-2026-12-21.md` vragen voor plaat A nog meer tekens. Ze zijn optioneel, net als die van 4.7: een kleine grijze kast "NAS" bij de werkbank van de bench-tester, een stempel "verbatim + id + time" bij de DM-tegel, een label "unique id" op de Backlog-lade, een extra schildje voor de push-poort (vijf controles) bij het pushstation, een groene tegel "GitHub Pages" naast de beta, twee dunne uitgaande pijlen "notice to requester" en "SAT summary to Sergeant D", en een gestippelde contour "one workstation" om de vlam en de bench-tester. Het document beschrijft het privékarakter van register en vragen op drie manieren: als slotje op de laden, als gestreepte rand en als kluisje in de onderband. Deze brief kiest één teken, de grijze kluisdeur over de twee laden zonder hangslot, zodat privé niet op een harde stop lijkt. Ook waar het document zegt dat publieke bestanden de entrynummers tonen, blijft de plaat zonder nummers.

---

## 4. Plaat B: BlueFlame Bot, de waakvlam

### 4.1 Boodschap

1. **BlueFlame Bot is één persona met drie bewakingsstralen**: Discord, GitHub en Tweakers. Een alleen-lezen watcher (`discord-watch.py`, sinds 2026-12-05) maakt daarnaast van Discord-berichten gebeurtenissen voor een sessie. De bot is geen apart programma maar de Discord-identiteit van vaste sessies: de coördinator en de comms-sessie (die zelf BlueFlame heet), en daarnaast een ontwikkelsessie in de cyclus die er haar taak- en planmelding mee post (`agentic-setup-reference-2026-12-21.md` §6.1, drie stemmen). De plaat noemt de twee vaste stemmen. Hij leest veel en antwoordt alleen waar dat mag.
2. **Per kanaal gelden andere regels.** Tweakers wordt alleen gelezen. De vier Discord-supportkanalen worden gelezen; een antwoord gaat er sinds 2026-12-16 uit na het GO van de coördinator op de exacte tekst, en in drie ervan post hij ook release-aankondigingen. In #nederlandse-ondersteuning antwoordt hij in het Nederlands, overal elders in het Engels. In #beta-testing staat één post per beta en komen captures en verzoeken van testers binnen. In #alpha-testing, #dev-sat-mqtt, de DM met de maintainer en op GitHub reageert hij op personen. #dev-sat-mqtt krijgt na elke beta en stabiele release één SAT-wijzigingsbericht voor de SAT-ontwerper, en de DM is het standaardkanaal voor vragen aan de maintainer.
3. **De bewaking volgt het werk, niet de klok.** Twee lussen draaien vóór elke nieuwe taak (`/backlog_discord` en de GitHub-sweep). De derde, `/check_otgw_issues`, wordt met de hand gestart door de coördinator, die triageert en overdraagt; alleen die lus leest Tweakers. De watcher loopt alleen zolang een sessie hem draaiend houdt, hoogstens 30 minuten per keer.
4. **Alles wat binnenkomt, eindigt als iets controleerbaars**: een antwoord met mention, een backlog-taak, een genummerde registerentry, een triagelijst die wordt overgedragen, een vraag aan de maintainer, of een zip met notes en meldingen: aan testers, aan de aanvragers van wat verscheen en aan Sergeant D.

### 4.2 Formaat en raster

Liggend **16:9** (wireframe: viewBox 1920 × 1080). De vlam staat in het midden van het middenvlak (x 50 %, y 44 %) en is het enige element met een gloed. Drie stralen waaieren uit naar drie "buitenposten": Discord links (groot, want daar gebeurt het meeste), GitHub rechtsboven, Tweakers rechtsonder. Bovenaan ligt een band met de drie bewakingslussen. Onder het middenvlak ligt eerst een rail met wat de bot oplevert, en helemaal onderaan het fundament met de techniek.

| Band of paneel | x | y |
|---|---|---|
| Titelregel met legenda | 0-100 % | 0-6 % |
| WATCH LOOPS, vier kaarten (drie lussen en de watcher) | 2-98 % | 7-15 % |
| DISCORD, zeven deuren | 2-33 % | 17-71 % |
| Vlam met zeven schilden en drie stralen | 34-66 % | 22-66 % |
| GITHUB, drie tegels | 67-98 % | 17-43 % |
| TWEAKERS, één tegel | 67-98 % | 46-65 % |
| WHAT IT PRODUCES, zes tegels | 2-97 % | 73-87 % |
| FOUNDATION, drie balken | 2-98 % | 89-98 % |

```
 ┌─────────────────────────────────────────────────────────────────────────────┐
 │ BlueFlame Bot: the pilot flame          legend: monitoring · read and reply │
 │                              · read only · to the maintainer · ships · rule │
 │ WATCH LOOPS                                                                 │
 │ [⟳ /backlog_discord ⧗][⟳ GitHub sweep][⟳ /check_otgw_issues ⧗][disc.-watch]│
 │   step 0, every task    step 0b         by hand, coordinator    read only   │
 ├────────────────────────┬───────────────────────┬────────────────────────────┤
 │ DISCORD                │      (English,        │ GITHUB  (maintainer acct)  │
 │  #alpha-testing    ⇄   │     answer first)     │  ⇄ Issues                  │
 │  #dev-sat-mqtt     ⇄   │ (One token) (OTGW32 ok│  ⇄ Pull requests           │
 │  DM with maintainer ⇄  │   holder)     quiet)  │  → Releases                │
 │ ┄#beta-testing     ⇠→  │ (GO) ( flame ) (24 h) ├────────────────────────────┤
 │ ┄#devs-esp-firmw.  ⇠→  │ (Testers)   (Record   │ TWEAKERS  (RSS, read only) │
 │ ┄#english-support  ⇠→  │  advise)     first)   │  ⇠ Forum topic             │
 │ ┄#nederlandse-     ⇠→  │     BlueFlame Bot     │    Dutch → English summary │
 │   ondersteuning        │ voice of coordinator  │                            │
 │                        │ and BlueFlame comms s.│                            │
 ├────────────────────────┴───────────┬───────────┴────────────────────────────┤
 │ WHAT IT PRODUCES                   │ (one line down from the flame)         │
 │ [Reply][Backlog task][Register entry][Triage list][Question to maintainer]  │
 │                                                     [Zip, notes, notices]   │
 │ FOUNDATION                                                                  │
 │ [discord-mcp · :8085 · supervisor · scheduled task] [watermarks]            │
 │ [gh as maintainer · RSS · build webhook · bot REST]                         │
 └─────────────────────────────────────────────────────────────────────────────┘
   ⇄ read and reply    ⇠ read only (dashed)    → ships (green)    ┄ dashed frame
```

### 4.3 Knopen

**De vlam.** Blauwe vlam met witte kern in een ronde lichtblauwe brander met kobaltrand, label "BlueFlame Bot", ondertitel "voice of the coordinator and the BlueFlame comms session". Om de brander zeven oker schilden met elk een regel (zie 4.4).

**Buitenpost Discord (links).** Een wit paneel met de kop "DISCORD" en de ondertitel "through discord-mcp (and bot REST) · posts as BlueFlame Bot". Daarin zeven deuren onder elkaar, elk een kanaal. De drie bovenste hebben een dichte petrol rand: daar leest en antwoordt de bot. De vier onderste hebben een gestippelde grijze rand: daar gaat een antwoord pas uit na het GO van de coördinator.

| Deur | Rand | Pijl | Ondertitel op de plaat |
|---|---|---|---|
| #alpha-testing | dicht | twee punten, petrol | builds · reports · SAT questions · testers |
| #dev-sat-mqtt | dicht | twee punten, petrol | backlog commands · SAT rounds · SAT post per beta |
| DM with maintainer | dicht | twee punten, oranje | default · one question per message, with advice |
| #beta-testing | gestippeld | stippelpijl naar de vlam, plus dunne groene pijl terug | read · one post per beta · replies after GO |
| #devs-esp-firmware | gestippeld | stippelpijl naar de vlam, plus dunne groene pijl terug | read · replies after GO |
| #english-support | gestippeld | stippelpijl naar de vlam, plus dunne groene pijl terug | read · release post (EN) · replies after GO |
| #nederlandse-ondersteuning | gestippeld | stippelpijl naar de vlam, plus dunne groene pijl terug | read · release post (NL) · replies in Dutch after GO |

De dunne groene pijl terug staat voor twee dingen tegelijk: de aankondiging (één post per beta in #beta-testing, een stabiele release in de twee ondersteuningskanalen) en de antwoorden die de comms-sessie er post nadat de coördinator de exacte tekst heeft goedgekeurd. Bij #devs-esp-firmware staat hij alleen voor antwoorden; een voorbeeld daarvan is niet gevonden. In #nederlandse-ondersteuning zijn die antwoorden altijd Nederlands (maintainer, 2026-11-21); dat is de enige uitzondering op het schild "English, answer first". In #beta-testing komen ook captures en verzoeken van testers binnen. De deur #dev-sat-mqtt draagt "SAT post per beta": na elke beta zet de comms-sessie daar één bericht voor de SAT-ontwerper met wat er in SAT veranderde (na een stabiele release ook; het label noemt alleen het gewone ritme). De DM-deur draagt "default": vragen aan de maintainer gaan standaard per DM, interactief alleen per batch als hij daarom vraagt. Geen van de twee lussen die vóór elke taak draaien leest deze vier kanalen; de met de hand gestarte `/check_otgw_issues` doet dat, en de watcher volgt de support- en betakanalen.

**Buitenpost GitHub (rechtsboven).** Kop "GITHUB", ondertitel "through gh · under the maintainer account": de bot heeft op GitHub geen eigen identiteit. Drie tegels:

| Tegel | Rand | Pijl | Ondertitel op de plaat |
|---|---|---|---|
| Issues | petrol | twee punten | read · ask for captures · answer questions |
| Pull requests | petrol | twee punten | review as comment · merge after yes |
| Releases | groen | alleen uit, groen | beta prerelease (draft first) · updates GitHub Pages |

**Buitenpost Tweakers (rechtsonder).** Kop "TWEAKERS", ondertitel "forum topic via RSS · read only". Eén gestippelde forumtegel "Forum topic" met de ondertitel "Dutch posts → English summary · keyword filter", een regel in codeletter met de publieke hostnaam van het forum en "RSS", en alleen een stippelpijl naar de vlam toe. Er is geen pijl terug: een manier om op Tweakers te posten bestaat niet.

**Lusband (boven).** Vier witte kaarten met kobaltrand: drie lussen, elk met een ronde luspijl, en rechts de watcher met RSS-boogjes. Een zandloper rechtsboven in de kaart betekent: deze lus heeft een watermerk en stopt vroeg als dat vers is.

| Lus | Zandloper | Regel 1 op de plaat | Regel 2 op de plaat (kobalt) |
|---|---|---|---|
| `/backlog_discord` | ja | early exit under 5 min · unanswered sweep always runs | step 0, before every new task |
| GitHub sweep | nee | open issues and PRs · dedupe on URL | step 0b, before every new task |
| `/check_otgw_issues` | ja | early exit when all three sources < 2 h | by hand, by the coordinator: triage and hand over |
| `discord-watch.py` (watcher, geen lus) | nee | read-only watcher · one line per human message | while a Monitor runs, 30 min at most |

`/check_otgw_issues` wordt met de hand gestart; geen skill roept het aan en er is geen planner. Het antwoordt zelf niet: het triageert en draagt over: taken naar `otgw-architect`, antwoorden naar de comms-sessie, fixes naar een ontwikkellane.

**Uitvoerrail "WHAT IT PRODUCES" (onder het middenvlak).** Vanuit de naam onder de vlam zakt één rechte petrol lijn naar een horizontale rail die zich over zes tegels verdeelt:

| Tegel | Kleur | Ondertitel op de plaat |
|---|---|---|
| Reply | wit, petrol rand | with a real `<@ID>` mention |
| Backlog task | wit, petrol rand | bug · github · needs-maintainer-ok |
| Register entry | wit, petrol rand | private · SAT decision before the build |
| Triage list | wit, petrol rand | to architect, comms and dev lanes |
| Question to maintainer | perzik, oranje rand, oranje pijl | DM: options + advice |
| Zip, notes, notices | zachtgroen, groene rand, groene pijl | to testers, requesters, Sergeant D |

`<@ID>` is hier een letterlijke placeholder; zet nooit een echt gebruikers-ID op de plaat. De groene tegel bundelt wat de bot naar buiten stuurt: de alpha-zip met verslag voor de testers (na het OK van de bench), de release-notes, na elke release één korte melding per aanvrager op de plek waar die het vroeg, en het SAT-wijzigingsbericht aan Sergeant D in #dev-sat-mqtt. De comms-sessie (BlueFlame) is eigenaar van de laatste twee. De tegel "Register entry" verwijst naar het privé-register: toon geen entrynummer en geen inhoud.

**Fundament "FOUNDATION" (helemaal onderaan).** Drie smalle witte balken met grijze rand en tekst in codeletter:

| Balk | Tekst op de plaat | Betekenis |
|---|---|---|
| links | discord-mcp (Java) · :8085 · supervisor · scheduled task | het lokale proces dat het bottoken vasthoudt, met zijn bewaker |
| midden | watermarks: *_last_checked.txt · watcher cursors | waar de lussen en de watcher onthouden tot waar ze gelezen hebben |
| rechts | gh as maintainer · RSS · build webhook · bot REST | de vier andere paden: GitHub, de Tweakers-feed, de webhook die de zip post (alleen naar #alpha-testing) en de Discord REST API met het bottoken |

Over "bot REST": lezen langs dat pad is aangetoond, posten niet. Teken het daarom als onderdeel van het fundament en niet als een eigen pijl naar een kanaal.

### 4.4 Schilden rond de vlam

| Schild | Plaats t.o.v. de vlam | Regel |
|---|---|---|
| English, answer first | boven | Engels, het antwoord eerst, echte mention; in #nederlandse-ondersteuning Nederlands (staat op de deur, niet op het schild) |
| One token holder | linksboven | één proces houdt het bottoken vast |
| Coordinator gives GO | links | een publiek antwoord gaat pas uit als de coördinator de exacte tekst goedkeurt (2026-12-16) |
| SAT question: 24 h limit | rechts | na 24 uur zonder antwoord van de SAT-ontwerper beslist de maintainer of ons eigen advies; zijn latere antwoord wint (2026-12-17) |
| OTGW32 ok, quiet launch | rechtsboven | OTGW32 mag publiek genoemd worden; geen verkoopdatum, prijs of winkel, en geen Discord-aankondiging van de hardwarelancering |
| Testers advise | linksonder | testers geven input, beslissen niet; een verzoek wordt een taak met `needs-maintainer-ok` |
| Record first | rechtsonder | een besluit van de SAT-ontwerper wordt eerst vastgelegd (in het privé-register), dan uitgevoerd |

### 4.5 Verbindingen en legenda

| Van | Naar | Lijn | Betekenis |
|---|---|---|---|
| Vlam | Discord, GitHub, Tweakers | drie brede doorschijnende lichtblauwe bundels, elk met een dikkere lichtblauwe lijn als kern | bewaken |
| #alpha-testing, #dev-sat-mqtt | Vlam | petrol, twee punten | lezen en antwoorden |
| DM with maintainer | Vlam | oranje, twee punten | vraag aan en besluit van de maintainer |
| De vier gestippelde Discord-deuren | Vlam | petrol stippelpijl | lezen, via `/check_otgw_issues` en de watcher |
| Vlam | de vier gestippelde Discord-deuren | dun groen | antwoorden na het GO; in drie ervan ook aankondigingen |
| Issues, Pull requests | Vlam | petrol, twee punten | lezen en antwoorden, onder het maintainer-account |
| Vlam | Releases | groen | beta-prerelease gaat naar buiten |
| Forum topic | Vlam | petrol stippelpijl | alleen lezen |
| Vlam | de zes uitvoertegels | petrol rail; oranje pijl bij de vraag aan de maintainer, groene pijl bij "Zip, notes, notices" | wat de bot oplevert |

De legenda staat rechtsboven op de titelregel, in zes tekens: "monitoring" (brede lichtblauwe lijn), "read and reply" (petrol pijl met twee punten), "read only" (petrol stippelpijl), "to the maintainer" (oranje pijl), "ships" (groene pijl), "ground rule" (oker schild).

### 4.6 Prompts voor plaat B

**Scènebeschrijving (wat de kijker ziet, van linksboven naar rechtsonder).** Linksboven staat in vette inktzwarte letters de titel "BlueFlame Bot: the pilot flame", met rechts op dezelfde regel een legenda van zes tekens: een brede lichtblauwe lijn, een petrol pijl met twee punten, een stippelpijl, een oranje pijl, een groene pijl en een oker schildje. Daaronder liggen vier witte kaarten met een kobaltblauwe rand naast elkaar: drie met een ronde luspijl, waarvan de eerste en de derde een klein zandlopertje dragen, en rechts een met RSS-boogjes, de watcher die alleen leest. In het midden van de plaat brandt de waakvlam, kobalt aan de voet en cyaan in de punt, met een witte druppel als kern, in een ronde lichtblauwe brander met een zachte halo. Uit de brander waaieren drie doorschijnende lichtblauwe bundels als het licht van een vuurtoren: een brede naar links, een naar rechtsboven en een naar rechtsonder. Zeven oker schildjes zweven als wachters rond de vlam, elk met twee of drie woorden. De linkerbundel valt op een hoog wit paneel met zeven deuren onder elkaar: de bovenste drie hebben een dichte rand en een pijl met twee punten, die van de DM in oranje; de onderste vier zijn gestippeld, met een stippelpijl naar de vlam en een dunne groene pijl terug. Rechtsboven vangt een paneel met drie tegels het licht, de onderste groen omrand omdat daar iets naar buiten gaat; rechtsonder ligt één gestippelde forumtegel waar alleen een pijl vandaan komt. Vanuit de naam onder de vlam zakt een rechte petrol lijn naar een rail met zes tegels: vier wit, één perzikkleurig voor de vraag aan de maintainer en één zachtgroen voor de zip, de notes en de meldingen aan testers, aanvragers en Sergeant D. Helemaal onderaan dragen drie smalle witte balken met codeletters het geheel, als de fundering onder een gebouw.

**Volledig (route B):**

```text
A light technical infographic poster, 16:9, titled "BlueFlame Bot: the pilot flame". Off-white background (#f4f6f7), white panels with thin light-grey borders (#d5dce2) and soft shadows, dark ink text (#151a1f), flat vector with slight isometric depth, calm and precise, generous spacing.

Title row: the title at top left; at top right a small legend with six marks: "monitoring" (wide pale-blue line), "read and reply" (double-headed petrol arrow), "read only" (dashed petrol arrow), "to the maintainer" (orange arrow), "ships" (green arrow), "ground rule" (ochre shield).

Top band labelled "WATCH LOOPS": four white cards with a cobalt outline, the first three with a circular loop arrow: "/backlog_discord" with a small hourglass and the caption "before every new task"; "GitHub sweep" without an hourglass, caption "before every new task"; "/check_otgw_issues" with a small hourglass and the caption "by hand, by the coordinator"; and a fourth card with RSS arcs instead of a loop arrow, "discord-watch.py", caption "read-only watcher".

Centre: a round burner with a pale blue face (#dbeafe) and a cobalt rim, holding a vivid blue flame (cobalt #1d4ed8 at the base fading to cyan #06b6d4 at the tip) with a white core and a soft blue halo, labelled "BlueFlame Bot" with the caption "voice of the coordinator and the BlueFlame comms session". Seven small ochre shields (#a15c00) surround the burner: "English, answer first" above, "One token holder" upper left, "Coordinator gives GO" left, "SAT question: 24 h limit" right, "OTGW32 ok, quiet launch" upper right, "Testers advise" lower left, "Record first" lower right. Three translucent pale-blue beams fan out from the flame like a lighthouse, one to the left, one to the upper right, one to the lower right.

Left beam reaches a tall white panel labelled "DISCORD" with seven doors in a column. The top three have a solid petrol outline (#0e7490) and a double-headed arrow to the flame: "#alpha-testing", "#dev-sat-mqtt" with the caption "SAT post per beta", and "DM with maintainer" with the caption "default", whose arrow is burnt orange (#c2410c). The lower four have a dashed grey outline and a dashed petrol arrow pointing to the flame: "#beta-testing" (caption "one post per beta"), "#devs-esp-firmware" (caption "replies after GO"), "#english-support", "#nederlandse-ondersteuning" (caption "replies in Dutch after GO"). All four also have a thin forest-green arrow (#2f7d32) pointing back to the door, for announcements and approved replies.

Upper-right beam reaches a white panel labelled "GITHUB" with the caption "under the maintainer account" and three tiles: "Issues" and "Pull requests" with double-headed petrol arrows, "Releases" with a green outline and a single green outgoing arrow.

Lower-right beam reaches a white panel labelled "TWEAKERS" with the caption "RSS, read only": one dashed forum tile with RSS arcs, "Forum topic", caption "Dutch posts, English summary", and one dashed arrow pointing from the tile to the flame, no arrow back.

Below the centre, a band labelled "WHAT IT PRODUCES": one straight petrol line drops from the flame to a horizontal rail feeding six tiles: "Reply", "Backlog task", "Register entry" with the caption "private", "Triage list" (white with petrol outlines), "Question to maintainer" (pale peach fill #fde7d9, orange outline, orange arrow), "Zip, notes, notices" with the caption "to testers, requesters, Sergeant D" (pale green fill #e3f1e4, green outline, green arrow). No hardware is drawn on this plate.

Bottom band labelled "FOUNDATION": three thin white bars with grey outlines and monospace text: "discord-mcp (Java) · :8085 · supervisor · scheduled task", "watermarks", "gh as maintainer · RSS · build webhook · bot REST".

Typography: Archivo for headings, Source Sans for labels, JetBrains Mono for commands and the foundation bars. Only the flame glows. Palette: background #f4f6f7, cards #ffffff, text #151a1f, orange #c2410c, petrol #0e7490, cobalt #1d4ed8, ochre #a15c00, green #2f7d32.
```

**Zonder tekst (route A):** gebruik dezelfde prompt, vervang elk label tussen aanhalingstekens door "an empty label plate", en voeg toe: `No text anywhere, no letters, no numbers; leave clean empty label plates for overlay.`

**Kort:**

```text
Light off-white infographic, 16:9: a vivid cobalt-to-cyan pilot flame with a white core in a round pale-blue burner at the centre, seven small ochre shields around it, three translucent pale-blue lighthouse beams reaching a tall white panel with seven doors on the left (top three solid with double-headed arrows, lower four dashed with dashed arrows toward the flame and thin green arrows back), a panel with three tiles upper right and a single dashed forum tile with RSS arcs lower right; four white cards across the top, three with loop arrows of which two with a small hourglass, one with RSS arcs; below the flame a rail of six output tiles, one peach and one pale green; three thin white foundation bars along the bottom; flat vector, white cards, soft shadows, precise, calm.
```

Negatief: zoals bij plaat A.

### 4.7 Nog niet op de render

Het blok "Voor de plaat" aan het eind van hoofdstuk 6 van `agentic-setup-reference-2026-12-21.md` (na §6.11) vraagt een aantal tekens die nog niet op de referentieplaat staan. Ze zijn optioneel voor een volgende versie. Voeg ze alleen toe als de plaat er rustig bij blijft; met de zeven schilden die er nu staan is het middenvlak vol, kies dan liever stempels op de plek waar de regel geldt.

- Een klein Nederlands vlaggetje bij de deur #nederlandse-ondersteuning (antwoorden altijd in het Nederlands).
- Twee kleine groene enveloppen die na een release vertrekken, één naar de aanvragers en één naar de SAT-ontwerper bij #dev-sat-mqtt. Het document laat ze uit de vlam vertrekken; op deze plaat liggen ze het rustigst op de tegel "Zip, notes, notices".
- Een klein grijs kluisdeurtje "private register" bij de SAT-dialoog; op deze plaat is dat de tegel "Register entry", hetzelfde teken als op de kennislade van plaat A.
- Een dagklok met het venster 07:00 tot 22:00 en drie treintijden (08, 13 en 18 uur), bij de tegel "Releases" (de beta-prerelease).
- Een klein weegschaaltje "24 MB" bij de captures die in #beta-testing binnenkomen (de capturetool pakt een upload onder 24 MB in).
- Twee extra spelregels als oker stempel: "status = git rev-parse" (een statusbericht citeert de echte uitvoer) en "verbatim + id + time" (tijden en getallen van de maintainer of de SAT-ontwerper alleen letterlijk, met bericht-id; op de plaat zelf nooit een echt id). Het schild "OTGW32 ok, quiet launch" staat er al.
- Een vinkje "reboot tested" op de fundamentbalk van discord-mcp: de supervisor kwam na twee echte reboots zonder hulp op.

Twee eigen wensen van deze brief, die het document niet als plaatwens noemt maar wel beschrijft:

- Twee kleine petrol sessiefiguren achter de vlam met het label "coordinator · BlueFlame comms", om de twee vaste stemmen zichtbaar te maken (§6.1).
- Een dun rood gestippeld randje om de deur #beta-testing met het label "no rule for orders": de comms-sessie en de watcher volgen het kanaal nu, maar een regel voor een opdracht van de maintainer daar ontbreekt (spanning S6.8, deels opgelost).

---

## 5. Plaat C: van taak tot tester (banner)

### 5.1 Boodschap

Elke wijziging loopt dezelfde reeks poorten door, en alleen de bench-tester raakt hardware aan.

### 5.2 Formaat en compositie

Breed **3:1** (wireframe niet nodig; de compositie is één lijn). Een horizontale transportband van links naar rechts met elf stations. Petrol stations zijn werk van agents, oker schilden zijn poorten, het oranje station is de mens, groen is publicatie.

De nummering van plaat C is niet die van de stations 1-11 in `agentic-setup-reference-2026-12-21.md` §7.2. Plaat C tekent het OK van de SAT-ontwerper, in het document een weigergrond van station 2, als eigen station 3. Het verslag en de ledger (station 11 van het document) laat ze weg. Noem bij een verwijzing naar het document daarom de stationsnaam, niet het nummer.

| # | Station | Kleur | Poort die kan weigeren |
|---|---|---|---|
| 1 | Backlog-taak | petrol | geen taak, geen werk (conventie; een hook blokkeert directe edits van taakbestanden) |
| 2 | Plan + zelfreview | petrol | advisor of Opus-review |
| 3 | SAT? → OK van de SAT-ontwerper | oranje | geen bouw zonder zijn OK bij regelgedrag, hoogstens 24 uur wachten |
| 4 | Code rood → groen | petrol | oude code faalt, fix slaagt |
| 5 | Review naar risicoklasse | petrol | A: Opus en een tweede lezer, B: Sonnet, C: geen; reviewers moeten weerleggen |
| 6 | evaluate · tests | oker | geen nieuwe FAIL |
| 7 | Bump + commit-hooks | oker | firmwarewijziging zonder prerelease-bump, `TASK-NNN` zonder gestaged taakbestand, losse submodulepointer, schending van een ADR-regel |
| 8 | Tweede lezing + build esp32-combo | oker | één build tegelijk op de machine, hoogstens 6 compilerjobs; de tweede lezing zelf is conventie |
| 9 | Bench via OTA | oker | bench-tester flasht en test |
| 10 | Push `dev` | oker | pre-push-hook met vijf controles; pas na het OK van de bench en een slot van de coördinator |
| 11 | Post alpha-zip | groen | githash ≠ HEAD, vuile `src/`, tag al gepubliceerd of niet nieuwer, zip groter dan 10 MB |

Boven de band, op afstand: "Beta 2.x" met een klokje (train at 08 · 13 · 18 h; staand mandaat, geen hangslot) en met een steenrood hangslot "Stable 2.x" en "1.x LTS" (`otgw-1.x.x` naar `main`).

### 5.3 Scènebeschrijving en prompt

**Scènebeschrijving (van links naar rechts).** Over de volle breedte van een gebroken witte strook loopt één transportband, dun en strak getekend, van de linkerrand naar de rechterrand. Helemaal links ligt het eerste witte station met een petrol rand, een kanbanbordje: de taak waarmee alles begint. Daarna volgen de stations elkaar op als kralen aan een snoer; het derde valt op door zijn perzikkleurige vlak en oranje rand, want daar beslist een mens. Voorbij het midden staan vijf stations met een oker rand en een schildje op een rij, als poortjes waar de band doorheen moet. Bij het negende station staat een kleine werkbank met twee printplaatjes en een WiFi-boog: de enige plek waar hardware in beeld is. Rechts eindigt de band in een zachtgroen station, waar een pakje de strook naar rechts verlaat. Hoog boven de band, met duidelijke afstand, hangen drie tegels: één met een klokje waarop 08:00, 13:00 en 18:00 zijn gemarkeerd en twee met een steenrood hangslot.

```text
A wide 3:1 light infographic banner: a horizontal conveyor belt from left to right on an off-white background (#f4f6f7) with eleven stations as rounded white chips, in this order: "Task", "Plan + review", "SAT designer OK", "Red to green", "Review by class", "Gates", "Bump + hooks", "Read + build", "Bench (OTA)", "Push dev", "Post zip". Stations 1, 2, 4 and 5 have a petrol-blue outline (#0e7490) for agent work; stations 6 to 10 have an ochre outline and a small ochre shield (#a15c00) for gates; station 3 has a pale peach fill (#fde7d9) and a burnt-orange outline (#c2410c) for a human approval; station 11 has a pale green fill (#e3f1e4) and a forest-green outline (#2f7d32), with a small package leaving to the right. A small workbench with two circuit boards and a WiFi arc stands at station 9, the only hardware in the picture. Above the belt, at a distance, three tiles: "Beta 2.x" with a small ochre clock with three marked departure times and the caption "train at 08 · 13 · 18 h", "Stable 2.x" and "1.x LTS" with brick-red padlocks (#b42318). The circuit boards carry no name or lettering. Flat vector, precise thin lines, calm editorial style, labels short and legible.
```

---

## 6. Labelsets

De platen gebruiken de Engelse kolom (alle diagrammen zijn Engels). De Nederlandse kolom is alleen een vertaalhulp voor wie de plaat toelicht.

### 6.1 Plaat A

| Knoop | Nederlands | English |
|---|---|---|
| Titelregel | OTGW agentic werkplaats · architectuuroverzicht · plaat A · peildatum 2026-12-21 | OTGW agentic workshop · architecture overview · plate A · as of 2026-12-21 |
| Zonelabels | MENSEN · KANALEN · AGENTLAAG · KENNIS EN REGELS · PIJPLIJN EN POORTEN · EXTERNE KENNISBRONNEN · NAAR BUITEN | PEOPLE · CHANNELS · AGENT LAYER · KNOWLEDGE & RULES · PIPELINE & GATES · EXTERNAL KNOWLEDGE · WHAT SHIPS |
| Rollen | Eindgebruikers · Maintainer · SAT-ontwerper · Alpha-testers | End users · Maintainer · SAT designer · Alpha testers |
| Kanalen | Tweakers-topic · GitHub · Discord-support · DM met maintainer · #dev-sat-mqtt · #alpha-testing | Tweakers topic · GitHub · Discord support · DM with maintainer · #dev-sat-mqtt · #alpha-testing |
| Hart | BlueFlame Bot · coördinator en comms-sessie | BlueFlame Bot · coordinator and comms session |
| Subagents | Sonnet · Opus · Advisor · Review naar risico | Sonnet · Opus · Advisor · Review by risk class |
| Ondertitels subagents | implementatie / weerlegt klasse A / zelfreview van het plan / A Opus · B Sonnet · C geen | implementation / refutes class A / plan self-review / A Opus · B Sonnet · C none |
| Skillchips | /implement-next-task · /backlog_discord · /check_otgw_issues · /dl-remote-telemetry / /beta-release-2x · /release-2x · /update-docs-2x · /analyze-capture | (gelijk) |
| Ondertitels rollen | meldingen en vragen · scope, prioriteit, vrijgave · beslist SAT-gedrag · wacht hoogstens 24 uur · flashen, captures, geen beslismacht | reports and questions · scope, priority, release · decides SAT behaviour · 24-hour limit · flash, capture, no decisions |
| Ondertitels kanalen | RSS · alleen lezen / issues · PR's · releases · Pages / 4 kanalen · lezen · antwoord na GO / één vraag per bericht / backlog-commando's · SAT-post / builds · verslagen · SAT | RSS · read only / issues · PRs · releases · Pages / 4 channels · read · replies after GO / one question per message / backlog commands · SAT post / builds · reports · SAT |
| Overige kaarten | Comms-sessie · Andere agents · Build-ledger · Bench-tester | Comms session · Other agents · Build ledger · Bench tester |
| Ondertitels overige kaarten | BlueFlame · post na GO / Codex · Copilot · CI-Claude / één bestand per build · het enige bewijs / flasht en test als enige | BlueFlame · posts after GO / Codex · Copilot · CI Claude / one file per build · the only evidence / the only one that flashes |
| Kennis | Regels · ADR's + ADR-kit · C4-kaart · SAT-beslisregister · Open vragen · Backlog · OpenWolf · Codegraaf | Rules · ADRs + ADR kit · C4 map · SAT register · Open questions · Backlog · OpenWolf · Code graph |
| Pijplijn | Taak · Plan + review · Rood → groen · Review naar klasse · Poorten · Bump + hooks · Lezing + build · Bench (OTA) · Slot + push | Task · Plan + review · Red to green · Review by class · Gates · Bump + hooks · Read + build · Bench (OTA) · Slot + push |
| Ondertitels kennis | CLAUDE.md · AGENTS.md · rules/ / 337 besluiten · 10 binding / welk component bezit welke code / privé submodule · eerst vastleggen / privé wachtrij met status / 1.237 actieve taken · elke wijziging begint hier / do-not-repeat · cerebrum · buglog / codegraaf van src/ | CLAUDE.md · AGENTS.md · rules/ / 337 decisions · 10 binding / which component owns which code / private submodule · record first / private queue with status / 1,237 active tasks · every change starts here / do-not-repeat · cerebrum · buglog / code graph of src/ |
| Externe kennis | OpenTherm-matrix · Alex Wijn SAT 5.x · OpenTherm-spec · toolchains · telemetry | OpenTherm matrix · Alex Wijn SAT 5.x · OpenTherm spec · toolchains · telemetry |
| Naar buiten | 1.x LTS · Stabiel 2.x · Beta 2.x · Alpha-zip | 1.x LTS · Stable 2.x · Beta 2.x · Alpha zip |
| Ondertitels naar buiten | otgw-1.x.x → main / release/2.x · na go / trein om 08 · 13 · 18 u / per getest taakresultaat | otgw-1.x.x → main / release/2.x · after go / train at 08 · 13 · 18 h / per tested task |
| Legenda | besluit van een mens · werk tussen agents · alleen lezen · naar buiten · poort · harde stop | human decision · work between agents · read only · ships · gate · hard stop |
| Lijnlabels | opdrachten in de sessie / leest regels · schrijft register en notes / voert uit / naar testers | instructions in the session / reads rules · writes register and notes / executes / to testers |

De referentieplaat gebruikt voor de pijplijn de langere labels uit 3.3 ("Second read · build · lock") en voor de kennis "Backlog.md" en "graphify"; beide varianten zijn juist. De prompt van route B kort twee kanaallabels in tot "Tweakers (RSS)" en "DM". Ook dat mag, want de ondertitels zeggen hetzelfde. De titelregel van de referentieplaten draagt de peildatum ("as of 2026-12-21"); neem die alleen over als de plaat bij deze versie van het document hoort.

### 6.2 Plaat B

| Knoop | Nederlands | English |
|---|---|---|
| Titelregel | BlueFlame Bot: de waakvlam · bewaking en reactie per kanaal · plaat B · peildatum 2026-12-21 | BlueFlame Bot: the pilot flame · monitoring and replies per channel · plate B · as of 2026-12-21 |
| Zonelabels | BEWAKINGSLUSSEN · DISCORD · GITHUB · TWEAKERS · WAT HIJ OPLEVERT · FUNDAMENT | WATCH LOOPS · DISCORD · GITHUB · TWEAKERS · WHAT IT PRODUCES · FOUNDATION |
| Hart | BlueFlame Bot · stem van coördinator en comms-sessie BlueFlame | BlueFlame Bot · voice of the coordinator and the BlueFlame comms session |
| Lussen en watcher | /backlog_discord · GitHub-sweep · /check_otgw_issues · discord-watch.py | /backlog_discord · GitHub sweep · /check_otgw_issues · discord-watch.py |
| Lusregels (regel 1) | vroege stop bij < 5 min · onbeantwoord-sweep draait altijd / open issues en PR's · ontdubbelen op URL / vroege stop als alle drie bronnen < 2 uur / alleen lezen · één regel per menselijk bericht | early exit under 5 min · unanswered sweep always runs / open issues and PRs · dedupe on URL / early exit when all three sources < 2 h / read-only watcher · one line per human message |
| Lus-ondertitels (regel 2) | stap 0, vóór elke nieuwe taak · stap 0b, vóór elke nieuwe taak · met de hand, door de coördinator: triage en overdracht · zolang een Monitor loopt, hoogstens 30 min | step 0, before every new task · step 0b, before every new task · by hand, by the coordinator: triage and hand over · while a Monitor runs, 30 min at most |
| Discord, paneelondertitel | via discord-mcp (en bot-REST) · posts als BlueFlame Bot | through discord-mcp (and bot REST) · posts as BlueFlame Bot |
| Discord, lezen en antwoorden | #alpha-testing · #dev-sat-mqtt · DM met maintainer | #alpha-testing · #dev-sat-mqtt · DM with maintainer |
| Ondertitels werkkanalen | builds · verslagen · SAT-vragen · testers / backlog-commando's · SAT-rondes · SAT-post per beta / standaard · één vraag per bericht, met advies | builds · reports · SAT questions · testers / backlog commands · SAT rounds · SAT post per beta / default · one question per message, with advice |
| Discord, antwoord na GO | #beta-testing · #devs-esp-firmware · #english-support · #nederlandse-ondersteuning | #beta-testing · #devs-esp-firmware · #english-support · #nederlandse-ondersteuning |
| Ondertitels antwoord na GO | gelezen · aankondiging per beta · antwoord na GO / gelezen · antwoord na GO / gelezen · release-post (EN) · antwoord na GO / gelezen · release-post (NL) · antwoord in het Nederlands na GO | read · one post per beta · replies after GO / read · replies after GO / read · release post (EN) · replies after GO / read · release post (NL) · replies in Dutch after GO |
| GitHub | Issues · Pull requests · Releases · via gh · onder het maintainer-account | Issues · Pull requests · Releases · through gh · under the maintainer account |
| Tweakers | Forumtopic · forumtopic via RSS · alleen lezen · NL-berichten → EN-samenvatting · keyword-filter | Forum topic · forum topic via RSS · read only · Dutch posts → English summary · keyword filter |
| Schilden | Engels, antwoord eerst · Eén tokenhouder · OTGW32 mag, geen lancering · Testers adviseren · Eerst vastleggen · Coördinator geeft GO · SAT-vraag: max 24 uur | English, answer first · One token holder · OTGW32 ok, quiet launch · Testers advise · Record first · Coordinator gives GO · SAT question: 24 h limit |
| Uitvoer | Antwoord · Backlog-taak · Register-entry · Triagelijst · Vraag aan maintainer · Zip, notes, meldingen | Reply · Backlog task · Register entry · Triage list · Question to maintainer · Zip, notes, notices |
| Ondertitels uitvoer | met echte `<@ID>`-mention / bug · github · needs-maintainer-ok / privé · SAT-besluit vóór de bouw / naar architect, comms en dev-lanes / DM: opties + advies / aan testers, aanvragers, Sergeant D | with a real `<@ID>` mention / bug · github · needs-maintainer-ok / private · SAT decision before the build / to architect, comms and dev lanes / DM: options + advice / to testers, requesters, Sergeant D |
| Fundament | discord-mcp (Java) · :8085 · supervisor · geplande taak / watermerken: *_last_checked.txt · watchercursors / gh als maintainer · RSS · build-webhook · bot-REST | discord-mcp (Java) · :8085 · supervisor · scheduled task / watermarks: *_last_checked.txt · watcher cursors / gh as maintainer · RSS · build webhook · bot REST |
| Legenda | bewaking · lezen en antwoorden · alleen lezen · naar de maintainer · naar buiten · spelregel | monitoring · read and reply · read only · to the maintainer · ships · ground rule |

### 6.3 Plaat C

| Knoop | Nederlands | English |
|---|---|---|
| Stations | Taak · Plan + review · OK SAT-ontwerper · Rood → groen · Review naar klasse · Poorten · Bump + hooks · Lezing + build · Bench (OTA) · Push dev · Post zip | Task · Plan + review · SAT designer OK · Red to green · Review by class · Gates · Bump + hooks · Read + build · Bench (OTA) · Push dev · Post zip |
| Boven de band | Beta 2.x · Stabiel 2.x · 1.x LTS | Beta 2.x · Stable 2.x · 1.x LTS |
| Ondertitel beta | trein om 08 · 13 · 18 u | train at 08 · 13 · 18 h |

---

## 7. Controlelijst voor het resultaat

Loop deze lijst na voordat je een gegenereerde plaat deelt. Elk punt is een inhoudelijke fout die een generator makkelijk maakt. De lijst is op 2026-12-21 tegen de referentieplaten A en B en de overzichtsposter gelegd (stand `dev` @ `d7b640337`); waar een referentieplaat zelf nog afwijkt, staat dat erbij.

**Alle platen**

- [ ] Het thema is licht (gebroken witte achtergrond, witte kaarten, donkere tekst) en alleen de vlam heeft een zachte gloed.
- [ ] Alle tekst op de plaat is Engels, leesbaar en correct gespeld; bij twijfel route A (labels erover).
- [ ] Er staat nergens een Discord-ID (gebruiker, kanaal of bericht), webhook-URL, token of IP-adres van een testunit in beeld. Wat wel mag: de naam van het builddoel (station 8 van plaat C), de publieke hostnaam van het forum en de letterlijke placeholder `<@ID>`.
- [ ] OTGW32 staat hooguit in het schild "OTGW32 ok, quiet launch" op plaat B. De getekende printplaatjes dragen geen naam, en nergens staat een verkoopdatum, prijs, winkel of iets dat op een lanceringsaankondiging lijkt. Het oude schild "No board name" komt niet meer voor.
- [ ] Het SAT-register en de vragenwachtrij zijn als privé getekend ("private submodule", "private queue", grijze kluisdeur zonder steenrood hangslot) en tonen geen entrynummers, aantallen of citaten.
- [ ] "thermo-nova" staat nergens meer; de externe SAT-bron heet "Alex Wijn SAT 5.x" en staat bij de externe kennis, niet bij de regels of de grondwaarheid.
- [ ] De beta-klok zegt "train at 08 · 13 · 18 h"; "08:00/20:00", een slot van 12 uur of "max 1 per 3 h · 07-22 h" als enige tekst komt niet meer voor. "Haiku" en "Review team" staan nergens meer.
- [ ] De peildatum op de titelregel is 2026-12-21 (of ontbreekt); 2026-11-29 komt niet meer voor.
- [ ] Het kader van de overzichtsposter ("43 new tensions on file") staat niet op plaat A, B of C.
- [ ] Geen merklogo's en geen portretten: generieke glyphs en Engelse rolnamen. De enige namen zijn "Sergeant D" (uitvoertegel van plaat B) en "Alex Wijn SAT 5.x" (externe bron).
- [ ] Oranje lijnen beginnen of eindigen altijd bij een mens of bij de DM met de maintainer (op plaat B ook bij de tegel "Question to maintainer"). Geen oranje lijn tussen twee agents.

**Plaat A**

- [ ] De vlam heet "BlueFlame Bot" met de ondertitel "coordinator and comms session", en de kaart "Comms session" hangt met een gestippelde kobaltlijn met twee punten aan de vlam en draagt "BlueFlame · posts after GO" (op de referentieplaat past die ondertitel binnen de kaart).
- [ ] Tweakers heeft alleen een gestippelde leeslijn naar de vlam. Discord-support heeft een gestippelde leeslijn en hooguit een dunne groene terugpijl, nooit de pijl met twee punten van de werkkanalen.
- [ ] GitHub, de DM, #dev-sat-mqtt en #alpha-testing hebben pijlen in beide richtingen.
- [ ] De SAT-ontwerper is verbonden met #alpha-testing en #dev-sat-mqtt, niet met GitHub of Tweakers. Zijn ondertitel is "decides SAT behaviour · 24-hour limit", niet "source of truth for SAT".
- [ ] #dev-sat-mqtt draagt "backlog commands · SAT post".
- [ ] De bench-tester is de enige agent die aan station 8 "Bench via OTA" hangt; de vlam en de subagents raken geen hardware aan. Tekent de generator testunits, dan staan die alleen bij de bench-tester.
- [ ] De pijplijn heeft negen stations in de juiste volgorde; de stations 5 tot en met 9 hebben een oker rand. Station 4 heet "Review by risk class".
- [ ] Er zijn vier zeshoeken: Sonnet, Opus, Advisor en Review by risk class. De kaart "Build ledger" heeft een gestreepte rand en krijgt een pijl van de vlam en een van de bench-tester.
- [ ] "Stable 2.x" en "1.x LTS" dragen een hangslot; "Beta 2.x" heeft een klokje met "train at 08 · 13 · 18 h", geen hangslot.
- [ ] De dikke groene pijl gaat van station 9 naar "Alpha zip", en de groene stippellijn van "Alpha zip" naar #alpha-testing, niet naar GitHub. De beta loopt niet over die pijl.
- [ ] De archiefkast heeft acht laden, waarvan "SAT register" ("private submodule · record first") en "Open questions" ("private queue with status") als privé zijn gemarkeerd. De onderband heeft vijf externe badges: "OpenTherm matrix", "Alex Wijn SAT 5.x", "OpenTherm spec", "toolchains", "telemetry".

**Plaat B**

- [ ] De ondertitel van de vlam noemt beide stemmen: "voice of the coordinator and the BlueFlame comms session".
- [ ] Er zijn drie lussen. `/backlog_discord` en de GitHub-sweep staan op "before every new task"; `/check_otgw_issues` staat op "by hand, by the coordinator", niet op een klok of interval. Alleen de eerste en de derde dragen een zandloper. De vierde kaart, `discord-watch.py`, is een watcher: geen luspijl en "read-only".
- [ ] Discord heeft zeven deuren: drie met een dichte rand en een pijl met twee punten (die van de DM oranje), vier met een gestippelde rand.
- [ ] De vier gestippelde deuren hebben elk een stippelpijl naar de vlam en een dunne groene pijl terug.
- [ ] #beta-testing draagt "one post per beta · replies after GO"; #devs-esp-firmware en #english-support dragen "replies after GO" en #nederlandse-ondersteuning "replies in Dutch after GO".
- [ ] #dev-sat-mqtt draagt "SAT post per beta" en de DM-deur begint met "default".
- [ ] GitHub draagt "under the maintainer account"; "Issues" en "Pull requests" hebben pijlen met twee punten, "Releases" alleen een groene pijl naar buiten.
- [ ] Tweakers heeft alleen een pijl naar de vlam toe, geen pijl terug.
- [ ] Er zijn zeven oker schilden met de juiste tekst: "English, answer first", "One token holder", "OTGW32 ok, quiet launch", "Testers advise", "Record first", "Coordinator gives GO", "SAT question: 24 h limit".
- [ ] De uitvoerrail heeft zes tegels; alleen "Question to maintainer" is oranje en alleen "Zip, notes, notices" ("to testers, requesters, Sergeant D") is groen. "Register entry" draagt "private".
- [ ] Het fundament ligt onder de uitvoerrail en noemt de Java-server met supervisor, de watermerken en "gh as maintainer · RSS · build webhook · bot REST". Bot-REST heeft geen eigen pijl naar een kanaal.

**Plaat C**

- [ ] Elf stations van links naar rechts in de volgorde van 5.2; alleen station 3 is oranje, de stations 6 tot en met 10 oker en alleen het laatste groen.
- [ ] Hardware staat alleen bij station 9.
- [ ] Boven de band: "Beta 2.x" met een klokje en "train at 08 · 13 · 18 h", "Stable 2.x" en "1.x LTS" met een hangslot.

---

## 8. Deze brief bijwerken

- Verandert de architectuur in `agentic-setup-reference-2026-12-21.md`, werk dan eerst de knopen- en verbindingstabellen hier bij, daarna de SVG-wireframes in `images/`, en pas als laatste de prompts.
- Houd de labels kort en in beide talen gelijk. De labels in hoofdstuk 6 zijn de labels van `tools/agentic-plates/plate_a.py` en `plate_b.py`: verandert een label daar, dan verandert het hier, en omgekeerd.
- Zet bij een nieuwe peildatum de datum in de kop, in de titelregel van de plaatscripts en in de eerste regel van hoofdstuk 7 gelijk.
- `agentic-setup-reference-2026-12-21.md` verwijst op een paar plaatsen naar regelnummers van deze brief (de "Voor de plaat"-blokken). Loop die na als hier regels bij komen of wegvallen.
- Docs-only: geen prerelease-bump, wel een `TASK-NNN` in de commit.
