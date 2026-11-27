import NextAuth, { CredentialsSignin } from "next-auth";
import Credentials from "next-auth/providers/credentials";

import type { UserRole } from "@/types/user";

const apiUrl = process.env.API_URL ?? "http://localhost:8000";

// Igual que ACCESS_TOKEN_EXPIRE_MINUTES del backend (12 h).
const SESSION_MAX_AGE_SECONDS = 12 * 60 * 60;
// Cada cuánto se vuelve a leer el usuario del backend (rol, nombre, cuenta activa).
const PROFILE_REFRESH_MS = 60 * 1000;

type BackendUser = { id: number; email: string; name: string; role: UserRole };

/** Usuario actual según el backend; null si el token ya no sirve, undefined si no respondió. */
async function fetchCurrentUser(accessToken: string): Promise<BackendUser | null | undefined> {
  try {
    const response = await fetch(`${apiUrl}/api/auth/me`, {
      headers: { Authorization: `Bearer ${accessToken}` },
      cache: "no-store"
    });
    if (response.status === 401) return null;
    return response.ok ? ((await response.json()) as BackendUser) : undefined;
  } catch {
    return undefined;
  }
}

type BackendLoginResponse = {
  access_token: string;
  expires_at: string;
  user: BackendUser;
};

export const { handlers, auth, signIn, signOut } = NextAuth({
  session: { strategy: "jwt", maxAge: SESSION_MAX_AGE_SECONDS },
  pages: {
    signIn: "/login"
  },
  providers: [
    Credentials({
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" }
      },
      authorize: async (credentials) => {
        const email = credentials?.email?.toString() ?? "";
        const password = credentials?.password?.toString() ?? "";

        const response = await fetch(`${apiUrl}/api/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password }),
          cache: "no-store"
        });

        if (response.status === 401 || response.status === 422) {
          return null;
        }
        if (!response.ok) {
          throw new CredentialsSignin("backend_unavailable");
        }

        const data = (await response.json()) as BackendLoginResponse;

        return {
          id: String(data.user.id),
          email: data.user.email,
          name: data.user.name,
          role: data.user.role,
          accessToken: data.access_token,
          accessTokenExpires: Date.parse(data.expires_at)
        };
      }
    })
  ],
  callbacks: {
    async jwt({ token, user }) {
      if (user) {
        token.userId = user.id;
        token.role = user.role;
        token.accessToken = user.accessToken;
        token.accessTokenExpires = user.accessTokenExpires;
        token.profileCheckedAt = Date.now();
      }

      // Si venció el token del backend, la sesión deja de ser válida.
      if (!token.accessToken || !token.accessTokenExpires || Date.now() >= token.accessTokenExpires) {
        return null;
      }

      // Un cambio de rol, una desactivación o un cambio de contraseña se reflejan en menos de un
      // minuto. Si el backend no responde se conserva la sesión y se reintenta en el próximo pedido.
      if (Date.now() - (token.profileCheckedAt ?? 0) >= PROFILE_REFRESH_MS) {
        const current = await fetchCurrentUser(token.accessToken);
        if (current === null) return null;
        if (current) {
          token.role = current.role;
          token.name = current.name;
          token.email = current.email;
          token.profileCheckedAt = Date.now();
        }
      }

      return token;
    },
    session({ session, token }) {
      // El accessToken queda solo en la cookie cifrada: no se expone al navegador.
      session.user.id = token.userId ?? "";
      session.user.role = token.role ?? "empleado";
      return session;
    }
  }
});
