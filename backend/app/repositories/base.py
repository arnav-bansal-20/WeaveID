"""Generic repository helpers cleanly decoupling routers from SQLAlchemy queries."""

from __future__ import annotations

from typing import Generic, TypeVar

from sqlalchemy.orm import Session

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    def __init__(self, db: Session, model: type[ModelT]) -> None:
        self.db = db
        self.model = model

    def get(self, entity_id: object) -> ModelT | None:
        return self.db.get(self.model, entity_id)

    def add(self, instance: ModelT) -> ModelT:
        self.db.add(instance)
        return instance
