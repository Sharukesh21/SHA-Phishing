from datetime import datetime, timezone
from app import db


class ThreatIndicator(db.Model):
    __tablename__ = 'threat_indicators'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    organization_id = db.Column(db.Integer, nullable=True, index=True)
    indicator_type = db.Column(db.String(32), nullable=False, index=True)  # domain, url, ip, hash, cert
    value = db.Column(db.String(512), nullable=False, index=True)
    source = db.Column(db.String(128), nullable=False, default='SHA Engine')
    confidence = db.Column(db.Float, nullable=False, default=0.5)
    first_seen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    last_seen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'indicator_type': self.indicator_type,
            'value': self.value,
            'source': self.source,
            'confidence': self.confidence,
            'first_seen': self.first_seen.isoformat() if self.first_seen else None,
            'last_seen': self.last_seen.isoformat() if self.last_seen else None,
        }


class ThreatRelationship(db.Model):
    __tablename__ = 'threat_relationships'

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, nullable=True, index=True)
    source_id = db.Column(db.Integer, db.ForeignKey('threat_indicators.id'), nullable=False, index=True)
    target_id = db.Column(db.Integer, db.ForeignKey('threat_indicators.id'), nullable=False, index=True)
    relation_type = db.Column(db.String(64), nullable=False)  # resolves_to, hosted_on, part_of_campaign
    confidence = db.Column(db.Float, nullable=False, default=0.5)
    provenance = db.Column(db.String(128), nullable=False, default='SHA Correlation')
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
