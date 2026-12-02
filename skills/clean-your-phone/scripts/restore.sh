#!/usr/bin/env bash
# Undo changes made by remove.sh.
# Usage: restore.sh <log-file> [package ...]
#   with no package: restores every successful change in the log
#   with packages:   restores only those
set -euo pipefail

log="${1:-}"
[ -f "$log" ] || { echo "Usage: restore.sh <log-file> [package ...]" >&2; exit 1; }
shift
[ "$(adb get-state 2>/dev/null || true)" = "device" ] || { echo "No authorised device connected." >&2; exit 1; }

want=" $* "
awk -F'\t' '$4 == "Success" { print $2 "\t" $3 }' "$log" | sort -u |
while IFS=$'\t' read -r action pkg; do
  if [ "$want" != "  " ] && [ "${want#* "$pkg" }" = "$want" ]; then continue; fi
  if [ "$action" = disable ]; then
    res=$(adb shell pm enable --user 0 "$pkg" </dev/null 2>&1 | tr -d '\r' | tail -1)
  else
    res=$(adb shell cmd package install-existing --user 0 "$pkg" </dev/null 2>&1 | tr -d '\r' | tail -1)
  fi
  echo "$pkg: $res"
done
