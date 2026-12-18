import os
from datetime import datetime, UTC
from app import db

class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=True) # Nullable for Google Auth
    auth_provider = db.Column(db.String(50), default='local') # 'local' or 'google'
    role = db.Column(db.String(20), default='employee') # 'org_owner', 'org_admin', 'analyst', 'employee'
    tier = db.Column(db.String(20), default='free') # Kept for backward compatibility, though billing is at org level now
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))
    last_login = db.Column(db.DateTime, nullable=True)
    preferences = db.Column(db.JSON, nullable=True, default=dict)  # Stores extension allowlist, UI prefs, etc.

    # We will add relationships to scans/reports later
    # scans = db.relationship('Scan', backref='user', lazy=True)

    def __repr__(self):
        return f'<User {self.username}>'

    def to_dict(self):
        return {
            'id': self.id,
            'organization_id': self.organization_id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'tier': self.tier,
            'is_admin': self.email == os.environ.get('ADMIN_EMAIL'),
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }
