# E. Database and Data Flow — Architecture & Persistence

---

## 1. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : "employs"
    ORGANIZATIONS ||--o{ SCANS : "owns"
    ORGANIZATIONS ||--o{ INCIDENTS : "manages"
    ORGANIZATIONS ||--o{ API_KEYS : "issues"
    ORGANIZATIONS ||--o{ INBOX_INTEGRATIONS : "connects"
    ORGANIZATIONS ||--o{ SIMULATION_CAMPAIGNS : "runs"
    ORGANIZATIONS ||--o{ SIEM_WEBHOOKS : "configures"

    USERS ||--o{ SCANS : "submits"
    USERS ||--o{ API_KEYS : "creates"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ INCIDENT_NOTES : "writes"

    SCANS ||--o| INCIDENTS : "triggers"
    INCIDENTS ||--o{ INCIDENT_NOTES : "contains"
    SIMULATION_CAMPAIGNS ||--o{ SIMULATION_TARGETS : "targets"

    ORGANIZATIONS {
        int id PK
        string name
        string billing_email
        string tier
        string razorpay_customer_id
        string razorpay_subscription_id
        boolean is_active
        datetime created_at
    }

    USERS {
        int id PK
        int organization_id FK
        string username UK
        string email UK
        string password_hash
        string auth_provider
        string role
        string tier
        boolean is_active
        json preferences
        datetime created_at
        datetime last_login
    }

    SCANS {
        int id PK
        int organization_id FK
        int user_id FK
        string target
        string scan_type
        float risk_score
        string status
        json details
        datetime created_at
    }

    INCIDENTS {
        int id PK
        int organization_id FK
        int scan_id FK
        string title
        text description
        string status
        string severity
        string priority
        int assignee_id FK
        text resolution_reason
        datetime created_at
        datetime updated_at
        datetime resolved_at
    }

    SIMULATION_CAMPAIGNS {
        int id PK
        int organization_id FK
        int created_by FK
        string name
        string template
        string status
        int total_targets
        int emails_sent
        int emails_opened
        int links_clicked
        datetime scheduled_at
        datetime completed_at
        datetime created_at
    }

    SIMULATION_TARGETS {
        int id PK
        int campaign_id FK
        string email
        string name
        string tracking_token UK
        boolean training_sent
        datetime email_sent_at
        datetime email_opened_at
        datetime link_clicked_at
    }
```

---

## 2. Tables, Columns, Keys, and Constraints

### Primary Relational Tables

#### 1. `organizations`
- `id` (Integer, Primary Key)
- `name` (String(100), NOT NULL)
- `billing_email` (String(120), NOT NULL)
- `razorpay_customer_id` (String(50), UNIQUE, Nullable)
- `razorpay_subscription_id` (String(50), UNIQUE, Nullable)
- `tier` (String(20), Default: `'free'`) — `free`, `pro`, `enterprise`
- `is_active` (Boolean, Default: True)
- `created_at` (DateTime, Default: UTC Now)

#### 2. `users`
- `id` (Integer, Primary Key)
- `organization_id` (Integer, Foreign Key $\rightarrow$ `organizations.id`, Nullable)
- `username` (String(80), UNIQUE, NOT NULL)
- `email` (String(120), UNIQUE, NOT NULL)
- `password_hash` (String(128), Nullable) — Nullable for OAuth-only users
- `auth_provider` (String(50), Default: `'local'`) — `'local'`, `'google'`
- `role` (String(20), Default: `'employee'`) — `'super_admin'`, `'org_owner'`, `'org_admin'`, `'analyst'`, `'employee'`
- `tier` (String(20), Default: `'free'`)
- `is_active` (Boolean, Default: True)
- `preferences` (JSON, Nullable) — Stores extension allowlists, dark mode, alert thresholds
- `created_at` (DateTime, Default: UTC Now)
- `last_login` (DateTime, Nullable)

#### 3. `scans`
- `id` (Integer, Primary Key)
- `organization_id` (Integer, Foreign Key $\rightarrow$ `organizations.id`, Indexed, Nullable)
- `user_id` (Integer, Foreign Key $\rightarrow$ `users.id`, Indexed, Nullable for anonymous scans)
- `target` (String(2048), NOT NULL) — Truncated URL string or email subject preview
- `scan_type` (String(20), NOT NULL) — `'url'`, `'email'`
- `risk_score` (Float, Default: 0.0, NOT NULL)
- `status` (String(50), Default: `'processing'`, Indexed) — `'processing'`, `'safe'`, `'suspicious'`, `'phishing'`
- `details` (JSON, Nullable) — Full extracted feature vector, ML model version, XAI explanation list, DOM/JS sandbox indicators, and base64 screenshot
- `created_at` (DateTime, Default: UTC Now, Indexed)

#### 4. `incidents`
- `id` (Integer, Primary Key)
- `organization_id` (Integer, Foreign Key $\rightarrow$ `organizations.id`, Indexed, NOT NULL)
- `scan_id` (Integer, Foreign Key $\rightarrow$ `scans.id`, Indexed, Nullable)
- `title` (String(255), NOT NULL)
- `description` (Text, Nullable)
- `status` (String(50), Default: `'NEW'`) — `'NEW'`, `'ACKNOWLEDGED'`, `'INVESTIGATING'`, `'CONTAINMENT'`, `'RESOLVED'`, `'FALSE_POSITIVE'`
- `severity` (String(50), Default: `'MEDIUM'`) — `'CRITICAL'`, `'HIGH'`, `'MEDIUM'`, `'LOW'`, `'INFORMATIONAL'`
- `priority` (String(50), Default: `'MEDIUM'`)
- `assignee_id` (Integer, Foreign Key $\rightarrow$ `users.id`, Indexed, Nullable)
- `resolution_reason` (Text, Nullable)
- `created_at`, `updated_at`, `resolved_at` (DateTime)

#### 5. Additional Operational Tables
- `incident_notes`: Internal SOC notes linked to `incidents.id` by `author_id`.
- `api_keys`: Scoped API tokens (`key_hash`, `prefix`, `scopes`, `expires_at`).
- `audit_logs`: Immutable security action log (`user_id`, `action`, `resource_type`, `ip_address`).
- `notifications`: User-bound alerts (`threat_alert`, `report`, `is_read`).
- `threat_intel_cache`: Persistent 24h cache for external lookups (`domain_or_ip`, `source`, `reputation_score`, `expires_at`).
- `simulation_campaigns` & `simulation_targets`: Phishing awareness simulation records with tracking tokens.
- `siem_webhooks`: Webhook destination endpoints for SIEM log streaming.

---

## 3. Relationships, Indexes, and Query Optimization

### Explicit Naming Convention (`app/__init__.py`)
To prevent migration lockups and ensure cross-database compatibility (between SQLite and PostgreSQL), an explicit SQLAlchemy naming convention is enforced:
```python
naming_convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}
```

### Strategic Indexes
- `scans.organization_id` & `scans.user_id`: Essential for high-speed multi-tenant scoping; avoids full table scans when rendering dashboards.
- `scans.status`: Indexed for instant aggregate counts (`phishing_count`, `safe_count`).
- `scans.created_at`: Indexed for timeline queries (`WHERE created_at >= NOW() - INTERVAL '7 DAYS'`).
- `simulation_targets.tracking_token`: Unique index for instant $O(1)$ lookups when an employee opens or clicks a simulated phishing link.

---

## 4. CRUD Operations and Transaction Boundaries

- **Atomic Scan & Incident Insertion**:
  1. The URL/email scan is performed in memory.
  2. `Scan` record is added: `db.session.add(scan)`.
  3. `db.session.commit()` persists the scan.
  4. If status is `phishing` or `suspicious`, `IncidentService.create_incident_from_scan(scan.id)` opens a new transaction to generate the corresponding `Incident` record.
- **Fail-Safe Session Scoping**: Handled per HTTP request. At the end of every request cycle, the scoped session is automatically removed, preventing connection pooling leaks.

---

## 5. Migrations and Schema Versioning

- **Tool**: Flask-Migrate (wrapping Alembic).
- **Batch Mode Support**: Configured with `render_as_batch=True` inside `migrate.init_app(app, db, render_as_batch=True)`. This allows schema migrations (adding columns, renaming foreign keys) to work seamlessly on SQLite (which historically lacks native `ALTER COLUMN` capabilities) as well as PostgreSQL.
- **Version Tracking**: Alembic maintains a version tracking table (`alembic_version`) storing the current schema revision hash.

---

## 6. Data Validation and Consistency

- **Constraint Enforcement**:
  - `username` and `email` are enforced unique at the database engine level via unique constraints.
  - Foreign keys enforce referential integrity (`ON DELETE CASCADE` on `SimulationTarget` and `IncidentNote`).
- **Defensive Default Values**: Default timestamps are generated via UTC callables (`default=lambda: datetime.now(UTC)`), eliminating local server timezone skew.

---

## 7. Retention, Backup, and Recovery

- **Threat Intel Cache Pruning**: Records in `threat_intel_cache` carry an `expires_at` column. A scheduled maintenance query deletes records where `expires_at < NOW()`, preventing unbounded table bloat.
- **Backup Architecture (`scripts/backup.sh` & `scripts/restore.sh`)**:
  - PostgreSQL: Automated daily `pg_dump -Fc` compressed backups with 30-day retention policies.
  - SQLite: Safe online vacuum and file-level snapshotting into designated backup volumes.
- **Integrity Verification**: `scripts/verify_restore.py` spins up a temporary test database, restores the snapshot, and executes verification queries against table counts to guarantee snapshot validity.

---

## 8. Sensitive Data Handling and Access Permissions

- **Credentials**: Passwords are **never stored in plaintext**. Hashed exclusively using `bcrypt` with work factor 12 (`Flask-Bcrypt`).
- **API Keys**: Full API key secrets are never stored in the database. Only an 8-character prefix (e.g., `sha_9a1f`) and a cryptographically secure hash (`key_hash`) are persisted. Once generated, the plaintext key is displayed once to the user and cannot be recovered from the database.
- **Webhook Secrets**: Outgoing SIEM webhook authorization tokens are stored encrypted and masked in the UI.
