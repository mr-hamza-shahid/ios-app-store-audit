# 12 · Framework notes

## Flutter
- Native settings live in `ios/Runner/Info.plist`, `ios/Runner.xcodeproj` and `ios/Podfile`. `pubspec.lock` lists the plugins; many add privacy manifests and native code you don't see in Dart.
- `permission_handler` only compiles permissions enabled with `PERMISSION_*=1` in the Podfile's `post_install` (`FLUTTER-PERMISSION-MACROS`).
- Raise the Podfile platform with the deployment target.

## React Native
- Native project in `ios/`; `Podfile.lock` lists native modules. `@react-native-async-storage/async-storage` and other modules use `UserDefaults` or file timestamps: run `--artifact` to read their manifests.
- CodePush-style updates: allowed for bug fixes only (2.5.2, 4.7).

## Expo
- Managed projects have no `ios/` folder; the scanner reads `app.json` / `app.config.*`: `ios.infoPlist`, `ios.entitlements`, `ios.privacyManifests`, plugins and `expo-build-properties`.
- Plugins ship default English purpose strings; set each plugin's permission option (`PERM-EXPO-DEFAULT-*`).
- Scene support comes from the Expo SDK version (`UISCENE-EXPO`); check Expo's release notes for the SDK that adds it.
- `expo-updates`: keep updates to fixes (`HOT-UPDATE`).

## Capacitor and Cordova
- `capacitor.config.*` `server.url` and `server.cleartext` are for development only (`ATS-CAP-CLEARTEXT`). Cordova `config.xml` `deployment-target` and `edit-config` set Info.plist values.
- Wrappers need native value beyond the website (`WEB-WRAPPER`).

## Unity
- `ProjectSettings/ProjectSettings.asset` holds the target iOS version, camera/location/microphone usage descriptions and the bundle id. Unity's iOS export adds its own privacy manifest; third-party Unity SDKs (ads, analytics) need theirs.
- Audit the exported Xcode project too, or the built `.ipa` with `--artifact`.
