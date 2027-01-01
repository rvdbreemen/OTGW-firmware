# Zo maken wij de OTGW-firmware

**Twee mensen die beslissen, testers bij hen thuis, en een team van digitale collega's met elf vakken.**

> Stand van 1 januari 2027. Je hebt geen technische kennis nodig om dit te lezen. Alle stappen in detail staan in [Alle workflows](agentic-workflows.md). Woorden die je niet kent, staan in de [woordenlijst](#woordenlijst). Waar alles op gebaseerd is, staat bij [Bronnen](#bronnen).

## Wat is er nieuw sinds 21 december?

| | Wat veranderde er? |
|---|---|
| 📦 | **Firmware 2.0 is uit.** De eerste stabiele versie, v2.0.0, kwam op 29 december. Op 1 januari is v2.0.4 de nieuwste |
| 🚆 | **Kleine stappen.** Na 2.0.0 volgden vier kleine verbeterversies in drie dagen. Het plan is hooguit één per dag, en liever een dag later dan gehaast |
| 👓 | **Een vast vak erbij: de reviewer.** En er zijn nu drie keurmeesters, elk met een eigen testkastje |
| 🤝 | **Twee ploegen naast elkaar.** De agents draaien in twee programma's, Claude Code en OMP. Wie wat doet, staat in de [rollenmatrix](#rollenmatrix-wie-is-aan-zet) |
| 💬 | **Collega's mogen elkaar rechtstreeks aanspreken.** Niet alles hoeft meer langs de Coordinator |
| 🪞 | **Een eerlijke terugblik.** Zie [Hoe gaat het samenwerken?](#hoe-gaat-het-samenwerken) en [de rol van de Coordinator](#de-rol-van-de-coordinator-onder-de-loep) |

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
| ✅ Openbare testversies uitbrengen, overdag en niet te vaak | 🛑 Grote ontwerpbesluiten goedkeuren |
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
  R["🧭 Robert"]:::human <--> DM["✉️ Private messages"]:::ext <--> B["🔥 BlueFlame"]:::bot
  S["🎖️ Sergeant D"]:::human <--> D["💬 Discord rooms"]:::ext
  T["🏠 Testers"]:::human <--> D
  U["👥 Users"]:::human <--> D
  U --> G["🌍 GitHub and Tweakers"]:::ext --> C["🚦 Coordinator"]:::agent
  D <--> B
  B <--> C
```

## Welke kamer is waarvoor?

| Plek | Voor wie | Waar gaat het over? | Taal |
|---|---|---|:---:|
| ✉️ **Privébericht** | Robert | Besluiten, en overdag een korte stand van zaken als er iets veranderd is | NL |
| 💬 **#dev-sat-mqtt** | Sergeant D en Robert | Vragen over SAT en de voortgang | EN |
| 💬 **#alpha-testing** | Vaste testers | De allernieuwste versies uitproberen | EN |
| 💬 **#beta-testing** | Iedereen die wil meetesten | Openbare testversies | EN |
| 💬 **#english-support** | Gebruikers | Vragen en hulp | EN |
| 💬 **#nederlandse-ondersteuning** | Gebruikers | Vragen en hulp | NL |
| 💬 **#devs-esp-firmware** | Ontwikkelaars | Het team leest mee | |
| 🌍 **GitHub** | Gebruikers en meebouwers | Meldingen, bijdragen en downloads | EN |
| 🌍 **Tweakers** | Gebruikers | Het team leest alleen mee | NL |

## Hoe praat Robert met het team?

- **Onderweg** krijgt Robert een privébericht van 🔥 BlueFlame, namens het team. Elke vraag heeft een nummer en dezelfde opbouw: de vraag, de keuzes met hun gevolgen, en een advies met de reden. Het antwoord is vaak kort: *"Q12: A"*.
- **Eén stem.** Eerst kwam hetzelfde nieuws soms twee keer binnen, via verschillende agents. Daarom stuurt nu alleen BlueFlame privéberichten, en alleen als er iets nieuws is.
- **Achter de computer** praat hij rechtstreeks met 🚦 de Coordinator, en soms met een andere agent.

## Wat mag je van BlueFlame verwachten?

| | |
|---|---|
| 👉 | Eerst het antwoord, dan de uitleg |
| 🤔 | Begrijpt hij je bericht niet goed, dan vraagt hij wat je bedoelt |
| 📎 | Bij een storing vraagt hij om een meting van jouw systeem |
| 📅 | Hij belooft nooit een datum |
| 🔔 | Is jouw verzoek uitgevoerd, dan laat hij het je weten |

Achter BlueFlame zitten agents, geen mens. Een eenvoudige vraag mag BlueFlame direct beantwoorden, als het antwoord in de documentatie of de code is na te lezen. De rest gaat eerst langs 🚦 de Coordinator.

---

# Laag 3: het team

Elf vakken, elk met een vast icoon. Je komt die iconen in het hele document tegen.

| Icoon | Naam | Bijnaam | Kun je vergelijken met |
|:---:|---|---|---|
| 🚦 | **OTGW Coordinator** | De verkeersleider | Een uitvoerder op de bouwplaats |
| 🔥 | **BlueFlame Communication Officer** | De stem | Een woordvoerder |
| 📐 | **otgw-architect** | De denker | De architect van een huis |
| 🎨 | **otgw-ux-designer** | De ontwerper | Een interieurontwerper |
| ⚙️ | **otgw-dev** | De motorbouwer | De monteur van het binnenwerk |
| 🧰 | **otgw-dev-2** | De tweede bouwer | Een collega-monteur |
| 🖥️ | **otgw-webui** | De schermenbouwer | De bouwer van het dashboard in je auto |
| 🔬 | **otgw-bench-tester** | De keurmeester | De APK-keurder |
| 👓 | **otgw-reviewer** | De criticus | De eindredacteur die elke zin wantrouwt |
| 📚 | **otgw-docs** | De archivaris | Een redacteur en huismeester in één |
| 📊 | **dashboard-builder** | De grafiekenmaker | De bouwer van een weerstation |

**Elf vakken, dertien rollen, nog meer sessies.** Het vak van keurmeester is verdeeld over drie rollen: elk beheert één testkastje, zodat twee keuringen elkaar niet in de weg zitten. Samen zijn dat dertien rollen. Een rol kan in beide programma's klaarstaan. Daarom liepen er op 1 januari 27 sessies naast elkaar.

**Wat kwam erbij?**

| Wanneer | Erbij | Waarom |
|---|---|---|
| 24 december | 🔬 Twee extra keurmeesters | Eén keurmeester voor alle testkastjes werd een wachtrij |
| 30 december | 👓 De reviewer | Nakijken is een eigen vak, los van bouwen en ontwerpen |
| sinds 21 december veranderd | 🧰 Dev 2 | Begon als tijdelijke hulp en is gebleven, met eigen onderwerpen |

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
    V["👓 Reviewer"]:::agent
    T["🔬 Bench testers"]:::agent
    DO["📚 Docs"]:::agent
  end
  TH --> BU --> CH --> C
```

## Rollenmatrix: wie is aan zet?

Dezelfde rol kan twee keer klaarstaan: een keer in Claude Code en een keer in OMP. Alleen de sessie die **aan zet** is, krijgt werk.

| Rol | Aan zet | Reserve |
|---|---|---|
| 🚦 Coordinator | OMP | geen |
| 🔥 BlueFlame | OMP | geen |
| 🔬 Bench-testers (drie) | OMP | geen |
| 👓 Reviewer | OMP | geen |
| 📚 Docs: schrijven | Claude Code | OMP |
| 📚 Docs: taken aanmaken en werk toevoegen aan de gedeelde code | OMP | geen |
| ⚙️ Dev, 🧰 Dev 2, 🖥️ Web UI | Claude Code | OMP |
| 📐 Architect, 🎨 UX-designer | Claude Code | OMP |
| 📊 Dashboard-builder | Claude Code | OMP |

- **Reserve** betekent: alleen aan het werk als de ploeg in Claude Code niet bereikbaar is.
- **Dubbelgangers.** Na een herstart op 31 december stonden zeven Claude-sessies dubbel aan. Zij doen alleen iets op uitdrukkelijk verzoek, en lezen dan alleen mee.
- **Adviseur of criticus?** 📐 De architect denkt vooraf mee. 👓 De reviewer zoekt achteraf naar fouten.

## Wie mag met wie praten?

Sinds 1 januari is het uitdrukkelijk de bedoeling dat collega's elkaar rechtstreeks aanspreken voor hun werk:

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  D["⚙️ 🧰 🖥️ Builders"]:::agent <--> V["👓 Reviewer"]:::agent
  D <--> T["🔬 Bench testers"]:::agent
  D <--> A["📐 Architect"]:::agent
  D <--> DO["📚 Docs"]:::agent
  X["🎨 UX designer"]:::agent <--> W["🖥️ 📊 Screen and chart builders"]:::agent
  D -- "only the outcome" --> C["🚦 Coordinator"]:::gate
```

| Rechtstreeks met elkaar | Altijd via 🚦 de Coordinator |
|---|---|
| Vragen over het werk, bevindingen van een review, een testaanvraag, een feit voor de handleiding | Wat we doen en in welke volgorde, een beurt om te bouwen of te testen, werk toevoegen aan de gedeelde code, een release, en alles waar Roberts "ja" voor nodig is |

Wat ze samen afspreken, komt in de taak te staan. Anders weet morgen niemand het meer.

Andersom geldt ook iets: **verandert een werkregel, een prioriteit of een opdracht, dan bespreekt de Coordinator dat helder met het team.** Eén bericht, met wat er verandert, waarom en vanaf wanneer. De agents bevestigen dat ze het gelezen hebben. Regels veranderen dus niet stilletjes.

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
| **Lees ook** | [De rol van de Coordinator onder de loep](#de-rol-van-de-coordinator-onder-de-loep) |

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

### 🧰 otgw-dev-2: de tweede bouwer

> *"Geef mij dat ene pakket maar, dan maak ik het af."*

| | |
|---|---|
| **Wat doet hij?** | Bouwt firmware, net als Dev, maar aan andere onderwerpen. Begon met het doorsturen van meetgegevens, voor gebruikers die daarvoor kiezen |
| **Sterk in** | Zich vastbijten in één onderwerp |
| **Doet hij niet** | Werken aan een onderdeel waar ⚙️ Dev al mee bezig is |
| **Werkt met** | 📊 Dashboard-builder, die de gegevens ontvangt, en 📐 Architect |
| **Zonder hem** | Zou elk groot onderwerp op het vorige moeten wachten |

### 🖥️ otgw-webui: de schermenbouwer

> *"Ook op je telefoon moet het kloppen."*

| | |
|---|---|
| **Wat doet hij?** | Bouwt de pagina's en grafieken die je ziet als je het kastje opent in je browser, met uitleg en vertalingen |
| **Sterk in** | Oog voor detail |
| **Doet hij niet** | In zijn eentje beslissen over teksten en indeling |
| **Werkt met** | 🎨 UX-designer voor het ontwerp en ⚙️ Dev voor de gegevens |
| **Zonder hem** | Zou je het kastje alleen met computercodes kunnen bedienen |

### 🔬 otgw-bench-tester: de keurmeester (drie rollen)

> *"Mooi verhaal. Laat het maar zien op een echt apparaat."*

| | |
|---|---|
| **Wat doet hij?** | Zet nieuwe versies op echte testkastjes en kijkt of ze doen wat beloofd is. Alleen de keurmeesters mogen dat, en elk beheert een eigen kastje |
| **Sterk in** | Niets aannemen, en eerlijk opschrijven wat hij niet kon controleren |
| **Doet hij niet** | Zelf reparaties uitvoeren, of testen zonder opdracht |
| **Werkt met** | De bouwers, die een test bij hem aanvragen |
| **Zonder hem** | Zouden bouwers hun eigen werk goedkeuren |

### 👓 otgw-reviewer: de criticus

> *"Ik zoek niet of het goed is. Ik zoek waar het misgaat."*

| | |
|---|---|
| **Wat doet hij?** | Leest af werk van de bouwers met één opdracht: vind de fout. Schrijft op waar die zit en wanneer hij optreedt |
| **Sterk in** | Gevallen bedenken waar de bouwer niet aan dacht |
| **Doet hij niet** | Zelf iets aanpassen. En zijn oordeel vervangt geen test op een echt apparaat |
| **Werkt met** | ⚙️ Dev, 🧰 Dev 2, 🖥️ Web UI en 📊 Dashboard-builder |
| **Zonder hem** | Zouden bouwers vooral elkaars aannames bevestigen |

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
  D -- "finished work" --> V["👓 Reviewer"]:::agent
  V -- "mistakes found" --> D
  D -- "a version to try" --> T["🔬 Bench testers"]:::agent
  W -- "a version to try" --> T
  T -- "proof, or a rejection" --> C["🚦 Coordinator"]:::gate
  C -- "checked facts" --> B["🔥 BlueFlame"]:::bot
  D2["🧰 Dev 2"]:::agent -- "measurements" --> DB["📊 Dashboard"]:::agent
```

**Ze wachten op hun beurt.** Alles draait op één laptop. Daarom deelt 🚦 de Coordinator beurten uit voor zwaar werk, zoals het samenstellen van een nieuwe versie.

**Ze zeggen ook wat ze niet weten.** Bij elke overdracht hoort een lijstje: dit is klaar, dit is bewezen, en *dit heb ik nog niet gecontroleerd*.

**Ze schrijven een briefje voor morgen.** Agents worden geregeld opnieuw gestart en kunnen dan vergeten zijn waar ze waren. Net als bij een ploegendienst ligt er dan een overdracht klaar. Daarnaast schrijft iedereen elke vier uur kort op waar het werk staat. Valt de laptop uit, dan is er hooguit een paar uur kwijt.

**Ze starten in een vaste volgorde.** Eerst de ploeg in OMP, met de Coordinator voorop. Daarna de ploeg in Claude Code, één voor één. Iedereen meldt eerst waar het werk staat, en begint pas na een opdracht.

**Ze leren elke dag.** Elke ochtend kijkt de Coordinator terug: wat ging er mis, en wat doen we voortaan anders? 🧭 Robert hoort wat er is veranderd en kan het terugdraaien.

## Hoe gaat het samenwerken?

Een eerlijke terugblik op 21 december tot en met 1 januari. De bronnen zijn de dagelijkse terugblikken van het team zelf.

**Wat goed gaat**

- **Bouwen en keuren zijn echt gescheiden.** Wie iets maakt, zet het niet zelf op een testkastje.
- **De tweede lezer vindt echte fouten.** Op 1 januari hielden reviews twee verbeteringen tegen die af leken. Daar zat nog een fout in.
- **Het logboek per versie werkt.** Wat er niet in staat, telt niet als bewijs. Dat scheelt discussie.
- **Klein uitbrengen werkt.** Van 29 december tot en met 1 januari kwamen er vijf stabiele versies uit.
- **Het team schrijft zijn eigen fouten op.** Zonder dat was de lijst hieronder er niet geweest.

**Wat misging, en wat we ermee deden**

| Wat ging er mis? | Wat leerden we? | Status |
|---|---|---|
| Zeven berichten van Robert bleven op 29 december onbeantwoord | Een aparte wachter kijkt nu voortdurend naar nieuwe berichten, en een tweede controleert de eerste | ✅ Werkt |
| Lange berichten tussen agents kwamen afgekapt aan. BlueFlame kreeg twee keer een leeg "akkoord" | Lange teksten gaan als bestand mee, met een eigen hulpprogramma | ✅ Werkt |
| Tijdens een meting kregen veertien agents licht leeswerk. De laptop liep vol en de meting werd verstoord | Tijdens een meting werkt niemand. Alleen de keurmeester meldt zich | 🔒 Slot, net ingevoerd |
| Na een herstart stonden zeven agents dubbel aan | De rollenmatrix hierboven | 🤝 Afspraak, nog geen slot |
| Een late naamswijziging na het bouwen kostte ongeveer 2,5 uur: opnieuw bouwen, keuren en proefdraaien | Eerst alles bevriezen, dan pas bouwen | 🤝 Afspraak |
| Werk kwam in de gedeelde code terwijl alleen een notitie was gevraagd. De functie stond uit, dus gebruikers merkten niets | Een opdracht noemt precies wat er wel en niet mee mag | 🤝 Afspraak |
| Een eis werd afgevinkt zonder de tekst goed te lezen, en moest weer open | Bewijs per eis, met de tekst van de eis ernaast | ✅ Deels automatisch gecontroleerd |
| In openbare taaknotities stonden zinnen uit privéberichten | De teksten zijn opgeschoond. Notities vatten nu samen | 🤝 Afspraak |
| Agents besteden veel aan overleg. Op 27 december ging bijna de helft van de kosten van de Coordinator op aan berichten van collega's | Rechtstreeks overleg, en alleen de uitkomst naar de Coordinator | 🆕 Net begonnen |

**De rode draad:** de techniek houdt fouten goed tegen waar een automatische controle staat. Waar alleen een afspraak staat, gaat het onder drukte mis. De beste verbetering is dus meestal: maak van een afspraak een slot.

## De rol van de Coordinator onder de loep

Robert vroeg om een aparte review van deze rol.

**Sterk:** één aanspreekpunt, strenge controles voordat iets naar buiten gaat, en één stem richting Robert.

**Zwak:** alles liep via één agent. Die werd daardoor een flessenhals, en een plek waar fouten zich verspreiden.

| Wat beter kan | Wat we nu doen | Status op 1 januari |
|---|---|---|
| **Flessenhals.** Collega's wachtten op doorgeven | Bouwer en reviewer praten rechtstreeks. De Coordinator krijgt alleen de uitkomst | 🆕 Geldt vanaf vandaag |
| **Verspreide waarheid.** Open vragen en prioriteiten stonden in losse berichten | Eén lijst met open vragen aan Robert, en één bord: *Nu, Straks, Wacht op, Geblokkeerd* | 🆕 Beide bestaan |
| **Stilte doorbroken.** De Coordinator gaf zelf werk uit tijdens een meting | Harde regel: één bericht opent de stilte, één bericht sluit die. Zolang er een markering op de laptop staat, weigert een slot elke opdracht van een agent. Alleen de Coordinator, de keurmeester en BlueFlame mogen door | 🔒 Slot sinds 1 januari. Het hield dezelfde avond al een agent tegen. Nog niet in elke sessie nagegaan |
| **Onduidelijke dubbelrollen** | De rollenmatrix in dit document. Alleen wie aan zet is, krijgt werk | 🆕 Geldt vanaf vandaag |
| **Verkeerde cijfers doorgegeven** | Elk feit krijgt een bron, of het label *onbevestigd*. Een fout wordt in hetzelfde gesprek hersteld | 🤝 Afspraak |
| **Te veel tegelijk** | Hooguit twee grote firmwareklussen en één dashboardklus. De rest wacht onder *Straks* | 🤝 Afspraak |
| **Stille regelwijzigingen** | Eén helder teambericht: wat, waarom, vanaf wanneer. Agents bevestigen | 🆕 Geldt vanaf vandaag |

**Voorstellen voor de volgende stap** (nog niet besloten):

1. **Test het nieuwe stilteslot in elke sessie.** Sommige sessies laden het pas na een herstart. En werk dat al liep toen de stilte begon, stopt er niet door.
2. **Weiger een tweede sessie van dezelfde rol** bij het opstarten, zodat dubbelgangers niet meer ontstaan.
3. **Spreek af wat als "grote klus" telt.** Op de eerste avond had het bord zeven hoofdregels onder *Nu*. Zonder definitie is een grens van drie niet te controleren.
4. **Meet het effect.** Vergelijk over een week hoeveel de Coordinator aan doorgeven besteedt. Wordt dat niet minder, dan werkt de maatregel niet.

---

# Laag 4: van melding tot nieuwe versie

[![Overview of all workflows, from report to release](images/agentic-workflows-overview.png)](agentic-workflows.md)

*De hele route op één plaat. De vertrektijden van de beta op de plaat zijn van 21 december en gelden niet meer. Elke stap staat uitgewerkt in [Alle workflows](agentic-workflows.md).*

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
| 🌿 **Beta** | Iedereen die wil meetesten | Als er een geschikte versie klaar is, tussen 07:00 en 22:00 en hooguit één per twee uur. Altijd de nieuwste | Heeft minstens een kwartier foutloos gedraaid op een testkastje |
| 🌳 **Stabiel** | Iedereen | Als 🧭 Robert ja zegt | Heeft minstens vijf kwartier foutloos gedraaid, met precies het bestand dat wordt uitgebracht |

Alleen Robert mag een proef inkorten. Dan staat dat in de tekst bij de versie. Hoe een versie het dagenlang doet, blijkt bij testers thuis, als zij ervoor kiezen meetgegevens te delen.

**Zo ziet een dag met een stabiele versie eruit:** 's ochtends kiezen welke één of twee verbeteringen meegaan, begin van de middag bevriezen, dan bouwen en proefdraaien, en aan het eind van de middag beslist Robert. Is iets niet klaar, dan schuift het een dag op.

**Het dashboard** heeft een eigen route en eigen versienummers. Het wordt getest naast het echte systeem, en gaat pas live na een "ja" van Robert.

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
| 👓 **Een tweede paar ogen** | Denkfouten in de code. De lezer krijgt de opdracht om fouten te *zoeken* |
| 🔬 **Een echt apparaat** | Dingen die alleen op papier werken |
| 🏠 **Testers thuis** | Problemen met ketels die wij niet hebben |

**Het geheugen.** Agents vergeten hun gesprekken. Daarom staat alles wat telt op papier: de taken, de besluiten met hun redenen, een logboek per versie en de dagelijkse overdrachten.

## Wat kan er nog misgaan?

- **Eén laptop.** Staat die uit, dan staat het hele team stil.
- **Die laptop kan vol raken.** Met 27 sessies is er weinig ruimte over. Zwaar werk gaat daarom om de beurt.
- **Afspraken zijn geen sloten.** Dat alleen 🔬 de Bench-testers kastjes bijwerken, is een regel. Technisch wordt een ander niet tegengehouden.
- **De teamlijst staat op Roberts laptop.** In de openbare projectbestanden staat een [kopie](../guides/session-roles.md). Die loopt nu achter: de reviewer en de twee extra keurmeesters staan er nog niet in.

---

# Voor wie het precies wil weten

## Hoe praten de agents met elkaar?

| Middel | Waarvoor |
|---|---|
| **ohmywired** (opdracht `omw`) | De interne post tussen zelfstandige agents. Elke agent heeft een naam, zoals `OMP-Coordinator` of `Claude-docs`. Het voorvoegsel zegt in welk programma die draait. `omw agents` toont wie er is, `omw msg` stuurt een bericht. Een agent die bezig is, leest het bij de volgende stap. Een agent die stilzit, wordt er wakker van |
| **De envelop om elk bericht** | Laat zien wie de afzender is. Een bericht van een agent is nooit toestemming van Robert, wat er ook in staat |
| **`omw-send.ps1`** | Eigen hulpprogramma dat lange berichten uit een bestand verstuurt, omdat lange tekst eerder werd afgekapt |
| **herdr** | De vensters waarin alle sessies draaien. ohmywired bouwt daarop voort |
| **`agent://` en `task` (OMP), `SendMessage` en `Agent` (Claude Code)** | Voor tijdelijke hulpjes *binnen* één sessie. Die lezen, zoeken en controleren, maar bouwen, flashen of publiceren niet |
| **Gedeelde bestanden** | Werkafspraken, het bord, open vragen, overdrachten en de stand per vier uur |
| **De taak** | Wat blijvend moet zijn: besluiten, bewijs en wat nog open is |
| **Discord, via 🔥 BlueFlame** | Alles naar mensen. BlueFlame kijkt een bericht eerst proef en leest na het plaatsen terug wat er staat |

**Wachters en vaste klussen.** Kleine programma's letten op dingen waar geen agent op hoeft te wachten:

| Programma | Wat het doet |
|---|---|
| Berichtenwachter | Ziet nieuwe privéberichten van Robert binnen een halve minuut |
| Discord-wachter | Volgt de kamers en geeft nieuwe berichten door aan BlueFlame |
| GitHub-ronde | Kijkt elk uur naar nieuwe meldingen en bijdragen |
| Machinewachter | Let op geheugen en op wijzigingen in de gedeelde code |
| Dienstrooster | Start vaste klussen: de ochtendsamenvatting, de terugblik, de avondronde, het nachtelijk opruimen en de stand per vier uur |
| Draaiboeken | Beschrijven het opstarten, de dag van de Coordinator en de dagelijkse release |

## De ontwikkelstraat

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  A["📋 Task with<br/>requirements"]:::agent --> B["⚙️ Own work folder,<br/>failing test first"]:::agent --> C["🤖 Host tests<br/>and checks"]:::gate --> D["👓 Review"]:::gate --> E["⚙️ Build,<br/>one at a time"]:::agent --> F["🔬 Bench test"]:::gate --> G["📚 Added to the<br/>shared code"]:::agent --> G2["🔬 Release build<br/>and trial run"]:::gate --> H{"🧭 Stable?<br/>Robert's yes"}:::human --> I["📦 Publish and<br/>read back"]:::ship
```

| Stap | Wie | Waarmee |
|---|---|---|
| Taak met eisen | 📐 🚦 📚 | `backlog` |
| Eigen werkmap, eerst een test die faalt | De bouwer | git worktree, `scripts/graph.py` |
| Controles | De bouwer | `scripts/run_tests.py`, `evaluate.py --quick` |
| Review | 👓, bij ontwerpvragen 📐, bij schermen 🎨 | Alleen lezen |
| Bouwen | De bouwer zelf. Er is geen aparte bouw-agent | `build.bat` of `build.sh`, met één slot voor de hele laptop |
| Keuren | 🔬 | `scripts/ota_flash.py`, `scripts/bench_check.py`, het logboek |
| Toevoegen aan de gedeelde code | 📚 Docs in OMP, als enige | `.githooks/`, `scripts/push_check.py` |
| De uitgave bouwen en laten proefdraaien | De bouwer en 🔬 | Dezelfde middelen, nu op de gedeelde code. Dit bestand wordt uitgebracht |
| Uitbrengen | 🚦, stabiel alleen na Roberts "ja" | `/beta-release-2x`, `/release-2x` |

Elke stap staat uitgewerkt in [Alle workflows](agentic-workflows.md).

## Zelf ontwikkelde vaardigheden

Een **vaardigheid** (skill) is een draaiboek dat een agent met één opdracht start.

| Vaardigheid | Wat doet die? |
|---|---|
| `/implement-next-task` | Pakt de volgende taak en maakt die helemaal af |
| `/check_otgw_issues`, `/backlog_discord` | Lopen Discord, GitHub en Tweakers na, en beantwoorden wat openstaat |
| `/analyze-capture` | Zoekt uit wat er in een meting van een tester gebeurt, met grafieken |
| `/dl-remote-telemetry` | Haalt gedeelde meetgegevens op en maakt er grafieken van |
| `/beta-release-2x`, `/release-2x` | Brengen een testversie of een stabiele versie uit |
| `/update-docs-2x` | Werkt de documentatie bij |
| `/translate_webui_otgw-firmware` | Vertaalt de schermen, met twee kritische lezers |
| `/firmware-design-handoff` | Draagt een ontwerp over aan de bouwers |
| `/flash` | Flasht zelf niets, maar verwijst naar de keurmeester |

Voor de 1.x-versies verwijzen `/beta-prerelease`, `/release` en `/update-docs` naar hun eigen werkmap. Buiten dit project gebruikt het team **adr-kit**, een eigen hulpmiddel van Robert voor ontwerpbesluiten, en **KennisBank**, het geheugen over sessies heen.

## Gereedschap dat toeval uitsluit

Een agent geeft op dezelfde vraag niet altijd hetzelfde antwoord. Een script wel. Daarom is alles wat precies moet, vastgelegd in programma's. De agent kiest wanneer hij ze gebruikt, maar bepaalt de uitkomst niet.

| Gereedschap | Wat het vastlegt |
|---|---|
| `build.bat`, `build.sh` | Eén manier van bouwen, één bouwbeurt tegelijk, hooguit zes rekentaken |
| `scripts/run_tests.py` | Draait alle tests op de computer op dezelfde manier |
| `evaluate.py --quick` | Ruim honderd controles op de regels van het project |
| `scripts/graph.py` | Laat zien wie een functie gebruikt, voordat iemand die verandert |
| `scripts/check_static_ram.py` | Houdt het vaste geheugengebruik onder een vastgelegde grens |
| `scripts/check_app_size.py` | Waarschuwt als de firmware te groot wordt voor het kastje |
| `.githooks/`, `scripts/check_push_gate.py` | Houden wijzigingen tegen zonder taak, firmware zonder nieuw versienummer, en teksten met adressen of andere privégegevens |
| `scripts/check_done_gate.py` | Weigert een taak als "klaar" terwijl er nog een eis openstaat zonder uitleg |
| `scripts/buildledger.py` | Het logboek per versie. Zonder regel geen bewijs |
| `scripts/gate.py` | Draait de tests van één onderdeel en schrijft de uitslag in het logboek |
| `scripts/ota_flash.py`, `flash_otgw` | Zetten firmware op een kastje en bewaren de instellingen |
| `scripts/bench_check.py` | Voert een vaste lijst controles uit op een echt kastje |
| `scripts/beta_publish.py` | Brengt alleen het bestand uit dat heeft proefgedraaid, en controleert de downloads daarna |
| `backlog` | De enige manier om een taak te lezen of te wijzigen |

Een paar hulpmiddelen staan alleen op de laptop en niet in deze repo. `limits.py` bepaalt of er genoeg geheugen vrij is om te bouwen. `wrapproof.py` onderzoekt een gebouwd bestand en toont aan dat elke bewerking op het flashgeheugen langs onze eigen tussenfunctie loopt. De scripts achter de wachters en BlueFlame staan daar ook.

## Afspraken die elkaar nu tegenspreken

Het team verandert sneller dan de regels op papier. Bij het schrijven vielen deze verschillen op. Waar dat kon, volgt dit document de nieuwste afspraak. Robert bepaalt wat er echt geldt.

| Vraag | Hier staat | Daar staat |
|---|---|---|
| Wie stuurt Robert een privébericht? | De Coordinator, of BlueFlame op verzoek (`docs/guides/session-roles.md`) | Alleen BlueFlame, als één stem (afspraak van 1 januari) |
| Mag BlueFlame zelf antwoorden? | Alleen tekst die de Coordinator heeft goedgekeurd (`CLAUDE.md:18`) | Een eenvoudige, controleerbare vraag mag direct (afspraak van 30 december) |
| Wie vraagt de reviewer om een review? | Alleen de Coordinator (`roles.json`) | De bouwer rechtstreeks (afspraak van 1 januari) |
| Loopt een overdracht via de Coordinator? | Ja, bijvoorbeeld van Architect naar Dev (`docs/guides/session-roles.md`) | Nee, rechtstreeks mag (afspraak van 1 januari) |
| Wie voegt werk toe aan de gedeelde code? | De bouwer, na de keuring (`CLAUDE.md:23`) | Alleen Docs in OMP (`docs/guides/agent-build-and-bench.md:7`) |
| Wie werkt een taak bij? | Iedereen zijn eigen taak, met de `backlog`-opdracht (`CLAUDE.md:20`) | Alleen Docs in OMP schrijft in de takenlijst (teambericht van 1 januari) |
| Hoe lang draait een beta proef? | Een kwartier (`.claude/skills/beta-release-2x/SKILL.md:68-74`) | Een uur (werkafspraken van 30 december) |
| Wie deelt een alpha? | De Coordinator schrijft het bericht (`.claude/rules/discord.md:30`) | Docs plaatst de versie (`docs/guides/session-roles.md`) |
| Waar krijgt Sergeant D zijn SAT-vragen? | `#alpha-testing` (`docs/guides/discord-mcp-server.md:42`) | `#dev-sat-mqtt` (overdracht van BlueFlame, 21 december) |

**Opgelost sinds 21 december:** een testaanvraag gaat rechtstreeks naar de Bench-tester (`CLAUDE.md:23`), een bouwbeurt gebruikt hooguit zes rekentaken (`docs/process/directive-changelog.md:52`), de tijden van de beta liggen vast (`.claude/skills/beta-release-2x/SKILL.md:50`), en het is duidelijk wanneer ervaring bij gebruikers een test op een apparaat mag vervangen (`CLAUDE.md:21`).

## Woordenlijst

| Woord | Betekenis |
|---|---|
| **Agent** | Een AI-collega met een eigen vak, die zelfstandig aan opdrachten werkt |
| **Alpha, beta, stabiel** | Drie soorten versies, van heel nieuw naar goed beproefd |
| **Discord** | Chatprogramma met aparte kamers per onderwerp |
| **Firmware** | De software in een apparaat |
| **GitHub** | De website waar de code en de downloads staan |
| **Claude Code, OMP** | De twee programma's waarin de agents draaien |
| **Maintainer** | De eigenaar en eindverantwoordelijke van een project |
| **OTGW** | OpenTherm Gateway, het kastje tussen thermostaat en ketel |
| **Proefdraaien** (soak) | Een versie een vaste tijd ononderbroken laten draaien op een testkastje |
| **SAT** | Smart Autotune Thermostat, onze slimme ketelregeling |
| **Sessie** | Eén draaiende agent. Een rol kan meer dan één sessie hebben |

## Bronnen

Stand van de code: `dev` @ `328536097`, 1 januari 2027. Taak: TASK-4039, als vervolg op TASK-3653. De rollen komen uit `roles.json`. De samenwerking, de evaluatie en de review van de Coordinator komen uit het draaiboek, de werkafspraken en de dagelijkse terugblikken van 27 december tot en met 1 januari. Die staan niet in deze openbare repo. Welke sessies er liepen en op welk model (Claude Opus 5.6 is in beide programma's ingesteld), is op 1 januari op de laptop zelf bekeken.

| Onderwerp | Bron |
|---|---|
| Wie beslist wat, vragen aan Robert | `CLAUDE.md:18-19` |
| SAT en Sergeant D, de 24-uursregel | `.claude/rules/sat-ground-truth.md:20-36` |
| Kanalen, meldingen en antwoorden | `.claude/commands/check_otgw_issues.md:5-48`; `.claude/commands/backlog_discord.md:14-36` |
| De persona's | `roles.json`; `docs/guides/session-roles.md`; draaiboek |
| Bewijs, bouwen en testen | `CLAUDE.md:20-23`; `docs/guides/agent-build-and-bench.md:5-13`, `:168-170` |
| Een tweede lezer | `.claude/skills/implement-next-task/SKILL.md:217-222` |
| Alpha | `.claude/rules/discord.md:25-30` |
| Beta en stabiel | `.claude/skills/beta-release-2x/SKILL.md:50-85`; `.claude/skills/release-2x/SKILL.md:67-75` |
| Automatische controles | `.githooks/README.md` |
| Gereedschap | De beschrijving boven in elk script in `scripts/` |

De uitgebreide technische naslag staat in [`agentic-setup-reference-2026-12-21.md`](agentic-setup-reference-2026-12-21.md). Die naslag, de [geek-versie](agentic-setup-geek.html) en de overzichtsplaat beschrijven nog de stand van 21 december. Spreken ze dit document tegen, dan geldt dit document.

**Bijwerken?** Verandert er een rol in `roles.json`, pas dan de persona-kaart, de teamtabel en de diagrammen aan, met hetzelfde icoon. Neem geen persoonsgegevens, netwerkadressen of inhoud van het besluitenboek over.
