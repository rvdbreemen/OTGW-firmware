# Alle workflows: van melding tot nieuwe versie

> Dit hoort bij [Zo maken wij de OTGW-firmware](agentic-setup.md). Daar lees je *wie* er meewerkt. Hier zie je *welke stappen* er worden gezet. De iconen zijn overal hetzelfde. Stand van 1 januari 2027.

**Zo lees je dit document.** Je kunt steeds een laag dieper gaan:

1. [De plaat](#1-de-plaat-alles-op-één-pagina): alles in één oogopslag
2. [De vier fasen](#2-de-vier-fasen): het grote verhaal in vier stappen
3. [De losse workflows](#3-de-losse-workflows): elke route apart, met plaatje
4. [De commando's](#4-de-commandos): wat er wordt ingetypt en wat het doet

---

# 1. De plaat: alles op één pagina

[![Overview of all workflows, from report to release](images/agentic-workflows-overview.png)](images/agentic-workflows-overview.png)

*De plaat is van 21 december. De vertrektijden van de beta daarop gelden niet meer, zie [D2](#d2--beta-voor-iedereen-die-wil-meetesten).*

*Klik voor groot. Ook als [tekening die je scherp kunt vergroten](images/agentic-workflows-overview.svg). De codes, zoals A1 en C2, verwijzen naar de uitwerking hieronder.*

---

# 2. De vier fasen

```mermaid
flowchart LR
  classDef a fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef b fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef c fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef d fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A["📥 A · COME IN<br/>A report becomes a task"]:::a --> B["🧭 B · DECIDE<br/>Only when there is a choice"]:::b --> C["⚙️ C · MAKE<br/>Build it and prove it"]:::c --> D["📦 D · GO OUT<br/>Testers first, then everyone"]:::d
  A -- "no choice needed" --> C
  D -- "new experiences" --> A
```

| Fase | Vraag | Workflows |
|---|---|---|
| 📥 **A. Binnenkomen** | Wat is er aan de hand? | [A1](#a1--een-melding-via-discord-of-tweakers) Discord en Tweakers · [A2](#a2--een-issue-op-github) GitHub-issue · [A3](#a3--een-pull-request-iemand-levert-zelf-code-aan) Pull request · [A4](#a4--een-bevinding-van-het-team-zelf) Eigen bevinding · [A5](#a5--sorteren-en-een-taak-maken) Sorteren |
| 🧭 **B. Beslissen** | Gaan we dit doen, en hoe? | [B1](#b1--een-keuze-voorleggen) Een keuze voorleggen |
| ⚙️ **C. Maken** | Werkt het echt? | [C1](#c1--een-taak-kiezen-en-een-plan-maken) Kiezen en plannen · [C2](#c2--maken-en-nakijken) Maken en nakijken · [C3](#c3--keuren-op-een-echt-apparaat) Keuren |
| 📦 **D. Uitbrengen** | Wie krijgt het wanneer? | [D1](#d1--alpha-voor-vaste-testers) Alpha · [D2](#d2--beta-voor-iedereen-die-wil-meetesten) Beta · [D3](#d3--stabiel-voor-iedereen) Stabiel · [D4](#d4--terugkoppelen) Terugkoppelen |

**Eén regel geldt voor elke route: zonder taak geen werk.** Hoe een melding ook binnenkomt, ze wordt eerst een taak. Zo raakt niets kwijt en is altijd na te lezen waarom iets is veranderd.

## Welke route neemt mijn melding?

| Ik heb... | Route |
|---|---|
| Een storing gemeld op Discord | A1 → A5 → C1 → C2 → C3 → D1 → D2 → D4 |
| Een storing gemeld op GitHub | A2 → A5 → en verder hetzelfde |
| Een idee of wens | A1 of A2 → A5 → **B1 (Robert)** → alleen verder na een ja |
| Een opmerking over de regeling van SAT | A1 → A5 → **B1 (Sergeant D)** → C1 → ... |
| Zelf code geschreven | A3 → controle en keuring → **Robert beslist** → D1 |
| Alleen een vraag | A1 of A2 → antwoord, klaar |

---

# 3. De losse workflows

## 📥 Fase A: binnenkomen

### A1 · Een melding via Discord of Tweakers

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  U["👥 Someone writes<br/>a message"]:::human --> R["🔥 🚦 It is read"]:::bot --> Q{"What is it?"}:::gate
  Q -- "a question" --> A["🔥 Answer it<br/>in the same place"]:::bot
  Q -- "unclear" --> V["🔥 Ask what<br/>is meant"]:::bot
  Q -- "something is broken" --> M["🔥 Ask for<br/>a measurement"]:::bot --> S["🚦 Go to A5"]:::agent
  Q -- "a wish" --> S
```

- 🚦 de Coordinator leest en sorteert, 🔥 BlueFlame antwoordt.
- Op Tweakers leest het team alleen mee. Antwoorden kan daar niet.
- Een ronde begint met de vraag: *is er nog iemand die geen antwoord kreeg?*

### A2 · Een issue op GitHub

Een **issue** is een melding op de website waar de code staat.

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  I["👥 New issue"]:::human --> K{"🚦 Already<br/>known?"}:::gate
  K -- "yes" --> N["Add the news to<br/>the existing task"]:::agent
  K -- "no, a fault" --> H["Task with<br/>high priority"]:::agent
  K -- "no, a wish" --> W["Task that waits<br/>for 🧭 Robert"]:::agent
  K -- "no, a question" --> A["Answer it<br/>on GitHub"]:::agent
```

Vóór elke nieuwe klus wordt gekeken of er iets nieuws op GitHub staat. De taak bevat altijd een link naar het issue, zodat dezelfde melding nooit twee keer wordt opgepakt.

### A3 · Een pull request: iemand levert zelf code aan

Bij een **pull request**, kortweg PR, stelt iemand een kant-en-klare wijziging voor.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  P["👥 Someone offers code"]:::human --> A["🤖 Automatic checks<br/>and a first review"]:::gate
  P --> T["🚦 A task: review this PR"]:::agent
  A --> R["👀 The team reads it<br/>in a separate work folder"]:::agent
  T --> R
  R --> B["🔬 Tried on a real device,<br/>if it changes the firmware"]:::gate
  B --> C["💬 Findings are placed<br/>with the PR"]:::agent
  C --> D{"🧭 Robert:<br/>accept it?"}:::human
  D -- "yes" --> M["📦 Added, and the maker<br/>is named"]:::ship
  D -- "not yet" --> P
```

Werk van een ander overnemen mag het team nooit zelf beslissen. Dat doet 🧭 Robert, per keer.

### A4 · Een bevinding van het team zelf

Veel taken komen niet van buiten. Het team loopt er tijdens het werk zelf tegenaan.

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  T["🔬 A test on a device fails"]:::agent --> Q
  R["👀 A review finds a mistake"]:::agent --> Q
  X["🎨 A screen is confusing"]:::agent --> Q
  M["🏠 A tester's measurement<br/>shows something odd"]:::agent --> Q
  D["🚦 The daily look back<br/>finds a weak spot"]:::agent --> Q
  Q{"Does it belong to<br/>the current task?"}:::gate
  Q -- "yes" --> F["Fix it now,<br/>before going on"]:::agent
  Q -- "no" --> N["Make a new task: A5"]:::agent
```

Zo blijft een klus klein, en verdwijnt een bijvangst niet uit beeld.

### A5 · Sorteren en een taak maken

Hier komen alle routes samen.

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  I["A1 · A2 · A3 · A4"]:::agent --> K{"🚦 Do we already<br/>have a task?"}:::gate
  K -- "yes" --> N["Add the new information"]:::agent
  K -- "no" --> T["📐 Architect writes the task:<br/>what is wrong, and when is it solved?"]:::agent
  T --> S{"What kind?"}:::gate
  S -- "fault" --> C["Ready to be picked up: C1"]:::agent
  S -- "wish or idea" --> B["Waits for 🧭 Robert: B1"]:::human
  S -- "how SAT behaves" --> D["Waits for 🎖️ Sergeant D: B1"]:::human
```

**Wat staat er in een taak?** Wat er mis is, waar de melding vandaan komt, en een lijstje met eisen. Pas als elke eis is *aangetoond*, is de taak af.

**De levensloop van een taak:**

```mermaid
stateDiagram-v2
  direction LR
  [*] --> ToDo
  ToDo --> InProgress: someone picks it up
  InProgress --> InReview: work is ready, last check
  InReview --> Done: every requirement is proven
  InProgress --> Done: every requirement is proven
  InReview --> InProgress: something is still wrong
  Done --> [*]
  ToDo: To Do
  InProgress: In Progress
  InReview: In Review
```

## 🧭 Fase B: beslissen

### B1 · Een keuze voorleggen

```mermaid
flowchart TB
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  V["📐 One question, the choices,<br/>what each choice means, and our advice"]:::agent --> Q{"About what?"}:::gate
  Q -- "scope, timing, public" --> C["🔥 Private message"]:::bot --> R["🧭 Robert answers"]:::human
  Q -- "how SAT behaves" --> B["🔥 Question on Discord"]:::bot --> S["🎖️ Sergeant D answers"]:::human
  B -. "no answer in 24 hours" .-> R2["🧭 Robert, or our own advice.<br/>Sergeant D can still change it"]:::human
  R --> W["📚 Written down first"]:::agent
  S --> W
  R2 --> W
  W --> G["Then to C1"]:::agent
```

Terwijl een vraag openstaat, gaat het team verder met ander werk.

## ⚙️ Fase C: maken

### C1 · Een taak kiezen en een plan maken

**In welke volgorde wordt er gekozen?**

| | Eerst dit |
|:---:|---|
| 1 | Werk dat bijna af is |
| 2 | Storingen en PR's die via GitHub binnenkwamen |
| 3 | De rest, op belangrijkheid |
| ⏸️ | Overgeslagen: taken die wachten op een besluit, een tester of een apparaat |

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  K["🚦 Pick the task"]:::agent --> O{"Is there a screen<br/>or a text in it?"}:::gate
  O -- "yes" --> X["🎨 UX designer<br/>sketches it first"]:::agent --> P
  O -- "no" --> P["⚙️ 🖥️ Write the plan:<br/>what, how, and how to prove it"]:::agent
  P --> Z["👀 The plan is read<br/>critically"]:::gate
  Z --> S{"Does SAT behave<br/>differently after this?"}:::gate
  S -- "yes" --> D["🎖️ Sergeant D's OK first,<br/>see B1"]:::human --> M["Go to C2"]:::agent
  S -- "no" --> M
```

### C2 · Maken en nakijken

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef bad fill:#fde4e1,stroke:#b42318,color:#151a1f
  classDef good fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  R["🔴 Show the fault<br/>in the old version"]:::bad --> F["⚙️ 🖥️ Make<br/>the change"]:::agent --> G["🟢 Show it is gone<br/>in the new version"]:::good --> A["🤖 Automatic<br/>checks"]:::gate --> E["👀 A colleague<br/>looks for mistakes"]:::gate --> B["Go to C3"]:::agent
  A -. "not good" .-> F
  E -. "not good" .-> F
```

**Hoe streng is de controle?** Dat hangt af van wat er mis kan gaan:

| Risico | Bijvoorbeeld | Controle |
|---|---|---|
| 🔴 **Hoog** | De ketelregeling, updates, beveiliging | Een zware review én een tweede lezer |
| 🟡 **Midden** | Schermen, koppelingen met je slimme huis | Eén gerichte review |
| 🟢 **Laag** | Teksten en handleiding | De automatische controles |

### C3 · Keuren op een echt apparaat

```mermaid
flowchart TB
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  L["👀 A second colleague reads<br/>the final change"]:::gate --> S["🚦 Turn to build<br/>one at a time"]:::gate --> B["⚙️ Put the new version together"]:::agent --> V["🔬 Install it on a test device"]:::agent --> C{"🔬 Right version,<br/>and does it do<br/>what was promised?"}:::gate
  C -- "no" --> T["Back to C2"]:::agent
  C -- "yes" --> P["📚 Docs adds it to<br/>the shared code"]:::gate --> D["Go to D1"]:::ship
```

Alles wat met een versie gebeurt, komt in een **logboek**: wie bouwde hem, wat is er getest, en wat *niet*. Staat het er niet in, dan telt het niet mee.

*Wijzigingen in alleen teksten of de handleiding slaan de keuring over.*

## 📦 Fase D: uitbrengen

### D1 · Alpha: voor vaste testers

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  A["🔬 Approved version"]:::agent --> B["📦 Placed in<br/>#alpha-testing"]:::ship --> C["🚦 A note in plain words:<br/>what changed, what is not tested yet"]:::agent --> D["🏠 Testers try it"]:::human --> E["New reports: A1"]:::agent
```

### D2 · Beta: voor iedereen die wil meetesten

Een beta vertrekt zodra er een geschikte versie klaar is. Wat niet op tijd klaar is, gaat met de volgende mee.

```mermaid
flowchart LR
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A["🚦 Collect everything<br/>that is approved"]:::agent --> B["📚 Write what is new<br/>in plain language"]:::agent --> C["⚙️ Build the<br/>release version"]:::agent --> D["🔬 Let it run for<br/>15 minutes"]:::gate
  D -- "no problems" --> E["📦 Publish<br/>between 07:00 and 22:00"]:::ship --> F["🔥 Go to D4"]:::agent
  D -- "a problem" --> G["Wait for<br/>the next train"]:::gate
```

- Wat proef heeft gedraaid, is *exact* wat er wordt uitgebracht. De proef duurt minstens een kwartier; alleen Robert kan hem inkorten.
- Tussen twee beta's zit minstens twee uur, en tussen 22:00 en 07:00 vertrekt er geen.
- Altijd de nieuwste versie die klaar is. Een ingehaalde versie vervalt.
- Hebben gebruikers echt last van een fout, dan kan er een extra beta tussendoor.

### D3 · Stabiel: voor iedereen

```mermaid
flowchart LR
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  classDef agent fill:#d9eff4,stroke:#0e7490,color:#151a1f
  classDef gate fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  classDef ship fill:#e3f1e4,stroke:#2f7d32,color:#151a1f
  A["📦 Improvements that<br/>passed their tests"]:::ship --> B["⚙️ Build the exact<br/>release file"]:::agent --> C["🔬 Let it run for<br/>75 minutes"]:::gate --> D{"🧭 Robert:<br/>go?"}:::human --> E{"🧭 Robert:<br/>is the text right?"}:::human --> F["📦 Publish"]:::ship --> G{"🧭 Robert:<br/>announcement OK?"}:::human --> H["🔥 News in Dutch<br/>and English"]:::agent
```

Robert kijkt hier op drie momenten mee. Zonder zijn ja gebeurt er niets.

- Het bestand dat heeft proefgedraaid, is precies het bestand dat wordt uitgebracht.
- Een grote versie is eerst beta geweest. Een kleine verbeterversie mag die stap overslaan.
- Het plan is hooguit één kleine versie per dag, met één of twee verbeteringen. Is iets niet klaar, dan schuift het een dag op.

### D4 · Terugkoppelen

```mermaid
flowchart LR
  classDef bot fill:#dbeafe,stroke:#1d4ed8,color:#151a1f
  classDef human fill:#fde7d9,stroke:#c2410c,color:#151a1f
  R["📦 A new version is out"]:::bot --> B["🔥 BlueFlame"]:::bot
  B -- "what is new" --> A["👥 Everyone in the channel"]:::human
  B -- "your request is in it" --> T["🏠 Who asked for it"]:::human
  B -- "this changed in SAT" --> S["🎖️ Sergeant D"]:::human
```

Daarmee is de cirkel rond: wie iets meldde, hoort wat ermee is gedaan.

## 🧰 Hulproutes

Deze lopen naast de hoofdroute en worden gebruikt wanneer dat nodig is.

| Route | Wanneer | Stappen | Wie |
|---|---|---|:---:|
| **S1. Een meting uitpluizen** | Een tester stuurt een opname | Veilig opslaan → feiten tellen → uitleggen op volgorde van tijd → grafieken maken → nakijken → delen | 🔥 🚦 |
| **S2. Handleiding bijwerken** | Een functie is klaar, of er komt een release aan | Bepalen wat er veranderde → taak maken → hoofdstukken bijwerken → controleren | 📚 |
| **S3. Vertalen** | Er komt een taal of nieuwe tekst bij | Woordenlijst → vertalen → twee kritische lezers → eindredactie → controle | 🖥️ |
| **S4. Gegevens op afstand bekijken** | We willen zien hoe een deelnemend kastje het doet | Gegevens ophalen → grafieken maken → uitleg over de regeling | 📊 🧰 |
| **S5. Dagelijkse terugblik** | Elke ochtend | Wat ging er mis? → verbetering doorvoeren → aan Robert melden | 🚦 |

---

# 4. De commando's

Een **commando** is een kant-en-klaar draaiboek. Eén opdracht start een hele reeks stappen.

| Commando | In gewone taal | Workflows |
|---|---|---|
| `/check_otgw_issues` | "Kijk op Discord, GitHub en Tweakers of er iets nieuws is" | A1, A2, A5 |
| `/backlog_discord` | "Beantwoord open berichten en vragen over taken op Discord" | A1, D4 |
| `/implement-next-task` | "Pak de volgende taak en maak hem helemaal af" | A2, A3, C1, C2, C3, D1 |
| `/analyze-capture` | "Zoek uit wat er in deze meting gebeurt" | S1 |
| `/beta-release-2x` | "Breng een openbare testversie uit" | D2, D4 |
| `/release-2x` | "Breng een definitieve versie uit" (alleen na een ja) | D3, D4 |
| `/update-docs-2x` | "Werk de handleiding bij" | S2 |
| `/translate_webui_otgw-firmware` | "Vertaal de schermen" | S3 |
| `/dl-remote-telemetry` | "Haal de gegevens van dit kastje op en maak grafieken" | S4 |

Zo grijpen ze in elkaar:

```mermaid
flowchart LR
  classDef c fill:#ffffff,stroke:#0e7490,color:#151a1f
  classDef d fill:#fdf0d5,stroke:#a15c00,color:#151a1f
  A["/check_otgw_issues<br/>/backlog_discord"]:::c -- "new tasks" --> B["/implement-next-task"]:::c -- "approved versions" --> C["/beta-release-2x"]:::c -- "the best beta" --> D["/release-2x"]:::d
  E["/analyze-capture"]:::c -- "evidence" --> B
  F["/update-docs-2x"]:::c -- "texts" --> C
  F --> D
```

Voor de oude 1.x-versies bestaan aparte commando's, `/beta-prerelease` en `/release`.

---

## Wat hier nog niet strak geregeld is

- **Wie maakt de taak?** Volgens `/check_otgw_issues` doet 📐 de Architect dat. Volgens `/implement-next-task` doet degene die GitHub naloopt het zelf. Volgens de werkafspraken van eind december maakt 📚 Docs in OMP alle nieuwe taken aan.
- **Lossen `/check_otgw_issues` en `/implement-next-task` elkaar af of overlappen ze?** Allebei kijken ze op GitHub.
- **De duur van de beta-proef** staat in het releasevoorschrift anders dan in de werkafspraken. Zie [het hoofddocument](agentic-setup.md#afspraken-die-elkaar-nu-tegenspreken). Hier staat het releasevoorschrift.

## Bronnen

| Workflow | Bron |
|---|---|
| A1, A5 | `.claude/commands/check_otgw_issues.md:5-48`; `.claude/commands/backlog_discord.md:27-36` |
| A2, A3 | `.claude/skills/implement-next-task/SKILL.md:51-100`; `.github/workflows/build.yml`, `evaluate.yml`, `claude-code-review.yml` |
| A4 | `.claude/skills/implement-next-task/SKILL.md:223-225`; draaiboek van de Coordinator (dagelijkse terugblik) |
| B1 | `CLAUDE.md:18-19`; `.claude/rules/sat-ground-truth.md:23-26` |
| C1 | `.claude/skills/implement-next-task/SKILL.md:102-187`; draaiboek §10b (eerst het ontwerp) |
| C2 | `.claude/skills/implement-next-task/SKILL.md:189-225` |
| C3 | `docs/guides/agent-build-and-bench.md:7-11`, `:63-76`, `:119-122` |
| D1 | `.claude/rules/discord.md:16-22`; `.claude/skills/implement-next-task/SKILL.md:248-288` |
| D2 | `.claude/skills/beta-release-2x/SKILL.md:50-85` |
| D3 | `.claude/skills/release-2x/SKILL.md:40-85` |
| D4 | `.claude/skills/beta-release-2x/SKILL.md:492` |
| S1-S4 | `.claude/skills/analyze-capture/SKILL.md`, `update-docs-2x`, `translate_webui_otgw-firmware`, `dl-remote-telemetry` |

De regelnummers bij D2, D3 en D4 zijn op 1 januari 2027 nagekeken. De andere zijn van 21 december 2026 en kunnen verschoven zijn.
