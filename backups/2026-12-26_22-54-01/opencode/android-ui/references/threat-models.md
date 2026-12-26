# Threat models by app type

Pick the rows that match the app. Use them to decide what to read first and how to rate severity.

## Any app

- Malicious app on the same device: can send intents, read world-readable files, observe broadcasts,
  overlay windows, read the clipboard on older versions.
- Network attacker: cleartext, bad certificate validation, downgraded TLS.
- Lost or borrowed unlocked phone: screens reachable without re-authentication, recents previews.
- Malicious link or QR code: deep links, App Links, `Intent.parseUri`.
- Reverse engineer: anything shipped in the APK is readable (keys, endpoints, flags).

## Login and account

Check: token storage, logout clears all state (caches, cookies, clipboard), password fields,
screenshot protection, deep link while logged out, account recovery flows, brute-force limits
(server-side), biometric bound to a Keystore key, error messages that reveal whether an account exists.

## Payments and wallets

Check: amounts and prices come from the server, re-authentication before transfer, confirmation
screen shows server-validated data, no card data in logs or backups, `FLAG_SECURE`, overlay and
tapjacking protection on confirm buttons, deep links cannot pre-fill a payee and auto-submit.

## Messaging and social

Check: untrusted text rendering (`Html.fromHtml`, Markdown, linkify), link preview fetching
(size and scheme limits, no internal addresses), attachment handling and file names, share-target
intents, notification content on the lock screen, push payloads as untrusted input.

## Content, reading, media

Check: WebView for articles (JS off if possible), remote image and file loading limits, downloaded
file storage (scoped storage, no executable content), offline cache of paid content (client-side
checks only deter casual copying).

## Health, kids, other sensitive data

Check: backup rules (exclude sensitive data), logs, analytics SDK payloads, clipboard, screenshots,
export and share features, local database encryption, retention and deletion on logout and uninstall.

## Developer tools, admin, device control

Check: exported debug screens, command or script execution, dynamic code, local servers listening on
all interfaces, pairing and trust of devices, certificate validation for private CAs.

## Apps embedding a WebView as the main UI

Treat the web content as part of the app. Check origin allowlisting, `addJavascriptInterface` surface,
file access, cookie scope, `postWebMessage` origins, URL handling for external schemes, update
mechanism for the web bundle.

## Libraries and SDKs

Check the merged manifest for added permissions and exported components, what each SDK collects, and
whether versions are pinned. Dependency verification and a software-composition scan belong in CI.
