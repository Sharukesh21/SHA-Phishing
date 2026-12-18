import os

os.makedirs('test_emails', exist_ok=True)

# 1. Safe Email
safe_eml = ""
From: support@github.com
To: test@aegis.com
Subject: Welcome to GitHub
Date: Tue, 06 Oct 2026 10:00:00 +0000

Hello,
Welcome to GitHub! Your account has been successfully created.
You can now start pushing code to your repositories.

Thanks,
The GitHub Team
""
with open('test_emails/01_safe_github.eml', 'w') as f:
    f.write(safe_eml)

# 2. Phishing Email
phish_eml = ""
From: security-alert@paypal-update-service.tk
To: test@aegis.com
Subject: URGENT: Your PayPal Account Has Been Suspended!
Date: Tue, 06 Oct 2026 10:05:00 +0000

Dear Customer,

We noticed suspicious activity on your account. Your account has been permanently suspended.
You MUST verify your identity immediately or your funds will be seized.

Click the link below to verify your account NOW:
http://paypal-secure-login-update.tk/auth/verify?token=12345

Failure to act within 24 hours will result in permanent suspension.

Regards,
PayPal Security Team
""
with open('test_emails/02_phishing_paypal.eml', 'w') as f:
    f.write(phish_eml)

# 3. Suspicious Invoice Email
suspicious_eml = ""
From: billing@unknown-vendor-123.com
To: test@aegis.com
Subject: Invoice #99812 - Payment Overdue
Date: Tue, 06 Oct 2026 10:10:00 +0000

Hi,

Please find attached the invoice for the recent services.
The payment of ,500.00 is currently overdue.

Please process this wire transfer immediately to avoid late fees.
Link to invoice portal: http://invoice-payment-gateway-77.com/login

Thank you.
""
with open('test_emails/03_suspicious_invoice.eml', 'w') as f:
    f.write(suspicious_eml)

print("Created 3 test .eml files in the 'test_emails' folder!")
