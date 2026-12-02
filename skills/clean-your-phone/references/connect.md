# Connecting the phone

## 1. ADB on the computer

Check: `adb version`. If missing, **ask before installing**:

| OS | Install |
|---|---|
| macOS | `brew install --cask android-platform-tools` |
| Windows | `winget install Google.PlatformTools`, or download "SDK Platform-Tools" from developer.android.com and unzip; run the scripts in Git Bash or WSL |
| Linux | `sudo apt install adb` (Debian/Ubuntu), `sudo dnf install android-tools` (Fedora), `sudo pacman -S android-tools` (Arch) |

## 2. Developer options

Tap the build number 7 times, then enter the PIN.

| Brand | Path |
|---|---|
| Stock Android / Pixel / Motorola | Settings → About phone → Build number |
| Samsung | Settings → About phone → Software information → Build number |
| Xiaomi / Redmi / POCO | Settings → About phone → MIUI version / OS version |
| Oppo / Realme | Settings → About phone → Version → Build number |
| OnePlus | Settings → About device → Version → Build number |
| Huawei / Honor | Settings → About phone → Build number |

Developer options then appear in: Settings → System → Developer options (most), Settings → Additional settings → Developer options (Xiaomi, Oppo, Realme, OnePlus), or at the bottom of Settings (Samsung).

## 3. USB debugging

- Turn on **USB debugging**.
- **Xiaomi**: also turn on "USB debugging (Security settings)". It needs a SIM card and a Mi account; without it some commands fail with `SecurityException`.
- **Oppo / Realme / OnePlus**: turn on "Disable permission monitoring" if present.
- **Huawei**: turn on "Allow ADB debugging in charge only mode" if available.

## 4. Plug in and authorise

1. Use a data cable (many cheap cables are charge-only).
2. On the phone pick "File transfer" if asked.
3. Accept **Allow USB debugging?** and tick "Always allow from this computer".
4. Check: `adb devices -l` → the state must be `device`.

| Symptom | Fix |
|---|---|
| Nothing listed | Try another cable or port; on Windows install the OEM USB driver or the Google USB driver |
| `unauthorized` | Unlock the phone and accept the prompt; if it does not appear, Developer options → Revoke USB debugging authorisations, reconnect |
| `offline` | `adb kill-server && adb start-server`, reconnect |
| `SecurityException` on Xiaomi | Turn on "USB debugging (Security settings)" |
| Several devices | `export ANDROID_SERIAL=<serial>` before running the scripts |

## 5. Wireless (Android 11+, optional)

Developer options → Wireless debugging → Pair device with pairing code, then `adb pair <ip>:<port>` and `adb connect <ip>:<port>`. Only on a trusted home Wi-Fi network.
