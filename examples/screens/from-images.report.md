# Screen review

_Pre-check against Apple's App Review Guidelines and Human Interface Guidelines. Not an Apple review decision._

## 🔴 paywall_mock.png: **Violation**

Type: paywall · File: `paywall_mock.png`

- **🔴 A breakdown price is bigger than the amount billed** (`PW-BILLED-NOT-PROMINENT`, Violation)
  - Where: week, "$0.96 / week", box [90, 720, 720, 120]
  - Why: Apple: the amount that will be billed must be the most prominent pricing element; per-week or per-month breakdowns and savings must be in a subordinate position and size.
  - Fix: Make the billed amount (for example $59.99/year) the largest price. Show the breakdown smaller and below it.
  - Guideline: 3.1.2(c), subscriptions page 'Billing amount' · https://developer.apple.com/app-store/subscriptions/
- **🔴 Free trial with no length** (`PW-TRIAL-TERMS`, Violation)
  - Why: Apple: clearly indicate how long the free trial lasts and the price billed once it is over.
  - Fix: Say 'Free for 7 days, then $59.99/year' next to the button.
  - Guideline: 3.1.2, subscriptions page 'Free trials' · https://developer.apple.com/app-store/subscriptions/
- **🔴 No Restore Purchases** (`PW-NO-RESTORE`, Violation)
  - Why: Restorable purchases need a restore mechanism, and Apple's sign-up screen guidance asks for a way for current subscribers to sign in or restore.
  - Fix: Add a 'Restore Purchases' button (AppStore.sync() / Transaction.currentEntitlements).
  - Guideline: 3.1.1 · https://developer.apple.com/app-store/subscriptions/
- **🔴 No Terms of Use link** (`PW-NO-TERMS`, Violation)
  - Why: Your app and App Store metadata must link your Terms of Use (EULA).
  - Fix: Add a 'Terms of Use' link on the paywall (Apple's standard EULA is fine).
  - Guideline: 3.1.2 · https://developer.apple.com/app-store/subscriptions/
- **🔴 No Privacy Policy link** (`PW-NO-PRIVACY`, Violation)
  - Why: Your app and App Store metadata must link your Privacy Policy.
  - Fix: Add a 'Privacy Policy' link on the paywall.
  - Guideline: 3.1.2, 5.1.1(i) · https://developer.apple.com/app-store/subscriptions/
- **🟠 Price or terms in low-contrast text** (`PW-LOW-CONTRAST`, Potential issue)
  - Where: year, "$49.99 billed yearly", box [90, 880, 340, 40]
  - Why: Hard-to-read pricing terms can be treated as misleading.
  - Fix: Use full-contrast text for price and terms.
  - Guideline: 3.1.2, 5.6 · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Trial or upsell switched on for the user** (`PW-PRESELECTED`, Potential issue)
  - Where: trial, "Free trial enabled", box [90, 1050, 1000, 130]
  - Why: Pre-enabled purchase options can trick users into a purchase they didn't choose.
  - Fix: Leave it off, or remove the toggle and show plans as plain choices.
  - Guideline: 5.6, 3.1.2 · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Close button is hard to see, tiny or delayed** (`PW-CLOSE-HIDDEN`, Potential issue)
  - Where: close, box [1100, 165, 30, 40]
  - Why: Close controls that are faint, tiny or appear late read as manipulative.
  - Fix: Show the close button at once, full contrast, at least 44×44 pt.
  - Guideline: 5.6 · https://developer.apple.com/design/human-interface-guidelines/accessibility
- **🟠 Buy button is far from the price** (`PW-CTA-HIDES-PRICE`, Potential issue)
  - Where: cta, "Continue", box [90, 2253, 1000, 150]
  - Why: A 'Continue' or 'Try free' button with no price near it can hide what will be charged.
  - Fix: Put the billed price and period right above, below or inside the button.
  - Guideline: 3.1.2, 5.6 · https://developer.apple.com/app-store/subscriptions/

What this image can't show:
- Whether prices match your StoreKit products and App Store Connect
- Whether Restore, Terms and Privacy links work
- Whether the trial length matches the offer in App Store Connect and only eligible users see it

## 🔴 article_mock.png: **Violation**

Type: content · File: `article_mock.png`

- **🔴 Ad overlaps a control** (`AD-COVERS-CONTROL`, Violation)
  - Where: banner, box [0, 2013, 1179, 387] over tabbar, box [0, 2314, 1179, 242]
  - Why: An ad on top of a button or bar makes users tap it by accident, which counts as tricking users into tapping and inflates clicks.
  - Fix: Move the ad so nothing interactive sits under or on it; keep at least 8 pt of space.
  - Guideline: 2.5.18, 3.2.2(iii) · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Ad may look like app content** (`AD-NOT-LABELLED`, Potential issue)
  - Where: banner, box [0, 2013, 1179, 387]
  - Why: Ads styled like your own content with no label can trick users into tapping.
  - Fix: Add an 'Ad' or 'Sponsored' label and style it differently from your content.
  - Guideline: 2.5.18, 5.6 · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Can't see a way to report the ad** (`AD-NO-REPORT`, Potential issue)
  - Why: Apps with ads must let users report inappropriate ads; the option may be in the ad's (i) menu or settings.
  - Fix: Confirm the report option exists; if not, add it.
  - Guideline: 2.5.18 · https://developer.apple.com/app-store/review/guidelines/

What this image can't show:
- How long close/skip takes to appear and whether it works
- What other ads the network serves, and whether ads also run in extensions or widgets

