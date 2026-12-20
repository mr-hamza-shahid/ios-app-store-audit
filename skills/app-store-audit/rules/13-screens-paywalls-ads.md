# 13. Screen review: paywalls, in-app purchase screens, ads and permission pre-prompts

Use this file when the user shares a **screenshot, a design export (Figma, Sketch, PNG/JPG/PDF) or a screen recording frame** and asks whether it is OK for the App Store. It also applies when you find these screens in code during a full audit.

Each screen gets one verdict:

| Verdict | Meaning |
|---|---|
| **Violation** | The screen as shown breaks a written Apple rule. Expect a rejection if it ships like this. |
| **Potential issue** | Risky, unclear from one image, or a rule reviewers apply with judgment. Fix it or confirm it. |
| **OK** | Nothing in this checklist is wrong on what the image shows. Still list what one image can't prove. |

Never call a screen OK because something is hidden off-screen. If the image is cut, small or blurry, say which checks you could not do.

Finding ids used by `scanner/screen_check.py` are in brackets.

---

## A. Paywall and in-app purchase screens

Sources (checked 2026-12-18):
- App Review Guidelines 3.1.1, 3.1.2, 5.6, 2.3.1: https://developer.apple.com/app-store/review/guidelines/
- Apple's subscription page, section on the sign-up screen: https://developer.apple.com/app-store/subscriptions/

What Apple asks the sign-up screen to show (subscriptions page):
- the subscription's **name and duration**, and the content or services it gives;
- the **full renewal price**, shown clearly and prominently;
- a way for current subscribers to **sign in or restore purchases**;
- links to the **Terms of Use and Privacy Policy** (in the app and in the App Store metadata).

### Checklist

1. **Price is shown** [`PW-NO-PRICE`]. No price on the screen that sells → Violation (3.1.2(c): "clearly describe what the user will get for the price").
2. **The amount billed is the most prominent price** [`PW-BILLED-NOT-PROMINENT`]. Apple: "the amount that will be billed must be the most prominent pricing element in the layout". A per-week or per-month breakdown of a yearly plan, or a "save 60%" badge, must be smaller and below the billed price. Breakdown bigger than the billed amount → Violation. Same size → Potential issue.
3. **Billing period is clear** [`PW-NO-PERIOD`]. "$29.99" with no "/year", "per month", "weekly" next to it → Violation.
4. **Subscription length is at least 7 days** [`PW-PERIOD-TOO-SHORT`]. 3.1.2(a): auto-renewing subscriptions must last at least seven days.
5. **Free trial terms** [`PW-TRIAL-TERMS`, `PW-TRIAL-PRICE-HIDDEN`]. Apple: "clearly indicate how long the free trial lasts and the price billed once the free trial is over." Trial with no length or no after-trial price → Violation. After-trial price present but tiny, grey, or far from the button while "Free" is the biggest word → Potential issue.
6. **Auto-renewal is stated** [`PW-NO-RENEWAL`]. No "renews automatically" / "cancel anytime in Settings" text → Potential issue. Apple's subscription terms (Schedule 2) ask you to communicate renewal clearly.
7. **What the user gets** [`PW-NO-BENEFITS`]. No list or sentence of what is unlocked → Potential issue (3.1.2(c)).
8. **Restore Purchases** [`PW-NO-RESTORE`]. Missing → Violation (3.1.1 restore mechanism; subscriptions page). A "Sign in" link that restores for account-based apps also counts.
9. **Terms of Use and Privacy Policy links** [`PW-NO-TERMS`, `PW-NO-PRIVACY`]. Missing → Violation. A link only in a settings screen is weaker; reviewers expect them on the purchase flow.
10. **Readable disclosure text** [`PW-SMALL-PRINT`, `PW-LOW-CONTRAST`]. Price, trial and renewal text under 11 pt (Apple's minimum iOS text size in the Human Interface Guidelines) or very low contrast → Potential issue.
11. **No tricks** (5.6, 3.1.2 "trick users into purchasing a subscription under false pretenses or engage in bait-and-switch"):
    - pre-ticked or pre-enabled trial / upsell toggle or checkbox [`PW-PRESELECTED`] → Potential issue;
    - close (X) button hidden, tiny, low contrast or appearing after a delay [`PW-CLOSE-HIDDEN`] → Potential issue (a hard paywall with no close is allowed when the app has no free part; say so);
    - countdown timers or "only today" offers that reset [`PW-URGENCY`] → Potential issue unless the offer really ends;
    - struck-through "was" prices [`PW-STRIKE-PRICE`] → Potential issue: the old price must have been real (2.3.1 calls promoting a false price grounds for removal);
    - button text that hides a charge, e.g. "Continue" or "Try free" with no price near it [`PW-CTA-HIDES-PRICE`] → Potential issue.
12. **Loot boxes / random items** [`PW-LOOTBOX-ODDS`]. Random paid items with no odds shown before purchase → Violation (3.1.1).
13. **Other ways to pay for digital goods** [`PW-EXTERNAL-PAY`]. "Pay with card", "Buy on our website" or a web checkout button for digital content → Potential issue: only allowed in some storefronts or with an Apple entitlement (3.1.1, 3.1.1(a), 3.1.3). See `07-payments.md`.
14. **Kids** [`PW-KIDS-GATE`]. In a Kids category app, purchases need a parental gate (1.3) → Potential issue if no gate is visible.

What one screenshot can't prove (always list): the price matches the StoreKit product, Restore actually works, links open real pages, the trial length matches App Store Connect, and the same paywall shows in every region.

---

## B. Screens with ads

Sources (checked 2026-12-18): App Review Guidelines 2.5.18, 3.2.2(iii), 3.2.2(x), 1.3, 5.6; Human Interface Guidelines, Accessibility (44×44 pt default and 28×28 pt minimum hit target on iOS): https://developer.apple.com/design/human-interface-guidelines/accessibility

2.5.18 in short: ads only in the main app (not extensions, App Clips, widgets, notifications, keyboards, watchOS); ads must fit the age rating; users can see why they were targeted without leaving the app; no targeting on sensitive data; "Interstitial ads or ads that interrupt or block the user experience must clearly indicate that they are an ad, must not manipulate or trick users into tapping into them, and must provide easily accessible and visible close/skip buttons large enough for people to easily dismiss the ad. Apps that contain ads must also include the ability for users to report any inappropriate or age-inappropriate ads."

### Checklist

1. **Ad covers app content** [`AD-COVERS-CONTENT`]. A banner, sticky or floating ad on top of text, images, video or a list → Potential issue; if it can't be closed → Violation (2.5.18: ads that block the experience need a close button).
2. **Ad covers or touches a control** [`AD-COVERS-CONTROL`, `AD-NEAR-CONTROL`]. Ad overlapping a button, tab bar, keyboard, text field, play button or navigation → Violation (tricks users into tapping; also inflates clicks, 3.2.2(iii)). Ad within 8 pt of a control → Potential issue (accidental taps).
3. **Ad is labelled** [`AD-NOT-LABELLED`]. Full-screen and interrupting ads with no "Ad"/"Sponsored" label → Violation. Banner or native ads that look like the app's own content (same card style, no label) → Potential issue; ad networks also require a label.
4. **Close/skip button** for full-screen ads [`AD-NO-CLOSE`, `AD-CLOSE-TOO-SMALL`, `AD-CLOSE-HIDDEN`, `AD-CLOSE-DELAY`]:
   - none → Violation;
   - smaller than 28×28 pt → Violation; 28–43 pt → Potential issue (HIG default is 44×44 pt);
   - low contrast, blended into the ad, in an unexpected spot → Violation ("visible");
   - appears only after a long wait in an ad the user didn't choose to watch → Potential issue. A rewarded ad the user chose to watch may hold the close until the reward is earned.
5. **Fake controls** [`AD-FAKE-CONTROL`]. Ad shows a fake close (X) that opens the ad, a fake system alert, a fake "Download" or "Continue" button that is part of the app's flow → Violation (2.5.18, 5.6).
6. **Too many ads** [`AD-COVERAGE`]. Non-full-screen ads covering more than a quarter of the screen, or ads taking more space than content → Potential issue (3.2.2(iii): apps designed mainly to show ads are unacceptable).
7. **Ad at a bad moment** [`AD-INTERRUPTS-TASK`]. Interstitial during a purchase, a form, a call, navigation or right at app launch before any content → Potential issue (blocks the experience).
8. **Report an ad** [`AD-NO-REPORT`]. No way to report an inappropriate ad → Violation if you know the app has none, otherwise Potential issue: check the ad's info (i) menu or the app's settings (2.5.18).
9. **Ad content fits the age rating** [`AD-AGE-RATING`]. Adult, gambling or alcohol ads in a low-rated app → Violation.
10. **Kids** [`AD-KIDS`]. Kids category apps should not include third-party advertising (1.3, limited exceptions) → Violation unless the exception clearly applies.
11. **Wrong surface** [`AD-WRONG-SURFACE`]. Ad in a widget, notification, keyboard, App Clip, extension or watch app → Violation (2.5.18).
12. **Rewards** [`AD-REWARD-FORCED`]. Rewarded ads for in-app items are allowed (3.2.2(x) lets apps reward "watching an ad"). Forcing a store action (rate, review, download another app) to unlock features → Violation (3.2.2(x)).

What one screenshot can't prove (always list): how long the close button takes to appear, whether the close works, where the report option lives, what ads the network serves to other users, and whether ads also run in extensions.

---

## C. Permission pre-prompts (tracking, notifications, location)

Sources (checked 2026-12-18): App Review Guidelines 5.1.1(iv), 5.1.2(i), 4.5.4; Apple's User Privacy and Data Use page FAQ: https://developer.apple.com/app-store/user-privacy-and-data-use/

Apple says you can explain why you want tracking permission before the system prompt, "so long as you are transparent", but you may not gate features on it or offer incentives (5.1.2(i)), and must not "manipulate, trick, or force people to consent" (5.1.1(iv)).

1. **Incentive** [`PP-INCENTIVE`]. "Allow tracking to get 100 coins" or a discount for allowing → Violation.
2. **Gated** [`PP-NO-SKIP`]. No way to continue without allowing → Violation (5.1.2(i)).
3. **Looks like the system alert** [`PP-MIMICS-SYSTEM`]. A custom screen styled as an iOS alert, or an image of the alert with arrows to "Allow" → Violation (manipulation, 5.1.1(iv)).
4. **Button wording** [`PP-ALLOW-WORDING`]. Custom buttons saying "Allow" / "Don't Allow" before the real prompt → Potential issue: users think they already chose. Use "Continue" / "Not now".
5. **Explanation** [`PP-NO-REASON`]. No honest reason for the data use → Potential issue (5.1.1(iv) "transparent").
6. **Marketing push** [`PP-MARKETING-PUSH`]. Asking to allow promotional notifications with no opt-out mentioned → Potential issue (4.5.4: marketing pushes need opt-in consent and an opt-out).

---

## How to review a screenshot

1. Name the screen type: paywall, ad screen (interstitial, banner on content, native feed ad, rewarded, app open), permission pre-prompt, or other.
2. Read every visible word. Note sizes: estimate each element's box and text size in points. For a screenshot, points = pixels ÷ scale (iPhone screenshots are usually @3x, so a 1179-px-wide image is 393 pt).
3. Fill an observations JSON (`templates/screen-observations.example.json` shows the shape) and run:
   `python3 <skill-folder>/scanner/screen_check.py observations.json`
   The checker does the geometry and text rules the same way every time. It can only use what you wrote down, so look carefully.
4. Check its output against the image, add anything it can't see (wording that misleads, an ad's content), and write the verdict with `templates/screen-review-template.md`.
5. Give each issue: what is wrong (point to the place on the screen), the guideline, and the fix. End with "What this image can't show".
