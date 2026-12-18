# 26 — URL Feature Extraction Engine (Complete)

## Overview
This document covers the exact 20+ features extracted from every URL before it is fed to the Machine Learning model. Verified directly from `backend_legacy/app/feature_extractors/url_features.py`.

---

## What is Feature Extraction?

Before the ML model can classify a URL as phishing or safe, it must convert the raw string (e.g., `http://paypal-secure-login.xyz/account`) into a table of numbers that the algorithm can mathematically process.

**The Analogy:** Imagine a doctor diagnosing a patient. The doctor doesn't just look at the patient and guess. They measure: blood pressure, temperature, heart rate, blood sugar. Each measurement is a **feature**. The ML model is the doctor's brain that looks at all these numbers together and makes a diagnosis.

---

## The Complete Feature List (Verified from Source)

### Group 1: Length & Basic Structure
| Feature | What It Measures | Why It Matters |
|---|---|---|
| `url_length` | Total character count of the URL | Phishing URLs are often artificially long to hide the real domain |
| `domain_length` | Length of just the domain name | Short, random domain names are suspicious |
| `path_length` | Length of the URL path after the domain | Long paths can hide redirect targets |
| `query_length` | Length of query string parameters | Excessive query params can obfuscate malicious payloads |

### Group 2: Character Counts
| Feature | What It Measures | Why It Matters |
|---|---|---|
| `count_dots` | Number of `.` in the URL | More dots = more subdomains = often suspicious |
| `count_hyphens` | Number of `-` characters | `paypal-secure-login.com` uses hyphens to impersonate brands |
| `count_at` | Number of `@` symbols | `http://user@paypal.com` — the `@` makes browser go to `paypal.com` but display `user` as the host |
| `count_question` | Number of `?` | Multiple question marks indicate URL manipulation |
| `count_and` | Number of `&` | High count = complex query string = possible redirect chaining |
| `count_equal` | Number of `=` | Parameters are used to pass target URLs in redirects |
| `count_underscore` | Number of `_` | Underscores in domains are rare in legitimate sites |
| `count_percent` | Number of `%` | URL encoding (`%20`, `%2F`) used to obfuscate keywords |
| `count_slashes` | Number of `/` | Excessive slashes can indicate path traversal or obfuscation |

### Group 3: Protocol & Subdomains
| Feature | What It Measures | Why It Matters |
|---|---|---|
| `is_https` | 1 if HTTPS, 0 if HTTP | HTTP is unencrypted and less trustworthy |
| `num_subdomains` | Count of subdomain levels | `secure.login.verify.paypal.fake.com` — many subdomains are suspicious |

### Group 4: Suspicious Patterns
| Feature | What It Measures | Why It Matters |
|---|---|---|
| `has_ip` | 1 if hostname is raw IP address | Legitimate brands use domain names, never raw IPs like `http://192.168.1.1/login` |
| `is_shortened` | 1 if URL uses a shortener (bit.ly, t.co) | Shorteners hide the real destination |

### Group 5: Brand Impersonation & Typosquatting
| Feature | What It Measures | Why It Matters |
|---|---|---|
| `brand_impersonation` | 1 if URL contains a brand name NOT as the actual domain | `paypal` appearing in `paypal-secure.fake.com` triggers this |
| `closest_brand_distance` | How similar the domain is to known brands (0.0 = identical) | Catches typosquatting: `paypol.com`, `gooogle.com` |
| `suspicious_words_count` | Count of words like `login`, `secure`, `verify`, `update`, `otp` | Phishing pages always use these words to create urgency |

---

## Target Brands Monitored
The system monitors for impersonation of:
`paypal`, `apple`, `google`, `microsoft`, `facebook`, `amazon`, `netflix`, `bank`

## Suspicious Keywords Detected
`login`, `secure`, `verify`, `update`, `banking`, `account`, `confirm`, `password`, `otp`, `wallet`, `signin`, `webscr`

---

## How Features Feed into ML

```
Raw URL String
    ↓
URLFeatureExtractor.extract_features(url)
    ↓
Dictionary of 20+ numeric features
    ↓
NumPy array conversion
    ↓
Random Forest / Gradient Boosting Voting Classifier
    ↓
Probability Score (0.0 to 1.0)
    ↓
Risk Score (multiplied to 0-100)
```

---

## Interview Answer
> *"Before the ML model can classify a URL, we use `URLFeatureExtractor` to extract 20+ mathematical features from the raw string — things like the number of dots, hyphens, suspicious keywords, whether it uses an IP address instead of a domain, and how similar the domain is to known brands like PayPal or Google. The ML model then uses these numbers to calculate a phishing probability."*
