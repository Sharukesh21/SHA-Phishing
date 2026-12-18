"""
logging_config.py — Structured JSON logging for SHA.

Produces machine-readable logs with fields that integrate cleanly with
log aggregators. Includes request correlation and log redaction.
"""
import logging
import sys
import uuid
import re
from flask import has_request_context, request, g

try:
    from pythonjsonlogger.json import JsonFormatter  # python-json-logger v4+
except ImportError:
    from pythonjsonlogger.jsonlogger import JsonFormatter  # v2/v3 fallback

SENSITIVE_KEYS = {'password', 'token', 'access_token', 'refresh_token', 'api_key', 'secret', 'cookie', 'authorization'}
SENSITIVE_RE = re.compile(r'(password|token|secret|key|auth|cookie)=[^&]+', re.IGNORECASE)

class RequestContextFilter(logging.Filter):
    """Injects Flask request context (request_id, etc.) into the log record."""
    def filter(self, record):
        if has_request_context():
            if not hasattr(g, 'request_id'):
                g.request_id = request.headers.get('X-Request-ID') or str(uuid.uuid4())
            record.request_id = g.request_id
            record.method = request.method
            record.path = request.path
            
            # Extract organization_id from g if it exists
            if hasattr(g, 'organization_id'):
                record.organization_id = g.organization_id
            if hasattr(g, 'user_id'):
                record.user_id = g.user_id
        return True

class RedactingFormatter(JsonFormatter):
    """Redacts sensitive information from log records before serialization."""
    def add_fields(self, log_record, record, message_dict):
        super().add_fields(log_record, record, message_dict)
        
        # Redact keys in the log record dictionary
        for key in list(log_record.keys()):
            if any(sensitive in key.lower() for sensitive in SENSITIVE_KEYS):
                log_record[key] = '[REDACTED]'
            elif isinstance(log_record[key], str):
                # Redact URLs containing secrets
                if '?' in log_record[key] and any(s in log_record[key].lower() for s in SENSITIVE_KEYS):
                    log_record[key] = SENSITIVE_RE.sub(r'\1=[REDACTED]', log_record[key])

def configure_logging(app=None, level: str = 'INFO') -> None:
    """
    Configure root logger to emit JSON lines to stdout with context & redaction.
    """
    log_level = getattr(logging, level.upper(), logging.INFO)

    formatter = RedactingFormatter(
        fmt='%(asctime)s %(levelname)s %(name)s %(message)s',
        datefmt='%Y-%m-%dT%H:%M:%S',
        rename_fields={'asctime': 'timestamp', 'levelname': 'level', 'name': 'logger'}
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    handler.setLevel(log_level)
    handler.addFilter(RequestContextFilter())

    root = logging.getLogger()
    root.setLevel(log_level)
    root.handlers = []
    root.addHandler(handler)

    for noisy in ('werkzeug', 'urllib3', 'sqlalchemy.engine'):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    if app:
        app.logger.setLevel(log_level)
        app.logger.info(
            "SHA logging initialised",
            extra={"event": "startup", "log_level": level}
        )
