import { initHoloClock } from "../holo_clock";
import { createCylindre, type Cylindre, type CylindreState } from "../cylindre";
import { badgeEl, badgeLabelEl, canvas, errorEl, micBtnEl, statusEl, visualizerHudEl } from "./dom_refs";

// ── Cylindre ───────────────────────────────────────────────────────────────────────
export let cylindre!: Cylindre;

export function initCylindre(): void {
  cylindre = createCylindre(canvas);
  initHoloClock();

  // Load and apply the saved color theme / cylindre style
  const styleCylindreSauve = localStorage.getItem("jarvis-orb-style") || "cyan";
  cylindre.setTheme(styleCylindreSauve);

  // Mode économe (allège le cylindre pour ne pas gêner un jeu)
  let ecoSauve = "auto";
  try { ecoSauve = localStorage.getItem("jarvis-orb-eco") || "auto"; } catch { /* stockage indisponible */ }
  cylindre.setEco(ecoSauve);
  const ecoSelect = document.getElementById("settings-cylindre-eco") as HTMLSelectElement | null;
  if (ecoSelect) {
    ecoSelect.value = ecoSauve;
    ecoSelect.addEventListener("change", () => {
      try { localStorage.setItem("jarvis-orb-eco", ecoSelect.value); } catch { /* stockage indisponible */ }
      cylindre.setEco(ecoSelect.value);
    });
  }

  // Initialize select element value
  const cylindreStyleSelect = document.getElementById("settings-cylindre-style") as HTMLSelectElement;
  if (cylindreStyleSelect) {
    cylindreStyleSelect.value = styleCylindreSauve;
    // Aperçu immédiat : le cylindre, l'horloge et les paroles changent de couleur dès le choix
    cylindreStyleSelect.addEventListener("change", () => {
      localStorage.setItem("jarvis-orb-style", cylindreStyleSelect.value);
      cylindre.setTheme(cylindreStyleSelect.value);
    });
  }
}

// ── State labels (French) ────────────────────────────────────────────────────
const STATE_LABELS: Record<CylindreState, string> = {
  idle: "",
  listening: "ecoute...",
  thinking: "reflexion...",
  speaking: "",
  searching: "recherche..."
};

export function applyState(state: CylindreState): void {
  cylindre.setState(state);
  if (state === "thinking") window.dispatchEvent(new CustomEvent("jarvis-recherche"));   // nouvelle demande : les écrans de résultats se retirent (panels/ecran_module.ts)
  statusEl.textContent = STATE_LABELS[state];

  // Logic for the Visualizer Bar (guarded — element removed in V5)
  if (state === "listening" || state === "thinking") {
    visualizerHudEl?.classList.add("visible");
    visualizerHudEl?.classList.toggle("listening", state === "listening");
        visualizerHudEl?.classList.toggle("thinking", state === "thinking");
  } else {
    visualizerHudEl?.classList.remove("visible", "listening", "thinking");
  }
}

export function setMuted(muted: boolean): void {
  // mic-btn reflects mic mute state (red = muted)
  if (micBtnEl) {
    micBtnEl.classList.toggle("is-muted", muted);
    micBtnEl.setAttribute("aria-pressed", String(muted));
    micBtnEl.title = muted ? "Micro coupé — Cliquez pour réactiver" : "Cliquez pour couper le micro";
  }
}

// ── Error toast ───────────────────────────────────────────────────────────────
let errorTimer: ReturnType<typeof setTimeout> | null = null;

export function showError(msg: string): void {
  errorEl.textContent = msg;
  errorEl.style.opacity = "1";
  if (errorTimer) clearTimeout(errorTimer);
  errorTimer = setTimeout(() => {
    errorEl.style.opacity = "0";
  }, 4_000);
}

// ── Connection badge ──────────────────────────────────────────────────────────
export function setConnected(ok: boolean): void {
  badgeEl.classList.toggle("connected", ok);
  badgeEl.classList.toggle("disconnected", !ok);
  badgeLabelEl.textContent = ok ? "connecte" : "reconnexion";
  if (micBtnEl) micBtnEl.disabled = !ok;
}
