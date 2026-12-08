"""Agent PC, tâche 10 (backend) : l'état envoyé au panneau du HUD (étape, budgets, attente d'autorisation, fenêtre pilotée, curseur) et le bouton ARRÊTER."""
import asyncio
import inspect

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxModele, FauxSysteme, FauxUIA
from module.agent_pc import AgentPC
from module.agent_pc_outils import OutilsPC

DL = "C:\\Users\\neyor\\Téléchargements"
DOCS = "C:\\Users\\neyor\\Documents"
BLOC = "Sans titre - Bloc-notes"


def run(coro):
    return asyncio.run(coro)


def montage(scenario, confirmer=True, uia=None, fenetres=None, **options):
    systeme = FauxSysteme(fichiers={DL + "\\a.pdf": "A"}, dossiers=[DOCS, DL],
                          fenetres=fenetres or [{"titre": "Explorateur", "processus": "explorer.exe", "premier_plan": True, "rect": (60, 110, 830, 560)}])
    etats = []

    async def confirmer_fn(q):
        return confirmer
    outils = OutilsPC(systeme, confirmer_fn, lambda ev, **d: None, uia=uia)
    agent = AgentPC(outils, FauxModele(scenario), ["faux"], panneau=etats.append, **options)
    return agent, etats


def test_etats_emis_du_debut_a_la_fin():
    agent, etats = montage([("lister_dossier", {"chemin": DL}), ("deplacer", {"src": DL + "\\a.pdf", "dst": DOCS}), ("terminer", {"resume": "ok"})])
    run(agent.executer("range mes téléchargements"))
    assert etats[0]["actif"] is True and etats[0]["tache"] == "range mes téléchargements" and etats[0]["max_etapes"] == 100 and etats[0]["etape"] == 0
    assert [e["etape"] for e in etats if e["actif"]] == sorted(e["etape"] for e in etats if e["actif"])   # les étapes ne reculent jamais
    assert etats[-1]["actif"] is False and etats[-1]["etape"] == 3
    milieu = next(e for e in etats if e["texte"].startswith("deplacer"))
    assert "a.pdf" in milieu["texte"] and "duree_s" in milieu and "jetons" in milieu


def test_l_historique_garde_les_dernieres_actions():
    agent, etats = montage([("lister_dossier", {"chemin": DL}), ("liste_fenetres", {}), ("terminer", {"resume": "ok"})])
    run(agent.executer("tâche"))
    assert len(etats[-1]["historique"]) == 2 and etats[-1]["historique"][0].startswith("lister_dossier")


def test_attente_d_autorisation_signalee_puis_levee():
    uia = FauxUIA({BLOC: [{"nom": "Envoyer"}]})
    agent, etats = montage([("voir_fenetre", {"titre": "Bloc"}), ("cliquer", {"ref": 1}), ("terminer", {"resume": "ok"})], uia=uia,
                           fenetres=[{"titre": BLOC, "processus": "notepad.exe", "premier_plan": True}])
    run(agent.executer("tâche"))
    attentes = [e for e in etats if e.get("attente")]
    assert attentes and "Envoyer" in attentes[0]["question"]
    i = etats.index(attentes[0])
    assert any(not e.get("attente") for e in etats[i + 1:])   # l'attente est levée juste après la réponse


def test_fenetre_pilotee_et_curseur():
    uia = FauxUIA({BLOC: [{"nom": "Zone de texte", "role": "champ", "rect": (200, 300, 400, 100)}]})
    agent, etats = montage([("voir_fenetre", {"titre": "Bloc"}), ("saisir", {"ref": 1, "texte": "x"}), ("terminer", {"resume": "ok"})], uia=uia,
                           fenetres=[{"titre": BLOC, "processus": "notepad.exe", "premier_plan": True, "rect": (100, 120, 800, 600)}])
    run(agent.executer("tâche"))
    avec = [e for e in etats if e.get("curseur")]
    assert avec and avec[-1]["curseur"] == {"x": 400, "y": 350}   # centre du contrôle visé
    assert etats[1]["fenetre"] == {"x": 100, "y": 120, "l": 800, "h": 600}


def test_sans_rect_ni_curseur_les_champs_valent_none():
    agent, etats = montage([("terminer", {"resume": "ok"})], fenetres=[{"titre": "Explorateur", "processus": "explorer.exe", "premier_plan": True}])
    run(agent.executer("tâche"))
    assert etats[0]["fenetre"] is None and etats[0]["curseur"] is None


def test_le_bouton_arreter_est_branche_dans_le_websocket():
    from core import ws_handler
    source = inspect.getsource(ws_handler)
    assert "agent_pc_stop" in source and "agent_pc.arreter()" in source
