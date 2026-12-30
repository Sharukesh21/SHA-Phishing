def compute_training_metrics(enrolments: list[dict]) -> dict:
    """Compute real completion and pass rates from recorded user activity."""
    total = len(enrolments)
    if total == 0:
        return {'total': 0, 'completed': 0, 'completion_rate': 0.0, 'pass_rate': 0.0}
    completed = sum(1 for e in enrolments if e.get('completed'))
    passed = sum(1 for e in enrolments if e.get('passed'))
    return {
        'total': total,
        'completed': completed,
        'completion_rate': round((completed / total) * 100, 1),
        'pass_rate': round((passed / total) * 100, 1),
    }
