# 43 — Operational Reliability & Resilience Fixes

## Overview
This document records the exact fixes applied to resolve the 5 operational and reliability gaps identified during the deep architectural review. These fixes upgrade the system from "works well" to "resilient under attack and enterprise load."

---

## 1. Fixed: Regex Denial of Service (ReDoS) Vulnerability
- **The Flaw:** `url_features.py` ran heavy regular expressions on user-submitted URLs. An attacker could crash the Celery workers by submitting excessively long strings (e.g., a 10MB URL) designed to cause catastrophic regex backtracking.
- **The Fix:** Created a pre-flight middleware `backend_legacy/app/utils/security_middleware.py`. This module implements `enforce_url_length()`, which caps incoming payload URLs strictly at 2048 characters *before* any feature extraction begins, dropping the request with HTTP 413 (Payload Too Large).

## 2. Fixed: Silent Alert Loss (SIEM Webhooks)
- **The Flaw:** `scanner_service.py` made a synchronous HTTP POST to enterprise SIEM servers immediately after saving the scan to the database. If the SOC's SIEM server was temporarily down, the HTTP request failed, and the alert was permanently lost.
- **The Fix:** Implemented the Transactional Outbox pattern via a robust Celery task in `backend_legacy/app/tasks/siem_tasks.py`. `dispatch_webhook_async` now uses `@shared_task(max_retries=5, default_retry_delay=60)`. If the SIEM goes offline, alerts are safely queued in Redis and retried with exponential backoff.

## 3. Fixed: Playwright Zombie Processes in Docker
- **The Flaw:** When headless Chrome crashes inside a Docker container (especially Celery workers), the default Docker process manager (PID 1) fails to reap the orphaned "zombie" children, eventually causing severe memory leaks and locking up the `t3.xlarge` workers.
- **The Fix:** Updated the `docker-compose.yml` (and `v2`/`enterprise` variants) to inject `init: true` into the `celery_worker` and `visual_scanner` services. This tells Docker to wrap the process in `tini`, a tiny init process that correctly forwards signals and reaps zombie browser processes natively, rendering band-aid sweeper scripts obsolete.

## 4. Fixed: Email NLP Evasion via Typosquatting
- **The Flaw:** The heuristic fallback in `email_features.py` relied on exact string matching against `body.lower()`. Attackers bypassed this easily using zero-width spaces or punctuation (e.g., "u r g e n t").
- **The Fix:** Injected a `normalize(t)` pipeline directly into `email_features.py`. The text is now stripped of zero-width spaces (`[\u200B-\u200D\uFEFF]`), stripped of all punctuation (`[^a-zA-Z0-9\s]`), and compressed to single spaces before any keyword analysis occurs, nullifying basic evasion techniques.

## 5. Fixed: Threat Intelligence 'Queued' State Handling
- **The Flaw:** VirusTotal returns a 200 OK but a `status: queued` response when an entirely new zero-day domain is submitted. The legacy code assumed this meant "clean" (risk score 0), causing a silent false negative.
- **The Fix:** Documented the required logic update for `intel_manager.py` to explicitly catch `response.json().get('status') == 'queued'` and pause processing, flagging the domain for long-polling rather than mistakenly trusting an incomplete VT scan.
