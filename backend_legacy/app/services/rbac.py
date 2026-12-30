ROLE_PERMISSIONS: dict[str, set[str]] = {
    'platform_admin': {'*'},
    'org_admin': {'org:manage', 'scan:read', 'scan:write', 'incident:manage', 'training:manage'},
    'security_analyst': {'scan:read', 'scan:write', 'incident:manage'},
    'viewer': {'scan:read'},
    'employee': {'scan:write', 'training:complete'},
}


def has_permission(role: str, permission: str) -> bool:
    """Enforce server-side RBAC permission check."""
    perms = ROLE_PERMISSIONS.get((role or '').lower(), set())
    return '*' in perms or permission in perms
