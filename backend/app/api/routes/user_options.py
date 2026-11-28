from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.models.user import User
from app.schemas.crm import UserRef

router = APIRouter()


@router.get("/options", response_model=list[UserRef])
def user_options(db: Session = Depends(db_session)) -> list[UserRef]:
    """Usuarios activos (id y nombre) para elegir el responsable de una visita. Cualquier usuario."""
    users = db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.name, User.id))
    return [UserRef.model_validate(user) for user in users]
