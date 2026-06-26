type DashboardSnapshot = {
  summary: {
    clients: number;
    properties: number;
    requests: number;
    agenda: number;
  };
  agenda: Array<{
    title: string;
    time: string;
    client: string;
    property: string;
    status: string;
  }>;
};

export async function getDashboardSnapshot(): Promise<DashboardSnapshot> {
  const apiUrl = process.env.API_URL ?? "http://localhost:8000";
  const response = await fetch(`${apiUrl}/api/dashboard`, {
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("No se pudo cargar el dashboard");
  }

  return response.json();
}
