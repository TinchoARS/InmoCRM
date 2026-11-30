import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { AppSidebar } from "@/components/app-sidebar";
import { CurrentUserProvider, type CurrentUser } from "@/components/current-user";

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
      <div className="grid min-h-screen grid-cols-[minmax(0,1fr)] grid-rows-[auto_1fr] lg:grid-cols-[224px_minmax(0,1fr)] lg:grid-rows-1">
        <AppSidebar />
        <main className="mx-auto w-full min-w-0 max-w-[1600px] space-y-5 p-4 sm:space-y-6 sm:p-7 xl:px-10 xl:py-9">
          {children}
        </main>
      </div>
    </CurrentUserProvider>
  );
}
