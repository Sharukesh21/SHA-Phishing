"""
Phase 9 + 10 Models
- InboxIntegration: tracks connected O365 / Google Workspace accounts
- SimulationCampaign: phishing simulation campaigns
- SimulationTarget: individual employees in a campaign
- SiemWebhook: SIEM/webhook export destinations
"""
from datetime import datetime, UTC
from app import db


class InboxIntegration(db.Model):
    """Stores OAuth credentials for O365 / Google Workspace inbox monitoring."""
    __tablename__ = 'inbox_integrations'

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=False, index=True)
    provider = db.Column(db.String(20), nullable=False)   # 'microsoft' | 'google'
    tenant_id = db.Column(db.String(100), nullable=True)  # Azure Tenant ID for O365
    email = db.Column(db.String(120), nullable=False)     # Admin email used to authorize
    access_token = db.Column(db.Text, nullable=True)      # Encrypted in production
    refresh_token = db.Column(db.Text, nullable=True)
    token_expiry = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    scanned_count = db.Column(db.Integer, default=0)
    quarantined_count = db.Column(db.Integer, default=0)
    last_scan_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

    def to_dict(self):
        return {
            'id': self.id,
            'organization_id': self.organization_id,
            'provider': self.provider,
            'email': self.email,
            'tenant_id': self.tenant_id,
            'is_active': self.is_active,
            'scanned_count': self.scanned_count,
            'quarantined_count': self.quarantined_count,
            'last_scan_at': self.last_scan_at.isoformat() if self.last_scan_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class SimulationCampaign(db.Model):
    """A phishing simulation campaign targeting employees."""
    __tablename__ = 'simulation_campaigns'

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=False, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    template = db.Column(db.String(50), nullable=False, default='generic')
    # Templates: 'generic', 'microsoft_login', 'it_helpdesk', 'hr_policy', 'payroll'
    status = db.Column(db.String(20), default='draft')  # draft | scheduled | running | completed
    scheduled_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    total_targets = db.Column(db.Integer, default=0)
    emails_sent = db.Column(db.Integer, default=0)
    emails_opened = db.Column(db.Integer, default=0)
    links_clicked = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

    targets = db.relationship('SimulationTarget', backref='campaign', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        click_rate = round((self.links_clicked / max(1, self.emails_sent)) * 100, 1)
        return {
            'id': self.id,
            'name': self.name,
            'template': self.template,
            'status': self.status,
            'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'total_targets': self.total_targets,
            'emails_sent': self.emails_sent,
            'emails_opened': self.emails_opened,
            'links_clicked': self.links_clicked,
            'click_rate': click_rate,
            'created_at': self.created_at.isoformat(),
        }


class SimulationTarget(db.Model):
    """Individual employee targeted in a simulation campaign."""
    __tablename__ = 'simulation_targets'

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('simulation_campaigns.id'), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    name = db.Column(db.String(100), nullable=True)
    tracking_token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email_sent_at = db.Column(db.DateTime, nullable=True)
    email_opened_at = db.Column(db.DateTime, nullable=True)
    link_clicked_at = db.Column(db.DateTime, nullable=True)
    # Training status after a click
    training_sent = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'name': self.name,
            'email_sent': self.email_sent_at is not None,
            'email_opened': self.email_opened_at is not None,
            'link_clicked': self.link_clicked_at is not None,
            'training_sent': self.training_sent,
        }


class SiemWebhook(db.Model):
    """SIEM / webhook export destinations (Datadog, Splunk, Slack, custom)."""
    __tablename__ = 'siem_webhooks'

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    provider = db.Column(db.String(30), nullable=False)   # 'datadog' | 'splunk' | 'slack' | 'custom'
    url = db.Column(db.Text, nullable=False)              # Webhook URL
    secret_header = db.Column(db.String(100), nullable=True)  # e.g. 'X-Datadog-Api-Key'
    secret_value = db.Column(db.Text, nullable=True)      # Encrypted in production
    event_types = db.Column(db.JSON, default=list)        # ['scan.phishing', 'scan.suspicious', 'user.login']
    is_active = db.Column(db.Boolean, default=True)
    last_fired_at = db.Column(db.DateTime, nullable=True)
    total_events_sent = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'provider': self.provider,
            'url': self.url,
            'event_types': self.event_types,
            'is_active': self.is_active,
            'last_fired_at': self.last_fired_at.isoformat() if self.last_fired_at else None,
            'total_events_sent': self.total_events_sent,
            'created_at': self.created_at.isoformat(),
        }
