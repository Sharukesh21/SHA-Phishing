"""
Phase 12 conftest.py — Shared fixtures for the test suite.

NOTE: The rate limiter uses in-memory storage in TestingConfig.
To prevent rate-limit hits from accumulating across tests, we use
a function-scoped client where rate-sensitive tests need it.
"""
import pytest
from app import create_app, db as _db
from app.models.user import User
from app.models.saas import Organization
from flask_jwt_extended import create_access_token


@pytest.fixture(scope='session')
def app():
    app = create_app('testing')
    with app.app_context():
        _db.create_all()
        yield app
        _db.drop_all()


@pytest.fixture(scope='session')
def client(app):
    """Session-scoped client — reused across tests. Do NOT use for rate-limit tests."""
    return app.test_client()


@pytest.fixture
def fresh_client(app):
    """Function-scoped client — resets rate limiter state between tests."""
    with app.test_client() as c:
        # Reset the rate limiter storage to avoid interference from other tests
        try:
            from app import limiter
            limiter.reset()
        except Exception:
            pass
        yield c


@pytest.fixture(scope='function')
def init_database(app):
    """Seed two organizations and four users for tenant-isolation & RBAC tests."""
    with app.app_context():
        _db.create_all()

        org1 = Organization(
            name="Test Org A",
            tier="enterprise",
            billing_email="billing@orga.com",
        )
        org2 = Organization(
            name="Test Org B",
            tier="pro",
            billing_email="billing@orgb.com",
        )
        _db.session.add_all([org1, org2])
        _db.session.commit()

        user1 = User(
            email="admin@orga.com",
            username="admin_orga",
            role="org_admin",
            organization_id=org1.id,
        )
        user2 = User(
            email="analyst@orga.com",
            username="analyst_orga",
            role="analyst",
            organization_id=org1.id,
        )
        user3 = User(
            email="admin@orgb.com",
            username="admin_orgb",
            role="org_admin",
            organization_id=org2.id,
        )
        _db.session.add_all([user1, user2, user3])
        _db.session.commit()

        yield _db

        # Teardown
        _db.session.remove()
        _db.drop_all()
        _db.create_all()


@pytest.fixture
def auth_headers(app, init_database):
    """Return Authorization headers for a given email."""
    def _get_headers(email):
        with app.app_context():
            user = User.query.filter_by(email=email).first()
            if user is None:
                raise ValueError(f"User {email!r} not found in test database")
            token = create_access_token(identity=str(user.id))
            return {"Authorization": f"Bearer {token}"}
    return _get_headers
