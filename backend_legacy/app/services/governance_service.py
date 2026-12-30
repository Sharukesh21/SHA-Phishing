from datetime import datetime, timezone
from typing import Any
from app.services.rbac import has_permission


def enforce_active_tenant(tenant_status: str) -> tuple[bool, str]:
    """Enforce active tenant lifecycle status; block suspended/deactivated tenants."""
    status = (tenant_status or '').lower().strip()
    if status != 'active':
        return False, f'Tenant is {status or "inactive"}'
    return True, 'ok'


def require_permission(role: str, permission: str) -> tuple[bool, str]:
    """Enforce RBAC permission check using existing rbac.has_permission."""
    if not has_permission(role, permission):
        return False, f'Role {role} lacks permission {permission}'
    return True, 'ok'


def create_policy_version(
    current_version: int,
    block_threshold: float,
    require_approval: bool,
) -> dict[str, Any]:
    """Create a validated, versioned organization security policy record."""
    if not (0.0 <= block_threshold <= 100.0):
        raise ValueError('block_threshold must be between 0 and 100')
    return {
        'version': current_version + 1,
        'block_threshold': round(block_threshold, 2),
        'require_approval': bool(require_approval),
        'updated_at': datetime.now(timezone.utc).isoformat(),
    }


def collect_compliance_evidence(
    audit_log_count: int,
    rbac_enabled: bool,
    mfa_enabled: bool,
) -> dict[str, Any]:
    """Collect real control evidence without claiming formal certification."""
    controls = {
        'rbac_access_control': 'verified' if rbac_enabled else 'missing',
        'audit_logging': 'verified' if audit_log_count > 0 else 'partial',
        'mfa_enforcement': 'verified' if mfa_enabled else 'missing',
    }
    return {
        'controls': controls,
        'audit_log_count': audit_log_count,
        'collected_at': datetime.now(timezone.utc).isoformat(),
        'certification_claimed': False,
    }


def compute_org_risk_score(
    open_incidents: int,
    high_risk_scans: int,
) -> dict[str, Any]:
    """Compute normalized [0, 100] organization risk score without double-counting."""
    raw = min(100.0, (open_incidents * 15.0) + (high_risk_scans * 5.0))
    return {
        'org_risk_score': round(raw, 2),
        'components': {
            'open_incidents': open_incidents,
            'high_risk_scans': high_risk_scans,
        },
    }


def export_governance_summary(
    organization_id: int,
    policy_version: int,
    risk_summary: dict[str, Any],
    compliance_evidence: dict[str, Any],
) -> dict[str, Any]:
    """Build structured JSON governance export excluding secrets and PII."""
    return {
        'organization_id': organization_id,
        'policy_version': policy_version,
        'risk_summary': risk_summary,
        'compliance_evidence': compliance_evidence,
        'generated_at': datetime.now(timezone.utc).isoformat(),
    }
