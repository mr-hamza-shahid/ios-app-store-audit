# 09 · Completeness, honesty and code you ship

Sources: guidelines 2.1, 2.2, 2.3, 2.5.2, 2.5.19, 4.2, 4.7 at https://developer.apple.com/app-store/review/guidelines/

## What Apple requires
- **Complete apps (2.1).** No placeholder text, "coming soon" features, broken links or test accounts in the UI. Betas belong in TestFlight (2.2).
- **No hidden or dormant features (2.3.1, 2.5.19).** Code that behaves differently for reviewers, or switches features on after a date or a server flag, is treated as hiding functionality. Remote config is fine for tuning; not for unreviewed features.
- **Other platforms (2.3.10).** Don't mention Android or Google Play in the app or metadata unless the feature is cross-platform by nature.
- **Apple endorsement.** Don't suggest Apple endorses the app or use Apple trademarks incorrectly.
- **Downloaded code (2.5.2).** Apps can't download and run code that changes features. Over-the-air updates for JavaScript (Expo Updates, CodePush) are allowed for bug fixes that don't change the app's purpose (4.7 covers HTML5 mini apps and games).
- **Public APIs only (2.5.1).** Private selectors or frameworks are refused (ITMS-90338). `UIWebView` is refused (ITMS-90809); use `WKWebView`.
- **Minimum functionality (4.2).** A website in a web view with no native value is rejected.

## Confirm
- `HIDDEN-FEATURES` is always *check*: read the code. A debug flag for internal testers that can't be reached in Release is fine; a branch on "is this an Apple reviewer" never is.
- `PLACEHOLDER` / `BETA-TEXT`: localisation files may contain unused strings; check whether the key is shown.
- `PRIVATE-API` from source is a pattern match; with `--artifact` the scanner reads linked frameworks.
- `WEB-WRAPPER`: count native features (push, offline, device APIs, native navigation). A shell around a website with nothing else is at risk.

## Fix
Remove unfinished screens or hide them at build time, remove reviewer checks, describe any remote-config behaviour in review notes, replace `UIWebView`, and add real native features to wrappers.
