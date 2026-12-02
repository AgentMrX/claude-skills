# Security checks

Read `security.txt` from the scan and go through each point. These decide whether something is **dangerous**, not just useless. Put every finding at the top of the proposal table.

| Check | Why it matters | Red flags | What to do |
|---|---|---|---|
| **Device admins** | Admins can lock, wipe or block their own uninstall | Any admin that is not Find My Device, a work MDM the user knows, or a vendor anti-theft service | Guide the user: Settings → Security → Device admin apps → turn it off, then remove |
| **Device / profile owner** | Full control of the phone (company or stalkerware) | An owner on a personal phone | Ask the user. If unexpected, it is serious: stop and recommend a factory reset after backup |
| **Accessibility services** | Can read everything on screen and tap for the user: banking trojans abuse it | Anything that is not a known screen reader, password manager, launcher gesture app or something the user installed on purpose | Turn it off in Settings → Accessibility, then remove |
| **Notification listeners** | Can read every notification, including bank OTP codes | Unknown apps, "cleaners", "boosters", flashlight apps | Revoke in Settings → Notifications → Device & app notifications, then remove |
| **Overlay permission** | Draws over other apps: fake login screens, full-screen ads | Unknown apps, cleaners, VPN/booster apps, apps that show ads outside themselves | Revoke or remove |
| **Install unknown apps** | Can install other apps | Browsers, messaging or file apps the user never used to install APKs | Revoke |
| **Usage access** | Sees which apps are used and when | Unknown apps | Revoke or remove |
| **Sideloaded apps** | Installer is not Play Store (or the vendor store) | Installer `-`, a browser, a file manager, or a package name that looks random (`com.abc.xyz123`) | Identify it. If nobody recognises it: **Remove** (top of table) |
| **VPN / always-on VPN / private DNS** | All traffic can be intercepted or redirected | VPN apps the user did not choose, a DNS host nobody knows | Ask, then remove/disable |
| **User CA certificates** | Lets someone decrypt HTTPS traffic | Any user certificate on a personal phone (cannot be listed without root) | Have the user check Settings → Security → Encryption & credentials → User credentials |
| **Default apps (roles)** | The SMS, dialer, browser, launcher or assistant role gives a lot of access | A role held by an unknown app | Switch to a trusted app first, then remove the unknown one |
| **Play Protect** | Built-in malware scanning | Turned off | Recommend turning it back on (Play Store → profile → Play Protect) |
| **Security patch** | Old patches = known holes | Patch older than ~12 months (see `device.txt`) | Tell the user plainly; suggest a supported phone for banking if it is very old |

## Typical adware / stalkerware signs

- App with no icon in the launcher but holding accessibility, notification access or admin rights.
- Names like "System Service", "Update Service", "Wi-Fi", "Sync Services", "Battery Optimizer" that are **not** system packages (`kind=user`).
- Cleaners, boosters, antivirus apps from unknown developers, "free VPN", flashlight apps with many permissions.
- Full-screen ads when unlocking or when opening any app: look for apps with overlay permission and recent `firstInstallTime`.

If stalkerware is suspected, explain the safety aspect gently: removing it alerts whoever installed it. Suggest the user consider their own safety first and seek help (e.g. the Coalition Against Stalkerware resources) before removing it.
