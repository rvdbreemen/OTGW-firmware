---
name: release-2x
description: Publish a stable 2.x (ESP32-S3) release from the release/2.x branch: freeze a tested dev commit into release/2.x, drop the prerelease tag, build esp32-combo, bench check, annotated tag, draft-first GitHub release, NL + EN announcement
disable-model-invocation: true
---

# /release-2x: OTGW-firmware 2.x Stable Release Skill

Publish a stable 2.x release (`v2.0.0`, `v2.0.1`, `v2.1.0`, ...). This is the 2.x
counterpart of `/release` (1.x only) and the stable sibling of `/beta-release-2x`.

## Usage

```
/release-2x 2.0.0
```

The argument is the target version without `v`.

## Branch model (maintainer decision 2026-11-01, TASK-1545)

| Branch | Role |
|---|---|
| `dev` | 2.x development: alphas and betas (`/beta-release-2x`) |
| `release/2.x` | **Stable 2.x line.** Every stable 2.x tag sits on this branch. Created from dev at the first 2.x stable. |
| `otgw-1.x.x` | 1.x maintenance/LTS line |
| `release/1.x` | 1.x release branch (formerly `main`, renamed 2026-12-29): stays the 1.x stable line until 1.x is end-of-life. Not touched by this flow. |

Why not "merge dev into release/1.x" as in `/release`: `release/1.x` (formerly `main`) is not an ancestor of `dev`
(1840 commits apart on 2026-11-01), so that merge is a large conflict merge, and
main still carries 1.x users.

`release/2.x` only ever receives: a fast-forward to a tested dev commit, a
cherry-picked hotfix, the production version commit and release-doc fixes. It
never merges back into dev as a whole: its production commit comments out
`_VERSION_PRERELEASE`, which dev must keep. Doc fixes go to dev by cherry-pick.

## Versioning and build numbering (Robert, DM 2026-12-29 ~22:35 CET)

- The build numbering follows semver: the build id is the semver of the line plus the githash (`2.0.1+<hash>`); the release build carries no prerelease part.
- Every new semver resets the prerelease numbering: `2.0.1-alpha.1`, then `2.0.1-beta.1`, `beta.2`, ... (`python scripts/autoinc-semver.py --prerelease beta.1 --update-all`). Never continue the old beta series across a semver change.
- A fast minor may skip a public beta/RC build: go straight from the tested dev commit to the stable release build on `release/2.x` (Phase 3, version without prerelease). 2.0.1 does this.
- After publishing a release, `dev` moves to the next patch level with `_VERSION_PRERELEASE beta.1` (Phase 7, Robert DM 2026-12-29 ~22:50: at least a patch level up and reset the beta numbering; 2.0.1 -> dev 2.0.2-beta.1); never `alpha.1`.
- Once 2.0.1 starts, dev is `2.0.1-beta.1` and every subsequent dev build counts up from there (`beta.1`, `beta.2`, ..., never `beta.1057` from the old series); the fast stable release build from `release/2.x` is `2.0.1+<githash>` without prerelease; the next new semver (2.0.2/2.1.0) restarts at `beta.1` again (Robert, DM 2026-12-29 ~22:40: "Dus als je builds doet, dan moet het wel met een reset naar beta.1 en verder.").

## Writing style rules

- **Never use em dashes.** All release text in English (the NL Discord post in idiomatic Dutch). No emojis.
- **The OpenTherm Gateway OTGW32 may be named in docs and on GitHub; it is one of the two supported hardware configurations for firmware 2.0 (Robert, 2026-11-27). No Discord announcement of the hardware launch until Robert says so (silent launch, 27 Nov 2026).**

## Checkpoints (3)

1. Robert's go, including the "Latest" decision and every waiver (Phase 0).
2. Release content review: notes, CHANGELOG section, README (Phase 2).
3. Discord messages, NL and EN (Phase 6).

Each push to `release/2.x` happens only inside this flow after checkpoint 1.

## Process

### Phase 0: Preconditions and go

0. **Build ledger** (Robert, 2026-11-29; "The build ledger" in `docs/guides/agent-build-and-bench.md`): open `python scripts/buildledger.py open <semver>` and link the file in the tracking task. Every phase adds its facts as lines (`python scripts/buildledger.py add <build> <who> <type> "<fact>" ["<evidence>"]`). A fact that is not in the ledger is not evidence. A different binary than the soaked or benched one needs its own `soak` and `bench` lines or a `waiver` line with Robert's words verbatim.
1. The candidate is a dev commit that shipped as a beta (or rc) and passed field
   testing. Name it: `CAND=<commit>` (usually the last beta tag: `git rev-parse "v2.0.0-beta.N^{}"`).
   Everything between that beta and `CAND` must be bench-tested.
2. Gates on the candidate: the open release blockers in the tracking task; a **75 min soak** on the exact production
   binary with MQTT connected, without a restart (it and the other gates may run on the local production build of
   Phase 3b before the go); **field proof** for anything longer; and capture runs on Windows, Linux and macOS
   (TASK-1544 for the first stable). Report each as met or not met with evidence.
   - **The stable release is the only one with a long soak: 75 min** (Robert, 2026-12-24 11:15: "Breng maximale soak tijd op 15min. Alleen voor een
     echte release gaan we lang soak van 75min doen."). The 15 min soak of its beta does not count for it. 75 min passes 3600 s uptime, which a beta
     soak does not reach. `buildledger.py check <v> --for publish` refuses a `soak` line under 75 min when `<v>` has no prerelease part.
     Longer running time comes from remote telemetry (Robert, 2026-12-16 21:55: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij,
     met remote telemetry").
   - The field proof is row F1 of TASK-3482 (AC10 of TASK-1740): remote telemetry of tester units on the beta that carries the
     candidate, 24 h per unit. A restart, a REST 503 or a largest free block under 8192 B in that window blocks the stable. No field
     data is reported to Robert as no evidence, not as passed. How many units at least is an open question for Robert:
     put it to him by DM before relying on field data.
3. **CHECKPOINT 1** (by Discord DM via the coordinator, never as an interactive CLI question; one question per
   decision, with a recommendation. A release is a hard stop: only Robert's explicit yes as a reply to a DM that names
   the version and the action counts, TASK-1829):
   - the go for version `<v>` on `CAND`;
   - each unmet gate: waive or wait;
   - **GitHub "Latest"**: mark this 2.x stable as Latest (recommended once 2.x is
     the line new users should take), or keep the 1.x stable as Latest. Once a 2.x
     stable is Latest, every later 1.x release must use `--latest=false`.
   Record the answers in the tracking task before any push.
4. Freeze pushes: message every live peer session (`ListAgents`) to hold dev pushes and builds.
5. `git fetch origin --tags`. Previous 2.x stable (none before 2.0.0):
   `git tag --list 'v2.*' --sort=-v:refname | grep -v -- '-' | head -1`.

### Phase 1: Move release/2.x to the candidate

1. First 2.x stable (branch does not exist: `git ls-remote --heads origin release/2.x` is empty):
   ```bash
   git push origin "$CAND:refs/heads/release/2.x"
   ```
2. Later stables (feature release from dev): fast-forward only.
   ```bash
   git worktree add ../wt-release-2x origin/release/2.x
   cd ../wt-release-2x && git merge --ff-only "$CAND"
   ```
   A refused fast-forward means release/2.x has commits dev lacks (a hotfix or the
   previous production commit). Stop and ask; do not resolve it silently.
3. Patch release (2.0.x hotfix): the fix lands on dev first (normal per-task
   cadence: tests, bench, alpha tag), then `git cherry-pick -x <fix>` onto release/2.x.
4. Work in the `wt-release-2x` worktree from here on. Fresh worktree:
   `git submodule update --init --recursive src/libraries/OpenTherm src/libraries/SimpleTelnet`.
   Never check out release/2.x in the main dev tree.

### Phase 1c: Release type assessment (patch / minor / major) - mandatory before freezing

Before choosing the version number and freezing the candidate (Phase 1/2), classify the changes since the previous stable release by SemVer (Robert, DM 2026-12-29 ~23:00 CET: "En let op, voor een release moet je altijd de inschatting nog doen of het een patch is, een minor of a major release."):
- breaking changes -> major;
- new functionality or visible behaviour additions -> minor;
- bug fixes, tooling or docs only -> patch.
Record the assessment with a one-line justification in the release notes and the tracking task BEFORE choosing the version number; the post-publication dev bump follows the same level (+1), at least a patch (Phase 7). The 2.0.1 assessment is in `docs/releases/RELEASE_NOTES_2.0.1.md`.

### Phase 2: Release content (CHECKPOINT 2)

1. `docs/releases/RELEASE_NOTES_<v>.md`: start from the last beta's notes. Remove
   the beta disclaimer; keep the SAT status as it really is; BREAKING changes since
   the 1.x line (first stable) or since the previous 2.x stable; Known issues;
   what is lost once at the update when `scripts/rtc_layout_release.json` holds lines in `moved_on_purpose` (TASK-3828),
   with their reason;
   upgrade routes (USB first flash for a new S3 Mini, `/update` with the zip on a
   2.x unit, `--migrate` for an old layout); how to report.
2. CHANGELOG: on release/2.x rename `## [Unreleased]` to `## [<v>] - <date>`, add an
   empty `[Unreleased]` and the link refs. The beta sections stay below it.
3. README: no beta disclaimer, highlights for `<v>`.
3b. `CONTRIBUTORS.md`: refresh the counts and add new contributors since the previous public stable release (GitHub merged PRs, commits and issues; Discord activity), names as people use them in public; update the short list on the web UI About screen to match. Robert's decision 2026-11-20: every public stable release (TASK-2947).
4. `/update-docs-2x --release <v>` in `../wt-release-2x` for the manuals, API docs,
   C4 docs, `BREAKING_CHANGES.md` and the notes draft. It does not commit and skips
   cleanup; its files are part of this checkpoint and of the Phase 7 cherry-pick.
5. Every claim checked against code (`file:line`) or an ADR. Checks:
   ```bash
   grep -n -E "TODO|TBD|XXX|—" docs/releases/RELEASE_NOTES_<v>.md
   grep -o -E "\]\([^)]+\)" docs/releases/RELEASE_NOTES_<v>.md | grep -v -E "\(https?://|\(#"
   ```
6. **CHECKPOINT 2**: show the categorized changes, the contributor list (GitHub PRs,
   #alpha-testing, #beta-testing; maintainer excluded) and the generated texts. Wait
   for approval. Commit the docs on release/2.x.

### Phase 3: Production version commit

1. Comment out the prerelease, so the build is a clean `v<v>`:
   ```bash
   sed -i 's|^#define _VERSION_PRERELEASE |//#define _VERSION_PRERELEASE |' src/OTGW-firmware/version.h
   python scripts/autoinc-semver.py src/OTGW-firmware --update-all --print-updated
   grep -n -E "PRERELEASE|SEMVER_FULL" src/OTGW-firmware/version.h   # //#define ..., "<v>+<hash>"
   ```
   Do NOT use `--prerelease none`: the define then still exists, and
   `#if defined(_VERSION_PRERELEASE)` keeps the debug-only code in
   `networkStuff.ino` (lines ~205-414) and the prerelease telnet debug in
   `OTGW-firmware.ino` switched on.
   For a new core version (2.0.0 -> 2.0.1) set `_VERSION_MAJOR/MINOR/PATCH` by hand first.
2. `python evaluate.py --quick`: 0 failed.
3. Commit. The pre-commit hook only accepts a changed `#define _VERSION_PRERELEASE`
   line, so this single commit uses the documented bypass, with the reason:
   ```bash
   OTGW_BUMP_HOOK_DISABLE=1 git commit -m "chore(release): v<v> production build (prerelease tag commented out)

   Hook bypass: the bump hook cannot see a commented-out prerelease as a bump."
   ```

### Phase 3b: Dry run before the go (optional, no push)

The production commit may be built and benched locally before Robert's go (Phase 3, Phase 4), in a locally created `wt-release-2x`
(first stable: `git worktree add -b release/2.x ../wt-release-2x <CAND>`), with no push of `release/2.x` and no tag. The published asset is
exactly that benched file: after the go, push the same commit fast-forward (no amend, no rebase, no rebuild), tag it, and verify that the
sha256 of every release asset equals the one recorded at the bench. Any changed commit, even a docs change, means rebuild and bench again.
Checkpoint 1 still gates every push, the tag and the publish (Robert, via the coordinator, 2026-11-25).

### Phase 4: Build and bench check

The build hashes, the bench results, the soak and the field proof are ledger lines written by whoever did them; this phase cites those lines, not chat.

1. Announce the build; one build at a time; esp32-combo only:
   ```bash
   OTGW_BUILD_JOBS=4 ./.build-python/python.exe build.py > "$TMP/build-<v>.log" 2>&1
   grep -c "Successfully created ESP32S3 image" "$TMP/build-<v>.log"   # 2 on a cold build (bootloader + firmware), 1 on a warm one (TASK-1921: the bootloader is cached)
   grep "Build completed successfully" "$TMP/build-<v>.log"
   ls -la build | grep "<v>+"                                            # no -beta/-alpha in the name
   ```
   The worktree needs its own `.build-python` (run `build.bat` once in it). Do not
   run the main tree's `.build-python/python.exe build.py` from a worktree: that
   embedded Python (`python312._pth`) imports the main tree's `config.py`, so
   `BUILD_DIR` is the main tree's `build/`, which it cleans (TASK-1553). If you
   must, put the worktree first on `sys.path`:
   `python.exe -c "import sys,runpy; sys.path.insert(0, r'<wt>'); sys.argv=['build.py']; runpy.run_path(r'<wt>\build.py', run_name='__main__')"`.
   A fresh worktree also needs `mkdir build` first.
2. Bench, by the bench-tester agent (`otgw-bench-tester`, maintainer directive 2026-11-11; request it
   through the coordinator), at least the Original OTGW + S3 Mini, preferably two units:
   - save settings, OTA with `scripts/ota_flash.py` (exit 0, `changed: none`);
   - the user route: `/update` with the release zip;
   - `device/info` shows `<v>+<hash>` with no prerelease part, PIC detected;
   - telnet: the prerelease debug output is off;
   - after 30 minutes or more: bootcount unchanged, no crashlog.
3. A failed bench check: fix on dev first, cherry-pick, new production commit, rebuild.

### Phase 5: Push, tag, draft, publish

0. Before the push, the tag and the publish: read the ledger and run `python scripts/buildledger.py check <build> --for publish`. The publish is a `PUBLISHED` line. The ledger is kept 7 days after it, then archived (`python scripts/buildledger.py archive --days 7`).
1. `git push origin HEAD:release/2.x` (after checkpoint 1; never force).
2. Tag and verify:
   ```bash
   git tag -a v<v> -m "v<v>: <short title>"
   git push origin v<v>
   git rev-parse --short "v<v>^{}"
   ```
3. SHA256SUMS (scratchpad) over the flash zip, `-merged-full.bin`, `.elf`,
   `OTGW-safeboot-<v>.bin`. No loose `.ino.bin` or `.littlefs.bin` asset and no such
   name in SHA256SUMS (TASK-3116): an old 1.x flash tool would write them to an
   ESP8266. They stay inside the flash zip.
4. Draft:
   ```bash
   gh release create v<v> --draft --verify-tag --title "v<v> - <Short Title>" \
     --notes-file docs/releases/RELEASE_NOTES_<v>.md <assets> "$SCRATCH/SHA256SUMS"
   gh release view v<v> --json isDraft,isPrerelease,assets --jq .
   ```
   Not a prerelease. Sizes equal `build/`; the zip holds the capture tools and the
   flash scripts. Anything off: stop and ask.
4b. Pages manifest for the one-click upgrade (TASK-3240, TASK-3247, ADR-321), a REQUIRED step of every stable release (2026-12-29: v2.0.0 was published without it, gh-pages stayed on the previous beta and channels.json had "stable": null, so /update could not find 2.0.0): write and verify it locally with
   `python scripts/release_stable_manifest.py --pages-dir <pages-checkout> --tag vX.Y.Z --githash <hex> --app <app.ino.bin> --fs <littlefs.bin> --partition-layout safeboot3 [--needs-usb-from <version>]`
   (stable tags only; it re-reads every image, refuses a missing file, a size or sha256 that differs from the manifest, and a channels.json that
   does not name this release; exit 2 = refused, stop the release). `--verify-only` re-reads an already published tag. The script never pushes:
   pushing the Pages branch is a hard stop, only after Robert's yes by DM naming that action. Format: `docs/design/oneclick-manifest-schema.md`.
   Robert's standing permission of 2026-12-10 (DM 1580549858341818459) to push the Pages branch with every public beta covers BETAS ONLY
   (`/beta-release-2x`, `scripts/beta_publish.py`); it does not extend to a stable release. After the push, run
   `python -I scripts/check_pages_release.py --tag vX.Y.Z --expect-app-sha256 <sha256 of the .ino.bin> --wait 900` (GET only) and stop on a FAIL.
   Then confirm that the /update GitHub source finds the new stable (channels.json "stable" == this tag, not the beta); the header chip (releases API) alone is not enough.
5. Publish (draft URL is `untagged-<id>`):
   ```bash
   gh release edit untagged-<id> --draft=false --tag v<v> --latest=<true|false per checkpoint 1>
   gh api repos/rvdbreemen/OTGW-firmware/releases/latest --jq .tag_name
   ```
   Download the zip from the release and compare its SHA-256.
5b. Release gate: the release is NOT complete and must not be announced as complete until the Pages stable manifest of step 4b is live: gh-pages pushed with Robert's explicit yes, channels.json "stable" == this tag, check_pages_release PASS, and the /update GitHub source offers the new stable. If the push yes is still pending, record the release as pending for the Pages step in the tracking task and do not close it (v2.0.0 incident 2026-12-29).
6. Release the peers: "v<v> tag out".

### Phase 5c: Publication completeness gate (after the publish, before Phase 6)

Run `python scripts/check_release_publication.py --tag v<v>` (TASK-3944). It must end with PASS and exit 0 before anything is announced; with any FAIL the release is NOT complete, the tracking task stays open with the failing lines quoted, and nothing is called published. It checks: (a) the GitHub release is latest == tag, the asset count/names and the flash-zip sha256 equal the recorded values; (b) GitHub Pages channels.json "stable" == tag and releases/<tag>/manifest.json sha256/size equal the release .ino.bin and .littlefs.bin; (c) README version and branch references on origin/dev, origin/release/2.x and origin/release/1.x (current stable mentions, 1.x links point at the v1.x tag not /releases/latest, no stale version like v1.7.11); (d) the /update GitHub source condition (channels.json stable).
Rules learned from the v2.0.0 publication retro (OTGW-field-data/_retro/2026-12-29-2.0.0-publication.md):
- Announcements: compare with the previous stable post in that channel; no RC comparisons; no TASK numbers; all headline features from the release notes (including frost protection); the complete CONTRIBUTORS list with roles and no counts; one uniform style; no sort wording; no 'leading' claim.
- Single source: this skill and the release checklist; no ad-hoc runbook beside them.
- README and branch pointers are part of the gate, not a follow-up.
- /update is acceptance-tested (channels.json stable) before the release is called complete; the header chip (releases API) alone is not proof.
- Record the thanks/SAT note status in the tracking task (BlueFlame thanks, Sergeant D SAT note).

### Phase 6: Announce (CHECKPOINT 3)

1. Draft both posts: Dutch in `#nederlandse-ondersteuning` (`815561033036333076`),
   English in `#english-support` (`931267109726593116`). A short note in
   `#beta-testing` (`914498730001072149`) for the testers, with thanks. Each under
   2000 characters per message: version, what it is, who should update and how, the release
   link, contributor credits. **Every post lists all changes since the previous release post
   in that same channel** (Robert 2026-11-15), not only highlights: one plain-language line per
   user-visible change; split into numbered parts ("1/3", ...) when it passes 2000 characters.
   For the support channels the previous post is the last stable announcement there; for
   `#beta-testing` it is the last beta announcement (so the list there covers what changed since
   the last announced beta). Record all message ids in the tracking task.
2. **CHECKPOINT 3**: show the posts; send after approval with
   `mcp__discord-mcp__send_message`; read each channel back.
3. **Tell the people who asked for it** (Robert, standing order 2026-11-27, typed in a session, no message id: "Informeer de gebruikers of testers die ideeen, features of taken aangedragen hebben op het moment dat ze gepubliceerd worden als een beta"). The comms session (BlueFlame) owns this step. Map each TASK that shipped to its source: the task file's links, the Discord message, the GitHub issue or PR, `.claude/discord-people.local.md`. Send one short message per person per release, in the place where they asked (their Discord thread or channel, or the GitHub issue), in English, answer first, with the real `<@ID>` mention: what changed, what is and is not verified, and the release link. Only things that actually shipped in this release. Keep a ledger in `OTGW-field-data/_comms/contributor_notices_<tag>.md` (person, task, place, message id); no notice twice. The notes and the CHANGELOG record the source per TASK while the lines are written (Phase 2), so this mapping is cheap.
4. **Tell Sergeant D what changed in SAT** (Robert, DM 1575991503850053673, 2026-11-27 22:47: "Ook wil dat je voortaan sergeant vertelt wanneer je SAT aanpassing doorgevoerd hebt wat er aangepast is"). Owner: BlueFlame. One post per beta in `#dev-sat-mqtt` (with his real `<@ID>` mention, English, answer first, no build announcement) that lists: the numbers of HIS entries that are implemented in this beta; what the firmware does now, before and after, in plain words; what was tested and what was not (host tests, simulator bench, a real boiler or not); and the beta that carries it. Source: the Final Summaries of the tasks, the "SAT changes in this beta" block of the release notes, and the entries in `docs/sat/decisions`. Only things that shipped in this beta; a change that is not in the build is not announced. Record the message id in the tracking task.

### Phase 7: Back to dev (post-publication, mandatory)

Robert's rule (DM 2026-12-29 ~22:50 CET), verbatim: "Bij publicatie van een release moet je dus in de post-publicatie ook altijd de publicatie terug naar dev brengen, en dan gelijk semver toepassen. Dus altijd minimaal een patch level omhoog en beta nummering resetten." A release is NOT complete until dev is at `<next patch>-beta.1` with the release content merged back.

1. Bring the publication back to dev: cherry-pick (or merge) the release branch changes from `release/2.x` to dev - release docs (notes, CHANGELOG section, README) and the release code changes - with `git cherry-pick -x`; do not merge release/2.x blindly because it would comment out dev's prerelease.
2. IMMEDIATELY, before any next dev build or firmware commit, apply semver on dev: set the PATCH at least one level up (`<v>` released -> next patch, e.g. 2.0.1 -> 2.0.2) with `_VERSION_PRERELEASE beta.1` and run `python scripts/autoinc-semver.py --update-all` (all version banners), commit and push to dev. Dev is then `<next patch>-beta.1` and counts up `beta.1`, `beta.2`, ...; the next release repeats it (release 2.0.2 -> dev 2.0.3-beta.1). Ask Robert for the next version number when a minor/major bump is chosen instead of a patch.
3. On dev the CHANGELOG keeps an empty `[Unreleased]` above the `[<v>]` section. Then make the RTC records of this release the base of the check: `python scripts/check_rtc_layout.py --write <the ELF of this release>` and commit `scripts/rtc_layout_release.json` (TASK-3828).
4. Close the tracking task with evidence per AC (build lines, bench numbers, release URL, SHA match, post links). Remove `../wt-release-2x`.

## Post-publication corrections

Assets are immutable; the body is not. Fix the notes on release/2.x, commit, push,
`gh release edit v<v> --notes-file docs/releases/RELEASE_NOTES_<v>.md`, and
cherry-pick the fix to dev. A broken asset means a new patch release.

## Known traps

1. Immutable releases: no asset change after publish. Draft first.
2. A deleted release burns the tag name forever.
3. `--prerelease none` keeps the prerelease debug code on: comment the define out.
4. The bump hook rejects the production commit: bypass that one commit, say why.
5. Merging release/2.x into dev would comment out dev's prerelease: cherry-pick docs only.
6. The "Latest" flag follows the last publish, not the highest version: set it explicitly on every release, on both lines.

## Important rules

- Never touch `release/1.x` in this flow. Never force-push.
- Build, evaluator and bench gates are mandatory.
- A stable release is not done until the Pages stable manifest is live (steps 4b and 5b): the header chip showing the release is not enough, /update reads channels.json.
- A release is not complete until dev is at `<next patch>-beta.1` with the release content merged back (Phase 7, Robert DM 2026-12-29 ~22:50).
- Do not flash the PIC. Clear any test HTTP password before ending. Never print the webhook URL.
