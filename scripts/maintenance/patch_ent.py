import os
import re

file_path = 'backend_legacy/app/controllers/v1/enterprise_controller.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add demo-token endpoint
if 'demo-token' not in content:
    demo_code = '''
@enterprise_bp.route('/simulations/<int:campaign_id>/demo-token', methods=['GET'])
@jwt_required()
def get_demo_token(campaign_id):
    from app.models.simulation import SimulationTarget
    # get first target to demo
    target = SimulationTarget.query.filter_by(campaign_id=campaign_id).first()
    if not target:
        return jsonify({"error": "No targets found for campaign"}), 404
    return jsonify({"token": target.tracking_token}), 200
'''
    # Append before the last few lines or just to the end of the file
    content += demo_code
    print("Added demo-token endpoint.")

# 2. Modify /simulations POST to run synchronously instead of Celery (since Redis is off)
old_post = '''    # Fire background task (Celery)
    from app.tasks.simulator_tasks import run_phishing_campaign
    run_phishing_campaign.delay(campaign.id)

    return jsonify({'''
    
new_post = '''    # Fire background task (Celery) - Changed to Synchronous for Windows/Local environments
    from app.services.simulator_service import SimulatorService
    import threading
    
    # Run in a background thread so the API responds instantly
    def run_sim():
        from app import create_app
        app = create_app()
        with app.app_context():
            SimulatorService.execute_campaign(campaign.id)
            
    thread = threading.Thread(target=run_sim)
    thread.start()

    return jsonify({'''

if 'run_phishing_campaign.delay' in content:
    content = content.replace(old_post, new_post)
    print("Patched Celery task to run in Python Thread.")

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print("Enterprise controller updated.")
