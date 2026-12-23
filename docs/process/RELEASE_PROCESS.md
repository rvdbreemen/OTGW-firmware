# Release Process

This document describes the complete end-to-end release process for OTGW-firmware, from stabilizing the dev branch through GitHub release publication.

---

## Phase 0: Prepare — clean state & detect previous release

Start every release by ensuring a clean working state and detecting the baseline.

1. **Ensure you are on `dev`**: `git checkout dev`
2. **Commit and push any uncommitted changes**:
   - `git status` — if there are modified or untracked files, stage, commit, and push them.
   - `git pull` — incorporate any remote changes.
   - `git push origin dev` — ensure local and remote are in sync.
   - Verify: `git status` must show `nothing to commit, working tree clean`.
3. **Detect the latest GitHub release** (this is the authoritative previous release, not a local git tag):
   ```bash
   gh release view --json tagName,name,publishedAt --jq '{tag: .tagName, title: .name, date: .publishedAt}'
   ```
   Store the tag name (e.g., `v1.3.2`) and published date for use in later phases.
4. **Verify the release tag exists locally**: `git fetch --tags && git log <prev-tag> --oneline -1`
5. **List code changes since that release**: `git log <prev-tag>..HEAD --oneline -- src/ | grep -v "CI: update version.h"`
   - If there are no code changes, warn the user and ask whether to proceed.

---

## Phase 1: ADR validation

Check whether any architectural changes since the previous release require new or updated ADRs.

1. Review the code commits from Phase 0 step 5.
2. For each significant change — does it affect: architecture, NFRs (security/performance/availability), API contracts, new/replaced dependencies, or build/CI tooling?
3. Check `docs/adr/` for existing ADRs that may need their Related section updated.
4. If new ADRs are needed, create them now on `dev` before proceeding.

See `CLAUDE.md` for ADR creation criteria and format.

---

## Phase 2: Stabilize dev branch

Before starting the release, ensure `dev` is in a releasable state.

1. Commit all open/uncommitted changes on `dev` and push to remote.
2. Run `python build.py` to verify the build succeeds.
3. Commit version.h changes from build.py and push to remote.
4. If the build fails, fix the issue, commit, push, and retry. Repeat until green.

---

## Phase 3: Merge dev to main

1. `git checkout main && git pull origin main`
2. `git merge dev` — resolve conflicts if any (prefer dev for version.h).
3. Commit merge and push to remote.

---

## Phase 4: Gather changes & contributors

On `main`, gather all information for the release notes.

```bash
# List all commits since last release tag (ignore CI auto-commits)
git log $(git describe --tags --abbrev=0)..HEAD --oneline | grep -v "CI: update version.h"
```

Categorize each commit as: new feature, bug fix, internal improvement, or breaking change. Check the `docs/adr/` directory for any new or updated ADRs that should be mentioned.

Gather contributors from GitHub (closed issues, merged PRs) and Discord (`#beta-testing`, `#devs-esp-firmware`). See the `/release` skill for automated contributor gathering instructions.

---

## Phase 5: Documentation artifacts

Create or update the following files on `main`.

### 1. Full release notes — `RELEASE_NOTES_<version>.md`

Create in the repository root. The current release notes file always lives at the root; previous release notes are archived in `docs/releases/` (see Phase 7 step 9). Structure:

```
# OTGW-firmware v<version> Release Notes
**Release date:** YYYY-MM-DD
**Branch:** main (from dev)
**Compare:** [v<prev>...v<version>](https://github.com/rvdbreemen/OTGW-firmware/compare/v<prev>...v<version>)

## Overview (1-2 sentences)
## Bug fixes (bulleted, specific)
## New features (if any)
## Internal improvements (if any)
## Breaking changes (explicit — or "No breaking changes vs v<prev>")
## Upgrade notes
```

Categorize changes into:
- **New Features**: functionality added to firmware, Web UI, MQTT, REST API, or hardware
- **Bug Fixes**: issues resolved, with root cause when non-obvious
- **Internal Improvements**: refactors, memory optimizations, code quality
- **Breaking Changes**: MQTT topic renames, API removals, settings format changes. Always declare explicitly even if there are none.

### 2. GitHub release message — `RELEASE_GITHUB_<version>.md`

Create in the repository root. This is the concise version pasted into the GitHub Release UI. Previous versions are archived in `docs/releases/` alongside the full release notes (see Phase 7 step 9).

- One-line summary at the top
- Links to full release notes, README, and API docs
- Bulleted sections: Bug fixes, Improvements, Upgrade notes
- Keep it punchy — avoid deep technical refactors unless they affect stability
- End with a **Thank You** section and Discord link (see below)

#### Community acknowledgments (Thank You section)

Every GitHub release message **must** include a Thank You section that credits community members who contributed to the release. This includes:

- **Issue reporters**: users who filed bug reports or feature requests on GitHub
- **Testers**: users who tested beta builds and provided feedback or logs
- **Discord contributors**: community members who helped diagnose issues, shared logs, or provided insights on Discord
- **Code contributors**: anyone who submitted PRs (auto-credited by GitHub, but mention explicitly too)

To gather contributors:

```bash
# GitHub issue/PR authors since last release
gh issue list --state closed --search "closed:>YYYY-MM-DD" --json author --jq '.[].author.login' | sort -u
gh pr list --state merged --search "merged:>YYYY-MM-DD" --json author --jq '.[].author.login' | sort -u
```

For Discord contributors, automatically read the `#beta-testing` channel (ID: `914498730001072149`) and optionally `#devs-esp-firmware` (ID: `924989767966425158`) on the OTGW-firmware Discord server (guild ID: `812969634638725140`). Filter messages since the previous release date and extract contributors who reported bugs, shared logs, tested builds, or provided diagnostic insights.

**Discord username formatting:** Strip trailing 4-digit numeric suffixes from usernames (e.g., `fuzzyduck3793` → `fuzzyduck`, `simontemplar6623` → `simontemplar`). Keep the original if stripping makes the name ambiguous.

Format:

```markdown
## Thank you

Special shoutout to **@most-active-contributor** for <specific contribution that made the biggest impact this release>!

Thanks to everyone who contributed to this release through bug reports, testing, and feedback:
- **@github-user** — reported the CS override issue with detailed logs
- **username** (Discord) — tested beta builds and confirmed the fix
- **username** (Discord) — provided diagnostic insights that helped identify the root cause

Community members on [Discord](https://discord.gg/zjW3ju7vGQ) who helped diagnose and verify.

Join us on [Discord](https://discord.gg/zjW3ju7vGQ) for support and discussion.
```

**Shoutout rule:** Every release highlights the single most impactful community contributor with a special shoutout at the top of the Thank You section. This can be the person who found the most critical bug, did the most testing, or provided the key insight that led to a fix.

**Discord name formatting:** Strip trailing 4-digit suffixes (e.g., `crashevans` not `crashevans9876`, `fuzzyduck` not `fuzzyduck3793`). Use the cleaned name with "(Discord)" suffix to distinguish from GitHub usernames.

When no specific individuals can be identified, still include a general thank you to the community and Discord.

### 3. Breaking changes log — `docs/BREAKING_CHANGES.md`

Prepend a new section at the **top** of the existing log:

```markdown
## <version>

There are **no breaking changes** in `<version>`. <one-line description of release type>.

---
```

If there ARE breaking changes, list them with migration instructions. This file is the chronological record for users who skip multiple versions.

### 4. CHANGELOG.md update

Update `CHANGELOG.md` at the repository root to land the release entry. The file follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) and the project follows [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

Conventions:

- Move all bullets from the `## [Unreleased]` section into a new `## [<version>] - YYYY-MM-DD` section directly beneath it.
- Categorise bullets per Keep a Changelog sections: **Added**, **Changed**, **Deprecated**, **Removed**, **Fixed**, **Security**. Omit empty sections entirely.
- Each bullet is a single short line stating the user-visible effect. Do not duplicate the long-form release notes here; the changelog is a terse cross-version index, the release notes file is the detailed story.
- Skip purely internal refactors that have no measurable user impact.
- A fresh empty `## [Unreleased]` is re-added at the top in **Phase 9** when `dev` is bumped to the next development version. Do not add it now on `main`; that is a `dev`-only step.

### 5. README.md

Update the top of the file:

1. **Update** the "Current version" line to show the new version and link to the new `RELEASE_NOTES_<version>.md` in the root.
2. **Verify** the "Previous releases" link points to `docs/releases/`.
3. **Update** the version history table in the collapsible section at the bottom if needed (add a new row or update the current minor series row with a link to the new release notes).
4. Verify all version references are correct (no `-beta`, no stale version numbers).
5. **Remove** the development-branch disclaimer block from `README.md`. The disclaimer (`> ⚠️ **Don't Panic, but: this is the development branch.**` and the two paragraphs that follow it) lives on `dev` only and must NOT be present on `main`. It is re-added on `dev` in **Phase 9** after the version bump. See the [Branch disclaimer contract](#branch-disclaimer-contract) section below for the exact block to remove and re-add.

### 6. ADR updates (if applicable)

Check if any changes warrant a new ADR or update to an existing one:
- New architectural patterns → new ADR
- Changes that affect documented decisions → update Related section of existing ADR
- Review `docs/adr/README.md` for the ADR creation criteria

---

## Phase 6: Pre-release checklist

Run through every item below before creating the GitHub release.

### Version strings

- [ ] `src/OTGW-firmware/version.h` — `_VERSION_PRERELEASE` is **commented out** (no `-beta`, `-rc`)
- [ ] `_SEMVER_FULL`, `_SEMVER_NOBUILD`, `_VERSION` contain no pre-release suffix
- [ ] File header comments show the correct version (`python build.py` runs `autoinc-semver.py` to propagate)

> **Check:** `grep -r "beta\|rc\|-dev" src/OTGW-firmware/ --include="*.h" --include="*.ino"`

### Documentation completeness

- [ ] `RELEASE_NOTES_<version>.md` exists **in root**, is final, contains no "beta" / "rc" / "this branch" language
- [ ] `RELEASE_GITHUB_<version>.md` exists **in root** and is ready to paste
- [ ] Previous release notes have been moved to `docs/releases/` (only the current version remains in root)
- [ ] `docs/BREAKING_CHANGES.md` has a section for this version
- [ ] `README.md` "Current version" line is updated with the new version and links to the root release notes
- [ ] `README.md` version history table includes the new version with correct link
- [ ] `README.md` does NOT contain the dev-branch disclaimer block (the `Don't Panic, but: this is the development branch.` callout). On `main` this block must be absent; it is re-added on `dev` in Phase 9.
- [ ] `CHANGELOG.md` has a `## [<version>] - YYYY-MM-DD` entry directly below `## [Unreleased]` containing all user-visible changes since the previous release.
- [ ] `CHANGELOG.md` `## [Unreleased]` section is empty on `main` (a fresh empty section is re-added on `dev` in Phase 9).

> **Check:** `grep -rn "beta\|Development Release\|new in this branch" README.md RELEASE_NOTES_*.md docs/releases/`
> **Check:** `grep -n "Don't Panic" README.md` should return no matches on `main`.
> **Check:** `head -25 CHANGELOG.md` should show `## [Unreleased]` with no bullets, then the new `## [<version>]` entry.

### No debug / placeholder artifacts

- [ ] No `TODO`, `FIXME`, `HACK`, `WIP`, or `remove before release` markers in firmware source
- [ ] No test/debug defaults in `src/OTGW-firmware/data/settings.ini`
- [ ] Default settings are safe for end users (e.g. `MQTTenable: false`, no hardcoded test broker)

> **Check:** `grep -rn "TODO\|FIXME\|HACK\|WIP" src/OTGW-firmware/ --include="*.ino" --include="*.h" --include="*.cpp"`

### Code quality

- [ ] `python evaluate.py` passes without errors
- [ ] `python build.py` builds cleanly (firmware + filesystem)

### Git state

- [ ] Working tree is clean (`git status`)
- [ ] Branch is `main`, up to date with remote
- [ ] No `-beta` or `-rc` tag exists for this version

---

## Phase 7: Release execution

Once the checklist is complete:

1. **Commit all outstanding changes on `main`** and push to remote.

2. **Archive previous release notes**: Move the previous version's release files from root to `docs/releases/`:

   ```bash
   git mv RELEASE_NOTES_<prev>.md docs/releases/
   git mv RELEASE_GITHUB_<prev>.md docs/releases/
   ```

   Update links in `README.md` version history table to point to `docs/releases/` for the archived files. Commit with message: `docs: archive v<prev> release notes to docs/releases/`.

3. **Remove pre-release from `version.h`** — Comment out `_VERSION_PRERELEASE` (or remove the `beta`/`rc` suffix) so the firmware version string is a clean `v<version>` without any pre-release tag. Verify: `grep -n "PRERELEASE" src/OTGW-firmware/version.h`

4. **Run `python build.py`** — This runs `autoinc-semver.py` internally (increments build number, updates version strings across all files) and builds firmware + filesystem. Verify the build succeeds.

5. **Commit the release build** on `main` and push to remote.

6. **Generate the release assets.** This repository publishes **immutable** releases, so every asset has to exist before the release is published (see "Immutable releases" below). Do not rely on any workflow to add them afterwards; none can.

   ```bash
   python scripts/make_release_assets.py --version <version>
   ```

   This writes `SHA256SUMS`, `RELEASE_ASSETS.md` and `OTGW-firmware-<version>-flash-bundle.zip` into `build/release-assets/`, and prints the complete 10-asset list. It refuses to run if the binaries for `<version>` are missing or ambiguous in `build/`.

7. **Create the draft GitHub release with every asset attached (creates the tag):**

   Derive a short title (3-6 words) that summarizes the release theme. Format: `v<version> - <Short Title>`.

   Examples: `v1.3.2 - File Explorer Reliability Fix`, `v1.4.0 - REST API v3 & Prometheus`, `v1.7.4 - Home Assistant Restart Recovery`.

   ```bash
   ASSETS="$(python scripts/make_release_assets.py --version <version> --print-gh-args)"
   eval gh release create v<version> --target main \
     --title "v<version> - <Short Title>" \
     --notes-file RELEASE_GITHUB_<version>.md \
     --draft $ASSETS
   ```

   This creates the `v<version>` tag on the latest `main` commit and a draft release carrying all ten assets. The release is not yet visible to the public.

8. **Verify all ten assets are attached. This gate is mandatory:**

   ```bash
   gh release view v<version> --json assets --jq '.assets|length'    # MUST print 10
   gh release view v<version> --json assets --jq '.assets[].name'
   ```

   Expected: both binaries, `flash_otgw.sh`, `flash_otgw.bat`, `SHA256SUMS`, `RELEASE_ASSETS.md`, `capture-mqtt-debug.bat`, `capture-otgw.sh`, `capture-usb-serial.bat`, and the flash-bundle zip.

   A missing `SHA256SUMS` is not cosmetic: `flash_otgw.sh` and `flash_otgw.bat` verify their auto-download against it and exit with `EXIT_SHA_MISMATCH` when it is absent, which breaks the documented flashing path. Fix the draft now, because after publishing it cannot be fixed at all.

9. **Publish the release (only after the asset count is confirmed):**

   ```bash
   gh release edit v<version> --draft=false --latest
   ```

   Use `--latest=false` instead when a 2.x stable release is "Latest" on GitHub.

   This makes the release public and, with `--latest`, marks it as the latest release. The release is now immutable and permanent.

10. **Verify the published download path end to end:**

    ```bash
    curl -sSL -o /tmp/SHA256SUMS https://github.com/rvdbreemen/OTGW-firmware/releases/download/v<version>/SHA256SUMS
    cat /tmp/SHA256SUMS
    ```

    The flash tools take the newest stable `v1.x.y` release and use this exact URL. If it 404s, the release is broken for every user of `flash_otgw.sh` / `flash_otgw.bat` and cannot be repaired: cut the next patch version.

---

## Immutable releases: two rules that cannot be worked around

This repository has immutable releases enabled. Two consequences govern the whole release flow, both learned the hard way during the v1.7.3 attempt on 2026-08-10.

**1. After publishing, no asset can ever be added.** Not "deleting is blocked but adding is fine" — every upload fails with `Cannot upload asset <name> to an immutable release`. Any workflow triggered on `release: published` is therefore structurally too late. The old `release-assets.yml` worked this way and failed on every stable release from v1.5.0 to v1.7.3, which is why those releases shipped without `SHA256SUMS` and the flash bundle. It was deleted in TASK-1074. Attach everything to the draft.

**2. Publishing permanently reserves the tag name, and deleting the release does not free it.** Recreating a release on the same tag fails with `HTTP 422: tag_name was used by an immutable release`. Deleting the git tag does not help; the reservation is on the name. There is no recovery path.

The practical rule follows directly: **never delete a published release intending to redo it.** If a published release is wrong, roll the version forward and ship the next patch number. v1.7.3 was burned exactly this way and shipped as v1.7.4, leaving a dangling `v1.7.3` tag with no release behind it.

---

## Phase 8: Post-release verification & Discord announcement

- [ ] Verify artifacts are attached to the GitHub release
- [ ] Flash a device and verify `fwversion` in `GET /api/v2/device/info` shows correct version (no `-beta`)
- [ ] Announce on Discord (automated via OTGW bot, see below)

### Discord release announcements

Post release announcements in both community channels via the OTGW bot (`mcp__discord__discord_send`).

**Dutch — `#nederlandse-ondersteuning`** (channel ID: `815561033036333076`):

```text
**OTGW-firmware v<version> is beschikbaar!**

<korte samenvatting in het Nederlands>

Special shoutout naar **<contributor>** voor <bijdrage>!

Download: https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v<tag>
```

**English — `#english-support`** (channel ID: `931267109726593116`):

```text
**OTGW-firmware v<version> is now available!**

<short summary in English>

Special shoutout to **<contributor>** for <contribution>!

Download: https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v<tag>
```

Both messages must include the contributor shoutout from the Thank You section and a direct link to the GitHub release.

**CHECKPOINT: Show both Discord messages to the user for approval before sending.**

## Phase 9: Sync dev branch with main

After every release, `dev` must be updated so it descends from the release commit on `main`. This ensures future development builds on the released code, and it is the moment to restore the `dev`-only conventions that were stripped for the release.

```bash
# 1. Switch to dev
git checkout dev

# 2. Merge main into dev (brings in the release commit, CI version bump, and tag)
git merge main

# 3. Bump version.h to next development version
#    - Increment patch (e.g., 1.3.1 → 1.3.2) or minor (e.g., 1.3.1 → 1.4.0) as appropriate
#    - Uncomment _VERSION_PRERELEASE and set to "beta"
#    Edit src/OTGW-firmware/version.h:
#      _VERSION_PATCH  → next number
#      _VERSION_PRERELEASE beta  → uncommented

# 4. Re-add the dev-branch disclaimer to README.md
#    The merge from main brought in main's no-disclaimer state. Restore the
#    disclaimer block immediately after the project intro paragraph and before
#    the "What's coming in v<next>-beta" section header.
#    Update both version references inside the disclaimer:
#      - "currently `<dev-version>-beta`"  → use the new dev version
#      - "currently `v<latest-stable>`"    → still the just-released stable
#    See the "Branch disclaimer contract" section below for the exact block.

# 5. Add a fresh empty ## [Unreleased] section to the top of CHANGELOG.md
#    Phase 5 created the ## [<just-released>] entry on main. On dev we add a
#    new "## [Unreleased]" header above it so future commits have a place to
#    log changes. The body should read:
#      "_No unreleased changes yet. New work on `dev` lands here._"

# 6. Commit and push
git add src/OTGW-firmware/version.h README.md CHANGELOG.md
git commit -m "feat: Bump version to v<next>-beta for development"
git push origin dev
```

After this, `dev` is ahead of `main` by exactly one commit (the version bump and dev-only restoration). All new feature branches should be created from `dev`.

### Branch disclaimer contract

The README on `dev` carries a development-branch disclaimer; the README on `main` never does. This is enforced by the steps in Phase 5 (remove on main) and Phase 9 (re-add on dev). The contract is mechanical so it does not drift.

**Exact disclaimer block** (paste between the intro paragraph and the `## What's coming in v<version>-beta` header on `dev`, and update the two version references each release cycle):

```markdown
> ⚠️ **Don't Panic, but: this is the development branch.**
>
> The README on `dev` describes work in progress (currently `<dev-version>-beta`). Things may break. Things may compile-and-not-work. Things may work fine and then forget about it on a Tuesday. By using anything from this branch you accept the risk: lost settings, watchdog resets, partial filesystems, the works. Please use this branch only on a non-production device. Please do not flash it onto the gateway that runs your actual heating.
>
> For production gateways, install the latest stable release (currently `v<latest-stable>`) from the [GitHub releases page](https://github.com/rvdbreemen/OTGW-firmware/releases/latest). The `main` branch never carries this disclaimer; if you see this block, you are reading the `dev` branch's README.
```

**Why the contract exists:**

- Users who land on the `main` branch's README via GitHub's default branch view should see a clean project description without development warnings.
- Users who land on `dev` (or pull `dev` deliberately) should see immediately that the README they are reading is provisional.
- The two version references inside the disclaimer (`<dev-version>-beta` and `v<latest-stable>`) keep the message factually current. If they drift, the disclaimer becomes unreliable and someone will eventually flash a beta from `dev` thinking it is stable.

**Hotfix exception:** if a hotfix is committed directly to `main` (post-release bug fix), the next merge of `main` into `dev` will again strip dev's disclaimer. Restore it as part of the same hotfix-sync commit on `dev`.

---

## Prerelease variant (beta releases on dev)

Prereleases ship a beta build to the GitHub releases page so users can test an upcoming line without the firmware appearing as "Latest". The flow is intentionally lightweight: no merge to main, no `_VERSION_PRERELEASE` removal, no dev disclaimer removal, no version bump in Phase 9 style.

### When to use

- Soaking a `-beta` line with field testers before promoting to stable.
- Publishing a downloadable build artefact that goes with already-published beta release notes (e.g. CHANGELOG `[<version>-beta]` entry exists, just needs a tagged GitHub release).
- Anything where you want a `-beta` tag and signed artefacts on GitHub but NOT the "Latest" badge.

### Differences vs the stable Phase 0..9 flow

- **No merge to main**: the prerelease is tagged on `dev` directly via `gh release create --target dev`.
- **`_VERSION_PRERELEASE` stays uncommented**: the firmware version string keeps `-beta`.
- **README dev disclaimer stays**: development is ongoing; the disclaimer is still accurate.
- **CHANGELOG `[Unreleased]` is not renamed**: a `[<version>-beta]` entry was created in advance (or already exists). No migration step.
- **GitHub release flags**: `--prerelease` sets the orange "Pre-release" badge. **Omit `--latest`** so the GitHub releases page still surfaces the most recent stable as Latest.

### Phase P0: Prepare on dev

- `git checkout dev`
- `git status`: working tree clean, branch in sync with origin
- If `version.h` or `data/version.hash` were modified by an earlier ad-hoc build, stage and commit them with `chore(build): bump build to <version>-beta+<sha>` before proceeding

### Phase P1: Build and verify

- `python build.py` produces firmware and filesystem images
- Confirm the version string still contains the `-beta` suffix: `grep "_VERSION " src/OTGW-firmware/version.h`
- Artefacts are named `OTGW-firmware-<version>-beta+<sha>.ino.bin` and `OTGW-firmware.<version>-beta+<sha>.littlefs.bin`

### Phase P2: Verify documentation is current

These must already exist on `dev` before creating the release, because the GitHub release body is captured at `gh release create` time:

- `RELEASE_NOTES_<version>-beta.md` at the repo root
- `RELEASE_GITHUB_<version>-beta.md` at the repo root
- `CHANGELOG.md` has a `## [<version>-beta] - YYYY-MM-DD` entry
- `README.md` describes the upcoming line and links to the release notes

If any are missing or outdated, fix them on `dev` and push BEFORE Phase P3.

### Phase P3: Create the draft prerelease

Derive a short title (3 to 6 words) for the release.

```bash
gh release create v<version>-beta \
  --target dev \
  --prerelease \
  --title "v<version>-beta - <Short Title>" \
  --notes-file RELEASE_GITHUB_<version>-beta.md \
  --draft
```

`--draft` is identical to the stable flow: artefacts are uploaded to a draft first, then the draft is published once verified.

### Phase P4: Upload artefacts

Normally `beta-prerelease.yml` does this for you. When running the manual flow, generate the same asset set the workflow would, so the beta is not published missing its checksums:

```bash
python scripts/make_release_assets.py --version <version>-beta
eval gh release upload v<version>-beta --clobber \
  "$(python scripts/make_release_assets.py --version <version>-beta --print-gh-args)"
gh release view v<version>-beta --json assets --jq '.assets|length'   # expect 9
gh release view v<version>-beta --json assets --jq '.assets[].name'
```

Confirm both `.ino.bin` and `.littlefs.bin` are listed, along with `SHA256SUMS` and the flash bundle. Uploading to a **draft** is allowed; the immutability lock only applies once published.

### Phase P5: Publish the prerelease

```bash
gh release edit v<version>-beta --draft=false
```

There is no `--latest` flag. The most recent stable release keeps the "Latest" badge; the prerelease appears in the releases list with an orange "Pre-release" tag.

### Phase P6: Post-publication

- Verify on github.com that the release shows as "Pre-release" (not "Latest")
- Discord announcement is **optional** for prereleases. If you do announce, frame it as a tester invitation, not a production-ready release. The Phase 6 mandatory Discord checkpoint of the stable flow does not apply by default.
- **No `dev` version bump.** `dev` continues with `<version>-beta` accumulating commits for the eventual stable cut.

### Promotion to stable

When the soak completes and the line is ready to ship stable, run the standard Phase 0..9 flow with the stable version (e.g. `/release 1.5.0`). The stable release will:

- Drop `-beta` from `_VERSION_PRERELEASE`
- Remove the dev disclaimer for the merge to main (per Phase 5.5 and the Branch disclaimer contract above)
- Migrate any post-beta fixes from CHANGELOG `[Unreleased]` into a new `[<version>]` entry. The historical `[<version>-beta]` entry stays.
- Tag on `main` with `--latest`

### Post-publication corrections to a prerelease

Same as Phase 7 of the stable flow, with one simplification: no `main` involvement since the prerelease was tagged on `dev`. Edit on `dev`, commit, push, then `gh release edit v<version>-beta --notes-file RELEASE_GITHUB_<version>-beta.md` to push the body change to GitHub.

---

## Version numbering

This project follows [Semantic Versioning](https://semver.org/):

| Component | Meaning |
|-----------|---------|
| **Major** | Incompatible API or protocol changes |
| **Minor** | New backward-compatible features |
| **Patch** | Backward-compatible bug fixes |
| **Pre-release** | `beta` during development; commented out for stable releases |
| **Build** | Auto-incremented by `build.py` on every build; not user-controlled |

Version strings are generated by `scripts/autoinc-semver.py` (called by `build.py`) from `version.h`. Do not edit derived macros (`_SEMVER_FULL`, `_SEMVER_NOBUILD`, `_VERSION`) by hand — they are overwritten by `build.py`. Edit only `_VERSION_MAJOR`, `_VERSION_MINOR`, `_VERSION_PATCH`, and `_VERSION_PRERELEASE`.

---

## File locations

| File | Purpose |
|------|---------|
| `src/OTGW-firmware/version.h` | Authoritative version — edit manually for major/minor/patch and pre-release |
| `scripts/autoinc-semver.py` | Auto-increments build, updates timestamps, propagates to file headers |
| `RELEASE_NOTES_<version>.md` | Full detailed release notes for the **current** release (root, linked from README) |
| `RELEASE_GITHUB_<version>.md` | Concise release body for GitHub release UI (root, **current** release only) |
| `docs/releases/` | Archive of all previous release notes and GitHub release files |
| `CHANGELOG.md` | Keep a Changelog 1.1.0 cross-version index. Live document, present on both `dev` and `main`. `## [Unreleased]` empty on `main`, fresh on `dev` after each release. |
| `docs/BREAKING_CHANGES.md` | Cumulative breaking changes log across all versions |
| `README.md` | Project readme — feature highlights, MQTT/HA setup, links to release notes. The `dev` branch carries a development disclaimer block (see Phase 9 "Branch disclaimer contract"); `main` does not. |
| `docs/adr/` | Architecture Decision Records — check for new/updated ADRs per release |
