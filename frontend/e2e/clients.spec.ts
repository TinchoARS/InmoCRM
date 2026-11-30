import { expect, test } from "@playwright/test";
import { uniqueName } from "./test-data";

test("el admin crea un cliente, lo busca y abre su detalle", async ({ page }) => {
  const firstName = uniqueName("Cliente");
  const fullName = `${firstName} Prueba`;
  const phone = "3875550110";

  await page.goto("/dashboard/clientes");
  await page.getByRole("button", { name: "Nuevo cliente" }).click();
  const dialog = page.getByRole("dialog", { name: "Nuevo cliente" });
  await dialog.getByRole("textbox", { name: "Nombre", exact: true }).fill(firstName);
  await dialog.getByLabel("Apellido").fill("Prueba");
  await dialog.getByLabel("Teléfono").fill(phone);
  await dialog.getByRole("button", { name: "Guardar", exact: true }).click();
  await expect(dialog).toBeHidden();

  const search = page.getByRole("searchbox", { name: "Buscar" });
  await search.fill(uniqueName("Sin coincidencias"));
  await expect(page.getByText("No encontramos clientes con esos filtros.")).toBeVisible();
  await search.fill(firstName);
  const client = page.getByRole("link", { name: fullName, exact: true });
  await expect(client).toBeVisible();
  await client.click();
  await expect(page).toHaveURL(/\/dashboard\/clientes\/\d+$/);
  await expect(page.getByRole("heading", { name: fullName, level: 1 })).toBeVisible();
});
