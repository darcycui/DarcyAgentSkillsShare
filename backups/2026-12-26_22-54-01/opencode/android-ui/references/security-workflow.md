# Security review workflow

Use for any audit, pre-release check, or "is this safe" question. Read-only unless the user asks for fixes.

## 1. Scope and context (ask if unknown)

- Folder, module, build variant (debug or release), targetSdk and minSdk.
- Public or internal app; what it handles (credentials, payments, health, children's data, none).
- Who is the attacker you care about: a malicious app on the same device, a network attacker, a
  person with the unlocked phone, a person with a rooted device, a malicious link or QR code.
- Only the user's own app, or one they are authorized to test.

## 2. Automated pass

```
python3 scripts/scan.py <project> --format md --out security-report.md
python3 scripts/scan.py <project> --format sarif --out scan.sarif      # for CI code scanning
python3 scripts/scan.py <project> --min-confidence medium --fail-on high   # CI gate
python3 scripts/scan.py --list-rules                                  # rule, severity, CWE, MASVS area
```

Layers: line rules, source-to-sink flow (`flow:` shows the path), structure checks (manifest,
network config, Gradle, ProGuard, key files). Exit code 2 means nothing was scanned: not a clean result.

Adopting on an existing code base: `--write-baseline base.json` once, then `--baseline base.json`
so CI only reports new findings. Review the baseline contents with the team; it hides real debt.

## 3. Triage every finding

Open the file. Mark each as **confirmed** (you read the code and can describe the attack),
**possible** (pattern matches, context unclear), or **false positive** (say why in one line).
Low-confidence taint findings often have a check the scanner could not judge: read it.

## 4. Manual passes the scanner cannot do

Work through the manual list at the end of `checklist.md`, then the surfaces that matter for this app
using `threat-models.md`. Trace at least: every exported component, every deep link and what it
reaches, every place a token is stored or sent, every WebView, every share or open-file entry point.

## 5. Report

`report-template.md`. Order by severity. For each: location, what an attacker needs, impact, concrete
fix, how to verify the fix. State what was not checked.

## 6. Fixes (only if asked)

One finding, one change, compile after each. Prefer the smallest change that removes the risk.
Re-run the scanner and say which findings disappeared, which remain, and why.

## Severity inputs

Severity = how bad if it works x how easy it is to reach. Raise for: exported entry points with no
permission, release builds, sensitive data, no user interaction needed. Lower for: debug-only source
sets, requires a rooted device, content that is public anyway. Say which inputs you used.

## Never

Write working exploits or attack tooling; print full secrets (first 4 characters at most); claim
"secure" (say "no issues found in this pass" and list what was out of scope).
