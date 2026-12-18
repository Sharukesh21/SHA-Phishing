import re

file_path = 'backend_legacy/app/controllers/v1/enterprise_controller.py'
with open(file_path, 'r') as f:
    content = f.read()

# We need a new endpoint to get a demo tracking token for a campaign so the UI can simulate a click
demo_endpoint = '''
@enterprise_bp.route('/simulations/<int:campaign_id>/demo-token', methods=['GET'])
@jwt_required()
def get_demo_token(campaign_id):
    from app.models.enterprise import SimulationTarget
    org_id = require_org_id()
    if isinstance(org_id, tuple): return org_id
    
    target = SimulationTarget.query.filter_by(campaign_id=campaign_id).first()
    if not target:
        return jsonify({"error": "No targets found for this campaign"}), 404
        
    return jsonify({"token": target.tracking_token}), 200
'''

if 'demo-token' not in content:
    content = content.replace('# -- SIEM Webhooks', demo_endpoint + '\n# -- SIEM Webhooks')
    with open(file_path, 'w') as f:
        f.write(content)
    print("Added /demo-token endpoint.")
else:
    print("Already exists.")
