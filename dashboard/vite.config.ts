import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "path";
import { componentTagger } from "lovable-tagger";

// https://vitejs.dev/config/
export default defineConfig(({ mode }: { mode: string }) => {
  // Load env file for the current mode (development / production)
  const env = loadEnv(mode, process.cwd(), "");
  const apiUrl = env.VITE_API_URL || "http://localhost:8000";

  return {
    server: {
      host: "::",
      port: 8080,
      hmr: {
        overlay: false,
      },
      // ─── Dev Proxy ──────────────────────────────────────────────────────
      // All /api/* requests in development are silently forwarded to FastAPI.
      // This eliminates CORS issues entirely during local development.
      proxy: {
        "/api": {
          target: apiUrl,
          changeOrigin: true,
          // Strip the /api prefix before forwarding → /api/historical → /historical
          rewrite: (path) => path.replace(/^\/api/, ""),
          secure: false,
        },
      },
    },
    plugins: [
      react(),
      mode === "development" && componentTagger(),
    ].filter(Boolean),
    resolve: {
      alias: {
        "@": path.resolve(__dirname, "./src"),
      },
      dedupe: [
        "react",
        "react-dom",
        "react/jsx-runtime",
        "react/jsx-dev-runtime",
        "@tanstack/react-query",
        "@tanstack/query-core",
      ],
    },
    build: {
      // Split vendor chunks for better caching in production
      rollupOptions: {
        output: {
          manualChunks: {
            vendor: ["react", "react-dom", "react-router-dom"],
            charts: ["lightweight-charts", "recharts"],
            query: ["@tanstack/react-query"],
            motion: ["framer-motion"],
          },
        },
      },
    },
  };
});
