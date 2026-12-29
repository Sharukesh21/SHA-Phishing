#!/bin/sh
# =============================================================================
# docker/entrypoint.sh — Container startup script
#
# Runs BEFORE Gunicorn starts:
#   1. Wait for PostgreSQL to accept connections (belt-and-suspenders check)
#   2. Run Alembic migrations (idempotent — safe to run on every start)
#   3. Hand off to Gunicorn
# =============================================================================
set -e

echo "[Aegis] Starting entrypoint..."

# Wait for the DB to be truly ready (Compose health check helps, but this
# ensures the Python app doesn't race with the very first DB init)
echo "[Aegis] Waiting for database..."
python -c "
import time, os
import psycopg2
db_url = os.environ.get('DATABASE_URL', '')
if 'postgresql' in db_url:
    retries = 30
    while retries > 0:
        try:
            # Parse the DATABASE_URL manually for psycopg2
            from urllib.parse import urlparse
            r = urlparse(db_url)
            conn = psycopg2.connect(
                host=r.hostname, port=r.port or 5432,
                dbname=r.path.lstrip('/'),
                user=r.username, password=r.password,
                connect_timeout=3
            )
            conn.close()
            print('[Aegis] Database is ready.')
            break
        except Exception as e:
            retries -= 1
            print(f'[Aegis] DB not ready ({e}), retrying in 2s... ({retries} left)')
            time.sleep(2)
    else:
        print('[Aegis] ERROR: Database never became available.')
        exit(1)
else:
    print('[Aegis] Using SQLite — skipping DB wait.')
"

# Run database initialization / migrations
echo "[Aegis] Initializing database schema..."
python -c "
from app import create_app, db
app = create_app('production')
with app.app_context():
    db.create_all()
print('[Aegis] Database schema ready.')
"
echo "[Aegis] Migrations complete."

# Launch Gunicorn
echo "[Aegis] Starting Gunicorn..."
exec gunicorn \
  --bind 0.0.0.0:5000 \
  --workers ${GUNICORN_WORKERS:-4} \
  --worker-class sync \
  --timeout 120 \
  --access-logfile - \
  --error-logfile - \
  --log-level info \
  run:app
