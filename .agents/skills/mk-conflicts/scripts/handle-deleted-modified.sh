#!/usr/bin/env bash
# Back up and analyze deleted-modified conflicts (DU/UD/DD/UA/AU).
# Creates timestamped backups, finds likely relocation targets, writes a
# per-file analysis report, and clears the deletion state. Resolution of
# WHERE the content belongs is left to the user/agent (see analysis report).
set -euo pipefail

ts="$(date +%Y%m%d-%H%M%S)"
backup_dir=".forge/conflict-backups/${ts}"
mkdir -p "${backup_dir}"

# Porcelain codes for deleted-modified situations.
mapfile -t entries < <(git status --porcelain | grep -E '^(DU|UD|DD|UA|AU) ' || true)

if [ "${#entries[@]}" -eq 0 ]; then
  echo "No deleted-modified conflicts found."
  exit 0
fi

echo "Found ${#entries[@]} deleted-modified conflict(s). Backups -> ${backup_dir}"

for entry in "${entries[@]}"; do
  code="${entry:0:2}"
  file="${entry:3}"
  safe="${file//\//__}"
  report="${backup_dir}/${safe}.analysis.md"

  echo "---"
  echo "Processing [${code}] ${file}"

  # Back up whichever modified version exists (ours, then theirs).
  # A DU/UD conflict only has one side staged, so drop the empty file otherwise.
  if git show ":2:${file}" >"${backup_dir}/${safe}.ours" 2>/dev/null; then
    echo "  backed up our version -> ${safe}.ours"
  else
    rm -f "${backup_dir}/${safe}.ours"
  fi
  if git show ":3:${file}" >"${backup_dir}/${safe}.theirs" 2>/dev/null; then
    echo "  backed up their version -> ${safe}.theirs"
  else
    rm -f "${backup_dir}/${safe}.theirs"
  fi

  # Guess relocation targets by basename (renamed/moved files).
  base="$(basename "${file}")"
  candidates="$(git ls-files | grep -F "${base}" | grep -vF "${file}" || true)"

  {
    echo "# Analysis: ${file}"
    echo
    echo "- Status code: ${code}"
    echo "- Backups: ${safe}.ours / ${safe}.theirs (whichever exist)"
    echo
    echo "## Likely relocation targets (same basename)"
    if [ -n "${candidates}" ]; then
      echo '```'
      echo "${candidates}"
      echo '```'
    else
      echo "_None found — file may simply have been deleted._"
    fi
    echo
    echo "## Decision needed"
    echo "- [ ] Reapply the backed-up edits to a relocation target above"
    echo "- [ ] Accept deletion (discard edits)"
    echo "- [ ] Restore the file"
  } >"${report}"

  echo "  analysis -> ${report}"

  # Clear the unmerged state so git status is clean; content decision is manual.
  git rm -f --ignore-unmatch -- "${file}" >/dev/null 2>&1 || true
done

echo "---"
echo "Done. Review ${backup_dir} before applying changes."
