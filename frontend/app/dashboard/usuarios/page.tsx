import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { UsersPanel } from "@/components/users/users-panel";

export default async function UsersPage() {
  const session = await auth();

  if (!session) redirect("/login");
  if (session.user.role !== "admin") redirect("/dashboard");

  return <UsersPanel />;
}
