from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.threat_graph import ThreatIndicator, ThreatRelationship
from app.models.user import User
from app.utils.tenant import apply_tenant_filter

threat_graph_bp = Blueprint('threat_graph_v1', __name__)
ALLOWED_TYPES = {'domain', 'url', 'ip', 'hash', 'cert', 'campaign'}


@threat_graph_bp.route('/search', methods=['GET'])
@jwt_required()
def search_graph():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    org_id = getattr(user, 'organization_id', None) if user else None
    q = (request.args.get('q') or '').strip()

    query = apply_tenant_filter(ThreatIndicator.query, ThreatIndicator, user_id, org_id)
    if q:
        query = query.filter(ThreatIndicator.value.ilike(f'%{q}%'))
    indicators = query.order_by(ThreatIndicator.last_seen.desc()).limit(50).all()

    ind_ids = [i.id for i in indicators]
    rels = (
        ThreatRelationship.query.filter(
            (ThreatRelationship.source_id.in_(ind_ids)) | (ThreatRelationship.target_id.in_(ind_ids))
        ).all()
        if ind_ids
        else []
    )
    return jsonify({
        'indicators': [i.to_dict() for i in indicators],
        'relationships': [
            {
                'id': r.id,
                'source_id': r.source_id,
                'target_id': r.target_id,
                'relation_type': r.relation_type,
                'confidence': r.confidence,
                'provenance': r.provenance,
            }
            for r in rels
        ],
    }), 200


@threat_graph_bp.route('/indicators', methods=['POST'])
@jwt_required()
def create_indicator():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    org_id = getattr(user, 'organization_id', None) if user else None
    data = request.get_json() or {}

    ind_type = (data.get('indicator_type') or '').lower().strip()
    value = (data.get('value') or '').strip()
    confidence = float(data.get('confidence', 0.5))
    if ind_type not in ALLOWED_TYPES or not value or not (0.0 <= confidence <= 1.0):
        return jsonify({'error': 'Invalid indicator_type, value, or confidence'}), 400

    ind = ThreatIndicator(
        user_id=user_id,
        organization_id=org_id,
        indicator_type=ind_type,
        value=value[:512],
        source=str(data.get('source', 'SHA Engine'))[:128],
        confidence=confidence,
    )
    db.session.add(ind)
    db.session.commit()
    return jsonify({'data': ind.to_dict()}), 201
