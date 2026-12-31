# Agent guide: build, flash and bench

Split out of CLAUDE.md by TASK-1631. CLAUDE.md keeps the hard rules in short form; read this guide before you build, flash or run a bench or soak test.

## Who builds, who lands, who publishes (Robert, 2026-12-31)

There is **no separate build agent**. The developer (Claude-dev, Claude-dev-2, or whoever owns the task) builds via `build.bat` / `build.sh` under the build lock (one build at a time machine-wide). OMP-Docs lands, commits and pushes. OMP-bench-tester flashes and runs the AC test and the soak. Zips and announcements are published **only after soak PASS and the ledger row**, for alpha, beta and stable alike; no zip publication before the soak.

## Build commands

**Builds on this machine (maintainer directive, 2026-10-29): one build at a time across ALL agents and sessions, never two in parallel, also not in different worktrees; at most 6 compiler jobs (`build.py` caps `pio_jobs()` at 6, TASK-1456, raised from 4 by TASK-3590); on `dev` build `esp32-combo` only (the plain wrapper), no separate esp32 / esp32-classic builds, also not for `HAS_*`/platform changes.** Two parallel heavy slots are allowed since 2026-12-19 (Robert, interactive CLI: "Twee slots en 6 compilerjobs", TASK-3590): one build plus one test sweep at the same time, only while Processor Time is below 60 % and free physical RAM is above 16 GB; the commit charge gates (start below 75, heavy below 80, hard 82) are unchanged and one build at a time machine-wide stays. A session announces its build to the coordinating 2.0.0 session before it starts and when it ends. Right before BUILD START run `scripts/assert-head.sh <the hash you announced>` in the worktree you build from: it exits 1 and prints both full hashes when HEAD moved (a rebase, another commit), so the githash in the image is the one you announced (TASK-3095). **Enforced (TASK-1488):** `build.py` takes a machine-wide lock (`%LOCALAPPDATA%/OTGW-build/build.lock`, shared by every worktree and session); a second build waits until the first ends (it prints the holder), a dead holder's lock is taken over, and `OTGW_BUILD_LOCK_WAIT=<minutes>` bounds the wait (0 = refuse, exit 3). A worktree only gets the lock once its `build.py` contains it: rebase onto origin/dev before building. Direct `pio run` bypasses the lock and is not allowed for that reason.

**One round per candidate (Robert, 2026-12-24).** A candidate is one commit that holds everything that is ready. It gets one build, one full test run and one soak. Robert, 11:13: "Dit moet wel de nieuwe standaard worden om ontwikkeling te versnellen. Je test erg veel en dat is kostbare tijd."; asked at 14:13 whether that means these rules, with the shared build as the normal case: "Ja, zo vastleggen (Recommended)".
1. **One build with everything.** Work that is ready at the code stop goes into the same build. Every task keeps its own commit and its own version number, so a fault can be traced to one commit. Work that is not ready, or that fails, is left out and goes with the next build; the rest does not wait for it.
2. **One full test run per candidate,** on the final commit. Before that, a developer runs the tests of the area that changed, not the whole set. When a repair changes the firmware after the full run, run the tests that the repair can touch and name the commit of the full run next to them.
3. **No test twice on unchanged input.** A green result counts again when the test, the files it reads and the tools it uses are the same; quote the commit and the time of that run. When it is not clear what a test reads, its input counts as changed.
4. **Soak:** 15 minutes for a beta and a release candidate, 75 minutes for a stable release only (see "Soak length").

These runs are not double work and stay: the red run on the old code next to the green run on the fix; a red test that is run again alone, to rule out a busy laptop; the soak on exactly the binary that is published.

**Per-task cadence (maintainer directive, 2026-10-30): every finished firmware task is bench-tested before its zip is published.** Per task: host tests red on the old code and green on the fix, `python evaluate.py --quick`, its own prerelease bump (the pre-commit hook enforces one tag per firmware commit, so testers keep their A/B signal) and a commit. The esp32-combo build is normally shared: one build with every task that is ready ("One round per candidate"). The bench-tester agent (`otgw-bench-tester`, maintainer directive 2026-11-11) flashes that build on a bench unit, checks that the device reports the githash, bench-tests that task's behaviour with the tests it chooses, records the evidence and ticks the bench ACs. The developer sends the request straight to the bench-tester with a copy to the coordinator (githash, absolute artifact path, behaviour to check, and for a bug the old-code reproduction), never flashes itself, and does not rebuild in that worktree until the bench-tester confirms the flash. Only after the bench-tester's passing report: push, `discord-post-build.sh`, the #alpha-testing note and the ledger rows. A task that fails its bench test is not published: leave its commit out or repair it, build again and request a new bench run. In a shared build each task's behaviour is still bench-tested before the zip is posted, and the post's `-m` names every covered tag. At most 3 hours between two builds while work lands. A rebase before the push means a rebuild from the rebased HEAD, because the post script refuses a zip whose githash is not HEAD; the bench-tester then flashes the rebuilt zip and checks its githash and health before it is posted. Docs-only commits may still push at any time, except while a build for a push is running. Independent tasks may be implemented in parallel in their own worktrees (agents edit and test, the lead merges, bumps and commits one at a time).

**Second read before the build slot (maintainer decision, 2026-11-29, TASK-3172).** A firmware candidate that goes to the bench gets a second read of the COMMITTED diff (otgw-dev or otgw-architect, read-only, no build needed, 10 to 15 min) before the build slot is requested. The slot request names the second-read file. A Must finding is fixed and folded first; the wide test run and the build then happen once, on the final commit. The reviewer may start from the commit itself, so the slot request does not wait on a busy reviewer.

**Checklist for the second read (TASK-3172).** The reader works on the committed diff (`git show <commit>` or `git diff <base>..<commit>`, never the working tree) and writes the findings to the second-read file named in the slot request, each as `file:line`, marked Must (fix before the build), Should or Note. Every line below is opened by the reader, not taken from the commit message.
1. **Scope.** `git show --stat` lists only the files the task needs. A banner-only bump of many files is expected for `src/` commits; anything else unexplained is a finding.
2. **Citations.** Every `file:line`, ADR number and register entry number in the commit message, the code comments and the docs is opened at the commit and says what it is claimed to say. A negative claim ("not found", "no watchdog", "never called") is grepped over all of `src/`, not one file.
3. **Tests call the real code.** The test compiles or imports the function under test; a test that re-implements it proves nothing. Check what is stubbed and that the stub does not hide the behaviour the task changes. The test must be red on the old code and green on the fix: ask for the run, or run it in a throwaway worktree at the parent commit. Check that it also asserts what must NOT happen (extra topics, extra commands, a second publish), not only the presence of the wanted output.
4. **Every path.** For a claim of the form "every", "never" or "only", list the callers and branches that the code has (`python scripts/graph.py affected <function>` for each changed function, then `git grep` for macros, pointers and strings; read the early returns) and check each against the claim. The second-read file names the callers that were checked.
5. **Version and task bookkeeping.** `src/` or `src/libraries/` changed: `_VERSION_PRERELEASE` is bumped in the same commit and the banners agree (`version.h`, the touched files). Every `TASK-NNN` in the message has its task file staged; the task file carries the plan, the evidence per AC and the Final Summary, and an AC is ticked only where its evidence is quoted.
6. **Docs that must change.** User-visible behaviour: CHANGELOG `[Unreleased]` line, the REST or MQTT contract in `docs/api/`, the manual chapter, the C4 file of the component, the release-notes input. The text the commit adds to those files is checked against the code in point 2, not trusted.
7. **Rules.** The AGENT-CORE firmware rules (no ArduinoJson, no `String` in hot paths, no raw `#ifdef ESP32`, PIC commands only through `addCommandToQueue()`, flash strings in `PSTR`/`F()`), no em dashes in docs, no register text in public files.
8. **What was not verified.** The reader writes what was only read and not run, and the final line is the verdict: ready to build, or the Must findings to fix first.

The alpha-tag publishing protocol lives in `.claude/rules/discord.md` (loads with the release and Discord files; read it before you publish a tag).

**ALWAYS use the `.bat`/`.sh` wrappers: they are the only sanctioned CI/agent entrypoints.** On Windows use `build.bat`; on macOS/Linux use `./build.sh`. The wrapper bootstraps a correct Python venv **and downloads the full PlatformIO toolchain** if missing, so it works on any host. **NEVER invoke `python build.py` or `python flash_esp.py` directly** (maintainer directive, 2026-07-05): the host default Python is often 3.14, which the espressif32 platform rejects (needs 3.10–3.13), and `build.py` masks that failure with a lying exit 0, leaving a stale `littlefs.bin` while claiming success. `build.bat`/`build.sh` are the entrypoints; `flash_otgw.bat` (not `flash_esp.py`) is the flash entrypoint. The `python build.py ...` forms below document what the wrapper runs underneath: invoke them directly only if the wrapper itself is genuinely unavailable, and then verify the output SUCCESS line + `firmware.bin`/`littlefs.bin` freshness by hand.

```bash
./build.sh                   # Preferred — firmware + filesystem (handles venv)
python build.py              # Build firmware + filesystem, esp32-combo only (default)
python build.py --target all             # Not used on dev: combo only (maintainer 2026-10-29)
python build.py --firmware   # Firmware only (also the push-policy gate)
python build.py --clean      # Clean build
python evaluate.py           # Code quality check (PROGMEM, unsafe patterns)
python evaluate.py --quick   # Fast check
```

**Build log (TASK-1894).** Do not redirect `build.bat` to read its output: from an agent's Bash or PowerShell
tool that gave 0-byte files. `build.py` writes its own log, the output of pio, esptool and the other child tools
included: `build/logs/build-<YYYYmmdd-HHMMSS>.log` (the path is printed at the start), copied to
`build/logs/latest.log` when the run ends. Run the build in the foreground as usual, then check the log:

```bash
cmd.exe //c build.bat                                  # Git Bash; or: & .\build.bat in PowerShell
grep -cE "Successfully created ESP32S3 image" build/logs/latest.log   # 2 for firmware + safeboot
grep -c  "Build completed successfully" build/logs/latest.log         # 1
```

After you start a build, within 3 minutes the log must show compile lines: the live log is the `build/logs/build-<YYYYmmdd-HHMMSS>.log` path that `build.py` prints at the start (`latest.log` is copied only when the run ends), or your own log. An exit code or a banner alone proves nothing: a quoting error in `cmd` printed "EXIT 0" and no build ran on 2026-12-05. Report "build started" only with the first compile line and its time.

Build targets on `dev` (`build.py --target` choices; ESP8266 exists only on `otgw-1.x.x`):

| Target | Hardware | Asset name token |
|---|---|---|
| `esp32` | OTGW32 board (OTDirect) | `esp32-otgw32` |
| `esp32-classic` | Original OTGW + LOLIN S3 Mini (PIC) | `esp32-classic` |
| `esp32-combo` | One image for both boards, PIC or OTDirect picked at boot (ADR-127); the default for S3 builds and what the bench runs | `esp32-combo` |

Asset naming: `OTGW-firmware-<token>-<semver>+<githash>-flash.zip` (plus
`.ino.bin`, `.littlefs.bin`, merged bins and `.elf`). Never run two builds
concurrently in one worktree, shared `.pio/build/` corrupts (bug-034 class);
wipe the affected `.pio/build/<env>` dir and rebuild solo to recover.

## The build ledger

Maintainer decision (Robert, 2026-11-29): per build one file is the single truth about what happened to that build, `OTGW-field-data/_builds/<build>.md` (for example `2.0.0-beta.504+1d0c5e4.md`). A rebuild with another githash is a new build. **A fact that is not in the ledger is not evidence:** a soak, bench result, test run, waiver or publish that has no line is not counted at the publish step, in a bench report or in a task's final summary.

- **What a line holds:** the time (set by the tool from the laptop clock, never typed), who (the agent role: `docs`, `poc-dev`, `otgw-dev`, `bench-tester`, `coordinator`), the type, the fact (counts, hashes, sizes, the result, and what was NOT verified) and the evidence (a file path, a commit or a message id). Types: `build`, `bench`, `soak`, `test`, `decision`, `waiver`, `publish`, `note`, `issue`.
- **Append-only:** below the line `## Log` nothing is edited; a wrong line is answered by a new line. The STATUS block above the log is rewritten by the coordinator before each publish.
- **Who appends:** whoever did the thing, right after doing it. The developer writes `build` and `test`, the bench-tester `bench`, `soak` and `issue`, the coordinator `decision`, `publish` and the STATUS block, docs the checks of the release text and notes. A waiver is a `waiver` line with Robert's words verbatim, with channel and time; no waiver line, no waiver.
- **A different binary than the soaked one** (a new build, a new githash) is a new `build` line and needs its own `soak` line or an explicit `waiver` line.
- **Soak length** (Robert, 2026-12-24 11:15: "Breng maximale soak tijd op 15min. Alleen voor een echte release gaan we lang soak van 75min doen."): 15 min for a task, a public beta and a release candidate; 75 min for a stable release. It replaces the 60 min and the classes `full` and `small` (TASK-3466). The soak runs on exactly the published binary without a restart. `scripts/buildledger.py check --for publish` refuses a `soak` line under 15 min, or under 75 min for a build without a prerelease part; `beta_publish.py` refuses a verdict under 15 min and `soak_class: small`. Example: `soak | .63 soak PASS, 15 min on 1d0c5e4: 30/30 samples, no restart`. A 15 min soak does not reach the code that waits for 3600 s uptime: the release notes say so, the bench units keep running the released build, and a fault found then is reported. Longer running time is read from remote telemetry as a field row (TASK-3482).
- **Result of a soak and a bench** (TASK-3717): a `soak` line counts for a publish only with `PASS` in capitals, the unit, the minutes and the githash or the sha256 of the binary. `START`, `INTERRUPTED` and `FAIL` in capitals never count; `no FAIL` is not a failure. Per unit the last finished soak of the published binary decides: a `FAIL` after a `PASS` blocks the publish until a later `PASS` on the same unit, or a `waiver` line about the soak written after the `FAIL`. A `waiver` line replaces a soak only when it names the soak (Robert, interactive, 2026-12-24 20:09: "Ja, nu meteen"); a waiver about something else does not. A `bench` line with `FAIL`, `START` or `INTERRUPTED` is no evidence that the build works, but it does not block when another `bench` line is good, because one ledger holds benches of many features. Example: `bench | .63 OTA of 1d0c5e4 PASS, settings equal`. One line, one result: a line with both `PASS` and `FAIL` is read as `FAIL`, so do not repeat the result of an earlier run in it. A refusal quotes the line it read and says why. Old ledgers are not rewritten.
- **Public beta rhythm** (Robert, 2026-12-24 11:13: "Breng publieke beta tempo terug naar elke 2uur. Ipv elk uur."): at most one per 2 hours, always the newest build that is ready. The rule and the window are in the beta-release-2x skill, CHECKPOINT 1; the coordinator runbook (a file outside the repository) is updated by the coordinator.
- **Tool:** `python scripts/buildledger.py open <build>` creates the file; `python scripts/buildledger.py add <build> <who> <type> "<fact>" ["<evidence>"]` appends a line (a `build` line must be complete, or `add` refuses it and writes nothing: a githash, `.ino.bin` and its sha256, for example `BUILD 2.0.0-beta.504+1d0c5e4: .ino.bin 2169520 B sha256 d62621202604`; static RAM or image growth goes in a `note` line; TASK-3810); `python scripts/buildledger.py check <build> --for publish` fails while a proof is missing; `python scripts/buildledger.py archive --days 7 [--dry-run]` archives. The older `~/.claude/agent-restart/tools/buildtrack.py <build> <who> <type> "<fact>" ["<evidence>"]` appends to the same file.
- **Evidence behind a number** (retro 2026-12-04, Robert approved 2026-12-04 07:34): a ledger line of type `issue` or `soak` needs a file or `file:line` behind each number; a bare folder is not evidence. Before ordering a bench arm, open the file behind its premise, or write UNVERIFIED in the order and read the raw files first. A count is quoted with the list of what was counted (for example the cycle ids).
- **Task and build name each other** (coordinator, 2026-12-19, relayed from Robert's order of the same day). Every Log row of type `build`, `bench`, `soak`, `test`, `waiver` or `publish` names at least one task in the full form `TASK-NNNN` (not a bare number); a row that covers no task says `TASK-none: <reason>` with a one-word reason. A task that is set to Done or In Review from now on notes the ledger name once in its Implementation Notes: `Built in <build>` with the ledger file name; older tasks are not backfilled. `python scripts/status_report.py` writes `OTGW-field-data/_comms/status_board.md` (read-only) and lists the rows without a `TASK-` id, the builds that wait for bench and the version bumps without a ledger.
- **One name:** `<version>-beta.N+<githash>.md`. Every tool finds it by the bare `<version>-beta.N` too, unless two builds carry that label (TASK-3472). Never make a copy under another name.
- **Second copy** (Robert, 2026-12-22, TASK-3683): `beta_publish.py` runs `python scripts/ledger_backup.py` after every publish; it copies every new or changed ledger to the NAS and compares the sha256. `--verify` checks without copying, `--restore <build>` reads one back. The folder is named in `_backup_dir.txt` next to the ledgers, not in this repository. A publish by hand runs it by hand.
- **Retention:** a ledger is kept for 7 days after its `PUBLISHED` line; then `archive` moves it to `OTGW-field-data/_builds/archive/<year>/`. The nightly cleanup runs `python scripts/buildledger.py archive --days 7` after the cleanup.

## Find the source line of a crash address

Use the `.elf` of exactly the same build (same githash), and give `addr2line` the address **twice**. Read the last answer:

```bash
A2L=/d/DevData/platformio/packages/toolchain-xtensa-esp-elf/bin/xtensa-esp32s3-elf-addr2line.exe
"$A2L" -e firmware.elf 0x42032470 0x42032470
```

Our version (2.43.1) often answers `??:?` for the first address of a call, although the line is in the file. In a sample of 53 functions a single look-up missed the line for 11 to 16 of them, in each of three builds; the second answer was right. **One empty answer does not mean that the ELF is wrong.** The cause is not known.

`gdb` gives the same lines and does not need the address twice:

```bash
GDB=/d/DevData/platformio/packages/tool-xtensa-esp-elf-gdb/bin/xtensa-esp32s3-elf-gdb.exe
"$GDB" -batch -ex "info line *0x42032470" firmware.elf
```

About one function in five has no line in either tool. The ones that we looked at are in closed libraries, such as WiFi and Bluetooth.

## Field proof

Robert, 2026-12-17 (quoted in TASK-3480): when the code has landed, the bench results stay away and the beta is published, the code proves itself in the field and the task can be closed; "Bench test = Host test"; the hard stop is that there must be a red/green test. On 2026-12-22 he chose the version with conditions (TASK-3665, "Voer uit zoals jij voorstelt").

A bench criterion may be ticked on field proof when all three hold, and the notes quote each:

1. **A red/green test.** The same test fails on the old code and passes on the change. Without it nothing else counts.
2. **A named public beta** that contains the commit (`git merge-base --is-ancestor <commit> v<version>`). An alpha zip is not enough.
3. **A field signal that was read back** from that beta: a remote telemetry field row (`dl-remote-telemetry` skill, TASK-3482) or a tester's report with its message id, that shows the changed path ran and did what the criterion says.

No complaint is not a signal: nobody may have used the path, and telemetry exists only on boards with PSRAM and with the user's consent. A criterion without a signal stays open, the task stays In Review, and it gets a row in TASK-3482, which reads the field data after each beta. Tasks closed on the rule of 2026-12-17 before 2026-12-22 are not reopened; TASK-3482 looks at them before the stable release.

## Test automation (on-device / soak)

End-to-end loop for firmware changes that need on-device validation (e.g. the
heap-frag soak, TASK-934):

- **Build (canonical):** `build.bat` / `./build.sh` (no `--target`: the default is `esp32-combo`, the one image built, benched and posted on `dev`; `--target esp32` builds a separate OTGW32-only image, see `BUILD.md`)
  (a bare wrapper builds esp32-combo only). Builds firmware + filesystem and
  bootstraps its own venv, so it is immune to the host Python version.
- **Build (direct pio) gotcha:** `python -m platformio run -e esp32` fails if the
  host Python is 3.14+ (the espressif32 platform requires 3.10–3.13: *"Python
  version must be between 3.10 and 3.13"*). Invoke pio via its own penv instead:
  `~/.platformio/penv/Scripts/python.exe -m platformio run -e esp32`
  (firmware) and `... -e esp32 -t buildfs` (LittleFS).
- **Fresh worktree:** run `git submodule update --init --recursive` before the
  first build, git worktrees do NOT populate submodule working trees, so
  `SimpleTelnet` (AsyncSimpleTelnet.h) and `OpenTherm` are missing otherwise and
  the sketch fails with *"No such file or directory"*.
- **Submodule drift (TASK-3639):** `build.py` refuses (exit 2, before the build
  lock) when OpenTherm or SimpleTelnet is checked out at another commit than
  HEAD records, or has modified tracked files, and prints the fix
  `git submodule update -- <path>`. It never checks anything out itself. A lane
  that builds a deliberate local library commit either commits the gitlink or
  sets `OTGW_SUBMODULE_DRIFT_OK=<reason>`; the build then prints a WARNING line
  with the reason and both commits into the build log. An empty reason refuses.
- **Static gates:** `python evaluate.py` (full) / `--quick`. Exit 0 = pass, 1 =
  FAIL, 2 = WARN>5. NOT run by build.py, run it separately. Gate unit tests:
  `python tests/test_evaluate.py` (stdlib unittest, no pytest).
- **Test selection (TASK-3494):** choose tests by the paths you changed PLUS a fixed set that always runs, because the paths you
  changed do not name every gate a change can break: `tests/test_ino_prototype_hoisting.py` (an Arduino prototype hoist fails only
  the real esp32-combo build; the first build of TASK-3429 failed on it), `tests/test_progmem_assets_deflated.py` and
  `tests/webui/i18n-no-hardcoded.test.mjs`. The pre-push hook runs the first one for any push that changes a firmware `.ino` or `.h`.
  The pre-push hook also runs the mechanical push gate (TASK-3592, `scripts/check_push_gate.py`) on every push to `dev`: no gitlink change except the register pointer, no en or em dash, `otgw-<12 hex>`, IPv4 (loopback, 0.0.0.0 and the gateway's own access point address 192.168.4.1 excepted) or local path (laptop user name, Windows profile or app-data folder) in an added line, and no `src/` or `tests/` file in a `docs(` or `backlog:` commit; `OTGW_PREPUSH_SKIP=<reason>` is the only override and logs the reason. Details and the allow-list: `.githooks/README.md`.
  `python scripts/push_check.py` (TASK-3603) prints the numbers a push slot needs in one go: fetch, behind and ahead against origin/dev, files and diff stat, whether every path is under `backlog/tasks`, the gate counts per rule and one verdict line (`OK`, `REFUSE`, `REBASE`, `NOTHING`, `ERROR`); exit 0 only for `OK`. It imports the rules of `check_push_gate.py`, so the hook and the report cannot disagree. It supports the coordinator and never replaces the judgement about scope and slot. `--taskfile-only` also refuses a path outside `backlog/tasks`.
- **Full test sweep:** `python scripts/run_tests.py` runs every `tests/test_*.py` AND every
  `test/host/test_*.py` (the MSVC harnesses that compile sliced firmware sources; Windows only,
  `--no-host` leaves them out). Run it once per candidate, on the final commit; before a lane commit run the
  tests of the area that changed ("One round per candidate"). A `test/host` harness that stops
  compiling after a firmware change is a stale stub, fix it in the same lane
  (`docs/guides/test-runner.md`). Without g++ on the machine the runner skips those harnesses and says so;
  before each beta also run `python scripts/host_cpp_sweep.py` in the test slot (TASK-3614): one harness at a time
  in WSL, PASS, FAIL or NEEDS-VS per file, exit 1 on a FAIL. NEEDS-VS (`test_local_recording_redaction.py`, MSVC
  only) runs natively: `python test/host/test_local_recording_redaction.py` from the repo root.
- **Only the bench-tester flashes** (maintainer directive, 2026-11-11): `otgw-bench-tester` manages every
  hardware unit on the laptop, does every USB and OTA flash and chooses the bench tests. Other agents
  send their request to it, with a copy to the coordinator. The rules below are the bench-tester's working rules.
- **Standing order: the bench request goes straight to the bench-tester** (Robert, 2026-12-16, interactive, his words: "Ja (Recommended)"; TASK-3464): the developer sends the bench request (githash, absolute artifact path, the behaviour to check) directly to the bench-tester with a copy to the coordinator, instead of asking the coordinator to relay it. Only the bench-tester flashes and the push still waits for the bench-tester's OK and for the coordinator's slot. Every push, docs-only included, still asks the coordinator for a slot first (Robert, 2026-12-16: "Nee, slot blijft (Recommended)").
- **Standing order: candidate artifacts of lane branches** (Robert, 2026-12-16, interactive, his words: "Ja, voor candidate-artifacts van lane/**"; TASK-3464): a green CI artifact of a `lane/**` branch that the coordinator has labelled candidate may be flashed on the bench units by the bench-tester and the result reported, without a coordinator relay in between. The coordinator still decides the push and the publication. Every other order stays per case. The hard stops are untouched: no release, no push to a release branch, no force-push and no PIC flash without Robert's yes for that one action. This presupposes a CI artifact of a lane build; today TASK-3435 only proves the full build on a throwaway branch.
- **Flash over WiFi OTA first** (maintainer directive, 2026-10-24): the app through
  `POST /safeboot` and the safeboot updater's `/update` upload, the filesystem through
  `POST /update?cmd=100&size=<n>` on the main firmware. The filesystem OTA keeps
  `settings.ini` and the other kept files by itself, and it is the route users take.
  Flash app and filesystem together when the web assets changed, so the hashes match.
- **Firmware OTA facts (TASK-1819, checked 2026-11-11 on .61 and .63):**
  - Every 4MB unit we ship has ONE OTA app slot. The old table has `app0` only. The ADR-191
    table has `safeboot` (factory, 0x10000) plus `app0` (ota_0, 0x100000). The running firmware
    therefore never writes a firmware image itself. IDF `esp_ota_get_next_update_partition()`
    returns the running slot when it is the only one (`esp_ota_ops.c`, `default_ota`).
    The TASK-959 guard in `_handleUploadStart` refuses the image before `Update.begin()`.
    That guard is the safety boundary: keep it.
  - `GET /api/v2/device/info` field `firmware_ota` names the path:
    - `safeboot`: firmware OTA works over WiFi through the updater. Both bench units report this.
    - `usb`: old table; migrate once with `flash_otgw.bat --migrate --host <ip>`.
    - `direct`: a spare OTA slot; no 4MB table has one.
  - `app_ota_available=false` does NOT mean "no firmware OTA". It only means the running
    firmware takes no image itself. Read `firmware_ota`, or `safeboot_available`.
  - Agent route for app + filesystem in one run:
    `python scripts/ota_flash.py --host <ip> --app <...ino.bin> --fs <...littlefs.bin>`.
    It saves the settings, does `POST /safeboot`, uploads the app to the updater and the
    filesystem to the main firmware, reports the new running version and exits 2 when the settings changed.
  - User route: the `/update` page, release zip, one action (same endpoints).
  - Never upload a merged image over WiFi.
- **USB only when OTA cannot work** (unit does not boot, no network, `firmware_ota` is `usb`), and
  then always `flash_otgw.bat --board esp32 --migrate --host <ip>`, which saves and
  restores `settings.ini` (auto-detects the S3 over USB VID/PID 303A:1001; `--port COMx`
  to force; esptool-only, works on any Python). Never `--update --fs` over USB.
- **Settings live on LittleFS:** any flash that writes a filesystem image (`--fs`,
  or bare `--update`, which auto-picks app + fs) resets every setting (mode reverts
  to `gateway`). `--update --app <bin>` writes the app only and keeps them. Save
  `curl http://<ip>/api/v2/settings` first when a filesystem write is involved.
  Check the downloaded size of a static file such as `/settings.ini` before
  trusting it: the device can serve it truncated.
- **Never `sed -i` a `.bat`:** it strips the CRLF line endings and cmd then fails
  with `'M' is not recognized`. Edit with the Edit tool and check the endings.
- **Load (fragmenting):** `python scripts/sat_boiler_emulator.py --host <ip>` for
  synthetic OT traffic; combine with concurrent Web UI polling + MQTT discovery
  republish to exercise heap pressure.
- **Capture / soak:** `scripts/capture-mqtt-debug.bat -DeviceHost <ip> -BrokerHost
  <ip> -DurationSeconds <N> -Topic "otgw-firmware/stats/#"` → one merged
  transcript (telnet debug + MQTT stream + browser devtools + crashlog + HTTP
  probes).
- **Soak preflight: the fixed bench MQTT broker** (Robert, DM 1575388089852108851, 2026-11-26, "A"; owner and check: Robert, interactive 14:30, 2026-12-11, question 23, "C: vast met eigenaar + check"). The bench broker is one fixed container on the NAS, `otgw-bench-mqtt` (address and details under "Bench broker" below). It runs all the time: no run starts it and no run stops or removes it, and `otgw-bench-tester` owns it. Before every soak clock starts, the bench-tester checks that each unit under soak reports `mqttconnected=true` and has the bench broker's host and port in `MQTTbroker` and `MQTTbrokerPort` of its settings, so it is not connected to the production broker (read only those two keys; the settings file holds secrets). The check is `OTGW-field-data/_bench_tools/soak_mqtt_preflight.py` (read-only, exit 1 on any FAIL). The bench-tester puts the result in the build ledger (`OTGW-field-data/_builds/<build>.md`, type bench), naming the unit or units, the broker and PASS or FAIL; a soak whose clock started without that line is not evidence. `mqttconnected` is a counted PASS criterion: at least 99 % of the health samples of the soak must show it true. If the check fails at the start, switch the unit to the bench broker then: save `/api/v2/settings` first, restore it after the soak, and record the switch in the board file. Evidence: the overnight soak of 2026-11-25/26 had 0 of 247 health samples MQTT-connected (`OTGW-field-data/_retro/2026-11-26.md`, finding 3), so the MQTT paths were not soaked at all.
- **Missed requests in a soak** (Robert, interactive, 2026-12-23, recorded by the coordinator: "Ja, één toegestaan (Recommended)"; later that evening, on what counts as a reason, about 20:26: "Oorzaak moet bekend zijn"). One missed request is allowed in a soak (about 30 requests in 15 min, about 150 in 75 min) only when its cause is known and recorded in the `soak` line, and the unit did not restart. The type of error with its time is not a cause. A miss without a known cause means a new soak of the full length. Two missed requests are always a FAIL. The other criteria stay, also the 99 % for `mqttconnected`. The rule holds for builds after 2.0.0-beta.774.
- **Heap soak (TASK-934):** watch `otgw-firmware/stats/min_max_block`,
  `/maxblock_lt2k…ge16k`, `/max_loop_gap_ms` and the gating counters
  (`/drip_slowmode`, `/mqtt_drops`, `/ws_drops`, `/enter_*`). Telnet `z` zeroes the
  watermark/histogram/counters for a fresh window (`min_free_heap` is the native
  ESP32 allocator watermark and is not resettable). Press `z` from a healthy heap:
  if reset mid-pressure, the tier-entry counters (`enter_*`) only resume counting
  after the heap recovers to HEALTHY and re-enters the tier (they share
  `getHeapHealth()`'s internal state, which the reset deliberately does not touch).

## Forcing the TLS refusal path (TASK-3429, prerelease builds only)

`POST /api/v2/debug/psramhold?leave=N` (admin) holds PSRAM until at most N bytes stay free (N at least 1024); add `&caps=internal` to hold internal RAM instead (N at least 18432, one block of 16384 B stays free so a REST call still answers). `POST /api/v2/debug/psramhold?release=1` frees both pools; a reboot frees them too; there is no timer, so always end the arm with `release=1` in a finally step and check the answer shows 0 held blocks. `GET /api/v2/health` has `psram_maxblk`, the largest free PSRAM block (0 without PSRAM). Close the web UI tabs on the unit first: while internal RAM is held, the ADR-300 admission rule refuses a second request. The recipe is TASK-3429 AC5 (bench-tester only, .63).

## Measurements run on the NAS (Robert, 2026-11-21)

All measurements against a unit run as jobs on the NAS (terradisk, 192.168.88.36, `ssh terradisk`), never on
the laptop: telnet loggers, REST pollers, MQTT subscriptions, soaks, captures, and A/B reruns. The laptop
does builds, host tests, USB flashes when OTA cannot work, and coordination. OTA flashing from the laptop is
fine, but the measurement around it runs on the NAS. The jobs keep running across a laptop reboot.

The tools live in `scripts/nas-bench/` and are deployed to `/volume1/docker/otgw-bench/bin/` on the NAS
(Python 3.8 there, so stdlib only). Redeploy after a change with
`ssh terradisk "cat > /volume1/docker/otgw-bench/bin/<file>" < scripts/nas-bench/<file>`.

```sh
# start: run name, unit IP, duration in minutes, then one or more jobs
ssh terradisk 'sh /volume1/docker/otgw-bench/bin/bench.sh start t2949-A1-61-r1 192.168.88.61 18 tel info:10'
ssh terradisk 'sh /volume1/docker/otgw-bench/bin/bench.sh status [run]'   # running / ended per job, file sizes
ssh terradisk 'sh /volume1/docker/otgw-bench/bin/bench.sh stop <run>'
ssh terradisk 'sh /volume1/docker/otgw-bench/bin/bench.sh list'
```

| Job | What it does | Output in `runs/<run>/` |
|---|---|---|
| `tel` | telnet logger on port 23, timestamps each line, reconnects on close and after 30 s of silence | `tel.log`, `telnet.raw` |
| `info:<s>` | polls `/api/v2/device/info` every `<s>` s, keeps uptime, bootcount, MQTT state and every heap and `hd_*` field | `info.jsonl` |
| `health:<s>` | polls `/api/v2/health` in full | `health.jsonl` |
| `snap:<s>` | device/info + health + reboot log + crashlog status in one line (long soaks, e.g. every 3600 s) | `snap.jsonl` |
| `mqtt:<topic>` | `mosquitto_sub` in an eclipse-mosquitto container, `-F '%I %t %p'` timestamps | `mqtt.log` |

Rules:

- **One telnet logger per unit.** The unit serves one telnet client; two loggers kick each other off and
  contaminate a heap measurement. `bench.sh start` refuses a second live run on the same IP; stop the old
  run first, and give every run a duration that ends before the next one starts.
- **Nothing else connected during a heap measurement.** Before each arm check that no browser tab or
  other client holds the unit: `netstat -ano | grep "<ip>:80 "` on the laptop, the same on the NAS, and
  `hd_tcp_active_pcbs` in `device/info` (1 = MQTT only). Log the result in the run's notes. A fresh boot per
  arm resets the `hd_dip_*` snapshot; `hd_min_free_heap` is the allocator watermark since boot and is not
  resettable.
- **Soaks and reruns** (beta soak, A/B arms) are `bench.sh` runs on the NAS, with an `info:10` poller at minimum.
- **Bench broker = the NAS (192.168.88.36:1883); the bench units use it since 2026-11-21 01:27 (TASK-2986).** Container
  `otgw-bench-mqtt` (eclipse-mosquitto, `--restart unless-stopped`, host network), config and log in
  `/volume1/docker/otgw-bench/broker/`, anonymous, no persistence, listener on the NAS LAN IP only (the
  older `mosquitto-mqtt` container on the NAS keeps 127.0.0.1:1883; leave it alone).
  It is a fixed container: `otgw-bench-tester` owns it, and nobody stops, removes or recreates it (Robert, interactive 14:30, 2026-12-11, question 23, "C: vast met eigenaar + check"). The current container was created on 2026-11-25 and has run since 2026-11-26 with 0 restarts (docker inspect read by otgw-bench-tester, 2026-12-11). The bench units (zaphod-classic-s3, now .63, and marvin-otgw32, now .76, once called .61) have `mqttbroker` 192.168.88.36. The `mqtt` job subscribes to whatever broker the unit itself uses:
  `scripts/nas-bench/mqttcfg.py` reads host, port, user and password from the unit's `/settings.ini`
  (a `.local` name is resolved by one mDNS query, the NAS resolver has no mDNS) and hands them to the
  container through a temporary `.mqtt.env` (mode 600) that `bench.sh` deletes right after `docker run`,
  so the password never lands in the run folder or the evidence tar. Robert chose the NAS broker for the bench
  units (2026-11-21, A): their retained discovery and test topics stay out of his production Home Assistant.
  For a real HA test, point one unit at `homeassistant.local` for that test only (save `/api/v2/settings`
  first, put the broker back after it, `settings.ini` diff 0); the job follows the unit. Read the NAS broker log with
  `ssh terradisk '/usr/local/bin/docker exec otgw-bench-mqtt tail /mosquitto/log/mosquitto.log'`. The `%I`
  timestamps in `mqtt.log` are UTC. A run before 01:27 on 2026-11-21 used another broker (.61: the laptop
  broker 192.168.88.32, .63: the Home Assistant broker): name the broker in every A/B comparison across
  that date, a different broker means different ACK timing.

**Browser checks run on the NAS too** (Robert, 2026-11-21: no headless Chrome against the units on the
laptop). The image `otgw-bench-chromium:alpine3.21` (pinned: alpine 3.21 by digest, chromium 136.0.7103.113-r0, nodejs 22.23.5-r0; built from
`scripts/nas-bench/chromium/Dockerfile` in `/volume1/docker/otgw-bench/chromium/`) runs one CDP script per run:

```sh
ssh terradisk 'sh /volume1/docker/otgw-bench/bin/uicheck.sh <run> <unit-ip> ui/<script>.mjs'
# output: runs/<run>/facts.json, screenshots, console.log, chromium.log
```

Scripts live in `scripts/nas-bench/ui/` and deploy to `bin/ui/`; `ui/task2982.mjs` is the pattern (raw CDP
over Node's built-in WebSocket, no Playwright). On the NAS kernel (4.4) Chromium hangs at start with its
zygote: keep `--no-zygote --in-process-gpu --no-sandbox`. The start takes about 35 s, so wait up to 90 s for
the DevTools endpoint. For Enter on a button send a real keypress (`text: "\r"` in `Input.dispatchKeyEvent`);
a keyDown without text does not activate it. Scrub IP, hostname and MAC from the DOM before each screenshot.

Copy a finished run into the evidence folder with its checksums:

```sh
ssh terradisk 'cd /volume1/docker/otgw-bench/runs/<run> && sha256sum * > SHA256SUMS'
ssh terradisk 'cd /volume1/docker/otgw-bench/runs && tar cf - <run>' | tar xf - -C <OTGW-field-data/...>/
```

`scripts/nas-bench/satcount.py <mqtt.log> <uid> <nth_set>` counts the unique `OTGW/value/<uid>/sat/*` topics in
an `mqtt.log` after the N-th `set/<uid>/sat/outdoor_temp`.

`scripts/nas-bench/mqttrtt.py <broker> <uid> <out.jsonl> [n] [gap_s]` measures the command round trip on the NAS:
one MQTT connection publishes `OTGW/set/<uid>/sat/target` (alternating 20.5 / 20.0) and waits for
`sat/climate_target` to carry that value, both timestamps from the same `time.monotonic()`, plus PINGREQ ->
PINGRESP to the broker. It prints p50/p95/max. It needs SAT enabled on the unit and changes its target, so put the
target back afterwards. Do not time a command with `docker run mosquitto_pub`: the container start adds about a minute.

### NAS runs and bench verdicts (retro 2026-12-04, Robert approved 2026-12-04 07:34)

- **Git Bash rewrites a leading slash.** An argument that starts with a slash (`/volume1/...`) becomes `C:/Program Files/Git/volume1/...` when it goes to a Windows program or through a wrapper to ssh. Put the remote command in a script on the NAS, or prefix the call with `MSYS_NO_PATHCONV=1`.
- **A NAS run counts as started only when its first data row is read back** (marker file, first health line) and quoted with its own time. A time in a message about a run is copied from the run's own log (`drive.log`, `run.log`), never from memory and never from the order that started it.
- **Test a verdict pattern before the run.** Every pass or fail pattern of the bench-tester is first run against one known-good boot capture and one known-bad boot capture, and must give GOOD and BAD. A pattern that has not done so is not used for a verdict. No script check or fixture set exists yet.

## SAT simulation: thermal-learning test (TASK-1891)

The SAT simulation defaults (`satsimcoolrate` 0.1, `satsimheatrate` 0.5) make the house about 6x faster than a real
one, which keeps bench runs short (Robert, TASK-1891: keep them). At that speed thermal learning never runs: every
sample is 6 x `satsimcoolrate` (0.6 > `SAT_THERMAL_COEFF_MAX` 0.3), and the log shows once per run
`SAT: Sim: thermal learning skips samples (measured X > 0.30); test with ...`. For a run that must exercise thermal learning:

1. Save `/api/v2/settings`.
2. Set `satsimcoolrate` 0.016 and `satsimheatrate` 0.08 (sample = 0.096, a real house is about 0.1).
3. Run the simulation with the flame off long enough for 5-min samples (the learner needs 0.05 C of drop per sample).
4. Restore both settings. A simulation run never saves `satthermalcoeff` (TASK-1869).

Host check: `python tests/test_sat_sim_thermal_learning.py`.
