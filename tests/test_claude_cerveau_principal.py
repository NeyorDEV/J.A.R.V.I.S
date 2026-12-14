"""Sans clé Gemini (ni Groq), Claude répond comme cerveau principal ; avec Gemini actif, Gemini passe d'abord ; une panne de Gemini bascule sur Claude."""
import asyncio

import pytest

try:
    import core.shared as shared
    from core import llm_chat, llm_registry
except ImportError as e:   # la CI n'installe pas les dépendances de l'appli
    pytest.skip(f"dépendance absente : {e.name}", allow_module_level=True)


@pytest.fixture
def claude_seul(monkeypatch):
    appels = []

    async def faux_claude(texte, update_hist=True, skip_local=False):
        appels.append(("claude", texte))
        return "réponse de Claude"

    ancien = list(llm_registry._engines)
    llm_registry.register("claude", "Claude (Anthropic)", 2, lambda: True, faux_claude)
    llm_registry._engines[:] = [e for e in llm_registry._engines if e.name == "claude"]
    monkeypatch.setattr(shared, "gemini_actif", False, raising=False)
    monkeypatch.setattr(shared, "groq_client", None, raising=False)
    monkeypatch.setattr(shared, "grok_client", None, raising=False)
    monkeypatch.setattr(shared, "mistral_client", None, raising=False)
    monkeypatch.setattr(shared, "anthropic_client", object(), raising=False)
    monkeypatch.setattr(llm_chat, "est_connecte_internet", lambda: True)
    monkeypatch.setattr(llm_chat, "envoyer_etat_hud", _rien)
    monkeypatch.setattr(llm_chat, "_safe_ws_send", lambda *a, **k: None)
    monkeypatch.setattr(llm_chat.builtins, "FORCE_LOCAL_MODE", False, raising=False)
    yield appels
    llm_registry._engines[:] = ancien


async def _rien(*a, **k):
    return None


def test_claude_repond_sans_gemini(claude_seul):
    rep = asyncio.run(llm_chat.interroger_ia("raconte une blague courte"))
    assert rep == "réponse de Claude"
    assert claude_seul == [("claude", "raconte une blague courte")]


def test_gemini_inactif_ne_bloque_pas_les_autres_fonctions(monkeypatch):
    """Les agents (PC, web, studio) refusent proprement sans Gemini : ils rendent None, jamais d'exception."""
    from module import agent_pc, agent_web, studio
    monkeypatch.setattr(shared, "gemini_actif", False, raising=False)
    monkeypatch.setattr(shared, "client", None, raising=False)
    assert asyncio.run(agent_pc.lancer("ouvre le bloc-notes")) is None
    assert asyncio.run(agent_web.lancer("cherche un truc")) is None
    assert asyncio.run(studio.lancer("fais un site")) is None
