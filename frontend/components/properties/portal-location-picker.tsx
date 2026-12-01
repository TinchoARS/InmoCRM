"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { ApiError } from "@/lib/http";
import { fetchZonapropLocations, fetchZonapropLocationsAt } from "@/lib/portals-api";
import type { PortalLocation, PortalOption } from "@/types/portal";

type Coordinates = { latitude: number; longitude: number };
type LocationLevel = { options: PortalLocation[]; selectedId: string };

function locationOption(location: PortalLocation): PortalOption {
  return { id: location.id, name: location.full_name ?? location.name };
}

function LocationCascade({ onChange }: { onChange: (location: PortalOption | null) => void }) {
  const id = useId();
  const requestId = useRef(0);
  const [levels, setLevels] = useState<LocationLevel[]>([]);
  const [loading, setLoading] = useState(true);
  const [failure, setFailure] = useState<{ message: string; parent?: PortalLocation } | null>(null);

  const loadLevel = useCallback(async (parent?: PortalLocation) => {
    const currentRequest = ++requestId.current;
    setLoading(true);
    setFailure(null);
    try {
      const options = await fetchZonapropLocations(parent?.id);
      if (requestId.current !== currentRequest) return;
      if (options.length) {
        setLevels(current => [...current, { options, selectedId: "" }]);
      } else if (parent) {
        onChange(locationOption(parent));
      }
    } catch (cause) {
      if (requestId.current === currentRequest) {
        setFailure({ parent, message: cause instanceof ApiError ? cause.message : "No se pudieron cargar las ubicaciones." });
      }
    } finally {
      if (requestId.current === currentRequest) setLoading(false);
    }
  }, [onChange]);

  useEffect(() => {
    void loadLevel();
    return () => { requestId.current++; };
  }, [loadLevel]);

  function selectLocation(index: number, selectedId: string) {
    const level = levels[index];
    const selected = level.options.find(option => option.id === selectedId);
    const nextLevels = [...levels.slice(0, index), { ...level, selectedId }];
    setLevels(nextLevels);
    // Desde la localidad para abajo, lo elegido ya sirve como ubicación; los niveles siguientes son opcionales.
    const chosen = nextLevels
      .map(item => item.options.find(option => option.id === item.selectedId))
      .filter((option): option is PortalLocation => Boolean(option));
    onChange(chosen.length > 1 ? locationOption(chosen[chosen.length - 1]) : null);
    if (selected) {
      void loadLevel(selected);
    } else {
      requestId.current++;
      setFailure(null);
      setLoading(false);
    }
  }

  return (
    <div className="min-w-0 space-y-2">
      {levels.map(({ options, selectedId }, index) => {
        const label = index === 0 ? "Provincia" : `Ubicación dentro de ${levels[index - 1].options.find(
          option => option.id === levels[index - 1].selectedId
        )?.name ?? "la zona elegida"}${index >= 2 ? " (opcional)" : ""}`;
        return (
          <div key={index} className="min-w-0 space-y-1">
            <label htmlFor={`${id}-${index}`} className="block text-sm text-secondary">{label}</label>
            <Select id={`${id}-${index}`} className="min-h-11 min-w-0" value={selectedId}
              onChange={event => selectLocation(index, event.target.value)}>
              <option value="">{index === 0 ? "Elegí una provincia" : "Elegí una ubicación"}</option>
              {options.map(option => <option key={option.id} value={option.id}>{option.name}</option>)}
            </Select>
          </div>
        );
      })}
      {loading && <p role="status" className="text-sm text-subtle">Cargando ubicaciones…</p>}
      {failure && (
        <div className="space-y-2">
          <p role="alert" className="text-sm text-danger">{failure.message}</p>
          <Button type="button" variant="secondary" onClick={() => void loadLevel(failure.parent)}>Reintentar</Button>
        </div>
      )}
      {!loading && !failure && levels.length === 0 && <p className="text-sm text-subtle">No hay provincias disponibles.</p>}
    </div>
  );
}

export function PortalLocationPicker({ initialLocation, coordinates, onChange, locating, onLocatingChange }: {
  initialLocation: PortalOption | null;
  coordinates: Coordinates | null;
  onChange: (location: PortalOption | null) => void;
  locating: boolean;
  onLocatingChange: (locating: boolean) => void;
}) {
  const [chosenLocation, setChosenLocation] = useState(initialLocation);
  const [error, setError] = useState("");

  async function useCoordinates() {
    if (!coordinates || locating) return;
    onLocatingChange(true);
    setError("");
    try {
      const [location] = await fetchZonapropLocationsAt(coordinates.latitude, coordinates.longitude);
      if (!location) {
        setError("No encontramos una ubicación para esas coordenadas. Elegila en forma manual.");
        return;
      }
      const option = locationOption(location);
      setChosenLocation(option);
      onChange(option);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "No se pudo buscar la ubicación de la propiedad.");
    } finally {
      onLocatingChange(false);
    }
  }

  return (
    <fieldset disabled={locating} className="min-w-0 space-y-2 [overflow-wrap:anywhere]">
      <legend className="text-sm font-medium">Ubicación en Zonaprop</legend>
      {chosenLocation ? (
        <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 rounded-xl bg-field px-3 py-2">
          <p className="min-w-0 text-sm">{chosenLocation.name}</p>
          <Button type="button" variant="secondary" onClick={() => {
            setChosenLocation(null);
            setError("");
            onChange(null);
          }}>Cambiar</Button>
        </div>
      ) : <LocationCascade onChange={onChange} />}
      {coordinates && (
        <Button type="button" variant="secondary" className="w-full whitespace-normal sm:w-auto" onClick={useCoordinates}>
          {locating ? "Buscando ubicación…" : "Usar las coordenadas de la propiedad"}
        </Button>
      )}
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
    </fieldset>
  );
}
