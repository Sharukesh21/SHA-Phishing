import os
import datetime

os.makedirs('test_emails', exist_ok=True)

now_str = datetime.datetime.now().strftime('%d %b %Y %H:%M:%S +0000')

safe = f'''From: hr@aegis.com
To: test@aegis.com
Date: {now_str}
Subject: Quarterly All-Hands Meeting

Team,

Just a reminder that our Q3 All-Hands meeting will be held this Friday in the main conference room. 
Please review the attached agenda.

Thanks,
HR Team
'''

phishing = f'''From: security-alert@microsoft-support-secure.com
To: test@aegis.com
Date: {now_str}
Subject: URGENT: Unusual sign-in activity on your account

Dear user,

We detected unusual login activity on your Microsoft 365 account from an unknown device in Russia.

If this was not you, please click the link below immediately to verify your identity and secure your account:
http://microsoft-secure-login-verify-account.com/auth/login

Failure to verify within 24 hours will result in permanent account suspension.

Microsoft Security Team
'''

with open('test_emails/01_safe_email.eml', 'w', encoding='utf-8') as f:
    f.write(safe)

with open('test_emails/02_phishing_email.eml', 'w', encoding='utf-8') as f:
    f.write(phishing)
    
print('Test emails created successfully.')
