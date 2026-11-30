import { expect, test } from "@playwright/test";
import { E2E_USERS } from "./users";

test.use({ storageState: { cookies: [], origins: [] } });

test("muestra el error al ingresar una contraseña incorrecta", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(E2E_USERS.admin.email);
  await page.getByLabel("Contraseña").fill(`${E2E_USERS.admin.password}-incorrecta`);
  await page.getByRole("button", { name: "Entrar" }).click();

  // Next agrega su propio role="alert" vacío (anunciador de rutas): se filtra por el texto.
  await expect(page.getByRole("alert").filter({ hasText: "incorrectos" })).toHaveText(
    "El email o la contraseña son incorrectos."
  );
});

test("redirige al login al entrar al dashboard sin sesión", async ({ page }) => {
  await page.goto("/dashboard");

  await expect(page).toHaveURL(/\/login(?:\?|$)/);
  await expect(page.getByRole("heading", { name: "Ingresar al CRM" })).toBeVisible();
});
