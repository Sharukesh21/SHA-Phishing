from datetime import datetime, timezone
from app import db


class BehaviourBaseline(db.Model):
    __tablename__ = 'behaviour_baselines'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    organization_id = db.Column(db.Integer, nullable=True, index=True)
    metric_name = db.Column(db.String(64), nullable=False, index=True)
    mean = db.Column(db.Float, nullable=False, default=0.0)
    std = db.Column(db.Float, nullable=False, default=1.0)
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
