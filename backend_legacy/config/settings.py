import os
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
load_dotenv(os.path.join(basedir, '.env'))


class Config:
    """Base configuration."""
    # ── Security ──────────────────────────────────────────────────────────────
    # Raise an error if secrets are missing in production.
    SECRET_KEY     = os.environ.get('SECRET_KEY')
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY')
    
    if not SECRET_KEY or not JWT_SECRET_KEY:
        raise ValueError(
            "FATAL: SECRET_KEY and JWT_SECRET_KEY must be set in your .env file. "
            "These are security-critical secrets and cannot have hardcoded fallbacks. "
            "Generate strong keys with: python -c \"import secrets; print(secrets.token_hex(32))\""
        )

    from datetime import timedelta
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)

    # ── Database (PostgreSQL) ─────────────────────────────────────────────────
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    db_url = os.environ.get('DATABASE_URL')
    if os.environ.get('FLASK_ENV') == 'production' and not db_url:
        raise ValueError("DATABASE_URL must be set in production environment variables.")
        
    SQLALCHEMY_DATABASE_URI = db_url or f"sqlite:///{os.path.join(basedir, 'phishing.db')}"

    # Database Connection Configuration
    # Automatically tunes connection options for SQLite vs PostgreSQL
    if "sqlite" in SQLALCHEMY_DATABASE_URI:
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_pre_ping': True,
            'connect_args': {'timeout': 15, 'check_same_thread': False}
        }
    else:
        # PostgreSQL Connection Pooling — prevents exhausting DB connections
        # under concurrent load. pool_pre_ping checks connections before use.
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_size':    int(os.environ.get('DB_POOL_SIZE',    20)),
            'max_overflow': int(os.environ.get('DB_MAX_OVERFLOW', 30)),
            'pool_pre_ping': True,
            'pool_recycle': int(os.environ.get('DB_POOL_RECYCLE', 1800)),  # 30 min
        }

    # ── Redis ─────────────────────────────────────────────────────────────────
    REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')

    # Flask-Caching — backed by Redis
    CACHE_TYPE           = 'redis'
    CACHE_REDIS_URL      = REDIS_URL
    CACHE_DEFAULT_TIMEOUT = 86400  # 24 hours (base default)

    # Granular cache TTLs (in seconds) — per the production feedback
    CACHE_TTL_ML         = int(os.environ.get('CACHE_TTL_ML',         604800))  # 7 days
    CACHE_TTL_VIRUSTOTAL = int(os.environ.get('CACHE_TTL_VIRUSTOTAL',  86400))  # 24 hours
    CACHE_TTL_GSB        = int(os.environ.get('CACHE_TTL_GSB',          3600))  # 1 hour
    CACHE_TTL_API_FAIL   = int(os.environ.get('CACHE_TTL_API_FAIL',      300))  # 5 min for failures

    # ── Celery (Background Task Queue) ────────────────────────────────────────
    CELERY_BROKER_URL    = os.environ.get('CELERY_BROKER_URL', REDIS_URL)
    CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', REDIS_URL)
    CELERY_TASK_SERIALIZER   = 'json'
    CELERY_RESULT_SERIALIZER = 'json'
    CELERY_ACCEPT_CONTENT    = ['json']
    CELERY_TASK_TRACK_STARTED = True
    
    # Enable background workers in production
    CELERY_TASK_ALWAYS_EAGER = os.environ.get('FLASK_ENV') != 'production' and os.environ.get('CELERY_ALWAYS_EAGER', 'True').lower() == 'true'

    # ── External API Keys ─────────────────────────────────────────────────────
    VIRUSTOTAL_API_KEY         = os.environ.get('VIRUSTOTAL_API_KEY')
    GOOGLE_SAFE_BROWSING_API_KEY = os.environ.get('GOOGLE_SAFE_BROWSING_API_KEY')
    ABUSEIPDB_API_KEY          = os.environ.get('ABUSEIPDB_API_KEY')

    # ── External API Timeouts ─────────────────────────────────────────────────
    VT_TIMEOUT  = int(os.environ.get('VT_TIMEOUT',  10))  # VirusTotal: 10s
    GSB_TIMEOUT = int(os.environ.get('GSB_TIMEOUT',  5))  # Safe Browsing: 5s

    # ── SMTP Configuration (Phase 10A) ────────────────────────────────────────
    SMTP_SERVER   = os.environ.get('SMTP_SERVER', 'smtp.sendgrid.net')
    SMTP_PORT     = int(os.environ.get('SMTP_PORT', 587))
    SMTP_USER     = os.environ.get('SMTP_USER')
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD')
    SMTP_FROM     = os.environ.get('SMTP_FROM', 'simulations@sha-defend.local')

    # ── Google OAuth ──────────────────────────────────────────────────────────
    GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')

    # ── Microsoft OAuth ───────────────────────────────────────────────────────
    MICROSOFT_CLIENT_ID = os.environ.get('MICROSOFT_CLIENT_ID', '')
    MICROSOFT_CLIENT_SECRET = os.environ.get('MICROSOFT_CLIENT_SECRET', '')
    MICROSOFT_TENANT_ID = os.environ.get('MICROSOFT_TENANT_ID', 'common')

    # ── Microservices ─────────────────────────────────────────────────────────
    ML_SERVICE_URL = os.environ.get('ML_SERVICE_URL', 'http://localhost:8000')

    # ── Extension Config ──────────────────────────────────────────────────────
    EXTENSION_ID = os.environ.get('EXTENSION_ID')

    # Extension detection thresholds (served to extension via /api/extension/config)
    EXT_PHISHING_THRESHOLD    = int(os.environ.get('EXT_PHISHING_THRESHOLD',   75))
    EXT_SUSPICIOUS_THRESHOLD  = int(os.environ.get('EXT_SUSPICIOUS_THRESHOLD', 50))
    EXT_CACHE_TTL_MINUTES     = int(os.environ.get('EXT_CACHE_TTL_MINUTES',    10))
    EXT_RESCAN_INTERVAL_MINUTES = int(os.environ.get('EXT_RESCAN_INTERVAL_MINUTES', 10))

    # ── CORS Config ───────────────────────────────────────────────────────────
    # Comma-separated list of allowed origins. Defaults to localhost for dev.
    FRONTEND_URLS = os.environ.get(
        'FRONTEND_URLS',
        'http://localhost:5000,http://localhost:5173,http://localhost:5174'
    ).split(',')

    # ── Celery Beat Schedule (Periodic Tasks) ─────────────────────────────────
    from celery.schedules import crontab
    CELERYBEAT_SCHEDULE = {
        'retrain-ml-model-nightly': {
            'task': 'tasks.retrain_model',
            'schedule': crontab(hour=2, minute=0),  # 2:00 AM UTC daily
        },
        'poll-inboxes-every-5-minutes': {
            'task': 'tasks.poll_all_inboxes',
            'schedule': 300.0,  # every 300 seconds (5 minutes)
        },
    }

    # ── Observability (Phase 11) ───────────────────────────────────────────────
    LOG_LEVEL                   = os.environ.get('LOG_LEVEL', 'INFO')
    LOG_FORMAT                  = os.environ.get('LOG_FORMAT', 'json')  # json | text
    OBSERVABILITY_ENABLED       = os.environ.get('OBSERVABILITY_ENABLED', 'true').lower() == 'true'
    METRICS_ENABLED             = os.environ.get('METRICS_ENABLED', 'true').lower() == 'true'
    # Threshold (ms) for a request to be flagged as slow in logs
    SLOW_REQUEST_THRESHOLD_MS   = int(os.environ.get('SLOW_REQUEST_THRESHOLD_MS', 1000))
    # Timeout (s) for health check dependency probes
    HEALTH_CHECK_TIMEOUT        = int(os.environ.get('HEALTH_CHECK_TIMEOUT', 3))
    # Default timeout (s) for external integration calls (threat intel, etc.)
    EXTERNAL_INTEGRATION_TIMEOUT = int(os.environ.get('EXTERNAL_INTEGRATION_TIMEOUT', 10))


class DevelopmentConfig(Config):
    """Development configuration — uses SQLite and local Redis."""
    DEBUG = True
    ENV   = 'development'
    # SQLite does not support connection pooling arguments
    SQLALCHEMY_ENGINE_OPTIONS = {}


class TestingConfig(Config):
    """Testing configuration — in-memory DB, no Redis required."""
    TESTING               = True
    SECRET_KEY            = 'test-secret-key-that-is-very-long-and-secure-32-chars'
    JWT_SECRET_KEY        = 'test-jwt-secret-key-that-is-very-long-and-secure-32-chars'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    # SQLite in-memory does NOT support pool_size / max_overflow — clear them
    SQLALCHEMY_ENGINE_OPTIONS = {}
    WTF_CSRF_ENABLED      = False
    CACHE_TYPE            = 'SimpleCache'  # In-process cache for tests
    # Use in-memory rate limiter — no Redis needed in tests
    RATELIMIT_STORAGE_URI = 'memory://'
    CELERY_TASK_ALWAYS_EAGER = True        # Run tasks synchronously in tests


class ProductionConfig(Config):
    """Production configuration — requires all env vars to be set."""
    DEBUG = False
    ENV   = 'production'

    def __init__(self):
        if not os.environ.get('JWT_SECRET_KEY'):
            raise RuntimeError("JWT_SECRET_KEY must be set in production to prevent session invalidation on restart!")
        if not os.environ.get('SECRET_KEY'):
            raise RuntimeError("SECRET_KEY must be set in production to prevent cookie invalidation on restart!")

config = {
    'development': DevelopmentConfig,
    'testing':     TestingConfig,
    'production':  ProductionConfig,
    'default':     ProductionConfig,  # Default to secure production config
}
