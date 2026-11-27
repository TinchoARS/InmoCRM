from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import db_session, require_admin
from app.core.security import hash_password
from app.models.user import User
from app.schemas.auth import UserCreate, UserRead, UserUpdate

# Todo el módulo es solo para administradores.
router = APIRouter(dependencies=[Depends(require_admin)])


@router.get("", response_model=list[UserRead])
def list_users(db: Session = Depends(db_session)) -> list[UserRead]:
    users = db.scalars(select(User).order_by(User.is_active.desc(), User.name)).all()
    return [UserRead.model_validate(user) for user in users]


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(db_session)) -> UserRead:
    email = payload.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un usuario con ese email")

    user = User(
        email=email,
        name=payload.name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Dos altas simultáneas con el mismo email: la restricción única decide.
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un usuario con ese email") from None
    db.refresh(user)
    return UserRead.model_validate(user)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(db_session),
    current_user: User = Depends(require_admin),
) -> UserRead:
    changes = payload.model_dump(exclude_unset=True)
    loses_admin = changes.get("role") == "empleado" or changes.get("is_active") is False

    if loses_admin:
        # Bloquea las filas de los admins activos (Postgres) para que dos admins no puedan
        # quitarse el rol mutuamente al mismo tiempo y dejar el sistema sin administradores.
        active_admin_ids = db.scalars(
            select(User.id).where(User.role == "admin", User.is_active.is_(True)).with_for_update()
        ).all()
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")

    # Evita que el sistema quede sin administradores activos.
    if loses_admin and user.role == "admin" and user.is_active:
        if user.id == current_user.id or len(active_admin_ids) <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No podés quitarte el rol ni desactivarte, ni dejar el sistema sin administradores",
            )

    if changes.get("email") is not None:
        changes["email"] = changes["email"].lower()
        duplicate = db.scalar(
            select(User.id).where(func.lower(User.email) == changes["email"], User.id != user.id)
        )
        if duplicate is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un usuario con ese email")

    if "password" in changes:
        password = changes.pop("password")
        if password is not None:
            user.hashed_password = hash_password(password)
            # Cierra las sesiones abiertas con la contraseña anterior.
            user.token_version += 1

    for field, value in changes.items():
        if value is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"'{field}' no puede ser nulo")
        setattr(user, field, value.strip() if isinstance(value, str) else value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un usuario con ese email") from None
    db.refresh(user)
    return UserRead.model_validate(user)
