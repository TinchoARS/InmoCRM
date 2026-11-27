export type UserRole = "admin" | "empleado";

export const userRoleLabels: Record<UserRole, string> = {
  admin: "Administrador",
  empleado: "Empleado"
};

/** GET /api/users, POST /api/users, PATCH /api/users/{id} (solo admin). */
export type User = {
  id: number;
  email: string;
  name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
};

/** Body de POST /api/users. La contraseña debe tener al menos 8 caracteres. */
export type UserCreatePayload = {
  email: string;
  name: string;
  password: string;
  role: UserRole;
};

/** Body de PATCH /api/users/{id}: solo los campos que cambian. */
export type UserUpdatePayload = Partial<{
  /** Si ya lo usa otro usuario, el backend responde 409. */
  email: string;
  name: string;
  role: UserRole;
  is_active: boolean;
  password: string;
}>;
