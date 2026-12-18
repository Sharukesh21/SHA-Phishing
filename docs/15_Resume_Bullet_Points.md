# 15 — Resume Bullet Points

## One-Line Version
**SHA Phishing Detection System** — Full-stack cybersecurity platform using ML + headless browser rendering + NLP to detect zero-day phishing URLs and emails in real time.

---

## Two-Line Version
Built a distributed phishing detection platform combining a Scikit-Learn ML model, VirusTotal/Google Safe Browsing APIs, and Playwright JS sandboxing to detect phishing at 4 layers.
Implemented enterprise features including multi-tenant architecture, SOC incident management, analyst feedback loop for continuous ML improvement, and Kubernetes/Terraform IaC for production deployment.

---

## Three-Bullet Version
- Engineered a 4-engine phishing detection system (ML + Threat Intel + Headless Browser + NLP) using Flask, Celery, Redis, and PostgreSQL with concurrent ThreadPoolExecutor for parallel API calls
- Built automated MLOps pipeline with nightly auto-retraining on live OpenPhish/PhishTank feeds, SHA-256 model integrity verification, and analyst feedback loop feeding corrected labels back to training data
- Deployed enterprise multi-tenant platform with RBAC, JWT auth, SSRF protection, Razorpay billing, SIEM webhooks, and Docker/Kubernetes/Terraform infrastructure stack

---

## Four-Bullet Version
- Built SHA Phishing Detection System — a distributed cybersecurity platform with Flask API, Celery workers, Redis message broker, and PostgreSQL serving 35 API endpoints across 4 detection engines
- Implemented concurrent threat intelligence (VirusTotal + Google Safe Browsing via ThreadPoolExecutor), Playwright JS sandbox with Semaphore(3) memory throttling, and DistilBERT NLP email classifier
- Engineered continuous MLOps pipeline: nightly auto-retraining on 35,000+ samples from live threat feeds, SHA-256 model integrity checks, analyst feedback API correcting false positives directly into training data
- Built enterprise features: multi-tenant organization isolation, 4-role RBAC, Google OAuth, API key management, SOC incident management, phishing simulation, Razorpay billing, Kubernetes Helm charts, and Terraform AWS IaC

---

## Detailed Project Description (For Resume Project Section)

**SHA — Phishing Detection System** | Python, Flask, Scikit-Learn, Celery, Redis, PostgreSQL, Docker, Kubernetes

- Designed and built a 4-layer phishing detection architecture: ML model (Random Forest, 20 URL features, 35,000 training samples), Threat Intelligence (VirusTotal + Google Safe Browsing running concurrently via ThreadPoolExecutor), Visual/JS Sandbox (Playwright headless Chrome, 6 JS obfuscation pattern categories), and NLP Engine (DistilBERT zero-shot email classification)
- Resolved production OOM crashes by decoupling Playwright browser scanning to a dedicated Celery queue with threading.Semaphore(3) — protecting API server RAM while maintaining scan throughput
- Implemented SSRF attack mitigation: DNS resolution + RFC 1918 private IP blocklist prevents attackers from using the scanner to access internal infrastructure (AWS metadata endpoints, localhost)
- Built continuous MLOps loop: APScheduler/Celery Beat triggers nightly retraining on OpenPhish + PhishTank feeds; model only promoted if new accuracy exceeds production baseline; SHA-256 checksum verified on every load
- Deployed enterprise multi-tenancy: organization_id foreign key on all models, query-level tenant isolation, 4-role RBAC (org_owner/admin/analyst/employee), Flask-JWT-Extended stateless auth, Google OAuth, programmatic API keys
- Built SOC analyst tooling: incident management system (create/assign/resolve cases), analyst feedback API (false positive reporting feeds corrected labels back to ML training pipeline), SIEM webhook dispatcher for Splunk/Sentinel integration
- Containerized full stack with Docker Compose (Flask + Celery + Redis + PostgreSQL + Prometheus); wrote Kubernetes Helm charts with NodeAffinity for browser workers; provisioned AWS VPC/EKS/RDS with Terraform

---

## What NOT to Claim (Honesty Section)

Do NOT say these things — they are not verified:
- "99.9% accuracy in production" — model was evaluated on training dataset, not production traffic
- "Handles millions of requests" — load tested locally, not at scale
- "Production deployed" — Docker Compose ready, Terraform written, but not cloud-deployed
- "Reduced phishing attacks by X%" — no production metrics exist
