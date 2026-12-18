from datetime import datetime, UTC
from app import db

class Organization(db.Model):
    __tablename__ = 'organizations'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    billing_email = db.Column(db.String(120), nullable=False)
    razorpay_customer_id = db.Column(db.String(50), nullable=True, unique=True)
    razorpay_subscription_id = db.Column(db.String(50), nullable=True, unique=True)
    tier = db.Column(db.String(20), default='free') # free, pro, enterprise
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

class ApiKey(db.Model):
    __tablename__ = 'api_keys'
    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    key_hash = db.Column(db.String(255), unique=True, nullable=False)
    prefix = db.Column(db.String(8), nullable=False) # e.g., 'sha_...'
    scopes = db.Column(db.JSON, default=list) # e.g. ['read:scans', 'write:scans']
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))
    last_used = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    expires_at = db.Column(db.DateTime, nullable=True)

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True) # Null for system actions
    action = db.Column(db.String(100), nullable=False) # e.g. 'user.login', 'scan.delete'
    resource_type = db.Column(db.String(50), nullable=True) # e.g. 'scan'
    resource_id = db.Column(db.String(50), nullable=True)
    event_metadata = db.Column(db.JSON, default=dict)
    ip_address = db.Column(db.String(45), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    type = db.Column(db.String(50), nullable=False) # 'threat_alert', 'system', 'report'
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

class FeatureFlag(db.Model):
    __tablename__ = 'feature_flags'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    is_enabled = db.Column(db.Boolean, default=False)
    description = db.Column(db.String(255), nullable=True)
    target_users = db.Column(db.JSON, nullable=True) # List of user IDs for incremental rollout
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

class ModelVersion(db.Model):
    __tablename__ = 'model_versions'
    id = db.Column(db.Integer, primary_key=True)
    version = db.Column(db.String(50), unique=True, nullable=False)
    metrics = db.Column(db.JSON, default=dict) # e.g. {"accuracy": 0.98}
    is_active = db.Column(db.Boolean, default=False)
    deployed_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))
    file_path = db.Column(db.String(255), nullable=True)

class ThreatIntelCache(db.Model):
    __tablename__ = 'threat_intel_cache'
    id = db.Column(db.Integer, primary_key=True)
    domain_or_ip = db.Column(db.String(255), unique=True, nullable=False, index=True)
    source = db.Column(db.String(50), nullable=False) # e.g. 'virustotal', 'gsb'
    reputation_score = db.Column(db.Float, nullable=True)
    is_malicious = db.Column(db.Boolean, default=False)
    raw_data = db.Column(db.JSON, default=dict)
    last_checked = db.Column(db.DateTime, default=lambda: datetime.now(UTC))
    expires_at = db.Column(db.DateTime, nullable=False) # Used for pruning the cache
