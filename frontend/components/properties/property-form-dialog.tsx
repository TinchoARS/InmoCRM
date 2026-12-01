"use client";

import { useRef, useState, type ClipboardEvent } from "react";
import { CrmDialog } from "@/components/crm/crm-dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ApiError } from "@/lib/http";
import { createProperty, updateProperty } from "@/lib/properties-api";
import {
  EMPTY_PROPERTY_FORM, PROPERTY_CURRENCY_LABELS, PROPERTY_OPERATION_LABELS,
  PROPERTY_STATUS_LABELS, PROPERTY_TYPE_LABELS, STATUS_BY_OPERATION,
  type PropertyDetail, type PropertyFormData, type PropertyOperationType
} from "@/types/property";

function propertyToForm(property: PropertyDetail): PropertyFormData {
  return {
    address: property.address,
    city: property.city,
    operation_type: property.operation_type,
    property_type: property.property_type,
    status: STATUS_BY_OPERATION[property.operation_type].includes(property.status) ? property.status : "disponible",
    price: property.price?.toString() ?? "",
    currency: property.currency,
    bedrooms: property.bedrooms?.toString() ?? "",
    bathrooms: property.bathrooms?.toString() ?? "",
    area_m2: property.area_m2?.toString() ?? "",
    covered_area_m2: property.covered_area_m2?.toString() ?? "",
    rooms: property.rooms?.toString() ?? "",
    garages: property.garages?.toString() ?? "",
    age_years: property.age_years?.toString() ?? "",
    expenses: property.expenses?.toString() ?? "",
    latitude: property.latitude?.toString() ?? "",
    longitude: property.longitude?.toString() ?? "",
    description: property.description ?? ""
  };
}

type Field = {
  name: keyof PropertyFormData;
  label: string;
  options?: Record<string, string>;
  step?: number | "any";
  min?: number;
  max?: number;
  help?: string;
  required?: boolean;
  wide?: boolean;
};

const fields: Field[] = [
  { name: "operation_type", label: "Operación", options: PROPERTY_OPERATION_LABELS },
  { name: "status", label: "Estado", options: PROPERTY_STATUS_LABELS },
  { name: "address", label: "Dirección", required: true, wide: true },
  { name: "city", label: "Ciudad", required: true, wide: true },
  { name: "property_type", label: "Tipo de propiedad", options: PROPERTY_TYPE_LABELS },
  { name: "currency", label: "Moneda", options: PROPERTY_CURRENCY_LABELS },
  { name: "price", label: "Precio", step: "any" },
  { name: "area_m2", label: "Superficie total (m²)", step: "any" },
  { name: "bedrooms", label: "Dormitorios", step: 1 },
  { name: "bathrooms", label: "Baños", step: 1 },
  { name: "description", label: "Descripción", wide: true },
  { name: "rooms", label: "Ambientes", step: 1, max: 100 },
  { name: "garages", label: "Cocheras", step: 1, max: 100 },
  { name: "covered_area_m2", label: "Superficie cubierta (m²)", step: "any" },
  { name: "age_years", label: "Antigüedad (años)", step: 1, max: 300, help: "0 = a estrenar" },
  { name: "expenses", label: "Expensas (ARS por mes)", step: "any" }
];

const coordinateFields: Field[] = [
  { name: "latitude", label: "Latitud" },
  { name: "longitude", label: "Longitud" }
];

const coordinatePairError = "Cargá la latitud y la longitud juntas";
/**
 * Un par "lat, lng" en un solo texto ("-34.5875, -58.4301", como lo copia Google Maps), o null.
 * Para no partir una latitud con coma decimal ("-34,5"), la coma solo separa si la sigue un
 * espacio o si los dos números usan punto ("-34.58,-58.43"); también separan ";" y los espacios.
 */
function splitCoordinates(text: string): [string, string] | null {
  const pair = text.match(/^\s*(-?\d+(?:[.,]\d+)?)\s*(?:;|,\s|\s)\s*(-?\d+(?:[.,]\d+)?)\s*$/)
    ?? text.match(/^\s*(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)\s*$/);
  return pair ? [pair[1], pair[2]] : null;
}
const isCoordinate = (name: keyof PropertyFormData) => name === "latitude" || name === "longitude";

/** Error de una coordenada escrita a mano, o "" si está bien (o vacía). */
function coordinateError(value: string, limit: number) {
  if (!value.trim()) return "";
  const parsed = Number(value.trim().replace(",", "."));
  return Number.isFinite(parsed) && Math.abs(parsed) <= limit ? "" : `Tiene que ser un número entre -${limit} y ${limit}`;
}

export function PropertyFormDialog({ property, onClose, onSaved }: {
  property?: PropertyDetail;
  onClose: () => void;
  onSaved: (property: PropertyDetail) => void;
}) {
  const [form, setForm] = useState(() => property ? propertyToForm(property) : EMPTY_PROPERTY_FORM);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const fieldsGrid = useRef<HTMLDivElement>(null);

  async function submit() {
    if (saving) return;
    const coordinateErrors: Record<string, string> = {};
    if (Boolean(form.latitude.trim()) !== Boolean(form.longitude.trim())) {
      coordinateErrors[form.latitude.trim() ? "longitude" : "latitude"] = coordinatePairError;
    } else {
      const latitudeError = coordinateError(form.latitude, 90);
      const longitudeError = coordinateError(form.longitude, 180);
      if (latitudeError) coordinateErrors.latitude = latitudeError;
      if (longitudeError) coordinateErrors.longitude = longitudeError;
    }
    const firstInvalid = Object.keys(coordinateErrors)[0];
    if (firstInvalid) {
      setMessage("");
      setErrors(coordinateErrors);
      fieldsGrid.current?.closest("fieldset")?.querySelector<HTMLInputElement>(`#property-${firstInvalid}`)?.focus();
      return;
    }
    setSaving(true);
    setErrors({});
    setMessage("");
    try {
      const saved = property ? await updateProperty(property.id, form) : await createProperty(form);
      onSaved(saved);
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : "No se pudo guardar. Revisá la conexión e intentá de nuevo.");
      if (error instanceof ApiError) setErrors(error.fieldErrors);
      fieldsGrid.current?.closest("fieldset")?.scrollTo({ top: 0 });
    } finally {
      setSaving(false);
    }
  }

  function pasteCoordinates(event: ClipboardEvent<HTMLInputElement>) {
    const pair = splitCoordinates(event.clipboardData.getData("text"));
    if (!pair) return;
    event.preventDefault();
    const [latitude, longitude] = pair;
    setForm(current => ({ ...current, latitude, longitude }));
    setErrors(current => ({ ...current, latitude: "", longitude: "" }));
  }

  function renderField({ name, label, options, step, min, max, help, wide, required }: Field) {
    const selectOptions = name === "status"
      ? STATUS_BY_OPERATION[form.operation_type].map(status => [status, PROPERTY_STATUS_LABELS[status]])
      : options && Object.entries(options);
    const props = {
      id: `property-${name}`, name, value: form[name], required,
      "aria-invalid": Boolean(errors[name]),
      "aria-describedby": [
        isCoordinate(name) ? "property-coordinate-help" : "",
        help ? `help-${name}` : "",
        errors[name] ? `error-${name}` : ""
      ].filter(Boolean).join(" ") || undefined,
      className: "min-w-0 text-base aria-[invalid=true]:border-danger-line",
      onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
        const value = event.target.value;
        if (name === "operation_type") {
          const operation = value as PropertyOperationType;
          setForm(current => ({
            ...current,
            operation_type: operation,
            status: STATUS_BY_OPERATION[operation].includes(current.status) ? current.status : "disponible"
          }));
          setErrors(current => ({ ...current, operation_type: "", status: "" }));
        } else {
          // Pegar "lat, lng" en Latitud completa las dos (algunos teclados del celular pegan sin
          // evento paste). Solo si entró todo junto: tecleando no se parte a mitad de camino.
          const inserted = value.length - form[name].length > 1;
          const pair = name === "latitude" && inserted ? splitCoordinates(value) : null;
          setForm(current => pair ? { ...current, latitude: pair[0], longitude: pair[1] } : { ...current, [name]: value });
          if (isCoordinate(name)) {
            setErrors(current => ({ ...current, latitude: "", longitude: "" }));
          } else if (errors[name]) {
            setErrors(current => ({ ...current, [name]: "" }));
          }
        }
      }
    };
    return (
      <div key={name} className={`grid min-w-0 content-start gap-1.5 ${wide ? "col-span-2" : ""}`}>
        <label htmlFor={props.id} className="text-sm text-secondary">{label}</label>
        {selectOptions ? (
          <Select {...props}>{selectOptions.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</Select>
        ) : name === "description" ? (
          <textarea {...props} rows={3} className={`w-full rounded-xl border border-edge bg-field p-3 focus:border-brand ${props.className}`} />
        ) : isCoordinate(name) ? (
          // Texto y no número: el teclado decimal del iPhone no tiene signo menos.
          <Input {...props} type="text" autoComplete="off" spellCheck={false}
            placeholder={name === "latitude" ? "-34.5875" : "-58.4301"}
            onPaste={name === "latitude" ? pasteCoordinates : undefined} />
        ) : (
          <Input {...props} type={step ? "number" : "text"} step={step}
            min={step ? min ?? 0 : undefined} max={max}
            inputMode={step ? (step === 1 ? "numeric" : "decimal") : undefined} />
        )}
        {help && <p id={`help-${name}`} className="text-sm text-subtle">{help}</p>}
        {errors[name] && <p id={`error-${name}`} role="alert" className="text-sm text-danger">{errors[name]}</p>}
      </div>
    );
  }

  return (
    <CrmDialog title={property ? "Editar propiedad" : "Nueva propiedad"} onClose={onClose}
      onSubmit={submit} saving={saving} message={message}
      submitLabel={property ? "Guardar cambios" : "Crear propiedad"}>
      <div ref={fieldsGrid} className="grid grid-cols-2 gap-3 sm:gap-4">{fields.map(renderField)}</div>
      <fieldset className="min-w-0 space-y-2 border-t border-line pt-3">
        <legend className="text-sm font-medium">Ubicación en el mapa (opcional)</legend>
        <p id="property-coordinate-help" className="text-sm text-subtle">
          En Google Maps, tocá y mantené sobre la propiedad y copiá las coordenadas.
        </p>
        <div className="grid grid-cols-2 gap-3 sm:gap-4">{coordinateFields.map(renderField)}</div>
      </fieldset>
    </CrmDialog>
  );
}
