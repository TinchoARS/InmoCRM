import { useLayoutEffect, useRef, type RefObject } from "react";
import { Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { AssistantStatus } from "@/types/assistant";

type Props = {
  inputRef: RefObject<HTMLTextAreaElement | null>;
  draft: string;
  onDraftChange: (draft: string) => void;
  onSend: () => void;
  disabled: boolean;
  status: AssistantStatus;
  error: string;
};

export function AssistantComposer({ inputRef, draft, onDraftChange, onSend, disabled, status, error }: Props) {
  const formRef = useRef<HTMLFormElement>(null);

  useLayoutEffect(() => {
    const input = inputRef.current;
    if (!input) return;

    function resize() {
      if (!input) return;
      input.style.height = "auto";
      input.style.height = `${input.scrollHeight + 2}px`;
    }

    resize();
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, [draft, inputRef]);

  return (
    <form
      ref={formRef}
      className="sticky bottom-0 shrink-0 border-t border-line bg-surface px-3 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:px-5"
      onSubmit={(event) => {
        event.preventDefault();
        if (!disabled && draft.trim()) onSend();
      }}
    >
      {error && <p role="alert" className="mx-auto mb-2 max-w-3xl break-words rounded-xl bg-danger-soft p-2.5 text-sm text-danger">{error}</p>}
      <div className="mx-auto flex max-w-3xl min-w-0 items-end gap-2">
        <textarea
          ref={inputRef}
          aria-label="Mensaje para el asistente"
          className="min-h-11 max-h-[8.25rem] min-w-0 flex-1 resize-none rounded-xl border border-edge bg-field px-3 py-2.5 text-base leading-[1.375rem] placeholder:text-subtle"
          rows={1}
          maxLength={4000}
          placeholder="Escribí tu mensaje…"
          value={draft}
          readOnly={disabled}
          onChange={(event) => onDraftChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing && window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
              event.preventDefault();
              if (!event.repeat) formRef.current?.requestSubmit();
            }
          }}
        />
        <Button type="submit" disabled={disabled || !draft.trim()} className="shrink-0 gap-2 px-3 sm:px-4">
          <Send size={16} aria-hidden="true" /> Enviar
        </Button>
      </div>
      <p className="mx-auto mt-1.5 max-w-3xl text-xs text-subtle">{status.used_today} de {status.daily_limit} mensajes hoy</p>
    </form>
  );
}
