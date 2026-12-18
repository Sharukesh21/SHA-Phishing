import os
import re

env_file = 'backend_legacy/.env'
if os.path.exists(env_file):
    with open(env_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # Google OAuth Keys
    google_id = '983126034676-9i88tr4bvh0vlm7dj1p1t7sj9jpu1124.apps.googleusercontent.com'
    google_secret = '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'
    
    # SMTP Keys (SendGrid format based on the key prefix 'SG.')
    smtp_server = 'smtp.sendgrid.net'
    smtp_port = '587'
    smtp_user = 'apikey'
    smtp_pass = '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'

    # Update or append Google variables
    if 'GOOGLE_CLIENT_ID=' in content:
        content = re.sub(r'GOOGLE_CLIENT_ID=.*', f'GOOGLE_CLIENT_ID={google_id}', content)
    else:
        content += f'\nGOOGLE_CLIENT_ID={google_id}'
        
    if 'GOOGLE_CLIENT_SECRET=' in content:
        content = re.sub(r'GOOGLE_CLIENT_SECRET=.*', f'GOOGLE_CLIENT_SECRET={google_secret}', content)
    else:
        content += f'\nGOOGLE_CLIENT_SECRET={google_secret}'

    # Update or append SMTP variables
    if 'SMTP_SERVER=' in content:
        content = re.sub(r'SMTP_SERVER=.*', f'SMTP_SERVER={smtp_server}', content)
    else:
        content += f'\nSMTP_SERVER={smtp_server}'
        
    if 'SMTP_PORT=' in content:
        content = re.sub(r'SMTP_PORT=.*', f'SMTP_PORT={smtp_port}', content)
    else:
        content += f'\nSMTP_PORT={smtp_port}'
        
    if 'SMTP_USER=' in content:
        content = re.sub(r'SMTP_USER=.*', f'SMTP_USER={smtp_user}', content)
    else:
        content += f'\nSMTP_USER={smtp_user}'
        
    if 'SMTP_PASSWORD=' in content:
        content = re.sub(r'SMTP_PASSWORD=.*', f'SMTP_PASSWORD={smtp_pass}', content)
    else:
        content += f'\nSMTP_PASSWORD={smtp_pass}'

    with open(env_file, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Google OAuth and SendGrid SMTP keys injected into .env file successfully.")
else:
    print(".env file not found.")
