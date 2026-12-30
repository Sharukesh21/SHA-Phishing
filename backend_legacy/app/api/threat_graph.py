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

    tenant_indicators = apply_tenant_filter(ThreatIndicator.query, ThreatIndicator, user_id, org_id)
    all_tenant_ids = [i.id for i in tenant_indicators.all()]

    query = tenant_indicators
    if q:
        query = query.filter(ThreatIndicator.value.ilike(f'%{q}%'))
    indicators = query.order_by(ThreatIndicator.last_seen.desc()).limit(50).all()

    rels = (
        ThreatRelationship.query.filter(
            ThreatRelationship.source_id.in_(all_tenant_ids),
            ThreatRelationship.target_id.in_(all_tenant_ids),
        ).all()
        if all_tenant_ids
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


@threat_graph_bp.route('/relationships', methods=['POST'])
@jwt_required()
def create_relationship():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    org_id = getattr(user, 'organization_id', None) if user else None
    data = request.get_json() or {}

    source_id = data.get('source_id')
    target_id = data.get('target_id')
    relation_type = (data.get('relation_type') or '').strip()
    if not source_id or not target_id or not relation_type:
        return jsonify({'error': 'source_id, target_id, and relation_type are required'}), 400

    src = apply_tenant_filter(ThreatIndicator.query, ThreatIndicator, user_id, org_id).filter_by(id=int(source_id)).first()
    dst = apply_tenant_filter(ThreatIndicator.query, ThreatIndicator, user_id, org_id).filter_by(id=int(target_id)).first()
    if not src or not dst:
        return jsonify({'error': 'Source or target indicator not found for this tenant'}), 404

    rel = ThreatRelationship(
        organization_id=org_id,
        source_id=src.id,
        target_id=dst.id,
        relation_type=relation_type[:64],
        confidence=float(data.get('confidence', 0.5)),
        provenance=str(data.get('provenance', 'SHA Correlation'))[:128],
    )
    db.session.add(rel)
    db.session.commit()
    return jsonify({'id': rel.id, 'source_id': rel.source_id, 'target_id': rel.target_id}), 201
