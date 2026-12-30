from datetime import datetime, timezone
from app import db


class SandboxJob(db.Model):
    __tablename__ = 'sandbox_jobs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    organization_id = db.Column(db.Integer, nullable=True, index=True)
    filename = db.Column(db.String(256), nullable=False)
    sha256 = db.Column(db.String(64), nullable=False, index=True)
    status = db.Column(db.String(32), default='queued', nullable=False)
    verdict = db.Column(db.String(32), default='unknown', nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
