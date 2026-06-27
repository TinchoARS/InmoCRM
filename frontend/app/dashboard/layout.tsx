import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { AppSidebar } from "@/components/app-sidebar";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const session = await auth();

  if (!session) {
    redirect("/login");
  }

  return (
    <div className="grid min-h-screen grid-cols-[280px_1fr] bg-transparent text-white max-lg:grid-cols-1">
      <AppSidebar sessionName={session.user?.name ?? "Usuario"} />
      <main className="space-y-6 p-6 lg:p-8">{children}</main>
    </div>
  );
}
