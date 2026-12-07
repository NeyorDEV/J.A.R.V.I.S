// Panneaux éclatés : un widget n'est plus une boîte posée dans l'écran du cylindre mais plusieurs « pièces » de formes variées,
// posées de part et d'autre de lui. Elles sortent du sol (même mécanique que les panneaux latéraux : plein_ecran.ts) et s'y enfoncent.
// Chaque pièce se redessine à la demande (`rafraichirPieces`) sans rejouer son apparition, et peut s'animer à chaque image (`tick`).
import { orb } from "./orb_state";
import { t } from "../i18n/i18n";
import type { ContenuCylindre } from "../orb_cylindre";
import { jouerSol, annuler } from "./plein_ecran";

export type Forme = "rect" | "cut" | "cut2" | "libre";
export interface PieceDef {
  id: string;
  cote: "g" | "d";                 // à gauche ou à droite du cylindre
  rang: number;                    // 0 = en haut, 1 = au milieu, 2 = en bas
  w: number; h: number;            // taille de conception en pixels (agrandie ensuite selon la hauteur de l'écran)
  forme?: Forme;                   // rect : coins repères ; cut / cut2 : biseauté à droite / à gauche ; libre : sans cadre
  ecart?: number;                  // décalage supplémentaire vers l'extérieur, en pixels de conception (pièces en quinconce)
  classe?: string;                 // classe CSS ajoutée à la pièce (couleur d'alerte…)
  titre?: string;                  // petit titre de la pièce (décodé à l'apparition)
  croix?: () => void;              // croix de fermeture
  rendre: (corps: HTMLElement) => void;
  tick?: (corps: HTMLElement, t: number) => void;
}
type Module = [categorie: string, sous: string | null];
interface Ouvert { els: HTMLElement[]; defs: PieceDef[]; sortis: boolean }

const ouverts = new Map<string, Ouvert>();
const centres = new Map<string, () => ContenuCylindre>();   // contenu à afficher au milieu du cylindre, par jeu (le plus récent l'emporte)
const masquants = new Set<string>();   // jeux ouverts qui occupent la zone de la fiche du module : celle-ci s'efface tant qu'il y en a
const majFiche = (): void => orb.masquerFiche(masquants.size > 0);
const jetons = new Map<string, number>();
/** Confirmation, question et notifications passent devant tout le reste : les autres jeux se cachent tant qu'un de ceux-là est ouvert (jamais deux jeux l'un sur l'autre). */
const estCedant = (raison: string): boolean => raison === "confirmation" || raison === "question" || raison.startsWith("notif-");
function majCede(): void {
  const noms = [...ouverts.keys()];
  const c = laCouche();
  c.classList.toggle("ec-cede", noms.some(estCedant));
  c.classList.toggle("ec-cede-fort", noms.some((r) => r === "confirmation" || r === "question"));   // une question prime aussi sur les notifications
}
/** Un jeu de contenu (panneau, écran de résultats, widget) autre que `sauf` est-il ouvert ? Les panneaux d'agent s'en servent pour ne pas s'ouvrir par-dessus. */
export const contenuOuvert = (sauf: string, ignorer: string[] = []): boolean => [...ouverts.keys()].some((r) => r !== sauf && !ignorer.includes(r) && !estCedant(r));
let compteur = 0, couche: HTMLElement | null = null, raf = 0;
const MARGE = 12, ECART_CYLINDRE = 44, ESPACE_MIN = 16, ESPACE_MAX = 64, GLYPHES = "01#/<>%$";
const RANGS = [0.0, 0.43, 0.8];   // part de la hauteur du cylindre (du haut vers le sol) où commence chaque rang

function laCouche(): HTMLElement {
  if (couche && couche.isConnected) return couche;
  couche = document.createElement("div");
  couche.id = "eclate-couche";
  document.body.appendChild(couche);
  return couche;
}

const bornes = (v: number, a: number, b: number): number => Math.min(b, Math.max(a, v));

type Geo = ReturnType<typeof orb.geometrie>;

/** Taille d'une pièce à l'écran : agrandie selon la hauteur du cylindre, bornée par la place disponible entre le bord de l'écran et lui ; `f` : réduction commune d'un côté trop chargé. */
function dimensions(d: PieceDef, g: Geo, f: number): { z: number; w: number; h: number; ec: number } {
  const span = Math.max(240, g.solY - g.haut);
  const libre = d.cote === "g" ? g.cx - g.rayon - ECART_CYLINDRE - MARGE : g.largeur - (g.cx + g.rayon + ECART_CYLINDRE) - MARGE;
  const fin = !!d.classe?.includes("ec-fin");   // style fin : textes de 7 à 9 px de conception, donc agrandi davantage (proportions des maquettes)
  const zBase = fin ? bornes(span / 300, 1, 1.9) : bornes(span / 430, 0.85, 1.45);
  const z = Math.min(zBase, Math.max(0.5, libre / (d.w + (d.ecart ?? 0)))) * f;
  return { z, w: d.w * z, h: d.h * z, ec: (d.ecart ?? 0) * z };
}

/** Place une pièce à la hauteur `top` ; elle ne passe jamais sur le cylindre (côté et écart calculés depuis son bord). Renvoie son bord bas. */
function placer(el: HTMLElement, d: PieceDef, g: Geo, f: number, top: number): number {
  const { z, w, h, ec } = dimensions(d, g, f);
  const t = Math.min(top, g.hauteur - h - MARGE);
  const left = d.cote === "g" ? g.cx - g.rayon - ECART_CYLINDRE - w - ec : g.cx + g.rayon + ECART_CYLINDRE + ec;
  Object.assign(el.style, { left: `${Math.max(MARGE, left)}px`, top: `${t}px`, width: `${w}px`, height: `${h}px` });
  const dedans = el.firstElementChild as HTMLElement;
  Object.assign(dedans.style, { width: `${d.w}px`, height: `${d.h}px`, transform: `scale(${z})` });
  return t + h;
}

/**
 * Place tout un jeu. Une pièce seule d'un côté (notification) prend sa zone (rang). Plusieurs pièces d'un même côté se répartissent
 * de haut en bas avec un espace entre elles : elles ne se touchent ni ne se recouvrent jamais ; si le côté est trop chargé pour la
 * hauteur de l'écran, elles rétrécissent ensemble.
 */
function placerJeu(els: HTMLElement[], defs: PieceDef[]): void {
  const g = orb.geometrie();
  const span = Math.max(240, g.solY - g.haut), bas = Math.min(g.hauteur - MARGE, g.solY + 60), dispo = bas - g.haut;
  for (const cote of ["g", "d"] as const) {
    const idx = defs.map((_, i) => i).filter((i) => defs[i].cote === cote).sort((a, b) => defs[a].rang - defs[b].rang);
    if (!idx.length) continue;
    if (idx.length === 1) { placer(els[idx[0]], defs[idx[0]], g, 1, g.haut + span * RANGS[bornes(defs[idx[0]].rang, 0, 2)]); continue; }
    const somme = idx.reduce((s, i) => s + dimensions(defs[i], g, 1).h, 0), n = idx.length;
    const f = somme + ESPACE_MIN * (n - 1) > dispo ? Math.max(0.6, (dispo - ESPACE_MIN * (n - 1)) / somme) : 1;
    const espace = Math.min(ESPACE_MAX, Math.max(ESPACE_MIN, (dispo - somme * f) / (n - 1)));
    let top = g.haut;
    idx.forEach((i) => { top = placer(els[i], defs[i], g, f, top) + espace; });
  }
}

function creer(d: PieceDef, raison: string): HTMLElement {
  const el = document.createElement("div");
  el.className = `ec-piece ec-${d.forme ?? "rect"}${d.classe ? ` ${d.classe}` : ""}`;
  el.dataset.piece = d.id; el.dataset.raison = raison; el.dataset.cote = d.cote;
  el.style.opacity = "0";
  el.innerHTML = `<div class="ec-in"><i class="ec-lt"></i><i class="ec-sc"></i>${d.titre ? `<div class="ec-tete"><span class="ec-lab" data-d="${d.titre}">${d.titre}</span>${d.croix ? `<button type="button" class="ec-x" aria-label="Fermer">✕</button>` : ""}</div>` : ""}<div class="ec-corps"></div></div>`;
  (el.querySelector(".ec-x") as HTMLElement | null)?.addEventListener("click", (e) => { e.stopPropagation(); d.croix?.(); });
  d.rendre(corpsDe(el));
  return el;
}

const corpsDe = (el: HTMLElement): HTMLElement => el.querySelector(".ec-corps") as HTMLElement;

function boucle(): void {
  const t = performance.now() / 1000;
  const dernier = [...centres.values()].pop();
  if (dernier) orb.setContenu(dernier());
  for (const o of ouverts.values()) o.els.forEach((el, i) => { if (!el.isConnected) return; o.defs[i].tick?.(corpsDe(el), t); decoder(el, t); });
  raf = ouverts.size ? requestAnimationFrame(boucle) : 0;
}

/** Les titres se décodent à l'apparition (glyphes qui se figent de gauche à droite), comme sur la fiche du module. */
function decoder(el: HTMLElement, t: number): void {
  const lab = el.querySelector(".ec-lab[data-d]") as HTMLElement | null;
  if (!lab) return;
  const t0 = Number(el.dataset.t0 ?? 0);
  if (!t0) return;
  const p = Math.min(1, (t - t0) / 0.9), final = lab.dataset.d ?? "";
  if (p >= 1) { if (lab.textContent !== final) lab.textContent = final; return; }
  let s = "";
  for (let i = 0; i < final.length; i++) s += p * (final.length + 3) > i + 2 || final[i] === " " ? final[i] : GLYPHES[(Math.floor(t * 18) + i * 3) % GLYPHES.length];
  lab.textContent = s;
}

// ── Décor commun : grands arcs gradués, règles de bord et repères (css/21_flottant.css) ──
const NS = "http://www.w3.org/2000/svg";
const NOMS_DECOR: Record<string, string> = {   // nom lisible (avec accents) de chaque jeu de pièces, pour le texte « SYS // … » du décor
  "vue3d": "vue 3d", "widget-meteo": "météo", "widget-calendrier": "calendrier", "widget-musique": "musique", "ecran-module": "résultats", systeme: "système", winget: "mises à jour", desinstallation: "désinstallation",
  antivirus: "antivirus", aide: "aide", minuteur: "minuteurs", domotique: "maison", parametres: "paramètres", confirmation: "confirmation",
};
const avecDecor = new Set<string>();   // jeux ouverts qui montrent le décor (pas les notifications, qui sortent sans recherche de la roue)
let decor: SVGSVGElement | null = null;
const leDecor = (): SVGSVGElement => {
  if (decor && decor.isConnected) return decor;
  decor = document.createElementNS(NS, "svg") as SVGSVGElement;
  decor.id = "ec-decor";
  document.body.appendChild(decor);
  return decor;
};

function tracerDecor(): void {
  const d = leDecor(), g = orb.geometrie(), L = g.largeur, H = g.hauteur;
  const C = "#2fe6ff", r = Math.min(300, H * 0.43), cy = H * 0.5;
  // masque : le décor (arcs, graduations, repère lumineux) disparaît derrière chaque pièce, sans aucune boîte dessinée
  const panneaux3d = avecDecor.has("vue3d") ? ["#holo-chess-panel", "#holo-cortex-panel", "#network-radar-panel", "#holo-close-btn"].map((s) => document.querySelector(s) as HTMLElement | null).filter((e): e is HTMLElement => !!e && e.offsetWidth > 0) : [];
  const trous = [...[...avecDecor].flatMap((n) => ouverts.get(n)?.els ?? []), ...panneaux3d].map((el) => el.getBoundingClientRect())
    .map((q) => `<rect x="${(q.left - 8).toFixed(0)}" y="${(q.top - 8).toFixed(0)}" width="${(q.width + 16).toFixed(0)}" height="${(q.height + 16).toFixed(0)}" fill="#000"/>`).join("");
  let s = `<defs><mask id="ec-m" maskUnits="userSpaceOnUse" x="0" y="0" width="${L}" height="${H}"><rect width="${L}" height="${H}" fill="#fff"/>${trous}</mask></defs><g mask="url(#ec-m)">`;
  for (const [k, cx] of [0, L].entries()) {
    // anneaux fixes + graduations qui tournent lentement (sens opposés à gauche et à droite), anneau pointillé en sens inverse, repère lumineux qui parcourt l'arc
    s += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${C}" stroke-width=".7" opacity=".25"/><circle cx="${cx}" cy="${cy}" r="${r + 18}" fill="none" stroke="${C}" stroke-width=".5" opacity=".2"/>`;
    s += `<g class="ec-tourne ec-t${k}"><circle cx="${cx}" cy="${cy}" r="${r - 14}" fill="none" stroke="${C}" stroke-width=".7" stroke-dasharray="1 7" opacity=".5"/></g><g class="ec-tourne ec-g${k}">`;
    for (let i = 0; i < 180; i++) {
      const a = (i / 180) * 2 * Math.PI, l = i % 6 === 0 ? 9 : 4;
      s += `<line x1="${(cx + r * Math.cos(a)).toFixed(1)}" y1="${(cy + r * Math.sin(a)).toFixed(1)}" x2="${(cx + (r - l) * Math.cos(a)).toFixed(1)}" y2="${(cy + (r - l) * Math.sin(a)).toFixed(1)}" stroke="${C}" stroke-width=".7" opacity=".45"/>`;
    }
    s += `</g><g class="ec-tourne ec-b${k}" style="transform-box:view-box;transform-origin:${cx}px ${cy}px"><path d="M${cx + r} ${cy} A${r} ${r} 0 0 1 ${(cx + r * Math.cos(0.7)).toFixed(1)} ${(cy + r * Math.sin(0.7)).toFixed(1)}" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="1.6" stroke-linecap="round" style="filter:drop-shadow(0 0 4px #2fe6ff)"/></g>`;
  }
  s += "</g>";
  for (const [k, x] of [22, L - 22].entries()) {
    for (let i = 0; i < Math.floor((H - 120) / 9.5); i++) { const y = 60 + i * 9.5, l = i % 8 === 0 ? 12 : i % 4 === 0 ? 8 : 4; s += `<line x1="${x}" y1="${y}" x2="${k ? x - l : x + l}" y2="${y}" stroke="${C}" stroke-width=".7" opacity=".45"/>`; }
  }
  const noms = [...avecDecor].filter((n) => ouverts.has(n) || n === "vue3d").map((n) => t((NOMS_DECOR[n] ?? n.replace(/^widget-/, "")).toUpperCase()));
  s += `<text x="46" y="78">SYS // ${noms.join(" · ")}</text>${avecDecor.has("vue3d") ? "" : `<text x="${L - 46}" y="36" text-anchor="end">JARVIS EN LIGNE</text>`}`;
  d.innerHTML = s;
}

/** À l'apparition d'une pièce, ses traits se dessinent (graphiques, cadrans, courbes) et ses textes se fondent, un à un, comme sur l'écran d'un film. */
function tracer(el: HTMLElement): void {
  el.classList.add("ec-neuf");
  window.setTimeout(() => el.classList.remove("ec-neuf"), 2400);
  const traits = [...el.querySelectorAll<SVGGeometryElement>("svg path, svg polyline, svg line, svg circle, svg ellipse")]
    .filter((e) => e.hasAttribute("stroke") && e.getAttribute("stroke") !== "none" && !e.hasAttribute("stroke-dasharray")).slice(0, 140);
  traits.forEach((e, i) => {
    let L = 0;
    try { L = e.getTotalLength(); } catch { return; }
    if (!(L > 6)) return;
    e.animate([{ strokeDasharray: `${L} ${L}`, strokeDashoffset: L }, { strokeDasharray: `${L} ${L}`, strokeDashoffset: 0 }],
      { duration: 900 + Math.min(600, L * 3), delay: 120 + (i % 24) * 25, easing: "ease-out", fill: "backwards" });
  });
  el.querySelectorAll<SVGElement>("svg text, svg rect, svg polygon").forEach((e, i) => {
    if (i >= 160) return;
    const o = getComputedStyle(e).opacity;
    e.animate([{ opacity: 0 }, { opacity: Number(o) }], { duration: 500, delay: 250 + (i % 30) * 30, fill: "backwards" });
  });
}

// Parallaxe : les pièces se tournent très légèrement vers le pointeur (variables --px / --py lues par css/21_flottant.css)
let parallaxe = 0, ptx = 0, pty = 0;
window.addEventListener("pointermove", (e) => {
  ptx = (e.clientX / window.innerWidth - 0.5) * 2; pty = (e.clientY / window.innerHeight - 0.5) * 2;
  if (parallaxe) return;
  parallaxe = requestAnimationFrame(() => { parallaxe = 0; if (couche) { couche.style.setProperty("--px", ptx.toFixed(3)); couche.style.setProperty("--py", pty.toFixed(3)); } });
}, { passive: true });

/** Décor commun pendant une vue 3D plein écran (maison, cortex, échecs, radar, explorateur) : arcs et règles de bord, au-dessus de la vue. */
export function decorVue3D(actif: boolean): void {
  if (actif) { avecDecor.add("vue3d"); tracerDecor(); const d = leDecor(); d.classList.add("sur-vue"); window.setTimeout(() => d.classList.add("on"), 50); }
  else { avecDecor.delete("vue3d"); if (decor) { decor.classList.remove("on"); window.setTimeout(() => { if (!avecDecor.has("vue3d")) decor?.classList.remove("sur-vue"); }, 800); } }
}

function replacerTout(): void { for (const o of ouverts.values()) placerJeu(o.els, o.defs); if (avecDecor.size) tracerDecor(); }
window.addEventListener("resize", replacerTout);

/** Ouvre le jeu de pièces : la roue cherche la fiche, puis les pièces sortent du sol l'une après l'autre. */
/** `direct` : sans attendre la recherche de la roue (alertes, notifications : elles ne doivent pas être retardées). */
export function ouvrirPieces(raison: string, defs: PieceDef[], module?: Module, direct = false, centre?: () => ContenuCylindre): void {
  retirer(raison);
  if (!estCedant(raison)) window.dispatchEvent(new CustomEvent("jarvis-pieces", { detail: raison }));   // les autres jeux de contenu se retirent (cylindre_ouvert.ts, panneaux d'agent, écran de résultats)
  const jeton = ++compteur;
  jetons.set(raison, jeton);
  const els = defs.map((d) => creer(d, raison));
  els.forEach((el) => laCouche().appendChild(el));
  placerJeu(els, defs);
  const o: Ouvert = { els, defs, sortis: false };
  ouverts.set(raison, o);
  majCede();
  if (!raf) raf = requestAnimationFrame(boucle);
  const sortir = (): void => {
    if (jetons.get(raison) !== jeton) return;
    if (!direct) { masquants.add(raison); majFiche(); }
    if (centre || !direct) centres.set(raison, centre ?? (() => ({ titre: t((NOMS_DECOR[raison] ?? raison.replace(/^widget-/, "")).toUpperCase()), valeur: "", sous: t("AFFICHAGE") })));   // le cylindre reste dressé tant que le widget est ouvert
    if (!direct) avecDecor.add(raison);
    replacerTout();
    if (!direct) window.setTimeout(() => { if (jetons.get(raison) === jeton) leDecor().classList.add("on"); }, 250);
    els.forEach((el, i) => window.setTimeout(() => {
      if (jetons.get(raison) !== jeton || !el.isConnected) return;
      el.style.opacity = ""; el.dataset.t0 = String(performance.now() / 1000);
      jouerSol(`${raison}#${defs[i].id}`, el, 1, () => { if (i === els.length - 1) o.sortis = true; });
      tracer(el);
    }, i * 170));
  };
  if (direct) { sortir(); return; }
  void orb.chercher(undefined, module).then(() => {
    if (jetons.get(raison) !== jeton) return;
    orb.setOuvert(raison, false);         // la recherche seule suffit : l'écran du cylindre reste fermé
    sortir();
  });
}

/** Redessine le contenu des pièces ouvertes (nouvelles données) sans rejouer leur apparition. */
export function rafraichirPieces(raison: string): void {
  const o = ouverts.get(raison);
  if (o) o.els.forEach((el, i) => o.defs[i].rendre(corpsDe(el)));
}

export const piecesOuvertes = (raison: string): boolean => ouverts.has(raison);

function retirer(raison: string): void {
  const o = ouverts.get(raison);
  avecDecor.delete(raison);
  if (!avecDecor.size && decor) decor.classList.remove("on");
  if (!o) return;
  o.defs.forEach((d) => annuler(`${raison}#${d.id}`));
  o.els.forEach((el) => el.remove());
  ouverts.delete(raison);
  majCede();
}

/** Referme le jeu : les pièces s'enfoncent dans le sol (en ordre inverse), puis disparaissent. */
export function fermerPieces(raison: string): void {
  const jeton = ++compteur;
  jetons.set(raison, jeton);
  const o = ouverts.get(raison);
  centres.delete(raison); if (!centres.size) orb.setContenu(null);
  if (!o) { orb.setOuvert(raison, false); masquants.delete(raison); majFiche(); return; }
  const n = o.els.length;
  avecDecor.delete(raison);
  if (!avecDecor.size && decor) decor.classList.remove("on");
  o.els.forEach((el, i) => {
    const visible = el.style.opacity !== "0";
    window.setTimeout(() => {
      if (jetons.get(raison) !== jeton) return;
      if (!visible || !el.isConnected) { el.remove(); return; }
      annuler(`${raison}#${o.defs[i].id}`);
      jouerSol(`${raison}#${o.defs[i].id}`, el, -1, () => { el.remove(); if (jetons.get(raison) === jeton && o.els.every((e) => !e.isConnected)) { ouverts.delete(raison); majCede(); } });
    }, (n - 1 - i) * 90);
  });
  window.setTimeout(() => { if (jetons.get(raison) === jeton) { retirer(raison); orb.setOuvert(raison, false); masquants.delete(raison); majFiche(); } }, 90 * n + 900);
}
