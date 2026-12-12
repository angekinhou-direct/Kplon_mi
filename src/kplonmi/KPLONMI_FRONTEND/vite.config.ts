import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

// En dev (npm run dev), /api est relayé vers le backend FastAPI (HTTP + WebSocket).
// Si public/config.json définit apiUrl/apiPort, le front appelle directement ce serveur (CORS ouvert côté API).
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  server: { port: 5173, proxy: { "/api": { target: "http://127.0.0.1:8080", ws: true, changeOrigin: true } } },
  build: { outDir: "dist", assetsDir: "assets" },
});
