// Appli téléphone de JARVIS : télécommande légère (texte, tuiles, alertes, confirmations). Le HUD complet reste sur le PC.
import "../distant/distant.css";
import { formulaireAppairage, ouvrirLiaison, type EtatLiaison, type Liaison } from "../distant/liaison";

const TUILES: { libelle: string; phrase?: string; musique?: boolean }[] = [
  { libelle: "Ma journée", phrase: "ma journée" },
  { libelle: "Mes mails", phrase: "lis-moi mes mails non lus" },
  { libelle: "Mes colis", phrase: "où en sont mes colis" },
  { libelle: "Météo", phrase: "quelle est la météo" },
  { libelle: "Alarmes", phrase: "quelles sont mes alarmes" },
  { libelle: "Musique", musique: true },
];
const MAX_LIGNES = 4;

const app = document.getElementById("app")!;
app.innerHTML = `
<header class="entete"><span>Jarvis</span><span id="etat" class="etat">Connexion</span></header>
<main>
  <div class="orbe" id="orbe" data-etat="idle" aria-hidden="true"><div></div></div>
  <section class="verre" id="reponse" aria-live="polite"><p>En attente de JARVIS.</p></section>
  <div class="tuiles" id="tuiles"></div>
  <section class="alertes" id="alertes" aria-label="Alertes"></section>
  <section id="zone-appairage"></section>
  <p class="aide">Pour l'installer : dans Safari, Partager puis « Sur l'écran d'accueil » ; dans Chrome, menu puis « Installer l'application ».</p>
</main>
<form class="saisie" id="saisie">
  <input id="champ" type="text" placeholder="Écrire à Jarvis" autocomplete="off" enterkeyhint="send" aria-label="Message pour JARVIS" />
  <button type="button" id="stop" aria-label="Faire taire JARVIS">Stop</button>
  <button type="submit" class="primaire" aria-label="Envoyer">Envoyer</button>
</form>
<div class="voile" id="confirmation" hidden>
  <div class="verre boite" role="alertdialog" aria-labelledby="conf-texte">
    <p id="conf-texte"></p>
    <div class="actions"><button type="button" id="conf-non">Non</button><button type="button" id="conf-oui" class="primaire">Oui</button></div>
  </div>
</div>`;

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const etatEl = $("etat"), orbe = $("orbe"), reponse = $("reponse"), alertes = $("alertes"), zoneAppairage = $("zone-appairage");
const champ = $<HTMLInputElement>("champ"), confirmation = $("confirmation"), confTexte = $("conf-texte");
let confId: string | null = null;

function ajouterLigne(texte: string, moi = false): void {
  const p = document.createElement("p");
  if (moi) p.className = "moi";
  p.textContent = texte;
  if (reponse.children.length === 1 && reponse.firstElementChild?.textContent === "En attente de JARVIS.") reponse.replaceChildren();
  reponse.append(p);
  while (reponse.children.length > MAX_LIGNES) reponse.firstElementChild?.remove();
}

function ajouterAlerte(titre: string, texte: string, dureeMs: number): void {
  const carte = document.createElement("div");
  carte.className = "verre";
  const b = document.createElement("b");
  b.textContent = titre;
  carte.append(b, document.createTextNode(texte));
  alertes.prepend(carte);
  setTimeout(() => carte.remove(), Math.min(Math.max(dureeMs, 5000), 60000));
  while (alertes.children.length > 3) alertes.lastElementChild?.remove();
}

function surEtat(e: EtatLiaison, detail?: string): void {
  const textes: Record<EtatLiaison, string> = { connexion: "Connexion…", en_ligne: "En ligne", hors_ligne: "Hors ligne", appairage: "Non appairé" };
  etatEl.textContent = textes[e];
  etatEl.classList.toggle("hors", e === "hors_ligne" || e === "appairage");
  if (e === "appairage") zoneAppairage.replaceChildren(formulaireAppairage(liaison, detail));
  else zoneAppairage.replaceChildren();
}

function fermerConfirmation(): void { confId = null; confirmation.hidden = true; }

function surMessage(m: any): void {
  if (typeof m.state === "string") orbe.dataset.etat = m.state;
  if (m.action === "jarvis_text" && typeof m.text === "string") ajouterLigne(m.text);
  else if (m.action === "ctx_card") ajouterAlerte(String(m.title || "Information"), String(m.text || ""), Number(m.duration) || 12000);
  else if (m.type === "confirm_request" && m.id) {
    confId = String(m.id);
    confTexte.textContent = String(m.message || "Confirmer cette action ?");
    confirmation.hidden = false;
  } else if (m.type === "confirm_closed" && String(m.id) === confId) fermerConfirmation();
}

function repondre(confirme: boolean): void {
  if (confId) liaison.envoyer({ type: "confirm_response", id: confId, confirmed: confirme });
  fermerConfirmation();
}

function envoyerTexte(texte: string): void {
  const t = texte.trim();
  if (!t) return;
  ajouterLigne(t, true);
  liaison.envoyer({ type: "user_input", text: t });
}

const tuiles = $("tuiles");
for (const t of TUILES) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = t.libelle;
  b.addEventListener("click", () => (t.musique ? liaison.envoyer({ type: "music_control", action: "toggle" }) : envoyerTexte(t.phrase!)));
  tuiles.append(b);
}
$("saisie").addEventListener("submit", (e) => { e.preventDefault(); envoyerTexte(champ.value); champ.value = ""; });
$("stop").addEventListener("click", () => liaison.envoyer({ type: "stop_audio" }));
$("conf-oui").addEventListener("click", () => repondre(true));
$("conf-non").addEventListener("click", () => repondre(false));

const liaison: Liaison = ouvrirLiaison({ surMessage, surEtat });
