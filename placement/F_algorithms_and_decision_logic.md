# F. Algorithms and Decision Logic — Threat Detection & Heuristics

---

## 1. Exact Algorithms and Detection Architectures

SHA utilizes a **hybrid defense-in-depth scoring pipeline** that blends statistical machine learning with deterministic threat rules:

```
[ Raw Target Input (URL or Email) ]
                  │
                  ▼
┌────────────────────────────────────────────────────────┐
│               Concurrent Feature Extraction            │
├──────────────────────────┬─────────────────────────────┤
│ 1. 21 Lexical Features   │ 4. Headless Playwright AST  │
│ 2. VirusTotal/GSB Hashes │ 5. DOM Levenshtein Ratios   │
│ 3. Cryptographic Headers │ 6. 50+ NLP Urgency Regexes  │
└──────────────────────────┴─────────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────────────────┐
│             Probabilistic Classification               │
│      RandomForestClassifier.predict_proba(X)[0][1]     │
└────────────────────────────────────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────────────────┐
│           Deterministic Multi-Engine Scoring           │
│   Final Score = ML_Score + Intel + Sim + Visual + JS   │
└────────────────────────────────────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────────────────┐
│             Explainable AI Decision Boundary           │
│  [0 - 40]: SAFE  |  (40 - 75]: SUSPICIOUS  |  >75: PHISH │
└────────────────────────────────────────────────────────┘
```

---

## 2. Inputs, Extracted Features, and Transformations

### URL Lexical Feature Vector (21 Dimensional Tabular Features)

Extracted in `backend_legacy/app/feature_extractors/url_features.py`:

| Index | Feature Name | Type | Extraction Technique / Logic |
| :---: | :--- | :---: | :--- |
| 1 | `url_length` | Integer | Total character count of the full string. Phishing URLs average 70–120+ chars. |
| 2 | `domain_length` | Integer | Length of the registered second-level domain. |
| 3 | `path_length` | Integer | Character length of the URI path component. |
| 4 | `query_length` | Integer | Length of the query parameter string (`?param=val`). |
| 5 | `count_dots` | Integer | `url.count('.')` — Phishers nest domains (`login.paypal.com.attacker.com`). |
| 6 | `count_hyphens` | Integer | `url.count('-')` — Legitimate domains rarely use $>2$ hyphens. |
| 7 | `count_at` | Integer | `url.count('@')` — Browser syntax trick to mask actual destination IP. |
| 8 | `count_question` | Integer | `url.count('?')` |
| 9 | `count_and` | Integer | `url.count('&')` |
| 10 | `count_equal` | Integer | `url.count('=')` |
| 11 | `count_underscore`| Integer | `url.count('_')` |
| 12 | `count_percent` | Integer | `url.count('%')` — Indicator of URL hexadecimal character encoding obfuscation. |
| 13 | `count_slashes` | Integer | `url.count('/')` — Deep directory traversal indicator. |
| 14 | `is_https` | Binary (0/1)| 1 if scheme == `'https'`, 0 otherwise. |
| 15 | `num_subdomains` | Integer | Length of parsed subdomain parts: `subdomain.split('.')`. |
| 16 | `has_ip` | Binary (0/1)| Regex match against standard IPv4 dotted-quad pattern. |
| 17 | `is_shortened` | Binary (0/1)| Domain matches known URL shorteners (`bit.ly`, `tinyurl.com`, `t.co`). |
| 18 | `brand_impersonation` | Binary (0/1)| Target brand substring appears in URL while domain is **not** that brand. |
| 19 | `closest_brand_distance`| Float [0, 1] | Minimum Levenshtein distance ratio between domain and top 8 target brands. |
| 20 | `suspicious_words_count`| Integer | Count of matched security keywords: `login`, `secure`, `verify`, `banking`, `otp`. |
| 21 | `domain_token_entropy` | Float | Shannon entropy measuring character randomness (detects DGA domains). |

---

## 3. Thresholds, Weights, and Scoring Calculations

### Final Combined Score Formulation (`scanner_service.py`)
$$\text{Risk Score} = \min\left( \text{ML\_Risk} + \text{Intel\_Modifier} + \text{Sim\_Penalty} + \text{Visual\_Penalty} + \text{JS\_Penalty},\; 100.0 \right)$$

Where:
- **$\text{ML\_Risk}$** $\in [0, 100]$: Probabilistic score from the Random Forest model ($P(\text{Phishing}) \times 100$) or calibrated fallback heuristic.
- **$\text{Intel\_Modifier}$** $\in [0, 50]$:
  - VirusTotal: $+10$ points per malicious engine detection up to $+40$.
  - Google Safe Browsing: $+50$ points if listed on Google's malware/social engineering index.
- **$\text{Sim\_Penalty}$** $\in [0, 40]$:
  - Assigned if DOM structure matches target brand login forms ($>60\%$ similarity ratio).
- **$\text{Visual\_Penalty}$** $\in [0, 35]$:
  - $+35$ if Playwright screenshot matches a protected corporate brand while running on an unapproved domain.
- **$\text{JS\_Penalty}$** $\in [0, 40]$:
  - Dynamic sandbox points for credential harvesting, anti-debugging loops, or obfuscated `eval(atob())` scripts.

### Calibrated Heuristic Engine (`predictor.py`)
If ML dependencies or `.pkl` files are corrupted, the system falls back to a deterministic rules engine calibrated against empirical dataset distributions:
```python
risk = 5.0
if features.get('has_ip') == 1:                         risk += 55.0
if features.get('count_hyphens', 0) > 3:                risk += 25.0
if features.get('brand_impersonation') == 1:            risk += 35.0
if features.get('suspicious_words_count', 0) > 2:       risk += 20.0
if features.get('is_shortened') == 1:                   risk += 15.0
if features.get('closest_brand_distance', 1.0) < 0.25:  risk += 20.0
if features.get('url_length', 0) > 100:                 risk += 10.0
if features.get('num_subdomains', 0) > 2:               risk += 10.0
return min(risk, 100.0)
```

---

## 4. Why Each Feature Affects the Result

- **`has_ip` (+55)**: Legitimate organizations host public identity portals behind registered domain names with valid TLS certificates. Direct IP URLs in email links are almost exclusively rogue command-and-control servers or short-lived phishing landing pages.
- **`brand_impersonation` (+35)**: If the string `paypal` appears in `paypal.com.customer-update.ru`, but the registered second-level domain is `customer-update.ru`, this is a textbook typosquatting/subdomain deception attack.
- **`closest_brand_distance` (+20)**: Calculates Levenshtein similarity ($1 - \text{ratio}$). A domain like `micros0ft.com` has a distance $< 0.15$ to `microsoft.com`—a definitive indicator of homograph or typo-squatting lures.
- **`count_dots` & `num_subdomains` (+10 to +20)**: Attackers prepend multiple subdomains to mimic legitimate SSL hostnames on free web hosts (e.g., `login.microsoft.com.verify.azurewebsites.net`).

---

## 5. How Borderline Cases Are Handled

- **The `suspicious` Buffer Zone (40.1 to 75.0)**:
  - Rather than making a binary forced choice between Safe and Malicious, SHA routes all borderline scores to `suspicious`.
  - In the browser extension, `suspicious` displays a yellow warning advisory asking the user to confirm before proceeding, rather than performing an outright hard block.
  - In the enterprise incident queue, `suspicious` scans generate Medium-priority tickets requiring analyst verification before domain blacklisting.

---

## 6. False Positives and False Negatives

| Scenario | Risk Type | Real-World Example | Mitigation / Safeguard Built In |
| :--- | :---: | :--- | :--- |
| Complex enterprise marketing or tracking URLs (e.g., SendGrid, HubSpot, Marketo links). | **False Positive** | `https://em.company.com/ls/click?upn=...` (high entropy, many hyphens/slashes). | Built-in brand allowlist (`trusted_brands.json`) skips brand penalties if the domain is a known legitimate service; user-level custom allowlist in preferences. |
| Newly created domain mimicking a brand with clean VirusTotal reputation. | **False Negative** | Attacker registers `office365-secure-portal.xyz` 1 hour ago; VT has 0 detections. | DOM similarity and lexical heuristics trigger brand impersonation penalties ($+35$ and $+40$), driving score $>75$ even with 0 VT detections. |

---

## 7. Time and Space Complexity

- **URL Feature Extraction**: $O(N)$ where $N$ is the character length of the URL ($N \le 2048$). Extraction completes in **$< 0.5\text{ ms}$**.
- **Random Forest Inference**: $O(T \times D)$ where $T$ is the number of decision trees ($T = 100$) and $D$ is the maximum tree depth ($D \approx 15$). Inference executes in **$< 2\text{ ms}$** in memory.
- **Space Complexity**: Memory footprint for the active model artifact (`rf_url_model.pkl`) is **$\approx 3.1\text{ MB}$**, loaded once into memory upon server startup as a singleton.

---

## 8. Alternative Algorithms and Trade-Offs

1. **Random Forest vs Deep Learning (LSTM / Transformers / Char-BERT)**:
   - *Deep Learning*: High parameter count (100M+ weights), requires GPU acceleration, 100ms+ inference latency, prone to adversarial character perturbation.
   - *Random Forest (Selected)*: Extremely fast ($<2\text{ms}$ on CPU), deterministic tree paths, mathematically auditable, and resilient to overfitting via bagging and random feature selection.
2. **Dynamic Playwright Scrape vs Static BeautifulSoup**:
   - *BeautifulSoup*: $100\times$ faster (100ms vs 4000ms), but blind to JavaScript single-page apps (React/Vue phishing pages).
   - *Hybrid Approach (Selected)*: Static BeautifulSoup runs concurrently with dynamic Playwright execution with a hard 8s timeout, delivering speed while retaining deep dynamic coverage.
