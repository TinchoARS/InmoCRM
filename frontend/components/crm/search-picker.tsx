"use client";

import { useEffect, useId, useState, type ReactNode } from "react";
import { Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/http";

export function SearchPicker<T extends { id: number }>({ label, placeholder, value, onChange, search, render, error }: {
  label: string;
  placeholder: string;
  value: T | null;
  onChange: (value: T | null) => void;
  search: (query: string) => Promise<T[]>;
  render: (value: T) => ReactNode;
  error?: string;
}) {
  const id = useId();
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<{ query: string; items?: T[]; error?: string }>();
  const term = query.trim();
  const current = result?.query === term ? result : undefined;

  useEffect(() => {
    if (value || !term) return;
    let active = true;
    const timer = window.setTimeout(() => {
      search(term).then(items => {
        if (active) setResult({ query: term, items });
      }).catch(cause => {
        if (active) setResult({ query: term, error: cause instanceof ApiError ? cause.message : "No se pudo buscar. Intentá de nuevo." });
      });
    }, 300);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [value, term, search]);

  return (
    <div className="grid min-w-0 gap-1.5">
      {value ? (
        <>
          <p className="text-sm text-stone-300">{label}</p>
          <div className="flex min-w-0 items-center gap-2 rounded-2xl border border-white/10 p-2">
            <div className="flex min-w-0 flex-1 items-center gap-2">{render(value)}</div>
            <Button type="button" variant="ghost" className="min-h-11 shrink-0 px-2"
              aria-label={`Cambiar ${label.toLowerCase()}`} onClick={() => onChange(null)}>Cambiar</Button>
          </div>
        </>
      ) : (
        <>
          <label htmlFor={id} className="text-sm text-stone-300">{label}</label>
          <div className="relative min-w-0">
            <Search size={16} aria-hidden="true" className="pointer-events-none absolute left-3 top-4 text-stone-400" />
            <Input id={id} type="search" autoComplete="off" placeholder={placeholder} value={query}
              className="min-w-0 pl-9 text-base" aria-invalid={Boolean(error)} aria-describedby={error ? `${id}-error` : undefined}
              onChange={event => {
                const next = event.target.value;
                if (next.trim() !== term) setResult(undefined);
                setQuery(next);
              }} />
          </div>
          {term && !current && <p role="status" className="text-sm text-stone-400">Buscando…</p>}
          {term && current?.error && <p role="alert" className="break-words text-sm text-red-300">{current.error}</p>}
          {term && current?.items?.length === 0 && <p role="status" className="text-sm text-stone-400">Sin resultados</p>}
          {term && Boolean(current?.items?.length) && (
            <ul className="max-h-52 divide-y divide-white/10 overflow-y-auto rounded-2xl border border-white/10">
              {current?.items?.map(item => (
                <li key={item.id}>
                  <button type="button" className="flex min-h-11 w-full min-w-0 items-center gap-2 px-3 py-2 text-left hover:bg-white/10"
                    onClick={() => { onChange(item); setQuery(""); setResult(undefined); }}>{render(item)}</button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
      {error && <p id={`${id}-error`} className="break-words text-sm text-red-300">{error}</p>}
    </div>
  );
}
