import { expect, test } from "@playwright/test";
import { uniqueName } from "./test-data";

test("el admin crea una propiedad y la abre desde la lista", async ({ page }) => {
  const address = uniqueName("Av. Belgrano");
  const detailUrl = /\/dashboard\/propiedades\/\d+$/;

  await page.goto("/dashboard/propiedades");
  await page.getByRole("button", { name: "Nueva propiedad" }).click();
  const dialog = page.getByRole("dialog", { name: "Nueva propiedad" });
  await dialog.getByLabel("Dirección").fill(address);
  await dialog.getByLabel("Ciudad").fill("Salta");
  await dialog.getByLabel("Precio", { exact: true }).fill("95000");
  await dialog.getByRole("button", { name: "Crear propiedad" }).click();

  await expect(page).toHaveURL(detailUrl);
  const title = page.getByRole("heading", { name: address, exact: true, level: 1 });
  await expect(title).toBeVisible();

  await page.getByRole("link", { name: "Volver a propiedades" }).click();
  await expect(page).toHaveURL(/\/dashboard\/propiedades$/);
  const result = page.getByRole("link", { name: new RegExp(address) });
  await expect(result).toBeVisible();
  await result.click();
  await expect(page).toHaveURL(detailUrl);
  await expect(title).toBeVisible();
});
