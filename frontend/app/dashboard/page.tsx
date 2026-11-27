import { DashboardShell } from "@/components/dashboard-shell";
import { getDashboardSnapshot } from "@/lib/api";

export default async function DashboardPage() {
  const snapshot = await getDashboardSnapshot();

  return (
    <>
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Dashboard</h1>
      <DashboardShell snapshot={snapshot} />
    </>
  );
}
