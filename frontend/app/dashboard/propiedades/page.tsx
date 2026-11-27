import { PropertiesPanel } from "@/components/properties/properties-panel";

export default async function PropiedadesPage({ searchParams }: {
  searchParams: Promise<{ mias?: string | string[] }>;
}) {
  const onlyMine = (await searchParams).mias === "1";
  return <PropertiesPanel key={String(onlyMine)} initialOnlyMine={onlyMine} />;
}
