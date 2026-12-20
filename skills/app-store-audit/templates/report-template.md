# App Store review audit report

**Verdict: <Not ready | Fixable before submission | Ready after checks | Ready>.** <One-line reason.>

> Automated pre-check by an AI agent and a static scanner, not an Apple review decision.

- **Project:** `<name>` (<native | flutter | react-native | expo | capacitor | cordova | unity>)
- **Audit date:** <YYYY-MM-DD> (rules last verified <last_verified>) · **planned release:** <date or "not given">
- **Read from:** <built .ipa / .xcarchive, or source files only (SDK-level checks partial)>
- **Deployment target:** <x.y> · **Info.plist:** <path>

| Bucket | Findings |
|---|---|
| 🔴 Fix now | n |
| 🔵 Verify now | n |
| 🟠 Fix soon | n |
| 🟡 Plan for later | n |
| ⚪ Advisory | n |

## 🔴 Fix now (blocks upload or is a likely rejection today)

### <Title> `<ID>`

- **Area:** <area> · **Risk:** <critical/high/medium/low> · **Certainty:** <confirmed/likely/check> · guideline **<x.y>** · deadline **<date>**
- **Evidence:** `<path:line>` (or "App Store Connect" / "metadata")
- **Why:** <one or two plain sentences>
- **Fix:** <concrete steps or code>
- **Source:** <https link>

## 🔵 Verify now (allowed only if done right; needs a human look)

## 🟠 Fix soon (deadline within the next 180 days)

## 🟡 Plan for later (announced future requirement)

## ⚪ Advisory (good practice, low risk)

## App Store Connect answers this code implies

- [ ] <from app_store_connect_answers>

## App Store Connect checklist (the code can't show these)

- [ ] Age rating questionnaire answered with the current questions
- [ ] App Privacy label matches every SDK (see `app-privacy-label.md`)
- [ ] Privacy policy URL works and is reachable in the app
- [ ] EU Digital Services Act trader status declared (if distributed in the EU)
- [ ] Export compliance answered (or `ITSAppUsesNonExemptEncryption` set)
- [ ] App Review notes and a working demo account (see `app-review-notes.md`)
- [ ] In-app purchases and subscriptions are attached to this version, with metadata and a review screenshot
- [ ] Screenshots show the current app on the right device sizes
- [ ] Accessibility Nutrition Labels claim only what works (optional)

## Needs your input

- <question the owner must answer, with why it matters>

## Dismissed

- `<ID>`: <why it is a false positive, in one line>

## Ignored

- `<ID>`: <reason from .app-store-audit.json>
