# Secure Scanning Architecture

This document describes the production-safe scanning architecture for the **SHA Phishing Detection System** as implemented through Phases 4–5.

---

## 1. Scan Entry Points

| Endpoint | Method | Auth | Rate Limit |
|---|---|---|---|
| `/api/scan/url` | POST | Optional JWT | Dynamic by tier (10/day free, unlimited enterprise) |
| `/api/scan/email` | POST | Optional JWT | Dynamic by tier |
| `/api/scan/result/<job_id>` | GET | Optional JWT | Global default |

All user-supplied input is validated **before any processing or external network access**.

---

## 2. URL Input Validation

Every URL submitted to `/api/scan/url` passes through `app/utils/secure_http.py:validate_url()` **before** it is queued, processed, or forwarded to the detection core.

The validation enforces, in order:

1. **String type check** — Non-string inputs rejected immediately.
2. **Length cap** — URLs longer than **2,048 characters** are rejected (`HTTP 400`).
3. **Dangerous scheme blocklist** — `file://`, `ftp://`, `gopher://`, `data:`, `javascript:`, `blob:`, `about:`, `ssh://`, `smtp://`, etc. are all rejected.
4. **Scheme allowlist** — Only `http` and `https` proceed.
5. **Hostname presence** — Hostnameless URLs (e.g., `http:///path`) are rejected.
6. **Credential stripping** — URLs with embedded `username:password@` have credentials stripped for any network fetch. The original (unstripped) URL is preserved for the detection core's feature extraction.
7. **Dangerous port blocklist** — Ports 21, 22, 23, 25, 53, 110, 143, 389, 445, 636, 1433, 1521, 3306, 3389, 5432, 5900, 6379, 27017 are blocked to prevent internal service discovery.
8. **DNS resolution + IP classification** — The hostname is resolved via `socket.gethostbyname()` and the resulting IP is checked against:
   - Loopback (`127.0.0.0/8`, `::1`)
   - Private RFC1918 (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`)
   - Link-local / cloud metadata (`169.254.0.0/16`)
   - Reserved, multicast, and unspecified ranges

Any of the above cause the URL to be rejected with a **generic error message** (no internal network topology revealed to users).

### SSRF Error Response Policy

| Error Type | HTTP Status | User-Visible Message |
|---|---|---|
| Dangerous scheme | 400 | `Invalid URL` + scheme detail |
| Too long | 400 | `Invalid URL` + length detail |
| Blocked port | 400 | `Invalid URL` + port detail |
| SSRF / private IP | 400 | `URL is not permitted` (generic — no IP revealed) |

---

## 3. Outbound Network Policy (`secure_http.safe_get`)

All **user-controlled outbound HTTP fetches** (DOM similarity engine, visual scan) use `app/utils/secure_http.py:safe_get()` exclusively. This function is the **single canonical security boundary**.

### Guarantees

| Control | Value |
|---|---|
| Allowed schemes | `http`, `https` only |
| Connect timeout | 5 seconds |
| Read timeout | 10 seconds |
| Maximum redirects | 5 hops |
| Redirect revalidation | **Every hop** — SSRF check re-applied to each `Location` header |
| Redirect loop detection | Visited-URL set — loops terminated immediately |
| Response body cap | **5 MB** (streamed via `iter_content`, never `.content` on untrusted URLs) |
| Retry policy | **0 retries** on user-controlled URLs (single attempt only) |
| SSL verification | Enabled (default `requests` behaviour) |
| Credential forwarding | Never — stripped at `validate_url()` |

### Redirect SSRF Attack Coverage

The redirect chain is validated hop-by-hop:

```
https://public.attacker.com  → validate → OK
   ↓ 302 redirect
http://192.168.1.1/admin     → validate → BLOCKED (private IP)
```

This prevents "open redirect to private IP" attacks that bypass single-point URL validation.

---

## 4. DOM Similarity Engine (`dom_similarity.py`)

- **Input**: User-supplied URL
- **Network access**: `safe_get(url)` — applies all policies above
- **HTML parsing**: `BeautifulSoup` with `html.parser` — treats HTML as data
- **JavaScript**: **Never executed** — extracted as text only for keyword matching
- **Response body**: Capped at 5 MB, decoded as UTF-8 with error replacement
- **Failure handling**: Returns `{status: "skipped"}` on any block/error — does **not** convert analysis failures into phishing/safe classifications

---

## 5. Visual Scan Service (`visual_scan_service.py`)

- **Input**: User-supplied URL
- **Validation**: `validate_url()` from `secure_http` applied **before Playwright is invoked**
- **Browser isolation**: Playwright Chromium headless — runs with `--no-sandbox` (container-level isolation recommended for production, deferred to Phase 6)
- **Timeout**: 8,000ms page load, 1.5s render wait
- **Failure handling**: Gracefully returns `{status: "skipped"}` if Playwright is not installed or URL is blocked
- **Screenshot storage**: Never written to disk in main flow — passed as base64 in memory

---

## 6. Detection Core (PROTECTED — DO NOT MODIFY)

The following components are the core phishing detection pipeline. They perform **static analysis only** — no outbound network calls:

| Component | File | Network calls |
|---|---|---|
| URL Feature Extraction | `app/feature_extractors/url_features.py` | None |
| ML Inference (Random Forest) | `app/ml/inference/predictor.py` | None |
| Email Feature Extraction | `app/feature_extractors/email_features.py` | None |
| Risk Calculation | `app/services/scanner_service.py` | Only to trusted internal ML microservice |

The ML microservice call (`localhost:8000`) is a **trusted internal service** — it is exempt from user-controlled URL policies. It uses a 0.3s connect timeout and falls back to the local model if unreachable.

---

## 7. Threat Intelligence Integrations

| Provider | Timeout | Retry | Rate Limit | Caching | Error Handling |
|---|---|---|---|---|---|
| VirusTotal v3 | 10s (configurable `VT_TIMEOUT`) | None — failures cached 5min | Managed via Redis cache key | 24h TTL (success), 5min (failure) | 401/403 → disable key; timeout → return `{status: "timeout"}`; bad schema → return `{status: "error"}` |
| Google Safe Browsing v4 | 5s (configurable `GSB_TIMEOUT`) | None | Managed via Redis cache key | 1h TTL (success), 5min (failure) | 400/401/403 → disable key; timeout → safe failure |

**Response schema validation**: VT responses are now validated with safe `.get()` access — malformed JSON or unexpected schema returns `{status: "error", risk_modifier: 0}` and logs a warning. The scan continues.

**API key exposure**: Keys are only in server-side environment variables. They are never logged, returned in API responses, or included in error messages.

---

## 8. Email Scanning

- **Input size cap**: 50,000 characters (enforced at API boundary in `scanner.py`)
- **Content handling**: Email body is passed as a string to the local ML model — never executed
- **URL extraction**: Not auto-fetched. Extracted URLs are analysed statically via feature extractors.
- **Attachments**: Not supported / not accepted via the current API interface.

---

## 9. Cache Isolation

Redis cache keys are scoped by URL/domain — not by tenant. Cached reputation results (VT, GSB) are appropriate to share across tenants because they represent public threat data, not private scan history.

Private scan history is stored only in the database and is user-scoped via `Scan.user_id` filters.

---

## 10. Failure State Model

Security failures do **not** become false phishing or safe classifications:

| Failure | Result | Score Impact |
|---|---|---|
| URL blocked (SSRF/scheme/port) | HTTP 400 returned to user | N/A — scan not started |
| DNS resolution failure | URL blocked before scan | N/A |
| DOM analysis network error | `{status: "skipped"}` in details | 0 |
| VT timeout | `{status: "timeout"}` in details | 0 (no risk added) |
| GSB bad key | `{status: "skipped"}` in details | 0 |
| Playwright unavailable | `{status: "skipped"}` in details | 0 |

The ML + heuristic classification **always runs** independently of network-analysis results.

---

## 11. Deferred Work (Phase 6+)

| Item | Reason Deferred |
|---|---|
| Container-level network egress isolation for Playwright | Requires Docker/container infra changes — Phase 6 |
| DNS rebinding protection (post-connect IP revalidation) | Requires custom HTTP transport layer — Phase 6 |
| WHOIS / certificate intelligence | Feature expansion, not security hardening — Phase 7+ |
| ML model sandboxing | MLOps scope — Phase 8+ |
