from flask_jwt_extended import get_jwt_identity


def get_tenant_scope(user) -> tuple[int, int | None]:
    """Return (user_id, organization_id) for strict backend tenant isolation."""
    uid = int(get_jwt_identity())
    org_id = getattr(user, 'organization_id', None) if user else None
    return uid, org_id


def apply_tenant_filter(query, model, user_id: int, organization_id: int | None):
    """Scope SQLAlchemy query to organization_id when present, otherwise user_id."""
    if organization_id is not None and hasattr(model, 'organization_id'):
        return query.filter(model.organization_id == organization_id)
    return query.filter(model.user_id == user_id)
