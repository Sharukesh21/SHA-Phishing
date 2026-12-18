from datetime import datetime, timezone
from app import db

class Incident(db.Model):
    __tablename__ = 'incidents'
    
    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=False, index=True)
    scan_id = db.Column(db.Integer, db.ForeignKey('scans.id'), nullable=True, index=True)
    
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    
    # State Machine: NEW, ACKNOWLEDGED, INVESTIGATING, CONTAINMENT, RESOLVED, FALSE_POSITIVE
    status = db.Column(db.String(50), nullable=False, default='NEW')
    
    # CRITICAL, HIGH, MEDIUM, LOW, INFORMATIONAL
    severity = db.Column(db.String(50), nullable=False, default='MEDIUM')
    
    # CRITICAL, HIGH, MEDIUM, LOW
    priority = db.Column(db.String(50), nullable=False, default='MEDIUM')
    
    assignee_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    
    resolution_reason = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    resolved_at = db.Column(db.DateTime, nullable=True)

    # Relationships
    scan = db.relationship('Scan', backref=db.backref('incident', uselist=False))
    notes = db.relationship('IncidentNote', backref='incident', lazy='dynamic', cascade="all, delete-orphan")


class IncidentNote(db.Model):
    __tablename__ = 'incident_notes'
    
    id = db.Column(db.Integer, primary_key=True)
    incident_id = db.Column(db.Integer, db.ForeignKey('incidents.id'), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
