import { fermerHote, ouvrirDansHote, vueOuverte } from "../vues_3d";
import { hideCarouselArrow, showCarouselArrow } from "../ui/carousel";
import { fermerPleinEcran, ouvrirPleinEcran } from "./plein_ecran";
import { decorVue3D } from "./eclate";

// ── Vues 3D plein écran (explorateur, maison, cortex, échecs, radar) ─────────
// Remplace l'ancien mode hologramme : chaque vue s'ouvre directement (commande
// vocale ou message du backend), une seule à la fois. Le conteneur garde son id
// historique #holo-overlay, utilisé par les vues.

export type TypeVue3D = "explorer" | "domotic" | "cortex" | "chess" | "radar";

const overlay = document.getElementById("holo-overlay") as HTMLDivElement | null;
let fermeture = false;   // la vue se rétracte dans le cylindre
// Fiche de la roue du cylindre (cylindre_themes.ts) d'où sort chaque vue
const MODULES: Record<TypeVue3D, [string, string]> = {
  chess: ["JEUX ET 3D", "Échecs"], explorer: ["JEUX ET 3D", "Explorateur"], domotic: ["JEUX ET 3D", "Maison 3D"],
  cortex: ["JEUX ET 3D", "Cortex"], radar: ["JEUX ET 3D", "Radar réseau"],
};

/** Affiche la vue demandée (en fermant l'autre) et renvoie son instance, ou null. */
export function ouvrirVue3D(type: TypeVue3D): any {
  // Une seule vue en grand à la fois : le globe ouvert se ferme (il restait ouvert sous la vue, cylindre réduit)
  if (document.getElementById("globe-overlay")?.style.display === "flex") (window as any).jarvisGlobe?.({ globe_action: "hide" });
  // Rouverte pendant sa fermeture : on repart d'une ouverture, sinon la fin de l'animation masquait la nouvelle vue
  if (overlay && (fermeture || overlay.style.display !== "block")) {
    fermeture = false;
    overlay.style.display = "block";
    hideCarouselArrow();
    // la vue sort du cylindre ; le cylindre n'est masqué qu'une fois la vue étendue par-dessus
    decorVue3D(true);
    ouvrirPleinEcran("vue3d", overlay, MODULES[type], () => {
      const cylindreCanvas = document.getElementById("cylindre-canvas");
      if (cylindreCanvas) cylindreCanvas.style.display = "none";
    });
  }
  const vue = ouvrirDansHote(type);
  if (!vue) fermerVues3D();
  return vue;
}

/** Ferme la vue ouverte : elle se rétracte dans le cylindre, puis on revient à l'interface JARVIS. */
export function fermerVues3D(): void {
  if (!overlay || overlay.style.display !== "block") { fermerHote(); showCarouselArrow(); return; }
  if (fermeture) return;
  fermeture = true;
  decorVue3D(false);
  showCarouselArrow();
  fermerPleinEcran("vue3d", overlay, () => {
    fermerHote();
    overlay.style.display = "none";
    fermeture = false;
  }, () => {
    const cylindreCanvas = document.getElementById("cylindre-canvas");
    if (cylindreCanvas) cylindreCanvas.style.display = "block";
  });
  // fermée avant d'avoir fini de s'ouvrir : le cylindre n'a jamais été masqué
}

/** Vrai si une vue 3D est ouverte (ou cette vue précise, si `type` est donné). */
export function vue3DOuverte(type?: TypeVue3D): boolean {
  const v = vueOuverte();
  return !!v && (!type || v.type === type);
}

export function initVues3D(): void {
  // Utilisé par les vues elles-mêmes (bouton QUITTER des échecs, ✕ du radar)
  (window as any)._fermerVues3D = fermerVues3D;
  document.getElementById("holo-close-btn")?.addEventListener("click", fermerVues3D);
}
