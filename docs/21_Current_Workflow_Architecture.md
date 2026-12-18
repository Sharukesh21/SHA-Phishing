# 21 — Current Working Workflow Architecture

## End-to-End System Workflow

This document outlines the exact request lifecycle, data flow, and architecture of the current V2.0 Enterprise implementation.

### Architecture Diagram

```mermaid
flowchart TD
    %% Client Layer
    User((User)) --> |URL or .eml| Client[Web Dashboard / Chrome Extension]
    Client --> |POST /api/scan| Gateway[Flask API Gateway]

    %% Security Layer
    Gateway --> SSRF[SSRF & DNS Validator]
    SSRF -- Blocked --> Reject[400 Bad Request]
    SSRF -- Passed --> Orchestrator[Scanner Service]

    %% Processing Layer (Concurrent)
    Orchestrator --> |Sync/ThreadPool| ML[ML Engine: Feature Extraction + Voting Classifier]
    Orchestrator --> |Sync/ThreadPool| Intel[Threat Intel: VirusTotal API]
    
    %% Async Celery Layer
    Orchestrator --> |Async Enqueue| Redis[(Redis Message Broker)]
    Redis --> Celery[Celery Worker Queue 'sha.visual']
    Celery --> Playwright[Playwright JS Sandbox & visual pHash]
    
    %% Email specific
    Orchestrator --> |If Email Request| NLP[DistilBERT NLP & DKIM/SPF Crypto Check]

    %% Aggregation & Storage
    ML --> Aggregator[Risk Scoring Engine]
    Intel --> Aggregator
    Playwright --> Aggregator
    NLP --> Aggregator

    Aggregator --> DB[(PostgreSQL Database)]
    DB --> Explain[Explainable AI Generator]
    Explain --> Client
    
    %% Background DataOps
    PhishTank[External Threat Feeds] --> |Celery Beat| Ingester[threat_feed_ingester.py]
    Ingester --> SQLite[(SQLite Training DB)]
    SQLite --> |Nightly| Retrain[auto_retrain.py]
    Retrain --> |Promotes new model| ML
```

### Step-by-Step Execution Flow

#### 1. Ingestion & Security Check
When a payload is submitted, it immediately hits the `secure_http.py` middleware. The system resolves the DNS of the target URL. If the IP maps to a private internal network (e.g., AWS Metadata IP `169.254.169.254` or `127.0.0.1`), the request is aggressively rejected to prevent Server-Side Request Forgery (SSRF) attacks against the deployment infrastructure.

#### 2. Synchronous Thread Pool (Fast Tasks)
If the URL is safe to fetch, `scanner_service.py` spawns a `ThreadPoolExecutor`. It concurrently runs the URL through the Scikit-Learn Machine Learning model (extracting 20 lexical features like entropy and length) and queries the VirusTotal API.

#### 3. Asynchronous Delegation (Heavy Tasks)
Because rendering full web pages via headless browsers would cause out-of-memory (OOM) crashes on the main API server, the visual scraping job is written to **Redis**. A physically separate **Celery Worker** picks up the job. Restricted by a `threading.Semaphore(3)` to prevent RAM exhaustion, it launches Chromium via Playwright, executes the page's JavaScript to catch obfuscated malware droppers, and takes a screenshot for visual brand spoofing detection.

#### 4. Aggregation & Persistence
Once all concurrent threads and background Celery tasks return their individual risk vectors, the scoring engine calculates a final weighted risk score (0-100). The full scan context is persisted to the **PostgreSQL** relational database, and an "Explainable AI" summary is returned to the user interface.

#### 5. Automated DataOps (Background Loop)
Completely decoupled from user traffic, Celery Beat runs `threat_feed_ingester.py` on a schedule to pull newly discovered phishing URLs from global feeds (like PhishTank and OpenPhish). Every night, `auto_retrain.py` evaluates the live Random Forest model against this new SQLite data and automatically promotes a newly trained model to production if it surpasses current accuracy thresholds.
