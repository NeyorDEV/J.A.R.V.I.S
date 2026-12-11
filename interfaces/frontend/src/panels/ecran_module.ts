// ── Écran de contenu d'une catégorie du cylindre (mail, maison, journal, télé, agent web…) ──
// Le backend envoie `module_ecran` (voir core/module_ecrans.py) : le cylindre cherche la catégorie, puis le contenu sort du sol en pièces flottantes
// de part et d'autre de lui (hud/eclate.ts), comme les widgets. Se referme par la croix, ou toute seule après un délai.
import { fermerPieces, ouvrirPieces, piecesOuvertes, rafraichirPieces, type PieceDef } from "../hud/eclate";
import { esc } from "./pm_utils";
import { donnees } from "../hud/donnees_widgets";
import { showCalendarWidget } from "../widgets";
import { wsRef } from "../ws_link";

interface LigneEcran { t: string; d?: string | null; jour?: string | null; v?: string | null; lien?: string | null; etat?: "on" | "off" | "alerte" | null }
interface DonneesEcran { categorie?: string; sous?: string | null; titre?: string; sous_titre?: string; lignes?: LigneEcran[]; pied?: string | null; message?: string; duree_ms?: number }

const RAISON = "ecran-module";
const DELAI_FERMETURE_MS = 30_000;
let fermeture: number | null = null;
let ouvert = false;

function fermer(): void {
  if (fermeture !== null) { clearTimeout(fermeture); fermeture = null; }
  if (!ouvert) return;
  ouvert = false;
  fermerPieces(RAISON);
}

function liste(c: HTMLElement, lignes: LigneEcran[]): void {
  c.innerHTML = lignes.map((l) => `
    <div class="me-ligne${l.etat ? ` me-${l.etat}` : ""}">
      <span class="me-pastille"></span>
      <span class="me-texte"><b>${esc(l.t)}</b>${l.d ? `<i>${esc(l.d)}</i>` : ""}</span>
      ${l.v ? `<span class="me-valeur">${esc(l.v)}</span>` : ""}
      ${l.lien ? `<button class="me-lien" data-lien="${esc(l.lien)}">Ouvrir ↗</button>` : ""}
    </div>`).join("");
  c.querySelectorAll<HTMLButtonElement>(".me-lien").forEach((bt) => bt.addEventListener("click", () => {
    // Le backend n'ouvre que les adresses qu'il vient d'afficher (agent_web.ouvrir_lien)
    if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(JSON.stringify({ type: "open_url", url: bt.dataset.lien }));
  }));
}

/** Le détail à droite : la grande valeur de la première ligne (le meilleur résultat), le nombre de lignes et le pied. */
function detail(c: HTMLElement, d: DonneesEcran): void {
  const l = d.lignes ?? [], premier = l[0];
  const grand = premier?.v && /\d/.test(premier.v) ? premier.v : "";   // « demain » n'est pas une valeur à mettre en grand : seulement un montant, une durée, une heure
  c.innerHTML = `${d.sous_titre ? `<div class="fn-petit" style="margin-bottom:6px">${esc(d.sous_titre)}</div>` : ""}${grand ? `<div class="fn-cap">${esc(premier!.etat === "on" ? "EN TÊTE" : "PREMIÈRE LIGNE")}</div><div class="me-grand">${esc(grand.split(" (")[0])}</div>${grand.includes(" (") ? `<div class="fn-petit">(${esc(grand.split(" (").slice(1).join(" (").replace(/\)$/, ""))})</div>` : ""}<div class="fn-txt" style="margin-top:4px">${esc(premier.t)}</div>` : ""}
    <div class="fn-sep fn-txt">${l.length} ${l.length > 1 ? "lignes" : "ligne"}${d.pied ? `<br><span class="fn-petit">${esc(d.pied)}</span>` : ""}</div>`;
}

// Une autre recherche (nouvelle demande, autre panneau) remplace l'écran de résultats
window.addEventListener("jarvis-recherche", (e) => { if ((e as CustomEvent).detail !== RAISON) fermer(); });
window.addEventListener("jarvis-pieces", (e) => { if ((e as CustomEvent).detail !== RAISON) fermer(); });   // un panneau ou un agent prend l'écran

export function afficherEcranModule(d: DonneesEcran): void {
  if (d.categorie === "AGENDA") {
    // L'agenda se montre dans les pièces du calendrier (prochains rendez-vous, jours cliquables) : pas d'écran séparé qui répéterait la même chose
    donnees.agenda = (d.lignes ?? []).filter((l) => l.jour); donnees.agendaMessage = d.message ?? null;
    if (piecesOuvertes("widget-calendrier")) rafraichirPieces("widget-calendrier"); else showCalendarWidget();
    return;
  }
  const lignes = (d.lignes ?? []).slice(0, 7), premier = lignes[0];
  const titre = `${d.titre ?? ""}`.toUpperCase();
  const defs: PieceDef[] = [
    { id: "liste", cote: "g", rang: 0, w: 300, h: Math.min(360, Math.max(120, 64 + lignes.length * 54)), classe: "ec-fin", titre, croix: () => { fermer(); if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(JSON.stringify({ type: "stop_audio" })); }, rendre: (c) => liste(c, lignes) },
    ...(premier?.v || d.pied ? [{ id: "detail", cote: "d" as const, rang: 0, w: 250, h: 170, classe: "ec-fin", titre: "DÉTAIL", rendre: (c: HTMLElement) => detail(c, { ...d, lignes }) }] : []),
  ];
  if (fermeture !== null) clearTimeout(fermeture);
  fermeture = window.setTimeout(fermer, d.duree_ms ?? DELAI_FERMETURE_MS);
  ouvert = true;
  ouvrirPieces(RAISON, defs, d.categorie ? [d.categorie, d.sous ?? null] : undefined, false, () => ({ titre, valeur: (premier?.v && /\d/.test(premier.v) ? premier.v : String(lignes.length)).split(" (")[0], sous: (d.sous_titre ?? premier?.t ?? "").toUpperCase().slice(0, 30) }));
}
