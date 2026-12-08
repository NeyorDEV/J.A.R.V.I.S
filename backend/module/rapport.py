"""rapport.py — écrit le rapport d'une recherche approfondie (texte cité [1], [2]… puis liste des sources) dans Documents\\Rapports JARVIS."""
import os
import re
import time


def ecrire(sujet: str, synthese: str, urls: list, dossier: "str | None" = None) -> str:
    if dossier is None:
        from core.dossiers import dossier_connu
        dossier = os.path.join(dossier_connu("documents"), "Rapports JARVIS")
    os.makedirs(dossier, exist_ok=True)
    nom = re.sub(r"[^\w -]+", " ", sujet).strip()[:60] or "rapport"
    chemin = os.path.join(dossier, f"{time.strftime('%Y-%m-%d %Hh%M')} {nom}.md")
    sources = "\n".join(f"{i}. {u}" for i, u in enumerate(urls, 1))
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(f"# {sujet}\n\n{synthese}\n\n## Sources\n\n{sources}\n")
    return chemin
