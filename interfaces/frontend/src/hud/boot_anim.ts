// Séquence d'initialisation (écran de chargement) : des données montent vers le cylindre, qui les redistribue par des
// faisceaux de fibres vers les modules éloignés ; chaque nom s'allume lettre après lettre. Le cylindre n'est pas redessiné
// ici : c'est celui de l'orbe lui-même (son canvas, visible sous cet écran) : une bande monte avec la progression, à 100 %
// il se dresse tout entier, reste allumé un instant, puis se referme en disque de veille ; le HUD réel prend le relais.
// Le temps de la séquence (« t », en secondes de conception) avance plus vite que le temps réel ; il s'arrête à
// PORTE (100 %) tant que le serveur n'a pas répondu, puis la séquence se termine d'elle-même (rappel `fini`).

import { orb } from "./orb_state";
import { t as traduit } from "../i18n/i18n";

const TAU = Math.PI * 2;
const VITESSE = 9.2 / 5;         // secondes de conception par seconde réelle (5 s en tout)
const PORTE = 4.4;               // la séquence attend ici (100 %) la connexion au serveur
const REVELE = 8.5;              // le HUD réel apparaît en fondu (rappel `fini`) alors que le disque de veille se dessine
const FIN = 9.2;
const HF = 345, HB = 58;   // hauteur du cylindre de l'orbe ouvert, et de la bande pendant le chargement
const C = "80,165,255", GR = "120,255,190", WH = "235,248,255", BL = "70,150,255";
const MODULES = ["VOIX", "VISION", "MÉMOIRE", "CERVEAU", "DOMOTIQUE", "RÉSEAU", "MUSIQUE"];
// angle de chaque module sur le sol, autour du cylindre (0° à droite, 90° devant, 270° derrière)
const ANGLES = [152, 188, 226, 270, 314, 352, 28].map((d) => d * Math.PI / 180);
const BRINS = 9;
const FONT = `"Orbitron",system-ui,sans-serif`;

const cl = (x: number, a = 0, b = 1): number => Math.max(a, Math.min(b, x));
const seg = (t: number, a: number, b: number): number => cl((t - a) / (b - a));
const eio = (x: number): number => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const eo = (x: number): number => 1 - Math.pow(1 - x, 3);
const hasard = (n: number): number => { const v = Math.sin(n * 127.1) * 43758.5453; return v - Math.floor(v); };
type Pt = [number, number];
const bez = (p: Pt[], u: number): Pt => {
  const m = 1 - u, a = m * m * m, b = 3 * m * m * u, c = 3 * m * u * u, d = u * u * u;
  return [a * p[0][0] + b * p[1][0] + c * p[2][0] + d * p[3][0], a * p[0][1] + b * p[1][1] + c * p[2][1] + d * p[3][1]];
};
// halo dessiné une fois puis recopié : bien moins coûteux qu'un dégradé par particule
function halo(col: string): HTMLCanvasElement {
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const x = c.getContext("2d")!, q = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  q.addColorStop(0, "rgba(255,255,255,1)"); q.addColorStop(0.18, `rgba(${col},0.75)`); q.addColorStop(1, `rgba(${col},0)`);
  x.fillStyle = q; x.fillRect(0, 0, 64, 64);
  return c;
}

export interface BootAnim {
  /** Le serveur a répondu : la séquence reprend et se termine. */
  connecte(): void;
  /** Message affiché à la place de la ligne d'état (ex. connexion indisponible). */
  message(texte: string): void;
  stop(): void;
}

export function demarrerAnimationBoot(canvas: HTMLCanvasElement, fini: () => void): BootAnim {
  const g = canvas.getContext("2d")!;
  const lettres = g as any;
  let dpr = 1, w = 0, h = 0;
  let t = 0, ta = 0, connecte = false, termine = false, revele = false, msg = "";
  let dernier = performance.now(), attenteDepuis = -1;
  let orbeOuvert = false, orbeFerme = false;
  const orbCanvas = document.getElementById("orb-canvas") as HTMLCanvasElement | null;
  if (orbCanvas) { orbCanvas.style.opacity = "0"; window.setTimeout(() => { orbCanvas.style.opacity = "1"; }, 300); }

  const taille = (): void => {
    dpr = Math.min(2, window.devicePixelRatio || 1);
    w = window.innerWidth; h = window.innerHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  };
  taille();
  window.addEventListener("resize", taille);
  try { void (document as any).fonts?.load(`12px Orbitron`); } catch { /* police de repli */ }

  const txt = (s: string, x: number, y: number, px: number, col: string, a: number, al: CanvasTextAlign = "center", ls = 0): void => {
    if (a <= 0.01) return;
    g.font = `400 ${px}px ${FONT}`; g.textAlign = al; g.textBaseline = "middle"; g.fillStyle = `rgba(${col},${a})`;
    if ("letterSpacing" in g) lettres.letterSpacing = ls + "px";
    g.fillText(s, x, y);
    if ("letterSpacing" in g) lettres.letterSpacing = "0px";
  };
  const HALO_C = halo(C), HALO_GR = halo(GR);
  const lueur = (img: HTMLCanvasElement, x: number, y: number, r: number, a: number): void => {
    if (a <= 0.01) return;
    const avant = g.globalAlpha;
    g.globalAlpha = avant * cl(a); g.drawImage(img, x - r, y - r, r * 2, r * 2); g.globalAlpha = avant;
  };
  // portion [a, b] d'une courbe, éventuellement ondulée (dec) : un seul tracé
  const courbe = (p: Pt[], a: number, b: number, col: string, alpha: number, lw: number, dec?: (u: number) => Pt): void => {
    if (b <= a || alpha <= 0.005) return;
    const n = Math.max(3, Math.ceil((b - a) * 42));
    g.beginPath();
    for (let i = 0; i <= n; i++) {
      const u = a + (b - a) * i / n, q = bez(p, u), d = dec ? dec(u) : [0, 0];
      if (i) g.lineTo(q[0] + d[0], q[1] + d[1]); else g.moveTo(q[0] + d[0], q[1] + d[1]);
    }
    g.strokeStyle = `rgba(${col},${alpha})`; g.lineWidth = lw; g.stroke();
  };
  // grain lumineux qui file sur une courbe : traînée qui s'efface, tête brillante
  const grain = (p: Pt[], u: number, long: number, img: HTMLCanvasElement, col: string, alpha: number, dec?: (u: number) => Pt): void => {
    if (u <= 0 || u >= 1) return;
    courbe(p, Math.max(0, u - long), u, col, alpha * 0.3, 2.2, dec);
    courbe(p, Math.max(0, u - long * 0.4), u, WH, alpha * 0.85, 1.4, dec);
    const q = bez(p, u), d = dec ? dec(u) : [0, 0];
    lueur(img, q[0] + d[0], q[1] + d[1], 7, alpha);
  };
  // nom d'un module : chaque lettre s'allume à son tour dans la lueur que le flux dépose
  const nomModule = (nom: string, x: number, y: number, px: number, rempli: number, col: string, a: number): void => {
    const lettresNom = [...traduit(nom)], ls = px * 0.28;
    g.font = `400 ${px}px ${FONT}`; g.textAlign = "left"; g.textBaseline = "middle";
    const larg = lettresNom.map((c) => g.measureText(c).width + ls);
    let cx = x - (larg.reduce((s2, v) => s2 + v, 0) - ls) / 2;
    g.save();
    g.shadowColor = `rgb(${col})`;
    lettresNom.forEach((c, k) => {
      const allume = cl(rempli * (lettresNom.length + 1) - k);
      g.shadowBlur = 16 * allume; g.fillStyle = `rgba(${WH},${a * (0.2 + 0.8 * allume)})`;
      g.fillText(c, cx, y); cx += larg[k];
    });
    g.restore();
  };

  function dessiner(): void {
    // ── placement identique à celui de l'orbe : centre à la moitié de la largeur, base à 74 % de la hauteur
    const baseY = h * 0.74;
    const s = cl(Math.min((baseY - 130) / (HF + 50), w / 1000), 0.45, 1.6);

    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
    g.clearRect(0, 0, w, h);   // transparent : le fond et le cylindre sont ceux de l'orbe, dessous
    const globale = 1 - seg(t, 8.7, 9.2);
    g.globalAlpha = globale;

    // ── phases
    const lp = seg(t, 1.3, 4.4), pr = eio(lp) * 0.3 + lp * 0.7, fait = t >= 4.4;
    const progA = 1 - seg(t, 4.6, 5.6), reseauA = 1 - seg(t, 4.8, 5.6);
    const lvl = fait ? 1 : pr;

    // ── le vrai cylindre de l'orbe : bande qui monte avec la progression, dressé à 100 %, puis refermé en disque de veille
    if (!orbeOuvert && t < 7.4) { orbeOuvert = true; orb?.setMenu(true); }
    orb?.setMenuHauteur(t >= 7.4 ? 0 : fait && t >= 4.7 ? 1 : (HB / HF) * lvl);
    if (!orbeFerme && t >= 7.4) { orbeFerme = true; orb?.setMenu(false); }

    // ── flux, en pixels écran. Mesures du cylindre de l'orbe : rayon et hauteur de la bande à l'échelle s
    g.globalCompositeOperation = "lighter";
    const cx = w / 2, rx = 115 * s, bas = baseY - 15 * s, haut = bas - HB * s * lvl, milieu = (bas + haut) / 2;
    const px = cl(Math.min(w / 80, h / 48), 11, 20);

    // les données montent du sol et des bords vers le cylindre
    const entreeA = eo(seg(t, 0.2, 1.4)) * reseauA;
    if (entreeA > 0.01) for (let i = 0; i < 45; i++) {
      const x0 = cx + (hasard(i + 1) - 0.5) * rx * 3;
      const p: Pt[] = [[x0, h + 20], [x0, h * 0.86], [cx + (hasard(i + 2) - 0.5) * rx * 2.2, bas + 100], [cx + (hasard(i + 4) - 0.5) * rx * 1.8, bas + 6]];
      const u = (ta * (0.1 + 0.12 * hasard(i)) + hasard(i + 9)) % 1;
      grain(p, u, 0.12, HALO_C, C, entreeA * (0.25 + 0.55 * hasard(i + 5)) * cl(u * 5));
    }

    // le cylindre alimente les modules posés au sol, un à un, par un faisceau de brins tressés
    const solX = Math.min(w * 0.4, 640 * s), solY = solX * 0.3;
    const sol = (r: number, a: number): Pt => [cx + r * solX * Math.cos(a), bas + r * solY * Math.sin(a)];
    if (reseauA > 0.01) {
      g.save();
      // le cylindre masque ce qui passe derrière lui
      g.beginPath(); g.rect(0, 0, w, h); g.moveTo(cx - rx, haut);   // sinon un trait part du coin (0,0) et coupe les fibres de gauche
      g.ellipse(cx, haut, rx, rx * 0.22, 0, Math.PI, TAU); g.ellipse(cx, bas, rx, rx * 0.22, 0, 0, Math.PI); g.closePath();
      g.clip("evenodd");
      MODULES.forEach((m, i) => {
        const a = ANGLES[i], prof = 1 + 0.18 * Math.sin(a);   // plus petit au fond, plus grand devant
        const [x0, y] = sol(1, a), x = cl(x0, 100, w - 100);
        const t0 = 1.3 + i * 0.4, pousse = eo(seg(t, t0 - 0.5, t0 + 0.2)), rempli = seg(t, t0, t0 + 0.65), ok = rempli >= 1;
        const col = ok ? GR : C, img = ok ? HALO_GR : HALO_C;
        const depart = sol(rx / solX, a);
        const p: Pt[] = [depart, sol(0.5, a + 0.32), sol(0.78, a - 0.2), [x, y]];
        // flaque de lumière écrasée sur le sol : c'est elle qui pose le module par terre
        const flaque = (r: number, alpha: number): void => { g.save(); g.translate(x, y); g.scale(1, 0.26); lueur(img, 0, 0, r, alpha); g.restore(); };
        if (pousse > 0) {
          courbe(p, 0, pousse, col, 0.05 * reseauA, 9);
          for (let f = 0; f < BRINS; f++) {
            const dec = (u: number): Pt => { const o = Math.sin(u * 9 + f * 0.7 - ta * 1.3) * 30 * s * Math.sin(u * Math.PI); return [-Math.sin(a) * o, Math.cos(a) * o * 0.3]; };
            courbe(p, 0, pousse, col, (0.16 + 0.2 * hasard(f + i * 11)) * reseauA, 0.8, dec);
            const u = (ta * (0.2 + 0.03 * f) + f * 0.37 + i * 0.2) % 1;
            if (u < pousse) grain(p, u, 0.09, img, col, 0.9 * reseauA, dec);
          }
          const tete = bez(p, pousse);
          lueur(img, tete[0], tete[1], 14, reseauA * (ok ? 0.6 + 0.2 * Math.sin(ta * 3 + i) : 1));
          lueur(img, depart[0], depart[1], 12, 0.7 * reseauA);
        }
        const apparait = eo(seg(t, 0.3 + i * 0.08, 1.2 + i * 0.08)) * reseauA, taillePx = px * prof;
        flaque(70 * prof, (0.12 + 0.6 * rempli) * apparait);
        if (ok) flaque((70 + 90 * seg(t, t0 + 0.65, t0 + 1.2)) * prof, 0.6 * (1 - seg(t, t0 + 0.65, t0 + 1.2)) * reseauA);   // éclat à la mise en ligne
        nomModule(m, x, y - taillePx * 2.3, taillePx, rempli, col, apparait);
        txt(ok ? "EN LIGNE" : rempli > 0 ? "INITIALISATION" : "EN ATTENTE", x, y - taillePx * 1.1, taillePx * 0.52, col, 0.85 * apparait, "center", 1.4);
      });
      g.restore();
    }

    // ── titre, ligne d'état, pourcentage
    g.globalCompositeOperation = "source-over";
    const tA = eo(seg(t, 0.3, 1.2)) * (1 - seg(t, 7, 8));
    txt("J.A.R.V.I.S", w / 2 + 7, 96, 28, WH, tA, "center", 14);
    const attendu = !connecte && fait && attenteDepuis >= 0 && ta - attenteDepuis > 1.5;
    const etat = msg ? msg : attendu ? "CONNEXION AU SERVEUR…" : t < 1.3 ? "ALIMENTATION" : t < 4.4 ? "CONNEXION DES MODULES" : t < 7.4 ? "SYSTÈMES EN LIGNE" : "MISE EN VEILLE";
    const ecol = msg ? "255,170,110" : t >= 7.4 ? BL : fait ? GR : C;
    txt(etat, w / 2 + 3, h - 70, 13, ecol, 0.85 * eo(seg(t, 0.3, 1)), "center", 6);
    txt(Math.round(pr * 100) + " %", w / 2 + 2, h - 44, 13, WH, 0.8 * progA * eo(seg(t, 1.2, 1.8)), "center", 4);
  }

  // setInterval plutôt que requestAnimationFrame : l'écran de démarrage doit continuer d'avancer même si la
  // fenêtre est masquée un instant (rAF est suspendu et gèlerait la séquence au pire moment).
  const id = window.setInterval(() => {
    const maintenant = performance.now(), dt = Math.min(0.1, (maintenant - dernier) / 1000);
    dernier = maintenant;
    ta += dt * VITESSE;
    if (!termine) {
      t += dt * VITESSE;
      if (!connecte && t >= PORTE) { t = PORTE; if (attenteDepuis < 0) attenteDepuis = ta; }
      if (t >= REVELE && !revele) { revele = true; fini(); }
      if (t >= FIN) { termine = true; t = FIN; }
    }
    dessiner();
  }, 16);

  return {
    connecte: () => { connecte = true; },
    message: (texte) => { msg = texte; },
    stop: () => {
      window.clearInterval(id); window.removeEventListener("resize", taille);
      if (orbCanvas) orbCanvas.style.opacity = "";
      orb?.setMenuHauteur(1); orb?.setMenu(false);
    },
  };
}
