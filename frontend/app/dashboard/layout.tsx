import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { AppSidebar } from "@/components/app-sidebar";
import { CurrentUserProvider, type CurrentUser } from "@/components/current-user";
import { userRoleLabels } from "@/types/user";
import { UserCircle } from "lucide-react";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const session = await auth();

  if (!session) {
    redirect("/login");
  }

  const currentUser: CurrentUser = {
    id: session.user.id,
    name: session.user.name ?? "Usuario",
    email: session.user.email ?? "",
    role: session.user.role
  };

  return (
    <CurrentUserProvider user={currentUser}>
      <div className="grid min-h-screen grid-cols-[minmax(0,1fr)] grid-rows-[auto_1fr] bg-transparent text-white lg:grid-cols-[280px_minmax(0,1fr)] lg:grid-rows-1">
        <AppSidebar />
        <main className="min-w-0 space-y-3 p-4 sm:p-5 md:space-y-6 lg:p-8">
          <header className="hidden items-center gap-4 border-b border-white/10 pb-6 md:grid lg:grid-cols-[1fr_minmax(220px,360px)_1fr]">
            <div className="hidden lg:block" />

            <div className="mx-auto flex w-full justify-center">
              <img src="/assets/logo-zorba-white.png" alt="Zorba Bienes Raíces" className="h-auto w-40" />
            </div>

            <div className="flex min-w-0 justify-center lg:justify-end">
              <div className="inline-flex min-w-0 items-center gap-3 px-1 py-2">
                <UserCircle size={20} className="shrink-0 text-stone-300" />
                <div className="min-w-0 text-right">
                  <p className="break-words text-sm font-medium">{currentUser.name}</p>
                  <p className="text-sm text-stone-300">{userRoleLabels[currentUser.role]}</p>
                </div>
              </div>
            </div>
          </header>

          {children}
        </main>
      </div>
    </CurrentUserProvider>
  );
}
