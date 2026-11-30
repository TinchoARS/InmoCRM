"""Quién puede modificar cada registro (además de verlo).

- Propiedades: todos las ven; las edita (datos y galería) quien la cargó o un admin.
- Visitas: el responsable, quien la agendó, el dueño del cliente o un admin.
- Propuestas: quien la cargó, el dueño del cliente o un admin.
- Intereses: los edita cualquiera que vea el cliente; los borra quien lo cargó, el dueño del
  cliente o un admin.
- Borrar propiedades, visitas y propuestas: solo admin (ver cada ruta).

Las lecturas exponen estas reglas como `can_edit` / `can_delete` para que la interfaz muestre
solo las acciones permitidas; las rutas las validan igual y responden 403.
"""

from fastapi import HTTPException, status

from app.models.crm import Interest, Proposal, Visit
from app.models.property import Property
from app.models.user import User
from app.services.client_access import is_admin


def forbidden(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def _owns_client(record: Visit | Proposal | Interest, user: User) -> bool:
    return record.client is not None and record.client.owner_id == user.id


def can_edit_property(item: Property, user: User) -> bool:
    return is_admin(user) or item.created_by_id == user.id


def can_edit_visit(visit: Visit, user: User) -> bool:
    return (
        is_admin(user)
        or user.id in (visit.assigned_to_id, visit.created_by_id)
        or _owns_client(visit, user)
    )


def can_edit_proposal(proposal: Proposal, user: User) -> bool:
    return is_admin(user) or proposal.created_by_id == user.id or _owns_client(proposal, user)


def can_delete_interest(interest: Interest, user: User) -> bool:
    return is_admin(user) or interest.created_by_id == user.id or _owns_client(interest, user)
