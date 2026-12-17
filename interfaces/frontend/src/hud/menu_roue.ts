// Menu de JARVIS : le disque de veille s'ouvre en cylindre et les 21 catégories de la voix y forment la même roue que la recherche vocale
// (cylindre.ts) : cartes courbes qui épousent le cylindre, rangées en colonnes autour de lui. La molette (ou les flèches) fait avancer la
// sélection et tourner la roue ; un clic ouvre la catégorie (ses sous-catégories se déroulent sous elle, comme à la recherche) ; un clic
// sur une sous-catégorie lance la commande. Une commande passe par le bouton historique du carrousel (caché) quand il existe, sinon par la
// phrase que JARVIS reçoit comme si elle était dite (même chemin que le clavier). Badge en direct dans le coin de certaines cartes ;
// aperçu de la catégorie à droite du cylindre (texte flottant).
// Même repère et même placement que le cylindre au repos : il s'ouvre exactement sur le disque de veille.

import { cylindre } from "./cylindre_etat";
import { CATEGORIES } from "../cylindre_themes";
import { wsRef } from "../ws_link";
import { donnees } from "./donnees_widgets";
import { donneesOutils } from "./donnees_outils";
import { langueActuelle, t } from "../i18n/i18n";

const TAU = Math.PI * 2, CX = 450, BY = 452, RX = 108, HF = 345, K = 0.22, TOP0 = BY - HF;
const ry0 = RX * K;
const NLIG = 8, NCOL = Math.ceil(CATEGORIES.length / NLIG), PAS_COL = TAU / NCOL;   // cartes par colonne, colonnes

/** Commande d'une sous-catégorie : « #id » = bouton historique du carrousel (caché) ; sinon la phrase envoyée à JARVIS. Sans entrée : « sous-catégorie catégorie ». */
const COMMANDES: Record<string, string> = {
  "LOGICIELS|Mises à jour": "#carousel-winget-btn", "LOGICIELS|Désinstaller": "#carousel-uninstaller-btn", "SÉCURITÉ|Antivirus": "#carousel-av-scan-btn",
  "JARVIS|Paramètres": "#settings-button", "JARVIS|Commandes": "#carousel-commands-btn", "JARVIS|Sous-titres": "#subtitle-toggle", "JEUX ET 3D|Gestes": "#gestures-toggle",
  "MUSIQUE|Deezer": "mets Deezer", "MUSIQUE|Pause": "pause la musique", "MUSIQUE|Titre suivant": "titre suivant", "MUSIQUE|Titre précédent": "titre précédent", "MUSIQUE|Identifier": "c'est quoi cette musique",
  "TÉLÉ|Allumer": "allume la télé", "TÉLÉ|Éteindre": "éteins la télé", "TÉLÉ|Muet": "mets la télé en muet",
  "MÉTÉO|Aujourd'hui": "montre-moi la météo", "MÉTÉO|Demain": "météo demain", "MÉTÉO|Semaine": "météo de la semaine", "MÉTÉO|Température": "quelle température fait-il dehors", "MÉTÉO|Pluie": "va-t-il pleuvoir",
  "AGENDA|Calendrier": "montre le calendrier", "AGENDA|Briefing": "ma journée", "AGENDA|Aujourd'hui": "mon agenda aujourd'hui", "AGENDA|Demain": "mon agenda demain",
  "MAIL|Non lus": "lis mes mails non lus", "MAIL|Lire": "lis mes mails", "MAIL|Colis et factures": "où en sont mes colis et factures",
  "SYSTÈME|Capture d'écran": "fais une capture d'écran", "SYSTÈME|Heure et date": "quelle heure est-il", "SYSTÈME|État du PC": "état du PC", "SYSTÈME|Verrouiller": "verrouille l'ordinateur",
  "SYSTÈME|Veille": "mets l'ordinateur en veille", "SYSTÈME|Arrêt": "éteins l'ordinateur", "SYSTÈME|Redémarrage": "redémarre l'ordinateur",
  "JEUX ET 3D|Échecs": "on joue aux échecs", "JEUX ET 3D|Maison 3D": "ouvre la maison 3D", "JEUX ET 3D|Cortex": "ouvre le cortex", "JEUX ET 3D|Explorateur": "ouvre l'explorateur", "JEUX ET 3D|Globe": "montre le globe", "JEUX ET 3D|Vue de Dieu": "active la vue de Dieu",
  "JARVIS|Aide": "aide", "JARVIS|Habitudes": "mes habitudes", "JARVIS|Dépenses IA": "mes quotas",
  "SÉCURITÉ|Journal": "ce que tu as fait aujourd'hui", "SÉCURITÉ|Appareils": "mes appareils appairés", "SÉCURITÉ|Réseau": "montre les connexions réseau",
  // Une phrase (ou un bouton « # ») pour CHAQUE sous-catégorie de cylindre_themes.ts : sans entrée, « sous-catégorie catégorie » partait au LLM (« appareils sécurité » lançait l'agent web).
  // Vérifiées au banc des commandes (scratch/outils_test/banc_chaine.py) : resolver local quand il existe, sinon routeur d'intentions du LLM. Les phrases qui demandent un détail (sujet, nom) font poser la question par JARVIS.
  "MUSIQUE|Flow": "lance mon flow Deezer", "MUSIQUE|Spotify": "lance Spotify", "MUSIQUE|Playlists": "lance ma playlist Deezer", "MUSIQUE|Albums": "ouvre Deezer", "MUSIQUE|Artistes": "ouvre Deezer", "MUSIQUE|Volume": "monte le volume",
  "TÉLÉ|Chaîne": "retour à l'accueil de la télé", "TÉLÉ|Volume": "monte le son de la télé", "TÉLÉ|Applications": "retour à l'accueil de la télé", "TÉLÉ|Netflix": "lance Netflix sur la télé", "TÉLÉ|YouTube": "lance YouTube sur la télé",
  "JEUX|Steam": "ouvre Steam", "JEUX|Bibliothèque": "ouvre ma bibliothèque Steam", "JEUX|Boutique": "ouvre la boutique Steam", "JEUX|Lancer un jeu": "mes jeux Steam", "JEUX|Téléchargements": "ouvre les téléchargements Steam", "JEUX|Mode gaming": "mode gaming",
  "MAISON|Lumières": "#carousel-ha-btn", "MAISON|Prises": "#carousel-ha-btn", "MAISON|Chauffage": "#carousel-ha-btn", "MAISON|Capteurs": "#carousel-ha-btn",
  "ALARMES|Minuteur": "combien de minuteurs sont actifs ?", "ALARMES|Annuler": "annule le minuteur", "ALARMES|Alarme": "liste mes alarmes", "ALARMES|Rappel": "liste mes alarmes",
  "AGENDA|Prochain RDV": "quels sont mes prochains rendez-vous ?", "AGENDA|Ajouter": "crée un événement", "AGENDA|Cette semaine": "mon agenda cette semaine", "AGENDA|Modifier": "modifie un événement", "AGENDA|Supprimer": "supprime un événement",
  "MAIL|Répondre": "réponds au dernier email", "MAIL|Envoyer": "envoie un email", "MAIL|Rechercher": "cherche un email",
  "DOCUMENTS|Créer": "crée un Google Doc", "DOCUMENTS|PDF": "génère un PDF", "DOCUMENTS|Drive": "ouvre mon Google Drive", "DOCUMENTS|Modifier": "écris dans mon Google Doc", "DOCUMENTS|Résumer": "résume le presse-papiers", "DOCUMENTS|Traduire": "traduis ce que j'ai copié",
  "DOCUMENTS|Présentation": "crée une présentation PowerPoint", "DOCUMENTS|Réunion": "démarre la réunion", "DOCUMENTS|Presse-papiers": "résume le presse-papiers", "DOCUMENTS|Dictée": "dicte",
  "SYSTÈME|Volume": "monte le volume", "SYSTÈME|Fichiers": "ouvre mes Documents", "SYSTÈME|Corbeille": "ouvre la corbeille", "SYSTÈME|Applications": "ouvre le gestionnaire de tâches", "SYSTÈME|Sauvegarde": "liste mes sauvegardes",
  "LOGICIELS|Installer": "#carousel-winget-btn", "LOGICIELS|Rechercher": "#carousel-winget-btn", "LOGICIELS|Liste installée": "#carousel-uninstaller-btn", "LOGICIELS|Résidus": "#carousel-uninstaller-btn",
  "SÉCURITÉ|Coffre-fort": "ouvre le coffre-fort",
  "INTERNET|Recherche": "cherche sur internet", "INTERNET|Navigateur": "ouvre Chrome", "INTERNET|Onglets": "quels sont mes onglets ?", "INTERNET|Lire une page": "résume cette page", "INTERNET|Page web": "résume cette page", "INTERNET|Agent web": "où en est l'agent",
  "IMAGES|Générer": "génère une image", "IMAGES|Rechercher": "cherche des images", "IMAGES|Modifier": "retouche une photo", "IMAGES|Afficher": "montre-moi des images de chats", "IMAGES|Fermer": "#image-close", "IMAGES|Enregistrer": "ouvre mes Images",
  "CRÉATION|Site web": "j'aimerais un nouveau site web", "CRÉATION|Code": "ouvre l'éditeur de code", "CRÉATION|Skills": "mes skills", "CRÉATION|Compétences": "liste mes compétences", "CRÉATION|Plugins": "liste mes compétences", "CRÉATION|Éditeur": "ouvre l'éditeur de code", "CRÉATION|Projet": "liste mes projets",
  "DISCORD|Salon": "envoie salut à tous dans le salon annonces", "DISCORD|Message privé": "écris à quelqu'un sur Discord", "DISCORD|Serveur": "ouvre Discord", "DISCORD|WhatsApp": "ouvre WhatsApp",
  "MÉMOIRE|Souvenirs": "montre ma mémoire", "MÉMOIRE|Préférences": "qu'est-ce que tu sais sur moi ?", "MÉMOIRE|Oublier": "montre ma mémoire", "MÉMOIRE|Historique": "pourquoi tu m'as dit ça ?",
  "CUISINE|Recettes": "recette de la ratatouille", "CUISINE|Liste de courses": "affiche ma liste de courses", "CUISINE|Ingrédients": "recette de la ratatouille", "CUISINE|Portions": "recette de la ratatouille", "CUISINE|Étapes": "recette de la ratatouille",
  "JEUX ET 3D|Radar réseau": "affiche le radar réseau",
  "JARVIS|Voix": "teste les voix", "JARVIS|Profil vocal": "#settings-button", "JARVIS|Thème": "#settings-button", "JARVIS|Mode local": "active le mode local", "JARVIS|Micro": "#mic-btn", "JARVIS|Macros": "mes macros", "JARVIS|Langue": "#settings-button", "JARVIS|Téléphone": "#settings-button", "JARVIS|Affichage": "#settings-button",
  "ASSISTANT|Question libre": "j'ai une question", "ASSISTANT|Calcul": "j'ai un calcul à faire", "ASSISTANT|Traduction": "j'ai besoin d'une traduction", "ASSISTANT|Explication": "j'ai besoin d'une explication", "ASSISTANT|Conseil": "j'ai besoin d'un conseil", "ASSISTANT|Définition": "j'ai besoin d'une définition", "ASSISTANT|Blague": "raconte-moi une blague",
  "ALARMES|Liste": "liste mes alarmes", "INTERNET|Actualités": "les actualités",
  "ALARMES|Pomodoro": "lance un pomodoro", "SYSTÈME|Notifications": "lis mes notifications", "SYSTÈME|Annuler": "annule la dernière action",
  "INTERNET|Sujets surveillés": "qu'est-ce que tu surveilles ?", "CRÉATION|Vidéo": "crée une vidéo", "ASSISTANT|Révisions": "interroge-moi",
  "JARVIS|Statistiques": "tes statistiques", "JARVIS|Cartes": "réactive les cartes",
};

const cl = (v: number, a: number, b: number): number => (v < a ? a : v > b ? b : v);
const sm = (v: number): number => { v = cl(v, 0, 1); return v * v * (3 - 2 * v); };
const A = (c: string, a: number): string => `rgba(${c},${a})`;
const hash = (n: number): number => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };
const norm = (s: string): string => s.toUpperCase();

interface Zone { cat: number; sous: number; x0: number; x1: number; y0: number; y1: number; c: number }   // sous = -1 : carte de catégorie

export function initMenuRoue(): void {
  const cylindreCanvas = document.getElementById("cylindre-canvas") as HTMLCanvasElement | null;
  if (!cylindreCanvas) return;
  const cv = document.createElement("canvas");
  cv.id = "menu-canvas";
  document.body.appendChild(cv);
  const g = cv.getContext("2d") as CanvasRenderingContext2D;
  const disque = document.createElement("div");
  disque.id = "menu-disque";
  document.body.appendChild(disque);
  const apercu = document.createElement("div");
  apercu.id = "menu-apercu";
  document.body.appendChild(apercu);

  const icones = CATEGORIES.map((c) => new Path2D(c.icone));

  let ouvert = false, masque = false, sel = 0, ouv = -1, selSous = -1, expand = 0, expandCible = 0, tNiv = 0, tExp = 0, rho = 0;
  let vis = 0;                // visibilité des cartes : retombe vite à 0 dès que le menu est fermé (sinon elles restent sous les cartes de la recherche de la roue)
  let largeur = 0, hauteur = 0, dpr = 1, s = 1, origX = 0, origY = 0, boucle = 0;
  let sx = -1, sy = -1;       // souris, dans le repère du cylindre
  let zones: Zone[] = [];
  let apercuCle = "";
  let survol = false;         // la souris a bougé depuis le dernier défilement : seul alors le survol choisit la carte (sinon il écraserait la molette et les flèches)

  const ajuster = (): void => {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    largeur = window.innerWidth; hauteur = window.innerHeight;
    cv.width = Math.round(largeur * dpr); cv.height = Math.round(hauteur * dpr);
    const baseY = hauteur * 0.74;
    s = cl(Math.min((baseY - 130) / (HF + 50), largeur / 1000), 0.45, 1.6);
    origX = largeur / 2 - CX * s; origY = baseY - BY * s;
    const w = 2 * RX * s * 1.25, h = 2 * ry0 * s * 2.4;
    Object.assign(disque.style, { left: `${largeur / 2 - w / 2}px`, top: `${baseY - h / 2}px`, width: `${w}px`, height: `${h}px` });
    Object.assign(apercu.style, { left: `${largeur / 2 + (RX + 70) * s}px`, top: `${origY + (TOP0 + 110) * s}px` });
  };
  ajuster();
  window.addEventListener("resize", ajuster);

  const col = (i: number): number => Math.floor(i / NLIG);
  const angleCol = (i: number): number => -col(i) * PAS_COL;

  /** Badge en direct d'une catégorie (vide si rien à dire) : [texte, ok]. */
  const badgeDe = (nom: string): [string, boolean] | null => {
    if (nom === "MUSIQUE") return donnees.musique.hors ? null : donnees.musique.joue ? [t("EN LECTURE"), true] : [t("EN PAUSE"), false];
    if (nom === "LOGICIELS") {
      const n = document.getElementById("winget-count-badge");
      const v = n && !n.classList.contains("hidden") ? (n.textContent ?? "").trim() : "";
      return v && v !== "0" ? [`${v} ${t("MAJ")}`, false] : null;
    }
    if (nom === "ALARMES") { const n = donneesOutils.alarmes?.length ?? 0; return n ? [`${n}`, false] : null; }
    if (nom === "AGENDA") { const n = donnees.agenda?.length ?? 0; return n ? [`${n} ${t("RDV")}`, false] : null; }
    if (nom === "MÉTÉO") { const m = donnees.meteo.local ?? donnees.meteo.monistrol; return m ? [`${Math.round(m.temp)}°`, true] : null; }
    return null;
  };

  // ── Carte en bande courbe (même construction que la recherche vocale) : texte et icône plaqués tranche par tranche ──
  const textures = new Map<string, HTMLCanvasElement>();
  interface Opts { demi: number; R: number; dep: number; titre: string; sous: string; gi: number; sel: number; fs: number; badge: [string, boolean] | null; hl?: number }
  function texture(o: Opts): HTMLCanvasElement {
    const cle = `${langueActuelle()}|${o.gi}|${o.titre}|${o.sous}|${Math.round(o.demi * 100)}|${o.sel > 0.5 ? 1 : 0}|${o.fs}|${o.badge ? o.badge.join("") : ""}|${o.hl ?? ""}`, dej = textures.get(cle);
    if (dej) return dej;
    const k = 3, wl = Math.max(40, Math.round(2 * o.demi * o.R)), hl = o.hl ?? 28, c = document.createElement("canvas");   // carte serrée : dessinée à sa hauteur (pas écrasée), titre seul au milieu
    c.width = wl * k; c.height = hl * k;
    const x = c.getContext("2d") as CanvasRenderingContext2D;
    x.scale(k, k);
    x.save(); x.translate(11 - 6, hl / 2 - hl * 0.29); x.scale((hl * 0.58) / 24, (hl * 0.58) / 24);
    x.lineWidth = 1.4 / ((hl * 0.58) / 24); x.lineCap = "round"; x.lineJoin = "round"; x.strokeStyle = o.sel > 0.5 ? "#ffffff" : "#bfeaff"; x.stroke(icones[o.gi]); x.restore();
    const lsx = x as unknown as { letterSpacing: string };
    lsx.letterSpacing = "1px"; x.fillStyle = "#fff"; x.font = `600 ${o.fs}px Orbitron,Consolas,monospace`; x.textBaseline = "middle"; x.textAlign = "left"; x.fillText(o.titre, 24, o.hl ? hl / 2 : hl / 2 - hl * 0.12);
    lsx.letterSpacing = "0.6px"; x.fillStyle = "rgba(130,225,255,.9)"; x.font = "600 6.5px Rajdhani,Consolas,monospace"; if (!o.hl) x.fillText(o.sous, 24, hl / 2 + hl * 0.28);
    if (o.badge) {   // dans le coin haut droit de la carte, sans toucher au titre
      lsx.letterSpacing = "0.5px"; x.font = "700 6px Rajdhani,Consolas,monospace";
      const bw = x.measureText(o.badge[0]).width + 12, bx = wl - bw - 6, by = 2, ok = o.badge[1];
      x.fillStyle = ok ? "rgba(40,255,150,.18)" : "rgba(255,170,40,.2)"; x.strokeStyle = ok ? "#3dff9a" : "#ffb02e"; x.lineWidth = 0.6;
      x.beginPath(); x.roundRect(bx, by, bw, 9, 4.5); x.fill(); x.stroke();
      x.fillStyle = ok ? "#3dff9a" : "#ffb02e"; x.beginPath(); x.arc(bx + 5, by + 4.5, 1.4, 0, TAU); x.fill();
      x.fillStyle = ok ? "#b8ffd9" : "#ffe0b0"; x.textBaseline = "middle"; x.fillText(o.badge[0], bx + 9, by + 4.8);
    }
    textures.set(cle, c);
    return c;
  }

  function bande(th: number, y: number, h: number, a: number, o: Opts, z: { cat: number; sous: number } | null): void {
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
    const q = o.sel, fg = g.createLinearGradient(xa, 0, Math.max(xb, xa + 1), 0);
    if (avant) {
      fg.addColorStop(0, A(`${10 + 16 * q},${40 + 60 * q},${150 + 105 * q}`, 0.5 + 0.28 * q)); fg.addColorStop(1, A(`${4 + 4 * q},${18 + 28 * q},${80 + 110 * q}`, 0.34 + 0.26 * q));
    } else { fg.addColorStop(0, "rgba(8,26,100,.7)"); fg.addColorStop(1, "rgba(4,14,66,.55)"); }
    g.fillStyle = fg; g.fill();
    g.strokeStyle = avant ? A(`${70 + 146 * q},${165 + 83 * q},255`, 0.8 + 0.2 * q) : "rgba(60,140,255,.55)"; g.lineWidth = 0.7 + 0.5 * q;
    if (q > 0.5) { g.shadowColor = "#00e5ff"; g.shadowBlur = 14 * q; }
    g.stroke(); g.shadowBlur = 0;
    if (avant) {
      g.strokeStyle = q > 0.5 ? "#fff" : "rgba(130,215,255,.95)"; g.lineWidth = 1;
      g.beginPath(); g.moveTo(haut[0][0] + 4, haut[0][1]); for (let j = 1; j <= Math.floor(N * 0.55); j++) g.lineTo(haut[j][0], haut[j][1]); g.stroke();
      g.strokeStyle = "rgba(0,229,255,.9)"; g.lineWidth = 1.2; g.beginPath(); g.moveTo(haut[N][0] - 3, haut[N][1] + 5); g.lineTo(bas[N][0] - 3, bas[N][1] - 6); g.stroke();
    }
    if (h > 12) {
      const tx = texture(o), M = Math.max(10, Math.round((o.demi * 2 * o.R) / 2.2)), hSrc = tx.height;
      for (let j = 0; j < M; j++) {
        const p0 = phiL + (j / M) * 2 * o.demi, p1 = phiL + ((j + 1) / M) * 2 * o.demi, pm = (p0 + p1) / 2, cm = Math.cos(pm);
        if (cm <= 0.03) continue;
        g.globalAlpha = a * sm((cm - 0.03) / 0.4) * (0.55 + 0.45 * cm);
        const x0 = CX + o.R * Math.sin(p0), x1 = CX + o.R * Math.sin(p1);
        g.drawImage(tx, (j / M) * tx.width, 0, tx.width / M, hSrc, Math.min(x0, x1), y + o.dep * (cm - c), Math.abs(x1 - x0) + 0.6, h);
      }
    }
    g.restore();
    if (z && (avant || z.sous < 0)) zones.push({ cat: z.cat, sous: z.sous, x0: c > 0.5 ? xa : xa - 12, x1: c > 0.5 ? xb : xb + 12, y0: y, y1: y + h, c });
  }

  function dessiner(tt: number): void {
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height);
    g.setTransform(dpr * s, 0, 0, dpr * s, dpr * origX, dpr * origY);
    zones = [];
    const aff = sm((cylindre.cylindreOuvert() - 0.88) / 0.12) * vis;   // les cartes se posent quand le cylindre est dressé
    if (aff <= 0.005) return;
    const ch = 28, hb = ch - 3, gap = (HF - 2 * ry0 - 46 - ch) / (NLIG - 1);
    const clipHaut = TOP0 + ry0 * 0.6 + 4, clipBas = BY - ry0 - 12, R = RX * 0.9, DEP = ry0 * 0.9, y0 = TOP0 + ry0 + 22;
    const pivot = (x: number): number => 1 - Math.pow(1 - cl(x / 0.38, 0, 1), 3);
    const fondu = (yy: number): number => cl((yy + hb / 2 - clipHaut) / (gap * 0.8), 0, 1) * cl((clipBas - (yy + hb / 2)) / (gap * 0.8), 0, 1);
    const colO = ouv >= 0 ? col(ouv) : -1, rs = ouv >= 0 ? ouv - colO * NLIG : 0, sousO = ouv >= 0 ? CATEGORIES[ouv].sous : [];
    // Toutes les sous-catégories tiennent sous leur catégorie : elle monte à la première ligne s'il le faut, puis les cartes se resserrent
    const nS = sousO.length, place = clipBas - y0 - 0.6 * gap - hb / 2, haut = (nS + 1) * gap <= place ? Math.min(rs, 1) : 0;
    const gS = nS > 1 ? Math.min(gap, (place - (haut + 1) * gap) / (nS - 1)) : gap;   // la première reste à un rang entier sous sa catégorie
    const defil = (ouv >= 0 ? rs - haut : 0) * gap * expand;
    const elements: { z: number; f: () => void }[] = [];
    CATEGORIES.forEach((cat, i) => {
      const cl_ = col(i), r = i - cl_ * NLIG, p = pivot(tt - tNiv - 0.08 - r * 0.045 - cl_ * 0.1);
      if (p <= 0) return;
      const dth = (hash(i * 7.3) - 0.5) * 0.3, demi = 0.72 + hash(i * 3.1) * 0.3, dh = 0.82 + hash(i * 5.9) * 0.36;
      const th = cl_ * PAS_COL + rho + dth - (1 - p) * (Math.PI / 2);
      const yy0 = cl_ === colO ? y0 + r * gap - defil + (r > rs ? expand * (gap + (nS - 1) * gS) : 0) : y0 + r * gap, hc = hb * dh, y = yy0 + (hb - hc) / 2;
      const a = aff * cl(p * 3, 0, 1) * fondu(y), estSel = i === sel || i === ouv;
      if (a <= 0.01) return;
      const o: Opts = { demi, R, dep: DEP, titre: t(cat.nom), sous: cat.sous.slice(0, 2).map((k) => norm(t(k.nom))).join(" · "), gi: i, sel: estSel ? 1 : 0, fs: 9.5, badge: badgeDe(cat.nom) };
      elements.push({ z: Math.cos(th), f: () => bande(th, y, hc, a, o, { cat: i, sous: -1 }) });
    });
    if (ouv >= 0 && expand > 0.01) sousO.forEach((sub, i) => {
      const p = expandCible ? pivot(tt - tExp - 0.1 - i * 0.09) : 1;
      if (p <= 0) return;
      const th = colO * PAS_COL + rho + 0.3 - (1 - p) * (Math.PI / 2), y = y0 + rs * gap - defil + (gap + i * gS) * expand, a = aff * cl(p * 3, 0, 1) * fondu(y) * Math.min(1, expand * 3);
      if (a <= 0.01) return;
      const o: Opts = { demi: 0.7, R, dep: DEP, titre: norm(t(sub.nom)), sous: t(CATEGORIES[ouv].nom), gi: ouv, sel: i === selSous ? 1 : 0, fs: 8.5, badge: null };
      const hs = Math.min(hb - 2, gS - 1);
      if (hs < 20) { o.hl = Math.round(hs); o.fs = Math.min(8.5, o.hl * 0.75); }
      elements.push({ z: Math.cos(th), f: () => bande(th, y, hs, a, o, { cat: ouv, sous: i }) });
    });
    g.save(); g.beginPath(); g.rect(CX - RX - 6, clipHaut, 2 * RX + 12, clipBas - clipHaut); g.clip();
    elements.sort((u, v) => u.z - v.z).forEach((e) => e.f());
    g.restore();
    // position dans la roue
    g.save(); g.globalAlpha = aff * 0.8; g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = "#8fe4ff"; g.font = "600 6.5px Rajdhani,Consolas,monospace";
    (g as unknown as { letterSpacing: string }).letterSpacing = "2px"; g.fillText(`${String(sel + 1).padStart(2, "0")} / ${CATEGORIES.length}`, CX, BY - ry0 - 2); g.restore();
  }

  function majApercu(): void {
    const i = ouv >= 0 ? ouv : sel, cat = CATEGORIES[i], b = badgeDe(cat.nom), cle = `${langueActuelle()}|${i}|${ouv}|${selSous}|${b ? b.join("") : ""}|${ouvert}`;
    if (cle === apercuCle) return;
    apercuCle = cle;
    const esc = (v: string): string => v.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
    const lignes = cat.sous.map((k, j) => `<li class="${ouv >= 0 && j === selSous ? "on" : ""}">${esc(t(k.nom))}</li>`).join("");
    apercu.innerHTML = `<div class="ma-titre">${esc(t("APERÇU"))} · ${esc(t(cat.nom))}</div>${b ? `<div class="ma-live ${b[1] ? "ok" : ""}">${esc(b[0])}</div>` : ""}<ul>${lignes}</ul>`
      + `<div class="ma-aide">${esc(t("CLIC : OUVRIR · MOLETTE : TOURNER · ÉCHAP : FERMER"))}</div>`;
  }

  function image(ms: number): void {
    boucle = requestAnimationFrame(image);
    expand += (expandCible - expand) * 0.18;
    vis += ((ouvert ? 1 : 0) - vis) * 0.4; if (!ouvert && vis < 0.01) vis = 0;
    if (expandCible === 0 && expand < 0.02) { expand = 0; ouv = -1; selSous = -1; }
    // Plus court chemin modulo un tour : de la dernière colonne à la première, la roue continue dans le même sens au lieu de refaire tout le tour à l'envers
    rho += (((angleCol(ouv >= 0 ? ouv : sel) - rho + Math.PI) % TAU + TAU) % TAU - Math.PI) * 0.14;
    if (ouvert && cylindre.modeActuel() !== "menu") fermer(false);   // la voix ou un panneau reprend la main
    if (ouvert && sx >= 0 && survol) {
      const z = zones.filter((q) => sx >= q.x0 && sx <= q.x1 && sy >= q.y0 && sy <= q.y1).sort((u, v) => v.c - u.c)[0];
      if (z && z.c > 0.5) { if (z.sous < 0) { if (ouv < 0) sel = z.cat; } else selSous = z.sous; }
    }
    dessiner(ms / 1000);
    if (ouvert) majApercu();
    apercu.classList.toggle("visible", ouvert && vis > 0.6);
    if (!ouvert && (cylindre.cylindreOuvert() < 0.02 || vis === 0)) { cancelAnimationFrame(boucle); boucle = 0; }
  }

  function ouvrir(): void {
    if (ouvert || masque) return;
    ouvert = true; vis = 1; ouv = -1; selSous = -1; expand = 0; expandCible = 0; tNiv = performance.now() / 1000 + 0.6; apercuCle = "";
    cv.style.pointerEvents = "auto"; disque.style.display = "none"; cylindre.setMenu(true);
    if (!boucle) boucle = requestAnimationFrame(image);
  }

  function fermer(retour = true): void {
    if (!ouvert) return;
    ouvert = false; cv.style.pointerEvents = "none"; cylindre.setMenu(false); apercu.classList.remove("visible");
    if (retour) disque.style.display = "block";
  }

  function retour(): void { if (ouv >= 0 && expandCible === 1) { expandCible = 0; sx = -1; } else fermer(); }

  /** Lance une sous-catégorie : bouton historique du carrousel (après la recherche de la roue) ou phrase envoyée à JARVIS. */
  function executer(ci: number, si: number): void {
    const cat = CATEGORIES[ci], sub = cat.sous[si], cmd = COMMANDES[`${cat.nom}|${sub.nom}`] ?? `${sub.nom} ${cat.nom}`.toLowerCase();
    fermer();
    if (cmd.startsWith("#")) {
      const bouton = document.getElementById(cmd.slice(1));
      window.setTimeout(() => { cylindre.sauterProchaineRecherche(); bouton?.click(); }, 320);
    } else window.setTimeout(() => { if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(JSON.stringify({ type: "user_input", text: cmd })); }, 320);
  }

  function basculer(ci: number): void {
    sel = ci; sx = -1;
    if (ci === ouv && expandCible === 1) { expandCible = 0; return; }
    ouv = ci; selSous = -1; expand = 0; expandCible = 1; tExp = performance.now() / 1000;
  }

  const pointer = (e: MouseEvent): void => { sx = (e.clientX - origX) / s; sy = (e.clientY - origY) / s; };
  let tDefil = 0;   // dernier défilement (molette / flèches) : pendant 700 ms, bouger la souris ne reprend pas la main sur la sélection
  cv.addEventListener("mousemove", () => { if (performance.now() - tDefil > 700) survol = true; });
  const sousVue = (): number => (ouv >= 0 ? CATEGORIES[ouv].sous.length : 0);
  cv.addEventListener("mousemove", pointer);
  cv.addEventListener("mouseleave", () => { sx = -1; });
  cv.addEventListener("click", (e) => {
    pointer(e);
    const z = zones.filter((q) => sx >= q.x0 && sx <= q.x1 && sy >= q.y0 && sy <= q.y1).sort((u, v) => v.c - u.c)[0];
    if (!z) { retour(); return; }
    if (z.c <= 0.5) {   // carte sur le côté ou au dos du cylindre : la roue tourne pour la ramener de face (un deuxième clic l'ouvre)
      if (ouv >= 0) { expandCible = 0; ouv = -1; selSous = -1; expand = 0; }
      sel = z.cat; sx = -1; return;
    }
    if (z.sous >= 0) executer(z.cat, z.sous); else basculer(z.cat);
  });
  cv.addEventListener("contextmenu", (e) => { e.preventDefault(); retour(); });
  const avancer = (d: number): void => {
    survol = false; tDefil = performance.now();
    if (ouv >= 0 && expandCible === 1) { const n = sousVue(); selSous = n ? (selSous + d + n) % n : -1; }
    else sel = (sel + d + CATEGORIES.length) % CATEGORIES.length;
  };
  cv.addEventListener("wheel", (e) => { e.preventDefault(); avancer(e.deltaY > 0 ? 1 : -1); }, { passive: false });
  document.addEventListener("keydown", (e) => {
    if (!ouvert) return;
    if (e.key === "Escape") { retour(); e.preventDefault(); }
    else if (e.key === "ArrowUp" || e.key === "ArrowDown") { avancer(e.key === "ArrowDown" ? 1 : -1); e.preventDefault(); }
    else if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && ouv < 0) { sel = (sel + (e.key === "ArrowRight" ? NLIG : -NLIG) + CATEGORIES.length) % CATEGORIES.length; e.preventDefault(); }
    else if (e.key === "Enter") { if (ouv >= 0 && expandCible === 1 && selSous >= 0) executer(ouv, selSous); else basculer(sel); e.preventDefault(); }
  });
  disque.addEventListener("click", ouvrir);

  // Le disque n'est cliquable que lorsque le cylindre est au repos et que le HUD est affiché
  window.setInterval(() => {
    const visible = !ouvert && !masque && cylindre.modeActuel() === "veille" && !document.body.classList.contains("loading");
    disque.style.display = visible ? "block" : "none";
  }, 250);

  // Commande vocale « ouvre / ferme le cylindre » : l'ouverture attend que le cylindre soit revenu au repos (la voix le tient en écoute / parole)
  let attente = 0;
  const commande = (o: boolean): void => {
    window.clearInterval(attente); attente = 0;
    if (!o) { fermer(); return; }
    let essais = 0;
    const tenter = (): boolean => {
      if (ouvert) return true;
      if (masque || ++essais > 100) return true;
      if (cylindre.modeActuel() !== "veille" || document.body.classList.contains("loading")) return false;
      ouvrir(); return true;
    };
    if (!tenter()) attente = window.setInterval(() => { if (tenter()) { window.clearInterval(attente); attente = 0; } }, 200);
  };

  (window as unknown as { _menuRoue?: { masquer: (m: boolean) => void; commande: (o: boolean) => void } })._menuRoue = {
    masquer(m: boolean): void { masque = m; if (m) fermer(false); },
    commande,
  };
}

/** Cache (ou rend) le menu : vues 3D plein écran, etc. */
export function masquerMenuRoue(m: boolean): void {
  (window as unknown as { _menuRoue?: { masquer: (m: boolean) => void } })._menuRoue?.masquer(m);
}

/** Ouvre (ou ferme) le cylindre à catégories, comme un clic sur le disque de veille. */
export function commanderMenuRoue(ouvrir: boolean): void {
  (window as unknown as { _menuRoue?: { commande: (o: boolean) => void } })._menuRoue?.commande(ouvrir);
}
