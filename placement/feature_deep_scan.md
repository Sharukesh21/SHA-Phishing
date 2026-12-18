# Feature Technical Specification: Deep Scan (Multi-Engine URL Threat Scanner)

---

### 1. Purpose: What Real-World Problem Does the Feature Solve?
Modern credential phishing campaigns use short-lived bulletproof infrastructure, legitimate cloud hosts (e.g., Firebase, Cloudflare Pages), dynamic JavaScript DOM manipulation, and visual brand impersonation to evade traditional static blocklists (Google Safe Browsing, PhishTank). A simple lexical or domain-age check is blind to JavaScript-rendered login forms and obfuscated redirect chains. 

The **Deep Scan** feature provides multi-layered, real-time threat triage by concurrently evaluating structural URL characteristics, machine learning models, external reputation feeds, DOM markup similarities, headless browser visual brand spoofing, and dynamic JavaScript execution sandboxes within a strict 10-second deadline.

---

### 2. Trigger: What Action Starts It?
Deep Scan is initiated via:
1. **User Action**: An analyst submits a suspicious link via the Command Center (`frontend_legacy/dashboard/index.html`).
2. **REST API Request**: An external service or browser extension submits `POST /api/scan/url`.
3. **Background Job Polling**: If Celery is enabled, the client polls `GET /api/scan/result/<job_id>`.

---

### 3. Input: What Data Enters, and What Validation Happens?
- **Input Data**: JSON object containing:
  ```json
  { "url": "https://secure-login.paypal.com.customer-update.ru/auth" }
  ```
- **Validation Rules (`backend_legacy/app/utils/secure_http.py:validate_url_syntax`)**:
  - String length must be $\le 2048$ characters.
  - Protocol scheme must be strictly `http` or `https`.
  - Rejects embedded user credentials (e.g., `http://admin:pass@host.com`).
  - Blocks invalid characters and embedded null bytes (`\0`).
  - **Deliberate Design Choice**: Does *not* perform upfront DNS resolution at validation time, allowing non-resolving or newly registered attack URLs to undergo lexical extraction and heuristic scoring without dropping the request.

---

### 4. Code Location: Which Files, Classes, Functions, and Components Implement It?
- **API Ingress**: `backend_legacy/app/api/scanner.py` $\rightarrow$ `scan_url()`, `get_scan_result()`
- **Orchestration Service**: `backend_legacy/app/services/scanner_service.py` $\rightarrow$ `ScannerService.scan_url()`
- **Async Task Worker**: `backend_legacy/app/tasks/scan_tasks.py` $\rightarrow$ `scan_url_task`
- **Lexical Extraction**: `backend_legacy/app/feature_extractors/url_features.py` $\rightarrow$ `URLFeatureExtractor.extract_features()`
- **ML Inference**: `backend_legacy/app/ml/inference/predictor.py` $\rightarrow$ `PhishingPredictor.predict_url()`
- **Threat Intelligence**: `backend_legacy/app/threat_intelligence/intel_manager.py` $\rightarrow$ `ThreatIntelManager.gather_intelligence()`
- **DOM Similarity**: `backend_legacy/app/similarity_engine/dom_similarity.py` $\rightarrow$ `SimilarityEngine.analyze_dom()`
- **Visual Spoofing**: `backend_legacy/app/services/visual_scan_service.py` $\rightarrow$ `VisualScanService.analyze()`
- **JS Dynamic Sandbox**: `backend_legacy/app/sandbox/js_sandbox.py` $\rightarrow$ `JSSandbox.analyze()`
- **Explainable AI (XAI)**: `backend_legacy/app/utils/explainability.py` $\rightarrow$ `build_url_explanation()`
- **Frontend Controller**: `frontend_legacy/assets/js/dashboard.js` $\rightarrow$ `scanBtn.addEventListener('click', ...)`

---

### 5. Execution Flow: Which Function Calls Which Other Function, in What Order?

```mermaid
sequenceDiagram
    autonumber
    participant UI as dashboard.js
    participant API as scanner.py:scan_url()
    participant Service as ScannerService.scan_url()
    participant TPool as ThreadPoolExecutor(max_workers=5)
    participant ML as predictor.py:predict_url()
    participant Intel as intel_manager.py
    participant Sim as dom_similarity.py
    participant Visual as visual_scan_service.py
    participant JS as js_sandbox.py
    participant XAI as explainability.py
    participant DB as SQLAlchemy (scans table)

    UI->>API: POST /api/scan/url
    API->>API: validate_url_syntax(url)
    alt Celery Available
        API->>Service: scan_url_task.delay(url)
        API-->>UI: 202 Accepted { "job_id": "..." }
    else Sync Execution
        API->>Service: ScannerService.scan_url(url, user_id)
    end

    Service->>TPool: Launches 5 parallel futures
    par Parallel Sub-Tasks (Wall-clock cap: 10s)
        TPool->>ML: run_ml() -> _call_ml_service() or _predict_url_local()
        TPool->>Intel: run_intel() -> VirusTotal + Google Safe Browsing
        TPool->>Sim: run_sim() -> BeautifulSoup DOM inspection
        TPool->>Visual: run_visual() -> Playwright screenshot comparison
        TPool->>JS: run_js_sandbox() -> Headless script AST & behavior analysis
    end

    TPool-->>Service: as_completed() yields results within timeouts
    Service->>Service: Aggregate raw scores with formula min(..., 100.0)
    Service->>XAI: build_url_explanation(...)
    Service->>DB: Scan record persisted with details JSON
    Service-->>API: Returns scan result dictionary
    API-->>UI: HTTP 200 OK / Completed payload
```

---

### 6. Algorithm: What Exact Rule, Formula, Model, or Business Logic Is Used?

1. **Random Forest Probability**:
   $$P(\text{Phishing}) = \frac{1}{T}\sum_{t=1}^{T} P_t(\text{Phishing} \mid \mathbf{x})$$
   Evaluated over $T=100$ trees across 21 lexical features.
2. **Combined Multi-Engine Risk Score**:
   $$\text{Risk Score} = \min\left( \text{ML\_Score} + \text{Intel\_Modifier} + \text{Sim\_Penalty} + \text{Visual\_Penalty} + \text{JS\_Penalty},\; 100.0 \right)$$
   - $\text{ML\_Score} \in [0, 100]$: Probabilistic ML model or rule-based fallback heuristic.
   - $\text{Intel\_Modifier} \in [0, 50]$: $+10$ per malicious engine flag (VirusTotal) or $+50$ (Google Safe Browsing).
   - $\text{Sim\_Penalty} \in [0, 40]$: Assigned if DOM form input names and title similarity ratio exceed $60\%$.
   - $\text{Visual\_Penalty} \in \{0, 35\}$: $+35$ if visual interface matches target brand on an untrusted domain.
   - $\text{JS\_Penalty} \in [0, 40]$: Assigned for credential harvesting, anti-debugging loops, or `eval(atob())`.
3. **Classification Decision Boundaries**:
   - $\text{Score} > 75 \implies \mathbf{phishing}$
   - $40 < \text{Score} \le 75 \implies \mathbf{suspicious}$
   - $\text{Score} \le 40 \implies \mathbf{safe}$

---

### 7. Data Flow: What Is Read from and Written to the Database or Other Services?
- **Reads**:
  - `threat_intel_cache`: Reads cached reputation results (24h TTL) to prevent repeated VirusTotal API calls.
  - `users`: Reads requesting user ID and organization ID to enforce tenancy and rate limits.
  - `ml_registry.json`: Reads model checksum, feature names, and metadata on boot.
- **External Calls**:
  - `https://www.virustotal.com/api/v3/urls/{id}` (Read-only, 5s timeout)
  - `https://safebrowsing.googleapis.com/v4/threatMatches:find` (Read-only, 3s timeout)
  - Target URL HTTP fetch via `safe_get()` and Playwright Chromium headless instance.
- **Writes**:
  - Inserts into `scans` table: target URL, risk score, classification status, execution durations, and full structured JSON details.
  - Inserts into `incidents` table: automatically created if status is `phishing` or `suspicious`.

---

### 8. API Contract: What Request and Response Are Exchanged?
- **Endpoint**: `POST /api/scan/url`
- **Request Headers**:
  - `Content-Type: application/json`
  - `Authorization: Bearer <JWT>` (optional for public demo)
- **Request Body**:
  ```json
  { "url": "https://account-verify-apple.com/login" }
  ```
- **Responses**:
  - `200 OK` (Synchronous result):
    ```json
    {
      "message": "URL Scan complete",
      "scan_id": 84,
      "result": {
        "risk_score": 88.5,
        "status": "phishing",
        "confidence": 96.5,
        "threat_category": "brand_impersonation",
        "ml_source": "local_model",
        "model_version": "rf-url-v1.0",
        "explanation": {
          "evidence": [
            {
              "category": "BRAND_IMPERSONATION",
              "signal": "visual_spoofing",
              "description": "Visual spoofing detected: interface closely matches apple.",
              "severity": "HIGH",
              "source": "visual_scan"
            }
          ]
        }
      }
    }
    ```
  - `202 Accepted` (Async mode with Celery): `{"job_id": "7b8e1a2f-..."}`
  - `400 Bad Request`: `{"error": "Invalid URL", "detail": "Invalid scheme"}`
  - `429 Too Many Requests`: Exceeded daily scan limit.

---

### 9. Security: How Does It Handle Untrusted Inputs, Permissions, and Sensitive Information?
- **SSRF Protection (`app/utils/secure_http.py`)**: `safe_get()` resolves destination IPs before opening socket connections. It blocks loopback (`127.0.0.1`), RFC 1918 private subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local IPs, and cloud metadata addresses (`169.254.169.254`).
- **Sandboxed Execution**: Headless Playwright runs in ephemeral, isolated browser contexts with cookies disabled and permissions set to deny.
- **Tenancy Boundary**: Scan details are scoped strictly to the scanning user's `organization_id`. Analysts cannot access scans belonging to rival organizations.

---

### 10. Failure Cases: What Happens with Invalid Input, Outage, Timeout, or Unexpected Result?
- **External API Outage (VirusTotal down)**: Threat intel catch block returns `{"total_risk_modifier": 0}` and logs a warning. Scan proceeds without penalty.
- **Playwright Hang / Heavy JS Execution**: `TASK_TIMEOUTS['visual']` and `GLOBAL_DEADLINE` (10s) kill the waiting future via `TimeoutError`. The response returns partial results immediately.
- **Executor Teardown**: `executor.shutdown(wait=False)` prevents zombie browser threads from stalling Gunicorn workers.
- **Database Outage**: Caught by Flask's global error handler, rolling back the session and returning `500 Internal Server Error` with a structured JSON message (no stack traces).

---

### 11. Testing: How Did You Verify Correct, Incorrect, Boundary, and Malicious Cases?
- **Unit Testing**: Verified `URLFeatureExtractor` against 50+ known benign and phishing strings.
- **Boundary Testing**: Submitted URLs with 2048 characters, 15 subdomains, and unicode domain names.
- **Negative Testing**: Tested invalid schemes (`ftp://`, `gopher://`, `javascript:`), verifying 400 Bad Request responses.
- **Malicious SSRF Case**: Submitted `http://169.254.169.254/latest/meta-data/` to verify pre-request connection abort.
- **Automated Suite**: `tests/test_api.py::TestScanner::test_scan_url_valid_request`.

---

### 12. Trade-offs: Why Implemented This Way, What Alternatives Exist, and What to Improve?
- **Trade-off Chosen**: Used a 10-second bounded ThreadPoolExecutor on CPU rather than heavy deep neural networks.
- **Alternative Rejected**: Using a BERT transformer model on raw URL character sequences was rejected because it required GPU memory and added 200ms+ inference latency without improving accuracy over a 21-feature Random Forest.
- **Planned Improvement**: Deploy a lightweight Siamese CNN to perform visual cosine image similarity matching on screenshots against authentic SVG logo vectors.
