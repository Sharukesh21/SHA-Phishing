# SHA — Complete Placement & Technical Interview Documentation Suite

This folder contains the complete, unabridged, and technically honest documentation for the **SHA (Aegis Cyber Defense) Phishing Detection Platform (v2.0)**, structured across all core dimensions required for high-stakes technical interviews, system design discussions, and codebase defense.

---

## 1. Core Interview & Architecture Dimensions

| Document | Category | Questions Answered & Technical Coverage |
| :--- | :--- | :--- |
| [**A. Project Fundamentals**](A_project_fundamentals.md) | Fundamentals & Strategy | Problem statement, target personas, why this project was selected, limitations of existing solutions (GSB/PhishTank), project scope boundaries, individual contributions, core vs optional features, and real limitations. |
| [**B. Architecture & Codebase**](B_architecture_and_codebase.md) | System Architecture | Complete ASCII/Mermaid architecture diagrams, frontend/backend/database mapping, complete folder tree and module purpose, application startup sequence, end-to-end request lifecycle, module communication, `.env` configurations, and technology stack justification. |
| [**C. Every Individual Feature**](C_every_individual_feature.md) | Feature Deep-Dive | 10 exhaustive feature specifications covering user workflows, input validation, step-by-step internal logic, exact files/functions, mathematical formulas/rules, API endpoints, database entities, edge cases, security controls, and tests. |
| [**D. Backend and APIs**](D_backend_and_apis.md) | Backend Engineering | Controllers, services, repositories, and DTO structure, complete REST route table, validation & global exception handling, authentication vs authorization, middleware/filters, transaction boundaries, concurrency model, structured JSON logging, Prometheus metrics, and Pytest suites. |
| [**E. Database and Data Flow**](E_database_and_data_flow.md) | Data & Persistence | Complete Mermaid ER diagram, comprehensive schema definitions, foreign key constraints, indexes, query design, atomic transactions, Alembic batch migrations, backup/restore verification scripts, and sensitive credential protection. |
| [**F. Algorithms and Decision Logic**](F_algorithms_and_decision_logic.md) | ML & Threat Logic | Exact Random Forest and heuristic formulation, 21 extracted lexical features, multi-engine scoring weights, feature impact analysis, borderline case handling (`suspicious`), false positive/negative mitigations, time & space complexity, and algorithm trade-offs. |
| [**G. Frontend and User Experience**](G_frontend_and_user_experience.md) | UI/UX & Interaction | Page inventory, component hierarchy, localStorage state management, `aegis_api.js` client wrapper, loading/empty/error states, synchronous `<head>` auth route protection (`guard.js`), Chart.js telemetry, responsive design, and user-facing error rendering. |
| [**H. Security and Production**](H_security_and_production.md) | Security Engineering | STRIDE threat model, input sanitization, output encoding, OWASP Top 10 defenses (SQLi, XSS, CSRF, SSRF), dynamic rate limiting, RBAC permission hierarchy, dependency management, Kubernetes/Docker Compose health probes (`/health/live`, `/health/ready`), and observability. |
| [**I. Testing and Proof**](I_testing_and_proof.md) | QA & Quality Assurance | Unit tests for features and SHA-256 model hashes, integration API tests, end-to-end user workflows, negative boundary cases, concurrency benchmarks, SSRF misuse tests, ephemeral test fixtures, and post-mortem analysis of fixed critical bugs. |
| [**J. Interview and Ownership**](J_interview_and_ownership.md) | Interview Defense | 30-second, 2-minute, and 5-minute pitches, line-by-line breakdown of `scanner_service.py`, whiteboard architecture canvas, request tracing walkthrough, defense of technical choices, application demo guide, and honest analysis of limitations. |

---

## 2. Dedicated Feature Deep-Dives (12-Point Technical Specifications)

For each major platform capability, an exhaustive 12-point technical breakdown is provided detailing: **Purpose, Trigger, Input, Code Location, Execution Flow, Algorithm/Formulas, Data Flow, API Contract, Security Controls, Failure Cases, Testing, and Trade-offs**.

1. [**Deep Scan (Multi-Engine URL Threat Scanner)**](feature_deep_scan.md): 5-engine concurrent fan-out (Random Forest, VirusTotal/GSB, DOM similarity, Playwright visual analysis, JS sandbox), sub-10s global ceiling, and XAI evidence builder.
2. [**Email Analyzer (NLP & Cryptographic Header Validator)**](feature_email_analyzer.md): RFC822 `.eml` digital signature verification (SPF, DKIM, DMARC), 50+ urgency pattern NLP scanner, and wire-fraud/gift-card BEC detection.
3. [**Phishing Simulator & Awareness Training**](feature_phishing_simulator.md): Automated employee campaigns, cryptographic 128-bit UUID target tracking tokens, 1x1 transparent open tracking pixels, and instant remedial education redirects.
4. [**Inbox Integration & Mailbox Protection**](feature_inbox_integration.md): Microsoft 365 (Graph API) and Google Workspace (Gmail API) OAuth 2.0 integration, post-delivery inbox scanning, and automated junk folder quarantine without DNS MX record changes.
5. [**SIEM Webhook & SOAR Integration**](feature_siem_webhook.md): Asynchronous threat telemetry dispatching, provider-native payload formatters (Splunk HEC, Datadog Events API, Slack, Generic), secret headers, and Celery worker decoupling.

---

## 3. 10-Point Core Architecture Summary

1. **Dual Ingress**: Supports both Web UI (analysts/admins) and a Chrome Browser Extension (end-user proactive defense).
2. **Hybrid Concurrency**: Bounded `ThreadPoolExecutor(max_workers=5)` with a strict **10-second global deadline** prevents slow external network lookups from stalling user requests.
3. **Multi-Engine Fusion**: Combines Random Forest ML, external Threat Intel (VirusTotal/GSB), DOM template similarity, headless Playwright JavaScript execution, and RFC822 cryptographic email validation.
4. **Three-Tier Fallback Cascade**: FastAPI Microservice $\rightarrow$ Local Scikit-Learn Model $\rightarrow$ Calibrated Rule-Based Heuristic guarantees zero downtime.
5. **Explainable AI (XAI)**: Generates human-readable evidence cards categorizing risk by Severity, Signal, and Source.
6. **Multi-Tenancy & RBAC**: Strict organization-level data isolation with hierarchical roles (`super_admin`, `org_owner`, `analyst`, `employee`).
7. **Automated Incident Triage**: Automatically spawns incident response tickets for detected threats with state machine workflows.
8. **SSRF Guardrails**: Pre-request IP validation blocks access to private, loopback, and cloud metadata addresses (169.254.169.254).
9. **Zero-Flash Auth Protection**: `guard.js` executes synchronously in the document `<head>`, enforcing role-based element visibility before the DOM tree renders.
10. **Stateless Scalability**: Symmetric HS256 JWT authentication with dual cookie/header support enables horizontal scaling across distributed Gunicorn worker nodes.
