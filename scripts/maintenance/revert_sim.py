import os
import re

file_path = 'backend_legacy/app/services/simulation_service.py'
if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Revert _send_emails_only
    old_send_logic = '''    if not all([server, port, user, password]):
        logger.warning(f"SMTP not fully configured. Emails mocked for campaign {campaign_id}")
        return'''
        
    new_send_logic = '''    if not all([server, port, user, password]):
        logger.error(f"STRICT MODE: SMTP not fully configured. Campaign {campaign_id} aborted.")
        campaign.status = 'failed'
        campaign.emails_sent = 0
        db.session.commit()
        raise ValueError("SMTP credentials missing in .env file. Cannot send real emails.")'''
        
    content = content.replace(old_send_logic, new_send_logic)
    
    # Revert optimistic UI setup in create_campaign
    old_optimistic = '''        # Mark as running immediately so UI shows correct state right away
        campaign.status = 'running'
        campaign.emails_sent = len(target_emails)  # Optimistic count
        db.session.commit()'''
        
    new_optimistic = '''        # Strict mode: keep as 'scheduled' until thread actually connects to SMTP
        db.session.commit()'''
        
    content = content.replace(old_optimistic, new_optimistic)

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Simulator strict mode enforced.")
