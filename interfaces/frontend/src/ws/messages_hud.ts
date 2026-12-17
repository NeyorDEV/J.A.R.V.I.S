import { esc } from "../panels/pm_utils";
import { type CylindreState } from "../cylindre";
import { statusEl } from "../hud/dom_refs";
import { showHelpHUD } from "../hud/help_hud";
import { applyState, cylindre, setMuted } from "../hud/cylindre_etat";
import { showSubtitles } from "../hud/subtitles";
import { addTimer, removeTimer, startTimer, stopTimer } from "../hud/timer_clock";
import { updateVoiceVaultUI } from "../panels/vault_panel";
import { showTempPanel, showWeatherPanel } from "../panels/weather_temp_panels";
import { afficherEcranModule } from "../panels/ecran_module";
import { commanderMenuRoue } from "../hud/menu_roue";
import { majAgentPC, type EtatAgentPC } from "../panels/agent_pc";
import { majStudio, type EtatStudio } from "../panels/studio";
import { majAtelier, type EtatAtelier } from "../panels/atelier";
import { majVideo, type EtatVideo } from "../panels/video";
import { type JarvisMessage } from "./message_types";
import { donneesOutils, signalerOutils, type AlarmeHud } from "../hud/donnees_outils";

// Messages backend : coffre-fort, actions DOM, aide, minuteur, globe, sous-titres,
// stats système, panneaux, recette, état du cylindre (fin du gestionnaire de main.ts).
export function handleHudMessage(data: JarvisMessage, pushDomAction: (domAction: any) => void): void {
  // ── VOICE VAULT WEBSOCKET HANDLERS ──
  if (data.type === "vault_status" || data.type === "vault_unlock_result" || data.type === "vault_file_added" || data.type === "vault_file_deleted" || data.type === "vault_lock_result") {
    updateVoiceVaultUI(data);
    return;
  }

  if (data.type === "dom_action") {
    pushDomAction(data);
    return;
  }

  if (data.action === "help") {
    showHelpHUD();
    return;
  }
  if (data.action === "alarmes_liste" && Array.isArray(data.alarmes)) {
    donneesOutils.alarmes = data.alarmes as AlarmeHud[];
    donneesOutils.alarmesRecues = performance.now();
    signalerOutils("alarmes");
    return;
  }
  if (data.action === "timer_start") {
    startTimer(data.duration || 0);
    return;
  }
  if (data.action === "timer_stop") {
    stopTimer();
    return;
  }
  if (data.action === "timer_add") {
    addTimer(data.duration || 60);
    return;
  }
  if (data.action === "timer_remove") {
    removeTimer(data.duration || 60);
    return;
  }
  // ── Globe 3D Navigation ─────────────────────────────────────────
        if (data.action === "jarvis_globe") {
    if (typeof (window as any).jarvisGlobe === "function") {
      (window as any).jarvisGlobe(data);
    }
    return;
  }
  if (data.action === "set_volume" && typeof data.volume === "number") {
    cylindre.setVolume(data.volume);
    return;
  }
  if (data.action === "agent_pc_etat") {
    majAgentPC(data as unknown as EtatAgentPC);
    return;
  }
  if (data.action === "studio_etat") {
    majStudio(data as unknown as EtatStudio);
    return;
  }
  if (data.action === "video") {
    majVideo(data as unknown as EtatVideo);
    return;
  }
  if (data.action === "atelier_etat") {
    majAtelier(data as unknown as EtatAtelier);
    return;
  }
  if (data.action === "souvenir_utilise") {
    cylindre.souvenir(typeof data.n === "number" ? data.n : 1);
    return;
  }
  if (data.action === "menu_roue") {
    commanderMenuRoue(data.ouvert !== false);
    return;
  }
  if (data.action === "mic_level" && typeof data.level === "number") {
    cylindre.setMicLevel(data.level);
    return;
  }
  if (data.action === "jarvis_text" && typeof data.text === "string") {
    showSubtitles(data.text);
    return;
  }
  if (data.action === "interim_speech" && typeof data.text === "string") {
    cylindre.noteText(data.text);
    const container = document.getElementById("subtitle-hud")!;
    const textEl = document.getElementById("subtitle-text")!;
    const metaEl = document.getElementById("subtitle-meta")!;
    if (container && textEl && metaEl) {
      container.style.display = "block";
      container.classList.add("vous");
      container.classList.remove("log");
      container.style.setProperty("--progression", "0%");
      textEl.textContent = data.text;
      metaEl.textContent = "VOUS";
    }
    return;
  }
  if (data.action === "system_stats") return; // le HUD CPU/RAM du coin a été retiré

  if (data.action === "module_ecran") {
    afficherEcranModule(data as Parameters<typeof afficherEcranModule>[0]);
    return;
  }

  if (data.action === "module_trouve" && typeof data.categorie === "string") {
    cylindre.setModule(data.categorie, typeof data.sous === "string" ? data.sous : null);
    return;
  }

  if (data.action === "temp_panel" && data.data) {
    showTempPanel(data.data as Parameters<typeof showTempPanel>[0]);
  }

  if (data.action === "weather_panel" && data.data) {
    showWeatherPanel(data.data as Parameters<typeof showWeatherPanel>[0]);
  }

  if (data.type === "show_recipe") {
    const modal = document.getElementById("recipe-modal");
    const titleEl = document.getElementById("recipe-title");
    const ingListEl = document.getElementById("recipe-ingredients-list");
    const instListEl = document.getElementById("recipe-instructions-list");

    if (modal && titleEl && ingListEl && instListEl) {
      titleEl.textContent = (data as any).titre || "RECETTE J.A.R.V.I.S";

      const ingredients = ((data as any).ingredients || []) as string[];
      ingListEl.innerHTML = ingredients.map((ing) => `
        <div class="pm-ligne"><input type="checkbox" class="pm-case"><div class="pm-texte"><div class="pm-nom" style="white-space:normal">${esc(ing)}</div></div></div>`).join("");

      const instructions = ((data as any).instructions || []) as string[];
      instListEl.innerHTML = instructions.map((inst, i) => `
        <div class="pm-ligne"><div class="pm-avatar">${i + 1}</div><div class="pm-texte"><div class="pm-nom" style="white-space:normal">${esc(inst)}</div></div></div>`).join("");

      modal.classList.remove("hidden");
      modal.classList.add("visible");
    }
    return;
  }

  if (data.state) {
    applyState(data.state as CylindreState);
    if (data.status_text && statusEl) {
      statusEl.textContent = data.status_text;
    }
  }
  if (typeof data.volume === "number") {
    cylindre.setVolume(data.volume);
  }
  if (typeof data.muted === "boolean") {
    setMuted(data.muted);
  }
}
