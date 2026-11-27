import { notFound } from "next/navigation";
import { PropertyDetailPanel } from "@/components/properties/property-detail-panel";

export default async function PropertyPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const propertyId = Number(id);
  if (!/^\d+$/.test(id) || !Number.isSafeInteger(propertyId) || propertyId < 1) notFound();

  return <PropertyDetailPanel key={propertyId} id={propertyId} />;
}
