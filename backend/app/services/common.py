from typing import TypeVar

from sqlalchemy.orm import Session

from app.core.errors import not_found

T = TypeVar("T")


def get_or_404(db: Session, model: type[T], ident, what: str | None = None) -> T:
    obj = db.get(model, ident)
    if obj is None:
        raise not_found(what or model.__name__)
    return obj


def iso(v):
    return v.isoformat() if v is not None else None
