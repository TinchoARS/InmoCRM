import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { ZonapropAccountPanel } from "@/components/portals/zonaprop-account-panel";

export default async function PortalsPage() {
  const session = await auth();

  if (!session) redirect("/login");
  if (session.user.role !== "admin") redirect("/dashboard");

  return <ZonapropAccountPanel />;
}
