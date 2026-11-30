"use client";

import { useEffect, useId, useRef, useState } from "react";
import { History, Plus, Sparkles, X } from "lucide-react";
import { AssistantComposer } from "@/components/assistant/assistant-composer";
import { AssistantConversationList } from "@/components/assistant/assistant-conversation-list";
import { AssistantMessageList } from "@/components/assistant/assistant-message-list";
import { PropertyDialog } from "@/components/properties/property-dialog";
import { Button } from "@/components/ui/button";
import {
  confirmAssistantAction, deleteConversation, fetchAssistantStatus, fetchConversation,
  fetchConversations, rejectAssistantAction, sendAssistantMessage
} from "@/lib/assistant-api";
import { ApiError } from "@/lib/http";
import type { AssistantConversationSummary, AssistantMessage, AssistantStatus } from "@/types/assistant";

function errorMessage(error: unknown, fallback: string) {
  return error instanceof ApiError ? error.message : fallback;
}

export function AssistantPanel() {
  const panelRef = useRef<HTMLElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const sheetTitleId = useId();
  const [sheetOpen, setSheetOpen] = useState(false);
  const [status, setStatus] = useState<AssistantStatus | null>(null);
  const [statusError, setStatusError] = useState("");
  const [statusAttempt, setStatusAttempt] = useState(0);
  const enabled = status?.enabled === true;

  const [conversations, setConversations] = useState<AssistantConversationSummary[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState("");
  const [listAttempt, setListAttempt] = useState(0);
  const [deleteError, setDeleteError] = useState("");
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [loadingConversation, setLoadingConversation] = useState(false);
  const [conversationError, setConversationError] = useState("");
  const conversationRequest = useRef(0);

  const [draft, setDraft] = useState("");
  const [optimisticMessage, setOptimisticMessage] = useState<AssistantMessage | null>(null);
  const [processingAction, setProcessingAction] = useState<number | null>(null);
  const [chatError, setChatError] = useState("");
  const mutation = useRef(false);
  const busy = optimisticMessage !== null || processingAction !== null || deletingId !== null;

  useEffect(() => {
    let current = true;
    fetchAssistantStatus().then(
      (response) => { if (current) setStatus(response); },
      (error) => { if (current) setStatusError(errorMessage(error, "No se pudo consultar el asistente.")); }
    );
    return () => { current = false; };
  }, [statusAttempt]);

  useEffect(() => {
    if (!enabled) return;
    let current = true;
    async function loadList() {
      try {
        const response = await fetchConversations();
        if (current) {
          setConversations((previous) => {
            const byId = new Map(response.map((conversation) => [conversation.id, conversation]));
            for (const conversation of previous) {
              const fromServer = byId.get(conversation.id);
              if (!fromServer || Date.parse(conversation.updated_at) > Date.parse(fromServer.updated_at)) {
                byId.set(conversation.id, conversation);
              }
            }
            return [...byId.values()].sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at)).slice(0, 50);
          });
        }
      } catch (error) {
        if (current) setListError(errorMessage(error, "No se pudieron cargar las conversaciones."));
      } finally {
        if (current) setListLoading(false);
      }
    }
    void loadList();
    return () => { current = false; };
  }, [enabled, listAttempt]);

  useEffect(() => {
    const viewport = window.visualViewport;
    const panel = panelRef.current;
    const desktop = window.matchMedia("(min-width: 768px)");

    function resizePanel() {
      if (viewport) panel?.style.setProperty("--assistant-viewport-height", `${viewport.height}px`);
    }

    function closeSheetOnDesktop() {
      if (desktop.matches) setSheetOpen(false);
    }

    resizePanel();
    viewport?.addEventListener("resize", resizePanel);
    desktop.addEventListener("change", closeSheetOnDesktop);
    return () => {
      viewport?.removeEventListener("resize", resizePanel);
      desktop.removeEventListener("change", closeSheetOnDesktop);
    };
  }, []);

  function clearConversation() {
    conversationRequest.current += 1;
    setSelectedId(null);
    setMessages([]);
    setDraft("");
    setChatError("");
    setConversationError("");
    setLoadingConversation(false);
  }

  function startConversation() {
    if (mutation.current) return;
    setSheetOpen(false);
    clearConversation();
  }

  async function openConversation(id: number) {
    if (mutation.current) return;
    setSheetOpen(false);
    if (id === selectedId && !conversationError) return;

    const request = ++conversationRequest.current;
    setSelectedId(id);
    setLoadingConversation(true);
    setMessages([]);
    setDraft("");
    setChatError("");
    setConversationError("");
    try {
      const conversation = await fetchConversation(id);
      if (request === conversationRequest.current) setMessages(conversation.messages);
    } catch (error) {
      if (request === conversationRequest.current) setConversationError(errorMessage(error, "No se pudo cargar la conversación."));
    } finally {
      if (request === conversationRequest.current) setLoadingConversation(false);
    }
  }

  async function removeConversation(id: number) {
    if (mutation.current || listLoading) return false;
    mutation.current = true;
    setDeletingId(id);
    setDeleteError("");
    try {
      await deleteConversation(id);
      setConversations((previous) => previous.filter((conversation) => conversation.id !== id));
      if (selectedId === id) clearConversation();
      return true;
    } catch (error) {
      setDeleteError(errorMessage(error, "No se pudo borrar la conversación."));
      return false;
    } finally {
      mutation.current = false;
      setDeletingId(null);
    }
  }

  async function sendMessage() {
    const content = draft.trim();
    if (!enabled || mutation.current || loadingConversation || conversationError || !content) return;
    mutation.current = true;
    setDraft("");
    setChatError("");
    setOptimisticMessage({ id: -1, role: "user", content, actions: [], created_at: new Date().toISOString() });

    try {
      const exchange = await sendAssistantMessage(content, selectedId);
      setMessages((previous) => [...previous, ...exchange.messages]);
      setSelectedId(exchange.conversation.id);
      setConversations((previous) => [exchange.conversation, ...previous.filter(({ id }) => id !== exchange.conversation.id)].slice(0, 50));
      setStatus((previous) => previous && { ...previous, used_today: previous.used_today + 1 });
    } catch (error) {
      setDraft(draft);
      setChatError(errorMessage(error, "No se pudo enviar el mensaje. Intentá de nuevo."));
    } finally {
      mutation.current = false;
      setOptimisticMessage(null);
    }
  }

  async function resolveActions(ids: number[], confirm: boolean) {
    if (mutation.current || selectedId === null) return;
    mutation.current = true;
    setChatError("");
    let pendingIds = new Set(ids);
    try {
      for (const id of ids) {
        if (!pendingIds.has(id)) continue;
        setProcessingAction(id);
        try {
          const updated = await (confirm ? confirmAssistantAction(id) : rejectAssistantAction(id));
          setMessages((previous) => previous.map((message) => message.actions.some((action) => action.id === id)
            ? { ...message, actions: message.actions.map((action) => action.id === id ? updated : action) }
            : message));
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 409) throw error;
          setChatError(error.message);
          const conversation = await fetchConversation(selectedId);
          setMessages(conversation.messages);
          pendingIds = new Set(conversation.messages.flatMap(({ actions }) => actions.filter((action) => action.status === "pending").map((action) => action.id)));
        }
      }
    } catch (error) {
      setChatError(errorMessage(error, "No se pudo completar la acción. Intentá de nuevo."));
    } finally {
      mutation.current = false;
      setProcessingAction(null);
    }
  }

  const conversationList = (
    <AssistantConversationList conversations={conversations} selectedId={selectedId} loading={listLoading}
      busy={busy} deletingId={deletingId} error={listError} deleteError={deleteError}
      onSelect={openConversation} onDelete={removeConversation} onRetry={() => {
        setListLoading(true);
        setListError("");
        setListAttempt((previous) => previous + 1);
      }} />
  );

  return (
    <section ref={panelRef} aria-labelledby="assistant-title"
      className="-m-4 flex h-[calc(var(--assistant-viewport-height,100dvh)-4rem)] min-w-0 overflow-hidden bg-canvas sm:-m-7 lg:m-0 lg:h-[calc(var(--assistant-viewport-height,100dvh)-3.5rem)] lg:rounded-3xl lg:border lg:border-line lg:shadow-soft xl:h-[calc(var(--assistant-viewport-height,100dvh)-4.5rem)]">
      {enabled && (
        <aside aria-label="Conversaciones" className="hidden w-56 shrink-0 flex-col border-r border-line bg-surface md:flex xl:w-64">
          <div className="border-b border-line p-3">
            <Button type="button" variant="secondary" className="w-full justify-start gap-2 px-3" onClick={startConversation} disabled={busy}>
              <Plus size={17} aria-hidden="true" /> Nueva conversación
            </Button>
          </div>
          {conversationList}
        </aside>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex shrink-0 flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-line bg-surface px-3 py-2 sm:px-5 md:min-h-[69px]">
          <h1 id="assistant-title" className="flex items-center gap-2 font-display text-2xl">
            <Sparkles size={19} aria-hidden="true" className="shrink-0 text-brand" /> Asistente
          </h1>
          {enabled && (
            <div className="flex max-w-full flex-wrap gap-1 md:hidden">
              <Button type="button" variant="ghost" className="gap-1.5 px-2" aria-haspopup="dialog" onClick={() => setSheetOpen(true)}>
                <History size={16} aria-hidden="true" /> Conversaciones
              </Button>
              <Button type="button" variant="secondary" className="gap-1 px-2" onClick={startConversation} disabled={busy}>
                <Plus size={16} aria-hidden="true" /> Nueva
              </Button>
            </div>
          )}
        </header>

        {status?.enabled === false && (
          <div className="grid min-h-0 flex-1 place-items-center overflow-y-auto p-5 text-center">
            <p className="max-w-md text-secondary">El asistente no está configurado. Pedile al administrador que cargue el proveedor de AI.</p>
          </div>
        )}
        {!status && (
          <div className="grid min-h-0 flex-1 place-items-center overflow-y-auto p-5 text-center">
            {statusError ? (
              <div className="space-y-3">
                <p role="alert" className="break-words text-danger">{statusError}</p>
                <Button type="button" variant="secondary" onClick={() => {
                  setStatusError("");
                  setStatusAttempt((previous) => previous + 1);
                }}>Reintentar</Button>
              </div>
            ) : <p role="status" className="text-sm text-subtle">Cargando asistente…</p>}
          </div>
        )}
        {enabled && (
          <>
            {loadingConversation || conversationError ? (
              <div className="grid min-h-0 flex-1 place-items-center overflow-y-auto p-4 text-center">
                {loadingConversation ? <p role="status" className="text-sm text-subtle">Cargando conversación…</p> : (
                  <div className="space-y-2">
                    <p role="alert" className="break-words text-sm text-danger">{conversationError}</p>
                    <Button type="button" variant="secondary" disabled={busy} onClick={() => {
                      if (selectedId !== null) void openConversation(selectedId);
                    }}>Reintentar</Button>
                  </div>
                )}
              </div>
            ) : (
              <AssistantMessageList messages={optimisticMessage ? [...messages, optimisticMessage] : messages}
                thinking={optimisticMessage !== null} showSuggestions={selectedId === null && !busy}
                busy={busy} processingAction={processingAction} onResolve={resolveActions} onSuggestion={(suggestion) => {
                  setDraft(suggestion);
                  inputRef.current?.focus();
                }} />
            )}
            <AssistantComposer inputRef={inputRef} draft={draft} onDraftChange={setDraft} onSend={sendMessage}
              disabled={busy || loadingConversation || Boolean(conversationError)} status={status} error={chatError} />
          </>
        )}
      </div>
      {enabled && sheetOpen && (
        <PropertyDialog titleId={sheetTitleId} onClose={() => setSheetOpen(false)}
          className="!mb-0 h-[min(75dvh,36rem)] max-h-dvh w-full max-w-none rounded-t-3xl border border-line">
          <div className="flex h-full min-h-0 flex-col pb-[env(safe-area-inset-bottom)]">
            <header className="flex shrink-0 items-center justify-between gap-3 border-b border-line px-4 py-2">
              <h2 id={sheetTitleId} className="font-display text-xl">Conversaciones</h2>
              <Button type="button" variant="ghost" className="size-11 shrink-0 p-0" aria-label="Cerrar conversaciones" onClick={() => setSheetOpen(false)}>
                <X size={20} aria-hidden="true" />
              </Button>
            </header>
            {conversationList}
          </div>
        </PropertyDialog>
      )}
    </section>
  );
}
