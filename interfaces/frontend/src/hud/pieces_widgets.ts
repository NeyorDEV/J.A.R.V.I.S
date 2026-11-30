// Pièces éclatées de la météo, de l'agenda et de la musique (voir eclate.ts), au style fin (css/17_fin.css, fin_graph.ts).
// Chacune lit les dernières données reçues (donnees_widgets.ts, prévisions de weather_vues.ts) ; rien n'est inventé :
// sans donnée, la pièce l'écrit. Quatre pièces par widget (deux de chaque côté), comme sur les maquettes validées.
import { locale, nomJour, nomMois } from "../i18n/i18n";
import { rafraichirPieces, type PieceDef } from "./eclate";
import type { ContenuCylindre } from "../orb_cylindre";
import { donnees, positionMusique } from "./donnees_widgets";
import { lirePrevisions } from "../weather_vues";
import { esc } from "../panels/pm_utils";
import { hideCalendarWidget, hideMusicWidget, hideWeatherHudWidget } from "../widgets";
import { AX, AX2, bornes, jauge, ticks } from "./fin_graph";

const mmss = (s: number): string => { const n = Math.max(0, Math.floor(s || 0)); return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`; };
const arrondi = (n: number | null | undefined): number => Math.round(n ?? 0);
const attente = (texte: string): string => `<div class="fn-txt" style="margin-top:40px;text-align:center">${texte}</div>`;
const actuelle = () => donnees.meteo.local ?? donnees.meteo.monistrol ?? null;
const fin = "ec-fin";

// ───────────────────────────────────────── MÉTÉO ─────────────────────────────────────────
function pointsHeures(): { pts: { x: number; y: number; h: number; t: number }[]; mini: number; maxi: number } | null {
  const p = lirePrevisions();
  if (!p || !p.heures.length) return null;
  const ts = p.heures.map((h) => h.t), mini = Math.floor(Math.min(...ts)), maxi = Math.ceil(Math.max(...ts)), e = Math.max(1, maxi - mini), n = Math.max(1, ts.length - 1);
  return { mini, maxi, pts: p.heures.map((h, i) => ({ x: 6 + (i / n) * 238, y: 82 - ((h.t - mini) / e) * 66, h: h.h, t: h.t })) };
}

const C = "#2fe6ff", DIM = "rgba(120,215,255,.6)";

// Cadran de température : graduations sur 270°, arc allumé jusqu'à la valeur, aiguille, anneaux (style casque, maquette hud_flottant)
function rendreTemperature(c: HTMLElement): void {
  const m = actuelle(), p = lirePrevisions();
  if (!m && !p) { c.innerHTML = attente("En attente des données météo…"); return; }
  const temp = m ? m.temp : p!.actuel.temp, ress = m ? m.apparent : p!.actuel.ressenti;
  const mx = m ? m.max : p?.jours[0]?.tmax ?? temp, mn = m ? m.min : p?.jours[0]?.tmin ?? temp;
  const f = bornes((temp + 10) / 50, 0.02, 1), cx = 76, cy = 92, R = 54, N = 60, on = Math.round(f * N);
  let g = "";
  for (let i = 0; i <= N; i++) {
    const a = ((135 + (i / N) * 270) * Math.PI) / 180, l = i % 5 === 0 ? 13 : 6.5, allume = i <= on;
    g += `<line x1="${(cx + (R + 11) * Math.cos(a)).toFixed(1)}" y1="${(cy + (R + 11) * Math.sin(a)).toFixed(1)}" x2="${(cx + (R + 11 + l) * Math.cos(a)).toFixed(1)}" y2="${(cy + (R + 11 + l) * Math.sin(a)).toFixed(1)}" stroke="${allume ? "#fff" : C}" stroke-width="${i % 5 === 0 ? 1.6 : 0.8}" opacity="${allume ? 1 : 0.4}"${allume ? ' style="filter:drop-shadow(0 0 3px #2fe6ff)"' : ""}/>`;
  }
  const a0 = (135 * Math.PI) / 180, a1 = ((135 + f * 270) * Math.PI) / 180;
  g += `<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="rgba(255,255,255,.1)" stroke-width="6"/>
    <path d="M${cx + R * Math.cos(a0)} ${cy + R * Math.sin(a0)} A${R} ${R} 0 ${f * 270 > 180 ? 1 : 0} 1 ${cx + R * Math.cos(a1)} ${cy + R * Math.sin(a1)}" fill="none" stroke="${C}" stroke-width="6" stroke-linecap="round" style="filter:drop-shadow(0 0 5px ${C})"/>
    <circle cx="${cx}" cy="${cy}" r="${R - 16}" fill="none" stroke="${C}" stroke-width=".6" stroke-dasharray="2 6" opacity=".7"/><circle cx="${cx}" cy="${cy}" r="${R - 30}" fill="none" stroke="${C}" stroke-width=".5" opacity=".35"/>
    <line x1="${cx + 27 * Math.cos(a1)}" y1="${cy + 27 * Math.sin(a1)}" x2="${cx + (R - 12) * Math.cos(a1)}" y2="${cy + (R - 12) * Math.sin(a1)}" stroke="#fff" stroke-width="1.6" style="filter:drop-shadow(0 0 4px #2fe6ff)"/>
    <text x="${cx}" y="${cy + 9}" text-anchor="middle" font-size="27" fill="#fff" font-family="Orbitron,monospace">${arrondi(temp)}°</text>`;
  const lig = [["RESSENTI", `${arrondi(ress)} °C`], ["MAX", `${arrondi(mx)} °C`], ["MIN", `${arrondi(mn)} °C`], ...(m ? [["HUMIDITÉ", `${arrondi(m.humidity)} %`]] : [])];
  lig.forEach(([a, v], k) => { g += `<text x="168" y="${64 + k * 33}" font-size="9" fill="${DIM}">${a}</text><text x="168" y="${79 + k * 33}" font-size="14" fill="#fff" font-family="Orbitron,monospace">${v}</text>`; });
  g += `<line x1="158" y1="54" x2="158" y2="${58 + lig.length * 33}" stroke="${C}" stroke-width=".5" opacity=".4"/><text x="4" y="186" font-size="9" fill="${DIM}">${esc((m?.desc ?? p?.actuel.desc ?? "").slice(0, 30).toUpperCase())}</text>`;
  c.innerHTML = `<svg width="262" height="194" viewBox="0 0 262 194" style="display:block;overflow:visible">${g}</svg>`;
}

// Courbe des 24 heures : tracé libre, balayage qui parcourt les heures, pluie en spectre dessous
function rendreCourbe(c: HTMLElement): void {
  const k = pointsHeures(), hs = lirePrevisions()?.heures ?? [];
  if (!k) { c.innerHTML = attente("Prévisions horaires indisponibles."); return; }
  const y0 = 86;
  let g = "";
  for (let i = 0; i <= 4; i++) g += `<line x1="6" y1="${y0 - i * 17}" x2="244" y2="${y0 - i * 17}" stroke="${C}" stroke-width=".4" opacity=".22" stroke-dasharray="2 4"/>`;
  k.pts.forEach((q) => { g += `<line x1="${q.x.toFixed(1)}" y1="${q.y.toFixed(1)}" x2="${q.x.toFixed(1)}" y2="${y0}" stroke="${C}" stroke-width=".6" opacity=".22"/>`; });
  const d = k.pts.map((q, i) => `${i ? "L" : "M"}${q.x.toFixed(1)},${q.y.toFixed(1)}`).join(" ");
  g += `<path d="${d}" fill="none" stroke="${C}" stroke-width="2" style="filter:drop-shadow(0 0 5px ${C})"/>
    <line class="cur" x1="0" x2="0" y1="6" y2="${y0}" stroke="#fff" stroke-width=".8" stroke-dasharray="3 3" opacity=".8"/><circle class="pt" r="4" fill="#fff" style="filter:drop-shadow(0 0 4px #2fe6ff)"/><text class="cv" x="0" y="10" font-size="12" fill="#fff" font-family="Orbitron,monospace"></text>`;
  [0, Math.floor(k.pts.length / 2), k.pts.length - 1].forEach((q) => { g += `<text x="${k.pts[q].x - 8}" y="${y0 + 20}" font-size="9" fill="${DIM}">${String(k.pts[q].h).padStart(2, "0")}H</text>`; });
  g += `<text x="6" y="14" font-size="9" fill="${DIM}">${k.maxi}°</text><text x="6" y="${y0 - 3}" font-size="9" fill="${DIM}">${k.mini}°</text>`;
  const pic = Math.max(0, ...hs.map((h) => h.pluie_pct ?? 0));
  hs.forEach((h, i) => { const v = ((h.pluie_pct ?? 0) / 100) * 34, x = 6 + (i / Math.max(1, hs.length)) * 238; g += `<rect x="${x.toFixed(1)}" y="${(148 - v).toFixed(1)}" width="${Math.max(2, 238 / hs.length - 2).toFixed(1)}" height="${Math.max(1, v).toFixed(1)}" fill="${C}" opacity="${(0.3 + v / 50).toFixed(2)}" style="filter:drop-shadow(0 0 3px #2fe6ff)"/>`; });
  g += `<text x="6" y="164" font-size="9" fill="${DIM}">PLUIE PAR HEURE${hs.length ? ` · PIC ${arrondi(pic)} %` : ""}</text>`;
  c.innerHTML = `<svg width="262" height="172" viewBox="0 0 262 172" style="display:block;overflow:visible">${g}</svg>`;
}
function tickCourbe(c: HTMLElement, t: number): void {
  const k = pointsHeures();
  if (!k) return;
  const u = (t * 0.1) % 1, n = k.pts.length, i = Math.min(n - 2, Math.floor(u * (n - 1))), q = k.pts[i], r = k.pts[i + 1], f = u * (n - 1) - i;
  const x = q.x + (r.x - q.x) * f, y = q.y + (r.y - q.y) * f;
  const cur = c.querySelector(".cur"), pt = c.querySelector(".pt"), cv = c.querySelector(".cv");
  cur?.setAttribute("x1", String(x)); cur?.setAttribute("x2", String(x)); pt?.setAttribute("cx", String(x)); pt?.setAttribute("cy", String(y));
  if (cv) { cv.setAttribute("x", String(Math.min(x + 12, 170))); cv.textContent = `${f < 0.5 ? q.h : r.h}H · ${arrondi(q.t + (r.t - q.t) * f)}°`; }
}

// Globe filaire : le lieu, avec réticule et annotation ; les relevés du moment à côté
function rendreLocalisation(c: HTMLElement): void {
  const m = actuelle(), p = lirePrevisions();
  if (!m && !p) { c.innerHTML = attente("En attente des données météo…"); return; }
  const ville = esc((m?.city ?? p?.city ?? "").toUpperCase()), cx = 80, cy = 84, R = 56;
  let g = `<circle cx="${cx}" cy="${cy}" r="${R}" fill="rgba(47,230,255,.05)" stroke="${C}" stroke-width="1.2" style="filter:drop-shadow(0 0 4px ${C})"/>`;
  for (let k = 1; k <= 4; k++) g += `<ellipse cx="${cx}" cy="${cy}" rx="${(R * Math.sin((k / 5) * Math.PI)).toFixed(1)}" ry="${R}" fill="none" stroke="${C}" stroke-width=".5" opacity=".5"/>`;
  for (let k = -2; k <= 2; k++) { const rx = Math.sqrt(R * R - ((k * R) / 3) ** 2); g += `<ellipse cx="${cx}" cy="${cy + (k * R) / 3}" rx="${rx.toFixed(1)}" ry="${(rx * 0.22).toFixed(1)}" fill="none" stroke="${C}" stroke-width=".5" opacity=".5"/>`; }
  g += `<g class="orbite" style="transform-origin:${cx}px ${cy}px"><ellipse cx="${cx}" cy="${cy}" rx="${R + 20}" ry="${(R + 20) * 0.3}" fill="none" stroke="${C}" stroke-width=".8" stroke-dasharray="3 5" transform="rotate(-18 ${cx} ${cy})" opacity=".8"/></g>
    <ellipse cx="${cx}" cy="${cy}" rx="${R + 34}" ry="${(R + 34) * 0.2}" fill="none" stroke="${C}" stroke-width=".5" transform="rotate(24 ${cx} ${cy})" opacity=".4"/>`;
  const mx = cx + 16, my = cy - 12;
  g += `<circle cx="${mx}" cy="${my}" r="3.5" fill="#fff" style="filter:drop-shadow(0 0 4px #2fe6ff)"/><circle cx="${mx}" cy="${my}" r="11" fill="none" stroke="#fff" stroke-width=".8"/>
    <path d="M${mx - 19} ${my}H${mx - 14}M${mx + 14} ${my}H${mx + 19}M${mx} ${my - 19}V${my - 14}M${mx} ${my + 14}V${my + 19}" stroke="#fff" stroke-width=".8"/>
    <polyline points="${mx + 8},${my - 8} ${mx + 40},${my - 40} ${mx + 150},${my - 40}" fill="none" stroke="${C}" stroke-width=".7"/><text x="${mx + 44}" y="${my - 46}" font-size="10" fill="#fff">${ville}</text>`;
  const lig = [...(m ? [["VENT", `${arrondi(m.wind)} KM/H`], ["HUMIDITÉ", `${arrondi(m.humidity)} %`]] : []), ["CIEL", esc((m?.desc ?? p?.actuel.desc ?? "").slice(0, 16).toUpperCase())]];
  lig.forEach(([a, v], k) => { g += `<text x="172" y="${86 + k * 34}" font-size="9" fill="${DIM}">${a}</text><text x="172" y="${101 + k * 34}" font-size="13" fill="#fff" font-family="Orbitron,monospace">${v}</text>`; });
  c.innerHTML = `<svg width="262" height="176" viewBox="0 0 262 176" style="display:block;overflow:visible">${g}</svg>`;
}
function tickLocalisation(c: HTMLElement, t: number): void { const o = c.querySelector<SVGElement>(".orbite"); if (o) o.style.transform = `rotate(${(t * 8) % 360}deg)`; }

// Semaine : nappe filaire en perspective, une facette par jour (de son minimum à son maximum)
function rendreSemaine(c: HTMLElement): void {
  const js = lirePrevisions()?.jours ?? [];
  if (!js.length) { c.innerHTML = attente("Prévisions indisponibles."); return; }
  const mini = Math.floor(Math.min(...js.map((j) => j.tmin))), maxi = Math.ceil(Math.max(...js.map((j) => j.tmax))), e = Math.max(1, maxi - mini), pas = 236 / js.length;
  const P = (i: number, t: number, z: number): [number, number] => [10 + i * pas + z * 26, 132 - ((t - mini) / e) * 78 - z * 22];
  let g = "";
  for (let z = 0; z <= 1; z++) g += `<polyline points="${js.map((_, i) => P(i, mini, z).join(",")).join(" ")}" fill="none" stroke="${C}" stroke-width=".5" opacity=".35"/>`;
  js.forEach((j, i) => {
    const a = P(i, j.tmax, 0), b = P(i, j.tmin, 0), a2 = P(i, j.tmax, 1), b2 = P(i, j.tmin, 1), auj = i === 0;
    g += `<line x1="${P(i, mini, 0)[0]}" y1="${P(i, mini, 0)[1]}" x2="${P(i, mini, 1)[0]}" y2="${P(i, mini, 1)[1]}" stroke="${C}" stroke-width=".4" opacity=".3"/>
      <polygon points="${b} ${a} ${a2} ${b2}" fill="${auj ? "rgba(255,255,255,.35)" : "rgba(47,230,255,.16)"}" stroke="${auj ? "#fff" : C}" stroke-width=".9"${auj ? ' style="filter:drop-shadow(0 0 4px #2fe6ff)"' : ""}/>
      <text x="${a[0] - 6}" y="${a[1] - 8}" font-size="10" fill="#fff">${arrondi(j.tmax)}°</text><text x="${P(i, mini, 0)[0] - 4}" y="${P(i, mini, 0)[1] + 16}" font-size="9" fill="${auj ? "#fff" : DIM}">${esc(j.jour.slice(0, 3).toUpperCase())}</text>`;
  });
  g += `<polyline points="${js.map((j, i) => P(i, j.tmax, 0).join(",")).join(" ")}" fill="none" stroke="#fff" stroke-width="1.6" style="filter:drop-shadow(0 0 4px #2fe6ff)"/><text x="4" y="176" font-size="9" fill="${DIM}">MIN / MAX PAR JOUR · AUJOURD'HUI EN BLANC</text>`;
  c.innerHTML = `<svg width="262" height="182" viewBox="0 0 262 182" style="display:block;overflow:visible">${g}</svg>`;
}

export const piecesMeteo = (): PieceDef[] => [
  { id: "temp", cote: "g", rang: 0, w: 262, h: 236, classe: fin, titre: "TEMPÉRATURE", croix: hideWeatherHudWidget, rendre: rendreTemperature },
  { id: "pluie", cote: "g", rang: 1, w: 262, h: 210, classe: fin, titre: "24 HEURES", rendre: rendreCourbe, tick: tickCourbe },
  { id: "ensemble", cote: "d", rang: 0, w: 262, h: 214, classe: fin, titre: "LOCALISATION", rendre: rendreLocalisation, tick: tickLocalisation },
  { id: "semaine", cote: "d", rang: 1, w: 262, h: 220, classe: fin, titre: "SEMAINE", rendre: rendreSemaine },
];

// ───────────────────────────────────────── AGENDA ─────────────────────────────────────────
const iso = (d: Date): string => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const dateCourte = (j: string): string => { const d = new Date(`${j}T12:00:00`); return `${nomJour(d.getDay(), true)} ${d.getDate()} ${nomMois(d.getMonth(), true)}`; };
let jourChoisi: string | null = null;   // jour du calendrier sélectionné au clic (aujourd'hui par défaut)
const jourActif = (): string => jourChoisi ?? iso(new Date());
const evenementsDu = (j: string) => (donnees.agenda ?? []).filter((e) => e.jour === j);

function ecouterJours(c: HTMLElement): void {
  if (c.dataset.ecoute) return;
  c.dataset.ecoute = "1";
  c.addEventListener("click", (e) => {
    const b = (e.target as Element).closest("[data-jour]") as HTMLElement | null;
    if (b?.dataset.jour) { jourChoisi = b.dataset.jour; rafraichirPieces("widget-calendrier"); }
  });
}

function rendreMois(c: HTMLElement): void {
  const now = new Date(), prem = new Date(now.getFullYear(), now.getMonth(), 1), nb = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  const dec = (prem.getDay() + 6) % 7, auj = iso(now), choisi = jourActif();
  let g = ["L", "M", "M", "J", "V", "S", "D"].map((d) => `<span class="fn-petit" style="text-align:center">${d}</span>`).join("") + "<span></span>".repeat(dec);
  for (let d = 1; d <= nb; d++) {
    const j = iso(new Date(now.getFullYear(), now.getMonth(), d));
    g += `<div class="ec-jour ec-btn${j === auj ? " auj" : ""}${evenementsDu(j).length ? " ev" : ""}${j === choisi ? " sel" : ""}" data-jour="${j}" style="animation:none;opacity:1;font-size:9px">${d}</div>`;
  }
  c.innerHTML = `<div style="display:grid;grid-template-columns:repeat(7,1fr);gap:2px">${g}</div><div class="fn-petit" style="margin-top:8px"><span style="color:#ffd23a">●</span> jour avec un rendez-vous · clique un jour</div>`;
  ecouterJours(c);
}

function rendreJourChoisi(c: HTMLElement): void {
  const j = jourActif(), auj = iso(new Date()), d = new Date(`${j}T12:00:00`), du = evenementsDu(j).length;
  const ecart = Math.round((d.getTime() - new Date(`${auj}T12:00:00`).getTime()) / 86400000);
  const rel = ecart === 0 ? "aujourd'hui" : ecart > 0 ? `dans ${ecart} jour${ecart > 1 ? "s" : ""}` : `il y a ${-ecart} jour${ecart < -1 ? "s" : ""}`;
  c.innerHTML = `<div style="display:flex;align-items:center;gap:10px"><div class="jr-anneau">${jauge(78, 0, "#2fd8ff", String(d.getDate()), nomMois(d.getMonth(), true))}</div><div class="fn-txt"><b>${dateCourte(j)}</b><br><span class="fn-petit">${rel}</span><br><span class="fn-petit">${du ? `${du} rendez-vous` : "journée libre"}</span></div></div>
    ${j === auj ? `<div class="fn-cap" style="margin-top:10px">L'anneau montre la part de la journée écoulée</div><div class="fn-sep fn-txt"><span class="hr" style="font:300 18px Consolas,monospace;color:#2fd8ff"></span></div>` : `<div class="fn-cap" style="margin-top:10px">Clique un autre jour du calendrier pour changer</div>`}`;
}
function tickJourChoisi(c: HTMLElement): void {
  if (jourActif() !== iso(new Date())) return;
  const n = new Date(), f = (n.getHours() * 3600 + n.getMinutes() * 60 + n.getSeconds()) / 86400;
  const cercle = c.querySelectorAll("circle")[1], hr = c.querySelector(".hr");
  if (cercle) { const r = 78 / 2 - 11, C = 2 * Math.PI * r; cercle.setAttribute("stroke-dasharray", `${(C * f).toFixed(1)} ${C.toFixed(1)}`); }
  if (hr) hr.textContent = n.toLocaleTimeString(locale());
}

function ligneRdv(x: { t: string; d?: string | null; jour?: string | null }, i: number): string {
  const couleur = ["#39ff88", "#ffd23a", "#2fd8ff"][i % 3];
  return `<div style="position:relative;padding:2px 0 6px 12px;border-left:1px solid rgba(127,220,255,.35);margin-left:3px"><i style="position:absolute;left:-3px;top:6px;width:5px;height:5px;border-radius:50%;background:${couleur};box-shadow:0 0 4px ${couleur}"></i><div style="font-size:10px;color:#eaf9ff">${esc(x.t)}</div><div class="fn-petit">${x.jour ? `${dateCourte(x.jour)}${x.d ? " · " : ""}` : ""}${esc(x.d ?? "")}</div></div>`;
}
function rendreRendezVous(c: HTMLElement): void {
  const l = donnees.agenda;
  if (!l) {
    c.innerHTML = `<div class="fn-txt" style="margin-top:12px;line-height:1.6">${esc(donnees.agendaMessage ?? "Aucun rendez-vous n'est chargé pour le moment.")}<br><span class="fn-petit">${donnees.agendaMessage ? "Connecte ton compte dans les paramètres." : "Demande : « Quels sont mes prochains rendez-vous ? »"}</span></div>`;
    return;
  }
  const j = jourActif(), du = evenementsDu(j), auj = iso(new Date()), suivants = l.filter((e) => (e.jour ?? "") > j);
  let h = `<div class="fn-cap" style="margin:0 0 5px;color:#eaf9ff;font-size:8.5px">${j === auj ? "AUJOURD'HUI" : dateCourte(j)}</div>`;
  h += du.length ? du.slice(0, 3).map(ligneRdv).join("") : `<div class="fn-txt" style="margin:2px 0 6px">Rien de prévu ce jour-là.</div>`;
  if (suivants.length) h += `<div class="fn-cap" style="margin:6px 0 4px">ENSUITE</div>${suivants.slice(0, du.length ? Math.max(1, 3 - du.length) : 3).map(ligneRdv).join("")}`;
  c.innerHTML = h;
}

function rendreSemaineMois(c: HTMLElement): void {
  const now = new Date(), lundi = new Date(now); lundi.setDate(now.getDate() - ((now.getDay() + 6) % 7));
  const choisi = jourActif(), nb = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  let sem = "";
  for (let i = 0; i < 7; i++) {
    const d = new Date(lundi); d.setDate(lundi.getDate() + i);
    const j = iso(d), n = evenementsDu(j).length;
    sem += `<div class="ec-jour ec-btn${d.toDateString() === now.toDateString() ? " auj" : ""}${n ? " ev" : ""}${j === choisi ? " sel" : ""}" data-jour="${j}" style="flex:1;padding:5px 0;animation:none;opacity:1"><div class="fn-petit">${"LMMJVSD"[i]}</div>${d.getDate()}</div>`;
  }
  const barres = Array.from({ length: nb }, (_, i) => { const j = iso(new Date(now.getFullYear(), now.getMonth(), i + 1)), n = evenementsDu(j).length; return `<rect x="${(2 + i * (210 / nb)).toFixed(1)}" y="${28 - Math.max(1, n * 13)}" width="2" height="${Math.max(1, n * 13)}" fill="${j === choisi ? "#fff" : n ? "#ffd23a" : "#2fd8ff"}" fill-opacity="${n || j === choisi ? 1 : 0.35}"/>`; }).join("");
  const total = (donnees.agenda ?? []).length;
  c.innerHTML = `<div class="fn-cap">Cette semaine</div><div style="display:flex;gap:3px;margin-top:8px">${sem}</div>
    <div class="fn-cap" style="margin:10px 0 3px">Rendez-vous par jour du mois</div><svg width="226" height="44" viewBox="0 0 214 44" preserveAspectRatio="none"><g ${AX2}><path d="M0 29H214"/></g>${barres}<g fill="#9fdcff" font-size="6.5"><text x="2" y="40">1</text><text x="62" y="40">10</text><text x="128" y="40">20</text><text x="196" y="40">${nb}</text></g></svg>
    <div class="fn-petit" style="margin-top:4px"><b style="color:#fff;font-weight:400">${donnees.agenda ? `${total} rendez-vous` : "Pas de données"}</b>${donnees.agenda ? " à venir" : ""}</div>`;
  ecouterJours(c);
}

export const piecesAgenda = (): PieceDef[] => {
  jourChoisi = null;
  return [
    { id: "mois", cote: "g", rang: 0, w: 238, h: 226, classe: fin, croix: hideCalendarWidget, titre: `${nomMois(new Date().getMonth())} ${new Date().getFullYear()}`, rendre: rendreMois },
    { id: "jour", cote: "g", rang: 1, w: 238, h: 190, classe: fin, titre: "JOUR CHOISI", rendre: rendreJourChoisi, tick: tickJourChoisi },
    { id: "rdv", cote: "d", rang: 0, w: 248, h: 204, classe: fin, titre: "RENDEZ-VOUS", rendre: rendreRendezVous },
    { id: "sem", cote: "d", rang: 1, w: 248, h: 190, classe: fin, titre: "SEMAINE ET MOIS", rendre: rendreSemaineMois },
  ];
};

// ───────────────────────────────────────── MUSIQUE ─────────────────────────────────────────
const envoyer = (detail: string | { action: string; value?: number }): void => { window.dispatchEvent(new CustomEvent("music-cmd", { detail })); };
const graine = (s: string): number => { let h = 7; for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h; };
const surClic = (c: HTMLElement, f: (e: MouseEvent) => void): void => { if (c.dataset.ecoute) return; c.dataset.ecoute = "1"; c.addEventListener("click", f); };

function rendreEnLecture(c: HTMLElement): void {
  const m = donnees.musique, f = m.dur ? positionMusique() / m.dur : 0;
  const R = 50, C2 = 2 * Math.PI * R;
  let gr = "";
  for (let i = 0; i < 60; i++) { const a = (i / 60) * 2 * Math.PI - Math.PI / 2, l = i % 5 ? 4 : 8; gr += `<line x1="${(60 + (R + 4) * Math.cos(a)).toFixed(1)}" y1="${(60 + (R + 4) * Math.sin(a)).toFixed(1)}" x2="${(60 + (R + 4 + l) * Math.cos(a)).toFixed(1)}" y2="${(60 + (R + 4 + l) * Math.sin(a)).toFixed(1)}" stroke="${i % 5 ? "rgba(127,220,255,.5)" : "#bff3ff"}" stroke-width="${i % 5 ? 0.6 : 1.1}"/>`; }
  c.innerHTML = `<div style="display:flex;gap:12px"><div style="width:120px;height:120px;position:relative;flex:none"><svg width="120" height="120" viewBox="0 0 120 120" style="position:absolute;inset:0;overflow:visible">${gr}<circle cx="60" cy="60" r="${R}" fill="none" stroke="rgba(255,255,255,.1)" stroke-width="4"/><circle class="ra" cx="60" cy="60" r="${R}" fill="none" stroke="#2fe6ff" stroke-width="4" stroke-linecap="round" stroke-dasharray="${(C2 * f).toFixed(1)} ${C2.toFixed(1)}" transform="rotate(-90 60 60)" style="filter:drop-shadow(0 0 5px #2fe6ff)"/></svg>
      <div style="position:absolute;left:18px;top:18px;width:84px;height:84px;border-radius:50%;background:radial-gradient(circle,rgba(0,229,255,.55),rgba(10,60,220,.7));overflow:hidden;box-shadow:0 0 18px rgba(47,230,255,.45)">${m.pochette ? `<img src="${esc(m.pochette)}" alt="" style="width:100%;height:100%;object-fit:cover;display:block">` : ""}</div></div>
    <div style="min-width:0"><div class="fn-cap" style="margin:0">${m.hors ? "DEEZER · FERMÉ" : m.joue ? "EN LECTURE" : "EN PAUSE"}</div><div style="font-size:12px;color:#fff;margin:4px 0 2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(m.hors ? "Deezer est fermé" : m.titre)}</div><div class="fn-txt" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(m.hors ? "Dis « lance Deezer »" : m.artiste)}</div></div></div>
    <div class="fn-cap" style="margin-top:12px">Position dans le morceau</div><div class="bp" style="height:2px;background:rgba(127,220,255,.18);position:relative;margin:7px 0 3px;cursor:pointer"><i class="pr" style="position:absolute;left:0;top:0;bottom:0;width:${(f * 100).toFixed(1)}%;background:#2fd8ff;box-shadow:0 0 4px #2fd8ff"></i></div>
    <div style="display:flex;justify-content:space-between;font-size:8px;color:#9fdcff"><span class="tp">${mmss(positionMusique())}</span><span>${m.dur ? mmss(m.dur) : "—"}</span></div>`;
  surClic(c, (e) => { const b = (e.target as HTMLElement).closest(".bp") as HTMLElement | null; if (b && donnees.musique.dur) { const r = b.getBoundingClientRect(); envoyer({ action: "seek", value: bornes((e.clientX - r.left) / r.width, 0, 1) }); } });
}
function tickEnLecture(c: HTMLElement): void {
  const m = donnees.musique, f = m.dur ? positionMusique() / m.dur : 0, pr = c.querySelector<HTMLElement>(".pr"), tp = c.querySelector(".tp"), ra = c.querySelector(".ra");
  if (pr) pr.style.width = `${(f * 100).toFixed(1)}%`;
  if (ra) { const C2 = 2 * Math.PI * 50; ra.setAttribute("stroke-dasharray", `${(C2 * f).toFixed(1)} ${C2.toFixed(1)}`); }
  if (tp) tp.textContent = mmss(positionMusique());
}

function rendreSpectre(c: HTMLElement): void {
  c.innerHTML = `<div class="fn-cap">Niveau de chaque fréquence, animé pendant la lecture</div><div style="display:flex;gap:1.4px;align-items:flex-end;height:78px">${"<i class='sp' style='flex:1;background:#2fd8ff;height:6%;opacity:.8'></i>".repeat(46)}</div><div style="display:flex;justify-content:space-between;font-size:7px;color:#9fdcff;margin-top:3px"><span>graves</span><span>médiums</span><span>aigus</span></div>`;
}
function tickSpectre(c: HTMLElement, t: number): void {
  const j = donnees.musique.joue;
  c.querySelectorAll<HTMLElement>(".sp").forEach((b, i) => { b.style.height = `${j ? 8 + 88 * Math.abs(Math.sin(t * 3 + i * 0.5) * Math.sin(t * 1.3 + i * 0.21)) * (1 - i / 80) : 5}%`; });
}

function rendreForme(c: HTMLElement): void {
  const m = donnees.musique, N = 60, g = graine(m.titre || "x") % 11;
  let wf = "";
  for (let i = 0; i < N; i++) { const v = 0.25 + 0.75 * Math.abs(Math.sin(i * 0.37 + g) * Math.sin(i * 0.113 + g / 2)); wf += `<rect class="wb" data-i="${i}" x="${(i * 3.55 + 1).toFixed(1)}" y="${(24 - v * 22).toFixed(1)}" width="1.6" height="${(v * 44).toFixed(1)}" fill="rgba(127,220,255,.35)"/>`; }
  const ic = (act: string, d: string, w: number, fort = false): string => `<svg class="ec-btn" data-act="${act}" width="${w}" height="${w}" viewBox="0 0 ${w} ${w}"><rect x=".5" y=".5" width="${w - 1}" height="${w - 1}" fill="${fort ? "rgba(0,229,255,.1)" : "none"}" stroke="#2fd8ff" stroke-opacity="${fort ? 0.9 : 0.5}" stroke-width=".8"/>${d}</svg>`;
  c.innerHTML = `<div class="fn-cap">Clique pour avancer ou reculer dans le morceau</div><svg class="wf" width="226" height="48" viewBox="0 0 214 48" preserveAspectRatio="none" style="display:block;cursor:pointer;background:rgba(2,12,50,.45);border:1px solid rgba(127,220,255,.2)">${wf}</svg>
    <div style="display:flex;justify-content:center;gap:16px;align-items:center;margin-top:12px">${ic("prev", '<path d="M8 7V19M18 7L10 13L18 19Z" stroke="#bff3ff" stroke-width=".8" fill="#bff3ff"/>', 26)}${ic("toggle", m.joue ? '<path d="M12 9V25M20 9V25" stroke="#fff" stroke-width="2"/>' : '<path d="M12 8L25 17L12 26Z" fill="#fff"/>', 34, true)}${ic("next", '<path d="M18 7V19M8 7L16 13L8 19Z" stroke="#bff3ff" stroke-width=".8" fill="#bff3ff"/>', 26)}</div>
    <div class="fn-petit" style="text-align:center;margin-top:8px">Précédent · lecture ou pause · suivant</div>`;
  surClic(c, (e) => {
    const b = (e.target as HTMLElement).closest("[data-act]") as HTMLElement | null;
    if (b?.dataset.act) { envoyer(b.dataset.act); return; }
    const wf = (e.target as HTMLElement).closest(".wf") as SVGElement | null;
    if (wf && donnees.musique.dur) { const r = wf.getBoundingClientRect(); envoyer({ action: "seek", value: bornes((e.clientX - r.left) / r.width, 0, 1) }); }
  });
}
function tickForme(c: HTMLElement): void {
  const m = donnees.musique, f = m.dur ? positionMusique() / m.dur : 0;
  c.querySelectorAll<SVGElement>(".wb").forEach((b) => b.setAttribute("fill", Number(b.dataset.i) / 60 < f ? "#2fd8ff" : "rgba(127,220,255,.35)"));
}

function rendreVolume(c: HTMLElement): void {
  const v = donnees.musique.volume, m = donnees.musique, f = m.dur ? Math.round((positionMusique() / m.dur) * 100) : 0;
  c.innerHTML = `<div class="fn-cap">Volume de Deezer : <b>${v === null ? "inconnu" : `${v} %`}</b></div><div class="vb" style="height:14px;position:relative;cursor:pointer"><svg width="226" height="14" viewBox="0 0 214 14" preserveAspectRatio="none" style="position:absolute;left:0;top:0"><path d="M0 7H214" stroke="rgba(127,220,255,.2)" stroke-width="1.5"/><path d="M0 7H${(v ?? 0) * 2.14}" stroke="#2fd8ff" stroke-width="1.5" style="filter:drop-shadow(0 0 2px #2fd8ff)"/><g stroke="rgba(127,220,255,.5)" stroke-width=".6">${Array.from({ length: 11 }, (_, i) => `<path d="M${i * 21.4} ${i % 5 ? 9 : 11}V14M${i * 21.4} 0V${i % 5 ? 3 : 5}"/>`).join("")}</g></svg></div>
    <div style="display:flex;justify-content:space-between;font-size:6.5px;color:#9fdcff;margin:1px 0 10px"><span>0</span><span>50</span><span>100</span></div>
    <div class="fn-sep fn-lgd"><i style="background:${m.hors ? "#7a86b8" : "#4dff9b"}"></i><span>Source : Deezer</span><em>${m.hors ? "fermé" : m.joue ? `${f} % lu` : "en pause"}</em></div>`;
  surClic(c, (e) => { const b = (e.target as HTMLElement).closest(".vb") as HTMLElement | null; if (b) { const r = b.getBoundingClientRect(); envoyer({ action: "volume", value: Math.round(bornes((e.clientX - r.left) / r.width, 0, 1) * 100) }); } });
}

export const piecesMusique = (): PieceDef[] => [
  { id: "lecture", cote: "g", rang: 0, w: 238, h: 238, classe: fin, croix: hideMusicWidget, titre: "EN LECTURE", rendre: rendreEnLecture, tick: tickEnLecture },
  { id: "spectre", cote: "g", rang: 1, w: 238, h: 156, classe: fin, titre: "SPECTRE SONORE", rendre: rendreSpectre, tick: tickSpectre },
  { id: "forme", cote: "d", rang: 0, w: 248, h: 160, classe: fin, titre: "FORME DU MORCEAU", rendre: rendreForme, tick: tickForme },
  { id: "volume", cote: "d", rang: 1, w: 248, h: 120, classe: fin, titre: "VOLUME ET SOURCE", rendre: rendreVolume },
];

// ───────────────────────────────────────── CONTENU AU MILIEU DU CYLINDRE ─────────────────────────────────────────
// Le cylindre n'est pas vide quand des pièces l'entourent : il porte le titre, une grande valeur et un sous-titre (rappelés à chaque image).
export const centreMeteo = (): ContenuCylindre => {
  const m = actuelle(), p = lirePrevisions();
  if (!m && !p) return { titre: "MÉTÉO", valeur: "…", sous: "EN ATTENTE DES DONNÉES" };
  return { titre: "MÉTÉO", valeur: `${arrondi(m ? m.temp : p!.actuel.temp)}°`, sous: (m?.desc ?? p?.actuel.desc ?? "").toUpperCase() };
};
export const centreAgenda = (): ContenuCylindre => {
  const j = jourActif(), d = new Date(`${j}T12:00:00`), premier = evenementsDu(j)[0]?.t ?? donnees.agenda?.find((e) => (e.jour ?? "") > j)?.t;
  return { titre: "AGENDA", valeur: `${d.getDate()} ${nomMois(d.getMonth(), true)}`, sous: (premier ?? nomJour(d.getDay(), true).replace(".", "")).toUpperCase() };
};
export const centreMusique = (): ContenuCylindre => {
  const m = donnees.musique;
  return { titre: "MUSIQUE", valeur: m.hors ? "—" : mmss(positionMusique()), sous: m.hors ? "DEEZER FERMÉ" : m.titre.toUpperCase() };
};
