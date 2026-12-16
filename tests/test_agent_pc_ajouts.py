"""Agent PC : question à l'utilisateur, web, fichiers visuels, reprise, filet des outils fichiers, Python du studio sans Docker."""
import asyncio

import pytest

pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxSysteme
from core import confirmation
from module import agent_pc, agent_pc_script, studio_hote
from module.agent_pc_outils import OutilsPC


def outils(**plus):
    async def confirmer(q):
        raise AssertionError("aucune autorisation attendue")

    return OutilsPC(FauxSysteme(), confirmer, lambda ev, **d: None, **plus)


def test_question_web_et_developpeur():
    async def repondre(q):
        return "bleu"

    async def web(q):
        return "il pleut"

    o = outils(repondre=repondre, web=web)
    assert "bleu" in asyncio.run(o.executer("demander", {"question": "couleur ?"}))
    assert "il pleut" in asyncio.run(o.executer("chercher_web", {"question": "météo"}))
    assert asyncio.run(o.executer("modifier_jarvis", {"demande": "x"})).startswith("Impossible")


def test_regarder_un_fichier(tmp_path):
    (tmp_path / "a.pdf").write_bytes(b"%PDF")
    (tmp_path / "a.exe").write_bytes(b"MZ")
    o = outils()
    asyncio.run(o.executer("regarder_fichier", {"chemin": str(tmp_path / "a.pdf")}))
    assert o.prendre_image() == (b"%PDF", "application/pdf")
    assert asyncio.run(o.executer("regarder_fichier", {"chemin": str(tmp_path / "a.exe")})).startswith("Impossible")


@pytest.mark.parametrize("dit,attendu,consomme", [("le fichier de mars", "le fichier de mars", True), ("arrête l'agent", None, False)])
def test_la_phrase_suivante_est_la_reponse(monkeypatch, dit, attendu, consomme):
    monkeypatch.setattr(confirmation, "_bandeau", lambda *a: None)
    monkeypatch.setattr("core.parole.parler", lambda t, *a, **k: None)

    async def scenario():
        tache = asyncio.create_task(confirmation.demander_reponse("lequel ?", timeout=5))
        await asyncio.sleep(0)
        assert not confirmation.resoudre_confirmation_vocale("autre voix", accord_permis=False)
        assert confirmation.resoudre_confirmation_vocale(dit) == consomme
        return await tache

    assert asyncio.run(scenario()) == attendu
    assert not confirmation.confirmation_en_attente()


def test_reprise_seulement_apres_une_tache_recente(monkeypatch):
    from plugins import agent_pc_resolver as r
    monkeypatch.setattr(agent_pc, "_dernier", None)
    assert agent_pc.reprise("") is None and asyncio.run(r.resoudre_agent_pc("refais-le")) is None
    monkeypatch.setattr(agent_pc, "_dernier", {"tache": "trie mes photos", "notes": ["n"], "resultat": "fait", "fin": agent_pc.time.time()})
    lancees = []

    async def faux(tache, origine=""):
        lancees.append((tache, origine))

    monkeypatch.setattr(r, "_executer", faux)

    async def scenario():
        await r.resoudre_agent_pc("non, fais-le autrement : par année")
        await asyncio.sleep(0)

    asyncio.run(scenario())
    assert "par annee" in lancees[0][0] and lancees[0][1] == "trie mes photos"


def test_ecraser_puis_annuler_avec_les_outils_fichiers(tmp_path, monkeypatch):
    from module.agent_pc_systeme import SystemeReel
    svg = str(tmp_path / "svg")
    reel = agent_pc_script.garder
    monkeypatch.setattr(agent_pc_script, "garder", lambda c, deplace=None: reel(c, svg, deplace))
    (tmp_path / "a.txt").write_text("un")
    (tmp_path / "b.txt").write_text("deux")
    SystemeReel().copier(str(tmp_path / "a.txt"), str(tmp_path / "b.txt"))
    agent_pc_script.annuler(svg)
    assert (tmp_path / "b.txt").read_text() == "deux"
    SystemeReel().deplacer(str(tmp_path / "a.txt"), str(tmp_path / "b.txt"))
    agent_pc_script.annuler(svg)
    assert (tmp_path / "a.txt").read_text() == "un" and (tmp_path / "b.txt").read_text() == "deux"


def test_python_du_studio_sans_docker(tmp_path):
    p, svg = tmp_path / "p", str(tmp_path / "svg")
    (p / "tests").mkdir(parents=True)
    (p / "tests" / "test_a.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(1, 1)\n")
    (p / "rate.py").write_text("raise SystemExit(3)")
    (p / "net.py").write_text("import os\nos.system('echo')")
    ok = studio_hote.executer(str(p), "python -m unittest discover -s tests -q", sauvegardes=svg)
    assert ok.code == 0 and "OK" in ok.sortie, ok.sortie
    assert studio_hote.executer(str(p), "python rate.py", sauvegardes=svg).code == 1
    assert "Refusé" in studio_hote.executer(str(p), "python net.py", sauvegardes=svg).sortie
    assert studio_hote.executer(str(p), "npm test", sauvegardes=svg).code == 2


def test_le_studio_ne_peut_pas_ecrire_hors_du_projet(tmp_path, monkeypatch):
    import tempfile
    p = tmp_path / "p"
    p.mkdir()
    monkeypatch.setenv("TEMP", str(tmp_path / "t"))   # sinon tmp_path est lui-même dans le dossier temporaire, toujours permis
    monkeypatch.setenv("TMP", str(tmp_path / "t"))
    (tmp_path / "t").mkdir()
    (p / "x.py").write_text("open('../dehors.txt','w')")
    assert tempfile.gettempdir()
    assert "hors du projet" in studio_hote.executer(str(p), "python x.py", sauvegardes=str(tmp_path / "svg")).sortie


def test_deux_lots_au_meme_instant(tmp_path, monkeypatch):
    from module import agent_pc_script as script
    instants = iter([5, 5, 6])
    monkeypatch.setattr(script.time, "time_ns", lambda: next(instants))
    monkeypatch.setattr(script.time, "strftime", lambda f: "20261216-000000-")
    assert script._nouveau_lot(str(tmp_path)) < script._nouveau_lot(str(tmp_path))
