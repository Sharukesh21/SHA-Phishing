# 25 — Complete Database Models Documentation

## Overview
This document covers every database model in the SHA Phishing Detection System, verified directly from the actual source files in `backend_legacy/app/models/`.

---

## MODEL 1: User (`models/user.py`)

### Table Name: `users`

| Column | Type | Nullable | Default | Purpose |
|---|---|---|---|---|
| `id` | Integer | No | Auto | Primary key |
| `organization_id` | Integer (FK) | Yes | NULL | Links user to an org (nullable for solo users) |
| `username` | String(80) | No | — | Unique login name |
| `email` | String(120) | No | — | Unique email address |
| `password_hash` | String(128) | **Yes** | NULL | Nullable — NULL when user logs in via Google OAuth |
| `auth_provider` | String(50) | No | `'local'` | `'local'` or `'google'` |
| `role` | String(20) | No | `'employee'` | `'org_owner'`, `'org_admin'`, `'analyst'`, `'employee'` |
| `tier` | String(20) | No | `'free'` | Kept for backward compatibility |
| `is_active` | Boolean | No | True | Soft-disable accounts without deleting |
| `created_at` | DateTime | No | now(UTC) | Registration timestamp |
| `last_login` | DateTime | Yes | NULL | Last successful login |
| `preferences` | JSON | Yes | `{}` | Extension allowlist, UI preferences |

### Key Design Decisions
- `password_hash` is nullable because Google OAuth users have no local password.
- Four roles exist: `org_owner` > `org_admin` > `analyst` > `employee`. This forms the RBAC (Role-Based Access Control) hierarchy.
- `preferences` is a JSON column storing per-user settings like browser extension allowlists.

---

## MODEL 2: Scan (`models/scan.py`)

### Table Name: `scans`

| Column | Type | Nullable | Index | Purpose |
|---|---|---|---|---|
| `id` | Integer | No | PK | Primary key |
| `organization_id` | Integer (FK) | Yes | Yes | Tenant isolation — all queries filter by this |
| `user_id` | Integer (FK) | **Yes** | Yes | Nullable — allows anonymous (extension) scans |
| `target` | String(2048) | No | — | The URL or email content/hash being scanned |
| `scan_type` | String(20) | No | — | `'url'` or `'email'` |
| `risk_score` | Float | No | — | Final weighted score from 0.0 to 100.0 |
| `status` | String(50) | No | Yes | `processing`, `safe`, `suspicious`, `phishing` |
| `details` | JSON | Yes | — | Full engine results: ML features, Intel findings, Explainability |
| `created_at` | DateTime | No | Yes | Scan timestamp |

### Key Design Decisions
- `organization_id` is indexed because every API query filters by it for tenant isolation.
- `details` is a JSON blob storing everything: ML score, VirusTotal result, GSB result, Visual pHash, NLP verdict, Analyst feedback verdict.
- `status` is indexed because the dashboard frequently queries `WHERE status = 'phishing'`.
- `user_id` is nullable to support the Chrome Extension which can scan without login.

---

## MODEL 3: Incident (`models/incident.py`)

### Table Name: `incidents`

The Incident model is the SOC (Security Operations Centre) case management system. When a phishing URL is detected, an analyst can create a formal incident to track the investigation.

| Column | Purpose |
|---|---|
| `id` | Primary key |
| `organization_id` | Tenant isolation — incidents belong to one org |
| `title` | Short description of the incident |
| `status` | `open`, `investigating`, `resolved`, `closed` |
| `severity` | `critical`, `high`, `medium`, `low` |
| `priority` | `p1`, `p2`, `p3`, `p4` |
| `assignee_id` | Which analyst is responsible for this incident |
| `scan_id` | The original scan that triggered this incident |
| `created_at` | When the incident was opened |
| `updated_at` | Last modification timestamp |

### Table Name: `incident_notes`
Analysts can add timestamped investigation notes to any incident.

| Column | Purpose |
|---|---|
| `id` | Primary key |
| `incident_id` | Parent incident (FK) |
| `user_id` | Which analyst wrote this note |
| `content` | The note text |
| `created_at` | Timestamp |

---

## MODEL 4: Enterprise / Organization (`models/enterprise.py`)

### Table Name: `organizations`

The multi-tenancy boundary. Every user, scan, and incident belongs to exactly one organization.

| Column | Purpose |
|---|---|
| `id` | Primary key |
| `name` | Company name |
| `domain` | Company email domain (e.g., `acme.com`) for auto-enrollment |
| `tier` | `free`, `pro`, `enterprise` — controls feature access |
| `scan_limit_per_day` | Rate limit for this org's total scans |
| `created_at` | Organization creation timestamp |

---

## MODEL 5: SaaS (`models/saas.py`)

Manages subscription billing state per organization.

| Column | Purpose |
|---|---|
| `organization_id` | FK to organization |
| `razorpay_subscription_id` | External billing ID from Razorpay |
| `plan` | Current plan name |
| `status` | `active`, `cancelled`, `past_due` |
| `current_period_end` | When the current billing period ends |

---

## Complete ER Diagram

```
ORGANIZATIONS
    |
    |--- has many --- USERS
    |                    |
    |                    |--- performs --- SCANS
    |                                         |
    |--- has many --- INCIDENTS <--- linked to SCANS
    |                    |
    |                    |--- has many --- INCIDENT_NOTES
    |
    |--- has one --- SAAS (subscription)
```
