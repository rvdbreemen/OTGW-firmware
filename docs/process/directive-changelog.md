# Maintainer directive changelog

Dated maintainer directives that shaped the agent instructions, where each one lives now, and which earlier
directive it replaced. Started by TASK-1631 (2026-11-05), when CLAUDE.md was split into a core plus
`.claude/rules/` and `docs/guides/`. The running instruction text states only the rule in force; the history
lives here.

## Directives in force

| Date | Directive | Lives in |
|---|---|---|
| 2026-06-19 | One line, no stray sub-branches; delete a parallel lane right after merging | `docs/guides/worktrees.md`, CLAUDE.md summary |
| 2026-06-20 | Branch model: `dev` = 2.x default, `otgw-1.x.x` = 1.x, `main` = latest public release | AGENT-CORE block |
| 2026-07-05 | Build and flash only through the wrappers, never `python build.py` / `flash_esp.py` | CLAUDE.md "Build, flash and bench", `docs/guides/agent-build-and-bench.md` |
| 2026-10-14 | Reuse open source before building your own | CLAUDE.md "Design Principles" |
| 2026-10-20 | `/implement-next-task` replaces the plan wait with an advisor self-review | CLAUDE.md "Tasks" |
| 2026-11-21 | SAT ground truth: our implementation plus the recorded decisions of Sergeant D and Robert is leading; Alex Wijn's SAT (`other-projects/SAT-develop/`) is a reference; comparisons for Sergeant D are factual, with pros, cons and a recommendation, and use field data, replays of both implementations, the OpenTherm spec and the low-load application notes | `.claude/rules/sat-ground-truth.md`, AGENT-CORE block |
| 2026-11-28 | SAT reference: always compare with Alex Wijn's latest 5.x release; the snapshot `other-projects/SAT-develop/` follows that release (5.1.0 = 9c2fad9) instead of `develop`. Robert: "From now on always compare to latest SAT component from Alexwijm 5.x. Sync latest version to other project store." The ranking of ADR-292 is unchanged (register entries 536, 537) | `.claude/rules/sat-ground-truth.md`, AGENTS.md ground-truth block, `other-projects/README.md` |
| 2026-10-23 | Record every Sergeant D decision first; check SAT decisions against the register | `.claude/rules/sat-ground-truth.md` |
| 2026-10-24 | Resolve unclear SAT behaviour by questioning Sergeant D step by step | `.claude/rules/sat-ground-truth.md` |
| 2026-10-24 | Flash over WiFi OTA first, USB only with `--migrate --host` | `docs/guides/agent-build-and-bench.md`, CLAUDE.md summary |
| 2026-10-25 | Pace SAT questions to Sergeant D's presence | `.claude/rules/sat-ground-truth.md` |
| 2026-10-29 | One build at a time machine-wide, esp32-combo only on `dev` (the job cap of that day is replaced, see 2026-12-19) | `docs/guides/agent-build-and-bench.md`, CLAUDE.md summary |
| 2026-11-11 | Only the bench-tester agent flashes and bench-tests; the developer builds and pushes after its OK; the bench-tester ticks the bench ACs (TASK-1826) | AGENT-CORE block, CLAUDE.md "Build, flash and bench", `docs/guides/agent-build-and-bench.md`, the implement-next-task, beta-release-2x and release-2x skills |
| 2026-10-29 | Every alpha tag on `dev` is published, also when another session built it | `.claude/rules/discord.md` |
| 2026-10-30 | Per-task cadence: bench-test every firmware task before its zip is published (since 2026-11-11 the bench-tester agent runs that bench test; since 2026-12-24 in a shared build, see "One round per candidate") | `docs/guides/agent-build-and-bench.md`, CLAUDE.md summary |
| 2026-11-01 | `release/2.x` is the stable 2.x line (TASK-1545) | CLAUDE.md "Git push policy" |
| 2026-11-12 | Questions to Robert go by Discord DM, never as an interactive CLI question; since 2026-11-26 DM is the default and an interactive round counts for that batch only (TASK-1829) | AGENT-CORE block ("Roles", "DM default"), CLAUDE.md "Design Principles" |
| 2026-11-14 | Standing permission for 2.x public betas: the coordinator invokes `/beta-release-2x` itself in its publish window (since 2026-12-24: at most one public beta per 2 hours, 07:00 to 22:00); stable releases keep the per-action yes (TASK-1948) | AGENT-CORE block (hard-stop exception), `.claude/skills/beta-release-2x/SKILL.md` (model invocation allowed) |
| 2026-11-16 | 2.0.0 stable gate = TASK-1740 (entry-386 criterion, target Sat 21 Nov if the Wed-Fri field runs are clean); the SAT low-load epic TASK-1412 and its full gate move to 2.1.0, 2.0.0 keeps only TASK-1412.24 (field-run request), TASK-1412.25 (the Wed-Fri runs) and the host LL contract (Robert, DM 1571910380756668488) | TASK-1740, TASK-1412 |
| 2026-11-20 | Explain the number, and sequence verifiable units (from the pstack principles) | CLAUDE.md and AGENTS.md "Design Principles" |
| 2026-12-24 | Soak length: 15 minutes for a task, a public beta and a release candidate; 75 minutes only for a stable release. Longer running time comes from the remote telemetry of testers. Robert, typed, 11:15: "Breng maximale soak tijd op 15min. Alleen voor een echte release gaan we lang soak van 75min doen." ("echte release" is read as the stable release) | `.claude/skills/beta-release-2x/SKILL.md` ("Soak levels"), `.claude/skills/release-2x/SKILL.md` (Phase 0), `docs/guides/agent-build-and-bench.md`, `scripts/beta_publish.py`, `scripts/buildledger.py` |
| 2026-12-24 | One round per candidate: one build with everything that is ready (the shared build is the normal case), one full test run on the final commit, no test twice on unchanged input. Robert, typed, 11:13: "Dit moet wel de nieuwe standaard worden om ontwikkeling te versnellen. Je test erg veel en dat is kostbare tijd."; interactive, 14:13, on this reading and on the shared build: "Ja, zo vastleggen (Recommended)" | `docs/guides/agent-build-and-bench.md` ("One round per candidate", "Per-task cadence", "Full test sweep"), `docs/guides/test-runner.md`, AGENTS.md ("Per-task cadence") |
| 2026-11-26 | A status message that says committed, pushed or build started quotes the command output of that moment | AGENT-CORE block ("Status reports") |
| 2026-11-26 | Times, dates and numbers of Robert or Sergeant D are quoted verbatim with the message id (Robert, DM 1575388608725000225) | `.claude/rules/discord.md` |
| 2026-11-26 | The soak preflight uses the bench's own MQTT broker; since 2026-12-11 one fixed broker owned by the bench-tester | `docs/guides/agent-build-and-bench.md` ("Soak preflight"), `.claude/skills/beta-release-2x/SKILL.md` |
| 2026-12-24 | Public betas: at most one per 2 hours, published between 07:00 and 22:00; the candidate is the newest build that is ready at the moment of publishing, an overtaken candidate lapses; bench checks and the soak stay. Robert, typed, 11:13: "Breng publieke beta tempo terug naar elke 2uur. Ipv elk uur." Earlier that day: "Ik wil dat je build releases als ze er zijn.  Dus als je ingehaald wordt. Dan brengt je uit wat er op dat moment klaar is. Niet een oudere versie. Die vervalt dan." and "Mails mogen elk uur uitkomen, publieke beta-mails, als ze beschikbaar zijn. Tussen 7 uur 's morgens en 10 uur 's avonds." ("mails" is read as builds). Interactive, just before 09:51: the text of the core block "Ja, zo overnemen (Recommended)", the cut times of the release train out "Ja, vervallen (Recommended)" | AGENT-CORE block hard-stop exception (CLAUDE.md, AGENTS.md, `.github/copilot-instructions.md`), `.claude/skills/beta-release-2x/SKILL.md` (CHECKPOINT 1), `scripts/beta_publish.py` |
| 2026-11-27 | Beta release notes: always say which builds are in the beta and what was added, completely, in plain language without programming terms; short plain head first, per-range test provenance in an appendix (TASK-2969 R4) | `.claude/skills/beta-release-2x/SKILL.md` (Phase 1) |
| 2026-11-27 | The OpenTherm Gateway OTGW32 is one of the two supported hardware configurations for firmware 2.0 and may be named in docs and on GitHub; silent launch: no Discord announcement of the hardware until Robert says so (replaces the 2026-11-22 "prototype board" wording) | AGENT-CORE block (Discord line), `.claude/skills/beta-release-2x/SKILL.md`, TASK-3115 |
| 2026-11-27 | After every public beta: tell the people who asked for a change, and tell Sergeant D what changed in SAT | `.claude/skills/beta-release-2x/SKILL.md` (Phase 6) |
| 2026-11-29 | Build ledger: per build one file is the single truth; a fact without a line in it is not evidence | AGENT-CORE block, `docs/guides/agent-build-and-bench.md` ("The build ledger"), `scripts/buildledger.py` |
| 2026-11-29 | Second read of the committed diff before a firmware candidate gets its build slot (TASK-3172) | `docs/guides/agent-build-and-bench.md` ("Second read before the build slot") |
| 2026-12-02 | A waiver is the maintainer's own words, quoted in the Final Summary, with the text of the waived AC, the risk that stays and a follow-up task id or "none" (Robert, DM 1577567472222212126) | AGENT-CORE block ("Done needs evidence") |
| 2026-12-05 | SAT is described as "off by default", no longer as experimental (TASK-3281) | `.claude/skills/beta-release-2x/SKILL.md`, `scripts/beta_publish.py` (required section) |
| 2026-12-07 | The pinned thermo-nova code and `thermo-nova-spec.md` are history; the SAT reference is the latest 5.x release (ADR-329) | `.claude/rules/sat-ground-truth.md` |
| 2026-12-10 | Every public 2.x beta also pushes the GitHub Pages manifests; standing permission for betas only, a stable release keeps its own yes (Robert, DM 1580549858341818459, TASK-3370) | `.claude/skills/beta-release-2x/SKILL.md`, `scripts/beta_publish.py` |
| 2026-12-10 | Field acceptance criteria may be ticked by a ledger line from remote telemetry, only for new tasks written as field ACs and only after the pilot works (Robert: "A: ja, na een pilot", TASK-3387) | `.claude/skills/dl-remote-telemetry/FIELD-PROOF.md` |
| 2026-12-11 | The ADR judge runs on every commit, without the LLM part (TASK-3398) | `.githooks/pre-commit` |
| 2026-12-11 | The instruction files no longer list the binding ADRs; the ADR frontmatter (`binding: true`) is the list | CLAUDE.md "ADR Guidelines", `tests/test_adr_governance.py` |
| 2026-12-16 | The bench request goes straight to the bench-tester with a copy to the coordinator; candidate artifacts of `lane/**` may go on the bench units (TASK-3464) | AGENT-CORE block, `docs/guides/agent-build-and-bench.md` (the two standing orders) |
| 2026-12-17 | SAT questions: ask Sergeant D first; when he has not answered within 24 hours, follow Robert or our own advice, record it as `SD-AUTO-YYYYMMDD-NN`, tell him and let him correct it (register entry 678; replaces "an open question blocks the implementation, never a guess") | `.claude/rules/sat-ground-truth.md`, AGENTS.md, `docs/sat/decisions/open-questions.md` |
| 2026-12-19 | At most 6 compiler jobs, and two heavy slots: one build plus one test sweep, only while Processor Time is below 60 % and free physical RAM above 16 GB. Robert: "Twee slots en 6 compilerjobs" (TASK-3590) | `docs/guides/agent-build-and-bench.md`, CLAUDE.md "Build, flash and bench", `build.py` |
| 2026-12-21 | The pointer of the OpenTherm library may move, alone in a commit whose subject says "library pointer" (TASK-3643) | `.githooks/README.md`, `scripts/check_push_hygiene.py` |
| 2026-12-22 | Field proof instead of a bench result needs three things: a red/green test, a named public beta, and a field signal that was read back; no complaint is not a signal (the rule of 2026-12-17 with conditions, TASK-3665). Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." | AGENT-CORE block ("Done needs evidence"), `docs/guides/agent-build-and-bench.md` ("Field proof") |
| 2026-12-22 | The soak of a public binary is shorter than the rule (since 2026-12-24: 15 minutes) only with Robert's words for that one release, stated in the notes and followed up in TASK-3482 (TASK-3666) | `.claude/skills/beta-release-2x/SKILL.md`, `scripts/beta_publish.py` (`--soak-waiver`) |
| 2026-12-22 | Release docs of a public beta go into one docs-only commit on top of the soaked candidate; the tag goes there, the asset is the soaked binary (TASK-3667) | `.claude/skills/beta-release-2x/SKILL.md` (Phase 0 and 2) |
| 2026-12-22 | Session roles are written down; the comms session is in the core block; the coordinator chooses technique inside a task and asks first for scope, priority, waivers and hard stops (TASK-3672, TASK-3673) | AGENT-CORE block ("Roles"), `docs/guides/session-roles.md` |
| 2026-12-22 | From Discord only Robert changes status, assignee or priority of a task, and nobody sets Done (TASK-3674) | `.claude/commands/backlog_discord.md` |
| 2026-12-22 | A push to main, and a force-push or delete of a line, are refused by pre-push and by the branch protection on GitHub (TASK-3670) | `.githooks/pre-push`, `scripts/check_protected_push.py` |
| 2026-12-22 | A change of a rule names a task or adds a row here; a warning first (TASK-3671) | `.githooks/commit-msg`, `scripts/check_rule_change.py` |
| 2026-12-22 | Binding ADR tests, instruction tests and the declarative ADR rules run in CI too; an ADR violation is a warning first (TASK-3669) | `.github/workflows/instruction-gates.yml` |
| 2026-12-22 | Build ledgers get a second copy on the NAS after every publish (TASK-3683) | `scripts/ledger_backup.py`, `docs/guides/agent-build-and-bench.md` ("The build ledger") |
| 2026-12-22 | The code graph is kept fresh and is used: before a function changes, in the second read, and for a claim of "never" or "only". Robert: "Ik wil dat je codegraph wel implementeerd, en ook gebruikt." (TASK-3678) | CLAUDE.md, AGENTS.md, `.github/copilot-instructions.md`, `scripts/graph.py` |
| 2026-12-22 | The Done gate for task files keeps warning and does not refuse. Robert, interactive 09:40: "B. Blijven waarschuwen" (replaces the switch to refuse that was planned for 2026-12-16, TASK-3416) | `scripts/check_done_gate.py`, `docs/guides/backlog-cli.md` |
| 2026-12-22 | The SAT and Discord rules load with the files they are about, no longer in every session; the coordinator and the comms session read both at the start. Robert, interactive 09:41: "A. Laden op onderwerp (Recommended)" (TASK-3464) | CLAUDE.md (last section), `.claude/rules/sat-ground-truth.md`, `.claude/rules/discord.md` |

## Replaced directives

| Date | Old directive | Replaced by | Date replaced |
|---|---|---|---|
| 2026-12-24 (morning) | At most one public beta per hour | At most one public beta per 2 hours | 2026-12-24 (11:13) |
| 2026-10-30 | A build per task; tasks that are ready together may share one | The shared build is the normal case | 2026-12-24 (14:13) |
| 2026-11-25 | Soak levels: 15 minutes per task on the bench, 60 minutes on the public release build | 15 minutes for a beta or release candidate, 75 minutes for a stable release | 2026-12-24 (11:15) |
| 2026-12-16 | No validation run is longer than 60 minutes, also not for the stable candidate ("A / altijd 60 min", TASK-3656) | 15 minutes for a beta or release candidate, 75 minutes for a stable release | 2026-12-24 (11:15) |
| 2026-12-16 | Soak class small: 15 minutes for a small change, never for the binary that is published (TASK-3466) | 15 minutes for every beta, no classes | 2026-12-24 (11:15) |
| 2026-12-17 | Landed code in a published beta proves itself in the field when bench results stay away (hard rule, only in task notes) | The same with three conditions, in the core block (TASK-3665) | 2026-12-22 |
| 2026-11-15, 2026-11-27, 2026-12-10 | Permissions to the coordinator to decide and close tasks ("You have my permission", "Je hebt mijn toestemming om zaken af te ronden", "Force them to done if needed") | One written division of decisions (`docs/guides/session-roles.md`) | 2026-12-22 |
| 2026-11-25 | Release docs inside the candidate commit, no docs-only release commit | Docs-only release commit on top of the soaked candidate (TASK-3667) | 2026-12-22 |
| 2026-10-29 | At most 4 compiler jobs | At most 6 compiler jobs, plus a second heavy slot for a test sweep (TASK-3590) | 2026-12-19 |
| 2026-10-29 | Open questions go to Robert interactively with a weighed recommendation | One Discord DM per question, with the options, their consequences and a recommendation (TASK-1829) | 2026-11-12 |
| 2026-10-24 | SAT questions: an open question blocks the implementation, never a guess (wait for Sergeant D without a time limit) | 24 hour rule: after 24 hours without his answer, Robert or our own advice decides (entry 678, `SD-AUTO` ids) | 2026-12-17 |
| 2026-11-25 | A long run of more than 24 h on the final candidate before a stable release | 60 minute cap on every validation run, plus field proof from tester telemetry (TASK-3656) | 2026-12-16 |
| 2026-11-27 | At most one public beta per 3 hours, 07:00 to 22:00 | At most one public beta per hour, the newest ready build | 2026-12-24 |
| 2026-12-16 | Release train: public betas leave at 08:00, 13:00 or 18:00, an urgent train is the exception (TASK-3465) | Publish as soon as a build is ready, at most one per hour | 2026-12-24 |
| 2026-11-25 | Public betas at any full hour from 07:00 to 23:00, at most one per hour (hourly slots) | At most one public beta per 3 hours, 07:00 to 22:00 | 2026-11-27 |
| 2026-10-22 | SAT ground truth ranking with the pinned thermo-nova code (7beaaf5) second, above our firmware | Our implementation plus the recorded decisions is leading; Alex Wijn's SAT is a reference (TASK-3013) | 2026-11-21 |
| 2026-11-04 | 2.0.0 stable waits until SAT low-load is field-validated (epic TASK-1412 closed, TASK-1412.16-26) | 2.0.0 stable gate = TASK-1740; the epic and its full gate go to 2.1.0, 2.0.0 keeps the reduced slice (Robert, DM 1571910380756668488, option A of the TASK-1412 proposal) | 2026-11-16 |
| before 2026-10-25 | Repeat an unanswered SAT question to Sergeant D every 12 hours | Pace questions to his presence: check hourly, re-ask as soon as he is back | 2026-10-25 |
| 2026-10-29 | Batch cadence: build and publish after every 4 finished tasks | Per-task cadence: each task bench-tested before its zip is published | 2026-10-30 |
| TASK-1014 | Flat single-flight rule for web UI API calls (one request in flight) | ADR-165: at most 2 in flight (TASK-1015 load study) | ADR-165 |
| ADR-165 (2026-07-06) | Web UI and REST gate at most 2 API calls in flight | ADR-300: the device admits by memory need up to 4; the web UI keeps at most what the device reports (`rest_max_inflight`), 2 when it reports none (Robert, 2026-11-26, question 16 answer A and acceptance of ADR-300) | 2026-11-26 |
| 2026-06-20 | `feature-2.0.0-esp32s3-async`, `feature-2.0.0-esp32s3-only`, `feature-dev-2.0.0-otgw32-esp32-sat-support` as work lines | Folded into `dev`; historical, not active | 2026-06-20 |
| before 2026-07-04 | Discord MCP in a Docker container plus the `gustycube` Node server | Native Java `saseq/discord-mcp` process, one instance per token | 2026-07-04 |
| before TASK-1160 | `flash_otgw --update --app` also wrote a littlefs image found in `build\` | `--update --app <bin>` writes the app only and keeps the settings | TASK-1160 |
| before 2026-06-02 | Platform abstraction in per-platform headers incl. an ESP8266 header | The project's own Platform library under `src/libraries/Platform/src/` (c880a0203) | 2026-06-02 |

## How to add an entry

A new maintainer directive goes into the instruction file where it applies (CLAUDE.md core, a rule or a
guide) and gets a row under "Directives in force". When it replaces an earlier one, remove the old text from the
running instructions, move its row to "Replaced directives" and name the date it was replaced.
