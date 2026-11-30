/** Asistente de AI (semana 7). Contrato de /api/assistant/*. Fechas en ISO con zona. */

/** GET /api/assistant/status */
export type AssistantStatus = {
  /** false: el servidor no tiene proveedor configurado; mostrar aviso y no dejar escribir. */
  enabled: boolean;
  provider: "anthropic" | "openai" | null;
  model: string | null;
  /** Mensajes por usuario y por día. */
  daily_limit: number;
  used_today: number;
};

export type AssistantActionStatus = "pending" | "confirmed" | "rejected" | "failed";

/**
 * Cambio que el asistente propone y que no se hace hasta que el usuario lo confirma.
 * Consultas (buscar, listar) no generan acciones: se resuelven en el momento.
 */
export type AssistantAction = {
  id: number;
  /** Herramienta interna (create_client, schedule_visit, ...). No hace falta mostrarla. */
  tool: string;
  /** Texto en español para mostrar en la tarjeta: "Crear cliente: Lucía Paz (inquilino), tel. ...". */
  summary: string;
  status: AssistantActionStatus;
  /** Tras confirmar: qué se hizo ("Cliente creado: Lucía Paz.") o por qué falló (status "failed"). */
  result: string | null;
  /** Registro creado o modificado, para enlazar: client → /dashboard/clientes/{id}, property → /dashboard/propiedades/{id}, visit → /dashboard/agenda. */
  target_type: "client" | "property" | "visit" | null;
  target_id: number | null;
  created_at: string;
  resolved_at: string | null;
};

export type AssistantMessage = {
  id: number;
  role: "user" | "assistant";
  /** Texto plano (puede tener saltos de línea y listas con "-"). */
  content: string;
  created_at: string;
  /** Solo en mensajes del asistente. */
  actions: AssistantAction[];
};

export type AssistantConversationSummary = {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
};

export type AssistantConversation = AssistantConversationSummary & {
  messages: AssistantMessage[];
};

/** POST /api/assistant/messages: la conversación (nueva o existente) y los dos mensajes nuevos (usuario y respuesta). */
export type AssistantExchange = {
  conversation: AssistantConversationSummary;
  messages: AssistantMessage[];
};
