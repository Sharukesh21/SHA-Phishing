"""
celery_worker.py — Celery worker entry point.

Start the worker with:
  celery -A celery_worker.celery_app worker --loglevel=info

Or via docker compose (the 'celery' service runs this automatically).
"""
import os
from dotenv import load_dotenv

load_dotenv()

from app import create_app, celery_app  # noqa: E402

config_name = os.environ.get('FLASK_ENV', 'development')
app = create_app(config_name)

# Push an app context so Celery tasks can access db, config, etc.
app.app_context().push()
