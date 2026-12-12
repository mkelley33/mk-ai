#!/usr/bin/env bash
# Validate that all merge conflicts are resolved.
# Checks for leftover markers, unmerged paths, deleted-modified state, and
# lingering merge-state files. Exits non-zero if anything remains.
set -uo pipefail

fail=0

echo "== Conflict markers in tracked files =="
# Anchored markers only (avoid matching e.g. ======= in docs is unlikely but
# we require the trailing space / branch form for <<<<<<< and >>>>>>>).
if git grep -nE '^(<{7}|={7}|>{7})( |$)' -- . >/tmp/conflict_markers 2>/dev/null && [ -s /tmp/conflict_markers ]; then
  cat /tmp/conflict_markers
  fail=1
else
  echo "  none"
fi

echo "== Unmerged paths =="
unmerged="$(git diff --name-only --diff-filter=U)"
if [ -n "${unmerged}" ]; then
  echo "${unmerged}"
  fail=1
else
  echo "  none"
fi

echo "== Deleted-modified / unmerged status =="
dm="$(git status --porcelain | grep -E '^(DU|UD|DD|UA|AU|AA|UU) ' || true)"
if [ -n "${dm}" ]; then
  echo "${dm}"
  fail=1
else
  echo "  none"
fi

# Informational only: an in-progress merge keeps these files until you commit,
# which is the expected state when running this check (Step 5, before Step 7).
echo "== Merge state (informational) =="
gitdir="$(git rev-parse --git-dir)"
inprogress=0
for f in MERGE_HEAD MERGE_MSG CHERRY_PICK_HEAD REVERT_HEAD; do
  if [ -e "${gitdir}/${f}" ]; then
    echo "  present: ${f}"
    inprogress=1
  fi
done
[ "${inprogress}" -eq 0 ] && echo "  none (merge already committed)"

echo "---"
if [ "${fail}" -ne 0 ]; then
  echo "VALIDATION FAILED — unresolved conflicts remain."
  exit 1
fi
if [ "${inprogress}" -ne 0 ]; then
  echo "VALIDATION PASSED — conflicts resolved; merge still in progress (commit to finish)."
else
  echo "VALIDATION PASSED — no conflicts detected."
fi
