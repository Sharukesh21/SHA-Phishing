from app import create_app, db, bcrypt
from sqlalchemy import text
from datetime import datetime, timedelta
import json, random

app = create_app('development')
with app.app_context():
    try:
        # ==========================================
        # 1. GET ADMIN ORG ID
        # ==========================================
        admin = db.session.execute(text("SELECT id, organization_id FROM users WHERE email='test@aegis.com'")).fetchone()
        admin_id = admin[0]
        admin_org_id = admin[1]
        print(f"Admin user: id={admin_id}, org_id={admin_org_id}")

        # ==========================================
        # 2. CREATE A SECOND ORG + REGULAR USER
        # ==========================================
        org2 = db.session.execute(text("SELECT id FROM organizations WHERE name='TechCorp Inc'")).fetchone()
        if not org2:
            db.session.execute(text("INSERT INTO organizations (name, billing_email, created_at) VALUES ('TechCorp Inc', 'billing@techcorp.com', CURRENT_TIMESTAMP)"))
            db.session.flush()
            org2_id = db.session.execute(text("SELECT id FROM organizations WHERE name='TechCorp Inc'")).fetchone()[0]
        else:
            org2_id = org2[0]
        print(f"Org2: id={org2_id}")

        # Create regular user
        regular_user = db.session.execute(text("SELECT id FROM users WHERE email='user@techcorp.com'")).fetchone()
        if not regular_user:
            pwd = bcrypt.generate_password_hash('User12345!').decode('utf-8')
            db.session.execute(text(
                f"INSERT INTO users (username, email, password_hash, role, tier, is_active, organization_id, created_at) "
                f"VALUES ('techuser', 'user@techcorp.com', '{pwd}', 'employee', 'free', 1, {org2_id}, CURRENT_TIMESTAMP)"
            ))
            db.session.flush()
            regular_user_id = db.session.execute(text("SELECT id FROM users WHERE email='user@techcorp.com'")).fetchone()[0]
            print(f"Created regular user: id={regular_user_id}")
        else:
            regular_user_id = regular_user[0]

        # ==========================================
        # 3. SEED REALISTIC SCAN DATA
        # ==========================================
        scan_data = [
            # Admin's scans
            (admin_id, admin_org_id, 'url', 'https://paypal-secure-login.tk/auth', 92, 'phishing', '2026-10-01'),
            (admin_id, admin_org_id, 'url', 'https://google.com', 3, 'safe', '2026-10-01'),
            (admin_id, admin_org_id, 'url', 'https://microsoft-update.suspicious-site.com/win10', 78, 'phishing', '2026-10-02'),
            (admin_id, admin_org_id, 'url', 'https://github.com/torvalds/linux', 2, 'safe', '2026-10-02'),
            (admin_id, admin_org_id, 'url', 'https://amazon-order-confirm.info/track/abc123', 65, 'suspicious', '2026-10-03'),
            (admin_id, admin_org_id, 'email', 'Invoice_Due_Urgent.eml', 71, 'suspicious', '2026-10-03'),
            (admin_id, admin_org_id, 'url', 'https://stackoverflow.com/questions/1234', 1, 'safe', '2026-10-04'),
            (admin_id, admin_org_id, 'url', 'https://apple-id-verify.net/confirm', 88, 'phishing', '2026-10-04'),
            (admin_id, admin_org_id, 'url', 'https://linkedin.com/in/johndoe', 4, 'safe', '2026-10-05'),
            (admin_id, admin_org_id, 'email', 'Password_Reset_Required.eml', 83, 'phishing', '2026-10-05'),
            # Regular user's scans (different org)
            (regular_user_id, org2_id, 'url', 'https://dropbox-shared.suspicious.ru/file', 74, 'suspicious', '2026-10-03'),
            (regular_user_id, org2_id, 'url', 'https://youtube.com/watch?v=abc123', 2, 'safe', '2026-10-04'),
            (regular_user_id, org2_id, 'email', 'Bank_Transfer_Request.eml', 91, 'phishing', '2026-10-05'),
        ]

        # Delete old scan data to start fresh
        db.session.execute(text("DELETE FROM scans"))
        
        for user_id, org_id, scan_type, target, risk_score, status, date in scan_data:
            db.session.execute(text(
                f"INSERT INTO scans (user_id, organization_id, scan_type, target, risk_score, status, created_at) "
                f"VALUES ({user_id}, {org_id}, '{scan_type}', '{target}', {risk_score}, '{status}', '{date} 10:00:00')"
            ))
        
        db.session.commit()
        print(f"Seeded {len(scan_data)} scans successfully.")

        # ==========================================
        # 4. VERIFY COUNTS
        # ==========================================
        admin_count = db.session.execute(text("SELECT COUNT(*) FROM scans WHERE user_id=" + str(admin_id))).scalar()
        user_count = db.session.execute(text("SELECT COUNT(*) FROM scans WHERE user_id=" + str(regular_user_id))).scalar()
        total_count = db.session.execute(text("SELECT COUNT(*) FROM scans")).scalar()
        print(f"Admin scans: {admin_count}, Regular user scans: {user_count}, Total: {total_count}")

    except Exception as e:
        import traceback
        traceback.print_exc()
        db.session.rollback()
