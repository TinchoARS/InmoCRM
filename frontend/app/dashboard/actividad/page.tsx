import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { ActivityLogPanel } from "@/components/activity/activity-log-panel";
import { Card } from "@/components/ui/card";

export default async function ActivityPage() {
  const session = await auth();
  if (!session) redirect("/login");

  return <section className="grid min-w-0 gap-4">
    <h1 className="page-title">Actividad</h1>
    {session.user.role === "admin" ? <ActivityLogPanel /> : (
      <Card className="p-4 text-secondary">Solo para administradores</Card>
    )}
  </section>;
}
