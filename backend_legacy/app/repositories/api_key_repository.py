from typing import Optional
from app.models.saas import ApiKey
from app.repositories.base_repository import BaseRepository

class ApiKeyRepository(BaseRepository[ApiKey]):
    def __init__(self):
        super().__init__(ApiKey)

    def get_by_key_hash(self, key_hash: str) -> Optional[ApiKey]:
        return self.model.query.filter_by(key_hash=key_hash).first()

    def get_user_keys(self, user_id: int):
        return self.model.query.filter_by(user_id=user_id).all()

    def get_org_keys(self, organization_id: int):
        return self.model.query.filter_by(organization_id=organization_id).all()
