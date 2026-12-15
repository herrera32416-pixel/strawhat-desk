#!/bin/bash
# Grand Line Picks desk2 hard-fail deploy (Phase 4, 2026-11-11).
# DRY_RUN=1 or --dry-run: build + staging check, no commit, no push.
# No auto-stash. Fail on build, staging, fetch, or push.
# Publishes via a clean worktree so a dirty main working tree is never stashed.
set -euo pipefail

REPO=/workspace/strawhat-desk
cd "$REPO"

# 2026-12-14 merge: one desk2 deploy at a time (combined-board rebuilds now also trigger desk2), and tell the
# combined builder not to trigger desk2 again from inside this deploy (no loop).
export DESK2_DEPLOY_RUNNING=1
exec 9>/tmp/desk2-deploy.lock
flock -w 600 9 || { echo "desk2: another deploy held the lock for 600s; aborting"; exit 1; }

DRY=0
if [[ "${1:-}" == "--dry-run" || "${DRY_RUN:-0}" == "1" ]]; then
  DRY=1
fi

# 2026-12-14: also refresh the Combined Winner Board page (commits docs/combined/index.html only; picks up deep-check drops).
# Never fails the desk2 deploy and never touches docs/desk2. Skipped on dry runs.
refresh_combined_page() {
  [[ "$DRY" == "1" ]] && return 0
  # 2026-12-14 merge: re-render the combined page from the board csv only (no push), so a deep-check drop shows the
  # same sit-out marks on the combined page and in desk2's All Models section.
  python3 /workspace/shared-desk/paper-agreement/combined-board/build_combined_page.py --quiet >/dev/null 2>&1 || true
  python3 /workspace/shared-desk/paper-agreement/combined-board/build_combined_page.py --publish || echo "combined page refresh failed (desk2 unaffected)"
  return 0
}

STAGE_PY="${REPO}/desk2/staging_check.py"
if [[ ! -f "$STAGE_PY" ]]; then
  STAGE_PY="/workspace/model-docs/repair/phase4/staging_check.py"
fi

python3 desk2/build.py
cp desk2/index.html docs/desk2/index.html
mkdir -p docs/desk2/assets
if [[ -d desk2/assets ]]; then
  cp -a desk2/assets/. docs/desk2/assets/
fi

python3 "$STAGE_PY" docs/desk2/index.html

if [[ "$DRY" == "1" ]]; then
  echo "desk2: DRY RUN passed staging; not committing or pushing"
  exit 0
fi

git fetch origin

# No-op if published HTML is already identical to origin/main
if git cat-file -e origin/main:docs/desk2/index.html 2>/dev/null; then
  if git show origin/main:docs/desk2/index.html | cmp -s - docs/desk2/index.html; then
    echo "desk2: no published changes vs origin/main $(git rev-parse --short origin/main)"
    refresh_combined_page
    exit 0
  fi
fi

WT=$(mktemp -d /tmp/desk2-publish.XXXXXX)
cleanup() {
  git -C "$REPO" worktree remove --force "$WT" >/dev/null 2>&1 || true
  # The only || true: worktree cleanup must not mask a prior publish failure.
  # If remove fails, the temp dir may linger; the deploy's exit code is already set.
}
trap cleanup EXIT

git worktree add --detach "$WT" origin/main
cp docs/desk2/index.html "$WT/docs/desk2/index.html"
if [[ -d docs/desk2/assets ]]; then
  mkdir -p "$WT/docs/desk2/assets"
  cp -a docs/desk2/assets/. "$WT/docs/desk2/assets/"
fi

# Stage-check the copy that will actually be pushed
python3 "$STAGE_PY" "$WT/docs/desk2/index.html"

# Commit only published desk2 files. Never git add -A, never stash.
# Worktree is clean (origin/main), so this does not see dirty main files.
git -C "$WT" add -- docs/desk2/index.html docs/desk2/assets
if git -C "$WT" diff --cached --quiet; then
  echo "desk2: no changes after worktree copy"
  refresh_combined_page
  exit 0
fi

git -C "$WT" commit -m "desk2 auto rebuild $(date '+%F %H:%M') CT" -- docs/desk2/index.html docs/desk2/assets
git -C "$WT" push origin HEAD:main
echo "desk2: pushed $(git -C "$WT" log -1 --format=%h) $(date '+%F %H:%M') CT"
refresh_combined_page
