from urllib.parse import urlparse
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.feature_extractors.url_normalizer import (
    normalize_url,
    inspect_url_indicators,
    detect_brand_impersonation,
)
from app.models.browser import BrowserSetting, BrowserReport

browser_bp = Blueprint('browser', __name__)


@browser_bp.route('/check-url', methods=['POST'])
@jwt_required()
def check_url():
    data = request.get_json() or {}
    normalized = normalize_url(data.get('url', ''))
    if not normalized:
        return jsonify({'error': 'Valid URL is required'}), 400
    indicators = inspect_url_indicators(normalized)
    host = urlparse(normalized).hostname or ''
    brand_hit = detect_brand_impersonation(host)
    if brand_hit:
        indicators.append(brand_hit)
    risk_level = 'suspicious' if indicators else 'safe'
    return jsonify({
        'url': normalized,
        'risk_level': risk_level,
        'indicators': indicators,
    }), 200


@browser_bp.route('/report', methods=['POST'])
@jwt_required()
def report_url():
    user_id = int(get_jwt_identity())
    data = request.get_json() or {}
    normalized = normalize_url(data.get('url', ''))
    if not normalized:
        return jsonify({'error': 'Valid URL is required'}), 400

    existing = BrowserReport.query.filter_by(user_id=user_id, url=normalized[:2048]).first()
    if not existing:
        db.session.add(BrowserReport(user_id=user_id, url=normalized[:2048]))
        db.session.commit()
    return jsonify({'message': 'URL reported', 'url': normalized}), 201


@browser_bp.route('/settings', methods=['GET', 'PUT'])
@jwt_required()
def browser_settings():
    user_id = int(get_jwt_identity())
    setting = BrowserSetting.query.filter_by(user_id=user_id).first()
    if request.method == 'GET':
        if not setting:
            return jsonify({'enabled': True, 'block_malicious': True}), 200
        return jsonify({'enabled': setting.enabled, 'block_malicious': setting.block_malicious}), 200

    data = request.get_json() or {}
    if not setting:
        setting = BrowserSetting(user_id=user_id)
        db.session.add(setting)
    setting.enabled = bool(data.get('enabled', True))
    setting.block_malicious = bool(data.get('block_malicious', True))
    db.session.commit()
    return jsonify({'enabled': setting.enabled, 'block_malicious': setting.block_malicious}), 200
