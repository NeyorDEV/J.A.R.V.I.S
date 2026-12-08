"""Repère à l'écran pendant que l'agent PC agit, et mode rapide sur la fenêtre regardée."""
import pytest

pytest.importorskip("google.genai")

import asyncio

from agent_pc_faux import FauxModele, FauxSysteme, FauxUIA
from ecran_faux import FauxOverlay
from module import agent_pc, agent_pc_repere
from module.agent_pc_outils import OutilsPC

ETAT = {"actif": True, "attente": False, "fenetre": {"x": -8, "y": -8, "l": 1936, "h": 1048}, "curseur": {"x": 500, "y": 200}}


def test_cadre_de_la_fenetre_et_cible():
    fenetre, cible = agent_pc_repere.traces(ETAT)
    assert (fenetre.x0, fenetre.y0, fenetre.x1, fenetre.y1) == (2, 2, 1918, 1030) and fenetre.legende == "JARVIS agit ici" and fenetre.en_tete
    assert (cible.x0 + cible.x1) // 2 == 500 and (cible.y0 + cible.y1) // 2 == 200
    assert agent_pc_repere.traces(dict(ETAT, attente=True))[0].legende == ""   # le bandeau de la question occupe déjà le haut


def test_le_champ_entier_est_entoure():
    cible = agent_pc_repere.traces(dict(ETAT, cible={"x": 100, "y": 300, "l": 420, "h": 26}))[1]
    assert (cible.x0, cible.y0, cible.x1, cible.y1) == (96, 296, 524, 330)


def test_affiche_deplace_puis_efface():
    class Overlay(FauxOverlay):
        ouvert = False

        def actif(self):
            return self.ouvert

        def afficher(self, t):
            self.ouvert = True
            return super().afficher(t)

        def effacer(self):
            self.ouvert = False
            super().effacer()

    ov = Overlay()
    agent_pc_repere.montrer(ETAT, ov)
    agent_pc_repere.montrer(dict(ETAT, curseur=None), ov)
    agent_pc_repere.montrer(dict(ETAT, actif=False), ov)
    assert [a[0] for a in ov.appels] == ["afficher", "deplacer", "effacer"]


def _agent(rapide):
    vus = []

    class Modele(FauxModele):
        pass

    modele = Modele([("terminer", {"resume": "fait"})])
    original = modele.aio.models.generate_content

    async def espion(**k):
        vus.append(k)
        return await original(**k)

    modele.aio.models.generate_content = espion

    async def oui(q):
        return True

    outils = OutilsPC(FauxSysteme(), oui, lambda *a, **k: None, uia=FauxUIA({}))
    agent = agent_pc.AgentPC(outils, modele, ["m"])
    agent.rapide = rapide
    asyncio.run(agent.executer("remplis"))
    return vus[0], outils


def test_rapide_lit_la_fenetre_d_avance_et_reflechit_peu():
    appel, outils = _agent(True)
    assert outils.titre_vue == "" and appel["config"].thinking_config.thinking_level.value.lower() == "low"


def test_normal_inchange():
    appel, outils = _agent(False)
    assert outils.titre_vue is None and appel["config"].thinking_config is None
