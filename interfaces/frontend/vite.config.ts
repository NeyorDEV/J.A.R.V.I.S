import { defineConfig } from "vite";
import { resolve } from "node:path";

// Accès téléphone activé (backend/core/appareils.py, lancement.py) : le serveur de développement écoute aussi sur le réseau
// et accepte les noms d'hôte Tailscale. Chaque connexion WebSocket distante exige de toute façon le jeton d'un appareil appairé.
const reseau = process.env.JARVIS_ACCES_RESEAU === "1";

export default defineConfig({
  server: {
    port: 5173,
    host: reseau ? true : undefined,
    allowedHosts: reseau ? true : undefined,
  },
  build: {
    outDir: "dist",
    // Le HUD principal, plus les deux pages légères : appli téléphone et tableau de bord du deuxième écran.
    rollupOptions: {
      input: {
        main: resolve(__dirname, "index.html"),
        telephone: resolve(__dirname, "telephone.html"),
        tableau: resolve(__dirname, "tableau.html"),
      },
    },
  },
});
