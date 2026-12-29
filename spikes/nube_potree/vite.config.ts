import { defineConfig } from "vite";

export default defineConfig({
  publicDir: false,
  resolve: { dedupe: ["three"] },
  server: { host: "127.0.0.1", port: 5197, strictPort: true, watch: { ignored: ["**/files/**"] } },
});
