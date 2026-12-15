"""Faux effets de l'atelier 3D : jamais de vrai Gemini, de vrai Python 3D ni de vraie caméra."""
import json
from pathlib import Path

from module.atelier_script import Resultat

CUBE = "import trimesh\nSIDE = 10.0\ndef build():\n    return trimesh.creation.box(extents=[SIDE] * 3)\n"
STATS = {"ferme": True, "volume": 1000.0, "dims": [10.0, 10.0, 10.0], "pieces": 1}


def pret(nom="cube"):
    return json.dumps({"pret": True, "nom": nom})


def questions(*qs):
    return json.dumps({"questions": [{"question": q, "defaut": "5 mm"} for q in qs]})


def bloc(code=CUBE):
    return f"Voici :\n```python\n{code}```\n"


class FauxEffets:
    def __init__(self, reponses_modele, resultats=None, reponses_user=()):
        self.reponses = list(reponses_modele)
        self.resultats = list(resultats or [])
        self.user = list(reponses_user)
        self.appels_modele, self.appels_executer, self.dit, self.etats, self.questions_posees = [], [], [], [], []

    def modele(self, consigne, demande, images=None):
        self.appels_modele.append((consigne, demande, images))
        return self.reponses.pop(0)

    def executer(self, code, dossier):
        self.appels_executer.append(code)
        r = self.resultats.pop(0) if self.resultats else Resultat(True, None, dict(STATS))
        if r.ok:
            stl = Path(dossier) / "sortie.stl"
            stl.write_bytes(b"solid")
            r = Resultat(True, stl, r.stats or dict(STATS))
        return r

    def parler(self, texte):
        self.dit.append(texte)

    def diffuser(self, etat):
        self.etats.append(etat)

    async def demander(self, question):
        self.questions_posees.append(question)
        return self.user.pop(0) if self.user else ""


def _rendre(self, stl, n=3):
    self.rendus_demandes = getattr(self, "rendus_demandes", 0) + 1
    if getattr(self, "sans_rendu", False):
        raise RuntimeError("pas de rendu")
    return [b"png"] * n


FauxEffets.rendre = _rendre
