"""Agent PC, tâche 4 : la boucle observer / décider / agir, avec un faux modèle et le faux bureau."""
import asyncio

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxModele, FauxSysteme
from module.agent_pc import AgentPC
from module.agent_pc_outils import OutilsPC

DL = "C:\\Users\\neyor\\Téléchargements"
DOCS = "C:\\Users\\neyor\\Documents"


def run(coro):
    return asyncio.run(coro)


def agent_avec(scenario, systeme=None, confirmer=True, **options):
    systeme = systeme or FauxSysteme(fichiers={DL + "\\a.pdf": "A", DL + "\\b.jpg": "B"}, dossiers=[DOCS, DL],
                                     fenetres=[{"titre": "Explorateur de fichiers", "processus": "explorer.exe", "premier_plan": True}])
    questions, journal = [], []

    async def confirmer_fn(q):
        questions.append(q)
        return confirmer

    modele = FauxModele(scenario)
    outils = OutilsPC(systeme, confirmer_fn, lambda ev, **d: journal.append((ev, d)))
    return AgentPC(outils, modele, ["faux"], **options), modele, systeme, questions, journal


def test_l_agent_range_des_fichiers_et_rend_compte():
    scenario = [("lister_dossier", {"chemin": DL}),
                ("deplacer", {"src": DL + "\\a.pdf", "dst": DOCS}),
                ("deplacer", {"src": DL + "\\b.jpg", "dst": DOCS}),
                ("terminer", {"resume": "J'ai rangé 2 fichiers dans Documents."})]
    agent, modele, systeme, questions, journal = agent_avec(scenario)
    assert run(agent.executer("range mes téléchargements")) == "J'ai rangé 2 fichiers dans Documents."
    assert sorted(systeme.fichiers) == [DOCS + "\\a.pdf", DOCS + "\\b.jpg"] and len(questions) == 2 and agent.etape == 4


def test_action_refusee_est_signalee_au_modele_et_pas_retentee():
    scenario = [("deplacer", {"src": DL + "\\a.pdf", "dst": DOCS}),
                ("deplacer", {"src": DL + "\\a.pdf", "dst": DOCS}),
                ("terminer", {"resume": "Je n'ai rien déplacé : refusé."})]
    agent, modele, systeme, questions, journal = agent_avec(scenario, confirmer=False)
    run(agent.executer("déplace a.pdf"))
    assert DL + "\\a.pdf" in systeme.fichiers and len(systeme.fichiers) == 2
    assert any("Refusé" in str(c) for c in modele.contenus[1])   # le modèle a vu le refus au tour suivant


def test_arret_d_urgence():
    holder = {}

    def scenario(n, contenus):
        if n == 1:
            holder["agent"].arret.set()   # « stop » prononcé pendant l'étape 1
        return ("lister_dossier", {"chemin": DL}) if n < 2 else ("deplacer", {"src": DL + "\\a.pdf", "dst": DOCS})
    agent, modele, systeme, questions, journal = agent_avec(scenario)
    holder["agent"] = agent
    assert run(agent.executer("tâche")) == "Agent arrêté sur votre demande."
    assert DL + "\\a.pdf" in systeme.fichiers and questions == []


def test_budget_d_etapes():
    agent, modele, systeme, questions, journal = agent_avec([("lister_dossier", {"chemin": DL})], max_etapes=3)
    r = run(agent.executer("tâche sans fin"))
    assert r.startswith("Je m'arrête") and "Voici ce que j'ai fait." in r and agent.etape == 3


def test_budget_de_duree():
    agent, modele, systeme, questions, journal = agent_avec([("lister_dossier", {"chemin": DL})], max_duree_s=-1)
    r = run(agent.executer("tâche"))
    assert r.startswith("Je m'arrête") and modele.appels == 0


def test_fenetre_sensible_arrete_la_tache():
    systeme = FauxSysteme(fenetres=[{"titre": "Ma Banque - Mes comptes", "processus": "chrome.exe", "premier_plan": True}])
    agent, modele, _, questions, journal = agent_avec([("lister_dossier", {"chemin": DL})], systeme=systeme)
    r = run(agent.executer("tâche"))
    assert "sensible" in r and modele.appels == 0


def test_fenetre_sensible_apparue_en_cours_de_tache():
    systeme = FauxSysteme(fichiers={DL + "\\a.pdf": "A"}, dossiers=[DL], fenetres=[{"titre": "Explorateur", "processus": "explorer.exe", "premier_plan": True}])

    def scenario(n, contenus):
        if n == 0:
            systeme._fenetres[0]["titre"] = "Gestionnaire de mots de passe"   # une fenêtre sensible passe au premier plan
            return ("lister_dossier", {"chemin": DL})
        return ("terminer", {"resume": "ne devrait pas arriver"})
    agent, modele, _, q, j = agent_avec(scenario, systeme=systeme)
    assert "sensible" in run(agent.executer("tâche")) and modele.appels == 1


def test_panne_d_outil_puis_correction():
    scenario = [("lister_dossier", {"chemin": "C:\\Users\\neyor\\Inexistant"}),
                ("lister_dossier", {"chemin": DL}),
                ("terminer", {"resume": "Trouvé."})]
    agent, modele, systeme, q, j = agent_avec(scenario)
    assert run(agent.executer("liste")) == "Trouvé."
    assert any("Erreur" in str(c) for c in modele.contenus[1]) and any("a.pdf" in str(c) for c in modele.contenus[2])


def test_pas_d_outil_rend_le_texte_du_modele():
    agent, *_ = agent_avec(["Voilà, c'est fait."])
    assert run(agent.executer("tâche")) == "Voilà, c'est fait."


def test_noter_est_redonne_au_modele():
    scenario = [("noter", {"texte": "le PDF est dans Téléchargements"}), ("terminer", {"resume": "ok"})]
    agent, modele, *_ = agent_avec(scenario)
    run(agent.executer("tâche"))
    assert "le PDF est dans Téléchargements" in str(modele.contenus[1])
