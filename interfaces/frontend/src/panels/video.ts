// Lecteur de la vidéo créée par JARVIS (backend/module/video.py).
export interface EtatVideo { phase: "generation" | "prete" | "ferme"; b64?: string; titre?: string; chemin?: string }

let hote: HTMLDivElement | null = null;
let url = "";

function fermer(): void {
  if (url) URL.revokeObjectURL(url);
  url = "";
  hote?.remove();
  hote = null;
  window.removeEventListener("keydown", surEchap);
}
const surEchap = (e: KeyboardEvent): void => { if (e.key === "Escape") fermer(); };

export function majVideo(e: EtatVideo): void {
  fermer();
  if (e.phase === "ferme") return;
  hote = document.createElement("div");
  hote.id = "video-hud";
  const titre = document.createElement("div");
  titre.className = "vd-titre";
  titre.textContent = e.phase === "generation" ? "GÉNÉRATION DE LA VIDÉO…" : (e.titre ?? "VIDÉO");
  const bouton = document.createElement("button");
  bouton.type = "button";
  bouton.className = "vd-fermer";
  bouton.textContent = "✕";
  bouton.setAttribute("aria-label", "Fermer la vidéo");
  bouton.addEventListener("click", fermer);
  hote.append(titre, bouton);
  if (e.phase === "prete" && e.b64) {
    url = URL.createObjectURL(new Blob([Uint8Array.from(atob(e.b64), (c) => c.charCodeAt(0))], { type: "video/mp4" }));
    const video = document.createElement("video");
    Object.assign(video, { src: url, controls: true, autoplay: true, loop: true, playsInline: true });
    const chemin = document.createElement("div");
    chemin.className = "vd-chemin";
    chemin.textContent = e.chemin ?? "";
    hote.append(video, chemin);
  }
  document.body.appendChild(hote);
  window.addEventListener("keydown", surEchap);
}
