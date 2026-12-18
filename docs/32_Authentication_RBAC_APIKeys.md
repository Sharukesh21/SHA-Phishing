# 32 — Authentication, RBAC, API Keys & Google OAuth

## Overview
The authentication system evolved across two versions — `auth_service.py` (V1) and `auth_service_v2.py` (V2). This document covers the complete, current authentication architecture verified from actual source code.

---

## The 4 Role Hierarchy (RBAC)

The system uses Role-Based Access Control with 4 roles in descending privilege order:

| Role | Who | What They Can Do |
|---|---|---|
| `org_owner` | Company owner who created the account | Full control: billing, delete org, manage all users and roles |
| `org_admin` | Senior manager | Manage members, view all org scans, create API keys |
| `analyst` | SOC security analyst | Create/resolve incidents, submit analyst feedback, confirm threats |
| `employee` | Regular staff member | Submit scans, view own history only |

### How RBAC is Enforced
Two enforcement mechanisms exist:

1. **Decorator-level:** Routes use `@jwt_required()` + manual role check:
```python
user = db.session.get(User, get_jwt_identity())
if user.role not in ('analyst', 'admin'):
    return jsonify({"error": "Analyst or admin role required"}), 403
```

2. **Service-level:** `admin_utils.is_admin(user)` checks if the user has admin privileges before sensitive operations.

---

## Authentication Flow (Local Login)

```
POST /api/auth/login
    ↓
Validate email + password
    ↓
Flask-Bcrypt: check_password_hash(stored_hash, input_password)
    ↓
Generate Access Token (JWT, short-lived: 15 min)
Generate Refresh Token (JWT, long-lived: 30 days)
    ↓
Return both tokens to client
    ↓
Client stores tokens in localStorage
    ↓
Every API request: Authorization: Bearer <access_token>
    ↓
@jwt_required() verifies signature automatically
```

---

## Google OAuth Flow

```
POST /api/auth/google  { id_token: "..." }
    ↓
google-auth library verifies the Google ID token
    ↓
Extract: email, name, Google user ID
    ↓
Check if user exists in DB:
    - YES: update last_login, return JWT
    - NO: create new User (password_hash=NULL, auth_provider='google'), return JWT
```

This is why `password_hash` is nullable in the User model — Google OAuth users have no local password.

---

## JWT Token Lifecycle

| Token Type | Lifetime | Purpose |
|---|---|---|
| Access Token | Short (15 min) | Sent with every API request |
| Refresh Token | Long (30 days) | Used only to get new access tokens |

When an access token expires:
```
POST /api/auth/refresh  (with Refresh Token in header)
    ↓
Flask-JWT-Extended verifies refresh token
    ↓
Issues new Access Token
    ↓
Client continues without re-login
```

---

## Programmatic API Keys

For enterprise integrations, users can create API keys instead of using JWT:

```
POST /v1/api-keys/  { name: "CI/CD Pipeline Key", scopes: ["scan:url"] }
    ↓
auth_service_v2.create_api_key()
    ↓
Generate cryptographically random 40-char key
Store: prefix (first 8 chars visible), hash of full key (never stored plain)
    ↓
Return full key ONCE to user (never shown again)
    ↓
Subsequent API calls: X-API-Key: sha_<prefix>_<key>
```

**Security:** The full API key is hashed before storage. Even if the database is stolen, attackers cannot recover the original API key. The prefix allows identifying which key was used in logs without exposing it.

---

## auth_service.py vs auth_service_v2.py — The Evolution

This split is **visible evidence of the project evolving**:

| | auth_service.py (V1) | auth_service_v2.py (V2) |
|---|---|---|
| Data access | Direct SQLAlchemy queries inline | Uses `UserRepository` and `ApiKeyRepository` |
| Google OAuth | Not supported | Fully supported |
| API Keys | Not supported | Fully supported |
| Testability | Hard to unit test (DB calls inline) | Easy to mock repositories |
| Architecture | Procedural | Repository Pattern + Dependency Injection |

**Interview Answer for "What changed during development?":**
> *"The auth service was refactored from V1 to V2. V1 made direct database calls inside the service. V2 introduced the Repository Pattern — separating data access into dedicated repository classes. This makes the code easier to test, and it added Google OAuth and API key support that the original V1 didn't have."*
