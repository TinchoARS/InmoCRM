/** Usuarios de prueba de la base e2e (los crea backend/scripts/e2e_server.py; no existen en desarrollo). */
export const E2E_USERS = {
  admin: { email: "admin-e2e@zorba.com", password: "e2e-admin-pass", name: "Admin E2E" },
  empleado: { email: "empleado-e2e@zorba.com", password: "e2e-empleado-pass", name: "Empleada E2E" }
} as const;

export type E2ERole = keyof typeof E2E_USERS;

/** Sesión guardada por e2e/auth.setup.ts para cada rol. */
export const storageStatePath = (role: E2ERole) => `test-results/.auth/${role}.json`;
