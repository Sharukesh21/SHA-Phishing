from datetime import datetime, timezone
from app import db


class PlaybookExecution(db.Model):
    __tablename__ = 'playbook_executions'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    organization_id = db.Column(db.Integer, nullable=True, index=True)
    incident_id = db.Column(db.Integer, nullable=False, index=True)
    playbook_name = db.Column(db.String(128), nullable=False)
    playbook_version = db.Column(db.String(32), nullable=False, default='v1.0')
    idempotency_key = db.Column(db.String(128), unique=True, nullable=False, index=True)
    status = db.Column(db.String(32), nullable=False, default='PENDING_APPROVAL')
    requires_approval = db.Column(db.Boolean, nullable=False, default=True)
    approved_by = db.Column(db.Integer, nullable=True)
    target_domain = db.Column(db.String(256), nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
