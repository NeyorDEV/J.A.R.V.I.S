"""Filet des règles des agents : chaque outil qu'un agent sait appeler est classé EXPLICITEMENT (libre / autoriser / interdit).
Un outil ajouté sans règle serait refusé (« outil inconnu ») : ce test échoue alors, pour qu'on écrive la règle et son test de refus."""
import asyncio

import pytest

from module import agent_pc_outils as O
from module import agent_pc_regles as R
from module import studio_regles as S

# Traités AVANT `classer` par OutilsPC._plus : leur garde est dans _plus (question posée, texte borné, journal)
_HORS_CLASSER_PC = O.OUTILS_PLUS


def _outils_classes_pc():
    return sorted((O.OUTILS_ETAGE1 | O.OUTILS_UIA | O.OUTILS_VISION) - _HORS_CLASSER_PC)


@pytest.mark.parametrize("outil", _outils_classes_pc())
def test_chaque_outil_pc_a_une_regle(outil):
    args = {"cmd": "echo salut", "code": "print(1)", "chemin": "C:\\Users\\x\\a.txt", "src": "C:\\Users\\x\\a", "dst": "C:\\Users\\x\\b", "texte": "x", "nom": "x"}
    _, phrase = R.classer(outil, args, {})
    assert "inconnu" not in phrase, f"outil {outil} déclaré mais sans règle"


def test_outil_inconnu_est_refuse_par_les_deux_agents():
    assert R.classer("formater_disque", {}, {})[0] == R.INTERDIT
    assert S.classer("installer_virus", {}, {})[0] == S.INTERDIT


def test_les_outils_hors_classer_ne_sont_pas_executables_sans_garde():
    """Un outil de OUTILS_PLUS sans fonction branchée ou sans texte ne fait rien."""
    class Outils(O.OutilsPC):
        def __init__(self):   # pas d'effets réels : aucun parent branché
            self._image = None
            self._repondre = self._web = self._developpeur = None
            self._journal = lambda *a, **k: None
            self.sur_attente = None
    o = Outils()
    for nom, cle in (("demander", "question"), ("chercher_web", "question"), ("modifier_jarvis", "demande")):
        assert "Impossible" in asyncio.run(o._plus(nom, {cle: "x"}))
        assert "Impossible" in asyncio.run(o._plus(nom, {cle: "   "}))


def test_regarder_fichier_refuse_les_types_non_images(tmp_path):
    class Outils(O.OutilsPC):
        def __init__(self):
            self._image = None
    o = Outils()
    secret = tmp_path / "cle.txt"
    secret.write_text("x")
    assert "Impossible" in asyncio.run(o._plus("regarder_fichier", {"chemin": str(secret)}))
    assert o._image is None
