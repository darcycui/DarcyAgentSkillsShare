#!/usr/bin/env python3
"""Lightweight source-to-sink analysis for Kotlin and Java files (used by scan.py).

This is not a compiler and not a full data-flow engine. It works per file and per function:

  1. Mark variables assigned from an attacker-influenced source (intent extras, deep link
     parameters, navigation arguments, clipboard, network bodies, provider cursors).
  2. Propagate through simple assignments and string templates.
  3. Report when a marked variable, or a source directly, reaches a dangerous sink
     (WebView load, SQL, file path, intent launch, exec, reflection, navigation).

A statement that visibly converts or validates the value (toIntOrNull, matches, canonicalPath,
Uri.encode, allowlist checks...) clears the taint. When the function contains a validation-looking
check on the same variable, the finding is kept but marked low confidence so a human can judge it.

Limits: no inter-procedural tracking, no field sensitivity, no real type information.
Treat every result as "possible" until you have read the code.
"""
import bisect
import re

# ----------------------------------------------------------------------------- sources
SOURCE_RE = re.compile("|".join([
    r"\bgetStringExtra\(", r"\bgetCharSequenceExtra\(", r"\bgetBundleExtra\(",
    r"\bgetParcelableExtra\b", r"\bgetParcelableArrayListExtra\b", r"\bgetSerializableExtra\b",
    r"\bintent\??\.(?:data|dataString|extras|action|getData|getDataString)\b",
    r"\bgetIntent\(\)\s*\.\s*(?:getData|getDataString|getExtras|getAction)\b",
    r"\bgetQueryParameter(?:s|Names)?\(", r"\.lastPathSegment\b", r"\.getLastPathSegment\(", r"\.pathSegments\b",
    r"\.encodedQuery\b", r"\.query\b(?!\()",
    r"\barguments\??\.(?:getString|getParcelable|getSerializable|getCharSequence)\(",
    r"\bgetArguments\(\)", r"\bsavedStateHandle\b\s*(?:\.get|\[)",
    r"\bprimaryClip\b", r"\bgetPrimaryClip\(",
    r"\.body\??\(?\)?\??\.string\(\)", r"\.bodyAsText\(",
    r"\bcursor\??\.getString\(", r"\bEXTRA_TEXT\b", r"\bEXTRA_STREAM\b",
]))
PARCEL_SRC = re.compile(r"\bgetParcelableExtra\b|\bgetParcelable\(|\.getParcelable\b|\bgetSerializableExtra\b")

# ----------------------------------------------------------------------------- sanitizers / guards
SANITIZE = re.compile(
    r"\.(?:toIntOrNull|toLongOrNull|toDoubleOrNull|toInt|toLong|toDouble|toBoolean|toBooleanStrictOrNull)\("
    r"|\bUUID\.fromString\(|\bInteger\.parseInt\(|\bLong\.parseLong\("
    r"|\.matches\(|\bRegex\(|\bUri\.encode\(|\bURLEncoder\.|\bhtmlEncode|\bescapeHtml|\bcanonical(?:Path|File)\b"
    r"|\.normalize\(\)|\bsanitize\w*\(|\bvalidate\w*\(|\bisValid\w*\(|\bJSONObject\.quote\(")
GUARD = re.compile(
    r"\.matches\(|\bmatches\(|allowedHosts|\bALLOWED\w*|\ballowlist|\bwhitelist|\bisValid\w*|\bvalidate\w*"
    r"|\brequire\(|\bcheck\(|\.startsWith\(|\.scheme\s*==|\.host\s*==|\.equals\(|\bcanonical|\.normalize\(|\.contains\(")

# ----------------------------------------------------------------------------- sinks
# mode: any    = the tainted value appears anywhere in the call
#       concat = it is concatenated or templated into a string passed to the call
#       arg0   = it is the first argument
SINKS = [
    dict(id="T-WEBVIEW-URL", sev="high", re=r"\.loadUrl\(", mode="any",
         title="Untrusted value reaches WebView.loadUrl",
         advice="Validate scheme and host against an allowlist (parse the Uri, compare host exactly) before loading. Reject javascript:, file:, and intent: schemes."),
    dict(id="T-WEBVIEW-JS", sev="high", re=r"\bevaluateJavascript\(", mode="concat",
         title="Untrusted value concatenated into JavaScript",
         advice="Do not build script by string concatenation. Pass data as escaped JSON (JSONObject.quote) or use WebMessage ports."),
    dict(id="T-WEBVIEW-HTML", sev="high", re=r"\bloadData\(|\bloadDataWithBaseURL\(", mode="any",
         title="Untrusted value rendered as WebView HTML",
         advice="HTML-escape or avoid rendering untrusted markup in a WebView with JavaScript enabled. Use a restrictive baseUrl and no JS bridge."),
    dict(id="T-SQL", sev="high", re=r"\b(?:rawQuery|execSQL|SimpleSQLiteQuery|compileStatement)\(", mode="concat",
         title="Untrusted value concatenated into SQL",
         advice="Use bound parameters (? with selectionArgs/bindArgs) or Room @Query with parameters."),
    dict(id="T-PATH", sev="high",
         re=r"\b(?:File|FileInputStream|FileOutputStream|FileReader|FileWriter|RandomAccessFile)\(|\bopenFile(?:Input|Output)\(|\bPaths\.get\(|\.resolve\(|\bgetFileStreamPath\(",
         mode="any", title="Untrusted value used in a file path",
         advice="Resolve against a fixed base directory, take canonicalFile, and require it to start with the base path. Reject '..' and separators in names."),
    dict(id="T-URI-OPEN", sev="medium",
         re=r"\.(?:openInputStream|openOutputStream|openFileDescriptor|openAssetFileDescriptor)\(|\bBitmapFactory\.decodeFile\(|\bImageDecoder\.createSource\(",
         mode="any", title="Untrusted Uri opened by the app",
         advice="Accept only content:// Uris from expected authorities, reject file:// and your own provider's authority, and copy to private storage before processing."),
    dict(id="T-REDIRECT", sev="high",
         re=r"\b(?:startActivity|startActivityForResult|startService|startForegroundService|sendBroadcast|bindService|sendOrderedBroadcast)\(",
         mode="arg0", src=PARCEL_SRC, title="Intent taken from an extra is launched (intent redirection)",
         advice="Do not launch an Intent received from outside. Rebuild a fresh explicit Intent from validated fields, or resolve the target and check it against an allowlist; clear URI grant flags."),
    dict(id="T-URI-LAUNCH", sev="medium", re=r"\bIntent\(\s*(?:Intent\.)?ACTION_\w+\s*,", mode="any",
         title="Untrusted Uri launched with an implicit Intent",
         advice="Validate scheme (https) and host before launching. Handle ActivityNotFoundException. Never launch intent: or file: values."),
    dict(id="T-PARSEURI", sev="high", re=r"\bIntent\.parseUri\(", mode="any",
         title="Intent.parseUri on an untrusted string",
         advice="Avoid parseUri on external input. If unavoidable: setComponent(null), setSelector(null), add CATEGORY_BROWSABLE, and check the resolved target."),
    dict(id="T-COMPONENT", sev="high", re=r"\.(?:setClassName|setComponent|setClass)\(|\bComponentName\(", mode="any",
         title="Untrusted value selects an Intent component",
         advice="Map the value to a fixed set of known components through an allowlist; never build a ComponentName from external data."),
    dict(id="T-EXEC", sev="high", re=r"\bRuntime\.getRuntime\(\)\.exec\(|\bProcessBuilder\(", mode="any",
         title="Untrusted value reaches command execution",
         advice="Do not execute shell commands with external input. Use a fixed argument list and validated enum values."),
    dict(id="T-REFLECT", sev="high",
         re=r"\bClass\.forName\(|\.loadClass\(|\.getMethod\(|\.getDeclaredMethod\(|\bDexClassLoader\(|\bSystem\.load\(", mode="any",
         title="Untrusted value drives reflection or code loading",
         advice="Use an allowlist of class names. Never load code or libraries from external input."),
    dict(id="T-DESER", sev="high", re=r"\bObjectInputStream\(", mode="any",
         title="Untrusted stream deserialized with ObjectInputStream",
         advice="Do not deserialize untrusted Java objects. Use a data format such as JSON with a strict schema."),
    dict(id="T-NAV", sev="medium", re=r"\.navigate\(", mode="any",
         title="Untrusted value used as a navigation route",
         advice="Map deep link values to known destinations; never navigate to a route string received from outside. Re-check authorization on the destination."),
    dict(id="T-HTML", sev="low", re=r"\b(?:Html|HtmlCompat)\.fromHtml\(", mode="any",
         title="Untrusted value rendered with Html.fromHtml",
         advice="fromHtml allows links and styling: it enables spoofing. Show plain text, or sanitize and restrict allowed tags."),
]
for _s in SINKS:
    _s["rx"] = re.compile(_s["re"])

# ----------------------------------------------------------------------------- parsing helpers
KT_DECL = re.compile(r"^\s*(?:(?:private|internal|public|protected|lateinit|const|override)\s+)*(?:val|var)\s+(\w+)\s*(?::[^=]+?)?=(?!=)\s*(.*)$", re.S)
JAVA_DECL = re.compile(r"^\s*(?:final\s+)?(?:[A-Z][\w.<>\[\],?]*|int|long|boolean|var)\s+(\w+)\s*=(?!=)\s*(.*)$", re.S)
REASSIGN = re.compile(r"^\s*(\w+)\s*=(?!=)\s*(.*)$", re.S)
LET_RE = re.compile(r"\b(?:let|also|run|apply|takeIf|takeUnless|map|forEach)\s*\{\s*(?:(\w+)\s*(?:,\s*\w+\s*)?->)?")
FUN_KT = re.compile(r"\bfun\s+(?:<[^>]*>\s*)?(?:[\w.<>?]+\.)?(\w+)\s*\(")
FUN_JAVA = re.compile(r"^\s*(?:(?:public|private|protected|static|final|synchronized|abstract|native)\s+)*([\w<>\[\],.?]+)\s+(\w+)\s*\(")
NOT_METHOD = {"if", "for", "while", "switch", "catch", "return", "new", "else", "throw", "synchronized", "when"}
CONT_END = ("+", ",", ".", "=", "&&", "||", "?:", "->", "(", "?.", "[")
CONT_START = (".", "?.", "+ ", "&&", "||", "?:", "as ", "as? ")


def strip_code(text):
    """Blank out comments and string/char literal contents, keeping length and newlines."""
    chars = list(text)
    n = len(text)

    def blank(a, b):
        for k in range(a, min(b, n)):
            if chars[k] != "\n":
                chars[k] = " "

    i = 0
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j == -1 else j
            blank(i, j)
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            blank(i, j)
            i = j
        elif text.startswith('"""', i):
            j = text.find('"""', i + 3)
            end = n if j == -1 else j
            blank(i + 3, end)
            i = n if j == -1 else j + 3
        elif c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] in '"\n':
                    break
                j += 1
            blank(i + 1, j)
            i = j + 1
        elif c == "'":
            j = i + 1
            j += 2 if j < n and text[j] == "\\" else 1
            if j < n and text[j] == "'":
                blank(i + 1, j)
                i = j + 1
            else:
                i += 1
        else:
            i += 1
    return "".join(chars)


def _line_starts(text):
    starts, pos = [0], 0
    for ln in text.split("\n"):
        pos += len(ln) + 1
        starts.append(pos)
    return starts


def _match_brace(stripped, open_idx):
    depth = 0
    for k in range(open_idx, len(stripped)):
        ch = stripped[k]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return k
    return None


def _bal(s):
    return s.count("(") + s.count("[") - s.count(")") - s.count("]")


def statements(lines_o, lines_s):
    """Logical statements as (first_line, last_line, original_text, stripped_text)."""
    out, n, i = [], len(lines_s), 0
    while i < n:
        if not lines_s[i].strip():
            i += 1
            continue
        j, depth = i, _bal(lines_s[i])
        while j + 1 < n and j - i < 8:
            cur = lines_s[j].rstrip()
            nxt = lines_s[j + 1].lstrip()
            if depth > 0 or cur.endswith(CONT_END) or nxt.startswith(CONT_START):
                j += 1
                depth += _bal(lines_s[j])
            else:
                break
        out.append((i, j, "\n".join(lines_o[i:j + 1]), "\n".join(lines_s[i:j + 1])))
        i = j + 1
    return out


def function_ranges(lines_s, stripped, starts):
    """(first_line, last_line) of each function body. Handles block and expression bodies."""
    ranges, n = [], len(lines_s)
    for i, ln in enumerate(lines_s):
        is_kt = FUN_KT.search(ln)
        m = None if is_kt else FUN_JAVA.match(ln)
        if not is_kt and not m:
            continue
        if m and (m.group(2) in NOT_METHOD or m.group(1) in NOT_METHOD):
            continue
        # find the end of the signature (paren depth back to 0), then the body opener
        pos = starts[i] + (is_kt.end() - 1 if is_kt else m.end() - 1)
        depth, k, end_sig = 0, pos, None
        while k < len(stripped):
            ch = stripped[k]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end_sig = k
                    break
            k += 1
        if end_sig is None:
            continue
        k = end_sig + 1
        while k < len(stripped) and stripped[k] not in "{=;\n" and k - end_sig < 200:
            k += 1
        if k >= len(stripped):
            continue
        if stripped[k] == "{":
            close = _match_brace(stripped, k)
            if close is None:
                continue
            ranges.append((i, bisect.bisect_right(starts, close) - 1))
        elif stripped[k] == "=":
            j = i
            depth = 0
            while j < n:
                depth += _bal(lines_s[j])
                nxt = lines_s[j + 1].lstrip() if j + 1 < n else ""
                if depth <= 0 and not lines_s[j].rstrip().endswith(CONT_END) and not nxt.startswith(CONT_START):
                    break
                j += 1
            ranges.append((i, min(j, n - 1)))
    return ranges


def _word(name, text):
    return re.search(r"(?<![\w.])" + re.escape(name) + r"\b", text) is not None


def _used(mode, name, text):
    n = re.escape(name)
    if mode == "any":
        return _word(name, text)
    if mode == "concat":
        return re.search(r"\$\{?[^}\"]*\b%s\b|\+\s*%s\b|\b%s\s*\+|\.plus\(\s*%s\b|format\([^)]*\b%s\b" % (n, n, n, n, n), text) is not None
    if mode == "arg0":
        return re.search(r"\(\s*%s\s*[,)]" % n, text) is not None
    return False


def analyze(path, text, rel=None):
    stripped = strip_code(text)
    lines_o, lines_s = text.split("\n"), stripped.split("\n")
    starts = _line_starts(text)
    stmts = statements(lines_o, lines_s)
    funcs = function_ranges(lines_s, stripped, starts)

    def in_any_func(line):
        return any(a <= line <= b for a, b in funcs)

    # lambda-parameter scopes (let/also/run on a source-bearing statement)
    scoped = []
    for a, b, so, ss in stmts:
        if SOURCE_RE.search(ss):
            m = LET_RE.search(ss)
            if m:
                open_abs = starts[a] + m.end() - 1 - (0 if ss[m.end() - 1] == "{" else 0)
                idx = ss.find("{", m.start())
                if idx != -1:
                    close = _match_brace(stripped, starts[a] + idx)
                    if close is not None:
                        scoped.append((m.group(1) or "it", a, bisect.bisect_right(starts, close) - 1))

    findings, seen = [], set()

    def run_scope(scope_stmts, init):
        tainted = dict(init)
        for _pass in (0, 1):
            for a, b, so, ss in scope_stmts:
                cur = dict(tainted)
                for nm, l0, l1 in scoped:
                    if l0 <= a <= l1:
                        cur.setdefault(nm, (l0 + 1, "lambda parameter of a source expression"))
                # 1. assignment: propagate taint
                m = KT_DECL.match(ss) or JAVA_DECL.match(ss) or REASSIGN.match(ss)
                if m:
                    name = m.group(1)
                    rhs_s, rhs_o = ss[m.start(2):], so[m.start(2):]
                    if not SANITIZE.search(rhs_s):
                        direct = SOURCE_RE.search(rhs_s)
                        via = next((v for v in cur if _word(v, rhs_o)), None)
                        if direct:
                            tainted[name] = (a + 1, direct.group(0).strip("()."))
                        elif via:
                            tainted[name] = cur[via]
                # 2. sinks
                for sink in SINKS:
                    sm = sink["rx"].search(ss)
                    if not sm:
                        continue
                    arg_s, arg_o = ss[sm.start():], so[sm.start():]
                    if SANITIZE.search(arg_o):
                        continue
                    src_rx = sink.get("src", SOURCE_RE)
                    hit = None
                    d = src_rx.search(arg_s)
                    if d and (sink["mode"] != "concat" or "+" in arg_o or "$" in arg_o or "format(" in arg_o):
                        hit = ("high", f"{d.group(0).strip('().')} at line {a + 1}", None)
                    else:
                        for v, (vl, vsrc) in cur.items():
                            if sink["id"] == "T-REDIRECT" and not PARCEL_SRC.search(vsrc):
                                continue
                            if _used(sink["mode"], v, arg_o):
                                hit = ("medium", f"{vsrc} (line {vl}) -> {v}", v)
                                break
                    if not hit:
                        continue
                    conf, flow, var = hit
                    if var:
                        guarded = any(a2 != a and GUARD.search(s2) and _word(var, o2) for a2, _b2, o2, s2 in scope_stmts)
                        guarded = guarded or (GUARD.search(ss[:sm.start()]) is not None and _word(var, so[:sm.start()]))
                        if guarded:
                            conf = "low"
                    key = (sink["id"], a)
                    if key in seen:
                        continue
                    seen.add(key)
                    snippet = " ".join(so.split())[:160]
                    findings.append(dict(rule=sink["id"], severity=sink["sev"], title=sink["title"], file=rel or path,
                                         line=a + 1, snippet=snippet, advice=sink["advice"], confidence=conf,
                                         flow=flow, kind="taint"))
        return tainted

    file_level = [s for s in stmts if not in_any_func(s[0])]
    base = run_scope(file_level, {})
    for fa, fb in funcs:
        run_scope([s for s in stmts if fa <= s[0] <= fb], base)
    return findings
