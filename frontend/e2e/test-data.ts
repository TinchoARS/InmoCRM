import { randomUUID } from "node:crypto";
import { expect, type APIRequestContext } from "@playwright/test";
import type { Client } from "../types/client";
import type { Property } from "../types/property";

export function uniqueName(prefix: string) {
  return `${prefix} E2E ${randomUUID()}`;
}

export async function createClient(request: APIRequestContext, firstName: string) {
  const response = await request.post("/api/backend/clients", {
    data: { first_name: firstName, last_name: "Prueba", phone: "3875550100", client_type: "comprador" }
  });
  await expect(response).toBeOK();
  return (await response.json()) as Pick<Client, "id" | "first_name" | "last_name">;
}

export async function createProperty(request: APIRequestContext, address: string) {
  const response = await request.post("/api/backend/properties", {
    data: { address, city: "Salta", operation_type: "venta", property_type: "departamento", price: 95000 }
  });
  await expect(response).toBeOK();
  return (await response.json()) as Pick<Property, "id" | "address">;
}
