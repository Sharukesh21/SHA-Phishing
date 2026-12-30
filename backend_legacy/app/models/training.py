from datetime import datetime, timezone
from app import db


class TrainingCampaign(db.Model):
    __tablename__ = 'training_campaigns'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    organization_id = db.Column(db.Integer, nullable=True, index=True)
    title = db.Column(db.String(256), nullable=False)
    module_name = db.Column(db.String(128), nullable=False, default='phishing_basics')
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class TrainingEnrolment(db.Model):
    __tablename__ = 'training_enrolments'

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('training_campaigns.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    organization_id = db.Column(db.Integer, nullable=True, index=True)
    completed = db.Column(db.Boolean, default=False, nullable=False)
    passed = db.Column(db.Boolean, default=False, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)
