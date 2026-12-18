# 40 — Test Suite Deep Dive

## Source: `tests/test_api.py` and `tests/test_stack.py`

## Overview
The project uses `pytest` as its testing framework. Tests are executed automatically in the GitHub Actions CI/CD pipeline on every commit.

---

## Test Setup Architecture (`test_api.py`)

The test suite uses Pytest **fixtures** to create a clean, isolated environment for every test run:

```python
@pytest.fixture
def app():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()
```

### What this does:
1. `create_app('testing')` instantiates the Flask app using the testing configuration (usually an in-memory SQLite database instead of PostgreSQL).
2. `db.create_all()` creates all 8 database tables fresh.
3. The test runs (`yield app`).
4. `db.drop_all()` destroys the tables, ensuring the next test starts with a completely blank slate. No test can pollute the database of another test.

---

## Integration Testing (API Flow)
The `auth_headers` fixture automates the setup of a logged-in user:
1. Calls `POST /api/auth/register`
2. Calls `POST /api/auth/login`
3. Extracts the JWT token
4. Returns the `{'Authorization': 'Bearer <token>'}` header to be injected into subsequent test requests.

### Endpoints Covered
The integration suite tests the entire user journey:
- Registration and Login
- URL Scanning (mocking the external ML/Threat Intel calls to prevent network latency and flaky tests)
- Fetching scan history
- Creating and updating SOC incidents
- Submitting analyst feedback

---

## Stack Verification (`test_stack.py`)

This file contains "Smoke Tests" — basic sanity checks that verify the environment is correctly configured before the application boots.

- **Database Connectivity:** Verifies SQLAlchemy can connect to the configured URI.
- **Redis Connectivity:** Attempts a `ping()` to the Redis broker.
- **ML Model Presence:** Verifies that `ml_registry.json` exists and that the `.pkl` file referenced inside it is physically present on disk.

In a CI/CD pipeline, if `test_stack.py` fails, the pipeline halts immediately, preventing a broken application from being deployed to production.
