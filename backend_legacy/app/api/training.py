from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.training import TrainingCampaign, TrainingEnrolment
from app.models.user import User
from app.services.training_analytics import compute_training_metrics
from app.utils.tenant import apply_tenant_filter

training_bp = Blueprint('training_v1', __name__)


@training_bp.route('/campaigns', methods=['GET', 'POST'])
@jwt_required()
def campaigns():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    org_id = getattr(user, 'organization_id', None) if user else None

    if request.method == 'GET':
        rows = apply_tenant_filter(TrainingCampaign.query, TrainingCampaign, user_id, org_id).all()
        return jsonify({
            'data': [{'id': r.id, 'title': r.title, 'module_name': r.module_name} for r in rows]
        }), 200

    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    if not title:
        return jsonify({'error': 'title is required'}), 400
    c = TrainingCampaign(
        user_id=user_id,
        organization_id=org_id,
        title=title[:256],
        module_name=str(data.get('module_name', 'phishing_basics'))[:128],
    )
    db.session.add(c)
    db.session.commit()
    return jsonify({'id': c.id, 'title': c.title, 'module_name': c.module_name}), 201


@training_bp.route('/campaigns/<int:campaign_id>/complete', methods=['POST'])
@jwt_required()
def complete_training(campaign_id):
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    org_id = getattr(user, 'organization_id', None) if user else None

    campaign = apply_tenant_filter(TrainingCampaign.query, TrainingCampaign, user_id, org_id).filter_by(id=campaign_id).first()
    if not campaign:
        return jsonify({'error': 'Training campaign not found'}), 404

    data = request.get_json() or {}
    passed = bool(data.get('passed', True))

    enrolment = TrainingEnrolment.query.filter_by(campaign_id=campaign.id, user_id=user_id).first()
    if not enrolment:
        enrolment = TrainingEnrolment(campaign_id=campaign.id, user_id=user_id, organization_id=org_id)
        db.session.add(enrolment)
    enrolment.completed = True
    enrolment.passed = passed
    enrolment.completed_at = datetime.now(timezone.utc)
    db.session.commit()

    all_enrolments = apply_tenant_filter(
        TrainingEnrolment.query.filter_by(campaign_id=campaign.id),
        TrainingEnrolment,
        user_id,
        org_id,
    ).all()
    metrics = compute_training_metrics([{'completed': e.completed, 'passed': e.passed} for e in all_enrolments])
    return jsonify({'campaign_id': campaign.id, 'metrics': metrics}), 200
