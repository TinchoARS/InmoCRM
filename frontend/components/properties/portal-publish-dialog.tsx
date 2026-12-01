"use client";

import { useEffect, useId, useRef, useState } from "react";
import { CrmDialog, useCrmMutation } from "@/components/crm/crm-dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ApiError } from "@/lib/http";
import { fetchZonapropOptions, publishToZonaprop } from "@/lib/portals-api";
import type { PortalOption, PortalOptions, PropertyPortalStatus } from "@/types/portal";
import { PortalLocationPicker } from "./portal-location-picker";

const TITLE_LIMIT = 80;

export function PortalPublishDialog({ propertyId, portal, coordinates, onClose, onPublished }: {
  propertyId: number;
  portal: PropertyPortalStatus;
  coordinates: { latitude: number; longitude: number } | null;
  onClose: (reloadStatus: boolean) => void;
  onPublished: (portal: PropertyPortalStatus) => void;
}) {
  const { draft, publication } = portal;
  const initial = publication ?? draft;
  const id = useId();
  const needsRefresh = useRef(false);
  // Solo el título propio va en el campo; el automático (draft.title) queda de placeholder y se
  // sigue armando con los datos de la propiedad.
  const [title, setTitle] = useState(() => (publication?.title ?? "").slice(0, TITLE_LIMIT));
  const [plan, setPlan] = useState(initial.plan ?? "");
  const [propertyType, setPropertyType] = useState(initial.property_type_id ?? "");
  const [initialLocation] = useState<PortalOption | null>(() => initial.location_id && initial.location_name
    ? { id: initial.location_id, name: initial.location_name }
    : null);
  const [location, setLocation] = useState(initialLocation);
  const [locating, setLocating] = useState(false);
  const [options, setOptions] = useState<PortalOptions | null>(null);
  const [optionsError, setOptionsError] = useState("");
  const { saving, message, errors, run } = useCrmMutation();

  useEffect(() => {
    let active = true;
    fetchZonapropOptions().then(result => {
      if (active) setOptions(result);
    }).catch(cause => {
      if (active) {
        setOptionsError(cause instanceof ApiError ? cause.message : "No se pudieron cargar las opciones de Zonaprop.");
      }
    });
    return () => { active = false; };
  }, []);

  const selectedPlan = options?.plans.find(option => option.name === plan);
  const selectedType = options?.property_types.find(option => option.id === propertyType);
  const currentOnlinePlan = publication?.status === "online" ? publication.plan : null;
  const planAvailable = selectedPlan && (selectedPlan.available !== 0 || plan === currentOnlinePlan);

  function submit() {
    if (!planAvailable || !selectedType || !location || locating) return;
    const customTitle = title.trim();
    void run(async () => {
      const result = await publishToZonaprop(propertyId, {
        plan,
        property_type_id: propertyType,
        location_id: location.id,
        location_name: location.name,
        // Vacío con un título propio guardado: se manda "" para volver al automático.
        ...(customTitle ? { title: customTitle } : publication?.title ? { title: "" } : {})
      });
      onPublished(result);
    }, () => {}, cause => {
      if (cause instanceof ApiError && cause.status === 502) needsRefresh.current = true;
      return false;
    });
  }

  return (
    <CrmDialog title="Publicar en Zonaprop" onClose={() => onClose(needsRefresh.current)} onSubmit={submit}
      saving={saving} message={optionsError || message} submitLabel="Publicar"
      submitDisabled={!planAvailable || !selectedType || !location || locating}>
      {!options && !optionsError && <p role="status" className="text-sm text-subtle">Cargando opciones de Zonaprop…</p>}
      {options && (
        <>
          <div className="min-w-0 space-y-1">
            <label htmlFor={`${id}-title`} className="block text-sm font-medium">Título del aviso</label>
            <Input id={`${id}-title`} maxLength={TITLE_LIMIT} value={title} placeholder={draft.title}
              onChange={event => setTitle(event.target.value)} aria-invalid={Boolean(errors.title)}
              aria-describedby={`${id}-title-help`} />
            <div id={`${id}-title-help`} className="flex flex-wrap justify-between gap-x-2 text-xs text-subtle">
              <span>Dejalo vacío para usar el título automático.</span>
              <span>{title.length}/{TITLE_LIMIT}</span>
            </div>
            {errors.title && <p className="text-sm text-danger">{errors.title}</p>}
          </div>
          <div className="min-w-0 space-y-1">
            <label htmlFor={`${id}-plan`} className="block text-sm font-medium">Plan</label>
            <Select id={`${id}-plan`} className="min-h-11 min-w-0" value={selectedPlan?.name ?? ""}
              onChange={event => setPlan(event.target.value)} aria-invalid={Boolean(errors.plan)}>
              <option value="">Elegí un plan</option>
              {options.plans.map(option => (
                <option key={option.name} value={option.name} disabled={option.available === 0 && option.name !== currentOnlinePlan}>
                  {option.name}{option.available !== null && ` · ${option.available} ${option.available === 1 ? "disponible" : "disponibles"}`}
                </option>
              ))}
            </Select>
            {errors.plan && <p className="text-sm text-danger">{errors.plan}</p>}
          </div>
          <div className="min-w-0 space-y-1">
            <label htmlFor={`${id}-property-type`} className="block text-sm font-medium">Tipo de propiedad en Zonaprop</label>
            <Select id={`${id}-property-type`} className="min-h-11 min-w-0" value={selectedType?.id ?? ""}
              onChange={event => setPropertyType(event.target.value)} aria-invalid={Boolean(errors.property_type_id)}>
              <option value="">Elegí un tipo de propiedad</option>
              {options.property_types.map(option => <option key={option.id} value={option.id}>{option.name}</option>)}
            </Select>
            {errors.property_type_id && <p className="text-sm text-danger">{errors.property_type_id}</p>}
          </div>
          <PortalLocationPicker initialLocation={initialLocation} coordinates={coordinates} onChange={setLocation}
            locating={locating} onLocatingChange={setLocating} />
          {(errors.location_id || errors.location_name) && <p className="text-sm text-danger">{errors.location_id || errors.location_name}</p>}
        </>
      )}
    </CrmDialog>
  );
}
