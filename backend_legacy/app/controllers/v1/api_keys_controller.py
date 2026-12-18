from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.auth_service_v2 import AuthService

api_keys_bp = Blueprint('api_keys_v1', __name__)
auth_service = AuthService()

@api_keys_bp.route('/', methods=['GET'])
@jwt_required()
def list_keys():
    user_id = get_jwt_identity()
    user = auth_service.user_repo.get_by_id(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
        
    keys = auth_service.api_key_repo.get_org_keys(user.organization_id)
    return jsonify({
        "data": [
            {
                "id": k.id,
                "name": k.name,
                "prefix": k.prefix,
                "scopes": k.scopes,
                "created_at": k.created_at.isoformat(),
                "last_used": k.last_used.isoformat() if k.last_used else None,
                "is_active": k.is_active
            } for k in keys
        ]
    })

@api_keys_bp.route('/', methods=['POST'])
@jwt_required()
def create_key():
    user_id = get_jwt_identity()
    user = auth_service.user_repo.get_by_id(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
        
    # RBAC Check: Only org_owner, org_admin, or super-admin can create API keys
    from app.utils.admin_utils import is_admin
    if user.role not in ['org_owner', 'org_admin'] and not is_admin(user):
        return jsonify({"error": "Unauthorized. Only organization admins can create API keys."}), 403

    data = request.json or {}
    name = data.get('name')
    scopes = data.get('scopes', [])
    
    if not name:
        return jsonify({"error": "Name is required"}), 400
        
    raw_key, api_key = auth_service.generate_api_key(user_id, user.organization_id, name, scopes)
    
    return jsonify({
        "message": "API key created successfully. Save this key, it will not be shown again.",
        "key": raw_key,
        "data": {
            "id": api_key.id,
            "name": api_key.name,
            "prefix": api_key.prefix,
            "scopes": api_key.scopes,
            "created_at": api_key.created_at.isoformat()
        }
    }), 201

@api_keys_bp.route('/<int:key_id>', methods=['DELETE'])
@jwt_required()
def revoke_key(key_id):
    user_id = get_jwt_identity()
    user = auth_service.user_repo.get_by_id(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
        
    # RBAC Check: Only org_owner, org_admin, or super-admin can revoke API keys
    from app.utils.admin_utils import is_admin
    if user.role not in ['org_owner', 'org_admin'] and not is_admin(user):
        return jsonify({"error": "Unauthorized. Only organization admins can revoke API keys."}), 403
        
    success = auth_service.revoke_api_key(key_id, user.organization_id)
    if success:
        return jsonify({"message": "API key revoked successfully"})
    return jsonify({"error": "Key not found or unauthorized"}), 404
