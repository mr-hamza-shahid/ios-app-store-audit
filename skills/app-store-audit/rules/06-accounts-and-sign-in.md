# 06 · Accounts, deletion and sign-in

Sources: https://developer.apple.com/support/offering-account-deletion-in-your-app/ · guidelines 4.8, 5.1.1(v) at https://developer.apple.com/app-store/review/guidelines/

## What Apple requires
- **Account deletion (5.1.1(v)).** Apps that let people create an account must let them start deleting it inside the app, not only by email or a website you don't link to. Deleting must remove the account and its data, not just sign out or deactivate.
- **Sign in with Apple token revocation.** If the account used Sign in with Apple, call the REST endpoint that revokes the token when the account is deleted.
- **Login services (4.8).** If the app uses a third-party or social login (Google, Facebook…) as the primary account, it must also offer a privacy-friendly option such as Sign in with Apple, unless an exception applies (your own company accounts, education/enterprise, government ID, a client for a specific third-party service).
- **Login walls (5.1.1).** Don't require an account for features that don't need one; let people browse or try first where you can.
- **Privacy policy.** A link in App Store Connect and an easy way to find it in the app.

## Confirm
- `ACCOUNT-DELETION`: the scanner saw account creation but no deletion call or screen. Search the settings or profile screens; a web view that leads to deletion is acceptable if it is reached from inside the app.
- `SIWA-MISSING`: check whether an exception in 4.8 applies (for example the app is a client for that one service).

## Fix
Add "Delete account" in settings with a confirmation step, call your backend, revoke the Apple token (`https://appleid.apple.com/auth/revoke`), and explain any data you must keep by law. Add Sign in with Apple next to other social logins with equal prominence.
