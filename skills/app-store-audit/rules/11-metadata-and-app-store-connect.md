# 11 · Metadata, icon and App Store Connect

Sources: https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information · https://developer.apple.com/app-store/app-privacy-details/ · guideline 2.3 at https://developer.apple.com/app-store/review/guidelines/

## What Apple requires
- **Name and subtitle** up to 30 characters each, **keywords** up to 100 bytes, **promotional text** 170, **description** 4,000 (limits in `data/apple_lists.json`).
- **Accurate metadata (2.3).** No other apps' or brands' names in keywords (2.3.7), no "#1", "best", "free download" claims you can't back up, no prices in the name, screenshots that show the app in use.
- **Icon.** A 1,024 px App Store icon without transparency or an alpha channel (ITMS-90717); a missing one is ITMS-90704.
- **App Privacy.** The privacy label must cover every SDK's collection. Use the scanner's `--privacy-label` draft as a starting point.
- **Review information (2.1).** Demo account that works without 2FA, notes for hardware, location or special setup. Use `--review-notes`.
- **EU Digital Services Act.** Apps distributed in the EU need trader status declared; traders show address and contact details on the product page.
- **Accessibility Nutrition Labels.** Optional declarations of supported accessibility features; only claim what works.

## Confirm
The scanner reads `fastlane/metadata/<locale>/` when present. Everything else is an App Store Connect check: list it in the report's checklist and tick nothing.

## Fix
Shorten names, move brand words out of keywords, export the icon without alpha, fill the privacy label from the draft after checking each SDK's privacy page, and add a working demo account.
