#!/usr/bin/env bash
# Remove (or disable) an APPROVED list of packages for user 0, reversibly.
# Usage: remove.sh <list-file> [--disable] [--log <log-file>]
#   <list-file>  one package per line; blank lines and '#' comments are ignored
#   --disable    use 'pm disable-user' instead of 'pm uninstall --user 0'
#   --log        log file (default: cleanup-log-<model>.tsv in the current folder)
# Every change is appended to the log as: date<TAB>action<TAB>package<TAB>result
# restore.sh reads the same log to undo the changes.
set -euo pipefail

list=""; action=uninstall; log=""
while [ $# -gt 0 ]; do
  case "$1" in
    --disable) action=disable ;;
    --log) shift; log="${1:?--log needs a file}" ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) list="$1" ;;
  esac
  shift
done
[ -f "$list" ] || { echo "Usage: remove.sh <list-file> [--disable] [--log <file>]" >&2; exit 1; }
[ "$(adb get-state 2>/dev/null || true)" = "device" ] || { echo "No authorised device connected." >&2; exit 1; }

model=$(adb shell getprop ro.product.model </dev/null | tr -d '\r' | tr ' /' '__')
log="${log:-cleanup-log-${model:-device}.tsv}"

# Packages that must never be removed, whatever the list says.
guard='^(android|com\.android\.(systemui|settings|phone|server\.telecom|providers\..*|vending|packageinstaller|permissioncontroller|shell|networkstack.*|bluetooth|nfc|se|keychain|externalstorage|mtp|location\.fused|ims|mms\.service|webview)|com\.google\.android\.(gms|gsf|webview|packageinstaller|permissioncontroller|ext\.services|ext\.shared|networkstack.*|modulemetadata|providers\.media\.module|ims|setupwizard|documentsui)|com\.samsung\.android\.(knox.*|providers.*)|com\.sec\.android\.app\.launcher|com\.miui\.(home|securitycenter|securitycore)|com\.oplus\.(securitypermission|safecenter)|com\.android\.launcher3?)$'

ok=0; fail=0; skipped=0
while IFS= read -r raw || [ -n "$raw" ]; do
  pkg=$(printf '%s' "$raw" | sed 's/#.*//' | tr -d '[:space:]')
  [ -n "$pkg" ] || continue
  if printf '%s' "$pkg" | grep -Eq "$guard"; then
    echo "SKIP  $pkg (protected system component)"; skipped=$((skipped + 1)); continue
  fi
  if [ "$action" = disable ]; then
    res=$(adb shell pm disable-user --user 0 "$pkg" </dev/null 2>&1 | tr -d '\r' | tail -1)
    case "$res" in *"new state: disabled"*) res=Success ;; esac
  else
    res=$(adb shell pm uninstall --user 0 "$pkg" </dev/null 2>&1 | tr -d '\r' | tail -1)
  fi
  printf '%s\t%s\t%s\t%s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$action" "$pkg" "$res" >> "$log"
  if [ "$res" = Success ]; then echo "OK    $pkg"; ok=$((ok + 1)); else echo "FAIL  $pkg: $res"; fail=$((fail + 1)); fi
done < "$list"

echo "Done: $ok ok, $fail failed, $skipped protected. Log: $log"
echo "Undo everything: restore.sh $log   |   undo one: restore.sh $log <package>"
