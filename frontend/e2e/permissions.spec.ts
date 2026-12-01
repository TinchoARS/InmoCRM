import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { createProperty, uniqueName } from "./test-data";
import { storageStatePath } from "./users";

async function createPropertyWithPhotos(request: APIRequestContext) {
  const property = await createProperty(request, uniqueName("Propiedad admin"));
  const pixel = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEklEQVR4nGMMD/ZjYGBgYgADAAvTAPzoxbC3AAAAAElFTkSuQmCC",
    "base64"
  );
  const photos = new FormData();
  photos.append("files", new Blob([pixel], { type: "image/png" }), "foto-1.png");
  photos.append("files", new Blob([pixel], { type: "image/png" }), "foto-2.png");
  const response = await request.post(`/api/backend/properties/${property.id}/images`, { multipart: photos });
  await expect(response).toBeOK();
  return property;
}

async function openMenu(page: Page, projectName: string) {
  if (projectName === "mobile") {
    await page.getByRole("button", { name: "Menú", exact: true }).click();
  }
  const menu = page.getByRole("navigation", { name: "Menú principal" });
  await expect(menu.getByRole("link", { name: "Propiedades", exact: true })).toBeVisible();
  return menu;
}

test.describe("permisos del empleado", () => {
  test.use({ storageState: storageStatePath("empleado") });

  test("puede editar su propiedad y solo consultar la del admin", async ({ page, playwright, baseURL }) => {
    const admin = await playwright.request.newContext({ baseURL, storageState: storageStatePath("admin") });
    const adminProperty = await createPropertyWithPhotos(admin).finally(() => admin.dispose());
    const ownProperty = await createProperty(page.request, uniqueName("Propiedad empleado"));

    await page.goto(`/dashboard/propiedades/${adminProperty.id}`);
    await expect(page.getByRole("heading", { name: adminProperty.address, level: 1 })).toBeVisible();
    await expect(page.getByRole("button", { name: `Ampliar foto 2 de ${adminProperty.address}` })).toBeVisible();
    await expect(page.getByRole("button", { name: "Editar", exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: /^(Elegir fotos|Mover foto|Usar foto|Borrar foto)/ })).toHaveCount(0);

    await page.goto(`/dashboard/propiedades/${ownProperty.id}`);
    await expect(page.getByRole("heading", { name: ownProperty.address, level: 1 })).toBeVisible();
    await expect(page.getByRole("button", { name: "Editar", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Elegir fotos" })).toBeVisible();
  });

  test("el menú del empleado omite Usuarios, Actividad y Portales", async ({ page }, testInfo) => {
    await page.goto("/dashboard");
    const menu = await openMenu(page, testInfo.project.name);
    await expect(menu.getByRole("link", { name: "Usuarios", exact: true })).toHaveCount(0);
    await expect(menu.getByRole("link", { name: "Actividad", exact: true })).toHaveCount(0);
    await expect(menu.getByRole("link", { name: "Portales", exact: true })).toHaveCount(0);
  });
});

test("el admin abre Actividad y ve el registro de una propiedad", async ({ page }, testInfo) => {
  const property = await createProperty(page.request, uniqueName("Propiedad actividad"));

  await page.goto("/dashboard");
  const menu = await openMenu(page, testInfo.project.name);
  await menu.getByRole("link", { name: "Actividad", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard\/actividad$/);
  await expect(page.getByRole("heading", { name: "Actividad", level: 1 })).toBeVisible();
  await expect(page.getByText(`Se cargó la propiedad ${property.address} (Salta), en venta.`, { exact: true })).toBeVisible();
});
