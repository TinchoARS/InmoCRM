import { expect, test, type Locator, type Page } from "@playwright/test";
import { clientFullName } from "../types/client";
import { createClient, createProperty, uniqueName } from "./test-data";
import { E2E_USERS } from "./users";

type Screen = {
  name: string;
  open: (page: Page) => Promise<Locator>;
};

const screens: Screen[] = [
  {
    name: "inicio",
    open: async page => {
      await page.goto("/dashboard");
      return page.getByRole("heading", { name: "Panel inmobiliario", level: 1 });
    }
  },
  {
    name: "propiedades",
    open: async page => {
      const property = await createProperty(page.request, uniqueName("Propiedad mobile"));
      await page.goto("/dashboard/propiedades");
      return page.getByRole("heading", { name: property.address, exact: true, level: 2 });
    }
  },
  {
    name: "clientes",
    open: async page => {
      const client = await createClient(page.request, uniqueName("Cliente mobile"));
      await page.goto("/dashboard/clientes");
      return page.getByRole("link", { name: clientFullName(client), exact: true });
    }
  },
  {
    name: "agenda",
    open: async page => {
      const client = await createClient(page.request, uniqueName("Cliente agenda mobile"));
      const property = await createProperty(page.request, uniqueName("Propiedad agenda mobile"));
      const response = await page.request.post("/api/backend/visits", {
        data: {
          client_id: client.id,
          property_id: property.id,
          scheduled_at: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString()
        }
      });
      await expect(response).toBeOK();
      await page.goto("/dashboard/agenda");
      await expect(page.getByText("Consultando Google Calendar…")).toBeHidden();
      return page.getByRole("link", { name: property.address, exact: true });
    }
  },
  {
    name: "usuarios",
    open: async page => {
      await page.goto("/dashboard/usuarios");
      return page.getByRole("heading", { name: E2E_USERS.empleado.name, exact: true, level: 2 });
    }
  },
  {
    name: "actividad",
    open: async page => {
      const property = await createProperty(page.request, uniqueName("Actividad mobile"));
      await page.goto("/dashboard/actividad");
      return page.getByText(`Se cargó la propiedad ${property.address} (Salta), en venta.`, { exact: true });
    }
  },
  {
    name: "propiedad-detalle",
    open: async page => {
      const property = await createProperty(page.request, uniqueName("Ficha propiedad mobile"));
      await page.goto(`/dashboard/propiedades/${property.id}`);
      await expect(page.getByRole("heading", { name: "Portales", exact: true })).toBeVisible();
      return page.getByRole("heading", { name: property.address, exact: true, level: 1 });
    }
  },
  {
    name: "portales",
    open: async page => {
      await page.goto("/dashboard/portales");
      return page.getByRole("heading", { name: "Asociación con Zonaprop", exact: true });
    }
  },
  {
    name: "cliente-detalle",
    open: async page => {
      const client = await createClient(page.request, uniqueName("Ficha cliente mobile"));
      await page.goto(`/dashboard/clientes/${client.id}`);
      return page.getByRole("heading", { name: clientFullName(client), exact: true, level: 1 });
    }
  }
];

for (const { name, open } of screens) {
  test(`mobile: ${name} se ajusta al ancho de la pantalla`, async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "mobile");

    await expect(await open(page)).toBeVisible();
    await page.screenshot({ path: `e2e/screenshots/mobile-${name}.png`, fullPage: true });
    await expect.poll(() => page.evaluate(() =>
      document.documentElement.scrollWidth <= window.innerWidth
    )).toBe(true);
  });
}
