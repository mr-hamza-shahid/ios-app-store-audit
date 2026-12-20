# 03 · Permissions, background modes and entitlements

Sources: guideline 5.1.1 (data collection and storage), 2.5.4 (background modes), 2.5.1 (public APIs) at https://developer.apple.com/app-store/review/guidelines/

## What Apple requires
- Every protected resource needs its **purpose string** in Info.plist (`NSCameraUsageDescription` and so on). A missing one crashes the app and blocks upload (ITMS-90683); a vague one ("needs camera access") is a common 5.1.1 rejection. The text must say what the app does with the data, in the user's language, with an example where it helps.
- Ask only for what a feature needs, at the moment it is needed. `PERM-LOCATION-ALWAYS` without a feature that needs background location, or `PERM-PHOTOS-NOT-NEEDED` when `PHPickerViewController` would do, are rejection reasons.
- **Background modes** (`UIBackgroundModes`) must be used for their purpose: `audio` for audible playback, `location` for continuous location features, `voip` for VoIP calls. Unused modes are rejected under 2.5.4.
- **Entitlements** (HealthKit, push, VPN, CarPlay, critical alerts…) must match features. HealthKit apps need a visible health feature and a privacy policy.
- `LSApplicationQueriesSchemes` is for apps you open, not for fingerprinting which apps are installed.

## Confirm
- `PERM-MISSING-*`: the scanner saw the API in code (for example `CLLocationManager`, `AVCaptureDevice`) but no key. Check that the code is in the app target and not a test or a disabled plugin.
- Flutter `permission_handler`: only the permissions enabled by `PERMISSION_*=1` macros in the Podfile are compiled in; `FLUTTER-PERMISSION-MACROS` tells you when none are set.
- Expo: `PERM-EXPO-DEFAULT-*` means the plugin's default English string will ship. Set the plugin's own option (for example `cameraPermission`) in `app.json`.
- `BG-UNUSED-*`: search for the feature that needs the mode. Remote-notification and fetch are lower risk; audio, location and voip are checked closely by reviewers.

## Fix
Write purpose strings as "<App> uses your <thing> to <feature>, for example <example>." Localise them in `InfoPlist.strings`. Remove unused modes and entitlements from the target and from the provisioning profile's capabilities.
