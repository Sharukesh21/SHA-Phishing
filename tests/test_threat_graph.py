import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.api.threat_graph import ALLOWED_TYPES


def test_allowed_indicator_types():
    assert {'domain', 'url', 'ip', 'hash', 'cert', 'campaign'} == ALLOWED_TYPES
