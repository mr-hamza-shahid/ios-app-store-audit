# Rules map

Each file explains what Apple requires, how to confirm a finding, how to fix it and where the rule is written. Start from a finding's id or area.

| File | Areas | Finding ids |
|---|---|---|
| [01-toolchain-and-os.md](01-toolchain-and-os.md) | Xcode and SDK, minimum iOS, scenes, launch screen, iPad, Liquid Glass, built-app checks | `SDK-*`, `TARGET-*`, `UISCENE*`, `LAUNCH-SCREEN`, `LIQUID-GLASS-OPTOUT`, `IPAD-*`, `BUILD-*` |
| [02-privacy-manifests.md](02-privacy-manifests.md) | `PrivacyInfo.xcprivacy`, required-reason APIs, listed SDKs | `PM-*`, `SDK-NO-MANIFEST`, `SDK-LISTED`, `SDK-VENDORED-NO-MANIFEST`, `BUILD-FW-REASON-*` |
| [03-permissions-and-capabilities.md](03-permissions-and-capabilities.md) | Purpose strings, background modes, entitlements | `PERM-*`, `FLUTTER-PERMISSION-MACROS`, `BG-*`, `HEALTHKIT-UNUSED`, `PUSH-NO-ENTITLEMENT`, `QUERY-SCHEMES` |
| [04-network-security-export.md](04-network-security-export.md) | ATS, dev URLs, secrets, encryption export | `ATS-*`, `DEV-URL`, `HTTP-URL`, `SECRETS`, `EXPORT-*` |
| [05-tracking-and-ads.md](05-tracking-and-ads.md) | App Tracking Transparency, ads SDKs | `ATT-*`, `ADS-TEST-IDS`, `EXT-ADS`, `PM-TRACKING-*` |
| [06-accounts-and-sign-in.md](06-accounts-and-sign-in.md) | Account deletion, Sign in with Apple, login walls, privacy policy | `ACCOUNT-DELETION`, `SIWA-*`, `LOGIN-WALL`, `PRIVACY-LINK` |
| [07-payments.md](07-payments.md) | In-App Purchase, subscriptions, external payments, crypto, loans | `IAP-NO-RESTORE`, `SUB-LINKS`, `PAY-*`, `PRICE-HARDCODED`, `RATING-CUSTOM`, `CRYPTO`, `LOANS` |
| [08-content-ugc-ai.md](08-content-ugc-ai.md) | User content, chat, AI features, VPN, sensitive categories | `UGC-*`, `AI-*`, `VPN` |
| [09-completeness-and-honesty.md](09-completeness-and-honesty.md) | Placeholders, hidden features, code downloads, private APIs, web wrappers | `PLACEHOLDER`, `BETA-TEXT`, `HIDDEN-FEATURES`, `OTHER-PLATFORMS`, `APPLE-ENDORSEMENT`, `DYNAMIC-CODE`, `HOT-UPDATE`, `PRIVATE-API`, `UIWEBVIEW`, `WEB-WRAPPER*` |
| [10-age-and-kids.md](10-age-and-kids.md) | Age rating answers, age-range laws, Kids category | `AGE-ASSURANCE` |
| [11-metadata-and-app-store-connect.md](11-metadata-and-app-store-connect.md) | Name, keywords, icon, privacy label, review notes, DSA, accessibility labels | `META-*`, `ICON-*` |
| [12-framework-notes.md](12-framework-notes.md) | Flutter, React Native, Expo, Capacitor, Cordova, Unity | framework-specific notes |
| [13-screens-paywalls-ads.md](13-screens-paywalls-ads.md) | Screenshot and design review: paywalls, in-app purchase screens, ads, permission pre-prompts | `PW-*`, `AD-*` (screen checks), `PP-*` |
| [rejection-playbook.md](rejection-playbook.md) | Diagnose a pasted rejection or ITMS email | — |

Dates live in `../data/deadlines.json`, never in these files, so there is one place to update. Guideline numbers refer to the App Review Guidelines at https://developer.apple.com/app-store/review/guidelines/ (last updated by Apple on 2026-10-16 when this was written).
