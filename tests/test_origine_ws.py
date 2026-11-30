"""Filtre d'origine du WebSocket (core/ws_handler.py) : seul le HUD du PC (localhost:5173, boucle locale), l'extension et les clients natifs locaux passent, accès téléphone désactivé."""
from types import SimpleNamespace

import pytest

try:   # la CI n'installe que pytest et requests : sans les dépendances de l'appli, ce fichier est ignoré (il tourne dans le venv de JARVIS)
    from core.ws_handler import _classer
except ModuleNotFoundError as e:
    pytest.skip(f"dépendance absente : {e.name}", allow_module_level=True)


def ws(origine, ip="127.0.0.1"):
    return SimpleNamespace(request=SimpleNamespace(headers={"Origin": origine} if origine else {}), remote_address=(ip, 50000))


@pytest.mark.parametrize("origine", [None, "http://localhost:5173", "http://127.0.0.1:5173", "chrome-extension://abcdef"])
def test_acceptees(origine):
    assert _classer(ws(origine)) == "local"


@pytest.mark.parametrize("origine", ["null", "file://", "http://localhost:4173", "http://localhost", "https://evil.com", "http://localhost:5173.evil.com"])
def test_refusees(origine):
    assert _classer(ws(origine)) == "refuse"


def test_adresse_distante_refusee_tant_que_l_acces_telephone_est_desactive():
    assert _classer(ws(None, ip="192.168.1.50")) == "refuse"
    assert _classer(ws("http://192.168.1.50:5173", ip="192.168.1.50")) == "refuse"
