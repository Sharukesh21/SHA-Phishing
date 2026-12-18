# 16 — Interview Q&A: Backend Engineering

## Q1: Why did you use Flask instead of Django?
**Answer:** Flask is a micro-framework — it gives you routing and request handling but nothing else. This forced deliberate architectural decisions: I chose SQLAlchemy explicitly, Flask-JWT-Extended explicitly, Celery explicitly. Django would have bundled an ORM and auth system automatically. For a project where I wanted to understand every component I was using, Flask was the right choice. In production, I use Gunicorn with 4 workers for concurrency.

---

## Q2: How does your async scanning work? Walk me through it.
**Answer:** When a user submits a URL, the Flask route checks if Redis is reachable. If yes, it enqueues a `scan_url_task` to Celery and immediately returns a `{job_id}` to the user. The user polls `GET /api/scan/result/<job_id>` to get results. If Redis is down, it falls back to synchronous execution. The Celery task itself uses a `ThreadPoolExecutor(max_workers=4)` to run the ML model and Threat Intelligence concurrently, then waits for both before aggregating the score.

---

## Q3: Why did you use both Flask and FastAPI?
**Answer:** The ML microservice uses FastAPI because it is genuinely faster for inference endpoints — it is async-native and auto-generates OpenAPI docs. The main backend uses Flask because it was built first and all the ORM, auth, and business logic was already written in Flask. FastAPI is the right tool for high-throughput ML inference, Flask is the right tool for a complex, stateful web application with many business rules.

---

## Q4: Explain your database design. Why did you choose PostgreSQL?
**Answer:** PostgreSQL was chosen for ACID compliance — when a scan is saved, we need to guarantee it is either fully committed or fully rolled back. The database has 8 tables. All operational tables (users, scans, incidents) have an `organization_id` foreign key for multi-tenant isolation. Two critical columns are indexed: `organization_id` (because every query filters by it) and `status` (because the dashboard queries `WHERE status = 'phishing'` frequently). For analytics — charts and historical trends — we use ClickHouse separately, because querying millions of scan records for aggregation would be too slow on PostgreSQL.

---

## Q5: What happens if Redis goes down?
**Answer:** Three things happen automatically. First, Flask-Limiter detects that Redis is unreachable during startup and falls back to in-memory rate limiting — limits still work but don't persist across workers. Second, the scan endpoint detects that Celery is unavailable and falls back to synchronous scanning. Third, the cache service returns None on all cache reads, so VirusTotal and GSB are called directly without caching. The system degrades gracefully — it gets slower but never crashes.

---

## Q6: How do you prevent SQL injection?
**Answer:** We use SQLAlchemy ORM throughout. ORM queries use parameterized statements automatically — user input is never interpolated directly into SQL strings. For example, `Scan.query.filter_by(organization_id=user.organization_id)` generates a properly parameterized query. We never use raw string formatting in queries. Additionally, Flask-SQLAlchemy validates data types at the model level before any SQL is executed.

---

## Q7: Explain the Repository Pattern you used.
**Answer:** In auth_service_v2.py, I separated database access into dedicated repository classes. `BaseRepository` has generic CRUD methods. `ApiKeyRepository` extends it with API-key-specific queries like `get_org_keys(org_id)`. The service layer calls the repository — it doesn't call SQLAlchemy directly. This means I can mock the repository in tests without touching a real database. It also means if I change from PostgreSQL to MongoDB later, I only rewrite the repository classes, not the business logic.

---

## Q8: How does your rate limiting work?
**Answer:** Flask-Limiter reads the user's organization tier from their JWT and applies different limits: free tier gets 10 scans per day, enterprise tier gets unlimited. The limits are stored in Redis so they persist across all Gunicorn workers — if worker 1 processes 9 requests for a user, worker 2 correctly sees 9 remaining uses, not 0. If Redis is unavailable, limits fall back to per-process memory — each worker independently tracks limits, which could allow slightly more requests in theory, but the system stays functional.

---

## Q9: How did you handle database migrations without data loss?
**Answer:** Flask-Migrate wraps Alembic to generate migration scripts automatically when I change a SQLAlchemy model. For example, when I added the `organization_id` column to the `users` table, Alembic generated a migration that adds the column as nullable with no default — so all existing rows get NULL, which is valid. I then backfilled the column for existing users. The migration files are version-controlled — two exist in the repo: one for the enterprise table, one for inbox integrations and SIEM webhooks added in phases 9–10.

---

## Q10: Walk me through what happens on a failed scan.
**Answer:** If a scan task fails in Celery — say the VirusTotal API crashes mid-request — the task automatically retries up to 2 times with a 5-second delay between retries (`max_retries=2, countdown=5`). If all 3 attempts fail, the task is marked as FAILED in Redis. The polling endpoint returns the failure status to the user. The scan record in PostgreSQL is either not created (if it failed before DB write) or marked as `status='processing'` permanently, which the cleanup task resolves. Observability: every failure logs a structured JSON error with the task_id, error message, and traceback.
