import os
import json

config_dir = 'backend_legacy/app/config'
os.makedirs(config_dir, exist_ok=True)
template_file = os.path.join(config_dir, 'phishing_templates.json')

# Create the dynamic templates JSON
templates = {
    "Password Reset Request": {
        "subject": "Action Required: Password Expiry Notice",
        "plain": "Your password expires in 24 hours. Reset it here: {click_url}",
        "html": "<!DOCTYPE html><html><body><div style='font-family:Arial,sans-serif;padding:20px;max-width:600px;margin:0 auto;border:1px solid #ddd;border-radius:5px;'><h2 style='color:#d32f2f;'>Password Expiry Notice</h2><p>Dear {username},</p><p>Your corporate network password is set to expire in exactly 24 hours.</p><p>Please use the link below to securely update your credentials and retain access.</p><a href='{click_url}' style='display:inline-block;padding:10px 20px;background:#1565c0;color:#fff;text-decoration:none;border-radius:3px;'>Reset Password Now</a><img src='{pixel_url}' width='1' height='1' style='display:none' />{footer}</div></body></html>"
    },
    "CEO Wire Transfer": {
        "subject": "URGENT: Confidential Wire Transfer Request",
        "plain": "Please process this wire transfer immediately: {click_url}",
        "html": "<!DOCTYPE html><html><body><div style='font-family:Arial,sans-serif;padding:20px;max-width:600px;margin:0 auto;'><p>Hi {username},</p><p>I am tied up in meetings all day but need you to process a highly confidential wire transfer for a new acquisition.</p><p>Please review the attached invoice details and initiate the transfer ASAP.</p><a href='{click_url}' style='color:#1565c0;font-weight:bold;'>Review Wire Instructions (Secure Link)</a><p>Do not discuss this with anyone else until the transaction clears.</p><p>Thanks,<br>CEO</p><img src='{pixel_url}' width='1' height='1' style='display:none' />{footer}</div></body></html>"
    },
    "Package Delivery": {
        "subject": "Delivery Exception: Action Required for your Package",
        "plain": "Your package could not be delivered. Reschedule here: {click_url}",
        "html": "<!DOCTYPE html><html><body><div style='font-family:Arial,sans-serif;padding:20px;max-width:600px;margin:0 auto;background:#f9f9f9;border:1px solid #eaeaea;'><h2 style='color:#ff9900;'>Delivery Attempt Failed</h2><p>Hello,</p><p>We attempted to deliver your package this morning but nobody was available to sign for it.</p><p>To avoid the package being returned to the sender, please reschedule your delivery immediately.</p><a href='{click_url}' style='display:inline-block;padding:10px 20px;background:#ff9900;color:#fff;text-decoration:none;border-radius:3px;font-weight:bold;'>Reschedule Delivery</a><img src='{pixel_url}' width='1' height='1' style='display:none' />{footer}</div></body></html>"
    },
    "Microsoft 365 Login": {
        "subject": "Microsoft 365: Unusual sign-in activity",
        "plain": "Unusual sign-in activity detected. Review here: {click_url}",
        "html": "<!DOCTYPE html><html><body><div style='font-family:\"Segoe UI\",Arial,sans-serif;padding:20px;max-width:600px;margin:0 auto;'><img src='https://upload.wikimedia.org/wikipedia/commons/4/44/Microsoft_logo.svg' width='100' style='margin-bottom:20px;'><h2 style='font-weight:normal;color:#333;'>Unusual sign-in activity</h2><p>We detected something unusual about a recent sign-in to the Microsoft account <strong>{email}</strong>.</p><p>Please review your recent activity and we'll help you secure your account.</p><a href='{click_url}' style='display:inline-block;padding:10px 20px;background:#0078d4;color:#fff;text-decoration:none;border-radius:2px;'>Review recent activity</a><img src='{pixel_url}' width='1' height='1' style='display:none' />{footer}</div></body></html>"
    },
    "IT Security Alert": {
        "subject": "Security Alert: Verify Your Account",
        "plain": "Your account requires immediate verification. Verify here: {click_url}",
        "html": "<!DOCTYPE html><html><body style='font-family:Arial,sans-serif;background:#f4f4f4;margin:0;padding:20px'><table width='600' style='background:#fff;margin:0 auto;border-radius:8px;padding:32px;border:1px solid #e0e0e0'><tr><td><h2 style='color:#d32f2f;margin-top:0'>⚠ Security Alert</h2><p style='color:#333'>Dear {username},</p><p style='color:#555'>We have detected unusual activity on your account. Please verify your identity immediately to prevent account suspension.</p><p style='text-align:center;margin:32px 0'><a href='{click_url}' style='background:#1565c0;color:#fff;padding:14px 32px;border-radius:6px;text-decoration:none;font-weight:bold;display:inline-block'>Verify My Account &rarr;</a></p><img src='{pixel_url}' width='1' height='1' style='display:none' />{footer}</td></tr></table></body></html>"
    }
}

with open(template_file, 'w', encoding='utf-8') as f:
    json.dump(templates, f, indent=4)

# Now patch the SimulationService to load this JSON file
file_path = 'backend_legacy/app/services/simulation_service.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

new_get_template = '''def get_email_template(template_name, target, click_url, pixel_url, campaign_name):
    import json
    import os
    username = target.email.split('@')[0]
    email = target.email
    
    footer = f\"\"\"
    <hr style="border:none;border-top:1px solid #eee;margin:24px 0">
    <p style="color:#aaa;font-size:11px;text-align:center">IT Security Team &bull; {campaign_name}</p>
    \"\"\"
    
    # Load templates from dynamic JSON configuration instead of hardcoding
    template_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'phishing_templates.json')
    try:
        with open(template_path, 'r', encoding='utf-8') as f:
            templates = json.load(f)
    except Exception:
        templates = {}

    # Fallback to IT Security Alert if not found
    if template_name not in templates:
        template_name = "IT Security Alert"
        
    tpl = templates.get(template_name, templates.get("IT Security Alert", {}))
    
    subject = tpl.get('subject', 'Security Alert')
    plain = tpl.get('plain', '').format(click_url=click_url, username=username, email=email)
    html = tpl.get('html', '').format(click_url=click_url, pixel_url=pixel_url, username=username, email=email, footer=footer)
    
    return subject, plain, html
'''

# Find the def get_email_template... until def _send_emails_only
import re
pattern = re.compile(r'def get_email_template.*?def _send_emails_only', re.DOTALL)
content = re.sub(pattern, new_get_template + '\n\ndef _send_emails_only', content)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Phishing templates moved to JSON configuration.")
