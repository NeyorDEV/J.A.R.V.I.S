"""Éteindre, redémarrer, mettre en veille, verrouiller le PC, vider la corbeille : jamais sans confirmation (sauf verrouiller), toujours annulable."""
import asyncio

import pytest

from plugins import alimentation_resolver as al


class FauxSysteme:
    def __init__(self):
        self.appels = []

    def veille(self):
        self.appels.append(("veille",))
        return True

    def arret(self, mode, secondes):
        self.appels.append((mode, secondes))
        return True

    def annuler_arret(self):
        self.appels.append(("annuler",))
        return True

    def verrouiller(self):
        self.appels.append(("verrouiller",))
        return True

    def vider_corbeille(self):
        self.appels.append(("corbeille",))
        return True


@pytest.fixture
def pc(monkeypatch):
    faux = FauxSysteme()
    monkeypatch.setattr(al, "SYSTEME", faux)
    monkeypatch.setattr(al, "_journaliser", lambda *a, **k: None)
    faux.questions = []
    faux.reponse = True

    async def confirmer(ws, question, *a, **k):
        faux.questions.append(question)
        return faux.reponse
    monkeypatch.setattr("core.confirmation.demander_confirmation", confirmer)
    return faux


def run(phrase):
    return asyncio.run(al.resoudre_alimentation(phrase))


@pytest.mark.parametrize("phrase,attendu,question", [
    ("Éteins le PC", ("s", 30), "Éteindre le PC dans 30 secondes"),
    ("Éteins le PC dans 5 minutes", ("s", 300), "Éteindre le PC dans 5 minutes"),
    ("éteins l'ordinateur dans une heure", ("s", 3600), "Éteindre le PC dans 1 heure"),
    ("Redémarre le PC", ("r", 30), "Redémarrer le PC dans 30 secondes"),
    ("redémarre mon pc dans 10 minutes", ("r", 600), "Redémarrer le PC dans 10 minutes"),
])
def test_arret_demande_confirmation_puis_planifie(pc, phrase, attendu, question):
    reponse = run(phrase)
    assert pc.questions == [question + " ?"]
    assert pc.appels == [attendu]
    assert "annule l'arrêt" in reponse


def test_refus_de_la_confirmation_n_arrete_rien(pc):
    pc.reponse = False
    assert "laisse" in run("Éteins le PC")
    assert pc.appels == []


def test_mise_en_veille_confirmee(pc):
    assert run("Mets le PC en veille")
    assert pc.questions == ["Mettre le PC en veille ?"] and pc.appels == [("veille",)]
    pc.appels.clear(), setattr(pc, "reponse", False)
    run("Mets le PC en veille")
    assert pc.appels == []


def test_annuler_l_arret_sans_confirmation(pc):
    assert "annulé" in run("Annule l'arrêt")
    assert pc.appels == [("annuler",)] and pc.questions == []


def test_verrouiller_sans_confirmation(pc):
    assert run("Verrouille le PC")
    assert pc.appels == [("verrouiller",)] and pc.questions == []


def test_corbeille_confirmee(pc):
    assert run("Vide la corbeille")
    assert pc.questions == ["Vider définitivement la corbeille ?"] and pc.appels == [("corbeille",)]
    pc.appels.clear(), setattr(pc, "reponse", False)
    run("Vide la corbeille")
    assert pc.appels == []


@pytest.mark.parametrize("phrase", ["éteins la lumière", "éteins la télé", "arrête la musique", "redémarre l'agent", "dans 5 minutes éteins le PC",
                                    "éteins le PC dans 3 jours", "mets la lumière en veille", "quelle heure est-il", "vide la liste de courses"])
def test_autres_phrases_ignorees(pc, phrase):
    assert run(phrase) is None
    assert pc.appels == [] and pc.questions == []


def test_les_routines_laissent_passer_les_arrets_programmes():
    from module.routines import resoudre_routines
    for phrase in ("Éteins le PC dans 5 minutes", "Redémarre le PC", "Mets le PC en veille", "Vide la corbeille"):
        assert asyncio.run(resoudre_routines(phrase)) is None, phrase



@pytest.mark.parametrize("phrase,sous", [
    ("éteins le PC", "Arrêt"), ("redémarre le PC", "Redémarrage"), ("mets le PC en veille", "Veille"),
    ("annule l'arrêt", "Annuler"), ("verrouille le PC", "Verrouiller"), ("vide la corbeille", "Corbeille")])
def test_annonce_la_sous_categorie_au_hud(pc, monkeypatch, phrase, sous):
    annonces = []
    monkeypatch.setattr(al.module_catalogue, "annoncer", lambda cat, s=None: annonces.append((cat, s)))
    asyncio.run(al.resoudre_alimentation(phrase))
    assert annonces == [("SYSTÈME", sous)]
