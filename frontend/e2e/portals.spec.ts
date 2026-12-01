import { expect, test } from "@playwright/test";
import type { PropertyPortalStatus, Publication } from "../types/portal";
import { createProperty, uniqueName } from "./test-data";

// En e2e no hay credenciales de Zonaprop: se prueba que los datos nuevos de la propiedad se
// guardan y que la sección de portales y la configuración explican qué falta. El flujo de
// publicación se prueba simulando en el navegador las respuestas del backend.

test("publicar y despublicar en Zonaprop (respuestas simuladas)", async ({ page }) => {
  const property = await createProperty(page.request, uniqueName("Aviso simulado"));
  const base = `/api/backend/properties/${property.id}/portals`;
  const publication: Publication = {
    id: 1, portal: "zonaprop", listing_code: `crm-${property.id}`, status: "online", plan: "SIMPLE", title: null,
    property_type_id: "2", location_id: "C1", location_name: "Salta capital, Salta", portal_listing_id: "999",
    messages: [{ type: "warning", code: "WARN-0207", text: "El aviso no tiene planos" }], last_error: null,
    outdated: false, published_at: "2026-12-01T13:00:00Z", unpublished_at: null, synced_at: "2026-12-01T13:00:00Z", checked_at: null
  };
  let status: PropertyPortalStatus = {
    portal: "zonaprop", name: "Zonaprop", enabled: true, can_manage: true, publication: null,
    draft: { title: "Departamento en venta · Salta", plan: "SIMPLE", property_type_id: "2", location_id: null, location_name: null },
    problems: [], warnings: ["Falta la superficie total."]
  };
  let published: Record<string, unknown> | null = null;

  await page.route(url => url.pathname === base, route => route.fulfill({ json: [status] }));
  await page.route(url => url.pathname === `${base}/zonaprop`, async route => {
    if (route.request().method() === "PUT") {
      published = route.request().postDataJSON();
      status = { ...status, publication };
    } else {
      status = { ...status, publication: { ...publication, status: "offline", unpublished_at: "2026-12-01T14:00:00Z" } };
    }
    await route.fulfill({ json: status });
  });
  await page.route("**/api/backend/portals/zonaprop/options", route => route.fulfill({ json: {
    plans: [{ name: "SIMPLE", available: 5 }, { name: "DESTACADO", available: 0 }],
    property_types: [{ id: "1", name: "Casa" }, { id: "2", name: "Departamento" }]
  } }));
  await page.route("**/api/backend/portals/zonaprop/locations*", route => {
    const parent = new URL(route.request().url()).searchParams.get("parent_id");
    const children: Record<string, unknown[]> = {
      "": [{ id: "P1", name: "Salta", full_name: "Salta" }],
      P1: [{ id: "C1", name: "Salta capital", full_name: "Salta capital, Salta" }],
      C1: []
    };
    return route.fulfill({ json: children[parent ?? ""] ?? [] });
  });

  await page.goto(`/dashboard/propiedades/${property.id}`);
  const card = page.locator("section", { has: page.getByRole("heading", { name: "Zonaprop" }) });
  await expect(card.getByText("Falta la superficie total.")).toBeVisible();
  await card.getByRole("button", { name: "Publicar en Zonaprop" }).click();

  const dialog = page.getByRole("dialog", { name: "Publicar en Zonaprop" });
  await expect(dialog.getByLabel("Plan")).toHaveValue("SIMPLE");
  await expect(dialog.locator("option", { hasText: "DESTACADO" })).toBeDisabled();
  await expect(dialog.getByLabel("Tipo de propiedad en Zonaprop")).toHaveValue("2");
  const publish = dialog.getByRole("button", { name: "Publicar", exact: true });
  await expect(publish).toBeDisabled();
  await dialog.getByLabel("Provincia").selectOption("P1");
  await dialog.getByLabel("Ubicación dentro de Salta").selectOption("C1");
  await expect(publish).toBeEnabled();
  await publish.click();

  await expect(dialog).toBeHidden();
  expect(published).toEqual({ plan: "SIMPLE", property_type_id: "2", location_id: "C1", location_name: "Salta capital, Salta" });
  await expect(card.getByText("Publicada", { exact: true })).toBeVisible();
  await expect(card.getByText("Aviso N° 999")).toBeVisible();
  await expect(card.getByText("El aviso no tiene planos")).toBeVisible();

  await card.getByRole("button", { name: "Despublicar" }).click();
  const confirm = page.getByRole("dialog", { name: "¿Despublicar de Zonaprop?" });
  await confirm.getByRole("button", { name: "Despublicar" }).click();
  await expect(confirm).toBeHidden();
  await expect(card.getByText("Despublicada", { exact: true })).toBeVisible();
  await expect(card.getByRole("button", { name: "Publicar de nuevo" })).toBeVisible();
});

test("los datos para portales se cargan en el formulario y se ven en el detalle", async ({ page }) => {
  const address = uniqueName("Gorriti");

  await page.goto("/dashboard/propiedades");
  await page.getByRole("button", { name: "Nueva propiedad" }).click();
  const dialog = page.getByRole("dialog", { name: "Nueva propiedad" });
  await dialog.getByLabel("Dirección").fill(address);
  await dialog.getByLabel("Precio", { exact: true }).fill("150000");
  await dialog.getByLabel("Ambientes").fill("3");
  await dialog.getByLabel("Superficie total (m²)").fill("70");
  await dialog.getByLabel("Superficie cubierta (m²)").fill("62.5");
  await dialog.getByLabel("Antigüedad (años)").fill("0");

  // Una sola coordenada no se acepta.
  await dialog.getByLabel("Longitud").fill("-58.43");
  await dialog.getByRole("button", { name: "Crear propiedad" }).click();
  await expect(dialog.getByText("Cargá la latitud y la longitud juntas")).toBeVisible();

  // Una latitud con coma decimal no se confunde con un par.
  await dialog.getByLabel("Latitud").fill("-34,5");
  await expect(dialog.getByLabel("Latitud")).toHaveValue("-34,5");
  await expect(dialog.getByLabel("Longitud")).toHaveValue("-58.43");

  // Pegar "lat, lng" en Latitud completa las dos.
  await dialog.getByLabel("Longitud").fill("");
  await dialog.getByLabel("Latitud").fill("-34.5875, -58.4301");
  await expect(dialog.getByLabel("Longitud")).toHaveValue("-58.4301");
  await dialog.getByRole("button", { name: "Crear propiedad" }).click();

  await expect(page).toHaveURL(/\/dashboard\/propiedades\/\d+$/);
  await expect(page.getByRole("heading", { name: address, level: 1 })).toBeVisible();
  const data = page.locator("dl").first();
  await expect(data.getByText("Ambientes")).toBeVisible();
  await expect(data.getByText("A estrenar")).toBeVisible();
  await expect(data.getByText("62,5 m²")).toBeVisible();
  await expect(page.getByRole("link", { name: "Ver en el mapa" })).toHaveAttribute("href", /-34\.5875,-58\.4301/);

  await expect(page.getByRole("heading", { name: "Portales" })).toBeVisible();
  await expect(page.getByText(/no está configurada en el servidor/)).toBeVisible();
});

test("el admin ve la configuración de Zonaprop desde el menú", async ({ page }, testInfo) => {
  await page.goto("/dashboard");
  if (testInfo.project.name === "mobile") await page.getByRole("button", { name: "Menú", exact: true }).click();
  const menu = page.getByRole("navigation", { name: "Menú principal" });
  await menu.getByRole("link", { name: "Portales", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard\/portales$/);
  await expect(page.getByRole("heading", { name: "Portales", level: 1 })).toBeVisible();
  await expect(page.getByText(/ZONAPROP_CLIENT_ID/)).toBeVisible();
  await expect(page.getByLabel("Código de la inmobiliaria")).toBeVisible();
});
