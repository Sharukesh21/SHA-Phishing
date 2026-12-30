"""
Enterprise Controller for Phase 9 and 10
Handles Inbox Integrations, Simulations, and SIEM Webhooks.
"""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.user import User
from app.services.inbox_service import InboxService
from app.services.simulation_service import SimulationService
from app.services.siem_service import SiemService

enterprise_bp = Blueprint('enterprise', __name__, url_prefix='/api/v1/enterprise')

from app.utils.admin_utils import is_admin, get_current_user, ADMIN_EMAIL

def get_org_id():
    user = get_current_user()
    return user.organization_id if user else None

def require_org_id():
    """
    Returns the org_id to scope queries by.
    - Super-admin (test@aegis.com): returns None → caller sees ALL data
    - Pro / Enterprise tier users: returns their own org_id → scoped to their org
    - Free tier users: 403 — enterprise features require a paid plan
    """
    user = get_current_user()
    if not user:
        return jsonify({"error": "Authentication required"}), 401
    # Super-admin: unrestricted access
    if is_admin(user):
        return None
    # Paid tier: scoped to their organisation
    paid_tiers = ('pro', 'enterprise')
    user_tier = getattr(user, 'tier', 'free') or 'free'
    if user_tier.lower() in paid_tiers:
        if not user.organization_id:
            return jsonify({"error": "User does not belong to an organization"}), 403
        return user.organization_id
    # Free tier: blocked
    return jsonify({"error": "Enterprise features require a Pro or Enterprise plan. Please upgrade via Billing."}), 403

# ── Inbox Integrations (Phase 9) ────────────────────────────────────────────────
@enterprise_bp.route('/inbox', methods=['GET'])
@jwt_required()
def get_inbox_integrations():
    org_id = require_org_id()
    if isinstance(org_id, tuple): return org_id # Error response
    integrations = InboxService.get_integrations(org_id)
    return jsonify({"data": [i.to_dict() for i in integrations]}), 200

@enterprise_bp.route('/inbox/oauth/login', methods=['GET'])
@jwt_required()
def get_oauth_login_url():
    org_id = require_org_id()
    if isinstance(org_id, tuple): return org_id
    
    user = get_current_user()
    if org_id is None and user:
        org_id = user.organization_id
        
    provider = request.args.get('provider')
    if provider not in ['microsoft', 'google']:
        return jsonify({"error": "Invalid provider"}), 400
        
    try:
        import secrets
        from app.services.redis_state import set_ephemeral_state
        state_token = secrets.token_urlsafe(32)
        set_ephemeral_state(
            f"oauth:{state_token}",
            {"org_id": org_id, "provider": provider},
            ttl_seconds=600,
        )
        auth_url = InboxService.get_oauth_url(provider, org_id)
        if "state=" in auth_url:
            import re
            auth_url = re.sub(r"state=[^&]+", f"state={state_token}", auth_url)
        else:
            sep = "&" if "?" in auth_url else "?"
            auth_url = f"{auth_url}{sep}state={state_token}"
        return jsonify({"url": auth_url}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@enterprise_bp.route('/inbox/oauth/callback', methods=['GET'])
def oauth_callback():
    code = request.args.get('code')
    state = request.args.get('state')
    
    if not code or not state:
        return jsonify({"error": "Missing code or state"}), 400
        
    try:
        from flask import current_app, redirect
        from app.services.redis_state import pop_ephemeral_state
        base_url = current_app.config.get('FRONTEND_URLS', ['http://localhost:5000'])[0]
        entry = pop_ephemeral_state(f"oauth:{state}")
        if not entry:
            return redirect(f"{base_url}/enterprise?oauth=error&reason=invalid_state")
        org_id = entry["org_id"]
        provider = entry["provider"]
        
        InboxService.handle_oauth_callback(provider, code, org_id)
        return redirect(f"{base_url}/enterprise?oauth=success")
    except Exception as e:
        import logging
        logging.error(f"OAuth Callback Error: {str(e)}")
        from flask import current_app, redirect
        base_url = current_app.config.get('FRONTEND_URLS', ['http://localhost:5000'])[0]
        return redirect(f"{base_url}/enterprise?oauth=error")

# ── Simulation Campaigns (Phase 10A) ───────────────────────────────────────────
@enterprise_bp.route('/simulations', methods=['GET'])
@jwt_required()
def get_simulations():
    org_id = require_org_id()
    if isinstance(org_id, tuple): return org_id
    campaigns = SimulationService.get_campaigns(org_id)
    return jsonify({"data": [c.to_dict() for c in campaigns]}), 200

@enterprise_bp.route('/simulations', methods=['POST'])
@jwt_required()
def create_simulation():
    org_id = require_org_id()
    if isinstance(org_id, tuple): return org_id
    
    user = get_current_user()
    if org_id is None and user:
        org_id = user.organization_id
        
    user_id = get_jwt_identity()
    
    data = request.get_json()
    name = data.get('name')
    template = data.get('template')
    target_emails = data.get('target_emails', [])
    
    if not name or not template or not target_emails:
        return jsonify({"error": "Name, template, and target_emails are required"}), 400
        
    campaign = SimulationService.create_campaign(org_id, user_id, name, template, target_emails)
    return jsonify({"message": "Campaign scheduled", "data": campaign.to_dict()}), 201

@enterprise_bp.route('/simulations/track/open/<token>', methods=['GET'])
def track_open(token):
    from app.models.enterprise import SimulationTarget, SimulationCampaign
    from app import db
    from datetime import datetime, UTC
    import base64
    from flask import Response
    
    target = SimulationTarget.query.filter_by(tracking_token=token).first()
    if target:
        if not target.email_opened_at:
            target.email_opened_at = datetime.now(UTC)
        campaign = db.session.get(SimulationCampaign, target.campaign_id)
        if campaign:
            campaign.emails_opened = (campaign.emails_opened or 0) + 1
        db.session.commit()
        
    gif = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
    return Response(gif, mimetype="image/gif")

@enterprise_bp.route('/simulations/track/click/<token>', methods=['GET'])
def track_click(token):
    from app.models.enterprise import SimulationTarget, SimulationCampaign
    from app import db
    from datetime import datetime, UTC
    from flask import redirect, current_app
    
    target = SimulationTarget.query.filter_by(tracking_token=token).first()
    if target:
        campaign = db.session.get(SimulationCampaign, target.campaign_id)
        
        # Track email open if not tracked yet
        if not target.email_opened_at:
            target.email_opened_at = datetime.now(UTC)
            if campaign:
                campaign.emails_opened = (campaign.emails_opened or 0) + 1
        elif campaign and (campaign.emails_opened or 0) == 0:
            campaign.emails_opened = 1
                
        # Track click
        target.link_clicked_at = datetime.now(UTC)
        if campaign:
            campaign.links_clicked = (campaign.links_clicked or 0) + 1
            
        db.session.commit()
        
    frontend_url = current_app.config.get('FRONTEND_URLS', ['http://localhost:5000'])[0]
    return redirect(f"{frontend_url}/training/phished.html")

# ── SIEM Webhooks (Phase 10B) ──────────────────────────────────────────────────
@enterprise_bp.route('/webhooks', methods=['GET'])
@jwt_required()
def get_webhooks():
    org_id = require_org_id()
    if isinstance(org_id, tuple): return org_id
    webhooks = SiemService.get_webhooks(org_id)
    return jsonify({"data": [w.to_dict() for w in webhooks]}), 200

@enterprise_bp.route('/webhooks', methods=['POST'])
@jwt_required()
def create_webhook():
    org_id = require_org_id()
    if isinstance(org_id, tuple): return org_id
    
    user = get_current_user()
    if org_id is None and user:
        org_id = user.organization_id
    
    data = request.get_json()
    name = data.get('name')
    provider = data.get('provider')
    url = data.get('url')
    event_types = data.get('event_types', [])
    secret_header = data.get('secret_header')
    secret_value = data.get('secret_value')
    
    if not name or not provider or not url:
        return jsonify({"error": "Name, provider, and url are required"}), 400

    from urllib.parse import urlparse
    import ipaddress, socket
    parsed = urlparse(url)
    if parsed.scheme != 'https' or not parsed.hostname:
        return jsonify({"error": "Webhook URL must use HTTPS with a valid hostname"}), 400
    try:
        resolved_ip = ipaddress.ip_address(socket.gethostbyname(parsed.hostname))
        if resolved_ip.is_private or resolved_ip.is_loopback or resolved_ip.is_link_local or resolved_ip.is_reserved:
            return jsonify({"error": "Webhook destination IP is not allowed"}), 400
    except Exception:
        return jsonify({"error": "Unable to resolve webhook hostname"}), 400
        
    webhook = SiemService.create_webhook(org_id, name, provider, url, event_types, secret_header, secret_value)
    return jsonify({"message": "Webhook created", "data": webhook.to_dict()}), 201

@enterprise_bp.route('/simulations/<int:campaign_id>/demo-token', methods=['GET'])
@jwt_required()
def get_demo_token(campaign_id):
    from app.models.enterprise import SimulationTarget, SimulationCampaign
    from app import db
    import uuid
    
    campaign = db.session.get(SimulationCampaign, campaign_id)
    if not campaign:
        return jsonify({"error": "Campaign not found"}), 404
        
    target = SimulationTarget.query.filter_by(campaign_id=campaign_id).first()
    if not target:
        target = SimulationTarget(
            campaign_id=campaign.id,
            email="demo.target@company.com",
            tracking_token=uuid.uuid4().hex
        )
        db.session.add(target)
        db.session.commit()
        
    return jsonify({
        "token": target.tracking_token,
        "email": target.email,
        "campaign_id": campaign.id,
        "campaign_name": campaign.name
    }), 200

