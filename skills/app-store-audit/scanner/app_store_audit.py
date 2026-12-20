#!/usr/bin/env python3
"""
app_store_audit.py - static App Store review pre-check for iOS / iPadOS projects.

Works on native Swift / Objective-C (UIKit and SwiftUI), Flutter, React Native, Expo,
Capacitor, Cordova and Unity projects, and on built apps (.ipa, .app, .xcarchive).
Python 3.8+ standard library only. It never modifies the project and makes no network calls.

Usage:
  python3 app_store_audit.py [PROJECT_DIR] [--format md|json|sarif] [--out FILE]
                             [--artifact App.ipa] [--release-date YYYY-MM-DD]
                             [--privacy-label OUT.md] [--review-notes OUT.md]
                             [--fail-on now|soon|never]

The scanner finds *signals*. Many findings are "check" items: they say a guideline applies
and what to prove, not that the app is definitely in violation. An AI agent (see ../SKILL.md)
or a human should confirm each one against the code and App Store Connect.
"""

import argparse
import datetime as dt
import json
import os
import plistlib
import re
import struct
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import artifact as artifact_reader  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data", "deadlines.json")
LISTS = os.path.join(HERE, "..", "data", "apple_lists.json")

SKIP_DIRS = {
    "Pods", "build", "Build", "DerivedData", "node_modules", ".git", ".build", ".dart_tool", "Carthage",
    ".swiftpm", "xcuserdata", ".gradle", "android", ".expo", ".next", "dist", ".venv", "venv",
    "__pycache__", "app-store-audit", "Temp", "Logs", "obj", ".idea", ".fvm", "www",
}
TEST_DIR_RE = re.compile(r"(^|/)([^/]*Tests?|[^/]*UITests|__tests__|test|tests|spec|Preview Content|fastlane/screenshots)(/|$)")
NON_SHIPPING_RE = re.compile(r"(\.e2e\.|\.stories\.|\.test\.|\.spec\.|(^|/)(__mocks__|mocks?|Mocks?|fixtures?|Fixtures?|stubs?|Stubs?|testing|"
                             r"TestHelpers?|[^/]*TestHelpers|Previews?|PreviewContent|Samples?|Examples?|example|qqq\.lproj)/|"
                             r"(Mock|Mocks|Fixture|Fixtures|Stub|Stubs|Template|Templates|Preview|Previews)\.(swift|m|kt|dart|ts|tsx|js)$|"
                             r"Mock[A-Z][^/]*\.(swift|m)$)")
NATIVE_EXT = (".swift", ".m", ".mm", ".h", ".c", ".cc", ".cpp")
CROSS_EXT = (".dart", ".js", ".jsx", ".ts", ".tsx", ".cs", ".vue")
UI_TEXT_EXT = (".strings", ".xcstrings", ".storyboard", ".xib", ".stringsdict", ".arb")
MAX_FILE_BYTES = 1_500_000
SECRET_EXT = (".swift", ".m", ".h", ".plist", ".json", ".xcconfig", ".env", ".dart", ".js", ".ts", ".tsx", ".yaml", ".yml", ".cs", ".txt", ".properties")
SECRET_SKIP = {"package-lock.json", "yarn.lock", "pubspec.lock", "Podfile.lock", "Package.resolved", "GoogleService-Info.plist", "apple_lists.json"}

G = "https://developer.apple.com/app-store/review/guidelines/#"
POLICY = {
    "guidelines": "https://developer.apple.com/app-store/review/guidelines/",
    "upcoming": "https://developer.apple.com/news/upcoming-requirements/",
    "submissions": "https://developer.apple.com/app-store/submissions/",
    "privacy_manifest": "https://developer.apple.com/documentation/bundleresources/privacy-manifest-files",
    "required_reason": "https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api",
    "sdk_list": "https://developer.apple.com/support/third-party-SDK-requirements/",
    "account_deletion": "https://developer.apple.com/support/offering-account-deletion-in-your-app/",
    "att": "https://developer.apple.com/app-store/user-privacy-and-data-use/",
    "uiscene": "https://developer.apple.com/documentation/technotes/tn3187-migrating-to-the-uikit-scene-based-life-cycle",
    "export": "https://developer.apple.com/documentation/security/complying-with-encryption-export-regulations",
    "app_privacy": "https://developer.apple.com/app-store/app-privacy-details/",
    "metadata": "https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information",
    "age_assurance": "https://developer.apple.com/news/?id=sg176nne",
    "iphone_duo": "https://developer.apple.com/iphone-duo/prepare/",
}

# --------------------------------------------------------------------------- dependency signal tables
# Names are matched case-insensitively against Podfile(.lock), Package.swift/resolved, pubspec, package.json,
# Cartfile and Unity manifests. A trailing * means "starts with".

ADS = ["google-mobile-ads-sdk", "google_mobile_ads", "react-native-google-mobile-ads", "@capacitor-community/admob",
       "fbaudiencenetwork", "applovinsdk", "applovin_max", "react-native-applovin-max", "ironsourcesdk", "unityads",
       "unity_ads_plugin", "vungle*", "chartboost*", "inmobi*", "mintegral*", "ads-global", "pangle*", "appodeal*",
       "yandexmobileads", "startapp*", "com.google.ads.mobile", "googlemobileads"]
ATTRIBUTION = ["appsflyerframework", "appsflyer*", "react-native-appsflyer", "adjust", "adjust_sdk", "react-native-adjust",
               "branch", "branch-sdk", "flutter_branch_sdk", "react-native-branch", "kochava*", "singular*",
               "tiktokbusinesssdk", "fbsdkcorekit", "facebook_app_events", "react-native-fbsdk-next", "facebook-ios-sdk"]
ANALYTICS = ["firebaseanalytics", "firebase_analytics", "@react-native-firebase/analytics", "mixpanel*", "amplitude*",
             "@amplitude/*", "segment*", "@segment/*", "posthog*", "braze*", "@braze/*", "appcenter*", "clevertap*",
             "heap*", "smartlook*", "logrocket*", "firebase/analytics", "googleanalytics"]
CRASH = ["firebasecrashlytics", "firebase_crashlytics", "@react-native-firebase/crashlytics", "sentry*", "@sentry/*",
         "bugsnag*", "@bugsnag/*", "instabug*", "datadog*", "@datadog/*", "embrace*"]
ATT_DEPS = ["app_tracking_transparency", "react-native-tracking-transparency", "expo-tracking-transparency",
            "@capacitor-community/app-tracking-transparency", "capacitor-plugin-app-tracking-transparency"]
IAP = ["revenuecat", "purchases_flutter", "react-native-purchases", "@revenuecat/*", "in_app_purchase",
       "react-native-iap", "expo-in-app-purchases", "expo-iap", "adapty*", "@adapty/*", "qonversion*", "superwall*",
       "@superwall/*", "glassfy*", "cordova-plugin-purchase", "flutter_inapp_purchase", "com.unity.purchasing",
       "purchases-ios", "purchasesswift", "storekit"]
EXT_PAY = ["stripe*", "flutter_stripe", "@stripe/*", "braintree*", "paypal*", "flutter_paypal*", "razorpay*",
           "react-native-razorpay", "paystack*", "flutter_paystack", "adyen*", "@adyen/*", "squareinapppaymentssdk",
           "mollie*", "checkout-risk-sdk", "frames-ios", "flutterwave*", "paymob*"]
SOCIAL_LOGIN = ["googlesignin", "google_sign_in", "@react-native-google-signin/*", "@codetrix-studio/capacitor-google-auth",
                "fbsdkloginkit", "flutter_facebook_auth", "twitterkit", "twitter_login", "linesdkswift", "flutter_line_sdk",
                "kakao*", "naveridlogin*", "flutter_naver_login", "react-native-fbsdk-next", "expo-auth-session",
                "@capacitor-firebase/authentication", "msal*"]
SIWA_DEPS = ["sign_in_with_apple", "expo-apple-authentication", "@invertase/react-native-apple-authentication",
             "@capacitor-community/apple-sign-in", "the_apple_sign_in", "cordova-plugin-sign-in-with-apple"]
AI = ["openai*", "dart_openai", "langchain*", "@langchain/*", "anthropic*", "@anthropic-ai/*", "google_generative_ai",
      "firebase_vertexai", "firebase_ai", "@google/generative-ai", "@google/genai", "generative-ai-swift",
      "googlegenerativeai", "firebaseai", "firebasevertexai", "swiftopenai", "openaikit", "aiproxy*", "replicate*",
      "groq*", "mistral*", "ollama*", "@ai-sdk/*", "ai", "llm*"]
AI_ENDPOINT_RE = re.compile(r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com|aiplatform\.googleapis\.com|"
                            r"api\.mistral\.ai|api\.groq\.com|openrouter\.ai|api\.replicate\.com|api\.deepseek\.com|api\.x\.ai|"
                            r"api\.cohere\.(ai|com)|api\.perplexity\.ai|api\.together\.xyz|api\.stability\.ai|api\.elevenlabs\.io")
UGC_DEPS = ["streamchat*", "stream_chat*", "stream-chat-*", "sendbird*", "@sendbird/*", "twiliochat*", "twilio_conversations",
            "pubnub*", "cometchat*", "@cometchat/*", "talkjs*", "getstream*", "flutter_chat_ui", "react-native-gifted-chat",
            "messagekit", "exyte/chat", "chatlayout", "zego*", "agora*"]
PUSH_DEPS = ["firebasemessaging", "firebase_messaging", "@react-native-firebase/messaging", "onesignal*", "react-native-onesignal",
             "expo-notifications", "@capacitor/push-notifications", "react-native-push-notification",
             "@react-native-community/push-notification-ios", "airship*", "pusher*", "pushwoosh*", "@notifee/*"]
HOTCODE = ["react-native-code-push", "@code-push-next/*", "expo-updates", "@capacitor/live-updates", "@capawesome/capacitor-live-update",
           "cordova-plugin-code-push", "cordova-hot-code-push*", "shorebird*", "jspatch*", "rollout*", "@ionic/portals*"]
CRYPTO_DEPS = ["web3*", "walletconnect*", "@walletconnect/*", "reown*", "@reown/*", "web3dart", "ethers", "ethers.swift",
               "web3swift", "trustwalletcore", "wallet_core*", "solana*", "@solana/*", "bitcoinkit", "metamask*"]
CRYPTO_LIBS = ["openssl*", "cryptoswift", "libsodium*", "sodium*", "swift-sodium", "sqlcipher", "tweetnacl*", "boringssl*",
               "pointycastle", "cryptography", "react-native-quick-crypto", "flutter_sodium"]
PERMISSION_HANDLER = ["permission_handler"]
EXPO_DEFAULT_STRING_PLUGINS = {"expo-camera", "expo-image-picker", "expo-media-library", "expo-location", "expo-contacts",
                               "expo-calendar", "expo-av", "expo-audio", "expo-local-authentication", "expo-tracking-transparency",
                               "expo-sensors", "expo-barcode-scanner", "expo-video", "expo-speech-recognition"}

# Purpose strings: (Info.plist key, what, native code regex, dependency names, keys that also satisfy it)
USAGE = [
    ("NSCameraUsageDescription", "camera",
     r"AVCaptureDevice|AVCaptureSession|sourceType\s*=\s*\.camera|UIImagePickerControllerSourceTypeCamera|DataScannerViewController|VNDocumentCameraViewController|WebCamTexture",
     ["image_picker", "camera", "mobile_scanner", "qr_code_scanner", "flutter_barcode_scanner", "react-native-camera",
      "react-native-vision-camera", "expo-camera", "expo-image-picker", "expo-barcode-scanner", "@capacitor/camera",
      "@capacitor-mlkit/barcode-scanning", "cordova-plugin-camera", "react-native-image-picker", "image_picker_ios",
      "camerawesome", "react-native-document-scanner-plugin"], []),
    ("NSPhotoLibraryUsageDescription", "photo library (read)",
     r"PHPhotoLibrary\.requestAuthorization|PHAsset\.fetchAssets|PHAssetCollection\.fetch|\[PHAsset fetchAssets",
     ["photo_manager", "@react-native-camera-roll/camera-roll", "@react-native-community/cameraroll", "expo-media-library",
      "react-native-photo-manipulator", "wechat_assets_picker"], []),
    ("NSPhotoLibraryAddUsageDescription", "photo library (save)",
     r"UIImageWriteToSavedPhotosAlbum|UISaveVideoAtPathToSavedPhotosAlbum|PHAssetChangeRequest|PHAssetCreationRequest",
     ["image_gallery_saver*", "gallery_saver*", "gal", "saver_gallery"], ["NSPhotoLibraryUsageDescription"]),
    ("NSMicrophoneUsageDescription", "microphone",
     r"AVAudioRecorder|AVAudioEngine\(\)\.inputNode|\.inputNode\b|setCategory\(\s*\.(playAndRecord|record)|AVAudioSessionCategory(PlayAndRecord|Record)|Microphone\.Start",
     ["record", "flutter_sound", "speech_to_text", "react-native-audio-recorder-player", "expo-audio",
      "@capacitor-community/voice-recorder", "flutter_audio_recorder*", "agora*", "react-native-webrtc", "flutter_webrtc"], []),
    ("NSSpeechRecognitionUsageDescription", "speech recognition", r"SFSpeechRecognizer",
     ["speech_to_text", "@react-native-voice/voice", "expo-speech-recognition", "@capacitor-community/speech-recognition"], []),
    ("NSLocationWhenInUseUsageDescription", "location",
     r"CLLocationManager|requestWhenInUseAuthorization|startUpdatingLocation|requestLocation\(\)|CLLocationUpdate|CLMonitor|Input\.location",
     ["geolocator*", "location", "react-native-geolocation-service", "@react-native-community/geolocation", "expo-location",
      "@capacitor/geolocation", "cordova-plugin-geolocation", "flutter_background_geolocation",
      "react-native-background-geolocation", "background_location", "react-native-maps"], ["NSLocationAlwaysAndWhenInUseUsageDescription"]),
    ("NSLocationAlwaysAndWhenInUseUsageDescription", "location (always)",
     r"requestAlwaysAuthorization|allowsBackgroundLocationUpdates\s*=\s*true|startMonitoringSignificantLocationChanges",
     ["flutter_background_geolocation", "react-native-background-geolocation", "background_location"], []),
    ("NSContactsUsageDescription", "contacts", r"CNContactStore",
     ["contacts_service", "flutter_contacts", "fast_contacts", "react-native-contacts", "expo-contacts",
      "@capacitor-community/contacts", "cordova-plugin-contacts"], []),
    ("NSCalendarsFullAccessUsageDescription", "calendar", r"EKEventStore\(\)|requestFullAccessToEvents|requestAccess\(to:\s*\.event",
     ["device_calendar", "expo-calendar", "react-native-calendar-events", "add_2_calendar"],
     ["NSCalendarsUsageDescription", "NSCalendarsWriteOnlyAccessUsageDescription"]),
    ("NSRemindersFullAccessUsageDescription", "reminders", r"requestFullAccessToReminders|requestAccess\(to:\s*\.reminder",
     [], ["NSRemindersUsageDescription"]),
    ("NSBluetoothAlwaysUsageDescription", "Bluetooth", r"CBCentralManager|CBPeripheralManager",
     ["flutter_blue*", "flutter_reactive_ble", "react-native-ble-plx", "react-native-ble-manager",
      "@capacitor-community/bluetooth-le", "cordova-plugin-ble-central", "bluetoothkit"], []),
    ("NSFaceIDUsageDescription", "Face ID", r"LAContext|evaluatePolicy|biometryType",
     ["local_auth*", "react-native-biometrics", "react-native-touch-id", "expo-local-authentication",
      "@capgo/capacitor-native-biometric", "capacitor-native-biometric", "react-native-keychain"], []),
    ("NSMotionUsageDescription", "motion and fitness", r"CMMotionActivityManager|CMPedometer|CMAltimeter",
     ["pedometer", "expo-sensors", "@capacitor/motion"], []),
    ("NSHealthShareUsageDescription", "HealthKit (read)", r"HKHealthStore|HKQuantityType|requestAuthorization\(toShare",
     ["health", "react-native-health", "@kingstinct/react-native-healthkit", "capacitor-health*", "@perfood/capacitor-healthkit"], []),
    ("NSHomeKitUsageDescription", "HomeKit", r"HMHomeManager", [], []),
    ("NFCReaderUsageDescription", "NFC", r"NFCNDEFReaderSession|NFCTagReaderSession|NFCReaderSession",
     ["nfc_manager", "flutter_nfc_kit", "react-native-nfc-manager", "@capawesome-team/capacitor-nfc"], []),
    ("NSUserTrackingUsageDescription", "tracking (ATT)", r"ATTrackingManager|requestTrackingAuthorization",
     ATT_DEPS, []),
    ("NSAppleMusicUsageDescription", "media library", r"MPMediaLibrary|MPMediaQuery|MPMediaPickerController",
     ["on_audio_query", "flutter_audio_query"], []),
    ("NSSiriUsageDescription", "Siri", r"INPreferences\.requestSiriAuthorization", ["flutter_siri_suggestions"], []),
    ("NSLocalNetworkUsageDescription", "local network", r"NWBrowser|NetServiceBrowser|NWListener|NSNetServiceBrowser|DNSServiceBrowse",
     ["multicast_dns", "bonsoir", "nsd", "react-native-zeroconf"], []),
]
VAGUE_RE = re.compile(r"^\s*(\$\([A-Z_]+\)\s*)?(needs?|requires?|uses?|wants?|would like)?\s*(access|permission)?\s*(to)?\s*(the)?\s*"
                      r"(camera|photos?|microphone|location|contacts|calendar|bluetooth|access|permission|tracking)?\.?\s*$", re.I)
GENERIC_PHRASES = re.compile(r"\b(for app functionality|to work properly|for better experience|for a better experience|needs this permission|"
                             r"is required|required for the app|lorem ipsum|TODO|placeholder|description here)\b", re.I)

BACKGROUND_MODES = {
    "audio": (r"AVAudioSession|AVAudioPlayer|AVPlayer|AVQueuePlayer|MPNowPlayingInfoCenter|AudioQueue",
              ["just_audio", "audioplayers", "audio_service", "react-native-track-player", "expo-av", "expo-audio",
               "@capacitor-community/native-audio", "assets_audio_player", "flutter_tts", "agora*", "react-native-webrtc", "flutter_webrtc"]),
    "location": (r"allowsBackgroundLocationUpdates|startMonitoringSignificantLocationChanges|CLBackgroundActivitySession|startMonitoring\(for",
                 ["flutter_background_geolocation", "react-native-background-geolocation", "background_location", "expo-location", "geolocator*", "location"]),
    "voip": (r"PKPushRegistry|CXProvider|CallKit", ["flutter_callkit_incoming", "react-native-callkeep",
                                                    "react-native-voip-push-notification", "connectycube*", "twilio_voice*"]),
    "fetch": (r"BGAppRefreshTask|setMinimumBackgroundFetchInterval|performFetchWithCompletionHandler",
              ["background_fetch", "workmanager", "expo-background-fetch", "expo-background-task", "react-native-background-fetch"]),
    "processing": (r"BGProcessingTask", ["workmanager", "background_fetch", "expo-background-task", "react-native-background-fetch"]),
    "remote-notification": (r"didReceiveRemoteNotification|content-available|registerForRemoteNotifications", PUSH_DEPS),
    "bluetooth-central": (r"CBCentralManager", ["flutter_blue*", "flutter_reactive_ble", "react-native-ble-plx", "react-native-ble-manager", "@capacitor-community/bluetooth-le"]),
    "bluetooth-peripheral": (r"CBPeripheralManager", []),
    "external-accessory": (r"EAAccessoryManager|EASession", []),
    "nearby-interaction": (r"NISession", []),
    "push-to-talk": (r"PTChannelManager", []),
    "network-authentication": (r"NEHotspotHelper", []),
}

PRIVACY_DATA_TYPES = {
    "Name": ("Contact Info", "Name"), "EmailAddress": ("Contact Info", "Email Address"), "PhoneNumber": ("Contact Info", "Phone Number"),
    "PhysicalAddress": ("Contact Info", "Physical Address"), "OtherUserContactInfo": ("Contact Info", "Other Contact Info"),
    "Health": ("Health & Fitness", "Health"), "Fitness": ("Health & Fitness", "Fitness"),
    "PaymentInfo": ("Financial Info", "Payment Info"), "CreditInfo": ("Financial Info", "Credit Info"),
    "OtherFinancialInfo": ("Financial Info", "Other Financial Info"), "PreciseLocation": ("Location", "Precise Location"),
    "CoarseLocation": ("Location", "Coarse Location"), "SensitiveInfo": ("Sensitive Info", "Sensitive Info"),
    "Contacts": ("Contacts", "Contacts"), "EmailsOrTextMessages": ("User Content", "Emails or Text Messages"),
    "PhotosorVideos": ("User Content", "Photos or Videos"), "AudioData": ("User Content", "Audio Data"),
    "GameplayContent": ("User Content", "Gameplay Content"), "CustomerSupport": ("User Content", "Customer Support"),
    "OtherUserContent": ("User Content", "Other User Content"), "BrowsingHistory": ("Browsing History", "Browsing History"),
    "SearchHistory": ("Search History", "Search History"), "UserID": ("Identifiers", "User ID"), "DeviceID": ("Identifiers", "Device ID"),
    "PurchaseHistory": ("Purchases", "Purchase History"), "ProductInteraction": ("Usage Data", "Product Interaction"),
    "AdvertisingData": ("Usage Data", "Advertising Data"), "OtherUsageData": ("Usage Data", "Other Usage Data"),
    "CrashData": ("Diagnostics", "Crash Data"), "PerformanceData": ("Diagnostics", "Performance Data"),
    "OtherDiagnosticData": ("Diagnostics", "Other Diagnostic Data"), "EnvironmentScanning": ("Surroundings", "Environment Scanning"),
    "Hands": ("Body", "Hands"), "Head": ("Body", "Head"), "OtherDataTypes": ("Other Data", "Other Data Types"),
}


# --------------------------------------------------------------------------- helpers

FILLER_WORDS = set("""a an the this that app application our we you your yours needs need requires require required uses use used using wants want
would like to access permission permissions allow allows enable enables for of in on and or is are be will it its please grant granted
camera photo photos library picture pictures microphone mic location locations contacts contact calendar calendars reminders bluetooth
face id faceid motion health tracking track device devices data feature features functionality work properly better experience some
certain $(product_name) $(executable_name) product_name""".split())


def is_vague(text):
    """A purpose string is vague when, once permission and filler words are removed, under two words remain."""
    if GENERIC_PHRASES.search(text) or VAGUE_RE.match(text):
        return True
    words = [w for w in re.findall(r"[A-Za-z$()_]+", text.lower()) if w not in FILLER_WORDS]
    return len(words) < 2

def parse_date(s):
    if not s:
        return None
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def read_text(path):
    try:
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return ""
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def walk(root):
    root = os.path.abspath(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS
                       and not (d.startswith(".") and d not in (".github", ".circleci"))
                       and not d.endswith((".framework", ".xcframework", ".bundle", ".app", ".xcarchive"))]
        for name in filenames:
            yield os.path.join(dirpath, name)


def line_of(text, index):
    return text.count("\n", 0, index) + 1


def version_tuple(v):
    parts = re.findall(r"\d+", str(v or ""))
    return tuple(int(p) for p in parts[:3]) if parts else ()


def load_plist(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
        p = plistlib.loads(data)
        return p if isinstance(p, dict) else {}
    except Exception:
        # tolerate Xcode-style plists with stray characters: keep key presence and simple strings
        txt = read_text(path)
        out = {}
        for m in re.finditer(r"<key>([^<]+)</key>\s*(<string>([^<]*)</string>|<true\s*/>|<false\s*/>|<array>(.*?)</array>)", txt, re.S):
            k, whole, s, arr = m.group(1), m.group(2), m.group(3), m.group(4)
            if s is not None:
                out[k] = s
            elif whole.startswith("<true"):
                out[k] = True
            elif whole.startswith("<false"):
                out[k] = False
            else:
                out[k] = re.findall(r"<string>([^<]*)</string>", arr or "")
        return out


def match_name(dep, patterns):
    d = dep.lower()
    for p in patterns:
        p = p.lower()
        if p.endswith("*"):
            if d.startswith(p[:-1]):
                return True
        elif d == p or d.startswith(p + "/"):
            return True
    return False


class Finding:
    RISK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}

    def __init__(self, fid, title, area, timing, risk, certainty, why, fix, policy,
                 evidence=None, deadline=None, guideline=None):
        self.id = fid
        self.title = title
        self.area = area
        self.timing = timing          # now | soon | later
        self.risk = risk              # critical | high | medium | low | info
        self.certainty = certainty    # confirmed | likely | check
        self.why = why
        self.fix = fix
        self.policy = policy
        self.guideline = guideline
        seen = []
        for e in evidence or []:
            if e and e not in seen:
                seen.append(e)
        self.evidence = seen
        self.deadline = deadline
        self.snippets = {}

    @property
    def bucket(self):
        if self.timing == "soon":
            return "soon"
        if self.timing == "later":
            return "later"
        if self.risk in ("low", "info"):
            return "advisory"
        if self.certainty == "check" and self.risk == "medium":
            return "verify"
        return "now"

    def to_dict(self):
        d = dict(self.__dict__)
        d["bucket"] = self.bucket
        if not d["snippets"]:
            d.pop("snippets")
        return d


# --------------------------------------------------------------------------- project model

class Project:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.kind = "native"
        self.ios_dir = self.root
        self.files = []
        self._text = {}
        self.info_plists = []        # (path, dict, role) role: app | extension | watch | other
        self.main_plist = None
        self.info = {}               # merged app Info.plist keys
        self.info_src = {}           # key -> evidence
        self.pbx = []                # (path, text)
        self.app_settings = []       # build settings dicts of app targets
        self.project_settings = []   # project-level build settings
        self.entitlements = {}       # merged app entitlements
        self.ent_src = {}
        self.ent_files = []
        self.privacy_manifests = []  # (path, dict) app-owned
        self.deps = {}               # lower name -> (name, version, file)
        self.code_files = []
        self.native_files = []
        self.ui_text_files = []
        self.ci_files = []
        self.metadata = {}           # locale -> {field: (text, path)}
        self.expo = {}
        self.capacitor = {}
        self.cordova_xml = None
        self.unity = {}
        self.storekit = []           # (path, product ids, has_subscriptions)
        self.icons = []              # (path, contents.json dict)
        self.vendored_frameworks = []
        self.deployment_targets = [] # (version str, evidence, scope) scope: app | pods | spm | other
        self.device_family = set()
        self.artifact = None
        self.info_source = "source"

    # ---------------------------------------------------------------- loading
    def rel(self, path):
        try:
            return os.path.relpath(path, self.root)
        except ValueError:
            return path

    def text(self, path):
        if path not in self._text:
            self._text[path] = read_text(path)
        return self._text[path]

    def load(self):
        self.files = list(walk(self.root))
        names = {os.path.basename(f) for f in self.files}
        top = set(os.listdir(self.root)) if os.path.isdir(self.root) else set()
        pkg = {}
        if "package.json" in top:
            try:
                pkg = json.loads(self.text(os.path.join(self.root, "package.json")) or "{}")
            except ValueError:
                pkg = {}
        pdeps = {}
        for k in ("dependencies", "devDependencies"):
            if isinstance(pkg.get(k), dict):
                pdeps.update(pkg[k] if k == "dependencies" else {})
        if os.path.isfile(os.path.join(self.root, "ProjectSettings", "ProjectSettings.asset")):
            self.kind = "unity"
        elif "pubspec.yaml" in top:
            self.kind = "flutter"
        elif any(n.startswith("capacitor.config.") for n in top) or "@capacitor/core" in pdeps:
            self.kind = "capacitor"
        elif "config.xml" in top and "cordova" in self.text(os.path.join(self.root, "config.xml")).lower():
            self.kind = "cordova"
        elif "expo" in pdeps:
            self.kind = "expo" if not os.path.isdir(os.path.join(self.root, "ios")) else "expo-prebuild"
        elif "react-native" in pdeps:
            self.kind = "react-native"
        if self.kind == "unity":
            self.files = [f for f in self.files if not self.rel(f).replace(os.sep, "/").startswith(("Library/", "UserSettings/"))]
        for cand in (["ios/App"] if self.kind == "capacitor" else []) + ["platforms/ios", "ios"]:
            if os.path.isdir(os.path.join(self.root, cand)):
                self.ios_dir = os.path.join(self.root, cand)
                break
        for f in self.files:
            rp = self.rel(f).replace(os.sep, "/")
            base = os.path.basename(f)
            in_test = bool(TEST_DIR_RE.search(os.path.dirname(rp) + "/")) or bool(NON_SHIPPING_RE.search(rp))
            if base.endswith("Info.plist") and base not in ("GoogleService-Info.plist", "AppFrameworkInfo.plist") and not in_test:
                d = load_plist(f)
                role = "app"
                if "NSExtension" in d or "EXAppExtensionAttributes" in d:
                    role = "extension"
                elif "WKApplication" in d or "WKWatchKitApp" in d or "WKCompanionAppBundleIdentifier" in d:
                    role = "watch"
                elif "/Flutter/" in "/" + rp or rp.endswith("AppFrameworkInfo.plist") or "CFBundlePackageType" in d and str(d.get("CFBundlePackageType")) in ("FMWK", "BNDL"):
                    role = "other"
                self.info_plists.append((f, d, role))
            elif base == "project.pbxproj" and "/Pods/" not in "/" + rp:
                self.pbx.append((f, self.text(f)))
            elif base.endswith(".entitlements") and not in_test:
                self.ent_files.append((f, load_plist(f)))
            elif base == "PrivacyInfo.xcprivacy":
                self.privacy_manifests.append((f, load_plist(f)))
            elif base.endswith(".storekit"):
                self._read_storekit(f)
            elif base == "Contents.json" and os.path.basename(os.path.dirname(f)).endswith(".appiconset"):
                try:
                    self.icons.append((f, json.loads(self.text(f) or "{}")))
                except ValueError:
                    pass
            elif base.endswith(".xcconfig"):
                for m in re.finditer(r"^\s*IPHONEOS_DEPLOYMENT_TARGET\s*=\s*([\d.]+)", self.text(f), re.M):
                    self.deployment_targets.append((m.group(1), "%s:%d" % (rp, line_of(self.text(f), m.start())), "app"))
            if f.endswith(NATIVE_EXT) and not in_test:
                self.native_files.append(f)
                self.code_files.append(f)
            elif f.endswith(CROSS_EXT) and not in_test and self.kind != "native":
                if not re.search(r"(^|/)(metro|babel|jest|webpack|vite|tailwind|eslint|prettier|capacitor|app)\.config\.|\.d\.ts$|\.test\.|\.spec\.", rp):
                    self.code_files.append(f)
            elif f.endswith(UI_TEXT_EXT) and not in_test:
                self.ui_text_files.append(f)
            if re.search(r"(^|/)(\.github/workflows/[^/]+\.ya?ml|\.gitlab-ci\.yml|codemagic\.yaml|bitrise\.yml|\.circleci/config\.yml|"
                         r"\.xcode-version|Fastfile|eas\.json|azure-pipelines\.yml|Jenkinsfile|\.travis\.yml|appcenter-[^/]*\.sh)$", rp):
                self.ci_files.append(f)
        # vendored binary SDKs (walk() skips their folders)
        for dp, dns, _ in os.walk(self.root):
            dns[:] = [d for d in dns if d not in ("node_modules", "Pods", ".git", "build", "DerivedData", "Library")]
            for d in list(dns):
                if d.endswith(".xcframework"):
                    self.vendored_frameworks.append(os.path.join(dp, d))
                    dns.remove(d)
        self._load_deps(pdeps)
        self._load_pbx()
        self._load_framework_configs()
        self._pick_main_plist()
        self._merge_info()
        self._load_entitlements()
        self._load_metadata()

    def _read_storekit(self, f):
        try:
            d = json.loads(self.text(f) or "{}")
        except ValueError:
            return
        ids, subs = [], False
        for p in d.get("products", []) or []:
            if p.get("productID"):
                ids.append(p["productID"])
        for g in d.get("subscriptionGroups", []) or []:
            for s in g.get("subscriptions", []) or []:
                subs = True
                if s.get("productID"):
                    ids.append(s["productID"])
        self.storekit.append((f, ids, subs))

    def add_dep(self, name, version, f):
        name = name.strip().strip("'\"")
        if name and name.lower() not in self.deps:
            self.deps[name.lower()] = (name, version or "", self.rel(f))

    def _load_deps(self, pdeps):
        for f in self.files:
            base = os.path.basename(f)
            rp = self.rel(f)
            if base == "Podfile.lock":
                t = self.text(f)
                for m in re.finditer(r"^  - \"?([A-Za-z0-9_.+-]+)(?:/[^ (\"]+)?\"? \(([^)]+)\)", t.split("\nDEPENDENCIES:")[0], re.M):
                    self.add_dep(m.group(1), m.group(2), f)
            elif base == "Podfile":
                t = self.text(f)
                for m in re.finditer(r"^\s*pod\s+['\"]([^'\"/]+)", t, re.M):
                    self.add_dep(m.group(1), "", f)
                for m in re.finditer(r"^\s*platform\s+:ios\s*,\s*['\"]([\d.]+)", t, re.M):
                    self.deployment_targets.append((m.group(1), "%s:%d" % (rp, line_of(t, m.start())), "pods"))
            elif base == "Package.resolved":
                try:
                    d = json.loads(self.text(f) or "{}")
                except ValueError:
                    continue
                pins = d.get("pins") or (d.get("object") or {}).get("pins") or []
                for p in pins:
                    name = p.get("identity") or p.get("package") or ""
                    loc = p.get("location") or p.get("repositoryURL") or ""
                    if loc:
                        name = re.sub(r"\.git$", "", loc.rstrip("/").split("/")[-1]) or name
                    self.add_dep(name, (p.get("state") or {}).get("version", ""), f)
            elif base == "Package.swift" or base == "project.pbxproj":
                t = self.text(f)
                for m in re.finditer(r"(?:url:\s*|repositoryURL\s*=\s*)\"https?://[^\"]+/([^/\"]+?)(?:\.git)?\"", t):
                    self.add_dep(m.group(1), "", f)
                if base == "Package.swift":
                    for m in re.finditer(r"\.iOS\(\s*(?:\.v(\d+)(?:_(\d+))?|\"([\d.]+)\")", t):
                        v = m.group(3) or (m.group(1) + ("." + m.group(2) if m.group(2) else ""))
                        self.deployment_targets.append((v, "%s:%d" % (rp, line_of(t, m.start())), "spm"))
            elif base == "pubspec.lock":
                for m in re.finditer(r"^  ([a-z0-9_]+):\n(?:    .*\n)*?    version: \"([^\"]+)\"", self.text(f), re.M):
                    self.add_dep(m.group(1), m.group(2), f)
            elif base == "pubspec.yaml":
                t = self.text(f)
                block = re.search(r"^dependencies:\s*\n((?:[ \t]+.*\n|\s*\n)*)", t, re.M)
                if block:
                    for m in re.finditer(r"^  ([a-z0-9_]+):", block.group(1), re.M):
                        self.add_dep(m.group(1), "", f)
            elif base in ("Cartfile", "Cartfile.resolved"):
                for m in re.finditer(r"^\s*(?:github|git|binary)\s+\"([^\"]+)\"\s*\"?([^\"\n]*)", self.text(f), re.M):
                    self.add_dep(m.group(1).rstrip("/").split("/")[-1].replace(".json", ""), m.group(2), f)
            elif base == "manifest.json" and os.path.basename(os.path.dirname(f)) == "Packages":
                try:
                    for k, v in (json.loads(self.text(f) or "{}").get("dependencies") or {}).items():
                        self.add_dep(k, str(v), f)
                except ValueError:
                    pass
        pj = os.path.join(self.root, "package.json")
        for k, v in pdeps.items():
            self.add_dep(k, str(v), pj)
        if self.kind == "cordova":
            cx = os.path.join(self.root, "config.xml")
            for m in re.finditer(r"<plugin\s+name=\"([^\"]+)\"(?:\s+spec=\"([^\"]*)\")?", self.text(cx)):
                self.add_dep(m.group(1), m.group(2), cx)

    def _load_pbx(self):
        for f, t in self.pbx:
            for m in re.finditer(r"buildSettings = \{(.*?)\n\t\t\t\};", t, re.S):
                body = m.group(1)
                s = {}
                for km in re.finditer(r"^\s*\"?([A-Za-z0-9_\[\]=*\"\-]+?)\"?\s*=\s*(\((?:.|\n)*?\)|\"(?:[^\"\\]|\\.)*\"|[^;]*);", body, re.M):
                    v = km.group(2).strip()
                    if v.startswith('"') and v.endswith('"'):
                        v = v[1:-1]
                    key = re.sub(r"\[.*$", "", km.group(1).strip('"'))
                    s.setdefault(key, v)
                s["__line"] = "%s:%d" % (self.rel(f), line_of(t, m.start()))
                s["__dir"] = os.path.dirname(os.path.dirname(f))
                bid = s.get("PRODUCT_BUNDLE_IDENTIFIER", "")
                is_test = "TEST_HOST" in s or "BUNDLE_LOADER" in s or re.search(r"tests?$", bid, re.I)
                is_ext = s.get("APPLICATION_EXTENSION_API_ONLY") == "YES" or \
                    re.search(r"(widget|extension|intents|notification|share|watch|clip|keyboard|\.nse$|\.sticker)", bid + " " + s.get("INFOPLIST_FILE", ""), re.I)
                if not bid and "PRODUCT_NAME" not in s:
                    self.project_settings.append(s)
                elif not is_test and not is_ext and s.get("SKIP_INSTALL") != "YES" and s.get("WRAPPER_EXTENSION", "app") == "app":
                    if s.get("SDKROOT", "iphoneos").startswith(("iphoneos", "auto")) or "IPHONEOS_DEPLOYMENT_TARGET" in s or "INFOPLIST_FILE" in s:
                        self.app_settings.append(s)
            for s in self.app_settings:
                if "IPHONEOS_DEPLOYMENT_TARGET" in s:
                    self.deployment_targets.append((s["IPHONEOS_DEPLOYMENT_TARGET"], s["__line"], "app"))
                fam = s.get("TARGETED_DEVICE_FAMILY", "")
                self.device_family |= set(re.findall(r"\d", fam))
        if not any(sc == "app" for _, _, sc in self.deployment_targets):
            for s in self.project_settings:
                if "IPHONEOS_DEPLOYMENT_TARGET" in s:
                    self.deployment_targets.append((s["IPHONEOS_DEPLOYMENT_TARGET"], s["__line"], "app"))

    def _load_framework_configs(self):
        if self.kind.startswith("expo"):
            for name in ("app.json", "app.config.json"):
                p = os.path.join(self.root, name)
                if os.path.isfile(p):
                    try:
                        d = json.loads(self.text(p) or "{}")
                        self.expo = d.get("expo", d)
                        self.expo["__file"] = name
                    except ValueError:
                        pass
            if not self.expo:
                for name in ("app.config.js", "app.config.ts"):
                    p = os.path.join(self.root, name)
                    if os.path.isfile(p):
                        self.expo = {"__file": name, "__raw": self.text(p)}
            plugins = self.expo.get("plugins") or []
            for pl in plugins:
                if isinstance(pl, list) and pl and pl[0] == "expo-build-properties" and len(pl) > 1:
                    dtv = ((pl[1] or {}).get("ios") or {}).get("deploymentTarget")
                    if dtv:
                        self.deployment_targets.append((str(dtv), self.expo["__file"] + " (expo-build-properties)", "app"))
            raw = self.expo.get("__raw", "")
            m = re.search(r"deploymentTarget['\"]?\s*:\s*['\"]([\d.]+)", raw)
            if m:
                self.deployment_targets.append((m.group(1), self.expo["__file"], "app"))
            if self.expo.get("ios", {}).get("supportsTablet") is True or re.search(r"supportsTablet['\"]?\s*:\s*true", raw):
                self.device_family.add("2")
            self.device_family.add("1")
        if self.kind == "capacitor":
            for name in ("capacitor.config.json", "capacitor.config.ts", "capacitor.config.js"):
                p = os.path.join(self.root, name)
                if os.path.isfile(p):
                    t = self.text(p)
                    self.capacitor = {"__file": name, "__raw": t}
                    m = re.search(r"url['\"]?\s*:\s*['\"](https?://[^'\"]+)['\"]", t)
                    if m:
                        self.capacitor["server_url"] = (m.group(1), "%s:%d" % (name, line_of(t, m.start())))
                    if re.search(r"cleartext['\"]?\s*:\s*true", t):
                        self.capacitor["cleartext"] = name
        if self.kind == "cordova":
            p = os.path.join(self.root, "config.xml")
            self.cordova_xml = (p, self.text(p))
            t = self.cordova_xml[1]
            m = re.search(r"<preference\s+name=\"deployment-target\"\s+value=\"([\d.]+)\"", t)
            if m:
                self.deployment_targets.append((m.group(1), "config.xml:%d" % line_of(t, m.start()), "app"))
            m = re.search(r"<content\s+src=\"(https?://[^\"]+)\"", t)
            if m:
                self.capacitor["server_url"] = (m.group(1), "config.xml:%d" % line_of(t, m.start()))
        if self.kind == "unity":
            p = os.path.join(self.root, "ProjectSettings", "ProjectSettings.asset")
            t = self.text(p)
            self.unity = {"__file": "ProjectSettings/ProjectSettings.asset", "__raw": t}
            for key in ("iOSTargetOSVersionString", "cameraUsageDescription", "locationUsageDescription",
                        "microphoneUsageDescription", "iOSAllowHTTPDownload", "iPhoneTargetSDK", "targetDevice",
                        "iOSRequireARKit", "uIRequiresFullScreen"):
                m = re.search(r"^[ \t]*%s:[ \t]*(.*)$" % key, t, re.M)
                if m:
                    self.unity[key] = (m.group(1).strip(), "%s:%d" % (self.unity["__file"], line_of(t, m.start())))
            if "iOSTargetOSVersionString" in self.unity:
                v, ev = self.unity["iOSTargetOSVersionString"]
                self.deployment_targets.append((v, ev, "app"))
            td = self.unity.get("targetDevice", ("2", ""))[0]
            self.device_family |= {"1"} if td == "0" else ({"2"} if td == "1" else {"1", "2"})

    def _pick_main_plist(self):
        apps = [(f, d) for f, d, r in self.info_plists if r == "app"]
        if not apps:
            return
        wanted = set()
        for s in self.app_settings:
            if s.get("INFOPLIST_FILE"):
                v = re.sub(r"^\$\((SRCROOT|PROJECT_DIR)\)/", "", s["INFOPLIST_FILE"])
                wanted.add(os.path.normpath(os.path.join(s.get("__dir", self.root), v)))

        def score(item):
            f, d = item
            rp = os.path.relpath(f, self.ios_dir) if f.startswith(self.ios_dir) else self.rel(f)
            sc = 0
            if os.path.normpath(f) in wanted:
                sc -= 100
            if any(k in d for k in ("UILaunchStoryboardName", "UIApplicationSceneManifest", "LSRequiresIPhoneOS", "UISupportedInterfaceOrientations")):
                sc -= 10
            if not f.startswith(self.ios_dir):
                sc += 50
            if re.search(r"(?i)(alpha|beta|debug|staging|dev|test|internal|qa|nightly|experimental|adhoc|enterprise|local)[-_ ]?Info\.plist$", os.path.basename(f)):
                sc += 20
            base = os.path.basename(f)
            if base == "Info.plist" or base[:-len("-Info.plist")] == os.path.basename(os.path.dirname(f)):
                sc -= 5
            return (sc, rp.count(os.sep), rp)
        self.main_plist = sorted(apps, key=score)[0][0]

    def _merge_info(self):
        if self.main_plist:
            d = dict(next(dd for f, dd, _ in self.info_plists if f == self.main_plist))
            for k in d:
                self.info[k] = d[k]
                self.info_src[k] = self.rel(self.main_plist)
        for s in self.app_settings:
            for k, v in s.items():
                if k.startswith("INFOPLIST_KEY_"):
                    key = k[len("INFOPLIST_KEY_"):]
                    if key not in self.info:
                        self.info[key] = v
                        self.info_src[key] = s["__line"] + " (build setting %s)" % k
        ios = self.expo.get("ios", {}) if isinstance(self.expo.get("ios"), dict) else {}
        for k, v in (ios.get("infoPlist") or {}).items():
            self.info.setdefault(k, v)
            self.info_src.setdefault(k, self.expo.get("__file", "app.json") + " (ios.infoPlist)")
        raw = self.expo.get("__raw", "")
        for m in re.finditer(r"(NS[A-Za-z]+UsageDescription|NFCReaderUsageDescription|ITSAppUsesNonExemptEncryption)['\"]?\s*:\s*(['\"][^'\"]*['\"]|true|false)", raw):
            self.info.setdefault(m.group(1), m.group(2).strip("'\""))
            self.info_src.setdefault(m.group(1), self.expo.get("__file"))
        if "usesNonExemptEncryption" in (ios.get("config") or {}):
            self.info.setdefault("ITSAppUsesNonExemptEncryption", ios["config"]["usesNonExemptEncryption"])
            self.info_src.setdefault("ITSAppUsesNonExemptEncryption", self.expo.get("__file") + " (ios.config)")
        if self.cordova_xml:
            p, t = self.cordova_xml
            for m in re.finditer(r"<(?:edit-config|config-file)[^>]*(?:target|parent)=\"([A-Za-z]+)\"[^>]*>\s*<string>([^<]*)</string>", t):
                self.info.setdefault(m.group(1), m.group(2))
                self.info_src.setdefault(m.group(1), "config.xml:%d" % line_of(t, m.start()))
        if self.unity:
            for uk, key in (("cameraUsageDescription", "NSCameraUsageDescription"), ("locationUsageDescription", "NSLocationWhenInUseUsageDescription"),
                            ("microphoneUsageDescription", "NSMicrophoneUsageDescription")):
                if uk in self.unity and self.unity[uk][0]:
                    self.info.setdefault(key, self.unity[uk][0])
                    self.info_src.setdefault(key, self.unity[uk][1])

    def _load_entitlements(self):
        wanted = {os.path.basename(s.get("CODE_SIGN_ENTITLEMENTS", "")) for s in self.app_settings if s.get("CODE_SIGN_ENTITLEMENTS")}
        for f, d in self.ent_files:
            base = os.path.basename(f)
            if wanted and base not in wanted and not re.search(r"Runner|App\.entitlements", f):
                continue
            if not wanted and re.search(r"(Widget|Extension|Intents|Notification|Share|Watch|Clip|Keyboard)", f, re.I):
                continue
            for k, v in d.items():
                self.entitlements.setdefault(k, v)
                self.ent_src.setdefault(k, self.rel(f))
        ios = self.expo.get("ios", {}) if isinstance(self.expo.get("ios"), dict) else {}
        for k, v in (ios.get("entitlements") or {}).items():
            self.entitlements.setdefault(k, v)
            self.ent_src.setdefault(k, self.expo.get("__file") + " (ios.entitlements)")
        if ios.get("usesAppleSignIn"):
            self.entitlements.setdefault("com.apple.developer.applesignin", ["Default"])
            self.ent_src.setdefault("com.apple.developer.applesignin", self.expo.get("__file") + " (ios.usesAppleSignIn)")

    def _load_metadata(self):
        for f in self.files:
            rp = self.rel(f).replace(os.sep, "/")
            m = re.search(r"(?:^|/)fastlane/metadata/([^/]+)/([a-z_]+)\.txt$", rp)
            if not m or m.group(1) in ("review_information", "trade_representative_contact_information", "android", "default"):
                continue
            self.metadata.setdefault(m.group(1), {})[m.group(2)] = (self.text(f).strip(), rp)

    def use_artifact(self, path, lists):
        cats = {c: v["binary_symbols"] for c, v in lists["required_reason_apis"]["categories"].items()}
        a = artifact_reader.read_artifact(path, cats)
        self.artifact = a
        if not a.get("error") and a.get("info"):
            self.info_source = "artifact"
            name = os.path.basename(path)
            for k, v in a["info"].items():
                self.info[k] = v
                self.info_src[k] = "%s Info.plist" % name
            for k in list(self.info):
                if k not in a["info"] and self.info_src.get(k, "").startswith(("app.json", "config.xml")) is False:
                    pass
            if a.get("entitlements"):
                self.entitlements = dict(a["entitlements"])
                self.ent_src = {k: "%s (signed entitlements)" % name for k in self.entitlements}
            mo = a.get("macho") or {}
            if mo.get("minos"):
                self.deployment_targets = [(mo["minos"], "%s (built minimum OS)" % name, "app")] + \
                    [t for t in self.deployment_targets if t[2] != "app"]
            fam = a["info"].get("UIDeviceFamily")
            if fam:
                self.device_family = {str(x) for x in fam}
        return a

    # ---------------------------------------------------------------- queries
    def has_dep(self, patterns):
        return [v for k, v in self.deps.items() if match_name(k, patterns)]

    def grep(self, pattern, files=None, flags=0, limit=8, skip_comments=True):
        rx = re.compile(pattern, flags)
        hits = []
        for f in (self.code_files if files is None else files):
            t = self.text(f)
            if not t:
                continue
            for m in rx.finditer(t):
                ln = line_of(t, m.start())
                line = t.splitlines()[ln - 1] if t else ""
                if skip_comments and re.match(r"\s*(//|#|\*|/\*)", line):
                    continue
                hits.append(("%s:%d" % (self.rel(f), ln), line.strip()[:200]))
                if len(hits) >= limit:
                    return hits
        return hits

    def any_code(self, pattern, files=None, flags=0):
        return bool(self.grep(pattern, files, flags, limit=1))

    def ui_files(self):
        return self.ui_text_files + self.code_files

    def min_target(self, scope="app"):
        vals = [(version_tuple(v), v, ev) for v, ev, sc in self.deployment_targets if sc == scope and version_tuple(v)]
        return min(vals) if vals else None


# --------------------------------------------------------------------------- auditor

class Auditor:
    def __init__(self, project, data, lists, today=None, release_date=None, soon_days=180):
        self.p = project
        self.data = data
        self.dl = data.get("deadlines", {})
        self.lists = lists
        self.today = today or dt.date.today()
        self.release = release_date
        self.soon_days = soon_days
        self.findings = []
        self.notes = []          # things checked and found fine / not applicable
        self.answers = []        # App Store Connect answers the code implies

    # ---------------------------------------------------------------- helpers
    def add(self, fid, title, area, timing, risk, certainty, why, fix, policy, evidence=None, deadline=None, guideline=None):
        f = Finding(fid, title, area, timing, risk, certainty, why, fix, policy, evidence, deadline, guideline)
        self.findings.append(f)
        return f

    def when(self, key):
        """Timing for an announced deadline: now once in effect (or before the planned release), else soon/later."""
        d = self.dl.get(key, {})
        date = parse_date(d.get("date"))
        if not date:
            return "later", None
        ref = self.release or self.today
        if date <= self.today or (self.release and date <= self.release):
            return "now", d["date"]
        return ("soon" if (date - ref).days <= self.soon_days else "later"), d["date"]

    def deadline_text(self, key):
        d = self.dl.get(key, {})
        if not d.get("date"):
            return ""
        date = parse_date(d["date"])
        if d.get("precision") == "month":
            return date.strftime("%B %Y")
        return date.strftime("%B %-d, %Y") if os.name != "nt" else date.strftime("%B %d, %Y")

    def g(self, n):
        return G + n

    def info(self, key):
        return self.p.info.get(key)

    def ev_info(self, key):
        return self.p.info_src.get(key) or (self.p.rel(self.p.main_plist) if self.p.main_plist else "Info.plist")

    def has_ios(self):
        return bool(self.p.main_plist or self.p.pbx or self.p.artifact or self.p.expo or self.p.unity
                    or self.p.kind in ("flutter", "react-native", "capacitor", "cordova"))

    # ---------------------------------------------------------------- run
    def run(self):
        checks = [self.check_toolchain, self.check_deployment_target, self.check_uiscene, self.check_launch_screen,
                  self.check_design_compat, self.check_ipad, self.check_export, self.check_privacy_manifest,
                  self.check_sdk_list, self.check_usage_strings, self.check_flutter_permission_macros, self.check_ats,
                  self.check_background_modes, self.check_entitlements, self.check_queries_schemes, self.check_payments,
                  self.check_accounts, self.check_tracking, self.check_ai, self.check_ugc, self.check_webview_wrapper,
                  self.check_content, self.check_dynamic_code, self.check_private_api, self.check_age_assurance,
                  self.check_secrets, self.check_metadata, self.check_icon, self.check_artifact]
        for c in checks:
            try:
                c()
            except Exception as e:  # a single broken check never kills the audit
                self.notes.append("Check %s skipped after an error: %s" % (c.__name__, e))
        self.findings.sort(key=lambda f: (["now", "verify", "soon", "later", "advisory"].index(f.bucket),
                                          Finding.RISK[f.risk], f.id))
        return self.findings

    # ---------------------------------------------------------------- toolchain / SDK
    def check_toolchain(self):
        pins = []
        for f in self.p.ci_files:
            t = self.p.text(f)
            for m in re.finditer(r"(?:xcode[-_ ]?version|xcode:|XCODE_VERSION|xcversion select|xcodes select|Xcode_|/Applications/Xcode[-_]?)\s*[:=]?\s*['\"]?(\d{2})(?:\.\d+)*", t, re.I):
                pins.append((int(m.group(1)), "%s:%d" % (self.p.rel(f), line_of(t, m.start()))))
            if os.path.basename(f) == ".xcode-version":
                m = re.match(r"\s*(\d+)", t)
                if m:
                    pins.append((int(m.group(1)), self.p.rel(f)))
            for m in re.finditer(r"macos-(1[0-5]|2\d)\b", t):
                if int(m.group(1)) <= 14:
                    pins.append((15, "%s:%d (runner macos-%s ships Xcode 15/16 at most)" % (self.p.rel(f), line_of(t, m.start()), m.group(1))))
        mo = (self.p.artifact or {}).get("macho") or {}
        built_sdk = version_tuple(mo.get("sdk", "")) if mo.get("sdk") else None
        need26 = self.dl.get("sdk_26", {}).get("min_xcode", 26)
        old = [p for p in pins if p[0] < need26]
        if built_sdk and built_sdk[0] < 26:
            self.add("SDK-OLD-BUILD", "This build uses the iOS %s SDK; uploads need the iOS 26 SDK or later" % mo["sdk"], "Toolchain",
                     "now", "critical", "confirmed",
                     "Since %s App Store Connect rejects uploads not built with Xcode 26 and the iOS 26 SDK." % self.deadline_text("sdk_26"),
                     "Rebuild with Xcode 26 or later (and update CI runners).", self.dl["sdk_26"]["source"],
                     ["%s (Mach-O SDK %s)" % (os.path.basename(self.p.artifact["path"]), mo["sdk"])], self.dl["sdk_26"]["date"])
        elif old:
            self.add("SDK-OLD-CI", "CI pins an Xcode older than 26", "Toolchain", "now", "high", "likely",
                     "Builds from Xcode %s cannot be uploaded since %s." % (old[0][0], self.deadline_text("sdk_26")),
                     "Move the CI image / xcode-version to Xcode 26 or later.", self.dl["sdk_26"]["source"],
                     [e for _, e in old], self.dl["sdk_26"]["date"])
        timing, date = self.when("sdk_27")
        if (built_sdk and built_sdk[0] < 27) or (not built_sdk and not any(v >= 27 for v, _ in pins)):
            ev = ["%s (built with SDK %s)" % (os.path.basename(self.p.artifact["path"]), mo["sdk"])] if built_sdk else [e for _, e in pins][:3]
            self.add("SDK-27", "Plan the move to Xcode 27 and the iOS 27 SDK", "Toolchain", timing, "high", "confirmed" if built_sdk else "check",
                     "Apple says uploads must be built with the iOS & iPadOS 27 SDK starting %s. Building with it also turns on the UIScene, "
                     "launch screen and Liquid Glass changes listed in this report." % self.deadline_text("sdk_27"),
                     "Budget time to build and test on Xcode 27 before %s; update CI images at the same time." % self.deadline_text("sdk_27"),
                     self.dl["sdk_27"]["source"], ev or ["no Xcode pin found in CI files"], date)

    def check_deployment_target(self):
        self._pods_target()
        mt = self.p.min_target("app")
        if not mt:
            if self.has_ios() and self.p.kind not in ("expo",):
                self.notes.append("Deployment target not found in pbxproj, xcconfig or framework config; check it in Xcode.")
            elif self.p.kind == "expo":
                self.notes.append("Expo managed app: deployment target comes from the Expo SDK version (Expo SDK 53+ uses iOS 15.1).")
            return
        tup, v, ev = mt
        if tup < (13,):
            self.add("TARGET-BELOW-13", "Deployment target iOS %s is below the iOS 13 minimum" % v, "Toolchain", "now", "critical", "confirmed",
                     "Since %s new uploads must target iOS 13 or later." % self.deadline_text("min_target_13"),
                     "Raise IPHONEOS_DEPLOYMENT_TARGET (and the Podfile `platform :ios`) to at least 15.0 so the April 2027 rule is covered too.",
                     self.dl["min_target_13"]["source"], [ev], self.dl["min_target_13"]["date"])
        if tup < (15,):
            timing, date = self.when("min_target_15")
            self.add("TARGET-BELOW-15", "Deployment target iOS %s will be too low from %s" % (v, self.deadline_text("min_target_15")), "Toolchain",
                     timing, "high", "confirmed",
                     "Apple announced that from %s iOS and iPadOS apps must target iOS 15 or later." % self.deadline_text("min_target_15"),
                     "Raise the deployment target to 15.0 or later in every place it is set (target build settings, xcconfig, Podfile, "
                     "Package.swift, Expo build properties, Unity Player Settings), then retest on the oldest supported device.",
                     self.dl["min_target_15"]["source"], [ev], date)
    def _pods_target(self):
        for v2, ev2, sc in self.p.deployment_targets:
            vt = version_tuple(v2)
            if sc == "pods" and vt and vt < (13,):
                self.add("TARGET-PODS-LOW", "Podfile platform iOS %s is below iOS 13" % v2, "Toolchain", "now", "medium", "likely",
                         "Pods built for an older minimum can force warnings and old code paths, and many current SDKs refuse to install.",
                         "Set `platform :ios, '15.0'` and add a post_install hook that sets IPHONEOS_DEPLOYMENT_TARGET for every pod.",
                         self.dl["min_target_13"]["source"], [ev2])

    def check_uiscene(self):
        if self.p.kind in ("unity",):
            pass
        if "UIApplicationSceneManifest" in self.p.info:
            return
        if any(s.get("INFOPLIST_KEY_UIApplicationSceneManifest_Generation") == "YES" for s in self.p.app_settings):
            return
        swiftui_app = self.p.any_code(r"@main\s+struct\s+\w+\s*:\s*App\b", self.p.native_files)
        if swiftui_app:
            return
        if not (self.p.native_files or self.p.main_plist or self.p.artifact):
            return
        if self.p.kind == "expo":
            timing, date = self.when("uiscene_required")
            self.add("UISCENE-EXPO", "Confirm your Expo SDK builds a scene-based app before the iOS 27 SDK is required", "Toolchain", timing,
                     "medium", "check",
                     "Expo generates the native project. Apple TN3187 says UIKit apps built with the next SDK after iOS 26 must use the "
                     "UIScene life cycle or they won't launch.",
                     "Upgrade to an Expo SDK release that states UIScene support, run `npx expo prebuild --clean`, and check the generated "
                     "Info.plist has UIApplicationSceneManifest.", POLICY["uiscene"], [self.p.expo.get("__file", "app.json")], date)
            return
        main_files = [f for f in self.p.native_files
                      if not re.search(r"(?i)(extension|widget|clip|intents|notification|share|watch|sticker|keyboard|nse)[^/]*/", self.p.rel(f).replace(os.sep, "/"))]
        appdelegate = self.p.grep(r"UIApplicationMain|@main\s+class\s+\w+.*UIApplicationDelegate|@UIApplicationMain|UIApplicationDelegate>|class\s+AppDelegate", main_files, limit=3)
        if not appdelegate and not self.p.artifact:
            return
        timing, date = self.when("uiscene_required")
        tips = {"flutter": " Flutter: upgrade to Flutter 3.38+ and follow the 'UISceneDelegate adoption' migration (FlutterSceneDelegate).",
                "react-native": " React Native: add a SceneDelegate (RN 0.79+ templates) or upgrade to a version that ships one.",
                "expo-prebuild": " Expo: upgrade to an Expo SDK whose template uses the scene life cycle, then prebuild again.",
                "capacitor": " Capacitor: upgrade to a Capacitor version whose iOS template uses scenes.",
                "unity": " Unity: use a Unity version that generates a scene-based Xcode project (check Unity's iOS 27 notes)."}
        self.add("UISCENE", "App still uses the old app-delegate-only life cycle (no UIScene)", "Toolchain", timing, "critical", "likely",
                 "Apple TN3187: once you build with the SDK after iOS 26, a UIKit app without UIApplicationSceneManifest will not launch. "
                 "That SDK is required for uploads from %s." % self.deadline_text("uiscene_required"),
                 "Add a scene delegate and UIApplicationSceneManifest to Info.plist, move window set-up from application(_:didFinishLaunching...) "
                 "into scene(_:willConnectTo:options:), and move open-URL / state handling to the scene callbacks." + tips.get(self.p.kind, ""),
                 POLICY["uiscene"], [e for e, _ in appdelegate] or [self.ev_info("CFBundleIdentifier")], date)

    def check_launch_screen(self):
        if not (self.p.main_plist or self.p.app_settings or self.p.artifact):
            return
        has = any(k in self.p.info for k in ("UILaunchStoryboardName", "UILaunchScreen", "UILaunchScreens", "UILaunchScreen_Generation"))
        has = has or any(s.get("INFOPLIST_KEY_UILaunchScreen_Generation") == "YES" or s.get("INFOPLIST_KEY_UILaunchStoryboardName")
                         for s in self.p.app_settings)
        if has:
            return
        timing, date = self.when("launch_screen_27")
        self.add("LAUNCH-SCREEN", "No launch screen configured", "Toolchain", timing if timing != "later" else "soon", "high", "likely",
                 "Apps built with the iOS 27 SDK must have a launch screen (ITMS-90870); without one, older SDK builds also run letterboxed on new screen sizes.",
                 "Add a LaunchScreen.storyboard and set UILaunchStoryboardName, or add a UILaunchScreen dictionary to Info.plist.",
                 self.dl["launch_screen_27"]["source"], [self.ev_info("CFBundleIdentifier")], date)

    def check_design_compat(self):
        v = self.info("UIDesignRequiresCompatibility")
        if v in (True, "YES", "true", "1"):
            timing, date = self.when("design_compat_removed")
            self.add("LIQUID-GLASS-OPTOUT", "App opts out of the new design with UIDesignRequiresCompatibility", "Design", timing, "medium", "confirmed",
                     "The opt-out is ignored once you build with the iOS 27 SDK, so the app will get Liquid Glass styling anyway.",
                     "Test every screen with the new design now (remove the key in a branch) and fix custom bars, tab bars and contrast issues.",
                     self.dl["design_compat_removed"]["source"], [self.ev_info("UIDesignRequiresCompatibility")], date)

    def check_ipad(self):
        fam = self.p.device_family
        if "2" not in fam:
            return
        if self.info("UIRequiresFullScreen") in (True, "YES", "true"):
            self.add("IPAD-FULLSCREEN", "UIRequiresFullScreen is set; iPad multitasking is turned off", "Design", "later", "low", "confirmed",
                     "Apple has deprecated UIRequiresFullScreen; newer iPadOS windowing expects resizable apps.",
                     "Plan to support resizable windows and remove the key.", POLICY["guidelines"], [self.ev_info("UIRequiresFullScreen")])
            return
        ori = self.info("UISupportedInterfaceOrientations~ipad") or self.info("UISupportedInterfaceOrientations")
        if isinstance(ori, list) and len(ori) < 4 and not self.p.artifact:
            self.add("IPAD-ORIENTATIONS", "iPad build does not list all four orientations", "Design", "now", "medium", "likely",
                     "Upload fails with ITMS-90474 when an iPad app that supports multitasking does not support all orientations.",
                     "Add all four orientations to UISupportedInterfaceOrientations~ipad, or set UIRequiresFullScreen if you truly can't.",
                     POLICY["submissions"], [self.ev_info("UISupportedInterfaceOrientations~ipad")])

    def check_export(self):
        if not self.has_ios():
            return
        v = self.info("ITSAppUsesNonExemptEncryption")
        crypto = self.p.has_dep(CRYPTO_LIBS)
        if v is None:
            self.answers.append("Export compliance: App Store Connect will ask about encryption on every build unless Info.plist sets "
                                "ITSAppUsesNonExemptEncryption.")
            if crypto:
                self.add("EXPORT-CRYPTO", "Custom crypto libraries found and no export-compliance key", "Compliance", "now", "medium", "check",
                         "Apps using encryption beyond HTTPS/Apple APIs may need export documentation (and a French declaration for France).",
                         "Decide whether the app uses non-exempt encryption, then set ITSAppUsesNonExemptEncryption and upload documents if needed.",
                         POLICY["export"], ["%s (%s)" % (d[0], d[2]) for d in crypto[:3]])
        elif v in (False, "NO", "false", "0") and crypto:
            self.add("EXPORT-DECLARED-NO", "Info.plist says no non-exempt encryption, but crypto libraries are linked", "Compliance", "now", "medium", "check",
                     "A wrong export answer is a legal declaration; check whether these libraries do encryption that is not exempt.",
                     "Confirm the use is exempt (e.g. only authentication or HTTPS) or change the key and file documentation.",
                     POLICY["export"], [self.ev_info("ITSAppUsesNonExemptEncryption")] + ["%s (%s)" % (d[0], d[2]) for d in crypto[:3]])

    # ---------------------------------------------------------------- privacy manifests
    def _app_manifests(self):
        out = []
        for f, d in self.p.privacy_manifests:
            rp = self.p.rel(f).replace(os.sep, "/")
            if re.search(r"(^|/)(Pods|node_modules|Carthage|\.symlinks|SourcePackages|vendor)/", rp):
                continue
            out.append((f, d))
        return out

    def check_privacy_manifest(self):
        if not self.has_ios():
            return
        cats = self.lists["required_reason_apis"]["categories"]
        manifests = self._app_manifests()
        art = self.p.artifact or {}
        if art.get("privacy_manifests") is not None and art.get("info"):
            app_manifest = art["privacy_manifests"].get("app")
            manifests_art = [("%s PrivacyInfo.xcprivacy" % os.path.basename(art["path"]), app_manifest)] if app_manifest else []
        else:
            manifests_art = None
        declared = {}
        tracking = None
        domains = []
        for f, d in (manifests_art if manifests_art is not None else manifests):
            name = f if isinstance(f, str) and not os.path.isabs(f) else self.p.rel(f)
            if not isinstance(d, dict) or d.get("_invalid"):
                self.add("PM-INVALID", "Privacy manifest can't be parsed", "Privacy", "now", "high", "confirmed",
                         "A malformed PrivacyInfo.xcprivacy is the same as none (ITMS-91053/91056).",
                         "Recreate it in Xcode (File > New > App Privacy) and check it opens in the plist editor.",
                         POLICY["privacy_manifest"], [name])
                continue
            for item in d.get("NSPrivacyAccessedAPITypes", []) or []:
                cat = item.get("NSPrivacyAccessedAPIType", "")
                reasons = item.get("NSPrivacyAccessedAPITypeReasons", []) or []
                declared.setdefault(cat, set()).update(reasons)
                valid = set(cats.get(cat, {}).get("reasons", []))
                if cat and cat not in cats:
                    self.add("PM-UNKNOWN-CATEGORY", "Unknown required-reason category %s" % cat, "Privacy", "now", "high", "confirmed",
                             "Apple only accepts its five published categories; an unknown one is rejected (ITMS-91056).",
                             "Use one of: " + ", ".join(sorted(cats)), POLICY["required_reason"], [name])
                elif not reasons:
                    self.add("PM-NO-REASON", "%s declared without a reason code" % cats[cat]["label"], "Privacy", "now", "high", "confirmed",
                             "Each declared category needs at least one approved reason (ITMS-91053).",
                             "Add the reason code that matches your use: " + ", ".join(sorted(valid)), POLICY["required_reason"], [name])
                else:
                    bad = [r for r in reasons if r not in valid]
                    if bad:
                        self.add("PM-BAD-REASON", "Reason code %s is not valid for %s" % (", ".join(bad), cats[cat]["label"]), "Privacy",
                                 "now", "high", "confirmed", "Upload fails with ITMS-91056 for reasons Apple did not publish for that category.",
                                 "Use only: " + ", ".join(sorted(valid)), POLICY["required_reason"], [name])
            if d.get("NSPrivacyTracking") is not None:
                tracking = tracking or bool(d.get("NSPrivacyTracking"))
            domains += d.get("NSPrivacyTrackingDomains", []) or []
            if d.get("NSPrivacyTracking") and not d.get("NSPrivacyTrackingDomains"):
                self.add("PM-TRACKING-NO-DOMAINS", "Manifest says the app tracks but lists no tracking domains", "Privacy", "now", "medium", "likely",
                         "With NSPrivacyTracking true, iOS blocks connections to tracking domains until the user allows tracking; you must list them.",
                         "List the tracking domains your SDKs contact in NSPrivacyTrackingDomains.", POLICY["privacy_manifest"], [name])
        have_manifest = bool(manifests_art) if manifests_art is not None else bool(manifests)
        expo_pm = (self.p.expo.get("ios") or {}).get("privacyManifests") if isinstance(self.p.expo.get("ios"), dict) else None
        if manifests_art is None and (expo_pm or "privacyManifests" in self.p.expo.get("__raw", "")):
            have_manifest = True
            for item in (expo_pm or {}).get("NSPrivacyAccessedAPITypes", []) or []:
                declared.setdefault(item.get("NSPrivacyAccessedAPIType", ""), set()).update(item.get("NSPrivacyAccessedAPITypeReasons", []) or [])
            if not expo_pm:
                for c in cats:
                    if c in self.p.expo.get("__raw", ""):
                        declared.setdefault(c, set())
        if manifests_art is None and manifests:
            in_target = any("PrivacyInfo.xcprivacy in Resources" in t for _, t in self.p.pbx)
            if self.p.pbx and not in_target and self.p.kind in ("native", "react-native", "expo-prebuild", "flutter", "capacitor", "cordova"):
                if not any(re.search(r"PBXFileSystemSynchronizedRootGroup", t) for _, t in self.p.pbx):
                    self.add("PM-NOT-IN-TARGET", "PrivacyInfo.xcprivacy exists but is not in the app's Copy Bundle Resources", "Privacy", "now", "high", "likely",
                             "A manifest that is not copied into the app does not count; uploads still get ITMS-91053.",
                             "In Xcode select the file, tick the app target under Target Membership, and confirm it appears in Build Phases > Copy Bundle Resources.",
                             POLICY["privacy_manifest"], [self.p.rel(manifests[0][0])])
        # what does the code / binary use?
        used = {}
        if art.get("reason_symbols"):
            for cat, by in art["reason_symbols"].items():
                if "app" in by:
                    used[cat] = ["%s binary: %s" % (os.path.basename(art["path"]), ", ".join(by["app"][:4]))]
        else:
            for cat, spec in cats.items():
                for pat in spec["source_patterns"]:
                    hits = self.p.grep(pat, self.p.native_files, limit=2)
                    if hits:
                        used.setdefault(cat, []).extend(e for e, _ in hits)
                        break
            if self.p.kind in ("react-native", "expo", "expo-prebuild"):
                for cat, why in (("NSPrivacyAccessedAPICategoryUserDefaults", "React Native core"),
                                 ("NSPrivacyAccessedAPICategoryFileTimestamp", "React Native core"),
                                 ("NSPrivacyAccessedAPICategorySystemBootTime", "React Native core")):
                    used.setdefault(cat, []).append("%s (%s uses it)" % (os.path.basename(self.p.root) or "package.json", why))
            if self.p.kind == "flutter":
                used.setdefault("NSPrivacyAccessedAPICategoryUserDefaults", [])
                if self.p.has_dep(["shared_preferences*"]):
                    used["NSPrivacyAccessedAPICategoryUserDefaults"].append("pubspec: shared_preferences (plugin ships its own manifest; check your own code)")
                if not used["NSPrivacyAccessedAPICategoryUserDefaults"]:
                    used.pop("NSPrivacyAccessedAPICategoryUserDefaults")
        missing = {c: ev for c, ev in used.items() if c not in declared}
        if not have_manifest and (used or self.p.native_files or self.p.artifact):
            self.add("PM-MISSING", "No privacy manifest (PrivacyInfo.xcprivacy) in the app", "Privacy", "now",
                     "critical" if used else "high", "confirmed" if self.p.artifact else "likely",
                     "Since May 1, 2024 uploads that use required-reason APIs without declaring them get ITMS-91053; a manifest is also "
                     "where you declare tracking and collected data.",
                     "Add PrivacyInfo.xcprivacy to the app target and declare: " + (", ".join(
                         "%s (%s)" % (cats[c]["label"], "/".join(cats[c]["reasons"][:2])) for c in sorted(missing)) or "tracking and collected data types") + ".",
                     POLICY["privacy_manifest"], sum((ev[:2] for ev in missing.values()), []) or ["no PrivacyInfo.xcprivacy found"],
                     self.dl["privacy_manifests"]["date"])
        elif missing:
            for c, ev in sorted(missing.items()):
                self.add("PM-UNDECLARED-" + c.replace("NSPrivacyAccessedAPICategory", "").upper(),
                         "%s used but not declared in the privacy manifest" % cats[c]["label"], "Privacy", "now", "high",
                         "confirmed" if self.p.artifact else "likely",
                         "Apple sends ITMS-91053 and blocks the upload when a required-reason API is used without an approved reason.",
                         "Add %s to NSPrivacyAccessedAPITypes with the reason that fits (%s)." % (c, ", ".join(cats[c]["reasons"])),
                         POLICY["required_reason"], ev[:4], self.dl["privacy_manifests"]["date"])
        self._tracking_consistency(tracking, domains)

    def _tracking_consistency(self, tracking, domains):
        ads = self.p.has_dep(ADS + ATTRIBUTION)
        att_key = self.info("NSUserTrackingUsageDescription")
        if tracking is False and (att_key or ads):
            self.add("PM-TRACKING-FALSE", "Manifest says no tracking, but tracking signals are present", "Privacy", "now", "medium", "check",
                     "Apple compares the manifest, the App Privacy answers and what the app does; a mismatch is a 5.1.2 rejection.",
                     "If the app or an SDK tracks users across other companies' apps or sites, set NSPrivacyTracking to true and list the domains.",
                     self.g("5.1.2"), (["NSUserTrackingUsageDescription in " + self.ev_info("NSUserTrackingUsageDescription")] if att_key else [])
                     + ["%s (%s)" % (d[0], d[2]) for d in ads[:3]])

    def check_sdk_list(self):
        names = [n.lower() for n in self.lists["privacy_sdks"]["names"]]
        hits = []
        for k, (name, ver, f) in self.p.deps.items():
            base = k.split("/")[-1]
            if base in names or k in names:
                hits.append("%s %s (%s)" % (name, ver, f))
        art = self.p.artifact or {}
        no_manifest = []
        if art.get("frameworks") is not None and art.get("info"):
            for fw in art.get("frameworks", []):
                fwl = fw.lower().replace(".dylib", "")
                if fwl in names and fw not in art.get("privacy_manifests", {}):
                    no_manifest.append(fw)
        if no_manifest:
            self.add("SDK-NO-MANIFEST", "Apple-listed SDKs shipped without their own privacy manifest", "Privacy", "now", "critical", "confirmed",
                     "Uploads fail with ITMS-91061 when a listed SDK lacks its privacy manifest (and signature, for binary SDKs).",
                     "Update each SDK to a version that ships PrivacyInfo.xcprivacy (and is signed if it is a binary framework).",
                     POLICY["sdk_list"], ["%s in %s" % (n, os.path.basename(art["path"])) for n in no_manifest])
        elif hits:
            self.add("SDK-LISTED", "%d dependencies are on Apple's privacy-impacting SDK list" % len(hits), "Privacy", "now", "medium", "check",
                     "Each listed SDK must ship a privacy manifest (and a signature if binary); old versions don't, and the upload fails with ITMS-91061.",
                     "Make sure each is at a version from 2024 or later that includes PrivacyInfo.xcprivacy; scan the built .ipa with --artifact to confirm.",
                     POLICY["sdk_list"], hits[:12])
        for fw in self.p.vendored_frameworks:
            if not any(n.endswith("PrivacyInfo.xcprivacy") for n in os.listdir(fw) for _ in [0]) and \
                    not any(fn == "PrivacyInfo.xcprivacy" for _, _, fns in os.walk(fw) for fn in fns):
                if os.path.basename(fw).replace(".xcframework", "").lower() in names:
                    self.add("SDK-VENDORED-NO-MANIFEST", "Vendored %s has no privacy manifest" % os.path.basename(fw), "Privacy", "now",
                             "critical", "likely", "Listed binary SDKs need a manifest and signature (ITMS-91061).",
                             "Replace it with the vendor's current signed xcframework.", POLICY["sdk_list"], [self.p.rel(fw)])

    # ---------------------------------------------------------------- permissions
    def check_usage_strings(self):
        if not self.has_ios():
            return
        native = self.p.native_files + [f for f in self.p.code_files if f.endswith(".cs")]
        expo_plugins = set()
        for pl in self.p.expo.get("plugins", []) or []:
            expo_plugins.add(pl if isinstance(pl, str) else (pl[0] if pl else ""))
        for key, what, rx, deps, alts in USAGE:
            ev = []
            hits = self.p.grep(rx, native, limit=2) if rx else []
            ev += [e for e, _ in hits]
            dh = self.p.has_dep(deps)
            ev += ["%s (%s)" % (d[0], d[2]) for d in dh[:2]]
            if not ev:
                continue
            val = self.info(key)
            if val is None:
                val = next((self.info(a) for a in alts if self.info(a) is not None), None)
            if val is None and self.p.kind.startswith("expo") and any(d[0] in EXPO_DEFAULT_STRING_PLUGINS for d in dh):
                raw = self.p.expo.get("__raw", "")
                configured = any(d[0] in expo_plugins for d in dh) or any(
                    re.search(r"['\"]%s['\"]\s*,\s*\{" % re.escape(d[0]), raw) for d in dh)
                if not configured:
                    self.add("PERM-EXPO-DEFAULT-" + what.split()[0].upper(), "Expo will use its default %s permission text" % what, "Permissions",
                             "now", "medium", "likely",
                             "Expo fills in generic text like 'Allow $(PRODUCT_NAME) to access your camera'; App Review rejects purpose strings "
                             "that don't say why the app needs the data (5.1.1(i)).",
                             "Add the config plugin to app.json `plugins` with a specific message, e.g. [\"%s\", {...Permission: \"Scan receipts to add expenses\"}]." % dh[0][0],
                             self.g("5.1.1"), ev[:3], guideline="5.1.1(i)")
                continue
            if val is None:
                only_dep = not hits
                self.add("PERM-MISSING-" + key.replace("UsageDescription", "").replace("NS", "").upper(),
                         "Missing %s for %s" % (key, what), "Permissions", "now",
                         "critical" if not only_dep else "high", "likely" if not only_dep else "check",
                         "iOS crashes the app the moment it asks for %s without this key, and uploads that link the API get ITMS-90683." % what,
                         "Add %s to Info.plist with a sentence that says what the app does with it, e.g. 'Take a photo of your receipt to add it to an expense.'%s" % (
                             key, " If the plugin is installed but the feature is not used, remove it or exclude the subspec." if only_dep else ""),
                         self.g("5.1.1"), ev[:4], guideline="5.1.1(i)")
                continue
            sval = str(val)
            if is_vague(sval):
                self.add("PERM-VAGUE-" + key.replace("UsageDescription", "").replace("NS", "").upper(),
                         "%s text is too vague: \"%s\"" % (key, sval[:80]), "Permissions", "now", "medium", "check",
                         "App Review rejects purpose strings that don't explain the specific use (5.1.1(i), one of the most common rejections).",
                         "Say what feature uses it and why, in the app's language(s): 'Use your location to show stores near you.'",
                         self.g("5.1.1"), [self.ev_info(key)], guideline="5.1.1(i)")
        if self.info("NSLocationAlwaysAndWhenInUseUsageDescription") is not None or self.p.any_code(r"requestAlwaysAuthorization", native):
            self.add("PERM-LOCATION-ALWAYS", "App asks for Always location", "Permissions", "now", "medium", "check",
                     "Reviewers check that background location is essential and visible to the user (2.5.4, 5.1.1).",
                     "Only request Always after When In Use, when a feature clearly needs it, and describe it in review notes.",
                     self.g("2.5.4"), [self.ev_info("NSLocationAlwaysAndWhenInUseUsageDescription")], guideline="2.5.4")
        if self.info("NSPhotoLibraryUsageDescription") and not self.p.any_code(USAGE[1][2], native) and \
                self.p.any_code(r"PHPickerViewController|PhotosPicker|PHPickerConfiguration", native):
            self.add("PERM-PHOTOS-NOT-NEEDED", "Full photo-library permission requested while the app uses the system photo picker", "Permissions",
                     "now", "low", "likely", "PHPicker / PhotosPicker need no permission; asking anyway looks like over-collection.",
                     "Remove NSPhotoLibraryUsageDescription unless you read the library directly.", self.g("5.1.1"),
                     [self.ev_info("NSPhotoLibraryUsageDescription")])
        if self.info("NSCalendarsUsageDescription") and not self.info("NSCalendarsFullAccessUsageDescription") and \
                self.p.any_code(r"EKEventStore", native):
            self.add("PERM-CALENDAR-OLD-KEY", "Only the old NSCalendarsUsageDescription key is set", "Permissions", "now", "medium", "likely",
                     "Since iOS 17 calendar access needs NSCalendarsFullAccessUsageDescription or ...WriteOnlyAccess...; the old key alone fails silently.",
                     "Add NSCalendarsFullAccessUsageDescription (or the write-only key) and call requestFullAccessToEvents.",
                     self.g("5.1.1"), [self.ev_info("NSCalendarsUsageDescription")])

    def check_flutter_permission_macros(self):
        if self.p.kind != "flutter" or not self.p.has_dep(PERMISSION_HANDLER):
            return
        pod = os.path.join(self.p.ios_dir, "Podfile")
        t = self.p.text(pod) if os.path.isfile(pod) else ""
        if "PERMISSION_" not in t:
            self.add("FLUTTER-PERMISSION-MACROS", "permission_handler is used but the Podfile sets no PERMISSION_ macros", "Permissions", "now", "high", "likely",
                     "Without the GCC_PREPROCESSOR_DEFINITIONS macros the plugin compiles out the permission code, so requests return 'denied' "
                     "and reviewers can't reach the feature (2.1), or every permission API is linked (ITMS-90683).",
                     "In ios/Podfile post_install, add 'PERMISSION_CAMERA=1' etc. for exactly the permissions you use (see permission_handler README).",
                     self.g("2.1"), [self.p.rel(pod) if os.path.isfile(pod) else "ios/Podfile"])

    def check_ats(self):
        ats = self.info("NSAppTransportSecurity") or {}
        ev = self.ev_info("NSAppTransportSecurity")
        if isinstance(ats, dict) and ats.get("NSAllowsArbitraryLoads") in (True, "YES", "true"):
            self.add("ATS-ARBITRARY", "App Transport Security is turned off (NSAllowsArbitraryLoads)", "Security", "now", "medium", "likely",
                     "App Review asks for a justification; plain HTTP exposes user data (5.1.1, 1.6).",
                     "Remove NSAllowsArbitraryLoads and add NSExceptionDomains only for the hosts that truly need HTTP.",
                     self.g("1.6"), [ev])
        if self.p.capacitor.get("cleartext"):
            self.add("ATS-CAP-CLEARTEXT", "Capacitor server.cleartext is true", "Security", "now", "low", "likely",
                     "Cleartext is for live reload during development; shipping it widens what the WebView may load.",
                     "Remove server.cleartext (and server.url) from the release config.", self.g("1.6"), [self.p.capacitor["cleartext"]])
        hits = self.p.grep(r"[\"']http://(?!localhost|127\.0\.0\.1|10\.0\.2\.2|www\.w3\.org|schemas\.|ns\.adobe|purl\.org|www\.apple\.com/DTDs)[a-z0-9.-]+",
                           self.p.code_files, limit=4)
        dev = self.p.grep(r"[\"']https?://(localhost|127\.0\.0\.1|10\.0\.2\.2|192\.168\.\d+\.\d+|[a-z0-9-]+\.ngrok(-free)?\.(io|app)|[a-z0-9-]+\.local)\b",
                          self.p.code_files, limit=4)
        if dev:
            self.add("DEV-URL", "Development server address in app code", "Functionality", "now", "medium", "check",
                     "If a release build still points at localhost, ngrok or a LAN address, the reviewer sees a broken app (2.1).",
                     "Make sure release builds read the production URL (build configuration or .xcconfig).", self.g("2.1"), [e for e, _ in dev])
        if hits and not (isinstance(ats, dict) and ats.get("NSAllowsArbitraryLoads")):
            self.add("HTTP-URL", "Plain http:// URLs in code", "Security", "now", "low", "check",
                     "ATS blocks them by default, so those requests fail silently unless an exception is set.",
                     "Switch to https:// or add a narrow NSExceptionDomains entry.", self.g("1.6"), [e for e, _ in hits])

    def check_background_modes(self):
        modes = self.info("UIBackgroundModes") or []
        if isinstance(modes, str):
            modes = [modes]
        for m in modes:
            spec = BACKGROUND_MODES.get(m)
            if not spec:
                continue
            rx, deps = spec
            used = self.p.any_code(rx, self.p.native_files) or bool(self.p.has_dep(deps)) if self.p.kind != "native" else self.p.any_code(rx, self.p.native_files) or bool(self.p.has_dep(deps))
            if not used:
                strong = m in ("audio", "location", "voip")
                self.add("BG-UNUSED-" + m.upper(), "Background mode '%s' declared but nothing uses it" % m, "Functionality", "now",
                         "high" if strong else "medium", "likely" if strong and self.p.kind == "native" else "check",
                         "App Review rejects background modes the app doesn't need (2.5.4); audio and location are checked by hand.",
                         "Remove '%s' from UIBackgroundModes, or describe the feature that needs it in review notes." % m,
                         self.g("2.5.4"), [self.ev_info("UIBackgroundModes")], guideline="2.5.4")
            elif m in ("audio", "location", "voip"):
                self.answers.append("Review notes: explain why background '%s' is needed and how to trigger it." % m)
        if ("fetch" in modes or "processing" in modes) and self.p.any_code(r"BGTaskScheduler", self.p.native_files) \
                and not self.info("BGTaskSchedulerPermittedIdentifiers"):
            self.add("BG-TASK-IDS", "BGTaskScheduler used without BGTaskSchedulerPermittedIdentifiers", "Functionality", "now", "medium", "likely",
                     "Registering an identifier that is not in Info.plist crashes at launch.",
                     "List every task identifier in BGTaskSchedulerPermittedIdentifiers.", POLICY["guidelines"],
                     [e for e, _ in self.p.grep(r"BGTaskScheduler", self.p.native_files, limit=2)])

    def check_entitlements(self):
        ent = self.p.entitlements
        uses_push = self.p.any_code(r"registerForRemoteNotifications|UNUserNotificationCenter.*requestAuthorization", self.p.native_files) or self.p.has_dep(PUSH_DEPS)
        if uses_push and "aps-environment" not in ent and self.p.kind != "expo" and \
                (any(not re.search(r"(?i)(extension|widget|clip|nse|share|intent)", f) for f, _ in self.p.ent_files) or self.p.artifact):
            self.add("PUSH-NO-ENTITLEMENT", "Push notifications used but no aps-environment entitlement", "Functionality", "now", "medium", "likely",
                     "Without the Push Notifications capability, registration fails and App Store Connect warns (ITMS-90078).",
                     "Add the Push Notifications capability to the app target.", POLICY["submissions"],
                     [e for e, _ in self.p.grep(r"registerForRemoteNotifications", self.p.native_files, limit=1)] or ["push SDK in dependencies"])
        if "com.apple.developer.healthkit" in ent:
            if not self.p.any_code(r"HKHealthStore", self.p.native_files) and not self.p.has_dep(USAGE[13][3]):
                self.add("HEALTHKIT-UNUSED", "HealthKit entitlement without HealthKit use", "Functionality", "now", "medium", "likely",
                         "Apps with the HealthKit capability must use it clearly in the app (2.5.1, 27.x).",
                         "Remove the HealthKit capability or show the feature that uses it.", self.g("2.5.1"), [self.p.ent_src.get("com.apple.developer.healthkit")])
            self.answers.append("App Privacy: Health data collected; Health data may not be used for ads or sold (5.1.3).")
        if any(k.startswith("com.apple.developer.networking.vpn") or k == "com.apple.developer.networking.networkextension" for k in ent):
            self.add("VPN", "App uses Network Extension / VPN", "Compliance", "now", "medium", "check",
                     "VPN apps must use NEVPNManager, be offered by an organization account (not individual), and state what data is collected (5.4).",
                     "Confirm the developer account is an organization and the privacy label covers VPN traffic.", self.g("5.4"),
                     [self.p.ent_src.get(k) for k in ent if "networking" in k][:2], guideline="5.4")

    def check_queries_schemes(self):
        q = self.info("LSApplicationQueriesSchemes") or []
        if isinstance(q, list) and len(q) > 50:
            self.add("QUERY-SCHEMES", "%d URL schemes in LSApplicationQueriesSchemes (limit 50)" % len(q), "Functionality", "now", "low", "confirmed",
                     "canOpenURL only answers for the first 50 schemes; long lists also look like app fingerprinting (5.1.1).",
                     "Keep only the schemes the app really checks.", self.g("5.1.1"), [self.ev_info("LSApplicationQueriesSchemes")])

    # ---------------------------------------------------------------- business
    def check_payments(self):
        code = self.p.code_files
        iap_dep = self.p.has_dep(IAP)
        iap_code = self.p.grep(r"\bSKPaymentQueue\b|\bProduct\.products\(|\bProduct\.purchase|\.purchase\(\s*option|SubscriptionStoreView|StoreView\(|"
                               r"\bSKProductsRequest\b|Purchases\.(shared|configure)|InAppPurchase\.instance|purchaseProduct|requestPurchase|getProducts\(",
                               code, limit=3)
        has_iap = bool(iap_dep or iap_code or self.p.storekit)
        subs = any(s for _, _, s in self.p.storekit) or self.p.any_code(r"autoRenewable|SubscriptionStoreView|\.subscription\b|getSubscriptions|purchaseSubscription|entitlements\.active", code)
        if has_iap:
            if not self.p.any_code(r"restorePurchases|restoreCompletedTransactions|AppStore\.sync\(|restorePurchases\(|restoreTransactions|Purchases\.shared\.restore|"
                                   r"\.restore\(|restoreButton|RestorePurchases|\.storeButton\(\s*\.visible\s*,\s*for:\s*\.restorePurchases", code + self.p.ui_text_files):
                self.add("IAP-NO-RESTORE", "In-app purchases without a Restore Purchases option", "Payments", "now", "high", "likely",
                         "Apps with non-consumables or subscriptions must offer a restore mechanism (3.1.1); reviewers look for the button.",
                         "Add a visible 'Restore Purchases' button that calls AppStore.sync() / Purchases.restorePurchases().",
                         self.g("3.1.1"), [e for e, _ in iap_code] or ["%s (%s)" % (d[0], d[2]) for d in iap_dep[:2]], guideline="3.1.1")
            if subs:
                texts = self.p.ui_files()
                terms = self.p.any_code(r"(?i)terms of (use|service)|\bEULA\b|apple\.com/legal/internet-services/itunes/dev/stdeula", texts)
                privacy = self.p.any_code(r"(?i)privacy policy|privacyPolicy", texts)
                if not (terms and privacy):
                    self.add("SUB-LINKS", "Subscription screen may lack Terms of Use and Privacy Policy links", "Payments", "now", "medium", "check",
                             "Auto-renewing subscriptions must show title, length, price and working links to Terms of Use (EULA) and the "
                             "privacy policy in the app, and the EULA link in the App Store description (3.1.2(c)).",
                             "Add both links on the paywall; put the Terms link (or Apple's standard EULA) in the description.",
                             self.g("3.1.2"), [e for e, _ in iap_code][:2] or [self.p.rel(f) for f, _, _ in self.p.storekit][:1], guideline="3.1.2")
            self.answers.append("App Store Connect: create every product ID the code uses, attach them to this version, and sign the Paid Apps agreement.")
            ids = sorted({i for _, ids, _ in self.p.storekit for i in ids})
            if ids:
                self.answers.append("Product IDs found in .storekit files: " + ", ".join(ids[:12]))
        ext = self.p.has_dep(EXT_PAY)
        digital = self.p.any_code(r"(?i)\b(premium|pro (plan|version)|unlock|subscription|coins|gems|credits|remove ads|lifetime access)\b", self.p.ui_files())
        if ext and digital:
            self.add("PAY-EXTERNAL", "Third-party payment SDK in an app that sells digital features", "Payments", "now", "medium", "check",
                     "Digital content and features must use In-App Purchase (3.1.1); card payments are only for physical goods and services "
                     "used outside the app (3.1.3(e)) or under the US / EU / storefront entitlements.",
                     "Use IAP for unlocks and subscriptions; keep Stripe/PayPal only for physical goods or real-world services.",
                     self.g("3.1.1"), ["%s (%s)" % (d[0], d[2]) for d in ext[:3]], guideline="3.1.1")
        links = self.p.grep(r"(?i)(buy|subscribe|upgrade|pricing|checkout)[^\"'\n]{0,40}https?://|https?://[^\"'\s]*(checkout|pricing|subscribe|billing|buy)[^\"'\s]*",
                            self.p.code_files, limit=3)
        if links and not self.info("SKExternalPurchase") and "com.apple.developer.storekit.external-purchase-link" not in self.p.entitlements:
            self.add("PAY-LINK-OUT", "Buttons or links that send users to buy on the web", "Payments", "now", "medium", "check",
                     "Outside the US storefront (and the EU/Japan/Korea programs), steering users to buy elsewhere needs the "
                     "External Purchase entitlement (3.1.1(a), 3.1.3).",
                     "Check the storefronts you ship to; use the StoreKit External Purchase entitlement where it applies, or remove the link.",
                     self.g("3.1.1(a)"), [e for e, _ in links], guideline="3.1.1(a)")
        prices = self.p.grep(r"[\"'](\$|€|£|Rs\.?\s?|₹)\s?\d+([.,]\d{2})?\s*(/|per)\s*(mo|month|year|yr|week)", self.p.code_files, limit=3)
        if prices and has_iap:
            self.add("PRICE-HARDCODED", "Hard-coded prices on purchase screens", "Payments", "now", "medium", "likely",
                     "Prices differ by storefront; a hard-coded price can mislead users (3.1.2, 2.3).",
                     "Show product.displayPrice from StoreKit instead.", self.g("3.1.2"), [e for e, _ in prices])
        rating = self.p.grep(r"(?i)(rate|rating|review)[^\n]{0,60}(itms-apps://|apps\.apple\.com/[^\"']*action=write-review)|"
                             r"how (would you rate|do you like)|enjoying (the )?app|rate us", self.p.ui_files(), limit=3)
        if rating and not self.p.any_code(r"requestReview|SKStoreReviewController|in_app_review|react-native-in-app-review|expo-store-review", self.p.code_files):
            self.add("RATING-CUSTOM", "Custom rating prompt", "Design", "now", "medium", "check",
                     "Apps must use Apple's review API for in-app rating prompts (5.6.1); custom 'rate us' gates are rejected.",
                     "Use requestReview(); a plain link to the App Store page in settings is fine.", self.g("5.6.1"), [e for e, _ in rating])
        crypto = self.p.has_dep(CRYPTO_DEPS)
        if crypto:
            self.add("CRYPTO", "Crypto wallet or exchange libraries", "Compliance", "now", "medium", "check",
                     "Exchanges need licences in each region (5.1.1(ix), 3.1.5); wallets must be from organizations; on-device mining is banned.",
                     "Confirm the account is an organization, list licences in review notes, and remove any mining.",
                     self.g("3.1.5"), ["%s (%s)" % (d[0], d[2]) for d in crypto[:3]], guideline="3.1.5")
        if self.p.any_code(r"(?i)\b(loan|lending|borrow|payday|cash advance)\b", self.p.ui_files()) and self.p.any_code(r"(?i)\bAPR\b|interest rate|repay", self.p.ui_files()):
            self.add("LOANS", "Personal loan features", "Compliance", "now", "medium", "check",
                     "Loan apps must show APR and repayment terms, may not charge more than 36% APR, and may not require repayment in 60 days or less (3.2.2(ix)).",
                     "Confirm the terms meet 3.2.2(ix) and the account belongs to the lender.", self.g("3.2.2"), ["UI text mentions loans and APR"])

    def check_accounts(self):
        code = self.p.code_files
        signup = self.p.grep(r"createUser(WithEmail)?|createUserWithEmailAndPassword|signUp\(|signUpWith|registerUser|/register\b|/signup\b|"
                             r"auth\.sign_up|supabase\.auth\.signUp|Auth\.signUp|createAccount", code, limit=3)
        if signup:
            if not self.p.any_code(r"(?i)delete\s*(my\s*)?account|deleteAccount|delete_account|deleteUser|user\.delete\(|currentUser[!?]?\.delete|"
                                   r"remove\s*account|account\s*deletion|close\s*(my\s*)?account|deactivate", code + self.p.ui_text_files):
                self.add("ACCOUNT-DELETION", "Users can create an account but there is no way to delete it in the app", "Accounts", "now",
                         "critical", "likely",
                         "Since June 30, 2022 apps that allow account creation must let users start account deletion in the app (5.1.1(v)); "
                         "this is one of the most common rejections.",
                         "Add 'Delete account' in settings that deletes the account and data (or starts it, with clear status); "
                         "if you use Sign in with Apple, also revoke the token.",
                         POLICY["account_deletion"], [e for e, _ in signup], self.dl["account_deletion"]["date"], "5.1.1(v)")
        social = self.p.has_dep(SOCIAL_LOGIN)
        siwa = self.p.has_dep(SIWA_DEPS) or self.p.any_code(r"ASAuthorizationAppleIDProvider|SignInWithAppleButton", self.p.native_files) \
            or "com.apple.developer.applesignin" in self.p.entitlements
        social_code = self.p.grep(r"GIDSignIn|FBSDKLoginKit|LoginManager\(\)\.logIn|GoogleSignIn\.|signInWithGoogle|signInWithFacebook|"
                                  r"FacebookAuthProvider|GoogleAuthProvider", code, limit=2)
        if (social or social_code) and not siwa:
            self.add("SIWA-MISSING", "Third-party login without Sign in with Apple (or another private option)", "Accounts", "now", "high", "likely",
                     "If you offer Google/Facebook login, you must also offer a login that limits data to name and email, lets users hide "
                     "their email and doesn't track them, such as Sign in with Apple (4.8).",
                     "Add Sign in with Apple (capability + ASAuthorizationAppleIDButton), styled per the HIG.",
                     self.g("4.8"), ["%s (%s)" % (d[0], d[2]) for d in social[:2]] + [e for e, _ in social_code], guideline="4.8")
        if siwa and signup and not self.p.any_code(r"(?i)revoke|appleid\.apple\.com/auth/revoke|revokeToken", code):
            self.add("SIWA-REVOKE", "Sign in with Apple without token revocation on account deletion", "Accounts", "now", "medium", "check",
                     "When a Sign in with Apple user deletes their account you must revoke their tokens via the REST API.",
                     "Call https://appleid.apple.com/auth/revoke from your server during deletion.", POLICY["account_deletion"],
                     ["Sign in with Apple found"])
        if siwa and "com.apple.developer.applesignin" not in self.p.entitlements and (self.p.ent_files or self.p.artifact):
            self.add("SIWA-ENTITLEMENT", "Sign in with Apple code without the capability", "Accounts", "now", "high", "likely",
                     "Without com.apple.developer.applesignin the button fails and reviewers see an error (2.1).",
                     "Add the Sign in with Apple capability to the app target.", self.g("2.1"), ["entitlements"])
        if signup and not self.p.any_code(r"(?i)privacy\s*policy|privacyPolicy|/privacy", self.p.ui_files()):
            self.add("PRIVACY-LINK", "No privacy policy link found in the app", "Privacy", "now", "medium", "check",
                     "Apps must link to their privacy policy both in App Store Connect and inside the app (5.1.1(i)).",
                     "Add a Privacy Policy link in settings and on sign-up.", self.g("5.1.1"), [e for e, _ in signup][:1], guideline="5.1.1(i)")
        forced = self.p.grep(r"(?i)(must|need to|please) (sign in|log in|create an account) (to|before) (continue|use|browse|see)", self.p.ui_files(), limit=2)
        if forced:
            self.add("LOGIN-WALL", "App may force sign-in before showing anything", "Accounts", "now", "low", "check",
                     "If the app has features that don't need an account, it must let people use them without one (5.1.1(v)).",
                     "Let users browse first; ask for an account only for account-based features.", self.g("5.1.1"), [e for e, _ in forced])

    def check_tracking(self):
        ads = self.p.has_dep(ADS)
        attrib = self.p.has_dep(ATTRIBUTION)
        idfa = self.p.grep(r"advertisingIdentifier|ASIdentifierManager", self.p.native_files, limit=2)
        att_code = self.p.any_code(r"ATTrackingManager|requestTrackingAuthorization", self.p.native_files) or self.p.has_dep(ATT_DEPS)
        if (ads or attrib or idfa) and not att_code:
            self.add("ATT-MISSING", "Ads/attribution SDKs or IDFA use without App Tracking Transparency", "Privacy", "now", "high", "likely",
                     "You must ask permission with AppTrackingTransparency before tracking or reading the IDFA (5.1.2); "
                     "reviewers check the prompt appears if your privacy label says you track.",
                     "Call ATTrackingManager.requestTrackingAuthorization before the ad/attribution SDK starts, and add NSUserTrackingUsageDescription; "
                     "or configure the SDKs not to track.",
                     POLICY["att"], ["%s (%s)" % (d[0], d[2]) for d in (ads + attrib)[:3]] + [e for e, _ in idfa], self.dl["att"]["date"], "5.1.2")
        if att_code and self.info("NSUserTrackingUsageDescription") is None:
            pass  # covered by usage-string check
        if ads or attrib:
            self.answers.append("App Privacy: answer 'Used to Track You' for data your ads/attribution SDKs share (%s)." %
                                ", ".join(d[0] for d in (ads + attrib)[:4]))
        test = self.p.grep(r"ca-app-pub-3940256099942544", self.p.code_files + self.p.ui_text_files +
                           [f for f, _, _ in self.p.info_plists], limit=3)
        if test:
            self.add("ADS-TEST-IDS", "Google test ad unit IDs in the app", "Functionality", "now", "medium", "likely",
                     "Shipping test ad IDs means no revenue and shows 'Test Ad' banners to reviewers (2.1, 2.2).",
                     "Use production IDs for release builds (by build configuration).", self.g("2.1"), [e for e, _ in test])
        gate = self.p.grep(r"(?i)(allow|accept) tracking (to|or) (continue|unlock|get)|trackingAuthorizationStatus\s*!=\s*\.authorized[^\n]*(return|fatalError|exit)",
                           self.p.code_files + self.p.ui_text_files, limit=2)
        if gate:
            self.add("ATT-GATE", "App may require tracking permission to work", "Privacy", "now", "high", "check",
                     "Apps may not gate features or offer rewards for allowing tracking, and must not show a custom pre-prompt that mimics the system one (5.1.1(iv), 3.2.2(vi)).",
                     "Let the app work fully when tracking is denied.", self.g("5.1.1"), [e for e, _ in gate])

    def check_ai(self):
        ai = self.p.has_dep(AI)
        endpoints = self.p.grep(AI_ENDPOINT_RE.pattern, self.p.code_files, limit=3)
        if not (ai or endpoints):
            return
        ev = ["%s (%s)" % (d[0], d[2]) for d in ai[:3]] + [e for e, _ in endpoints]
        consent = self.p.any_code(r"(?i)(share|send)[^\n]{0,60}(with|to) (openai|anthropic|google|gemini|a third[- ]party ai|our ai provider)|aiConsent|ai_consent",
                                  self.p.ui_files())
        if not consent:
            self.add("AI-CONSENT", "Personal data may go to a third-party AI service without explicit consent", "Privacy", "now", "high", "check",
                     "Since November 2025 apps must clearly say when personal data is shared with third-party AI and get explicit permission first (5.1.2(i)).",
                     "Show a consent screen naming the AI provider and what is sent before the first request; keep a setting to turn it off.",
                     self.g("5.1.2"), ev, guideline="5.1.2(i)")
        if endpoints:
            keys = self.p.grep(r"sk-(proj-)?[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{35}", self.p.code_files, limit=2)
            if keys:
                self.add("AI-KEY-IN-APP", "AI provider API key shipped inside the app", "Security", "now", "high", "likely",
                         "Anyone can pull the key out of the binary and run up your bill; providers revoke leaked keys.",
                         "Call the AI service through your own server and keep the key there.", self.g("1.6"),
                         [e + " (" + s[:4] + "...)" for e, s in keys])
        self.answers.append("Review notes: say which AI service you use, what data it receives, and how content is filtered (1.2, 5.1.2(i)).")
        chat = self.p.any_code(r"(?i)\b(chat|ask|assistant|companion|generate)\b", self.p.ui_files())
        if chat and not self.p.any_code(r"(?i)report|flag (this|message|response)|moderation|safety", self.p.ui_files()):
            self.add("AI-REPORT", "AI-generated content with no way to report it", "Safety", "now", "medium", "check",
                     "Generated content counts as user-generated content for review: reviewers expect filtering and a way to report "
                     "offensive output (1.1, 1.2).",
                     "Add a report/flag action on AI responses and describe your filtering in review notes.", self.g("1.2"), ev[:2], guideline="1.2")

    def check_ugc(self):
        ugc = self.p.has_dep(UGC_DEPS)
        ugc_code = self.p.grep(r"(?i)\b(postComment|createPost|sendMessage|uploadPost|addComment|publishPost|newPost)\b", self.p.code_files, limit=3)
        if not (ugc or ugc_code):
            return
        texts = self.p.ui_files()
        report = self.p.any_code(r"(?i)\breport(ed|ing)?\b|report[A-Z_]\w*|flagContent|\bflag (this|post|content)", texts)
        block = self.p.any_code(r"(?i)\bblock(ed|ing)?\b|block[A-Z_]\w*|\bmute\b", texts)
        terms = self.p.any_code(r"(?i)terms of (use|service)|community (guidelines|standards|rules)|\bEULA\b|code of conduct|server rules|content policy", texts)
        missing = [n for n, ok in (("report", report), ("block", block), ("terms users agree to", terms)) if not ok]
        if missing:
            self.add("UGC-SAFETY", "User content without %s" % ", ".join(missing), "Safety", "now", "high" if ugc else "medium", "likely" if ugc else "check",
                     "Apps with user-generated content need a filter, a way to report content, a way to block abusive users, "
                     "published contact info and terms that forbid objectionable content (1.2); missing ones are a standard rejection.",
                     "Add report and block actions on every post/profile/message, require agreeing to terms, and act on reports within 24 hours.",
                     self.g("1.2"), ["%s (%s)" % (d[0], d[2]) for d in ugc[:2]] + [e for e, _ in ugc_code][:2], guideline="1.2")
        if self.p.any_code(r"(?i)random (chat|stranger|match)|chat with strangers|anonymous chat|omegle|chatroulette", texts):
            self.add("UGC-RANDOM-CHAT", "Random or anonymous chat with strangers", "Safety", "now", "critical", "check",
                     "Apps for random or anonymous chat are not allowed without strong safeguards and are often rejected outright (1.2, Feb 2026 update).",
                     "Remove the random-match feature or add identity checks, moderation and age limits, and explain them in review notes.",
                     self.g("1.2"), ["UI text mentions random/anonymous chat"], guideline="1.2")
        self.answers.append("Age rating: answer the user-generated content and messaging questions (13+/16+/18+), and mark the social media capability if users can post or message.")

    def check_webview_wrapper(self):
        url = self.p.capacitor.get("server_url")
        if url and not re.search(r"localhost|127\.0\.0\.1|192\.168\.|10\.0\.", url[0]):
            self.add("WEB-WRAPPER", "App loads a remote website as its main screen", "Design", "now", "high", "likely",
                     "An app that is mostly a website in a WebView is rejected for minimum functionality (4.2) and lets content change "
                     "after review (2.5.2).",
                     "Bundle the web app in the binary (remove server.url / content src) and add native features users can't get on the web.",
                     self.g("4.2"), [url[1] + " -> " + url[0]], guideline="4.2")
        if self.p.kind == "native" and len(self.p.native_files) <= 6:
            wv = self.p.grep(r"WKWebView\(|WebView\(url|load\(URLRequest\(url:", self.p.native_files, limit=2)
            if wv:
                self.add("WEB-WRAPPER-NATIVE", "Small native app that mainly shows a web view", "Design", "now", "medium", "check",
                         "Reviewers reject repackaged websites with no app-like features (4.2).",
                         "Make sure the app offers native features (offline use, notifications, device features) beyond the website.",
                         self.g("4.2"), [e for e, _ in wv], guideline="4.2")

    def check_content(self):
        ph = self.p.grep(r"(?i)\blorem ipsum\b|\bTODO:? ?(add|fix|replace)|\bcoming soon\b|\bunder construction\b|\btest(ing)? (user|account|data)\b",
                         self.p.ui_text_files + self.p.code_files, limit=4)
        ph_rx = re.compile(r"(?i)\blorem ipsum\b|\bTODO:? ?(add|fix|replace)|\bcoming soon\b|\bunder construction\b|\btest(ing)? (user|account|data)\b")
        ph = [h for h in ph if not re.search(r"(?i)placeholder\s*[:=(]|\.placeholder\b|placeholder\s*=|preview|snapshot|sample", h[1])
              and ph_rx.search(re.sub(r"(?<!:)//.*$|/\*.*?(\*/|$)", "", h[1]))]
        if ph:
            self.add("PLACEHOLDER", "Placeholder or unfinished text in the app", "Content", "now", "medium", "check",
                     "Apps with placeholder content or 'coming soon' features are rejected as incomplete (2.1, 2.2).",
                     "Remove or finish those screens before submitting.", self.g("2.1"), [e for e, _ in ph], guideline="2.1")
        beta = self.p.grep(r"(?i)[\"'][^\"'\n]*\b(beta|alpha|preview build|demo version|trial version)\b[^\"'\n]*[\"']", self.p.ui_text_files + self.p.code_files, limit=3)
        beta = [h for h in beta if not re.search(r"(?i)alphabet|alphanumeric|alpha:|\.alpha|alpha\s*=|withAlpha|beta\.|betaFeatures|isBeta", h[1])]
        if beta:
            self.add("BETA-TEXT", "'Beta', 'demo' or 'trial' wording in the app", "Content", "now", "low", "check",
                     "Beta or demo versions belong in TestFlight, not the App Store (2.2).",
                     "Remove beta/demo labels from release builds.", self.g("2.2"), [e for e, _ in beta], guideline="2.2")
        other = self.p.grep(r"(?i)\b(google play|play store|android version|available on android|windows phone)\b", self.p.ui_text_files + self.p.code_files, limit=3)
        other = [h for h in other if not re.search(r"(?i)Platform\.isAndroid|if\s*\(.*android|play\.google\.com/store/apps/details\?id=\$|// ", h[1])]
        if other:
            self.add("OTHER-PLATFORMS", "Mentions of other mobile platforms", "Content", "now", "low", "check",
                     "Don't mention other mobile platforms in the app or metadata unless the feature is about cross-platform use (2.3.10).",
                     "Hide Android/Play wording on iOS builds.", self.g("2.3.10"), [e for e, _ in other], guideline="2.3.10")
        hidden = self.p.grep(r"\b(isReviewer|isAppReviewer|isAppReview|isAppleReview(er)?|appReviewMode|inAppReviewMode|isUnderReview|hideForReview|"
                             r"isReviewMode|is_reviewer|is_app_review|review_mode|reviewerMode|isReviewBuild)\b|"
                             r"\bif\s*\(?\s*(now|Date\(\)|DateTime\.now\(\)|new Date\(\))\s*[<>]=?\s*(releaseDate|launchDate|unlockDate|featureDate)\b",
                             self.p.code_files, limit=3)
        if hidden:
            self.add("HIDDEN-FEATURES", "Code that changes behaviour during review or switches on later", "Content", "now", "critical", "check",
                     "Hidden, dormant or undocumented features (including ones toggled after review) are banned (2.5.19, new in the "
                     "Oct 16, 2026 guidelines; was 2.3.1) and can get the developer account terminated.",
                     "Remove reviewer detection and date switches; describe any server-controlled feature in review notes.",
                     self.g("2.5.19"), [e for e, _ in hidden], self.dl.get("guidelines_2026_10", {}).get("date"), "2.5.19")
        apple = self.p.grep(r"(?i)\b(apple|iphone|ipad|app store)\b[^\n]{0,40}\b(approved|certified|official|partner|endorsed)\b", self.p.ui_text_files, limit=2)
        if apple:
            self.add("APPLE-ENDORSEMENT", "Text suggests Apple endorses the app", "Content", "now", "medium", "check",
                     "Don't imply Apple is a source or supplier of the app or endorses it (5.2.5).",
                     "Remove the wording.", self.g("5.2.5"), [e for e, _ in apple], guideline="5.2.5")

    def check_dynamic_code(self):
        hot = self.p.has_dep(HOTCODE)
        dl = self.p.grep(r"dlopen\(|NSClassFromString\([^\"]*\+|JSContext\(\)\.evaluateScript\(\s*(remote|downloaded|response)|"
                         r"\bevalJavaScript\(|Bundle\(path:[^\n]*(Documents|caches|download)", self.p.native_files, limit=3)
        if hot:
            self.add("HOT-UPDATE", "Over-the-air code update SDK", "Content", "now", "medium", "check",
                     "Downloading JS updates is allowed only if it doesn't change the app's primary purpose or add features beyond what was "
                     "reviewed (2.5.2, 3.3.1(b)); new features must go through review.",
                     "Use OTA only for bug fixes; ship new features in a reviewed build.", self.g("2.5.2"),
                     ["%s (%s)" % (d[0], d[2]) for d in hot[:2]], guideline="2.5.2")
        if dl:
            self.add("DYNAMIC-CODE", "Code that loads or runs code at runtime", "Content", "now", "high", "check",
                     "Apps may not download, install or run code that adds or changes features (2.5.2).",
                     "Remove runtime code loading; keep everything in the reviewed binary.", self.g("2.5.2"), [e for e, _ in dl], guideline="2.5.2")

    def check_private_api(self):
        priv = self.p.grep(r"(?<![A-Za-z])_(UIStatusBar|UIRemoteView|UIBackdrop|UIKeyboard)\w*|valueForKey:@?\"_[a-z]\w+\"|value\(forKey:\s*\"_[a-z]\w+\"|"
                           r"/System/Library/PrivateFrameworks|LSApplicationWorkspace|MobileGestalt|\bUIGetScreenImage\b|statusBarWindow",
                           self.p.native_files, limit=4)
        if priv:
            self.add("PRIVATE-API", "Possible private API use", "Content", "now", "high", "check",
                     "Apps may only use public APIs (2.5.1); App Review scans binaries for private symbols.",
                     "Replace with public APIs; KVC on underscore keys counts too.", self.g("2.5.1"), [e for e, _ in priv], guideline="2.5.1")
        uiw = self.p.grep(r"\bUIWebView\b", self.p.native_files, limit=2)
        if uiw:
            self.add("UIWEBVIEW", "UIWebView is still referenced", "Content", "now", "critical", "likely",
                     "Uploads that contain UIWebView are rejected (ITMS-90809).",
                     "Replace with WKWebView and update any SDK that still links UIWebView.", self.g("2.5.1"), [e for e, _ in uiw])

    def check_age_assurance(self):
        adult = self.p.any_code(r"(?i)\b(18\+|adults? only|nsfw|mature content|dating|gambling|casino|betting|alcohol|cannabis|vape)\b", self.p.ui_files())
        social = bool(self.p.has_dep(UGC_DEPS)) or self.p.any_code(r"(?i)\b(direct messages?|send a message to|post a comment|friends? requests?|chat with strangers|meet new people)\b", self.p.ui_files())
        uses_api = self.p.any_code(r"DeclaredAgeRange|AgeRangeService|requestAgeRange|PermissionKit|SignificantAppUpdateTopic|ageRatingCode", self.p.native_files) \
            or self.p.has_dep(["*declared_age*", "*age-range*", "*age_range*", "*declaredagerange*"])
        if (adult or social) and not uses_api:
            self.add("AGE-ASSURANCE", "Age-range rules in some US states, Brazil, Australia and Singapore", "Compliance", "now", "medium", "check",
                     "Texas (from June 4, 2026), Utah and Louisiana laws require apps to use Apple's Declared Age Range API, get parental "
                     "consent for minors through PermissionKit for significant updates, and handle consent being withdrawn. Apple also blocks "
                     "18+ downloads for unverified users in Australia, Brazil and Singapore.",
                     "Check with counsel whether the laws apply to you; if so, call the Declared Age Range API, gate adult features on its "
                     "answer, and listen for consent-revocation server notifications.",
                     POLICY["age_assurance"], ["adult/social features found in UI text"], self.dl["age_assurance_texas"]["date"])
        self.answers.append("Age rating: the questionnaire with the 13+/16+/18+ questions must be answered (required since %s)." %
                            self.deadline_text("age_rating_answers"))

    def check_secrets(self):
        pats = [(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "private key"),
                (r"AKIA[0-9A-Z]{16}", "AWS access key"), (r"sk_live_[0-9a-zA-Z]{20,}", "Stripe live secret key"),
                (r"xox[baprs]-[0-9A-Za-z-]{10,}", "Slack token"), (r"ghp_[0-9A-Za-z]{30,}", "GitHub token"),
                (r"(?i)(api[_-]?secret|client[_-]?secret|private[_-]?key)\s*[:=]\s*[\"'][A-Za-z0-9/+_=-]{20,}[\"']", "secret value")]
        files = [f for f in self.p.files if f.endswith(SECRET_EXT) and os.path.basename(f) not in SECRET_SKIP
                 and not TEST_DIR_RE.search(self.p.rel(f).replace(os.sep, "/"))]
        hits = []
        for f in files:
            t = self.p.text(f)
            for rx, what in pats:
                m = None
                for mm in re.finditer(rx, t):
                    if what == "secret value":
                        val = re.search(r"[\"']([^\"']+)[\"']", mm.group(0)).group(1)
                        if not (re.search(r"\d", val) and re.search(r"[A-Za-z]", val)) or re.fullmatch(r"[a-z_.-]+", val) or "$(" in val:
                            continue
                    m = mm
                    break
                if m:
                    hits.append("%s:%d %s (starts %s...)" % (self.p.rel(f), line_of(t, m.start()), what, m.group(0)[:4]))
        p8 = [self.p.rel(f) for f in self.p.files if f.endswith((".p8", ".p12", ".mobileprovision", ".cer")) and "fastlane" not in f]
        if hits or p8:
            self.add("SECRETS", "Secrets or signing files in the repository", "Security", "now", "high", "likely",
                     "Keys in the app can be extracted from the .ipa; keys in the repo leak with it.",
                     "Move secrets to your server or CI secrets, rotate the exposed ones, and add the files to .gitignore.",
                     self.g("1.6"), (hits + p8)[:6])

    def check_metadata(self):
        if not self.p.metadata:
            return
        lim = self.lists["metadata_limits"]
        for loc, fields in self.p.metadata.items():
            for field, (text, path) in fields.items():
                key = {"name": "name", "subtitle": "subtitle", "keywords": "keywords", "promotional_text": "promotional_text",
                       "description": "description", "release_notes": "release_notes"}.get(field)
                if key and len(text) > lim[key]:
                    self.add("META-LENGTH-%s-%s" % (field.upper(), loc), "%s (%s) is %d characters; the limit is %d" % (field, loc, len(text), lim[key]),
                             "Metadata", "now", "medium", "confirmed", "App Store Connect refuses longer values.",
                             "Shorten it.", lim["source"], [path])
                if field in ("name", "subtitle", "keywords", "description", "promotional_text") and \
                        re.search(r"(?i)\b(android|google play|best app|#1|number one|free download)\b", text):
                    self.add("META-WORDS-%s-%s" % (field.upper(), loc), "Risky words in %s (%s)" % (field, loc), "Metadata", "now", "low", "check",
                             "Other platform names, rankings or 'free' claims in metadata are rejected (2.3.7, 2.3.10).",
                             "Remove them.", self.g("2.3.7"), [path], guideline="2.3.7")
                if field == "keywords" and re.search(r"(?i)\b(whatsapp|instagram|tiktok|facebook|snapchat|netflix|spotify|uber)\b", text):
                    self.add("META-KEYWORD-BRANDS-" + loc, "Other companies' brand names in keywords (%s)" % loc, "Metadata", "now", "medium", "likely",
                             "Using trademarks or competitor names in keywords is a metadata rejection (2.3.7, 5.2.1).",
                             "Remove brand names you don't own.", self.g("2.3.7"), [path], guideline="2.3.7")
            if "privacy_url" in fields and not fields["privacy_url"][0].startswith("https://"):
                self.add("META-PRIVACY-URL-" + loc, "Privacy policy URL is missing or not https (%s)" % loc, "Metadata", "now", "medium", "likely",
                         "A working privacy policy URL is required (5.1.1(i)).", "Set a public https URL.", self.g("5.1.1"),
                         [fields["privacy_url"][1]])

    def check_icon(self):
        names = {s.get("ASSETCATALOG_COMPILER_APPICON_NAME", "AppIcon").strip('"') for s in self.p.app_settings} or {"AppIcon"}
        names.add("AppIcon")
        ext_dir = re.compile(r"(?i)(extension|widget|intents|notification|share|watch|clip|sticker|keyboard)[^/]*/")
        primary = []
        for f, d in self.p.icons:
            folder = os.path.dirname(f)
            rp = self.p.rel(folder).replace(os.sep, "/")
            if TEST_DIR_RE.search(rp) or NON_SHIPPING_RE.search(rp + "/") or ext_dir.search(rp):
                continue
            if os.path.basename(folder)[:-len(".appiconset")] in names:
                primary.append((f, d))
        release = [(f, d) for f, d in primary
                   if not re.search(r"(?i)(alpha|beta|debug|dev|staging|internal|test|qa|nightly)", os.path.basename(os.path.dirname(f)))]
        primary = release or primary[:1]
        channel = []
        for f, d in primary:
            folder = os.path.dirname(f)
            images = d.get("images", []) or []
            big = [i for i in images if i.get("size") == "1024x1024" and i.get("filename")
                   and i.get("idiom") in ("ios-marketing", "universal", None) and not i.get("appearances")]
            if not big and images and not any(i.get("filename") and i.get("size") == "1024x1024" for i in images):
                self.add("ICON-1024-MISSING", "App icon set has no 1024x1024 image", "Assets", "now", "high", "likely",
                         "Uploads need a 1024 px App Store icon (ITMS-90704).", "Add a 1024x1024 PNG to the app icon set.",
                         POLICY["submissions"], [self.p.rel(f)])
                continue
            for i in big:
                path = os.path.join(folder, i["filename"])
                state = png_alpha_state(path)
                if state == "transparent":
                    self.add("ICON-ALPHA", "App Store icon has transparent pixels", "Assets", "now", "high", "confirmed",
                             "Uploads are rejected when the 1024 px icon is transparent or has an alpha channel (ITMS-90717).",
                             "Export the icon without alpha (flatten on a solid background).", POLICY["submissions"], [self.p.rel(path)])
                elif state == "opaque-alpha" and not channel:
                    channel.append(path)
                    self.add("ICON-ALPHA-CHANNEL", "App Store icon has an alpha channel (all pixels opaque)", "Assets", "now", "low", "check",
                             "ITMS-90717 names alpha channels as well as transparency; recent Xcode versions usually strip an unused channel, "
                             "but exporting without alpha removes the risk.",
                             "Re-export the 1024 px PNG without an alpha channel.", POLICY["submissions"], [self.p.rel(path)])

    # ---------------------------------------------------------------- built app
    def check_artifact(self):
        a = self.p.artifact
        if not a:
            return
        name = os.path.basename(a["path"])
        if a.get("error"):
            self.add("ARTIFACT-UNREADABLE", "Could not read %s" % name, "Build", "now", "medium", "check", a["error"],
                     "Pass the .ipa, the .app folder or the .xcarchive produced by Archive.", POLICY["submissions"], [name])
            return
        mo = a.get("macho") or {}
        if mo.get("platform") and mo["platform"] != "ios":
            self.add("BUILD-SIMULATOR", "%s is a %s build" % (name, mo["platform"]), "Build", "now", "critical", "confirmed",
                     "Only device builds (Archive, Any iOS Device) can be uploaded.", "Archive for 'Any iOS Device (arm64)'.",
                     POLICY["submissions"], [name])
        if mo.get("archs") and "arm64" not in mo["archs"]:
            self.add("BUILD-ARCH", "No arm64 slice (%s)" % ", ".join(mo["archs"]), "Build", "now", "critical", "confirmed",
                     "App Store builds must contain arm64.", "Archive for a device.", POLICY["submissions"], [name])
        ent = a.get("entitlements") or {}
        if ent.get("get-task-allow") is True:
            self.add("BUILD-DEBUG-SIGNED", "Signed for development (get-task-allow is true)", "Build", "now", "critical", "confirmed",
                     "Development-signed builds are rejected on upload (ITMS-90161/90046).",
                     "Archive with the Release configuration and export for App Store Connect distribution.", POLICY["submissions"], [name])
        if ent.get("aps-environment") == "development":
            self.add("BUILD-APS-DEV", "Push entitlement is 'development'", "Build", "now", "high", "confirmed",
                     "A store build should carry aps-environment 'production'; this means it was exported with a development profile.",
                     "Export with an App Store distribution profile.", POLICY["submissions"], [name])
        prov = a.get("provisioning") or {}
        if prov.get("has_devices") and a.get("kind") == "ipa":
            self.add("BUILD-ADHOC", "Provisioning profile lists devices (ad hoc or development)", "Build", "now", "high", "confirmed",
                     "App Store builds use a distribution profile with no device list.",
                     "Export with method 'App Store Connect'.", POLICY["submissions"], [name + " embedded.mobileprovision: " + prov.get("name", "")])
        if a.get("dev_files"):
            self.add("BUILD-DEV-FILES", "Development files inside the app bundle", "Security", "now", "medium", "confirmed",
                     "Source, config or key files shipped in the bundle can leak secrets and look unfinished (2.1).",
                     "Remove them from Copy Bundle Resources.", self.g("2.1"), [name + ": " + ", ".join(a["dev_files"][:6])])
        if a.get("uiwebview_in"):
            self.add("BUILD-UIWEBVIEW", "UIWebView is linked in the build", "Content", "now", "critical", "confirmed",
                     "Uploads containing UIWebView are rejected (ITMS-90809).", "Update or remove these components: " + ", ".join(a["uiwebview_in"]),
                     self.g("2.5.1"), [name])
        priv = [d for d in mo.get("dylibs", []) if "/PrivateFrameworks/" in d]
        if priv:
            self.add("BUILD-PRIVATE-FRAMEWORK", "Links private Apple frameworks", "Content", "now", "critical", "confirmed",
                     "Private frameworks are rejected (2.5.1).", "Remove them.", self.g("2.5.1"), [name + ": " + ", ".join(priv[:3])])
        if mo.get("encrypted"):
            self.notes.append("The binary is FairPlay-encrypted (downloaded from the App Store), so symbol checks are limited.")
        # third-party frameworks using reason APIs without their own manifest
        cats = self.lists["required_reason_apis"]["categories"]
        for cat, by in (a.get("reason_symbols") or {}).items():
            for comp, syms in by.items():
                if comp == "app" or comp.startswith("extension:"):
                    continue
                pm = (a.get("privacy_manifests") or {}).get(comp)
                declared = {i.get("NSPrivacyAccessedAPIType") for i in (pm or {}).get("NSPrivacyAccessedAPITypes", []) or []}
                if cat not in declared:
                    self.add("BUILD-FW-REASON-%s-%s" % (comp.upper(), cat.replace("NSPrivacyAccessedAPICategory", "").upper()),
                             "%s uses %s without declaring it" % (comp, cats[cat]["label"]), "Privacy", "now", "medium", "check",
                             "Symbols match a required-reason API in this framework and its manifest doesn't declare it; Apple may send ITMS-91053. "
                             "(Byte matching can't tell a call from a string, so check.)",
                             "Update the SDK, or if it is your own framework add the category to its PrivacyInfo.xcprivacy.",
                             POLICY["required_reason"], ["%s: %s" % (name, ", ".join(syms[:3]))])
        for ext in a.get("extensions", []):
            if ext["point"] in ("com.apple.widgetkit-extension", "com.apple.usernotifications.service") and \
                    any(k for k in ("GADApplicationIdentifier",) if k in ext["info"]):
                self.add("EXT-ADS", "Ads configured in an app extension", "Content", "now", "medium", "check",
                         "Ads are not allowed in extensions, widgets or notifications (4.4, 2.5.16).", "Remove ads from the extension.",
                         self.g("4.4"), [name + ": " + ext["name"]])


def png_has_alpha(path):
    return png_alpha_state(path) in ("transparent", "opaque-alpha")


def png_alpha_state(path, max_bytes=8_000_000):
    """'none' (no alpha channel), 'opaque-alpha' (alpha channel, every pixel opaque), 'transparent', or '' if unreadable."""
    import zlib
    try:
        with open(path, "rb") as fh:
            data = fh.read(max_bytes)
    except OSError:
        return ""
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 33:
        return ""
    width, height, depth, color_type, _c, _f, interlace = struct.unpack(">IIBBBBB", data[16:29])
    pos, idat = 8, []
    trns = False
    while pos + 8 <= len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        if ctype == b"IDAT":
            idat.append(data[pos + 8:pos + 8 + length])
        elif ctype == b"tRNS":
            trns = True
        elif ctype == b"IEND":
            break
        pos += 12 + length
    if color_type not in (4, 6):
        return "transparent" if trns else "none"
    if depth != 8 or interlace or width * height > 4096 * 4096:
        return "opaque-alpha"
    try:
        raw = zlib.decompress(b"".join(idat))
    except zlib.error:
        return ""
    bpp = 4 if color_type == 6 else 2
    stride = width * bpp
    prev = bytearray(stride)
    i = 0
    for _ in range(height):
        ft = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if ft == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 0xFF
        elif ft == 2:
            line = bytearray((a + b) & 0xFF for a, b in zip(line, prev))
        elif ft == 3:
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((left + prev[x]) >> 1)) & 0xFF
        elif ft == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 0xFF
        if min(line[bpp - 1::bpp]) < 255:
            return "transparent"
        prev = line
    return "opaque-alpha"


# --------------------------------------------------------------------------- report

BUCKETS = [
    ("now", "🔴 Fix now (blocks upload or is a likely rejection today)"),
    ("verify", "🔵 Verify now (allowed only if done right; needs a human look)"),
    ("soon", "🟠 Fix soon (deadline within the next %d days)"),
    ("later", "🟡 Plan for later (announced future requirement)"),
    ("advisory", "⚪ Advisory (good practice, low risk)"),
]

# (dependency patterns, SDK label, [(category, data type, purposes, linked, tracking)])
LABEL_SDKS = [
    (["firebaseanalytics", "firebase_analytics", "@react-native-firebase/analytics", "googleappmeasurement"], "Firebase / Google Analytics",
     [("Identifiers", "Device ID", "Analytics", "No", "Check"), ("Usage Data", "Product Interaction", "Analytics", "No", "No"),
      ("Diagnostics", "Other Diagnostic Data", "Analytics", "No", "No")]),
    (["firebasecrashlytics", "firebase_crashlytics", "@react-native-firebase/crashlytics", "sentry*", "@sentry/*", "bugsnag*", "datadog*", "instabug*", "embrace*"],
     "Crash reporting", [("Diagnostics", "Crash Data", "App Functionality", "No", "No"), ("Diagnostics", "Performance Data", "App Functionality", "No", "No")]),
    (ADS, "Ads SDK", [("Identifiers", "Device ID", "Third-Party Advertising", "No", "Yes"),
                      ("Usage Data", "Advertising Data", "Third-Party Advertising", "No", "Yes"),
                      ("Location", "Coarse Location", "Third-Party Advertising", "No", "Yes"),
                      ("Diagnostics", "Performance Data", "Analytics", "No", "No")]),
    (ATTRIBUTION, "Attribution SDK", [("Identifiers", "Device ID", "Third-Party Advertising, Analytics", "No", "Yes"),
                                      ("Usage Data", "Product Interaction", "Analytics", "No", "Yes")]),
    (ANALYTICS, "Product analytics", [("Usage Data", "Product Interaction", "Analytics", "Check", "No"), ("Identifiers", "User ID", "Analytics", "Yes", "No")]),
    (PUSH_DEPS, "Push notifications", [("Identifiers", "Device ID", "App Functionality", "Check", "No")]),
    (IAP, "In-app purchases", [("Purchases", "Purchase History", "App Functionality", "Yes", "No")]),
    (EXT_PAY, "Payment processor", [("Financial Info", "Payment Info", "App Functionality", "Yes", "No")]),
    (AI, "Third-party AI service", [("User Content", "Other User Content", "App Functionality", "Check", "No")]),
    (SOCIAL_LOGIN + SIWA_DEPS, "Sign-in", [("Contact Info", "Email Address", "App Functionality", "Yes", "No"), ("Contact Info", "Name", "App Functionality", "Yes", "No"),
                                           ("Identifiers", "User ID", "App Functionality", "Yes", "No")]),
    (UGC_DEPS, "Chat / user content", [("User Content", "Emails or Text Messages", "App Functionality", "Yes", "No"),
                                       ("User Content", "Photos or Videos", "App Functionality", "Check", "No")]),
]

LABEL_PERMS = [
    ("NSLocationWhenInUseUsageDescription", "Location", "Precise Location"),
    ("NSContactsUsageDescription", "Contacts", "Contacts"),
    ("NSCameraUsageDescription", "User Content", "Photos or Videos (if stored or uploaded)"),
    ("NSPhotoLibraryUsageDescription", "User Content", "Photos or Videos (if stored or uploaded)"),
    ("NSMicrophoneUsageDescription", "User Content", "Audio Data (if stored or uploaded)"),
    ("NSHealthShareUsageDescription", "Health & Fitness", "Health"),
    ("NSMotionUsageDescription", "Health & Fitness", "Fitness"),
    ("NSUserTrackingUsageDescription", "Identifiers", "Device ID (used for tracking)"),
]


def verdict(findings):
    now = [f for f in findings if f.bucket == "now"]
    if any(f.risk == "critical" for f in now):
        return "Not ready", "at least one item blocks the upload or is a near-certain rejection today"
    if now:
        return "Fixable before submission", "no hard blockers, but %d item(s) in 'Fix now' are likely rejection reasons" % len(now)
    if any(f.bucket == "verify" for f in findings):
        return "Ready after checks", "nothing blocking in the code; confirm the 'Verify now' items and the App Store Connect answers"
    return "Ready", "no blocking findings in the code; still complete the App Store Connect checklist"


def collected_from_manifests(project):
    """All NSPrivacyCollectedDataTypes declared by the app, pods, packages and (with --artifact) every bundled framework."""
    rows = []
    sources = [(project.rel(f), d) for f, d in project.privacy_manifests]
    art = project.artifact or {}
    for comp, d in (art.get("privacy_manifests") or {}).items():
        sources.append(("%s (%s)" % (comp, os.path.basename(art.get("path", ""))), d))
    for src, d in sources:
        if not isinstance(d, dict):
            continue
        for item in d.get("NSPrivacyCollectedDataTypes", []) or []:
            t = str(item.get("NSPrivacyCollectedDataType", "")).replace("NSPrivacyCollectedDataType", "")
            cat, label = PRIVACY_DATA_TYPES.get(t, ("Other Data", t or "?"))
            purposes = ", ".join(str(p).replace("NSPrivacyCollectedDataTypePurpose", "") for p in item.get("NSPrivacyCollectedDataTypePurposes", []) or [])
            rows.append((cat, label, purposes or "?", "Yes" if item.get("NSPrivacyCollectedDataTypeLinked") else "No",
                         "Yes" if item.get("NSPrivacyCollectedDataTypeTracking") else "No", src))
    return rows


def privacy_label_draft(auditor):
    p = auditor.p
    out = ["# App Privacy (privacy nutrition label) draft", "",
           "Generated by app-store-audit for `%s`. This is a starting point, not an answer: Apple holds you responsible for "
           "what every SDK collects. Check each row against the SDK's own privacy page and your server code." % (os.path.basename(p.root) or p.root), "",
           "## From privacy manifests (what SDKs and the app declared)", ""]
    rows = collected_from_manifests(p)
    if rows:
        out += ["| Category | Data type | Purposes | Linked to user | Used for tracking | Declared in |", "|---|---|---|---|---|---|"]
        for r in sorted(set(rows)):
            out.append("| %s |" % " | ".join(r))
    else:
        out.append("No NSPrivacyCollectedDataTypes found. Run `pod install` / `flutter pub get` / `npm install` first, or pass --artifact "
                   "with the built .ipa, so SDK manifests are included.")
    out += ["", "## From dependencies (typical defaults, confirm with each SDK)", "",
            "| SDK | Category | Data type | Purposes | Linked | Tracking |", "|---|---|---|---|---|---|"]
    any_dep = False
    for pats, label, items in LABEL_SDKS:
        hits = p.has_dep(pats)
        if not hits:
            continue
        any_dep = True
        names = ", ".join(h[0] for h in hits[:3])
        for cat, dtype, purp, linked, track in items:
            out.append("| %s (%s) | %s | %s | %s | %s | %s |" % (label, names, cat, dtype, purp, linked, track))
    if not any_dep:
        out.append("| (none of the known SDK families found) | | | | | |")
    out += ["", "## From permissions in Info.plist", ""]
    perms = [(k, c, d) for k, c, d in LABEL_PERMS if p.info.get(k) is not None]
    for k, c, d in perms:
        out.append("- %s: **%s** (only if the data leaves the device or is kept)" % (c, d))
    if not perms:
        out.append("- none")
    out += ["", "## Questions only you can answer", "",
            "- Does your own server store email, name, phone, user IDs or content? Add them as 'Linked to you'.",
            "- Is any data combined with other companies' data for ads or shared with data brokers? That is tracking (needs ATT).",
            "- Data processed only on device and never sent off it is not 'collected' and can be left out.", ""]
    return "\n".join(out)


def review_notes_draft(auditor):
    p = auditor.p
    f_ids = {f.id for f in auditor.findings}
    out = ["# App Review notes draft", "", "Paste into App Store Connect > App Review Information > Notes, after filling the blanks.", ""]
    if p.any_code(r"signIn|login|Login|createUser|signUp", p.code_files):
        out += ["**Demo account:** username `____`, password `____` (works without 2FA or an SMS code; backend is live).", ""]
    ids = sorted({i for _, ids, _ in p.storekit for i in ids})
    if ids or p.has_dep(IAP) or p.any_code(r"Product\.products|SKProductsRequest|Purchases\.shared", p.code_files):
        out += ["**In-app purchases:** %s. All are attached to this version. Purchases can be tested in the sandbox with the demo account." %
                (", ".join(ids) if ids else "list product IDs here"), ""]
    modes = p.info.get("UIBackgroundModes") or []
    if modes:
        out += ["**Background modes:** %s. Here's what each is for and how to see it: ____" % ", ".join(modes if isinstance(modes, list) else [modes]), ""]
    perms = [k for k, _, _, _, _ in USAGE if p.info.get(k) is not None]
    if perms:
        out += ["**Permissions:** " + "; ".join("%s: \"%s\"" % (k.replace("UsageDescription", "").replace("NS", ""), str(p.info.get(k))[:90]) for k in perms), ""]
    if p.has_dep(AI) or p.any_code(AI_ENDPOINT_RE.pattern, p.code_files):
        out += ["**AI features:** the app sends ____ to ____ (provider) after the user agrees on the consent screen. Output is filtered by ____ "
                "and users can report responses.", ""]
    if "UGC-SAFETY" in f_ids or p.has_dep(UGC_DEPS):
        out += ["**User content:** users agree to the terms before posting; every post/profile has Report and Block; reports are reviewed "
                "within 24 hours at ____.", ""]
    if p.has_dep(HOTCODE):
        out += ["**Over-the-air updates:** used only for bug fixes; no new features are added outside review.", ""]
    if "com.apple.developer.healthkit" in p.entitlements:
        out += ["**HealthKit:** used for ____; health data is never used for ads or shared.", ""]
    out += ["**Hardware or location needed:** ____ (or 'none').", "", "**What's new / where to find it:** ____", ""]
    return "\n".join(out)


SARIF_LEVEL = {"critical": "error", "high": "error", "medium": "warning", "low": "note", "info": "note"}


def render_sarif(project, findings):
    rules, results = {}, []
    for f in findings:
        rules.setdefault(f.id, {"id": f.id, "name": f.id, "shortDescription": {"text": f.title},
                                "fullDescription": {"text": f.why}, "helpUri": f.policy, "properties": {"area": f.area}})
        locs = []
        for e in f.evidence[:5]:
            m = re.match(r"([^\s:]+\.[A-Za-z0-9]+):(\d+)", e or "")
            if m and os.path.isfile(os.path.join(project.root, m.group(1))):
                locs.append({"physicalLocation": {"artifactLocation": {"uri": m.group(1).replace(os.sep, "/")},
                                                  "region": {"startLine": int(m.group(2))}}})
            elif e and os.path.isfile(os.path.join(project.root, e.split(" ")[0])):
                locs.append({"physicalLocation": {"artifactLocation": {"uri": e.split(" ")[0].replace(os.sep, "/")}}})
        res = {"ruleId": f.id, "level": SARIF_LEVEL.get(f.risk, "note"),
               "message": {"text": "[%s] %s. %s Fix: %s" % (f.bucket, f.title, f.why, f.fix)},
               "properties": {"bucket": f.bucket, "certainty": f.certainty, "deadline": f.deadline, "guideline": f.guideline}}
        if locs:
            res["locations"] = locs
        results.append(res)
    return json.dumps({"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
                       "runs": [{"tool": {"driver": {"name": "app-store-audit", "informationUri": POLICY["guidelines"],
                                                     "rules": list(rules.values())}}, "results": results}]}, indent=2)


def load_config(root, path=None):
    """Optional .app-store-audit.json in the project root:
    {"ignore": [{"id": "PERM-LOCATION-ALWAYS", "reason": "geofencing is the core feature", "until": "2027-06-30"}],
     "release_date": "2027-03-01", "soon_days": 180}"""
    cand = path or os.path.join(root, ".app-store-audit.json")
    if not os.path.isfile(cand):
        return {}
    try:
        with open(cand, encoding="utf-8") as fh:
            return json.load(fh) or {}
    except (OSError, ValueError) as e:
        print("Warning: could not read %s: %s" % (cand, e), file=sys.stderr)
        return {}


def add_snippets(project, findings, context=1):
    for f in findings:
        for e in f.evidence[:3]:
            m = re.match(r"([^\s:]+\.[A-Za-z0-9]+):(\d+)", e or "")
            if not m:
                continue
            path = os.path.join(project.root, m.group(1))
            if not os.path.isfile(path) or m.group(1).endswith((".png", ".ipa")):
                continue
            lines = project.text(path).splitlines()
            n = int(m.group(2))
            lo, hi = max(1, n - context), min(len(lines), n + context)
            snippet = "\n".join("%d: %s" % (i, lines[i - 1][:160]) for i in range(lo, hi + 1))
            if f.id == "SECRETS" or re.search(r"sk-|AKIA|sk_live|BEGIN .*PRIVATE|xox|ghp_|AIza|secret|Secret|SECRET|password", snippet):
                continue  # never copy secrets into reports
            f.snippets[e] = snippet


def render_md(auditor, findings, as_of, data, ignored=None, release=False, expired=None):
    project = auditor.p
    soon_days = auditor.soon_days
    counts = {k: 0 for k, _ in BUCKETS}
    for f in findings:
        counts[f.bucket] += 1
    v, why = verdict(findings)
    art = project.artifact or {}
    src = "built %s `%s`" % (art.get("kind", "").upper(), os.path.basename(art.get("path", ""))) if project.info_source == "artifact" \
        else "source files (pass --artifact with the archived .ipa or .xcarchive for build-level checks)"
    L = ["# App Store review audit report", "", "**Verdict: %s.** %s." % (v, why[0].upper() + why[1:]), "",
         "- **Project:** `%s` (%s)" % (os.path.basename(project.root) or project.root, project.kind)]
    if release:
        L.append("- **Planned release:** %s (deadlines judged against it) · rules last verified %s" % (as_of.isoformat(), data["last_verified"]))
    else:
        L.append("- **Audit date:** %s (rules last verified %s)" % (as_of.isoformat(), data["last_verified"]))
    L.append("- **Read from:** %s" % src)
    mt = project.min_target("app")
    L.append("- **Info.plist:** %s · **deployment target:** %s · **dependencies:** %d · **source files:** %d" % (
        project.rel(project.main_plist) if project.main_plist else "not found", mt[1] if mt else "not found",
        len(project.deps), len(project.code_files)))
    L += ["", "| Bucket | Findings |", "|---|---|"]
    for key, label in BUCKETS:
        L.append("| %s | %d |" % (label.split(" (")[0], counts[key]))
    L += ["", "> Automated pre-check, not an Apple review decision. *Confirmed* = seen in the build or config; *likely* = strong "
              "signal in source; *check* = needs a human or AI agent to confirm. Source-only results can't see what SDKs add at build "
              "time: run with `--artifact` on the archived app before you submit.", ""]
    for key, label in BUCKETS:
        group = [f for f in findings if f.bucket == key]
        if not group:
            continue
        L += ["## " + (label % soon_days if "%d" in label else label), ""]
        for f in group:
            dl = " · deadline **%s**" % f.deadline if f.deadline else ""
            gl = " · guideline **%s**" % f.guideline if f.guideline else ""
            L += ["### %s `%s`" % (f.title, f.id), "",
                  "- **Area:** %s · **Risk:** %s · **Certainty:** %s%s%s" % (f.area, f.risk, f.certainty, gl, dl),
                  "- **Evidence:** " + (", ".join("`%s`" % e for e in f.evidence if e) or "project-wide (no single file)"),
                  "- **Why:** " + f.why, "- **Fix:** " + f.fix, "- **Source:** " + f.policy, ""]
            for e, snip in list(f.snippets.items())[:1]:
                L += ["```", snip, "```", ""]
    answers = list(dict.fromkeys(auditor.answers))
    if answers:
        L += ["## App Store Connect answers this code implies", ""]
        L += ["- [ ] " + a for a in answers]
        L.append("")
    L += ["## App Store Connect checks the code can't show", ""]
    for g in data.get("console_gates", {}).get("items", []):
        L.append("- [ ] %s (%s)" % (g["title"], g["source"]))
    L.append("")
    if auditor.notes:
        L += ["## Notes", ""] + ["- " + n for n in auditor.notes] + [""]
    if ignored or expired:
        L += ["## Ignored by .app-store-audit.json or --ignore", ""]
        for f, reason in ignored or []:
            L.append("- `%s` %s: %s" % (f.id, f.title, reason or "no reason given"))
        for fid, until in expired or []:
            L.append("- `%s` ignore expired on %s, so it is reported again above" % (fid, until))
        L.append("")
    L += ["Guidelines: %s · Upcoming requirements: %s" % (POLICY["guidelines"], POLICY["upcoming"]), ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Static App Store review pre-check for native iOS (Swift/ObjC/SwiftUI), Flutter, "
                                             "React Native, Expo, Capacitor, Cordova and Unity projects, and built .ipa/.xcarchive files.")
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--format", choices=["md", "json", "sarif"], default="md")
    ap.add_argument("--out")
    ap.add_argument("--as-of", help="Audit date YYYY-MM-DD (default: today)")
    ap.add_argument("--release-date", help="Planned release date YYYY-MM-DD; deadlines are judged against it")
    ap.add_argument("--soon-days", type=int, default=None)
    ap.add_argument("--artifact", help="Built .ipa, .app folder or .xcarchive to read the final Info.plist, entitlements, "
                                       "frameworks and privacy manifests from")
    ap.add_argument("--ignore", action="append", default=[], metavar="ID", help="Finding id to leave out (repeatable)")
    ap.add_argument("--config", help="Config file (default: <project>/.app-store-audit.json)")
    ap.add_argument("--privacy-label", metavar="OUT.md", help="Also write an App Privacy label draft")
    ap.add_argument("--review-notes", metavar="OUT.md", help="Also write an App Review notes draft")
    ap.add_argument("--no-snippets", action="store_true", help="Leave code snippets out of the report")
    ap.add_argument("--fail-on", choices=["now", "soon", "never"], default="never",
                    help="Exit 1 if findings exist in this bucket or a more urgent one (for CI)")
    args = ap.parse_args(argv)

    with open(DATA, encoding="utf-8") as fh:
        data = json.load(fh)
    with open(LISTS, encoding="utf-8") as fh:
        lists = json.load(fh)
    root = os.path.abspath(args.project)
    if not os.path.isdir(root):
        print("Not a folder: %s" % args.project, file=sys.stderr)
        return 2
    cfg = load_config(root, args.config)
    release = args.release_date or cfg.get("release_date")
    today = parse_date(args.as_of) if args.as_of else dt.date.today()
    rel_date = parse_date(release) if release else None
    soon_days = args.soon_days if args.soon_days is not None else int(cfg.get("soon_days", 180))

    project = Project(root)
    project.load()
    if args.artifact:
        if not os.path.exists(args.artifact):
            print("Artifact not found: %s" % args.artifact, file=sys.stderr)
            return 2
        a = project.use_artifact(args.artifact, lists)
        if a.get("error"):
            print("Warning: %s: %s" % (args.artifact, a["error"]), file=sys.stderr)
    auditor = Auditor(project, data, lists, today, rel_date, soon_days)
    if not auditor.has_ios():
        print("No iOS project found under %s (no Info.plist, Xcode project, or Flutter/React Native/Expo/Capacitor/Cordova/Unity "
              "config). Pass --artifact to audit a built .ipa." % root, file=sys.stderr)
        return 2
    auditor.run()

    ignore, expired = {}, []
    for item in cfg.get("ignore", []) or []:
        if isinstance(item, str):
            ignore[item] = ""
        elif isinstance(item, dict) and item.get("id"):
            until = parse_date(item.get("until")) if item.get("until") else None
            if until and until < today:
                expired.append((item["id"], item["until"]))
                continue
            ignore[item["id"]] = item.get("reason", "") + (" (until %s)" % item["until"] if until else "")
    for i in args.ignore:
        ignore.setdefault(i, "ignored on the command line")
    ignored = [(f, ignore[f.id]) for f in auditor.findings if f.id in ignore]
    findings = [f for f in auditor.findings if f.id not in ignore]
    if not args.no_snippets:
        add_snippets(project, findings)

    if args.privacy_label:
        with open(args.privacy_label, "w", encoding="utf-8") as fh:
            fh.write(privacy_label_draft(auditor))
        print("Wrote %s" % args.privacy_label, file=sys.stderr)
    if args.review_notes:
        with open(args.review_notes, "w", encoding="utf-8") as fh:
            fh.write(review_notes_draft(auditor))
        print("Wrote %s" % args.review_notes, file=sys.stderr)

    as_of = rel_date or today
    if args.format == "json":
        v, why = verdict(findings)
        mt = project.min_target("app")
        out = json.dumps({
            "project": project.root, "kind": project.kind, "as_of": as_of.isoformat(), "release_date": bool(release),
            "rules_last_verified": data["last_verified"], "soon_days": soon_days, "verdict": v, "verdict_reason": why,
            "read_from": project.info_source, "deployment_target": mt[1] if mt else None,
            "info_plist": project.rel(project.main_plist) if project.main_plist else None,
            "app_store_connect_answers": list(dict.fromkeys(auditor.answers)), "notes": auditor.notes,
            "findings": [f.to_dict() for f in findings],
            "ignored": [{"id": f.id, "reason": r} for f, r in ignored], "ignore_expired": [{"id": i, "until": u} for i, u in expired],
        }, indent=2, ensure_ascii=False, default=str)
    elif args.format == "sarif":
        out = render_sarif(project, findings)
    else:
        out = render_md(auditor, findings, as_of, data, ignored, bool(release), expired)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(out)
        print("Wrote %s (%d findings)" % (args.out, len(findings)))
    else:
        sys.stdout.write(out + "\n")

    if dt.date.today() > parse_date(data["last_verified"]) + dt.timedelta(days=90):
        print("Warning: deadlines.json was last verified %s; refresh it from Apple's Upcoming Requirements page "
              "(python3 scripts/check_deadlines.py)." % data["last_verified"], file=sys.stderr)
    if args.fail_on != "never":
        limit = {"now": {"now"}, "soon": {"now", "soon"}}[args.fail_on]
        if any(f.bucket in limit for f in findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
