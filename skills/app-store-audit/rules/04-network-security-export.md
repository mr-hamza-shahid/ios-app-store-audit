# 04 · Network security, secrets and export compliance

Sources: guideline 1.6 (data security) and 2.1 at https://developer.apple.com/app-store/review/guidelines/ · https://developer.apple.com/documentation/security/complying-with-encryption-export-regulations

## What Apple requires
- **App Transport Security.** `NSAllowsArbitraryLoads = YES` needs a justification in review notes and is questioned in review. Use `NSExceptionDomains` for the specific hosts that need HTTP.
- **Dev URLs.** A release build that talks to `localhost`, a LAN address or an ngrok tunnel shows the reviewer a broken app (2.1).
- **Secrets.** Live keys in the app bundle can be extracted; this isn't a guideline rejection by itself, but leaked payment or AI keys cost money and can break the app when rotated. Reports never copy secret values.
- **Export compliance.** Every upload answers whether the app uses non-exempt encryption. Setting `ITSAppUsesNonExemptEncryption` in Info.plist answers it once. Standard HTTPS and Apple's own crypto are exempt; custom or third-party crypto may need documentation.

## Confirm
- `DEV-URL`: check whether the URL is behind `#if DEBUG`, a build configuration or `__DEV__`. Dismiss if it can't reach Release.
- `HTTP-URL`: schema and namespace URLs are ignored; real `http://` endpoints need ATS exceptions or HTTPS.
- `EXPORT-CRYPTO`: a crypto library was found; decide whether it is only used for exempt purposes (authentication, HTTPS, data at rest with standard algorithms).

## Fix
Move server URLs into per-configuration `.xcconfig` files or `Info.plist` values; move secret keys to your server; set `ITSAppUsesNonExemptEncryption` to `NO` when only exempt encryption is used.
