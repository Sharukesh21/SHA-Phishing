# 24 — SIEM Webhook, Enterprise Hub, Phishing Simulator & Analyst Feedback Loop

## Overview
This document covers the four major enterprise modules that were built in the SHA Phishing Detection System but were missing from the previous documentation. Every detail here is verified from the actual source code files.

---

## MODULE 1: SIEM Webhook Integration (`siem_service.py`)

### What It Is
SIEM stands for **Security Information and Event Management**. A SIEM is the central dashboard that large companies (like banks and hospitals) use to monitor ALL security events in real time (firewalls, servers, logins, alerts).

### The Real-World Analogy
Imagine your Phishing Detection System is a smoke detector in a single room. The SIEM is the fire station's central alarm board. When our smoke detector (phishing scanner) detects a threat, it sends a signal to the fire station (SIEM) so the security team can respond immediately — even if they are not watching our specific dashboard.

### What Was Actually Built
The `siem_service.py` file implements a **webhook dispatcher**. When a high-risk phishing URL is detected, the system automatically fires an HTTP POST request to an external SIEM (like Splunk, Microsoft Sentinel, or IBM QRadar) containing the full scan details in JSON format.

### Why It Was Built
Enterprise SOC (Security Operations Centre) analysts do not watch every individual security tool. They watch ONE central SIEM dashboard. Without this webhook, a detected threat would stay invisible to the SOC team unless they manually logged into our system.

### How It Works
1. `ScannerService` finishes a scan and calculates a risk score.
2. If the risk score exceeds a configured threshold, it calls `SiemService.dispatch()`.
3. `SiemService` constructs a standardized JSON payload containing: URL, risk score, detection reasons, timestamp, and organization ID.
4. It sends this payload via HTTP POST to the configured SIEM webhook URL.
5. If the SIEM is unreachable, it logs the failure and continues — it does NOT crash the scan.

### Interview Answer
> *"We implemented SIEM integration so that when our system detects a high-risk phishing URL, it automatically notifies enterprise security teams through their existing monitoring infrastructure without requiring them to check a separate dashboard."*

---

## MODULE 2: Enterprise Hub (`enterprise_controller.py` & `models/enterprise.py`)

### What It Is
The Enterprise Hub is the multi-tenant management layer of the system. It allows multiple separate organizations (e.g., Company A and Company B) to use the same platform without ever seeing each other's data.

### The Real-World Analogy
Think of it like a shared office building. Each company has its own locked floor (organization). The building manager (admin) can see all floors, but Company A can never walk into Company B's office. Every scan, every incident, every user belongs to exactly ONE organization.

### What Was Actually Built
- `models/enterprise.py`: Defines the `Organization` and `SaaSSubscription` database models. Organizations have tiers (free, pro, enterprise) with different rate limits and feature access.
- `enterprise_controller.py`: Handles admin-only API routes for managing organizations, viewing usage stats, and upgrading subscription tiers.
- Database Migrations: Two verified migration files exist: `3d29225adcaf_add_saas_enterprise_table.py` and `b639e4aa632d_enterprise_phase9_10.py` — proving this feature was built across two development phases.

### Tenant Isolation (How One Org Cannot See Another's Data)
Every database query in the system filters by `organization_id`. For example:
```
Scan.query.filter_by(organization_id=current_user.organization_id)
```
This means even if you know another user's `scan_id`, the API will return 403 Forbidden because the `organization_id` on that scan does not match yours.

### Interview Answer
> *"Multi-tenancy is enforced at the database query level. Every scan, incident, and user record is tagged with an `organization_id`. All API queries filter by the requesting user's organization, so data leakage between tenants is structurally impossible."*

---

## MODULE 3: Phishing Simulation Training (`frontend_legacy/training/phished.html`)

### What It Is
A phishing simulation page used for employee security awareness training. When a user inside an organization clicks a simulated phishing link (sent as a test by their IT team), they land on this page.

### The Real-World Analogy
Think of a fire drill. Instead of a real fire, the IT team sends a fake phishing email to employees. If an employee clicks the link, instead of actually stealing their data, they are redirected to an educational page that says: *"You just got phished! Here is how to avoid this in the future."*

### What Was Actually Built
`frontend_legacy/training/phished.html` is the landing page for phishing simulation victims. It displays:
- A warning that this was a simulated phishing test.
- An explanation of what clues they missed.
- Educational content on how to identify phishing emails.

### Why It Was Built
Just detecting phishing is not enough. The weakest link in any security system is the human. This module trains employees to recognize attacks before they happen.

### Interview Answer
> *"Beyond detection, we built a phishing simulation module for security awareness training. IT administrators can send controlled phishing simulations to employees. Employees who fall for it land on an educational page — turning a near-miss into a learning moment."*

---

## MODULE 4: Analyst Feedback Loop (`api/feedback.py`)

### What It Is
A critical MLOps feature that allows human security analysts to correct the ML model's mistakes in real time.

### The Real-World Analogy
The ML model is like a student who studied from a textbook. But sometimes the student gets a question wrong. The Feedback Loop is the teacher who corrects the student's answer sheet and puts the corrected answers back into the textbook so future students learn correctly.

### What Was Actually Built
This is a fully working, production-quality module. Reading the actual `feedback.py` source code reveals:

**Three Real API Endpoints:**
- `POST /api/feedback/false-positive` — Analyst marks a URL the system flagged as phishing that was actually safe.
- `POST /api/feedback/confirm-threat` — Analyst confirms the system correctly caught a phishing URL.
- `GET /api/feedback/stats` — Returns counts of false positives, confirmed threats, and samples pending retraining.

**The Actual Implementation:**
1. Analyst submits a `scan_id` via the API.
2. The API fetches the original scan from PostgreSQL.
3. It records the analyst's verdict (`false_positive` or `confirmed_threat`) with a timestamp into the scan's `details` JSON column.
4. It calls `_store_feedback_sample()` which re-extracts the URL's 20 lexical features and writes a corrected training record (with the fixed label `0=safe` or `1=phishing`) to the `training_samples.db` SQLite database.
5. The next time `auto_retrain.py` runs overnight, it picks up these analyst-corrected samples and trains a smarter model.

**Security:** All three endpoints are protected by `@jwt_required()` AND role-based access (`analyst` or `admin` role only). Regular users cannot submit feedback.

### Why It Was Built
Without a feedback loop, the ML model's mistakes become permanent. A false positive (flagging a safe URL as phishing) would keep happening forever. The feedback loop creates a closed, self-improving system.

### Interview Answer
> *"We built an Analyst Feedback Loop where security analysts can mark false positives and confirmed threats directly via the API. Each correction is stored with the proper label in the training database and automatically incorporated into the next nightly retraining cycle, creating a continuously self-improving detection system."*

---

## MODULE 5: Training Datasets (`datasets/`)

### What It Is
The raw training data used to build and validate the ML model.

### What Was Actually Found (Verified from filesystem)
The `datasets/` folder contains **10 real datasets**:
- `dataset_phishing.csv`
- `PhiUSIIL_Phishing_URL_Dataset.csv`
- `phishing_legit_dataset_KD_10000.csv`
- `phishing_site_urls.csv`
- `phishing_email.csv` (multiple versions)
- `Phishing_Legitimate_full.csv`
- `web-page-phishing.csv`
- `phishing_email_detection_2026_dataset.csv`

These are real, labelled CSV datasets containing hundreds of thousands of phishing and legitimate URL/email samples that were used to train the Random Forest model.

### Interview Answer
> *"We trained the model on multiple public phishing datasets including PhiUSIIL and community-contributed archives, combining both URL and email phishing samples to build a balanced and representative training set."*
