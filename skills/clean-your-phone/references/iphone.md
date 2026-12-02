# iPhone

iOS has no ADB: system services cannot be removed and there is much less preinstalled junk. Run phases 1, 2 and 8 as usual and replace phases 3 to 7 with this guided, manual review. **Never suggest a jailbreak.**

## A. Apps

List the Apple apps that can be deleted from the Home Screen (long press → Remove App → Delete App), with the same Remove / Keep / Ask table: Stocks, Podcasts, TV, Music, Books, Freeform, Tips, Home, Maps, Weather, Compass, Measure, Magnifier, Translate, Voice Memos, Journal, Contacts (the data stays), Clips, iMovie, GarageBand, Pages, Numbers, Keynote, Find My (**keep**), Wallet (keep for Apple Pay).

Cannot be deleted: Phone, Messages, Safari, Photos, Camera, Settings, App Store, Health. They can be hidden in the App Library.

## B. Privacy and ads (go through with the user)

| Setting | Path | Suggested |
|---|---|---|
| App tracking | Privacy & Security → Tracking | "Allow Apps to Request to Track" off |
| Apple ads | Privacy & Security → Apple Advertising | Personalised Ads off |
| Analytics | Privacy & Security → Analytics & Improvements | All off |
| Location | Privacy & Security → Location Services | Review each app; System Services → Significant Locations off, analytics items off |
| Siri | Settings → Siri | Suggestions and "Learn from this app" off for apps not used |
| Safety Check | Privacy & Security → Safety Check | Run it: reviews sharing with people and apps |
| Permissions | Privacy & Security → Photos / Contacts / Microphone / Camera | Remove access nobody can justify |

## C. Security

- Settings → General → **VPN & Device Management**: an unknown profile is a red flag (it can install certificates or control the phone). Ask, then remove.
- Settings → General → About → Certificate Trust Settings: unknown trusted certificates = red flag.
- Settings → [name] → devices list: remove devices the user does not recognise.
- Software Update: install the latest iOS.
- Default browser and mail app: Settings → [app] → Default Browser App / Default Mail App.

## D. Advanced (only on request)

Apple Configurator on a Mac can put the iPhone in supervised mode and apply restrictions (hide system apps, block the App Store). It **erases the phone** when enabled: explain this before even considering it.
