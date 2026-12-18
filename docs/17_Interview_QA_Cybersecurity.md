# 17 — Interview Q&A: Cybersecurity

## Q1: What is SSRF and how did you prevent it?
**Answer:** Server-Side Request Forgery is when an attacker tricks your server into making HTTP requests to internal resources. In our case, an attacker could submit `http://169.254.169.254/latest/meta-data/` — the AWS instance metadata endpoint — and our scanner would fetch our own server's credentials. We prevent this in `ssrf_validator.py` and `secure_http.py`. Before making any HTTP request, we resolve the hostname to an IP address and check it against blocked ranges: loopback (127.0.0.0/8), RFC 1918 private addresses (10.x.x.x, 172.16.x.x, 192.168.x.x), and the AWS metadata IP (169.254.0.0/16). We raise `SSRFBlockedError` if the IP is internal. Every detection module calls `safe_get()` instead of `requests.get()` directly.

---

## Q2: How do you store passwords securely?
**Answer:** We use Flask-Bcrypt which implements the bcrypt algorithm. Bcrypt is deliberately slow — it uses a cost factor that makes brute-force attacks computationally expensive. The hash includes a random salt, so two users with the same password get different hashes. We never store plaintext passwords. For Google OAuth users, `password_hash` is NULL because they authenticate through Google's servers — we only store their Google user ID. API keys are also hashed before storage — the full key is shown once at creation and never stored in plaintext.

---

## Q3: How does your ML model protect itself from being tampered with?
**Answer:** When the application starts, `PhishingPredictor.load_model()` reads `ml_registry.json` to get the expected SHA-256 checksum of the model file. It then computes the actual SHA-256 hash of the .pkl file on disk. If they don't match — meaning the model was tampered with after training — it logs an error and refuses to load the model, falling back to heuristic rules instead. Additionally, path traversal is blocked: the resolved absolute path of the model file must start with the expected models directory. This prevents an attacker who can modify ml_registry.json from loading an arbitrary file as a model.

---

## Q4: What security headers does your API return?
**Answer:** Every response from the Flask API includes these headers, added in the `after_request` hook in `__init__.py`: `X-Content-Type-Options: nosniff` prevents MIME-type sniffing attacks. `X-Frame-Options: SAMEORIGIN` prevents clickjacking. `X-XSS-Protection: 1; mode=block` enables browser XSS filtering. In production, `Strict-Transport-Security: max-age=31536000; includeSubDomains` forces HTTPS for one year. Every request also gets a `X-Request-ID` UUID for distributed tracing.

---

## Q5: How do you detect JavaScript obfuscation?
**Answer:** The JS Sandbox in `js_sandbox.py` uses regex pattern matching against the page's JavaScript source. We look for 7 specific patterns: `eval(atob(...))` which decodes base64-encoded malicious code at runtime, `eval(unescape(...))`, `String.fromCharCode()` with mass character codes, hex-encoded strings (sequences of 10+ `\xNN` escapes), `document.write(unescape(...))`, dynamic window property assignment, and large integer arrays used for charCode obfuscation. Each detected pattern adds to the obfuscation score. We also detect anti-debugging tricks — debugger statements, devtools detection loops, and timing-based detection.

---

## Q6: What is credential harvesting and how do you detect it?
**Answer:** Credential harvesting is when a fake login page sends the entered username and password to an attacker's server instead of the real website. Our JS Sandbox intercepts all form POST submissions using Playwright's request interception. When a form submits, we check the target domain against a list of trusted brand domains (paypal.com, microsoft.com, google.com, etc.). If the form submits to a domain that is NOT on the trusted list but the page content resembles one of those brands, we flag it as credential harvesting. For example: a page that looks exactly like PayPal's login but submits your password to `data-collect.xyz` would be caught.

---

## Q7: How does your SIEM integration work?
**Answer:** When a scan returns a risk score above the configured threshold, `siem_service.dispatch()` is called. It constructs a JSON payload containing the URL, risk score, detection evidence, organization ID, and timestamp, then POSTs it to the configured SIEM webhook URL for that organization. Each organization configures its own SIEM endpoint in the `siem_webhooks` table — provider (Splunk, Microsoft Sentinel, IBM QRadar, or generic), URL, and a secret header for authentication. The dispatch is fire-and-forget: if the SIEM is unreachable, it logs the failure but does not affect the scan result or crash the API.

---

## Q8: How do you handle Business Email Compromise detection?
**Answer:** BEC attacks are emails that have no malicious links — they just impersonate a boss or executive asking for wire transfers. Our email scanner uses two approaches. First, `email_header_validator.py` uses `dkimpy` to verify the cryptographic DKIM signature on the email. If the signature is invalid or missing, the email was not sent by the claimed domain's mail server — a strong indicator of spoofing. Second, `email_nlp_analyzer.py` uses DistilBERT zero-shot classification to detect urgency language and tone patterns that match phishing psychology. It also checks for sender display name vs. email address mismatch — `CEO John Smith <evil@attacker.com>` would flag immediately.

---

## Q9: What is your authentication token strategy and why?
**Answer:** We use two tokens: a short-lived access token (15 minutes) for API authentication, and a long-lived refresh token (30 days) for getting new access tokens. The short access token lifetime limits the damage if a token is stolen — it expires in 15 minutes. The refresh token is only sent to the `/api/auth/refresh` endpoint, never to any other endpoint. Flask-JWT-Extended handles token signing using a secret key stored in the environment variable `JWT_SECRET_KEY` — never hardcoded. Gitleaks CI scanning ensures the secret key is never accidentally committed to Git.

---

## Q10: If a hacker submits 10,000 URLs per second to your scanner, what happens?
**Answer:** Three layers of protection activate. First, Flask-Limiter blocks requests exceeding the rate limit for that IP address — backed by Redis so limits persist across all server processes. The limit varies by tier: free users get 10 scans per day, enterprise users get configurable limits. Second, if rate limiting is somehow bypassed, the Semaphore(3) on visual scan tasks ensures at most 3 Playwright browsers open simultaneously — protecting server RAM. Third, the Celery task queue acts as a buffer: tasks queue in Redis rather than crashing the API. In a real DDoS scenario, the queue would grow but the API would remain responsive. A production hardening improvement would be to add a Bloom filter to deduplicate identical URL submissions and return cached results instantly.
