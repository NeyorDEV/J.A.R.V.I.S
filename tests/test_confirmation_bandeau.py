"""Toute demande d'accord s'affiche aussi à l'écran (un seul écran, pas de son)."""
import asyncio

from core import confirmation

VRAI = confirmation._bandeau   # avant que la fixture générale (conftest) le neutralise


def test_bandeau_affiche_la_question_puis_s_efface(monkeypatch):
    vus = []
    monkeypatch.setattr(confirmation, "_bandeau", vus.append)

    async def scenario():
        tache = asyncio.create_task(confirmation.demander_confirmation(None, "Cliquer à cet endroit ?"))
        await asyncio.sleep(0)
        confirmation.resoudre_confirmation_vocale("oui")
        return await tache

    assert asyncio.run(scenario()) is True
    assert vus == ["Cliquer à cet endroit ?", None]


def test_bandeau_dessine_par_la_fenetre_transparente(monkeypatch):
    from module import ecran_overlay

    recus = []
    monkeypatch.setattr(ecran_overlay, "get_overlay", lambda: type("O", (), {"bandeau": lambda self, t: recus.append(t)})())
    VRAI("Envoyer le mail ?")
    VRAI(None)
    assert recus == ["JARVIS attend votre accord\nEnvoyer le mail ?\nDites « oui » ou « non », ou répondez dans le HUD de JARVIS.", None]
