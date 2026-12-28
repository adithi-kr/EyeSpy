import { defineConfig } from "vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [
    // SPA mode: build static files that the Flask backend serves in production.
    tanstackStart({ spa: { enabled: true } }),
    tailwindcss(),
    viteReact(),
  ],
  server: {
    // In dev, forward API calls to the local Flask backend. changeOrigin must stay
    // off: the backend compares Host with Origin to block other websites.
    proxy: {
      "/api": { target: "http://127.0.0.1:5000", changeOrigin: false },
      "/health": { target: "http://127.0.0.1:5000", changeOrigin: false },
    },
  },
  resolve: {
    tsconfigPaths: true,
  },
});
