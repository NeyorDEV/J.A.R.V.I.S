// Panneau du studio de création (backend/module/studio.py) : pièces flottantes sans boîte de part et d'autre du cylindre (hud/eclate.ts).
//  - à gauche : APERÇU (le vrai site dans un cadre sans bordure, ou « aucun aperçu ») et FICHIERS / DERNIÈRE SORTIE ;
//  - à droite : STUDIO (projet, demande, étape, durée, version), ACTIONS (point plein = faite, creux = en cours, croix = refusée), ARRÊTER.
// Docker absent ou arrêté : un bandeau le dit (le studio écrit sans exécuter). Pendant une demande d'autorisation, la confirmation OUI / NON du HUD
// (pieces_alertes.ts) prend toute la place : ce panneau s'efface puis revient. Maquette validée : scratch/maquette_studio.html.
import { wsRef } from "../ws_link";
import { contenuOuvert, fermerPieces, ouvrirPieces, piecesOuvertes, rafraichirPieces, type PieceDef } from "../hud/eclate";
import { esc } from "./pm_utils";

export interface EtatStudio {
  actif: boolean; projet: string; version: string; demande: string; etape: number; max_etapes: number; duree_s: number; jetons: number; texte: string;
  attente: boolean; question: string; fichiers: string[]; sortie: string; historique: string[];
  apercu: { type: string; url: string } | null; docker: "pret" | "arrete" | "absent";
}

const RAISON = "studio";
let etat: EtatStudio | null = null;
let fermeture = 0;
let effacee = false;   // pièces enfoncées pendant une demande d'autorisation
// Un autre panneau ou écran de résultats s'ouvre : celui-ci lui cède la place et ne revient qu'à la mise à jour suivante, une fois l'autre refermé
window.addEventListener("jarvis-pieces", (e) => { if ((e as CustomEvent).detail !== RAISON && piecesOuvertes(RAISON)) fermerPieces(RAISON); });

const duree = (s: number): string => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`);
const echec = (r: string): boolean => /^(Refusé|Erreur|Impossible|Aucun)/.test(r);
const urlLocale = (u: string): boolean => /^http:\/\/127\.0\.0\.1:\d{2,5}\//.test(u);

function pieces(): PieceDef[] {
  return [
    { id: "apercu", cote: "g", rang: 0, w: 300, h: 230, classe: "ec-fin", titre: "APERÇU", rendre: (k) => {
      const e = etat; if (!e) return;
      const bandeau = e.docker === "pret" ? "" : `<div class="st-docker">EXÉCUTION INDISPONIBLE · DOCKER ${e.docker === "absent" ? "ABSENT" : "ARRÊTÉ"}<span>LE STUDIO ÉCRIT ET VERSIONNE, SANS RIEN LANCER</span></div>`;
      const url = e.apercu && urlLocale(e.apercu.url) && e.apercu.type !== "sortie" ? e.apercu.url : "";
      if (url) {
        if (k.dataset.url !== url) {   // l'iframe n'est recréée que si l'adresse change (pas de rechargement à chaque étape)
          k.dataset.url = url;
          k.innerHTML = `${bandeau}<iframe class="st-apercu" sandbox="allow-scripts" src="${esc(url)}" title="Aperçu"></iframe><button type="button" class="st-ouvrir" data-url="${esc(url)}">▸ OUVRIR</button>`;
        }
        return;
      }
      k.dataset.url = "";
      k.innerHTML = `${bandeau}<div class="st-vide">${e.apercu ? "SERVEUR EN COURS DANS DOCKER" : "AUCUN APERÇU POUR L'INSTANT"}</div>`;
    } },
    { id: "fichiers", cote: "g", rang: 1, w: 300, h: 200, classe: "ec-fin", ecart: 10, titre: "FICHIERS · SORTIE", rendre: (k) => {
      const e = etat; if (!e) return;
      const MAX = e.sortie ? 4 : 7;   // la liste ne déborde pas de la pièce
      const liste = e.fichiers.length ? e.fichiers.slice(0, MAX).map((f) => `<div class="st-fic"><i></i>${esc(f)}</div>`).join("") + (e.fichiers.length > MAX ? `<div class="st-fic">+ ${e.fichiers.length - MAX} AUTRES</div>` : "") : `<div class="st-vide">PROJET VIDE</div>`;
      const sortie = e.sortie ? `<div class="st-cap">DERNIÈRE SORTIE</div><pre class="st-sortie">${esc(e.sortie.slice(-300))}</pre>` : "";
      k.innerHTML = `${liste}${sortie}`;
      if (!k.dataset.ecoute) {
        k.dataset.ecoute = "1";
        k.addEventListener("click", (ev) => {
          const b = (ev.target as HTMLElement).closest(".st-ouvrir") as HTMLElement | null;
          if (b && urlLocale(b.dataset.url || "")) window.open(b.dataset.url, "_blank", "noopener");
        });
      }
    } },
    { id: "projet", cote: "d", rang: 0, w: 236, h: 160, classe: "ec-fin", titre: "STUDIO", rendre: (k) => {
      const e = etat; if (!e) return;
      const part = Math.min(100, Math.round((e.etape / Math.max(1, e.max_etapes)) * 100));
      k.innerHTML = `<div class="st-cap">PROJET</div><div class="st-nom">${esc(e.projet.toUpperCase())}</div><div class="st-demande">« ${esc(e.demande)} »</div>
        <div class="st-chiffres"><div><div class="st-cap">ÉTAPE</div><b>${e.etape} / ${e.max_etapes}</b></div><div><div class="st-cap">DURÉE</div><b>${duree(e.duree_s)}</b></div><div><div class="st-cap">VERSION</div><b>${esc(e.version || "—")}</b></div></div>
        <div class="st-prog"><i style="width:${part}%"></i></div>`;
    } },
    { id: "actions", cote: "d", rang: 1, w: 236, h: 230, classe: "ec-fin", ecart: 10, titre: "ACTIONS", rendre: (k) => {
      const e = etat; if (!e) return;
      const faites = e.historique.slice(-3).map((h) => {
        const i = h.indexOf(" : "), nom = i > 0 ? h.slice(0, i) : h, res = i > 0 ? h.slice(i + 3) : "";
        return `<div class="st-act ${echec(res) ? "ko" : "ok"}"><i></i><div><span>${esc(nom.toUpperCase())}</span><b>${esc(res)}</b></div></div>`;
      }).join("");
      const cours = e.actif ? `<div class="st-act cours"><i></i><div><span>EN COURS</span><b>${esc(e.texte)}</b></div></div>` : `<div class="st-fin">${esc(e.texte)}</div>`;
      k.innerHTML = faites + cours;
    } },
    { id: "arret", cote: "d", rang: 2, w: 236, h: 110, classe: "ec-fin", ecart: 4, rendre: (k) => {
      k.innerHTML = `<button type="button" class="st-arret">▸ ARRÊTER</button><div class="st-note">« ARRÊTE L'AGENT » À LA VOIX</div><div class="st-note">ACCORD DEMANDÉ : INTERNET, PAQUETS, SERVEURS</div><div class="st-note">LE CODE S'EXÉCUTE DANS DOCKER, JAMAIS SUR LE PC</div>`;
      if (!k.dataset.ecoute) {
        k.dataset.ecoute = "1";
        k.addEventListener("click", (ev) => {
          if ((ev.target as HTMLElement).closest(".st-arret")) wsRef.current?.send(JSON.stringify({ type: "studio_stop" }));
        });
      }
    } },
  ];
}

/** Message `studio_etat` du backend. */
export function majStudio(e: EtatStudio): void {
  etat = e;
  window.clearTimeout(fermeture);
  if (!e.actif) {   // fin de tâche : le compte rendu reste lisible quelques secondes, puis les pièces s'enfoncent dans le sol
    rafraichirPieces(RAISON);
    fermeture = window.setTimeout(() => { fermerPieces(RAISON); etat = null; }, 8000);
    return;
  }
  if (e.attente) {   // la confirmation (OUI / NON) occupe l'écran ; une seule fermeture (chaque appel relancerait l'animation d'enfoncement)
    if (!effacee && piecesOuvertes(RAISON)) { fermerPieces(RAISON); effacee = true; }
    return;
  }
  if (contenuOuvert(RAISON, ["studio", "agent-pc"])) return;   // un agent qui démarre remplace le compte rendu de l'autre ; le reste (panneau, écran de résultats) garde l'écran
  if (effacee || !piecesOuvertes(RAISON)) { effacee = false; ouvrirPieces(RAISON, pieces()); }   // pas « direct » : les fiches de la roue s'effacent au lieu de se superposer
  else rafraichirPieces(RAISON);
}
