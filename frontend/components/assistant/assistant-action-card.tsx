import { CheckCircle2, CircleAlert } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { AssistantAction } from "@/types/assistant";

function targetHref({ target_type, target_id }: AssistantAction) {
  if (target_id === null) return null;
  switch (target_type) {
    case "client": return `/dashboard/clientes/${target_id}`;
    case "property": return `/dashboard/propiedades/${target_id}`;
    case "visit": return "/dashboard/agenda";
    default: return null;
  }
}

export function AssistantActionCard({ action, disabled, processing, onResolve }: {
  action: AssistantAction;
  disabled: boolean;
  processing: boolean;
  onResolve: (id: number, confirm: boolean) => void;
}) {
  const href = action.status === "confirmed" ? targetHref(action) : null;

  return (
    <li className={cn(
      "min-w-0 break-words rounded-xl border p-3 text-sm [overflow-wrap:anywhere]",
      action.status === "confirmed" ? "border-success-line bg-success-soft" :
      action.status === "failed" ? "border-danger-line bg-danger-soft" : "border-line bg-field"
    )} aria-busy={processing || undefined}>
      <p className={cn("font-medium", action.status === "rejected" && "text-subtle line-through")}>{action.summary}</p>
      {action.status === "pending" && (
        <div className="mt-2 flex flex-wrap gap-2">
          <Button type="button" disabled={disabled} onClick={() => onResolve(action.id, true)} className="px-3">Confirmar</Button>
          <Button type="button" variant="secondary" disabled={disabled} onClick={() => onResolve(action.id, false)} className="px-3">Cancelar</Button>
          {processing && <p role="status" className="w-full text-xs text-subtle">Procesando…</p>}
        </div>
      )}
      {action.status === "rejected" && <p className="mt-1 text-subtle">Cancelada</p>}
      {action.status === "confirmed" && (
        <div className="mt-2 flex items-start gap-2 text-success">
          <CheckCircle2 size={17} aria-hidden="true" className="mt-0.5 shrink-0" />
          <p className="whitespace-pre-wrap">{action.result ?? "Confirmada"}</p>
        </div>
      )}
      {action.status === "failed" && (
        <div className="mt-2 flex items-start gap-2 text-danger">
          <CircleAlert size={17} aria-hidden="true" className="mt-0.5 shrink-0" />
          <p className="whitespace-pre-wrap">{action.result ?? "La acción falló"}</p>
        </div>
      )}
      {href && (
        <Link href={href} className="mt-1 inline-flex min-h-11 min-w-11 items-center rounded-lg px-2 font-semibold text-success underline underline-offset-4">
          Ver<span className="sr-only"> registro de la acción: {action.summary}</span>
        </Link>
      )}
    </li>
  );
}
