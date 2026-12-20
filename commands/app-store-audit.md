---
description: Audit this iOS app for App Store review issues (fix now, verify, fix soon, later)
argument-hint: "[--release-date YYYY-MM-DD] [--artifact App.ipa] [rejection or ITMS email text]"
---

Use the `app-store-audit` skill on this project. Its files are in `${CLAUDE_PLUGIN_ROOT}/skills/app-store-audit/`; run the scanner from there:

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/app-store-audit/scanner/app_store_audit.py" . --format json --out app-store-audit.json --privacy-label app-privacy-label.md --review-notes app-review-notes.md
```

Follow that folder's `SKILL.md` step by step, write `app-store-report.md` in the project root and summarise the verdict and the most urgent items here. If the arguments below contain an App Review rejection or an ITMS email, follow the skill's rejection path (`rules/rejection-playbook.md`) instead.

$ARGUMENTS
