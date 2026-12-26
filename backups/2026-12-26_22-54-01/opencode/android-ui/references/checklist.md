# Android UI security checklist

IDs are used by `scripts/scan.py` (`--list-rules` prints each with its CWE and OWASP MASVS area) and by reports. For each item: risk, how to check, fix.

## A. WebView

| ID | Risk | Check | Fix |
|---|---|---|---|
| W-JS | XSS becomes code execution in the app with untrusted content | `javaScriptEnabled` | Enable only for trusted content |
| W-INTERFACE | Web page calls Kotlin code | `addJavascriptInterface` | Minimal methods, local content only, or WebMessageListener with origin restrictions |
| W-FILE / W-FILE2 | Read local files from a malicious page | `allowFileAccess*`, `allowUniversalAccessFromFileURLs` | Disable, use `WebViewAssetLoader` |
| W-MIXED | http content injected into an https page | `MIXED_CONTENT_ALWAYS_ALLOW` | `NEVER_ALLOW` |
| W-SSL | MITM | `onReceivedSslError` + `proceed()` | `cancel()` |
| W-DEBUG | WebView inspection in release | `setWebContentsDebuggingEnabled(true)` | Debug only |
| W-LOADURL-HTTP / W-LOADURL-DYN | Loading http or untrusted URLs | `loadUrl("http://...")`, `loadUrl(variable)` | HTTPS, allowlist schemes and hosts |
| W-LOADDATA | Untrusted data interpolated into HTML | `loadData*` with interpolation | Escape, or do not build HTML |
| W-CONTENT | Content provider access from WebView | `allowContentAccess` | Disable if not needed |
| W-EVALJS | Script injection | `evaluateJavascript` with a built string | JSON escaping, `postWebMessage` |

## B. Components and intents

| ID | Risk | Check | Fix |
|---|---|---|---|
| M-EXPORT-IMPLICIT | Component opened by accident | intent-filter without `exported` | Set it explicitly |
| M-EXPORT | Other apps can trigger the component | `exported="true"` | Signature permission, or false |
| M-PROVIDER / M-GRANT | Data leak | exported provider, grantUriPermissions | Restrict paths and permissions |
| M-APPLINK | Link hijacking | https without `autoVerify` | Verified App Links |
| M-DEEPLINK | Untrusted input | BROWSABLE intent-filter | Validate parameters |
| C-REDIRECT | Intent redirection | Launching an Intent taken from an extra | Validate the target, strip URI flags |
| C-PENDING | Intent modified by another app | PendingIntent without flags | `FLAG_IMMUTABLE`, explicit Intent |
| C-RECEIVER | Receiver exposed | `registerReceiver` | `RECEIVER_NOT_EXPORTED` |
| C-BROADCAST | Data leaks via broadcast | `sendBroadcast` | `setPackage`, permission |
| C-IMPLICIT | Opening arbitrary URIs | `ACTION_VIEW` + dynamic Uri | Validate scheme and host |
| C-FILEPROVIDER | Sharing more files than intended | root path in provider XML | Specific subfolder |
| M-PERM | Attack surface | Risky permissions | Remove, or use a safer API |

## C. Sensitive data in the UI

| ID | Risk | Check | Fix |
|---|---|---|---|
| U-SECURE | Screenshot and recents preview leak | No `FLAG_SECURE` on a sensitive screen | Set the flag per screen |
| U-TAPJACK | Overlay deceives the user | Sensitive button without touch filtering | `filterTouchesWhenObscured` |
| U-LOG | Data leaks via logcat | Logs containing tokens, passwords | Remove the logs, strip in release |
| U-STACKTRACE | Internal info leaks | `printStackTrace`, exception toasts | Generic message |
| U-CLIPBOARD | Other apps read the clipboard | `setPrimaryClip` with secret data | Avoid, mark as sensitive |
| U-SAVEABLE | Secrets in the Bundle | `rememberSaveable` + password | `remember` |
| U-AUTOFILL | Autofill sends data to a third-party service | `importantForAutofill="yes"` | Check sensitive fields manually |
| U-PWFIELD / U-INPUTTYPE | Password visible or cached by the keyboard | TextField without transformation | Transformation + keyboard type |

## D. Inputs and state

| ID | Risk | Check | Fix |
|---|---|---|---|
| I-SQL | SQL injection | `rawQuery` with a built string | Parameter binding |
| I-PATH | Path traversal | `File(...)` from input | canonicalPath + allowlist |
| I-DEEPLINK | Untrusted parameter | `getQueryParameter` | Validate |
| I-HTML | Rendering untrusted HTML | `Html.fromHtml` | Trusted source |
| I-RANDOM | Guessable tokens | `Random` | `SecureRandom` |
| I-HASH / I-CIPHER | Weak crypto | MD5, SHA-1, ECB | SHA-256, AES-GCM |

## E. Network and storage

| ID | Risk | Check | Fix |
|---|---|---|---|
| N-HTTP | Cleartext | `http://` URLs | HTTPS |
| M-CLEARTEXT / N-NSC-CLEAR | Global cleartext | Manifest, NSC | Disable |
| N-NSC-USER | User CAs trusted | `src="user"` | Debug only |
| N-TRUSTALL / N-HOSTNAME | Full MITM | Custom TrustManager and HostnameVerifier | Remove |
| N-PINNING | Certificate spoofing | OkHttp without pinning | Consider pinning |
| S-PREFS | Secrets readable | Plain SharedPreferences | Keystore encryption |
| S-WORLD | Files readable by other apps | `MODE_WORLD_*` | `MODE_PRIVATE` |
| S-EXTERNAL | Data on shared storage | External storage | Private storage |
| M-BACKUP | Data goes with backups | `allowBackup` | Disable, or exclude |
| M-DEBUGGABLE | Debugging in production | `debuggable` | Remove |

## F. Secrets

| ID | Check |
|---|---|
| S-SECRET | Literal values on variables named key, token, secret |
| S-PRIVKEY | Private key headers |
| S-AWS, S-TOKENFMT, S-GOOGLEKEY | Known token formats |

Rule: anything shipped to a client is public. Real secrets live on the server.

## G. Additional rules (v3)

### WebView and components

| ID | Risk | Check | Fix |
|---|---|---|---|
| W-SAFEBROWSING | Malicious pages not blocked | `setSafeBrowsingEnabled(false)` | Leave enabled |
| W-POSTMESSAGE | Message delivered to any origin | `postWebMessage` with `Uri.EMPTY` or `"*"` | Exact origin |
| W-COOKIES | Third-party tracking and session leakage | third-party cookies on | Disable |
| W-JSURL | Script injection through a `javascript:` URL | string-built `loadUrl("javascript:...")` | Escaped JSON or ports |
| W-SHOULDOVERRIDE | Any navigation allowed | `shouldOverrideUrlLoading` returning false for all | Scheme and host allowlist |
| W-HOSTCHECK | Host check bypass (`evilexample.com`) | `host.endsWith("example.com")` | `host == d \|\| host.endsWith(".$d")` |
| C-STICKY | Anyone can read the broadcast | `sendStickyBroadcast` | Package-limited broadcast |
| C-GRANTFLAG | URI access handed to the wrong app | `FLAG_GRANT_*_URI_PERMISSION` | One explicit target |
| C-CALLERPERM | Confused deputy | `checkCallingOrSelfPermission` | `checkCallingPermission` |
| C-EXTRA-NPE | Remote crash of an exported component | `!!` on extras | Null and type handling |
| C-SERIALIZABLE | Unsafe object from an Intent | `getSerializableExtra` | Typed Parcelable, validate |
| C-OVERLAY | Tapjacking and phishing | overlay window types | Keep out of sensitive flows |
| C-URIFILE | Crash and file exposure when shared | `Uri.fromFile` | `FileProvider` |
| P-OPENFILE | Path traversal through a provider | `openFile` without canonical path check | canonicalFile and prefix check |
| P-QUERYBUILDER | SQL injection via provider | `SQLiteQueryBuilder` without strict mode | `setStrict(true)`, projection map |
| M-CUSTOMSCHEME | Scheme claimed by another app | non-http(s) BROWSABLE scheme | No secrets through it, App Links |
| M-TASKAFFINITY | Task hijacking | custom `taskAffinity` with `singleTask` | Default affinity |
| M-PERMDEF | Any app can obtain the permission | custom permission not `signature` | `signature` |
| M-LEGACYSTORAGE | Scoped storage opt-out | `requestLegacyExternalStorage` | Remove |
| M-TESTONLY | Installable outside normal checks | `testOnly="true"` | Remove from release |

### Data, crypto, network

| ID | Risk | Check | Fix |
|---|---|---|---|
| U-HTTPLOG | Tokens and bodies in logs | `Level.BODY` or `HEADERS` without debug guard | Debug only, redact headers |
| U-NOTIF | Lock-screen disclosure | sensitive `setContentText` | `VISIBILITY_PRIVATE` |
| U-SELECTABLE | Secret copied by selection | `SelectionContainer` around secrets | Do not wrap |
| U-BIOMETRIC | Callback-only auth bypassable | `authenticate(info)` without CryptoObject | Key bound to auth, CryptoObject |
| U-LOGIN-BYPASS | Edited local flag grants access | `getBoolean("is_premium")` style flags | Decide on the server |
| U-TOKEN-URL | Secret in URL, logs, referrers | `?token=$value` | Header or body |
| S-JWT, S-STRIPE, S-WEBHOOK, S-URLCRED, S-SENDGRID | Known secret formats | patterns | Revoke, rotate, move server-side |
| S-TMPEXT | Sensitive temp file on shared storage | external cache or files dir | Internal storage |
| S-FILEPERM | World-accessible file | `setReadable(true, false)` | Private files, FileProvider |
| I-STATICIV | IV reuse breaks the cipher | constant `IvParameterSpec` or GCM nonce | Random IV per message |
| I-STATICKEY | Key is public in the APK | `SecretKeySpec` from a literal | Android Keystore |
| I-RSA-PKCS1 | Padding oracle | `RSA/.../PKCS1Padding` | OAEP |
| I-CBC | Malleable ciphertext | `AES/CBC` without MAC | `AES/GCM/NoPadding` |
| I-SEED | Predictable random values | `SecureRandom` with a seed | Default seeding |
| I-PBKDF-ITER | Cheap brute force | low PBKDF2 iterations | Current OWASP count, or server-side |
| I-SSLCTX | Obsolete TLS | `SSLContext.getInstance("TLSv1")` | `"TLS"` |
| I-PINSHA1 / N-NSC-PIN | Weak or fragile pinning | `sha1/`, pin-set without expiration or backup | SHA-256, backup pin, expiration |
| I-EXEC | Command injection | `Runtime.exec`, `ProcessBuilder` | Fixed argument arrays |
| I-DYNCODE | Remote code loading | `DexClassLoader`, `System.load` | Ship code in the APK |
| N-WS | Cleartext WebSocket | `ws://` | `wss://` |
| N-REDIRECT-SSL | Downgrade through redirects | `followSslRedirects(true)` | Keep redirects within HTTPS |

## H. Source-to-sink findings (taint)

`scan.py` follows a value from an attacker-influenced source to a dangerous call inside one file. The finding shows `flow:` with the source line and variable. Low confidence means a validation-looking check was seen on the same variable: read it and decide.

| ID | Sink | Typical fix |
|---|---|---|
| T-WEBVIEW-URL | `loadUrl(value)` | Parse the Uri, compare scheme and exact host to an allowlist |
| T-WEBVIEW-JS | script built from value | Escaped JSON or WebMessage ports |
| T-WEBVIEW-HTML | `loadData*(value)` | Escape, no JS bridge |
| T-SQL | `rawQuery`/`execSQL` with concatenation | Bound parameters |
| T-PATH | `File(...)`, `resolve`, `openFile` | Fixed base, canonical prefix check |
| T-URI-OPEN | `openInputStream(uri)` etc. | Allow only expected authorities, reject own provider and `file://` |
| T-REDIRECT | launching an Intent taken from an extra | Rebuild a fresh explicit Intent from validated fields |
| T-URI-LAUNCH | implicit Intent with a dynamic Uri | Scheme and host check |
| T-PARSEURI | `Intent.parseUri` | Avoid, or strip component and selector |
| T-COMPONENT | component name from input | Allowlist map |
| T-EXEC | command execution | Fixed arguments |
| T-REFLECT | `Class.forName`, `loadClass` | Allowlist |
| T-DESER | `ObjectInputStream` | JSON with a schema |
| T-NAV | `navigate(route)` from input | Map to known destinations and re-check authorization |
| T-HTML | `Html.fromHtml(value)` | Plain text |

Limits: one file at a time, no field or inter-procedural tracking, no type information.

## I. Build and supply chain

| ID | Risk | Check | Fix |
|---|---|---|---|
| G-DEBUGGABLE | Debugger on release | `isDebuggable = true` in release | Remove |
| G-SIGN-DEBUG | Release signed with a public key | release uses the debug signing config | Release key |
| G-SIGN-PASS | Signing password in the repo | literal `storePassword` | Environment or untracked file |
| G-MINIFY | Larger attack surface and readable code | release without R8 | Enable minify |
| G-PROGUARD | Obfuscation off | `-dontobfuscate`, keep-everything rule | Narrow rules |
| G-MINSDK / G-TARGETSDK | Old platform behavior | low `minSdk`, outdated `targetSdk` | Raise, check the Play requirement |
| G-REPO-HTTP | Dependency swap on the network | `http://` repository, `allowInsecureProtocol`, jcenter | https only |
| G-DYNAMIC-VER | Unreviewed dependency changes | `1.+`, `latest.release` | Pin, lockfile |
| G-OLDLIB | Known vulnerable libraries | old OkHttp, log4j | Upgrade, run an SCA tool |
| G-DEPRECATED-CRYPTO | Unmaintained crypto wrapper | `security-crypto` | Check current guidance |
| G-BUILDCONFIG-SECRET | Secret baked into the APK | `buildConfigField` with a secret value | Server-side |
| G-LINT-OFF | Lint cannot stop a bad build | `abortOnError false` | Fail on errors |
| G-NO-VERIFY | Tampered artifact undetected | no `verification-metadata.xml` | Enable dependency verification |
| G-WRAPPER | Tampered Gradle distribution | http URL, no checksum | https and `distributionSha256Sum` |

## J. Sensitive files in the tree

| ID | Check | Fix |
|---|---|---|
| F-KEYSTORE | `.jks`, `.keystore`, `.p12`, `.pfx`, `.p8` present | Keep out of the repo, rotate if pushed |
| F-PRIVKEY-FILE | `id_rsa` and similar | Remove and rotate |
| F-ENV | `.env` present | Do not commit, rotate |
| F-KEYPROPS | `storePassword=` in a properties file | Untracked, rotate |
| F-LOCALPROPS | secrets in `local.properties` | Keep untracked |
| F-GOOGLE-SERVICES | `google-services.json` | Restrict the API key to package and SHA-1 |
| F-GITIGNORE | ignore file misses keystores, `local.properties`, `.env` | Add them |

## Manual checks that cannot be automated

1. Are sensitive screens reachable only after authentication? What happens when the process is killed and reopened via a deep link?
2. Does logout clear state, image caches, WebView cookies, and the clipboard?
3. Do sensitive actions (transfer, delete account) require re-authentication or BiometricPrompt with CryptoObject?
4. Do error messages leak the difference between "user not found" and "wrong password"?
5. Is there security logic done only on the client (price check, role check)? It must be repeated on the server.
6. Are server-provided images or URLs loaded without size or scheme limits?
7. Do third-party libraries (WebView wrappers, ad SDKs) add permissions or exported components via manifest merge? Check the merged manifest (`app/build/intermediates/merged_manifests`).
8. Is ProGuard or R8 enabled for release, and does it not leak sensitive names?
9. Do server APIs enforce authorization on every object (IDOR)? The app hides a button, the API must still refuse.
10. Is there a second factor or re-authentication before account recovery, email change, and payout changes?
11. Are tokens short-lived, stored in Keystore-backed storage, revoked on logout, and rotated on refresh?
12. Do deep links work when the user is logged out, and do they ever carry a token or a one-time code?
13. Is the release APK or AAB free of debug endpoints, test accounts, and feature flags that unlock paid functions?
14. Are push payloads treated as untrusted input before they open a screen or run an action?
