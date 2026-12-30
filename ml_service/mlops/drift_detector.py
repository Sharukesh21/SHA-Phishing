import math


def compute_psi(expected_probs: list[float], actual_probs: list[float], bins: int = 5) -> dict:
    """Compute Population Stability Index (PSI) for prediction distribution drift."""
    if not expected_probs or not actual_probs:
        return {'psi': 0.0, 'drift_detected': False}

    def _hist(vals: list[float]) -> list[float]:
        counts = [0] * bins
        for v in vals:
            idx = min(bins - 1, max(0, int(v * bins)))
            counts[idx] += 1
        total = len(vals)
        return [max(c / total, 1e-4) for c in counts]

    exp_h = _hist(expected_probs)
    act_h = _hist(actual_probs)
    psi = sum((a - e) * math.log(a / e) for e, a in zip(exp_h, act_h))
    return {'psi': round(psi, 4), 'drift_detected': psi >= 0.2}
