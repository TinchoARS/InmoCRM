const apiUrl = process.env.API_URL ?? "http://localhost:8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  async rewrites() {
    // En desarrollo las fotos viven en backend/uploads y se sirven por el mismo origen
    // (también funciona al probar desde el celular en la red local). En producción
    // MEDIA_BASE_URL del backend apunta al bucket de R2 y esta regla no se usa.
    return [{ source: "/media/:path*", destination: `${apiUrl}/uploads/:path*` }];
  }
};

export default nextConfig;
