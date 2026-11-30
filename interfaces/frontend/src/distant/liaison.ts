// Liaison WebSocket des pages légères (appli téléphone, tableau de bord) : jeton d'appareil, appairage par code, reconnexion.
// Sur le PC lui-même (localhost) le serveur ne demande rien ; ailleurs (wifi, Tailscale) le premier message doit être « auth » ou « appairer ».

import { CanalRelais, lireAdresseRelais, lireRelais } from "./relais";

export type EtatLiaison = "connexion" | "appairage" | "en_ligne" | "hors_ligne";

export interface Liaison {
  envoyer(msg: Record<string, unknown>): void;
  appairer(code: string, nom: string): void;
  oublier(): void;
}

interface Options {
  surMessage(m: any): void;
  surEtat(e: EtatLiaison, detail?: string): void;
}

/** Ce que liaison.ts utilise d'un WebSocket : le vrai, ou le canal chiffré du Remote Control (relais.ts). */
interface Prise {
  readyState: number;
  send(donnees: string): void;
  close(): void;
  addEventListener(type: string, fn: (e: any) => void): void;
}

const CLE_JETON = "jarvis_jeton";
const HOTES_LOCAUX = ["localhost", "127.0.0.1", "[::1]", "::1"];

function lireJeton(): string | null {
  try { return localStorage.getItem(CLE_JETON); } catch { return null; }
}
function ecrireJeton(j: string | null): void {
  try { if (j) localStorage.setItem(CLE_JETON, j); else localStorage.removeItem(CLE_JETON); } catch { /* stockage indisponible : l'appareil sera à réappairer */ }
}

/** Code d'appairage du fragment de l'adresse (#code=12345678), retiré de la barre d'adresse après lecture. */
function codeDansAdresse(): string | null {
  const m = location.hash.match(/[#&](?:code|c)=(\d{8})/);
  if (m) history.replaceState(null, "", location.pathname + location.search);
  return m ? m[1] : null;
}

export function nomAppareilParDefaut(): string {
  const ua = navigator.userAgent;
  if (/iPad/.test(ua)) return "iPad";
  if (/iPhone/.test(ua)) return "iPhone";
  if (/Android/.test(ua)) return /Mobile/.test(ua) ? "Téléphone Android" : "Tablette Android";
  return "Appareil";
}

export function ouvrirLiaison(opts: Options): Liaison {
  const rel = lireAdresseRelais() ?? lireRelais();   // page ouverte par le relais du Remote Control (à lire avant que le code soit retiré de l'adresse)
  const local = !rel && HOTES_LOCAUX.includes(location.hostname);
  const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.hostname}:8765`;
  let ws: Prise | null = null;
  let codeEnAttente = codeDansAdresse();
  let nomEnAttente = nomAppareilParDefaut();
  let dernier: "jeton" | "code" = "jeton";   // ce que la dernière connexion a présenté au serveur
  let refuse = false;       // le serveur a refusé le jeton ou le code : on attend un nouveau code, sans reboucler
  let minuteur: ReturnType<typeof setTimeout> | null = null;

  function ouvrir(): void {
    if (minuteur) { clearTimeout(minuteur); minuteur = null; }
    opts.surEtat("connexion");
    ws = rel ? new CanalRelais(rel) : new WebSocket(url);
    ws.addEventListener("open", () => {
      if (local) { opts.surEtat("en_ligne"); return; }
      const jeton = lireJeton();
      if (jeton) {   // le jeton d'abord : une vieille adresse avec un code déjà utilisé ne doit pas casser un appareil déjà appairé
        dernier = "jeton";
        ws!.send(JSON.stringify({ type: "auth", jeton }));
      } else if (codeEnAttente) {
        dernier = "code";
        ws!.send(JSON.stringify({ type: "appairer", code: codeEnAttente, nom: nomEnAttente }));
        codeEnAttente = null;
      } else {
        opts.surEtat("appairage");   // le serveur attend un premier message qui ne viendra qu'avec un code saisi
      }
    });
    ws.addEventListener("message", (e: MessageEvent) => {
      let m: any;
      try { m = JSON.parse(e.data as string); } catch { return; }
      if (m.action === "relais_hote_absent") { opts.surEtat("hors_ligne", "PC injoignable : JARVIS est éteint ou n'est pas connecté au relais."); return; }
      if (m.action === "appairage_ok" && typeof m.jeton === "string") { ecrireJeton(m.jeton); return; }
      if (m.action === "auth_ok") { refuse = false; opts.surEtat("en_ligne", m.nom); return; }
      if (m.action === "auth_refuse") {
        ecrireJeton(null);
        if (dernier === "jeton" && codeEnAttente) return;   // jeton périmé mais un code attend : le serveur ferme, la reconnexion repart avec le code
        refuse = true;
        opts.surEtat("appairage", "Code ou appareil refusé. Demandez un nouveau QR code sur le PC.");
        return;
      }
      opts.surMessage(m);
    });
    ws.addEventListener("close", () => {
      if (refuse) return;
      opts.surEtat(lireJeton() || local ? "hors_ligne" : "appairage");
      minuteur = setTimeout(ouvrir, codeEnAttente ? 200 : 2500);
    });
  }

  ouvrir();
  // iOS coupe la connexion d'une page en arrière-plan sans toujours le signaler : on se reconnecte au retour au premier plan et au retour du réseau.
  const relancer = () => { if (!refuse && (!ws || ws.readyState > 1)) ouvrir(); };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) relancer(); });
  window.addEventListener("online", relancer);
  return {
    envoyer(msg) { if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(msg)); },
    appairer(code, nom) {
      codeEnAttente = code.replace(/\D/g, "");
      nomEnAttente = nom.trim() || nomAppareilParDefaut();
      refuse = false;
      if (ws && ws.readyState < 2) ws.close();   // connexion encore ouverte : sa fermeture relance avec le code
      else ouvrir();                              // déjà fermée (refus du serveur) : on repart tout de suite
    },
    oublier() { ecrireJeton(null); location.reload(); },
  };
}

/** Formulaire de saisie du code (affiché tant que l'appareil n'est pas appairé). */
export function formulaireAppairage(liaison: Liaison, message?: string): HTMLElement {
  const f = document.createElement("form");
  f.className = "appairage";
  const info = document.createElement("p");
  info.textContent = message || "Sur le PC, dites « appaire mon téléphone », puis scannez le QR code ou saisissez le code à 8 chiffres.";
  const code = document.createElement("input");
  code.inputMode = "numeric"; code.autocomplete = "off"; code.maxLength = 9; code.placeholder = "Code à 8 chiffres"; code.setAttribute("aria-label", "Code d'appairage");
  const nom = document.createElement("input");
  nom.value = nomAppareilParDefaut(); nom.maxLength = 40; nom.setAttribute("aria-label", "Nom de cet appareil");
  const ok = document.createElement("button");
  ok.type = "submit"; ok.textContent = "Appairer";
  f.append(info, code, nom, ok);
  f.addEventListener("submit", (e) => {
    e.preventDefault();
    if (code.value.replace(/\D/g, "").length === 8) liaison.appairer(code.value, nom.value);
    else info.textContent = "Le code comporte 8 chiffres.";
  });
  return f;
}
