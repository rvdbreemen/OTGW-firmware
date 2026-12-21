# Zo maken wij de OTGW-firmware

**Twee mensen die beslissen, testers bij hen thuis, en een team van tien digitale collega's.**

> Stand van 21 december 2026. Je hebt geen technische kennis nodig om dit te lezen. Alle stappen in detail staan in [Alle workflows](agentic-workflows.md). Woorden die je niet kent, staan in de [woordenlijst](#woordenlijst). Waar alles op gebaseerd is, staat bij [Bronnen](#bronnen).

## Waar gaat het over?

De OpenTherm Gateway, kortweg **OTGW**, is een klein kastje tussen je thermostaat en je cv-ketel. Het laat zien wat die twee tegen elkaar zeggen en kan de verwarming slimmer regelen. Wij maken de **firmware**: de software die in dat kastje draait.

Bijzonder is *hoe* we dat doen. Het meeste werk gebeurt door **agents**: AI-collega's die elk hun eigen vak hebben. Mensen bepalen de koers en nemen de besluiten.

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  P["🧭 🎖️ People<br/>decide"]:::human --> B["🔥 BlueFlame<br/>connects"]:::bot --> T["🚦 The team<br/>builds and tests"]:::agent --> F["📦 New firmware<br/>for your gateway"]:::ship
  F -- "experiences and measurements" --> B
```

**Drie dingen om te onthouden:**

| | |
|---|---|
| 🧭 | **Mensen beslissen, agents voeren uit.** |
| 🧩 | **Iedere agent heeft één vak.** Wie iets bouwt, keurt het niet zelf goed. |
| 🔎 | **Laten zien, niet beweren.** Iets werkt pas als er bewijs bij ligt. |

## De aanpak in vijf lagen

Zie het als een huis. Bovenin wordt bedacht wat er moet gebeuren. Onderin ligt het fundament dat fouten opvangt.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  L1["1 · PEOPLE<br/>What do we want?"]:::human
  L2["2 · CHANNELS<br/>Where do we talk?"]:::bot
  L3["3 · THE TEAM<br/>Who does what?"]:::agent
  L4["4 · THE ROUTE<br/>From report to new version"]:::ship
  L5["5 · THE SAFETY NET<br/>How do we know it is right?"]:::gate
  L1 --> L2 --> L3 --> L4 --> L5
```

---

# Laag 1: de mensen

| Icoon | Wie | Rol | Beslist over |
|:---:|---|---|---|
| 🧭 | **Robert** | Maintainer: eigenaar van het project | Wat we doen, wanneer, en wat naar buiten gaat |
| 🎖️ | **Sergeant D** | Bedenker van SAT, de slimme ketelregeling | Hoe SAT zich gedraagt |
| 🏠 | **Testers** | Proberen nieuwe versies thuis uit | Niets, maar hun ervaring weegt zwaar |
| 👥 | **Gebruikers** | Gebruiken het kastje en melden problemen | Niets, maar elke melding wordt bekeken |

## 🧭 Robert en 🎖️ Sergeant D: samen aan het roer

Robert en Sergeant D beslissen elk over iets anders. Zo lopen ze elkaar niet voor de voeten.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef q fill:#ffffff,stroke:#56616c,color:#151a1f
  Q{"What is the question about?"}:::q
  Q -- "How should the heating behave?" --> S["🎖️ Sergeant D"]:::human
  Q -- "Do we do it, and when?" --> R["🧭 Robert"]:::human
  Q -- "May it go public?" --> R
```

**Een voorbeeld.** Hoe rustig moet de ketel opstarten? Dat bepaalt Sergeant D. Komt die verbetering in de volgende versie of later? Dat bepaalt Robert.

Hun besluiten komen op papier *voordat* er iets gebouwd wordt. Wat Sergeant D zegt, wordt letterlijk genoteerd in een eigen besluitenboek. Dat boek is niet openbaar.

### Wat als Sergeant D er even niet is?

Het team stelt hem steeds één vraag, met een paar keuzes en een advies. Reageert hij niet, dan staat het werk niet eindeloos stil:

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  A["🔥 BlueFlame asks<br/>one question"]:::bot --> W{"Answer within<br/>24 hours?"}:::gate
  W -- "yes" --> S["🎖️ We do what<br/>Sergeant D says"]:::human
  W -- "no" --> R["🧭 Robert's answer,<br/>or our own advice"]:::human
  R --> T["🔥 We tell Sergeant D<br/>what was chosen"]:::bot
  T -. "he can always change it" .-> S
```

### Waarvoor is altijd Roberts "ja" nodig?

| Mag het team zelf | Alleen na een "ja" van Robert |
|---|---|
| ✅ Taken maken en uitvoeren | 🛑 Een definitieve versie uitbrengen |
| ✅ Nieuwe versies aan testers geven | 🛑 Bijdragen van anderen overnemen |
| ✅ Openbare testversies uitbrengen, op vaste tijden | 🛑 Grote ontwerpbesluiten goedkeuren |
| ✅ De handleiding bijwerken | 🛑 Ingrepen die je niet kunt terugdraaien |

---

# Laag 2: de kanalen

De meeste gesprekken lopen via **Discord**, een chatprogramma met aparte kamers. Daar kom je **BlueFlame** tegen, het gezicht van het team.

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef ext fill:#f4f6f7,stroke:#56616c,color:#151a1f
  R["🧭 Robert"]:::human <--> DM["✉️ Private messages"]:::ext <--> C["🚦 Coordinator"]:::agent
  S["🎖️ Sergeant D"]:::human <--> D["💬 Discord rooms"]:::ext
  T["🏠 Testers"]:::human <--> D
  U["👥 Users"]:::human <--> D
  U --> G["🌍 GitHub and Tweakers"]:::ext --> C
  D <--> B["🔥 BlueFlame"]:::bot <--> C
```

## Welke kamer is waarvoor?

| Plek | Voor wie | Waar gaat het over? | Taal |
|---|---|---|:---:|
| ✉️ **Privébericht** | Robert | Besluiten, en overdag elk uur een korte stand van zaken | NL |
| 💬 **#dev-sat-mqtt** | Sergeant D en Robert | Vragen over SAT en de voortgang | EN |
| 💬 **#alpha-testing** | Vaste testers | De allernieuwste versies uitproberen | EN |
| 💬 **#beta-testing** | Iedereen die wil meetesten | Openbare testversies | EN |
| 💬 **#english-support** | Gebruikers | Vragen en hulp | EN |
| 💬 **#nederlandse-ondersteuning** | Gebruikers | Vragen en hulp | NL |
| 💬 **#devs-esp-firmware** | Ontwikkelaars | Het team leest mee | |
| 🌍 **GitHub** | Gebruikers en meebouwers | Meldingen, bijdragen en downloads | EN |
| 🌍 **Tweakers** | Gebruikers | Het team leest alleen mee | NL |

## Hoe praat Robert met het team?

- **Onderweg** krijgt Robert een privébericht: één vraag, de keuzes, en een advies. Vaak is één letter als antwoord genoeg.
- **Achter de computer** praat hij rechtstreeks met 🚦 de Coordinator, en soms met een andere agent.

## Wat mag je van BlueFlame verwachten?

| | |
|---|---|
| 👉 | Eerst het antwoord, dan de uitleg |
| 🤔 | Begrijpt hij je bericht niet goed, dan vraagt hij wat je bedoelt |
| 📎 | Bij een storing vraagt hij om een meting van jouw systeem |
| 📅 | Hij belooft nooit een datum |
| 🔔 | Is jouw verzoek uitgevoerd, dan laat hij het je weten |

Achter BlueFlame zitten agents, geen mens. Een antwoord wordt eerst nagekeken door 🚦 de Coordinator.

---

# Laag 3: het team

Tien collega's, elk met een eigen vak en een vast icoon. Je komt die iconen in het hele document tegen.

| Icoon | Naam | Bijnaam | Kun je vergelijken met |
|:---:|---|---|---|
| 🚦 | **OTGW Coordinator** | De verkeersleider | Een uitvoerder op de bouwplaats |
| 🔥 | **BlueFlame Communication Officer** | De stem | Een woordvoerder |
| 📐 | **otgw-architect** | De denker | De architect van een huis |
| 🎨 | **otgw-ux-designer** | De ontwerper | Een interieurontwerper |
| ⚙️ | **otgw-dev** | De motorbouwer | De monteur van het binnenwerk |
| 🧰 | **otgw-dev-2** | De versterking | Een ingehuurde vakman |
| 🖥️ | **otgw-webui** | De schermenbouwer | De bouwer van het dashboard in je auto |
| 🔬 | **otgw-bench-tester** | De keurmeester | De APK-keurder |
| 📚 | **otgw-docs** | De archivaris | Een redacteur en huismeester in één |
| 📊 | **dashboard-builder** | De grafiekenmaker | De bouwer van een weerstation |

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  R["🧭 Robert"]:::human <--> C["🚦 Coordinator"]:::gate
  C <--> B["🔥 BlueFlame"]:::bot
  C --> TH
  subgraph TH["THINK"]
    A["📐 Architect"]:::agent
    X["🎨 UX designer"]:::agent
  end
  subgraph BU["BUILD"]
    D["⚙️ Dev"]:::agent
    D2["🧰 Dev 2"]:::agent
    W["🖥️ Web UI"]:::agent
    DB["📊 Dashboard"]:::agent
  end
  subgraph CH["CHECK AND RECORD"]
    T["🔬 Bench tester"]:::agent
    DO["📚 Docs"]:::agent
  end
  TH --> BU --> CH --> C
```

## De persona's

### 🚦 OTGW Coordinator: de verkeersleider

> *"Eén tegelijk. En laat me eerst zien dat het klopt."*

| | |
|---|---|
| **Wat doet hij?** | Verdeelt het werk, bepaalt wie er aan de beurt is, en brengt openbare testversies uit |
| **Sterk in** | Overzicht houden |
| **Doet hij niet** | Besluiten nemen die bij Robert of Sergeant D horen |
| **Werkt met** | Iedereen. Hij is de vaste schakel met 🧭 Robert |
| **Zonder hem** | Zouden drie collega's tegelijk aan hetzelfde beginnen |

### 🔥 BlueFlame Communication Officer: de stem

> *"Dat weet ik niet zeker, dus dat vraag ik eerst na."*

| | |
|---|---|
| **Wat doet hij?** | Leest mee op Discord, beantwoordt vragen, stelt vragen aan 🎖️ Sergeant D en vertelt hoe het werk vordert |
| **Sterk in** | Ingewikkelde dingen kort en vriendelijk uitleggen |
| **Doet hij niet** | Zelf feiten toevoegen, iets bouwen of beloftes doen |
| **Werkt met** | 🚦 Coordinator, die de feiten aanlevert, en 🏠 testers |
| **Zonder hem** | Zou niemand weten wat er met een melding gebeurt |

### 📐 otgw-architect: de denker

> *"Kan het ook eenvoudiger?"*

| | |
|---|---|
| **Wat doet hij?** | Zoekt uit wat de beste oplossing is en schrijft die op, met de redenen erbij. Gaat het over SAT, dan gaan de besluiten van 🎖️ Sergeant D en 🧭 Robert voor. Maakt van meldingen duidelijke opdrachten |
| **Sterk in** | De grote lijn zien én de details kennen |
| **Doet hij niet** | Programmeren, of zijn eigen voorstellen goedkeuren |
| **Werkt met** | ⚙️ Dev, om te toetsen of een plan haalbaar is |
| **Zonder hem** | Zouden we steeds opnieuw dezelfde discussies voeren |

### 🎨 otgw-ux-designer: de ontwerper

> *"Snapt iemand dit als hij het voor het eerst ziet?"*

| | |
|---|---|
| **Wat doet hij?** | Bedenkt hoe schermen eruitzien en welke woorden erop staan, vóórdat er gebouwd wordt. Beoordeelt ook wat er al is |
| **Sterk in** | Kijken door de ogen van de gebruiker, ook van wie minder goed ziet |
| **Doet hij niet** | De schermen zelf bouwen |
| **Werkt met** | 🖥️ Web UI, zijn vaste partner |
| **Zonder hem** | Zou alles werken, maar zou niemand de knop vinden |

### ⚙️ otgw-dev: de motorbouwer

> *"Eerst laten zien dat het stuk is. Dan pas repareren."*

| | |
|---|---|
| **Wat doet hij?** | Bouwt het binnenwerk: hoe het kastje praat met je thermostaat, je ketel en je slimme huis. Voegt hij een instelling toe, dan levert hij ook de uitleg en de vertalingen |
| **Sterk in** | Fouten opsporen tot op de bodem |
| **Doet hij niet** | Schermen bouwen, of zijn werk zelf op een echt kastje zetten |
| **Werkt met** | 🖥️ Web UI, 📐 Architect en 🔬 Bench-tester |
| **Zonder hem** | Zou er geen firmware zijn |

### 🧰 otgw-dev-2: de versterking

> *"Geef mij dat ene pakket maar, dan maak ik het af."*

| | |
|---|---|
| **Wat doet hij?** | Neemt tijdelijk een afgebakende klus van Dev over. Nu: het doorsturen van meetgegevens, voor gebruikers die daarvoor kiezen |
| **Sterk in** | Zich vastbijten in één onderwerp |
| **Doet hij niet** | Werken aan een onderdeel waar ⚙️ Dev al mee bezig is |
| **Werkt met** | 📊 Dashboard-builder, die de gegevens ontvangt |
| **Bijzonder** | Is het werk klaar, dan stopt deze rol |

### 🖥️ otgw-webui: de schermenbouwer

> *"Ook op je telefoon moet het kloppen."*

| | |
|---|---|
| **Wat doet hij?** | Bouwt de pagina's en grafieken die je ziet als je het kastje opent in je browser, met uitleg en vertalingen |
| **Sterk in** | Oog voor detail |
| **Doet hij niet** | In zijn eentje beslissen over teksten en indeling |
| **Werkt met** | 🎨 UX-designer voor het ontwerp en ⚙️ Dev voor de gegevens |
| **Zonder hem** | Zou je het kastje alleen met computercodes kunnen bedienen |

### 🔬 otgw-bench-tester: de keurmeester

> *"Mooi verhaal. Laat het maar zien op een echt apparaat."*

| | |
|---|---|
| **Wat doet hij?** | Zet nieuwe versies op echte testkastjes en kijkt of ze doen wat beloofd is. Hij is de enige die dat mag |
| **Sterk in** | Niets aannemen, en eerlijk opschrijven wat hij niet kon controleren |
| **Doet hij niet** | Zelf reparaties uitvoeren, of testen zonder opdracht |
| **Werkt met** | De bouwers, die een test bij hem aanvragen |
| **Zonder hem** | Zouden bouwers hun eigen werk goedkeuren |

### 📚 otgw-docs: de archivaris

> *"Als het niet is opgeschreven, is het niet af."*

| | |
|---|---|
| **Wat doet hij?** | Schrijft de handleiding en controleert of elke wijziging wordt uitgelegd. Legt besluiten van 🎖️ Sergeant D letterlijk vast en zet goedgekeurde versies klaar voor testers. Beheert ook de automatische controles die foute wijzigingen tegenhouden |
| **Sterk in** | Ordenen en volhouden |
| **Doet hij niet** | Aan de firmware sleutelen |
| **Werkt met** | Iedereen die iets heeft gemaakt of getest |
| **Zonder hem** | Zou na een maand niemand meer weten waarom iets zo is |

### 📊 dashboard-builder: de grafiekenmaker

> *"Oefenen doe ik met verzonnen cijfers, niet met die van jou."*

| | |
|---|---|
| **Wat doet hij?** | Bouwt een apart overzicht waarin meetgegevens van deelnemende kastjes in grafieken te zien zijn |
| **Sterk in** | Zorgvuldig omgaan met gegevens |
| **Doet hij niet** | Iets aan het echte systeem veranderen zonder een apart "ja" van 🧭 Robert |
| **Werkt met** | 🧰 Dev-2, die de verzendende kant bouwt |
| **Zonder hem** | Zouden we veel meten en weinig zien |

*De citaten hierboven zijn verzonnen om het karakter van elke rol te laten zien.*

## Hoe werken ze samen?

**Ze werken in vaste koppels.** De een geeft iets door, de ander gaat ermee verder:

```mermaid
flowchart LR
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  A["📐 Architect"]:::agent -- "a clear plan" --> D["⚙️ Dev"]:::agent
  X["🎨 UX designer"]:::agent -- "a sketch and exact words" --> W["🖥️ Web UI"]:::agent
  D -- "list of data to show" --> W
  D -- "a version to try" --> T["🔬 Bench tester"]:::agent
  W -- "a version to try" --> T
  T -- "proof, or a rejection" --> C["🚦 Coordinator"]:::gate
  C -- "checked facts" --> B["🔥 BlueFlame"]:::bot
  D2["🧰 Dev 2"]:::agent -- "measurements" --> DB["📊 Dashboard"]:::agent
```

**Ze wachten op hun beurt.** Alles draait op één laptop. Daarom deelt 🚦 de Coordinator beurten uit voor zwaar werk, zoals het samenstellen van een nieuwe versie.

**Ze zeggen ook wat ze niet weten.** Bij elke overdracht hoort een lijstje: dit is klaar, dit is bewezen, en *dit heb ik nog niet gecontroleerd*.

**Ze schrijven een briefje voor morgen.** Agents worden elke dag opnieuw gestart en kunnen dan vergeten zijn waar ze waren. Net als bij een ploegendienst ligt er dan een overdracht klaar.

**Ze leren elke dag.** Elke ochtend kijkt de Coordinator terug: wat ging er mis, en wat doen we voortaan anders? 🧭 Robert hoort wat er is veranderd en kan het terugdraaien.

---

# Laag 4: van melding tot nieuwe versie

[![Overview of all workflows, from report to release](images/agentic-workflows-overview.png)](agentic-workflows.md)

*De hele route op één plaat. Elke stap staat uitgewerkt in [Alle workflows](agentic-workflows.md).*

Er zijn vier ingangen. Welke het ook is, alles wordt eerst een taak:

| | Ingang | Voorbeeld |
|:---:|---|---|
| 💬 | Discord en Tweakers | Een tester merkt iets vreemds |
| 🌍 | Een issue op GitHub | Een gebruiker meldt een storing |
| 🎁 | Een pull request | Iemand biedt zelfgemaakte code aan |
| 🔬 | Het team zelf | Een test of controle legt een fout bloot |

**Een voorbeeld.** Een tester schrijft op Discord *"Sinds de update springt de temperatuur in de grafiek."* Dit gebeurt er dan:

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A["🏠 A tester reports a problem"]:::human --> B["🔥 BlueFlame asks for a measurement"]:::bot
  B --> C["🚦 📐 It becomes a clear task"]:::agent
  C --> Q{"Decision needed?"}:::gate
  Q -- "yes" --> H["🧭 Robert or 🎖️ Sergeant D"]:::human --> E
  Q -- "no" --> E["⚙️ 🖥️ Fix it, and show the difference"]:::agent
  E --> F["📐 ⚙️ A second colleague looks for mistakes"]:::gate
  F --> G{"🔬 Does it work on a real device?"}:::gate
  G -- "no" --> E
  G -- "yes" --> I["🏠 Regular testers try it"]:::ship
  I --> J["📦 Public test version"]:::ship
  J --> K["🔥 BlueFlame tells the tester"]:::bot
```

## Drie soorten versies

| | Voor wie | Wanneer | Hoe zeker? |
|---|---|---|---|
| 🌱 **Alpha** | Vaste testers | Zodra een verbetering klaar en getest is | Vers van de pers |
| 🌿 **Beta** | Iedereen die wil meetesten | Op vaste tijden: 08:00, 13:00 en 18:00, als er een geschikte versie klaarstaat. Bij een hinderlijke fout mag er een extra tussendoor | Heeft in de regel een uur foutloos gedraaid op een testkastje. Robert kan dat inkorten; dan staat het in de tekst bij de versie |
| 🌳 **Stabiel** | Iedereen | Als 🧭 Robert ja zegt | Deed het als bèta goed bij testers thuis |

Van firmware 2.0 zijn er nu alleen testversies. Een stabiele 2.0 is er nog niet.

---

# Laag 5: het vangnet

AI-collega's werken snel en klinken altijd zeker van hun zaak. Ook als ze het mis hebben. Daarom gaat elke wijziging langs meerdere zeven. Wat door de ene glipt, blijft in de volgende hangen.

```mermaid
flowchart LR
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A["📜 Shared<br/>house rules"]:::gate --> B["🤖 Automatic<br/>checks"]:::gate --> C["👀 Second<br/>pair of eyes"]:::gate --> D["🔬 Real<br/>device"]:::gate --> E["🏠 Testers<br/>at home"]:::human --> F["📦 Release"]:::ship
```

| Zeef | Wat houdt die tegen? |
|---|---|
| 📜 **Huisregels** | Iedereen begint elke dag met dezelfde afspraken |
| 🤖 **Automatische controles** | Bekende fouten, en privégegevens die per ongeluk openbaar zouden worden |
| 👀 **Een tweede paar ogen** | Denkfouten in de code. De lezer krijgt de opdracht om fouten te *zoeken* |
| 🔬 **Een echt apparaat** | Dingen die alleen op papier werken |
| 🏠 **Testers thuis** | Problemen met ketels die wij niet hebben |

**Het geheugen.** Agents vergeten hun gesprekken. Daarom staat alles wat telt op papier: de taken, de besluiten met hun redenen, een logboek per versie en de dagelijkse overdrachten.

## Wat kan er nog misgaan?

- **Eén laptop.** Staat die uit, dan staat het hele team stil.
- **Afspraken zijn geen sloten.** Dat alleen 🔬 de Bench-tester kastjes bijwerkt, is een regel. Technisch wordt een ander niet tegengehouden.
- **De rollen staan op één plek.** De officiële teamlijst staat op Roberts laptop en niet bij de openbare projectbestanden.

---

# Voor wie het precies wil weten

## Afspraken die elkaar nu tegenspreken

Het team verandert sneller dan de regels op papier. Bij het schrijven vielen deze verschillen op. Waar dat kon, volgt dit document de nieuwste afspraak. Robert bepaalt wat er echt geldt.

| Vraag | Hier staat | Daar staat |
|---|---|---|
| Bij wie vraagt een bouwer een test aan? | Bij de Coordinator (`CLAUDE.md:23`) | Rechtstreeks bij de Bench-tester (`docs/guides/agent-build-and-bench.md:122`) |
| Hoe laat komt een beta uit? | 08:00, 13:00, 18:00 (`.claude/skills/beta-release-2x/SKILL.md:54-57`) | 08, 11, 14, 17 en 20 uur (draaiboek, 20 december) |
| Wie deelt een alpha? | Wie de wijziging instuurt (`.claude/rules/discord.md:19`) | Docs (`roles.json`, sinds 19 december) |
| Waar krijgt Sergeant D zijn SAT-vragen? | `#alpha-testing` (`docs/guides/discord-mcp-server.md:42`) | `#dev-sat-mqtt` (overdracht van BlueFlame, 21 december) |
| Hoeveel rekenkracht mag één bouwbeurt gebruiken? | Hoogstens 6 taken tegelijk (`CLAUDE.md:63`; `docs/guides/agent-build-and-bench.md:7`) | Hoogstens 4 (`.claude/skills/implement-next-task/SKILL.md:198`; `docs/process/directive-changelog.md:23`) |
| Hoe lang draait een versie proef? | Een uur, zonder uitzondering, ook voor de stabiele versie (`.claude/skills/beta-release-2x/SKILL.md:85-88`) | Korter mag met een besluit van Robert (`:382`): de beta's 694 en 706 draaiden een kwartier. En langer dan een dag voor de stabiele versie (`.claude/skills/release-2x/SKILL.md:59-64`) |
| Wanneer is een taak af? | Als elke eis is aangetoond (`CLAUDE.md:21`) | Een ontbrekende test op een apparaat telt niet meer mee als de wijziging in een openbare beta zit (besluit van Robert, 17 december, alleen terug te vinden in taken) |

## Woordenlijst

| Woord | Betekenis |
|---|---|
| **Agent** | Een AI-collega met een eigen vak, die zelfstandig aan opdrachten werkt |
| **Alpha, beta, stabiel** | Drie soorten versies, van heel nieuw naar goed beproefd |
| **Discord** | Chatprogramma met aparte kamers per onderwerp |
| **Firmware** | De software in een apparaat |
| **GitHub** | De website waar de code en de downloads staan |
| **Maintainer** | De eigenaar en eindverantwoordelijke van een project |
| **OTGW** | OpenTherm Gateway, het kastje tussen thermostaat en ketel |
| **SAT** | Smart Autotune Thermostat, onze slimme ketelregeling |

## Bronnen

Stand van de code: `dev` @ `d7b6403378`, firmware 2.0.0-beta.706. Taak: TASK-3653. De rollen komen uit `roles.json` en de samenwerking uit het draaiboek van de Coordinator, beide gelezen op 21 december 2026. Die staan niet in deze openbare repo.

| Onderwerp | Bron |
|---|---|
| Wie beslist wat, vragen aan Robert | `CLAUDE.md:18-19` |
| SAT en Sergeant D, de 24-uursregel | `.claude/rules/sat-ground-truth.md:8`, `:10-14`, `:23`, `:25` |
| Kanalen, meldingen en antwoorden | `.claude/commands/check_otgw_issues.md:9-15`, `:29-31`, `:38-40`; `.claude/commands/backlog_discord.md:16-27`; `CLAUDE.md:28` |
| Testers en hun verzoeken | `.claude/commands/backlog_discord.md:21`; `.claude/skills/beta-release-2x/SKILL.md:483-484` |
| De persona's | `roles.json`; draaiboek; overdrachten van de agents van 21 december |
| Bewijs, bouwen en testen | `CLAUDE.md:20-23`; `docs/guides/agent-build-and-bench.md:7-11`, `:65`, `:119-122` |
| Een tweede lezer | `.claude/skills/implement-next-task/SKILL.md:216-219` |
| Alpha en beta | `.claude/rules/discord.md:18`; `.claude/skills/beta-release-2x/SKILL.md:50-57` |
| Automatische controles, rechten van agents | `.githooks/README.md`; `.claude/settings.json:8` |

De uitgebreide technische naslag, met bevindingen en voorstellen, staat in [`agentic-setup-reference-2026-12-21.md`](agentic-setup-reference-2026-12-21.md).

**Bijwerken?** Verandert er een rol in `roles.json`, pas dan de persona-kaart, de teamtabel en de diagrammen aan, met hetzelfde icoon. Neem geen persoonsgegevens, netwerkadressen of inhoud van het besluitenboek over.
