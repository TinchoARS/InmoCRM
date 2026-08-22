import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { AppSidebar } from "@/components/app-sidebar";
import { UserCircle } from "lucide-react";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const session = await auth();

  if (!session) {
    redirect("/login");
  }

  return (
    <div className="grid min-h-screen grid-cols-[280px_1fr] bg-transparent text-white max-lg:grid-cols-1">
      <AppSidebar />
      <main className="space-y-6 p-5 lg:p-8">
        <header className="grid items-center gap-4 border-b border-white/10 pb-6 lg:grid-cols-[1fr_minmax(220px,360px)_1fr]">
          <div className="hidden lg:block" />

          <div className="mx-auto flex w-full justify-center">
            <img src="/assets/logo-zorba-white.png" alt="Zorba Bienes Raices" className="h-auto w-40" />
          </div>

          <div className="flex justify-center lg:justify-end">
            <div className="inline-flex items-center gap-3 px-1 py-2">
              <UserCircle size={20} className="text-stone-300" />
              <div className="text-right">
                <p className="text-sm font-medium">{session.user?.name ?? "Usuario"}</p>
                <p className="text-xs text-stone-400">Admin</p>
              </div>
            </div>
          </div>
        </header>

        {children}
      </main>
    </div>
  );
}
