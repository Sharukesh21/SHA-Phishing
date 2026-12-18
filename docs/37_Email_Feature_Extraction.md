# 37 — Email NLP & Feature Extraction Deep Dive

## Source: `backend_legacy/app/feature_extractors/email_features.py`

## Overview
While URLs use a Random Forest model, Emails are processed by extracting text-based features and combining them with DistilBERT NLP zero-shot classification. This document covers the exact feature extraction logic used for emails, verified from source code.

---

## EML Parsing Architecture
The extractor handles raw `.eml` files (the standard format for saved emails).
1. Uses Python's native `email` library with `policy.default` to parse the headers and body.
2. If the email is `multipart` (contains text and HTML), it walks through the parts.
3. For HTML parts, it uses `BeautifulSoup` to strip tags and extract pure text.
4. If parsing fails, it falls back to treating the input as raw plaintext.

---

## The 5 Feature Categories Extracted

### 1. Basic Stats
| Feature | What It Measures |
|---|---|
| `body_length` | Total character count of the email body |
| `subject_length` | Total character count of the subject line |

### 2. Urgency and Manipulation
Phishing relies on creating panic. The extractor counts occurrences of specific psychological triggers:
- **Keywords:** `urgent`, `immediate`, `action required`, `suspended`, `verify`, `update`, `password`, `alert`, `unauthorized`
- **Output:** `urgency_keyword_count` (integer)

### 3. Financial / Credential Requests
Business Email Compromise (BEC) scams often ask for money without using malicious links.
- **Keywords:** `invoice`, `payment`, `transfer`, `bank`, `account`, `billing`
- **Output:** `financial_keyword_count` (integer)

### 4. Link Analysis
Even though the ML model analyzes URLs separately, the email extractor looks at link patterns within the text:
- **`link_count`**: Total number of HTTP/HTTPS URLs found in the body via regex.
- **`has_ip_link`**: Binary flag (1/0) if any embedded link uses a raw IP address instead of a domain name.

### 5. Sender Mismatch (Crucial Feature)
This feature catches display-name spoofing (e.g., the email says it's from "PayPal Support" but the actual email address is "hacker99@gmail.com").
- Extracts the display name and the actual email address from the `From:` header.
- Checks against a list of known targeted brands (`paypal`, `apple`, `amazon`, `microsoft`).
- **Trigger:** If the brand name appears in the display name, but NOT in the actual email domain, `suspicious_sender` is set to 1.

---

## Integration with the Predictor
As verified in `predictor.py`, the email risk score is calculated via heuristics on these exact features (since no .pkl model exists for emails):
- `has_suspicious_links` (+40 risk)
- `urgent_language` (+30 risk)
- `sender_mismatch` (+40 risk)

This ensures that even highly sophisticated BEC scams (e.g., an invoice fraud email with no links at all) can be flagged purely based on the combination of financial keywords and sender mismatch.
