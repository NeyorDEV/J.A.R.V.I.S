"""Les ajouts sont branchés partout : cylindre, prompt, action du modèle, invité, sauvegarde."""
import asyncio
import builtins

import pytest

pytest.importorskip("pyatv")   # absent de la CI

from core import actions_ia, injection, registre_actions, sauvegarde, traitement  # noqa: F401
from core.prompt_builder import composer_prompt_systeme

NOUVEAUX = ("resoudre_proactif", "resoudre_annulation", "resoudre_sources", "resoudre_reglages_voix", "resoudre_quotidien", "resoudre_video")


def test_invite_et_ordre():
    assert set(NOUVEAUX) <= traitement._INTERDITS_INVITE and set(NOUVEAUX) <= set(traitement._ORDRE_RESOLVEURS)


def test_prompt_annonce_les_commandes_locales():
    assert "commande_jarvis" in composer_prompt_systeme(texte="est-ce que j'ai eu des notifications pendant mon absence")
    assert "commande_jarvis" not in composer_prompt_systeme(texte="allume la lumière du salon")


def test_action_du_modele_liste_fermee(monkeypatch):
    from core import actions_ia_services as S
    dites, vues = [], []

    async def sources(p):
        vues.append(p)
        return "trois notifications" if "notifications" in p else None
    monkeypatch.setattr(builtins, "resoudre_sources", sources, raising=False)
    for nom in ("resoudre_quotidien", "resoudre_proactif", "resoudre_annulation", "resoudre_journal", "resoudre_briefing", "resoudre_reglages_voix"):
        monkeypatch.setattr(builtins, nom, (lambda p: None) if nom != "resoudre_reglages_voix" else (lambda p: "INTERDIT"), raising=False)
    monkeypatch.setattr(S, "parler", dites.append)
    for phrase in ("lis mes notifications", "toujours oui pour github"):
        asyncio.run(registre_actions.executer("commande_jarvis", {"phrase": phrase}, "{}", "", ""))
    assert dites[0] == "trois notifications" and dites[1].startswith("Je n'ai pas compris")
    assert "commande_jarvis" in registre_actions.RESERVEES and "commande_jarvis" in injection.ACTIONS_A_CONFIRMER


def test_sauvegarde():
    assert {"revisions.json", "proactif.json"} <= set(sauvegarde.FICHIERS)
