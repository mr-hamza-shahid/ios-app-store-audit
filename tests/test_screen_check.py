"""Tests for the screenshot and design checker (paywalls, ads, permission pre-prompts)."""
import glob
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCANNER_DIR = os.path.join(REPO, "skills", "app-store-audit", "scanner")
sys.path.insert(0, SCANNER_DIR)
import screen_check as sc  # noqa: E402

CHECKER = os.path.join(SCANNER_DIR, "screen_check.py")
EXAMPLES = os.path.join(REPO, "examples", "screens")
TEMPLATE_EXAMPLE = os.path.join(REPO, "skills", "app-store-audit", "templates", "screen-observations.example.json")


def run(screen):
    return sc.check_screen(screen)


def ids(result):
    return {f["id"] for f in result["findings"]}


def levels(result, fid):
    return {f["verdict"] for f in result["findings"] if f["id"] == fid}


def good_paywall(**extra):
    with open(os.path.join(EXAMPLES, "good-paywall.json"), encoding="utf-8") as fh:
        s = json.load(fh)
    s.update(extra)
    return s


def drop(screen, text):
    screen = json.loads(json.dumps(screen))
    screen["elements"] = [e for e in screen["elements"] if text not in sc.text_of(e)]
    return screen


class TestPaywall(unittest.TestCase):
    def test_good_paywall_is_ok(self):
        r = run(good_paywall())
        self.assertEqual(r["verdict"], sc.OK, r["findings"])
        self.assertTrue(r["cannot_check"])

    def test_missing_restore_terms_privacy(self):
        s = drop(drop(drop(good_paywall(), "Restore"), "Terms"), "Privacy")
        r = run(s)
        self.assertEqual(r["verdict"], sc.VIOLATION)
        self.assertTrue({"PW-NO-RESTORE", "PW-NO-TERMS", "PW-NO-PRIVACY"} <= ids(r))

    def test_breakdown_bigger_than_billed(self):
        s = good_paywall()
        for e in s["elements"]:
            if e.get("role") == "breakdown_price":
                e["size"] = 40
        self.assertEqual(levels(run(s), "PW-BILLED-NOT-PROMINENT"), {sc.VIOLATION})

    def test_breakdown_same_size_is_potential(self):
        s = good_paywall()
        for e in s["elements"]:
            if e.get("role") == "breakdown_price":
                e["size"] = 28
        self.assertEqual(levels(run(s), "PW-BILLED-NOT-PROMINENT"), {sc.POTENTIAL})

    def test_no_price_at_all(self):
        s = {"kind": "paywall", "width": 393, "height": 852, "elements": [
            {"type": "button", "text": "Unlock everything"}, {"type": "link", "text": "Restore"},
            {"type": "link", "text": "Terms"}, {"type": "link", "text": "Privacy"}]}
        self.assertIn("PW-NO-PRICE", ids(run(s)))

    def test_price_without_period(self):
        s = {"kind": "paywall", "width": 393, "height": 852, "elements": [
            {"type": "text", "text": "$9.99", "role": "billed_price", "size": 28},
            {"type": "link", "text": "Restore Purchases"}, {"type": "link", "text": "Terms of Use"},
            {"type": "link", "text": "Privacy Policy"}]}
        self.assertIn("PW-NO-PERIOD", ids(run(s)))

    def test_trial_without_length(self):
        s = good_paywall()
        for e in s["elements"]:
            if e.get("role") == "disclosure":
                e["text"] = "Start your free trial, then $49.99 per year. Renews automatically. Cancel anytime."
            if e.get("role") == "cta":
                e["text"] = "Start free trial"
        self.assertIn("PW-TRIAL-TERMS", ids(run(s)))

    def test_three_day_subscription_is_too_short(self):
        s = good_paywall()
        s["elements"].append({"type": "text", "text": "3-day plan $1.99, renews automatically", "size": 15})
        self.assertIn("PW-PERIOD-TOO-SHORT", ids(run(s)))

    def test_three_day_trial_is_not_a_short_subscription(self):
        s = good_paywall()
        s["elements"].append({"type": "text", "text": "3-day free trial included", "size": 15})
        self.assertNotIn("PW-PERIOD-TOO-SHORT", ids(run(s)))

    def test_preselected_trial_toggle_and_urgency(self):
        s = good_paywall()
        s["elements"] += [{"type": "toggle", "text": "Enable free trial", "on": True},
                          {"type": "countdown", "text": "Offer ends in 04:59"}]
        r = run(s)
        self.assertIn("PW-PRESELECTED", ids(r))
        self.assertIn("PW-URGENCY", ids(r))

    def test_small_print_below_11pt(self):
        s = good_paywall()
        for e in s["elements"]:
            if e.get("role") == "disclosure":
                e["size"] = 9
        self.assertIn("PW-SMALL-PRINT", ids(run(s)))

    def test_pixels_are_converted_with_scale(self):
        s = good_paywall()
        s.update({"unit": "px", "scale": 3, "width": 1179, "height": 2556})
        for e in s["elements"]:
            if "size" in e:
                e["size"] *= 3
            if "box" in e:
                e["box"] = [v * 3 for v in e["box"]]
        self.assertEqual(run(s)["verdict"], sc.OK)

    def test_hard_paywall_without_close_is_fine_when_no_free_part(self):
        s = drop(good_paywall(has_free_part=False), "")  # copy
        s["elements"] = [e for e in s["elements"] if e.get("type") != "close"]
        self.assertNotIn("PW-CLOSE-HIDDEN", ids(run(s)))
        s["has_free_part"] = True
        self.assertIn("PW-CLOSE-HIDDEN", ids(run(s)))

    def test_loot_box_without_odds(self):
        s = good_paywall(random_items=True)
        s["elements"].append({"type": "button", "text": "Open mystery chest $1.99"})
        self.assertEqual(levels(run(s), "PW-LOOTBOX-ODDS"), {sc.VIOLATION})
        s["elements"].append({"type": "text", "text": "Odds: legendary 1%, rare 9%, common 90%"})
        self.assertNotIn("PW-LOOTBOX-ODDS", ids(run(s)))

    def test_external_payment_button(self):
        s = good_paywall()
        s["elements"].append({"type": "button", "text": "Pay with card (save 20%)"})
        self.assertIn("PW-EXTERNAL-PAY", ids(run(s)))


def ad_screen(*elements, **extra):
    s = {"kind": "content", "unit": "pt", "width": 393, "height": 852, "ad_report_option": True,
         "elements": list(elements)}
    s.update(extra)
    return s


class TestAds(unittest.TestCase):
    def test_banner_over_tab_bar(self):
        r = run(ad_screen({"id": "b", "type": "ad", "format": "banner", "labelled": True, "box": [0, 700, 393, 100]},
                          {"type": "tab_bar", "box": [0, 770, 393, 82]}))
        self.assertEqual(levels(r, "AD-COVERS-CONTROL"), {sc.VIOLATION})
        self.assertEqual(r["verdict"], sc.VIOLATION)

    def test_banner_next_to_button(self):
        r = run(ad_screen({"id": "b", "type": "ad", "format": "banner", "labelled": True, "box": [0, 700, 393, 60]},
                          {"type": "button", "text": "Play", "box": [100, 764, 193, 44]}))
        self.assertIn("AD-NEAR-CONTROL", ids(r))
        self.assertNotIn("AD-COVERS-CONTROL", ids(r))

    def test_banner_over_content_unclosable_is_violation(self):
        r = run(ad_screen({"id": "b", "type": "ad", "format": "banner", "labelled": True, "closable": False,
                           "box": [20, 300, 353, 250]},
                          {"type": "content", "box": [0, 100, 393, 600]}))
        self.assertEqual(levels(r, "AD-COVERS-CONTENT"), {sc.VIOLATION})
        self.assertIn("AD-COVERAGE", ids(r))

    def test_native_ad_with_sponsored_label_is_ok(self):
        with open(os.path.join(EXAMPLES, "good-ad-screen.json"), encoding="utf-8") as fh:
            self.assertEqual(run(json.load(fh))["verdict"], sc.OK)

    def test_unlabelled_native_ad_is_potential(self):
        r = run(ad_screen({"id": "n", "type": "ad", "format": "native", "labelled": False, "box": [16, 350, 361, 180]}))
        self.assertEqual(levels(r, "AD-NOT-LABELLED"), {sc.POTENTIAL})

    def test_interstitial_close_sizes(self):
        def inter(side, **cl):
            close = {"type": "close", "for": "i", "box": [330, 50, side, side]}
            close.update(cl)
            return run(ad_screen({"id": "i", "type": "ad", "format": "interstitial", "labelled": True,
                                  "box": [0, 0, 393, 852]}, close))
        self.assertEqual(levels(inter(20), "AD-CLOSE-TOO-SMALL"), {sc.VIOLATION})
        self.assertEqual(levels(inter(32), "AD-CLOSE-TOO-SMALL"), {sc.POTENTIAL})
        self.assertNotIn("AD-CLOSE-TOO-SMALL", ids(inter(44)))
        self.assertEqual(inter(44)["verdict"], sc.OK)
        self.assertIn("AD-FAKE-CONTROL", ids(inter(44, opens_ad=True)))
        self.assertIn("AD-CLOSE-HIDDEN", ids(inter(44, contrast="low")))
        self.assertIn("AD-CLOSE-DELAY", ids(inter(44, delay_s=12)))

    def test_rewarded_ad_user_chose_may_delay_close(self):
        r = run(ad_screen({"id": "r", "type": "ad", "format": "rewarded", "labelled": True, "user_initiated": True,
                           "box": [0, 0, 393, 852]},
                          {"type": "close", "for": "r", "delay_s": 30, "box": [330, 50, 44, 44]}))
        self.assertNotIn("AD-CLOSE-DELAY", ids(r))

    def test_interstitial_without_close_or_label(self):
        r = run(ad_screen({"id": "i", "type": "ad", "format": "interstitial", "labelled": False, "box": [0, 0, 393, 852]}))
        self.assertTrue({"AD-NO-CLOSE", "AD-NOT-LABELLED"} <= ids(r))
        self.assertEqual(levels(r, "AD-NOT-LABELLED"), {sc.VIOLATION})

    def test_report_option(self):
        ad = {"id": "b", "type": "ad", "format": "banner", "labelled": True, "box": [0, 0, 393, 50]}
        self.assertEqual(levels(run(ad_screen(ad, ad_report_option=False)), "AD-NO-REPORT"), {sc.VIOLATION})
        self.assertEqual(levels(run(ad_screen(ad, ad_report_option=None)), "AD-NO-REPORT"), {sc.POTENTIAL})
        self.assertNotIn("AD-NO-REPORT", ids(run(ad_screen(ad))))

    def test_kids_surface_and_age_rating(self):
        ad = {"id": "b", "type": "ad", "format": "banner", "labelled": True, "content_rating": "gambling",
              "box": [0, 0, 393, 50]}
        r = run(ad_screen(ad, kids_app=True, surface="widget", age_rating="4+"))
        self.assertTrue({"AD-KIDS", "AD-WRONG-SURFACE", "AD-AGE-RATING"} <= ids(r))

    def test_forced_rating_for_reward(self):
        r = run(ad_screen({"type": "text", "text": "Rate us 5 stars to unlock the bonus level"}))
        self.assertIn("AD-REWARD-FORCED", ids(r))


class TestPreprompt(unittest.TestCase):
    def test_bad_preprompt(self):
        with open(os.path.join(EXAMPLES, "bad-preprompt.json"), encoding="utf-8") as fh:
            r = run(json.load(fh))
        self.assertTrue({"PP-INCENTIVE", "PP-NO-SKIP", "PP-ALLOW-WORDING"} <= ids(r))

    def test_honest_preprompt_is_ok(self):
        s = {"kind": "permission_preprompt", "permission": "tracking", "width": 393, "height": 852, "elements": [
            {"type": "text", "text": "We use this to show ads that match your interests. You can change it later in Settings."},
            {"type": "button", "text": "Continue"}, {"type": "button", "text": "Not now"}]}
        self.assertEqual(run(s)["verdict"], sc.OK, run(s)["findings"])

    def test_marketing_push_without_opt_out(self):
        s = {"kind": "permission_preprompt", "permission": "notifications", "elements": [
            {"type": "text", "text": "Turn on notifications to hear about our latest deals and offers."},
            {"type": "button", "text": "Continue"}, {"type": "button", "text": "Not now"}]}
        self.assertIn("PP-MARKETING-PUSH", ids(run(s)))


class TestCli(unittest.TestCase):
    def test_examples_and_template_run_and_fail_on(self):
        files = sorted(glob.glob(os.path.join(EXAMPLES, "*.json"))) + [TEMPLATE_EXAMPLE]
        self.assertGreaterEqual(len(files), 5)
        for f in files:
            out = subprocess.run([sys.executable, "-I", CHECKER, f, "--format", "json"],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            data = json.loads(out.stdout)
            for scr in data["screens"]:
                self.assertIn(scr["verdict"], (sc.OK, sc.POTENTIAL, sc.VIOLATION))
                for fnd in scr["findings"]:
                    for key in ("id", "verdict", "title", "why", "fix", "guideline", "source"):
                        self.assertTrue(fnd[key], (f, fnd))
                    self.assertTrue(fnd["source"].startswith("https://developer.apple.com/"))
        bad = os.path.join(EXAMPLES, "bad-paywall.json")
        good = os.path.join(EXAMPLES, "good-paywall.json")
        self.assertEqual(subprocess.run([sys.executable, "-I", CHECKER, bad, "--fail-on", "violation"],
                                        capture_output=True).returncode, 1)
        self.assertEqual(subprocess.run([sys.executable, "-I", CHECKER, good, "--fail-on", "potential"],
                                        capture_output=True).returncode, 0)

    def test_markdown_says_not_apple_decision(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "r.md")
            subprocess.run([sys.executable, "-I", CHECKER, os.path.join(EXAMPLES, "bad-ad-screens.json"), "--out", out],
                           check=True)
            with open(out, encoding="utf-8") as fh:
                text = fh.read()
        self.assertIn("Not an Apple review decision", text)
        self.assertIn("What this image can't show", text)

    def test_bad_json_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.json")
            with open(p, "w") as fh:
                fh.write("{not json")
            self.assertEqual(subprocess.run([sys.executable, "-I", CHECKER, p], capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
