# iOS App Store Audit

**Catch App Store rejections before Apple does.** Add this to any iOS project (Swift, SwiftUI, Objective-C, Flutter, React Native, Expo, Capacitor, Cordova or Unity) and ask your AI coding tool (Claude Code, Cursor, Codex, Copilot, Gemini CLI, Windsurf...) to audit the app. You get a verdict and a report that says **what is wrong, where in the code, how to fix it, and when it will hurt**: now, soon, or later.

```
Verdict: Not ready. At least one item blocks the upload or is a near-certain rejection today.

🔴 Fix now      Deployment target iOS 12.0 is below the iOS 13 minimum        project.pbxproj:6
🔴 Fix now      No privacy manifest, but UserDefaults and file dates are used  ScannerViewController.swift:16
🔴 Fix now      Users can create an account but can't delete it               AppDelegate.swift:30
🔴 Fix now      Code that changes behaviour during review                     AppDelegate.swift:23
🔵 Verify now   Camera purpose string is too vague: "Needs camera access"      Info.plist
🔵 Verify now   Stripe SDK in an app that sells digital features              Podfile
🟠 Fix soon     UIKit app without scenes: required with the iOS 27 SDK        AppDelegate.swift:7
🟠 Fix soon     Target iOS 15 or later from April 2027                        project.pbxproj:6
⚪ Advisory     Mentions of Google Play in the app                            ScannerViewController.swift:14

App Store Connect answers this code implies: tracking (ATT) · export compliance · age rating
Privacy label draft → app-privacy-label.md · App Review notes draft → app-review-notes.md
```

It is the twin of the Android Play policy audit repo, and it knows Apple's **dates**: run it again next month and items move from "later" to "soon" to "now" on their own.

---

## Install

Pick one. All of them give you the same skill.

**Claude Code plugin** (updates with `/plugin update`):

```
/plugin marketplace add mr-hamza-shahid/ios-app-store-audit
/plugin install app-store-audit@app-store-audit
```

This adds the skill, the `/app-store-audit` command and a read-only `app-store-auditor` subagent.

**Any agent that reads skills folders** (Claude Code, Codex, Cursor, Gemini CLI and others supported by the `skills` CLI):

```bash
npx skills add mr-hamza-shahid/ios-app-store-audit
```

**One-command installer** (also sets up the Cursor rule and AGENTS.md). From your app's root folder:

```bash
curl -fsSL https://raw.githubusercontent.com/mr-hamza-shahid/ios-app-store-audit/main/install.sh | APP_STORE_AUDIT_REPO=mr-hamza-shahid/ios-app-store-audit bash
```

or from a clone: `bash /path/to/clone/install.sh /path/to/your/app`. Add `--global` to install it once for every project in Claude Code (`~/.claude/skills`).

| Path | For |
|---|---|
| `.claude/skills/app-store-audit/` | The skill: instructions, rules, scanner, report template, report checker (used by every tool) |
| `.claude/commands/app-store-audit.md` | Claude Code `/app-store-audit` command |
| `.cursor/rules/app-store-audit.mdc` | Cursor rule |
| `AGENTS.md` (block appended) | Codex, GitHub Copilot, Gemini CLI, Windsurf, Zed and other tools that read AGENTS.md |

Options: `--tools claude,cursor,agents` (pick some), `--dir <path>`, `--force` (skip the project check), `--global`. Running it again updates the files in place.

Requirements: Python 3.8+ (standard library only). Works on macOS, Linux and Windows. No Xcode, no network calls, nothing uploaded.

## Use

| Tool | What to type |
|---|---|
| Claude Code | `/app-store-audit` (or "audit this app for the App Store"). `/app-store-audit --release-date 2027-03-01` plans against your launch date. |
| Cursor | "Audit this app for App Store review issues" (or `@app-store-audit.mdc`) |
| Codex / Copilot / Gemini / others | "Audit this app for App Store review issues using AGENTS.md" |
| Got rejected? | Paste the Resolution Center message or the ITMS email: `/app-store-audit <paste>` or "why did Apple reject this?" |
| Is this screen OK? | Attach a screenshot or design of a paywall, ad screen or permission prompt: `/app-store-screen-review` (or "is this paywall OK for the App Store?") |
| Have a build? | `/app-store-audit --artifact build/App.ipa` (or an `.xcarchive`) for build-level checks |
| No AI, just the scanner | `python3 .claude/skills/app-store-audit/scanner/app_store_audit.py .` |

The agent:

1. runs the scanner over Info.plist files, the Xcode project, entitlements, privacy manifests, Podfile/SPM/pubspec/npm/Unity dependencies, CI files, source code and fastlane metadata (and your built `.ipa` if you give it one);
2. confirms or dismisses each finding by reading the code and the matching rule, and tries to disprove every critical or high one before keeping it;
3. reviews what a script can't judge: account deletion flow, paywall wording, permission prompts in context, UGC and AI safety, review-mode switches, demo account, metadata;
4. checks the App Privacy label draft and the App Review notes draft against the code;
5. writes `app-store-report.md` with a verdict, file:line evidence, fixes, guideline numbers, official links, the App Store Connect answers and a checklist, then checks the report's shape;
6. offers to fix the safe items, and only changes code after you choose.

## Check a screenshot or design

Share a screenshot or a design export of a **paywall or in-app purchase screen**, a **screen with ads** (banner, native, interstitial, rewarded) or a **permission pre-prompt**, and the agent tells you if it is **OK**, a **Potential issue** or a **Violation**, with where on the screen, the guideline and the fix.

```
🔴 Level-complete interstitial: Violation
  🔴 Full-screen ad not marked as an ad                 2.5.18
  🔴 Ad close button is 18 pt, below 28 pt               2.5.18, HIG hit targets
  🔴 Ad close button is hard to see                      2.5.18
  🟠 Ad interrupts a task (purchase)                     2.5.18
🔴 Onboarding paywall: Violation
  🔴 A breakdown price is bigger than the amount billed  3.1.2(c)
  🔴 Free trial with no length                           3.1.2
  🔴 No Restore Purchases                                3.1.1
  🟠 Trial or upsell switched on for the user            5.6
🟢 Feed with native ad: OK
```

The agent reads the image and writes down what it sees (each element's box, text and size), then [`scanner/screen_check.py`](skills/app-store-audit/scanner/screen_check.py) applies the rules the same way every time:

- **Paywalls and in-app purchases:** price shown, billed amount bigger than any per-week breakdown, billing period, subscriptions of at least 7 days, trial length and after-trial price, auto-renewal wording, what you get, Restore Purchases, Terms and Privacy links, small or faint terms, pre-ticked trial toggles, hidden or delayed close button, countdown pressure, struck-through prices, loot box odds, other payment buttons, parental gate in kids apps.
- **Ads:** ads covering content or sitting on buttons and tab bars, ads too close to controls, missing "Ad" label, ads that look like content, missing, tiny (under 28 or 44 pt), faint or delayed close buttons, fake close buttons, ads taking more than a quarter of the screen, ads during purchases or forms, no way to report an ad, ads above the age rating, ads in kids apps, ads in widgets or extensions, rating or download demands to unlock features.
- **Permission pre-prompts:** rewards for allowing tracking or notifications, no "Not now", screens that copy the system alert, "Allow" buttons before the real prompt, no honest reason, marketing pushes with no opt-out.

Every check cites the App Review Guidelines, Apple's subscription page or the Human Interface Guidelines ([rule file 13](skills/app-store-audit/rules/13-screens-paywalls-ads.md)). Each review ends with what one image can't show, such as whether Restore works or how long the close button takes to appear. Samples: [`examples/screens/`](examples/screens/).

## What you get

**A verdict:** *Not ready* (a hard blocker), *Fixable before submission* (likely rejection reasons, no hard blocker), *Ready after checks* (confirm the Verify items and App Store Connect answers) or *Ready*.

**Findings grouped by when they hurt:**

| Bucket | Meaning | Examples |
|---|---|---|
| 🔴 **Fix now** | Upload is refused or a reviewer is likely to reject today | built with an SDK older than Xcode 26, deployment target below iOS 13, missing purpose strings, required-reason APIs without a privacy manifest, account creation without deletion, UIWebView, social login without Sign in with Apple, IAP without restore, transparent App Store icon, reviewer-detection code, unused background modes |
| 🔵 **Verify now** | Allowed only if done right; needs a human look | vague purpose strings, third-party payment SDKs, subscription terms links, ATS exceptions, dev URLs, UGC report/block, AI consent, age-range laws, listed SDKs |
| 🟠 **Fix soon** | Dated requirement within 180 days (configurable) | iOS 27 SDK and iOS 15 minimum (April 2027), UIScene life cycle, launch screen, end of the Liquid Glass opt-out |
| 🟡 **Plan for later** | Announced requirement further out | anything past the 180-day window |
| ⚪ **Advisory** | Low risk, good practice | other-platform mentions, risky metadata words, opaque alpha channel on the icon |

Each finding carries `risk` (critical → info), `certainty` (`confirmed` from the build or config, `likely` from strong source signals, `check` for a human), the guideline number and a deadline.

**About 95 checks** across toolchain and OS, privacy manifests and required-reason APIs, purpose strings, background modes and entitlements, ATS and secrets, ATT and ads, accounts and sign-in, payments, UGC and AI, completeness and hidden features, age rating and age-range laws, metadata and the icon.

**Build reading without Xcode** (`--artifact App.ipa | App.xcarchive | App.app`): the compiled Info.plist (binary plists too), entitlements from the code signature, the provisioning profile, Mach-O SDK and minimum OS, architectures, linked frameworks, every bundled framework's privacy manifest, required-reason API symbols per framework, UIWebView, development files left in the bundle, ads in extensions. It runs on Linux CI.

**An App Privacy label draft** (`--privacy-label`): data types from every privacy manifest it can read, typical data from about 90 common SDKs, and your permissions. **An App Review notes draft** (`--review-notes`): demo account, in-app purchases, background modes, permissions, AI and UGC moderation, with blanks for you to fill.

**Samples** (scanner output, no AI):
- [`examples/sample-report-bad-sample-app.md`](examples/sample-report-bad-sample-app.md), [`examples/sample-privacy-label-bad-sample-app.md`](examples/sample-privacy-label-bad-sample-app.md) and [`examples/sample-review-notes-bad-sample-app.md`](examples/sample-review-notes-bad-sample-app.md) on [`examples/bad-sample-app`](examples/bad-sample-app), a deliberately broken app
- [`examples/scanner-output-icecubes.md`](examples/scanner-output-icecubes.md): IceCubes, an open-source SwiftUI Mastodon client

Tested on five open-source App Store apps (IceCubes, Bluesky, Kickstarter, Lichess, Wikipedia) across SwiftUI, UIKit, Expo and Flutter; false alarms found there were fixed and the fixes are covered by tests.

## Configure

`.app-store-audit.json` in your project root, committed with the code:

```json
{
  "release_date": "2027-03-01",
  "soon_days": 120,
  "ignore": [
    { "id": "PERM-LOCATION-ALWAYS", "reason": "Geofencing is the core feature; approved in review 2026-11", "until": "2027-06-30" },
    { "id": "HIDDEN-FEATURES", "reason": "isReviewMode is our flashcard review screen" }
  ]
}
```

Ignored items still show at the end of the report with your reason. An entry with `until` comes back by itself after that date.

Scanner flags: `--format md|json|sarif`, `--out FILE`, `--artifact FILE`, `--release-date` or `--as-of YYYY-MM-DD`, `--soon-days N`, `--ignore ID`, `--config FILE`, `--privacy-label FILE`, `--review-notes FILE`, `--no-snippets`, `--fail-on now|soon|never`.

## CI

Fail a pull request when something is in "Fix now", and show findings in GitHub code scanning:

```yaml
# .github/workflows/app-store-audit.yml
name: App Store pre-check
on: [pull_request]
permissions: { contents: read, security-events: write }
jobs:
  audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: python3 .claude/skills/app-store-audit/scanner/app_store_audit.py . --format sarif --out app-store.sarif
      - uses: github/codeql-action/upload-sarif@v3
        with: { sarif_file: app-store.sarif }
      - run: python3 .claude/skills/app-store-audit/scanner/app_store_audit.py . --fail-on now --out app-store-report.md
      - if: always()
        uses: actions/upload-artifact@v4
        with: { name: app-store-report, path: app-store-report.md }
```

Add `--artifact path/to/App.ipa` in the job that archives your app to check the real build.

## What it covers

| Area | Rule file |
|---|---|
| Xcode/SDK minimum, minimum iOS, UIScene, launch screen, iPad, Liquid Glass opt-out, built-app checks | [01](skills/app-store-audit/rules/01-toolchain-and-os.md) |
| Privacy manifests, required-reason APIs, Apple's listed SDKs | [02](skills/app-store-audit/rules/02-privacy-manifests.md) |
| Purpose strings, background modes, entitlements, Flutter permission macros, Expo plugin strings | [03](skills/app-store-audit/rules/03-permissions-and-capabilities.md) |
| ATS, dev URLs, secrets, encryption export | [04](skills/app-store-audit/rules/04-network-security-export.md) |
| App Tracking Transparency, ads SDKs, test ad ids | [05](skills/app-store-audit/rules/05-tracking-and-ads.md) |
| Account deletion, Sign in with Apple, login walls, privacy policy | [06](skills/app-store-audit/rules/06-accounts-and-sign-in.md) |
| In-App Purchase, restore, subscriptions, external payments, rating prompts, crypto, loans | [07](skills/app-store-audit/rules/07-payments.md) |
| User content, chat, AI consent, VPN, health | [08](skills/app-store-audit/rules/08-content-ugc-ai.md) |
| Placeholders, hidden features (2.5.19), code downloads, private APIs, UIWebView, web wrappers | [09](skills/app-store-audit/rules/09-completeness-and-honesty.md) |
| Age rating questions, Texas/Utah/Louisiana age-range laws, Kids | [10](skills/app-store-audit/rules/10-age-and-kids.md) |
| Name, keywords, icon, privacy label, review notes, DSA, accessibility labels | [11](skills/app-store-audit/rules/11-metadata-and-app-store-connect.md) |
| Flutter, React Native, Expo, Capacitor, Cordova and Unity specifics | [12](skills/app-store-audit/rules/12-framework-notes.md) |
| Paywall, in-app purchase, ad and permission pre-prompt screens (screenshots and designs) | [13](skills/app-store-audit/rules/13-screens-paywalls-ads.md) |
| Diagnosing a rejection or ITMS email | [playbook](skills/app-store-audit/rules/rejection-playbook.md) |

## Keeping it current

All dates live in [`skills/app-store-audit/data/deadlines.json`](skills/app-store-audit/data/deadlines.json) with a `last_verified` date and Apple's source for each one; Apple's lists (required-reason codes, privacy-impacting SDKs, metadata limits) live in [`apple_lists.json`](skills/app-store-audit/data/apple_lists.json). When Apple announces a change, update those files and every check follows. The scanner warns when the dates are more than 3 months old, and `scripts/check_deadlines.py` runs weekly in CI to flag dates Apple gave only as a month ("April 2027") once they get close.

Sources of truth: [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) · [Upcoming requirements](https://developer.apple.com/news/upcoming-requirements/) · [Submitting](https://developer.apple.com/app-store/submissions/) · [Privacy manifests](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files) · [Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/).

## How it compares

Before building this I read ten public App Store review tools and skills on GitHub. Thanks to their authors.

| | This repo | [devsemih](https://github.com/devsemih/appstore-review-skill) | [Amian](https://github.com/Amian/appstore-rejection-risk) | [motivex](https://github.com/motivexintelligence/store-compliance-skill) | [ilan-uzan](https://github.com/ilan-uzan/app-store-preflight) | [furkancingoz](https://github.com/furkancingoz/app-store-review-skill) | [dabodamjan](https://github.com/dabodamjan/app-store-rejection-checker) |
|---|---|---|---|---|---|---|---|
| Works as an AI skill | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Deterministic scanner, also in CI | ✓ | partly | ✓ | ✓ | ✓ | ✓ | – |
| Dated now / soon / later buckets | ✓ | – | – | partly | – | – | – |
| Reads .ipa / .xcarchive | ✓ (Python, any OS) | ✓ (bash, macOS tools) | – | – | partly | partly | guidance |
| UIScene, iOS 13/15 minimum, iOS 27 SDK dates | ✓ | – | partly | partly | partly | – | – |
| Privacy label and review notes drafts | ✓ | – | – | – | partly | notes | – |
| Flutter, RN, Expo, Capacitor, Cordova, Unity | ✓ | ✓ | some | some | some | some | – |
| Cursor rule, AGENTS.md, plugin, subagent | ✓ | plugin | – | – | plugin | ✓ | – |
| SARIF, `--fail-on`, ignore with expiry | ✓ | – | – | – | – | `--fail-on` | – |
| Paywall and ad screenshot review with verdict | ✓ | – | – | – | – | – | – |

Also read: [LucasZBaggiotto/app-store-review-skill](https://github.com/LucasZBaggiotto/app-store-review-skill), [cruisediary/apple-app-review-skills](https://github.com/cruisediary/apple-app-review-skills), [enesbytmr/store-guideline-checker](https://github.com/enesbytmr/store-guideline-checker) and [mjmirza/app-store-compliance](https://github.com/mjmirza/app-store-compliance) (non-OSI licence; ideas only).

**Ideas adopted** (no code copied): reading the built app and trusting it over source (devsemih); confirmed / likely / check certainty and "try to disprove" (dabodamjan, devsemih); scanner first, agent judges the leads (Amian, motivex); Flutter `permission_handler` Podfile macros and "privacy manifest not in target" (motivex); test ad ids and dev files inside the bundle (furkancingoz); review-notes drafting (furkancingoz, ilan-uzan); stable ids and a read-only subagent (enesbytmr); ignore entries with an expiry date and stale-rule warnings (mjmirza, as ideas); rejection triage (LucasZBaggiotto).

**Gaps none of them covered, added here:** UIScene requirement, the April 2027 iOS 27 SDK and iOS 15 minimum, every place a deployment target can hide (pbxproj, Podfile, xcconfig, Expo, Capacitor, Cordova, Unity), Xcode version read from CI, `UIDesignRequiresCompatibility` ending, age-range laws (Declared Age Range API), a pure-Python `.ipa` reader that runs on Linux, App Store icon alpha (ITMS-90717), a privacy label draft merged from every manifest, Expo default purpose strings, ads in extensions, SARIF output, and screenshot reviews of paywalls, ads and permission prompts with a per-screen verdict.

## Privacy

Everything runs on your machine. The scanner reads files and prints a report; it makes no network calls, sends nothing anywhere and never copies a secret into a report. Your AI tool sees what it normally sees when you ask it about your code.

## Limits

- It is a pre-check, not Apple's decision. Apple reviews the built app, your App Store Connect answers and the metadata.
- Source-only scans can't see what SDKs add at build time. Use `--artifact` before you submit.
- It can't see App Store Connect. The report ends with a checklist for that.
- The privacy label draft is a starting point; your server code decides the real answers.
- Guidelines change. Check `last_verified` in `deadlines.json`.
- Screen reviews depend on what the agent reads from the image. A small or cropped screenshot gives a weaker review; the report says which checks it couldn't do.

## Development

```bash
python3 -m unittest discover -s tests          # 67 tests, including synthetic Mach-O and .ipa files
python3 skills/app-store-audit/scanner/app_store_audit.py examples/bad-sample-app
python3 scripts/check_deadlines.py
```

Contributions: add or update a rule in `skills/app-store-audit/rules/`, a date in `data/deadlines.json`, a check in `scanner/app_store_audit.py`, and a test in `tests/`. Link the official Apple source for every rule.

## License

MIT. See [LICENSE](LICENSE). Not affiliated with Apple. "App Store", "iOS", "Xcode" and "Sign in with Apple" are trademarks of Apple Inc.
