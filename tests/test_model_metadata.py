import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from ml_service.core.model_metadata import MODEL_VERSION, classify_confidence


def test_model_version_present():
    assert MODEL_VERSION.startswith('rf-phish-')


def test_classify_confidence_thresholds():
    assert classify_confidence(0.10) == 'safe'
    assert classify_confidence(0.50) == 'suspicious'
    assert classify_confidence(0.85) == 'malicious'
    assert classify_confidence(-0.1) == 'unknown'
