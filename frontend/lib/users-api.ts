import { apiRequest } from "@/lib/http";
import type { User, UserCreatePayload, UserUpdatePayload } from "@/types/user";

// Todo este módulo es solo para admin: un empleado recibe 403.

export function fetchUsers(): Promise<User[]> {
  return apiRequest("/users", {}, "No se pudieron cargar los usuarios");
}

/** 409 si el email ya existe. */
export function createUser(payload: UserCreatePayload): Promise<User> {
  return apiRequest("/users", { method: "POST", json: payload }, "No se pudo crear el usuario");
}

/**
 * Cambiar nombre, rol, activo o contraseña. El backend responde 400 si el admin intenta
 * desactivarse o quitarse el rol, o si el sistema quedaría sin administradores.
 */
export function updateUser(id: number, payload: UserUpdatePayload): Promise<User> {
  return apiRequest(`/users/${id}`, { method: "PATCH", json: payload }, "No se pudo actualizar el usuario");
}

/** Usuarios activos (id y nombre) para elegir el responsable de una visita. Cualquier usuario. */
export function fetchUserOptions(): Promise<{ id: number; name: string }[]> {
  return apiRequest("/users/options", {}, "No se pudieron cargar los usuarios");
}
