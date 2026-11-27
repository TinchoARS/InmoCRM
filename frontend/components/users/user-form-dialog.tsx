"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ApiError } from "@/lib/http";
import { createUser, updateUser } from "@/lib/users-api";
import { userRoleLabels, type User, type UserRole, type UserUpdatePayload } from "@/types/user";

type UserFormDialogProps = {
  user?: User;
  isCurrentUser: boolean;
  onDismiss: () => void;
  onSaved: (user: User) => void;
};

export function UserFormDialog({ user, isCurrentUser, onDismiss, onSaved }: UserFormDialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const [name, setName] = useState(user?.name ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [role, setRole] = useState<UserRole>(user?.role ?? "empleado");
  const [isActive, setIsActive] = useState(user?.is_active ?? true);
  const [confirmation, setConfirmation] = useState<UserUpdatePayload | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  useEffect(() => {
    title.current?.focus();
  }, [confirmation]);

  useEffect(() => {
    if (error) dialog.current?.scrollTo({ top: 0 });
  }, [error]);

  function dismiss() {
    if (saving) return;
    dialog.current?.close();
    onDismiss();
  }

  async function save(payload?: UserUpdatePayload) {
    if (saving) return;
    setSaving(true);
    setError("");
    setFieldErrors({});
    try {
      const saved = user && payload
        ? await updateUser(user.id, payload)
        : await createUser({ name: name.trim(), email: email.trim(), password, role });
      dialog.current?.close();
      onSaved(saved);
    } catch (error) {
      setConfirmation(null);
      if (error instanceof ApiError) {
        if (error.status !== 422 || !error.fieldErrors.email) setError(error.message);
        setFieldErrors(error.fieldErrors);
      } else {
        setError("No se pudo conectar con el servidor. Probá de nuevo.");
      }
      setSaving(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setError("");
    setFieldErrors({});
    if (!name.trim()) {
      setFieldErrors({ name: "Ingresá el nombre." });
      return;
    }
    if (!user) {
      void save();
      return;
    }

    const payload: UserUpdatePayload = {};
    if (name.trim() !== user.name) payload.name = name.trim();
    if (email.trim() !== user.email) payload.email = email.trim();
    if (!isCurrentUser && role !== user.role) payload.role = role;
    if (!isCurrentUser && isActive !== user.is_active) payload.is_active = isActive;
    if (password) payload.password = password;
    if (Object.keys(payload).length === 0) {
      setError("No hay cambios para guardar.");
      return;
    }
    if (payload.role !== undefined || payload.is_active !== undefined || payload.password) {
      setConfirmation(payload);
      return;
    }
    void save(payload);
  }

  function fieldProps(field: string) {
    return {
      id: `user-${field}`,
      "aria-invalid": fieldErrors[field] ? true : undefined,
      "aria-describedby": fieldErrors[field] ? `user-${field}-error` : undefined
    };
  }

  function fieldError(field: string) {
    return fieldErrors[field] && (
      <p id={`user-${field}-error`} role="alert" className="break-words text-sm text-red-300">{fieldErrors[field]}</p>
    );
  }

  const visibleFields = ["name", "email", "password", ...(!user ? ["role"] : !isCurrentUser ? ["role", "is_active"] : [])];

  return (
    <dialog
      ref={dialog}
      aria-labelledby="user-dialog-title"
      className="fixed inset-0 m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-md overflow-y-auto rounded-3xl border border-white/10 bg-[#10151b] p-5 text-white shadow-2xl backdrop:bg-black/70 sm:p-6"
      onCancel={(event) => {
        event.preventDefault();
        dismiss();
      }}
    >
      {confirmation && user ? (
        <div className="space-y-4">
          <h2 ref={title} tabIndex={-1} id="user-dialog-title" className="text-xl font-semibold focus:outline-none">
            Confirmar cambios
          </h2>
          <p className="break-words text-sm text-stone-300">Se aplicarán estos cambios a {user.name}:</p>
          <ul className="list-disc space-y-1 break-words pl-5 text-sm text-stone-200">
            {confirmation.name !== undefined && <li>Nombre nuevo: {confirmation.name}</li>}
            {confirmation.email !== undefined && <li>Email nuevo: {confirmation.email}</li>}
            {confirmation.role !== undefined && <li>Rol nuevo: {userRoleLabels[confirmation.role]}</li>}
            {confirmation.is_active !== undefined && <li>{confirmation.is_active ? "Activar" : "Desactivar"} la cuenta</li>}
            {confirmation.password && <li>Restablecer la contraseña</li>}
          </ul>
          <div className="grid gap-2 sm:grid-cols-2">
            <Button type="button" variant="secondary" className="min-h-11 disabled:opacity-60" disabled={saving} onClick={() => setConfirmation(null)}>
              Volver
            </Button>
            <Button type="button" className="min-h-11 disabled:opacity-60" disabled={saving} onClick={() => void save(confirmation)}>
              {saving ? "Guardando…" : "Confirmar cambios"}
            </Button>
          </div>
        </div>
      ) : (
        <form className="space-y-4" onSubmit={handleSubmit}>
          <div>
            <h2 ref={title} tabIndex={-1} id="user-dialog-title" className="text-xl font-semibold focus:outline-none">
              {user ? "Editar usuario" : "Nuevo usuario"}
            </h2>
          </div>
          {error && <p role="alert" className="break-words text-sm text-red-300">{error}</p>}

          <div className="grid gap-2 text-sm">
            <label htmlFor="user-name">Nombre</label>
            <Input {...fieldProps("name")} className="text-base" value={name} onChange={(event) => setName(event.target.value)} readOnly={saving} required />
            {fieldError("name")}
          </div>

          <div className="grid gap-2 text-sm">
            <label htmlFor="user-email">Email</label>
            <Input
              {...fieldProps("email")}
              type="email"
              autoComplete="email"
              className="text-base"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
                if (fieldErrors.email) setFieldErrors(current => ({ ...current, email: "" }));
              }}
              onInvalid={(event) => {
                event.preventDefault();
                event.currentTarget.focus();
                setFieldErrors(current => ({ ...current, email: email.trim() ? "Ingresá un email válido." : "Ingresá el email." }));
              }}
              readOnly={saving}
              required
            />
            {fieldError("email")}
          </div>

          <div className="grid gap-2 text-sm">
            <label htmlFor="user-password">{user ? "Nueva contraseña" : "Contraseña"}</label>
            <div className="relative">
              <Input
                {...fieldProps("password")}
                aria-describedby={fieldErrors.password ? "user-password-help user-password-error" : "user-password-help"}
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                className="pr-14 text-base"
                minLength={8}
                readOnly={saving}
                required={!user}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <Button
                type="button"
                variant="ghost"
                aria-label={showPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
                className="absolute right-0 top-0 h-12 w-12 p-0"
                onClick={() => setShowPassword(!showPassword)}
              >
                {showPassword ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
              </Button>
            </div>
            <p id="user-password-help" className="text-xs text-stone-400">
              Mínimo 8 caracteres.{user && " Dejala en blanco para conservar la actual."}
            </p>
            {fieldError("password")}
          </div>

          {isCurrentUser ? (
            <p className="text-sm text-stone-300">{userRoleLabels[role]} (vos)</p>
          ) : (
            <div className="grid gap-2 text-sm">
              <label htmlFor="user-role">Rol</label>
              <Select {...fieldProps("role")} className="text-base" value={role} onChange={(event) => setRole(event.target.value as UserRole)} disabled={saving}>
                {Object.entries(userRoleLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </Select>
              {fieldError("role")}
            </div>
          )}

          {user && !isCurrentUser && (
            <div className="grid gap-2 text-sm">
              <label htmlFor="user-is_active">Estado</label>
              <Select {...fieldProps("is_active")} className="text-base" value={String(isActive)} onChange={(event) => setIsActive(event.target.value === "true")} disabled={saving}>
                <option value="true">Activo</option>
                <option value="false">Inactivo</option>
              </Select>
              {fieldError("is_active")}
            </div>
          )}

          {Object.keys(fieldErrors).filter((field) => !visibleFields.includes(field)).map((field) => (
            <div key={field}>{fieldError(field)}</div>
          ))}
          <div className="grid gap-2 sm:grid-cols-2">
            <Button type="button" variant="secondary" className="min-h-11 disabled:opacity-60" disabled={saving} onClick={dismiss}>
              Cancelar
            </Button>
            <Button type="submit" className="min-h-11 disabled:opacity-60" disabled={saving}>
              {saving ? "Guardando…" : user ? "Guardar cambios" : "Crear usuario"}
            </Button>
          </div>
        </form>
      )}
    </dialog>
  );
}
