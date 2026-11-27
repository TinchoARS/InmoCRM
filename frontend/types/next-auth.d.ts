import "next-auth";
import type { UserRole } from "@/types/user";

declare module "next-auth" {
  interface Session {
    user: {
      id: string;
      name?: string | null;
      email?: string | null;
      image?: string | null;
      role: UserRole;
    };
  }

  interface User {
    role?: UserRole;
    accessToken?: string;
    accessTokenExpires?: number;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    userId?: string;
    role?: UserRole;
    accessToken?: string;
    /** Epoch en ms en que vence el token del backend. */
    accessTokenExpires?: number;
    /** Epoch en ms de la última vez que se leyó el usuario del backend. */
    profileCheckedAt?: number;
  }
}
