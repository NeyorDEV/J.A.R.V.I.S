// Tableau de bord de JARVIS pour un deuxième écran (ou une vieille tablette) : lecture seule, aucune commande envoyée.
// Ouvert sur le PC : http://localhost:5173/tableau.html. Ailleurs : mêmes règles d'appairage que le téléphone.
import "../distant/distant.css";
import { formulaireAppairage, ouvrirLiaison, type EtatLiaison, type Liaison } from "../distant/liaison";

const MAX_JOURNAL = 8;
const MAX_ALERTES = 5;

const app = document.getElementById("app")!;
app.innerHTML = `
<header class="entete"><span>Jarvis · Tableau de bord</span><span id="etat" class="etat">Connexion</span></header>
<main id="panneaux">
  <section class="verre panneau" aria-label="Heure"><h2>Heure</h2><p class="grand" id="heure">--:--</p><p class="doux" id="date"></p></section>
  <section class="verre panneau" aria-label="Météo"><h2>Météo</h2><p class="grand" id="meteo-temp">--</p><p id="meteo-desc">En attente des données.</p><p class="doux" id="meteo-det"></p></section>
  <section class="verre panneau" aria-label="Musique"><h2>Musique</h2><p class="grand" id="musique-etat">--</p><p id="musique-titre"></p><p class="doux" id="musique-artiste"></p></section>
  <section class="verre panneau" aria-label="Minuteur"><h2>Minuteur</h2><p class="grand" id="minuteur">Aucun</p></section>
  <section class="verre panneau large" aria-label="Alertes"><h2>Alertes</h2><div class="journal" id="alertes"><p class="doux">Aucune alerte.</p></div></section>
  <section class="verre panneau large" aria-label="Journal"><h2>Journal des échanges</h2><div class="journal" id="journal"><p class="doux">En attente de JARVIS.</p></div></section>
</main>
<div id="zone-appairage"></div>`;

const $ = (id: string) => document.getElementById(id)!;
let finMinuteur: number | null = null;

const hhmm = (d = new Date()) => d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });

function ajouter(conteneur: HTMLElement, texte: string, max: number): void {
  if (conteneur.firstElementChild?.classList.contains("doux")) conteneur.replaceChildren();
  const p = document.createElement("p");
  const t = document.createElement("time");
  t.textContent = hhmm();
  p.append(t, document.createTextNode(texte));
  conteneur.prepend(p);
  while (conteneur.children.length > max) conteneur.lastElementChild?.remove();
}

function surEtat(e: EtatLiaison, detail?: string): void {
  const textes: Record<EtatLiaison, string> = { connexion: "Connexion…", en_ligne: "En ligne", hors_ligne: "Hors ligne", appairage: "Non appairé" };
  $("etat").textContent = textes[e];
  $("etat").classList.toggle("hors", e === "hors_ligne" || e === "appairage");
  const zone = $("zone-appairage");
  if (e === "appairage") zone.replaceChildren(formulaireAppairage(liaison, detail));
  else zone.replaceChildren();
}

function majMeteo(w: any): void {
  $("meteo-temp").textContent = `${Math.round(Number(w.temp))}°`;
  $("meteo-desc").textContent = `${w.city ?? ""} · ${w.desc ?? ""}`;
  $("meteo-det").textContent = `Min ${Math.round(Number(w.min))}° · Max ${Math.round(Number(w.max))}° · Vent ${Math.round(Number(w.wind))} km/h`;
}

function surMessage(m: any): void {
  if (m.action === "weather_update" && m.weather && m.weather_type === "local") majMeteo(m.weather);
  else if (m.action === "music_update" && m.data) {
    $("musique-etat").textContent = m.data.status === "Playing" ? "Lecture" : m.data.status === "Paused" ? "Pause" : "Arrêt";
    $("musique-titre").textContent = String(m.data.title ?? "");
    $("musique-artiste").textContent = String(m.data.artist ?? "");
  } else if (m.action === "jarvis_text" && typeof m.text === "string") ajouter($("journal"), m.text, MAX_JOURNAL);
  else if (m.action === "ctx_card") ajouter($("alertes"), `${m.title ?? "Information"} : ${m.text ?? ""}`, MAX_ALERTES);
  else if (m.action === "timer_start") finMinuteur = Date.now() + Number(m.duration || 0) * 1000;
  else if (m.action === "timer_add") finMinuteur = (finMinuteur ?? Date.now()) + Number(m.duration || 60) * 1000;
  else if (m.action === "timer_remove" && finMinuteur) finMinuteur -= Number(m.duration || 60) * 1000;
  else if (m.action === "timer_stop") finMinuteur = null;
}

function tic(): void {
  const maintenant = new Date();
  $("heure").textContent = hhmm(maintenant);
  $("date").textContent = maintenant.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });
  if (finMinuteur === null) $("minuteur").textContent = "Aucun";
  else {
    const reste = Math.round((finMinuteur - Date.now()) / 1000);
    if (reste <= 0) $("minuteur").textContent = "Terminé";
    else $("minuteur").textContent = `${String(Math.floor(reste / 60)).padStart(2, "0")}:${String(reste % 60).padStart(2, "0")}`;
  }
}

setInterval(tic, 1000);
tic();
const liaison: Liaison = ouvrirLiaison({ surMessage, surEtat });
