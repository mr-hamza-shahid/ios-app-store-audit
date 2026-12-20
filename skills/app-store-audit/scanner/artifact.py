"""
artifact.py - read a built iOS app (.ipa, .app folder or .xcarchive) without Xcode.

Python 3.8+ standard library only, so it also runs on Linux CI. It reads:
  * Info.plist of the app and of every extension (binary or XML plists)
  * entitlements signed into the main executable, and embedded.mobileprovision
  * Mach-O load commands: platform (device or simulator), minimum OS, SDK, architectures,
    linked dylibs (private frameworks), encryption
  * PrivacyInfo.xcprivacy files of the app, frameworks and resource bundles
  * required-reason API symbols in every executable, and other byte signals (UIWebView)
It never runs anything from the app.
"""

import os
import plistlib
import re
import struct
import zipfile

MAX_BINARY = 400 * 1024 * 1024

LC_LOAD_DYLIB = 0xC
LC_LOAD_WEAK_DYLIB = 0x80000018
LC_REEXPORT_DYLIB = 0x8000001F
LC_CODE_SIGNATURE = 0x1D
LC_VERSION_MIN_IPHONEOS = 0x25
LC_BUILD_VERSION = 0x32
LC_ENCRYPTION_INFO_64 = 0x2C
LC_ENCRYPTION_INFO = 0x21

PLATFORMS = {1: "macos", 2: "ios", 3: "tvos", 4: "watchos", 6: "maccatalyst", 7: "ios-simulator",
             8: "tvos-simulator", 9: "watchos-simulator", 11: "visionos", 12: "visionos-simulator"}
CPU = {0x0100000C: "arm64", 0x0000000C: "arm", 0x01000007: "x86_64", 0x00000007: "i386", 0x0200000C: "arm64_32"}

DEV_FILE_RE = re.compile(r"(^|/)(\.env(\..*)?|[^/]+\.(p8|p12|pem|key|keystore|jks)|CLAUDE\.md|AGENTS\.md|\.cursorrules|[^/]+\.xcconfig|Podfile(\.lock)?|[^/]+\.swift|[^/]+\.(m|h)|\.git/.*)$")


def _ver(v):
    return "%d.%d.%d" % (v >> 16, (v >> 8) & 0xFF, v & 0xFF) if v else ""


def _short(v):
    s = v.split(".")
    while len(s) > 2 and s[-1] == "0":
        s.pop()
    return ".".join(s)


class _Source:
    """Uniform read access to an .ipa (zip) or a folder (.app / .xcarchive)."""

    def __init__(self, path):
        self.path = path
        self.zip = None
        if os.path.isfile(path):
            self.zip = zipfile.ZipFile(path)
            self.names = [n for n in self.zip.namelist() if not n.endswith("/")]
        else:
            self.names = []
            for dp, _, fns in os.walk(path):
                for fn in fns:
                    self.names.append(os.path.relpath(os.path.join(dp, fn), path).replace(os.sep, "/"))

    def size(self, name):
        if self.zip:
            return self.zip.getinfo(name).file_size
        return os.path.getsize(os.path.join(self.path, name))

    def read(self, name, limit=None):
        if limit and self.size(name) > limit:
            return b""
        if self.zip:
            return self.zip.read(name)
        with open(os.path.join(self.path, name), "rb") as f:
            return f.read()


def _plist(data):
    try:
        return plistlib.loads(data)
    except Exception:
        return None


def _embedded_xml_plist(data, must_contain=b""):
    start = 0
    while True:
        i = data.find(b"<?xml", start)
        if i < 0:
            return None
        j = data.find(b"</plist>", i)
        if j < 0:
            return None
        chunk = data[i:j + 8]
        if must_contain in chunk:
            p = _plist(chunk)
            if isinstance(p, dict):
                return p
        start = j + 8


def _code_signature_entitlements(data, off, size):
    """Parse the code signature SuperBlob (big endian) and return the entitlements plist."""
    blob = data[off:off + size]
    if len(blob) < 12 or struct.unpack(">I", blob[:4])[0] != 0xFADE0CC0:
        return None
    count = struct.unpack(">I", blob[8:12])[0]
    for i in range(min(count, 64)):
        typ, boff = struct.unpack(">II", blob[12 + i * 8:20 + i * 8])
        if boff + 8 > len(blob):
            continue
        magic, length = struct.unpack(">II", blob[boff:boff + 8])
        if magic == 0xFADE7171:
            return _plist(blob[boff + 8:boff + length])
    return None


def parse_macho(data):
    """Return {archs, platform, minos, sdk, dylibs, encrypted, entitlements} for a Mach-O (thin or fat)."""
    out = {"archs": [], "platform": "", "minos": "", "sdk": "", "dylibs": [], "encrypted": False, "entitlements": None}
    if len(data) < 32:
        return out
    magic_be = struct.unpack(">I", data[:4])[0]
    slices = []
    if magic_be in (0xCAFEBABE, 0xCAFEBABF):
        n = struct.unpack(">I", data[4:8])[0]
        if n > 32:   # also the Java class magic; not a fat binary
            return out
        is64 = magic_be == 0xCAFEBABF
        pos = 8
        for _ in range(n):
            if is64:
                cpu, sub, off, size, align, _r = struct.unpack(">iiQQII", data[pos:pos + 32])
                pos += 32
            else:
                cpu, sub, off, size, align = struct.unpack(">iiIII", data[pos:pos + 20])
                pos += 20
            slices.append((cpu & 0xFFFFFFFF, off, size))
    else:
        slices.append((None, 0, len(data)))
    best = None
    for cpu, off, size in slices:
        if cpu is not None:
            out["archs"].append(CPU.get(cpu, hex(cpu)))
        if best is None or cpu == 0x0100000C:
            best = (off, size)
    off, size = best
    sl = data[off:off + size]
    if len(sl) < 32 or struct.unpack("<I", sl[:4])[0] != 0xFEEDFACF:
        if len(sl) >= 28 and struct.unpack("<I", sl[:4])[0] == 0xFEEDFACE:
            out["archs"] = out["archs"] or ["arm"]
        return out
    cputype, _sub, _ft, ncmds, sizeofcmds = struct.unpack("<iiIII", sl[4:24])
    if not slices[0][0]:
        out["archs"] = [CPU.get(cputype & 0xFFFFFFFF, hex(cputype & 0xFFFFFFFF))]
    pos = 32
    for _ in range(min(ncmds, 4096)):
        if pos + 8 > len(sl):
            break
        cmd, cmdsize = struct.unpack("<II", sl[pos:pos + 8])
        if cmdsize < 8:
            break
        if cmd == LC_BUILD_VERSION:
            platform, minos, sdk = struct.unpack("<III", sl[pos + 8:pos + 20])
            out["platform"] = PLATFORMS.get(platform, str(platform))
            out["minos"], out["sdk"] = _short(_ver(minos)), _short(_ver(sdk))
        elif cmd == LC_VERSION_MIN_IPHONEOS and not out["platform"]:
            v, sdk = struct.unpack("<II", sl[pos + 8:pos + 16])
            out["platform"], out["minos"], out["sdk"] = "ios", _short(_ver(v)), _short(_ver(sdk))
        elif cmd in (LC_LOAD_DYLIB, LC_LOAD_WEAK_DYLIB, LC_REEXPORT_DYLIB):
            name_off = struct.unpack("<I", sl[pos + 8:pos + 12])[0]
            raw = sl[pos + name_off:pos + cmdsize]
            out["dylibs"].append(raw.split(b"\x00", 1)[0].decode("utf-8", "replace"))
        elif cmd in (LC_ENCRYPTION_INFO_64, LC_ENCRYPTION_INFO):
            cryptid = struct.unpack("<I", sl[pos + 16:pos + 20])[0]
            out["encrypted"] = cryptid != 0
        elif cmd == LC_CODE_SIGNATURE:
            doff, dsize = struct.unpack("<II", sl[pos + 8:pos + 16])
            out["entitlements"] = _code_signature_entitlements(sl, doff, dsize)
        pos += cmdsize
    return out


def symbols_present(data, symbols):
    """Byte search for symbol / selector / class names as whole null-terminated strings."""
    found = []
    for s in symbols:
        b = s.encode()
        bare = b.lstrip(b"_")
        needles = [b"\x00" + b + b"\x00", b"\x00_" + bare + b"\x00", b"_OBJC_CLASS_$_" + bare + b"\x00"]
        if any(n in data for n in needles):
            found.append(s)
    return found


def read_artifact(path, reason_categories=None):
    """Read a built app. reason_categories: {category: [binary symbols]} from apple_lists.json."""
    src = _Source(path)
    kind = "ipa" if src.zip else ("xcarchive" if path.rstrip("/").endswith(".xcarchive") else "app")
    # locate the main .app bundle root (prefix ending in .app/)
    app_roots = sorted({m.group(1) for n in src.names for m in [re.match(r"(.*?\.app/)Info\.plist$", n)] if m},
                       key=lambda p: (p.count("/"), p))
    app_roots = [r for r in app_roots if "/PlugIns/" not in r and "/Watch/" not in r and "/Frameworks/" not in r] or app_roots
    res = {"path": path, "kind": kind, "error": None, "info": {}, "entitlements": {}, "provisioning": {},
           "macho": {}, "frameworks": [], "privacy_manifests": {}, "reason_symbols": {}, "uiwebview_in": [],
           "extensions": [], "dev_files": [], "bundle_files": 0}
    if not app_roots:
        if kind == "app" and "Info.plist" in src.names:
            app_roots = [""]
        else:
            res["error"] = "no .app bundle with an Info.plist found"
            return res
    root = app_roots[0]
    res["app_root"] = root
    files = [n for n in src.names if n.startswith(root)]
    res["bundle_files"] = len(files)
    info = _plist(src.read(root + "Info.plist")) or {}
    res["info"] = info
    prov_name = root + "embedded.mobileprovision"
    if prov_name in src.names:
        p = _embedded_xml_plist(src.read(prov_name), b"Entitlements") or {}
        res["provisioning"] = {
            "name": p.get("Name", ""), "team": (p.get("TeamIdentifier") or [""])[0],
            "expires": str(p.get("ExpirationDate", "")),
            "has_devices": bool(p.get("ProvisionedDevices")), "all_devices": bool(p.get("ProvisionsAllDevices")),
            "entitlements": p.get("Entitlements", {}) or {},
        }
    exe = info.get("CFBundleExecutable")
    executables = []
    if exe and root + exe in src.names:
        executables.append(("app", root + exe))
    for n in files:
        m = re.match(re.escape(root) + r"Frameworks/([^/]+)\.framework/([^/]+)$", n)
        if m and m.group(1) == m.group(2):
            executables.append((m.group(1), n))
            res["frameworks"].append(m.group(1))
        m = re.match(re.escape(root) + r"Frameworks/([^/]+\.dylib)$", n)
        if m:
            executables.append((m.group(1), n))
            res["frameworks"].append(m.group(1))
    for n in files:
        m = re.match(re.escape(root) + r"PlugIns/([^/]+)\.appex/Info\.plist$", n)
        if m:
            einfo = _plist(src.read(n)) or {}
            ext = (einfo.get("NSExtension") or {}).get("NSExtensionPointIdentifier", "")
            res["extensions"].append({"name": m.group(1), "point": ext, "info": einfo})
            eexe = einfo.get("CFBundleExecutable")
            if eexe and root + "PlugIns/%s.appex/%s" % (m.group(1), eexe) in src.names:
                executables.append(("extension:" + m.group(1), root + "PlugIns/%s.appex/%s" % (m.group(1), eexe)))
    for n in files:
        if n.endswith("PrivacyInfo.xcprivacy"):
            rel = n[len(root):]
            comp = "app"
            m = re.match(r"(?:Frameworks|PlugIns)/([^/]+?)\.(?:framework|appex)/", rel) or re.match(r"(?:.*/)?([^/]+?)\.bundle/", rel)
            if m:
                comp = m.group(1)
            res["privacy_manifests"][comp] = _plist(src.read(n)) or {"_invalid": True}
        rel = n[len(root):]
        if DEV_FILE_RE.search(rel) and not rel.startswith("_CodeSignature"):
            res["dev_files"].append(rel)
    cats = reason_categories or {}
    for label, name in executables:
        data = src.read(name, MAX_BINARY)
        if not data:
            continue
        mo = parse_macho(data)
        if label == "app":
            res["macho"] = mo
            if mo.get("entitlements"):
                res["entitlements"] = mo["entitlements"]
        for cat, syms in cats.items():
            hit = symbols_present(data, syms)
            if hit:
                res["reason_symbols"].setdefault(cat, {})[label] = hit
        if b"\x00_OBJC_CLASS_$_UIWebView\x00" in data or b"_OBJC_CLASS_$_UIWebView\x00" in data:
            res["uiwebview_in"].append(label)
    if not res["entitlements"] and res["provisioning"]:
        res["entitlements_from"] = "provisioning profile"
    return res
