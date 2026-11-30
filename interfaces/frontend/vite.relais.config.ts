import { defineConfig } from "vite";
import { resolve } from "node:path";

// Pages servies par le relais du Remote Control (tools/relais_cloudflare) : seulement l'appli téléphone et le tableau de bord, sans le HUD ni ses textures.
export default defineConfig({
  publicDir: resolve(__dirname, "public_relais"),
  build: {
    outDir: resolve(__dirname, "../../tools/relais_cloudflare/public"),
    emptyOutDir: true,
    rollupOptions: {
      input: { telephone: resolve(__dirname, "telephone.html"), tableau: resolve(__dirname, "tableau.html") },
    },
  },
});
