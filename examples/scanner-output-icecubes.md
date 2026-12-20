# App Store review audit report

**Verdict: Not ready.** At least one item blocks the upload or is a near-certain rejection today.

- **Project:** `Dimillian_IceCubesApp` (native)
- **Audit date:** 2026-12-17 (rules last verified 2026-12-17)
- **Read from:** source files (pass --artifact with the archived .ipa or .xcarchive for build-level checks)
- **Info.plist:** IceCubesApp/Info.plist · **deployment target:** 18.5 · **dependencies:** 18 · **source files:** 408

| Bucket | Findings |
|---|---|
| 🔴 Fix now | 1 |
| 🔵 Verify now | 4 |
| 🟠 Fix soon | 1 |
| 🟡 Plan for later | 0 |
| ⚪ Advisory | 0 |

> Automated pre-check, not an Apple review decision. *Confirmed* = seen in the build or config; *likely* = strong signal in source; *check* = needs a human or AI agent to confirm. Source-only results can't see what SDKs add at build time: run with `--artifact` on the archived app before you submit.

## 🔴 Fix now (blocks upload or is a likely rejection today)

### No privacy manifest (PrivacyInfo.xcprivacy) in the app `PM-MISSING`

- **Area:** Privacy · **Risk:** critical · **Certainty:** likely · deadline **2024-05-01**
- **Evidence:** `IceCubesApp/App/Main/IceCubesApp.swift:45`, `Packages/Timeline/Sources/Timeline/actors/TimelineCache.swift:86`
- **Why:** Since May 1, 2024 uploads that use required-reason APIs without declaring them get ITMS-91053; a manifest is also where you declare tracking and collected data.
- **Fix:** Add PrivacyInfo.xcprivacy to the app target and declare: User defaults APIs (CA92.1/1C8F.1).
- **Source:** https://developer.apple.com/documentation/bundleresources/privacy-manifest-files

```
44:     #if DEBUG
45:       UserDefaults.standard.register(defaults: [
46:         "com.apple.SwiftUI.GraphReuseLogging": true, // Enable "GraphReuseLogging" by default. The log can be found via - subsystem: "com.apple.SwiftUI" categor
```

## 🔵 Verify now (allowed only if done right; needs a human look)

### Age-range rules in some US states, Brazil, Australia and Singapore `AGE-ASSURANCE`

- **Area:** Compliance · **Risk:** medium · **Certainty:** check · deadline **2026-06-04**
- **Evidence:** `adult/social features found in UI text`
- **Why:** Texas (from June 4, 2026), Utah and Louisiana laws require apps to use Apple's Declared Age Range API, get parental consent for minors through PermissionKit for significant updates, and handle consent being withdrawn. Apple also blocks 18+ downloads for unverified users in Australia, Brazil and Singapore.
- **Fix:** Check with counsel whether the laws apply to you; if so, call the Declared Age Range API, gate adult features on its answer, and listen for consent-revocation server notifications.
- **Source:** https://developer.apple.com/news/?id=sg176nne

### Placeholder or unfinished text in the app `PLACEHOLDER`

- **Area:** Content · **Risk:** medium · **Certainty:** check · guideline **2.1**
- **Evidence:** `IceCubesAppWidgetsExtension/AccountWidget/AccountWidgetConfiguration.swift:15`, `IceCubesAppWidgetsExtension/LatestPostsWidget/LatestPostsWidgetConfiguration.swift:18`, `IceCubesAppWidgetsExtension/HashtagPostsWidget/HashtagPostsWidgetConfiguration.swift:18`, `IceCubesAppWidgetsExtension/MentionWidget/MentionWidgetConfiguration.swift:15`
- **Why:** Apps with placeholder content or 'coming soon' features are rejected as incomplete (2.1, 2.2).
- **Fix:** Remove or finish those screens before submitting.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.1

```
14:     let intent = AccountWidgetConfiguration()
15:     intent.account = .init(account: .init(server: "Test", accountName: "Test account"))
16:     return intent
```

### Subscription screen may lack Terms of Use and Privacy Policy links `SUB-LINKS`

- **Area:** Payments · **Risk:** medium · **Certainty:** check · guideline **3.1.2**
- **Evidence:** `IceCubesApp/App/Tabs/Settings/SupportAppView.swift:112`, `IceCubesApp/App/Tabs/Settings/SupportAppView.swift:124`
- **Why:** Auto-renewing subscriptions must show title, length, price and working links to Terms of Use (EULA) and the privacy policy in the app, and the EULA link in the App Store description (3.1.2(c)).
- **Fix:** Add both links on the paywall; put the Terms link (or Apple's standard EULA) in the description.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#3.1.2

```
111:       do {
112:         let result = try await Purchases.shared.purchase(product: product)
113:         if !result.userCancelled {
```

### User content without terms users agree to `UGC-SAFETY`

- **Area:** Safety · **Risk:** medium · **Certainty:** check · guideline **1.2**
- **Evidence:** `Packages/Env/Sources/Env/StreamWatcher.swift:69`, `Packages/Env/Sources/Env/StreamWatcher.swift:78`
- **Why:** Apps with user-generated content need a filter, a way to report content, a way to block abusive users, published contact info and terms that forbid objectionable content (1.2); missing ones are a standard rejection.
- **Fix:** Add report and block actions on every post/profile/message, require agreeing to terms, and act on reports within 24 hours.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#1.2

```
68:     for stream in streams {
69:       sendMessage(message: StreamMessage(type: "subscribe", stream: stream.rawValue))
70:     }
```

## 🟠 Fix soon (deadline within the next 180 days)

### Plan the move to Xcode 27 and the iOS 27 SDK `SDK-27`

- **Area:** Toolchain · **Risk:** high · **Certainty:** check · deadline **2027-04-01**
- **Evidence:** `no Xcode pin found in CI files`
- **Why:** Apple says uploads must be built with the iOS & iPadOS 27 SDK starting April 2027. Building with it also turns on the UIScene, launch screen and Liquid Glass changes listed in this report.
- **Fix:** Budget time to build and test on Xcode 27 before April 2027; update CI images at the same time.
- **Source:** https://developer.apple.com/app-store/submissions/

## App Store Connect answers this code implies

- [ ] App Store Connect: create every product ID the code uses, attach them to this version, and sign the Paid Apps agreement.
- [ ] Age rating: answer the user-generated content and messaging questions (13+/16+/18+), and mark the social media capability if users can post or message.
- [ ] Age rating: the questionnaire with the 13+/16+/18+ questions must be answered (required since January 31, 2026).

## App Store Connect checks the code can't show

- [ ] Age rating questionnaire answered with the new 13+, 16+ and 18+ questions, including social media capabilities (https://developer.apple.com/news/upcoming-requirements/)
- [ ] App Privacy answers match what the app and every SDK collect, and whether data is linked or used for tracking (https://developer.apple.com/app-store/app-privacy-details/)
- [ ] Privacy policy URL set in App Store Connect and reachable from inside the app (https://developer.apple.com/app-store/review/guidelines/#5.1.1)
- [ ] EU trader status provided and verified (if you distribute in the EU) (https://developer.apple.com/help/app-store-connect/manage-compliance-information/manage-european-union-digital-services-act-trader-requirements)
- [ ] Export compliance answered (or ITSAppUsesNonExemptEncryption set in Info.plist) (https://developer.apple.com/documentation/security/complying-with-encryption-export-regulations)
- [ ] App Review notes: demo account that works, backend live, non-obvious features and new features described specifically (2.1, 2.3.1(a)) (https://developer.apple.com/app-store/review/guidelines/#2.1)
- [ ] In-app purchases and subscriptions created, 'Ready to Submit', attached to this version, Paid Apps agreement active (https://developer.apple.com/app-store/review/guidelines/#2.1)
- [ ] Accessibility Nutrition Labels filled in (optional, shown on the product page) (https://developer.apple.com/help/app-store-connect/manage-app-accessibility/overview-of-accessibility-nutrition-labels/)

Guidelines: https://developer.apple.com/app-store/review/guidelines/ · Upcoming requirements: https://developer.apple.com/news/upcoming-requirements/
