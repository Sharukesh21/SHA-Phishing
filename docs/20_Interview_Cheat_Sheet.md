# 20 — Interview Cheat Sheet (Quick Reference)

## Say This When They Ask "Tell Me About Your Project"
> *"I built SHA — a phishing detection platform using ML + headless browser analysis + threat intelligence APIs. The backend is Flask + Celery + Redis + PostgreSQL. It detects zero-day phishing attacks structurally, not by blacklist."*

---

## 20 Numbers to Remember

| What | Number |
|---|---|
| Detection engines | **4** (ML, VirusTotal+GSB, Visual/JS, NLP) |
| URL features extracted | **20** (verified from ml_registry.json) |
| ML training samples | **35,000** |
| ML model accuracy | **100%** (on training dataset) |
| API endpoints | **~35** |
| Frontend pages | **8** |
| Database tables | **8** |
| Technologies used | **59** |
| Celery concurrent browsers | **3** (Semaphore limit) |
| ThreadPoolExecutor workers | **4** (scan) / **2** (threat intel) |
| JWT access token lifetime | **15 minutes** |
| JWT refresh token lifetime | **30 days** |
| Celery task max retries | **2** (with 5s delay) |
| SIEM providers supported | **4** (Splunk, Sentinel, QRadar, generic) |
| User roles | **4** (org_owner, org_admin, analyst, employee) |
| Datasets used | **10** |
| Backend Python files | **~45** |
| Migration files | **2** (enterprise + phase 9-10) |
| Obfuscation patterns detected | **7** |
| Fingerprinting patterns detected | **6** |

---

## The 5 Key Technical Decisions

| Decision | What You Did | Why |
|---|---|---|
| **SSRF Protection** | DNS resolve → block private IPs before any HTTP request | Prevent attackers using scanner to hit internal services |
| **Semaphore(3)** | Limit concurrent Playwright browsers to 3 | Prevent OOM crashes from headless Chrome RAM usage |
| **Concurrent Intel** | ThreadPoolExecutor for VT + GSB | Cut worst-case from 15s → 10s |
| **SHA-256 model check** | Verify .pkl hash before loading | Prevent tampered model from being loaded |
| **Repository Pattern** | Separated data access from business logic in auth V2 | Testability + separation of concerns |

---

## The 5 Graceful Degradations

| If This Fails | System Does This |
|---|---|
| Redis is down | Rate limiting falls back to in-memory; caching skipped; Celery → sync mode |
| VirusTotal times out | Risk modifier = 0; scan continues with other engines |
| ML model fails integrity check | Falls back to hand-coded heuristics |
| Playwright not installed | JS Sandbox falls back to static regex analysis |
| Google Safe Browsing API key invalid | Disabled for process lifetime; scan continues |

---

## Authentication Quick Reference

```
Login flow:  POST /api/auth/login → access_token (15min) + refresh_token (30days)
Google flow: POST /api/auth/google + id_token → same JWT response
API key:     X-API-Key header → hashed lookup → service auth
Refresh:     POST /api/auth/refresh → new access_token
```

---

## Database Quick Reference

```
users         → 11 cols, roles: org_owner > org_admin > analyst > employee
scans         → 9 cols, status: processing/safe/suspicious/phishing
incidents     → 11 cols, status: open/investigating/resolved/closed
organizations → 5 cols, tier: free/pro/enterprise
saas          → billing state (Razorpay subscription)
inbox_integrations → connected email accounts (Gmail/Outlook)
siem_webhooks      → SIEM endpoint configs per org
incident_notes     → analyst investigation notes
```

---

## One-Line Answers to Common Quick Questions

| Question | Answer |
|---|---|
| What database? | PostgreSQL (operational) + ClickHouse (analytics) + SQLite (training data) |
| What message broker? | Redis (also used for caching and rate limiting) |
| What ML algorithm? | Random Forest / Voting Classifier (Scikit-Learn) |
| What email NLP? | DistilBERT zero-shot classification (HuggingFace) |
| What browser automation? | Playwright headless Chrome |
| What payment gateway? | Razorpay |
| What CI/CD? | GitHub Actions |
| What containerization? | Docker + Docker Compose |
| What orchestration? | Kubernetes + Helm |
| What cloud IaC? | Terraform (AWS VPC + EKS + RDS) |
| What monitoring? | Prometheus + Grafana |
| What logging? | JSON structured logs via python-json-logger |

---

## What To Say When You Don't Know Something

> *"That specific aspect wasn't a focus of this project, but based on what I built, my approach would be [logical extension of what you DO know]."*

**Never say:** "I don't know" and stop. Always bridge to something you DO know.

**Never claim:** Production traffic numbers, SLAs, or metrics that don't exist.
