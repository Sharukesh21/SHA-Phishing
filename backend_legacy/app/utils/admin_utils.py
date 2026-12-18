"""
admin_utils.py - Centralized admin access helpers.

The super-admin email is read exclusively from the ADMIN_EMAIL environment
variable set in your .env file. There is no hardcoded fallback.
To change the admin, update ADMIN_EMAIL in .env and restart the server.
"""
import os
from flask_jwt_extended import get_jwt_identity
from app import db

ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL')
if not ADMIN_EMAIL:
    raise ValueError(
        "FATAL: ADMIN_EMAIL must be set in your .env file. "
        "Example: ADMIN_EMAIL=admin@yourcompany.com"
    )


def get_current_user():
    from app.models.user import User
    user_id = get_jwt_identity()
    if not user_id:
        return None
    try:
        return db.session.get(User, int(user_id))
    except Exception:
        return None


def is_admin(user=None):
    """Only test@aegis.com is the permanent super-admin. No other user, regardless of role."""
    if user is None:
        user = get_current_user()
    if not user:
        return False
    return user.email == ADMIN_EMAIL


def get_effective_org_id(user=None):
    if user is None:
        user = get_current_user()
    if not user:
        return None
    if user.email == ADMIN_EMAIL:
        return None  # None = no org filter = all data
    return user.organization_id
