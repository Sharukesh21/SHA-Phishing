from app import create_app, db
from sqlalchemy import text
import random
from datetime import datetime, timedelta, UTC

app = create_app('development')
with app.app_context():
    try:
        # Get Admin User
        admin = db.session.execute(text("SELECT id, organization_id FROM users WHERE email='test@aegis.com'")).fetchone()
        if not admin:
            print("Admin user not found. Cannot seed.")
            exit(1)
        admin_id, admin_org_id = admin[0], admin[1]

        # Generate massive realistic dataset for the last 30 days
        print("Clearing old test scans...")
        db.session.execute(text("DELETE FROM scans"))

        safe_urls = [
            'https://google.com', 'https://github.com', 'https://aws.amazon.com', 'https://microsoft.com', 
            'https://apple.com', 'https://linkedin.com', 'https://stackoverflow.com', 'https://wikipedia.org',
            'https://developer.mozilla.org', 'https://netflix.com', 'https://spotify.com', 'https://zoom.us'
        ]
        
        phishing_urls = [
            'https://paypal-secure-login-update.tk/auth', 'https://apple-id-verify-alert.net/confirm',
            'http://chase-bank-secure.com-login.info', 'https://netflix-payment-failed.cc/update',
            'http://amazon-order-support-ticket.xyz', 'https://microsoft-office365-upgrade.ru/login',
            'http://dhl-package-tracking-update.com/track', 'https://wellsfargo-secure-auth.net',
            'http://facebook-security-check.tk', 'https://instagram-verify-badge.cc/apply'
        ]
        
        suspicious_urls = [
            'https://login.app1e.com', 'http://secure-update-1.com', 'https://payment-gateway-test.io',
            'http://track-parcel-now.net', 'https://auth-verify-session.org', 'http://webmail-upgrade.co'
        ]

        emails = [
            ('Invoice_7381_Overdue.eml', 'phishing'),
            ('Q3_Earnings_Report.eml', 'safe'),
            ('Password_Expiry_Notice.eml', 'phishing'),
            ('IT_Security_Update.eml', 'suspicious'),
            ('Amazon_Shipping_Confirmation.eml', 'safe'),
            ('Action_Required_Account_Locked.eml', 'phishing'),
            ('Team_Meeting_Notes.eml', 'safe'),
            ('Wire_Transfer_Request.eml', 'suspicious')
        ]

        scans_to_insert = []
        now = datetime.now(UTC)

        # Generate 150 scans spread over the last 30 days
        for _ in range(150):
            days_ago = random.randint(0, 30)
            scan_date = now - timedelta(days=days_ago)
            date_str = scan_date.strftime('%Y-%m-%d %H:%M:%S')

            scan_type = random.choices(['url', 'email'], weights=[0.8, 0.2])[0]
            
            if scan_type == 'url':
                status = random.choices(['safe', 'suspicious', 'phishing'], weights=[0.6, 0.15, 0.25])[0]
                if status == 'safe':
                    target = random.choice(safe_urls)
                    score = random.randint(0, 20)
                elif status == 'suspicious':
                    target = random.choice(suspicious_urls)
                    score = random.randint(40, 70)
                else:
                    target = random.choice(phishing_urls)
                    score = random.randint(75, 100)
            else:
                email_tuple = random.choice(emails)
                target = email_tuple[0]
                status = email_tuple[1]
                if status == 'safe': score = random.randint(0, 25)
                elif status == 'suspicious': score = random.randint(45, 65)
                else: score = random.randint(80, 99)

            scans_to_insert.append((admin_id, admin_org_id, scan_type, target, score, status, date_str))

        # Sort chronologically
        scans_to_insert.sort(key=lambda x: x[6])

        # Batch insert
        for s in scans_to_insert:
            # Using parameterized query string formatting for sqlite compatibility
            query = f"INSERT INTO scans (user_id, organization_id, scan_type, target, risk_score, status, created_at) VALUES ({s[0]}, {s[1]}, '{s[2]}', '{s[3]}', {s[4]}, '{s[5]}', '{s[6]}')"
            db.session.execute(text(query))

        db.session.commit()
        print(f"SUCCESS: Seeded {len(scans_to_insert)} highly realistic scans into the database.")

    except Exception as e:
        import traceback
        traceback.print_exc()
        db.session.rollback()
