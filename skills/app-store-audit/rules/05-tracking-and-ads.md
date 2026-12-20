# 05 · Tracking and ads

Sources: https://developer.apple.com/app-store/user-privacy-and-data-use/ · guideline 5.1.2 at https://developer.apple.com/app-store/review/guidelines/

## What Apple requires
- **Tracking** means linking data from your app with data from other companies' apps or sites for ads or measurement, or sharing it with data brokers. It needs App Tracking Transparency permission (`ATTrackingManager.requestTrackingAuthorization`) and `NSUserTrackingUsageDescription`.
- Don't gate features or rewards on allowing tracking, and don't show a custom screen that pushes the user to allow it (5.1.2).
- Ads SDKs (AdMob, Meta Audience Network, AppLovin…) and attribution SDKs (AppsFlyer, Adjust, Branch…) usually count as tracking unless configured otherwise.
- Ads in extensions (widgets, keyboards, notifications) aren't allowed (`EXT-ADS`).
- Test ad unit ids in Release show test ads or no ads; they're a sign of an unfinished build (`ADS-TEST-IDS`).

## Confirm
- `ATT-MISSING`: an ads or attribution SDK is present but no ATT call or usage string. Check whether the SDK is configured without IDFA (for example AdMob with limited ads only). If so, the App Privacy answers must still say what is collected.
- `ATT-GATE`: read the screen around the ATT prompt; a pre-prompt that explains is fine, one that blocks the app until "Allow" is not.

## Fix
Request ATT after the first launch screens and before the SDKs start; start ads SDKs only after the answer; set `NSPrivacyTracking` and tracking domains in the privacy manifest; answer "Used to track you" in the App Privacy section.


Screens: to check a screenshot or design of an ad screen, see [13-screens-paywalls-ads.md](13-screens-paywalls-ads.md).
