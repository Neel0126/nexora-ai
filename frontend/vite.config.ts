import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig(({ mode }) => {
  const port = loadEnv(mode, ".", "NEXORA_").NEXORA_API_PORT || "8000";
  if (!/^\d{1,5}$/.test(port) || Number(port) > 65535 || Number(port) === 0) {
    throw new Error("Invalid NEXORA_API_PORT");
  }
  const target = "http://127.0.0.1:" + port;
  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: "127.0.0.1",
      strictPort: true,
      port: 5173,
      proxy: {
        "/api": { target, changeOrigin: true },
        "/health": { target, changeOrigin: true },
      },
    },
  };
});
