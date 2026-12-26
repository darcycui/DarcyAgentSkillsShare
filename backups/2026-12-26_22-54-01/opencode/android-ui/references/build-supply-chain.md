# Build, release, and supply chain

Rules: `G-*` (Gradle, ProGuard, wrapper), `F-*` (sensitive files). Checked by `scan.py` on a project folder.

## Release build

- Not debuggable. Signed with the release key, not the debug key.
- Signing credentials come from the environment or an untracked `keystore.properties`.
- R8 on for release (`isMinifyEnabled = true`, `isShrinkResources = true`), keep rules narrow.
- Logging stripped or gated by `BuildConfig.DEBUG`. HTTP logging not above `NONE` in release.
- `android:allowBackup`, `dataExtractionRules`, and `fullBackupContent` reviewed.
- No `testOnly`, no debug activities or feature flags in the release manifest. Check the merged
  manifest: `app/build/intermediates/merged_manifests/<variant>/`.
- targetSdk current enough for platform protections; check the current Play requirement.

## Dependencies

- Pin versions; no `+` or `latest.release`. Use a version catalog and a lockfile where practical.
- Repositories over https only; keep the list short (Google, Maven Central, specific others).
- Enable dependency verification: `./gradlew --write-verification-metadata sha256 help`.
- Run a software-composition scan in CI (OSV-Scanner, Dependency-Check, or a platform equivalent)
  and update libraries with known vulnerabilities, starting with networking, image, JSON, and WebView-related.
- Review what a new SDK adds: permissions, exported components, network endpoints, data collected.

## Repository hygiene

- `.gitignore` covers `*.jks`, `*.keystore`, `local.properties`, `.env`, `keystore.properties`.
- No secrets in history: if one was committed, rotate it, then clean history.
- Secret scanning on push (GitHub secret scanning or gitleaks) and branch protection for release code.
- `google-services.json` is expected in the repo, but restrict its API key to package name and SHA-1.

## CI

- Pin third-party actions by commit SHA; give workflows least-privilege `permissions:`.
- Do not expose signing keys to pull requests from forks.
- Build the release in a clean environment; keep the mapping file for crash deobfuscation.
- Add the scanner as a gate: `python3 scripts/scan.py . --min-confidence medium --fail-on high`, and
  upload `--format sarif` to code scanning.
