---
name: beta-release-2x
description: Publish a 2.x (ESP32-S3) beta prerelease from dev: set _VERSION_PRERELEASE to beta.N, roll the CHANGELOG, build esp32-combo, OTA bench check, annotated tag, draft-first GitHub prerelease, announce in #beta-testing
---

# /beta-release-2x: OTGW-firmware 2.x Beta Prerelease Skill

Publish one 2.x beta to field testers. Lightweight and repeatable. Runs on `dev`,
does NOT touch `main` or `release/2.x`, does NOT change `_SEMVER_CORE`.

This is the 2.x counterpart of `/beta-prerelease` (1.x only). It codifies the flow
that shipped v2.0.0-beta.1 on 2026-11-01 (TASK-1504, TASK-1545).

## Usage

```
/beta-release-2x            # next beta: alpha.N -> beta.1, or beta.N -> beta.N+1
/beta-release-2x beta.3     # explicit tag (rare: a skipped/burned tag, see Trap 2)
```

## How this differs from the 1.x flows

| Aspect | `/beta-prerelease` (1.x) | `/beta-release-2x` | `/release-2x` |
|---|---|---|---|
| Branch | `otgw-1.x.x` | `dev` | `release/2.x` |
| CI builds the release | yes (`beta-prerelease.yml`) | **no**, local build + `gh` upload | no |
| Bench check before tag | no | **yes**, OTA on a bench unit | yes |
| GitHub flags | prerelease | prerelease, `--latest=false` | stable (Latest: checkpoint) |
| Discord | `#beta-testing` | `#alpha-testing` zip post + `#beta-testing` announcement | NL + EN support |
| Checkpoints | 1 | 2 (Robert's go, announcement text) | 3 |

`dev` has no tag-triggered workflow (`.github/workflows/build.yml` is PR-only), so
nothing builds or publishes for you. `dev` is the GitHub default branch: without
`--latest=false` GitHub may mark a beta as "Latest" over the 1.x stable.

## Writing style rules

- **Never use em dashes.** Colons, periods, commas, parentheses.
- **All release text in English.** No emojis.
- **The OpenTherm Gateway OTGW32 may be named in docs and on GitHub** (Robert, 2026-11-27): it is one
  of the two supported hardware configurations for firmware 2.0 (the OTGW Classic with an ESP32-S3
  module, and the OTGW32). No Discord announcement of the hardware launch until Robert says so
  (silent launch, 27 Nov 2026).

## Process

### Phase 0: Preconditions and coordination

0. **Open the build ledger** (Robert, 2026-11-29; the rule is in `docs/guides/agent-build-and-bench.md`, "The build ledger"): `python scripts/buildledger.py open <semver>-beta.N`, and link `OTGW-field-data/_builds/<semver>-beta.N.md` in the tracking task. Every phase below appends its facts as ledger lines (`python scripts/buildledger.py add <build> <who> <type> "<fact>" ["<evidence>"]`; types build, bench, soak, test, decision, waiver, publish, note, issue). **A fact that is not in the ledger is not evidence.** A different binary than the soaked one (a new build, a new githash) is a new `build` line with its own `soak` line, or an explicit `waiver` line that quotes Robert's words verbatim.
1. **CHECKPOINT 1: at most one public beta per hour, published 07:00 to 22:00, always the newest build that is ready** (Robert, 2026-12-24, typed in
   the coordinator session; it replaces the 3 hours of 2026-11-27 and the release train of 2026-12-16 with its cut times). His words:
   - "Breng als beta uit wat beschikbaar is."
   - "Ik wil dat je build releases als ze er zijn.  Dus als je ingehaald wordt. Dan brengt je uit wat er op dat moment klaar is. Niet een oudere versie. Die vervalt dan."
   - "Mails mogen elk uur uitkomen, publieke beta-mails, als ze beschikbaar zijn. Tussen 7 uur 's morgens en 10 uur 's avonds." ("mails" is read as builds.)

   What that means:
   - **Ready** = the newest build of `dev` that passed its bench checks and its 60 min soak. A newer build that is still in its soak is not ready.
   - **Pick the candidate at the moment of publishing**, not earlier: compare all ready builds again just before the tag. Prepared notes or a finished dry
     run are no reason to publish an older build.
   - **An overtaken candidate lapses.** When a newer build is ready, the older one is not published any more, also not later as a reserve.
   - Publish as soon as a build is ready and 1 hour has passed since the previous public beta. Nothing ready: no beta, and no older one in its place.
   T is the publish time. Every firmware task keeps its own
   `2.0.0-beta.N` bump and its #alpha-testing zip (alpha track); only the daily release gets a
   GitHub prerelease and a #beta-testing post. Candidate to build: origin/dev HEAD at compose time (T-75, see
   below), published as the release build that ran at least 1 h on the bench unit (.63) with MQTT
   connected, without a restart (bootcount = flash + 2, no crashlog, heap not trending down). Robert 2026-11-03: "Soak terugbrengen naar zinvol minimum. Beta
   testers zijn er ook om problemen te ontdekken." (was 8 h).
   **Soak levels (Robert, 2026-11-25; first a tiered version, corrected by him the same evening, before commit 193ca8e56 of 21:52).** Three levels:
   15 min per TASK on the bench (the developer's per-task bench run); **60 min on the public beta release build** (this skill; the
   soak end is the publish moment); and for the FINAL release also 60 min, plus field proof from tester telemetry (since 2026-12-16; was a long run of more than 24 h, see the cap below and `/release-2x`). There is no shorter
   sanity soak for a beta release build and no separate "hours on .61" level.
   **Soak class small (Robert, 2026-12-16, interactive, TASK-3466).** Robert's words: "1 uur verkorten voor kleine wijzigingen" and, asked how
   long, "15 min voor klein"; on the definition: "Ja, zoals voorgesteld (Recommended)". His words of 2026-11-25 above stay as written and hold
   for everything that is not small: 60 min. A change is small when the candidate differs from the last build that finished a full 60 min
   soak only in web UI data files (`data/`), docs, tests and translations, plus the version bump. Anything that touches boot, WiFi, MQTT, heap,
   the filesystem, OTA or the PIC link stays at 60 min. The last full 60 min soak is the reference build. A 15 min soak does NOT exercise the
   hourly timer (the block that runs after 3600 s uptime, see "Why 60 min" below); only the reference build has run it, and the `soak` ledger
   line says so. The `soak` line names the class and, for small, the reason and the reference build, for example
   `soak | .63 soak 15 min clean on <githash>, class small, reason: web UI data only, ref <githash of the last full soak>, hourly timer not exercised`;
   `buildledger.py check --for publish` refuses a soak line under 60 min without `class small`, `reason:` and `ref`, one under 15 min, one whose
   diff from `ref` to the release holds more than web UI data, i18n, docs, tests and the version bump, and one that names its run a `release soak`
   (TASK-3466). **Class small never applies to the soak of a public beta or stable release binary** (Coordinator, 2026-12-17: the soaked binary is
   the published binary and gets the full 60 min): `beta_publish.py` refuses `soak_class: small` in the verdict file and any soak under 60 min. A
   rolling soak, bench units that follow green CI artifacts, is NOT approved and not part of this rule.
   **The cap is 60 minutes for every validation run, also for the stable candidate** (Robert, interactive 2026-12-16 22:06, asked "always, or an exception for the stable
   candidate?": "A / altijd 60 min"; before that, 21:55: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry"). Anything longer is read
   from the remote telemetry of tester units as a TASK-3482 field row (F1 for the stable condition: no restart, no REST 503, largest block >= 8192 B), not run on the bench.
   **One rule for a public binary (Robert, 2026-12-22, "Voer uit zoals jij voorstelt", TASK-3666): 60 minutes, and shorter only with his words for that one release.** `scripts/beta_publish.py`
   refuses less than 60 min unless `--soak-waiver "<his words, verbatim>"` is given (Phase 4 step 3), and the ledger gate refuses class small for a release soak. A shortened soak is stated in the
   release notes with its minutes, says that the hourly block after 3600 s was not exercised, and gets a row in TASK-3482 so that the telemetry of that beta covers it.
   A soak whose numbers show an unexplained step (beta.636: the free-memory low-water mark fell from about 22 kB to 15 kB in the first half hour and
   stayed) is published with that fact in the notes and the announcement, as "cause not known", not smoothed.
   - Why 60 min and not less: the run must pass uptime 3600 s, because the hourly block (`OTGW-firmware.ino:949`, uptime above 3600 s plus
     NTP) runs only then; a leak in such a block killed 1.x units at 82 min. The old reason "1 h covers the safeboot rollback window"
     is wrong: the health gate confirms the app after 30 s (`OTGW-firmware.ino:1206`).
   - **Attribution** (Robert, evening of 2026-11-25, before commit d28999402 of 22:05: bundling is the default; this replaces "one MQTT/TCP/heap cause per build"): one commit per
     task, behaviour changes behind runtime flags, so a failed soak can be traced to one commit. Every candidate has a
     halving fallback: drop one commit, rebuild, soak again.
   A slot whose candidate has not finished its 60 min soak waits until it has; nobody but Robert shortens it. Every flash
   of the bench unit restarts the soak, so the last flash before a slot is at least 1 h before it. Skip also when nothing user-visible changed or the candidate failed its soak or a bench
   check. Hotfix exception: a public beta that breaks or crashes units may get its fix out at
   once. No per-release question within this rule; still ask (by Discord DM via the coordinator, one question
   each; never an interactive CLI question, TASK-1829) for anything new to weigh: a new waiver, a failed gate, a breaking change. The
   soak/macOS waiver (TASK-1544) carries over and is stated in every notes file.
   The release docs (notes bundling every beta.N since the previous public beta, CHANGELOG rollover, README link; Phase 1/2) go into ONE docs-only
   release commit on top of the candidate, after the soak, so that the notes can state the soak result (Robert, 2026-12-22, "Voer uit zoals jij voorstelt", TASK-3667; replaces
   the docs inside the candidate commit of 2026-11-25). No second build and no second soak: the tag goes on the docs-only commit, the asset is the soaked binary, and
   `beta_publish.py --build-commit <candidate>` proves both: the sha256 of the `.ino.bin` equals the soaked one, and nothing under `src/`, `libraries/`, `scripts/` of the build, `build.py` or
   `platformio.ini` changed between the two commits. Newer firmware on `dev` is no problem: the release commit branches off from the build commit and is then merged into `dev`
   ("The release commit when `dev` has moved on", Phase 2). Non-destructive 15 min task checks
   run during the 60 min soak; destructive ones run first, before the soak starts.
   **Who starts it** (Robert 2026-11-14, standing permission: "Ik wil dat je de release van een beta
   gewoon uitvoert"): the coordinator invokes this skill itself at T-75 (push the candidate), and
   publishes at T once the release build passed its soak; Robert does not have to type it. Stable releases (`/release-2x`, `/release`) keep the
   per-action yes.
   **Compose shortly before, publish at the slot** (Robert 2026-11-15: "de release kort van
   tevoren samenstelt. Zodat elke user de nieuwst mogelijke release krijgt. Geen vertraging na de
   soak van een 1 uur."). The soak runs on the RELEASE BUILD itself, so the soak end is the
   publish moment. Timeline for publish time T (07:00 to 22:00, at least 1 hour after the previous public beta). When the candidate is not built yet, follow the steps below. When the candidate was
   built and soaked earlier and no newer build is ready, publish as soon as its 60 min soak and the hour since the previous beta have passed (docs-only commit, tag, draft,
   verify, publish, posts; no rebuild):
   - all day: the notes draft and the Discord post draft are kept current after every push
     (one owner, the comms session), so composing takes minutes, not an hour;
   - **T-75: candidate** = the newest firmware commit on `dev` that passed its own bench. No freeze: firmware that lands later goes
     into the next release and does not block this one (Phase 2, "The release commit when `dev` has moved on").
   - **T-70 to T-62: build** that candidate (Phase 3.1, from a worktree at the commit if
     the tree moved on).
   - **T-62: flash** the release build on the bench unit (.63) and run the Phase 3 checks: this
     flash starts the 1 h soak (soak end = T-2 at the latest).
   - **T-2 to T: soak verdict**, fill the soak numbers into the notes from the ledger line, make the docs-only release commit on the build commit, merge and push it (Phase 1 + 2).
   - **T: at once** tag THE RELEASE COMMIT (not HEAD; `git tag -a ... <commit>`),
     draft, verify, publish, posts (Phase 4.2-6). No rebuild after the soak: the soaked binary is
     the published binary (sha256 of the bench artifact = the release asset).
   If the build or the bench check fails, publish at the earliest time a 1 h soak of the fixed
   build can finish, not at the next slot; skip the slot only if the fix needs new firmware.
   **No dev freeze** (Robert 2026-11-15: "Waarom de lange freeze periodes"). Only the bench unit
   is held, from the flash until the verdict. Phase 4.1's push is the docs-only push above; the
   "origin/dev must still be the parent" check and the "beta.N tag out" release message to peers
   fall away.
2. Run from the main dev tree, on `dev`: `git rev-parse --abbrev-ref HEAD` prints `dev`.
3. `git fetch origin && git status -sb`: local `dev` equals `origin/dev`. When the main tree is
   behind with local edits that conflict (`.wolf/*`, a peer's task file): save them first
   (`git diff -- <files> > "$SCRATCH/maintree-local-edits.patch"`), `git checkout -- <files>`,
   then `git reset --keep origin/dev`. A local commit that `git cherry -v origin/dev dev` marks
   with `-` is already upstream and may go. Name the patch path in the session report.
4. **No push freeze.** Tell the peers the candidate at T-75 and the release commit id once it is pushed, so the
   comms session knows where the release ends. Pushes after the release commit do not touch the release: it is
   tagged on that commit and built from the candidate (a worktree at that commit when the tree moved on).
5. Previous public release and previous 2.x beta:
   ```bash
   gh api repos/rvdbreemen/OTGW-firmware/releases/latest --jq .tag_name   # stays the 1.x stable
   git tag --list 'v2.*' --sort=-v:refname | head -3
   ```
6. Every alpha tag since the last beta is either published or covered: compare
   `.claude/alpha-build-ledger.local.md` with
   `git log -G"_VERSION_PRERELEASE" <prev-beta-or-first-alpha>..origin/dev -- src/OTGW-firmware/version.h`.

### Phase 1: Narrative (release notes, CHANGELOG, README)

The notes at the tagged commit are what testers read; the release body is copied
from the file at create time.

1. Release notes: `docs/releases/RELEASE_NOTES_<semver>-beta.N.md`. For beta.N+1
   start from the previous beta's file. Required sections: disclaimer (beta, what
   was NOT tested: soak, OS runs), SAT off by default and opt-in, changes since the last
   beta, Before you flash (save settings, USB first flash for a new S3 Mini,
   `/update` with the zip for units on 2.0.0, port 25238 opt-in), BREAKING changes,
   Known issues, How to report. How to report carries the block "Which way to send us data" (Robert, 2026-12-10): on a board with PSRAM remote telemetry is
   the preferred way (optional, off until the user says yes) and the capture script from the flash zip stays possible; on a board without PSRAM there is no remote
   telemetry option and the capture script is the way (see `docs/guides/remote-telemetry.md`).
   The capture tools are also loose assets of every beta release, next to the flash zip (Robert, relayed by the coordinator 2026-12-10 12:44: "Make sure to
   always include the capture script in every beta release asset, so people can easily use it."): `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh`
   (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and `paho_mqtt-<ver>-py3-none-any.whl`. How to report names them as
   downloads from the release page and says plainly that all the files go in one folder (`otgw_capture.py` finds the wheel next to itself). They are the same
   files as in the flash zip, so the zip still works.
   The SAT section is headed `## SAT is off by default` (Robert, 2026-12-05, TASK-3281: SAT is no longer called experimental). It states plain facts: off by default,
   opt-in, what changed in SAT, what was checked and what was not (for example no real boiler on this build). No "experimental", no "beta feature", no "use at your own
   risk", no marketing word.
   **Structure and language** (TASK-2969 R4; Robert 2026-11-27: always write which builds are in the beta
   and which functions were added, completely, in plain language without programming terms): a short plain head
   first (about 15 lines: what this beta is, who it is for, how to update, what is not tested; it names the two supported hardware
   configurations, the OTGW Classic with an ESP32-S3 module and the OpenTherm Gateway OTGW32, and carries the OTGW32 disclaimer: a new
   device that still has to prove itself in the field, hardware versions 1.0 and 1.1 are very similar, until Robert says otherwise), then
   "Which builds are in this beta" (builds since the previous public beta, and which build was tested overnight), then
   "What is new, in plain words": EVERY user-visible addition, change and fix since the previous public beta, each in 1 to 3 sentences
   a house owner understands (what you notice, when it matters), TASK numbers only as a trailing "(ref: TASK-NNN)", no function, file,
   ADR or protocol names. Internal-only items go in ONE plain line with a count. Honest "not verified" lines in plain words. The per-range
   test provenance of older betas goes into an appendix at the end of the file. Cross-check: every TASK id in
   `git log <previous tag>..origin/dev` appears in the plain list or the internal line.
2. Every claim checked against code (`file:line`) or an ADR. No TODOs, no
   placeholders, no em dashes:
   ```bash
   grep -n -E "TODO|TBD|XXX|—" docs/releases/RELEASE_NOTES_<v>.md
   grep -o -E "\]\([^)]+\)" docs/releases/RELEASE_NOTES_<v>.md | grep -v -E "\(https?://|\(#"   # relative links break on the release page
   ```
   Give the notes a short "SAT changes in this beta" block: one line per SAT change, with the number of Sergeant D's entry that decided it (entry numbers stay out of the public text: keep the block in the tracking task or as an HTML comment in the notes file), so the post to Sergeant D in Phase 6 is a copy.
   While writing each line, note in the tracking task who raised the TASK (the source: tester, Discord message, GitHub issue or PR). Write "(reported by <handle>)" in the public notes only where that person is already credited there; never add a new name.
3. CHANGELOG `[Unreleased]` holds every firmware change since the last beta
   (`git log --oneline <prev>..HEAD -- src/`). Fill gaps now.
   **Every update goes into the notes and the CHANGELOG, not only the highlights** (Robert
   2026-11-14: "Zorg ervoor dat alle updates in de releasenotes staan. Niet alleen de top 4."):
   one line per user- or tester-visible change, with its TASK number. Cross-check: the task IDs in
   `git log --format='%h %s' <prev-tag>..origin/dev -- src/ scripts/ build.py platformio.ini`
   against the IDs in the new section; every ID that is left out is named in the tracking task
   with its reason (internal only, CI only, no behaviour change).
   **Embargo:** a fix under embargo (e.g. TASK-1934 until v1.7.10) gets one neutral line and
   nothing next to it that hints at the issue (no paths, no example requests, no "security").
4. README: beta disclaimer and highlights match the build. Docs-only commits may be
   pushed at any time.
5. Optional, for a beta with many changes: `/update-docs-2x --release <semver>-beta.N`
   updates the manuals, API and C4 docs and drafts items 1 and 4. It does not commit;
   commit its files with the narrative.

### Phase 2: Version bump + CHANGELOG rollover (one commit)

1. Set the tag:
   - First beta after alphas: `bin/bump-prerelease.sh` only increments the number
     (alpha.597 -> alpha.598). Use instead:
     ```bash
     python scripts/autoinc-semver.py src/OTGW-firmware --prerelease beta.1 \
       --update-all --print-updated > "$TMP/beta-updated.txt"
     ```
     and stage each listed file (the list uses `data\FSexplorer.html` with a
     backslash on Windows: stage `src/OTGW-firmware/data/FSexplorer.html` by name).
   - beta.N -> beta.N+1: `bin/bump-prerelease.sh` (stages its own files).
   - **Normal slot release (candidate already at beta.N in `version.h`):** no bump. The release
     docs (notes, CHANGELOG rollover, README, task file) are the docs-only release commit on top of the candidate, and the tag carries the
     candidate's number (beta.237, beta.250). Commit as `docs(release): v<semver>-beta.N release
     notes, CHANGELOG rollover and README (TASK-NNN)`.
2. Check: `grep -E "PRERELEASE|SEMVER_FULL" src/OTGW-firmware/version.h`.
   **The release commit when `dev` has moved on** (the way of beta.777: release commit 7cfba4e6f, merge f74c4f5f3). In a worktree of your own:
   1. Branch from the build commit: `git switch -c lane/release-beta.N <build commit>`. Commit the notes, the CHANGELOG rollover and the README there. The last
      of these commits is THE RELEASE COMMIT; write down its hash.
   2. `git fetch origin && git merge origin/dev`. Merge, never rebase and never cherry-pick: the release commit must keep its hash and its parent, or the newer
      firmware ends up between the build commit and the release commit and the script refuses.
   3. Check `CHANGELOG.md` by hand, also when git reports no conflict. The section of this release stays as it is in the release commit. Under
      `## [Unreleased]` only the entries stay that are not in this release: `git diff <build commit> origin/dev -- CHANGELOG.md` shows them.
   4. `git diff --stat origin/dev HEAD` shows only the release docs. Then push the merge in the coordinator's slot: `git push origin HEAD:dev`. When `dev` moved again,
      repeat steps 2 to 4; the release commit stays the same.
   5. Tag the release commit itself, not the merge: `--release-commit <release commit> --build-commit <build commit>`.
3. CHANGELOG: rename `## [Unreleased]` to `## [<semver>-beta.N] - <date>`, add an
   empty `## [Unreleased]` above it, update the link refs at the bottom. This must
   happen BEFORE the tag (memory: CHANGELOG Unreleased rollover).
4. `python evaluate.py --quick`: 0 failed.
   Full host sweep, in the test slot: `python scripts/host_cpp_sweep.py`, no FAIL (NEEDS-VS for `test_local_recording_redaction.py` runs natively: `python test/host/test_local_recording_redaction.py`). It runs the `test/host` C++ harnesses one at a time in WSL; `run_tests.py` skips them on a machine without g++ (TASK-3614).
5. Stage ONLY the bump files, `CHANGELOG.md` and the tracking task file. Never
   `git add -A`: the dev tree carries peer work.
6. Commit: `chore(release): <semver>-beta.N (TASK-NNN)` (the commit-msg hook needs
   that task file staged).

### Phase 3: Build and bench check

Build evidence is ledger lines, not chat: the developer adds the `build` line (hashes, sizes), the bench-tester the `bench` and `soak` lines with the evidence file, and the host and evaluator runs a `test` line. An AC or the publish gate that cites a result cites its line.

1. One build at a time (machine lock). esp32-combo only:
   ```bash
   OTGW_BUILD_JOBS=4 ./.build-python/python.exe build.py > "$TMP/build-beta.log" 2>&1
   grep -c "Successfully created ESP32S3 image" "$TMP/build-beta.log"   # 2 on a cold build (bootloader + firmware), 1 on a warm one (TASK-1921: the bootloader is cached)
   grep "Build completed successfully" "$TMP/build-beta.log"
   ls -la build | grep "beta.N+<githash>"                               # fresh mtimes
   ```
   Exit 0 alone proves nothing (build.py masks failures).
   On Windows run `build.bat` by full path from PowerShell (`cmd.exe /c "<repo>\build.bat"`):
   `./build.sh` in Git Bash can stop at once with "Python 3 not found" (2026-11-14). Check
   commit charge first. Never stop or unload an Ollama model or `llama-server` (Robert, interactive
   2026-12-22 18:27: "nee, geen unload van ollama uit geheugen"); when the commit charge is too high,
   pause our own test runs and wait. A build that outlives the 10-minute foreground limit moves to a background shell: keep
   the session busy until it ends, then check the log, not the exit code. Afterwards restore the
   build stamp (`git checkout -- src/OTGW-firmware/version.h src/OTGW-firmware/data/version.hash`).
2. The bench-tester agent (`otgw-bench-tester`, maintainer directive 2026-11-11) does steps 2 to 4;
   send it the request yourself, with a copy to the coordinator, with the githash and the absolute artifact paths. It saves
   settings, then OTA-flashes a **Classic + S3 Mini** bench unit (the supported public hardware):
   ```bash
   curl -s http://<ip>/api/v2/settings -o "$SCRATCH/settings-<ip>-before.json"
   ./.build-python/python.exe scripts/ota_flash.py --host <ip> \
     --app build/OTGW-firmware-esp32-combo-<v>.ino.bin \
     --fs  build/OTGW-firmware-esp32-combo-<v>.littlefs.bin
   ```
   Exit 0 and `settings: ... changed: none`. A settings diff is a finding unless a
   task in this beta adds or removes that key on purpose.
3. Health: `GET /api/v2/device/info` shows the new `fwversion`, PIC detected;
   after at least 5 minutes the bootcount has not moved (the flash itself adds 2:
   safeboot handover + new firmware), no crashlog (`GET /api/v2/device/crashlog`).
   **MQTT preflight and PASS criterion** (Robert, DM 1575388089852108851, 2026-11-26; owner and check: Robert, interactive 14:30, 2026-12-11, question 23, "C: vast met eigenaar + check"): before the soak clock starts the bench-tester checks, with `soak_mqtt_preflight.py`, that every unit under soak reports `mqttconnected=true` against the fixed bench broker `otgw-bench-mqtt` (a container on the NAS that runs all the time, owned by otgw-bench-tester; no run starts, stops or removes it) and not against the production broker, and puts that check line in the build ledger. If it is false at the start, switch to the bench broker then (save `/api/v2/settings` first, restore after, record the switch in the board file). During the soak at least 99 % of the health samples must show `mqttconnected` true; a lower share fails the soak. Details: `docs/guides/agent-build-and-bench.md` (Soak preflight).
4. If possible also run the user route: `/update` with the release zip in a browser.
5. A failed bench check publishes nothing: fix, new commit, rebuild.

### Phase 4: Push, tag, draft release

0. Read the ledger and run `python scripts/buildledger.py check <build> --for publish` before the tag; fix what it names (a missing soak, bench or waiver line) first.
1. `git fetch origin`; `origin/dev` must still be the parent of your commit.
   Then `git push origin HEAD:dev`.
2. Annotated tag on the bump commit:
   ```bash
   git tag -a v<semver>-beta.N <commit> -m "<semver>-beta.N: <one line>"
   git push origin v<semver>-beta.N
   git rev-parse --short "v<semver>-beta.N^{}"    # must be the bump commit
   ```
3. SHA256SUMS over the uploaded assets (in the scratchpad, not in build/):
   flash zip, `-merged-full.bin`, `.elf` (lets a crash be decoded later),
   `OTGW-safeboot-<v>.bin`. **Never upload the loose `.ino.bin` or `.littlefs.bin`,
   and never list them in SHA256SUMS** (TASK-3116): an old 1.x flash tool picks
   them up by name and writes them to an ESP8266 with `--erase-all`. They stay
   inside the flash zip under their own names. `scripts/beta_publish.py` refuses
   an asset name a 1.x tool matches (`loose_asset_violations()`).
   A SHA256SUMS written by hand uses two spaces between hash and name (`<hash>  <name>`, what `beta_publish.py` writes); `check_pages_release.py` also accepts the binary marker `<hash> *<name>` that plain `sha256sum` writes (TASK-3491).
   The capture tools are the one set that IS uploaded loose, and SHA256SUMS lists them: `capture-mqtt-debug.bat`, `capture-mqtt-debug.sh`,
   `capture-mqtt-debug-macos.sh`, `otgw_capture.py`, the `scripts/<name>.py` modules it imports (`sat_log_to_csv.py`) and the paho wheel. Each upload is the member
   of the same name in the flash zip (what was built and soaked). Before any draft exists the script refuses when a member is missing, when it differs from the
   file in the release commit (text after CRLF to LF, the wheel byte for byte) or when a `.sh` launcher has CRLF line endings.
4. Draft prerelease:
   ```bash
   gh release create v<semver>-beta.N --draft --prerelease --latest=false --verify-tag \
     --title "v<semver>-beta.N (<short theme>)" \
     --notes-file docs/releases/RELEASE_NOTES_<semver>-beta.N.md \
     build/OTGW-firmware-esp32-combo-<v>-flash.zip \
     build/...-merged-full.bin build/....elf build/OTGW-safeboot-<v>.bin "$SCRATCH/capture/"* "$SCRATCH/SHA256SUMS"
   gh release view v<semver>-beta.N --json isDraft,isPrerelease,assets \
     --jq '{d:.isDraft,p:.isPrerelease,a:[.assets[]|"\(.name) \(.size)"]}'
   ```
   Sizes must equal `build/` (and `$SCRATCH/capture/`, the capture members extracted from the flash zip). The flash zip carries the capture tools and flash
   scripts (check with `zipfile`). Anything off: stop and ask, do not publish.
   **Body limit:** GitHub refuses a body over 125000 characters (HTTP 422 "body is too long"),
   and the cumulative notes file passes that (beta.250: 163 KB). Then build the body from the file:
   the header up to and including "What changed since <previous beta>", a short "Earlier changes"
   section that links the full file at the tag
   (`https://github.com/rvdbreemen/OTGW-firmware/blob/v<semver>-beta.N/docs/releases/RELEASE_NOTES_<semver>-beta.N.md`),
   then every section from "SAT is off by default" to the end. Check its size
   (`wc -c`) and that it has no em dash, and pass it with `--notes-file "$SCRATCH/body.md"`.

#### Pages manifest for the one-click upgrade (TASK-3240, ADR-321)

Every public beta also updates the Pages branch, or the in-app update never offers it: the "Update from GitHub" page reads `channels.json` on
`https://rvdbreemen.github.io/OTGW-firmware/`, and betas 574 and 581 went out without their Pages push, so a unit on beta.577 was told "There is no newer
release" (2026-12-10). **Standing permission** (Robert, DM 1580549858341818459, 2026-12-10, his answer to the coordinator's DM 1580529322874249319):
"B, you need to make SURE that with a public beta release the gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my
persmission to always do that from now on, make it a default of the beta_publish.py script!" It covers the gh-pages push of every public 2.x BETA and nothing
else: a stable release (`/release-2x`) keeps its own per-action yes, and `beta_publish.py` refuses a stable tag.

`scripts/beta_publish.py` therefore does it by default (`--dry-run` prepares and commits in a scratch clone and pushes nothing):
1. Step 3c: clone `origin/gh-pages` into its own directory in the scratch directory (one per run, never a worktree; the origin of `--repo` must be an https
   or ssh URL on github.com for `--slug`, with no credentials in an https URL, or the script refuses before cloning), refuse when `channels.json` already
   names a NEWER beta (the in-app update would move backwards and its images would be deleted) or cannot be read or is not valid (the check cannot be done,
   so it fails closed; a missing `channels.json` is a first publication); only `--allow-pages-downgrade` overrides, and it shows in the 3c line, the ledger
   and the report. Then write `releases/<tag>/` (manifest and images) and
   `channels.json`, re-read every file against the manifest, commit. `--partition-layout` and `--needs-usb-from` default to the previous beta's manifest when
   `partitions_otgw_esp32.csv` is unchanged since its githash; otherwise the script refuses and asks for them. The format is
   `docs/design/oneclick-manifest-schema.md`.
2. Step 7 verifies the draft, step 7b makes ONE normal push (`HEAD:gh-pages`, never forced) and runs `scripts/check_pages_release.py --no-release --zip <flash zip>
   --sums <SHA256SUMS> --pages-commit <sha>` until it passes: channels.json names the tag, the images equal the soaked sha256 and the zip entries, the Pages
   build is built.
3. Step 8 publishes, step 9 re-downloads, step 9b runs the same check on the published release, step 9c deletes the scratch clone (a failed run and a dry run
   keep theirs). The report prints the `pages` line with the old and new commit.
4. A failure after the push exits non-zero, prints `PAGES WAS PUSHED` with the two revert commands (a `git revert` and a normal push) and writes a ledger line.
   It never reverts by itself: run the printed commands, or fix forward with the next beta.
5. `--no-pages` skips the step with a loud line (the in-app update will not see this beta until channels.json is pushed by hand). It cannot be combined with
   `--pages-dir` (a local-only directory, nothing pushed) or `--require-pages` (now the default, kept so old command lines still work).
   `--no-pages` is the exception and needs a reason: name it, and the reason, in the report to the coordinator, and push channels.json by hand
   before the announcement. Without a reason the Pages step stays on.
6. If the push itself goes wrong the script asks origin what is true (30 s timeout, no password prompt, never raises) and says one of four things, each
   with a ledger line: `PAGES WAS PUSHED` (it landed, revert commands), `PAGES PUSH DID NOT LAND` (gh-pages is still at the old tip; the tag is already pushed
   and the draft exists, so the tag is burned and the release stays a draft, the next attempt is the next beta), `PAGES STATE UNCLEAR` (gh-pages is at a commit
   that is neither the old tip nor ours: someone else pushed, either before ours, which was then rejected, or after it landed; the note gives the fetch and
   `branch -r --contains` check and, for the case that ours is inside, the way out that keeps their commit) or `PAGES PUSH OUTCOME UNKNOWN` (origin could not
   be read: the note gives the `ls-remote` check and the revert commands). The revert notes also say what to do when the revert push is rejected: fetch,
   reset to origin, revert again.

What this does not check (say so in the report when it matters):
- A second push to `gh-pages` between the clone (step 3c) and the push (step 7b) makes the push fail; nothing lands, but the tag is already burned.
- From the push until the publish (the check waits up to 900 s for the Pages build), and after a failed check, `channels.json` offers a beta whose GitHub
  release is still a draft, so its release page is not public yet.
- `needs_usb_from` and `partition_layout` are inherited from the previous beta only while `partitions_otgw_esp32.csv` is unchanged since its githash. A
  change to the safeboot image or the bootloader that also needs a USB flash is not seen: pass `--needs-usb-from` yourself then.
- `check_pages_release.py` reads `api.github.com` without a token (60 anonymous requests an hour per IP address). A rate limit or a dropped network after
  the publish prints the revert note for a healthy release: run the check by hand and revert only on a FAIL.
- The host tests use a throw-away repository with a bare origin and a recording stand-in for the check; the real network call and the real Pages build are
  only exercised by the live run (the check script itself has its own tests and was run against the live beta.584).
- The downgrade guard compares only the beta channel of `channels.json` with the tag being published.
- The ledger lines for an allowed downgrade or a skipped check are written at step 3c, before any push: they record the decision, not an outcome.
- The printed revert carries `-c "user.name=..."`; on Windows PowerShell a git user name that holds quotes or `$` needs quoting by hand.
- A `channels.json` that is not JSON is refused by `release_manifest.publish()` whatever `--allow-pages-downgrade` says: repair it on gh-pages. With the flag and
  a `channels.json` whose beta entry is not an object, `publish()` raises an AttributeError (a traceback, nothing pushed).
- The host rule reads the shape of the origin URL (`PAGES_ORIGIN_HOSTS` in the script; the host tests switch it off for their local bare origin); it does not
  resolve names.

#### Running Phase 4 and 5 with `scripts/beta_publish.py` (how beta.635 and beta.636 went out)

The script does the tag, the SHA256SUMS, the draft, the Pages push, the publish and the read-backs in one run; the manual commands of Phase 4 and 5 are the fallback. Order that worked on 2026-12-16 (beta.636):
1. Soak the release binary (the verdict file below), make the docs-only release commit, merge `origin/dev` into it when `dev` has moved on (Phase 2) and push with the coordinator's slot (plain `git push origin HEAD:dev`).
2. `--dry-run` first, then the real run with `--yes-publish` (a real run refuses until two dry runs on two different betas are in `beta-publish-dryruns.tsv`):
   ```bash
   python scripts/beta_publish.py --tag v<semver>-beta.N --release-commit <docs commit> --build-commit <commit the soaked build came from> \
     --build-dir <worktree>/build --soaked-sha256 <sha256 of the soaked .ino.bin> --verdict <verdict file> \
     --notes docs/releases/RELEASE_NOTES_<semver>-beta.N.md --theme "<short theme>" [--require-text "<phrase>"] --yes-publish
   ```
   `--partition-layout` and `--needs-usb-from` may be left out while `partitions_otgw_esp32.csv` is unchanged. The release commit may add nothing under `src/`, `libraries/`, `scripts/`, `build.py`, `platformio.ini` after the build commit; the zip githash must equal `--build-commit`.
3. Verdict file (written by the bench-tester from the ledger, never typed by hand): `verdict: PASS`, `soak_minutes: <n>`, `sha256: <the soaked .ino.bin>`. **The script enforces `MIN_SOAK_MINUTES = 60`** and refuses `soak_class: small` (TASK-3466): never write a longer `soak_minutes` than the run had.
   Only the maintainer can waive the 60 minutes for one publish: pass his words verbatim with `--soak-waiver "<his words>"` (TASK-3636). The script then accepts a PASS soak under 60 min, writes a `soak WAIVER` ledger line with the words and adds them to the `PUBLISHED` line and the report. An empty quote is refused, and the waiver lifts nothing else (`soak_class: small` and a non-PASS verdict stay refused).
   **The script checks the publish window** (CHECKPOINT 1): a real run is refused outside 07:00 to 22:00 (Europe/Amsterdam) and within 1 hour of the last published 2.x beta; a dry run only reports it. It does not check whether a newer build is ready: do that yourself (CHECKPOINT 1). For the hotfix exception of Phase 0, or on Robert's words, pass `--window-exception "<reason>"`: the reason goes into the ledger, the `PUBLISHED` line and the report.
4. The ledger is `_builds/<semver>-beta.N+<githash>.md`; the script finds it by the zip in the build directory (TASK-3472). No copy under another name.
5. Read the output: every `[PASS]` line of the two Pages checks and the `re-downloaded N assets, every sha256 equals` line are the evidence; quote them in the `publish` ledger line.

### Phase 5: Publish and verify

0. Read the whole ledger again and run `python scripts/buildledger.py check <build> --for publish`. The coordinator rewrites the STATUS block before each publish. Publish only when the check passes; the publish itself is a `PUBLISHED` line in the ledger (release URL, SHA match). A missing line is a missing proof: ask, do not publish.
   **A publish by hand skips four things that `beta_publish.py` does by itself. Do them, or do not publish by hand** (beta.706, 2026-12-21: published by hand, the update channel kept naming beta.694 for hours, TASK-3663):
   the publish window, no loose `.ino.bin` or `.littlefs.bin` asset (TASK-3116), the Pages push with `python scripts/check_pages_release.py --tag v<semver>-beta.N` ending in `RESULT: PASS`, and the `PUBLISHED` ledger line plus `python scripts/ledger_backup.py`.
1. A draft's URL is `releases/tag/untagged-<id>`. Publish with:
   `gh release edit untagged-<id> --draft=false --prerelease --latest=false --tag v<semver>-beta.N`
   **Every edit of a draft (body, assets) gives it a NEW `untagged-<id>` URL**, and the API then
   reports `tag_name` as that untagged name; the old URL returns "release not found" (beta.401,
   2026-11-20). After any edit, publish by release id instead, which also sets tag and target
   explicitly:
   ```bash
   RID=$(gh api repos/rvdbreemen/OTGW-firmware/releases --jq '.[] | select(.draft and .name|startswith("v<semver>-beta.N")) | .id')
   gh api -X PATCH repos/rvdbreemen/OTGW-firmware/releases/$RID -f tag_name=v<semver>-beta.N \
     -f target_commitish=<release-commit-sha> -F draft=false -F prerelease=true -f make_latest=false
   ```
   When you correct a phrase in the body, check it occurs once: the cumulative notes repeat older
   disclaimer lines, and a global replace also rewrites the history of earlier betas.
2. Verify:
   ```bash
   gh release view v<semver>-beta.N --json isDraft,isPrerelease,tagName --jq .
   gh api repos/rvdbreemen/OTGW-firmware/releases/latest --jq .tag_name   # still the 1.x stable
   curl -sL -o "$TMP/dl.zip" "https://github.com/rvdbreemen/OTGW-firmware/releases/download/v<semver>-beta.N/<zip name with + as %2B>"
   sha256sum "$TMP/dl.zip"                                                # equals SHA256SUMS
   python -I scripts/check_pages_release.py --tag v<semver>-beta.N --expect-app-sha256 <soaked sha256> --wait 900   # GET only; PASS or stop
   gh release view v<semver>-beta.N --json assets --jq '[.assets[].name]'    # the capture files and the wheel are there
   ```
   `scripts/beta_publish.py` runs the Pages check itself (steps 7b and 9b) and re-downloads every asset, the loose capture files included (step 9); run these by
   hand after a manual publish, or when the script reported `pages: SKIPPED`. Announce nothing (Discord, #beta-testing) before the check has printed PASS
   for this beta.
3. Message the peers: "beta.N tag out", dev is free. The bench unit stays on the release build
   overnight unless the next slot needs a newer candidate soaked on it (the next slot then skips
   when nothing newer had its hour there).

### Phase 6: Publish the zip and announce

Every post (the #alpha-testing zip post, the #beta-testing announcement) gets its own `publish` line with the message id.

1. **#alpha-testing: zip post or note** (every tag is published once, TASK-1809).
   First look the key up in the machine-wide post ledger:
   ```bash
   P="${LOCALAPPDATA:-$HOME/.local/share}/OTGW-capture"
   grep -x "<semver>-beta.N" "$P/published-tags.txt"; grep -P "\t<semver>-beta.N\t" "$P/published-posts.tsv"
   ```
   - **Key found** (the normal case: the release commit is docs-only on top of the
     candidate, so it carries the candidate's beta.N, and the candidate's developer
     already posted that zip on the alpha track): do NOT run the post script. It
     refuses with "prerelease ... was already published", in any phase, before or
     after the GitHub publish; the refusal comes from this local ledger, not from
     GitHub (beta.174, beta.224 and beta.237 all hit or skipped it). Instead the
     coordinator posts a short #alpha-testing note: "beta.N is now the public beta",
     the release link, and the message id of the earlier zip post from
     `published-posts.tsv`. The firmware in that zip equals the release build except
     the githash string (the release commit changes only docs).
   - **Key not found** (the release commit carries its own bump, e.g. the first beta
     after the alphas): post the zip as below. The post script refuses unless the zip
     githash is HEAD. If HEAD moved after the tag, post from a temp worktree at the tag:
   ```bash
   git worktree add --detach ../wt-beta-post <tag-commit>
   OTGW_REPO="$(cd ../wt-beta-post && pwd)" bash scripts/discord-post-build.sh \
     -m "<short note + release link>" "$PWD/build/<flash zip>"
   git worktree remove ../wt-beta-post && git worktree prune
   ```
   Add the row to `.claude/alpha-build-ledger.local.md` (for a note: "zip already
   posted as alpha beta.N" and both message ids).
2. **#beta-testing announcement** (sent without showing it first under the rule of CHECKPOINT 1
   above; show it first only when it announces something new to weigh). One post per release; when two betas go out within 3 h, they may be
   combined in one message, newest release link first.
   Channel `914498730001072149`, via `mcp__discord-mcp__send_message` (the webhook
   only reaches #alpha-testing). If the MCP is down, post through the Discord REST API with the
   bot token from the user environment (`DISCORD_TOKEN`, header `User-Agent: DiscordBot (local, 1.0)`,
   never print the token) and read the message back by its id.
   **Every change since the previous #beta-testing release post** (Robert 2026-11-15: "de
   releases notes op discord altijd alle wijzigingen sinds laatste discord publicatie laten
   zien"). Not highlights: the full list. Scope = every beta.N since the previous public beta
   that was announced in #beta-testing (find that post: read the channel back for the last
   bot message with a `releases/tag/v2.0.0-beta.` link; a skipped slot means its betas are
   still unannounced and belong in this post). Source = the "What changed since" section of
   the notes file plus the CHANGELOG `[<semver>-beta.N]` section; one plain-language line per
   user- or tester-visible change with its TASK number, grouped by beta.N or by theme;
   internal-only or CI-only changes may be left out but are counted ("plus N internal
   changes"). Cross-check: every TASK id in the CHANGELOG section is in the post or in that count.
   Discord caps a message at 2000 characters: split into numbered parts ("1/3", "2/3", ...),
   each under 2000, sent in order; part 1 carries the title line and the release link, the
   last part the disclaimer, before-you-flash and how-to-report blocks.
   Content, for testers coming from 1.x:
   - title line with the version, the release link, and "changes since beta.<previous announced>"
   - what 2.x is (ESP32-S3, S3 Mini replaces the Wemos, PIC stays, combo zip)
   - the full change list as above, SAT off by default
   - BREAKING changes since the previous announced beta, each on its own line
   - the beta disclaimer: what was not tested, stay on 1.x if you need stability,
     going back to 1.x means the Wemos back in
   - before you flash: save settings, USB first flash for a new S3 Mini
     (`flash_otgw.bat` / `./flash_otgw.sh`, menu choice 2 = factory reset, then type ERASE), `/update` with the zip on
     a 2.0.0 unit, port 25238 opt-in, read Breaking changes + Known issues
   - how to report (here or a GitHub issue; the capture tool is a download on the release page, all its files in one folder, and the upload zip it makes)
   After sending, read the channel back and check the text arrived intact (every part, in order).
   Record the message ids of all parts in the tracking task; the next release starts its
   change list from this post.
3. **Tell the people who asked for it** (Robert, standing order 2026-11-27, typed in a session, no message id: "Informeer de gebruikers of testers die ideeen, features of taken aangedragen hebben op het moment dat ze gepubliceerd worden als een beta"). The comms session (BlueFlame) owns this step. Map each TASK that shipped to its source: the task file's links, the Discord message, the GitHub issue or PR, `.claude/discord-people.local.md`. Send one short message per person per release, in the place where they asked (their Discord thread or channel, or the GitHub issue), in English, answer first, with the real `<@ID>` mention: what changed, what is and is not verified, and the release link. Only things that actually shipped in this release. Keep a ledger in `OTGW-field-data/_comms/contributor_notices_<tag>.md` (person, task, place, message id); no notice twice. The notes and the CHANGELOG record the source per TASK while the lines are written (Phase 1), so this mapping is cheap.
4. **Tell Sergeant D what changed in SAT** (Robert, DM 1575991503850053673, 2026-11-27 22:47: "Ook wil dat je voortaan sergeant vertelt wanneer je SAT aanpassing doorgevoerd hebt wat er aangepast is"). Owner: BlueFlame. One post per beta in `#dev-sat-mqtt` (with his real `<@ID>` mention, English, answer first, no build announcement) that lists: the numbers of HIS entries that are implemented in this beta; what the firmware does now, before and after, in plain words; what was tested and what was not (host tests, simulator bench, a real boiler or not); and the beta that carries it. Source: the Final Summaries of the tasks, the "SAT changes in this beta" block of the release notes, and the entries in `docs/sat/decisions`. Only things that shipped in this beta; a change that is not in the build is not announced. Record the message id in the tracking task.

### Phase 7: Close out

1. Tracking task: Final Summary names the evidence per AC (build lines, bench
   numbers, release URL, SHA match, post IDs). Waived ACs stay unchecked, the waiver
   is named, and the open work moves to a follow-up task. Then Done.
2. Commit + push the backlog files (docs-only).
3. The ledger stays 7 days after its `PUBLISHED` line; the nightly cleanup archives it (`python scripts/buildledger.py archive --days 7`).

## Post-publication corrections

Assets are immutable after publish; the body is not.
- Fix the release-notes file on `dev`, commit, push, then
  `gh release edit v<semver>-beta.N --notes-file docs/releases/RELEASE_NOTES_<v>.md`.
- A broken asset cannot be replaced: ship beta.N+1.

## Times and quotes in this skill

A quote of Robert with a DM id can be read back. A quote with only a date was typed in a session: there is no message to read, and the time is not known. On 2026-12-22
(TASK-3682) the DM channel of 25 to 28 November was searched for the quotes of those days; three times of 2026-11-25 (22:00, 22:20 and 22:50) turned out to be later than the commits that
recorded them, so they were replaced by the commit. New lines follow `.claude/rules/discord.md`: the message id, or `interactive, HH:MM` from `date`.

## Known traps

1. **Immutable releases**: no asset upload, replace or delete after publish. Hence draft first.
2. **A deleted release burns the tag name forever.** Bump to the next beta number and say so in the commit message.
3. **`--latest=false` is required** on every 2.x beta (dev is the default branch).
4. **Moving HEAD** (a peer push, a rebase) after the build means the post script refuses that zip: rebuild, or post from a worktree at the tag commit.
5. **Stale narrative at the tag** is permanent in the tagged tree: finish Phase 1 before Phase 2.
6. **"prerelease ... was already published"** from the post script means the beta.N key is in the local post ledger (Phase 6.1), not that GitHub refused anything. Moving the post before the publish does not help; post the note instead (TASK-1809).
7. **`bin/bump-prerelease.sh` cannot change the word** (alpha -> beta): use `autoinc-semver.py --prerelease`.
8. **Release body over 125000 characters** is refused at draft time: use the trimmed body of Phase 4.4.
9. **Tag the release commit, not HEAD**: with no freeze, HEAD has usually moved on by T. `git tag -a v<semver>-beta.N <release commit>` and check `git rev-parse --short "v<semver>-beta.N^{}"` equals it.
10. **Numbers in the notes come from the verdict file and the ledger, never from a draft** (beta.635, 2026-12-16): its body said "52 minutes" and "two more hours" before the run had finished; the live body was replaced with `gh release edit` after the real figures were known. Fill every soak placeholder (`<<...>>`) from the ledger line, grep the final file for `<<` and for em dashes, and read the live body back after any edit (the old claim is gone and the new one occurs once).
11. **The zip post from the build worktree**: when the build was made in a lane worktree whose HEAD still equals the zip githash and `src/` is clean (beta.636: HEAD `abcfb3783`, zip `abcfb37`), run `scripts/discord-post-build.sh` from there with `OTGW_REPO` set to that worktree. If the key is already in `published-tags.txt`, post the note instead (Phase 6.1).
12. **Loose capture tools must be uploaded BEFORE the publish** (beta.706, 2026-12-21): the release is immutable, so the bat/sh/py/wheel set could not be added after publish and the beta.706 notes had to say the tools are only inside the flash zip. Next beta: run `scripts/beta_publish.py`, which uploads the loose set to the draft before publishing, and check the draft lists them before `gh release edit --draft=false`.

## Important rules

- A fact that is not in the build ledger is not evidence (Robert, 2026-11-29).
- Never push to `main` or `release/2.x` from this flow. Never force-push.
- Build and evaluator gates are mandatory; a red gate means no tag.
- Do not flash the PIC. Clear any test HTTP password before ending.
- Never print the webhook URL.
