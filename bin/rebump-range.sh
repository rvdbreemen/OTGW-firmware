#!/usr/bin/env bash
# rebump-range.sh <base>   (TASK-3352)
#
# After a rebase or restack of a lane onto a moved origin/dev: replay <base>..HEAD commit by commit and give every
# commit with real firmware content its own _VERSION_PRERELEASE bump again, through the normal pre-commit hook.
#
# Why: a restack conflicts on the version churn (version.h, data/version.hash and the Version banner of every file
# under src/OTGW-firmware). Resolving that by hand dropped the bump of whole commits, and a whole-file --ours dropped
# real hunks. A rebase runs no commit hook, so nothing warned.
#
# How, per commit of <base>..HEAD, oldest first, on a detached HEAD that starts at <base>:
#   1. git cherry-pick -n -X ours: a conflicting hunk goes to the base side (that is where the banners live).
#   2. version.h and data/version.hash are taken whole from the base side; a src file that only changed in a banner
#      line goes back to the base side too.
#   3. when real content under src/OTGW-firmware (not version.h) or src/libraries is left, bin/bump-prerelease.sh runs.
#   4. git commit -C <original>: same message and author, through the normal hooks, which are never skipped.
#   5. the replayed commit is compared with the original, version.h, version.hash and banner lines left out. Any
#      difference stops the run.
# Only when every commit passed does the branch move; the old tip stays as refs/rebump/backup/<sha9>.
#
# Refuses (exit 1, nothing changed): OTGW_BUMP_HOOK_DISABLE=1 in the environment, core.hooksPath other than .githooks,
# a rebase/cherry-pick/merge in progress, a base that is not an ancestor of HEAD, a dirty tracked tree, a merge commit
# in the range, a commit of the range that is already on a remote branch (rewriting it would need a force-push),
# a commit that changes version.h beyond its _VERSION*/_SEMVER* defines.
#
# Limit: a real change within a line of a banner shares one conflict hunk with it, goes to the base side and is
# caught by step 5. Such a commit needs a hand restack.
set -euo pipefail

VERSION_H="src/OTGW-firmware/version.h"
HASH_F="src/OTGW-firmware/data/version.hash"
# The Version banner of a source file: the pattern scripts/autoinc-semver.py rewrites.
BANNER_RE='([*][*]|//)[[:space:]]*Version[[:space:]]*:[[:space:]]*v[0-9]+[.][0-9]+[.][0-9]+'

die() { echo "rebump-range: $*" >&2; exit 1; }

if [ $# -ne 1 ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  echo "usage: bin/rebump-range.sh <base>   (the commit the lane was rebased onto, for example origin/dev)" >&2
  exit 2
fi

# ---- refusals before anything is touched ------------------------------------------------------------------------
[ "${OTGW_BUMP_HOOK_DISABLE:-0}" != "1" ] || die "OTGW_BUMP_HOOK_DISABLE=1 is set; this script never runs with the bump hook off"
ROOT=$(git rev-parse --show-toplevel) || die "not inside a git work tree"
cd "$ROOT"
[ "$(git config --get core.hooksPath || true)" = ".githooks" ] && [ -f "$ROOT/.githooks/pre-commit" ] ||
  die "core.hooksPath is not .githooks (run: git config core.hooksPath .githooks); the commits must go through the bump hook"
GITDIR=$(git rev-parse --absolute-git-dir)
for f in rebase-merge rebase-apply CHERRY_PICK_HEAD MERGE_HEAD REVERT_HEAD; do
  [ ! -e "$GITDIR/$f" ] || die "a rebase, cherry-pick, merge or revert is in progress ($f); finish or abort it first"
done
BASE=$(git rev-parse --verify --quiet "$1^{commit}") || die "'$1' is not a commit"
git merge-base --is-ancestor "$BASE" HEAD || die "base '$1' is not an ancestor of HEAD; rebase the lane onto it first"
[ -z "$(git status --porcelain --untracked-files=no --ignore-submodules=all)" ] ||
  die "the working tree is not clean (tracked changes); commit or stash them first"
git cat-file -e "$BASE:$VERSION_H" 2>/dev/null && git cat-file -e "$BASE:$HASH_F" 2>/dev/null ||
  die "$VERSION_H or $HASH_F is missing in the base"

mapfile -t COMMITS < <(git rev-list --reverse "$BASE..HEAD")
if [ "${#COMMITS[@]}" -eq 0 ]; then echo "rebump-range: $1..HEAD is empty, nothing to do"; exit 0; fi
[ -z "$(git rev-list --merges "$BASE..HEAD")" ] || die "the range holds a merge commit; this script replays a linear range only"
if [ "$(git rev-list --count "$BASE..HEAD" --not --remotes)" -ne "${#COMMITS[@]}" ]; then
  pushed=$(git rev-list "$BASE..HEAD" | grep -vxFf <(git rev-list "$BASE..HEAD" --not --remotes) | awk 'NR==1')
  die "commit ${pushed:0:9} is already on a remote branch; rewriting a pushed range would need a force-push"
fi
for c in "${COMMITS[@]}"; do
  # version.h is taken whole from the base side, so a change in it that is not a version define would be lost
  odd=$(git diff-tree -p -U0 --no-color -r --no-commit-id "$c" -- "$VERSION_H" | grep -E '^[-+]' |
        grep -vE '^(---|\+\+\+) ' | grep -vE '^[-+]#define _(VERSION|SEMVER)(_[A-Z0-9_]+)?[[:space:]]' || true)
  [ -z "$odd" ] || die "commit ${c:0:9} changes $VERSION_H beyond the _VERSION*/_SEMVER* defines; replay it by hand"
done

# ---- helpers ----------------------------------------------------------------------------------------------------
# filter_real: a unified diff (-U0) on stdin -> "<file><TAB><changed line>" for every changed line that is not version
# churn. Version churn is: every line of version.h and version.hash, and the Version banner of a file under
# src/OTGW-firmware.
filter_real() {
  awk -v vh="$VERSION_H" -v hh="$HASH_F" -v re="$BANNER_RE" '
    /^diff --git / { file = ""; next }
    /^--- a\// { file = substr($0, 7); next }
    /^\+\+\+ b\// { file = substr($0, 7); next }
    /^(---|\+\+\+) / { next }
    /^Binary files / { print $0; next }
    /^[-+]/ {
      if (file == vh || file == hh) next
      if (index(file, "src/OTGW-firmware/") == 1 && substr($0, 2) ~ ("^[[:space:]]*" re)) next
      print file "\t" $0
    }'
}
real_lines() { git -c core.quotepath=off diff-tree -p -U0 --no-color --no-renames -r --no-commit-id "$1" | filter_real | LC_ALL=C sort; }
prerelease_number() { git show "$1:$VERSION_H" | sed -n 's/^#define _VERSION_PRERELEASE [A-Za-z]*\.\([0-9][0-9]*\).*/\1/p'; }

# ---- replay -----------------------------------------------------------------------------------------------------
ORIG_BRANCH=$(git symbolic-ref --short -q HEAD || true)
ORIG_TIP=$(git rev-parse HEAD)
REPLAY=0
FINISHED=0

restore() {
  local rc=$?
  if [ "$REPLAY" = 1 ] && [ "$FINISHED" != 1 ]; then
    git reset -q --hard HEAD >/dev/null 2>&1 || true
    if [ -n "$ORIG_BRANCH" ]; then git switch -q "$ORIG_BRANCH" >/dev/null 2>&1 || true
    else git switch -q --detach "$ORIG_TIP" >/dev/null 2>&1 || true; fi
    echo "rebump-range: stopped; back on ${ORIG_BRANCH:-$ORIG_TIP}, the branch was not changed" >&2
  fi
  exit "$rc"
}
trap restore EXIT

REPLAY=1
git switch -q --detach "$BASE"
expect=$(prerelease_number "$BASE")
[ -n "$expect" ] || die "no _VERSION_PRERELEASE of the form word.number in $VERSION_H at the base"
bumps=0
dropped=0
echo "rebump-range: replaying ${#COMMITS[@]} commit(s) onto $1 (beta.$expect)"

for c in "${COMMITS[@]}"; do
  short=${c:0:9}
  subj=$(git log -1 --format=%s "$c")
  if ! out=$(git cherry-pick -n -X ours "$c" 2>&1); then
    unmerged=$(git diff --name-only --diff-filter=U | tr '\n' ' ')
    die "cannot replay $short ($subj): ${out//$'\n'/ } ${unmerged:+[unmerged: $unmerged]}"
  fi
  # step 2: version churn goes back to the base side
  git checkout -q HEAD -- "$VERSION_H" "$HASH_F"
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    changed=$(git diff --cached -U0 --no-color --no-renames -- "$f" | grep -E '^[-+]' | grep -cvE '^(---|\+\+\+) ' || true)
    real=$(git diff --cached -U0 --no-color --no-renames -- "$f" | filter_real | wc -l)
    if [ "$changed" -gt 0 ] && [ "$real" -eq 0 ]; then git checkout -q HEAD -- "$f"; fi
  done < <(git diff --cached --name-only --diff-filter=ACMR -- src/OTGW-firmware)

  if git diff --cached --quiet; then
    if [ -n "$(real_lines "$c")" ]; then
      echo "rebump-range: the replay of $short ($subj) differs from the original beyond version churn: the base side took every hunk and nothing was left to commit. Lines of the original:" >&2
      real_lines "$c" | head -20 >&2 || true
      die "replayed commit differs from the original; nothing changed"
    fi
    echo "rebump-range: dropped $short ($subj): only version churn, nothing left to commit"
    dropped=$((dropped + 1))
    continue
  fi

  # step 3: the hook's own trigger paths (src/OTGW-firmware except version.h, and src/libraries)
  trigger=$(git diff --cached --name-only --diff-filter=ACMR | awk '
    /^src\/OTGW-firmware\/version\.h$/ { next }
    /^src\/OTGW-firmware\// { print; next }
    /^src\/libraries\// { print; next }')
  if [ -n "$trigger" ]; then
    bash "$ROOT/bin/bump-prerelease.sh" > /dev/null
    expect=$((expect + 1))
    bumps=$((bumps + 1))
  fi

  # step 4: through the normal hooks
  git commit -q -C "$c" || die "a commit hook refused the replay of $short ($subj); see the hook text above"
  new=$(git rev-parse HEAD)

  # step 5: compare with the original
  if [ "$(real_lines "$c")" != "$(real_lines "$new")" ]; then
    echo "rebump-range: the replay of $short ($subj) differs from the original beyond version churn (< original, > replay):" >&2
    diff <(real_lines "$c") <(real_lines "$new") | head -20 >&2 || true
    die "replayed commit differs from the original; nothing changed"
  fi
  got=$(prerelease_number "$new")
  [ "$got" = "$expect" ] || die "$short ($subj): version.h says beta.$got after the replay, expected beta.$expect"
  echo "rebump-range: $short -> ${new:0:9}  beta.$got${trigger:+  (bumped)}  $subj"
done

# ---- banner consistency (warning only) and the branch move ------------------------------------------------------
if [ "$bumps" -gt 0 ]; then
  major=$(sed -n 's/^#define _VERSION_MAJOR \([0-9]*\).*/\1/p' "$VERSION_H")
  minor=$(sed -n 's/^#define _VERSION_MINOR \([0-9]*\).*/\1/p' "$VERSION_H")
  patch=$(sed -n 's/^#define _VERSION_PATCH \([0-9]*\).*/\1/p' "$VERSION_H")
  pre=$(sed -n 's/^#define _VERSION_PRERELEASE \([A-Za-z0-9.]*\).*/\1/p' "$VERSION_H")
  odd=$(git grep -hE "$BANNER_RE" HEAD -- src/OTGW-firmware | sed -E 's/^.*Version[[:space:]]*:[[:space:]]*//; s/[[:space:]]+$//' |
        LC_ALL=C sort -u | grep -vxF "v$major.$minor.$patch-$pre" || true)
  [ -z "$odd" ] || echo "rebump-range: warning: banners other than v$major.$minor.$patch-$pre found: $(echo "$odd" | tr '\n' ' ')" >&2
fi

NEW_TIP=$(git rev-parse HEAD)
BACKUP="refs/rebump/backup/${ORIG_TIP:0:9}"
git update-ref "$BACKUP" "$ORIG_TIP"
if [ -n "$ORIG_BRANCH" ]; then git switch -q -C "$ORIG_BRANCH"; fi
FINISHED=1
echo "rebump-range: done. ${ORIG_BRANCH:-HEAD} ${ORIG_TIP:0:9} -> ${NEW_TIP:0:9}; $bumps bump(s), $dropped dropped."
echo "rebump-range: the old tip is kept as $BACKUP; remove it with: git update-ref -d $BACKUP"
