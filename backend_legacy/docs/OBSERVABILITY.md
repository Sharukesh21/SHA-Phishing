# Phase 11: Production Observability & Monitoring

## Overview
Phase 11 establishes a robust, enterprise-grade observability layer for the SHA Phishing Detection System. This update provides deep operational visibility without disrupting the core detection engine or degrading performance. The implementation aligns with modern SRE practices, relying on structured logging, dependency-aware health probes, and Prometheus-compatible metrics.

## 1. Structured Logging & Context Correlation
- **JSON Formatting:** Converted the application root logger to output structured JSON using `python-json-logger`. This ensures logs are immediately indexable by aggregators (ELK, Datadog, Splunk).
- **Request Correlation:** Injected a `RequestContextFilter` that extracts or generates an `X-Request-ID` and attaches it to the Flask global context (`g`). Every log emitted during a request lifecycle automatically includes this `request_id`, as well as `method` and `path`, enabling end-to-end tracing.
- **Header Propagation:** The `X-Request-ID` is safely injected into HTTP response headers, allowing external systems to correlate logs with specific user sessions.
- **Slow Request Detection:** Requests exceeding the `SLOW_REQUEST_THRESHOLD_MS` configuration are logged as `WARNING` level events, providing immediate visibility into API performance bottlenecks.

## 2. PII & Secret Redaction
- **Log Scrubber:** Implemented a `RedactingFormatter` that inspects the log dictionary before serialization.
- **Key-Based Redaction:** Automatically scrubs values for sensitive keys, including `password`, `token`, `access_token`, `refresh_token`, `api_key`, `secret`, `cookie`, and `authorization`.
- **URL Parameter Redaction:** Detects and scrubs sensitive query parameters directly embedded within logged URL strings to prevent accidental leakage in access logs.

## 3. Dependency-Aware Health Probes
Introduced a dedicated `health` blueprint (`/health`) designed for Kubernetes or load-balancer orchestration:
- **Liveness (`/health/live`):** A lightweight probe that strictly validates whether the Flask worker process is alive. It intentionally avoids checking dependencies to prevent cascading restarts during database slowdowns.
- **Readiness (`/health/ready`):** A more rigorous probe that executes a lightweight query against the database and pings Redis (if configured). Crucially, if Redis is unavailable, the readiness endpoint reports a `degraded` status (HTTP 200) rather than failing, since Redis is an optional cache layer, whereas database failure results in `unhealthy` (HTTP 503).
- **Detailed Health (`/health/detail`):** An internal endpoint providing a complete breakdown of component health, including Celery worker counts.

## 4. Application Metrics (Prometheus)
Leveraging the existing `prometheus-flask-exporter` architecture, we introduced deep operational metrics using `prometheus_client`:
- **Scan Telemetry:** Tracked total scans (`sha_scans_total`), processing latency (`sha_scan_duration_seconds`), and scan failures (`sha_scan_failures_total`) categorized by `scan_type` (URL/Email), `status`, and `ml_source`.
- **Worker Telemetry:** Added `sha_worker_tasks_total` counters to the Celery asynchronous background tasks to monitor success and failure rates independent of the HTTP edge.
- **Threat Intelligence Telemetry:** Tracked external provider health with `sha_threat_intel_requests_total` and `sha_threat_intel_duration_seconds`, tagged by provider (e.g., VirusTotal). This enables alerting when third-party APIs experience rate limiting or timeouts.

## 5. Architectural Safety
- **Non-Disruptive:** Metrics collection functions are wrapped in fail-safes; if the metrics subsystem fails, it silently recovers and continues processing the scan. Observability never blocks detection.
- **Configuration Driven:** Introduced `OBSERVABILITY_ENABLED`, `METRICS_ENABLED`, `LOG_FORMAT`, `LOG_LEVEL`, and `SLOW_REQUEST_THRESHOLD_MS` to `.env.example` and `settings.py`, allowing dynamic operational tuning per environment.
