---
name: release
description: Prepare and execute a full OTGW-firmware release following the documented release process
disable-model-invocation: true
---

# /release - OTGW-firmware Release Skill

Prepare and execute a complete release of the OTGW-firmware project.

## Usage

```
/release <version>
```

Example: `/release 1.3.2`

The version argument is the target release version (without `v` prefix). The previous version is auto-detected from the latest git tag.

## Writing style rules

- **Never use em dashes** in any output: not in release notes, GitHub release body, Discord messages, commit messages, README updates, or conversation text. Use colons, periods, commas, or parentheses instead.
- **All release notes and GitHub release messages MUST be in English** (international audience).
- **No emojis** in release notes unless the existing format uses them (README uses them in headings).

## Token-efficiency rules (apply throughout all phases)

- **R1 Discord limit**: Use `limit=50` per channel for contributor detection, not 100. Releases are monthly; 50 messages captures all unique contributors.
- **R2 Build output**: Pipe build through `tee .tmp/build_release.log | tail -5`. Only read the full log if exit code != 0. Never load verbose build output into context on success.
- **R3 Sequential docs**: Generate each document, write it to disk immediately, keep only the filename in context. At Checkpoint 1, present a compact summary (key changes + contributor highlights) and reference the filenames — do NOT paste full document contents into context.
- **R4 GitHub --jq**: Always filter `gh issue list` and `gh pr list` with `--jq '.[] | {login: .author.login, title: .title}'`. Only author and title are needed for contributor detection.
- **R5 ADR context**: Use `bin/adr-context` with the commit-message list to find relevant ADRs instead of manually reading ADR files.

## Process

Follow these phases in order. There are only **2 mandatory checkpoints** (marked with CHECKPOINT). All other phases proceed automatically unless something unexpected happens.

### Phase 0: Prepare — clean state & detect previous release

**The release source branch is `otgw-1.x.x`, never `dev`.** Since the branch-model
change of 2026-06-20, `dev` carries the 2.0.0 ESP32/SAT line. Merging it into
`main` would publish an ESP32 alpha as the stable release that ESP8266 users pull
through the flash scripts, and a published tag is immutable, so it can only be
rolled forward, never withdrawn. That mistake was caught once, unexecuted, with
1334 alpha commits queued behind it. If a phase below ever tells you to touch
`dev`, the skill is wrong and you stop.

The 1.x line lives in its own worktree. Run this skill FROM `wt-otgw-1.x.x`. Do
NOT `git checkout otgw-1.x.x` inside another tree: the branch is already checked
out in the worktree and the checkout fails.

1. **Worktree preflight (every time).** Relative paths resolve against the working
   directory, not the repo, so a tool call that lands in a sibling worktree
   silently builds and tags the wrong branch:
   ```bash
   cd "$(git rev-parse --show-toplevel)"   # worktree root
   git rev-parse --abbrev-ref HEAD          # MUST print otgw-1.x.x
   ```
   Anything else: stop.
2. **Commit and push any uncommitted changes**:
   - `git status` — if dirty: stage by explicit path, commit, push
   - `git pull --ff-only origin otgw-1.x.x` — incorporate remote changes
   - `git push origin otgw-1.x.x` — sync local and remote
   - Verify no *tracked* modification outside the release change remains. This
     worktree routinely carries untracked tool droppings (`graphify-out/`,
     `.external-reviews/`); leave those untracked and never `git add -A`.
3. **Detect the latest GitHub release**:
   ```bash
   gh release view --json tagName,name,publishedAt \
     --jq '{tag: .tagName, title: .name, date: .publishedAt}'
   ```
   Store tag name (e.g. `v1.3.2`) and published date.
4. **Verify the release tag exists locally**: `git fetch --tags && git log <prev-tag> --oneline -1`
5. **List code changes since that release** (compact, in context):
   ```bash
   git log <prev-tag>..HEAD --oneline -- src/ | grep -v "CI: update version.h"
   ```
   If no code changes: warn the user and ask whether to proceed. (Conditional stop.)

### Phase 1: ADR validation (R5)

Check whether architectural changes since the previous release require new or updated ADRs.

1. Take the commit messages from Phase 0 step 5.
2. Run `bin/adr-context` to identify relevant ADRs (uses commit messages as relevance signal):
   ```bash
   ADR_KIT=$(ls -d ~/.claude/plugins/cache/rvdbreemen-adr-kit/adr-kit/*/ | sort -V | tail -1)
   git log <prev-tag>..HEAD --format="%s" -- src/ | head -20 | \
     "$ADR_KIT/bin/adr-context" --format text --limit 5
   ```
   Read only the top-5 returned ADRs to check whether they cover the changes made.
3. For each significant change not covered by an existing ADR: ask the user if a new ADR is needed.
4. If new ADRs are needed, create them now on `otgw-1.x.x` before proceeding.

**Conditional stop:** Only pause if ADRs are actually needed. Otherwise proceed automatically.

### Phase 2: Stabilize the release branch

1. Commit all open/uncommitted changes on `otgw-1.x.x` and push to remote.
2. Run the build and filter output (R2). First check the machine-wide build lock
   (one build at a time, see Important rules). On Windows run the wrapper by its
   full path (`cmd //c "<worktree>\build.bat"`); a bare `build.bat` is not found:
   ```bash
   mkdir -p .tmp
   python build.py 2>&1 | tee .tmp/build_release.log | tail -10
   echo "Exit: $?"
   ```
   If exit code != 0: read `.tmp/build_release.log` for diagnosis, fix, retry.
   If exit code == 0: proceed — do NOT read the full log.
3. Commit ALL files the build rewrote, then push.
   `build.py` runs `autoinc-semver --update-all`, which rewrites `version.h`, `data/version.hash`, AND the `Version :` banner comments across ~24 source/data files. Stage the whole sweep (not just `version.h`) and confirm a clean tree:
   ```bash
   git add src/OTGW-firmware/
   git commit -m "chore(release): build version.h for v<version> release prep"
   git push origin otgw-1.x.x
   git status --short src/OTGW-firmware/   # MUST be empty
   ```

**No checkpoint.** Proceed automatically to Phase 3 on success.

### Phase 3: Confirm main is behind, not divergent

`main` is merged in Phase 5, after the release build. All this phase does is
prove that merge will be a clean fast-forward when it comes:

```bash
git fetch origin
git rev-list --left-right --count origin/main...origin/otgw-1.x.x
```

The left number is commits `main` has that the release branch does not. It MUST
be `0`: the release branch is expected to contain everything already released.

**Conditional stop:** a non-zero left count means `main` carries work that never
came back to the 1.x line. Stop and reconcile before releasing, because the
Phase 5 merge would otherwise be a real merge with conflicts on a branch users
download from.

**Why the de-beta and the build happen on `main`, not here.** `otgw-1.x.x` is
the ongoing 1.x development line, and a development line should never carry a
stable version stamp in its history: it would read `beta.8`, then `1.7.5`, then
`1.7.6-beta.1`. So Phase 5 moves this worktree to `main`, removes the prerelease
stamp there, builds there, and tags there. `main` is then briefly ahead of
`otgw-1.x.x` by the de-beta and build commits, and Phase 6 merges it back, which
is what makes this guard true again for the next release.

The build runs in this same worktree rather than a dedicated one because the
357 MB `arduino/` toolchain is gitignored and lives here; a separate worktree
for `main` would bootstrap it from scratch on every release.

### Phase 4: Gather changes, contributors & generate documentation (R1, R3, R4)

Gather information and generate documentation. Write each document to disk as soon as it is generated — do NOT accumulate all content in context simultaneously.

**Step 4a — Changes:**
1. Detect previous release tag: `git describe --tags --abbrev=0`
2. List commits: `git log <prev-tag>..HEAD --oneline` (exclude "CI: update version.h")
3. Categorize each commit as: new feature, bug fix, internal improvement, or breaking change.
4. Note any new/updated ADRs in `docs/adr/` since the previous release.

**Step 4b — Contributors (R1, R4):**

Source 1 — GitHub issues & PRs (compact, R4):
```bash
DATE="<previous-release-date>"
gh issue list --state closed --search "closed:>$DATE" --limit 50 \
  --json author,title --jq '.[] | "\(.author.login): \(.title)"'
gh pr list --state merged --search "merged:>$DATE" --limit 50 \
  --json author,title --jq '.[] | "\(.author.login): \(.title)"'
```

Source 2 — Discord `#beta-testing` (R1 — limit 50):
```
mcp__discord-mcp__fetch_channel_history(channel_id="914498730001072149", limit=50)
```
Filter to messages since the previous release date. Extract unique contributor usernames. Strip trailing 4-digit suffixes (e.g. `fuzzyduck3793` → `fuzzyduck`). Note what each person did.

Source 3 — Discord `#devs-esp-firmware` (R1 — limit 50):
```
mcp__discord-mcp__fetch_channel_history(channel_id="924989767966425158", limit=50)
```
Same filtering. Exclude maintainer (`number3nl`, user ID `384411356616720384`) and bots.

Deduplicate across all three sources. Identify the most active contributor for a shoutout.

**Step 4c — Generate documents sequentially (R3):**

Generate each document and write it to disk immediately after creation. Keep only the filename in context after writing.

1. Generate `RELEASE_NOTES_<version>.md` → write to repo root → note: "Written."
2. Generate `RELEASE_GITHUB_<version>.md` → write to repo root → note: "Written."
3. Update `docs/BREAKING_CHANGES.md` (prepend new section) → note: "Updated."
4. Update `README.md` (demote old "What's New", add new section) → note: "Updated."
5. **Close the `CHANGELOG.md` section.** Rename `## [Unreleased]` to
   `## [<version>] - YYYY-MM-DD` and open a fresh, empty `## [Unreleased]`
   above it → note: "Updated."

   Do not skip this and do not defer it to Phase 6. The whole beta cycle
   accumulates under `[Unreleased]`, and if it is still called that at the
   tagged commit, the released CHANGELOG has no section for the version it
   ships. Worse, `beta-prerelease.yml` sources its release body from
   `[Unreleased]`, so the *next* beta page advertises the entire previous
   release as new. v1.7.5 shipped this way and had to be repaired afterwards.

   Verify before moving on:
   ```bash
   grep -n "^## \[" CHANGELOG.md | head -3   # [Unreleased] then [<version>] - <date>
   ```

**CHECKPOINT 1: Present a compact summary to the user (R3):**
```
Changes: <N commits — key highlights in 3-5 bullets>
Contributors: <shoutout name> + <N others>
Documents written:
  - RELEASE_NOTES_<version>.md
  - RELEASE_GITHUB_<version>.md
  - docs/BREAKING_CHANGES.md (updated)
  - README.md (updated)
Ask: "Review the files above, then approve to proceed — or request changes."
```
Do NOT paste full document contents into context. The user reads the files directly.

### Phase 5: Release execution

Proceed directly after Phase 4 approval.

1. **Commit all outstanding changes on `otgw-1.x.x`** and push. This is the last
   step that happens on the development line: everything from here until Phase 6
   is done on `main`.
2. **Move this worktree to `main` and merge the release in.**
   ```bash
   git fetch origin
   git checkout main
   git pull --ff-only origin main
   git merge otgw-1.x.x          # fast-forward, see below
   ```
   Working directly on `main` in this worktree is deliberate and approved: the
   357 MB `arduino/` toolchain is gitignored and lives here, so a separate
   worktree for `main` would have to bootstrap it on every release.

   **The worktree is now off `otgw-1.x.x` until Phase 6 step 5 puts it back.**
   That is the one window where the Phase 0 preflight would fail, and that is
   the point: if a run aborts here, the next `/release` invocation stops on the
   branch assertion instead of quietly building the wrong thing. If you find
   this worktree on `main` outside a release, an earlier run died mid-flight;
   finish or unwind it before starting anything else.

   **Never `--no-ff`.** The merge must fast-forward. A merge commit would exist
   only on `main`, and while Phase 6 merges `main` back into `otgw-1.x.x`
   anyway, a fast-forward keeps the two branches genuinely identical instead of
   entangling them with cross-merges every release. If it refuses to
   fast-forward, `main` carries work that never came back to the 1.x line: stop
   and reconcile, do not force it.
3. **Remove the prerelease stamp**, on `main`: comment out `_VERSION_PRERELEASE`
   so the build produces a clean `v<version>`. This is why the de-beta happens
   here and not on `otgw-1.x.x`: a development line should never carry a stable
   version stamp in its history.
   Verify: `grep -n "PRERELEASE" src/OTGW-firmware/version.h`
4. **Run the release build (R2)**, still on `main`:
   ```bash
   python build.py 2>&1 | tee .tmp/build_release_final.log | tail -10
   echo "Exit: $?"
   ```
   Fix any issues. Read `.tmp/build_release_final.log` only on failure. Do not
   trust the exit code alone: confirm `build/*.ino.bin` and `build/*.littlefs.bin`
   carry a fresh mtime and that the log contains `Build completed successfully`.
5. **Commit the FULL release build output and push `main`.**
   _The clean-version build rewrites `version.h`, `data/version.hash`, AND the
   `Version :` banner comments across ~24 source/data files. Stage the entire
   sweep and confirm a clean tree BEFORE tagging, otherwise the published tag
   carries stale `-beta` banners in source comments:_
   ```bash
   git add src/OTGW-firmware/
   git commit -m "chore(release): v<version> production build (remove prerelease tag)"
   git push origin main
   git status --short   # MUST be clean before creating the release
   ```
   Push before creating the release. A tag targeting a commit the remote does
   not have yet resolves to nothing.
6. **Generate the release assets**. Releases are immutable: nothing can be attached after publishing, so all of it must be on the draft.
   ```bash
   python scripts/make_release_assets.py --version <version>
   ```
   Writes `SHA256SUMS`, `RELEASE_ASSETS.md` and the flash-bundle zip to `build/release-assets/`, and prints the 10-asset list.
7. **Create the draft release with every asset in one call**, targeting `main`:
   ```bash
   eval gh release create v<version> --target main \
     --title "v<version> - <Short Title>" \
     --notes-file RELEASE_GITHUB_<version>.md --draft \
     "$(python scripts/make_release_assets.py --version <version> --print-gh-args)"
   ```
   Derive the short title (3-6 words) from the release theme. Examples: `v1.3.2 - File Explorer Reliability Fix`.
8. **Verify the asset count. Mandatory gate, do not skip**:
   ```bash
   gh release view v<version> --json assets --jq '.assets|length'   # MUST print 10
   gh release view v<version> --json assets --jq '.assets[].name'
   ```
   A missing `SHA256SUMS` breaks `flash_otgw.sh` / `flash_otgw.bat` auto-download with `EXIT_SHA_MISMATCH`. Fix the draft now; after publishing it is unfixable.
9. **Publish**: first read which release is "Latest": `gh api repos/rvdbreemen/OTGW-firmware/releases/latest --jq .tag_name`. If that is a `v1.*` tag: `gh release edit v<version> --draft=false --latest`. If it is a `v2.*` tag: `gh release edit v<version> --draft=false --latest=false`.
10. **Verify the live download path**: `curl -sSI https://github.com/rvdbreemen/OTGW-firmware/releases/download/v<version>/SHA256SUMS | head -1` must not be a 404. The flash tools take the newest stable `v1.x.y` release and download from this address; they do not use `releases/latest` (TASK-3117).

### Phase 6: Post-release, Discord announcement & reopen the next beta cycle

1. Verify release artifacts are attached to the GitHub release.
2. Remind user to flash a device and check `GET /api/v2/device/info`.
3. **Prepare Discord announcements**:
   - Dutch in `#nederlandse-ondersteuning` (channel ID: `815561033036333076`)
   - English in `#english-support` (channel ID: `931267109726593116`)
   - Both messages include: version, summary, contributor shoutout, download link

**CHECKPOINT 2: Show both Discord messages to the user before sending.**

4. **Send Discord messages** after approval.
5. **Return this worktree to `otgw-1.x.x` and merge `main` back.** This is the
   step that puts the released version onto the development line and restores
   the Phase 3 invariant for the next release. It is also what returns the
   worktree to the branch the Phase 0 preflight expects.
   ```bash
   git checkout otgw-1.x.x
   git pull --ff-only origin otgw-1.x.x
   git merge main                # brings the de-beta + release build commits over
   git push origin otgw-1.x.x
   git rev-list --left-right --count origin/main...origin/otgw-1.x.x   # MUST be 0<TAB>0
   ```
   Do not skip this. Leaving it undone means the worktree stays parked on `main`,
   the next `/release` stops on the preflight, and the next beta cycle would be
   opened on the wrong branch.
6. **Reopen the next beta cycle on `otgw-1.x.x`.** Order matters:
   `bin/bump-prerelease.sh` parses an existing prerelease tag and cannot reopen
   one from a clean stable build, so step 5 must be finished first.

   **Ask which part to bump. Do not assume.** Release history carries both
   shapes: 1.7.0, 1.7.1, 1.7.2 and 1.7.4 are patch steps inside one minor line,
   while 1.6.1 to 1.7.0 is a minor step. Patch is the common case, minor opens a
   new feature line. This is a one-word decision that shows up in every beta tag
   of the coming cycle, so put it to the maintainer.

   Then, on `otgw-1.x.x`:
   - Edit `version.h`: bump the agreed part, and uncomment `_VERSION_PRERELEASE`
     so the line reads `beta.1` again
   - Run `scripts/autoinc-semver.py` to refresh the derived `_SEMVER_*` strings
     and the banners
   - Verify: `grep -n "PRERELEASE\|_SEMVER_FULL" src/OTGW-firmware/version.h`
   - Stage the whole sweep by explicit path, commit
     `feat: bump version to v<next>-beta.1 for development`, push `otgw-1.x.x`
   - `git status --short src/OTGW-firmware/` MUST be empty afterwards

**`dev` is not touched by any step of this skill.** It carries the 2.0.0
ESP32/SAT line and has its own release path.

## Phase 7: Post-publication corrections

When release notes need updating after publish, do all three in the same round:

1. Edit files in the repo (`RELEASE_NOTES_<version>.md`, `README.md`, `RELEASE_GITHUB_<version>.md`) on `otgw-1.x.x`.
2. Commit and push to `otgw-1.x.x`.
3. Update the live GitHub release body: `gh release edit v<version> --notes-file RELEASE_GITHUB_<version>.md`
4. Carry the same edit onto `main`, since `main` is what the published tag points
   at and what a reader lands on from the release page:
   ```bash
   git checkout main && git pull --ff-only origin main
   git merge otgw-1.x.x          # fast-forward
   git push origin main
   git checkout otgw-1.x.x       # ALWAYS return; the Phase 0 preflight expects it
   ```
   These are documentation-only edits, so they carry no version stamp and can
   safely originate on `otgw-1.x.x`, unlike the de-beta and build commits.

Skipping step 3 leaves the repo and GitHub release page out of sync. Skipping step 4 leaves `main` describing an older release than the one that is published. Forgetting the final `git checkout otgw-1.x.x` parks this worktree on `main`, which the next `/release` will refuse on the preflight.

## Important rules

- **Never use em dashes** in any generated text
- **Always push to remote after every commit**
- **Stage the WHOLE build sweep, not just `version.h`**: every `python build.py` runs `autoinc-semver --update-all`, which rewrites `version.h`, `data/version.hash`, and the `Version :` banner comments across ~24 source/data files. After any build-output commit (Phase 2, Phase 5, Phase 6 bump) run `git status --short` and confirm a clean tree before proceeding. Leftover banner changes committed late, or on `main` before tagging, mean the published tag carries stale `-beta` source comments (the binary version stays correct via `version.h`).
- **Verify every commit landed before you push or tag.** The 1.x `commit-msg` hook refuses a message that names a `TASK-NNN` whose file is not tracked in THIS tree (a dev-backlog task id, for example), and a refused commit leaves the change staged while `HEAD` stays where it was. Check `git log -1 --format=%s` shows YOUR subject and `git status --short` shows nothing staged. Reference another tree's task as plain text ("dev task 1596"), never as `TASK-1596`. On 2026-11-03 a refused commit went unnoticed and `v1.7.9-beta.1` was tagged and published (immutable) from a commit without the change; it had to roll forward to beta.2.
- **No backlog CLI edits while release changes are staged.** The 1.x backlog has `auto_commit: true`: every `backlog task create/edit` commits the whole index, so it swallows staged release work into an "Update task" commit. Do task edits before staging or after the release commit.
- **One build at a time on the machine.** The 1.x `build.py` takes no machine-wide lock, but the dev line does (`%LOCALAPPDATA%/OTGW-build/build.lock`). Before each build, check that lock: if its PID is alive, wait; tell the 2.0.0 lead session when your build starts and ends.
- **`--latest` only while 1.x is the newest stable.** Once a 2.x stable release is GitHub "Latest", publish 1.x releases with `--latest=false`, or 2.x loses its "Latest" mark and flash tools from before TASK-3117 change line. The flash tools find the newest 1.x release by its tag: publish a 1.x release only as `v1.<minor>.<patch>`, because a tag with a suffix such as `-fix` is skipped.
- **Run git mutations SERIALLY, never in parallel tool calls**: `git checkout`, `git stash`, `git merge`, and `git commit` issued concurrently race on the index and working tree and produce corrupt or misleading state. Chain them with `&&` in one command or run them one at a time. Only read-only `git` queries may overlap.
- **Always create releases as draft first**: attach every asset, verify the count is 10, then publish
- **Releases are immutable, and this has two hard consequences**:
  1. **Nothing can be attached after publishing.** Not even additions: the API rejects every upload with `Cannot upload asset X to an immutable release`. This is why no workflow can attach release assets on `release: published`, and why `release-assets.yml` was deleted (TASK-1074). Everything goes on the draft.
  2. **A published tag name is permanently reserved.** Deleting the release does NOT free it; recreating a release on that tag fails with `HTTP 422: tag_name was used by an immutable release`, and deleting the git tag does not help either.
- **Never delete a published release intending to republish it.** There is no way back. If a published release is wrong, roll the version forward and ship the next patch number. This is exactly how v1.7.3 was burned and had to ship as v1.7.4.
- **No CI workflows for releases**: builds done locally via `python build.py`
- **Only 2 mandatory checkpoints**: Phase 4 (content review) and Phase 6 (Discord messages)
- **Conditional stops only**: merge conflicts, missing ADRs, build failures, zero code changes
- **Never force-push**
- **Read `docs/process/RELEASE_PROCESS.md`** at the start of every release
- **All release notes and GitHub release messages MUST be in English**
- **No emojis** in release notes unless the existing format uses them
- **GitHub release body is decoupled from the repo file**: after any edit to `RELEASE_GITHUB_<version>.md`, run `gh release edit v<version> --notes-file RELEASE_GITHUB_<version>.md` and merge `otgw-1.x.x` into `main` again
- **Both merges must fast-forward. Never `--no-ff`.** `otgw-1.x.x` into `main` in Phase 5, and `main` back into `otgw-1.x.x` in Phase 6, are both fast-forwards by construction. A merge commit would leave the two branches permanently entangled with a cross-merge per release instead of genuinely identical.
- **This worktree leaves `otgw-1.x.x` during Phase 5 and MUST be returned in Phase 6 step 5.** That window is deliberate: the de-beta stamp and the release build belong on `main`, not in the history of a development line. If a run aborts inside it, the worktree stays on `main` and the Phase 0 preflight of the next invocation stops on the branch assertion. That is the safety net, not a bug.
- **Release from `otgw-1.x.x`, then bring `main` forward.** `main` is the record of what is currently released, not the source of a release. It is never merged into the release branch, and `dev` (the 2.0.0 ESP32 line) is never merged into `main` by this skill.
