from flask import Blueprint, request, jsonify, make_response, current_app
from flask_jwt_extended import set_access_cookies, jwt_required, get_jwt_identity
from app.services.auth_service import AuthService
from app import limiter

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
@limiter.limit("5 per minute")
def register():
    data = request.get_json(silent=True) or {}
    
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    
    if not username or not email or not password:
        return jsonify({"error": "Missing required fields"}), 400
        
    result, status_code = AuthService.register_user(username, email, password)
    
    response = make_response(jsonify(result))
    if status_code in (200, 201) and "access_token" in result:
        set_access_cookies(response, result["access_token"])
    return response, status_code


@auth_bp.route('/login', methods=['POST'])
@limiter.limit("10 per minute")
def login():
    data = request.get_json(silent=True) or {}
    
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({"error": "Missing email or password"}), 400
        
    result, status_code = AuthService.login_user(email, password)
    
    response = make_response(jsonify(result))
    if status_code in (200, 201) and "access_token" in result:
        set_access_cookies(response, result["access_token"])
    return response, status_code


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    current_user_id = get_jwt_identity()
    result, status_code = AuthService.get_user_by_id(current_user_id)
    if status_code == 200:
        return jsonify(result['user']), status_code
    
    response = make_response(jsonify(result))
    if status_code in (200, 201) and "access_token" in result:
        set_access_cookies(response, result["access_token"])
    return response, status_code


@auth_bp.route('/google', methods=['POST'])
def google_login():
    data = request.get_json(silent=True) or {}
    token = data.get('token')
    
    if not token:
        return jsonify({"error": "Missing Google token"}), 400
        
    result, status_code = AuthService.google_login_user(token)
    
    response = make_response(jsonify(result))
    if status_code in (200, 201) and "access_token" in result:
        set_access_cookies(response, result["access_token"])
    return response, status_code


@auth_bp.route('/config', methods=['GET'])
def get_config():
    return jsonify({
        "extension_id": current_app.config.get("EXTENSION_ID")
    }), 200


@auth_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    from app.models.user import User
    from app import db
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))
    if not user:
        return jsonify({"error": "User not found"}), 404
        
    data = request.get_json(silent=True) or {}
    new_username = data.get('username')
    new_email = data.get('email')
    
    if new_username:
        user.username = new_username.strip()
    if new_email:
        user.email = new_email.strip()
        
    db.session.commit()
    return jsonify({"message": "Profile updated successfully", "user": user.to_dict()}), 200


@auth_bp.route('/password', methods=['PUT'])
@jwt_required()
def update_password():
    from app.models.user import User
    from app import db, bcrypt
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))
    if not user:
        return jsonify({"error": "User not found"}), 404
        
    data = request.get_json(silent=True) or {}
    current_password = data.get('current_password')
    new_password = data.get('new_password')
    
    if not current_password or not new_password:
        return jsonify({"error": "Current and new password are required"}), 400
        
    if not bcrypt.check_password_hash(user.password_hash, current_password):
        return jsonify({"error": "Incorrect current password"}), 400
        
    user.password_hash = bcrypt.generate_password_hash(new_password).decode('utf-8')
    db.session.commit()
    return jsonify({"message": "Password changed successfully"}), 200

