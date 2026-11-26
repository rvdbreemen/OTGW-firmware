#!/bin/sh
# TASK-3010 (Robert, 2026-11-25, option B): apply an APPROVED PocketBase migration from a drop folder, so the bench
# tester can deploy it without ever holding the superuser credential or a docker socket.
#
# Who does what:
#   maintainer  installs this script and lets DSM Task Scheduler run it as root every minute; writes the approved
#               hashes into approved-migrations.sha256 (root:root, mode 600: nobody else can change it)
#   bench       copies ONE migration file into the drop folder (an SMB account that can reach that share only) and
#               reads result.txt there
#   this script refuses every file whose name or SHA-256 is not in the approved list, backs up pb_data, applies the
#               file, checks the health endpoint, and rolls the file back when PocketBase does not come up
#
# DRAFT: the decision logic is tested (tests/test_pb_migration_watcher.py, with a fake compose); `docker compose` on the
# Synology (Container Manager) and the real health check are NOT verified. Try it once with DRY=1 before the first real run.
set -u
BASE="${BASE:-/volume1/docker/otgw-recorder}"
DROP="${DROP:-$BASE/pb_migrations_drop}"      # on the NAS a share of its own, e.g. /volume1/otgw-migration-drop
MIG="$BASE/pb_migrations"
APPROVED="$BASE/approved-migrations.sha256"      # lines: "<sha256>  <file name>" (sha256sum format)
LOG="$DROP/result.txt"
COMPOSE="${COMPOSE:-docker compose}"
HEALTH_CMD="${HEALTH_CMD:-curl -fsS -o /dev/null http://127.0.0.1:8090/api/health}"
WAIT_TRIES="${WAIT_TRIES:-30}"                   # x WAIT_STEP seconds for PocketBase to answer
WAIT_STEP="${WAIT_STEP:-2}"
DRY="${DRY:-0}"

log() { printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" >> "$LOG"; }

[ -d "$DROP" ] || exit 0
[ -f "$APPROVED" ] || { log "NO APPROVED LIST at $APPROVED: nothing is applied"; exit 0; }

# one run at a time (a minute-schedule must not overlap a slow start)
LOCK="$BASE/.apply.lock"
mkdir "$LOCK" 2>/dev/null || exit 0
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

wait_healthy() {
  i=0
  while [ "$i" -lt "$WAIT_TRIES" ]; do
    if sh -c "$HEALTH_CMD" >/dev/null 2>&1; then return 0; fi
    i=$((i + 1))
    [ "$WAIT_STEP" -gt 0 ] && sleep "$WAIT_STEP"
  done
  return 1
}

for f in "$DROP"/*.js; do
  [ -f "$f" ] || continue
  name=$(basename "$f")
  # a plain migration file name, nothing else (no path parts, no spaces, no shell characters)
  if ! printf '%s' "$name" | grep -Eq '^[0-9]+_[a-z0-9_]+\.js$'; then
    log "REFUSED $name: not a migration file name"; mv "$f" "$f.refused"; continue
  fi
  sum=$(sha256sum "$f" | cut -d' ' -f1)
  if ! grep -qx "$sum  $name" "$APPROVED"; then
    log "REFUSED $name sha256 $sum: not in the approved list"; mv "$f" "$f.refused"; continue
  fi
  if [ -e "$MIG/$name" ]; then
    log "SKIPPED $name: already in pb_migrations"; mv "$f" "$f.done"; continue
  fi
  if [ "$DRY" = "1" ]; then
    log "DRY RUN: would stop pocketbase, back up pb_data, copy $name ($sum), start, check health"; continue
  fi

  backup="pb_data-backup-$(date '+%Y%m%d-%H%M%S')"
  log "APPLYING $name sha256 $sum"
  if ! (cd "$BASE" && $COMPOSE stop pocketbase) >> "$LOG" 2>&1; then
    log "FAILED $name: could not stop pocketbase; nothing was changed"; mv "$f" "$f.failed"; continue
  fi
  if ! cp -a "$BASE/pb_data" "$BASE/$backup" 2>> "$LOG"; then
    log "FAILED $name: backup of pb_data failed; pocketbase is started again, nothing else changed"
    (cd "$BASE" && $COMPOSE start pocketbase) >> "$LOG" 2>&1; mv "$f" "$f.failed"; continue
  fi
  cp "$f" "$MIG/$name"
  if [ "$(sha256sum "$MIG/$name" | cut -d' ' -f1)" != "$sum" ]; then
    rm -f "$MIG/$name"; log "FAILED $name: the copy differs from the approved file; removed"
    (cd "$BASE" && $COMPOSE start pocketbase) >> "$LOG" 2>&1; mv "$f" "$f.failed"; continue
  fi
  (cd "$BASE" && $COMPOSE start pocketbase) >> "$LOG" 2>&1
  if wait_healthy; then
    (cd "$BASE" && $COMPOSE logs --tail 20 pocketbase) >> "$LOG" 2>&1
    log "APPLIED $name sha256 $sum; backup of the data: $backup"
    mv "$f" "$f.applied"
  else
    # PocketBase did not come up: take the file out again and start without it; the data backup stays
    (cd "$BASE" && $COMPOSE stop pocketbase) >> "$LOG" 2>&1
    rm -f "$MIG/$name"
    (cd "$BASE" && $COMPOSE start pocketbase) >> "$LOG" 2>&1
    log "ROLLED BACK $name: pocketbase did not answer the health check; the file is removed, backup of the data: $backup"
    mv "$f" "$f.failed"
  fi
done
exit 0
