import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.services.behaviour_detector import evaluate_behaviour_anomaly
from app.services.incident_workflow import can_transition_incident


def test_behaviour_anomaly_detection():
    normal = evaluate_behaviour_anomaly(event_count=5, baseline_mean=4.0, baseline_std=2.0)
    spike = evaluate_behaviour_anomaly(event_count=25, baseline_mean=4.0, baseline_std=2.0)
    assert normal['is_anomaly'] is False
    assert spike['is_anomaly'] is True


def test_incident_state_transitions():
    assert can_transition_incident('NEW', 'ACKNOWLEDGED') is True
    assert can_transition_incident('NEW', 'RESOLVED') is False
    assert can_transition_incident('CLOSED', 'NEW') is False
