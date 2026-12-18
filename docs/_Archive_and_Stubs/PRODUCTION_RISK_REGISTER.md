# Production Risk Register

| ID | Description | Severity | Impact | Likelihood | Mitigation | Owner | Status | Blocking? |
|---|---|---|---|---|---|---|---|---|
| RISK-01 | Scikit-learn unpinned version warning | Medium | ML model failure on rebuild if sklearn drops pickle compatibility | Low (pinned >1.6.0) | CI/CD ML Regression Gate blocks release if inference fails. Retrain required on breaking update. | MLOps | Mitigated | NO |
| RISK-02 | Threat Intel Rate Limits | Low | APIs return 429, missing enrichment | High | Architecture gracefully degrades to local ML heuristics. Extension caches known hits. | Architecture | Mitigated | NO |
| RISK-03 | Large DOM parsing timeouts | Low | Very heavy target pages might timeout before heuristic extraction finishes | Medium | `SecureScanner` caps payload sizes and enforces strict 10s timeout, returning partial results. | Security | Mitigated | NO |
| RISK-04 | Redis ephemeral loss | Low | Ongoing async scans drop if Redis crashes mid-queue | Very Low | Tasks are idempotent. Users can resubmit. RTO for Redis is < 1 minute via Docker auto-restart. | SRE | Accepted | NO |

**Note**: There are currently ZERO (0) Critical or High severity production blockers remaining after the 15-phase hardening program.
