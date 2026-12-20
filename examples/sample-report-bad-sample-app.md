# App Store review audit report

**Verdict: Not ready.** At least one item blocks the upload or is a near-certain rejection today.

- **Project:** `bad-sample-app` (native)
- **Audit date:** 2026-12-17 (rules last verified 2026-12-17)
- **Read from:** source files (pass --artifact with the archived .ipa or .xcarchive for build-level checks)
- **Info.plist:** BadSample/Info.plist · **deployment target:** 12.0 · **dependencies:** 6 · **source files:** 3

| Bucket | Findings |
|---|---|
| 🔴 Fix now | 23 |
| 🔵 Verify now | 7 |
| 🟠 Fix soon | 5 |
| 🟡 Plan for later | 0 |
| ⚪ Advisory | 2 |

> Automated pre-check, not an Apple review decision. *Confirmed* = seen in the build or config; *likely* = strong signal in source; *check* = needs a human or AI agent to confirm. Source-only results can't see what SDKs add at build time: run with `--artifact` on the archived app before you submit.

## 🔴 Fix now (blocks upload or is a likely rejection today)

### Users can create an account but there is no way to delete it in the app `ACCOUNT-DELETION`

- **Area:** Accounts · **Risk:** critical · **Certainty:** likely · guideline **5.1.1(v)** · deadline **2022-06-30**
- **Evidence:** `BadSample/AppDelegate.swift:30`, `BadSample/AppDelegate.swift:31`
- **Why:** Since June 30, 2022 apps that allow account creation must let users start account deletion in the app (5.1.1(v)); this is one of the most common rejections.
- **Fix:** Add 'Delete account' in settings that deletes the account and data (or starts it, with clear status); if you use Sign in with Apple, also revoke the token.
- **Source:** https://developer.apple.com/support/offering-account-deletion-in-your-app/

### Code that changes behaviour during review or switches on later `HIDDEN-FEATURES`

- **Area:** Content · **Risk:** critical · **Certainty:** check · guideline **2.5.19** · deadline **2026-10-16**
- **Evidence:** `BadSample/AppDelegate.swift:23`, `BadSample/AppDelegate.swift:27`
- **Why:** Hidden, dormant or undocumented features (including ones toggled after review) are banned (2.5.19, new in the Oct 16, 2026 guidelines; was 2.3.1) and can get the developer account terminated.
- **Fix:** Remove reviewer detection and date switches; describe any server-controlled feature in review notes.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.5.19

```
22:         manager.requestWhenInUseAuthorization()
23:         if isReviewer { hideCasino() }
24:         return true
```

### Missing NSLocationWhenInUseUsageDescription for location `PERM-MISSING-LOCATIONWHENINUSE`

- **Area:** Permissions · **Risk:** critical · **Certainty:** likely · guideline **5.1.1(i)**
- **Evidence:** `BadSample/AppDelegate.swift:21`, `BadSample/AppDelegate.swift:22`
- **Why:** iOS crashes the app the moment it asks for location without this key, and uploads that link the API get ITMS-90683.
- **Fix:** Add NSLocationWhenInUseUsageDescription to Info.plist with a sentence that says what the app does with it, e.g. 'Take a photo of your receipt to add it to an expense.'
- **Source:** https://developer.apple.com/app-store/review/guidelines/#5.1.1

```
20:         print(uptime)
21:         let manager = CLLocationManager()
22:         manager.requestWhenInUseAuthorization()
```

### No privacy manifest (PrivacyInfo.xcprivacy) in the app `PM-MISSING`

- **Area:** Privacy · **Risk:** critical · **Certainty:** likely · deadline **2024-05-01**
- **Evidence:** `BadSample/ScannerViewController.swift:16`, `BadSample/AppDelegate.swift:19`, `BadSample/AppDelegate.swift:17`
- **Why:** Since May 1, 2024 uploads that use required-reason APIs without declaring them get ITMS-91053; a manifest is also where you declare tracking and collected data.
- **Fix:** Add PrivacyInfo.xcprivacy to the app target and declare: File timestamp APIs (DDA9.1/C617.1), System boot time APIs (35F9.1/8FFB.1), User defaults APIs (CA92.1/1C8F.1).
- **Source:** https://developer.apple.com/documentation/bundleresources/privacy-manifest-files

```
15:         print(price, rate, android)
16:         let attrs = try? FileManager.default.attributesOfItem(atPath: "/tmp")
17:         print(attrs as Any)
```

### Deployment target iOS 12.0 is below the iOS 13 minimum `TARGET-BELOW-13`

- **Area:** Toolchain · **Risk:** critical · **Certainty:** confirmed · deadline **2026-09-09**
- **Evidence:** `BadSample.xcodeproj/project.pbxproj:6`
- **Why:** Since September 9, 2026 new uploads must target iOS 13 or later.
- **Fix:** Raise IPHONEOS_DEPLOYMENT_TARGET (and the Podfile `platform :ios`) to at least 15.0 so the April 2027 rule is covered too.
- **Source:** https://developer.apple.com/news/upcoming-requirements/

```
5: 			isa = XCBuildConfiguration;
6: 			buildSettings = {
7: 				CODE_SIGN_ENTITLEMENTS = BadSample/BadSample.entitlements;
```

### UIWebView is still referenced `UIWEBVIEW`

- **Area:** Content · **Risk:** critical · **Certainty:** likely
- **Evidence:** `BadSample/ScannerViewController.swift:7`
- **Why:** Uploads that contain UIWebView are rejected (ITMS-90809).
- **Fix:** Replace with WKWebView and update any SDK that still links UIWebView.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.5.1

```
6:     let session = AVCaptureSession()
7:     let old = UIWebView()
8:     override func viewDidLoad() {
```

### Ads/attribution SDKs or IDFA use without App Tracking Transparency `ATT-MISSING`

- **Area:** Privacy · **Risk:** high · **Certainty:** likely · guideline **5.1.2** · deadline **2021-04-26**
- **Evidence:** `Google-Mobile-Ads-SDK (Podfile)`
- **Why:** You must ask permission with AppTrackingTransparency before tracking or reading the IDFA (5.1.2); reviewers check the prompt appears if your privacy label says you track.
- **Fix:** Call ATTrackingManager.requestTrackingAuthorization before the ad/attribution SDK starts, and add NSUserTrackingUsageDescription; or configure the SDKs not to track.
- **Source:** https://developer.apple.com/app-store/user-privacy-and-data-use/

### Background mode 'audio' declared but nothing uses it `BG-UNUSED-AUDIO`

- **Area:** Functionality · **Risk:** high · **Certainty:** likely · guideline **2.5.4**
- **Evidence:** `BadSample/Info.plist`
- **Why:** App Review rejects background modes the app doesn't need (2.5.4); audio and location are checked by hand.
- **Fix:** Remove 'audio' from UIBackgroundModes, or describe the feature that needs it in review notes.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.5.4

### Background mode 'location' declared but nothing uses it `BG-UNUSED-LOCATION`

- **Area:** Functionality · **Risk:** high · **Certainty:** likely · guideline **2.5.4**
- **Evidence:** `BadSample/Info.plist`
- **Why:** App Review rejects background modes the app doesn't need (2.5.4); audio and location are checked by hand.
- **Fix:** Remove 'location' from UIBackgroundModes, or describe the feature that needs it in review notes.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.5.4

### In-app purchases without a Restore Purchases option `IAP-NO-RESTORE`

- **Area:** Payments · **Risk:** high · **Certainty:** likely · guideline **3.1.1**
- **Evidence:** `BadSample/PaywallView.swift:8`
- **Why:** Apps with non-consumables or subscriptions must offer a restore mechanism (3.1.1); reviewers look for the button.
- **Fix:** Add a visible 'Restore Purchases' button that calls AppStore.sync() / Purchases.restorePurchases().
- **Source:** https://developer.apple.com/app-store/review/guidelines/#3.1.1

```
7:             Text("Go Premium: unlock all scanner features")
8:             Button("Subscribe") { Task { _ = try? await Product.products(for: ["com.example.badsample.pro.monthly"]) } }
9:         }
```

### App Store icon has transparent pixels `ICON-ALPHA`

- **Area:** Assets · **Risk:** high · **Certainty:** confirmed
- **Evidence:** `BadSample/Assets.xcassets/AppIcon.appiconset/icon-1024.png`
- **Why:** Uploads are rejected when the 1024 px icon is transparent or has an alpha channel (ITMS-90717).
- **Fix:** Export the icon without alpha (flatten on a solid background).
- **Source:** https://developer.apple.com/app-store/submissions/

### CI pins an Xcode older than 26 `SDK-OLD-CI`

- **Area:** Toolchain · **Risk:** high · **Certainty:** likely · deadline **2026-04-28**
- **Evidence:** `.github/workflows/ios.yml:9`, `.github/workflows/ios.yml:5 (runner macos-14 ships Xcode 15/16 at most)`
- **Why:** Builds from Xcode 15 cannot be uploaded since April 28, 2026.
- **Fix:** Move the CI image / xcode-version to Xcode 26 or later.
- **Source:** https://developer.apple.com/news/upcoming-requirements/

```
8:         with:
9:           xcode-version: 15.4
```

### Secrets or signing files in the repository `SECRETS`

- **Area:** Security · **Risk:** high · **Certainty:** likely
- **Evidence:** `BadSample/AppDelegate.swift:12 secret value (starts clie...)`
- **Why:** Keys in the app can be extracted from the .ipa; keys in the repo leak with it.
- **Fix:** Move secrets to your server or CI secrets, rotate the exposed ones, and add the files to .gitignore.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#1.6

### Third-party login without Sign in with Apple (or another private option) `SIWA-MISSING`

- **Area:** Accounts · **Risk:** high · **Certainty:** likely · guideline **4.8**
- **Evidence:** `GoogleSignIn (Podfile)`, `BadSample/AppDelegate.swift:35`
- **Why:** If you offer Google/Facebook login, you must also offer a login that limits data to name and email, lets users hide their email and doesn't track them, such as Sign in with Apple (4.8).
- **Fix:** Add Sign in with Apple (capability + ASAuthorizationAppleIDButton), styled per the HIG.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#4.8

```
34:     func googleLogin() {
35:         GIDSignIn.sharedInstance.signIn(withPresenting: UIViewController()) { _, _ in }
36:     }
```

### Google test ad unit IDs in the app `ADS-TEST-IDS`

- **Area:** Functionality · **Risk:** medium · **Certainty:** likely
- **Evidence:** `BadSample/AppDelegate.swift:13`
- **Why:** Shipping test ad IDs means no revenue and shows 'Test Ad' banners to reviewers (2.1, 2.2).
- **Fix:** Use production IDs for release builds (by build configuration).
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.1

### App Transport Security is turned off (NSAllowsArbitraryLoads) `ATS-ARBITRARY`

- **Area:** Security · **Risk:** medium · **Certainty:** likely
- **Evidence:** `BadSample/Info.plist`
- **Why:** App Review asks for a justification; plain HTTP exposes user data (5.1.1, 1.6).
- **Fix:** Remove NSAllowsArbitraryLoads and add NSExceptionDomains only for the hosts that truly need HTTP.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#1.6

### HealthKit entitlement without HealthKit use `HEALTHKIT-UNUSED`

- **Area:** Functionality · **Risk:** medium · **Certainty:** likely
- **Evidence:** `BadSample/BadSample.entitlements`
- **Why:** Apps with the HealthKit capability must use it clearly in the app (2.5.1, 27.x).
- **Fix:** Remove the HealthKit capability or show the feature that uses it.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.5.1

### iPad build does not list all four orientations `IPAD-ORIENTATIONS`

- **Area:** Design · **Risk:** medium · **Certainty:** likely
- **Evidence:** `BadSample/Info.plist`
- **Why:** Upload fails with ITMS-90474 when an iPad app that supports multitasking does not support all orientations.
- **Fix:** Add all four orientations to UISupportedInterfaceOrientations~ipad, or set UIRequiresFullScreen if you truly can't.
- **Source:** https://developer.apple.com/app-store/submissions/

### Other companies' brand names in keywords (en-US) `META-KEYWORD-BRANDS-en-US`

- **Area:** Metadata · **Risk:** medium · **Certainty:** likely · guideline **2.3.7**
- **Evidence:** `fastlane/metadata/en-US/keywords.txt`
- **Why:** Using trademarks or competitor names in keywords is a metadata rejection (2.3.7, 5.2.1).
- **Fix:** Remove brand names you don't own.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.3.7

### name (en-US) is 66 characters; the limit is 30 `META-LENGTH-NAME-en-US`

- **Area:** Metadata · **Risk:** medium · **Certainty:** confirmed
- **Evidence:** `fastlane/metadata/en-US/name.txt`
- **Why:** App Store Connect refuses longer values.
- **Fix:** Shorten it.
- **Source:** https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information

### Privacy policy URL is missing or not https (en-US) `META-PRIVACY-URL-en-US`

- **Area:** Metadata · **Risk:** medium · **Certainty:** likely
- **Evidence:** `fastlane/metadata/en-US/privacy_url.txt`
- **Why:** A working privacy policy URL is required (5.1.1(i)).
- **Fix:** Set a public https URL.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#5.1.1

### Hard-coded prices on purchase screens `PRICE-HARDCODED`

- **Area:** Payments · **Risk:** medium · **Certainty:** likely
- **Evidence:** `BadSample/ScannerViewController.swift:12`
- **Why:** Prices differ by storefront; a hard-coded price can mislead users (3.1.2, 2.3).
- **Fix:** Show product.displayPrice from StoreKit instead.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#3.1.2

```
11:         label.text = "Lorem ipsum dolor sit amet - coming soon"
12:         let price = "$4.99/month"
13:         let rate = "Enjoying the app? Rate us 5 stars!"
```

### Podfile platform iOS 11.0 is below iOS 13 `TARGET-PODS-LOW`

- **Area:** Toolchain · **Risk:** medium · **Certainty:** likely
- **Evidence:** `Podfile:1`
- **Why:** Pods built for an older minimum can force warnings and old code paths, and many current SDKs refuse to install.
- **Fix:** Set `platform :ios, '15.0'` and add a post_install hook that sets IPHONEOS_DEPLOYMENT_TARGET for every pod.
- **Source:** https://developer.apple.com/news/upcoming-requirements/

## 🔵 Verify now (allowed only if done right; needs a human look)

### Development server address in app code `DEV-URL`

- **Area:** Functionality · **Risk:** medium · **Certainty:** check
- **Evidence:** `BadSample/AppDelegate.swift:11`
- **Why:** If a release build still points at localhost, ngrok or a LAN address, the reviewer sees a broken app (2.1).
- **Fix:** Make sure release builds read the production URL (build configuration or .xcconfig).
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.1

### Third-party payment SDK in an app that sells digital features `PAY-EXTERNAL`

- **Area:** Payments · **Risk:** medium · **Certainty:** check · guideline **3.1.1**
- **Evidence:** `Stripe (Podfile)`
- **Why:** Digital content and features must use In-App Purchase (3.1.1); card payments are only for physical goods and services used outside the app (3.1.3(e)) or under the US / EU / storefront entitlements.
- **Fix:** Use IAP for unlocks and subscriptions; keep Stripe/PayPal only for physical goods or real-world services.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#3.1.1

### NSCameraUsageDescription text is too vague: "Needs camera access" `PERM-VAGUE-CAMERA`

- **Area:** Permissions · **Risk:** medium · **Certainty:** check · guideline **5.1.1(i)**
- **Evidence:** `BadSample/Info.plist`
- **Why:** App Review rejects purpose strings that don't explain the specific use (5.1.1(i), one of the most common rejections).
- **Fix:** Say what feature uses it and why, in the app's language(s): 'Use your location to show stores near you.'
- **Source:** https://developer.apple.com/app-store/review/guidelines/#5.1.1

### Placeholder or unfinished text in the app `PLACEHOLDER`

- **Area:** Content · **Risk:** medium · **Certainty:** check · guideline **2.1**
- **Evidence:** `BadSample/ScannerViewController.swift:11`
- **Why:** Apps with placeholder content or 'coming soon' features are rejected as incomplete (2.1, 2.2).
- **Fix:** Remove or finish those screens before submitting.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.1

```
10:         let label = UILabel()
11:         label.text = "Lorem ipsum dolor sit amet - coming soon"
12:         let price = "$4.99/month"
```

### No privacy policy link found in the app `PRIVACY-LINK`

- **Area:** Privacy · **Risk:** medium · **Certainty:** check · guideline **5.1.1(i)**
- **Evidence:** `BadSample/AppDelegate.swift:30`
- **Why:** Apps must link to their privacy policy both in App Store Connect and inside the app (5.1.1(i)).
- **Fix:** Add a Privacy Policy link in settings and on sign-up.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#5.1.1

### Custom rating prompt `RATING-CUSTOM`

- **Area:** Design · **Risk:** medium · **Certainty:** check
- **Evidence:** `BadSample/ScannerViewController.swift:13`
- **Why:** Apps must use Apple's review API for in-app rating prompts (5.6.1); custom 'rate us' gates are rejected.
- **Fix:** Use requestReview(); a plain link to the App Store page in settings is fine.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#5.6.1

```
12:         let price = "$4.99/month"
13:         let rate = "Enjoying the app? Rate us 5 stars!"
14:         let android = "Also available on Google Play"
```

### 3 dependencies are on Apple's privacy-impacting SDK list `SDK-LISTED`

- **Area:** Privacy · **Risk:** medium · **Certainty:** check
- **Evidence:** `GoogleSignIn  (Podfile)`, `AFNetworking  (Podfile)`, `FirebaseAuth 10.0.0 (Podfile.lock)`
- **Why:** Each listed SDK must ship a privacy manifest (and a signature if binary); old versions don't, and the upload fails with ITMS-91061.
- **Fix:** Make sure each is at a version from 2024 or later that includes PrivacyInfo.xcprivacy; scan the built .ipa with --artifact to confirm.
- **Source:** https://developer.apple.com/support/third-party-SDK-requirements/

## 🟠 Fix soon (deadline within the next 180 days)

### App still uses the old app-delegate-only life cycle (no UIScene) `UISCENE`

- **Area:** Toolchain · **Risk:** critical · **Certainty:** likely · deadline **2027-04-01**
- **Evidence:** `BadSample/AppDelegate.swift:7`
- **Why:** Apple TN3187: once you build with the SDK after iOS 26, a UIKit app without UIApplicationSceneManifest will not launch. That SDK is required for uploads from April 2027.
- **Fix:** Add a scene delegate and UIApplicationSceneManifest to Info.plist, move window set-up from application(_:didFinishLaunching...) into scene(_:willConnectTo:options:), and move open-URL / state handling to the scene callbacks.
- **Source:** https://developer.apple.com/documentation/technotes/tn3187-migrating-to-the-uikit-scene-based-life-cycle

```
6: 
7: @main
8: class AppDelegate: UIResponder, UIApplicationDelegate {
```

### No launch screen configured `LAUNCH-SCREEN`

- **Area:** Toolchain · **Risk:** high · **Certainty:** likely · deadline **2027-04-01**
- **Evidence:** `BadSample/Info.plist`
- **Why:** Apps built with the iOS 27 SDK must have a launch screen (ITMS-90870); without one, older SDK builds also run letterboxed on new screen sizes.
- **Fix:** Add a LaunchScreen.storyboard and set UILaunchStoryboardName, or add a UILaunchScreen dictionary to Info.plist.
- **Source:** https://developer.apple.com/app-store/submissions/

### Plan the move to Xcode 27 and the iOS 27 SDK `SDK-27`

- **Area:** Toolchain · **Risk:** high · **Certainty:** check · deadline **2027-04-01**
- **Evidence:** `.github/workflows/ios.yml:9`, `.github/workflows/ios.yml:5 (runner macos-14 ships Xcode 15/16 at most)`
- **Why:** Apple says uploads must be built with the iOS & iPadOS 27 SDK starting April 2027. Building with it also turns on the UIScene, launch screen and Liquid Glass changes listed in this report.
- **Fix:** Budget time to build and test on Xcode 27 before April 2027; update CI images at the same time.
- **Source:** https://developer.apple.com/app-store/submissions/

```
8:         with:
9:           xcode-version: 15.4
```

### Deployment target iOS 12.0 will be too low from April 2027 `TARGET-BELOW-15`

- **Area:** Toolchain · **Risk:** high · **Certainty:** confirmed · deadline **2027-04-01**
- **Evidence:** `BadSample.xcodeproj/project.pbxproj:6`
- **Why:** Apple announced that from April 2027 iOS and iPadOS apps must target iOS 15 or later.
- **Fix:** Raise the deployment target to 15.0 or later in every place it is set (target build settings, xcconfig, Podfile, Package.swift, Expo build properties, Unity Player Settings), then retest on the oldest supported device.
- **Source:** https://developer.apple.com/app-store/submissions/

```
5: 			isa = XCBuildConfiguration;
6: 			buildSettings = {
7: 				CODE_SIGN_ENTITLEMENTS = BadSample/BadSample.entitlements;
```

### App opts out of the new design with UIDesignRequiresCompatibility `LIQUID-GLASS-OPTOUT`

- **Area:** Design · **Risk:** medium · **Certainty:** confirmed · deadline **2027-04-01**
- **Evidence:** `BadSample/Info.plist`
- **Why:** The opt-out is ignored once you build with the iOS 27 SDK, so the app will get Liquid Glass styling anyway.
- **Fix:** Test every screen with the new design now (remove the key in a branch) and fix custom bars, tab bars and contrast issues.
- **Source:** https://developer.apple.com/documentation/bundleresources/information-property-list/uidesignrequirescompatibility

## ⚪ Advisory (good practice, low risk)

### Risky words in name (en-US) `META-WORDS-NAME-en-US`

- **Area:** Metadata · **Risk:** low · **Certainty:** check · guideline **2.3.7**
- **Evidence:** `fastlane/metadata/en-US/name.txt`
- **Why:** Other platform names, rankings or 'free' claims in metadata are rejected (2.3.7, 2.3.10).
- **Fix:** Remove them.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.3.7

### Mentions of other mobile platforms `OTHER-PLATFORMS`

- **Area:** Content · **Risk:** low · **Certainty:** check · guideline **2.3.10**
- **Evidence:** `BadSample/ScannerViewController.swift:14`
- **Why:** Don't mention other mobile platforms in the app or metadata unless the feature is about cross-platform use (2.3.10).
- **Fix:** Hide Android/Play wording on iOS builds.
- **Source:** https://developer.apple.com/app-store/review/guidelines/#2.3.10

```
13:         let rate = "Enjoying the app? Rate us 5 stars!"
14:         let android = "Also available on Google Play"
15:         print(price, rate, android)
```

## App Store Connect answers this code implies

- [ ] Export compliance: App Store Connect will ask about encryption on every build unless Info.plist sets ITSAppUsesNonExemptEncryption.
- [ ] App Privacy: Health data collected; Health data may not be used for ads or sold (5.1.3).
- [ ] App Store Connect: create every product ID the code uses, attach them to this version, and sign the Paid Apps agreement.
- [ ] App Privacy: answer 'Used to Track You' for data your ads/attribution SDKs share (Google-Mobile-Ads-SDK).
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
