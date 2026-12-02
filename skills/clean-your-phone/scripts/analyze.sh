#!/usr/bin/env bash
# Read-only deep scan of an Android phone over ADB.
# Usage: analyze.sh [output-parent-dir]   (set ANDROID_SERIAL to pick a device)
# Writes phone-scan-<model>-<timestamp>/ with:
#   device.txt         model, Android version, build, manufacturer
#   packages.tsv       every package: package, kind, state, installer, path, uid
#   removed.txt        packages already removed for user 0 (still on the system image)
#   security.txt       device admins, accessibility, notification listeners, roles,
#                      overlay / install-unknown-apps permissions, VPN, sideloaded apps
#   details/<pkg>.txt  version and install dates for user-installed apps
# Nothing on the phone is changed.
set -euo pipefail

command -v adb >/dev/null || { echo "adb not found: install Android platform-tools first" >&2; exit 1; }

state=$(adb get-state 2>/dev/null || true)
if [ "$state" != "device" ]; then
  echo "No authorised device. Check the cable, USB debugging and the 'Allow USB debugging' prompt." >&2
  adb devices -l >&2
  exit 1
fi

sh_() { adb shell "$@" </dev/null 2>/dev/null | tr -d '\r'; }

model=$(sh_ getprop ro.product.model | tr ' /' '__')
out="${1:-.}/phone-scan-${model:-device}-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$out/details"

{
  echo "manufacturer: $(sh_ getprop ro.product.manufacturer)"
  echo "brand:        $(sh_ getprop ro.product.brand)"
  echo "model:        $(sh_ getprop ro.product.model)"
  echo "device:       $(sh_ getprop ro.product.device)"
  echo "android:      $(sh_ getprop ro.build.version.release) (SDK $(sh_ getprop ro.build.version.sdk))"
  echo "build:        $(sh_ getprop ro.build.display.id)"
  echo "patch:        $(sh_ getprop ro.build.version.security_patch)"
  echo "region:       $(sh_ getprop ro.product.locale) $(sh_ getprop ro.csc.sales_code)"
  echo "scanned:      $(date '+%Y-%m-%d %H:%M:%S')"
} > "$out/device.txt"

# Package sets
sh_ pm list packages -s | sed 's/^package://' | sort > "$out/.system"
sh_ pm list packages -3 | sed 's/^package://' | sort > "$out/.user"
sh_ pm list packages -d | sed 's/^package://' | sort > "$out/.disabled"
sh_ pm list packages    | sed 's/^package://' | sort > "$out/.installed"
sh_ pm list packages -u | sed 's/^package://' | sort > "$out/.all"
comm -13 "$out/.installed" "$out/.all" > "$out/removed.txt"

# One line per installed package: path, installer, uid
sh_ pm list packages -f -i -U | awk '
  {
    line = $0; sub(/^package:/, "", line)
    n = split(line, f, " ")
    pathpkg = f[1]; installer = "-"; uid = "-"
    for (i = 2; i <= n; i++) {
      if (f[i] ~ /^installer=/) { installer = substr(f[i], 11) }
      if (f[i] ~ /^uid:/)       { uid = substr(f[i], 5) }
    }
    eq = match(pathpkg, /=[^=]*$/)
    path = substr(pathpkg, 1, eq - 1); pkg = substr(pathpkg, eq + 1)
    if (installer == "" || installer == "null") installer = "-"
    print pkg "\t" installer "\t" path "\t" uid
  }' | sort > "$out/.meta"

{
  printf 'package\tkind\tstate\tinstaller\tpath\tuid\n'
  while IFS=$'\t' read -r pkg installer path uid; do
    kind=user;   grep -qxF "$pkg" "$out/.system"   && kind=system
    st=enabled;  grep -qxF "$pkg" "$out/.disabled" && st=disabled
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$pkg" "$kind" "$st" "$installer" "$path" "$uid"
  done < "$out/.meta"
} > "$out/packages.tsv"

# Details for user-installed apps
while read -r pkg; do
  sh_ dumpsys package "$pkg" | grep -E 'versionName=|firstInstallTime=|lastUpdateTime=|installerPackageName=|initiatingPackageName=' \
    | sed 's/^ *//' | sort -u > "$out/details/$pkg.txt" || true
done < "$out/.user"

# Security hot spots
{
  echo "== Device admins (can block uninstall / wipe / lock the phone)"
  sh_ dumpsys device_policy | grep -E 'admin=|ComponentInfo|Device Owner|Profile Owner' | sed 's/^ *//' | sort -u || true
  echo
  echo "== Accessibility services enabled (can read the screen and act for the user)"
  sh_ settings get secure enabled_accessibility_services | tr ':' '\n'
  echo
  echo "== Notification listeners (can read every notification, including OTP codes)"
  sh_ settings get secure enabled_notification_listeners | tr ':' '\n'
  echo
  echo "== Default apps (roles)"
  for r in BROWSER SMS DIALER HOME ASSISTANT CALL_SCREENING; do
    echo "$r: $(sh_ cmd role get-role-holders "android.app.role.$r" || echo '?')"
  done
  echo "keyboard: $(sh_ settings get secure default_input_method)"
  echo
  echo "== Apps allowed to draw over other apps (SYSTEM_ALERT_WINDOW)"
  sh_ cmd appops query-op --user 0 SYSTEM_ALERT_WINDOW allow || echo "(not available on this Android version)"
  echo
  echo "== Apps allowed to install other apps (REQUEST_INSTALL_PACKAGES)"
  sh_ cmd appops query-op --user 0 REQUEST_INSTALL_PACKAGES allow || echo "(not available on this Android version)"
  echo
  echo "== Apps with usage-access (GET_USAGE_STATS)"
  sh_ cmd appops query-op --user 0 GET_USAGE_STATS allow || echo "(not available on this Android version)"
  echo
  echo "== VPN / always-on VPN"
  sh_ settings get secure always_on_vpn_app
  sh_ dumpsys connectivity | grep -iE 'VPN|IKEv2' | sed 's/^ *//' | sort -u | head -20 || true
  echo
  echo "== Private DNS"
  echo "mode: $(sh_ settings get global private_dns_mode)  host: $(sh_ settings get global private_dns_specifier)"
  echo
  echo "== Install from unknown sources (global, legacy)"
  sh_ settings get secure install_non_market_apps
  echo
  echo "== User-installed apps NOT installed by Play Store (sideloaded or other store)"
  awk -F'\t' 'NR > 1 && $2 == "user" && $4 != "com.android.vending" { print $1 "\tinstaller=" $4 }' "$out/packages.tsv"
  echo
  echo "== Play Protect / package verifier"
  echo "verifier_verify_adb_installs: $(sh_ settings get global verifier_verify_adb_installs)"
  echo "package_verifier_user_consent: $(sh_ settings get global package_verifier_user_consent)"
  echo
  echo "NOTE: user-installed CA certificates cannot be listed without root."
  echo "Ask the user to check Settings > Security > Encryption & credentials > User credentials."
} > "$out/security.txt"

rm -f "$out"/.system "$out"/.user "$out"/.disabled "$out"/.installed "$out"/.all "$out"/.meta

total=$(($(wc -l < "$out/packages.tsv") - 1))
users=$(awk -F'\t' 'NR > 1 && $2 == "user"' "$out/packages.tsv" | wc -l | tr -d ' ')
removed=$(wc -l < "$out/removed.txt" | tr -d ' ')
echo "Scan saved to: $out"
echo "Installed packages: $total (user-installed: $users) | already removed for user 0: $removed"
echo "Files: device.txt packages.tsv removed.txt security.txt details/"
