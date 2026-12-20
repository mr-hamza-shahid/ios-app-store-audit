# 08 · User content, AI and sensitive categories

Sources: guidelines 1.1, 1.2, 1.4, 5.1.2, 5.4 at https://developer.apple.com/app-store/review/guidelines/

## What Apple requires
- **User-generated content (1.2).** Apps with posts, chat or profiles need: a way to filter objectionable content, a way to report it with timely responses, the ability to block abusive users, and published contact information. Users should agree to terms before posting.
- **Random or anonymous chat (1.2).** "Chatroulette"-style apps are rejected unless they meet extra safeguards.
- **AI features.** Apply the same UGC rules to generated content (report, filter). Guideline 5.1.2(i) requires that personal data shared with third-party AI is disclosed and that the user agrees first. Keep API keys off the device.
- **VPN (5.4).** VPN apps must use `NEVPNManager`, be offered by an organisation (not an individual) and disclose what data is collected.
- **Health, medical and safety (1.4).** Medical claims need evidence and clear disclaimers; drug dosage calculators need approval by a regulator or manufacturer.

## Confirm
- `UGC-SAFETY`: look for report, block and terms screens. A server-side filter alone isn't visible to the scanner; ask the owner.
- `AI-CONSENT`: check whether the app shows a consent screen before sending user content to an AI provider and whether the privacy policy names the provider.

## Fix
Add Report and Block on every post, profile and message; add a terms screen before posting; document your moderation in the review notes. For AI, add a one-time consent screen naming the provider and what is sent, route calls through your server and add a report button on AI output.
