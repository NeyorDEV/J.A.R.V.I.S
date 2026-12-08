"""Agent PC et agent web en même temps : écran réservé au web, questions en file, arrêt par agent."""
import asyncio

import pytest

pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxSysteme, FauxUIA
from core import confirmation
from module import agent_pc, agent_web, studio
from module.agent_pc_outils import OutilsPC


def outils():
    async def confirmer(q):
        return True
    return OutilsPC(FauxSysteme(fichiers={"C:\\a\\f.txt": "x"}), confirmer, lambda ev, **d: None, uia=FauxUIA({"Bloc": [{"nom": "Zone"}]}))


def test_les_fichiers_passent_et_l_ecran_attend():
    o = outils()
    occupe = [True]
    o.ecran_occupe = lambda: occupe[0]

    async def scenario():
        assert "f.txt" in await o.executer("lister_dossier", {"chemin": "C:\\a"})
        clic = asyncio.create_task(o.executer("cliquer", {"ref": 1}))
        await asyncio.sleep(0.05)
        assert not clic.done()
        occupe[0] = False
        return await clic

    assert "Relis" in asyncio.run(scenario()) and o.uia.clics == []


def test_arret_pendant_l_attente():
    o = outils()
    o.ecran_occupe = o.arret_demande = lambda: True
    assert asyncio.run(o.executer("voir_fenetre", {})).startswith("Refusé")


def test_la_deuxieme_question_attend_la_premiere(monkeypatch):
    monkeypatch.setattr(confirmation, "_bandeau", lambda *a: None)
    monkeypatch.setattr("builtins.parler", lambda t: None, raising=False)
    monkeypatch.setattr(confirmation, "consigner", lambda *a, **k: None)

    async def scenario():
        un = asyncio.create_task(confirmation.a_son_tour(lambda: confirmation.demander_confirmation(None, "un ?", timeout=5)))
        deux = asyncio.create_task(confirmation.a_son_tour(lambda: confirmation.demander_reponse("deux ?", timeout=5)))
        await asyncio.sleep(0.05)
        confirmation.resoudre_confirmation_vocale("oui")
        assert await un is True
        await asyncio.sleep(0.4)
        confirmation.resoudre_confirmation_vocale("bleu")
        return await deux

    assert asyncio.run(scenario()) == "bleu"


@pytest.mark.parametrize("phrase,attendus", [("arrête l'agent web", ["web"]), ("arrête l'agent PC", ["pc"]), ("arrête l'agent", ["studio", "pc", "web"]), ("arrête tout", ["studio", "pc", "web"])])
def test_arret_par_agent(monkeypatch, phrase, attendus):
    from plugins import agent_web_resolver as r
    arretes = []
    for nom, module in (("studio", studio), ("pc", agent_pc), ("web", agent_web)):
        monkeypatch.setattr(module, "arreter", lambda nom=nom: arretes.append(nom) or True)
    assert asyncio.run(r.resoudre_agent_web(phrase)) and arretes == attendus


def test_arret_tout_sans_agent_laisse_passer():
    from plugins import agent_web_resolver as r
    assert asyncio.run(r.resoudre_agent_web("arrête tout")) is None
