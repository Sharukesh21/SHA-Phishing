from app import create_app, db
from sqlalchemy import text

app = create_app('development')
with app.app_context():
    try:
        # Wipe all fake scans so the user can start completely fresh
        print("Wiping all generated test scans...")
        db.session.execute(text("DELETE FROM scans"))
        db.session.commit()
        print("SUCCESS: Database is now completely clean. Your test@aegis.com account is ready for live scans.")
    except Exception as e:
        import traceback
        traceback.print_exc()
        db.session.rollback()
