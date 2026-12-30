import sys
import os
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.services.webhook_security import validate_webhook_destination, sign_webhook_payload
from app.utils.observability import new_correlation_id, build_request_log
from ml_service.mlops.registry_guard import can_promote_model


def test_webhook_ssrf_blocks_localhost_and_http():
    ok_http, _ = validate_webhook_destination('http://example.com/hook')
    ok_local, _ = validate_webhook_destination('https://127.0.0.1/hook')
    assert ok_http is False
    assert ok_local is False


def test_webhook_signing_is_deterministic():
    sig = sign_webhook_payload('secret', b'{"event":"scan"}')
    assert sig.startswith('sha256=')
    assert len(sig) == 71


def test_mlops_promotion_gate():
    assert can_promote_model(eval_f1=0.95, baseline_f1=0.92, false_negative_rate=0.02) is True
    assert can_promote_model(eval_f1=0.99, baseline_f1=0.92, false_negative_rate=0.10) is False


def test_observability_log_structure():
    cid = new_correlation_id()
    log = build_request_log(cid, 'POST', '/api/scan/url', 200, time.perf_counter())
    assert log['correlation_id'] == cid
    assert log['status_code'] == 200
    assert log['latency_ms'] >= 0
