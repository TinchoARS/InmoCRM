"""Quién ve cada cliente.

- El cliente le pertenece a quien lo carga (``owner_id``).
- Lo ven y lo pueden editar su dueño y los compañeros con los que lo compartió.
- El admin puede ver todos (por ejemplo, para reasignar los de alguien que se fue), pero su
  lista también arranca mostrando solo los suyos.
- Compartir o dejar de compartir y borrar: el dueño o un admin.
"""

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.client import Client, ClientShare
from app.models.user import User


def is_admin(user: User) -> bool:
    return user.role == "admin"


def owned_or_shared(user: User):
    """Condición SQL: clientes del usuario o compartidos con él."""
    shared = select(ClientShare.client_id).where(ClientShare.user_id == user.id)
    return or_(Client.owner_id == user.id, Client.id.in_(shared))


def visible_clients(user: User):
    """Condición SQL de los clientes que el usuario puede ver, o None si los ve todos (admin)."""
    return None if is_admin(user) else owned_or_shared(user)


def can_see(client: Client, user: User) -> bool:
    return (
        is_admin(user)
        or client.owner_id == user.id
        or any(member.id == user.id for member in client.shared_with)
    )


def can_manage(client: Client, user: User) -> bool:
    return is_admin(user) or client.owner_id == user.id


def get_visible_client_or_404(db: Session, client_id: int, user: User) -> Client:
    # Si no lo puede ver, responde como si no existiera (no revela clientes de otros).
    client = db.get(Client, client_id)
    if client is None or not can_see(client, user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado")
    return client
