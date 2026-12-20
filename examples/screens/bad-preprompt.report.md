# Screen review

_Pre-check against Apple's App Review Guidelines and Human Interface Guidelines. Not an Apple review decision._

## 🔴 Tracking pre-prompt (bad): **Violation**

Type: permission_preprompt · File: `att_preprompt.png`

- **🔴 Reward offered for allowing a permission** (`PP-INCENTIVE`, Violation)
  - Why: Apps may not offer compensation or gate features on allowing tracking, notifications or location.
  - Fix: Remove the reward; explain the benefit honestly instead.
  - Guideline: 5.1.2(i) · https://developer.apple.com/app-store/user-privacy-and-data-use/
- **🔴 No way to continue without allowing** (`PP-NO-SKIP`, Violation)
  - Why: Apps may not require enabling push, location or tracking to access functionality.
  - Fix: Add 'Not now' and let the user continue.
  - Guideline: 5.1.2(i) · https://developer.apple.com/app-store/review/guidelines/
- **🟠 Custom button says 'Allow' before the real prompt** (`PP-ALLOW-WORDING`, Potential issue)
  - Where: "Allow", box [24, 700, 345, 50]
  - Why: Users may think they already answered; that can count as tricking them into consent.
  - Fix: Use 'Continue' and 'Not now' on your screen; leave 'Allow' to the system alert.
  - Guideline: 5.1.1(iv) · https://developer.apple.com/app-store/user-privacy-and-data-use/

