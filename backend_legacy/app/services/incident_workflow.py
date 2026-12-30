INCIDENT_TRANSITIONS: dict[str, set[str]] = {
    'New': {'Triaged', 'Closed'},
    'Triaged': {'Investigating', 'Closed'},
    'Investigating': {'Contained', 'Resolved'},
    'Contained': {'Resolved'},
    'Resolved': {'Closed'},
    'Closed': set(),
}


def can_transition_incident(current_state: str, next_state: str) -> bool:
    """Validate incident state machine transitions."""
    return next_state in INCIDENT_TRANSITIONS.get(current_state, set())
