import { expect, test } from "@playwright/test";

/*
 * El backend de los e2e responde con un modelo simulado (scripts/e2e_server.py):
 * "cargá ..." propone el alta de "Asistente E2E"; cualquier otro mensaje consulta el resumen.
 */

test("el asistente responde una consulta y la conversación queda guardada", async ({ page }) => {
  await page.goto("/dashboard/asistente");
  await expect(page.getByRole("heading", { name: "Asistente", level: 1 })).toBeVisible();

  const input = page.getByRole("textbox", { name: "Mensaje para el asistente" });
  await input.fill("¿Qué tengo hoy?");
  await page.getByRole("button", { name: "Enviar" }).click();

  const log = page.getByRole("log", { name: "Mensajes" });
  await expect(log.getByText("¿Qué tengo hoy?")).toBeVisible();
  await expect(log.getByText("Revisé tu agenda: todo en orden.")).toBeVisible();
  await expect(input).toHaveValue("");

  const noHorizontalScroll = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  expect(noHorizontalScroll).toBe(true);
});

test("un cambio propuesto no se hace hasta confirmarlo", async ({ page }, testInfo) => {
  await page.goto("/dashboard/asistente");
  await page.getByRole("textbox", { name: "Mensaje para el asistente" }).fill("Cargá a un cliente nuevo");
  await page.getByRole("button", { name: "Enviar" }).click();

  const log = page.getByRole("log", { name: "Mensajes" });
  await expect(log.getByText("Te dejé el alta para confirmar.")).toBeVisible();
  const actions = log.getByRole("list", { name: "Acciones propuestas" }).last();
  await expect(actions.getByText(/Asistente E2E/)).toBeVisible();
  if (testInfo.project.name === "mobile") await page.screenshot({ path: "e2e/screenshots/mobile-asistente-pendiente.png" });

  // Antes de confirmar el cliente no existe.
  const before = await page.request.get("/api/backend/clients", { params: { q: "Asistente E2E" } });
  expect(before.ok()).toBe(true);
  const beforeTotal = (await before.json()).total as number;

  await actions.getByRole("button", { name: "Confirmar", exact: true }).click();
  await expect(actions.getByText(/Cliente creado: Asistente E2E/)).toBeVisible();
  await expect(actions.getByRole("button", { name: "Confirmar", exact: true })).toHaveCount(0);
  if (testInfo.project.name === "mobile") await page.screenshot({ path: "e2e/screenshots/mobile-asistente.png" });

  const after = await page.request.get("/api/backend/clients", { params: { q: "Asistente E2E" } });
  expect((await after.json()).total).toBe(beforeTotal + 1);

  await actions.getByRole("link", { name: /^Ver/ }).click();
  await expect(page).toHaveURL(/\/dashboard\/clientes\/\d+$/);
  await expect(page.getByRole("heading", { name: "Asistente E2E", level: 1 })).toBeVisible();
});
