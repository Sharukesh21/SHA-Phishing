import hashlib
from pathlib import Path


def compute_artifact_sha256(file_path: str | Path) -> str:
    """Compute SHA-256 digest for an ML model artifact."""
    h = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def can_promote_model(
    eval_f1: float,
    baseline_f1: float,
    false_negative_rate: float,
    max_fnr: float = 0.05,
) -> bool:
    """Promote only if evaluation F1 improves and false-negative rate stays within threshold."""
    return eval_f1 >= baseline_f1 and false_negative_rate <= max_fnr
