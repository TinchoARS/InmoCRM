"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/http";
import type { Paginated } from "@/types/crm";

export function useCrmPages<T extends { id: number }>(loadPage: (page: number) => Promise<Paginated<T>>, revision: number) {
  const [result, setResult] = useState<Paginated<T>>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const loadNext = useRef<() => void>(() => {});

  useEffect(() => {
    let active = true;
    let pending = false;
    let current: Paginated<T> | undefined;

    async function load(page: number) {
      if (pending) return;
      pending = true;
      setLoading(true);
      setError("");
      try {
        const response = await loadPage(page);
        if (!active) return;
        if (page > 1 && current) {
          const ids = new Set(current.items.map(item => item.id));
          current = { ...response, items: [...current.items, ...response.items.filter(item => !ids.has(item.id))] };
        } else {
          current = response;
        }
        setResult(current);
      } catch (cause) {
        if (active) {
          setError(cause instanceof ApiError ? cause.message : "No se pudo cargar la lista. Intentá de nuevo.");
        }
      } finally {
        pending = false;
        if (active) setLoading(false);
      }
    }

    loadNext.current = () => {
      const page = current?.page ?? 0;
      if (!current || page * current.page_size < current.total) void load(page + 1);
    };
    void load(1);
    return () => { active = false; };
  }, [loadPage, revision]);

  const loadMore = () => loadNext.current();
  return {
    result, loading, error,
    hasMore: Boolean(result && result.page * result.page_size < result.total),
    loadMore
  };
}
