# 33 — Billing, Notifications, Simulation & Cache Services

## PART 1: Billing Service (`services/billing_service.py`)

### What It Is
The billing system integrates Razorpay (an Indian payment gateway) to handle subscription payments for enterprise tier access.

### How It Works
```
Org Owner visits Billing page
    ↓
POST /v1/billing/subscribe  { plan: "enterprise" }
    ↓
billing_service.create_subscription()
    ↓
Razorpay SDK creates subscription → returns razorpay_subscription_id
    ↓
Stored in saas_subscriptions table
    ↓
On successful payment webhook from Razorpay:
    - organization.tier updated to "enterprise"
    - scan_limit_per_day increased
    - enterprise features unlocked
```

### Why Razorpay
- India-focused payment gateway (UPI, Net Banking, Cards)
- This choice confirms the product is built for an Indian market
- Present in `backend requirements.txt` as `razorpay>=1.4.1`

---

## PART 2: Notification Service (`services/notification_service.py`)

### What It Is
Dispatches real-time alerts when threats are detected.

### What It Notifies
- High-risk phishing detection (risk_score > threshold)
- Incident status changes
- ML model retraining completion
- Billing events (subscription renewal, payment failure)

### Delivery Channels
- In-app dashboard notifications
- Email alerts (via SMTP or SendGrid)
- Webhook push to configured URLs

---

## PART 3: Phishing Simulation Service (`services/simulation_service.py`)

### What It Is
Manages controlled phishing simulation campaigns for employee security awareness training.

### How Simulations Work
```
Admin creates Simulation Campaign
    ↓
Selects: target employees, email template, schedule
    ↓
simulation_service sends simulated phishing emails
    ↓
Employee clicks link → redirected to frontend_legacy/training/phished.html
    ↓
Click is recorded: employee_id, timestamp, campaign_id
    ↓
Admin dashboard shows: click rate, fail rate, department breakdown
```

### Why This Exists
Real security training data shows that **human error causes 90%+ of breaches**. Technical detection alone is insufficient. The simulation module converts the detection platform into a comprehensive security training tool — making it far more valuable to enterprise customers.

---

## PART 4: Cache Service (`services/cache_service.py`)

### What It Is
A Redis-based caching layer that sits between the API and expensive external calls.

### What Gets Cached (Verified from intel_manager.py)

| Data | Cache Key Pattern | TTL (Success) | TTL (Failure) |
|---|---|---|---|
| VirusTotal result | `vt:{url_hash}` | Configurable (default ~1hr) | ~5 min |
| Google Safe Browsing result | `gsb:{url_hash}` | Configurable (default ~1hr) | ~5 min |
| Scan results | `scan:{scan_id}` | Minutes | N/A |

### Why Two Different TTLs
- **Success TTL (long):** If VirusTotal says a URL is safe, it will likely stay safe for an hour. No need to re-query.
- **Failure TTL (short):** If VirusTotal times out, retry soon. The API may recover in minutes.

### Graceful Degradation
If Redis is completely unavailable:
- The `cache_service` catches the connection error.
- Returns `None` (cache miss) rather than crashing.
- The API call proceeds directly.
- The scan completes normally, just without caching.

---

## PART 5: SSRF Validator (`utils/ssrf_validator.py` & `utils/secure_http.py`)

Two separate files handle SSRF protection:

### `ssrf_validator.py` — The DNS Resolution Check
Resolves the hostname to an IP address and blocks if it falls within:
- `127.0.0.0/8` — Loopback (localhost)
- `10.0.0.0/8` — Private class A
- `172.16.0.0/12` — Private class B
- `192.168.0.0/16` — Private class C
- `169.254.0.0/16` — AWS/Azure Metadata IP (most critical to block)
- `::1` — IPv6 loopback
- `fc00::/7` — IPv6 unique local

### `secure_http.py` — The Safe HTTP Client
Wraps `requests.get()` with SSRF validation built in:
```python
def safe_get(url, timeout=10):
    # Step 1: Validate URL syntax
    # Step 2: Resolve DNS → get IP
    # Step 3: Check IP against blocklist (raises SSRFBlockedError if private)
    # Step 4: Make HTTP request with the validated IP
    # Step 5: Return response
```

**Custom Exceptions:**
- `UnsafeURLError` — Bad URL syntax or unsupported scheme
- `SSRFBlockedError` — IP resolved to a private/internal address

All detection engines that fetch URLs (`dom_similarity.py`, `js_sandbox.py`, `visual_scan_service.py`) call `safe_get()` instead of `requests.get()` directly.
