import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { DashboardShell } from "@/components/dashboard-shell";
import { getDashboardSnapshot } from "@/lib/api";

export default async function DashboardPage() {
  const session = await auth();

  if (!session) {
    redirect("/login");
  }

  const snapshot = await getDashboardSnapshot().catch(() => null);

  return <DashboardShell sessionName={session.user?.name ?? "Usuario"} snapshot={snapshot} />;
}
