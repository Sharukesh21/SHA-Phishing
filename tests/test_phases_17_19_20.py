import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.services.sandbox_guard import validate_sandbox_upload
from app.services.rbac import has_permission
from app.services.training_analytics import compute_training_metrics


def test_sandbox_upload_blocks_executables_and_hashes_safe_files():
    ok_exe, _, _ = validate_sandbox_upload('payload.exe', b'MZ...')
    ok_pdf, _, sha = validate_sandbox_upload('invoice.pdf', b'%PDF-1.4')
    assert ok_exe is False
    assert ok_pdf is True
    assert len(sha) == 64


def test_rbac_permissions():
    assert has_permission('platform_admin', 'anything') is True
    assert has_permission('viewer', 'incident:manage') is False
    assert has_permission('security_analyst', 'incident:manage') is True


def test_training_metrics_from_real_records():
    metrics = compute_training_metrics([
        {'completed': True, 'passed': True},
        {'completed': True, 'passed': False},
        {'completed': False, 'passed': False},
        {'completed': True, 'passed': True},
    ])
    assert metrics == {'total': 4, 'completed': 3, 'completion_rate': 75.0, 'pass_rate': 50.0}
