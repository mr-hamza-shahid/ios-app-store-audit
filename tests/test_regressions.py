"""Regression tests for false positives found on real open-source apps, and for the repo's helper scripts."""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_scanner import AS_OF, REPO, SCANNER, Base, ids, plist, scan, write  # noqa: E402

VALIDATOR = os.path.join(REPO, "skills", "app-store-audit", "scanner", "validate_report.py")
DEADLINES = os.path.join(REPO, "scripts", "check_deadlines.py")


class TestRealAppFalsePositives(Base):
    def test_swiftdata_creation_date_is_not_a_file_timestamp_api(self):
        swift = ("import SwiftUI\nimport SwiftData\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"
                 "@Model final class Note { var creationDate: Date = .now }\nlet n = Note(); print(n.creationDate)\n")
        self.assertNotIn("PM-UNDECLARED-FILETIMESTAMP", ids(scan(self.native(swift=swift))))

    def test_file_attributes_call_is_a_file_timestamp_api(self):
        swift = ("import SwiftUI\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"
                 "let v = try? URL(fileURLWithPath: \"/x\").resourceValues(forKeys: [.contentModificationDateKey])\n")
        self.assertIn("PM-UNDECLARED-FILETIMESTAMP", ids(scan(self.native(swift=swift))))

    def test_debug_and_beta_icon_sets_are_skipped(self):
        root = self.native()
        icon = json.dumps({"images": [{"size": "1024x1024", "idiom": "universal"}]})
        write(root, "App/Assets.xcassets/AppIcon-Debug.appiconset/Contents.json", icon)
        write(root, "App/Assets.xcassets/AppIcon-Beta.appiconset/Contents.json", icon)
        write(root, "Widget/Assets.xcassets/AppIcon.appiconset/Contents.json", icon)
        self.assertNotIn("ICON-1024-MISSING", ids(scan(root)))

    def test_main_plist_prefers_release_over_alpha(self):
        root = self.native()
        write(root, "App/Alpha-Info.plist", plist({"CFBundleIdentifier": "x", "UILaunchStoryboardName": "L",
                                                  "NSAppTransportSecurity": {"NSAllowsArbitraryLoads": True}}))
        r = scan(root)
        self.assertEqual(r["info_plist"], "App/Info.plist")
        self.assertNotIn("ATS-ARBITRARY", ids(r))

    def test_hidden_feature_regex_is_case_sensitive(self):
        swift = ("import SwiftUI\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"
                 "let shaReViewMode = 1\n")
        self.assertNotIn("HIDDEN-FEATURES", ids(scan(self.native(swift=swift))))

    def test_dev_url_is_verify_not_blocker(self):
        swift = ("import SwiftUI\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"
                 "let api = \"http://localhost:8080/api\"\n")
        r = scan(self.native(swift=swift))
        dev = [f for f in r["findings"] if f["id"] == "DEV-URL"]
        self.assertEqual(len(dev), 1)
        self.assertEqual(dev[0]["bucket"], "verify")

    def test_secret_value_needs_letters_and_digits(self):
        swift = ("import SwiftUI\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"
                 "let privateKey = \"notifications_private_key_name\"\n")
        self.assertNotIn("SECRETS", ids(scan(self.native(swift=swift))))


class TestHelperScripts(unittest.TestCase):
    def test_scanner_report_passes_validator(self):
        sample = os.path.join(REPO, "examples", "bad-sample-app")
        out = os.path.join(os.path.dirname(VALIDATOR), "..", "..", "..", "tests", "_report.md")
        try:
            subprocess.run([sys.executable, SCANNER, sample, "--as-of", AS_OF, "--out", out], check=True, capture_output=True)
            r = subprocess.run([sys.executable, VALIDATOR, out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
        finally:
            if os.path.exists(out):
                os.remove(out)

    def test_validator_rejects_half_report(self):
        sys.path.insert(0, os.path.dirname(VALIDATOR))
        import validate_report
        problems = validate_report.check("# Report\n\n### Something `PM-MISSING`\n\n- **Why:** x\n")
        self.assertTrue(any("verdict" in p.lower() for p in problems))
        self.assertTrue(any("Fix" in p for p in problems))

    def test_check_deadlines_flags_month_dates_close_by(self):
        r = subprocess.run([sys.executable, DEADLINES, "--today=2027-03-01", "--strict"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("sdk_27", r.stdout)
        r = subprocess.run([sys.executable, DEADLINES, "--today=" + AS_OF, "--strict"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
