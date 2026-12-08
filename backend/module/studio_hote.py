"""studio_hote.py — exécute le Python d'un projet du studio sur le PC quand Docker n'est pas prêt, avec le filet des scripts de l'agent PC :
écriture limitée au dossier du projet, ni programme ni réseau. Ce n'est PAS un bac à sable (choix de l'utilisateur, sans Docker)."""
import os
import shlex
import time

from module import agent_pc_script
from module.studio_execution import Resultat

_MODULES = ("unittest", "pytest", "compileall")


def executer(dossier: str, commande: str, delai: float = 120, sauvegardes: str | None = None) -> Resultat:
    """`python fichier.py …` ou `python -m unittest|pytest|compileall …` ; tout le reste est refusé (code 2)."""
    try:
        mots = shlex.split(commande)
    except ValueError:
        mots = []
    module = len(mots) > 2 and mots[1] == "-m" and mots[2] in _MODULES
    fichier = len(mots) > 1 and mots[1].endswith(".py") and not os.path.isabs(mots[1]) and ".." not in mots[1]
    if not mots or mots[0] != "python" or not (module or fichier):
        return Resultat(2, "Sans Docker, seules les commandes « python fichier.py » et « python -m unittest|pytest|compileall » sont possibles.", 0.0)
    argv = mots[2:] if module else mots[1:]
    lancement = f"runpy.run_module({argv[0]!r}, run_name='__main__', alter_sys=True)" if module else f"runpy.run_path({argv[0]!r}, run_name='__main__')"
    code = (f"import os, runpy, sys\nsys.path.insert(0, os.getcwd())\nsys.argv = {argv!r}\n"
            f"try:\n    {lancement}\nexcept SystemExit as e:\n    sys.stdout.flush()\n    if e.code:\n        print(sys.stderr.getvalue() if hasattr(sys.stderr, 'getvalue') else '')\n        raise\n")
    debut = time.monotonic()
    sortie = agent_pc_script.executer("import sys\nsys.stderr = sys.stdout\n" + code, sauvegardes=sauvegardes, travail=dossier,
                                      proteges=[], delai_s=int(delai), seulement=dossier)
    return Resultat(1 if sortie.startswith("Erreur") else 0, sortie, time.monotonic() - debut)
