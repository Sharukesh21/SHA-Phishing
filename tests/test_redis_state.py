import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.services.redis_state import set_ephemeral_state, pop_ephemeral_state


def test_ephemeral_state_roundtrip_and_one_time_pop():
    set_ephemeral_state('oauth:test123', {'org_id': 1, 'provider': 'google'}, ttl_seconds=60)
    first = pop_ephemeral_state('oauth:test123')
    second = pop_ephemeral_state('oauth:test123')
    assert first == {'org_id': 1, 'provider': 'google'}
    assert second is None
