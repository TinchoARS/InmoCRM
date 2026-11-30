"""Esquemas del asistente de AI (chat dentro del CRM)."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

ActionStatus = Literal["pending", "confirmed", "rejected", "failed"]
# Registro al que lleva el resultado de una acción confirmada.
TargetType = Literal["client", "property", "visit"]


class AssistantStatus(BaseModel):
    enabled: bool
    provider: str | None
    model: str | None
    daily_limit: int
    used_today: int


class AssistantActionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tool: str
    summary: str
    status: ActionStatus
    # Qué se hizo o por qué falló (después de confirmar).
    result: str | None
    target_type: TargetType | None
    target_id: int | None
    created_at: datetime
    resolved_at: datetime | None


class AssistantMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    actions: list[AssistantActionRead]


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationRead(ConversationSummary):
    messages: list[AssistantMessageRead]


class MessageCreate(BaseModel):
    # Sin conversation_id se arranca una conversación nueva.
    conversation_id: int | None = None
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class MessageExchange(BaseModel):
    """Respuesta a un mensaje: la conversación, el mensaje del usuario y la respuesta."""

    conversation: ConversationSummary
    messages: list[AssistantMessageRead]
