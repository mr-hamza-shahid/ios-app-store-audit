# 01 · Toolchain, minimum iOS and app life cycle

Sources: https://developer.apple.com/news/upcoming-requirements/ · https://developer.apple.com/app-store/submissions/ · https://developer.apple.com/documentation/technotes/tn3187-migrating-to-the-uikit-scene-based-life-cycle

## What Apple requires
- **Build SDK.** Uploads must be built with the Xcode and SDK version Apple names in Upcoming Requirements (`sdk_26`, then `sdk_27` in `data/deadlines.json`). An upload built with an older SDK is refused by App Store Connect, not by a reviewer.
- **Minimum iOS.** Apple has announced a minimum deployment target for new uploads (`min_target_13`, then `min_target_15`). Pods and packages with a lower `IPHONEOS_DEPLOYMENT_TARGET` usually still build, but Xcode warns and some SDKs drop support.
- **Scenes.** TN3187: once apps are built with the SDK after iOS 26, UIKit apps must adopt the scene-based life cycle (`UIApplicationSceneManifest`, a `UISceneDelegate`). SwiftUI apps using `@main struct …: App` already do.
- **Launch screen.** Apps need a launch storyboard (`UILaunchStoryboardName`) or `UILaunchScreen` dictionary; static launch images are not accepted (upload error ITMS-90870 has been reported for this; check the email's exact wording).
- **Compatibility mode.** `UIDesignRequiresCompatibility` (opting out of the new design) is ignored when built with the iOS 27 SDK, so plan the Liquid Glass update now.
- **iPad.** If the app runs on iPad (`TARGETED_DEVICE_FAMILY` includes 2) and supports multitasking, it must support all four orientations, or set `UIRequiresFullScreen` (ITMS-90474). iPhone-only apps still run on iPad in compatibility mode and are reviewed there too (guideline 2.4.1).

## Confirm
- `SDK-OLD-BUILD` / `TARGET-BELOW-*` from `--artifact` are **confirmed**: they come from the Mach-O `LC_BUILD_VERSION` of the built app.
- From source, the deployment target comes from the app target's build settings, `Podfile` platform, `.xcconfig`, `app.json` / `expo-build-properties`, Capacitor/Cordova config or Unity `ProjectSettings.asset`. Check which configuration is used for Release.
- `SDK-OLD-CI` reads Xcode pins in CI files (`xcode-version`, `DEVELOPER_DIR`, `xcversion`, macOS runner images). If the team archives locally, ask which Xcode they use.
- `UISCENE`: dismiss if the app is SwiftUI-only, or if the scene manifest is generated (`INFOPLIST_KEY_UIApplicationSceneManifest_Generation = YES`).

## Fix
- Raise `IPHONEOS_DEPLOYMENT_TARGET` in the app target and the Podfile (`platform :ios, '15.0'`), then add a `post_install` hook that raises pods below it.
- Scene migration: add `UIApplicationSceneManifest` with a `UIWindowSceneSessionRoleApplication` configuration, move window setup into `scene(_:willConnectTo:options:)`, and move `applicationDidBecomeActive`-style code to the scene delegate.
- Remove `UIDesignRequiresCompatibility` once the UI has been checked on iOS 26/27.

## Built-app checks (`--artifact`)
`BUILD-SIMULATOR` (simulator slice), `BUILD-ARCH` (no arm64), `BUILD-DEBUG-SIGNED` (development profile or `get-task-allow`), `BUILD-APS-DEV` (development push environment), `BUILD-ADHOC` (ad hoc profile), `BUILD-DEV-FILES` (`.swiftmodule`, headers, `.dSYM`, test bundles inside the app), `BUILD-PRIVATE-FRAMEWORK` (links a private framework). Archive with the App Store distribution method to clear most of these.
