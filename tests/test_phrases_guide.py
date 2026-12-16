"""Chaque phrase donnée à l'utilisateur est reconnue ; les points qui n'avaient pas de test en ont un."""
import asyncio

import pytest

from module import briefing
from plugins import agent_pc_resolver, annulation_resolver, journal_resolver, perso_resolver, proactif_resolver, quotidien_resolver, reglages_voix_resolver, sources_resolver


@pytest.mark.parametrize("motif, phrase", [
    (annulation_resolver._DEMANDE, "annule la dernière action"), (annulation_resolver._DEMANDE, "annule ça"), (annulation_resolver._DEMANDE, "reviens en arrière"),
    (agent_pc_resolver._AJOUT, "ajoute à la tâche : trie aussi les photos"), (agent_pc_resolver._CONCLURE, "conclus maintenant"),
    (reglages_voix_resolver._CORRIGE, "quand tu entends diseur, comprends Deezer"), (reglages_voix_resolver._REGLE, "toujours oui pour github"),
    (reglages_voix_resolver._REGLE, "demande-moi pour github"), (reglages_voix_resolver._REGLE, "jamais pour github"),
    (reglages_voix_resolver._STATS, "tes statistiques"), (reglages_voix_resolver._JOURNAL, "vérifie ton journal"),
    (proactif_resolver._SURVEILLE, "surveille le sujet voiture autonome"), (proactif_resolver._ARRETE, "arrête de surveiller voiture autonome"),
    (proactif_resolver._LISTE, "qu'est-ce que tu surveilles"), (proactif_resolver._OUI, "fais-le"), (proactif_resolver._NON, "ignore la carte"), (proactif_resolver._REACTIVE, "réactive les cartes"),
    (sources_resolver._LIRE, "lis mes notifications"), (sources_resolver._DE, "ai-je une réponse sur Discord"), (sources_resolver._GUET, "préviens-moi si Paul écrit"),
    (sources_resolver._IMPORT, "importe mon historique"), (sources_resolver._WHATSAPP, "réponds à Paul sur WhatsApp : j'arrive"),
    (quotidien_resolver._POMODORO, "lance un pomodoro de 40 minutes"), (quotidien_resolver._CARTE, "ajoute une carte : capitale du Pérou = Lima"),
    (quotidien_resolver._INTERROGE, "interroge-moi"), (quotidien_resolver._REPONSE, "la réponse est Lima"), (quotidien_resolver._DISQUE, "qu'est-ce qui prend de la place dans mes documents"),
    (perso_resolver._VERIFIE, "verifie avec la camera"), (perso_resolver._CAMERA, "regarde moi"),
])
def test_phrase_reconnue(motif, phrase):
    assert motif.match(phrase)


def test_revue_et_priorites():
    assert journal_resolver.demande("revue de la semaine")
    assert briefing.demande("mes trois priorites")


def test_deuxieme_photo_compare_a_la_premiere(monkeypatch):
    pytest.importorskip("PIL")   # absent de la CI
    from module import vision_module
    questions = []

    async def camera(q=None):
        questions.append(q)
        return "le fil rouge est mal placé"
    monkeypatch.setattr(vision_module, "vision_camera", camera)
    perso_resolver._vu = None
    assert asyncio.run(perso_resolver.resoudre_perso("vérifie avec la caméra")) is None   # rien à vérifier sans première photo
    asyncio.run(perso_resolver.resoudre_perso("regarde-moi"))
    asyncio.run(perso_resolver.resoudre_perso("vérifie avec la caméra"))
    assert len(questions) == 2 and "Deuxième photo" in questions[1] and "fil rouge" in questions[1]
    perso_resolver._vu = None


@pytest.mark.parametrize("choix, accord, envoye, demande", [("jamais", True, False, 0), ("toujours", False, True, 0), ("demander", False, False, 1), ("demander", True, True, 1)])
def test_autorisation_mcp(monkeypatch, choix, accord, envoye, demande):
    pytest.importorskip("dotenv")   # absent de la CI
    from core import autorisations, confirmation, mcp_client
    from plugins import services_resolver
    envois, questions = [], []

    async def confirmer(*a, **k):
        questions.append(a)
        return accord

    async def executer(serveur, instruction):
        envois.append(serveur)
        return "ok"
    monkeypatch.setattr(autorisations, "lire", lambda cle: choix)
    monkeypatch.setattr(confirmation, "demander_confirmation", confirmer)
    monkeypatch.setattr(mcp_client, "executer_action_mcp", executer)
    asyncio.run(services_resolver._mcp("github", "liste mes dépôts"))
    assert bool(envois) is envoye and len(questions) == demande
