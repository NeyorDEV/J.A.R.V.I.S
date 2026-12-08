// Conduits holographiques de l'écran de chargement, dans la langue du cylindre : parois en traits fins, graduations, anneaux
// lumineux, et au cœur des données irrégulières (bits, trames, chiffres, paquets) de tailles, voies et vitesses différentes.

const TAU = Math.PI * 2;
export type Pt = [number, number];

export const cl = (x: number, a = 0, b = 1): number => Math.max(a, Math.min(b, x));
const hasard = (n: number): number => { const v = Math.sin(n * 127.1) * 43758.5453; return v - Math.floor(v); };
export const bez = (p: Pt[], u: number): Pt => {
  const m = 1 - u, a = m * m * m, b = 3 * m * m * u, c = 3 * m * u * u, d = u * u * u;
  return [a * p[0][0] + b * p[1][0] + c * p[2][0] + d * p[3][0], a * p[0][1] + b * p[1][1] + c * p[2][1] + d * p[3][1]];
};

export interface Teinte { col: string; halo: HTMLCanvasElement }

export function lueur(g: CanvasRenderingContext2D, img: HTMLCanvasElement, x: number, y: number, r: number, a: number): void {
  if (a <= 0.01) return;
  const avant = g.globalAlpha;
  g.globalAlpha = avant * cl(a); g.drawImage(img, x - r, y - r, r * 2, r * 2); g.globalAlpha = avant;
}

/** Conduit le long de la courbe `p`, construit jusqu'à `fin` (0 à 1) ; les données vont de p[0] vers p[3]. */
export function conduit(g: CanvasRenderingContext2D, p: Pt[], fin: number, teinte: Teinte, alpha: number, d: number, decalage: number, temps: number): void {
  if (fin <= 0.01 || alpha <= 0.01) return;
  const { col, halo } = teinte, blanc = "235,248,255", n = 48, r = d / 2;
  const pt = (u: number): { q: Pt; a: number } => {
    const q = bez(p, u), apres = bez(p, Math.min(1, u + 0.004)), avant = bez(p, Math.max(0, u - 0.004));
    return { q, a: Math.atan2(apres[1] - avant[1], apres[0] - avant[0]) };
  };
  const bord = (k: number): Pt[] => Array.from({ length: n + 1 }, (_, i) => { const { q, a } = pt(fin * i / n); return [q[0] - Math.sin(a) * k, q[1] + Math.cos(a) * k] as Pt; });
  const trace = (pts: Pt[]): void => { g.beginPath(); pts.forEach((q, i) => (i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1]))); };
  const trait = (c: string, al: number, lw: number): void => { g.strokeStyle = `rgba(${c},${al})`; g.lineWidth = lw; g.stroke(); };

  g.save(); g.globalAlpha *= alpha; g.lineCap = "round";
  const haut = bord(-r), bas = bord(r);
  trace([...haut, ...[...bas].reverse()]); g.closePath(); g.fillStyle = `rgba(${col},0.055)`; g.fill();
  for (const b of [haut, bas]) { trace(b); trait(col, 0.13, 5); trait(col, 0.75, 1); }
  for (const b of [bord(-r * 0.55), bord(r * 0.55)]) { trace(b); trait(col, 0.2, 0.6); }

  const longueur = Math.max(60, Math.hypot(p[3][0] - p[0][0], p[3][1] - p[0][1]));
  // graduations fines, comme la bande du cylindre
  const crans = Math.max(8, Math.round(longueur / 7));
  g.beginPath();
  for (let i = 1; i < crans && i / crans <= fin; i++) {
    const { q, a } = pt(i / crans), sx = -Math.sin(a), sy = Math.cos(a);
    g.moveTo(q[0] + sx * r, q[1] + sy * r); g.lineTo(q[0] + sx * r * 0.7, q[1] + sy * r * 0.7);
  }
  trait(col, 0.45, 0.7);

  // données : jamais en file régulière
  const total = Math.round(longueur / 11), unPixel = 1 / longueur;
  for (let k = 0; k < total; k++) {
    const h1 = hasard(k * 7.3 + decalage * 31), h2 = hasard(k * 3.1 + decalage * 17 + 5), h3 = hasard(k * 11.7 + decalage * 3 + 9), h4 = hasard(k * 5.9 + decalage * 13 + 2);
    const u = (temps * (0.05 + 0.2 * h2) + h1) % 1;
    if (u >= fin - 0.01) continue;
    const { q, a } = pt(u), voie = (h3 - 0.5) * r * 1.25;
    const vif = 0.35 + 0.65 * Math.abs(Math.sin(temps * (1 + 3 * h4) + k));
    g.save(); g.translate(q[0] - Math.sin(a) * voie, q[1] + Math.cos(a) * voie); g.rotate(a);
    if (h4 < 0.55) {                          // bit isolé
      const c = 1 + 2.2 * h1;
      g.fillStyle = `rgba(${h2 > 0.6 ? blanc : col},${vif})`; g.fillRect(-c / 2, -c / 2, c, c);
    } else if (h4 < 0.82) {                   // trame : suite de petits blocs inégaux
      let dx = 0;
      for (let b = 0; b < 3 + Math.floor(h1 * 5); b++) {
        const l = 1 + 5 * hasard(k * 13 + b);
        if (u + (dx + l) * unPixel >= fin) break;
        g.fillStyle = `rgba(${b % 3 === 0 ? blanc : col},${vif * (0.45 + 0.55 * hasard(b + k))})`; g.fillRect(dx, -1, l, 2);
        dx += l + 1.5 + 2 * hasard(b * 5 + k);
      }
    } else if (h4 < 0.93 && d > 11) {         // chiffres, toujours à l'endroit
      g.rotate(Math.cos(a) < 0 ? Math.PI : 0);
      g.font = `${cl(d * 0.42, 7, 9)}px Consolas,monospace`; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = `rgba(${blanc},${vif * 0.9})`; g.fillText(Math.floor(h1 * 64).toString(2).padStart(3, "0").slice(0, 2 + Math.floor(h2 * 3)), 0, 0);
    } else {                                  // gros paquet avec sa lueur
      lueur(g, halo, 0, 0, d * (0.4 + 0.35 * h1), 0.95);
    }
    g.restore();
  }

  // anneaux : de petits frères des bords du cylindre (arrière discret, avant brillant)
  for (const u of [0.02, 0.35, 0.68, 0.98]) {
    if (u > fin) continue;
    const { q, a } = pt(u);
    const arc = (de: number, aa: number, c: string, al: number, lw: number): void => { g.beginPath(); g.ellipse(q[0], q[1], d * 0.2, r * 1.35, a, de, aa); trait(c, al, lw); };
    arc(Math.PI * 0.5, Math.PI * 1.5, col, 0.35, 1);
    arc(-Math.PI * 0.5, Math.PI * 0.5, col, 0.22, 5); arc(-Math.PI * 0.5, Math.PI * 0.5, blanc, 0.85, 1.2);
  }
  g.restore();
}

/** Socle d'anneaux à la jonction d'un conduit et du cylindre. */
export function socle(g: CanvasRenderingContext2D, col: string, x: number, y: number, large: number, alpha: number): void {
  g.save(); g.globalAlpha *= alpha;
  for (const [k, al] of [[1, 0.9], [0.72, 0.45]]) {
    g.beginPath(); g.ellipse(x, y + (1 - k) * 30, large / 2 * k, large * 0.11 * k, 0, 0, TAU);
    g.strokeStyle = `rgba(${col},${al * 0.25})`; g.lineWidth = 6; g.stroke();
    g.strokeStyle = `rgba(235,248,255,${al})`; g.lineWidth = 1.2; g.stroke();
  }
  g.restore();
}
