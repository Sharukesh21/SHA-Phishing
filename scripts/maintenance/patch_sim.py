import os

file_path = 'backend_legacy/app/services/simulation_service.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the exception handler in run_in_background to mark campaign as failed
old_thread = '''        def run_in_background(app, camp_id):
            with app.app_context():
                try:
                    _send_emails_only(camp_id)
                except Exception as e:
                    logger.error(f"Background thread failed: {e}")'''

new_thread = '''        def run_in_background(app, camp_id):
            with app.app_context():
                try:
                    _send_emails_only(camp_id)
                except Exception as e:
                    logger.error(f"Background thread failed: {e}")
                    campaign = db.session.get(SimulationCampaign, camp_id)
                    if campaign:
                        campaign.status = 'failed'
                        db.session.commit()'''

if 'logger.error(f"Background thread failed: {e}")' in content and 'campaign.status' not in content[content.find('logger.error(f"Background thread failed: {e}")'):]:
    content = content.replace(old_thread, new_thread)
    
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print("simulation_service.py thread error handling patched.")
