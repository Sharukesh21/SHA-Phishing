# 22 — Complete Codebase File Directory & Transformation Review

## Overview
This document serves as the ultimate onboarding map and technical review of the entire SHA Phishing Detection System. It details every major functional file currently present in the repository, explaining **what it is**, **why it exists**, **how it transformed historically**, and **its current working state**.

---

## 1. The Backend (`backend_legacy/`)
The core API Gateway and orchestration engine.

### `app/api/scanner.py`
*   **What it is:** The main API endpoint (`POST /api/scan/url` and `POST /api/scan/email/eml`) that receives user requests.
*   **Transformation:** Originally, this file handled all scanning logic sequentially. As the system scaled, it was transformed to only act as a router. It now pings Redis (`_celery_available()`) to decide whether to dispatch jobs asynchronously or fall back to synchronous execution.
*   **Current State:** Working. Handles graceful degradation perfectly.

### `app/services/scanner_service.py`
*   **What it is:** The "Brain" of the operation. It orchestrates the 4 detection engines.
*   **Transformation:** Transformed from a basic sequential script into a highly concurrent orchestrator using `ThreadPoolExecutor(max_workers=4)`. It bridges the gap between fast synchronous tasks (VirusTotal, ML) and heavy asynchronous tasks (Celery).
*   **Current State:** Working. Combines all risk vectors into a final 0-100 score.

### `app/sandbox/js_sandbox.py`
*   **What it is:** Dynamic JavaScript analysis module.
*   **Transformation:** Newly added in V2.0. Static HTML scraping was failing against obfuscated malware (`eval(atob(...))`). This was built to intercept live network payloads via headless browsing.
*   **Current State:** Working.

### `app/tasks/browser_workers/visual_scan_task.py`
*   **What it is:** The Celery background worker script that handles Playwright execution.
*   **Transformation:** Previously, Playwright was launched directly on the Flask API, causing Out-Of-Memory (OOM) crashes. It was transformed into a decoupled Celery task governed by a `threading.Semaphore(3)` to strictly limit RAM usage.
*   **Current State:** Working beautifully; completely stabilized the API server.

### `app/services/nlp/email_nlp_analyzer.py` & `email_header_validator.py`
*   **What it is:** Business Email Compromise (BEC) detection.
*   **Transformation:** Added to transition the project from just "URL detection" to a comprehensive phishing suite. Uses DistilBERT for zero-shot text classification and `dkimpy` for cryptographic validation.
*   **Current State:** Working.

---

## 2. Machine Learning & DataOps (`ml-service_legacy/`)
The predictive intelligence layer.

### `core/predictor.py`
*   **What it is:** Loads the `.pkl` Scikit-Learn models and executes inference.
*   **Transformation:** Started with a basic Random Forest model. Transformed into a Calibrated Voting Classifier (combining Random Forest and Gradient Boosting) to output probabilities instead of binary 1/0 decisions, allowing for granular risk scoring.
*   **Current State:** Working.

### `feature_extractors/url_features.py` & `email_features.py`
*   **What it is:** Parses raw inputs into tabular data (arrays of floats/ints).
*   **Transformation:** Evolved from extracting 5 basic features (length, entropy) to 20 complex lexical features (counting subdomains, identifying raw IP addresses, checking for brand keywords).
*   **Current State:** Working.

### `mlops/pipeline.py` & `auto_retrain.py`
*   **What it is:** The automated MLOps retraining script.
*   **Transformation:** In V1.0, the model was trained manually on a laptop and uploaded. In V2.0, this was transformed into a continuous pipeline that evaluates newly ingested data, retrains the model overnight, and only promotes it if it beats the previous accuracy baseline.
*   **Current State:** Working. Operates independently of user traffic.

### `mlops/dataset_providers/threat_feed_ingester.py`
*   **What it is:** Scrapes OpenPhish and PhishTank for live, zero-day phishing samples.
*   **Transformation:** Introduced to solve "model drift" (where the ML model becomes outdated as hackers change their domain structures). It saves raw data to a local SQLite database for `auto_retrain.py`.
*   **Current State:** Working.

---

## 3. Infrastructure & DevOps (`infrastructure/` & Root Files)
The deployment and scaling architecture.

### `docker-compose.v2.yml`
*   **What it is:** The primary local deployment manifest.
*   **Transformation:** Evolved from a single Flask `Dockerfile` into a multi-container mesh defining the API, Celery Workers, Redis, PostgreSQL, and Threat Ingesters.
*   **Current State:** Working. Single command `docker-compose up` spins up the entire V2.0 enterprise suite.

### `infrastructure/terraform/main.tf` & `variables.tf`
*   **What it is:** Infrastructure-as-Code (IaC) for AWS deployment.
*   **Transformation:** Moved the project from "works on my machine" to "production-ready enterprise deployment" by defining VPCs, EKS (Kubernetes) clusters, and RDS (Database) instances declaratively.
*   **Current State:** Working blueprint for cloud deployment.

### `infrastructure/k8s/helm/sha/`
*   **What it is:** Kubernetes deployment charts.
*   **Transformation:** Replaced basic Docker Swarm / manual deployments with Helm templates to handle autoscaling, secrets management, and rolling updates for the Celery workers.
*   **Current State:** Working.

### `infrastructure/clickhouse/schema.sql`
*   **What it is:** OLAP database schema for security analytics.
*   **Transformation:** Introduced because querying PostgreSQL for millions of historical scan logs to build dashboard charts was too slow. ClickHouse is optimized for heavy analytical read queries.
*   **Current State:** Implemented schema; ready for data piping.

---

## 4. Frontend Client (`frontend_legacy/`)
The user interface and presentation layer.

### `dashboard/index.html` & `extension/`
*   **What it is:** The SOC Analyst dashboard and the end-user Chrome Extension.
*   **Transformation:** Evolved from a simple form button into a dynamic dashboard that visualizes "Explainable AI" results (showing exactly *why* a URL was flagged) and fetches historical scan logs via the REST API.
*   **Current State:** Working. Uses standard JWT authentication to communicate with the Backend Gateway.

---

## Conclusion
The SHA Phishing Detection System is a masterclass in architectural evolution. Every file present in the codebase serves a distinct purpose born out of necessity. 

*   **The ML Service** exists because blacklists are too slow.
*   **The Playwright Sandbox** exists because hackers obfuscated their code against the ML service.
*   **Celery & Redis** exist because the Playwright Sandbox crashed the servers.
*   **Terraform & Kubernetes** exist because the Celery workers needed to scale across multiple machines.

It represents a complete, functioning progression from a simple student script to a highly decoupled, production-grade microservices platform.
