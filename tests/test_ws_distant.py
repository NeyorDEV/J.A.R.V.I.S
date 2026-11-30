"""Serveur WebSocket de JARVIS avec un vrai client : un appareil distant (téléphone, simulé par l'en-tête Origin d'une adresse du réseau local) doit s'appairer ou présenter son jeton,
n'envoie que des commandes, et reçoit le régime « invité » tant que le créateur ne lui a pas donné l'accès complet. Port libre sur 127.0.0.1, rien n'est exécuté."""
import asyncio
import json

import pytest

pytest.importorskip("websockets")
try:
    from core import appareils as A
    from core import ws_handler as H
except ImportError as e:   # CI minimale : le serveur charge toute l'appli
    pytest.skip(f"dépendance absente : {e.name}", allow_module_level=True)

import websockets
from websockets.exceptions import ConnectionClosed

ORIGINE_TELEPHONE = "http://192.168.1.50:5173"


@pytest.fixture
def serveur(monkeypatch, tmp_path):
    monkeypatch.setattr(A, "FICHIER", str(tmp_path / "appareils.json"))
    A._codes.clear()
    A._echecs.clear()
    commandes = []

    async def faux_gerer(texte, **kw):
        commandes.append((texte, kw))

    async def rien(*a, **k):
        return None
    monkeypatch.setattr(H, "gerer_reponse_ia", faux_gerer)
    monkeypatch.setattr(H, "broadcast_weather_stats_once", rien)
    H.shared.CONNECTED_CLIENTS.clear()
    H.shared.APPAREILS_WS.clear()
    return commandes


async def _avec_serveur(scenario):
    async with websockets.serve(H.gerer_connexion_ws, "127.0.0.1", 0) as s:
        port = s.sockets[0].getsockname()[1]
        await scenario(f"ws://127.0.0.1:{port}")


async def _recevoir(ws, action, essais=20):
    for _ in range(essais):
        m = json.loads(await asyncio.wait_for(ws.recv(), 3))
        if m.get("action") == action:
            return m
    raise AssertionError(f"« {action} » jamais reçu")


def test_acces_desactive_refuse_tout_appareil_distant(serveur):
    async def scenario(uri):
        async with websockets.connect(uri, origin=ORIGINE_TELEPHONE) as ws:
            with pytest.raises(ConnectionClosed):
                await asyncio.wait_for(ws.recv(), 3)
    asyncio.run(_avec_serveur(scenario))


def test_mauvais_code_ou_jeton_refuse_et_rien_n_est_diffuse(serveur, monkeypatch):
    monkeypatch.setattr(A, "acces_actif", lambda: True)

    async def scenario(uri):
        for premier in ({"type": "appairer", "code": "12345678", "nom": "x"}, {"type": "auth", "jeton": "a" * 40}, {"type": "user_input", "text": "éteins le PC"}):
            async with websockets.connect(uri, origin=ORIGINE_TELEPHONE) as ws:
                await ws.send(json.dumps(premier))
                assert (await _recevoir(ws, "auth_refuse"))["action"] == "auth_refuse"
        assert not H.shared.APPAREILS_WS and not H.shared.CONNECTED_CLIENTS
    asyncio.run(_avec_serveur(scenario))
    assert serveur == []   # aucune commande n'a été exécutée


def test_appairage_puis_jeton_commandes_limitees_et_revocation(serveur, monkeypatch):
    monkeypatch.setattr(A, "acces_actif", lambda: True)
    code = A.nouveau_code()
    commandes = serveur
    jetons = []

    async def scenario(uri):
        async with websockets.connect(uri, origin=ORIGINE_TELEPHONE) as ws:
            await ws.send(json.dumps({"type": "appairer", "code": code, "nom": "iPhone de Neyor"}))
            ok = await _recevoir(ws, "appairage_ok")
            jetons.append(ok["jeton"])
            assert (await _recevoir(ws, "auth_ok"))["complet"] is False
            await ws.send(json.dumps({"type": "update_settings", "settings": {"x": 1}}))       # réservé au HUD du PC
            await ws.send(json.dumps({"type": "read_file", "path": "C:/secret.txt"}))          # idem
            await ws.send(json.dumps({"type": "user_input", "text": "ma journée"}))
            await asyncio.sleep(0.3)
        # reconnexion avec le jeton seul
        async with websockets.connect(uri, origin=ORIGINE_TELEPHONE) as ws:
            await ws.send(json.dumps({"type": "auth", "jeton": jetons[0]}))
            assert (await _recevoir(ws, "auth_ok"))["nom"] == "iPhone de Neyor"
        # droits complets accordés : la commande suivante a ceux du clavier du PC
        A.definir_complet("iPhone de Neyor", True)
        async with websockets.connect(uri, origin=ORIGINE_TELEPHONE) as ws:
            await ws.send(json.dumps({"type": "auth", "jeton": jetons[0]}))
            assert (await _recevoir(ws, "auth_ok"))["complet"] is True
            await ws.send(json.dumps({"type": "user_input", "text": "mes mails"}))
            await asyncio.sleep(0.3)
        # révoqué : le jeton ne marche plus
        A.revoquer("iPhone de Neyor")
        async with websockets.connect(uri, origin=ORIGINE_TELEPHONE) as ws:
            await ws.send(json.dumps({"type": "auth", "jeton": jetons[0]}))
            await _recevoir(ws, "auth_refuse")
    asyncio.run(_avec_serveur(scenario))
    assert [(t, kw.get("profil"), kw.get("de_confiance")) for t, kw in commandes] == [("ma journée", "guest", False), ("mes mails", None, True)]


def test_hud_local_sans_origine_n_a_pas_de_poignee_de_main(serveur):
    async def scenario(uri):
        async with websockets.connect(uri) as ws:   # fenêtre native : aucune origine
            m = await _recevoir(ws, "langue")
            assert m["action"] == "langue"
            await ws.send(json.dumps({"type": "user_input", "text": "bonjour"}))
            await asyncio.sleep(0.3)
    asyncio.run(_avec_serveur(scenario))
    assert [(t, kw.get("de_confiance"), kw.get("profil")) for t, kw in serveur] == [("bonjour", True, None)]
