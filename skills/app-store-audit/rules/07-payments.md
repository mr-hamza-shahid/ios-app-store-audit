# 07 · Payments, subscriptions and sensitive finance

Sources: guidelines 3.1.1–3.1.5, 3.2.2 at https://developer.apple.com/app-store/review/guidelines/

## What Apple requires
- **Digital goods and features use In-App Purchase (3.1.1).** Physical goods and services used outside the app (rides, food, tickets) use other payments. Reader apps and some regions (US link-outs, EU alternative terms, Korea, Japan) have their own rules and entitlements; check the guideline and your agreement before linking out.
- **Restore purchases.** Non-consumables and auto-renewable subscriptions need a restore mechanism (usually a Restore Purchases button).
- **Subscriptions (3.1.2).** The paywall must show the price, period and what's included before purchase, and link to the Terms of Use (EULA) and privacy policy. App Store Connect metadata needs the same links.
- **Prices.** Show prices from StoreKit (`Product.displayPrice`), not hard-coded strings, which are wrong in other storefronts and currencies.
- **Ratings (1.1.7 / 5.6.1).** Ask for reviews only with `SKStoreReviewController` / `requestReview`; custom rating prompts that filter happy users or offer rewards are rejected.
- **Crypto (3.1.5)** and **personal loans (3.2.2)** have specific licensing and APR rules.

## Confirm
- `PAY-EXTERNAL`: a payment SDK (Stripe, Braintree, PayPal…) is present. Check what it sells. Physical goods and real-world services are fine; digital content and premium features are not.
- `SUB-LINKS`: look at the paywall for Terms of Use and privacy links.
- `IAP-NO-RESTORE`: search for `AppStore.sync`, `Transaction.currentEntitlements`, `restorePurchases()` (RevenueCat), `restoreCompletedTransactions`.

## Fix
Move digital sales to StoreKit 2 (or RevenueCat), add a restore button, show `displayPrice`, link the EULA and privacy policy on the paywall, and use `requestReview` for rating prompts.


Screens: to check a screenshot or design of a paywall or purchase screen, see [13-screens-paywalls-ads.md](13-screens-paywalls-ads.md).
