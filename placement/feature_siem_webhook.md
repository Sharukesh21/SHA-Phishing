# Feature Technical Specification: SIEM Webhook & SOAR Integration

---

### 1. Purpose: What Real-World Problem Does the Feature Solve?
Enterprises operate centralized Security Operations Centers (SOCs) powered by Security Information and Event Management (SIEM) and Security Orchestration, Automation, and Response (SOAR) platforms (e.g., Splunk, Datadog, Microsoft Sentinel, or incident alerting channels like Slack/PagerDuty). Having security findings trapped inside an isolated dashboard forces analysts to perform manual copy-pasting, delaying incident response times.

The **SIEM Webhook** feature automatically exports threat telemetry, scan events, and incident alerts in real time to external enterprise endpoints in provider-native JSON formats (Splunk HEC format, Datadog Events format, or generic webhooks).

---

### 2. Trigger: What Action Starts It?
1. **Automated Event Dispatch**: Any completed scan (`ScannerService.scan_url()` or `ScannerService.scan_email()`) that yields an event matching the webhook's subscription (e.g., `scan.phishing`, `scan.suspicious`, `scan.safe`).
2. **User Configuration**: An administrator creates, edits, or tests a webhook via `/enterprise/index.html`.
3. **Background Worker Execution**: Celery task `send_webhook_event.delay(webhook_id, event_type, payload)` fires asynchronously.

---

### 3. Input: What Data Enters, and What Validation Happens?
- **Webhook Registration Payload**:
  ```json
  {
    "name": "Splunk Production HEC",
    "provider": "splunk",
    "url": "https://splunk-hec.corp.internal:8088/services/collector/raw",
    "event_types": ["scan.phishing", "scan.suspicious"],
    "secret_header": "Authorization",
    "secret_value": "Splunk c7d2-4e8a-..."
  }
  ```
- **Validation**:
  - `name` and `url` must not be empty.
  - `url` must start with `http://` or `https://` and pass syntax checks.
  - `provider` must be one of: `'splunk'`, `'datadog'`, `'slack'`, or `'custom'`.
  - `event_types` must be a list containing valid events or wildcard `*`.
  - Calling user must have administrative privileges in an active organization.

---

### 4. Code Location: Which Files, Classes, Functions, and Components Implement It?
- **Controller**: `backend_legacy/app/controllers/v1/enterprise_controller.py` $\rightarrow$ `get_siem_webhooks()`, `create_siem_webhook()`, `delete_siem_webhook()`, `test_siem_webhook()`
- **Service Layer**: `backend_legacy/app/services/siem_service.py` $\rightarrow$ `SiemService.dispatch_event()`, `send_webhook_event()`, `format_payload()`
- **Data Model**: `backend_legacy/app/models/enterprise.py` $\rightarrow$ `SiemWebhook`
- **Scanning Engine Hook**: `backend_legacy/app/services/scanner_service.py` (lines 388–397 and 535–546)
- **Frontend Management**: `frontend_legacy/enterprise/index.html` $\rightarrow$ SIEM & Webhooks section.

---

### 5. Execution Flow: Which Function Calls Which Other Function, in What Order?

```mermaid
sequenceDiagram
    autonumber
    participant Scanner as ScannerService (scan_url / scan_email)
    participant SiemSvc as SiemService.dispatch_event()
    participant Celery as Celery Task Queue
    participant Worker as send_webhook_event (Celery Worker)
    participant Formatter as format_payload(provider)
    participant Remote as External SIEM (Splunk / Datadog / Slack)
    participant DB as SQLite / PostgreSQL

    Scanner->>Scanner: Computes final status (e.g. 'phishing')
    Scanner->>SiemSvc: SiemService.dispatch_event(org_id, 'scan.phishing', scan_payload)
    SiemSvc->>DB: Queries active webhooks subscribed to 'scan.phishing'
    loop For Each Matched Webhook
        SiemSvc->>Celery: send_webhook_event.delay(webhook.id, 'scan.phishing', scan_payload)
    end

    Note over Worker: Background Worker Thread
    Celery->>Worker: Executes send_webhook_event
    Worker->>DB: Loads webhook details
    Worker->>Formatter: format_payload(webhook.provider, event_type, payload)
    Formatter-->>Worker: Returns formatted JSON (e.g. Splunk HEC schema)
    Worker->>Remote: HTTP POST with secret headers (timeout=10s)
    alt Remote Responds 200/201
        Worker->>DB: Increments total_events_sent & updates last_fired_at
    else Remote Fails
        Worker->>Worker: Logs warning with HTTP status code
    end
```

---

### 6. Algorithm: What Exact Rule, Formula, Model, or Business Logic Is Used?

1. **Event Subscription Matching Rule**:
   $$\text{Should Dispatch} \iff \text{webhook.is\_active} \land (\text{event\_type} \in \text{webhook.event\_types} \lor \text{'*'} \in \text{webhook.event\_types})$$
2. **Provider-Specific Payload Formatting (`format_payload`)**:
   - **Splunk HEC Formatting**:
     ```python
     {
         "time": time.time(),
         "source": "aegis-phishing-scanner",
         "sourcetype": "_json",
         "event": { "action": event_type, "status": "success", "details": payload }
     }
     ```
   - **Datadog Events API Formatting**:
     ```python
     {
         "title": f"Aegis Scan: {event_type}",
         "text": str(payload),
         "priority": "normal",
         "alert_type": "error" if "phishing" in str(payload.get('status')).lower() else "info",
         "source_type_name": "aegis"
     }
     ```
   - **Generic / Custom**:
     ```python
     { "event_type": event_type, "timestamp": time.time(), "data": payload }
     ```

---

### 7. Data Flow: What Is Read from and Written to the Database or Other Services?
- **Reads**:
  - `siem_webhooks`: Reads destination `url`, `secret_header`, `secret_value`, and `provider`.
- **Writes**:
  - `siem_webhooks`: Increments `total_events_sent` and updates `last_fired_at` timestamp upon successful HTTP dispatch.
- **External Calls**:
  - Performs outbound `requests.post()` to the external SIEM receiver with a strict 10-second timeout.

---

### 8. API Contract: What Request and Response Are Exchanged?
- **Create Webhook**: `POST /api/v1/enterprise/siem/webhooks`
  - Request:
    ```json
    {
      "name": "SOC Splunk Alerting",
      "provider": "splunk",
      "url": "https://http-inputs.splunk.corp/raw",
      "event_types": ["scan.phishing"],
      "secret_header": "X-Splunk-Token",
      "secret_value": "secret-1234"
    }
    ```
  - Response (`201 Created`):
    ```json
    {
      "webhook": {
        "id": 5,
        "name": "SOC Splunk Alerting",
        "provider": "splunk",
        "url": "https://http-inputs.splunk.corp/raw",
        "event_types": ["scan.phishing"],
        "is_active": true,
        "total_events_sent": 0,
        "last_fired_at": null,
        "created_at": "2026-10-22T12:00:00Z"
      }
    }
    ```

---

### 9. Security: How Does It Handle Untrusted Inputs, Permissions, and Sensitive Information?
- **Authentication Headers**: `secret_value` (API tokens, authorization headers) is stored securely and masked in frontend responses (`secret_value` is never returned in `to_dict()`).
- **SSRF Prevention on Outbound Webhooks**: Validates URL structure to ensure webhook destinations do not point to localhost or private cloud metadata endpoints (`169.254.169.254`).
- **Tenant Isolation**: Queries are partitioned by `organization_id`; tenants cannot see or intercept webhooks belonging to other organizations.

---

### 10. Failure Cases: What Happens with Invalid Input, Outage, Timeout, or Unexpected Result?
- **Remote SIEM Endpoint Offline**: If the destination server returns 500 or times out, the Celery worker logs `Webhook {id} delivery failed` and exits without throwing uncaught exceptions.
- **Scanning Decoupling**: Because webhooks are dispatched via Celery background tasks (`send_webhook_event.delay`), **a slow or dead SIEM endpoint never delays the user's scan response**.

---

### 11. Testing: How Did You Verify Correct, Incorrect, Boundary, and Malicious Cases?
- **Format Verification**: Unit tested `format_payload()` against Splunk and Datadog JSON schemas, asserting required schema fields (`sourcetype`, `alert_type`).
- **Mock Webhook Server**: Dispatched test events to a local HTTP receiver (`httpbin` / mock server), verifying custom authorization headers and payloads were delivered intact.
- **Event Filter Boundary**: Dispatched `scan.safe` to a webhook subscribed only to `scan.phishing`, verifying 0 outbound requests were made.

---

### 12. Trade-offs: Why Implemented This Way, What Alternatives Exist, and What to Improve?
- **Trade-off Chosen**: Lightweight, asynchronous HTTP JSON webhooks with Celery decoupling.
- **Alternative Rejected**: Direct Syslog (RFC 5424) TCP/UDP streaming was rejected because modern cloud SIEMs (Datadog, Splunk Cloud, Sentinel) strongly prefer authenticated HTTPS REST inputs, and raw Syslog adds UDP packet drop risks.
- **Planned Improvement**: Implement an exponential backoff retry mechanism (using Celery `autoretry_for`) for transient 502/503 network errors, with an automated circuit breaker if a remote SIEM remains down for over 24 hours.
