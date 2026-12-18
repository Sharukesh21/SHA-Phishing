# 28 — DOM Similarity Engine & Explainability System

## PART 1: DOM Similarity Engine
### Source: `backend_legacy/app/similarity_engine/dom_similarity.py`

---

## What Is DOM Similarity?

DOM = Document Object Model (the structure of a webpage).

A phishing attack frequently works by making a fake page look IDENTICAL to a real brand page (PayPal, Microsoft login). The ML model checks URL text. But what if the URL text looks completely innocent (e.g., `secure-account-12345.com`)? The ML will say "safe". The DOM Similarity engine fetches the actual page and checks if it LOOKS like a known brand.

---

## How It Works (3 Scoring Signals)

The `SimilarityEngine.analyze_dom(url)` method fetches the page and checks against known brand templates using 3 signals:

### Signal 1: Title Similarity (40 points max)
Uses Python's `difflib.SequenceMatcher` to compare the page title against known brand titles.
- `"Sign in to your Microsoft account"` vs template `"sign in to your microsoft account"` → ratio > 0.8 → +40 points

### Signal 2: Input Field Names (30 points max)
Extracts all `<input name="...">` fields from the HTML. Matches against known login form field names.
- PayPal template: `["login_email", "login_password"]`
- Microsoft template: `["loginfmt", "passwd"]`
- Each matched field contributes proportionally to +30 points.

### Signal 3: Keyword Presence (30 points max)
Scans full page text for brand-specific keywords.
- Microsoft keywords: `["microsoft", "office 365", "outlook"]`
- Each matched keyword contributes proportionally to +30 points.

### Final Score
`Total = Signal1 + Signal2 + Signal3` (0–100)
- Score > 50 → `suspected_brand` is reported as part of scan results.

---

## Currently Monitored Brands
- **PayPal:** title patterns, `login_email`/`login_password` inputs, keywords
- **Microsoft:** title patterns, `loginfmt`/`passwd` inputs, keywords

---

## Security Note
The HTML is treated as hostile text throughout. It is parsed by BeautifulSoup as **data only** — never executed. This prevents Cross-Site Scripting (XSS) attacks from malicious pages infecting our scanning server.

---

## PART 2: Explainability System
### Source: `backend_legacy/app/utils/explainability.py`

---

## What Is Explainability?

The system doesn't just say "PHISHING". It tells the user exactly WHY.

This converts the raw numerical output of the ML model and detection engines into a human-readable evidence list that appears on the dashboard.

---

## How It Works

Two functions exist:
- `build_url_explanation(status, risk_score, ml_result, features, intel_result)`
- `build_email_explanation(status, risk_score, ml_result, features)`

Each builds an `evidence` list of structured objects, one per detected signal:

```json
{
  "category": "URL_STRUCTURE",
  "signal": "ip_hostname",
  "description": "The URL uses an IP address instead of a conventional domain name.",
  "severity": "HIGH",
  "source": "feature_extractor"
}
```

---

## Evidence Categories (Verified from Source)

### For URLs:
| Signal | Condition | Severity |
|---|---|---|
| `high_model_risk` | ML risk score > 75 | HIGH |
| `medium_model_risk` | ML risk score > 35 | MEDIUM |
| `virustotal_flagged` | VT returns a threat | HIGH |
| `gsb_flagged` | Google Safe Browsing matches | HIGH |
| `ip_hostname` | URL uses raw IP address | HIGH |
| `suspicious_words` | Suspicious keywords found in URL | MEDIUM |
| `unencrypted_http` | Uses HTTP not HTTPS | LOW |
| `excessive_length` | URL length > 75 chars | LOW |
| `no_threat_found` | All checks passed | INFO |

### For Emails:
| Signal | Condition | Severity |
|---|---|---|
| `high_model_risk` | Email risk score > 75 | HIGH |
| `medium_model_risk` | Email risk score > 35 | MEDIUM |
| `suspicious_links` | Email contains suspicious links | HIGH |
| `urgent_language` | Email uses urgency/threat language | MEDIUM |
| `sender_mismatch` | Display name ≠ actual sender address | HIGH |
| `no_threat_found` | All checks passed | INFO |

---

## Interview Answer
> *"After scanning, the Explainability module converts raw ML scores and feature flags into a human-readable evidence list. For example, if a URL scores high risk because it uses an IP address instead of a domain AND contains the word 'paypal' in a subdomain, the dashboard shows two separate evidence cards — one for `ip_hostname` and one for `brand_impersonation` — each with a severity level and plain-English description. This makes the system transparent and auditable by non-technical users."*
