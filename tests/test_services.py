"""Diagnostic des pannes, pièces jointes, rapport, serveurs MCP par réglage, tests du mode développeur. Aucun réseau."""
import asyncio
import base64
from types import SimpleNamespace

import pytest

pytest.importorskip("google.genai")
pytest.importorskip("chess")

from core import mcp_client
from module import diagnostic, pieces_jointes, rapport


def faux_client(recu):
    async def generer(model, contents):
        recu.append(contents)
        return SimpleNamespace(text="analyse")
    return SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generer)))


def test_diagnostic_sans_les_conversations(tmp_path):
    code = tmp_path / "backend" / "m.py"
    code.parent.mkdir()
    code.write_text("a = 1\nraise ValueError()\n", encoding="utf-8")
    journal = tmp_path / "run.log"
    journal.write_text(f'[DIT] mon secret erreur\nok\nTraceback (most recent call last):\n  File "{code}", line 2, in <module>\nValueError: non\n', encoding="utf-8")
    erreurs = diagnostic.erreurs_recentes(str(journal))
    assert "ValueError" in erreurs and "secret" not in erreurs
    assert "raise ValueError" in diagnostic.extraits_de_code(erreurs, racine=str(tmp_path))
    journal.write_text("tout va bien\n", encoding="utf-8")
    assert "aucune erreur" in asyncio.run(diagnostic.diagnostiquer(None, "m", str(journal)))


class FauxGmail:
    """Un mail avec une pièce jointe texte dont le nom essaie de sortir du dossier."""

    def users(self):
        return self

    def messages(self):
        return self

    def attachments(self):
        return SimpleNamespace(get=lambda **k: SimpleNamespace(execute=lambda: {"data": base64.urlsafe_b64encode(b"loyer 650 euros").decode()}))

    def list(self, **k):
        return SimpleNamespace(execute=lambda: {"messages": [{"id": "1"}]})

    def get(self, **k):
        payload = {"parts": [{"filename": "../../quittance.txt", "body": {"attachmentId": "a", "size": 15}}, {"filename": "x.exe", "body": {"size": 1}}]}
        return SimpleNamespace(execute=lambda: {"payload": payload})


def test_pieces_jointes():
    pieces = pieces_jointes.lire(FauxGmail())
    assert pieces == [("../../quittance.txt", "loyer 650 euros"), ("x.exe", None)]
    recu = []
    assert asyncio.run(pieces_jointes.resumer(faux_client(recu), "m", pieces)) == "analyse" and "loyer 650" in recu[0]
    assert "aucun mail" in asyncio.run(pieces_jointes.resumer(None, "m", []))


def test_rapport(tmp_path):
    chemin = rapport.ecrire("les panneaux ../ solaires", "Fait [1].", ["https://a.example"], str(tmp_path))
    texte = open(chemin, encoding="utf-8").read()
    assert "1. https://a.example" in texte and str(tmp_path) in chemin and ".." not in chemin


def test_serveurs_mcp_du_reglage(monkeypatch):
    monkeypatch.setattr(mcp_client, "MCP_SERVERS", {})
    mcp_client.charger_serveurs({"mcp_serveurs": {"Notion": {"url": "https://n.example/mcp", "jeton_env": "J"}, "local": {"url": "http://127.0.0.1:9/mcp"},
                                                  "clair": {"url": "http://ailleurs.example"}, "sansjeton": {"url": "https://x.example", "jeton_env": "ABSENT"}}}, env={"J": "t"})
    assert set(mcp_client.MCP_SERVERS) == {"notion", "local"}
    assert mcp_client.serveur_configure("notion") and mcp_client.serveur_configure("local")


def test_le_mode_developpeur_lance_les_tests(tmp_path):
    from plugins.developer_resolver import lancer_les_tests
    (tmp_path / "tests").mkdir()
    rate = lambda *a, **k: SimpleNamespace(returncode=1, stdout="FAILED test_x", stderr="")
    ok, message = lancer_les_tests(str(tmp_path), run=rate)
    assert not ok and "test_x" in message
    assert lancer_les_tests(str(tmp_path), run=lambda *a, **k: SimpleNamespace(returncode=0))[0]
    assert lancer_les_tests(str(tmp_path / "vide"), run=rate)[0]


@pytest.mark.parametrize("phrase,pris", [("pourquoi ça a planté ?", True), ("lis la pièce jointe", True), ("fais-moi un rapport sur le solaire", True),
                                         ("demande à Clara de venir", False), ("corrige les fautes", False), ("lis mes mails", False)])
def test_phrases(monkeypatch, phrase, pris):
    from plugins import services_resolver as r
    monkeypatch.setattr(r, "_en_fond", lambda c: c.close())
    assert (asyncio.run(r.resoudre_services(phrase)) is not None) == pris
