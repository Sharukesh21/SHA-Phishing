"""
Base Repository for SQLAlchemy models.
Provides generic CRUD operations.
"""
from typing import TypeVar, Generic, Type, Optional, List, Any
from app import db

T = TypeVar('T', bound=db.Model)

class BaseRepository(Generic[T]):
    def __init__(self, model: Type[T]):
        self.model = model

    def get_by_id(self, id: int) -> Optional[T]:
        return db.session.get(self.model, id)
        
    def get_all(self, skip: int = 0, limit: int = 100) -> List[T]:
        return self.model.query.offset(skip).limit(limit).all()

    def create(self, **kwargs) -> T:
        instance = self.model(**kwargs)
        db.session.add(instance)
        db.session.commit()
        return instance

    def update(self, instance: T, **kwargs) -> T:
        for key, value in kwargs.items():
            setattr(instance, key, value)
        db.session.commit()
        return instance

    def delete(self, instance: T) -> None:
        db.session.delete(instance)
        db.session.commit()
