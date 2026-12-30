import os
import sys
from datetime import datetime, timezone, timedelta
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.services.predictive_intel import (
    detect_early_signals,
    forecast_domain_risk,
    compute_trend_slope,
    prioritize_investigation,
    should_emit_proactive_warning,
)


def test_temporal_leakage_rejected():
    now = datetime.now(timezone.utc)
    future = now + timedelta(hours=1)
    with pytest.raises(ValueError, match='Temporal leakage'):
        detect_early_signals('paypa1.example.com', observed_at=future, cutoff_at=now)


def test_early_signal_never_marked_confirmed_malicious():
    now = datetime.now(timezone.utc)
    res = detect_early_signals('paypa1.example.com', observed_at=now, cutoff_at=now)
    assert res['classification'] == 'early_signal'
    assert res['confirmed_malicious'] is False


def test_domain_forecast_insufficient_data_and_ok():
    t0 = datetime.now(timezone.utc)
    insuff = forecast_domain_risk([(t0, 20.0), (t0 + timedelta(days=1), 30.0)])
    assert insuff['status'] == 'insufficient_data'
    ok = forecast_domain_risk([(t0, 20.0), (t0 + timedelta(days=1), 40.0), (t0 + timedelta(days=2), 60.0)])
    assert ok['status'] == 'ok'
    assert ok['forecast_score'] > 40.0


def test_trend_slope_and_priority_and_dedup():
    assert compute_trend_slope([2, 4, 6, 8]) == 2.0
    prio = prioritize_investigation(80.0, 0.9, has_early_signal=True)
    assert prio['priority_score'] == 82.0
    assert should_emit_proactive_warning('org1', 'evil.com') is True
    assert should_emit_proactive_warning('org1', 'evil.com') is False
    assert should_emit_proactive_warning('org2', 'evil.com') is True
