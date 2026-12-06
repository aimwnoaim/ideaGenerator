import { configDefaults, defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./src/test-setup.ts",
    exclude: [...configDefaults.exclude, "e2e/**"],
  },
  server: {
    proxy: {
      "/api": {
        target: (globalThis as typeof globalThis & { process?: { env?: Record<string, string | undefined> } }).process?.env?.API_PROXY_TARGET ?? "http://127.0.0.1:18000",
        changeOrigin: true,
        rewrite: path => path.replace(/^\/api/, ""),
      },
    },
  },
});
