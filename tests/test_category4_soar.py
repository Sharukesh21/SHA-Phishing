import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

os.environ.setdefault('SECRET_KEY', 'test-secret-key')
os.environ.setdefault('JWT_SECRET_KEY', 'test-jwt-secret-key')
os.environ.setdefault('ADMIN_EMAIL', 'admin@example.com')
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')

from app import create_app, db
from app.services.soar_orchestrator import (
    classify_incident,
    execute_containment_playbook,
    rollback_containment,
)


def test_soar_classification_allowlist_approval_idempotency_and_rollback():
    assert classify_incident(['a', 'b', 'c'], 85.0)['severity'] == 'critical'

    app = create_app('testing')
    with app.app_context():
        db.create_all()

        # 1. Allowlist protection
        blocked = execute_containment_playbook(1, 10, 100, 'paypal.com', {'paypal.com'}, 'k-allow')
        assert blocked['status'] == 'BLOCKED_BY_ALLOWLIST'

        # 2. Requires approval when approved_by is None
        pending = execute_containment_playbook(1, 10, 100, 'evil.com', set(), 'k-pend')
        assert pending['status'] == 'PENDING_APPROVAL'

        # 3. Executed when approved + idempotent on retry
        ok = execute_containment_playbook(1, 10, 100, 'evil.com', set(), 'k-exec', approved_by=1)
        dup = execute_containment_playbook(1, 10, 100, 'evil.com', set(), 'k-exec', approved_by=1)
        assert ok['status'] == 'EXECUTED'
        assert dup['duplicate'] is True

        # 4. Cross-tenant rollback denied; same-tenant rollback succeeds
        assert rollback_containment(ok['execution_id'], 999)['rolled_back'] is False
        assert rollback_containment(ok['execution_id'], 10)['status'] == 'ROLLED_BACK'
