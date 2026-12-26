# Crypto, keys, and authentication on the client

Rules: `I-STATICKEY`, `I-STATICIV`, `I-CIPHER`, `I-CBC`, `I-RSA-PKCS1`, `I-SEED`, `I-PBKDF-ITER`, `I-SSLCTX`,
`I-HASH`, `I-RANDOM`, `U-BIOMETRIC`, `U-LOGIN-BYPASS`, `G-DEPRECATED-CRYPTO`.

## Principles

- A key stored in the app is not secret. Real secrets live on the server.
- Keys that must live on the device are generated inside the Android Keystore (non-exportable), with
  hardware backing when available (StrongBox where it exists). Set `setUserAuthenticationRequired(true)`
  for keys guarding sensitive actions.
- Use authenticated encryption: AES-GCM with a fresh random 12-byte nonce per message, stored with the
  ciphertext. Never reuse a nonce with the same key.
- Random values for tokens, nonces, and IDs come from `SecureRandom`, never seeded manually.
- Do not invent protocols. Prefer a vetted library (Tink) over hand-assembled primitives.
- Passwords are hashed on the server with a memory-hard function. Do not derive keys from user
  passwords on the device unless the design requires it; if so, a high iteration count or scrypt/Argon2.

## Biometric

`BiometricPrompt` with a callback alone only proves the callback was invoked. Bind it to a Keystore
key that requires authentication and use the `CryptoObject` result to unlock the secret. Decide
whether weak biometrics are acceptable for the action (`BIOMETRIC_STRONG` for payments and secrets).
Fall back to device credential only when the risk allows it.

## Tokens and sessions

- Short-lived access tokens, refresh tokens rotated on use, revoked on logout and password change.
- Store in Keystore-backed encrypted storage; never in plain SharedPreferences, logs, URLs, or
  `rememberSaveable`.
- Send in the `Authorization` header, not in query strings.
- Client-side flags (`isPremium`, `isAdmin`) are UI hints only. The server decides.

## TLS

Default platform validation. No custom TrustManager or HostnameVerifier that accepts everything. If
pinning, pin SHA-256 of the public key, include a backup pin and an expiration, and plan rotation.
Cleartext only for explicit local development domains in debug.

## Root and tamper checks

They are speed bumps, not security. Do not rely on them to protect data; if used for risk scoring, make
decisions server-side (Play Integrity verdict checked by the backend).

## Review questions

Where is each key generated and stored? What happens to ciphertext if the IV repeats? What does an
attacker with a rooted phone and the APK learn? What is revoked at logout?
