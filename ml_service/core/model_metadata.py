from typing import Literal

MODEL_VERSION = 'rf-phish-v1.2.0'


def classify_confidence(probability: float) -> Literal['safe', 'suspicious', 'malicious', 'unknown']:
    """Map calibrated phishing probability [0.0, 1.0] to a deterministic risk tier."""
    if probability < 0.0 or probability > 1.0:
        return 'unknown'
    if probability >= 0.70:
        return 'malicious'
    if probability >= 0.35:
        return 'suspicious'
    return 'safe'
