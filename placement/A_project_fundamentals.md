# A. Project Fundamentals — SHA (Secure Heuristic & Automated Phishing Defense)

---

## 1. Problem Statement and Real-World Use Case

### The Problem
Phishing remains the initial access vector in over **80% to 90% of cyber breaches** (Verizon DBIR, CISA reports). Modern social engineering attacks have evolved far beyond crude spelling errors and Nigerian prince lures:
1. **Dynamic & Short-Lived Infrastructure**: Malicious sites are stood up via automated bulletproof hosts, dynamic DNS, or serverless infrastructure (Cloudflare Workers, Vercel, Supabase), and taken down within 4 to 24 hours—long before traditional static blocklists (Google Safe Browsing, Spamhaus, PhishTank) update their threat databases.
2. **Reverse Proxy & Adversary-in-the-Middle (AiTM)**: Toolkits like Evilginx, Modlishka, and Muraena proxy real authentication sessions in real time, bypassing standard Multi-Factor Authentication (MFA/TOTP/Push notifications) by harvesting session cookies.
3. **Business Email Compromise (BEC) & Zero-Link Attacks**: Executive impersonation, fake vendor invoicing, and HR payroll fraud frequently contain **no malicious links or attachments**. They rely purely on social engineering, linguistic urgency, and display-name spoofing, bypassing traditional Secure Email Gateways (SEGs).
4. **Visual Brand Impersonation**: Attackers clone enterprise login interfaces (Microsoft 365, Google Workspace, PayPal, Okta) pixel-for-pixel, rendering URL lexical inspection alone insufficient.

### The Real-World Use Case
**SHA (Aegis Cyber Defense)** is an enterprise-grade, multi-layered threat intelligence and automated phishing triage platform. When an employee receives a suspicious email or encounters a zero-day link, or when an enterprise receives corporate emails:
- The system conducts **real-time lexical extraction, ML inference, cryptographic email authentication (SPF/DKIM/DMARC), DOM similarity matching, headless browser sandbox analysis, visual brand verification, and external reputation checks**.
- The security operations center (SOC) receives explainable AI triage reports, automatic incident tickets, and SIEM webhook dispatches (Splunk/Datadog/Slack).
- Employees are protected proactively in the browser via a dedicated Chrome Extension that blocks credential harvesting before passwords can be submitted.

---

## 2. Target Users and Their Requirements

The platform serves three distinct user personas across an enterprise hierarchy:

| Persona | Role / Context | Critical Requirements | How SHA Solves It |
| :--- | :--- | :--- | :--- |
| **SOC Analysts / Tier-1 Triage** | Responds to thousands of reported user phishing emails daily. | Rapid (<10s) verdict, explainable evidence list (not a black box), automated IOC extraction, SIEM integration. | Delivers structured explainability (`category`, `signal`, `severity`, `source`), automated incident generation, and unified risk scores. |
| **Enterprise CISOs / SecOps Leads** | Manages security posture, email security configuration, employee awareness, and compliance. | Tenant isolation, employee phishing simulations, mailbox quarantine controls, role-based access control (RBAC), audit logging. | Multi-tenant organization boundaries, automated training campaign simulations with tracking tokens, O365/Google Workspace OAuth mailbox hooks. |
| **Corporate Employees / End Users** | Everyday workers browsing the web, opening client invoices, and reviewing external emails. | Non-intrusive scanning, clear warning banners, zero disruption to legitimate work, low false positive rate on legitimate SSO portals. | Chrome Extension with real-time DOM interception, 50KB/500KB client payload limits, clear benign/suspicious/phishing categorizations. |

---

## 3. Why You Selected This Project

1. **Relevance to Current Industry Threat Vectors**: Traditional anti-virus is obsolete against cloud-native identity attacks. Solving credential phishing requires modern full-stack systems engineering combining machine learning, distributed task queues, cryptographic protocol verification, and real-time browser instrumentation.
2. **Technical Breadth & Systems Engineering**: Rather than building an isolated toy ML model in a Jupyter Notebook, this project demanded an end-to-end production architecture:
   - High-throughput asynchronous background processing (**Celery + Redis**).
   - Resilient multi-tier failovers (**FastAPI microservice $\rightarrow$ Local scikit-learn $\rightarrow$ Calibrated heuristics**).
   - Dynamic instrumentation (**Headless browser sandboxing, DOM trees, cryptographic signature hashing**).
   - Relational multi-tenant modeling (**SQLAlchemy, PostgreSQL/SQLite**).
   - Enterprise security controls (**Strict CORS, JWT auth cookies, Rate limiting, SSRF guardrails**).
3. **Overcoming the "Black Box" Problem in Security ML**: Security teams reject automated ML predictions if they cannot defend the rationale to compliance or auditors. Building an **Explainable AI (XAI)** engine was a foundational engineering challenge.

---

## 4. Existing Solutions and Their Limitations

| Existing Solution | How It Works | Critical Limitations | SHA's Counter-Approach |
| :--- | :--- | :--- | :--- |
| **Static Blocklists (Google Safe Browsing, PhishTank)** | Centralized database of reported and verified malicious URLs. | **Time-to-detection lag**: Phishing campaigns last 4–12 hours; blocklists often update 24–48 hours after victim compromise. | Real-time on-the-fly feature extraction + Random Forest inference + DOM tree comparison before blocklists update. |
| **Legacy Secure Email Gateways (Proofpoint, Mimecast)** | MX-record rerouting, static rule matching, known bad attachment hashing. | Ineffective against zero-link BEC, display-name spoofing, internal account takeover, and requires invasive DNS/MX MX redirection. | Direct RFC822 header validation, linguistic NLP urgency scoring, and API-based mailbox integrations (Graph API / Gmail API). |
| **Browser Heuristics (Chrome / Edge Built-in)** | Basic SSL certificate checks and high-level domain age heuristics. | Attackers use valid free Let's Encrypt certificates, Cloudflare reverse proxies, and trusted SaaS hosting domains (e.g., `sites.google.com`, `firebaseapp.com`). | Deep lexical feature extraction (subdomain depth, brand distance, char counts), DOM input inspection, and visual spoofing detection. |

---

## 5. Project Objectives and Scope

### Primary Objectives
- **Sub-10s End-to-End Triage**: Execute a 5-layer concurrent scan across ML, threat intelligence, DOM matching, visual similarity, and JS sandboxing within a strict 10-second global deadline.
- **Fail-Safe High Availability**: Ensure scanning never returns a 500 error if external APIs (VirusTotal), microservices (FastAPI), or message brokers (Redis) are degraded, through multi-tier inline fallback cascades.
- **Actionable Explainability**: Provide an evidence list for every verdict categorizing risk by Severity (Critical, High, Medium, Low), Category, and Originating Engine.
- **Multi-Tenant Enterprise Security**: Support isolated organizations, API key scopes, automated simulation workflows, and incident triage state machines.

### Scope Boundaries
- **In Scope**:
  - Scanning public HTTP/HTTPS URLs and raw RFC822 `.eml` / plain-text email bodies.
  - Multi-engine correlation (Random Forest, DOM difflib, JS static/dynamic patterns, SPF/DKIM verification).
  - Web UI (Command Center, History, Reports, Admin, Enterprise Hub, Billing).
  - Chrome Extension v5.0.0 with DOM warning injection and background authentication sync.
- **Out of Scope (Explicit Boundaries)**:
  - Sandboxing binary executable attachments (`.exe`, `.dll`, macro-enabled `.docm`) in a virtual machine (Cuckoo-style OS sandbox).
  - Full active network packet capture / proxying of corporate VPN traffic.
  - Automatic modification of third-party DNS records.

---

## 6. Your Individual Contribution and Responsibilities

In this project, I took end-to-end ownership of the backend, detection pipelines, and enterprise architecture:
1. **Core Scanning Engine & Concurrency Refactoring (`scanner_service.py`)**:
   - Engineered the non-blocking `ThreadPoolExecutor` architecture using `as_completed()`, reducing worst-case scan latency from **>60 seconds down to <10 seconds**.
   - Implemented `wait=False` daemon executor termination to prevent zombie Playwright threads from blocking Gunicorn worker pools.
2. **Model Integrity & Registry (`predictor.py`, `ml_ops.py`)**:
   - Designed the cryptographic SHA-256 model verification system inside `ml_registry.json`, preventing malicious model serialization tampering (arbitrary code execution during `pickle.load`).
   - Implemented the automated 3-tier fallback cascade: FastAPI Microservice $\rightarrow$ Local Scikit-Learn Model $\rightarrow$ Calibrated Rule-Based Heuristic.
3. **Explainable AI Engine (`explainability.py`)**:
   - Created the rule correlation module that translates numerical feature weights and threat intel into human-readable evidence cards for analysts.
4. **Enterprise Multi-Tenancy & Incident Pipeline (`enterprise_controller.py`, `incident_service.py`)**:
   - Built the organization-scoped data access model, RBAC policies, and automatic incident ticket generation for detected phishing threats.
5. **Security Hardening (`secure_http.py`, `guard.js`, Phase 10)**:
   - Implemented strict SSRF protection (loopback/private IP bans, AWS metadata IP blocking) and eradicated DOM XSS vulnerabilities in the dashboard and browser extension.

---

## 7. Core Features versus Optional Features

```mermaid
graph TD
    subgraph Core Features [Mandatory for Base Operation]
        C1[Lexical URL Feature Extractor]
        C2[Local Scikit-Learn Random Forest Engine]
        C3[Deterministic Heuristic Fallback]
        C4[JWT Cookie/Header Authentication]
        C5[SQLite / PostgreSQL Relational Storage]
        C6[Explainable Evidence Generator]
    end

    subgraph Optional / Enterprise Features [Degrade Gracefully If Absent]
        O1[External Threat Intel: VirusTotal / Google Safe Browsing API]
        O2[FastAPI Microservice on Port 8000]
        O3[Redis & Celery Asynchronous Job Queue]
        O4[Playwright Visual Screenshot / JS Sandbox Engine]
        O5[O365 / Google Workspace OAuth Mailbox Hooks]
        O6[Razorpay Subscription Billing Integration]
        O7[Prometheus Exporter & SIEM Webhook Dispatchers]
    end
```

- **Core Guarantee**: If Redis is killed, the ML microservice is stopped, and no internet access is available for VirusTotal, **the core scanner continues to operate synchronously in memory** with 0 external network dependencies using the local model and feature extractor.

---

## 8. Current Limitations and Future Scope

### Honest Current Limitations
1. **Headless Browser Resource Footprint**: Running Playwright Chromium instances for deep JS execution and screenshots requires significant RAM (500MB–1GB per concurrent browser). In low-resource environments (e.g., standard free-tier VPS), dynamic visual scanning must be disabled or queued via Celery workers to avoid OOM errors.
2. **Single SQLite Database in Local Dev**: In development mode, concurrent writes to SQLite during high-volume Celery task execution can occasionally cause transient `database is locked` errors until upgraded to PostgreSQL.
3. **Static DOM Similarity Templates**: The DOM similarity engine matches against static JSON fingerprints (`TARGET_TEMPLATES` for Microsoft, PayPal, etc.). It requires continuous updates to template definitions when target brand login interfaces redesign their markup.
4. **DNS Lookup Latency in SPF/DKIM**: Email header validation relies on live DNS queries (`dnspython`). Slow public resolver responses can add 1.5s–3s to raw email analysis unless resolved via local caching DNS resolvers.

### Future Scope & Roadmap
1. **Computer Vision Siamese Neural Networks**: Replace template matching with a lightweight ResNet/EfficientNet model to calculate visual cosine similarity directly between page screenshots and verified corporate brand assets.
2. **On-Premise LLM Triage Agent**: Deploy a quantized local SLM (e.g., Llama-3-8B-Instruct or Mistral-7B) to draft incident mitigation steps and explain nuanced spear-phishing contexts.
3. **Automated Threat Quarantine via Microsoft Graph API**: Move from simulation and polling to active real-time Exchange transport rules (mail flow rules) that retract delivered malicious emails from all employee inboxes automatically upon detection.
