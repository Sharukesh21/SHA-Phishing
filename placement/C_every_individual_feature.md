# C. Every Individual Feature — Deep Technical Specification

---

## Feature 1: Real-Time URL Lexical & Machine Learning Scanner

### 1. Feature Purpose and User Workflow
- **Purpose**: Enables analysts or automated agents to evaluate any suspicious web address for phishing risk using structural characteristics and machine learning.
- **Workflow**:
  1. User pastes a target URL into the Command Center input box (or the Chrome extension intercepts a page visit).
  2. The frontend triggers `POST /api/scan/url`.
  3. If Celery is running, an async `job_id` is returned immediately while the UI displays an animated laser scanner.
  4. The client polls `GET /api/scan/result/<job_id>`.
  5. The result renders an animated risk gauge (0–100), classification badge (`safe`, `suspicious`, `phishing`), and structured explainability cards.

### 2. Input, Validation, and Output
- **Input**: JSON payload: `{"url": "https://secure-login-apple.com.badsite.ru/login"}`
- **Validation**:
  - `validate_url_syntax()` verifies the scheme is `http` or `https`, enforces a 2048-character limit, checks port numbers, and blocks malformed characters.
  - Does **not** perform upfront DNS resolution, allowing dead or newly registered phishing links to be inspected lexically.
- **Output**: JSON payload:
  ```json
  {
    "scan_id": 142,
    "result": {
      "risk_score": 92.5,
      "status": "phishing",
      "confidence": 97.75,
      "threat_category": "credential_phishing",
      "ml_source": "local_model",
      "model_version": "rf-url-v1.0",
      "explanation": { "evidence": [...] }
    }
  }
  ```

### 3. Step-by-Step Internal Logic
1. Request arrives at `scanner.py:scan_url()`.
2. URL syntax validated via `app/utils/secure_http.py`.
3. If `_celery_available()` is True, dispatches `scan_url_task.delay()` to Redis; otherwise routes directly to `ScannerService.scan_url()`.
4. `ScannerService` initializes a `ThreadPoolExecutor(max_workers=5)` with a **10-second global deadline**.
5. Concurrently dispatches:
   - `run_ml`: Queries FastAPI microservice; falls back to `_predict_url_local()`.
   - `run_intel`: Queries VirusTotal and Google Safe Browsing via `ThreatIntelManager`.
   - `run_sim`: Evaluates HTML title and input names against brand fingerprints.
   - `run_visual`: Playwright screenshot analysis.
   - `run_js_sandbox`: Dynamic JavaScript runtime analysis.
6. Gathers completed futures using `concurrent.futures.as_completed()`.
7. Combines raw risk scores:
   $$\text{Final Risk} = \min(\text{ML Risk} + \text{Intel Modifier} + \text{Sim Penalty} + \text{Visual Penalty} + \text{JS Penalty}, 100.0)$$
8. Maps numerical score to status:
   - $\text{Risk} > 75 \rightarrow \mathbf{phishing}$
   - $40 < \text{Risk} \le 75 \rightarrow \mathbf{suspicious}$
   - $\text{Risk} \le 40 \rightarrow \mathbf{safe}$
9. Invokes `build_url_explanation()` to construct the XAI evidence list.
10. Persists record to the `scans` table and triggers incident/SIEM actions if suspicious or phishing.

### 4. Exact Source Files and Important Functions
- `backend_legacy/app/api/scanner.py`: `scan_url()`, `get_scan_result()`
- `backend_legacy/app/services/scanner_service.py`: `ScannerService.scan_url()`, `_predict_url_local()`
- `backend_legacy/app/feature_extractors/url_features.py`: `URLFeatureExtractor.extract_features()`
- `backend_legacy/app/ml/inference/predictor.py`: `PhishingPredictor.predict_url()`

### 5. Algorithms, Business Rules, and Calculations
- **Feature Extraction**: Extracts 21 lexical signals including domain length, path depth, subdomain count, presence of IP address as host (`re.match(IP_PATTERN)`), brand distance calculation using `difflib.SequenceMatcher.ratio()`, and counts of `@`, `-`, `?`, `=`, `_`, `%`.
- **Inference**: Random Forest probability: $P(\text{Phishing}) \times 100$.

### 6. API Endpoints Used
- `POST /api/scan/url`
- `GET /api/scan/result/<job_id>`

### 7. Database Tables and Relationships
- Table: `scans` (`id`, `user_id`, `organization_id`, `target`, `scan_type`, `risk_score`, `status`, `details`, `created_at`).
- Foreign key: `scans.user_id -> users.id`, `scans.organization_id -> organizations.id`.

### 8. Error Handling, Edge Cases, and Dependencies
- **Edge Case**: Malformed or unresolvable URLs $\rightarrow$ Feature extractor relies on string parsing; does not crash if network resolution fails.
- **Edge Case**: FastAPI service offline $\rightarrow$ Instantly falls back to local Scikit-Learn `.pkl` file within 300ms.
- **Edge Case**: `.pkl` missing or hash mismatch $\rightarrow$ Falls back to rule-based heuristic with 0 downtime.

### 9. Security Controls and Performance
- **SSRF Prevention**: `secure_http.py` forbids private IP ranges (127.0.0.1, 10.0.0.0/8, 169.254.169.254) from being fetched by backend threads.
- **Performance**: Wall-clock response capped at 10 seconds via executor deadline; local ML inference executes in $\le 2$ milliseconds.

### 10. Tests and Evidence
- Verified by `tests/test_api.py::TestScanner::test_scan_url_valid_request` and `test_scan_url_invalid_scheme`.

---

## Feature 2: Deep Email & RFC822 EML Cryptographic Validator

### 1. Feature Purpose and User Workflow
- **Purpose**: Authenticates the sender identity of incoming emails using cryptographic DNS standards (SPF, DKIM, DMARC) and flags spoofed emails.
- **Workflow**:
  1. User uploads a raw `.eml` file or pastes email text into `/email/index.html`.
  2. The client submits `POST /api/scan/email/eml` as a multipart form.
  3. The backend extracts message headers and validates digital signatures.
  4. Returns SPF, DKIM, and DMARC status cards alongside body threat scores.

### 2. Input, Validation, and Output
- **Input**: Multipart file upload (`message/rfc822` or `.eml` extension, max 500KB).
- **Validation**: Enforces 500KB file ceiling; rejects non-email MIME types.
- **Output**:
  ```json
  {
    "header_validation": {
      "spoofed": true,
      "spf": { "result": "fail", "domain": "microsoft.com" },
      "dkim": { "result": "fail", "selector": "selector1" },
      "dmarc": { "result": "reject", "policy": "reject" }
    }
  }
  ```

### 3. Step-by-Step Internal Logic
1. `scanner.py:scan_email_eml()` reads file bytes and decodes UTF-8 with fallback replacement.
2. `EmailHeaderValidator.validate(content)` is dispatched concurrently with NLP BEC analysis.
3. Parses headers using Python's standard `email.message_from_string`.
4. Extracts `From:`, `Sender:`, `Return-Path:`, `DKIM-Signature:`, and `Received:` IP addresses.
5. Performs DNS TXT queries for SPF records (`v=spf1 ...`) and compares against the originating IP.
6. Inspects the `DKIM-Signature` header, queries the selector public key TXT record (`selector._domainkey.domain.com`), and validates the RSA cryptographic signature.
7. Evaluates DMARC policy from `_dmarc.domain.com`. If alignment fails and DMARC is `reject` or `quarantine`, sets `spoofed = True`.
8. Injects a $+30.0$ point risk penalty if spoofing is confirmed.

### 4. Exact Source Files
- `backend_legacy/app/services/nlp/email_header_validator.py`: `EmailHeaderValidator.validate()`
- `backend_legacy/app/api/scanner.py`: `scan_email_eml()`

---

## Feature 3: Business Email Compromise (BEC) & Linguistic NLP Analyzer

### 1. Feature Purpose and User Workflow
- **Purpose**: Detects zero-link, social engineering attacks such as fraudulent wire transfer requests, executive gift card scams, and urgent credential prompts.
- **Workflow**:
  1. Email body submitted to `/api/scan/email`.
  2. Analyzes natural language structure and urgency tone.
  3. Displays a BEC Risk score and highlighted trigger phrases on the frontend.

### 2. Exact Logic and Algorithms
- **Linguistic Scanning**: Matches against 50+ compiled regex urgency patterns (`URGENCY_PHRASES`) and wire-fraud keywords (`WIRE_TRANSFER_PATTERNS`).
- **Scoring Formula**:
  $$\text{BEC Score} = \min((\text{Urgent Matches} \times 12) + (\text{Wire Matches} \times 25) + \text{Exec Impersonation Penalty}, 100)$$
- **Executive Impersonation**: Checks if the display name contains C-suite titles (CEO, CFO, Director) while the email envelope domain does not match corporate domains.

---

## Feature 4: Headless Dynamic JavaScript Execution Sandbox

### 1. Feature Purpose and Implementation
- **Purpose**: Executes target web pages inside an isolated headless Playwright browser to intercept obfuscated scripts and runtime attacks that static scrapers cannot detect.
- **File**: `backend_legacy/app/sandbox/js_sandbox.py`
- **Capabilities**:
  - Intercepts `eval(atob(...))` base64 decode-and-execute routines.
  - Detects `String.fromCharCode` mass concatenation.
  - Detects anti-debugging loops (`debugger;`, `setInterval` devtools timing checks).
  - Flags credential harvesting by observing if a form `POST` action targets an external, non-brand domain while using brand login inputs.
  - Enforces a strict 8-second browser deadline before terminating the headless context.

---

## Feature 5: Visual Brand Impersonation & DOM Similarity Engine

### 1. Feature Purpose and Implementation
- **Files**:
  - `backend_legacy/app/similarity_engine/dom_similarity.py`
  - `backend_legacy/app/services/visual_scan_service.py`
- **DOM Engine**:
  - Scrapes the page using `BeautifulSoup`.
  - Compares the `<title>` tag against target brands (e.g., "Sign in to your Microsoft account") using `difflib.SequenceMatcher` ($>0.8$ ratio yields $+40$ points).
  - Checks input field names (`loginfmt`, `passwd`, `login_email`) against known brand schemas ($+30$ points).
  - Checks keyword presence ($+30$ points).
- **Visual Engine**:
  - Captures a base64 screenshot via Playwright.
  - Flags spoofing if DOM templates and title matches exceed 60% similarity on an untrusted domain.

---

## Feature 6: Explainable AI (XAI) & Structured Evidence Generator

### 1. Feature Purpose and Output Structure
- **File**: `backend_legacy/app/utils/explainability.py`
- **Function**: `build_url_explanation()`, `build_email_explanation()`
- **Purpose**: Translates raw numerical classifier outputs into audit-ready structured evidence dictionaries.
- **Evidence Schema**:
  ```json
  {
    "category": "URL_STRUCTURE | THREAT_INTELLIGENCE | BRAND_IMPERSONATION | ML | JS_SANDBOX",
    "signal": "ip_hostname | reputation_flag | visual_spoofing | high_model_risk",
    "description": "Clear human-readable description of the identified indicator.",
    "severity": "CRITICAL | HIGH | MEDIUM | LOW",
    "source": "intel_manager | visual_scan | predictor | js_sandbox"
  }
  ```

---

## Feature 7: Automated SOC Incident Management & Triage Workflow

### 1. Purpose and Workflow
- **File**: `backend_legacy/app/api/incidents.py`, `backend_legacy/app/services/incident_service.py`
- **Logic**:
  - Whenever a scan achieves a `phishing` or `suspicious` verdict under an organization account, `IncidentService.create_incident_from_scan(scan.id)` fires automatically.
  - Instantiates a record in `incidents` with severity mapped from risk score ($>75 \rightarrow \text{HIGH/CRITICAL}$).
  - State machine allows analysts to transition tickets through:
    $$\text{NEW} \longrightarrow \text{ACKNOWLEDGED} \longrightarrow \text{INVESTIGATING} \longrightarrow \text{CONTAINMENT} \longrightarrow \text{RESOLVED / FALSE\_POSITIVE}$$
  - Analysts can post internal collaboration notes (`IncidentNote`).

---

## Feature 8: Enterprise Phishing Awareness Simulation Engine

### 1. Purpose and Workflow
- **File**: `backend_legacy/app/services/simulation_service.py`, `backend_legacy/app/models/enterprise.py`
- **Logic**:
  - Security teams create targeted training campaigns using realistic templates (`microsoft_login`, `it_helpdesk`, `hr_policy`, `payroll`).
  - Generates unique tracking tokens for each employee (`SimulationTarget.tracking_token`).
  - Injects a 1x1 transparent tracking pixel to track email opens and wraps links to record simulation clicks.
  - Automatically triggers educational training alerts when an employee fails the simulation.

---

## Feature 9: SIEM Webhook & SOAR Integration

### 1. Purpose and Workflow
- **File**: `backend_legacy/app/services/siem_service.py`
- **Logic**:
  - Organizations configure export webhooks for external SIEM platforms (Splunk, Datadog, Slack, or generic HTTP collectors).
  - Whenever a scan completes, `SiemService.dispatch_event(org_id, event_type, payload)` checks for active webhooks subscribed to that event (e.g., `scan.phishing`).
  - Signs or attaches authentication headers (`secret_header: secret_value`) and dispatches asynchronous HTTP POST payloads.

---

## Feature 10: Multi-Tenant RBAC & Subscription Billing

### 1. Purpose and Implementation
- **Files**:
  - `backend_legacy/app/controllers/v1/billing_controller.py`
  - `backend_legacy/app/services/billing_service.py`
  - `backend_legacy/app/models/saas.py`
- **Logic**:
  - RBAC roles: `super_admin`, `org_owner`, `org_admin`, `analyst`, `employee`.
  - Dynamic rate limits via `get_scan_limit()`: Free tier users are limited to 10 scans/day; Pro and Enterprise tiers receive unlimited scans ($1,000,000/\text{day}$).
  - Razorpay webhook listener validates payment signatures (`X-Razorpay-Signature`) and auto-upgrades the organization tier upon successful recurring subscription payments.
