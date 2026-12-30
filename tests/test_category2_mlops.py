import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from ml_service.mlops.evaluator import evaluate_predictions
from ml_service.mlops.dataset_validator import validate_and_deduplicate
from ml_service.mlops.drift_detector import compute_psi
from app.feature_extractors.url_normalizer import inspect_url_indicators, detect_brand_impersonation


def test_evaluator_metrics_and_brier():
    res = evaluate_predictions([0, 0, 1, 1], [0.1, 0.2, 0.85, 0.9])
    assert res['f1'] == 1.0
    assert res['brier_score'] < 0.05
    assert res['false_negative_rate'] == 0.0


def test_dataset_validator_dedup_and_lineage():
    out = validate_and_deduplicate([
        {'url': 'https://a.com', 'label': 1},
        {'url': 'https://a.com', 'label': 1},
        {'url': 'https://b.com', 'label': 99},
        {'url': 'https://c.com', 'label': 0},
    ])
    assert out['total_valid'] == 2
    assert out['duplicates_removed'] == 1
    assert out['invalid_labels_removed'] == 1
    assert len(out['lineage_sha256']) == 64


def test_drift_detector_psi():
    no_drift = compute_psi([0.11, 0.25, 0.81, 0.91], [0.12, 0.26, 0.82, 0.92])
    high_drift = compute_psi([0.05, 0.1, 0.12, 0.15], [0.85, 0.9, 0.92, 0.95])
    assert no_drift['drift_detected'] is False
    assert high_drift['drift_detected'] is True


def test_adversarial_url_robustness():
    assert detect_brand_impersonation('g00gle-login.example.com') == 'Potential brand impersonation (google)'
    assert 'Embedded @ credential/redirect trick' in inspect_url_indicators('https://safe.com@evil.com/login')
