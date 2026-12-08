"""« annule la dernière modification » vise la plus récente, et le mode développeur s'en souvient après rechargement."""
import asyncio
import importlib

import pytest

pytest.importorskip("google.genai")

from module import agent_pc_script  # noqa: E402
from plugins import agent_pc_resolver, developer_resolver  # noqa: E402


def test_le_rechargement_garde_la_derniere_modification(monkeypatch):
    monkeypatch.setattr(developer_resolver, "_DERNIERS_FICHIERS_MODIFIES", ["backend/x.py"])
    importlib.reload(developer_resolver)
    assert developer_resolver._DERNIERS_FICHIERS_MODIFIES == ["backend/x.py"]


@pytest.mark.parametrize("quand, laisse_au_code", [(9e12, True), (1.0, False)])
def test_annule_vise_la_plus_recente(monkeypatch, tmp_path, quand, laisse_au_code):
    f = tmp_path / "a.txt"
    f.write_text("avant", encoding="utf-8")
    agent_pc_script.garder([str(f)])
    monkeypatch.setattr(developer_resolver, "_DERNIERS_FICHIERS_MODIFIES", ["backend/x.py"])
    monkeypatch.setattr(developer_resolver, "_MODIFIE_A", quand)
    reponse = asyncio.run(agent_pc_resolver.resoudre_agent_pc("annule la dernière modification"))
    assert (reponse is None) == laisse_au_code
