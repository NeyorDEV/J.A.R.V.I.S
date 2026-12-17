// Visionneuse de l'atelier 3D : la pièce (STL du backend) en filaire dans le cylindre, éclatable par pièce.
// Commandes communes souris / mains : tourner, deplacer, basculer, zoomer, eclater, choisir. Les mains (hand_tracking.ts) appelleront les mêmes fonctions.
import * as THREE from "three";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";
import { cylindre } from "../hud/cylindre_etat";

const CYAN = 0x2fe6ff, BLANC = 0xbff3ff;

interface Morceau { groupe: THREE.Group; mat: THREE.LineBasicMaterial; centre: THREE.Vector3; volume: number }

let hote: HTMLDivElement | null = null;
let rendu: THREE.WebGLRenderer | null = null;
let scene: THREE.Scene, camera: THREE.PerspectiveCamera, objet: THREE.Group;
let morceaux: Morceau[] = [];
let taille = 1, zoom = 1, ecl = 0, choisi = -1, raf = 0;
let surChoix: ((i: number, vol: number) => void) | null = null;
// Plan de coupe horizontal (repère de l'écran) : tout ce qui est au-dessus est caché, la pièce se voit en coupe. Inactif tant que la coupe vaut 0.
const planCoupe = new THREE.Plane(new THREE.Vector3(0, -1, 0), 1e6);
let coupe = 0;

/** Sépare le maillage en pièces (composantes connexes, sommets soudés au 1/1000). Une pièce = un bloc de triangles reliés. */
function composantes(g: THREE.BufferGeometry): number[][] {
  const pos = g.getAttribute("position");
  const n = pos.count / 3, parent = Array.from({ length: n }, (_, i) => i);
  const find = (a: number): number => { while (parent[a] !== a) { parent[a] = parent[parent[a]]; a = parent[a]; } return a; };
  const vu = new Map<string, number>();
  for (let t = 0; t < n; t++) {
    for (let k = 0; k < 3; k++) {
      const i = t * 3 + k, cle = `${Math.round(pos.getX(i) * 1000)},${Math.round(pos.getY(i) * 1000)},${Math.round(pos.getZ(i) * 1000)}`;
      const autre = vu.get(cle);
      if (autre === undefined) vu.set(cle, t); else parent[find(t)] = find(autre);
    }
  }
  const groupes = new Map<number, number[]>();
  for (let t = 0; t < n; t++) { const r = find(t); (groupes.get(r) ?? groupes.set(r, []).get(r)!).push(t); }
  return [...groupes.values()];
}

function sousGeometrie(g: THREE.BufferGeometry, triangles: number[]): THREE.BufferGeometry {
  const src = g.getAttribute("position") as THREE.BufferAttribute, out = new Float32Array(triangles.length * 9);
  triangles.forEach((t, j) => { for (let k = 0; k < 9; k++) out[j * 9 + k] = src.array[t * 9 + k] as number; });
  const s = new THREE.BufferGeometry();
  s.setAttribute("position", new THREE.BufferAttribute(out, 3));
  s.computeVertexNormals();
  return s;
}

function volume(g: THREE.BufferGeometry): number {
  const p = g.getAttribute("position"), a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  let v = 0;
  for (let i = 0; i < p.count; i += 3) { a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, i + 1); c.fromBufferAttribute(p, i + 2); v += a.dot(b.cross(c)) / 6; }
  return Math.abs(v);
}

// ── Mains (hand_tracking.ts, mode AR) : « jarvis-hand-move » {x, y, pinched, x1, y1, pinched1} en pixels d'écran.
// Une main qui pince sur la vue la fait tourner ; deux mains qui pincent l'agrandissent ou la réduisent (écart entre les mains). Mêmes fonctions que la souris.
let mainPrec: { x: number; y: number } | null = null;
let ecartPrec = 0;
function surMain(e: Event): void {
  if (!hote) return;
  const d = (e as CustomEvent).detail as { x: number; y: number; pinched: boolean; x1?: number; y1?: number; pinched1?: boolean };
  const r = hote.getBoundingClientRect();
  const dedans = (x: number, y: number): boolean => x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  if (d.pinched && d.pinched1 && d.x1 !== undefined && d.y1 !== undefined) {   // deux mains : zoom
    const ecart = Math.hypot(d.x - d.x1, d.y - d.y1);
    if (ecartPrec > 20 && ecart > 20) zoomer(ecart / ecartPrec);
    ecartPrec = ecart; mainPrec = null;
    return;
  }
  ecartPrec = 0;
  if (d.pinched && (mainPrec || dedans(d.x, d.y))) {   // une main : rotation (le geste commence sur la vue, puis la suit où qu'elle aille)
    if (mainPrec) tourner(d.x - mainPrec.x, d.y - mainPrec.y);
    mainPrec = { x: d.x, y: d.y };
  } else mainPrec = null;
}

/** Plein écran : la pièce seule sur fond noir, Échap ou « RÉDUIRE » pour revenir au cylindre. */
export function pleinEcran(oui: boolean): void {
  if (!hote) return;
  hote.classList.toggle("plein", oui);
  placerHote();
}
const surEchap = (e: KeyboardEvent): void => { if (e.key === "Escape") pleinEcran(false); };

function placerHote(): void {
  if (!hote) return;
  const g = cylindre.geometrie(), plein = hote.classList.contains("plein");
  const h = plein ? window.innerHeight : Math.max(160, g.solY - g.haut), l = plein ? window.innerWidth : g.rayon * 1.9;
  Object.assign(hote.style, { left: `${plein ? 0 : g.cx - l / 2}px`, top: `${plein ? 0 : g.haut}px`, width: `${l}px`, height: `${h}px` });
  if (rendu) { rendu.setSize(l, h, false); camera.aspect = l / h; camera.updateProjectionMatrix(); }
}

function boucle(): void {
  raf = requestAnimationFrame(boucle);
  if (!rendu) return;
  camera.position.setLength((taille * 2.6) / zoom);
  rendu.render(scene, camera);
}

function monter(): void {
  if (hote) return;
  hote = document.createElement("div");
  hote.id = "atelier-vue";
  const cv = document.createElement("canvas");
  const reduire = document.createElement("button");
  reduire.type = "button";
  reduire.className = "at-btn at-reduire";
  reduire.textContent = "▸ RÉDUIRE";
  reduire.addEventListener("click", () => pleinEcran(false));
  hote.append(cv, reduire);
  document.body.appendChild(hote);
  rendu = new THREE.WebGLRenderer({ canvas: cv, alpha: true, antialias: true });
  rendu.setPixelRatio(Math.min(2, window.devicePixelRatio));
  rendu.localClippingEnabled = true;
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(35, 1, 0.01, 10000);
  camera.position.set(0, 0.35, 1);   // direction de la caméra ; la distance est recalculée à chaque image (taille de la pièce, zoom)
  camera.lookAt(0, 0, 0);
  objet = new THREE.Group();
  objet.rotation.set(0.35, -0.6, 0);
  scene.add(objet);
  let depart: { x: number; y: number; bouge: boolean } | null = null;
  cv.addEventListener("pointerdown", (e) => { depart = { x: e.clientX, y: e.clientY, bouge: false }; cv.setPointerCapture(e.pointerId); });
  cv.addEventListener("pointermove", (e) => {
    if (!depart) return;
    const dx = e.clientX - depart.x, dy = e.clientY - depart.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) depart.bouge = true;
    depart.x = e.clientX; depart.y = e.clientY;
    // Un geste = un seul mouvement : droit tourne sur elle-même, Ctrl bascule, gauche déplace
    if (e.buttons & 2) tourner(dx, 0); else if (e.ctrlKey) basculer(dx, dy); else deplacer(dx, dy);
  });
  cv.addEventListener("pointerup", (e) => {
    if (depart && !depart.bouge && e.button === 0) choisir(e.clientX, e.clientY);
    depart = null;
  });
  cv.addEventListener("contextmenu", (e) => e.preventDefault());
  cv.addEventListener("wheel", (e) => { e.preventDefault(); zoomer(e.deltaY < 0 ? 1.1 : 1 / 1.1); }, { passive: false });
  window.addEventListener("resize", placerHote);
  document.addEventListener("jarvis-hand-move", surMain);
  window.addEventListener("keydown", surEchap);
  placerHote();
  boucle();
}

/** Charge un STL (base64) : remplace l'objet affiché, garde l'angle de vue. */
export function chargerStl(b64: string, auChoix: (i: number, vol: number) => void): void {
  monter();
  surChoix = auChoix;
  const bin = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const geo = new STLLoader().parse(bin.buffer);
  geo.computeBoundingBox();
  const centre = geo.boundingBox!.getCenter(new THREE.Vector3());
  geo.translate(-centre.x, -centre.y, -centre.z);
  geo.rotateX(-Math.PI / 2);   // z du modèle vers le haut de l'écran
  taille = geo.boundingBox!.getSize(new THREE.Vector3()).length() || 1;
  liberer();
  morceaux = composantes(geo).map((tri) => {
    const g = sousGeometrie(geo, tri);
    const groupe = new THREE.Group();
    groupe.add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: CYAN, transparent: true, opacity: 0.07, side: THREE.DoubleSide, clippingPlanes: [planCoupe] })));
    const mat = new THREE.LineBasicMaterial({ color: CYAN, transparent: true, opacity: 0.9, clippingPlanes: [planCoupe] });
    groupe.add(new THREE.LineSegments(new THREE.EdgesGeometry(g, 28), mat));
    g.computeBoundingBox();
    objet.add(groupe);
    return { groupe, mat, centre: g.boundingBox!.getCenter(new THREE.Vector3()), volume: volume(g) };
  });
  choisi = -1;
  eclater(ecl);
  couper(coupe);
}

/** Retire la pièce affichée et rend la mémoire de la carte graphique. */
function liberer(): void {
  objet?.traverse((o) => {
    const m = o as THREE.Mesh;
    m.geometry?.dispose();
    (m.material as THREE.Material | undefined)?.dispose();
  });
  objet?.clear();
}

// Horizontal : la pièce tourne sur son propre axe, même couchée. Vertical : bascule selon l'écran, sans butée
const AXE_X = new THREE.Vector3(1, 0, 0);
export function tourner(dx: number, dy: number): void {
  if (!objet) return;
  objet.rotateY(dx * 0.01);
  objet.rotateOnWorldAxis(AXE_X, dy * 0.01);
}
/** Bascule avant / arrière et sur les côtés, sans tourner sur elle-même (Ctrl + glisser). */
export function basculer(dx: number, dy: number): void {
  if (!objet) return;
  objet.rotateOnWorldAxis(camera.position.clone().normalize(), -dx * 0.01);
  objet.rotateOnWorldAxis(AXE_X, dy * 0.01);
}
/** Glisse la pièce avec la souris (au pixel près), sans la laisser sortir de la vue. */
export function deplacer(dx: number, dy: number): void {
  if (!objet || !hote) return;
  const pas = (2 * camera.position.length() * Math.tan((camera.fov * Math.PI) / 360)) / hote.clientHeight;
  objet.position.addScaledVector(new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0), dx * pas);
  objet.position.addScaledVector(new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1), -dy * pas);
  objet.position.clampLength(0, (taille * 0.8) / zoom);
}
export function zoomer(f: number): void { zoom = Math.max(0.3, Math.min(6, zoom * f)); }
/** t de 0 (assemblé) à 1 (éclaté) : chaque pièce s'écarte du centre de la pièce entière. */
export function eclater(t: number): void {
  ecl = t;
  for (const m of morceaux) m.groupe.position.copy(m.centre).multiplyScalar(t * 1.2);
}

/** t de 0 (pièce entière) à 1 (tout coupé) : le plan descend à travers la pièce, qui se voit alors en coupe. */
export function couper(t: number): void {
  coupe = Math.max(0, Math.min(1, t));
  planCoupe.constant = coupe === 0 ? 1e6 : (taille / 2) * (1 - 2 * coupe);
}

function choisir(x: number, y: number): void {
  if (!hote || !rendu) return;
  const r = hote.getBoundingClientRect(), p = new THREE.Vector2(((x - r.left) / r.width) * 2 - 1, -((y - r.top) / r.height) * 2 + 1);
  const rc = new THREE.Raycaster();
  rc.setFromCamera(p, camera);
  const touche = rc.intersectObjects(morceaux.map((m) => m.groupe.children[0]))[0];
  choisi = touche ? morceaux.findIndex((m) => m.groupe.children[0] === touche.object) : -1;
  morceaux.forEach((m, i) => { m.mat.color.setHex(i === choisi ? BLANC : CYAN); });
  if (surChoix) surChoix(choisi, choisi >= 0 ? morceaux[choisi].volume : 0);
}

export function fermerVue(): void {
  cancelAnimationFrame(raf);
  window.removeEventListener("resize", placerHote);
  document.removeEventListener("jarvis-hand-move", surMain);
  window.removeEventListener("keydown", surEchap);
  mainPrec = null; ecartPrec = 0;
  liberer();
  morceaux = [];
  zoom = 1; ecl = 0; coupe = 0; planCoupe.constant = 1e6;   // la pièce suivante s'ouvre assemblée, à la bonne taille
  rendu?.forceContextLoss();   // sans cela chaque ouverture garde un contexte WebGL (16 au plus, le cylindre finirait par perdre le sien)
  rendu?.dispose();
  rendu = null;
  hote?.remove();
  hote = null;
}
