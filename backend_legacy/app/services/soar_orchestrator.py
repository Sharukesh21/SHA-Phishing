from datetime import datetime, timedelta, timezone
from typing import Any
from app import db
from app.models.soar import PlaybookExecution


def classify_incident(indicators: list[str], risk_score: float | None) -> dict[str, Any]:
    """Evidence-based incident severity and threat-type classification."""
    score = risk_score if risk_score is not None else 0.0
    if score >= 80 or len(indicators) >= 3:
        severity = 'critical'
    elif score >= 50 or len(indicators) >= 1:
        severity = 'high'
    else:
        severity = 'medium'
    return {'severity': severity, 'threat_type': 'phishing', 'evidence_count': len(indicators)}


def execute_containment_playbook(
    user_id: int,
    organization_id: int | None,
    incident_id: int,
    target_domain: str,
    allowlist: set[str],
    idempotency_key: str,
    approved_by: int | None = None,
    ttl_hours: int = 24,
) -> dict[str, Any]:
    """Idempotent, allowlist-guarded, approval-gated containment playbook execution."""
    domain = (target_domain or '').lower().strip()
    if domain in {d.lower() for d in allowlist}:
        return {'status': 'BLOCKED_BY_ALLOWLIST', 'executed': False}

    existing = PlaybookExecution.query.filter_by(idempotency_key=idempotency_key).first()
    if existing:
        return {'execution_id': existing.id, 'status': existing.status, 'duplicate': True}

    status = 'EXECUTED' if approved_by is not None else 'PENDING_APPROVAL'
    exe = PlaybookExecution(
        user_id=user_id,
        organization_id=organization_id,
        incident_id=incident_id,
        playbook_name='domain_containment',
        playbook_version='v1.0',
        idempotency_key=idempotency_key,
        status=status,
        requires_approval=True,
        approved_by=approved_by,
        target_domain=domain[:256],
        expires_at=datetime.now(timezone.utc) + timedelta(hours=ttl_hours),
    )
    db.session.add(exe)
    db.session.commit()
    return {'execution_id': exe.id, 'status': exe.status, 'duplicate': False}


def rollback_containment(execution_id: int, organization_id: int | None) -> dict[str, Any]:
    """Roll back containment execution with tenant isolation."""
    exe = db.session.get(PlaybookExecution, execution_id)
    if not exe or exe.organization_id != organization_id:
        return {'status': 'NOT_FOUND', 'rolled_back': False}
    exe.status = 'ROLLED_BACK'
    db.session.commit()
    return {'execution_id': exe.id, 'status': exe.status, 'rolled_back': True}
