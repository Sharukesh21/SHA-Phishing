from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from sqlalchemy import MetaData
from flask_socketio import SocketIO
from celery import Celery

from config.settings import config

naming_convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}

# ── Extension singletons ──────────────────────────────────────────────────────
db       = SQLAlchemy(metadata=MetaData(naming_convention=naming_convention))
migrate  = Migrate()
cors     = CORS()
bcrypt   = Bcrypt()
jwt      = JWTManager()
limiter  = Limiter(
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)
celery_app = Celery(__name__)
socketio = SocketIO(cors_allowed_origins="*")

def create_app(config_name: str = 'default') -> Flask:
    """Application factory — creates and configures the Flask app."""
    import os
    from app.utils.logging_config import configure_logging

    frontend_folder = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'frontend_legacy')
    )

    app = Flask(__name__, static_folder=frontend_folder, static_url_path='/')
    app.config.from_object(config[config_name])

    # ── Structured JSON logging ───────────────────────────────────────────────
    log_level = 'DEBUG' if app.config.get('DEBUG') else 'INFO'
    configure_logging(app=app, level=log_level)

    # ── Core extensions ───────────────────────────────────────────────────────
    db.init_app(app)

    # Concurrency optimization: Enable WAL (Write-Ahead Logging) for SQLite
    if 'sqlite' in str(app.config.get('SQLALCHEMY_DATABASE_URI', '')):
        from sqlalchemy import event
        with app.app_context():
            @event.listens_for(db.engine, "connect")
            def set_sqlite_pragma(dbapi_connection, connection_record):
                try:
                    cursor = dbapi_connection.cursor()
                    cursor.execute("PRAGMA journal_mode=WAL;")
                    cursor.execute("PRAGMA synchronous=NORMAL;")
                    cursor.close()
                except Exception:
                    pass
    migrate.init_app(app, db, render_as_batch=True)
    bcrypt.init_app(app)
    jwt.init_app(app)

    # CORS — restricted to our frontend and browser extension
    allowed_origins = app.config.get('FRONTEND_URLS', ['http://localhost:5000'])
    allowed_origins.append('chrome-extension://*')
    
    if app.config.get('FLASK_ENV') == 'production':
        cors.init_app(app, supports_credentials=True, resources={
            r"/api/*": {
                "origins": allowed_origins,
                "allow_headers": ["Content-Type", "Authorization", "X-Requested-With"],
                "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
            }
        })
    else:
        # Permissive for local development
        cors.init_app(app, supports_credentials=True, resources={
            r"/api/*": {
                "origins": r".*",
                "allow_headers": "*",
                "methods": "*"
            }
        })

    @app.after_request
    def add_security_headers(response):
        if app.config.get('FLASK_ENV') != 'production':
            response.headers['Access-Control-Allow-Origin'] = '*'
            response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
            response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
            response.headers['Access-Control-Allow-Private-Network'] = 'true'
            
        # Add baseline security headers
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        
        # Enforce HSTS in production
        if app.config.get('FLASK_ENV') == 'production':
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
            
        # Log request completion and slow requests
        import time
        from flask import request, g
        
        if hasattr(g, 'start_time'):
            duration_ms = (time.time() - g.start_time) * 1000
            slow_threshold = app.config.get('SLOW_REQUEST_THRESHOLD_MS', 1000)
            
            # Attach correlation ID to response headers
            if hasattr(g, 'request_id'):
                response.headers['X-Request-ID'] = g.request_id
            
            log_data = {
                'event': 'request_finished',
                'duration_ms': round(duration_ms, 2),
                'status_code': response.status_code,
                'content_length': response.calculate_content_length()
            }
            
            # Skip logging for health checks and static files to reduce noise
            if not request.path.startswith('/health') and not request.path.startswith('/static'):
                if duration_ms >= slow_threshold:
                    app.logger.warning(f"Slow request: {request.method} {request.path}", extra=log_data)
                else:
                    app.logger.info(f"{request.method} {request.path}", extra=log_data)
            
        return response

    @app.before_request
    def start_timer():
        import time
        from flask import g, request
        import uuid
        g.start_time = time.time()
        # Initialize request ID early
        g.request_id = request.headers.get('X-Request-ID') or str(uuid.uuid4())


    # Rate limiter — use Redis if available so limits persist across workers/restarts.
    # We will test the Redis connection first. If it fails, fallback to memory://
    redis_url = app.config.get('REDIS_URL', '')
    ratelimit_uri = 'memory://'
    
    if redis_url.startswith('redis'):
        try:
            import redis
            r = redis.from_url(redis_url, socket_connect_timeout=1)
            r.ping()
            ratelimit_uri = redis_url
        except Exception as e:
            app.logger.warning(f"Redis unavailable for rate limiting. Falling back to memory://. Error: {e}")

    ratelimit_uri = app.config.get('RATELIMIT_STORAGE_URI', ratelimit_uri)
    limiter._storage_uri = ratelimit_uri
    limiter.init_app(app)
    
    # Initialize SocketIO
    socketio.init_app(app, message_queue=redis_url if redis_url.startswith('redis') else None)

    # ── Celery — configure with app context ───────────────────────────────────
    celery_app.config_from_object({
        'broker_url':           app.config.get('CELERY_BROKER_URL'),
        'result_backend':       app.config.get('CELERY_RESULT_BACKEND'),
        'task_serializer':      'json',
        'result_serializer':    'json',
        'accept_content':       ['json'],
        'task_track_started':   True,
        'task_always_eager':    app.config.get('CELERY_TASK_ALWAYS_EAGER', False),
    })

    class ContextTask(celery_app.Task):
        """Make every Celery task run inside a Flask application context."""
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery_app.Task = ContextTask

    # ── Prometheus metrics ────────────────────────────────────────────────────
    try:
        from prometheus_flask_exporter import PrometheusMetrics
        metrics = PrometheusMetrics(app, path='/metrics')
        metrics.info('sha_app_info', 'SHA Phishing Detection API', version='2.0.0')
    except Exception:
        app.logger.warning("Prometheus metrics disabled — prometheus_flask_exporter not available")

    # ── Register blueprints ───────────────────────────────────────────────────
    from app.api.auth import auth_bp
    from app.api.scanner import scanner_bp
    from app.api.reports import reports_bp
    from app.api.extension import extension_bp
    from app.controllers.v1.api_keys_controller import api_keys_bp
    from app.controllers.v1.notifications_controller import notifications_bp
    from app.controllers.v1.billing_controller import billing_bp
    from app.controllers.v1.enterprise_controller import enterprise_bp
    from app.api.ml_ops import mlops_bp
    from app.api.incidents import incidents_bp
    from app.api.health import health_bp

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(scanner_bp, url_prefix='/api/scan')
    app.register_blueprint(reports_bp, url_prefix='/api/reports')
    app.register_blueprint(extension_bp, url_prefix='/api/extension')
    app.register_blueprint(incidents_bp, url_prefix='/api/incidents')
    app.register_blueprint(api_keys_bp, url_prefix='/api/v1/api-keys')
    app.register_blueprint(notifications_bp, url_prefix='/api/v1/notifications')
    app.register_blueprint(billing_bp, url_prefix='/api/v1/billing')
    app.register_blueprint(enterprise_bp, url_prefix='/api/v1/enterprise')
    app.register_blueprint(mlops_bp, url_prefix='/api/ml')
    from app.api.threat_graph import threat_graph_bp
    from app.api.browser import browser_bp
    app.register_blueprint(threat_graph_bp, url_prefix='/api/v1/threat-graph')
    app.register_blueprint(browser_bp, url_prefix='/api/browser')
    from app.api.sandbox import sandbox_bp
    from app.api.training import training_bp
    app.register_blueprint(sandbox_bp, url_prefix='/api/v1/sandbox')
    app.register_blueprint(training_bp, url_prefix='/api/v1/training')
    app.register_blueprint(health_bp, url_prefix='/health')
    
    # ── Global Error Handler ──────────────────────────────────────────────────
    from werkzeug.exceptions import HTTPException
    @app.errorhandler(Exception)
    def handle_exception(e):
        # Pass through HTTP errors as JSON
        if isinstance(e, HTTPException):
            return jsonify(error=e.name, description=e.description), e.code
        # For non-HTTP exceptions, log and return 500 JSON
        app.logger.error(f"Unhandled Exception: {e}", exc_info=True)
        return jsonify(error="Internal Server Error", description=str(e)), 500

    # ── Unified frontend serving ──────────────────────────────────────────────
    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_frontend(path):
        if path and os.path.exists(os.path.join(app.static_folder, path)):
            return app.send_static_file(path)
        return app.send_static_file('index.html')

    return app


