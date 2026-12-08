"""« encadre X » / « n'encadre plus que X » : seuls les éléments demandés, sur la fenêtre déjà encadrée."""
import asyncio

import pytest
pytest.importorskip("cv2")

from module import ecran_annote as A
from module import ecran_contexte as E
from module import ecran_session


@pytest.mark.parametrize("phrase", ["encadre le bouton Code", "Jarvis, entoure-moi l'onglet Issues", "n'encadre plus que le titre", "encadre seulement l'erreur",
                                    "maintenant encadre moi les releases", "et maintenant tu peux m'encadrer les releases", "peux-tu entourer le titre",
                                    "ok jarvis, encadre aussi les releases"])
def test_phrases_directes(phrase):
    t = E.norm(phrase)
    assert E.analyser(t)[0] == "annoter" and E.cible_seule(t)


def test_strict_des_qu_on_demande_d_encadrer():
    assert E.cible_seule(E.norm("regarde ma fenêtre claude et entoure moi les conversations"))
    assert E.cible_seule(E.norm("regarde mon écran et encadre le bouton Code"))
    assert not E.cible_seule(E.norm("regarde mon écran, qu'est-ce que tu en penses"))


def test_consigne_stricte():
    assert "UNIQUEMENT ce que la phrase désigne" in A.prompt_annoter("encadre x", seul=True)
    assert "au moins un" not in A.prompt_annoter("encadre x", seul=True)
    assert "au moins un" in A.prompt_annoter("regarde mon écran")


def test_reprend_la_fenetre_deja_encadree_et_efface_si_introuvable(monkeypatch):
    vus = {}

    class Session:
        efface = False

        def actif(self):
            return True

        def hwnd(self):
            return 42

        def effacer(self):
            self.efface = True

    class Cible(E.FenetreSuivie):
        def observer(self):
            return (0, 0, 800, 600), "depot", False

    s = Session()

    async def faux(prompt, image, rapide=False, modele=None):
        vus["prompt"] = prompt
        return '{"reponse": "Je ne le vois pas.", "cadres": []}'

    monkeypatch.setattr(ecran_session, "_session", s)
    monkeypatch.setattr(E, "FenetreSuivie", Cible)
    monkeypatch.setattr(E, "_ouvertes", lambda: [(7, "Issues - Opera", False)])
    monkeypatch.setattr(E, "_premier_plan", lambda h: vus.setdefault("devant", h))
    monkeypatch.setattr(E, "_imprimer", lambda h: vus.setdefault("capture", h))
    monkeypatch.setattr(E, "_interroger", faux)
    monkeypatch.setattr("module.mv_sources.alimenter", lambda *a: None)

    assert asyncio.run(E.comprendre(("annoter", ""), "encadre l'onglet Issues")) == "Je ne le vois pas."
    assert vus["devant"] == vus["capture"] == 42 and s.efface and "UNIQUEMENT" in vus["prompt"]
