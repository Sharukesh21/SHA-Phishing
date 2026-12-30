import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.services.governance_service import (
    enforce_active_tenant,
    require_permission,
    create_policy_version,
    collect_compliance_evidence,
    compute_org_risk_score,
    export_governance_summary,
)


def test_tenant_lifecycle_and_rbac():
    assert enforce_active_tenant('active') == (True, 'ok')
    assert enforce_active_tenant('suspended')[0] is False
    assert require_permission('org_owner', 'org:manage') == (True, 'ok')
    assert require_permission('viewer', 'org:manage')[0] is False


def test_policy_versioning_and_validation():
    p = create_policy_version(1, 75.0, True)
    assert p['version'] == 2
    assert p['block_threshold'] == 75.0
    with pytest.raises(ValueError):
        create_policy_version(1, 150.0, True)


def test_compliance_risk_and_export():
    ev = collect_compliance_evidence(audit_log_count=12, rbac_enabled=True, mfa_enabled=False)
    assert ev['certification_claimed'] is False
    assert ev['controls']['rbac_access_control'] == 'verified'
    assert ev['controls']['mfa_enforcement'] == 'missing'

    risk = compute_org_risk_score(open_incidents=2, high_risk_scans=4)
    assert risk['org_risk_score'] == 50.0

    export = export_governance_summary(10, 2, risk, ev)
    assert export['organization_id'] == 10
    assert export['policy_version'] == 2
