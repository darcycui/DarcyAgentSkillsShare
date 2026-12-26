"""Small helpers shared by scan.py and sec_android.py."""
import re

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
IGNORE = re.compile(r"sec-ignore:\s*([A-Z0-9-]+)[ \t]*([^\n]*)")


def suppressed(ctx, rid):
    """True if ctx holds `sec-ignore: RID <reason>`. A suppression without a reason does not count."""
    for m in IGNORE.finditer(ctx):
        reason = m.group(2).replace("-->", "").replace("*/", "").strip()
        if m.group(1) == rid and len(reason) >= 3:
            return True
    return False


def find_line(text, needle):
    idx = text.find(needle)
    return text.count("\n", 0, idx) + 1 if idx >= 0 else 1
