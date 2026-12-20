"""Tests for the App Store audit scanner. Run: python3 -m unittest discover -s tests -v"""

import json
import os
import plistlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SCANNER_DIR = os.path.join(REPO, "skills", "app-store-audit", "scanner")
SCANNER = os.path.join(SCANNER_DIR, "app_store_audit.py")
sys.path.insert(0, SCANNER_DIR)

import app_store_audit as asa  # noqa: E402
import artifact  # noqa: E402

AS_OF = "2026-12-17"


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = "wb" if isinstance(text, bytes) else "w"
    with open(path, mode) as fh:
        fh.write(text)
    return path


def plist(d):
    return plistlib.dumps(d).decode()


def scan(root, *extra):
    out = subprocess.run([sys.executable, SCANNER, root, "--format", "json", "--as-of", AS_OF] + list(extra),
                         capture_output=True, text=True)
    if out.returncode not in (0, 1):
        raise AssertionError("scanner failed: %s\n%s" % (out.returncode, out.stderr))
    return json.loads(out.stdout)


def ids(report):
    return {f["id"] for f in report["findings"]}


def make_macho(platform=2, minos=(15, 0), sdk=(26, 0), entitlements=None, dylibs=(), extra=b""):
    """A minimal thin arm64 Mach-O with LC_BUILD_VERSION, dylibs and an entitlements code signature."""
    cmds = []
    ver = lambda t: (t[0] << 16) | (t[1] << 8)
    cmds.append(struct.pack("<IIIIII", 0x32, 24, platform, ver(minos), ver(sdk), 0))
    for d in dylibs:
        name = d.encode() + b"\x00"
        size = 24 + len(name)
        size += (8 - size % 8) % 8
        cmds.append(struct.pack("<IIIIII", 0xC, size, 24, 0, 0, 0) + name.ljust(size - 24, b"\x00"))
    sig = b""
    if entitlements is not None:
        ent = plistlib.dumps(entitlements)
        blob = struct.pack(">II", 0xFADE7171, 8 + len(ent)) + ent
        sig = struct.pack(">III", 0xFADE0CC0, 12 + 8 + len(blob), 1) + struct.pack(">II", 5, 20) + blob
    header_size = 32 + sum(len(c) for c in cmds) + (16 if sig else 0)
    body = extra
    sig_off = header_size + len(body)
    if sig:
        cmds.append(struct.pack("<IIII", 0x1D, 16, sig_off, len(sig)))
    lc = b"".join(cmds)
    header = struct.pack("<IiiIIIII", 0xFEEDFACF, 0x0100000C, 0, 2, len(cmds), len(lc), 0, 0)
    return header + lc + body + sig


def make_ipa(path, info, macho, files=None):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Payload/Demo.app/Info.plist", plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
        z.writestr("Payload/Demo.app/" + info["CFBundleExecutable"], macho)
        for name, data in (files or {}).items():
            z.writestr("Payload/Demo.app/" + name, data)


GOOD_INFO = {
    "CFBundleIdentifier": "com.example.good", "CFBundleExecutable": "Demo", "UILaunchScreen": {},
    "UIApplicationSceneManifest": {"UIApplicationSupportsMultipleScenes": False},
    "ITSAppUsesNonExemptEncryption": False,
    "UISupportedInterfaceOrientations~ipad": ["UIInterfaceOrientationPortrait", "UIInterfaceOrientationPortraitUpsideDown",
                                              "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"],
}
GOOD_MANIFEST = {"NSPrivacyTracking": False, "NSPrivacyAccessedAPITypes": [
    {"NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategoryUserDefaults", "NSPrivacyAccessedAPITypeReasons": ["CA92.1"]}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="asa-test-")
        self.tmp = self.base

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def native(self, info_extra=None, pbx_target="16.0", swift=None, manifest=GOOD_MANIFEST):
        self.tmp = tempfile.mkdtemp(prefix="app-", dir=self.base)
        info = dict(GOOD_INFO)
        info.update(info_extra or {})
        write(self.tmp, "App/Info.plist", plist(info))
        write(self.tmp, "App.xcodeproj/project.pbxproj",
              "{\n\t\t\tbuildSettings = {\n\t\t\t\tINFOPLIST_FILE = App/Info.plist;\n\t\t\t\tIPHONEOS_DEPLOYMENT_TARGET = %s;\n"
              "\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = com.example.good;\n\t\t\t\tPRODUCT_NAME = App;\n\t\t\t\tTARGETED_DEVICE_FAMILY = \"1,2\";\n"
              "\t\t\t};\n/* PrivacyInfo.xcprivacy in Resources */\n}\n" % pbx_target)
        if manifest is not None:
            write(self.tmp, "App/PrivacyInfo.xcprivacy", plist(manifest))
        write(self.tmp, "App/App.swift", swift or "import SwiftUI\n@main\nstruct DemoApp: App {\n var body: some Scene { WindowGroup { Text(\"Hi\") } }\n}\n")
        return self.tmp


class TestNative(Base):
    def test_clean_swiftui_app_is_ready(self):
        r = scan(self.native())
        now = [f for f in r["findings"] if f["bucket"] == "now"]
        self.assertEqual(now, [], now)
        self.assertNotIn("UISCENE", ids(r))
        self.assertIn(r["verdict"], ("Ready", "Ready after checks"))

    def test_bad_sample_expected_ids(self):
        sample = os.path.join(REPO, "examples", "bad-sample-app")
        r = scan(sample)
        with open(os.path.join(sample, "expected-findings.txt")) as fh:
            expected = {l.strip() for l in fh if l.strip() and not l.startswith("#")}
        missing = expected - ids(r)
        self.assertFalse(missing, "missing: %s" % sorted(missing))
        self.assertEqual(r["verdict"], "Not ready")

    def test_deployment_target(self):
        r = scan(self.native(pbx_target="12.0"))
        self.assertIn("TARGET-BELOW-13", ids(r))
        self.assertIn("TARGET-BELOW-15", ids(r))
        r = scan(self.native(pbx_target="14.0"))
        self.assertNotIn("TARGET-BELOW-13", ids(r))
        f = [x for x in r["findings"] if x["id"] == "TARGET-BELOW-15"][0]
        self.assertEqual(f["bucket"], "soon")

    def test_release_date_moves_deadline_to_now(self):
        r = scan(self.native(pbx_target="14.0"), "--release-date", "2027-05-01")
        f = [x for x in r["findings"] if x["id"] == "TARGET-BELOW-15"][0]
        self.assertEqual(f["bucket"], "now")

    def test_uikit_without_scene(self):
        swift = "import UIKit\n@main\nclass AppDelegate: UIResponder, UIApplicationDelegate {\n var window: UIWindow?\n}\n"
        info = dict(GOOD_INFO)
        info.pop("UIApplicationSceneManifest")
        root = self.native(swift=swift)
        write(root, "App/Info.plist", plist(info))
        self.assertIn("UISCENE", ids(scan(root)))

    def test_missing_and_vague_usage_strings(self):
        swift = ("import SwiftUI\nimport AVFoundation\nimport CoreLocation\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"
                 "let s = AVCaptureSession()\nlet m = CLLocationManager()\n")
        r = scan(self.native(info_extra={"NSCameraUsageDescription": "This app needs camera access"}, swift=swift))
        self.assertIn("PERM-VAGUE-CAMERA", ids(r))
        self.assertIn("PERM-MISSING-LOCATIONWHENINUSE", ids(r))
        r2 = scan(self.native(info_extra={"NSCameraUsageDescription": "Scan the barcode on a receipt to add it to your expenses."}, swift=swift))
        self.assertNotIn("PERM-VAGUE-CAMERA", ids(r2))

    def test_privacy_manifest_checks(self):
        swift = "import SwiftUI\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\nlet t = ProcessInfo.processInfo.systemUptime\n"
        r = scan(self.native(swift=swift))
        self.assertIn("PM-UNDECLARED-SYSTEMBOOTTIME", ids(r))
        bad = {"NSPrivacyAccessedAPITypes": [{"NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategoryUserDefaults",
                                              "NSPrivacyAccessedAPITypeReasons": ["35F9.1"]}]}
        self.assertIn("PM-BAD-REASON", ids(scan(self.native(manifest=bad))))
        self.assertIn("PM-MISSING", ids(scan(self.native(swift=swift, manifest=None))))

    def test_account_deletion_and_siwa(self):
        swift = ("import SwiftUI\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"
                 "func reg() { Auth.auth().createUser(withEmail: e, password: p) }\nfunc g() { GIDSignIn.sharedInstance.signIn() }\n")
        r = scan(self.native(swift=swift))
        self.assertIn("ACCOUNT-DELETION", ids(r))
        self.assertIn("SIWA-MISSING", ids(r))
        swift2 = swift + "func del() { Auth.auth().currentUser?.delete() }\nlet p = ASAuthorizationAppleIDProvider()\nlet x = \"Privacy Policy\"\n"
        r2 = scan(self.native(swift=swift2))
        self.assertNotIn("ACCOUNT-DELETION", ids(r2))
        self.assertNotIn("SIWA-MISSING", ids(r2))

    def test_ignore_with_expiry(self):
        root = self.native(pbx_target="14.0")
        write(root, ".app-store-audit.json", json.dumps({"ignore": [
            {"id": "TARGET-BELOW-15", "reason": "moving in Feb", "until": "2027-02-01"},
            {"id": "SDK-27", "reason": "old", "until": "2026-01-01"}]}))
        r = scan(root)
        self.assertNotIn("TARGET-BELOW-15", ids(r))
        self.assertIn("SDK-27", ids(r))
        self.assertEqual(r["ignore_expired"][0]["id"], "SDK-27")

    def test_sarif_and_fail_on(self):
        root = self.native(pbx_target="12.0")
        out = subprocess.run([sys.executable, SCANNER, root, "--format", "sarif", "--as-of", AS_OF, "--fail-on", "now"],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 1)
        s = json.loads(out.stdout)
        self.assertEqual(s["version"], "2.1.0")
        self.assertTrue(any(r["ruleId"] == "TARGET-BELOW-13" for r in s["runs"][0]["results"]))

    def test_icon_alpha(self):
        import zlib
        def chunk(t, d):
            return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
        def png(ct, alpha=b"\x80"):
            px = b"\xff\xff\xff" + (alpha if ct == 6 else b"")
            raw = b"".join(b"\x00" + px * 4 for _ in range(4))
            return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, ct, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
        root = self.native()
        write(root, "App/Assets.xcassets/AppIcon.appiconset/Contents.json",
              json.dumps({"images": [{"size": "1024x1024", "filename": "i.png", "idiom": "universal"}]}))
        write(root, "App/Assets.xcassets/AppIcon.appiconset/i.png", png(6))
        self.assertIn("ICON-ALPHA", ids(scan(root)))
        write(root, "App/Assets.xcassets/AppIcon.appiconset/i.png", png(6, b"\xff"))
        found = ids(scan(root))
        self.assertNotIn("ICON-ALPHA", found)
        self.assertIn("ICON-ALPHA-CHANNEL", found)
        write(root, "App/Assets.xcassets/AppIcon.appiconset/i.png", png(2))
        found = ids(scan(root))
        self.assertNotIn("ICON-ALPHA", found)
        self.assertNotIn("ICON-ALPHA-CHANNEL", found)

    def test_secrets_not_copied(self):
        swift = ("import SwiftUI\n@main\nstruct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"
                 "let k = \"sk_" "live_abcdefghijklmnopqrstuvwxyz123456\"\n")
        out = subprocess.run([sys.executable, SCANNER, self.native(swift=swift), "--as-of", AS_OF], capture_output=True, text=True)
        self.assertIn("SECRETS", out.stdout)
        self.assertNotIn("abcdefghijklmnop", out.stdout)

    def test_drafts(self):
        root = self.native(info_extra={"UIBackgroundModes": ["audio"]})
        pl = os.path.join(self.tmp, "pl.md")
        rn = os.path.join(self.tmp, "rn.md")
        subprocess.run([sys.executable, SCANNER, root, "--as-of", AS_OF, "--privacy-label", pl, "--review-notes", rn],
                       capture_output=True, text=True)
        with open(pl) as fh:
            self.assertIn("App Privacy", fh.read())
        with open(rn) as fh:
            self.assertIn("Background modes", fh.read())


class TestArtifact(Base):
    def test_parse_macho_and_entitlements(self):
        m = make_macho(entitlements={"get-task-allow": True, "aps-environment": "development"},
                       dylibs=["/System/Library/PrivateFrameworks/Foo.framework/Foo"])
        mo = artifact.parse_macho(m)
        self.assertEqual(mo["platform"], "ios")
        self.assertEqual(mo["minos"], "15.0")
        self.assertEqual(mo["sdk"], "26.0")
        self.assertEqual(mo["archs"], ["arm64"])
        self.assertTrue(mo["entitlements"]["get-task-allow"])
        self.assertIn("/System/Library/PrivateFrameworks/Foo.framework/Foo", mo["dylibs"])

    def test_ipa_checks(self):
        root = self.native()
        ipa = os.path.join(self.tmp, "Demo.ipa")
        macho = make_macho(platform=7, minos=(12, 0), sdk=(18, 0), entitlements={"get-task-allow": True},
                           extra=b"\x00_mach_absolute_time\x00\x00_OBJC_CLASS_$_UIWebView\x00")
        make_ipa(ipa, GOOD_INFO, macho, {"PrivacyInfo.xcprivacy": plistlib.dumps(GOOD_MANIFEST), ".env": b"X=1",
                                         "Frameworks/AFNetworking.framework/AFNetworking": make_macho()})
        r = scan(root, "--artifact", ipa)
        got = ids(r)
        for i in ("BUILD-SIMULATOR", "BUILD-DEBUG-SIGNED", "SDK-OLD-BUILD", "TARGET-BELOW-13", "BUILD-UIWEBVIEW",
                  "BUILD-DEV-FILES", "PM-UNDECLARED-SYSTEMBOOTTIME", "SDK-NO-MANIFEST"):
            self.assertIn(i, got)
        self.assertEqual(r["read_from"], "artifact")

    def test_clean_ipa(self):
        root = self.native()
        ipa = os.path.join(self.tmp, "Demo.ipa")
        make_ipa(ipa, GOOD_INFO, make_macho(entitlements={"aps-environment": "production"}),
                 {"PrivacyInfo.xcprivacy": plistlib.dumps(GOOD_MANIFEST)})
        r = scan(root, "--artifact", ipa)
        self.assertFalse([f for f in r["findings"] if f["bucket"] == "now"], r["findings"])


class TestCrossPlatform(Base):
    def test_flutter(self):
        write(self.tmp, "pubspec.yaml", "name: demo\ndependencies:\n  flutter:\n    sdk: flutter\n  permission_handler: ^11.0.0\n"
                                         "  google_mobile_ads: ^5.0.0\n  image_picker: ^1.0.0\n")
        write(self.tmp, "ios/Runner/Info.plist", plist({"CFBundleIdentifier": "x", "UILaunchStoryboardName": "LaunchScreen"}))
        write(self.tmp, "ios/Podfile", "platform :ios, '12.0'\n")
        write(self.tmp, "ios/Runner/AppDelegate.swift", "import Flutter\n@main\n@objc class AppDelegate: FlutterAppDelegate {}\n")
        write(self.tmp, "lib/main.dart", "void main() {}\n")
        got = ids(scan(self.tmp))
        for i in ("FLUTTER-PERMISSION-MACROS", "ATT-MISSING", "PERM-MISSING-CAMERA", "UISCENE", "TARGET-PODS-LOW"):
            self.assertIn(i, got)

    def test_react_native(self):
        write(self.tmp, "package.json", json.dumps({"dependencies": {"react-native": "0.76.0", "react-native-vision-camera": "4"}}))
        write(self.tmp, "ios/App/Info.plist", plist({"CFBundleIdentifier": "x", "UILaunchStoryboardName": "LaunchScreen"}))
        write(self.tmp, "App.tsx", "export default function App() { return null }\n")
        got = ids(scan(self.tmp))
        self.assertIn("PERM-MISSING-CAMERA", got)
        self.assertIn("PM-MISSING", got)

    def test_expo_default_strings_and_hot_updates(self):
        write(self.tmp, "package.json", json.dumps({"dependencies": {"expo": "52", "react-native": "0.76", "expo-camera": "16", "expo-updates": "0.26"}}))
        write(self.tmp, "app.json", json.dumps({"expo": {"name": "demo", "ios": {"bundleIdentifier": "x"}}}))
        write(self.tmp, "App.tsx", "export default function App() { return null }\n")
        got = ids(scan(self.tmp))
        self.assertIn("PERM-EXPO-DEFAULT-CAMERA", got)
        self.assertIn("HOT-UPDATE", got)

    def test_capacitor_remote_url(self):
        write(self.tmp, "package.json", json.dumps({"dependencies": {"@capacitor/core": "6", "@capacitor/ios": "6"}}))
        write(self.tmp, "capacitor.config.json", json.dumps({"appId": "x", "server": {"url": "https://shop.example.com", "cleartext": True}}))
        write(self.tmp, "ios/App/App/Info.plist", plist({"CFBundleIdentifier": "x", "UILaunchStoryboardName": "LaunchScreen"}))
        got = ids(scan(self.tmp))
        self.assertIn("WEB-WRAPPER", got)
        self.assertIn("ATS-CAP-CLEARTEXT", got)

    def test_cordova(self):
        write(self.tmp, "config.xml", '<widget id="x" xmlns:cdv="http://cordova.apache.org/ns/1.0"><content src="https://m.example.com" />'
                                      '<preference name="deployment-target" value="11.0" /><plugin name="cordova-plugin-camera" spec="7" /></widget>')
        got = ids(scan(self.tmp))
        self.assertIn("WEB-WRAPPER", got)
        self.assertIn("TARGET-BELOW-13", got)
        self.assertIn("PERM-MISSING-CAMERA", got)

    def test_unity(self):
        write(self.tmp, "ProjectSettings/ProjectSettings.asset", "PlayerSettings:\n  iOSTargetOSVersionString: 12.0\n  cameraUsageDescription: \n  targetDevice: 2\n")
        write(self.tmp, "Assets/Scripts/Cam.cs", "using UnityEngine;\nclass Cam { WebCamTexture t = new WebCamTexture(); }\n")
        got = ids(scan(self.tmp))
        self.assertIn("TARGET-BELOW-13", got)
        self.assertIn("PERM-MISSING-CAMERA", got)


class TestHelpers(unittest.TestCase):
    def test_vague(self):
        self.assertTrue(asa.is_vague("Needs camera access"))
        self.assertTrue(asa.is_vague("$(PRODUCT_NAME) needs access to your location"))
        self.assertFalse(asa.is_vague("Show coffee shops near you on the map."))

    def test_match_name(self):
        self.assertTrue(asa.match_name("sentry-cocoa", ["sentry*"]))
        self.assertTrue(asa.match_name("Firebase/Analytics", ["firebaseanalytics", "firebase"]))

    def test_deadlines_file(self):
        with open(asa.DATA) as fh:
            d = json.load(fh)
        for k, v in d["deadlines"].items():
            self.assertIn("source", v, k)
            self.assertTrue(v["source"].startswith("https://"), k)


if __name__ == "__main__":
    unittest.main()
