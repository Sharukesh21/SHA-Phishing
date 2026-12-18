# Feature Technical Specification: Phishing Simulator & Awareness Training

---

### 1. Purpose: What Real-World Problem Does the Feature Solve?
Technical defenses alone cannot eliminate human error. Employees frequently succumb to targeted spear-phishing or credential lures. To satisfy enterprise compliance mandates (SOC 2, ISO 27001, HIPAA), organizations must conduct controlled phishing simulations to identify vulnerable departments, measure click rates, and automatically assign training before a real breach occurs.

The **Phishing Simulator** allows security administrators to launch realistic, tracked phishing campaigns against internal employees, track opens and clicks in real time, and trigger remedial training without risking corporate network security.

---

### 2. Trigger: What Action Starts It?
1. **User Action**: An organization administrator creates and launches a campaign via the Enterprise Hub (`/enterprise/index.html`).
2. **REST API Request**: `POST /api/v1/enterprise/simulations` creates a campaign; `POST /api/v1/enterprise/simulations/<id>/launch` dispatches emails.
3. **Target Interaction (Webhook/HTTP Trigger)**:
   - An employee opens the email $\rightarrow$ browser loads the tracking pixel via `GET /api/v1/enterprise/simulations/track/open/<token>`.
   - An employee clicks the simulated link $\rightarrow$ browser requests `GET /api/v1/enterprise/simulations/track/click/<token>`.

---

### 3. Input: What Data Enters, and What Validation Happens?
- **Campaign Creation Payload**:
  ```json
  {
    "name": "Q4 IT MFA Upgrade Simulation",
    "template": "IT Security Alert",
    "targets": ["john.doe@company.com", "sarah.smith@company.com"]
  }
  ```
- **Validation**:
  - `name` cannot be blank.
  - `template` must match a recognized template in `phishing_templates.json` (defaults to `"IT Security Alert"`).
  - Target emails are deduplicated and validated against basic email regex.
  - User creating the campaign must hold an `org_owner` or `org_admin` role in a paid organization tier.

---

### 4. Code Location: Which Files, Classes, Functions, and Components Implement It?
- **Controller**: `backend_legacy/app/controllers/v1/enterprise_controller.py` $\rightarrow$ `create_simulation_campaign()`, `launch_simulation_campaign()`, `track_open()`, `track_click()`
- **Service Layer**: `backend_legacy/app/services/simulation_service.py` $\rightarrow$ `SimulationService`, `_send_emails_only()`, `get_email_template()`
- **Data Models**: `backend_legacy/app/models/enterprise.py` $\rightarrow$ `SimulationCampaign`, `SimulationTarget`
- **Template Store**: `backend_legacy/app/config/phishing_templates.json`
- **Frontend Management**: `frontend_legacy/enterprise/index.html`

---

### 5. Execution Flow: Which Function Calls Which Other Function, in What Order?

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Enterprise Hub UI
    participant Ctrl as enterprise_controller.py
    participant Svc as simulation_service.py
    participant DB as SQLite / PostgreSQL
    participant SMTP as SMTP Mail Server (SendGrid/Relay)
    participant Employee as Employee Mailbox / Browser

    Admin->>Ctrl: POST /api/v1/enterprise/simulations (name, template, targets)
    Ctrl->>Svc: SimulationService.create_campaign(...)
    Svc->>DB: Creates SimulationCampaign & SimulationTarget records (with unique tokens)
    Admin->>Ctrl: POST /api/v1/enterprise/simulations/<id>/launch
    Ctrl->>Svc: launch_campaign(campaign_id)
    Svc->>Svc: _send_emails_only(campaign_id) via SMTP
    Svc->>SMTP: Sends emails with injected tracking pixel and click URLs
    Svc->>DB: Updates campaign status to 'running'

    Note over Employee: Employee interacts with simulation
    Employee->>Ctrl: GET /track/open/<token>
    Ctrl->>Svc: record_open(token) -> updates email_opened_at & returns 1x1 transparent GIF
    Employee->>Ctrl: GET /track/click/<token>
    Ctrl->>Svc: record_click(token) -> sets link_clicked_at = NOW()
    Ctrl->>Employee: Redirects to educational landing page ("You clicked a simulated phishing link!")
```

---

### 6. Algorithm: What Exact Rule, Formula, Model, or Business Logic Is Used?

1. **Unique Target Token Generation**:
   $$\text{tracking\_token} = \text{uuid.uuid4().hex} \quad (\text{Cryptographically random 32-character string})$$
2. **Dynamic URL Injection**:
   - Tracking Pixel: `{BASE_URL}/api/v1/enterprise/simulations/track/open/{target.tracking_token}`
   - Simulation Link: `{BASE_URL}/api/v1/enterprise/simulations/track/click/{target.tracking_token}`
3. **Aggregate Metric Calculations (`SimulationCampaign.to_dict`)**:
   $$\text{Click Rate (\%)} = \text{round}\left( \frac{\text{links\_clicked}}{\max(1, \text{emails\_sent})} \times 100,\; 1 \right)$$
   $$\text{Open Rate (\%)} = \text{round}\left( \frac{\text{emails\_opened}}{\max(1, \text{emails\_sent})} \times 100,\; 1 \right)$$

---

### 7. Data Flow: What Is Read from and Written to the Database or Other Services?
- **Reads**:
  - `simulation_campaigns`: Reads campaign details and target lists.
  - `simulation_targets`: Queries target record by indexed `tracking_token`.
  - `.env`: Dynamically reads `SMTP_SERVER`, `SMTP_PORT`, `SMTP_USER`, and `SMTP_PASSWORD`.
- **Writes**:
  - `simulation_campaigns`: Updates `emails_sent`, `emails_opened`, `links_clicked`, `status` (`running` $\rightarrow$ `completed`), and `completed_at`.
  - `simulation_targets`: Updates `email_opened_at`, `link_clicked_at`, and `training_sent`.

---

### 8. API Contract: What Request and Response Are Exchanged?
- **Create Campaign**: `POST /api/v1/enterprise/simulations`
  - Request: `{"name": "Payroll Check", "template": "payroll", "targets": ["a@corp.com", "b@corp.com"]}`
  - Response (`201 Created`):
    ```json
    {
      "campaign": {
        "id": 12,
        "name": "Payroll Check",
        "status": "draft",
        "total_targets": 2,
        "emails_sent": 0,
        "click_rate": 0.0,
        "created_at": "2026-10-22T10:00:00Z"
      }
    }
    ```
- **Track Click**: `GET /api/v1/enterprise/simulations/track/click/<token>`
  - Response (`200 OK` or `302 Found`): Redirects browser to landing page notifying the employee that this was an authorized simulation and offering a 3-minute remedial training module.

---

### 9. Security: How Does It Handle Untrusted Inputs, Permissions, and Sensitive Information?
- **Safe HTML Output**: Tracking links use standardized HTML templates from trusted internal files; target email inputs are HTML-escaped.
- **Tenant Scope Enforcement**: `require_org_id()` ensures only organization administrators can create campaigns or view results for their employees.
- **Token Unpredictability**: Target tokens are 128-bit UUIDs, preventing attackers or employees from guessing other users' tracking tokens.
- **SMTP Credentials**: Loaded dynamically from environment variables, never hardcoded or exposed in API responses.

---

### 10. Failure Cases: What Happens with Invalid Input, Outage, Timeout, or Unexpected Result?
- **SMTP Server Unreachable**: If connection to the relay server fails or authentication fails, the error is logged; campaign status marks failed count without corrupting target database states.
- **Duplicate Opens/Clicks**: Idempotent operations: if an employee clicks the link three times, `link_clicked_at` records the initial timestamp and increments click counter without creating duplicate targets.
- **Unknown Tracking Token**: Returns standard 404 response without exposing system information.

---

### 11. Testing: How Did You Verify Correct, Incorrect, Boundary, and Malicious Cases?
- **Dispatch Testing**: Verified end-to-end SMTP dispatch using local debugging mail servers (`aiosmtpd`).
- **Token Verification**: Tested hitting `/track/open/<token>` with valid and invalid tokens, verifying 1x1 GIF binary response and database timestamp updates.
- **Metrics Calculation**: Tested campaigns with 0 sent emails, verifying that `click_rate` cleanly returns `0.0%` without division-by-zero exceptions.

---

### 12. Trade-offs: Why Implemented This Way, What Alternatives Exist, and What to Improve?
- **Trade-off Chosen**: Lightweight built-in SMTP engine and JSON-based templates rather than relying on external third-party simulation SaaS APIs (KnowBe4, GoPhish).
- **Alternative Rejected**: Using external vendor webhooks was rejected to keep the platform fully self-contained and operable in private corporate networks.
- **Planned Improvement**: Introduce automated scheduling with randomized send windows (drip campaigns) so employees in the same office do not receive identical simulation emails at the exact same second.
