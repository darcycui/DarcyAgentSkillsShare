#!/usr/bin/env python3
"""Manifest, network-security-config, Gradle and sensitive-file checks for scan.py.

Everything here is file-structure level (XML parsing, Gradle text, file names), as opposed to the
line rules in sec_rules.py and the data-flow rules in sec_taint.py.
"""
import os
import re
import xml.etree.ElementTree as ET

from sec_common import ANDROID_NS, suppressed, find_line

def is_debug_path(path):
    return "/debug/" in path.replace("\\", "/")


def scan_manifest(path, text, findings):
    mlines = text.splitlines()

    def add(rid, sev, title, needle, advice, conf="high"):
        ln = find_line(text, needle)
        ctx = "\n".join(mlines[max(0, ln - 3):ln])
        if suppressed(ctx, rid):
            return
        if is_debug_path(path) and sev in ("high", "medium"):
            sev = "info"
            title += " (debug source set)"
        findings.append(dict(rule=rid, severity=sev, title=title, file=path, line=ln,
                             snippet=needle[:160], advice=advice, confidence=conf))

    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return
    app = root.find("application")
    if app is not None:
        if app.get(ANDROID_NS + "debuggable") == "true":
            add("M-DEBUGGABLE", "high", "debuggable=true", "android:debuggable", "Remove the attribute. Let the build type decide.")
        if app.get(ANDROID_NS + "allowBackup") == "true":
            add("M-BACKUP", "medium", "allowBackup=true", "android:allowBackup",
                "Set false, or define dataExtractionRules and fullBackupContent that exclude sensitive data.")
        is_real_app = any(app.get(ANDROID_NS + k) for k in ("label", "icon", "name"))
        if is_real_app and app.get(ANDROID_NS + "allowBackup") is None and not app.get(ANDROID_NS + "dataExtractionRules"):
            add("M-BACKUP", "medium", "allowBackup not set (the default is true)", "<application",
                "Set allowBackup=false, or define dataExtractionRules (Android 12+) and fullBackupContent.", "medium")
        if app.get(ANDROID_NS + "testOnly") == "true":
            add("M-TESTONLY", "medium", "testOnly=true", "android:testOnly", "Remove it from release builds. testOnly apps can be installed without normal checks.")
        if app.get(ANDROID_NS + "requestLegacyExternalStorage") == "true":
            add("M-LEGACYSTORAGE", "medium", "requestLegacyExternalStorage=true", "android:requestLegacyExternalStorage",
                "Opts out of scoped storage. Use MediaStore or SAF and drop the flag.")
        if app.get(ANDROID_NS + "usesCleartextTraffic") == "true":
            add("M-CLEARTEXT", "high", "usesCleartextTraffic=true", "android:usesCleartextTraffic", "Set false and use HTTPS.")
        for comp in app:
            tag = comp.tag
            if tag not in ("activity", "activity-alias", "service", "receiver", "provider"):
                continue
            name = comp.get(ANDROID_NS + "name", "?")
            exported = comp.get(ANDROID_NS + "exported")
            perm = comp.get(ANDROID_NS + "permission")
            filters = comp.findall("intent-filter")
            launcher = any(c.get(ANDROID_NS + "name") == "android.intent.category.LAUNCHER"
                           for f in filters for c in f.findall("category"))
            if filters and exported is None:
                add("M-EXPORT-IMPLICIT", "high", f"{tag} with an intent-filter and no android:exported ({name})", name,
                    "Android 12+ requires the attribute explicitly. Set true only if it is meant for other apps.")
            if comp.get(ANDROID_NS + "taskAffinity") and comp.get(ANDROID_NS + "launchMode") in ("singleTask", "singleInstance"):
                add("M-TASKAFFINITY", "low", f"Custom taskAffinity with {comp.get(ANDROID_NS + 'launchMode')} ({name})", name,
                    "This combination enables task hijacking (StrandHogg-style). Keep the default affinity or use singleTop/standard.", "low")
            if exported == "true" and not launcher:
                if tag == "activity" or tag == "activity-alias":
                    sens_name = re.search(r"Payment|Pay|Admin|Debug|Account|Login|SignIn|Reset|Auth|Wallet|Transfer|Otp|Pin|Settings|Profile", name or "")
                    add("M-EXPORT", "high" if sens_name else "medium",
                        f"Exported activity ({name})" + (", name suggests a sensitive screen" if sens_name else ""), name,
                        "Validate all intent extras and data, re-check authorization inside the screen, and consider a permission or exported=false.", "low" if sens_name else "medium")
                elif not perm and tag != "provider":
                    add("M-EXPORT", "high", f"{tag} exported without a permission ({name})", name,
                        "Set exported=false or protect it with a signature-level permission.")
            if tag == "provider":
                if exported == "true":
                    add("M-PROVIDER", "high", f"Exported ContentProvider ({name})", name,
                        "Set exported=false, or protect it with readPermission/writePermission and restrict the paths.")
                if comp.get(ANDROID_NS + "grantUriPermissions") == "true":
                    add("M-GRANT", "medium", f"grantUriPermissions=true ({name})", name,
                        "Restrict with <grant-uri-permission> on specific paths.", "medium")
            for f in filters:
                cats = {c.get(ANDROID_NS + "name") for c in f.findall("category")}
                datas = f.findall("data")
                if "android.intent.category.BROWSABLE" in cats and datas:
                    schemes = {d.get(ANDROID_NS + "scheme") for d in datas if d.get(ANDROID_NS + "scheme")}
                    web = bool(schemes & {"http", "https"})
                    if web and f.get(ANDROID_NS + "autoVerify") != "true":
                        add("M-APPLINK", "low", f"Web link without autoVerify ({name})", name,
                            "Use verified Android App Links (assetlinks.json) so it cannot be hijacked by another app.", "medium")
                    custom = schemes - {"http", "https"}
                    if custom:
                        add("M-CUSTOMSCHEME", "low", f"Custom URL scheme {sorted(custom)} ({name})", name,
                            "Any app can register the same scheme. Never pass tokens or one-time codes through it. Prefer verified App Links.", "medium")
                    add("M-DEEPLINK", "info", f"Deep link {sorted(schemes)} ({name})", name,
                        "Treat all parameters as untrusted input.", "medium")
    for perm in root.findall("permission"):
        lvl = perm.get(ANDROID_NS + "protectionLevel") or "normal"
        if not any(x in lvl for x in ("signature", "internal")):
            add("M-PERMDEF", "medium", f"Custom permission {perm.get(ANDROID_NS + 'name', '?')} has protectionLevel {lvl}",
                perm.get(ANDROID_NS + "name", "<permission"),
                "Use signature protection for permissions that guard your components. A normal-level permission is granted to any app that asks.", "medium")
    risky = {
        "QUERY_ALL_PACKAGES": ("low", "Exposes the installed app list. Use <queries> for specific packages."),
        "READ_PHONE_STATE": ("low", "Identifiers and call state. Check if it is needed."),
        "ACCESS_BACKGROUND_LOCATION": ("medium", "Background location needs a strong justification and a visible disclosure."),
        "WRITE_SETTINGS": ("low", "Only for settings screens that truly change system settings."),
        "SYSTEM_ALERT_WINDOW": ("medium", "The overlay permission increases tapjacking and UI phishing risk."),
        "MANAGE_EXTERNAL_STORAGE": ("medium", "All-files access. Use SAF or MediaStore."),
        "REQUEST_INSTALL_PACKAGES": ("low", "Make sure installing packages is truly needed."),
        "READ_EXTERNAL_STORAGE": ("low", "Consider the Photo Picker or SAF."),
        "WRITE_EXTERNAL_STORAGE": ("low", "Consider MediaStore or SAF."),
        "READ_SMS": ("medium", "Use the SMS Retriever API for OTPs."),
        "RECEIVE_SMS": ("medium", "Use the SMS Retriever API for OTPs."),
    }
    for up in root.findall("uses-permission"):
        n = (up.get(ANDROID_NS + "name") or "").split(".")[-1]
        if n in risky:
            sev, adv = risky[n]
            add("M-PERM", sev, f"Permission {n}", n, adv, "medium")


def scan_nsc(path, text, findings):
    debug_start = text.find("<debug-overrides")
    debug_end = text.find("</debug-overrides>")
    for m in re.finditer(r'cleartextTrafficPermitted\s*=\s*"true"', text):
        findings.append(dict(rule="N-NSC-CLEAR", severity="high", title="network_security_config allows cleartext",
                             file=path, line=text.count("\n", 0, m.start()) + 1, snippet=m.group(0),
                             advice="Set false. Only exclude specific dev domains in debug-overrides.", confidence="high"))
    for m in re.finditer(r'<certificates\s+src\s*=\s*"user"', text):
        in_debug = debug_start != -1 and debug_start < m.start() < (debug_end if debug_end != -1 else len(text))
        findings.append(dict(rule="N-NSC-USER", severity="info" if in_debug else "medium",
                             title="User certificate trust anchor" + (" (debug-overrides)" if in_debug else ""),
                             file=path, line=text.count("\n", 0, m.start()) + 1, snippet=m.group(0),
                             advice="Do not trust user CAs in release.", confidence="high"))


def scan_nsc_pins(path, text, findings):
    for m in re.finditer(r"<pin-set\b([^>]*)>", text):
        if "expiration" not in m.group(1):
            findings.append(dict(rule="N-NSC-PIN", severity="low", title="pin-set without an expiration date", file=path,
                                 line=text.count("\n", 0, m.start()) + 1, snippet=m.group(0)[:160],
                                 advice="A pin-set without a backup pin or expiration can lock users out when the certificate rotates. Add a backup pin and an expiration.",
                                 confidence="medium"))
    for m in re.finditer(r'<pin\s+digest="SHA-1"', text):
        findings.append(dict(rule="N-NSC-PIN", severity="low", title="SHA-1 pin digest", file=path,
                             line=text.count("\n", 0, m.start()) + 1, snippet=m.group(0), advice="Use SHA-256 pins.", confidence="high"))


def project_checks(files_text, findings):
    sensitive = [p for p, t in files_text.items()
                 if re.search(r"PasswordVisualTransformation|KeyboardType\.(Password|NumberPassword)|textPassword|numberPassword", t)]
    if sensitive:
        all_text = "\n".join(files_text.values())
        if "FLAG_SECURE" not in all_text and "setSecure" not in all_text:
            findings.append(dict(rule="U-SECURE", severity="medium", title="Sensitive screen without FLAG_SECURE",
                                 file=sensitive[0], line=1, snippet="(project level: FLAG_SECURE not found)",
                                 advice="Set WindowManager.LayoutParams.FLAG_SECURE on login, OTP, PIN, and payment screens to block screenshots and the recents preview.",
                                 confidence="medium"))
        if not re.search(r"filterTouchesWhenObscured|FLAG_WINDOW_IS_OBSCURED|MotionEvent\.FLAG_WINDOW_IS_PARTIALLY_OBSCURED", all_text):
            findings.append(dict(rule="U-TAPJACK", severity="low", title="No tapjacking protection",
                                 file=sensitive[0], line=1, snippet="(project level)",
                                 advice="For sensitive action buttons, set filterTouchesWhenObscured=true (Views) or check the obscured flags on touch events in Compose.",
                                 confidence="low"))




# ----------------------------------------------------------------------------- Gradle / ProGuard / wrapper
def _block(text, name):
    """Body of the first `name { ... }` or `getByName("name") { ... }` block, with its start offset."""
    m = re.search(r'(?:\b%s|getByName\(\s*["\']%s["\']\s*\)|create\(\s*["\']%s["\']\s*\))\s*\{' % ((name,) * 3), text)
    if not m:
        return None
    depth, i = 0, m.end() - 1
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return m.end(), text[m.end():i]
        i += 1
    return m.end(), text[m.end():]


def scan_gradle(path, text, findings):
    lines = text.splitlines()
    code = "\n".join(re.sub(r"^\s*//.*$", "", ln) for ln in lines)

    def add(rid, sev, title, offset, advice, conf="high"):
        ln = code.count("\n", 0, offset) + 1
        ctx = "\n".join(lines[max(0, ln - 2):ln])
        if suppressed(ctx, rid):
            return
        findings.append(dict(rule=rid, severity=sev, title=title, file=path, line=ln,
                             snippet=lines[ln - 1].strip()[:160] if ln - 1 < len(lines) else "", advice=advice, confidence=conf))

    bt = _block(code, "buildTypes")
    rel = _block(bt[1], "release") if bt else None
    if rel:
        off, body = bt[0] + rel[0], rel[1]
        m = re.search(r"\b(?:isMinifyEnabled|minifyEnabled)\s*=?\s*false", body)
        if m:
            add("G-MINIFY", "low", "Release build is not minified", off + m.start(),
                "Enable R8 for release. It does not protect secrets, but it removes dead code and makes casual reverse engineering harder.", "medium")
        m = re.search(r"\b(?:isDebuggable|debuggable)\s*=?\s*true", body)
        if m:
            add("G-DEBUGGABLE", "high", "Release build type is debuggable", off + m.start(), "Remove it. A debuggable release lets anyone attach a debugger and read app data.")
        m = re.search(r'signingConfig\s*=?\s*signingConfigs(?:\.debug|\.getByName\(\s*["\']debug["\']\s*\))', body)
        if m:
            add("G-SIGN-DEBUG", "high", "Release signed with the debug key", off + m.start(),
                "Sign release builds with a protected release key. The debug key is public knowledge.")
    for m in re.finditer(r'\b(?:storePassword|keyPassword)\s*=?\s*["\'][^"\'$]+["\']', code):
        add("G-SIGN-PASS", "high", "Signing password written in the build script", m.start(),
            "Read it from the environment or an untracked keystore.properties. Rotate the key if this file was ever pushed.")
    m = re.search(r"\bminSdk(?:Version)?\s*(?:=|\()?\s*(\d+)", code)
    if m and int(m.group(1)) < 23:
        add("G-MINSDK", "low", f"minSdk {m.group(1)} supports platform versions without modern defaults", m.start(),
            "Old platforms lack cleartext blocking, scoped storage, and runtime permission behavior. Raise it if your users allow.", "medium")
    m = re.search(r"\btargetSdk(?:Version)?\s*(?:=|\()?\s*(\d+)", code)
    if m and int(m.group(1)) < 34:
        add("G-TARGETSDK", "medium", f"targetSdk {m.group(1)} opts out of newer security behavior", m.start(),
            "Raise targetSdk and test. Check the current Play requirement, it moves every year.", "medium")
    for m in re.finditer(r'\burl\s*=?\s*\(?\s*(?:uri\()?\s*["\']http://', code):
        add("G-REPO-HTTP", "high", "Dependency repository over http", m.start(), "Use https. A plain-http repository lets a network attacker swap your dependencies.")
    for m in re.finditer(r"allowInsecureProtocol\s*=?\s*true", code):
        add("G-REPO-HTTP", "high", "Insecure protocol allowed for a repository", m.start(), "Remove it and serve the repository over https.")
    for m in re.finditer(r"\bjcenter\(\)", code):
        add("G-REPO-HTTP", "info", "jcenter() is discontinued", m.start(), "Remove it. Packages served from it are no longer maintained.", "medium")
    for m in re.finditer(r'["\'][\w.\-]+:[\w.\-]+:(?:\+|[\d.]+\+|latest\.\w+|\[[^\]]*\])["\']', code):
        add("G-DYNAMIC-VER", "medium", "Dependency version is dynamic", m.start(),
            "Pin an exact version (or use a lockfile) so a hijacked release cannot flow into your build unnoticed.")
    for m in re.finditer(r'buildConfigField\s*\(?\s*["\']String["\']\s*,\s*["\'](\w*(?:KEY|SECRET|TOKEN|PASSWORD)\w*)["\']\s*,\s*["\']\\?"[^"\\\']{8,}', code, re.I):
        add("G-BUILDCONFIG-SECRET", "medium", f"Secret value placed in BuildConfig ({m.group(1)})", m.start(),
            "BuildConfig constants are in the APK in plain text. Keep real secrets on the server.", "medium")
    for m in re.finditer(r"\b(?:abortOnError|isAbortOnError|checkReleaseBuilds|isCheckReleaseBuilds)\s*=?\s*false", code):
        add("G-LINT-OFF", "low", "Lint is configured not to stop the build", m.start(), "Let lint errors fail the build, and fix or baseline the existing ones.")
    for m in re.finditer(r'okhttp3?:okhttp:\s*(?:[0-3]\.)', code):
        add("G-OLDLIB", "medium", "Old OkHttp major version", m.start(), "Upgrade. Old versions miss TLS and certificate fixes.", "medium")
    for m in re.finditer(r'log4j-core:2\.(?:\d|1[0-4])\.', code):
        add("G-OLDLIB", "high", "log4j-core version affected by known critical issues", m.start(), "Upgrade to a patched release.")
    for m in re.finditer(r'androidx\.security:security-crypto', code):
        add("G-DEPRECATED-CRYPTO", "info", "androidx.security:security-crypto is deprecated", m.start(),
            "Check the current guidance. Prefer Keystore-backed keys with Tink or DataStore plus your own AEAD wrapper.", "medium")


def scan_proguard(path, text, findings):
    for i, ln in enumerate(text.splitlines(), 1):
        s = ln.strip()
        if s.startswith("#"):
            continue
        if re.match(r"-dontobfuscate\b", s):
            findings.append(dict(rule="G-PROGUARD", severity="low", title="Obfuscation turned off", file=path, line=i, snippet=s,
                                 advice="Remove -dontobfuscate from release rules.", confidence="medium"))
        elif re.match(r"-keep\s+(?:class|public class)\s+\*\*\s*\{\s*\*;?\s*\}", s):
            findings.append(dict(rule="G-PROGUARD", severity="low", title="Keep rule matches every class", file=path, line=i, snippet=s,
                                 advice="Narrow the keep rule to the classes that need reflection.", confidence="medium"))


def scan_wrapper(path, text, findings):
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.startswith("distributionUrl") and "http\\://" in ln:
            findings.append(dict(rule="G-WRAPPER", severity="high", title="Gradle wrapper downloads over http", file=path, line=i,
                                 snippet=ln[:160], advice="Use https for distributionUrl.", confidence="high"))
    if "distributionSha256Sum" not in text:
        findings.append(dict(rule="G-WRAPPER", severity="info", title="Gradle wrapper has no distributionSha256Sum", file=path, line=1,
                             snippet="(missing)", advice="Add distributionSha256Sum so a tampered distribution is rejected.", confidence="medium"))


# ----------------------------------------------------------------------------- sensitive files
KEY_EXT = (".jks", ".keystore", ".p12", ".pfx", ".p8")


def scan_special_file(path, text, findings):
    """File-name driven checks. `text` is None for binary key files."""
    base = os.path.basename(path)
    low = base.lower()

    def add(rid, sev, title, adv, snippet=None, line=1, conf="high"):
        findings.append(dict(rule=rid, severity=sev, title=title, file=path, line=line, snippet=snippet or base,
                             advice=adv, confidence=conf))

    if low.endswith(KEY_EXT):
        add("F-KEYSTORE", "high", f"Signing or key store file in the tree ({base})",
            "Keep keystores out of the repository and out of shared archives. If one was pushed, treat the key as compromised and rotate it where the platform allows.")
    elif low in ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519"):
        add("F-PRIVKEY-FILE", "critical", f"Private SSH key file ({base})", "Remove it, rotate the key, and clean history.")
    elif low == ".env" or (low.startswith(".env.") and not low.endswith((".example", ".sample", ".template"))):
        add("F-ENV", "high", f"Environment file in the tree ({base})", "Do not commit .env files. Rotate every value that was exposed.")
    elif low == "google-services.json":
        add("F-GOOGLE-SERVICES", "info", "google-services.json present",
            "It contains an API key by design. Restrict the key to your package name and SHA-1 and limit its APIs, and enable App Check where available.", conf="medium")
    elif low == "local.properties" and text and re.search(r"(?i)^\s*\w*(password|secret|token|api[_.]?key)\w*\s*=\s*\S+", text, re.M):
        add("F-LOCALPROPS", "medium", "Secrets in local.properties",
            "local.properties must stay untracked. Check the repository and any shared archive for a copy.", conf="low")
    elif low.endswith(".properties") and text and re.search(r"(?im)^\s*(store|key)Password\s*=\s*\S+", text):
        add("F-KEYPROPS", "high", f"Signing passwords in a properties file ({base})",
            "Keep this file untracked and out of archives. Rotate the passwords if it was shared.")


def scan_repo_level(root, rel_files, findings):
    """Checks that need the whole tree. root must be a directory."""
    names = {os.path.basename(p) for p in rel_files}
    gi = os.path.join(root, ".gitignore")
    if os.path.isfile(gi):
        try:
            with open(gi, encoding="utf-8", errors="replace") as fh:
                g = fh.read()
        except OSError:
            g = ""
        missing = [k for k, pat in (("keystores", r"\.jks|\.keystore|\*\.p12"), ("local.properties", r"local\.properties"), (".env files", r"\.env"))
                   if not re.search(pat, g)]
        if missing:
            findings.append(dict(rule="F-GITIGNORE", severity="low", title=".gitignore does not cover: " + ", ".join(missing), file=gi, line=1,
                                 snippet="(project level)", advice="Ignore keystores, local.properties and .env files so they cannot be committed by accident.",
                                 confidence="medium"))
    has_gradle = any(n in names for n in ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"))
    if has_gradle and not os.path.isfile(os.path.join(root, "gradle", "verification-metadata.xml")):
        findings.append(dict(rule="G-NO-VERIFY", severity="info", title="No Gradle dependency verification", file=root, line=1,
                             snippet="gradle/verification-metadata.xml not found",
                             advice="Generate verification-metadata.xml (./gradlew --write-verification-metadata sha256) so changed artifacts are detected.",
                             confidence="medium"))
