// Panneau de l'atelier 3D (backend/module/atelier.py) : la pièce en filaire dans le cylindre (atelier_vue.ts), des pièces flottantes autour (hud/eclate.ts).
//  - à gauche : ÉTAPES (génération en cours) et PIÈCE (cotes, volume, pièce choisie) ;
//  - à droite : COTES (curseurs, ÉCLATER), VERSIONS, EXPORTER EN STL / FERMER / ARRÊTER.
// Souris : glisser déplace, Ctrl + glisser bascule, clic droit tourne la pièce sur elle-même, molette zoome, clic choisit une pièce. Les mains appelleront les mêmes fonctions (atelier_vue.ts).
import { wsRef } from "../ws_link";
import { contenuOuvert, fermerPieces, ouvrirPieces, piecesOuvertes, rafraichirPieces, type PieceDef } from "../hud/eclate";
import { esc } from "./pm_utils";
import { chargerStl, couper, eclater, fermerVue, pleinEcran } from "./atelier_vue";

export interface EtatAtelier {
  actif: boolean; phase: string; projet: string; version?: number;
  etapes?: { texte: string; etat: "fait" | "cours" | "attente" }[];
  versions?: { n: number; date: string }[];
  cotes?: Record<string, { valeur: number; min: number; max: number; entier?: boolean }>;
  pieces?: number; dims?: number[]; volume?: number; stl_b64?: string; trop_gros?: boolean; camera?: boolean; plein_ecran?: boolean;
  progres?: number; detail?: string; coupe?: number;
  impression?: { surplomb_pct: number; meilleure_pct: number; meilleure: string } | null;
}

const RAISON = "atelier";
let etat: EtatAtelier | null = null;
let fermeture = 0;
/** Trois décimales au plus : un curseur libre rend 0.210701650943396, qui débordait du panneau. */
const court = (v: number | string): number => Number(Number(v).toFixed(3));
let choix: { i: number; vol: number } = { i: -1, vol: 0 };
let stlCharge = "";
let debut = 0;   // début du travail en cours : le temps écoulé prouve que ça avance

window.addEventListener("jarvis-pieces", (e) => { if ((e as CustomEvent).detail !== RAISON && piecesOuvertes(RAISON)) fermer(); });

const envoyer = (m: object): void => { wsRef.current?.send(JSON.stringify(m)); };
const mm3 = (v: number): string => (v >= 1000 ? `${(v / 1000).toFixed(1)} cm³` : `${Math.round(v)} mm³`);

function fermer(): void {
  window.clearTimeout(fermeture);
  fermerPieces(RAISON);
  fermerVue();
  etat = null; stlCharge = ""; choix = { i: -1, vol: 0 };
}

function pieces(): PieceDef[] {
  return [
    { id: "etapes", cote: "g", rang: 0, w: 260, h: 190, classe: "ec-fin", titre: "ATELIER 3D", rendre: (k) => {
      const e = etat; if (!e) return;
      const lignes = (e.etapes ?? []).slice(-5).map((s) => `<div class="at-act ${s.etat}"><i></i><b>${esc(s.texte)}</b></div>`).join("");
      const echec = e.phase === "echec" ? `<div class="at-note at-ambre">MODÉLISATION INTERROMPUE</div>` : "";
      k.innerHTML = `<div class="at-cap">PROJET</div><div class="at-nom">${esc((e.projet || "NOUVELLE PIÈCE").toUpperCase())}</div>${lignes}${echec}`;
      if (e.actif) {
        const pct = e.progres;
        k.innerHTML += `<div class="at-barre${pct === undefined ? " infinie" : ""}"><i${pct === undefined ? "" : ` style="width:${Number(pct)}%"`}></i></div><div class="at-note">${pct === undefined ? "" : `${Number(pct)} % · `}<span class="at-temps"></span></div>${e.detail ? `<div class="at-note at-detail">${esc(e.detail)}</div>` : ""}`;
      }
    }, tick: (k) => {
      const s = Math.floor((performance.now() - debut) / 1000), el = k.querySelector(".at-temps");
      const texte = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
      if (el && el.textContent !== texte) el.textContent = texte;
    } },
    { id: "piece", cote: "g", rang: 1, w: 260, h: 215, classe: "ec-fin", ecart: 10, titre: "PIÈCE", rendre: (k) => {
      const e = etat; if (!e || !e.dims?.length) { k.innerHTML = `<div class="at-vide">${e?.phase === "echec" ? "AUCUNE PIÈCE" : "EN COURS DE CRÉATION"}</div>`; return; }
      const sel = choix.i >= 0 ? `<div class="at-cap">PIÈCE CHOISIE</div><b class="at-val">N° ${choix.i + 1} · ${mm3(choix.vol)}</b>` : `<div class="at-note">CLIQUEZ UNE PIÈCE POUR LA CHOISIR</div>`;
      const imp = e.impression ? `<div class="at-cap">SURPLOMBS · IMPRESSION</div><b class="at-val">${e.impression.surplomb_pct} %</b><div class="at-note">${e.impression.meilleure_pct < e.impression.surplomb_pct ? `MIEUX : ${esc(e.impression.meilleure.toUpperCase())} (${e.impression.meilleure_pct} %)` : "ORIENTATION ACTUELLE : LA MEILLEURE"}</div>` : "";
      const aide = `<div class="at-note">CTRL + GLISSER : BASCULER</div><div class="at-note">CLIC DROIT : TOURNER</div>`;
      k.innerHTML = `<div class="at-cap">DIMENSIONS</div><b class="at-val">${e.dims.map((d) => d.toFixed(1)).join(" × ")} mm</b>
        <div class="at-chiffres"><div><div class="at-cap">VOLUME</div><b class="at-val">${mm3(e.volume ?? 0)}</b></div><div><div class="at-cap">PIÈCES</div><b class="at-val">${e.pieces ?? 1}</b></div></div>${imp}${sel}${aide}
        ${e.trop_gros ? `<div class="at-note at-ambre">MODÈLE TROP LOURD POUR L'AFFICHAGE · EXPORT POSSIBLE</div>` : ""}`;
    } },
    { id: "cotes", cote: "d", rang: 0, w: 250, h: 260, classe: "ec-fin", titre: "COTES", rendre: (k) => {
      const e = etat; if (!e) return;
      const cotes = Object.entries(e.cotes ?? {});
      const curseurs = cotes.length ? cotes.map(([nom, c], n) => `<label class="at-cur"><span><i title="${esc(nom)}">${n + 1} · ${esc(nom.replace(/_/g, " "))}</i><b>${court(c.valeur)}</b></span><input type="range" data-cote="${esc(nom)}" min="${c.min}" max="${c.max}" step="${c.entier ? 1 : "any"}" value="${c.valeur}"></label>`).join("") : `<div class="at-vide">AUCUNE COTE RÉGLABLE</div>`;
      // En tête, hors de la liste qui défile : en bas du panneau, il était coupé dès six cotes
      const cpe = e.actif || !e.dims?.length ? "" : `<label class="at-cur"><span>COUPE</span><input type="range" data-coupe min="0" max="1" step="0.01" value="0"></label>`;
      const ecl = cpe + (e.actif || !e.dims?.length ? "" : (e.pieces ?? 1) > 1 ? `<label class="at-cur"><span>ÉCLATER</span><input type="range" data-eclat min="0" max="1" step="0.01" value="0"></label>`
        : `<div class="at-note">UNE SEULE PIÈCE : RIEN À ÉCLATER</div>`);
      k.innerHTML = `${ecl}<div class="at-liste">${curseurs}</div>${cotes.length ? `<div class="at-note">À LA VOIX : « METS LA COTE 2 À 30 »</div>` : ""}${cotes.length > 6 ? `<div class="at-note">▾ MOLETTE POUR LES ${cotes.length - 6} AUTRES</div>` : ""}`;
      if (!k.dataset.ecoute) {
        k.dataset.ecoute = "1";
        k.addEventListener("input", (ev) => {
          const i = ev.target as HTMLInputElement;
          if (i.dataset.eclat !== undefined) eclater(Number(i.value));
          else if (i.dataset.coupe !== undefined) couper(Number(i.value));
          else if (i.dataset.cote) (i.previousElementSibling?.querySelector("b") as HTMLElement | null)?.replaceChildren(String(court(i.value)));
        });
        k.addEventListener("change", (ev) => {   // le backend régénère la pièce (sans appeler le modèle) à la fin du geste
          const i = ev.target as HTMLInputElement;
          if (i.dataset.cote && etat) envoyer({ type: "atelier_regler", projet: etat.projet, valeurs: { [i.dataset.cote]: court(i.value) } });
        });
      }
    } },
    { id: "versions", cote: "d", rang: 1, w: 250, h: 120, classe: "ec-fin", ecart: 10, titre: "VERSIONS", rendre: (k) => {
      const e = etat; if (!e) return;
      const v = (e.versions ?? []).slice(-4).reverse().map((x) => `<div class="at-ver ${x.n === e.version ? "cour" : ""}"><span>V${String(x.n).padStart(2, "0")}</span><em>${esc(x.date.slice(11, 16))}</em>${x.n === e.version ? "" : `<button type="button" data-n="${x.n}">▸ REVENIR</button>`}</div>`).join("");
      k.innerHTML = v || `<div class="at-vide">AUCUNE VERSION</div>`;
      if (!k.dataset.ecoute) {
        k.dataset.ecoute = "1";
        k.addEventListener("click", (ev) => {
          const b = (ev.target as HTMLElement).closest("button[data-n]") as HTMLElement | null;
          if (b && etat) envoyer({ type: "atelier_version", projet: etat.projet, n: Number(b.dataset.n) });
        });
      }
    } },
    { id: "actions", cote: "d", rang: 2, w: 250, h: 150, classe: "ec-fin", ecart: 4, rendre: (k) => {
      const e = etat; if (!e) return;
      k.innerHTML = e.actif
        ? `<button type="button" class="at-btn at-rouge" data-a="stop">▸ ARRÊTER</button><div class="at-note">« ARRÊTE L'ATELIER » À LA VOIX</div>`
        : `${e.projet ? `<button type="button" class="at-btn" data-a="export">▸ EXPORTER EN STL</button><button type="button" class="at-btn" data-a="export3mf">▸ EXPORTER EN 3MF</button><button type="button" class="at-btn" data-a="plein">▸ PLEIN ÉCRAN</button>` : ""}<button type="button" class="at-btn at-gris" data-a="fermer">▸ FERMER</button><div class="at-note">LE CODE S'EXÉCUTE DANS UN ENVIRONNEMENT ISOLÉ</div>`;
      if (!k.dataset.ecoute) {
        k.dataset.ecoute = "1";
        k.addEventListener("click", (ev) => {
          const a = ((ev.target as HTMLElement).closest("button[data-a]") as HTMLElement | null)?.dataset.a;
          if (a === "stop") envoyer({ type: "atelier_stop" });
          else if (a === "export" && etat) envoyer({ type: "atelier_export", projet: etat.projet });
          else if (a === "export3mf" && etat) envoyer({ type: "atelier_export", projet: etat.projet, format: "3mf" });
          else if (a === "plein") pleinEcran(true);
          else if (a === "fermer") fermer();
        });
      }
    } },
  ];
}

/** Voyant affiché tant que la webcam est ouverte (scan). */
function voyantCamera(ouverte: boolean): void {
  document.getElementById("atelier-camera")?.remove();
  if (!ouverte) return;
  const v = document.createElement("div");
  v.id = "atelier-camera";
  v.setAttribute("role", "status");
  v.textContent = "CAMÉRA ACTIVE";
  document.body.appendChild(v);
}

/** Message `atelier_etat` du backend : génération en cours (étapes) ou pièce prête (cotes, versions, STL). */
export function majAtelier(e: EtatAtelier): void {
  if (e.camera !== undefined) { voyantCamera(e.camera); return; }   // le voyant ne remplace pas l'état de la pièce
  if (e.coupe !== undefined) { couper(e.coupe); return; }   // « coupe la pièce » à la voix
  if (e.phase === "ferme") { fermer(); return; }
  if (e.actif && !etat?.actif) debut = performance.now();
  etat = e;
  window.clearTimeout(fermeture);
  if (e.phase === "echec") {   // rien à afficher : le compte rendu reste quelques secondes puis s'efface
    if (piecesOuvertes(RAISON)) rafraichirPieces(RAISON);
    fermeture = window.setTimeout(fermer, 6000);
    return;
  }
  if (contenuOuvert(RAISON, ["atelier"])) return;   // un autre panneau occupe l'écran : on ne se superpose pas
  if (!piecesOuvertes(RAISON)) ouvrirPieces(RAISON, pieces(), undefined, false, () => ({ nu: true, titre: "", valeur: "", sous: "" }));   // rien au milieu du cylindre : la pièce y est
  else rafraichirPieces(RAISON);
  if (e.stl_b64 && e.stl_b64 !== stlCharge) {
    stlCharge = e.stl_b64;
    chargerStl(e.stl_b64, (i, vol) => { choix = { i, vol }; rafraichirPieces(RAISON); });
  }
  if (e.plein_ecran) pleinEcran(true);
}
