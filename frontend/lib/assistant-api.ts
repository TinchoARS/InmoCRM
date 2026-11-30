import { apiRequest } from "@/lib/http";
import type {
  AssistantAction,
  AssistantConversation,
  AssistantConversationSummary,
  AssistantExchange,
  AssistantStatus
} from "@/types/assistant";

export function fetchAssistantStatus() {
  return apiRequest<AssistantStatus>("/assistant/status", {}, "No se pudo consultar el asistente");
}

/** Las últimas 50 conversaciones del usuario, la más reciente primero. */
export function fetchConversations() {
  return apiRequest<AssistantConversationSummary[]>("/assistant/conversations", {}, "No se pudieron cargar las conversaciones");
}

export function fetchConversation(id: number) {
  return apiRequest<AssistantConversation>(`/assistant/conversations/${id}`, {}, "No se pudo cargar la conversación");
}

/** Borra la conversación (lo ya confirmado queda hecho). */
export function deleteConversation(id: number) {
  return apiRequest<void>(`/assistant/conversations/${id}`, { method: "DELETE" }, "No se pudo borrar la conversación");
}

/**
 * Manda un mensaje. Sin conversationId arranca una conversación nueva.
 * Puede tardar (el asistente consulta el CRM): mostrar "Pensando..." y deshabilitar el envío.
 * Errores: 503 asistente sin configurar, 429 límite diario, 502 el proveedor falló, 404 conversación ajena.
 * `content`: 1 a 4000 caracteres.
 */
export function sendAssistantMessage(content: string, conversationId?: number | null) {
  return apiRequest<AssistantExchange>(
    "/assistant/messages",
    { method: "POST", json: conversationId ? { content, conversation_id: conversationId } : { content } },
    "El asistente no pudo responder"
  );
}

/** Ejecuta la acción con los permisos del usuario. Devuelve la acción con status "confirmed" o "failed" (motivo en `result`). 409 si ya se resolvió. */
export function confirmAssistantAction(id: number) {
  return apiRequest<AssistantAction>(`/assistant/actions/${id}/confirm`, { method: "POST" }, "No se pudo confirmar la acción");
}

/** 409 si ya se resolvió. */
export function rejectAssistantAction(id: number) {
  return apiRequest<AssistantAction>(`/assistant/actions/${id}/reject`, { method: "POST" }, "No se pudo cancelar la acción");
}
