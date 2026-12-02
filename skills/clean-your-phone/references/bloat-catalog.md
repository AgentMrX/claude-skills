# Bloat catalog

Known packages that are usually safe to remove for user 0. **The final decision always depends on the interview**: an item here is a candidate, not an order. Risk = what breaks if it is removed and later needed (restorable anyway).

Legend: **Ads** shows ads or promotional notifications · **Track** telemetry/analytics · **Dup** duplicates another app · **Opt** optional feature.

## Facebook / Meta (preinstalled, invisible)

| Package | What it is | Type | Risk |
|---|---|---|---|
| `com.facebook.system` | Facebook App Installer: installs/updates Meta apps silently | Track | Low |
| `com.facebook.appmanager` | Facebook App Manager: background updates | Track | Low |
| `com.facebook.services` | Facebook Services: background data collection | Track | Low |
| `com.facebook.katana` (system copy) | Preinstalled Facebook app | Opt | Low, the user can reinstall from Play Store |

## Google (remove only if the user does not use them)

| Package | App | Type | Notes |
|---|---|---|---|
| `com.google.android.youtube` | YouTube | Opt | Keep for users who watch videos |
| `com.google.android.apps.youtube.music` | YouTube Music | Opt | |
| `com.google.android.videos` | Google TV | Opt | |
| `com.google.android.apps.podcasts` | Podcasts | Opt | |
| `com.google.android.apps.magazines` | Google News | Opt | |
| `com.google.android.apps.subscriptions.red` | Google One | Opt | Keep if Google storage is paid for |
| `com.google.android.apps.tachyon` | Meet (ex Duo) | Opt | |
| `com.google.android.apps.chromecast.app` | Google Home | Opt | Keep for Chromecast/Nest users |
| `com.google.android.apps.photos` | Google Photos | Opt | Keep if it is the photo backup |
| `com.google.android.apps.docs` | Drive | Opt | |
| `com.google.android.keep` | Keep notes | Opt | |
| `com.google.android.apps.maps` | Maps | Opt | Most people need it |
| `com.google.android.apps.walletnfcrel` | Wallet | Opt | Keep for contactless payments |
| `com.google.android.projection.gearhead` | Android Auto | Opt | Keep if the car uses it |
| `com.google.ar.core` | ARCore (Play Services for AR) | Opt | |
| `com.google.ar.lens` | Lens | Opt | |
| `com.google.android.googlequicksearchbox` | Google app (Search, Discover, Assistant) | Opt | Removing it disables "Hey Google" and the search widget |
| `com.google.android.apps.googleassistant` | Assistant shortcut | Opt | |
| `com.google.android.apps.nbu.files` | Files by Google | Dup | If the vendor file manager exists |
| `com.google.android.apps.wellbeing` | Digital Wellbeing | Opt | Keep for parental controls / bedtime mode |
| `com.google.android.feedback` | Feedback sender | Track | Low |
| `com.google.android.gms.location.history` | Location history | Track | |
| `com.google.android.safetycore` | Android System SafetyCore: on-device classification of sensitive images in messages | Opt | May return via Play updates |
| `com.google.mainline.telemetry` | Mainline telemetry module | Track | Low |
| `com.google.android.marvin.talkback` | Android Accessibility Suite (TalkBack, Select to Speak) | Opt | **Keep for visually impaired users** |
| `com.android.chrome` | Chrome | Opt | Only after another browser is the default |

## Samsung (One UI)

| Package | What it is | Type |
|---|---|---|
| `com.samsung.android.app.spage` | Samsung Free / Bixby Home panel | Ads |
| `com.samsung.android.bixby.agent`, `com.samsung.android.bixby.wakeup`, `com.samsung.android.bixbyvision.framework`, `com.samsung.systemui.bixby2` | Bixby | Opt |
| `com.samsung.android.visionintelligence` | Bixby Vision | Opt |
| `com.samsung.android.app.tips` | Tips | Ads |
| `com.samsung.android.mobileservice` | Samsung Experience Service (Samsung account social features) | Opt, keep if Samsung account is used |
| `com.samsung.android.ipsgeofence` | Visit In (location-based suggestions) | Track |
| `com.samsung.android.game.gamehome`, `com.samsung.android.game.gametools`, `com.samsung.android.game.gos` | Game Launcher / Game Booster / Game Optimizing Service | Opt (removing `gos` is debated; prefer keeping) |
| `com.samsung.android.arzone`, `com.samsung.android.aremoji`, `com.samsung.android.ardrawing` | AR Zone / AR Emoji | Opt |
| `com.samsung.android.app.watchmanager` | Galaxy Wearable | Opt, keep with a Galaxy Watch/Buds |
| `com.samsung.android.tvplus` | Samsung TV Plus | Ads |
| `com.samsung.android.app.updatecenter` | App update center | Opt |
| `com.sec.android.app.sbrowser` | Samsung Internet | Dup |
| `com.samsung.android.email.provider` | Samsung Email | Dup |
| `com.samsung.android.kidsinstaller` | Samsung Kids | Opt |
| `com.samsung.android.app.routines` | Modes and Routines | Opt |
| `com.samsung.android.forest` | Digital Wellbeing (Samsung) | Opt |
| `com.microsoft.skydrive`, `com.microsoft.office.officehubrow`, `com.linkedin.android` | Preinstalled Microsoft/LinkedIn | Opt |
| `com.netflix.mediaclient`, `com.netflix.partner.activation`, `com.spotify.music` | Partner apps | Ads/Opt |

## Xiaomi / Redmi / POCO (MIUI, HyperOS)

| Package | What it is | Type |
|---|---|---|
| `com.miui.msa.global` | MIUI System Ads | Ads |
| `com.miui.analytics` | Analytics | Track |
| `com.miui.daemon` | MIUI daemon (usage statistics) | Track |
| `com.xiaomi.joyose` | Joyose (telemetry and cloud config) | Track, some phones lose game perf profiles |
| `com.miui.hybrid`, `com.miui.hybrid.accessory` | Quick Apps | Ads |
| `com.mi.globalminusscreen` | App Vault (left panel) | Ads |
| `com.miui.player`, `com.miui.videoplayer` | Mi Music / Mi Video | Ads/Dup |
| `com.xiaomi.glgm` | Games | Ads |
| `com.xiaomi.mipicks` | GetApps | Ads (it pushes app installs) |
| `com.miui.yellowpage` | Yellow pages | Track |
| `com.miui.bugreport` | Bug report | Track |
| `com.miui.cleanmaster` | Cleaner (with ads) | Ads, the security app still works |
| `com.facemoji.lite.xiaomi`, `com.kikaoem.xiaomi.qisiemoji.inputmethod` | Facemoji keyboard | Ads, check it is not the default keyboard |
| `com.xiaomi.midrop` | ShareMe | Opt |
| `com.miui.weather2` | Weather | Opt, the home widget depends on it |
| `com.miui.compass`, `com.miui.fm`, `com.miui.notes` | Compass / FM radio / Notes | Opt, ask |

## Oppo / Realme / OnePlus (ColorOS, Realme UI, OxygenOS)

| Package | What it is | Type |
|---|---|---|
| `com.heytap.mcs` | HeyTap push (promotional notifications) | Ads |
| `com.heytap.pictorial` | Lock-screen magazine / Glance | Ads |
| `com.heytap.music`, `com.coloros.video` | Music / Video players | Ads/Dup |
| `com.oppo.quicksearchbox`, `com.heytap.browser` | Global search / HeyTap browser | Ads |
| `com.heytap.market`, `com.oppo.market` | App Market | Ads |
| `com.heytap.themestore`, `com.nearme.themestore` | Theme Store | Ads/Opt, ask if the user wants themes |
| `com.oplus.statistics.rom` | System statistics | Track |
| `com.oplus.stdid` | Standard ID (ad identifier) | Track |
| `com.oplus.crashbox`, `com.oplus.logkit` | Crash/log collection | Track |
| `com.oplus.games`, `com.coloros.gamespace*` | Game Space | Opt |
| `com.coloros.karaoke`, `com.coloros.childrenspace`, `com.coloros.compass2`, `com.coloros.soundrecorder`, `com.coloros.weather2` + `com.coloros.weather.service` | Karaoke / Kids space / Compass / Recorder / Weather | Opt, ask |
| `com.coloros.smartsidebar`, `com.coloros.floatassistant`, `com.coloros.focusmode` | Smart sidebar / Assistive ball / Focus mode | Opt |
| `com.oppo.operationManual`, `com.oppoex.afterservice` | Manual / After-sales service | Opt |
| `com.realme.movieshot`, `com.oplus.cast` | MovieShot / Screen cast | Opt |
| `com.oplus.melody` | Earbuds app | Opt, keep with Realme/Oppo/OnePlus earbuds |
| `com.coloros.backuprestore` | Clone Phone / backup | Opt, keep until migration is done |

## Huawei / Honor (EMUI, MagicOS)

| Package | What it is | Type |
|---|---|---|
| `com.huawei.hifolder` | Folder app suggestions | Ads |
| `com.huawei.intelligent` | Huawei Assistant (left panel) | Ads |
| `com.huawei.appmarket` | AppGallery | Opt; **keep on phones without Google services** |
| `com.huawei.himovie.overseas`, `com.huawei.music` | Video / Music | Ads/Dup |
| `com.huawei.hwid` | HMS Core / Huawei ID | **Keep** on phones without Google services |

## Motorola

| Package | What it is | Type |
|---|---|---|
| `com.motorola.help` | Moto Help | Opt |
| `com.motorola.gamemode` | Gametime | Opt |
| `com.motorola.dynamicvolume` | Dynamic volume | Opt |
| `com.motorola.moto` | Moto app (gestures, display). Ask: users rely on chop-chop torch and twist camera | Opt |

## Carriers and preloaded third parties (any brand)

Typical names: `com.tim.*`, `it.vodafone.*`, `com.vodafone.*`, `it.windtre.*`, `com.iliad.*`, `com.orange.*`, `com.tmobile.*`, `com.verizon.*`, `com.att.*`; `com.aura.oobe.*` / `com.ironsource.appcloud.*` (DT Ignite / AppCloud, silent installers: **Ads**), `com.dti.*`, `com.digitalturbine.*`, `com.amazon.*`, `com.booking`, `com.netflix.*`, `com.zhiliaoapp.musically` (TikTok), `com.einnovation.temu`, games (`com.king.*`, `com.gameloft.*`).

**Do not remove** carrier packages that provide VoLTE/VoWiFi, visual voicemail or eSIM (names containing `ims`, `volte`, `wfc`, `entitlement`, `esim`, `vvm`, `voicemail`) unless the user confirms they do not need them.
