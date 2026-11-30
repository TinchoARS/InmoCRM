import Link from "next/link";
import { Building2, UserRound } from "lucide-react";
import type { ClientRef, PropertyRef } from "@/types/crm";

export type RecordVisibility = { hideClient?: boolean; hideProperty?: boolean };

export function PropertyThumb({ src }: { src: string | null }) {
  return (
    <span className="flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-hover text-subtle">
      {src ? <img src={src} alt="" loading="lazy" className="size-full object-cover" /> : <Building2 size={18} aria-hidden="true" />}
    </span>
  );
}

export function RecordLinks({ client, property, hideClient, hideProperty, truncateLabels = false }: RecordVisibility & {
  client: ClientRef | null;
  property: PropertyRef | null;
  truncateLabels?: boolean;
}) {
  if ((!client || hideClient) && (!property || hideProperty)) return null;
  const linkClass = `${truncateLabels ? "inline-flex" : "flex"} min-h-11 min-w-0 items-center gap-2 rounded-xl text-sm text-ink hover:underline`;
  const labelClass = truncateLabels ? "min-w-0 truncate" : "min-w-0 [overflow-wrap:anywhere]";
  return (
    <div className="grid min-w-0 gap-1">
      {client && !hideClient && <Link href={`/dashboard/clientes/${client.id}`} className={linkClass}>
        <UserRound size={16} className="shrink-0 text-subtle" aria-hidden="true" />
        <span className={labelClass}>{client.name}</span>
      </Link>}
      {property && !hideProperty && <Link href={`/dashboard/propiedades/${property.id}`} className={linkClass}>
        <PropertyThumb src={property.cover_thumb} />
        <span className={labelClass}>{property.address}</span>
      </Link>}
    </div>
  );
}

export function RecordNotes({ label = "Notas", value }: { label?: string; value: string | null }) {
  if (!value) return null;
  return <div className="text-sm">
    <p className="font-medium text-copy">{label}</p>
    <p className="whitespace-pre-wrap text-secondary [overflow-wrap:anywhere]">{value}</p>
  </div>;
}
