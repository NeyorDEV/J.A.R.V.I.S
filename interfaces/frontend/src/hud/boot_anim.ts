// Séquence d'initialisation (écran de chargement) : des données montent vers le cylindre, qui les redistribue par des
// conduits holographiques (boot_conduits.ts) vers les modules éloignés ; chaque nom s'allume lettre après lettre. Le cylindre n'est pas redessiné
// ici : c'est celui du HUD lui-même (son canvas, visible sous cet écran) : une bande monte avec la progression, à 100 %
// il se dresse tout entier, reste allumé un instant, puis se referme en disque de veille ; le HUD réel prend le relais.
// Le temps de la séquence (« t », en secondes de conception) avance plus vite que le temps réel ; il s'arrête à
// PORTE (100 %) tant que le serveur n'a pas répondu, puis la séquence se termine d'elle-même (rappel `fini`).

import { cylindre } from "./cylindre_etat";
import { t as traduit } from "../i18n/i18n";
import { bez, cl, conduit, lueur, socle, type Pt } from "./boot_conduits";

const TAU = Math.PI * 2;
const VITESSE = 9.2 / 5;         // secondes de conception par seconde réelle (5 s en tout)
const PORTE = 4.4;               // la séquence attend ici (100 %) la connexion au serveur
const REVELE = 8.5;              // le HUD réel apparaît en fondu (rappel `fini`) alors que le disque de veille se dessine
const FIN = 9.2;
const HF = 345, HB = 58;   // hauteur du cylindre ouvert, et de la bande pendant le chargement
const C = "80,165,255", GR = "120,255,190", WH = "235,248,255", BL = "70,150,255";
const MODULES = ["VOIX", "VISION", "MÉMOIRE", "CERVEAU", "DOMOTIQUE", "RÉSEAU", "MUSIQUE"];
// angle de chaque module sur le sol, autour du cylindre (0° à droite, 90° devant, 270° derrière)
const ANGLES = [152, 188, 226, 270, 314, 352, 28].map((d) => d * Math.PI / 180);
const FONT = `"Orbitron",system-ui,sans-serif`;

const seg = (t: number, a: number, b: number): number => cl((t - a) / (b - a));
const eio = (x: number): number => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const eo = (x: number): number => 1 - Math.pow(1 - x, 3);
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
  let cylindreOuvert = false, cylindreFerme = false;
  const cylindreCanvas = document.getElementById("cylindre-canvas") as HTMLCanvasElement | null;
  if (cylindreCanvas) { cylindreCanvas.style.opacity = "0"; window.setTimeout(() => { cylindreCanvas.style.opacity = "1"; }, 300); }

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
  // Couche de travail d'un conduit : son départ s'efface en fondu (il sort du disque du cylindre) au lieu d'être coupé net par le masque du cylindre
  const couche = document.createElement("canvas");
  const k = couche.getContext("2d")!;
  const conduitFondu = (p: Pt[], fin: number, teinte: { col: string; halo: HTMLCanvasElement }, alpha: number, d: number, decalage: number): void => {
    if (couche.width !== canvas.width || couche.height !== canvas.height) { couche.width = canvas.width; couche.height = canvas.height; }
    k.setTransform(dpr, 0, 0, dpr, 0, 0); k.globalAlpha = 1; k.globalCompositeOperation = "source-over"; k.clearRect(0, 0, w, h);
    k.globalCompositeOperation = "lighter";
    conduit(k, p, fin, teinte, alpha, d, decalage, ta);
    const [x0, y0] = p[0], [x1, y1] = bez(p, 0.2);
    const fondu = k.createLinearGradient(x0, y0, x1, y1);
    fondu.addColorStop(0, "rgba(0,0,0,1)"); fondu.addColorStop(1, "rgba(0,0,0,0)");
    k.globalCompositeOperation = "destination-out"; k.fillStyle = fondu; k.fillRect(0, 0, w, h);
    g.drawImage(couche, 0, 0, w, h);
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
    // ── placement identique à celui du cylindre : centre à la moitié de la largeur, base à 74 % de la hauteur
    const baseY = h * 0.74;
    const s = cl(Math.min((baseY - 130) / (HF + 50), w / 1000), 0.45, 1.6);

    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
    g.clearRect(0, 0, w, h);   // transparent : le fond et le cylindre sont ceux du HUD, dessous
    const globale = 1 - seg(t, 8.7, 9.2);
    g.globalAlpha = globale;

    // ── phases
    const lp = seg(t, 1.3, 4.4), pr = eio(lp) * 0.3 + lp * 0.7, fait = t >= 4.4;
    const progA = 1 - seg(t, 4.6, 5.6), reseauA = 1 - seg(t, 4.8, 5.6);
    const lvl = fait ? 1 : pr;

    // ── le vrai cylindre du HUD : bande qui monte avec la progression, dressé à 100 %, puis refermé en disque de veille
    if (cylindre && !cylindreOuvert && t < 7.4) { cylindreOuvert = true; cylindre.setMenu(true); }
    cylindre?.setMenuHauteur(t >= 7.4 ? 0 : fait && t >= 4.7 ? 1 : (HB / HF) * lvl);
    if (!cylindreFerme && t >= 7.4) { cylindreFerme = true; cylindre?.setMenu(false); }

    // ── flux, en pixels écran. Mesures du cylindre : rayon et hauteur de la bande à l'échelle s
    g.globalCompositeOperation = "lighter";
    const cx = w / 2, rx = 115 * s, bas = baseY - 15 * s, haut = bas - HB * s * lvl;
    const px = cl(Math.min(w / 80, h / 48), 11, 20);

    // les données arrivent par un conduit central qui monte du bas et se branche sous le cylindre ; il s'interrompt derrière la ligne d'état
    const entreeA = eo(seg(t, 0.2, 1.4)) * reseauA;
    if (entreeA > 0.01) {
      const dessous = bas + rx * 0.22 + 4 * s;
      g.save(); g.beginPath(); g.rect(0, 0, w, h); g.rect(cx - 170, h - 88, 340, 58); g.clip("evenodd");
      conduit(g, [[cx, h + 30], [cx, h - 60], [cx, dessous + 60], [cx, dessous]], eo(seg(t, 0.2, 1.3)), { col: C, halo: HALO_C }, entreeA, 37 * s, 0, ta);
      socle(g, C, cx, dessous + 5, 64 * s, entreeA);
      g.restore();
    }

    // le cylindre alimente les modules posés au sol, un à un, par un conduit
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
        const flaque = (r: number, alpha: number): void => { g.save(); g.translate(x, y); g.scale(1, 0.26); lueur(g, img, 0, 0, r, alpha); g.restore(); };
        if (pousse > 0) {
          conduitFondu(p, pousse, { col, halo: img }, reseauA, 16.5 * s * prof, i * 0.13);
          const tete = bez(p, pousse);
          lueur(g, img, tete[0], tete[1], 14, reseauA * (ok ? 0.6 + 0.2 * Math.sin(ta * 3 + i) : 1));
          lueur(g, img, depart[0], depart[1], 12, 0.7 * reseauA);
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
    g.shadowColor = "#03050c"; g.shadowBlur = 12;   // la ligne d'état reste lisible devant les câbles
    const etat = msg ? msg : attendu ? "CONNEXION AU SERVEUR…" : t < 1.3 ? "ALIMENTATION" : t < 4.4 ? "CONNEXION DES MODULES" : t < 7.4 ? "SYSTÈMES EN LIGNE" : "MISE EN VEILLE";
    const ecol = msg ? "255,170,110" : t >= 7.4 ? BL : fait ? GR : C;
    for (let n = 0; n < 3; n++) txt(etat, w / 2 + 3, h - 70, 13, ecol, 0.85 * eo(seg(t, 0.3, 1)), "center", 6);
    txt(Math.round(pr * 100) + " %", w / 2 + 2, h - 44, 13, WH, 0.8 * progA * eo(seg(t, 1.2, 1.8)), "center", 4); g.shadowBlur = 0;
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
      if (cylindreCanvas) cylindreCanvas.style.opacity = "";
      cylindre?.setMenuHauteur(1); cylindre?.setMenu(false);
    },
  };
}
