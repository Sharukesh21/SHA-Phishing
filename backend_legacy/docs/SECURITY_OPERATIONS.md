# Enterprise Security Operations & Incident Management

## Overview
The Phase 9 SOC (Security Operations Center) layer builds an enterprise incident lifecycle around the existing phishing detection engine. 

Instead of alerting on every single raw scan, the platform now automatically deduplicates related events and routes them into actionable **Incidents**.

## Incident Lifecycle
Incidents strictly follow this state machine to prevent invalid analyst workflows:
- **NEW**: Initially created from a suspicious or phishing scan.
- **ACKNOWLEDGED**: Analyst has taken ownership.
- **INVESTIGATING**: Active investigation underway.
- **CONTAINMENT**: Active response actions are being prepared/executed.
- **RESOLVED**: Incident handled (records resolution time).
- **FALSE_POSITIVE**: Analyst confirmed detection was benign.

*Reopening an incident clears its `resolved_at` timestamp and returns it to `INVESTIGATING`.*

## Automation & Deduplication
- Automatically created only for scans resulting in `suspicious` or `phishing` verdicts.
- Automatically derives `severity` and `priority` from the scanner risk score.
- **Deduplication Window**: If an open incident already exists for a given target within the same organization created in the last 24 hours, new scans are silently correlated to it rather than spamming the SOC queue.

## Evidence & Traceability
- Incidents store foreign-key relations to their triggering `Scan`.
- Analysts can post append-only notes to the timeline via `POST /api/incidents/<id>/notes`.

## RBAC and Multi-tenancy
- Analysts can only view and update incidents belonging to their `organization_id`.
- IDOR vulnerabilities are explicitly blocked at the API level (e.g. attempting to update a valid incident ID that belongs to another organization returns a 404/403).

## SIEM Webhook Integration
State changes automatically dispatch webhooks via the existing `SiemService`:
- `incident.created`: Sent when an incident is instantiated.
- `incident.updated`: Sent when an incident's status, severity, or priority changes.

## Audit Logging
The `AuditLog` table immutably tracks all sensitive actions:
- `incident.created`
- `incident.updated` (includes the exact diff in `event_metadata`)
- `incident.note_added`

## Frontend UI Requirements (Integration Guidelines)
When hooking up the `/api/incidents` REST endpoints to the dashboard:
1. Ensure the incident queue respects pagination.
2. Filter out `RESOLVED` and `FALSE_POSITIVE` by default in the active queue.
3. Display the severity using accessible, non-color-only indicators (e.g. text labels "High", "Critical").
4. Pull the original detection explanation by fetching the associated `scan.details.explanation` from the incident object.
