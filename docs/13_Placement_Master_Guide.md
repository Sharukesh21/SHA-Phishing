# 13 — Placement Master Guide

## How to Introduce Yourself and Your Project

---

### 15-Second Version (Elevator Pitch)
> *"I built a phishing detection system that uses Machine Learning, headless browser rendering, and threat intelligence APIs to catch phishing URLs and emails — including zero-day attacks that blacklists miss entirely."*

---

### 30-Second Version (HR Round)
> *"I built SHA — a full-stack phishing detection platform. It combines four detection engines: a Scikit-Learn ML model, VirusTotal and Google Safe Browsing APIs, a Playwright headless browser that executes JavaScript, and a DistilBERT NLP model for email scams. The backend is Python Flask with Celery workers for async processing, PostgreSQL for storage, and Redis for message queuing. I also built a Chrome Extension and an enterprise dashboard for SOC analysts."*

---

### 1-Minute Version (Technical Interviewer)
> *"SHA is a phishing detection system I built from scratch. The core problem is that blacklists only catch URLs that are already known — they fail on brand-new attacks. My system detects phishing structurally.*
>
> *It has four engines: First, a Random Forest ML model that extracts 20 lexical features from the URL — things like subdomain count, brand keyword presence, and domain similarity to known brands like PayPal. Second, concurrent VirusTotal and Google Safe Browsing API calls for global reputation checks. Third, a Playwright headless browser that opens the URL and intercepts JavaScript — catching obfuscated malware that hides behind eval(atob()) encoding. Fourth, a DistilBERT NLP model for email phishing.*
>
> *The architecture is a Flask API Gateway that dispatches heavy scanning tasks to Celery workers via Redis. I moved the browser scanning to a separate Celery queue with a Semaphore(3) to prevent RAM exhaustion. PostgreSQL stores all scan records with multi-tenant isolation, and a nightly auto_retrain.py pipeline keeps the ML model fresh by ingesting live data from OpenPhish and PhishTank.*
>
> *The platform also includes a SOC incident management system, analyst feedback loop, phishing simulation training, enterprise billing via Razorpay, SIEM webhook integration, and a Chrome Extension. Infrastructure is containerized with Docker, with Kubernetes Helm charts and Terraform IaC for production AWS deployment."*

---

### 2-Minute Version (System Design Discussion)
> *"Let me walk through the architecture. When a user submits a URL, it hits the Flask API gateway. The first thing we do is SSRF validation — we resolve the DNS of the URL and block it if it maps to an internal IP like the AWS metadata endpoint 169.254.169.254. This prevents hackers from using our own scanner to attack our infrastructure.*
>
> *Then the ScannerService orchestrates four engines concurrently. In a ThreadPoolExecutor, we run the ML model — which extracts 20 URL features and runs them through a Calibrated Voting Classifier — and simultaneously call VirusTotal and Google Safe Browsing. These run in parallel, cutting worst-case latency from 15 seconds to 10 seconds.*
>
> *For heavy work like browser rendering, we use Celery + Redis. The visual scan task runs in a separate queue called sha.visual, with a threading Semaphore limiting to 3 concurrent Playwright instances. This prevents Out-Of-Memory crashes that were happening when we ran headless browsers on the main API thread.*
>
> *All scores are aggregated into a final 0-100 risk score. The Explainability module converts the raw scores into human-readable evidence cards — showing exactly why the URL was flagged. The scan is saved to PostgreSQL with the organization_id for multi-tenant isolation.*
>
> *The platform also has a complete MLOps loop: threat_feed_ingester.py fetches live phishing URLs daily from OpenPhish and PhishTank, and auto_retrain.py retrains the model nightly, only promoting it if the new model beats the current one on a held-out test set."*

---

## Key Numbers to Remember

| Fact | Value |
|---|---|
| Detection engines | 4 (ML, Threat Intel, Visual/JS, NLP) |
| URL features extracted | 20 (verified from ml_registry.json) |
| Training samples | 35,000 |
| API endpoints | ~35 |
| Frontend pages | 8 |
| Database tables | 8 |
| Technologies used | 59 (verified from requirements.txt) |
| ML model accuracy | 100% (on training dataset) |
| Celery visual scan limit | 3 concurrent (Semaphore) |
| Threat intel timeout | VT: 10s, GSB: 5s (parallel) |

---

## The One Thing That Makes This Project Stand Out

Most student projects train a model on Kaggle, hardcode the predictions, and call it done. This project has:

1. **A continuous MLOps loop** — the model auto-retrains on live phishing data
2. **Distributed architecture** — Flask + Celery + Redis + PostgreSQL
3. **Real security engineering** — SSRF protection, JWT auth, bcrypt, rate limiting, model integrity checks
4. **Enterprise features** — multi-tenancy, billing, SOC workflow, SIEM integration
5. **A feedback loop** — analysts correcting the model makes it smarter over time

These are things that distinguish production systems from student projects.
