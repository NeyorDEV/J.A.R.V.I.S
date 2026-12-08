"""Mode développeur : il cherche et lit le code avant de le modifier, dans le seul périmètre permis."""
import asyncio
from types import SimpleNamespace

import pytest

pytest.importorskip("google.genai")
pytest.importorskip("chess")

from google.genai import types

from module import dev_lecture
from plugins import developer_resolver as dev


def test_chercher_et_lire_dans_le_perimetre():
    assert "backend/module/dev_lecture.py" in dev_lecture.chercher("def explorer(client", dev._chemin_projet, dev.ROOT_DIR)
    assert "async def explorer" in dev_lecture.lire("backend/module/dev_lecture.py", dev._chemin_projet)
    for interdit in (".env", "jarvis_config.json", "../x.py", "data/jarvis_run.log", "backend/core/voiceprints/neyor/a.py"):
        assert "non lisible" in dev_lecture.lire(interdit, dev._chemin_projet), interdit


def test_explorer_rend_les_extraits_lus():
    appel = types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(name="lire", args={"fichier": "backend/module/dev_lecture.py"}))])
    fini = types.Content(role="model", parts=[types.Part(text="prêt")])
    reponses = [appel, fini]
    client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **k: SimpleNamespace(candidates=[SimpleNamespace(content=reponses.pop(0))])))
    extraits = asyncio.run(dev_lecture.explorer(client, "m", "modifie", dev._chemin_projet, dev.ROOT_DIR))
    assert "MAX_TOURS = 12" in extraits and reponses == []
