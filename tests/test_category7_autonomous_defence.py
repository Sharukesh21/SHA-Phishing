import os
import sys
from datetime import datetime, timedelta, timezone
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.services.autonomous_defence import (
    score_feed_freshness,
    classify_attack_technique,
    cluster_campaign_indicators,
    validate_analyst_feedback,
    measure_defence_coverage,
)


def test_feed_freshness_and_future_rejection():
    now = datetime.now(timezone.utc)
    fresh = score_feed_freshness(now - timedelta(hours=2), now - timedelta(hours=1), now=now)
    stale = score_feed_freshness(now - timedelta(hours=48), now - timedelta(hours=1), now=now)
    assert fresh['status'] == 'fresh'
    assert stale['status'] == 'stale'
    with pytest.raises(ValueError, match='future timestamp'):
        score_feed_freshness(now + timedelta(hours=1), now, now=now)


def test_attack_technique_and_campaign_clustering():
    techs = classify_attack_technique([
        'Potential brand impersonation (paypal)',
        'Embedded @ credential/redirect trick',
        'Internationalized domain name (punycode)',
    ])
    names = {t['technique'] for t in techs}
    assert {'brand_impersonation', 'credential_uri_trick', 'punycode_idn'} == names

    clustered = cluster_campaign_indicators([
        {'domain': 'evil.com', 'url': 'https://evil.com/1'},
        {'domain': 'evil.com', 'url': 'https://evil.com/2'},
        {'domain': 'other.com', 'url': 'https://other.com/1'},
    ])
    assert clustered['attribution_claimed'] is False
    assert len(clustered['clusters']) == 1
    assert clustered['clusters'][0]['cluster_key'] == 'evil.com'


def test_analyst_feedback_and_defence_coverage():
    assert validate_analyst_feedback('viewer', 1, ['ind'])[0] is False
    assert validate_analyst_feedback('security_analyst', 1, [])[0] is False
    assert validate_analyst_feedback('security_analyst', 1, ['ind']) == (True, 'ok')

    cov = measure_defence_coverage(['url', 'email', 'browser'], 4, 2, 2)
    assert cov['capability_coverage_pct'] == 75.0
    assert cov['feed_freshness_pct'] == 100.0
