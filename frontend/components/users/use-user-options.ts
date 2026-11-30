"use client";

import { useEffect, useState } from "react";
import { ApiError } from "@/lib/http";
import { fetchUserOptions } from "@/lib/users-api";

type UserOption = { id: number; name: string };

/** Usuarios para elegir. Por defecto los activos; `load` permite otra lista (debe ser estable). */
export function useUserOptions(load: () => Promise<UserOption[]> = fetchUserOptions) {
  const [users, setUsers] = useState<UserOption[]>();
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    load().then(result => {
      if (active) setUsers(result);
    }).catch(cause => {
      if (active) setError(cause instanceof ApiError ? cause.message : "No se pudieron cargar los usuarios.");
    });
    return () => { active = false; };
  }, [attempt, load]);

  function retry() {
    setError("");
    setAttempt(value => value + 1);
  }

  return { users, error, retry };
}
