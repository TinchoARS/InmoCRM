"use client";

import { useEffect, useState } from "react";
import { Pencil, UserPlus } from "lucide-react";
import { useCurrentUser } from "@/components/current-user";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { fetchUsers } from "@/lib/users-api";
import { userRoleLabels, type User } from "@/types/user";
import { UserFormDialog } from "./user-form-dialog";

export function UsersPanel() {
  const currentUser = useCurrentUser();
  const [users, setUsers] = useState<User[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [editor, setEditor] = useState<{ user?: User } | null>(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    fetchUsers().then(
      (result) => {
        if (active) setUsers(result);
      },
      (error: unknown) => {
        if (active) setLoadError(error instanceof Error ? error.message : "No se pudieron cargar los usuarios.");
      }
    );
    return () => {
      active = false;
    };
  }, [loadAttempt]);

  function isCurrentUser(user: User) {
    return String(user.id) === currentUser.id;
  }

  function handleSaved(user: User) {
    const editing = Boolean(editor?.user);
    setUsers((previous) => {
      const list = previous ?? [];
      return editing ? list.map((item) => item.id === user.id ? user : item) : [...list, user];
    });
    setNotice(editing ? "Se guardaron los cambios." : "Se creó el usuario.");
    setEditor(null);
  }

  return (
    <section aria-labelledby="users-title" className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <h1 id="users-title" className="text-2xl font-semibold">Usuarios</h1>
        <Button
          type="button"
          className="min-h-11 gap-2 disabled:opacity-60"
          disabled={!users}
          onClick={() => {
            setNotice("");
            setEditor({});
          }}
        >
          <UserPlus size={18} aria-hidden="true" />
          Nuevo usuario
        </Button>
      </div>

      <div role="status" className={notice ? "text-sm text-emerald-200" : "sr-only"}>{notice}</div>

      {loadError ? (
        <Card className="space-y-3 p-4">
          <p role="alert" className="break-words text-sm text-red-300">{loadError}</p>
          <Button type="button" variant="secondary" className="min-h-11" onClick={() => {
            setLoadError("");
            setLoadAttempt((attempt) => attempt + 1);
          }}>
            Reintentar
          </Button>
        </Card>
      ) : !users ? (
        <p role="status" className="text-sm text-stone-300">Cargando usuarios…</p>
      ) : users.length === 0 ? (
        <p className="text-sm text-stone-300">Todavía no hay usuarios.</p>
      ) : (
        <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {users.map((user) => (
            <li key={user.id} className="min-w-0">
              <Card className="flex h-full flex-col gap-3 p-4">
                <div>
                  <h2 className="break-words font-medium">
                    {user.name} {isCurrentUser(user) && <span className="text-sm font-normal text-stone-400">(vos)</span>}
                  </h2>
                  <p className="mt-1 break-words text-sm text-stone-300">{user.email}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Badge>{userRoleLabels[user.role]}</Badge>
                  <Badge className={user.is_active ? "border-emerald-300/25 bg-emerald-300/10 text-emerald-200" : ""}>
                    {user.is_active ? "Activo" : "Inactivo"}
                  </Badge>
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  className="mt-auto min-h-11 gap-2 sm:self-start"
                  aria-label={`Editar a ${user.name}`}
                  onClick={() => {
                    setNotice("");
                    setEditor({ user });
                  }}
                >
                  <Pencil size={16} aria-hidden="true" />
                  Editar
                </Button>
              </Card>
            </li>
          ))}
        </ul>
      )}

      {editor && (
        <UserFormDialog
          user={editor.user}
          isCurrentUser={editor.user ? isCurrentUser(editor.user) : false}
          onDismiss={() => setEditor(null)}
          onSaved={handleSaved}
        />
      )}
    </section>
  );
}
