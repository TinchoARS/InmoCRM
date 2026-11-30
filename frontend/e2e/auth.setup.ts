import { expect, test as setup } from "@playwright/test";
import { E2E_USERS, storageStatePath, type E2ERole } from "./users";

for (const role of Object.keys(E2E_USERS) as E2ERole[]) {
  setup(`sesión de ${role}`, async ({ page }) => {
    const user = E2E_USERS[role];
    await page.goto("/login");
    await page.getByLabel("Email").fill(user.email);
    await page.getByLabel("Contraseña").fill(user.password);
    await page.getByRole("button", { name: "Entrar" }).click();
    await expect(page).toHaveURL(/\/dashboard/);
    await page.context().storageState({ path: storageStatePath(role) });
  });
}
