# 02 — Project Origin & How It Started

## Where It Started

The SHA Phishing Detection System began as a student cybersecurity project to solve a real problem: existing tools only catch phishing URLs that are already known and blacklisted. They fail on brand-new attacks.

The project started with a single Python script that took a URL, extracted basic features (length, special characters), and ran a Random Forest classifier on them. That was Version 0 — a Jupyter Notebook trained on a CSV dataset.

---

## The Original Problem Statement

> *"Phishing websites live for an average of 4–8 hours before being blacklisted. During those hours, thousands of users can be compromised. We need a system that catches phishing URLs structurally — before they appear on any blacklist."*

---

## First Implementation (V0 — Notebook Stage)

### What was built first:
1. Downloaded phishing URL datasets from Kaggle (PhiUSIIL dataset, PhishTank archives).
2. Built `url_features.py` — a function that extracts structural features from a URL string.
3. Trained a Scikit-Learn Random Forest classifier on the dataset.
4. Got 94%+ accuracy on the test split.
5. Saved the model as `rf_url_model.pkl` using `joblib`.

### What did NOT exist yet:
- No Flask API
- No database
- No frontend
- No Chrome Extension
- No Docker
- No threat intelligence
- No visual scanning

---

## From Notebook to Flask (V1)

The model was wrapped in a Flask API. A simple HTML form was built so users could paste a URL and see a result. PostgreSQL was added to store scan history.

### First architectural decisions:
- Flask was chosen for its simplicity and Python-native nature.
- SQLAlchemy ORM was chosen to avoid writing raw SQL.
- The ML model was loaded once at startup as a singleton to avoid reloading the .pkl file on every request.

---

## The Growth Problem

As features were added (VirusTotal integration, browser extension, email scanning), the simple Flask app started to show cracks:

1. **VirusTotal API calls** blocked the main thread for 3–10 seconds.
2. **Playwright browser scanning** caused Out-Of-Memory crashes on the API server.
3. **Multiple database tables** needed schema migrations without data loss.

---

## V2 Architecture Response

Each problem forced a new architectural decision:

| Problem | Solution Added |
|---|---|
| API blocking on slow external calls | Added Celery + Redis for async task processing |
| Playwright OOM crashes | Moved visual scanning to a dedicated Celery queue with `Semaphore(3)` |
| Schema migrations without data loss | Added Flask-Migrate (Alembic) |
| Model getting outdated | Built `auto_retrain.py` + `threat_feed_ingester.py` for continuous DataOps |
| Single-tenant to multi-tenant | Added `organization_id` to all models, built Enterprise Hub |

---

## The Datasets

The project used multiple real phishing datasets for training:
- `PhiUSIIL_Phishing_URL_Dataset.csv` — Academic dataset
- `phishing_legit_dataset_KD_10000.csv` — 10,000 balanced samples
- `phishing_email.csv` — Email-specific phishing samples
- `phishing_email_detection_2026_dataset.csv` — Latest 2026 dataset
- Plus live feeds from OpenPhish and PhishTank

---

## Current State (V2.0 Enterprise)

The project now has:
- 4 detection engines running in parallel
- 8 frontend pages
- 35 API endpoints
- A Chrome Extension
- Enterprise multi-tenancy
- Billing integration (Razorpay)
- SOC incident management
- Phishing simulation campaigns
- Analyst feedback loop
- Automated nightly ML retraining
- Full Docker + Kubernetes + Terraform deployment stack
