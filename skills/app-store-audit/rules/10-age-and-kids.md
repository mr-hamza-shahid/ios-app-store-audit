# 10 · Age rating, age-range laws and kids

Sources: https://developer.apple.com/news/upcoming-requirements/ · https://developer.apple.com/news/?id=sg176nne · https://developer.apple.com/news/?id=f5zj08ey · guideline 1.3 at https://developer.apple.com/app-store/review/guidelines/

## What Apple requires
- **Age rating questions.** Apple added new age rating questions (13+, 16+, 18+ tiers); every app had to answer them in App Store Connect by the date in `age_rating_answers`.
- **US state laws.** Texas, Utah and Louisiana laws (dates in `data/deadlines.json`) require apps to use Apple's **Declared Age Range** API where the law applies, get parental consent for minors (PermissionKit) for significant changes, and handle consent being withdrawn. Apple also restricts 18+ downloads for unverified users in Brazil, Australia and Singapore.
- **Kids category (1.3).** No third-party analytics or ads that send personal data, parental gates before links out or purchases, and no behavioural ads.

## Confirm
`AGE-ASSURANCE` is a *check*: the scanner saw adult themes or social features (messages, friend requests) and no Declared Age Range calls. Whether the laws apply depends on where you distribute and what the app does; ask the owner and their lawyer.

## Fix
Answer the age rating questionnaire honestly; if the laws apply, call the Declared Age Range API, limit features by the answer, and listen for consent-revocation notifications.
