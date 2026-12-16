"""Vidéo (module/video.py) : compréhension de la phrase, prix, confirmation, sauvegarde. Aucun appel réel : tout est payant."""
import asyncio

import pytest

from module import video as v


@pytest.mark.parametrize("phrase, demande, duree, resolution, format_", [
    ("crée une vidéo d'un chat qui joue du piano", "un chat qui joue du piano", 6, "720p", "16:9"),
    ("Jarvis, génère-moi une vidéo de la mer au coucher du soleil de 10 secondes", "la mer au coucher du soleil", 10, "720p", "16:9"),
    ("fais-moi une vidéo verticale d'une ville sous la pluie en 1080p", "une ville sous la pluie", 6, "1080p", "9:16"),
    ("fais une vidéo où un robot danse, s'il te plaît", "un robot danse", 6, "720p", "16:9"),
    ("crée une vidéo de 30 secondes d'un volcan", "un volcan", 15, "720p", "16:9"),
    ("vidéo : un dragon", "un dragon", 6, "720p", "16:9"),
])
def test_analyse(phrase, demande, duree, resolution, format_):
    a = v.analyser(phrase)
    assert (a["demande"], a["duree"], a["resolution"], a["format"], a["modifier"]) == (demande, duree, resolution, format_, False)


@pytest.mark.parametrize("phrase", ["modifie la vidéo : ajoute de la neige", "change la vidéo, la nuit tombe"])
def test_analyse_retouche(phrase):
    assert v.analyser(phrase)["modifier"] is True


@pytest.mark.parametrize("phrase", ["mets la vidéo en pause", "coupe le son de la vidéo", "crée une image d'un chat", "mets une vidéo de chats sur youtube",
                                    "fais-moi une vidéo sur youtube", "comment faire une vidéo", "crée un document sur la vidéo"])
def test_pas_pour_la_video(phrase):
    assert v.analyser(phrase) is None


def test_prix():
    assert v.cout_usd(10, "720p") == pytest.approx(0.70)
    assert v.cout_usd(6, "360p") == pytest.approx(0.138)
    assert v.jetons(10, "720p") == 57920


class Faux:
    def __init__(self, oui=True, pret=True, erreur=None, budget=None):
        self.oui, self._pret, self.erreur, self._budget = oui, pret, erreur, budget
        self.appels, self.questions, self.dits, self.diffuses, self.notes = [], [], [], [], []

    def refus(self, cout_eur):
        return None if self._pret and self._budget is None else (self._budget or "Gemini n'est pas actif")

    async def confirmer(self, question):
        self.questions.append(question)
        return self.oui

    def generer(self, demande, duree, resolution, format_, precedente):
        self.appels.append((demande, duree, resolution, format_, precedente))
        if self.erreur:
            raise RuntimeError(self.erreur)
        return b"mp4", "id-1"

    def enregistrer(self, octets, demande):
        return "C:/Videos/JARVIS/x.mp4"

    def noter(self, duree, resolution):
        self.notes.append((duree, resolution))

    def diffuser(self, message):
        self.diffuses.append(message)

    def parler(self, texte):
        self.dits.append(texte)


def lancer(phrase, f):
    v.oublier()
    return asyncio.run(v.creer(v.analyser(phrase), f))


def test_creation():
    f = Faux()
    lancer("crée une vidéo d'un chat de 10 secondes", f)
    assert "0,70 $" in f.questions[0] and "10 secondes" in f.questions[0]
    assert f.appels == [("un chat", 10, "720p", "16:9", None)]
    assert f.notes == [(10, "720p")]
    assert f.diffuses[-1]["action"] == "video" and f.diffuses[-1]["b64"] == "bXA0"


def test_refus_de_payer():
    f = Faux(oui=False)
    lancer("crée une vidéo d'un chat", f)
    assert not f.appels and not f.notes and "annul" in f.dits[-1].lower()


def test_pas_de_cle_ou_budget_depasse():
    f = Faux(budget="Le plafond du jour est atteint")
    lancer("crée une vidéo d'un chat", f)
    assert not f.questions and not f.appels and "plafond" in f.dits[-1]


def test_echec_sans_facture_annoncee():
    f = Faux(erreur="quota")
    lancer("crée une vidéo d'un chat", f)
    assert not f.notes and "échoué" in f.dits[-1] and not v.occupe()


def test_retouche_de_la_derniere():
    f = Faux()
    lancer("crée une vidéo d'un chat", f)
    asyncio.run(v.creer(v.analyser("modifie la vidéo : il neige"), f))
    assert f.appels[-1][0] == "il neige" and f.appels[-1][4] == "id-1"


def test_retouche_sans_video():
    f = Faux()
    lancer("modifie la vidéo : il neige", f)
    assert not f.appels and "pas encore de vidéo" in f.dits[-1]
