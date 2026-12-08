"""Guide pas à pas : reconnaissance des phrases et déroulement, avec faux écran, faux modèle et faux clic."""
import asyncio
import json

import pytest

from module import guide


@pytest.mark.parametrize("phrase,but", [
    ("montre-moi comment exporter en pdf", "exporter en pdf"),
    ("jarvis, guide-moi pour changer le fond d'ecran", "changer le fond d'ecran"),
    ("apprends moi a faire une capture", "faire une capture"),
    ("montre-moi la meteo", None), ("comment tu vas", None),
])
def test_but_de(phrase, but):
    assert guide.but_de(phrase) == but


def etape(consigne, boite=(100, 100, 200, 300), **plus):
    return json.dumps({"consigne": consigne, "boite": list(boite) if boite else None, **plus})


class Faux:
    def __init__(self, reponses, clics=()):
        self.reponses, self.clics = list(reponses), list(clics)
        self.dit, self.montres, self.prompts = [], [], []
        self.titres = ["Bloc-notes"]

    async def capturer(self):
        return "image", (0, 0, 1000, 1000), self.titres

    async def demander(self, prompt, image):
        self.prompts.append(prompt)
        return self.reponses.pop(0)

    def montrer(self, trace):
        self.montres.append(trace)

    def dire(self, texte):
        self.dit.append(texte)

    def clic(self):
        return self.clics.pop(0) if self.clics else None

    async def stabiliser(self):
        pass


def jouer(faux, **reglages):
    g = guide.Guide("exporter", faux, pas=0.001, **reglages)
    asyncio.run(g.derouler())
    return g


def test_le_clic_dans_le_cadre_fait_avancer_pas_le_clic_a_cote():
    faux = Faux([etape("Cliquez sur Fichier"), etape("C'est fait", None, termine=True)], clics=[(900, 900), (200, 150)])
    jouer(faux)
    assert faux.dit == ["Cliquez sur Fichier", "C'est fait"]
    trace = faux.montres[1]
    assert (trace.x0, trace.y0, trace.x1, trace.y1) == (100, 100, 300, 200) and trace.legende.startswith("Étape 1")
    assert faux.montres[-1] is None and "Cliquez sur Fichier" in faux.prompts[1]


def test_deux_elements_introuvables_arretent():
    faux = Faux([etape("Je ne le vois pas", None, introuvable=True)] * 2)

    async def scenario():
        g = guide.Guide("x", faux, pas=0.001)
        tache = asyncio.ensure_future(g.derouler())
        await asyncio.sleep(0.02)
        g.suivant()
        await asyncio.wait_for(tache, 1)

    asyncio.run(scenario())
    assert "J'arrête le guide" in faux.dit[-1]


def test_fenetre_sensible_jamais_envoyee():
    faux = Faux([])
    faux.titres = ["Ma banque - Crédit Agricole"]
    jouer(faux)
    assert faux.prompts == [] and "sensible" in faux.dit[0]


def test_sans_clic_le_guide_s_arrete():
    faux = Faux([etape("Cliquez")])
    jouer(faux, attente_max=0.01)
    assert faux.montres[-1] is None and "J'arrête le guide" in faux.dit[-1]


def test_reponse_illisible():
    faux = Faux([None])
    jouer(faux)
    assert "n'arrive pas" in faux.dit[0]


def test_commandes_sans_guide_ne_sont_pas_avalees():
    from plugins import guide_resolver
    assert asyncio.run(guide_resolver.resoudre_guide("suivant")) is None
    assert asyncio.run(guide_resolver.resoudre_guide("arrête le guide")) is None
