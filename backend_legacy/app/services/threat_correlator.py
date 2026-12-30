from urllib.parse import urlparse
from app import db
from app.models.threat_graph import ThreatIndicator, ThreatRelationship


def correlate_url_scan(url: str, user_id: int, organization_id: int | None) -> dict:
    """Persist URL and host domain indicators and link them in ThreatRelationship."""
    parsed = urlparse(url)
    host = (parsed.hostname or '').lower()
    if not host:
        return {'correlated': False}

    url_ind = ThreatIndicator(user_id=user_id, organization_id=organization_id, indicator_type='url', value=url[:512])
    dom_ind = ThreatIndicator(user_id=user_id, organization_id=organization_id, indicator_type='domain', value=host[:512])
    db.session.add_all([url_ind, dom_ind])
    db.session.flush()

    rel = ThreatRelationship(
        organization_id=organization_id,
        source_id=url_ind.id,
        target_id=dom_ind.id,
        relation_type='hosted_on',
        confidence=0.9,
        provenance='SHA URL Correlator',
    )
    db.session.add(rel)
    db.session.commit()
    return {'correlated': True, 'url_indicator_id': url_ind.id, 'domain_indicator_id': dom_ind.id}
