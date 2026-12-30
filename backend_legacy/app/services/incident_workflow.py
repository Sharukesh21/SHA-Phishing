INCIDENT_TRANSITIONS: dict[str, set[str]] = {
    'NEW': {'ACKNOWLEDGED', 'INVESTIGATING', 'FALSE_POSITIVE'},
    'ACKNOWLEDGED': {'INVESTIGATING', 'CONTAINMENT', 'FALSE_POSITIVE'},
    'INVESTIGATING': {'CONTAINMENT', 'RESOLVED', 'FALSE_POSITIVE'},
    'CONTAINMENT': {'RESOLVED'},
    'RESOLVED': set(),
    'FALSE_POSITIVE': set(),
}


def can_transition_incident(current_state: str, next_state: str) -> bool:
    """Validate canonical IncidentService state machine transitions."""
    return (next_state or '').upper() in INCIDENT_TRANSITIONS.get((current_state or '').upper(), set())
