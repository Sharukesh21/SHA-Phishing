# Business Continuity Plan (BCP)

This document defines how the SHA Phishing Detection System degrades gracefully during partial infrastructure outages and how operators should communicate and manage the system.

## 1. System States

### Fully Operational
- All internal containers (DB, Redis, Backend, ML, NGINX) are healthy.
- External threat-intel APIs (VirusTotal, Google Safe Browsing) are responsive.
- Scans process synchronously (if fast) or asynchronously via Celery (if slow).

### Degraded Mode (Threat Intel Outage)
- **Trigger**: VirusTotal or GSB rate-limits us or suffers an outage.
- **System Behavior**: The Phase 12 architecture automatically catches external timeouts. The system falls back to the **local ML Model** and **heuristic analysis**.
- **User Experience**: Users continue to submit scans and receive verdicts. Accuracy may drop slightly for zero-day domains, but the platform remains online. No manual operator intervention is required.

### Degraded Mode (Redis / Worker Outage)
- **Trigger**: Redis crashes or Celery workers exhaust memory.
- **System Behavior**: Background scanning (Celery) halts. Cache is unavailable.
- **User Experience**: Real-time synchronous scans (via the extension) continue to function but may take slightly longer due to lack of caching. Bulk scans or background incident enrichment will queue up and stall.
- **Operator Action**: Restart Redis/Celery. Tasks are idempotent and will resume processing automatically.

### Read-Only Mode / Maintenance
- **Trigger**: Imminent database maintenance or recovering from a partial corruption incident.
- **System Behavior**: To prevent split-brain data or loss of new incidents during a migration, the application is taken down or forced into a read-only state at the reverse-proxy level (NGINX blocks `POST`, `PUT`, `PATCH`, `DELETE`).
- **User Experience**: Analysts can view historical reports and dashboards, but cannot submit new URLs or update incident statuses. Extension users will see a "Maintenance" warning.

### Unavailable (Total Database / Host Outage)
- **Trigger**: PostgreSQL failure, host failure.
- **Operator Action**: Initiate Disaster Recovery (RTO: 4 hours). 

## 2. Operator Responsibilities During an Outage

1. **Assess the Scope**: Determine if the outage is internal (DB/Redis) or external (Threat Intel). 
2. **Containment**: If data corruption is suspected, STOP the backend containers immediately to prevent the corruption from spreading or overriding valid backups.
3. **Communication**: Update status pages to inform Enterprise SOC teams that SHA is currently operating in Degraded Mode or Offline.
4. **Recovery**: Follow the `RESTORE_RUNBOOK.md`.

## 3. Communication Plan

- **Tier 1 (Critical)**: Platform offline. Notify Enterprise Administrators via emergency contact channels. 
- **Tier 2 (Degraded)**: External integrations failing. Log internally to observability channels (Slack/Teams). Do not alarm end-users unless the degradation exceeds 24 hours.

## 4. Dependencies

- **Database**: PostgreSQL (Hard dependency)
- **Message Broker / Cache**: Redis (Soft dependency - degrades gracefully)
- **External Threat Intel**: VirusTotal, GSB, AbuseIPDB (Soft dependency - falls back to Local ML)
- **Authentication**: JWT/Local DB (Hard dependency) 
