import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The site calls the shared API through /api, so the browser never needs CORS.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
