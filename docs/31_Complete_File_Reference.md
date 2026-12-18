# 31 — Complete File-by-File Reference of the Entire Project

## Overview
This is the definitive, source-verified reference for every significant file in the SHA Phishing Detection System. Every entry was confirmed to physically exist in the repository.

---

## ROOT LEVEL FILES

| File | Purpose |
|---|---|
| `README.md` | Project introduction and setup guide |
| `train_model.py` | Standalone ML model training script (root level) |
| `docker-compose.yml` | Main Docker orchestration file |
| `docker-compose.enterprise.yml` | Enterprise deployment variant |
| `docker-compose.v2.yml` | V2.0 enterprise microservices compose file |
| `start_aegis.bat` | Windows batch script to start the full application |
| `.env.example` | Template for environment variables (API keys, DB URLs) |
| `.gitignore` | Files excluded from Git |
| `.dockerignore` | Files excluded from Docker build context |
| `.gitleaks.toml` | Secret scanning configuration |

---

## `backend_legacy/app/`

### API Layer (`api/`)
| File | Endpoints | Purpose |
|---|---|---|
| `auth.py` | `/api/auth/*` | Login, register, logout, token refresh, Google OAuth |
| `scanner.py` | `/api/scan/*` | URL scan, email scan, .eml upload, scan history |
| `incidents.py` | `/api/incidents/*` | Create, list, update incidents and notes |
| `feedback.py` | `/api/feedback/*` | Analyst false-positive and threat-confirmation feedback |
| `extension.py` | `/api/extension/*` | Chrome extension scan and allowlist endpoints |
| `health.py` | `/health`, `/metrics` | Health check and Prometheus metrics |
| `ml_ops.py` | `/api/mlops/*` | Model status and manual retrain trigger |
| `reports.py` | `/api/reports/*` | Report generation endpoints |

### Controllers Layer (`controllers/v1/`)
| File | Purpose |
|---|---|
| `enterprise_controller.py` | Organization management (members, settings, roles) |
| `api_keys_controller.py` | Programmatic API key CRUD |
| `billing_controller.py` | Razorpay subscription management |
| `notifications_controller.py` | Notification preferences management |

### Services Layer (`services/`)
| File | Purpose |
|---|---|
| `scanner_service.py` | **Core Brain** — orchestrates all 4 detection engines |
| `auth_service.py` | V1 authentication logic |
| `auth_service_v2.py` | V2 authentication with Repository Pattern & Google OAuth |
| `siem_service.py` | Dispatches webhook payloads to external SIEM systems |
| `incident_service.py` | SOC incident CRUD and lifecycle management |
| `simulation_service.py` | Phishing simulation campaign management |
| `billing_service.py` | Razorpay payment gateway integration |
| `inbox_service.py` | Email inbox monitoring service |
| `notification_service.py` | Alert/notification dispatching |
| `cache_service.py` | Redis caching layer for API results |
| `visual_scan_service.py` | Playwright visual scanning coordination |
| `nlp/email_nlp_analyzer.py` | DistilBERT zero-shot email BEC detection |
| `nlp/email_header_validator.py` | SPF/DKIM/DMARC cryptographic email validation |

### Models Layer (`models/`)
| File | Database Table | Purpose |
|---|---|---|
| `user.py` | `users` | User accounts, roles, auth provider |
| `scan.py` | `scans` | Every URL/email scan result |
| `incident.py` | `incidents`, `incident_notes` | SOC case management |
| `enterprise.py` | `organizations` | Multi-tenant org boundaries |
| `saas.py` | `saas_subscriptions` | Billing and plan state |

### Detection Engines
| File | Purpose |
|---|---|
| `feature_extractors/url_features.py` | Extracts 20+ URL features for ML |
| `feature_extractors/email_features.py` | Extracts email features for ML |
| `similarity_engine/dom_similarity.py` | DOM/title/input comparison for brand spoofing |
| `sandbox/js_sandbox.py` | Playwright JS execution and network interception |
| `threat_intelligence/intel_manager.py` | VirusTotal + Google Safe Browsing concurrent runner |
| `ml/inference/predictor.py` | Loads and runs the .pkl ML model |
| `ml/training/train_model.py` | ML training script inside backend |
| `ml/ml_registry.json` | Tracks model version, accuracy, and training date |
| `ml/saved_models/rf_url_model.pkl` | The trained Random Forest model file |

### Tasks (Celery Workers)
| File | Purpose |
|---|---|
| `tasks/scan_tasks.py` | Background URL and email scan tasks |
| `tasks/ml_tasks.py` | Background ML retraining task |
| `tasks/inbox_tasks.py` | Background email inbox monitoring task |
| `tasks/browser_workers/visual_scan_task.py` | Playwright scan task (sha.visual queue, Semaphore(3)) |

### DataOps
| File | Purpose |
|---|---|
| `dataops/threat_feed_ingester.py` | Fetches from OpenPhish and PhishTank |
| `dataops/auto_retrain.py` | Nightly ML model retraining pipeline |

### Utilities
| File | Purpose |
|---|---|
| `utils/explainability.py` | Converts ML output to human-readable evidence |
| `utils/secure_http.py` | SSRF-safe HTTP client |
| `utils/ssrf_validator.py` | DNS resolution and private IP blocking |
| `utils/logging_config.py` | JSON structured logging setup |
| `utils/metrics.py` | Prometheus metrics definitions |
| `utils/admin_utils.py` | Admin role verification helpers |

### Repositories
| File | Purpose |
|---|---|
| `repositories/base_repository.py` | Generic CRUD abstract base class |
| `repositories/api_key_repository.py` | API key data access layer |

---

## `ml-service_legacy/`

| File | Purpose |
|---|---|
| `main.py` | FastAPI application entry point |
| `core/predictor.py` | ML model loading and inference |
| `core/config.py` | Configuration management with Pydantic |
| `feature_extractors/url_features.py` | URL feature extraction (ML service copy) |
| `feature_extractors/email_features.py` | Email feature extraction (ML service copy) |
| `mlops/pipeline.py` | Full retraining pipeline logic |
| `mlops/scheduler.py` | APScheduler periodic retraining trigger |
| `mlops/dataset_providers/phishtank.py` | PhishTank feed scraper |
| `mlops/dataset_providers/openphish.py` | OpenPhish feed scraper |
| `mlops/dataset_providers/base.py` | Base class for dataset providers |
| `models/saved_models/rf_url_model.pkl` | Trained Random Forest model file |

---

## `frontend_legacy/`

| Directory/File | Purpose |
|---|---|
| `login/index.html` | Login and registration page |
| `dashboard/index.html` | Main SOC analyst dashboard |
| `email/index.html` | Email scanning interface |
| `history/index.html` | Scan history and search |
| `reports/index.html` | Detailed explainability reports |
| `settings/index.html` | User and organization settings |
| `enterprise/index.html` | Enterprise administration panel |
| `training/phished.html` | Phishing simulation victim landing page |

---

## `datasets/`

| File | Contents |
|---|---|
| `dataset_phishing.csv` | General phishing URL dataset |
| `PhiUSIIL_Phishing_URL_Dataset.csv` | Academic phishing URL dataset |
| `phishing_legit_dataset_KD_10000.csv` | 10,000 balanced phishing/legitimate samples |
| `phishing_site_urls.csv` | Phishing site URL collection |
| `archive/phishing_email.csv` | Phishing email samples (multiple versions) |
| `archive/Phishing_Legitimate_full.csv` | Full balanced URL dataset |
| `archive/web-page-phishing.csv` | Web page phishing dataset |
| `archive/phishing_email_detection_2026_dataset.csv` | 2026 email phishing detection dataset |

---

## `infrastructure/`

| File | Purpose |
|---|---|
| `terraform/main.tf` | AWS infrastructure provisioning (VPC, EKS, RDS) |
| `terraform/variables.tf` | Terraform variable definitions |
| `k8s/helm/sha/Chart.yaml` | Helm chart metadata |
| `k8s/helm/sha/templates/deployments.yaml` | Kubernetes deployment manifests |
| `k8s/monitoring/prometheus-rules.yaml` | Prometheus alerting rules |
| `clickhouse/schema.sql` | ClickHouse analytics database schema |

---

## `scripts/`

| File | Purpose |
|---|---|
| `backup.sh` | PostgreSQL database backup script |
| `restore.sh` | Database restore from backup |
| `check.py` | System health verification script |
| `verify_restore.py` | Backup integrity verification |

---

## `tests/`

| File | Purpose |
|---|---|
| `test_api.py` | API endpoint integration tests |
| `test_stack.py` | Full stack smoke tests |
| `integration/` | Integration test suite |
| `unit/` | Unit test suite |

---

## Total File Count Summary

| Category | File Count |
|---|---|
| Backend Python files | ~45 |
| Frontend HTML files | 8 |
| ML Service Python files | ~12 |
| Infrastructure files | ~8 |
| Dataset CSV files | ~10 |
| Test files | ~5 |
| Config/root files | ~10 |
| **Total** | **~98 significant files** |
