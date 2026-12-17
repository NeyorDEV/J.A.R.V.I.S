/**
 * Cylindre holographique de JARVIS (canvas 2D), inspiré d'une borne holographique.
 *
 * États (CylindreState du backend) :
 *   idle      → disque posé au sol, anneaux au repos
 *   listening → le cylindre se dresse, vide ; colonnes de pixels lentes qui montent du socle
 *   thinking  → la sélection parcourt les fiches (modules), ralentit et se verrouille sur la bonne
 *   speaking  → la fiche trouvée sort du cylindre et s'affiche à gauche ; ondes douces au sol
 *   searching → le cylindre s'étire en écran panoramique
 *
 * Même interface que l'ancien affichage (setState, setVolume, setMicLevel…) : le reste du HUD n'a pas changé.
 */

import { langueActuelle } from "./i18n/i18n";
import { CATEGORIES, DEFAUT, choisir, choisirSous, motReconnu } from "./cylindre_themes";

/** Contenu affiché au milieu du cylindre dressé quand des pièces éclatées sont ouvertes : titre, grande valeur, sous-titre. */
export interface ContenuCylindre { nu?: boolean; titre: string; valeur: string; sous: string }
export type CylindreState = "idle" | "listening" | "thinking" | "speaking" | "searching";

export interface Cylindre {
  setState(s: CylindreState): void;
  setVolume(v: number): void;
  /** Niveau du micro (0 à 1) envoyé par le backend : onde du panneau « entrée audio ». */
  setMicLevel(niveau: number): void;
  setTheme(t: string): void;
  /** Dernière phrase prononcée ou saisie : sert à choisir la fiche « trouvée ». */
  noteText(t: string): void;
  /** Catégorie (et sous-catégorie) réellement exécutées, annoncées par le backend : la roue s'arrête dessus. */
  setModule(categorie: string, sous?: string | null): void;
  /** Ouvre le cylindre en écran tant qu'au moins une « raison » est active ; l'écran prend la taille de l'élément (panneau) donné. */
  setOuvert(raison: string, ouvert: boolean, element?: HTMLElement, centre?: boolean): void;
  /** Joue la recherche de la fiche (défilement, arrêt sur le thème de `texte`, envol à gauche) puis rend la main : l'appelant ouvre ensuite l'écran. */
  chercher(texte?: string, module?: [categorie: string, sous: string | null]): Promise<void>;
  /** La prochaine recherche (dans les 2 s) est sautée : l'utilisateur vient de choisir lui-même dans la roue, l'écran s'ouvre directement. */
  sauterProchaineRecherche(): void;
  /** Écran presque entièrement ouvert (les widgets attendent ce moment pour apparaître). */
  ecranOuvert(): boolean;
  /** Mode courant du cylindre : "veille", "ecoute", "reflexion", "parole" ou "ouvert" (le menu en roue ne s'ouvre qu'en veille). */
  modeActuel(): string;
  /** Dresse le cylindre (vide) pour le menu en roue ; il se referme dès que la voix ou un panneau reprend le cylindre. */
  setMenu(actif: boolean): void;
  /** Hauteur visée du cylindre en mode menu (0 à 1) : l'écran de chargement l'utilise pour faire monter une bande. */
  setMenuHauteur(h: number): void;
  /** Hauteur du cylindre, de 0 (disque de veille) à 1 (dressé). */
  cylindreOuvert(): number;
  /** Position (pixels écran) où poser un élément pour qu'il occupe l'écran du cylindre. */
  emplacement(element: HTMLElement): { left: number; top: number };
  /** Rectangle (pixels écran) de l'écran ouvert du cylindre : point de départ des vues qui s'étendent en grand. */
  rectEcran(): { left: number; top: number; width: number; height: number };
  /** Position (pixels écran) du sol du cylindre, d'où sortent les panneaux posés sur ses côtés : y du sol et x de l'axe. */
  sol(): { x: number; y: number };
  /** Géométrie du cylindre en pixels écran (axe, sol, haut, rayon, largeur et hauteur du canvas) : sert à placer les panneaux éclatés autour de lui. */
  geometrie(): { cx: number; solY: number; haut: number; rayon: number; echelle: number; largeur: number; hauteur: number };
  /** Efface (ou rend) la fiche du module, le grand radar et les panneaux latéraux du cylindre (entrée audio, analyse des flux) : les pièces éclatées occupent la même zone et portent déjà l'information. */
  masquerFiche(actif: boolean): void;
  /** Affiche (ou retire avec null) un contenu au milieu du cylindre : il se dresse, vide sinon, pour le porter. Peut être rappelé à chaque image pour le mettre à jour. */
  setContenu(c: ContenuCylindre | null): void;
  /** Mode économe : "auto" (30 images/s quand la fenêtre n'est pas active), "1" (toujours, résolution réduite), "0" (jamais). */
  setEco(mode: string): void;
  /** Un souvenir vient d'être retrouvé : `n` éclats (3 au plus) se détachent du fond, filent vers le cylindre et s'y fondent. */
  souvenir(n?: number): void;
  destroy(): void;
}

type Item = [string, string];
type Mode = "veille" | "ecoute" | "reflexion" | "parole" | "ouvert" | "menu";
interface Cible { h: number; cards: number; panels: number; open: number; spec: number; fast: number; voice: number }
interface Colonne { r: number; th: number; sp: number; ph: number; w: number }

const W = 900, CX = 450, BY = 452, TAU = Math.PI * 2, RX = 108, HF = 345, TOP0 = BY - HF, NL = 130, PLX = 44;
const TIERS = [1.06, 0.94, 0.82, 0.7, 0.58, 0.44, 0.3];
// Rotation de teinte appliquée au canvas pour les styles du cylindre (le style « cyan » est la teinte d'origine)
export const TEINTES: Record<string, number> = { cyan: 0, default: 0, emerald: -50, amber: -165, red: -200, gold: -150, anneaux: 70 };

const hash = (n: number): number => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };
const GLYPHES = "01#/<>%$";
/** Texte qui « se décode » : les lettres se posent de gauche à droite (p de 0 à 1), les autres défilent en caractères de code. */
const decoder = (txt: string, p: number, t: number): string => {
  let s = "";
  for (let i = 0; i < txt.length; i++) s += p * (txt.length + 3) > i + 2 || txt[i] === " " ? txt[i] : GLYPHES[(Math.floor(t * 18) + i * 3) % GLYPHES.length];
  return s;
};
const cl = (v: number, a: number, b: number): number => (v < a ? a : v > b ? b : v);
const sm = (v: number): number => { v = cl(v, 0, 1); return v * v * (3 - 2 * v); };
const lp = (a: number, b: number, k: number): number => a + (b - a) * k;
const A = (c: string, a: number): string => `rgba(${c},${a})`;
const sansAccent = (s: string): string => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

const CIBLES: Record<Mode, Cible> = {
  veille: { h: 0, cards: 0, panels: 0, open: 0, spec: 0, fast: 0, voice: 0 },
  ecoute: { h: 1, cards: 0, panels: 1, open: 0, spec: 1, fast: 0, voice: 0 },
  reflexion: { h: 1, cards: 1, panels: 1, open: 0, spec: 0, fast: 1, voice: 0 },
  parole: { h: 1, cards: 1, panels: 1, open: 0, spec: 0, fast: 0, voice: 1 },
  ouvert: { h: 1, cards: 0, panels: 0, open: 1, spec: 0, fast: 0, voice: 0.6 },
  menu: { h: 1, cards: 0, panels: 0, open: 0, spec: 0, fast: 0, voice: 0 },   // cylindre dressé, vide : les cartes du menu (hud/menu_roue.ts) s'y posent
};
const MODE_DE_ETAT: Record<CylindreState, Mode> = { idle: "veille", listening: "ecoute", thinking: "reflexion", speaking: "parole", searching: "ouvert" };

export function createCylindre(canvas: HTMLCanvasElement): Cylindre {
  const g = canvas.getContext("2d") as CanvasRenderingContext2D;
  const dots: number[][] = [];
  const colonnes: Colonne[] = [];
  for (let i = 0; i < 420; i++) dots.push([(i / 420) * TAU, hash(i) - 0.5, hash(i + 9) * 1.6 + 0.5, hash(i + 3) * TAU]);
  for (let i = 0; i < 72; i++) colonnes.push({ r: Math.sqrt(hash(i * 3.7)) * 0.9, th: hash(i * 8.3) * TAU, sp: 0.1 + 0.17 * hash(i * 2.1), ph: hash(i * 6.1) * TAU, w: 2.5 + hash(i) * 3.5 });

  const P = { h: 0, cards: 0, panels: 0, open: 0, spec: 0, fast: 0, voice: 0, info: 0 };
  let mode: Mode = "veille";
  let cible: Cible = CIBLES.veille;
  let tSeq = 0;             // début de la séquence « recherche de la fiche » (s) : continue de réflexion à parole
  let tempoVeille: ReturnType<typeof setTimeout> | null = null;
  let ecoMode = "auto";   // mode économe (voir Cylindre.setEco)
  let dernierRendu = 0, tPrec = 0, dtF = 1;   // dtF : durée de l'image en « images à 60 Hz » (lissages indépendants de la cadence)
  const perf = { ms: 0, fps: 0, n: 0, t0: 0, pRoue: 0, niveau: 0, cat: "", sous: "" };   // coût du dessin, lu par la surimpression et par les bancs de mesure
  (window as unknown as { __cylindrePerf?: typeof perf }).__cylindrePerf = perf;
  let surimpression: HTMLElement | null = null;
  let rechercheForcee = false;  // recherche jouée à la demande (widget) : l'état du backend ne la coupe pas
  let cibleCat = DEFAUT, cibleSous = 0;  // catégorie et sous-catégorie trouvées pour la phrase en cours
  let volume = 0;
  let micNiveau = 0, micCible = 0, tMic = 0;   // niveau du micro lissé, dernier niveau reçu et son instant

  // Recherche : les catégories forment un anneau de colonnes de NLIG cartes autour de l'axe du cylindre (3 colonnes pour 21 catégories).
  // Chercher = faire tourner l'anneau (au moins un tour, toujours dans le même sens, à VITESSE rad/s en moyenne, vitesse relevée sur la
  // vidéo de référence) jusqu'à amener de face la colonne de la catégorie trouvée ; les autres colonnes passent de profil puis de dos,
  // vues à travers (texte en miroir). La catégorie trouvée s'étend ensuite comme un menu déroulant : ses sous-catégories apparaissent
  // dessous, décalées et plus étroites, en pivotant l'une après l'autre ; le reste de la liste est repoussé ; le sélecteur saute de l'une à
  // l'autre et s'arrête sur la bonne. Tant que le backend n'a pas annoncé le module réellement exécuté (setModule), l'anneau dérive
  // lentement ; à la confirmation (ou après ATTENTE s) il part vers sa cible depuis sa position du moment : un changement de cible ne le
  // fait donc jamais sauter. La cible provisoire est celle devinée d'après les mots de la phrase.
  const NLIG = 8;                                 // cartes par colonne
  const NCOL = Math.ceil(CATEGORIES.length / NLIG);
  const PAS_COL = TAU / NCOL;
  const ATTENTE = 0.45, DERIVE = 1.6, PAUSE = 0.3, VITESSE = 5.6;   // s ; rad/s (dérive) ; s ; rad/s (vitesse moyenne de l'anneau ; 4,4 sur la vidéo de référence, relevée à 5,6 le 17/11/2026 : « pas assez vite »)
  const SOUS_MAX = 6, DELAI_SOUS = 0.09, DUREE_SOUS = 0.38, SAUT = 0.09;   // sous-catégories visibles ; décalage et durée de leur apparition ; durée d'un saut du sélecteur (s)
  interface Phase { t0: number; p0: number; dist: number; duree: number; visee: number }
  let confirme = false;   // le backend a annoncé le module de la commande en cours
  let derniereTexte = "";
  let sequenceJouee = false;   // la recherche de la commande en cours a déjà été jouée (voir appliquer)
  let r1: Phase | null = null;   // plan de rotation de l'anneau
  let rhoCourant = 0, rho0Seq = 0;   // angle de l'anneau au repos, puis au début de la recherche
  const angleCol = (col: number): number => -col * PAS_COL;   // angle d'anneau qui amène la colonne `col` de face
  const planifier = (p0: number, col: number, t0: number, minDist: number): Phase => {
    // chemin le plus court : jamais plus d'un demi-tour (minDist ne sert plus qu'à imposer un mouvement visible minimal, dans le même sens)
    let dist = ((((angleCol(col) - p0 + Math.PI) % TAU) + TAU) % TAU) - Math.PI;
    if (Math.abs(dist) < minDist) dist = (dist < 0 ? -1 : 1) * minDist;
    return { t0, p0, dist, duree: Math.max(0.65, dist / VITESSE), visee: col };
  };
  const position = (ph: Phase, tt: number): number => ph.p0 + ph.dist * sm((tt - ph.t0) / ph.duree);
  const fenetreSous = (): { n: number; nVis: number; debut: number; tp: number } => {
    const n = CATEGORIES[cibleCat].sous.length, nVis = Math.min(SOUS_MAX, n), debut = cl(cibleSous - 2, 0, n - nVis);
    return { n, nVis, debut, tp: cibleSous - debut };
  };
  /** Durée estimée de la recherche complète (sans le vol de la fiche), quand la cible est connue d'emblée. */
  function sequence(): { T: number } {
    const { nVis, tp } = fenetreSous(), ph = planifier(rhoCourant, Math.floor(cibleCat / NLIG), 0, 0);
    return { T: 0.12 + ph.duree + PAUSE + 0.1 + (nVis - 1) * DELAI_SOUS + DUREE_SOUS + (tp + 1) * SAUT + PAUSE };
  }
  let menuActif = false;   // menu en roue ouvert (voir Cylindre.setMenu)
  let derniereBrute = "";  // dernière phrase telle que prononcée (accents conservés), citée dans la fiche du module
  let contenuCyl: ContenuCylindre | null = null, contenuA = 0;   // contenu central du cylindre (pièces éclatées) et son apparition douce
  const fragments: { t0: number; d: number; x0: number; y0: number; rot: number }[] = [];   // éclats de souvenir en vol (voir Cylindre.souvenir)
  let ficheMasquee = 0, ficheCible = 0;   // masquage doux de la fiche du module et du radar (pièces éclatées ouvertes)
  let tDossier = 0, tFinRecherche = 0;   // apparition de la fiche du module et fin de la recherche (contenu affiché), en secondes
  let etatBackend: CylindreState = "idle";
  interface RectEcran { left: number; right: number; top: number; bottom: number; width: number; height: number }
  const raisonsOuvert = new Map<string, { el: HTMLElement | null; centre: boolean; rect?: RectEcran }>();
  // Un élément « centré » se pose dans l'écran du cylindre : centré sur sa colonne, bas de l'écran au-dessus du socle
  const emplacementCentre = (el: HTMLElement): { left: number; top: number } => {
    const basPx = origY + (BY - 62) * echelle;
    return { left: Math.round(largeur / 2 - el.offsetWidth / 2), top: Math.round(Math.max(34, basPx - el.offsetHeight)) };
  };
  let echelle = 1, origX = 0, origY = 0;  // passage de l'écran (pixels) au repère du cylindre, mis à jour à chaque image
  const ecran = { demi: W * 0.46, top: BY - HF, bas: BY - 62, dx: 0 };  // taille lissée de l'écran ouvert ; dx : décalage de son centre par rapport à l'axe du cylindre
  let raf = 0;
  let largeur = 0, hauteur = 0, dpr = 1;

  const ell = (cx: number, cy: number, rx: number, ry: number, a0 = 0, a1 = TAU): void => {
    g.beginPath(); g.ellipse(cx, cy, Math.max(rx, 0.1), Math.max(ry, 0.1), 0, a0, a1);
  };

  function rings(cy: number, rx0: number, ry0: number, a: number, t: number, dir: number, ouv: number): void {
    // dir > 0 : anneau du haut (les cercles intérieurs descendent en escalier) ; dir < 0 : socle (ils montent en escalier)
    const f = 1 - ouv * 0.1, st = dir * 2.4 * (1 - ouv), wh = Math.abs(st), rim = 15 * (1 - ouv * 0.5), RR = rx0 * TIERS[0] * f, RY = ry0 * TIERS[0] * f;
    for (let i = 0; i < TIERS.length - 1; i++) {
      const m = TIERS[i] * f, m2 = TIERS[i + 1] * f, o1 = i * st, o2 = (i + 1) * st;
      g.beginPath();
      g.moveTo(CX + rx0 * m, cy + o1); g.ellipse(CX, cy + o1, rx0 * m, ry0 * m, 0, 0, TAU);
      g.moveTo(CX + rx0 * m2, cy + o2); g.ellipse(CX, cy + o2, rx0 * m2, ry0 * m2, 0, 0, TAU);
      g.fillStyle = A(i === 0 ? "40,120,255" : i % 2 ? "30,100,255" : "15,60,225", a * (i === 0 ? 0.2 : 0.16 + 0.05 * (i % 2)));
      g.fill("evenodd");
    }
    // Marches : chaque cercle intérieur a sa paroi (moitié arrière vue d'en haut, moitié avant vue du socle)
    const [p0, p1] = dir > 0 ? [Math.PI, TAU] : [0, Math.PI];
    for (let i = 1; i < TIERS.length; i++) {
      const rxw = rx0 * TIERS[i] * f, ryw = ry0 * TIERS[i] * f, y = cy + i * st;
      const pg = g.createLinearGradient(0, y - ryw, 0, y + wh + ryw);
      pg.addColorStop(0, A("70,160,255", 0.42 * a)); pg.addColorStop(1, A("20,70,230", 0.1 * a));
      g.beginPath(); g.ellipse(CX, y, rxw, ryw, 0, p0, p1, false); g.ellipse(CX, y + wh, rxw, ryw, 0, p1, p0, true); g.closePath();
      g.fillStyle = pg; g.fill();
      g.lineWidth = 0.5;
      for (let k = 0; k <= 26; k++) {
        const an = p0 + ((p1 - p0) * k) / 26, x = CX + rxw * Math.cos(an), yy = y + ryw * Math.sin(an);
        g.strokeStyle = A("150,215,255", a * 0.22); g.beginPath(); g.moveTo(x, yy); g.lineTo(x, yy + wh); g.stroke();
      }
      g.strokeStyle = A("60,150,255", 0.55 * a); g.beginPath(); g.ellipse(CX, y + wh, rxw, ryw, 0, p0, p1, false); g.stroke();
    }
    g.shadowColor = "#2a7bff"; g.shadowBlur = 14;
    const wg = g.createLinearGradient(0, cy - rim, 0, cy + RY);
    wg.addColorStop(0, A("70,160,255", 0.42 * a)); wg.addColorStop(1, A("25,80,235", 0.12 * a));
    g.beginPath(); g.ellipse(CX, cy - rim, RR, RY, 0, 0, Math.PI, false); g.lineTo(CX - RR, cy); g.ellipse(CX, cy, RR, RY, 0, Math.PI, 0, true); g.closePath();
    g.fillStyle = wg; g.fill();
    g.lineWidth = 1;
    for (let j = 0; j <= 70; j++) {
      const an = (j / 70) * Math.PI, x = CX + RR * Math.cos(an), s = Math.sin(an);
      g.strokeStyle = A("150,215,255", a * (0.12 + 0.3 * s));
      g.beginPath(); g.moveTo(x, cy - rim + RY * s); g.lineTo(x, cy + RY * s); g.stroke();
    }
    for (let l = 0; l < 6; l++) {
      const oy = (-rim * l) / 5;
      for (let idx = 0; idx < dots.length; idx++) {
        if ((idx + l * 5) % 3) continue;
        const d = dots[idx], an = d[0] + t * 0.04, sn = Math.sin(an), jj = d[1] * 9, front = sn > 0 ? 1 : 0.35;
        g.fillStyle = A("165,222,255", a * front * (0.22 + 0.3 * Math.sin(t * 3 + d[3] + l) * 0.5 + 0.25) * (1 - l * 0.08));
        g.fillRect(CX + (RR + jj) * Math.cos(an), cy + oy + (RY + jj * 0.3) * sn, d[2], d[2]);
      }
    }
    g.lineWidth = 1.6; g.strokeStyle = A("90,170,255", a * 0.7); ell(CX, cy, RR, RY); g.stroke();
    g.lineWidth = 2.6; g.strokeStyle = A("225,248,255", a); ell(CX, cy - rim, RR, RY); g.stroke();
    TIERS.forEach((m0, i) => {
      if (i === 0) return;
      const m = m0 * f;
      g.lineWidth = i % 2 ? 1.2 : 1.7; g.strokeStyle = A(i % 2 ? "0,229,255" : "110,190,255", a * (0.98 - i * 0.06));
      ell(CX, cy + i * st, rx0 * m, ry0 * m); g.stroke();
    });
    g.lineWidth = 3; g.strokeStyle = A("240,252,255", a);
    const s0 = t * 1.1 * (1 + P.fast * 2); ell(CX, cy - rim, RR, RY, s0, s0 + 0.9); g.stroke();
    g.shadowBlur = 0;
  }

  const icones = CATEGORIES.map((cat) => new Path2D(cat.icone));
  function icone(i: number, cx: number, cy: number, taille: number, couleur: string, epaisseur = 1.5): void {
    g.save(); g.translate(cx - taille / 2, cy - taille / 2); g.scale(taille / 24, taille / 24);
    g.lineWidth = epaisseur; g.lineCap = "round"; g.lineJoin = "round"; g.strokeStyle = couleur; g.stroke(icones[i]);
    g.restore();
  }

  const ls = (px: number): void => { (g as unknown as { letterSpacing: string }).letterSpacing = `${px}px`; };

  function card(cx: number, cy: number, w: number, h: number, it: Item, gi: number, sel: boolean, a: number, glow?: number): void {
    const x = cx - w / 2, c = 6;
    g.save(); g.globalAlpha = a;
    g.beginPath(); g.moveTo(x + c, cy); g.lineTo(x + w, cy); g.lineTo(x + w, cy + h - c); g.lineTo(x + w - c, cy + h); g.lineTo(x, cy + h); g.lineTo(x, cy + c); g.closePath();
    const fg = g.createLinearGradient(x, 0, x + w, 0);
    fg.addColorStop(0, sel ? "rgba(26,100,255,.72)" : "rgba(10,40,150,.5)"); fg.addColorStop(1, sel ? "rgba(8,46,190,.55)" : "rgba(4,18,80,.34)");
    g.fillStyle = fg; g.fill();
    g.strokeStyle = sel ? "#d8f8ff" : "rgba(70,165,255,.8)"; g.lineWidth = sel ? 1.1 : 0.7; g.shadowColor = "#00e5ff"; g.shadowBlur = sel ? (glow ?? 16) : 4; g.stroke(); g.shadowBlur = 0;
    g.strokeStyle = sel ? "#fff" : "rgba(130,215,255,.95)"; g.lineWidth = 1; g.beginPath(); g.moveTo(x + c, cy); g.lineTo(x + w * 0.55, cy); g.stroke();
    icone(gi, x + 18, cy + h / 2, 16, sel ? "#ffffff" : "#bfeaff", 1.5);
    ls(1); g.fillStyle = "#fff"; g.font = `600 ${sel ? 10.5 : 9.5}px Orbitron,Consolas,monospace`; g.textBaseline = "middle"; g.textAlign = "left"; g.fillText(it[0], x + 36, cy + h * 0.36);
    ls(0.6); g.fillStyle = "rgba(130,225,255,.9)"; g.font = "5.5px Consolas,monospace"; g.fillText(it[1], x + 36, cy + h * 0.74); ls(0);
    g.fillStyle = "rgba(0,229,255,.9)"; g.fillRect(x + w - 4, cy + 4, 1.2, h - 8);
    for (let k = 0; k < 3; k++) g.fillRect(x + w - 12 + k * 2.6, cy + h / 2 - 2, 1.2, 4);
    g.restore();
  }

  /** Fiche du module trouvé, à gauche de l'écran : emblème animé, titre qui se décode, phrase et mot reconnus, sous-catégories (le curseur se
   *  pose sur la retenue), rang parmi les catégories, durée de la recherche et étapes ; un trait la relie à l'écran. `tt` : secondes depuis son
   *  apparition ; `finX`, `yT` : point de l'écran où le trait aboutit ; `ok` : roue, fiche, écran, contenu. */
  function dossier(x0: number, y0: number, tt: number, t: number, finX: number, yT: number, ok: boolean[]): void {
    const cat = CATEGORIES[cibleCat], sous = cat.sous[cibleSous], ap = (d: number, l: number): number => sm((tt - d) / l);
    const base = g.globalAlpha;   // transparence d'ensemble (fiche qui s'efface sous un écran très large)
    const txt = (s: string, x: number, y: number, police: string, col: string, esp: number, al: CanvasTextAlign = "left"): void => {
      g.font = police; g.fillStyle = col; g.textBaseline = "middle"; g.textAlign = al; ls(esp); g.fillText(s, x, y); ls(0);
    };
    // Emblème : halo, anneaux qui tournent, repères, icône de la catégorie
    const ix = x0 + 24, iy = y0 + 26, e = ap(0, 0.8);
    const arc = (r: number, a0: number, a1: number, col: string, lw: number, glow: number): void => {
      g.strokeStyle = col; g.lineWidth = lw; g.shadowColor = "#00e5ff"; g.shadowBlur = glow; g.beginPath(); g.arc(ix, iy, r, a0, a1); g.stroke(); g.shadowBlur = 0;
    };
    g.save(); g.translate(0, (1 - e) * 16); g.globalAlpha = base * e;
    const halo = g.createRadialGradient(ix, iy, 3, ix, iy, 36); halo.addColorStop(0, "rgba(0,229,255,.3)"); halo.addColorStop(1, "rgba(0,229,255,0)");
    g.fillStyle = halo; g.beginPath(); g.arc(ix, iy, 36, 0, TAU); g.fill();
    arc(18, 0, TAU, A("70,165,255", 0.3), 1, 0);
    arc(18, t * 1.6, t * 1.6 + 1.8, "#e8fbff", 1.8, 8); arc(18, -t * 1.1 + 2, -t * 1.1 + 3, A("0,229,255", 0.95), 1.8, 6);
    arc(24, t * 0.7, t * 0.7 + 0.8, A("120,215,255", 0.8), 1, 3); arc(24, t * 0.7 + 3.3, t * 0.7 + 4.1, A("120,215,255", 0.8), 1, 3);
    for (let k = 0; k < 4; k++) {
      const a = (k * Math.PI) / 2 + t * 0.3; g.strokeStyle = "#d8f8ff"; g.lineWidth = 1;
      g.beginPath(); g.moveTo(ix + Math.cos(a) * 28, iy + Math.sin(a) * 28); g.lineTo(ix + Math.cos(a) * 33, iy + Math.sin(a) * 33); g.stroke();
    }
    icone(cibleCat, ix, iy, 20, "#fff", 1.6);
    g.restore();
    // Titre et sous-titre qui se décodent
    const taille = Math.min(18, Math.floor(150 / (cat.nom.length * 0.95)));
    g.save(); g.globalAlpha = base * ap(0.15, 0.3); g.shadowColor = "#00e5ff"; g.shadowBlur = 10;
    txt(decoder(cat.nom, ap(0.15, 0.9), t), x0 + 50, y0 + 17, `700 ${taille}px Orbitron,Consolas,monospace`, "#fff", 2); g.restore();
    g.save(); g.globalAlpha = base * ap(0.45, 0.3);
    txt(decoder(sous.nom.toUpperCase(), ap(0.45, 0.9), t), x0 + 52, y0 + 38, "7.5px Consolas,monospace", A("140,230,255", 1), 2); g.restore();
    // Trait jusqu'à l'écran, avec une impulsion qui le parcourt
    const lx = x0 + 50, ly = y0 + 27;
    if (finX - lx > 90) {
      const xm = Math.max(lx + 100, finX - 40), pts = [[lx, ly], [xm, ly], [xm + 20, yT], [finX, yT]];
      const seg = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1])), L = seg.reduce((s, v) => s + v, 0), u = ap(0.5, 0.8);
      const pointA = (d: number): [number, number] => {
        let acc = 0;
        for (let i = 0; i < seg.length; i++) { if (acc + seg[i] >= d) { const k = (d - acc) / seg[i]; return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k]; } acc += seg[i]; }
        return [pts[pts.length - 1][0], pts[pts.length - 1][1]];
      };
      if (u > 0) {
        const lg = g.createLinearGradient(lx, 0, finX, 0); lg.addColorStop(0, "rgba(232,251,255,1)"); lg.addColorStop(1, "rgba(0,229,255,.55)");
        g.save(); g.strokeStyle = lg; g.lineWidth = 1.2; g.shadowColor = "#00e5ff"; g.shadowBlur = 6; g.beginPath(); g.moveTo(lx, ly);
        let acc = 0; const lim = L * u;
        for (let i = 0; i < seg.length; i++) {
          if (acc + seg[i] <= lim) { g.lineTo(pts[i + 1][0], pts[i + 1][1]); acc += seg[i]; }
          else { const p = pointA(lim); g.lineTo(p[0], p[1]); break; }
        }
        g.stroke(); g.restore();
        if (u >= 1) {
          g.save(); g.fillStyle = "#e8fbff"; g.shadowColor = "#00e5ff"; g.shadowBlur = 8; g.beginPath(); g.arc(finX, yT, 2.6 + Math.sin(t * 5) * 0.7, 0, TAU); g.fill();
          const p = pointA(((t * 0.55) % 1) * L); g.fillStyle = "#39ff14"; g.shadowColor = "#39ff14"; g.beginPath(); g.arc(p[0], p[1], 1.8, 0, TAU); g.fill(); g.restore();
        }
      }
    }
    // Phrase prononcée (tapée lettre à lettre) et mot reconnu
    const phrase = derniereBrute.trim(), mot = phrase ? motReconnu(cibleCat, derniereTexte) : null, qa = ap(1.0, 0.6);
    if (phrase && qa > 0) {
      const q = `« ${phrase.length > 28 ? phrase.slice(0, 27) + "…" : phrase} »`;
      g.save(); g.globalAlpha = base * qa;
      txt(q.slice(0, Math.max(1, Math.ceil(q.length * qa))), x0 + 2, y0 + 62, "8.5px Consolas,monospace", A("200,235,255", 0.9), 0.4);
      if (mot) {
        const lib = `MOT CLÉ · ${mot}`; g.font = "7px Consolas,monospace"; ls(0.8); const w = g.measureText(lib).width + 10; ls(0);
        g.strokeStyle = A("0,229,255", 0.9); g.lineWidth = 0.8; g.strokeRect(x0 + 2, y0 + 72, w, 12);
        txt(lib, x0 + 7, y0 + 78.5, "7px Consolas,monospace", A("160,235,255", 1), 0.8);
      }
      g.restore();
    }
    // Sous-catégories de la catégorie : le curseur parcourt la liste puis se pose sur la retenue
    const { nVis, debut, tp } = fenetreSous(), uc = ap(1.4, 1.6), cur = (nVis - 1) * (1 - uc) + tp * uc, yl = y0 + 104;
    for (let i = 0; i < nVis; i++) {
      const a = ap(1.2 + i * 0.12, 0.4), actif = uc >= 1 && i === tp, proche = uc < 1 && Math.abs(i - cur) < 0.6, y = yl + i * 14;
      g.save(); g.globalAlpha = base * a;
      if (actif) { g.fillStyle = A("0,229,255", 0.16); g.fillRect(x0 - 4, y - 6, 188, 12); g.fillStyle = "#e8fbff"; g.fillRect(x0 - 4, y - 6, 2, 12); }
      else if (proche) { g.fillStyle = A("120,215,255", 0.22); g.fillRect(x0 - 4, y - 6, 188, 12); }
      txt(cat.sous[debut + i].nom.toUpperCase(), x0 + 6, y, actif ? "700 7.5px Orbitron,Consolas,monospace" : "500 7px Orbitron,Consolas,monospace", actif ? "#fff" : A("140,205,240", 0.65), 1);
      if (actif) txt("RETENU", x0 + 180, y, "600 6px Orbitron,Consolas,monospace", "#9dff8a", 1, "right");
      g.restore();
    }
    // Rang de la catégorie et durée de la recherche
    const yr = yl + nVis * 14 + 14, ra = ap(1.3, 0.5), fin = tFinRecherche > 0, duree = Math.max(0, (fin ? tFinRecherche : maintenant()) - tSeq);
    g.save(); g.globalAlpha = base * ra;
    txt("RANG", x0 + 2, yr, "600 6.5px Orbitron,Consolas,monospace", A("130,225,255", 0.75), 1.5);
    txt(`${String(cibleCat + 1).padStart(2, "0")} / ${CATEGORIES.length}`, x0 + 2, yr + 15, "700 14px Orbitron,Consolas,monospace", "#fff", 2);
    txt("RECHERCHE", x0 + 110, yr, "600 6.5px Orbitron,Consolas,monospace", A("130,225,255", 0.75), 1.5);
    txt(`${duree.toFixed(2).replace(".", ",")} s`, x0 + 110, yr + 15, "700 12px Orbitron,Consolas,monospace", fin ? "#9dff8a" : "#fff", 1.5);
    for (let k = 0; k < CATEGORIES.length; k++) {
      const on = k === cibleCat;
      g.fillStyle = on ? "#39ff14" : A("70,165,255", 0.35); g.shadowColor = "#39ff14"; g.shadowBlur = on ? 6 + 3 * Math.sin(t * 6) : 0;
      g.fillRect(x0 + 2 + k * 8.4, yr + 28, 5, 4); g.shadowBlur = 0;
    }
    g.restore();
    // Étapes : roue, fiche, écran, contenu
    const ys = yr + 48, sa = ap(1.4, 0.5);
    g.save(); g.globalAlpha = base * sa;
    ["ROUE", "FICHE", "ÉCRAN", "CONTENU"].forEach((n, i) => {
      const fait = ok[i], enCours = !fait && (i === 0 || ok[i - 1]), px = x0 + 2 + i * 56;
      g.fillStyle = fait ? "#39ff14" : A("70,165,255", enCours ? 0.5 + 0.4 * Math.sin(t * 12) : 0.18); g.shadowColor = "#39ff14"; g.shadowBlur = fait ? 5 : 0;
      g.fillRect(px, ys, 48, 3); g.shadowBlur = 0;
      txt(n, px, ys + 11, "600 6px Orbitron,Consolas,monospace", fait ? A("160,255,140", 0.95) : A("130,200,240", 0.55), 1);
    });
    const pret = ok[3];
    txt(pret ? "PRÊT" : "SYNC", x0 + 2 + 4 * 56 - 4, ys + 1.5, "700 7.5px Orbitron,Consolas,monospace", pret ? "#39ff14" : "#e8fbff", 1.5);
    g.restore();
  }

  /** Carte en bande arrondie qui épouse le cylindre : angle `th` du centre (0 = de face), demi-ouverture `demi`, rayon `R`, profondeur
   *  d'ellipse `dep`. De face elle est lue normalement ; de profil elle se comprime ; de dos (vue à travers) elle est plus sombre et son
   *  texte est en miroir. `sel` (0 à 1) : mise en évidence. */
  interface OptsBande { demi: number; R: number; dep: number; titre: string; sous: string; gi: number; sel: number; fs?: number }
  const textures = new Map<string, HTMLCanvasElement>();
  function textureCarte(o: OptsBande): HTMLCanvasElement {
    const cle = `${langueActuelle()}|${o.gi}|${o.titre}|${o.sous}|${Math.round(o.demi * 100)}|${o.sel > 0.5 ? 1 : 0}|${o.fs ?? 0}`, dej = textures.get(cle);
    if (dej) return dej;
    const k = 3, wl = Math.max(40, Math.round(2 * o.demi * o.R)), hl = 28, cv = document.createElement("canvas");
    cv.width = wl * k; cv.height = hl * k;
    const x = cv.getContext("2d") as CanvasRenderingContext2D;
    x.scale(k, k);
    x.save(); x.translate(11 - 6, hl / 2 - hl * 0.29); x.scale((hl * 0.58) / 24, (hl * 0.58) / 24);
    x.lineWidth = 1.4 / ((hl * 0.58) / 24); x.lineCap = "round"; x.lineJoin = "round"; x.strokeStyle = o.sel > 0.5 ? "#ffffff" : "#bfeaff"; x.stroke(icones[o.gi]); x.restore();
    const lsx = x as unknown as { letterSpacing: string };
    lsx.letterSpacing = "1px"; x.fillStyle = "#fff"; x.font = `600 ${o.fs ?? 9.5}px Orbitron,Consolas,monospace`; x.textBaseline = "middle"; x.textAlign = "left"; x.fillText(o.titre, 24, hl / 2 - hl * 0.12);
    lsx.letterSpacing = "0.6px"; x.fillStyle = "rgba(130,225,255,.9)"; x.font = "5.5px Consolas,monospace"; x.fillText(o.sous, 24, hl / 2 + hl * 0.28);
    textures.set(cle, cv);
    return cv;
  }
  function bande(th: number, y: number, h: number, a: number, o: OptsBande): void {
    const c = Math.cos(th), avant = c >= 0, N = 14, phiL = th - o.demi;
    const al = a * (avant ? 0.4 + 0.6 * Math.pow(c, 0.55) : 0.5);
    if (al < 0.012) return;
    const pt = (phi: number): [number, number] => [CX + o.R * Math.sin(phi), o.dep * (Math.cos(phi) - c)];
    const haut: [number, number][] = [], bas: [number, number][] = [];
    for (let j = 0; j <= N; j++) { const [x, dy] = pt(phiL + (j / N) * 2 * o.demi); haut.push([x, y + dy]); bas.push([x, y + h + dy]); }
    const cc = 5, xa = Math.min(haut[0][0], haut[N][0]), xb = Math.max(haut[0][0], haut[N][0]);
    g.save(); g.globalAlpha = al;
    g.beginPath(); g.moveTo(haut[0][0], haut[0][1] + cc); g.lineTo(haut[0][0] + (haut[1][0] > haut[0][0] ? 3 : -3), haut[0][1]);
    for (let j = 1; j <= N; j++) g.lineTo(haut[j][0], haut[j][1]);
    g.lineTo(bas[N][0], bas[N][1] - cc); g.lineTo(bas[N][0] - (bas[N][0] > bas[N - 1][0] ? 3 : -3), bas[N][1]);
    for (let j = N - 1; j >= 0; j--) g.lineTo(bas[j][0], bas[j][1]);
    g.closePath();
    const s = o.sel, fg = g.createLinearGradient(xa, 0, Math.max(xb, xa + 1), 0);
    if (avant) {
      fg.addColorStop(0, `rgba(${10 + 16 * s},${40 + 60 * s},${150 + 105 * s},${0.5 + 0.28 * s})`); fg.addColorStop(1, `rgba(${4 + 4 * s},${18 + 28 * s},${80 + 110 * s},${0.34 + 0.26 * s})`);
    } else { fg.addColorStop(0, "rgba(8,26,100,.7)"); fg.addColorStop(1, "rgba(4,14,66,.55)"); }
    g.fillStyle = fg; g.fill();
    g.strokeStyle = avant ? `rgba(${70 + 146 * s},${165 + 83 * s},255,${0.8 + 0.2 * s})` : "rgba(60,140,255,.55)"; g.lineWidth = 0.7 + 0.5 * s;
    if (s > 0.5) { g.shadowColor = "#00e5ff"; g.shadowBlur = 14 * s; }
    g.stroke(); g.shadowBlur = 0;
    if (avant) {
      g.strokeStyle = s > 0.5 ? "#fff" : "rgba(130,215,255,.95)"; g.lineWidth = 1;
      g.beginPath(); g.moveTo(haut[0][0] + 4, haut[0][1]); for (let j = 1; j <= Math.floor(N * 0.55); j++) g.lineTo(haut[j][0], haut[j][1]); g.stroke();
      g.strokeStyle = "rgba(0,229,255,.9)"; g.lineWidth = 1.2; g.beginPath(); g.moveTo(haut[N][0] - 3, haut[N][1] + 5); g.lineTo(bas[N][0] - 3, bas[N][1] - 6); g.stroke();
    }
    // texte et icône : dessinés une fois sur une texture, puis plaqués sur la carte tranche par tranche selon l'angle de chaque tranche
    // (ils épousent la courbure, se compriment vers le bord) ; invisibles dès que la tranche passe derrière : le dos de la carte est vide
    if (h > 12) {
      const tx = textureCarte(o), M = Math.max(10, Math.round((o.demi * 2 * o.R) / 2.2)), hSrc = tx.height;
      g.save(); g.globalAlpha = a;
      for (let j = 0; j < M; j++) {
        const p0 = phiL + (j / M) * 2 * o.demi, p1 = phiL + ((j + 1) / M) * 2 * o.demi, pm = (p0 + p1) / 2, cm = Math.cos(pm);
        if (cm <= 0.03) continue;
        g.globalAlpha = a * sm((cm - 0.03) / 0.4) * (0.55 + 0.45 * cm);
        const x0 = CX + o.R * Math.sin(p0), x1 = CX + o.R * Math.sin(p1);
        g.drawImage(tx, (j / M) * tx.width, 0, tx.width / M, hSrc, Math.min(x0, x1), y + o.dep * (cm - c), Math.abs(x1 - x0) + 0.6, h);
      }
      g.restore();
    }
    g.restore();
  }

  /** Cadre d'un panneau latéral : seulement un repère blanc en angle et un repère discret en bas (plus de boîte). */
  function fr(x: number, y: number, _w: number, h: number, a: number, _tab = true): void {
    // Style casque d'Iron Man (comme les widgets, css/21_flottant.css) : pas de boîte, un repère blanc en angle et un repère discret en bas
    g.save(); g.shadowColor = "#00e5ff"; g.shadowBlur = 6; g.strokeStyle = A("255,255,255", 0.95 * a); g.lineWidth = 1.6;
    g.beginPath(); g.moveTo(x, y + 10); g.lineTo(x, y); g.lineTo(x + 10, y); g.stroke(); g.restore();
    g.strokeStyle = A("47,230,255", 0.35 * a); g.lineWidth = 0.6; g.beginPath(); g.moveTo(x, y + h - 8); g.lineTo(x, y + h); g.lineTo(x + 8, y + h); g.stroke();
  }

  function titre(x: number, y: number, w: number, txt: string, a: number): void {
    ls(2.2); g.font = "500 6.5px Orbitron,Consolas,monospace"; g.fillStyle = A("47,230,255", 0.95 * a); g.textBaseline = "top"; g.textAlign = "left"; g.fillText(txt, x + 14, y + 7); ls(0);
    g.strokeStyle = A("47,230,255", 0.45 * a); g.lineWidth = 0.5; g.beginPath(); g.moveTo(x + 14, y + 19); g.lineTo(x + w - 10, y + 19); g.stroke();
    g.strokeStyle = A("47,230,255", 0.6 * a); g.beginPath();
    for (let k = 0, xx = x + 14; xx < x + w - 10; k++, xx += 8) { g.moveTo(xx, y + 19); g.lineTo(xx, y + (k % 5 === 0 ? 24 : 21.5)); }
    g.stroke();
  }

  function cadre(x: number, y: number, w: number, h: number, a: number, txt?: string): void {
    g.strokeStyle = A("200,245,255", 0.85 * a); g.lineWidth = 0.9; g.beginPath(); g.moveTo(x, y + 4); g.lineTo(x, y); g.lineTo(x + 4, y); g.moveTo(x + w, y + h - 4); g.lineTo(x + w, y + h); g.lineTo(x + w - 4, y + h); g.stroke();
    if (txt) { ls(0.8); g.font = "4.5px Consolas,monospace"; g.fillStyle = A("110,200,255", 0.7 * a); g.textBaseline = "top"; g.textAlign = "left"; g.fillText(txt, x + 2, y - 6); ls(0); }
  }

  function matrix(x: number, y: number, c: number, r: number, s: number, t: number, col: string, a: number): void {
    for (let i = 0; i < c; i++) for (let j = 0; j < r; j++) {
      if (hash(i * 13 + j * 7 + Math.floor(t * 2.2 + i * 0.3)) > 0.45) { g.fillStyle = A(col, a * (0.5 + hash(i + j * 3) * 0.5)); g.fillRect(x + i * s, y + j * s, s - 1.2, s - 1.2); }
    }
  }

  function radar(cx: number, cy: number, r: number, a: number, t: number): void {
    g.lineWidth = 0.5;
    [1, 0.88, 0.74, 0.58, 0.4].forEach((m, i) => { g.strokeStyle = A("90,180,255", (0.55 - i * 0.07) * a); g.beginPath(); g.arc(cx, cy, r * m, 0, TAU); g.stroke(); });
    g.strokeStyle = A("150,215,255", 0.6 * a);
    for (let i = 0; i < 72; i++) { const an = (i / 72) * TAU, l = i % 6 === 0 ? 3.2 : 1.6; g.beginPath(); g.moveTo(cx + Math.cos(an) * r, cy + Math.sin(an) * r); g.lineTo(cx + Math.cos(an) * (r + l), cy + Math.sin(an) * (r + l)); g.stroke(); }
    g.beginPath(); g.moveTo(cx - r * 1.1, cy); g.lineTo(cx + r * 1.1, cy); g.moveTo(cx, cy - r * 1.1); g.lineTo(cx, cy + r * 1.1); g.strokeStyle = A("90,180,255", 0.3 * a); g.stroke();
    g.lineWidth = 2.6;
    ([["255,205,50", 0.2, 1.3, 0.8], ["70,235,130", 1.5, 3.0, 0.8], ["0,215,255", 3.2, 4.8, 0.8], ["255,120,40", 5.0, 5.9, 0.8], ["0,215,255", 0.4, 2.2, 0.58], ["255,205,50", 2.6, 4.2, 0.58], ["70,235,130", 4.5, 5.8, 0.58]] as [string, number, number, number][]).forEach((q, i) => {
      const rot = t * (i % 2 ? -0.35 : 0.45); g.strokeStyle = A(q[0], 0.95 * a); g.beginPath(); g.arc(cx, cy, r * q[3], q[1] + rot, q[2] + rot); g.stroke();
    });
    const sw = t * 1.3, wedge = g.createConicGradient ? g.createConicGradient(sw - 0.9, cx, cy) : null;
    if (wedge) { wedge.addColorStop(0, "rgba(0,229,255,0)"); wedge.addColorStop(0.14, A("0,229,255", 0.28 * a)); wedge.addColorStop(0.15, "rgba(0,229,255,0)"); g.fillStyle = wedge; g.beginPath(); g.arc(cx, cy, r * 0.9, 0, TAU); g.fill(); }
    g.lineWidth = 0.8; g.strokeStyle = A("200,245,255", 0.9 * a); g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx + Math.cos(sw) * r * 0.9, cy + Math.sin(sw) * r * 0.9); g.stroke();
  }

  function barres(x: number, y: number, w: number, h: number, n: number, t: number, a: number): void {
    const bw = w / n;
    for (let i = 0; i < n; i++) {
      const v = 0.25 + 0.7 * hash(i * 5 + Math.floor(t * 0.8 + i * 0.2)), bh = h * v;
      g.fillStyle = A("0,229,255", 0.16 * a); g.fillRect(x + i * bw + 1, y + h - bh, bw - 2, bh);
      g.strokeStyle = A("0,229,255", 0.75 * a); g.lineWidth = 0.5;
      for (let yy = y + h - bh; yy < y + h; yy += 2.4) { g.beginPath(); g.moveTo(x + i * bw + 1, yy); g.lineTo(x + (i + 1) * bw - 1, yy); g.stroke(); }
    }
  }

  function flux(x: number, y: number, w: number, h: number, t: number, a: number): void {
    g.lineWidth = 0.6;
    for (let i = 0; i < 8; i++) {
      const y1 = y + (i / 7) * h, y2 = y + h * (0.5 + 0.35 * Math.sin(i * 1.7 + t * 0.4));
      g.strokeStyle = A("0,229,255", (0.35 + 0.4 * hash(i)) * a); g.beginPath(); g.moveTo(x, y1); g.bezierCurveTo(x + w * 0.5, y1, x + w * 0.5, y2, x + w, y2); g.stroke();
      g.fillStyle = A("150,230,255", 0.9 * a); g.fillRect(x - 1, y1 - 1, 2, 2); g.fillRect(x + w - 1, y2 - 1, 2, 2);
    }
  }

  function nuage(x: number, y: number, w: number, h: number, t: number, a: number): void {
    for (let i = 0; i < 80; i++) {
      const px = x + hash(i * 2.3) * w + Math.sin(t * 0.3 + i) * 1.2, py = y + hash(i * 4.1 + 7) * h + Math.cos(t * 0.25 + i * 1.3) * 1.2;
      g.fillStyle = A(i % 9 === 0 ? "255,205,50" : "120,215,255", (0.4 + 0.5 * hash(i)) * a); g.fillRect(px, py, 1.1, 1.1);
    }
  }

  /** Apparition et disparition d'un panneau, comme dans la vidéo de référence : il sort du sol (une barre lumineuse monte, se déplie et
   *  se met de face) et, à la disparition, se met de profil, s'aplatit et s'enfonce dans le sol en une barre qui s'éteint. `v` : 0 = dans
   *  le sol, 1 = posé. */
  function sol(cx: number, cy: number, v: number, dessiner: () => void): void {
    if (v < 0.02) return;
    const s = 1 - sm(v), fy = BY + 14;
    if (s <= 0.002) { dessiner(); return; }
    g.save(); g.translate(cx, cy + (fy - cy) * s * 0.92); g.scale(1 - 0.93 * s, 1 - 0.5 * s); g.translate(-cx, -cy); dessiner(); g.restore();
    const b = Math.sin(Math.PI * s);
    if (b > 0.05) {
      g.save(); g.globalAlpha = 0.9 * b; g.fillStyle = "#cfeeff"; g.shadowColor = "#00e5ff"; g.shadowBlur = 14;
      g.fillRect(cx - 1.5, fy - 12 - 30 * (1 - s), 3, 12 + 30 * (1 - s)); g.restore();
      g.save(); g.globalAlpha = 0.5 * b; g.strokeStyle = "#8fe0ff"; g.lineWidth = 1.2; ell(cx, fy, 8 + 46 * s, 2 + 9 * s); g.stroke(); g.restore();
    }
  }

  // ── Colonnes d'écoute : deux groupes sans cadres de part et d'autre du cylindre, tenus par un arc qui l'épouse et reliés à lui ──
  function entete(x: number, y: number, w: number, txt: string, droite: boolean, a: number): void {
    const trait = g.createLinearGradient(x, 0, x + w, 0);
    trait.addColorStop(droite ? 0 : 1, "rgba(235,248,255,.95)"); trait.addColorStop(droite ? 0.35 : 0.65, "rgba(47,230,255,.55)"); trait.addColorStop(droite ? 1 : 0, "rgba(47,230,255,0)");
    g.fillStyle = trait; g.fillRect(x, y + 11, w, 0.8);
    ls(2.4); g.font = "500 7px Orbitron,Consolas,monospace"; g.fillStyle = A("120,235,255", a); g.textBaseline = "top"; g.textAlign = droite ? "left" : "right"; g.fillText(txt, droite ? x : x + w, y); ls(0);
  }

  function legende(x: number, y: number, txt: string, a: number): void {
    ls(1.2); g.font = "4.5px Orbitron,Consolas,monospace"; g.fillStyle = A("110,200,255", 0.75 * a); g.textBaseline = "top"; g.textAlign = "left"; g.fillText(txt, x, y); ls(0);
  }

  /** Arc d'une colonne (cote -1 : gauche, 1 : droite) et trait d'énergie : à gauche il va vers le cylindre, à droite il en sort. */
  function epine(cote: number, a: number, t: number): void {
    const x = (cote < 0 ? 292 : 608) - cote * 6, bord = CX + cote * RX;
    g.shadowColor = "#00e5ff"; g.shadowBlur = 7; g.strokeStyle = A("120,225,255", 0.8 * a); g.lineWidth = 1.1;
    g.beginPath(); g.moveTo(x + cote * 10, 135); g.quadraticCurveTo(x - cote * 12, 245, x + cote * 10, 358); g.stroke(); g.shadowBlur = 0;
    for (const [y, dx] of [[135, 10], [245, -1], [358, 10]]) { g.fillStyle = A("235,248,255", a); g.beginPath(); g.arc(x + cote * dx, y, 1.8, 0, TAU); g.fill(); }
    const depart = x - cote;
    g.strokeStyle = A("47,230,255", 0.45 * a); g.lineWidth = 0.7; g.beginPath(); g.moveTo(depart, 245); g.lineTo(bord, 245); g.stroke();
    const u = (t * 0.5 + (cote < 0 ? 0 : 0.5)) % 1, px = cote < 0 ? depart + (bord - depart) * u : bord + (depart - bord) * u;
    g.fillStyle = A("235,248,255", a); g.fillRect(px - 3, 244.2, 6, 1.6);
  }

  function audioPanel(a: number, t: number): void {
    if (a < 0.02) return;
    const x = 88, niveau = cl(micNiveau + volume, 0, 1), amp = 2 + 8 * P.spec + 26 * niveau;
    g.save(); g.globalAlpha = a;
    epine(-1, a, t);
    entete(x - 8, 135, 199, "ENTRÉE AUDIO · MICRO", false, a);
    g.shadowColor = "#00e5ff"; g.shadowBlur = 5; g.strokeStyle = A("0,229,255", a); g.lineWidth = 1; g.beginPath();
    for (let k = 0; k <= 183; k += 1.5) { const u = k / 183, y = 196 + Math.sin(u * 38 + t * 9) * Math.sin(u * 9 - t * 3) * amp * Math.sin(u * Math.PI); if (k) g.lineTo(x + k, y); else g.moveTo(x, y); }
    g.stroke(); g.shadowBlur = 0;
    for (let i = 0; i < 46; i++) {
      const lv = cl(0.08 + (0.1 + 0.9 * niveau) * hash(i * 3 + Math.floor(t * 8)), 0, 1);
      g.fillStyle = A(lv > 0.82 ? "255,120,40" : lv > 0.62 ? "255,210,40" : "0,229,255", a * 0.9); g.fillRect(x + i * 4, 262 - lv * 30, 2.2, lv * 30);
    }
    const rcx = x + 30, rcy = 310;
    g.lineWidth = 0.5; g.strokeStyle = A("90,180,255", 0.55 * a); g.beginPath(); g.arc(rcx, rcy, 22, 0, TAU); g.stroke(); g.beginPath(); g.arc(rcx, rcy, 16, 0, TAU); g.stroke();
    g.lineWidth = 2.4; g.strokeStyle = A("0,229,255", a * 0.95); g.beginPath(); g.arc(rcx, rcy, 19, -1.5708, -1.5708 + TAU * (0.04 + 0.96 * niveau)); g.stroke();
    g.font = "600 8px Orbitron,Consolas,monospace"; g.fillStyle = A("200,240,255", a); g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(`${Math.round(niveau * 100)}`, rcx, rcy); g.textAlign = "left";
    matrix(x + 70, 297, 22, 5, 5, t + 5, "80,255,200", a);
    legende(x + 70, 325, "SIGNAL", a);
    g.restore();
  }

  let infoCle = "", infoDepuis = 0;
  /** Nom qui se décode : les glyphes se figent de gauche à droite pendant ~0,9 s après chaque nouveau module. */
  function decode(txt: string, t: number): string {
    const p = cl((t - infoDepuis) / 0.9, 0, 1);
    if (p >= 1) return txt;
    const G = "01#/<>%$";
    return [...txt].map((c, i) => (p * (txt.length + 3) > i + 2 || c === " " ? c : G[(Math.floor(t * 18) + i * 3) % G.length])).join("");
  }

  function infoPanel(a: number, t: number): void {
    if (a < 0.02) return;
    const cle = `${cibleCat}/${cibleSous}`;
    if (cle !== infoCle) { infoCle = cle; infoDepuis = t; }
    const lx = PLX, ly = TOP0 + 34, it: Item = [CATEGORIES[cibleCat].nom, CATEGORIES[cibleCat].sous[cibleSous].nom.toUpperCase()];
    g.save(); fr(lx, ly, 215, 215, a); titre(lx, ly, 215, "MODULE · TROUVÉ", a); g.globalAlpha = a;
    const px = lx + 16, py = ly + 30;
    g.fillStyle = A("30,100,255", 0.14); g.fillRect(px, py, 78, 54); cadre(px, py, 78, 54, a);
    icone(cibleCat, px + 39, py + 27, 34, "#e4f8ff", 1.2);
    for (let i = 0; i < 4; i++) { g.fillStyle = A("0,229,255", 0.8 * a); g.fillRect(px + 88, py + 4 + i * 8, 22 + hash(i + cibleCat) * 50, 1.4); }
    ls(2); g.save(); g.shadowColor = "#00e5ff"; g.shadowBlur = 10; g.fillStyle = "#fff"; g.font = `600 ${it[0].length > 7 ? 15 : 20}px Orbitron,Consolas,monospace`; g.textBaseline = "top"; g.textAlign = "left"; g.fillText(decode(it[0], t), px, ly + 93); g.restore(); ls(0);
    g.strokeStyle = A("80,170,255", 0.45 * a); g.lineWidth = 0.5; g.beginPath(); g.moveTo(px, ly + 120); g.lineTo(lx + 150, ly + 120); g.stroke();
    const lignes: [string, string][] = [["MODULE", it[0]], ["SOURCE", it[1]], ["TRAITEMENT", "JARVIS"], ["ÉTAT", "ACTIF"]];
    lignes.forEach((l, k) => {
      const y = ly + 128 + k * 14; ls(0.8); g.font = "6px Consolas,monospace"; g.fillStyle = A("110,190,240", 0.85 * a); g.fillText(l[0], px, y); g.font = "600 7.5px Consolas,monospace"; g.fillStyle = A("200,240,255", a); g.fillText(l[1].slice(0, 22), px + 54, y); ls(0);
      g.strokeStyle = A("80,170,255", 0.18 * a); g.lineWidth = 0.5; g.beginPath(); g.moveTo(px, y + 9); g.lineTo(lx + 150, y + 9); g.stroke();
    });
    g.fillStyle = A("0,229,255", 0.9 * a); g.fillRect(lx + 168, ly + 30, 1.6, 150);
    g.save(); g.translate(lx + 182, ly + 105); g.rotate(1.5708); ls(2); g.fillStyle = "#7ff0e0"; g.font = "600 7px Orbitron,Consolas,monospace"; g.textAlign = "center"; g.fillText("TROUVÉ", 0, 0); ls(0); g.restore();
    g.strokeStyle = A("0,229,255", 0.4 * a); g.lineWidth = 0.5; g.strokeRect(px, ly + 190, 134, 5); g.fillStyle = A("0,229,255", 0.5 + 0.35 * Math.sin(t * 3)); g.fillRect(px + 1, ly + 191, 132 * (0.55 + 0.4 * Math.sin(t * 0.7) * 0.5), 3);
    g.restore();
  }

  function rightPanels(a: number, t: number): void {
    if (a < 0.02) return;
    const x = 620;
    g.save(); g.globalAlpha = a;
    epine(1, a, t);
    entete(x, 135, 262, "ANALYSE DES FLUX · SYSTÈME", true, a);
    radar(x + 38, 192, 32, a, t);
    for (let i = 0; i < 9; i++) { g.fillStyle = A("0,229,255", 0.85 * a); g.fillRect(x + 90, 164 + i * 6.2, 14 + hash(i + Math.floor(t * 1.4)) * 52, 1.4); g.fillRect(x + 166, 164 + i * 6.2, 6 + hash(i * 3 + Math.floor(t * 1.1)) * 40, 1.4); }
    g.font = "4.5px Consolas,monospace"; g.fillStyle = A("120,205,255", 0.75 * a); g.textBaseline = "top"; g.textAlign = "left"; ls(0.5);
    for (let i = 0; i < 4; i++) g.fillText(`0x${Math.floor(hash(i + Math.floor(t * 0.7)) * 65535).toString(16).toUpperCase().padStart(4, "0")}`, x + 222, 164 + i * 12); ls(0);
    matrix(x, 238, 10, 7, 5, t, "80,255,200", a); barres(x + 68, 238, 54, 34, 11, t, a); flux(x + 140, 240, 56, 30, t, a); nuage(x + 212, 238, 50, 34, t, a);
    [["MATRICE", 0], ["CHARGE", 68], ["FLUX", 140], ["NUAGE", 212]].forEach(([nom, dx]) => legende(x + (dx as number), 277, nom as string, a));
    entete(x, 297, 262, "MODULE DE DONNÉES", true, a);
    matrix(x, 318, 12, 7, 5, t + 3, "120,255,90", a);
    for (let c = 0; c < 6; c++) for (let i = 0; i < 6; i++) { g.fillStyle = A("0,229,255", 0.7 * a); g.fillRect(x + 76 + c * 20, 320 + i * 6, 4 + hash(c * 7 + i + Math.floor(t * 0.9)) * 12, 1.4); }
    matrix(x + 202, 318, 12, 7, 5, t + 8, "0,229,255", a);
    g.restore();
  }

  function chev(x: number, dir: number, t: number): void {
    g.save(); g.shadowColor = "#00e5ff"; g.shadowBlur = 8;
    for (let i = 0; i < 7; i++) {
      const al = 0.25 + 0.75 * Math.max(0, Math.sin(t * 5 - i * 0.7 * dir)); g.strokeStyle = A("0,200,255", al); g.lineWidth = 1.3;
      const px = x + dir * i * 9; g.beginPath(); g.moveTo(px, 28); g.lineTo(px + dir * 6, 35); g.lineTo(px, 42); g.stroke();
    }
    g.restore();
  }

  function colonnesDePixels(top: number, fa: number, t: number, rxS: number, ryS: number): void {
    const hh = BY - top, mic = 0.6 + 0.2 * Math.sin(t * 0.5) * Math.sin(t * 0.31 + 1), rot = t * 0.035;
    const L = colonnes.map((c) => ({ c, s: Math.sin(c.th + rot) })).sort((a, b) => a.s - b.s);
    L.forEach((o) => {
      const c = o.c, x = CX + rxS * c.r * Math.cos(c.th + rot), yb = BY + ryS * c.r * o.s, dp = 0.55 + 0.45 * (o.s * 0.5 + 0.5);
      const lv = (0.1 + 0.5 * (0.5 + 0.5 * Math.sin(t * c.sp + c.ph))) * P.spec * mic, bh = lv * hh * 0.72 * (0.7 + 0.3 * dp), n = Math.floor(bh / 3.6), w = c.w * dp;
      if (n < 2) return;
      const gl = g.createRadialGradient(x, yb, 1, x, yb, w * 4); gl.addColorStop(0, A("90,190,255", 0.35 * fa * P.spec * dp)); gl.addColorStop(1, "rgba(90,190,255,0)");
      g.fillStyle = gl; g.fillRect(x - w * 4, yb - w * 2, w * 8, w * 4);
      for (let k = 0; k < n; k++) {
        const kk = k / n, fl = hash(c.ph * 100 + k * 3 + Math.floor(t * 1.2 + c.th * 3)) > 0.32 ? 1 : 0.22;
        g.fillStyle = A(k > n * 0.88 ? "235,250,255" : "110,205,255", fa * P.spec * (1 - kk) * 0.85 * fl * dp); g.fillRect(x - w / 2, yb - k * 3.6, w, 2.3);
      }
    });
  }

  function dessiner(t: number): void {
    const tE = t - tSeq;
    const luxe = ecoMode === "0" || (ecoMode === "auto" && document.hasFocus());   // matière du cylindre (reflet, halo, particules) : coupée en mode économe
    dtF = tPrec ? cl((t - tPrec) * 60, 0.5, 8) : 1; tPrec = t;
    const ki = (x: number): number => 1 - Math.pow(1 - x, dtF);
    const rt: Record<keyof Cible, number> = { h: 0.04, cards: 0.07, panels: 0.06, open: 0.03, spec: 0.06, fast: 0.1, voice: 0.1 };
    (Object.keys(rt) as (keyof Cible)[]).forEach((k) => { P[k] += (cible[k] - P[k]) * ki(rt[k]); });
    // Taille de l'écran : celle des panneaux affichés, plus une marge (le cylindre ne doit pas faire le double du widget)
    if (mode === "ouvert") {
      // L'emplacement d'un widget est mesuré une fois (tant que sa taille ne bouge pas) ; s'il est déplacé à la main, l'écran s'étend vers lui
      // en gardant la colonne du cylindre (le socle, lui, reste au centre)
      const rects = [...raisonsOuvert.values()].filter((r) => r.el !== null).map((rr) => {
        const el = rr.el as HTMLElement, w = el.offsetWidth, h = el.offsetHeight;
        let r: RectEcran;
        if (rr.rect && rr.rect.width === w && rr.rect.height === h) r = rr.rect;
        else {
          if (!rr.centre) { const b = el.getBoundingClientRect(); r = { left: b.left, right: b.right, top: b.top, bottom: b.bottom, width: b.width, height: b.height }; }
          else { const p = emplacementCentre(el); r = { left: p.left, right: p.left + w, top: p.top, bottom: p.top + h, width: w, height: h }; }
          if (r.width > 0 && r.height > 0 && P.open > 0.93) rr.rect = r;
        }
        // style.left vide : le widget n'est pas encore posé dans l'écran (ouverture), sa position par défaut ne compte pas
        if (rr.centre && el.style.left !== "" && r.width > 0) {
          const gl = el.offsetLeft, gt = el.offsetTop;   // position de mise en page : insensible aux animations d'apparition
          const left = Math.min(r.left, gl), right = Math.max(r.right, gl + w), top = Math.min(r.top, gt), bottom = Math.max(r.bottom, gt + h);
          return { left, right, top, bottom, width: right - left, height: bottom - top };
        }
        return r;
      }).filter((r) => r.width > 0 && r.height > 0);
      if (rects.length) {
        const gauche = Math.min(...rects.map((r) => r.left)), droite = Math.max(...rects.map((r) => r.right));
        const haut = Math.min(...rects.map((r) => r.top)), bas = Math.max(...rects.map((r) => r.bottom));
        const cDemi = cl(((droite - gauche) / 2 + 16) / echelle, RX * 1.2, (largeur / 2 - 8) / echelle);
        const cDx = cl(((gauche + droite) / 2 - largeur / 2) / echelle, -((largeur / 2 - 8) / echelle - cDemi), (largeur / 2 - 8) / echelle - cDemi);   // décalé vers le widget
        const cTop = Math.max((haut - 15 - origY) / echelle, (16 - origY) / echelle), cBas = (bas + 15 - origY) / echelle;
        ecran.demi += (cDemi - ecran.demi) * ki(0.14); ecran.dx += (cDx - ecran.dx) * ki(0.14); ecran.top += (cTop - ecran.top) * ki(0.14); ecran.bas += (cBas - ecran.bas) * ki(0.14);
      }
    }
    // L'ouverture ne commence qu'une fois le cylindre dressé (s'il était en veille, il monte d'abord)
    const h = P.h * HF, e = sm(P.open) * cl((P.h - 0.8) / 0.2, 0, 1);
    const dxE = ecran.dx * sm(e / 0.55);   // décalage de l'écran, progressif avec son ouverture
    const ry0 = RX * 0.22, rxS = RX + (ecran.demi - RX) * sm(e / 0.55), ryS = ry0 * (1 - sm(e / 0.55)) + 2.2 * sm(e / 0.55), top = BY - h + (ecran.top - (BY - h)) * sm(e / 0.55), bas = BY + (ecran.bas - BY) * sm((e - 0.3) / 0.7);
    const ch = 28, gap = (HF - 2 * ry0 - 46 - ch) / (NLIG - 1), cardsA = cl(1 - P.open * 3, 0, 1), y0 = top + ry0 + 22;
    // Avancement de la recherche (voir planifier) : rotation de l'anneau, puis menu déroulant des sous-catégories
    let niveau = 0, locked1 = 0, locked2 = 0, rho = rhoCourant, expand = 0, tDeroule = Infinity, tVol = Infinity, saut = -1;
    const colCible = Math.floor(cibleCat / NLIG), fen = fenetreSous();
    if (mode === "reflexion" || mode === "parole") {
      if (!r1 && (confirme || tE >= ATTENTE)) r1 = planifier(rho0Seq + DERIVE * tE, colCible, tE, 0);
      if (r1 && r1.visee !== colCible) r1 = planifier(position(r1, tE), colCible, tE, 0);
      niveau = 1;
      if (!r1) rho = rho0Seq + DERIVE * tE;
      else {
        const a1 = r1.t0 + r1.duree, a2 = a1 + PAUSE;
        rho = position(r1, tE);
        if (tE >= a1) { rhoCourant = position(r1, a1); locked1 = cl((tE - a1) / 0.25, 0, 1); }
        if (tE >= a2) {
          niveau = 2; tDeroule = a2; expand = sm((tE - a2) / 0.35);
          const a3 = a2 + 0.1 + (fen.nVis - 1) * DELAI_SOUS + DUREE_SOUS, a4 = a3 + (fen.tp + 1) * SAUT;
          if (tE >= a3) saut = Math.min(fen.tp, Math.floor((tE - a3) / SAUT));
          if (tE >= a4) locked2 = cl((tE - a4) / 0.25, 0, 1);
          tVol = a4 + PAUSE;
        }
      }
    } else if (P.voice > 0.5 && P.cards > 0.2) { niveau = 2; rho = angleCol(colCible); locked1 = 1; locked2 = 1; expand = 1; tDeroule = -10; saut = fen.tp; }
    // Géométrie de la colonne de face : la catégorie trouvée est remontée vers le haut, ses sous-catégories s'insèrent dessous
    const rs = cibleCat - colCible * NLIG, defil = Math.max(0, rs - 1) * gap * expand;
    const yCat = (r: number): number => y0 + r * gap - defil + (r > rs ? expand * fen.nVis * gap : 0);
    const ySous = (i: number): number => y0 + rs * gap - defil + (i + 1) * gap * expand;
    const flyU = mode === "reflexion" || mode === "parole" ? cl((tE - tVol) / 0.7, 0, 1) : 0;
    perf.pRoue = rho; perf.niveau = niveau; perf.cat = CATEGORIES[cibleCat].nom; perf.sous = CATEGORIES[cibleCat].sous[cibleSous].nom;   // lus par les bancs de mesure
    P.info += ((flyU >= 1 ? 1 : 0) - P.info) * ki(0.14);
    if (performance.now() - tMic > 600) micCible = 0;   // plus de nouvelles du backend : le niveau retombe
    micNiveau += (micCible - micNiveau) * ki(0.25);

    const bg = g.createRadialGradient(CX, BY, 10, CX, BY - 100, 520); bg.addColorStop(0, "rgba(20,60,200,.35)"); bg.addColorStop(0.5, "rgba(5,12,60,.18)"); bg.addColorStop(1, "rgba(0,0,10,0)");
    g.fillStyle = bg; g.fillRect(-80, -180, 1060, 1060);  // zone du dégradé seulement (le reste est transparent : le remplir coûtait ~25 % du dessin à haute résolution)
    chev(34, 1, t); chev(W - 34, -1, t);
    g.save(); g.translate(CX, BY); g.scale(1, ry0 / RX);
    const gd = g.createRadialGradient(0, 0, RX * 0.2, 0, 0, RX * 2.4); gd.addColorStop(0, "rgba(40,110,255,.5)"); gd.addColorStop(1, "rgba(40,110,255,0)");
    g.fillStyle = gd; g.beginPath(); g.arc(0, 0, RX * 2.4, 0, TAU); g.fill(); g.restore();
    [1.3, 1.6, 2, 2.4, 2.9, 3.4].forEach((m, i) => {
      g.strokeStyle = i % 2 ? A("120,80,255", 0.35 - i * 0.03) : A("50,130,255", 0.45 - i * 0.04); g.lineWidth = 1; g.setLineDash(i % 2 ? [3, 9] : [40, 16]);
      g.lineDashOffset = -t * (14 + i * 7) * (i % 2 ? -1 : 1) * (1 + P.fast * 2); ell(CX, BY, RX * m, ry0 * m); g.stroke();
    });
    g.setLineDash([]);
    // Reflet au sol : la base et le bas du mur, renversés sous le socle, fondus vers le bas
    if (luxe && P.h > 0.05) {
      const ra = cl(P.h * 1.5, 0, 1), rh = 120;
      g.save(); g.translate(CX, BY + ry0); g.scale(1, rh / (RX * 1.3));
      const rv = g.createRadialGradient(0, 0, 4, 0, 0, RX * 1.3); rv.addColorStop(0, A("70,160,255", 0.32 * ra)); rv.addColorStop(1, "rgba(70,160,255,0)");
      g.fillStyle = rv; g.beginPath(); g.arc(0, 0, RX * 1.3, 0, Math.PI); g.fill(); g.restore();
    }
    if (P.voice > 0.3 && P.open < 0.3) for (let q = 0; q < 2; q++) {
      const u = (t * 0.35 + q / 2) % 1, rr = RX * (1.3 + u * 1.1); g.strokeStyle = A("0,229,255", (1 - u) * 0.22 * P.voice); g.lineWidth = 1.2; ell(CX, BY, rr, (ry0 * rr) / RX); g.stroke();
    }
    const pp = P.panels * (1 - sm(ficheMasquee));   // les pièces éclatées ouvertes occupent la place de ces panneaux latéraux : ils s'effacent
    const vAudio = pp * (1 - P.info), vInfo = P.info * pp;
    sol(PLX + 107, TOP0 + 34 + 107, vAudio, () => audioPanel(vAudio, t));
    sol(PLX + 107, TOP0 + 34 + 107, vInfo, () => infoPanel(vInfo, t));
    sol(CX + RX + 95 + 135, TOP0 + 4 + 120, pp, () => rightPanels(pp, t));

    g.save(); g.translate(dxE, 0);   // l'écran, son marqueur et son balayage suivent le décalage
    if (h > 6 || e > 0.01) {
      const fa = cl(h / 90, 0, 1);
      const bord = Math.min(0.2, 18 / (rxS * 2));
      const gh = g.createLinearGradient(CX - rxS, 0, CX + rxS, 0);
      gh.addColorStop(0, A("40,120,255", 0.38 * fa)); gh.addColorStop(bord, A("25,80,235", 0.12 * fa)); gh.addColorStop(Math.min(0.45, bord * 2.5), A("20,70,230", 0.03 * fa));
      gh.addColorStop(Math.max(0.55, 1 - bord * 2.5), A("20,70,230", 0.03 * fa)); gh.addColorStop(1 - bord, A("25,80,235", 0.12 * fa)); gh.addColorStop(1, A("40,120,255", 0.38 * fa));
      g.fillStyle = gh; g.fillRect(CX - rxS, top, rxS * 2, bas - top);
      const gv = g.createLinearGradient(0, top, 0, bas); gv.addColorStop(0, A("20,60,230", 0)); gv.addColorStop(0.7, A("25,80,255", 0.04 * fa)); gv.addColorStop(1, A("40,120,255", 0.2 * fa));
      g.fillStyle = gv; g.fillRect(CX - rxS, top, rxS * 2, bas - top);
      if (luxe) {
        // Profondeur : le centre du mur s'assombrit (on voit la face arrière), une lueur monte du socle (le halo des bords : ombre des traits)
        const gc = g.createLinearGradient(CX - rxS, 0, CX + rxS, 0);
        gc.addColorStop(0, "rgba(0,0,0,0)"); gc.addColorStop(0.5, `rgba(0,4,20,${0.28 * fa})`); gc.addColorStop(1, "rgba(0,0,0,0)");
        g.fillStyle = gc; g.fillRect(CX - rxS, top, rxS * 2, bas - top);
        const gl = g.createRadialGradient(CX, bas, 4, CX, bas, Math.max(60, (bas - top) * 0.45));
        gl.addColorStop(0, A("40,130,255", 0.3 * fa)); gl.addColorStop(1, "rgba(40,130,255,0)");
        g.save(); g.beginPath(); g.rect(CX - rxS, top, rxS * 2, bas - top); g.clip(); g.fillStyle = gl; g.fillRect(CX - rxS, top, rxS * 2, bas - top); g.restore();
      }
      for (let i = 0; i < NL; i++) {
        const ph = -1.5708 + ((i + 0.5) / NL) * Math.PI, x = CX + rxS * Math.sin(ph), c = Math.cos(ph), ed = Math.pow(Math.abs(Math.sin(ph)), 3.5);
        g.strokeStyle = A("45,120,235", (0.03 + 0.2 * ed) * fa); g.lineWidth = 1; g.setLineDash([1, 3]); g.lineDashOffset = -t * 8; g.beginPath(); g.moveTo(x, top - ryS * c); g.lineTo(x, bas - ryS * c); g.stroke();
        g.strokeStyle = A("90,175,255", (0.05 + 0.55 * ed) * fa); g.lineDashOffset = t * 12; g.setLineDash([1, 2]); g.beginPath(); g.moveTo(x, top + ryS * c); g.lineTo(x, bas + ryS * c); g.stroke(); g.setLineDash([]);
      }
      if (P.spec > 0.02) colonnesDePixels(top, fa, t, rxS * 0.96, ryS * 0.96);
      g.shadowColor = "#2a7bff"; g.shadowBlur = luxe ? 22 : 8; g.lineWidth = 1.8; g.strokeStyle = A("110,200,255", 0.7 * fa);
      g.beginPath(); g.moveTo(CX - rxS, top); g.lineTo(CX - rxS, bas); g.moveTo(CX + rxS, top); g.lineTo(CX + rxS, bas); g.stroke(); g.shadowBlur = 0;
      const sc = [(t * 0.45) % 1, (t * 0.45 + 0.5) % 1]; if (P.fast > 0.3) sc.push((t * 1.8) % 1, (t * 1.8 + 0.4) % 1);
      if (e < 0.5) sc.forEach((u) => { const yy = top + u * (bas - top); const fl2 = luxe ? 0.85 + 0.15 * Math.sin(t * 38 + u * 9) : 1; g.strokeStyle = A("0,229,255", 0.3 * fa * (1 - e * 2) * Math.sin(u * Math.PI) * fl2); g.lineWidth = 1.4; ell(CX, yy, rxS, ryS); g.stroke(); });
      // Anneau de colonnes de cartes en bandes arrondies, qui épousent le cylindre (voir planifier)
      if (niveau > 0 && P.cards > 0.05 && cardsA > 0.01) {
        const base = cl(P.cards / 0.4, 0, 1) * cardsA * cl(h / 200, 0, 1), psi = (1 - cl(P.cards, 0, 1)) * 1.4;
        const R = RX * 0.9, DEP = ry0 * 0.9, hb = ch - 3, clipHaut = top + ry0 * 0.6 + 4, clipBas = BY - ry0 - 12;
        const fondu = (yy: number): number => cl((yy + hb / 2 - clipHaut) / (gap * 0.8), 0, 1) * cl((clipBas - (yy + hb / 2)) / (gap * 0.8), 0, 1);
        const thCol = colCible * PAS_COL + rho + psi, OFFSET_SOUS = 0.3;
        const elements: { z: number; f: () => void }[] = [];
        const retr = sm(flyU), milieu = (clipHaut + clipBas) / 2, ySel = flyU > 0 ? ySous(saut) : 0;
        /** Rétraction à la sélection : tout ce qui est au-dessus se replie vers le haut du cylindre, tout ce qui est dessous vers le bas. */
        const replie = (yy: number, hh: number, enColonne: boolean): [number, number] => {
          if (retr <= 0) return [yy, hh];
          const cible = enColonne ? ySel : milieu, haut = yy + hh / 2 < cible + hh / 2;
          return [lp(yy, haut ? clipHaut : clipBas - 2, retr), hh * (1 - retr)];
        };
        const jit = (i: number): { dth: number; demi: number; dh: number } => ({ dth: (hash(i * 7.3) - 0.5) * 0.3, demi: 0.72 + hash(i * 3.1) * 0.3, dh: 0.82 + hash(i * 5.9) * 0.36 });
        CATEGORIES.forEach((cat, i) => {
          const col = Math.floor(i / NLIG), r = i - col * NLIG, jt = jit(i), th = col * PAS_COL + rho + psi + jt.dth, yy0 = col === colCible ? yCat(r) : y0 + r * gap;
          const sel = col === colCible && r === rs ? locked1 * (1 - 0.45 * expand) : 0;
          const hc = hb * jt.dh, [yy, hh] = replie(yy0 + (hb - hc) / 2, hc, col === colCible);
          const a = base * fondu(yy) * (retr > 0 ? 1 - 0.3 * retr : 1);
          if (a > 0.01) elements.push({ z: Math.cos(th), f: () => bande(th, yy, hh, a, { demi: jt.demi, R, dep: DEP, titre: cat.nom, sous: cat.sous.slice(0, 2).map((k) => k.nom.toUpperCase()).join(" · "), gi: i, sel }) });
        });
        for (let i = 0; i < fen.nVis; i++) {
          const idx = fen.debut + i, p = 1 - Math.pow(1 - cl((tE - tDeroule - 0.1 - i * DELAI_SOUS) / DUREE_SOUS, 0, 1), 3);
          if (p <= 0 || niveau < 2) continue;
          const th = thCol + OFFSET_SOUS - (1 - p) * (Math.PI / 2), yy = ySous(i), choisi = i === saut;
          if (flyU > 0 && choisi) continue;
          const [yr, hr] = replie(yy, hb - 2, true), a = base * fondu(yr) * cl(p * 3, 0, 1) * (retr > 0 ? 1 - 0.3 * retr : 1);
          elements.push({ z: Math.cos(th), f: () => bande(th, yr, hr, a, { demi: 0.7, R, dep: DEP, titre: CATEGORIES[cibleCat].sous[idx].nom.toUpperCase(), sous: CATEGORIES[cibleCat].nom, gi: cibleCat, sel: choisi ? 1 : 0, fs: 8.5 }) });
        }
        g.save(); g.beginPath(); g.rect(CX - RX - 6, clipHaut, 2 * RX + 12, clipBas - clipHaut); g.clip();
        elements.sort((u, v) => u.z - v.z).forEach((el) => el.f());
        g.restore();
        // cadre de sélection : autour de la catégorie trouvée, puis de la sous-catégorie choisie
        const cadreSur = (xc: number, yy: number, w: number, hh: number, aa: number): void => {
          const bx = xc - w / 2 - 5, by = yy - 5, cw = w + 10, chh = hh + 10;
          g.save(); g.globalAlpha = aa; g.strokeStyle = "#fff"; g.lineWidth = 2; g.shadowColor = "#00e5ff"; g.shadowBlur = 10;
          ([[bx, by, 1, 1], [bx + cw, by, -1, 1], [bx, by + chh, 1, -1], [bx + cw, by + chh, -1, -1]] as number[][]).forEach((q) => {
            g.beginPath(); g.moveTo(q[0], q[1] + q[3] * 10); g.lineTo(q[0], q[1]); g.lineTo(q[0] + q[2] * 10, q[1]); g.stroke();
          });
          g.restore();
        };
        if (flyU <= 0) {
          if (niveau === 1 && locked1 > 0) cadreSur(CX + R * Math.sin(jit(cibleCat).dth), yCat(rs), 2 * R * Math.sin(jit(cibleCat).demi), hb * jit(cibleCat).dh, locked1 * base);
          else if (niveau >= 2 && saut >= 0) cadreSur(CX + R * Math.sin(OFFSET_SOUS), ySous(saut), 2 * R * Math.sin(0.7), hb - 2, base * (saut === fen.tp ? 0.5 + 0.5 * locked2 : 1));
        }
      }
    }
    // Fin de la purge : il ne reste qu'un marqueur vert en haut du cylindre, avec un trait et un viseur qui arrivent de la gauche ; une fois
    // le module affiché, une onde lumineuse verte balaie l'écran de haut en bas toutes les 2 s
    const enSeq = mode === "reflexion" || mode === "parole", mk = Math.max(enSeq ? sm((tE - tVol - 0.7) / 0.5) : 0, sm(e / 0.4)) * cl(h / 200, 0, 1) * (1 - sm(ficheMasquee));   // masqué quand des pièces éclatées sont ouvertes
    if (mk > 0.02) {
      const my = top + ry0 + 26, mx = CX + rxS * 0.55;
      g.save(); g.globalAlpha = mk * (1 - sm((e - 0.55) / 0.3)); g.shadowColor = "#39ff14"; g.shadowBlur = 10; g.fillStyle = "#39ff14";
      g.beginPath(); g.moveTo(mx - 6, my - 4); g.lineTo(mx + 6, my - 4); g.lineTo(mx, my + 5); g.closePath(); g.fill(); g.shadowBlur = 0;
      g.strokeStyle = A("180,255,170", 0.8); g.lineWidth = 1;
      const lx = CX - rxS - 30 + 40 * mk, ly = my + 40 * mk;
      g.beginPath(); g.moveTo(CX - rxS - 30, my); g.lineTo(lx, ly); g.stroke();
      g.beginPath(); g.arc(lx, ly, 3 + 9 * sm(mk), 0, TAU); g.stroke(); g.beginPath(); g.moveTo(lx - 4, ly); g.lineTo(lx + 4, ly); g.moveTo(lx, ly - 4); g.lineTo(lx, ly + 4); g.stroke();
      g.restore();
    }
    if (e > 0.5) {
      const u = (t % 2) / 2, sy = top + 8 + u * (bas - top - 16), gb = g.createLinearGradient(0, sy - 9, 0, sy + 9);
      gb.addColorStop(0, "rgba(57,255,20,0)"); gb.addColorStop(0.5, `rgba(120,255,100,${0.3 * sm((e - 0.5) / 0.3)})`); gb.addColorStop(1, "rgba(57,255,20,0)");
      g.fillStyle = gb; g.fillRect(CX - rxS + 6, sy - 9, 2 * rxS - 12, 18);
    }
    g.restore();
    // Module affiché : grand radar à droite et fiche du module à gauche ; chacun sort du sol comme les panneaux
    ficheMasquee += (ficheCible - ficheMasquee) * 0.14;
    const vMod = sm((e - 0.55) / 0.35) * (1 - sm(ficheMasquee));
    // Contenu du module affiché (écran ouvert et widget posé) : dernière étape de la fiche, et fin du compteur de recherche
    const contenuPret = mode === "ouvert" && P.open > 0.93 && [...raisonsOuvert.values()].every((r) => !r.el || r.el.style.visibility !== "hidden");
    if (vMod > 0.02) { if (!tDossier) tDossier = maintenant(); } else tDossier = 0;
    if (contenuPret) { if (!tFinRecherche) tFinRecherche = maintenant(); } else if (mode !== "ouvert") tFinRecherche = 0;
    if (vMod > 0.02) {
      const rcx = CX + RX + 160, rcy = BY - 78;
      sol(rcx, rcy, vMod, () => { g.save(); g.strokeStyle = A("0,229,255", 0.9); g.lineWidth = 1; g.beginPath(); g.arc(rcx, rcy, 66, 0, TAU); g.stroke(); radar(rcx, rcy, 62, 1, t); g.restore(); });
      // Fiche du module à gauche de l'écran, toujours visible ; si l'écran s'élargit jusqu'à elle (widget déplacé), son trait s'arrête dans l'écran
      const fx = PLX, fy = BY - 340;
      sol(fx + 100, fy + 140, vMod, () => dossier(fx, fy, maintenant() - tDossier, t, Math.max(CX + dxE - rxS, fx + 180), top + 40, [true, true, P.open > 0.93, contenuPret]));
    }
    const fl = cl(h / 60, 0, 1), ouvH = sm(e / 0.55);
    if (h > 6 || e > 0.01) { g.save(); g.translate(dxE, 0); rings(top, rxS, ryS, fl, t, 1, ouvH); g.restore(); }
    g.globalAlpha = 1; rings(BY, RX, ry0, 1, t, -1, 0);

    // Particules qui montent dans le cylindre (tous les états, sauf quand l'animation d'affichage a les siennes) et éclats de verre sur les anneaux
    if (luxe && h > HF * 0.5 && !(contenuA > 0.02 && contenuCyl)) {
      const pa = cl((P.h - 0.5) * 2, 0, 1);
      for (let k = 0; k < 34; k++) {
        const ph = (t * (0.05 + 0.05 * hash(k * 3.1)) + hash(k * 7.7)) % 1, an = hash(k * 1.9) * TAU, yy = BY - (BY - top) * ph, px = CX + Math.cos(an) * RX * 0.9, py = yy + Math.sin(an) * ry0 * 0.9;
        const al = 0.65 * Math.sin(Math.PI * ph) * (1 - 0.5 * ph) * pa, ln = 6 + 14 * (1 - ph);
        g.strokeStyle = A("90,210,255", al * 0.35); g.lineWidth = 1; g.beginPath(); g.moveTo(px, py); g.lineTo(px, py + ln); g.stroke();
        g.fillStyle = A("200,245,255", al); g.fillRect(px - 0.9, py - 0.9, 1.8, 1.8);
      }
    }
    if (luxe && h > 20) {
      const gla = cl(h / 90, 0, 1);
      g.save(); g.lineCap = "round"; g.strokeStyle = A("255,255,255", 0.85 * gla); g.shadowColor = "#bfefff"; g.shadowBlur = 8; g.lineWidth = 2;
      for (const [cx2, cy2, rx2, ry2] of [[CX + dxE, top, rxS, ryS], [CX, BY, RX, ry0]] as number[][]) {
        const sh = 0.5 + 0.5 * Math.sin(t * 0.9 + cy2);
        g.beginPath(); g.ellipse(cx2, cy2, rx2, ry2, 0, Math.PI * 1.1, Math.PI * (1.1 + 0.16)); g.stroke();
        g.globalAlpha = 0.5 + 0.5 * sh; g.beginPath(); g.ellipse(cx2, cy2, rx2, ry2, 0, Math.PI * 1.78, Math.PI * 1.86); g.stroke(); g.globalAlpha = 1;
      }
      g.restore();
    }

    // Souvenir retrouvé : un éclat se détache du fond, file vers le cylindre en laissant une traînée, s'y fond (onde et flash à l'arrivée)
    for (let i = fragments.length - 1; i >= 0; i--) {
      const f = fragments[i];
      if (f.t0 < 0) f.t0 = t + f.d;
      const u = (t - f.t0) / 1.8;
      if (u >= 1.4) { fragments.splice(i, 1); continue; }
      if (u < 0) continue;
      const tx = CX + dxE, ty = BY - Math.max(h, 12) * 0.5, cx1 = (f.x0 + tx) / 2, cy1 = Math.min(f.y0, ty) - 70;
      const pos = (p: number): [number, number] => { const q = 1 - p; return [q * q * f.x0 + 2 * q * p * cx1 + p * p * tx, q * q * f.y0 + 2 * q * p * cy1 + p * p * ty]; };
      const p = sm(Math.min(1, u));
      if (u < 1) {
        const [x, y] = pos(p), s = 8 * (1 - 0.55 * p) * Math.min(1, u * 6);
        for (let k = 1; k <= 16; k++) {
          const [px, py] = pos(Math.max(0, p - k * 0.035));
          g.fillStyle = A("120,220,255", 0.6 * (1 - k / 16) * Math.min(1, u * 6)); g.beginPath(); g.arc(px, py, s * 0.5 * (1 - k / 17), 0, TAU); g.fill();
        }
        g.save(); g.translate(x, y); g.rotate(f.rot + u * 5); g.shadowColor = "#00e5ff"; g.shadowBlur = 14; g.fillStyle = "#e8fbff";
        g.beginPath(); g.moveTo(0, -s); g.lineTo(s * 0.62, 0); g.lineTo(0, s); g.lineTo(-s * 0.62, 0); g.closePath(); g.fill(); g.restore();
      } else {
        const v = (u - 1) / 0.4, ff = 1 - v;
        const fg = g.createRadialGradient(tx, ty, 2, tx, ty, 46); fg.addColorStop(0, A("200,245,255", 0.55 * ff)); fg.addColorStop(1, "rgba(60,160,255,0)");
        g.fillStyle = fg; g.beginPath(); g.arc(tx, ty, 46, 0, TAU); g.fill();
        g.strokeStyle = A("160,230,255", 0.7 * ff); g.lineWidth = 1.3; ell(tx, ty, RX * (0.25 + 0.75 * v), Math.max(1, ry0 * (0.25 + 0.75 * v))); g.stroke();
      }
    }

    // Contenu au milieu du cylindre (pièces éclatées ouvertes) : un cadran de graduations qui tourne, le titre, la grande valeur, le sous-titre
    contenuA += ((contenuCyl && !contenuCyl.nu && h > HF * 0.9 && mode !== "ouvert" ? 1 : 0) - contenuA) * 0.12;
    // Animation d'« affichage » (un widget est ouvert : ni veille ni écoute) : un anneau de balayage descend le long du cylindre, un second le suit, et des points montent le long de la paroi
    if (contenuA > 0.02 && contenuCyl) {
      const ca2 = sm(contenuA);
      for (const [dec, al] of [[0, 0.55], [0.5, 0.3]] as [number, number][]) {
        const u = (t * 0.16 + dec) % 1, yy = top + (BY - top) * u, f = Math.sin(Math.PI * u);
        g.save(); g.shadowColor = "#00e5ff"; g.shadowBlur = 10; g.strokeStyle = A("143,224,255", al * f * ca2); g.lineWidth = 1.3; ell(CX, yy, RX * 0.985, ry0 * 0.985); g.stroke(); g.restore();
      }
      for (let k = 0; k < 26; k++) {
        const ph = (t * (0.06 + 0.05 * hash(k * 3.1)) + hash(k * 7.7)) % 1, an = hash(k * 1.9) * TAU, yy = BY - (BY - top) * ph;
        g.fillStyle = A("143,224,255", 0.6 * Math.sin(Math.PI * ph) * ca2); g.fillRect(CX + Math.cos(an) * RX * 0.95 - 0.8, yy + Math.sin(an) * ry0 * 0.95, 1.6, 1.6);
      }
    }
    if (contenuA > 0.02 && contenuCyl) {
      const cy = top + (BY - top) * 0.47, v = contenuCyl, ca = sm(contenuA);
      g.save(); g.translate(CX, cy); g.globalAlpha = ca;
      g.strokeStyle = A("0,229,255", 0.3); g.lineWidth = 1; g.beginPath(); g.arc(0, 0, 66, 0, TAU); g.stroke();
      g.strokeStyle = A("127,220,255", 0.6);
      for (let k = 0; k < 60; k++) { const an = (k / 60) * TAU + t * 0.2, l = k % 5 ? 3 : 7; g.beginPath(); g.moveTo(Math.cos(an) * 70, Math.sin(an) * 70); g.lineTo(Math.cos(an) * (70 + l), Math.sin(an) * (70 + l)); g.stroke(); }
      g.shadowColor = "#00e5ff"; g.shadowBlur = 8; g.strokeStyle = "#e8fbff"; g.lineWidth = 1.8;
      g.beginPath(); g.arc(0, 0, 66, t * 0.9, t * 0.9 + 0.8); g.stroke();
      g.beginPath(); g.arc(0, 0, 66, -t * 0.6 + 2.4, -t * 0.6 + 3.0); g.stroke(); g.shadowBlur = 0;
      g.textAlign = "center"; g.textBaseline = "middle";
      g.font = "600 10px Orbitron, Consolas, monospace"; g.fillStyle = A("143,224,255", 0.9); ls(4); g.fillText(v.titre, 0, -92); ls(0);
      const taille = Math.max(20, Math.min(44, 126 / Math.max(2, v.valeur.length * 0.6)));
      if (v.valeur) { g.font = `600 ${taille}px Consolas, monospace`; g.fillStyle = "#00e5ff"; g.shadowColor = "#00e5ff"; g.shadowBlur = 16; g.fillText(v.valeur, 0, 0); g.shadowBlur = 0; }
      g.font = "400 10px Consolas, monospace"; g.fillStyle = A("143,224,255", 0.85); ls(1.5); g.fillText(v.sous.length > 26 ? `${v.sous.slice(0, 25)}…` : v.sous, 0, 92); ls(0);
      g.restore();
    }

    g.save(); g.translate(dxE, 0);
    if (e > 0.02) {
      const ym = top + (bas - top) * 0.5, u = cl(e / 0.5, 0, 1), demi = RX + (rxS * 0.97 - RX) * sm(u), aRayon = 0.95 * (1 - sm((e - 0.5) / 0.3));
      if (aRayon > 0.02) {  // le rayon qui traverse à mi-hauteur avant que l'écran ne s'ouvre
        g.shadowColor = "#00e5ff"; g.shadowBlur = 12; g.strokeStyle = A("200,245,255", aRayon); g.lineWidth = 1.4;
        g.beginPath(); g.moveTo(CX - demi, ym); g.lineTo(CX + demi, ym); g.stroke(); g.shadowBlur = 0;
      }
      const ouvE = sm((e - 0.45) / 0.55);
      if (ouvE > 0.02) {  // bord bas de l'écran, posé au-dessus du socle
        g.shadowColor = "#00e5ff"; g.shadowBlur = 12; g.strokeStyle = A("120,205,255", 0.9 * ouvE); g.lineWidth = 1.6;
        g.beginPath(); g.moveTo(CX - rxS, bas); g.lineTo(CX + rxS, bas); g.stroke(); g.shadowBlur = 0;
        g.strokeStyle = A("150,230,255", 0.9 * ouvE); g.lineWidth = 1.2;
        g.beginPath(); g.moveTo(CX - rxS, bas - 8); g.lineTo(CX - rxS, bas); g.lineTo(CX - rxS + 12, bas); g.moveTo(CX + rxS, bas - 8); g.lineTo(CX + rxS, bas); g.lineTo(CX + rxS - 12, bas); g.stroke();
      }
    }
    g.restore();
    if (flyU > 0 && flyU < 1) {
      const u = sm(flyU), sx = CX + RX * 0.9 * Math.sin(0.3), sy = ySous(fen.tp) - 2, ex = PLX + 107, ey = TOP0 + 34;
      const w2 = 150 + (215 - 150) * u, h2 = ch + (215 - ch) * u, cx2 = sx + (ex - sx) * u, cy2 = sy + (ey - sy) * u;
      const tr = g.createLinearGradient(cx2, 0, sx, 0); tr.addColorStop(0, A("0,229,255", 0.35 * (1 - u))); tr.addColorStop(1, "rgba(0,229,255,0)");
      g.fillStyle = tr; g.fillRect(cx2, cy2 + h2 * 0.3, sx - cx2, h2 * 0.4 * (1 - u * 0.6));
      card(cx2, cy2, w2, h2, [CATEGORIES[cibleCat].sous[cibleSous].nom.toUpperCase(), CATEGORIES[cibleCat].nom], cibleCat, true, 1, 26);
    }
  }

  function ajuster(): void {
    dpr = Math.min(window.devicePixelRatio || 1, ecoMode === "1" ? 1 : 2);
    largeur = window.innerWidth; hauteur = window.innerHeight;
    canvas.width = Math.round(largeur * dpr); canvas.height = Math.round(hauteur * dpr);
  }
  ajuster();
  window.addEventListener("resize", ajuster);

  // Cadence du dessin : jamais plus de 60 images/s (un écran à 144 Hz redessinait 144 fois), 30 en veille, en mode
  // économe, ou quand la fenêtre n'est pas active (jeu au premier plan, JARVIS sur un second écran).
  function cadence(): number {
    if (ecoMode === "1") return 30;
    if (ecoMode === "auto" && !document.hasFocus()) return 30;
    if (ecoMode !== "0" && mode === "veille" && P.h < 0.02 && P.open < 0.02) return 30;
    return 60;
  }

  function majSurimpression(): void {
    let actif = false;
    try { actif = localStorage.getItem("jarvis-perf") === "1" || new URLSearchParams(location.search).has("perf"); } catch { /* stockage indisponible */ }
    if (!actif) { surimpression?.remove(); surimpression = null; return; }
    if (!surimpression) {
      surimpression = document.createElement("div");
      surimpression.style.cssText = "position:fixed;left:8px;bottom:8px;z-index:99999;font:11px Consolas,monospace;color:#7dffb0;background:rgba(0,0,0,.6);padding:3px 7px;pointer-events:none";
      document.body.appendChild(surimpression);
    }
    surimpression.textContent = `cylindre ${perf.ms.toFixed(1)} ms/image · ${perf.fps.toFixed(0)} images/s · ${mode}${ecoMode === "1" ? " · économe" : ""}`;
  }

  function boucle(ms: number): void {
    raf = requestAnimationFrame(boucle);
    if (document.hidden || canvas.style.display === "none") return;
    if (ms - dernierRendu < 1000 / cadence() - 3) return;
    dernierRendu = ms;
    const debutDessin = performance.now();
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, canvas.width, canvas.height);
    const baseY = hauteur * 0.74;
    const s = cl(Math.min((baseY - 130) / (HF + 50), largeur / 1000), 0.45, 1.6);
    echelle = s; origX = largeur / 2 - CX * s; origY = baseY - BY * s;
    g.setTransform(dpr * s, 0, 0, dpr * s, dpr * origX, dpr * origY);
    dessiner(ms / 1000);
    perf.ms += (performance.now() - debutDessin - perf.ms) * 0.1;
    perf.n++;
    if (ms - perf.t0 >= 1000) { perf.fps = (perf.n * 1000) / (ms - perf.t0); perf.n = 0; perf.t0 = ms; majSurimpression(); }
  }
  raf = requestAnimationFrame(boucle);

  const maintenant = (): number => performance.now() / 1000;

  function appliquer(etat: CylindreState): void {
    etatBackend = etat;
    if (rechercheForcee) return;
    let prochain: Mode = raisonsOuvert.size > 0 ? "ouvert" : (menuActif || contenuCyl !== null) && etat === "idle" ? "menu" : (MODE_DE_ETAT[etat] ?? "veille");
    // Contenu déjà affiché (pièce de l'atelier, widget) : la parole ne fait pas revenir les cartes de recherche par-dessus
    if (prochain === "parole" && contenuCyl !== null && mode !== "reflexion") prochain = "menu";
    if (prochain === mode) return;
    // Réponse sans phase de réflexion (commande locale instantanée) : la recherche se joue quand même, pendant la parole
    // Une seule recherche par commande (sequenceJouee, remise à faux par noteText) : si la réflexion est retombée en veille avant que la voix ne démarre
    // (synthèse vocale plus lente que 1,4 s), la parole ne rejoue pas toute la séquence une deuxième fois.
    if (prochain === "reflexion" || (prochain === "parole" && mode !== "reflexion" && !sequenceJouee)) { tSeq = maintenant(); r1 = null; rho0Seq = rhoCourant; sequenceJouee = true; }
    mode = prochain; cible = CIBLES[prochain];
  }

  // Le retour en veille est retardé : entre la réflexion et la parole (ou entre deux phrases), le backend repasse
  // brièvement en « idle » ; sans ce délai le cylindre se refermait puis se rouvrait.
  function setState(etat: CylindreState): void {
    if (tempoVeille) { clearTimeout(tempoVeille); tempoVeille = null; }
    if (etat === "idle" && mode !== "veille") { tempoVeille = setTimeout(() => { tempoVeille = null; appliquer("idle"); }, 1400); return; }
    appliquer(etat);
  }

  function noteText(texte: string): void {
    const t = sansAccent(texte);
    derniereTexte = t; derniereBrute = texte; confirme = false; sequenceJouee = false;
    [cibleCat, cibleSous] = choisir(t);
  }

  function setModule(categorie: string, sous?: string | null): void {
    const i = CATEGORIES.findIndex((k) => k.nom === categorie);
    if (i < 0) return;
    cibleCat = i;
    const j = sous ? CATEGORIES[i].sous.findIndex((k) => k.nom === sous) : -1;
    cibleSous = j >= 0 ? j : choisirSous(i, derniereTexte);
    confirme = true;
  }

  let sautJusqua = 0;   // voir sauterProchaineRecherche

  return {
    setState,
    setVolume(v: number): void { volume = cl(v, 0, 1); },
    setMicLevel(niveau: number): void { micCible = cl(niveau, 0, 1); tMic = performance.now(); },
    setTheme(theme: string): void {
      // La couleur choisie dans les Paramètres s'applique à tout le HUD : une rotation de teinte sur la page entière
      // (variable --teinte, annulée sur les photos, vidéos et cartes : voir css/14_verre.css). Aucun filtre quand c'est le bleu d'origine.
      const racine = document.documentElement, teinte = TEINTES[theme] ?? 0;
      racine.style.setProperty("--teinte", `${teinte}deg`);
      racine.style.filter = teinte ? "hue-rotate(var(--teinte))" : "";
      racine.classList.toggle("teinte-active", teinte !== 0);
    },
    noteText,
    setModule,
    masquerFiche(actif: boolean): void { ficheCible = actif ? 1 : 0; },
    setContenu(c: ContenuCylindre | null): void { const avant = contenuCyl !== null; contenuCyl = c; if (avant !== (c !== null)) appliquer(etatBackend); },
    setEco(m: string): void { ecoMode = m === "1" || m === "0" ? m : "auto"; ajuster(); },
    setOuvert(raison: string, ouvert: boolean, element?: HTMLElement, centre = false): void {
      if (ouvert) raisonsOuvert.set(raison, { el: element ?? null, centre }); else raisonsOuvert.delete(raison);
      appliquer(etatBackend);
    },
    sauterProchaineRecherche(): void { sautJusqua = performance.now() + 2000; },
    chercher(texte?: string, module?: [string, string | null]): Promise<void> {
      if (performance.now() < sautJusqua) {
        sautJusqua = 0;
        if (module) setModule(module[0], module[1]);
        return Promise.resolve();
      }
      // La recherche de cette commande tourne déjà : le panneau attend sa fin au lieu d'en lancer une seconde
      if (!texte && sequenceJouee && (mode === "reflexion" || mode === "parole")) {
        if (module) setModule(module[0], module[1]);
        return new Promise((fin) => setTimeout(fin, Math.max(0, sequence().T + 0.3 - (maintenant() - tSeq)) * 1000));
      }
      return new Promise((fin) => {
        if (texte) noteText(texte);
        if (module) setModule(module[0], module[1]);
        confirme = true; r1 = null; rho0Seq = rhoCourant;   // cible connue d'emblée
        if (tempoVeille) { clearTimeout(tempoVeille); tempoVeille = null; }
        rechercheForcee = true; mode = "reflexion"; cible = CIBLES.reflexion; tSeq = maintenant();
        setTimeout(() => { rechercheForcee = false; fin(); }, (sequence().T + 0.7 + 0.3) * 1000);
      });
    },
    ecranOuvert(): boolean { return mode === "ouvert" && P.h > 0.97 && P.open > 0.93; },
    modeActuel(): string { return mode; },
    setMenu(actif: boolean): void { menuActif = actif; appliquer(etatBackend); },
    setMenuHauteur(hh: number): void { CIBLES.menu.h = cl(hh, 0, 1); },
    souvenir(n = 1): void {
      for (let i = 0; i < Math.min(3, Math.max(1, n)); i++) {
        const cote = Math.random() < 0.5 ? -1 : 1;
        fragments.push({ t0: -1, d: i * 0.35, x0: CX + cote * (250 + Math.random() * 150), y0: BY - HF * (0.15 + Math.random() * 0.7), rot: Math.random() * TAU });
      }
    },
    cylindreOuvert(): number { return cl(P.h, 0, 1); },
    emplacement: emplacementCentre,
    sol() { return { x: largeur / 2, y: origY + (BY + 14) * echelle }; },   // BY + 14 : le sol de sol() (canvas)
    geometrie() { return { cx: largeur / 2, solY: origY + (BY + 14) * echelle, haut: origY + TOP0 * echelle, rayon: RX * echelle, echelle, largeur, hauteur }; },
    rectEcran() {
      const w = ecran.demi * 2 * echelle, top = origY + ecran.top * echelle;
      return { left: largeur / 2 + ecran.dx * echelle - w / 2, top, width: w, height: origY + ecran.bas * echelle - top };
    },
    destroy(): void { if (tempoVeille) clearTimeout(tempoVeille); cancelAnimationFrame(raf); window.removeEventListener("resize", ajuster); },
  };
}
