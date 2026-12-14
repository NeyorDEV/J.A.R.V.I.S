// Bouton « Créer / corriger ma maison » de la vue maison 3D : la description part comme une commande tapée au clavier
// (plugins/maison_resolver.py), sans message dédié.

export function boutonMaison(existe: boolean, envoyer: (texte: string) => void): HTMLElement {
  const bloc = document.createElement("div");
  bloc.id = "maison-saisie";
  bloc.innerHTML = `<button type="button" class="ms-ouvrir">${existe ? "CORRIGER MA MAISON" : "CRÉER MA MAISON"}</button>
    <form hidden>
      <textarea rows="4" required minlength="4" spellcheck="false" placeholder="${existe ? "La cuisine est à droite du salon" : "En bas un salon et une cuisine, à l'étage deux chambres"}"></textarea>
      <p>Le plan sera approximatif : des corrections seront à faire.</p>
      <button type="submit">ENVOYER</button>
    </form>`;
  const form = bloc.querySelector("form")!, champ = bloc.querySelector("textarea")!;
  bloc.querySelector(".ms-ouvrir")!.addEventListener("click", () => { form.hidden = !form.hidden; if (!form.hidden) champ.focus(); });
  champ.addEventListener("keydown", (e) => { e.stopPropagation(); if (e.key === "Escape") form.hidden = true; });   // les raccourcis du HUD ne doivent pas voir la saisie
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const description = champ.value.replace(/\s+/g, " ").trim();
    if (description.length < 4) return;
    envoyer(`${existe ? "corrige" : "crée"} ma maison : ${description}`);
    champ.value = "";
    form.hidden = true;
  });
  return bloc;
}
