# Reading source-to-sink findings

Rules starting with `T-` come from `scripts/sec_taint.py`. They answer: can a value an outside party
controls reach a dangerous call?

## Sources (attacker-influenced)

Intent extras and data, deep link query parameters and path segments, navigation arguments and
`SavedStateHandle`, clipboard contents, network response bodies, content provider cursors, shared text
and streams.

## What the scanner does

Per function: marks variables assigned from a source, follows simple assignments and string
templates, flags when a marked variable (or a source expression directly) reaches a sink. A conversion
or validation on the way (`toIntOrNull`, `matches`, `canonicalPath`, `Uri.encode`, `UUID.fromString`...)
clears the mark. If a guard on the same variable is seen elsewhere in the function (`startsWith`,
allowlist, `require`), the finding stays but is marked low confidence.

## What it cannot do

Cross-file or cross-function flow, fields, collections, reflection, generics, coroutines handing a
value to another scope, real types. A missing `T-` finding proves nothing. When you see an exported
component, trace the inputs by hand.

## Reading a finding

```
[HIGH] T-WEBVIEW-URL  Login.kt:41 (medium)
    flow: getStringExtra (line 33) -> url
    > webView.loadUrl(url)
```

1. Go to the source line. Which component is it, and is it exported or reachable by a deep link?
2. Walk to the sink. Is there a check you can read that the scanner missed (a helper in another file)?
3. Decide: confirmed, possible, or false positive. Write why.

## Standard fixes

| Sink | Fix |
|---|---|
| `loadUrl` | `Uri.parse`, require scheme `https` and host in an allowlist (exact match or `.` + domain) |
| script string | Never concatenate; pass escaped JSON |
| SQL | Bind arguments |
| File path | Fixed base, `canonicalFile`, `startsWith(base)` |
| Launching an Intent from an extra | Build a new explicit Intent from validated fields |
| `navigate(route)` | Map input to a closed set of destinations; check authorization on the destination |
| Opening a Uri | Accept expected authorities only; reject `file://` and your own provider |

## Suppressing

`// sec-ignore: T-NAV route is chosen from an enum in RouteMapper` with a reason. A suppression
without a reason is ignored.
