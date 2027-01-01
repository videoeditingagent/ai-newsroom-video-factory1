import { defineConfig } from "cf/config";

export default defineConfig({
  accountId: "e517c01c07095b983f6d8d8e6f0228d3",
  worker: {
    name: "ai-newsroom-video-factory",
    compatibilityDate: "2026-12-31",
    workersDev: true
  }
});
