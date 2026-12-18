from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.billing_service import BillingService

billing_bp = Blueprint('billing_v1', __name__)

@billing_bp.route('/checkout', methods=['POST'])
@jwt_required()
def create_checkout():
    import os
    user_id = get_jwt_identity()
    data = request.json or {}
    tier = data.get('tier', 'pro')
    
    # Map the requested tier to the correct Razorpay Plan ID from .env
    if tier == 'enterprise':
        plan_id = os.getenv('RAZORPAY_ENTERPRISE_PLAN_ID')
    else:
        plan_id = os.getenv('RAZORPAY_PRO_PLAN_ID')
        
    if not plan_id:
        return jsonify({"error": "Plan ID not configured on server"}), 500
    
    result, error = BillingService.create_checkout_session(user_id, plan_id)
    if error:
        return jsonify({"error": error}), 400
        
    return jsonify(result)

@billing_bp.route('/webhook', methods=['POST'])
def razorpay_webhook():
    payload = request.data
    sig_header = request.headers.get('X-Razorpay-Signature')
    
    if not sig_header:
        return jsonify({"error": "Missing signature"}), 400
        
    success, msg = BillingService.handle_webhook(payload, sig_header)
    
    if success:
        return jsonify({"status": "success"}), 200
    else:
        return jsonify({"error": msg}), 400
