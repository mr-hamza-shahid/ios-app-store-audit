# Screen review

_Pre-check against Apple's App Review Guidelines and Human Interface Guidelines. Not an Apple review decision._

## 🔴 Article with sticky banner (bad): **Violation**

Type: content · File: `article_banner.png`

- **🔴 Ad overlaps a control** (`AD-COVERS-CONTROL`, Violation)
  - Where: banner, box [0, 690, 393, 110] over tabbar, box [0, 770, 393, 82]
  - Why: An ad on top of a button or bar makes users tap it by accident, which counts as tricking users into tapping and inflates clicks.
  - Fix: Move the ad so nothing interactive sits under or on it; keep at least 8 pt of space.
  - Guideline: 2.5.18, 3.2.2(iii) · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Ad may look like app content** (`AD-NOT-LABELLED`, Potential issue)
  - Where: banner, box [0, 690, 393, 110]
  - Why: Ads styled like your own content with no label can trick users into tapping.
  - Fix: Add an 'Ad' or 'Sponsored' label and style it differently from your content.
  - Guideline: 2.5.18, 5.6 · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Ad covers app content** (`AD-COVERS-CONTENT`, Potential issue)
  - Where: banner, box [0, 690, 393, 110] over article, box [0, 100, 393, 640]
  - Why: Guideline 2.5.18 targets ads that block the user experience; such ads must at least be clearly labelled and easy to close.
  - Fix: Place the ad in its own space (below content, between list items) instead of on top of it.
  - Guideline: 2.5.18 · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Can't see a way to report the ad** (`AD-NO-REPORT`, Potential issue)
  - Why: Apps with ads must let users report inappropriate ads; the option may be in the ad's (i) menu or settings.
  - Fix: Confirm the report option exists; if not, add it.
  - Guideline: 2.5.18 · https://developer.apple.com/app-store/review/guidelines/

What this image can't show:
- How long close/skip takes to appear and whether it works
- What other ads the network serves, and whether ads also run in extensions or widgets

## 🔴 Level-complete interstitial (bad): **Violation**

Type: ad · File: `interstitial.png`

- **🔴 Full-screen ad not marked as an ad** (`AD-NOT-LABELLED`, Violation)
  - Where: inter, box [0, 0, 393, 852]
  - Why: Interstitial ads or ads that interrupt the user must clearly indicate that they are an ad.
  - Fix: Show an 'Ad' or 'Sponsored' label on the ad.
  - Guideline: 2.5.18 · https://developer.apple.com/app-store/review/guidelines/
- **🔴 Ad close button is 18 pt, below 28 pt** (`AD-CLOSE-TOO-SMALL`, Violation)
  - Where: x, box [360, 60, 18, 18]
  - Why: Close/skip buttons must be large enough to dismiss the ad easily. Apple's minimum hit target is 28×28 pt and the default is 44×44 pt.
  - Fix: Make the close hit area at least 44×44 pt.
  - Guideline: 2.5.18 · https://developer.apple.com/design/human-interface-guidelines/accessibility
- **🔴 Ad close button is hard to see** (`AD-CLOSE-HIDDEN`, Violation)
  - Where: x, box [360, 60, 18, 18]
  - Why: Close/skip buttons must be visible.
  - Fix: Use a high-contrast close button in a standard corner.
  - Guideline: 2.5.18 · https://developer.apple.com/app-store/review/guidelines/
- **🔴 No way to report an inappropriate ad** (`AD-NO-REPORT`, Violation)
  - Why: Apps that contain ads must let users report inappropriate or age-inappropriate ads.
  - Fix: Keep the ad network's info (i) / report option visible, or add 'Report this ad'.
  - Guideline: 2.5.18 · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Ad interrupts a task (purchase)** (`AD-INTERRUPTS-TASK`, Potential issue)
  - Where: inter, box [0, 0, 393, 852]
  - Why: Guideline 2.5.18 targets ads that interrupt or block the user experience.
  - Fix: Show interstitials at natural breaks, never during purchase.
  - Guideline: 2.5.18 · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Close appears only after 15 s** (`AD-CLOSE-DELAY`, Potential issue)
  - Where: x, box [360, 60, 18, 18]
  - Why: Apple gives no number, but a close the user must wait for in an ad they didn't choose is hard to call 'easily accessible'.
  - Fix: Show close or skip sooner, or make this a rewarded ad the user chooses to watch.
  - Guideline: 2.5.18 · https://developer.apple.com/app-store/review/guidelines/

What this image can't show:
- How long close/skip takes to appear and whether it works
- What other ads the network serves, and whether ads also run in extensions or widgets

