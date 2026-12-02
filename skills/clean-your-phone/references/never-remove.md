# Never remove

Removing these can cause boot loops, no calls/SMS, no updates, broken sign-in or a phone that cannot be reset. Keep them unless there is a specific, discussed reason. `scripts/remove.sh` refuses the most critical ones automatically.

## Android core (all brands)

| Area | Packages / patterns |
|---|---|
| System | `android`, `com.android.systemui`, `com.android.settings`, `com.android.shell`, `com.android.keychain`, `com.android.externalstorage`, `com.android.mtp`, `com.android.storagemanager`, `com.android.inputdevices` |
| Providers (data stores) | `com.android.providers.*` (contacts, telephony, media, settings, calendar, downloads, blockednumber, userdictionary) |
| Telephony and SMS | `com.android.phone`, `com.android.server.telecom`, `com.android.mms.service`, `com.android.carrierconfig`, `com.android.stk` (SIM toolkit), `*.ims`, `com.android.ons`, any vendor `telephony` package |
| Install and permissions | `com.android.packageinstaller` / `com.google.android.packageinstaller`, `com.android.permissioncontroller` / `com.google.android.permissioncontroller` |
| Network | `com.android.networkstack*`, `com.google.android.networkstack*`, `*.tethering`, `com.android.wifi.*`, `com.android.bluetooth`, `com.android.nfc` (if NFC payments are used), `com.android.se`, `com.android.captiveportallogin` / `com.google.android.captiveportallogin`, `com.android.vpndialogs` |
| Location | `com.android.location.fused` |
| Web | `com.google.android.webview` (or `com.android.webview`): apps use it to show login pages |
| Mainline modules | `com.google.android.modulemetadata`, `com.google.android.ext.services`, `com.google.android.ext.shared`, `com.google.android.providers.media.module`, `com.google.android.documentsui` / `com.android.documentsui`, `com.google.android.configupdater` |
| Setup and restore | `com.google.android.setupwizard`, `com.google.android.apps.restore`, vendor setup/boot registration (`*bootreg*`, `*activation*`). Needed after a factory reset |
| Emergency | `com.android.cellbroadcastreceiver` / `com.google.android.cellbroadcast*` (public alerts), vendor SOS |
| Overlays | anything with `overlay`, `rro`, `cutout`, `navbar` in the name: tiny, harmless, and the UI depends on them |

## Google (on phones with Play Store)

`com.google.android.gms` (Play Services), `com.google.android.gsf` (Services Framework), `com.android.vending` (Play Store), `com.google.android.syncadapters.contacts`, `com.google.android.partnersetup`, `com.google.android.onetimeinitializer`. Removing them breaks notifications, sign-in, banking apps and updates.

## Whatever the user relies on

- The **launcher**, **keyboard**, **dialer**, **SMS app** and **browser** currently set as default (check the roles in `security.txt`). Replace first, remove later.
- Every app named in the interview, plus its companion (e.g. a watch app and its plugin, a bank app and its secure keyboard).
- Fingerprint, face unlock and payment security: `*tee*`, `*trustonic*`, `*soter*`, `*fido*`, `*keystore*`, vendor `securepay`, `secure keyboard`.

## Manufacturer critical components (examples)

| Brand | Keep |
|---|---|
| Samsung | `com.samsung.android.knox*`, `com.samsung.android.providers.*`, `com.sec.android.app.launcher` (One UI Home), `com.samsung.android.lool` (Device care), `com.samsung.android.biometrics.*`, `com.sec.imsservice`, `com.samsung.android.incallui`, `com.wssyncmldm` / `com.sec.android.soagent` (system updates) |
| Xiaomi / Redmi / POCO | `com.miui.home` / POCO launcher, `com.miui.securitycenter`, `com.miui.securitycore`, `com.miui.securityadd`, `com.android.updater`, `com.xiaomi.finddevice` (anti-theft, keep if a Mi account is used), `com.miui.powerkeeper` |
| Oppo / Realme / OnePlus (ColorOS, Realme UI, OxygenOS) | `com.oplus.securitypermission`, `com.oplus.safecenter`, `com.oplus.battery`, `com.oplus.athena`, `com.oplus.ota`, `com.oplus.romupdate`, `com.oplus.cota`, `com.coloros.activation`, `com.coloros.bootreg`, `com.android.launcher` (system launcher), `com.oplus.nrMode` |
| Motorola | `com.motorola.launcher3`, `com.motorola.ccc.ota`, `com.motorola.android.providers.*` |
| Google Pixel | `com.google.android.apps.nexuslauncher`, `com.google.android.dialer`, `com.google.android.apps.messaging` (if default SMS) |
| MediaTek phones | `com.mediatek.ims`, `com.mediatek.telephony`, `com.mediatek` (base), `*gbaservice` |
| Qualcomm phones | `com.qualcomm.qti.*` (telephony, IMS, location), `org.codeaurora.ims` |
