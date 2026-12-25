import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dev server forwards /api to FastAPI, so the browser talks to one origin (no CORS setup).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5190,
    proxy: { "/api": "http://127.0.0.1:8010" },
  },
});
