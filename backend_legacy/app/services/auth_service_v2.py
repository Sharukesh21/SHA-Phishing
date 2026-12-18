"""
API Key Service  (auth_service_v2.py)
======================================
NOTE: Despite the misleading name, this module owns API KEY management —
generation, validation, and revocation — NOT user authentication.

User authentication (register / login / JWT / password) is owned by:
  app.services.auth_service  (auth_service.py)

DO NOT merge these two files. They have distinct responsibilities.
Consumers: app.controllers.v1.api_keys_controller
"""
import hashlib
import secrets
from typing import Tuple, List, Optional
from datetime import datetime, timedelta, UTC
from app.models.saas import ApiKey
from app.repositories.api_key_repository import ApiKeyRepository
from app.models.user import User
from app.repositories.base_repository import BaseRepository

class AuthService:
    def __init__(self):
        self.api_key_repo = ApiKeyRepository()
        self.user_repo = BaseRepository(User)

    def generate_api_key(self, user_id: int, organization_id: int, name: str, scopes: List[str]) -> Tuple[str, ApiKey]:
        """Generate a new API key for an organization and store its hash."""
        raw_key = secrets.token_urlsafe(32)
        prefix = raw_key[:8]
        key_hash = hashlib.sha256(raw_key.encode('utf-8')).hexdigest()
        
        api_key = self.api_key_repo.create(
            user_id=user_id,
            organization_id=organization_id,
            name=name,
            key_hash=key_hash,
            prefix=prefix,
            scopes=scopes
        )
        return raw_key, api_key

    def validate_api_key(self, raw_key: str) -> Optional[User]:
        """Validate an API key and return the associated user."""
        key_hash = hashlib.sha256(raw_key.encode('utf-8')).hexdigest()
        api_key = self.api_key_repo.get_by_key_hash(key_hash)
        
        if api_key and api_key.is_active:
            if api_key.expires_at and api_key.expires_at < datetime.now(UTC):
                return None
            
            # Update last used
            self.api_key_repo.update(api_key, last_used=datetime.now(UTC))
            return self.user_repo.get_by_id(api_key.user_id)
        
        return None

    def revoke_api_key(self, key_id: int, organization_id: int) -> bool:
        """Revoke an API key."""
        api_key = self.api_key_repo.get_by_id(key_id)
        if api_key and api_key.organization_id == organization_id:
            self.api_key_repo.update(api_key, is_active=False)
            return True
        return False
