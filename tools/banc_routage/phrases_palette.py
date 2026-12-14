"""Phrases d'exemple de la palette de commandes (interfaces/frontend/src/hud/aide_commandes.ts) passées dans le banc de routage.

Chaque phrase est rangée dans reference_palette.json : le resolver local qui y répond, ou null (la phrase passe à l'IA, ou dépend du
contexte : une alarme en cours, une macro existante…). Une phrase de la palette qui n'est pas dans la référence, ou dont le resolver
change, fait échouer tests/test_banc_routage.py ; si le changement est voulu : `python tools/banc_routage/phrases_palette.py` régénère
la référence (3 à 4 minutes, rien ne touche au PC : voir gardes.py).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

DOSSIER = os.path.dirname(os.path.abspath(__file__))
PALETTE = os.path.join(DOSSIER, "..", "..", "interfaces", "frontend", "src", "hud", "aide_commandes.ts")
REFERENCE = os.path.join(DOSSIER, "reference_palette.json")


def extraire() -> list:
    """Toutes les phrases de PAR_CATEGORIE, dans l'ordre du fichier, sans doublon."""
    with open(PALETTE, encoding="utf-8") as f:
        s = f.read()
    debut = s.index("const PAR_CATEGORIE")
    bloc = s[debut:s.index("\n};", debut)]
    vues, phrases = set(), []
    for ligne in bloc.split("\n"):
        tete = re.match(r'^\s*"[^"]+":\s*\[', ligne)
        if tete:
            ligne = ligne[tete.end():]
        for m in re.finditer(r'"((?:[^"\\]|\\.)+)"(?=\s*[,\]])', ligne):
            p = m.group(1).replace('\\"', '"')
            if p not in vues:
                vues.add(p)
                phrases.append(p)
    return phrases


def passer_le_banc(phrases: list, timeout: int = 900) -> dict:
    """{phrase: {resolveur, gardes, reponse, ...}} : le banc tourne dans un sous-processus, sur une copie jetable du backend."""
    with tempfile.TemporaryDirectory() as tmp:
        entree, sortie = os.path.join(tmp, "phrases.txt"), os.path.join(tmp, "sortie.json")
        with open(entree, "w", encoding="utf-8") as f:
            f.write("\n".join(phrases))
        env = dict(os.environ, BANC_LOCUTEUR="neyor", BANC_PHRASES=entree, PYTHONIOENCODING="utf-8")
        p = subprocess.run([sys.executable, os.path.join(DOSSIER, "banc_chaine.py"), sortie], env=env, capture_output=True, text=True, timeout=timeout)
        assert p.returncode == 0, (p.stderr or p.stdout)[-800:]
        with open(sortie, encoding="utf-8") as f:
            return json.load(f)


if __name__ == "__main__":
    obtenu = passer_le_banc(extraire())
    reference = {p: r["resolveur"] for p, r in obtenu.items()}
    with open(REFERENCE, "w", encoding="utf-8") as f:
        json.dump(reference, f, ensure_ascii=False, indent=1)
    print(len(reference), "phrases,", sum(1 for v in reference.values() if v is None), "sans resolver local")
