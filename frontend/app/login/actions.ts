"use server";

import { CredentialsSignin } from "next-auth";
import { signIn } from "@/auth";

export async function authenticate(email: string, password: string) {
  try {
    await signIn("credentials", { email, password, redirect: false, redirectTo: "/dashboard" });
    return "success";
  } catch (error) {
    // Auth.js usa el mismo código público para ambos errores de credenciales.
    if (error instanceof CredentialsSignin && !error.message.startsWith("backend_unavailable")) {
      return "invalid_credentials";
    }
    return "unavailable";
  }
}
