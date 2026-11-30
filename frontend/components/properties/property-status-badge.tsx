import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { PROPERTY_STATUS_LABELS, type PropertyStatus } from "@/types/property";

const statusColors: Record<PropertyStatus, string> = {
  disponible: "bg-success-soft text-success",
  reservada: "bg-honey-soft text-honey",
  vendida: "bg-brand-soft text-brand-strong",
  alquilada: "bg-ocean-soft text-ocean",
  pausada: "bg-muted text-copy"
};

export function PropertyStatusBadge({ status, className }: { status: PropertyStatus; className?: string }) {
  return <Badge className={cn(statusColors[status], className)}>{PROPERTY_STATUS_LABELS[status]}</Badge>;
}
