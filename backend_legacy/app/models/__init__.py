from app.models.user import User
from app.models.scan import Scan
from app.models.saas import (
    ApiKey, AuditLog, Notification,
    FeatureFlag, ModelVersion, ThreatIntelCache, Organization
)
from app.models.enterprise import (
    InboxIntegration, SimulationCampaign, SimulationTarget, SiemWebhook
)
from app.models.incident import Incident, IncidentNote


# This allows us to import models from `app.models` directly
# and ensures SQLAlchemy knows about them when migrating.
