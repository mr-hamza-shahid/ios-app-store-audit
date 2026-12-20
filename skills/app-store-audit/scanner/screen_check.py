#!/usr/bin/env python3
"""Check paywall, in-app purchase, ad and permission pre-prompt screens.

The agent looks at a screenshot or design, writes down what it sees as JSON
(elements, boxes, text, sizes), and this script applies Apple's rules the same
way every time. It gives each screen a verdict: Violation, Potential issue or OK.

Standard library only. Python 3.8+.

    python3 screen_check.py observations.json [--format md|json] [--out FILE]
                            [--fail-on violation|potential]

Rules and sources: ../rules/13-screens-paywalls-ads.md
"""
import argparse
import json
import re
import sys

GUIDELINES = "https://developer.apple.com/app-store/review/guidelines/"
SUBS = "https://developer.apple.com/app-store/subscriptions/"
HIG_A11Y = "https://developer.apple.com/design/human-interface-guidelines/accessibility"
HIG_TYPE = "https://developer.apple.com/design/human-interface-guidelines/typography"
PRIVACY_FAQ = "https://developer.apple.com/app-store/user-privacy-and-data-use/"

VIOLATION, POTENTIAL, OK = "Violation", "Potential issue", "OK"
RANK = {OK: 0, POTENTIAL: 1, VIOLATION: 2}

MIN_TAP_PT = 44      # HIG default hit target, iOS
HARD_MIN_TAP_PT = 28 # HIG minimum hit target, iOS
MIN_TEXT_PT = 11     # HIG minimum text size, iOS
NEAR_PT = 8

PRICE_RE = re.compile(
    r"(?:[$€£¥₹₩₺₱]|Rs\.?|PKR|USD|EUR|GBP|INR|AED|SAR|CAD|AUD)\s?\d[\d.,]*"
    r"|\d[\d.,]*\s?(?:[$€£¥₹₩₺₱]|Rs\.?|PKR|USD|EUR|GBP|INR|AED|SAR|zł|kr)", re.I)
PERIOD_RE = re.compile(
    r"\b(year|years|yearly|annual|annually|yr|month|months|monthly|mo|week|weeks|weekly|wk|"
    r"day|days|daily|lifetime|one[- ]time|forever)\b|/\s?(y|yr|year|m|mo|month|w|wk|week|day)\b", re.I)
BREAKDOWN_HINT_RE = re.compile(
    r"\b(only|just|equiv|equals|that'?s|per day|a day|/day|a week|per week|/week|/wk|/mo|a month|per month)\b", re.I)
TRIAL_RE = re.compile(r"\b(free trial|trial|try (it )?(for )?free|start (for )?free|free for \d)", re.I)
TRIAL_LEN_RE = re.compile(
    r"\b(\d+|one|two|three|seven|fourteen|thirty)[- ]?(day|days|week|weeks|month|months)\b", re.I)
RENEW_RE = re.compile(
    r"renew|recurring|cancel any ?time|until cancel|auto[- ]?bill|billed (yearly|monthly|weekly|annually|every)|"
    r"each (year|month|week)|every (year|month|week)|charged (yearly|monthly|weekly|annually|every)", re.I)
RESTORE_RE = re.compile(r"\brestore\b|\bsign in\b|\blog ?in\b|already (a )?(subscriber|member|purchased|have)", re.I)
TERMS_RE = re.compile(r"\bterms\b|\beula\b|conditions", re.I)
PRIVACY_RE = re.compile(r"\bprivacy\b", re.I)
BENEFIT_RE = re.compile(
    r"unlimited|unlock|premium|\bpro\b|ad[- ]?free|no ads|remove ads|full access|access to|all features|"
    r"includes|you get|benefit|exclusive", re.I)
URGENCY_RE = re.compile(
    r"only today|today only|ends in|expires in|last chance|limited time|hurry|offer ends|"
    r"\b\d{1,2}:\d{2}(:\d{2})?\b", re.I)
LOOT_RE = re.compile(r"loot ?box|mystery (box|chest|pack)|gacha|random (reward|item|card|pack)|\bchest\b|lucky (draw|spin)", re.I)
ODDS_RE = re.compile(r"\bodds\b|\bchance\b|probabilit|drop rate|\d+(\.\d+)?\s?%", re.I)
EXTPAY_RE = re.compile(
    r"pay with (card|credit|debit|paypal)|buy (it )?on (our|the) (web|website|site)|checkout on (the )?web|"
    r"\bpaypal\b|\bstripe\b|google pay|\bvisa\b|mastercard|bank transfer|jazzcash|easypaisa", re.I)
CTA_RE = re.compile(r"\b(continue|start|try|get|next|unlock|subscribe|go premium|upgrade|claim)\b", re.I)
AD_LABEL_RE = re.compile(r"^\s*(ad|ads|sponsored|advertisement|promoted|anzeige|publicidad)\s*$", re.I)
SKIP_RE = re.compile(r"not now|later|skip|no thanks|maybe later|continue without|\bclose\b|cancel|don.?t allow|ask app not", re.I)
INCENTIVE_RE = re.compile(
    r"(allow|enable|turn on|accept)[^.]{0,50}\b(get|earn|receive|unlock|win|free|bonus|reward|coins|discount)\b|"
    r"\b(coins|gems|bonus|reward|discount|% ?off)\b[^.]{0,50}\b(allow|enable|turn on|tracking|notifications)", re.I)
ALLOW_WORD_RE = re.compile(r"^\s*(allow|don.?t allow|allow tracking|allow notifications|allow while using)\b", re.I)
MARKETING_RE = re.compile(r"offer|deal|promotion|promo|discount|sale|special|news ?letter", re.I)
OPTOUT_RE = re.compile(r"turn (them )?off|opt[- ]?out|unsubscribe|change (this )?in settings|any ?time in settings", re.I)
FORCED_STORE_RE = re.compile(
    r"rate (us|the app)[^.]{0,30}to (unlock|get|continue|use)|review (us|the app)[^.]{0,30}to (unlock|get|continue)|"
    r"download [^.]{0,40} to (unlock|get|continue)", re.I)
SHORT_SUB_RE = re.compile(r"\b([1-6])[- ]?day(s)?\b(?![^.]{0,20}trial)", re.I)

ADULT_RATINGS = {"adult", "gambling", "alcohol", "mature", "17+", "18+", "dating"}
LOW_AGE = {"4+", "9+", "12+", "13+"}
FULLSCREEN_FORMATS = {"interstitial", "rewarded", "rewarded_interstitial", "app_open", "fullscreen", "full_screen"}
BAD_SURFACES = {"widget", "notification", "keyboard", "app_clip", "extension", "watch", "watchos", "live_activity"}
INTERRUPT_MOMENTS = {"purchase", "checkout", "form", "typing", "call", "navigation", "launch", "payment", "login"}


# ---------------------------------------------------------------- helpers

def text_of(el):
    return " ".join(str(el.get(k, "")) for k in ("text", "label") if el.get(k)).strip()


def box_of(el, scr):
    b = el.get("box")
    if not (isinstance(b, (list, tuple)) and len(b) == 4):
        return None
    try:
        x, y, w, h = (float(v) for v in b)
    except (TypeError, ValueError):
        return None
    f = scr["_to_pt"]
    return (x * f, y * f, w * f, h * f)


def size_of(el, scr):
    s = el.get("size")
    try:
        return float(s) * scr["_to_pt"] if s is not None else None
    except (TypeError, ValueError):
        return None


def area(b):
    return max(0.0, b[2]) * max(0.0, b[3])


def overlap(a, b):
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def gap(a, b):
    dx = max(b[0] - (a[0] + a[2]), a[0] - (b[0] + b[2]), 0)
    dy = max(b[1] - (a[1] + a[3]), a[1] - (b[1] + b[3]), 0)
    return max(dx, dy) if (dx == 0 or dy == 0) else (dx * dx + dy * dy) ** 0.5


def inside(inner, outer, slack=2):
    return (inner[0] >= outer[0] - slack and inner[1] >= outer[1] - slack and
            inner[0] + inner[2] <= outer[0] + outer[2] + slack and
            inner[1] + inner[3] <= outer[1] + outer[3] + slack)


def where(el):
    bits = []
    if el.get("id"):
        bits.append(str(el["id"]))
    t = text_of(el)
    if t:
        bits.append('"%s"' % (t if len(t) <= 60 else t[:57] + "..."))
    if el.get("box"):
        bits.append("box %s" % el["box"])
    return ", ".join(bits) or el.get("type", "element")


class Checker:
    def __init__(self, scr):
        self.scr = scr
        self.findings = []
        self.cannot = []

    def add(self, fid, level, title, why, fix, guideline, source, at=""):
        self.findings.append({"id": fid, "verdict": level, "title": title, "where": at,
                              "why": why, "fix": fix, "guideline": guideline, "source": source})

    def note(self, text):
        if text not in self.cannot:
            self.cannot.append(text)


# ---------------------------------------------------------------- paywall

def check_paywall(c, scr, els, texts):
    alltext = " \n".join(texts)
    prices = [e for e in els if PRICE_RE.search(text_of(e))]
    billed = [e for e in prices if e.get("role") == "billed_price"]
    breakdown = [e for e in prices if e.get("role") == "breakdown_price"]
    if not billed and not breakdown and prices:
        for e in prices:
            t = text_of(e)
            if e.get("role") in ("was_price",):
                continue
            (breakdown if BREAKDOWN_HINT_RE.search(t) and len(prices) > 1 else billed).append(e)
    trial = bool(TRIAL_RE.search(alltext)) or bool(scr.get("trial"))
    subscription = scr.get("subscription", True)

    if not prices:
        c.add("PW-NO-PRICE", VIOLATION, "No price on the purchase screen",
              "Apple asks you to clearly describe what the user gets for the price before they subscribe or buy.",
              "Show the full price of each option, localized from StoreKit (Product.displayPrice), on this screen.",
              "3.1.2(c)", SUBS)
    else:
        bsizes = [s for s in (size_of(e, scr) for e in billed) if s]
        ksizes = [(s, e) for e, s in ((e, size_of(e, scr)) for e in breakdown) if s]
        if bsizes and ksizes:
            top_b = max(bsizes)
            top_k, kel = max(ksizes, key=lambda p: p[0])
            if top_k > top_b + 0.5:
                c.add("PW-BILLED-NOT-PROMINENT", VIOLATION, "A breakdown price is bigger than the amount billed",
                      "Apple: the amount that will be billed must be the most prominent pricing element; per-week or "
                      "per-month breakdowns and savings must be in a subordinate position and size.",
                      "Make the billed amount (for example $59.99/year) the largest price. Show the breakdown smaller and below it.",
                      "3.1.2(c), subscriptions page 'Billing amount'", SUBS, where(kel))
            elif abs(top_k - top_b) <= 0.5:
                c.add("PW-BILLED-NOT-PROMINENT", POTENTIAL, "Breakdown price is as big as the amount billed",
                      "The billed amount must be the most prominent price; same size is borderline.",
                      "Make the breakdown price clearly smaller than the billed amount.",
                      "3.1.2(c)", SUBS, where(kel))
        elif breakdown and not billed:
            c.add("PW-BILLED-NOT-PROMINENT", VIOLATION, "Only a breakdown price is shown",
                  "The screen shows a per-week or per-day figure but not the amount that will actually be billed.",
                  "Show the full billed amount and period as the main price.", "3.1.2(c)", SUBS, where(breakdown[0]))
        if subscription and not any(PERIOD_RE.search(text_of(e)) for e in billed or prices) \
                and not PERIOD_RE.search(alltext):
            c.add("PW-NO-PERIOD", VIOLATION, "Price has no billing period",
                  "Users can't tell if the price is weekly, monthly, yearly or one-time.",
                  "Put the period next to every price: '$4.99 / month', 'billed yearly'.",
                  "3.1.2(c)", SUBS, where((billed or prices)[0]))
    for m in SHORT_SUB_RE.finditer(alltext):
        ctx = alltext[max(0, m.start() - 40):m.end() + 40]
        if re.search(r"subscri|renew|plan|billed|access", ctx, re.I) and not re.search(r"trial|free", ctx, re.I):
            c.add("PW-PERIOD-TOO-SHORT", VIOLATION, "Subscription shorter than 7 days",
                  "Auto-renewing subscriptions must last at least seven days.",
                  "Use a period of 7 days or more, or sell short access as a non-renewing purchase.",
                  "3.1.2(a)", GUIDELINES, ctx.strip())
            break

    if trial:
        if not TRIAL_LEN_RE.search(alltext) and not scr.get("trial_length_shown"):
            c.add("PW-TRIAL-TERMS", VIOLATION, "Free trial with no length",
                  "Apple: clearly indicate how long the free trial lasts and the price billed once it is over.",
                  "Say 'Free for 7 days, then $59.99/year' next to the button.", "3.1.2, subscriptions page 'Free trials'", SUBS)
        free_sizes = [size_of(e, scr) for e in els if re.search(r"\bfree\b", text_of(e), re.I)]
        free_sizes = [s for s in free_sizes if s]
        bsz = [s for s in (size_of(e, scr) for e in billed) if s]
        if billed and free_sizes and bsz and (max(free_sizes) >= 2.5 * max(bsz) or max(bsz) < 13):
            c.add("PW-TRIAL-PRICE-HIDDEN", POTENTIAL, "Price after the trial is much smaller than 'Free'",
                  "The after-trial price must be clear; 'Free' in large type with a tiny price reads as hiding the charge.",
                  "Show 'then $X/period' in readable size right under or inside the trial button.",
                  "3.1.2, 5.6", SUBS, where(billed[0]))
    if subscription and not RENEW_RE.search(alltext):
        c.add("PW-NO-RENEWAL", POTENTIAL, "Auto-renewal isn't stated",
              "Users should know the subscription renews until they cancel. Apple's subscription terms ask you to communicate this clearly.",
              "Add: 'Renews automatically at $X/period until cancelled. Cancel anytime in Settings.'",
              "3.1.2(c)", GUIDELINES)
    if not any(e.get("role") == "benefit" for e in els) and not BENEFIT_RE.search(alltext):
        c.add("PW-NO-BENEFITS", POTENTIAL, "Doesn't say what the user gets",
              "Before asking for a subscription you should clearly describe what the user will get for the price.",
              "List the main features unlocked.", "3.1.2(c)", GUIDELINES)
    if not RESTORE_RE.search(alltext) and not scr.get("restore_elsewhere"):
        c.add("PW-NO-RESTORE", VIOLATION, "No Restore Purchases", "Restorable purchases need a restore mechanism, and Apple's sign-up "
              "screen guidance asks for a way for current subscribers to sign in or restore.",
              "Add a 'Restore Purchases' button (AppStore.sync() / Transaction.currentEntitlements).",
              "3.1.1", SUBS)
    if subscription and not TERMS_RE.search(alltext):
        c.add("PW-NO-TERMS", VIOLATION, "No Terms of Use link",
              "Your app and App Store metadata must link your Terms of Use (EULA).",
              "Add a 'Terms of Use' link on the paywall (Apple's standard EULA is fine).", "3.1.2", SUBS)
    if subscription and not PRIVACY_RE.search(alltext):
        c.add("PW-NO-PRIVACY", VIOLATION, "No Privacy Policy link",
              "Your app and App Store metadata must link your Privacy Policy.",
              "Add a 'Privacy Policy' link on the paywall.", "3.1.2, 5.1.1(i)", SUBS)

    for e in els:
        t = text_of(e)
        sz = size_of(e, scr)
        key = e.get("role") in ("disclosure", "billed_price") or RENEW_RE.search(t) or TRIAL_LEN_RE.search(t)
        if key and sz is not None and sz < MIN_TEXT_PT:
            c.add("PW-SMALL-PRINT", POTENTIAL, "Price or renewal text is below 11 pt",
                  "Apple's minimum text size on iOS is 11 pt; purchase terms in smaller type read as hidden.",
                  "Use at least 11 pt (better 13 pt+) and Dynamic Type for terms.", "3.1.2, 5.6", HIG_TYPE, where(e))
            break
    for e in els:
        t = text_of(e)
        if e.get("contrast") == "low" and (PRICE_RE.search(t) or RENEW_RE.search(t) or e.get("role") == "disclosure"):
            c.add("PW-LOW-CONTRAST", POTENTIAL, "Price or terms in low-contrast text",
                  "Hard-to-read pricing terms can be treated as misleading.", "Use full-contrast text for price and terms.",
                  "3.1.2, 5.6", GUIDELINES, where(e))
            break
    for e in els:
        if e.get("type") in ("toggle", "checkbox", "switch") and e.get("on") is True:
            t = text_of(e)
            if re.search(r"trial|upgrade|add|subscri|plan|offer|premium|yearly|bundle", t, re.I) or e.get("role") == "upsell":
                c.add("PW-PRESELECTED", POTENTIAL, "Trial or upsell switched on for the user",
                      "Pre-enabled purchase options can trick users into a purchase they didn't choose.",
                      "Leave it off, or remove the toggle and show plans as plain choices.", "5.6, 3.1.2", GUIDELINES, where(e))
    closes = [e for e in els if e.get("type") == "close" and e.get("for", "screen") == "screen"]
    if not closes:
        if scr.get("has_free_part") is not False:
            c.add("PW-CLOSE-HIDDEN", POTENTIAL, "No visible way to close the paywall",
                  "A hard paywall is allowed when the app has no free part. Otherwise a missing or hidden close reads as forcing a purchase.",
                  "Add a clear close (X) or 'Not now', at least 44×44 pt, visible from the start.", "5.6", GUIDELINES)
    else:
        e = closes[0]
        b = box_of(e, scr)
        small = b is not None and min(b[2], b[3]) < HARD_MIN_TAP_PT
        if e.get("contrast") == "low" or small or float(e.get("delay_s") or 0) > 3:
            c.add("PW-CLOSE-HIDDEN", POTENTIAL, "Close button is hard to see, tiny or delayed",
                  "Close controls that are faint, tiny or appear late read as manipulative.",
                  "Show the close button at once, full contrast, at least 44×44 pt.", "5.6", HIG_A11Y, where(e))
    if URGENCY_RE.search(alltext) or any(e.get("type") == "countdown" for e in els):
        c.add("PW-URGENCY", POTENTIAL, "Countdown or 'limited time' pressure",
              "Fake urgency (timers that reset, offers that never end) is a manipulative practice.",
              "Use a timer only when the offer really ends, and never reset it.", "5.6, 3.1.2", GUIDELINES)
    for e in els:
        if e.get("strikethrough") or e.get("role") == "was_price":
            c.add("PW-STRIKE-PRICE", POTENTIAL, "Struck-through 'was' price",
                  "The old price must be one you really charged; promoting a false price is grounds for removal.",
                  "Keep the strike-through only if that was the real recent price.", "2.3.1(a), 5.6", GUIDELINES, where(e))
            break
    ctas = [e for e in els if e.get("role") == "cta" or (e.get("type") == "button" and CTA_RE.search(text_of(e)))]
    pr_boxes = [box_of(e, scr) for e in prices]
    pr_boxes = [b for b in pr_boxes if b]
    for e in ctas:
        b = box_of(e, scr)
        if not b or PRICE_RE.search(text_of(e)) or not pr_boxes:
            continue
        nearest = min(gap(b, p) for p in pr_boxes)
        if nearest > 0.25 * scr["height"]:
            c.add("PW-CTA-HIDES-PRICE", POTENTIAL, "Buy button is far from the price",
                  "A 'Continue' or 'Try free' button with no price near it can hide what will be charged.",
                  "Put the billed price and period right above, below or inside the button.", "3.1.2, 5.6", SUBS, where(e))
            break
    if (scr.get("random_items") or LOOT_RE.search(alltext)) and not ODDS_RE.search(alltext):
        level = VIOLATION if scr.get("random_items") else POTENTIAL
        c.add("PW-LOOTBOX-ODDS", level, "Random paid items without odds",
              "Apps offering loot boxes or other random paid items must disclose the odds before purchase.",
              "Show the odds of each item type on this screen, before the buy button.", "3.1.1", GUIDELINES)
    if EXTPAY_RE.search(alltext):
        c.add("PW-EXTERNAL-PAY", POTENTIAL, "Another way to pay is offered",
              "Digital content must use In-App Purchase except in storefronts or programs where Apple allows other payments.",
              "Use In-App Purchase, or confirm the storefront rule or entitlement that allows this (see rules/07-payments.md).",
              "3.1.1, 3.1.1(a), 3.1.3", GUIDELINES)
    if scr.get("kids_app") and not scr.get("parental_gate"):
        c.add("PW-KIDS-GATE", POTENTIAL, "Kids app purchase with no parental gate shown",
              "Kids category apps must put purchases behind a parental gate.",
              "Add a parental gate before this screen or its buy button.", "1.3", GUIDELINES)
    c.note("Whether prices match your StoreKit products and App Store Connect")
    c.note("Whether Restore, Terms and Privacy links work")
    if trial:
        c.note("Whether the trial length matches the offer in App Store Connect and only eligible users see it")


# ---------------------------------------------------------------- ads

def check_ads(c, scr, els):
    ads = [e for e in els if e.get("type") == "ad"]
    if not ads:
        return
    W, H = scr["width"], scr["height"]
    screen_area = W * H if W and H else None
    surface = str(scr.get("surface", "app")).lower()
    if surface in BAD_SURFACES:
        c.add("AD-WRONG-SURFACE", VIOLATION, "Ad shown outside the main app",
              "Display ads are limited to the main app binary: not extensions, App Clips, widgets, notifications, keyboards or watchOS apps.",
              "Remove ads from this surface.", "2.5.18", GUIDELINES)
    if scr.get("kids_app"):
        c.add("AD-KIDS", VIOLATION, "Ads in a Kids category app",
              "Kids category apps should not include third-party advertising, except in limited cases.",
              "Remove third-party ads, or confirm the limited exception in guideline 1.3 applies.", "1.3", GUIDELINES)
    controls = [e for e in els if e.get("type") in ("control", "button", "tab_bar", "nav", "input", "keyboard", "link", "toggle")]
    contents = [e for e in els if e.get("type") in ("content", "text", "image", "video", "list")]
    closes = [e for e in els if e.get("type") == "close"]
    labels = [e for e in els if AD_LABEL_RE.match(text_of(e) or "")]
    small_ad_area = 0.0
    for ad in ads:
        ab = box_of(ad, scr)
        fmt = str(ad.get("format", "")).lower()
        full = fmt in FULLSCREEN_FORMATS or (ab and screen_area and area(ab) >= 0.6 * screen_area)
        # label
        lab = ad.get("labelled")
        if lab is None:
            lab = any(ab and box_of(l, scr) and inside(box_of(l, scr), ab, slack=6) for l in labels) or None
        if lab is False or lab is None:
            if full:
                c.add("AD-NOT-LABELLED", VIOLATION if lab is False else POTENTIAL,
                      "Full-screen ad not marked as an ad" if lab is False else "Can't see an 'Ad' label on the full-screen ad",
                      "Interstitial ads or ads that interrupt the user must clearly indicate that they are an ad.",
                      "Show an 'Ad' or 'Sponsored' label on the ad.", "2.5.18", GUIDELINES, where(ad))
            else:
                c.add("AD-NOT-LABELLED", POTENTIAL, "Ad may look like app content",
                      "Ads styled like your own content with no label can trick users into tapping.",
                      "Add an 'Ad' or 'Sponsored' label and style it differently from your content.", "2.5.18, 5.6", GUIDELINES, where(ad))
        if ad.get("mimics_system") or ad.get("fake_control"):
            c.add("AD-FAKE-CONTROL", VIOLATION, "Ad imitates a system alert or app control",
                  "Ads must not manipulate or trick users into tapping them.",
                  "Ask the ad network to block this creative, or drop that ad format.", "2.5.18, 5.6", GUIDELINES, where(ad))
        rating = str(ad.get("content_rating", "")).lower()
        if rating in ADULT_RATINGS and str(scr.get("age_rating", "")).strip() in LOW_AGE:
            c.add("AD-AGE-RATING", VIOLATION, "Ad content above the app's age rating",
                  "Ads must be appropriate for the app's age rating.",
                  "Set the ad network's max content rating to match the app's age rating.", "2.5.18", GUIDELINES, where(ad))
        moment = str(ad.get("interrupts", "")).lower()
        if moment in INTERRUPT_MOMENTS:
            c.add("AD-INTERRUPTS-TASK", POTENTIAL, "Ad interrupts a task (%s)" % moment,
                  "Guideline 2.5.18 targets ads that interrupt or block the user experience.",
                  "Show interstitials at natural breaks, never during %s." % moment, "2.5.18", GUIDELINES, where(ad))
        if full:
            mine = [e for e in closes if e.get("for") == ad.get("id")] or \
                   [e for e in closes if ab and box_of(e, scr) and inside(box_of(e, scr), ab, slack=4)]
            if not mine and ad.get("closable") is not True:
                c.add("AD-NO-CLOSE", VIOLATION, "Full-screen ad with no close or skip button",
                      "Interrupting ads must provide easily accessible and visible close/skip buttons.",
                      "Show a close (X) or Skip button.", "2.5.18", GUIDELINES, where(ad))
            for cl in mine:
                cb = box_of(cl, scr)
                if cb is not None:
                    side = min(cb[2], cb[3])
                    if side < HARD_MIN_TAP_PT:
                        c.add("AD-CLOSE-TOO-SMALL", VIOLATION, "Ad close button is %.0f pt, below 28 pt" % side,
                              "Close/skip buttons must be large enough to dismiss the ad easily. Apple's minimum hit target is 28×28 pt and the default is 44×44 pt.",
                              "Make the close hit area at least 44×44 pt.", "2.5.18", HIG_A11Y, where(cl))
                    elif side < MIN_TAP_PT:
                        c.add("AD-CLOSE-TOO-SMALL", POTENTIAL, "Ad close button is %.0f pt, under 44 pt" % side,
                              "Apple's default hit target is 44×44 pt.", "Make the close hit area at least 44×44 pt.",
                              "2.5.18", HIG_A11Y, where(cl))
                if cl.get("contrast") == "low" or cl.get("hidden"):
                    c.add("AD-CLOSE-HIDDEN", VIOLATION, "Ad close button is hard to see",
                          "Close/skip buttons must be visible.", "Use a high-contrast close button in a standard corner.",
                          "2.5.18", GUIDELINES, where(cl))
                if cl.get("opens_ad"):
                    c.add("AD-FAKE-CONTROL", VIOLATION, "Close button opens the ad",
                          "A close that opens the ad tricks users into tapping it.", "Make the close only close.",
                          "2.5.18, 5.6", GUIDELINES, where(cl))
                delay = float(cl.get("delay_s") or ad.get("close_delay_s") or 0)
                if delay > 5 and not ad.get("user_initiated"):
                    c.add("AD-CLOSE-DELAY", POTENTIAL, "Close appears only after %.0f s" % delay,
                          "Apple gives no number, but a close the user must wait for in an ad they didn't choose is hard to call 'easily accessible'.",
                          "Show close or skip sooner, or make this a rewarded ad the user chooses to watch.", "2.5.18", GUIDELINES, where(cl))
            if not mine and ad.get("closable") is True:
                c.note("Close button for %s wasn't marked on the image; check its size and contrast" % (ad.get("id") or "the ad"))
            continue
        if not ab:
            c.note("No box given for %s, so overlap checks were skipped" % (ad.get("id") or "an ad"))
            continue
        small_ad_area += area(ab)
        hit_ctrl = [e for e in controls if box_of(e, scr) and overlap(ab, box_of(e, scr)) > 1]
        for e in hit_ctrl:
            c.add("AD-COVERS-CONTROL", VIOLATION, "Ad overlaps a control",
                  "An ad on top of a button or bar makes users tap it by accident, which counts as tricking users into tapping and inflates clicks.",
                  "Move the ad so nothing interactive sits under or on it; keep at least 8 pt of space.",
                  "2.5.18, 3.2.2(iii)", GUIDELINES, "%s over %s" % (where(ad), where(e)))
        for e in controls:
            eb = box_of(e, scr)
            if e in hit_ctrl or not eb:
                continue
            if gap(ab, eb) < NEAR_PT:
                c.add("AD-NEAR-CONTROL", POTENTIAL, "Ad is within %d pt of a control" % NEAR_PT,
                      "Ads right next to buttons cause accidental taps.", "Add space or a divider between the ad and the control.",
                      "2.5.18, 3.2.2(iii)", GUIDELINES, "%s next to %s" % (where(ad), where(e)))
                break
        hit_content = [e for e in contents if box_of(e, scr) and overlap(ab, box_of(e, scr)) > 0.02 * area(ab)]
        if hit_content:
            level = VIOLATION if ad.get("closable") is False else POTENTIAL
            c.add("AD-COVERS-CONTENT", level, "Ad covers app content",
                  "Guideline 2.5.18 targets ads that block the user experience; such ads must at least be clearly labelled and easy to close.",
                  "Place the ad in its own space (below content, between list items) instead of on top of it.",
                  "2.5.18", GUIDELINES, "%s over %s" % (where(ad), where(hit_content[0])))
    if screen_area and small_ad_area > 0.25 * screen_area:
        c.add("AD-COVERAGE", POTENTIAL, "Ads take %.0f%% of the screen" % (100 * small_ad_area / screen_area),
              "Apps designed mainly to show ads are unacceptable.", "Show fewer or smaller ads on this screen.",
              "3.2.2(iii)", GUIDELINES)
    content_area = sum(area(box_of(e, scr)) for e in contents if box_of(e, scr))
    if content_area and small_ad_area > content_area:
        c.add("AD-COVERAGE", POTENTIAL, "More space for ads than for content",
              "Apps designed mainly to show ads are unacceptable.", "Give content more room than ads.", "3.2.2(iii)", GUIDELINES)
    rep = scr.get("ad_report_option")
    if rep is False:
        c.add("AD-NO-REPORT", VIOLATION, "No way to report an inappropriate ad",
              "Apps that contain ads must let users report inappropriate or age-inappropriate ads.",
              "Keep the ad network's info (i) / report option visible, or add 'Report this ad'.", "2.5.18", GUIDELINES)
    elif rep is None:
        c.add("AD-NO-REPORT", POTENTIAL, "Can't see a way to report the ad",
              "Apps with ads must let users report inappropriate ads; the option may be in the ad's (i) menu or settings.",
              "Confirm the report option exists; if not, add it.", "2.5.18", GUIDELINES)
    c.note("How long close/skip takes to appear and whether it works")
    c.note("What other ads the network serves, and whether ads also run in extensions or widgets")


# ---------------------------------------------------------------- permission pre-prompt

def check_preprompt(c, scr, els, texts):
    alltext = " \n".join(texts)
    if INCENTIVE_RE.search(alltext) or scr.get("incentive"):
        c.add("PP-INCENTIVE", VIOLATION, "Reward offered for allowing a permission",
              "Apps may not offer compensation or gate features on allowing tracking, notifications or location.",
              "Remove the reward; explain the benefit honestly instead.", "5.1.2(i)", PRIVACY_FAQ)
    buttons = [e for e in els if e.get("type") in ("button", "link", "close")]
    if not any(SKIP_RE.search(text_of(e)) for e in buttons) and not any(e.get("type") == "close" for e in els):
        c.add("PP-NO-SKIP", VIOLATION, "No way to continue without allowing",
              "Apps may not require enabling push, location or tracking to access functionality.",
              "Add 'Not now' and let the user continue.", "5.1.2(i)", GUIDELINES)
    if scr.get("mimics_system") or any(e.get("mimics_system") for e in els):
        c.add("PP-MIMICS-SYSTEM", VIOLATION, "Custom screen imitates the system permission alert",
              "Apps must not manipulate, trick, or force people to consent.",
              "Use your own style for the explanation and let iOS show the real alert.", "5.1.1(iv)", PRIVACY_FAQ)
    for e in buttons:
        if ALLOW_WORD_RE.search(text_of(e)):
            c.add("PP-ALLOW-WORDING", POTENTIAL, "Custom button says 'Allow' before the real prompt",
                  "Users may think they already answered; that can count as tricking them into consent.",
                  "Use 'Continue' and 'Not now' on your screen; leave 'Allow' to the system alert.", "5.1.1(iv)", PRIVACY_FAQ, where(e))
            break
    if not any(len(text_of(e)) > 25 and e.get("type") not in ("button", "link") for e in els):
        c.add("PP-NO-REASON", POTENTIAL, "No clear reason given",
              "Explaining before the prompt is allowed only if you are transparent about how the data is used.",
              "Say in one or two sentences what you use it for.", "5.1.1(iv)", PRIVACY_FAQ)
    if str(scr.get("permission", "")).lower() in ("notifications", "push") and MARKETING_RE.search(alltext) \
            and not OPTOUT_RE.search(alltext):
        c.add("PP-MARKETING-PUSH", POTENTIAL, "Asks for promotional notifications without an opt-out",
              "Push notifications for marketing need explicit opt-in consent and a way to opt out in the app.",
              "Say they can turn offers off in Settings, and add that switch.", "4.5.4", GUIDELINES)


# ---------------------------------------------------------------- driver

def check_screen(raw):
    scr = dict(raw)
    unit = str(scr.get("unit", "pt")).lower()
    scale = float(scr.get("scale") or 3)
    scr["_to_pt"] = 1.0 / scale if unit == "px" else 1.0
    scr["width"] = float(scr.get("width") or 0) * scr["_to_pt"]
    scr["height"] = float(scr.get("height") or 0) * scr["_to_pt"]
    els = [e for e in scr.get("elements", []) if isinstance(e, dict)]
    texts = [text_of(e) for e in els if text_of(e)]
    kind = str(scr.get("kind", "")).lower()
    c = Checker(scr)
    alltext = " \n".join(texts)
    if FORCED_STORE_RE.search(alltext) or scr.get("forced_store_action"):
        c.add("AD-REWARD-FORCED", VIOLATION, "Store action required to unlock something",
              "Apps must not force users to rate, review or download other apps to access functionality; rewarding watching an ad is fine.",
              "Remove the requirement; use SKStoreReviewController / requestReview for ratings.", "3.2.2(x)", GUIDELINES)
    if kind in ("paywall", "iap", "purchase", "store", "subscription") or scr.get("sells"):
        check_paywall(c, scr, els, texts)
    if any(e.get("type") == "ad" for e in els) or kind in ("ad", "interstitial", "ads"):
        if not any(e.get("type") == "ad" for e in els):
            c.note("Screen is marked as an ad screen but no ad element was described")
        check_ads(c, scr, els)
    if kind in ("permission_preprompt", "preprompt", "permission"):
        check_preprompt(c, scr, els, texts)
    if not scr.get("width") or not scr.get("height"):
        c.note("Screen size not given, so size and coverage checks were limited")
    if str(scr.get("source", "")).lower() == "design":
        c.note("This is a design, not the running app; check the build matches it")
    worst = max([RANK[f["verdict"]] for f in c.findings] or [0])
    verdict = {0: OK, 1: POTENTIAL, 2: VIOLATION}[worst]
    order = sorted(c.findings, key=lambda f: -RANK[f["verdict"]])
    return {"name": scr.get("name") or scr.get("file") or "screen", "kind": kind or "other",
            "file": scr.get("file", ""), "verdict": verdict, "findings": order, "cannot_check": c.cannot}


def load(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict) and "screens" in data:
        return data["screens"]
    return data if isinstance(data, list) else [data]


ICON = {VIOLATION: "🔴", POTENTIAL: "🟠", OK: "🟢"}


def render_md(results):
    out = ["# Screen review", "",
           "_Pre-check against Apple's App Review Guidelines and Human Interface Guidelines. Not an Apple review decision._", ""]
    for r in results:
        out.append("## %s %s: **%s**" % (ICON[r["verdict"]], r["name"], r["verdict"]))
        out.append("")
        meta = "Type: %s" % r["kind"]
        if r["file"]:
            meta += " · File: `%s`" % r["file"]
        out += [meta, ""]
        if not r["findings"]:
            out += ["Nothing in the checklist is wrong on what this image shows.", ""]
        for f in r["findings"]:
            out.append("- **%s %s** (`%s`, %s)" % (ICON[f["verdict"]], f["title"], f["id"], f["verdict"]))
            if f["where"]:
                out.append("  - Where: %s" % f["where"])
            out.append("  - Why: %s" % f["why"])
            out.append("  - Fix: %s" % f["fix"])
            out.append("  - Guideline: %s · %s" % (f["guideline"], f["source"]))
        if r["cannot_check"]:
            if out[-1] != "":
                out.append("")
            out.append("What this image can't show:")
            out += ["- %s" % t for t in r["cannot_check"]]
        out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check paywall, ad and permission screens against Apple's rules.")
    ap.add_argument("observations", help="JSON file describing one screen or {\"screens\": [...]}")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out")
    ap.add_argument("--fail-on", choices=("violation", "potential"))
    a = ap.parse_args(argv)
    try:
        screens = load(a.observations)
    except (OSError, ValueError) as exc:
        print("Can't read %s: %s" % (a.observations, exc), file=sys.stderr)
        return 2
    results = [check_screen(s) for s in screens if isinstance(s, dict)]
    text = json.dumps({"screens": results}, indent=2, ensure_ascii=False) if a.format == "json" else render_md(results)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    else:
        sys.stdout.write(text + "\n")
    worst = max([RANK[r["verdict"]] for r in results] or [0])
    if a.fail_on == "violation" and worst >= 2:
        return 1
    if a.fail_on == "potential" and worst >= 1:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
