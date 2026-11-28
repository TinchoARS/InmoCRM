import Link from "next/link";
import { Building2, UserRound } from "lucide-react";
import type { ClientRef, PropertyRef } from "@/types/crm";

export type RecordVisibility = { hideClient?: boolean; hideProperty?: boolean };

export function PropertyThumb({ src }: { src: string | null }) {
  return (
    <span className="flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white/10 text-stone-400">
      {src ? <img src={src} alt="" loading="lazy" className="size-full object-cover" /> : <Building2 size={18} aria-hidden="true" />}
    </span>
  );
}

export function RecordLinks({ client, property, hideClient, hideProperty }: RecordVisibility & {
  client: ClientRef;
  property: PropertyRef;
}) {
  if (hideClient && hideProperty) return null;
  const linkClass = "flex min-h-11 min-w-0 items-center gap-2 rounded-xl text-sm text-stone-100 hover:underline";
  return (
    <div className="grid min-w-0 gap-1">
      {!hideClient && <Link href={`/dashboard/clientes/${client.id}`} className={linkClass}>
        <UserRound size={16} className="shrink-0 text-stone-400" aria-hidden="true" />
        <span className="min-w-0 [overflow-wrap:anywhere]">{client.name}</span>
      </Link>}
      {!hideProperty && <Link href={`/dashboard/propiedades/${property.id}`} className={linkClass}>
        <PropertyThumb src={property.cover_thumb} />
        <span className="min-w-0 [overflow-wrap:anywhere]">{property.address}</span>
      </Link>}
    </div>
  );
}

export function RecordNotes({ label = "Notas", value }: { label?: string; value: string | null }) {
  if (!value) return null;
  return <div className="text-sm">
    <p className="font-medium text-stone-200">{label}</p>
    <p className="whitespace-pre-wrap text-stone-300 [overflow-wrap:anywhere]">{value}</p>
  </div>;
}
