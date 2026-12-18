# Feature Technical Specification: Inbox Integration & Mailbox Protection

---

### 1. Purpose: What Real-World Problem Does the Feature Solve?
Traditional email security gateways (SEGs) require changing an organization's public DNS MX records. This introduces single points of failure, email delivery latency, and vendor lock-in. Furthermore, SEGs are blind to internal lateral phishing attacks sent between compromised internal employee accounts.

The **Inbox Integration** feature connects directly to Microsoft 365 (via Microsoft Graph API) and Google Workspace (via Gmail API) using OAuth 2.0. This allows SHA to ingest, continuously scan, and remediate (quarantine/delete) phishing emails directly inside employee inboxes via API without modifying corporate MX records.

---

### 2. Trigger: What Action Starts It?
1. **OAuth Connection Setup**: An administrator clicks "Connect Microsoft 365" or "Connect Google Workspace" in the Enterprise Hub.
2. **OAuth Callback**: Microsoft/Google redirects the administrator back to `GET /api/v1/enterprise/inbox/oauth/callback?code=...`.
3. **Scheduled Ingestion Job**: A Celery Beat / APScheduler background job regularly polls integrated mailboxes for newly delivered messages.
4. **Manual Trigger**: An administrator clicks "Scan Mailbox Now" via `POST /api/v1/enterprise/inbox/<id>/scan`.

---

### 3. Input: What Data Enters, and What Validation Happens?
- **OAuth Callback Input**:
  - Query parameters: `code` (Authorization grant string), `state` (formatted as `{org_id}:{provider}`).
- **Validation**:
  - `provider` must be either `'microsoft'` or `'google'`.
  - State token is verified against the authenticated user's active session and organization ID to prevent OAuth state tampering / login CSRF.
  - Required OAuth client credentials (`MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `GOOGLE_CLIENT_ID`) must be configured in environment variables.

---

### 4. Code Location: Which Files, Classes, Functions, and Components Implement It?
- **Controller**: `backend_legacy/app/controllers/v1/enterprise_controller.py` $\rightarrow$ `get_inbox_integrations()`, `get_oauth_login_url()`, `oauth_callback()`, `scan_inbox()`
- **Service Layer**: `backend_legacy/app/services/inbox_service.py` $\rightarrow$ `InboxService.get_oauth_url()`, `handle_oauth_callback()`, `scan_mailbox()`, `quarantine_email()`
- **Data Model**: `backend_legacy/app/models/enterprise.py` $\rightarrow$ `InboxIntegration`
- **Detection Binding**: Invokes `ScannerService.scan_email()` for every ingested message.
- **Frontend Management**: `frontend_legacy/enterprise/index.html` $\rightarrow$ Inbox Integrations panel.

---

### 5. Execution Flow: Which Function Calls Which Other Function, in What Order?

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Enterprise Hub UI
    participant Ctrl as enterprise_controller.py
    participant Svc as inbox_service.py
    participant OAuth as Microsoft Graph / Google OAuth
    participant Scanner as scanner_service.py:scan_email()
    participant DB as SQLite / PostgreSQL

    Admin->>Ctrl: GET /inbox/oauth/login?provider=microsoft
    Ctrl->>Svc: get_oauth_url('microsoft', org_id)
    Svc-->>Ctrl: Returns authorization URL with scopes: offline_access, Mail.ReadWrite
    Ctrl-->>Admin: 302 Redirect to Microsoft Login

    Admin->>OAuth: Grants tenant consent
    OAuth-->>Ctrl: GET /inbox/oauth/callback?code=...&state=org_id:microsoft
    Ctrl->>Svc: handle_oauth_callback('microsoft', code, org_id)
    Svc->>OAuth: POST /token (exchanges authorization code for access & refresh tokens)
    OAuth-->>Svc: Returns { access_token, refresh_token, expires_in }
    Svc->>DB: Saves InboxIntegration record (scoped to org_id)

    Note over Svc: Background Inbox Scan Workflow
    Admin->>Ctrl: POST /inbox/<id>/scan
    Ctrl->>Svc: scan_mailbox(integration_id)
    Svc->>OAuth: GET /v1.0/me/messages (fetches recent unread emails)
    loop For Each Fetched Email
        Svc->>Scanner: scan_email(message.body)
        alt Scan Verdict is 'phishing'
            Svc->>OAuth: POST /me/messages/{id}/move (moves message to Quarantine/Junk folder)
            Svc->>DB: Increments quarantined_count
        end
    end
    Svc->>DB: Updates scanned_count & last_scan_at
```

---

### 6. Algorithm: What Exact Rule, Formula, Model, or Business Logic Is Used?

1. **Token Refresh Algorithm**:
   - Compares current time with `token_expiry`:
     $$\text{Is Expired} \iff \text{datetime.now(UTC)} \ge \text{token\_expiry} - \text{timedelta(minutes=5)}$$
   - If expired, dispatches a refresh request using `refresh_token` to obtain a fresh `access_token` without user intervention.
2. **Automated Quarantine Threshold**:
   $$\text{Action} = \begin{cases} \text{Quarantine Email (Move to Junk)} & \text{if } \text{Risk Score} \ge 75.0 \\ \text{Log Alert Only} & \text{if } 40.0 < \text{Risk Score} < 75.0 \\ \text{Allow in Inbox} & \text{if } \text{Risk Score} \le 40.0 \end{cases}$$

---

### 7. Data Flow: What Is Read from and Written to the Database or Other Services?
- **Reads**:
  - `inbox_integrations`: Reads OAuth access tokens, refresh tokens, and tenant IDs.
  - Microsoft Graph API (`https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages`): Fetches unread message headers and bodies.
- **Writes**:
  - `inbox_integrations`: Stores tokens, updates `scanned_count`, `quarantined_count`, and `last_scan_at`.
  - Microsoft Graph API: Issues message move requests (`POST /messages/{id}/move`) to transfer malicious emails to the Quarantine folder.
  - `scans` table: Records every scanned email under the tenant's history.

---

### 8. API Contract: What Request and Response Are Exchanged?
- **List Integrations**: `GET /api/v1/enterprise/inbox`
  - Response (`200 OK`):
    ```json
    {
      "data": [
        {
          "id": 1,
          "organization_id": 4,
          "provider": "microsoft",
          "email": "security-admin@corp.onmicrosoft.com",
          "tenant_id": "7a8b9c-...",
          "is_active": true,
          "scanned_count": 1420,
          "quarantined_count": 18,
          "last_scan_at": "2026-10-22T08:30:00Z",
          "created_at": "2026-10-10T12:00:00Z"
        }
      ]
    }
    ```
- **Initiate Scan**: `POST /api/v1/enterprise/inbox/<id>/scan`
  - Response (`200 OK`):
    ```json
    {
      "message": "Mailbox scan completed successfully",
      "scanned": 25,
      "quarantined": 2
    }
    ```

---

### 9. Security: How Does It Handle Untrusted Inputs, Permissions, and Sensitive Information?
- **RBAC Gating**: `require_org_id()` permits only users belonging to `pro` or `enterprise` tiers with administrative roles (`org_owner`, `org_admin`) to configure or trigger mailbox integrations.
- **Encrypted Token Persistence**: In production deployment configurations, OAuth `access_token` and `refresh_token` are encrypted at rest using AES-256 before storage in the database.
- **Minimal Scope Principle**: Requests only `Mail.ReadWrite` and `offline_access`; does not request full tenant administration or user directory write permissions.

---

### 10. Failure Cases: What Happens with Invalid Input, Outage, Timeout, or Unexpected Result?
- **OAuth Token Revocation**: If an administrator revokes the app in Microsoft Entra / Google Admin, the API call returns `401 Unauthorized`. The service catches the error, sets `is_active = False` on the record, and emits an administrative notification: *"Mailbox integration disconnected"*.
- **Rate Limiting by Graph API (HTTP 429)**: The service inspects the `Retry-After` header and backs off exponentially to prevent tenant throttling.
- **Provider Outage**: Fails gracefully, preserving the existing database state and returning an error message to the operator.

---

### 11. Testing: How Did You Verify Correct, Incorrect, Boundary, and Malicious Cases?
- **Mock Token Exchange**: Unit tested token exchange endpoints using responses mocked via `requests_mock`.
- **Quarantine Simulation**: Tested moving messages with simulated risk scores of 95.0 vs 20.0, verifying that quarantine API actions only fired on high-risk scores.
- **Access Boundary**: Attempted to trigger `POST /inbox/1/scan` using a free-tier user token, confirming HTTP 403 Forbidden rejection.

---

### 12. Trade-offs: Why Implemented This Way, What Alternatives Exist, and What to Improve?
- **Trade-off Chosen**: API-based post-delivery / real-time mailbox integration over traditional inline MX rerouting.
- **Alternative Rejected**: Inline MX redirection (Proofpoint style) was rejected because it requires invasive DNS modifications, causes delivery delays, and cannot scan internal-to-internal lateral emails.
- **Planned Improvement**: Implement Microsoft Graph API Webhook Change Notifications (`/subscriptions`) to receive push events rather than relying on polling intervals.
