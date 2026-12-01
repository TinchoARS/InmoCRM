import { expect, test } from "@playwright/test";
import { createClient, createProperty, uniqueName } from "./test-data";

test("el admin agenda una visita y la marca como realizada", async ({ page }) => {
  const client = await createClient(page.request, uniqueName("Cliente visita"));
  const property = await createProperty(page.request, uniqueName("Propiedad visita"));
  const fullName = `${client.first_name} ${client.last_name}`;
  const feedback = uniqueName("Visita completada");

  // Una visita de ayer sigue en «Pasadas» después de marcarla como realizada.
  const yesterday = new Date(Date.now() - 24 * 60 * 60 * 1000);
  const date = new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Argentina/Buenos_Aires" }).format(yesterday);

  await page.goto("/dashboard/agenda");
  await page.getByRole("button", { name: "Agendar visita" }).click();
  const schedule = page.getByRole("dialog", { name: "Agendar visita" });
  await schedule.getByLabel("Cliente", { exact: true }).fill(client.first_name);
  await schedule.getByRole("button", { name: new RegExp(fullName) }).click();
  await schedule.getByLabel("Propiedad", { exact: true }).fill(property.address);
  await schedule.getByRole("button", { name: new RegExp(property.address) }).click();
  await schedule.getByLabel("Día").fill(date);
  await schedule.getByLabel("Hora").selectOption("10");
  await schedule.getByLabel("Minutos").selectOption("00");
  await schedule.getByRole("button", { name: "Agendar", exact: true }).click();
  await expect(schedule).toBeHidden();

  await page.getByRole("button", { name: "Pasadas", exact: true }).click();
  const propertyLink = page.getByRole("link", { name: property.address, exact: true });
  const visit = page.locator("main section > div").filter({ has: propertyLink });
  await expect(visit.getByRole("link", { name: fullName, exact: true })).toBeVisible();
  await visit.getByRole("button", { name: "Realizada", exact: true }).click();

  const complete = page.getByRole("dialog", { name: "Marcar visita realizada" });
  await complete.getByLabel("Resultado (opcional)").fill(feedback);
  await complete.getByRole("button", { name: "Marcar realizada" }).click();
  await expect(complete).toBeHidden();
  await expect(visit.getByRole("button", { name: "Realizada", exact: true })).toHaveCount(0);
  await expect(visit.getByText("Realizada", { exact: true })).toBeVisible();
  await expect(visit.getByText(feedback, { exact: true })).toBeVisible();
});
