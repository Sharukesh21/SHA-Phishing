from datetime import datetime, UTC
from app import db

class Scan(db.Model):
    __tablename__ = 'scans'

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True) # Nullable for anonymous scans
    target = db.Column(db.String(2048), nullable=False) # The URL or email subject/hash
    scan_type = db.Column(db.String(20), nullable=False) # 'url' or 'email'
    risk_score = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(50), nullable=False, default='processing', index=True) # processing, safe, suspicious, phishing
    details = db.Column(db.JSON, nullable=True) # Store extracted features and engine results here
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC), index=True)

    user = db.relationship('User', backref=db.backref('scans', lazy=True))

    def __repr__(self):
        return f'<Scan {self.id} - {self.target}>'

    def to_dict(self):
        return {
            'id': self.id,
            'organization_id': self.organization_id,
            'user_id': self.user_id,
            'target': self.target,
            'scan_type': self.scan_type,
            'risk_score': self.risk_score,
            'status': self.status,
            'details': self.details,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

    def to_public_dict(self):
        return {
            'id': self.id,
            'target': self.target,
            'scan_type': self.scan_type,
            'risk_score': round(self.risk_score, 2),
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
