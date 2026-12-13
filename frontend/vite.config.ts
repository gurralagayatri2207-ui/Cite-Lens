/// <reference types="vitest" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://localhost:8000" } },
  test: { maxWorkers: 2, minWorkers: 1, environment: "jsdom", setupFiles: ["./src/test/setup.ts"], globals: true },
});
