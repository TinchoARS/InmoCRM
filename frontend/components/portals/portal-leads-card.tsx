"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { formatDateTime } from "@/components/crm/format";
import { Card } from "@/components/ui/card";
import { fetchPortalLeads, syncZonapropLeads } from "@/lib/portals-api";
import type { PortalLead } from "@/types/portal";

const linkClass = "inline-flex min-h-11 max-w-full items-center text-brand-strong underline-offset-4 hover:underline";

export function PortalLeadsCard() {
  const [leads, setLeads] = useState<PortalLead[]>([]);

  useEffect(() => {
    let active = true;

    async function load() {
      await syncZonapropLeads().catch(() => {});
      if (!active) return;
      const items = await fetchPortalLeads(5);
      if (active) setLeads(items);
    }

    void load().catch(() => {});
    return () => { active = false; };
  }, []);

  if (!leads.length) return null;

  return (
    <Card className="min-w-0 p-4 sm:p-5">
      <h2 className="font-display text-2xl tracking-tight">Consultas de portales</h2>
      <ul className="mt-2 divide-y divide-line">
        {leads.map(lead => (
          <li key={lead.id} className="grid min-w-0 gap-1 py-3 text-sm [overflow-wrap:anywhere]">
            <div className="font-semibold">
              {lead.client
                ? <Link className={linkClass} href={`/dashboard/clientes/${lead.client.id}`}>{lead.name}</Link>
                : lead.name}
            </div>
            <p className="text-secondary">
              {lead.contact_type}
              {lead.property && <> por <Link className={linkClass} href={`/dashboard/propiedades/${lead.property.id}`}>{lead.property.name}</Link></>}
            </p>
            <time className="text-xs text-subtle" dateTime={lead.received_at}>{formatDateTime(lead.received_at)}</time>
            {lead.message && <p className="line-clamp-2 text-secondary">{lead.message}</p>}
          </li>
        ))}
      </ul>
    </Card>
  );
}
