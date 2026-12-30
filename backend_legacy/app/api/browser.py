from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.feature_extractors.url_normalizer import normalize_url, inspect_url_indicators

browser_bp = Blueprint('browser', __name__)
_USER_SETTINGS: dict[int, dict] = {}


@browser_bp.route('/check-url', methods=['POST'])
@jwt_required()
def check_url():
    data = request.get_json() or {}
    normalized = normalize_url(data.get('url', ''))
    if not normalized:
        return jsonify({'error': 'Valid URL is required'}), 400
    indicators = inspect_url_indicators(normalized)
    risk_level = 'suspicious' if indicators else 'safe'
    return jsonify({
        'url': normalized,
        'risk_level': risk_level,
        'indicators': indicators,
    }), 200


@browser_bp.route('/report', methods=['POST'])
@jwt_required()
def report_url():
    data = request.get_json() or {}
    normalized = normalize_url(data.get('url', ''))
    if not normalized:
        return jsonify({'error': 'Valid URL is required'}), 400
    return jsonify({'message': 'URL reported', 'url': normalized}), 201


@browser_bp.route('/settings', methods=['GET', 'PUT'])
@jwt_required()
def browser_settings():
    user_id = int(get_jwt_identity())
    if request.method == 'GET':
        return jsonify(_USER_SETTINGS.get(user_id, {'enabled': True, 'block_malicious': True})), 200
    data = request.get_json() or {}
    _USER_SETTINGS[user_id] = {
        'enabled': bool(data.get('enabled', True)),
        'block_malicious': bool(data.get('block_malicious', True)),
    }
    return jsonify(_USER_SETTINGS[user_id]), 200
