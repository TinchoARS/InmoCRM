"""Asistente de AI: conversaciones de cada usuario y confirmación de las acciones que propone.

Cada usuario ve solo sus conversaciones. Las acciones propuestas no se ejecutan hasta que el
usuario las confirma; al confirmar se ejecutan con sus permisos y quedan en el historial.
"""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.core.config import settings
from app.models.assistant import AssistantAction, AssistantConversation, AssistantMessage, AssistantUsage
from app.models.user import User
from app.schemas.assistant import (
    AssistantActionRead,
    AssistantStatus,
    ConversationRead,
    ConversationSummary,
    MessageCreate,
    MessageExchange,
)
from app.services.assistant.agent import history_turns, run_agent
from app.services.assistant.llm import Llm, LlmError, get_llm
from app.services.assistant.tools import ToolContext, ToolError, execute_action
from app.services.crm import LOCAL_TZ, not_found
from app.services.google_calendar import GoogleApi, get_google_api
from app.services.storage import Storage, get_storage

router = APIRouter()
logger = logging.getLogger(__name__)

CONVERSATIONS_LIMIT = 50


def _used_today(db: Session, user: User) -> int:
    start = datetime.now(LOCAL_TZ).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)
    return (
        db.scalar(
            select(func.count())
            .select_from(AssistantUsage)
            .where(AssistantUsage.user_id == user.id, AssistantUsage.created_at >= start)
        )
        or 0
    )


def _reserve_quota(db: Session, user: User) -> AssistantUsage:
    """Anota el mensaje antes de llamar al proveedor. La fila del usuario queda bloqueada hasta el
    commit, así dos pedidos simultáneos no pasan los dos el límite."""
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    if _used_today(db, user) >= settings.assistant_daily_limit:
        db.rollback()
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Llegaste al límite de {settings.assistant_daily_limit} mensajes por día del asistente",
        )
    usage = AssistantUsage(user_id=user.id, created_at=datetime.now(UTC))
    db.add(usage)
    db.commit()
    return usage


def _own_conversation_or_404(db: Session, conversation_id: int, user: User) -> AssistantConversation:
    conversation = db.get(AssistantConversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise not_found("Conversación no encontrada")
    return conversation


def _title(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= 60 else line[:59].rstrip() + "…"


@router.get("/status", response_model=AssistantStatus)
def assistant_status(
    db: Session = Depends(db_session),
    llm: Llm | None = Depends(get_llm),
    current_user: User = Depends(get_current_user),
) -> AssistantStatus:
    return AssistantStatus(
        enabled=llm is not None,
        provider=(settings.assistant_provider or None) if llm is not None else None,
        model=llm.model if llm is not None else None,
        daily_limit=settings.assistant_daily_limit,
        used_today=_used_today(db, current_user),
    )


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    db: Session = Depends(db_session), current_user: User = Depends(get_current_user)
) -> list[ConversationSummary]:
    """Las conversaciones del usuario, la más reciente primero."""
    items = db.scalars(
        select(AssistantConversation)
        .where(AssistantConversation.user_id == current_user.id)
        .order_by(AssistantConversation.updated_at.desc(), AssistantConversation.id.desc())
        .limit(CONVERSATIONS_LIMIT)
    )
    return [ConversationSummary.model_validate(item) for item in items]


@router.get("/conversations/{conversation_id}", response_model=ConversationRead)
def get_conversation(
    conversation_id: int, db: Session = Depends(db_session), current_user: User = Depends(get_current_user)
) -> ConversationRead:
    return ConversationRead.model_validate(_own_conversation_or_404(db, conversation_id, current_user))


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: int, db: Session = Depends(db_session), current_user: User = Depends(get_current_user)
) -> Response:
    """Borra la conversación. Lo que ya se confirmó queda hecho y en el historial del CRM."""
    db.delete(_own_conversation_or_404(db, conversation_id, current_user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/messages", response_model=MessageExchange)
def send_message(
    payload: MessageCreate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    google: GoogleApi = Depends(get_google_api),
    llm: Llm | None = Depends(get_llm),
    current_user: User = Depends(get_current_user),
) -> MessageExchange:
    """Manda un mensaje y devuelve la respuesta. Las consultas se resuelven en el momento; los
    cambios vuelven como acciones pendientes de confirmación."""
    if llm is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "El asistente no está configurado")
    if payload.conversation_id is not None:
        _own_conversation_or_404(db, payload.conversation_id, current_user)
    usage = _reserve_quota(db, current_user)

    if payload.conversation_id is not None:
        conversation = _own_conversation_or_404(db, payload.conversation_id, current_user)
        history = history_turns(list(conversation.messages))
    else:
        conversation = AssistantConversation(user_id=current_user.id, title=_title(payload.content))
        history = []

    now = datetime.now(UTC)
    ctx = ToolContext(db=db, user=current_user, storage=storage, google=google)
    try:
        result = run_agent(llm, ctx, history, payload.content, now=now)
    except LlmError as error:
        # Si el proveedor falló no se cobra el mensaje.
        db.rollback()
        db.delete(db.get(AssistantUsage, usage.id))
        db.commit()
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from error

    usage = db.get(AssistantUsage, usage.id)
    usage.model = result.model
    usage.input_tokens = result.input_tokens
    usage.output_tokens = result.output_tokens

    user_message = AssistantMessage(role="user", content=payload.content)
    reply = AssistantMessage(
        role="assistant",
        content=result.text,
        model=result.model,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        actions=result.actions,
    )
    conversation.messages.extend([user_message, reply])
    conversation.updated_at = now
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return MessageExchange(
        conversation=ConversationSummary.model_validate(conversation),
        messages=[user_message, reply],  # type: ignore[list-item]
    )


def _pending_action_or_error(db: Session, action_id: int, user: User) -> AssistantAction:
    action = db.scalar(select(AssistantAction).where(AssistantAction.id == action_id).with_for_update(of=AssistantAction))
    if action is None or action.user_id != user.id:
        raise not_found("Acción no encontrada")
    if action.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta acción ya se resolvió")
    return action


@router.post("/actions/{action_id}/confirm", response_model=AssistantActionRead)
def confirm_action(
    action_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
) -> AssistantActionRead:
    """Ejecuta la acción con los permisos del usuario. Si falla (permisos, datos que cambiaron,
    superposición de visitas), queda como failed con el motivo en `result`.

    La fila de la acción queda bloqueada y su estado "confirmed" se guarda en el mismo commit que
    el cambio en el CRM: o pasan las dos cosas o ninguna, y un segundo clic espera y recibe 409."""
    action = _pending_action_or_error(db, action_id, current_user)
    tool, arguments = action.tool, dict(action.arguments)
    action.status = "confirmed"
    action.resolved_at = datetime.now(UTC)

    ctx = ToolContext(db=db, user=current_user, storage=storage, google=google)
    try:
        text, target_type, target_id = execute_action(ctx, tool, arguments)
    except Exception as error:
        db.rollback()
        # El rollback soltó el lock: se vuelve a tomar antes de decidir, por si otro pedido la resolvió.
        action = db.scalar(
            select(AssistantAction).where(AssistantAction.id == action_id).with_for_update(of=AssistantAction)
        )
        if action is None:
            raise not_found("Acción no encontrada") from error
        if action.status != "pending":
            if action.status == "confirmed":
                # El cambio ya se guardó y falló algo posterior: queda confirmada.
                logger.exception("Error después de ejecutar la acción %s del asistente", action_id)
            db.commit()
            return AssistantActionRead.model_validate(action)
        if not isinstance(error, ToolError):
            logger.exception("Error inesperado al ejecutar la acción %s del asistente", action_id)
        action.status = "failed"
        action.resolved_at = datetime.now(UTC)
        action.result = str(error) if isinstance(error, ToolError) else "No se pudo hacer el cambio por un error inesperado."
    else:
        action = db.get(AssistantAction, action_id)
        action.result = text
        action.target_type = target_type
        action.target_id = target_id
    db.commit()
    db.refresh(action)
    return AssistantActionRead.model_validate(action)


@router.post("/actions/{action_id}/reject", response_model=AssistantActionRead)
def reject_action(
    action_id: int, db: Session = Depends(db_session), current_user: User = Depends(get_current_user)
) -> AssistantActionRead:
    action = _pending_action_or_error(db, action_id, current_user)
    action.status = "rejected"
    action.resolved_at = datetime.now(UTC)
    db.commit()
    db.refresh(action)
    return AssistantActionRead.model_validate(action)
