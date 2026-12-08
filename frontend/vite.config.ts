import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const target = process.env.VITE_API_TARGET || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    chunkSizeWarningLimit: 650,
  },
  server: {
    host: "127.0.0.1",
    port: Number(process.env.VITE_PORT || 5173),
    proxy: {
      "/api": { target, changeOrigin: true },
      "/assets": { target, changeOrigin: true },
      "/storage": { target, changeOrigin: true },
      "/health": { target, changeOrigin: true },
    },
  },
});
