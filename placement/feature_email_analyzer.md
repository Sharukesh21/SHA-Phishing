# Feature Technical Specification: Email Analyzer (NLP & Cryptographic Header Validator)

---

### 1. Purpose: What Real-World Problem Does the Feature Solve?
Attackers employ two primary email attack techniques that bypass standard Secure Email Gateways (SEGs):
1. **Business Email Compromise (BEC) & Social Engineering**: Attacks with **no malicious links or attachments**. They use urgency language, executive name impersonation, and fraudulent wire-transfer/gift-card requests to trick finance teams.
2. **Sender Spoofing**: Attackers forge the visible `From:` header to display legitimate vendor domains (e.g., `billing@microsoft.com`) when the email actually originated from an unauthorized mail server.

The **Email Analyzer** solves both vectors by combining natural language processing (urgency detection, executive impersonation scoring) with deep cryptographic header validation (SPF, DKIM, and DMARC alignment).

---

### 2. Trigger: What Action Starts It?
1. **User Action**: An analyst pastes an email body or uploads a raw `.eml` file via `/email/index.html`.
2. **API Endpoint**: `POST /api/scan/email` (plain-text body) or `POST /api/scan/email/eml` (multipart `.eml` RFC822 file).
3. **Automated Enterprise Ingestion**: Dispatched automatically by the Inbox Integration service when new emails arrive.

---

### 3. Input: What Data Enters, and What Validation Happens?
- **Plain-text Payload (`/api/scan/email`)**:
  ```json
  { "content": "URGENT: Please process wire transfer of $45,000 to vendor immediately." }
  ```
  - *Validation*: String length is capped at 50,000 characters; rejected with 400 Bad Request if exceeded.
- **Multipart EML Upload (`/api/scan/email/eml`)**:
  - *Validation*: File size is capped at 500KB (`file.read(500000)`); filename must end with `.eml` or have MIME type `message/rfc822`.

---

### 4. Code Location: Which Files, Classes, Functions, and Components Implement It?
- **API Controller**: `backend_legacy/app/api/scanner.py` $\rightarrow$ `scan_email()`, `scan_email_eml()`
- **Orchestration Service**: `backend_legacy/app/services/scanner_service.py` $\rightarrow$ `ScannerService.scan_email()`
- **Feature Extraction**: `backend_legacy/app/feature_extractors/email_features.py` $\rightarrow$ `EmailFeatureExtractor.extract_features()`
- **NLP BEC Engine**: `backend_legacy/app/services/nlp/email_nlp_analyzer.py` $\rightarrow$ `EmailNLPAnalyzer.analyze()`
- **Cryptographic Validator**: `backend_legacy/app/services/nlp/email_header_validator.py` $\rightarrow$ `EmailHeaderValidator.validate()`
- **Explainability**: `backend_legacy/app/utils/explainability.py` $\rightarrow$ `build_email_explanation()`
- **Frontend Page**: `frontend_legacy/email/index.html`

---

### 5. Execution Flow: Which Function Calls Which Other Function, in What Order?

```mermaid
sequenceDiagram
    autonumber
    participant Client as /email/index.html
    participant API as scanner.py:scan_email_eml()
    participant Service as ScannerService.scan_email()
    participant TPool as ThreadPoolExecutor(max_workers=2)
    participant NLP as email_nlp_analyzer.py:EmailNLPAnalyzer
    participant Crypto as email_header_validator.py:EmailHeaderValidator
    participant XAI as explainability.py:build_email_explanation()
    participant DB as SQLAlchemy (scans table)

    Client->>API: POST /api/scan/email/eml (file upload)
    API->>API: Read up to 500KB & UTF-8 decode
    API->>Service: ScannerService.scan_email(content, user_id)
    Service->>Service: _call_ml_service("/predict/email") -> baseline score
    Service->>TPool: Launch concurrent analysis
    par Concurrent Deep Analysis (Timeout: 10s)
        TPool->>NLP: run_bec() -> urgency patterns + wire fraud regex
        TPool->>Crypto: run_header() -> parses RFC822, DNS SPF/DKIM/DMARC
    end
    TPool-->>Service: Gathers bec_result and header_result
    Service->>Service: Calculate combined risk: min(base + bec_penalty + header_penalty, 100.0)
    Service->>XAI: build_email_explanation(...)
    Service->>DB: Saves record to 'scans' table
    Service-->>API: Returns combined threat verdict
    API-->>Client: HTTP 200 OK with crypto badges & NLP highlights
```

---

### 6. Algorithm: What Exact Rule, Formula, Model, or Business Logic Is Used?

1. **Combined Email Risk Formulation**:
   $$\text{Email Risk} = \min\left( \text{Base ML Risk} + \text{BEC Penalty} + \text{Header Penalty},\; 100.0 \right)$$
   - $\text{Base ML Risk}$: Computed via email feature heuristic (suspicious links $+40$, urgent language $+30$, sender mismatch $+40$).
   - $\text{BEC Penalty}$:
     $$\text{BEC Penalty} = \text{float}(\text{bec\_score}) \times 0.4$$
     Where $\text{bec\_score}$ matches 50+ compiled regex urgency keywords (`URGENCY_PHRASES`) and wire-fraud/gift-card tokens (`WIRE_TRANSFER_PATTERNS`).
   - $\text{Header Penalty}$:
     $$\text{Header Penalty} = 30.0 \quad \text{if header\_result.get('spoofed') == True else } 0.0$$
2. **Cryptographic Header Spoofing Decision Rule**:
   $$\text{Spoofed} = \mathbf{True} \iff (\text{DKIM} == \text{FAIL} \land \text{SPF} == \text{FAIL}) \lor (\text{DMARC Policy} \in \{\text{'reject'}, \text{'quarantine'}\} \land \text{Alignment} == \text{FAIL})$$

---

### 7. Data Flow: What Is Read from and Written to the Database or Other Services?
- **Reads**:
  - `users`: Reads `organization_id` to associate scans and determine multi-tenant boundaries.
  - **External DNS**: Queries remote DNS TXT records for SPF (`v=spf1`), DKIM public keys (`selector._domainkey.domain.com`), and DMARC policy (`_dmarc.domain.com`) using `dnspython`.
- **Writes**:
  - `scans` table: Persists target subject preview, risk score, status, and full JSON `details` containing `bec_analysis`, `header_validation`, and evidence cards.
  - `incidents` table: Automatically created if status evaluates to `phishing` or `suspicious`.

---

### 8. API Contract: What Request and Response Are Exchanged?
- **Endpoint**: `POST /api/scan/email/eml`
- **Request**: Multipart Form Data with field `file` containing raw `.eml` bytes.
- **Response**:
  ```json
  {
    "message": "Email Scan complete",
    "scan_id": 92,
    "result": {
      "risk_score": 95.0,
      "status": "phishing",
      "confidence": 98.5,
      "features": { "has_suspicious_links": true, "urgent_language": true },
      "explanation": {
        "evidence": [
          {
            "category": "EMAIL_AUTHENTICATION",
            "signal": "dmarc_reject",
            "description": "Cryptographic authentication failed: Sender domain failed SPF and DKIM validation.",
            "severity": "CRITICAL",
            "source": "email_header_validator"
          },
          {
            "category": "BUSINESS_EMAIL_COMPROMISE",
            "signal": "wire_transfer_lure",
            "description": "Detected high-risk financial transfer solicitation.",
            "severity": "HIGH",
            "source": "email_nlp_analyzer"
          }
        ]
      }
    }
  }
  ```

---

### 9. Security: How Does It Handle Untrusted Inputs, Permissions, and Sensitive Information?
- **Hostile Data Isolation**: Incoming email bodies are parsed as passive data structures using Python standard library `email.message_from_string`. Script tags inside HTML bodies are never evaluated.
- **DNS Resolution Timeouts**: Public DNS queries for SPF/DKIM are restricted to a 3-second hard timeout to prevent slow-resolver denial-of-service attacks.
- **Memory Protection**: File uploads are capped at 500KB in memory, preventing RAM exhaustion attacks.

---

### 10. Failure Cases: What Happens with Invalid Input, Outage, Timeout, or Unexpected Result?
- **Missing or Corrupted DNS Records**: If the sender domain's nameservers timeout or return NXDOMAIN, SPF and DKIM return `result: "none"`. Spoofing is not flagged; system falls back to body NLP analysis without throwing a 500 error.
- **Malformed EML Structure**: Handled via `errors='replace'` on string decoding. Unparseable headers fall back to raw body inspection.

---

### 11. Testing: How Did You Verify Correct, Incorrect, Boundary, and Malicious Cases?
- **Benign Test (`test_emails/01_safe_email.eml`)**: Verified legitimate newsletter with valid SPF/DKIM passes with risk score $< 15$.
- **Phishing Test (`test_emails/02_phishing_email.eml`)**: Verified executive impersonation wire fraud email triggers both BEC penalty and SPF failure, yielding risk score $> 90$.
- **Size Boundary**: Tested with a 60KB plain-text body to verify the 50KB limit rejection (`TestScanner::test_scan_email_too_large`).

---

### 12. Trade-offs: Why Implemented This Way, What Alternatives Exist, and What to Improve?
- **Trade-off Chosen**: Fast regular expression matching for 50+ urgency and BEC patterns with DNS validation over heavy transformer language models.
- **Alternative Rejected**: Using a full DistilBERT sequence classifier was deferred to optional local installations because standard CPU servers experienced 300ms–800ms inference delays.
- **Planned Improvement**: Incorporate dynamic sender domain age lookups via RDAP/WHOIS to flag newly registered domains sending executive-styled emails.
