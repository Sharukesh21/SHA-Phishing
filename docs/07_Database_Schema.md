# 07 — Database Schema (Complete)

## Database Technology
- **Primary Database:** PostgreSQL (operational, relational)
- **ORM:** SQLAlchemy via Flask-SQLAlchemy
- **Driver:** psycopg2-binary
- **Migrations:** Flask-Migrate (wraps Alembic)
- **Analytics:** ClickHouse (separate, OLAP)
- **Temporary storage:** SQLite (training samples only)

---

## Migration History (Verified from `migrations/versions/`)

The migration files are the historical record of how the database evolved:

| Migration File | What It Created/Changed |
|---|---|
| `3d29225adcaf_add_saas_enterprise_table.py` | Added `organizations` table and `saas_subscriptions` table. Moved billing to org level. |
| `b639e4aa632d_enterprise_phase9_10.py` | Added `inbox_integrations` table (email account connections) and `siem_webhooks` table (SIEM config storage) |

---

## Complete Table List

### `users`
| Column | Type | Key Facts |
|---|---|---|
| id | Integer PK | |
| organization_id | FK → organizations | Nullable — solo users have no org |
| username | String(80) UNIQUE | |
| email | String(120) UNIQUE | |
| password_hash | String(128) NULLABLE | NULL for Google OAuth users |
| auth_provider | String(50) | `'local'` or `'google'` |
| role | String(20) | `org_owner`, `org_admin`, `analyst`, `employee` |
| is_active | Boolean | Soft-delete mechanism |
| preferences | JSON | Extension allowlist, UI preferences |

### `scans`
| Column | Type | Key Facts |
|---|---|---|
| id | Integer PK | |
| organization_id | FK INDEXED | Tenant isolation column — indexed for performance |
| user_id | FK NULLABLE | Anonymous scans from extension have no user |
| target | String(2048) | URL or email content hash |
| scan_type | String(20) | `'url'` or `'email'` |
| risk_score | Float | 0.0 to 100.0 |
| status | String(50) INDEXED | `processing`, `safe`, `suspicious`, `phishing` |
| details | JSON | Complete engine results, analyst verdicts, features |
| created_at | DateTime INDEXED | Indexed for date-range queries |

### `organizations`
| Column | Type | Key Facts |
|---|---|---|
| id | Integer PK | |
| name | String | Company name |
| domain | String | Auto-enrollment domain (e.g., `acme.com`) |
| tier | String | `free`, `pro`, `enterprise` |
| scan_limit_per_day | Integer | Rate limit for whole org |

### `incidents`
| Column | Type | Key Facts |
|---|---|---|
| id | Integer PK | |
| organization_id | FK | Tenant isolation |
| title | String | Short description |
| status | String | `open`, `investigating`, `resolved`, `closed` |
| severity | String | `critical`, `high`, `medium`, `low` |
| priority | String | `p1`, `p2`, `p3`, `p4` |
| assignee_id | FK → users NULLABLE | Which analyst owns this |
| scan_id | FK → scans NULLABLE | Linked triggering scan |
| created_at | DateTime | |
| updated_at | DateTime | |

### `incident_notes`
| Column | Type | Key Facts |
|---|---|---|
| id | Integer PK | |
| incident_id | FK → incidents | Parent incident |
| user_id | FK → users | Analyst who wrote note |
| content | Text | Note body |
| created_at | DateTime | |

### `saas_subscriptions`
| Column | Purpose |
|---|---|
| organization_id | FK → organizations |
| razorpay_subscription_id | External billing reference |
| plan | Current plan name |
| status | `active`, `cancelled`, `past_due` |
| current_period_end | Billing period expiry |

### `inbox_integrations` (added in Phase 9–10)
| Column | Purpose |
|---|---|
| organization_id | FK → organizations |
| provider | `gmail`, `outlook` |
| email | Connected email address |
| access_token | OAuth access token (encrypted) |
| refresh_token | OAuth refresh token |
| is_active | Whether scanning is enabled |
| scanned_count | Total emails scanned |
| quarantined_count | Total threats quarantined |

### `siem_webhooks` (added in Phase 9–10)
| Column | Purpose |
|---|---|
| organization_id | FK → organizations |
| name | Human-readable webhook name |
| provider | `splunk`, `sentinel`, `qradar`, `generic` |
| url | Webhook endpoint URL |
| secret_header | Header name for authentication |
| secret_value | Header value (stored encrypted) |
| event_types | JSON array of events to notify |
| is_active | Enable/disable without deleting |

---

## Entity Relationship Diagram

```
ORGANIZATIONS ──┬── has many ──► USERS
                │                   └── performs ──► SCANS
                │                                        │
                ├── has many ──► INCIDENTS ◄─ linked to ─┘
                │                   └── has many ──► INCIDENT_NOTES
                │
                ├── has one ───► SAAS_SUBSCRIPTIONS
                ├── has many ──► INBOX_INTEGRATIONS
                └── has many ──► SIEM_WEBHOOKS
```

---

## ClickHouse Analytics Schema (OLAP)

Separate from PostgreSQL, used for dashboard charts and historical analytics.

```sql
-- Optimized for: "How many phishing URLs blocked per hour this week?"
CREATE TABLE scan_events (
    scan_id     UInt64,
    org_id      UInt32,
    scan_type   LowCardinality(String),
    status      LowCardinality(String),
    risk_score  Float32,
    scanned_at  DateTime
) ENGINE = MergeTree()
ORDER BY (org_id, scanned_at);
```

PostgreSQL handles transactional data. ClickHouse handles analytical queries that would take minutes on PostgreSQL but take milliseconds on ClickHouse.
