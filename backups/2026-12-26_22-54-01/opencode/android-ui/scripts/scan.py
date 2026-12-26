#!/usr/bin/env python3
"""Static scanner for Android frontend/UI security risks (Kotlin, Java, XML, Manifest, Gradle).

Three layers, all read-only and offline:
  1. Line rules          (sec_rules.py)   patterns with negation and look-ahead windows.
  2. Source-to-sink flow (sec_taint.py)   attacker-influenced values reaching dangerous calls.
  3. Structure checks    (sec_android.py) Manifest, network config, Gradle, ProGuard, key files.

It is not a compiler and not a proof. Every finding must be confirmed by reading the code.
A clean result means "no pattern matched", never "secure".

Usage:
  python3 scan.py <path> [--format text|md|json|sarif] [--out FILE]
                  [--min-severity info|low|medium|high|critical] [--fail-on high]
                  [--min-confidence low|medium|high] [--include-tests]
                  [--baseline FILE] [--write-baseline FILE] [--no-taint]
  python3 scan.py --list-rules [--format json]

Suppress a finding with a comment (a reason is required, otherwise it is ignored):
  // sec-ignore: RULE_ID reason
(in AndroidManifest.xml: <!-- sec-ignore: RULE_ID reason -->, directly above the element)

Baseline: --write-baseline saves fingerprints of current findings; later runs with --baseline
report only findings that are new. Use it to adopt the scanner on an existing code base.
Exit code: 1 if any finding >= --fail-on, 2 on bad input or nothing scanned, else 0.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sec_common import suppressed  # noqa: E402
from sec_rules import RULES, META  # noqa: E402
import sec_android  # noqa: E402
import sec_taint  # noqa: E402

SEV = ["info", "low", "medium", "high", "critical"]
CONF = ["low", "medium", "high"]
SKIP_DIRS = {"build", ".git", ".gradle", ".idea", ".cxx", "node_modules", "generated", ".svn", ".hg"}
TEST_DIRS = {"test", "androidTest", "testDebug", "sharedTest"}
CODE_EXT = (".kt", ".java", ".kts", ".gradle")
TEXT_EXT = CODE_EXT + (".xml", ".pro", ".properties", ".pem", ".txt", ".md", ".json", ".env")
MAX_BYTES = 1_500_000
# rules whose finding is replaced by a taint finding on the same line
SUPERSEDED = {"T-WEBVIEW-URL": {"W-LOADURL-DYN"}, "T-SQL": {"I-SQL"}, "T-PATH": {"I-PATH"}, "T-WEBVIEW-JS": {"W-EVALJS"},
              "T-WEBVIEW-HTML": {"W-LOADDATA"}, "T-URI-LAUNCH": {"C-IMPLICIT"}, "T-HTML": {"I-HTML"}, "T-EXEC": {"I-EXEC"}}


def is_text_candidate(name):
    low = name.lower()
    return (low.endswith(TEXT_EXT) or low == ".env" or low.startswith(".env.") or low in ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519")
            or low.endswith(sec_android.KEY_EXT))


def walk(root, include_tests):
    if os.path.isfile(root):
        yield root
        return
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and (include_tests or x not in TEST_DIRS))
        for f in sorted(files):
            if is_text_candidate(f):
                yield os.path.join(d, f)


def applies(rule, path):
    low = path.lower()
    if rule.kinds == "all":
        return True
    if rule.kinds == "xml":
        return low.endswith(".xml")
    return low.endswith(CODE_EXT)


def scan_lines(path, text, findings):
    lines = text.splitlines()
    for rule in RULES:
        if not applies(rule, path):
            continue
        for i, line in enumerate(lines):
            s = line.strip()
            if s.startswith(("//", "*", "/*", "<!--", "#")):
                continue
            if not rule.pat.search(line):
                continue
            win = "\n".join(lines[i:i + 1 + rule.window])
            if rule.need and not rule.need.search(win):
                continue
            if rule.neg and rule.neg.search(win if rule.window else line):
                continue
            ctx = "\n".join(lines[max(0, i - 1):i + 1])
            if suppressed(ctx, rule.rid):
                continue
            findings.append(dict(rule=rule.rid, severity=rule.sev, title=rule.title, file=path, line=i + 1,
                                 snippet=redact(s)[:160], advice=rule.advice, confidence=rule.conf, kind="pattern"))


SECRET_VAL = re.compile(r'("[A-Za-z0-9_\-/+=.]{12,}")')


def redact(snippet):
    """Never print a full secret: keep the first 4 and last 2 characters of long quoted values."""
    def cut(m):
        v = m.group(1)[1:-1]
        return '"%s...%s"' % (v[:4], v[-2:]) if len(v) >= 16 else m.group(1)
    if re.search(r"(?i)key|secret|token|passw|bearer|AKIA|eyJ|sk_|ghp_|xox|SG\.", snippet):
        return SECRET_VAL.sub(cut, snippet)
    return snippet


def rel_path(path, root):
    base = root if os.path.isdir(root) else os.path.dirname(root)
    try:
        return os.path.relpath(path, base).replace(os.sep, "/")
    except ValueError:
        return path.replace(os.sep, "/")


def fingerprint(f, root):
    norm = re.sub(r"\s+", " ", f["snippet"]).strip()
    return hashlib.sha1(f"{f['rule']}|{rel_path(f['file'], root)}|{norm}".encode("utf-8")).hexdigest()[:16]


def sarif(findings, root):
    level = {"critical": "error", "high": "error", "medium": "warning", "low": "note", "info": "note"}
    rules, seen = [], set()
    for f in findings:
        if f["rule"] in seen:
            continue
        seen.add(f["rule"])
        cwe, masvs = META.get(f["rule"], ("", ""))
        rules.append({"id": f["rule"], "name": f["rule"], "shortDescription": {"text": f["title"]},
                      "help": {"text": f["advice"]},
                      "properties": {"tags": [t for t in (cwe, "MASVS-" + masvs if masvs else "") if t], "security-severity": {"critical": "9.5", "high": "8.0", "medium": "5.5", "low": "3.0", "info": "1.0"}[f["severity"]]}})
    results = []
    for f in findings:
        msg = f["title"] + (" | flow: " + f["flow"] if f.get("flow") else "")
        results.append({"ruleId": f["rule"], "level": level[f["severity"]], "message": {"text": msg},
                        "locations": [{"physicalLocation": {"artifactLocation": {"uri": rel_path(f["file"], root)},
                                                            "region": {"startLine": max(1, f["line"])}}}],
                        "partialFingerprints": {"primaryLocationLineHash": fingerprint(f, root)},
                        "properties": {"confidence": f["confidence"]}})
    return json.dumps({"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
                       "runs": [{"tool": {"driver": {"name": "android-ui-scan", "informationUri": "https://github.com/tamvanpr/android-skills",
                                                      "rules": rules}}, "results": results}]}, indent=2)


def all_rule_rows():
    rows = [(r.rid, r.sev, r.title, r.kinds) for r in RULES]
    rows += [(s["id"], s["sev"], s["title"], "taint") for s in sec_taint.SINKS]
    manifest_like = sorted(k for k in META if k.split("-")[0] in ("M", "G", "F") or k.startswith("N-NSC") or k in ("U-SECURE", "U-TAPJACK"))
    have = {r[0] for r in rows}
    rows += [(k, "varies", "structure check (sec_android.py)", "structure") for k in manifest_like if k not in have]
    return sorted(rows)


def list_rules(fmt):
    rows = all_rule_rows()
    if fmt == "json":
        print(json.dumps([{"id": r, "severity": s, "title": t, "layer": k, "cwe": META.get(r, ("", ""))[0],
                           "masvs": META.get(r, ("", ""))[1]} for r, s, t, k in rows], indent=2))
        return
    for r, s, t, k in rows:
        cwe, m = META.get(r, ("-", "-"))
        print(f"{r:22} {s:9} {cwe:9} {m:11} {t}")
    print(f"\n{len(rows)} rules")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--format", choices=["text", "md", "json", "sarif"], default="text")
    ap.add_argument("--out")
    ap.add_argument("--min-severity", choices=SEV, default="info")
    ap.add_argument("--min-confidence", choices=CONF, default="low")
    ap.add_argument("--fail-on", choices=SEV)
    ap.add_argument("--include-tests", action="store_true")
    ap.add_argument("--baseline")
    ap.add_argument("--write-baseline")
    ap.add_argument("--no-taint", action="store_true")
    ap.add_argument("--list-rules", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass
    if a.list_rules:
        list_rules(a.format)
        return
    if not a.path:
        ap.error("path is required")
    if not os.path.exists(a.path):
        print(f"error: path not found: {a.path}", file=sys.stderr)
        sys.exit(2)

    findings, files_text, rel_files = [], {}, []
    for path in walk(a.path, a.include_tests):
        rel_files.append(path)
        base, low = os.path.basename(path), path.lower()
        text = None
        if not low.endswith(sec_android.KEY_EXT):
            try:
                if os.path.getsize(path) > MAX_BYTES:
                    continue
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            files_text[path] = text
        sec_android.scan_special_file(path, text, findings)
        if text is None:
            continue
        if base == "AndroidManifest.xml":
            sec_android.scan_manifest(path, text, findings)
        elif low.endswith(".xml") and "<network-security-config" in text:
            sec_android.scan_nsc(path, text, findings)
            sec_android.scan_nsc_pins(path, text, findings)
        elif low.endswith((".gradle", ".kts")):
            sec_android.scan_gradle(path, text, findings)
        elif low.endswith(".pro"):
            sec_android.scan_proguard(path, text, findings)
        elif base == "gradle-wrapper.properties":
            sec_android.scan_wrapper(path, text, findings)
        scan_lines(path, text, findings)
        if not a.no_taint and low.endswith((".kt", ".java")):
            tf = sec_taint.analyze(path, text)
            lines = text.splitlines()
            for f in tf:
                ctx = "\n".join(lines[max(0, f["line"] - 2):f["line"]])
                if not suppressed(ctx, f["rule"]):
                    f["snippet"] = redact(f["snippet"])
                    findings.append(f)
    sec_android.project_checks({p: t for p, t in files_text.items() if p.lower().endswith((".kt", ".java", ".xml"))}, findings)
    if os.path.isdir(a.path):
        sec_android.scan_repo_level(a.path, rel_files, findings)
    scanned = [p for p in files_text]
    if not scanned and not rel_files:
        print("error: no scannable files found under " + a.path + ". Nothing was scanned, so this is NOT a clean result.", file=sys.stderr)
        sys.exit(2)

    # taint supersedes the pattern rule on the same line
    covered = {(f["file"], f["line"]): SUPERSEDED.get(f["rule"], set()) for f in findings if f.get("kind") == "taint"}
    findings = [f for f in findings if not (f.get("kind") != "taint" and f["rule"] in covered.get((f["file"], f["line"]), ()))]
    # drop exact duplicates
    uniq, seen = [], set()
    for f in findings:
        k = (f["rule"], f["file"], f["line"], f["snippet"])
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    findings = uniq
    for f in findings:
        f["cwe"], f["masvs"] = META.get(f["rule"], ("", ""))
        f["fingerprint"] = fingerprint(f, a.path)

    if a.write_baseline:
        with open(a.write_baseline, "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "fingerprints": sorted({f["fingerprint"] for f in findings})}, fh, indent=1)
        print(f"Baseline written to {a.write_baseline} ({len(findings)} findings recorded)")
        return
    suppressed_by_baseline = 0
    if a.baseline:
        try:
            with open(a.baseline, encoding="utf-8") as fh:
                known = set(json.load(fh).get("fingerprints", []))
        except (OSError, ValueError) as e:
            print(f"error: cannot read baseline: {e}", file=sys.stderr)
            sys.exit(2)
        before = len(findings)
        findings = [f for f in findings if f["fingerprint"] not in known]
        suppressed_by_baseline = before - len(findings)

    floor, cfloor = SEV.index(a.min_severity), CONF.index(a.min_confidence)
    findings = [f for f in findings if SEV.index(f["severity"]) >= floor and CONF.index(f["confidence"]) >= cfloor]
    findings.sort(key=lambda f: (-SEV.index(f["severity"]), f["file"], f["line"]))
    counts = Counter(f["severity"] for f in findings)
    n_files = len(scanned)
    note = f" | baseline hid {suppressed_by_baseline}" if suppressed_by_baseline else ""

    if a.format == "sarif":
        body = sarif(findings, a.path)
    elif a.format == "json":
        body = json.dumps({"counts": counts, "files_scanned": n_files, "baseline_hidden": suppressed_by_baseline,
                           "findings": findings}, indent=2, ensure_ascii=False)
    elif a.format == "md":
        out = ["# Android UI security scan report", "", f"Files scanned: {n_files}", "", "| Severity | Count |", "|---|---|"]
        out += [f"| {s} | {counts.get(s, 0)} |" for s in reversed(SEV)]
        out += ["", "This scanner is pattern and flow based. Verify every finding manually. A clean result does not mean the app is secure.", ""]
        for f in findings:
            out += [f"## [{f['severity'].upper()}] {f['rule']}: {f['title']}", "",
                    f"- Location: `{rel_path(f['file'], a.path)}:{f['line']}`",
                    f"- Confidence: {f['confidence']}" + (f" | {f['cwe']} | MASVS-{f['masvs']}" if f.get("cwe") else "")]
            if f.get("flow"):
                out.append(f"- Flow: {f['flow']}")
            out += [f"- Snippet: `{f['snippet']}`", f"- Fix: {f['advice']}", ""]
        body = "\n".join(out)
    else:
        out = []
        for f in findings:
            tags = f" {f['cwe']}" if f.get("cwe") else ""
            out.append(f"[{f['severity'].upper():8}] {f['rule']:18} {f['file']}:{f['line']}  ({f['confidence']}){tags}")
            out.append(f"    {f['title']}")
            if f.get("flow"):
                out.append(f"    flow: {f['flow']}")
            out.append(f"    > {f['snippet']}")
            out.append(f"    -> {f['advice']}")
        out.append("")
        out.append("Summary: " + ", ".join(f"{counts.get(s, 0)} {s}" for s in reversed(SEV)) + f" | files scanned: {n_files}{note}")
        out.append("Pattern and flow based. A clean result does not mean the app is secure.")
        body = "\n".join(out)

    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(body + "\n")
        print(f"Report written to {a.out} ({len(findings)} findings)")
    else:
        print(body)
    if a.fail_on and any(SEV.index(f["severity"]) >= SEV.index(a.fail_on) for f in findings):
        sys.exit(1)


if __name__ == "__main__":
    main()
