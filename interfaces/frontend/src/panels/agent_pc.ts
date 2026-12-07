// Panneau de l'agent PC (backend/module/agent_pc.py) : pièces flottantes sans boîte à droite du cylindre (hud/eclate.ts), comme les autres widgets.
//  - AGENT PC : la tâche, l'étape, la durée, le coût en jetons, une ligne de progression ;
//  - ACTIONS : les dernières actions de l'agent (point plein = faite, point creux = en cours, croix = refusée ou en erreur) ;
//  - ARRÊTER : texte rouge sur un trait (le message `agent_pc_stop` coupe l'agent à la prochaine étape).
// Pendant une demande d'autorisation, la confirmation du HUD (pieces_alertes.ts, OUI / NON) prend toute la place : ce panneau s'efface puis revient.
// Repères blancs aux quatre coins de la fenêtre pilotée et curseur bleu de JARVIS : calque `#agent-pc-cadre` (css/22_agent_pc.css).
// Maquette validée : scratch/maquette_agent_pc.html.
import { wsRef } from "../ws_link";
import { contenuOuvert, fermerPieces, ouvrirPieces, piecesOuvertes, rafraichirPieces, type PieceDef } from "../hud/eclate";
import { esc } from "./pm_utils";

export interface EtatAgentPC {
  actif: boolean; tache: string; etape: number; max_etapes: number; duree_s: number; jetons: number; texte: string;
  attente: boolean; question: string; historique: string[];
  fenetre: { x: number; y: number; l: number; h: number } | null;
  curseur: { x: number; y: number } | null;
}

const RAISON = "agent-pc";
let etat: EtatAgentPC | null = null;
let fermeture = 0;
let effacee = false;   // pièces enfoncées pendant une demande d'autorisation
// Un autre panneau ou écran de résultats s'ouvre : celui-ci lui cède la place et ne revient qu'à la mise à jour suivante, une fois l'autre refermé
window.addEventListener("jarvis-pieces", (e) => { if ((e as CustomEvent).detail !== RAISON && piecesOuvertes(RAISON)) fermerPieces(RAISON); });
let cadre: HTMLElement | null = null;

const duree = (s: number): string => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`);
const echec = (r: string): boolean => /^(Refusé|Erreur|Impossible|Aucun)/.test(r);

function pieces(): PieceDef[] {
  return [
    { id: "tache", cote: "d", rang: 0, w: 236, h: 150, classe: "ec-fin", titre: "AGENT PC", rendre: (k) => {
      const e = etat; if (!e) return;
      const part = Math.min(100, Math.round((e.etape / Math.max(1, e.max_etapes)) * 100));
      k.innerHTML = `<div class="ap-cap">TÂCHE</div><div class="ap-tache">« ${esc(e.tache)} »</div>
        <div class="ap-chiffres"><div><div class="ap-cap">ÉTAPE</div><b>${e.etape} / ${e.max_etapes}</b></div><div><div class="ap-cap">DURÉE</div><b>${duree(e.duree_s)}</b></div><div><div class="ap-cap">JETONS</div><b>${Math.round(e.jetons / 1000)} k</b></div></div>
        <div class="ap-prog"><i style="width:${part}%"></i></div>`;
    } },
    { id: "actions", cote: "d", rang: 1, w: 236, h: 230, classe: "ec-fin", ecart: 10, titre: "ACTIONS", rendre: (k) => {
      const e = etat; if (!e) return;
      const faites = e.historique.slice(-3).map((h) => {
        const i = h.indexOf(" : "), nom = i > 0 ? h.slice(0, i) : h, res = i > 0 ? h.slice(i + 3) : "";
        return `<div class="ap-act ${echec(res) ? "ko" : "ok"}"><i></i><div><span>${esc(nom.toUpperCase())}</span><b>${esc(res)}</b></div></div>`;
      }).join("");
      const cours = e.actif ? `<div class="ap-act cours"><i></i><div><span>EN COURS</span><b>${esc(e.texte)}</b></div></div>` : `<div class="ap-fin">${esc(e.texte)}</div>`;
      k.innerHTML = faites + cours;
    } },
    { id: "arret", cote: "d", rang: 2, w: 236, h: 90, classe: "ec-fin", ecart: 4, rendre: (k) => {
      k.innerHTML = `<button type="button" class="ap-arret">▸ ARRÊTER</button><div class="ap-note">« ARRÊTE L'AGENT » À LA VOIX · COIN DE L'ÉCRAN = ARRÊT D'URGENCE</div>`;
      if (!k.dataset.ecoute) {
        k.dataset.ecoute = "1";
        k.addEventListener("click", (ev) => {
          if ((ev.target as HTMLElement).closest(".ap-arret")) wsRef.current?.send(JSON.stringify({ type: "agent_pc_stop" }));
        });
      }
    } },
  ];
}

/** Coordonnées écran (pixels physiques, comme Windows les donne) -> page du HUD.
 *  shortcut: ne tient pas compte d'une barre de titre du navigateur ; exact quand le HUD est une fenêtre plein écran sans cadre (l'application). */
function versPage(x: number, y: number): { x: number; y: number } {
  const d = window.devicePixelRatio || 1;
  return { x: x / d - window.screenX, y: y / d - window.screenY };
}

function dessinerCadre(e: EtatAgentPC | null): void {
  if (!e || !e.actif || e.attente) { cadre?.remove(); cadre = null; return; }
  if (!cadre || !cadre.isConnected) {
    cadre = document.createElement("div");
    cadre.id = "agent-pc-cadre";
    cadre.innerHTML = `<i class="ap-c ap-hg"></i><i class="ap-c ap-hd"></i><i class="ap-c ap-bg"></i><i class="ap-c ap-bd"></i>
      <div class="ap-etiquette">JARVIS PILOTE CETTE FENÊTRE</div>
      <svg class="ap-curseur" width="26" height="26" viewBox="0 0 30 30"><path d="M3 2 L3 22 L8.5 17 L12 25.5 L16 23.8 L12.4 15.6 L19.5 15.6 Z" fill="#00e5ff" stroke="#03202a" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
    document.body.appendChild(cadre);
  }
  const f = e.fenetre;
  cadre.style.display = f ? "" : "none";
  if (f) {
    const p = versPage(f.x, f.y), d = window.devicePixelRatio || 1;
    Object.assign(cadre.style, { left: `${p.x}px`, top: `${p.y}px`, width: `${f.l / d}px`, height: `${f.h / d}px` });
  }
  const c = cadre.querySelector(".ap-curseur") as SVGElement | null;
  if (c) {
    c.style.display = e.curseur ? "" : "none";
    if (e.curseur && f) {   // position relative au calque : le curseur suit sa cible avec une transition douce
      const p = versPage(e.curseur.x, e.curseur.y), o = versPage(f.x, f.y);
      c.style.transform = `translate(${p.x - o.x}px, ${p.y - o.y}px)`;
    }
  }
}

/** Message `agent_pc_etat` du backend. */
export function majAgentPC(e: EtatAgentPC): void {
  etat = e;
  window.clearTimeout(fermeture);
  dessinerCadre(e);
  if (!e.actif) {   // fin de tâche : le compte rendu reste lisible quelques secondes, puis les pièces s'enfoncent dans le sol
    rafraichirPieces(RAISON);
    fermeture = window.setTimeout(() => { fermerPieces(RAISON); etat = null; }, 6000);
    return;
  }
  if (e.attente) {   // la confirmation (OUI / NON) occupe l'écran ; une seule fermeture (chaque appel relancerait l'animation d'enfoncement)
    if (!effacee && piecesOuvertes(RAISON)) { fermerPieces(RAISON); effacee = true; }
    return;
  }
  if (contenuOuvert(RAISON, ["studio", "agent-pc"])) return;   // un agent qui démarre remplace le compte rendu de l'autre ; le reste (panneau, écran de résultats) garde l'écran
  if (effacee || !piecesOuvertes(RAISON)) { effacee = false; ouvrirPieces(RAISON, pieces()); }   // pas « direct » : les fiches de la roue (analyse des flux…) s'effacent au lieu de se superposer
  else rafraichirPieces(RAISON);
}
