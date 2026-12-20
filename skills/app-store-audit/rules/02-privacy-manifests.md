# 02 · Privacy manifests and required-reason APIs

Sources: https://developer.apple.com/documentation/bundleresources/privacy-manifest-files · https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api · https://developer.apple.com/support/third-party-SDK-requirements/

## What Apple requires
- Since 2024-05-01, uploads that use a **required-reason API** without declaring it in `PrivacyInfo.xcprivacy` (`NSPrivacyAccessedAPITypes`) are refused with ITMS-91053. The categories are file timestamps, system boot time, disk space, active keyboards and `UserDefaults`. Each needs an approved reason code (the scanner checks codes against `data/apple_lists.json`).
- SDKs on Apple's **list of commonly used third-party SDKs** must ship their own privacy manifest and, when distributed as a binary, a signature (ITMS-91061 / ITMS-91065). Updating the SDK is usually the fix.
- If `NSPrivacyTracking` is true, `NSPrivacyTrackingDomains` must list the domains used for tracking; those domains are blocked until the user allows tracking via ATT.
- `NSPrivacyCollectedDataTypes` should match the App Privacy answers in App Store Connect.

## Confirm
- `PM-UNDECLARED-<CATEGORY>`: open the evidence line. File-timestamp hits on your own model properties (for example a SwiftData `creationDate` field) are not API calls; dismiss them. `UserDefaults` used only by your own app is reason `CA92.1`.
- `PM-MISSING` with Flutter or React Native: plugins such as `shared_preferences` or `@react-native-async-storage/async-storage` use `UserDefaults` from native code you don't see. Run with `--artifact` to read every bundled framework's manifest.
- `PM-NOT-IN-TARGET`: the file exists but isn't in the app target's *Copy Bundle Resources*, so it never ships. Check the target membership in Xcode.
- `SDK-NO-MANIFEST` from `--artifact` is confirmed for that framework; from source it is likely (the pod/package version is older than the one that added a manifest).

## Fix
Add `PrivacyInfo.xcprivacy` to the app target (File > New > App Privacy) with one entry per category, for example:

```xml
<key>NSPrivacyAccessedAPITypes</key>
<array>
  <dict>
    <key>NSPrivacyAccessedAPIType</key><string>NSPrivacyAccessedAPICategoryUserDefaults</string>
    <key>NSPrivacyAccessedAPITypeReasons</key><array><string>CA92.1</string></array>
  </dict>
</array>
```

Expo: put the same data under `expo.ios.privacyManifests` in `app.json`. Flutter: add the file under `ios/Runner/` and to the Runner target. Update listed SDKs to versions that ship manifests and signatures.
