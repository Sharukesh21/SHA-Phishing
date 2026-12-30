from typing import Any


def evaluate_behaviour_anomaly(
    event_count: int,
    baseline_mean: float,
    baseline_std: float,
    z_threshold: float = 3.0,
) -> dict[str, Any]:
    """Evaluate statistical z-score anomaly against baseline with traceable evidence."""
    std = max(baseline_std, 1.0)
    z_score = (event_count - baseline_mean) / std
    is_anomaly = z_score >= z_threshold
    return {
        'is_anomaly': is_anomaly,
        'z_score': round(z_score, 2),
        'evidence': (
            f'Observed {event_count} events vs baseline {baseline_mean:.1f}±{std:.1f} (z={z_score:.2f})'
        ),
    }
