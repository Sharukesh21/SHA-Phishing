INCIDENT_TRANSITIONS: dict[str, set[str]] = {
    'NEW': {'ACKNOWLEDGED', 'INVESTIGATING', 'CLOSED'},
    'ACKNOWLEDGED': {'INVESTIGATING', 'CLOSED'},
    'INVESTIGATING': {'CONTAINMENT', 'RESOLVED'},
    'CONTAINMENT': {'RESOLVED'},
    'RESOLVED': {'CLOSED'},
    'CLOSED': set(),
}


def can_transition_incident(current_state: str, next_state: str) -> bool:
    """Validate canonical IncidentService state machine transitions."""
    return (next_state or '').upper() in INCIDENT_TRANSITIONS.get((current_state or '').upper(), set())
