import { notFound } from "next/navigation";
import { ClientDetailPanel } from "@/components/clients/client-detail-panel";

export default async function ClientPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const clientId = Number(id);
  if (!/^\d+$/.test(id) || !Number.isSafeInteger(clientId) || clientId < 1) notFound();

  return <ClientDetailPanel key={clientId} id={clientId} />;
}
