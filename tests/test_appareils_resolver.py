"""Commandes vocales des appareils (plugins/appareils_resolver.py) et adresses d'accès (core/acces_reseau.py) : tout est remplacé (réseau, Tailscale, HUD), rien n'est ouvert."""
import asyncio

import pytest

from core import acces_reseau as N
from core import appareils as A

try:
    from plugins import appareils_resolver as R
except ImportError as e:   # CI minimale
    pytest.skip(f"dépendance absente : {e.name}", allow_module_level=True)


@pytest.fixture
def banc(monkeypatch, tmp_path):
    monkeypatch.setattr(A, "FICHIER", str(tmp_path / "appareils.json"))
    A._codes.clear()
    A._echecs.clear()
    envois, questions = [], []
    import core.web_bridge as W
    monkeypatch.setattr(W, "diffuser_web_sync", lambda p: envois.append(p), raising=False)

    async def oui(websocket, message, *a, **k):
        questions.append(message)
        return True
    import core.confirmation as C
    monkeypatch.setattr(C, "demander_confirmation", oui)
    monkeypatch.setattr(N, "adresses", lambda: [("Wifi de la maison", "http://192.168.1.20:5173")])
    return envois, questions


def dire(phrase):
    return asyncio.run(R.resoudre_appareils(phrase))


def test_phrases_etrangeres_ne_sont_pas_prises(banc):
    for p in ("quelle heure est-il", "liste mes appareils connectés au réseau", "supprime la liste de courses", "connecte la lumière du salon", "mets de la musique"):
        assert dire(p) is None


def test_activer_et_couper_l_acces(banc):
    envois, _ = banc
    assert "Accès téléphone activé" in dire("active l'accès téléphone") and A.acces_actif() is True
    assert envois[-1]["bouton"]["type"] == "restart"
    assert "désactivé" in dire("désactive l'accès au téléphone") and A.acces_actif() is False


def test_appairage_refuse_tant_que_l_acces_est_coupe(banc):
    assert "désactivé" in dire("appaire mon téléphone")
    assert A._codes == {}


def test_appairage_affiche_un_qr_avec_le_code_dans_le_fragment(banc):
    pytest.importorskip("segno")   # absent de l'environnement minimal de la CI
    envois, _ = banc
    A.definir_acces(True)
    assert "Scannez le QR code" in dire("appaire mon téléphone")
    img = envois[-1]
    code = next(iter(A._codes))
    assert img["action"] == "display_image" and img["url"].startswith("data:image/svg+xml") and f"code {code[:4]} {code[4:]}" in img["prompt"]
    assert N.url_appairage("http://192.168.1.20:5173", code) == f"http://192.168.1.20:5173/telephone.html#code={code}"


def test_lister_donner_retirer_et_revoquer(banc):
    _, questions = banc
    assert "Aucun appareil" in dire("quels appareils sont appairés")
    A.echanger_code(A.nouveau_code(), "iPhone de Neyor")
    assert "iPhone de Neyor" in dire("mes appareils appairés")
    assert "accès complet" in dire("donne l'accès complet au téléphone") and A.lister()[0]["complet"] is True
    assert questions and "mêmes droits que le clavier" in questions[0]   # les droits complets passent par une confirmation
    assert "limité" in dire("retire l'accès complet au téléphone") and A.lister()[0]["complet"] is False
    assert "révoqué" in dire("révoque l'appareil iPhone de Neyor") and A.lister() == []


def test_https_tailscale_demande_confirmation(banc, monkeypatch):
    _, questions = banc
    monkeypatch.setattr(N, "tailscale", lambda: {"nom": "pc.x.ts.net", "ip": "100.1.2.3"})
    lancees = []
    monkeypatch.setattr(N, "activer_https_tailscale", lambda: lancees.append(1) or (True, "ok"))
    assert "publié en HTTPS" in dire("active le HTTPS Tailscale") and lancees == [1] and "tailscale serve" in questions[0]
    monkeypatch.setattr(N, "tailscale", lambda: None)
    assert "pas installé" in dire("active le https tailscale")


def test_adresses_classees_et_lecture_de_tailscale(monkeypatch):
    monkeypatch.setattr(N, "_json_tailscale", lambda *a: {"BackendState": "Running", "Self": {"DNSName": "pc.x.ts.net.", "TailscaleIPs": ["100.1.2.3", "fd7a::1"]}} if a[0] == "status"
                        else {"Web": {"pc.x.ts.net:443": {}}})
    monkeypatch.setattr(N, "ip_locale", lambda: "192.168.1.20")
    assert N.tailscale() == {"nom": "pc.x.ts.net", "ip": "100.1.2.3"}
    assert N.adresses() == [("Tailscale (HTTPS)", "https://pc.x.ts.net"), ("Tailscale", "http://100.1.2.3:5173"), ("Wifi de la maison", "http://192.168.1.20:5173")]
    monkeypatch.setattr(N, "_json_tailscale", lambda *a: None)   # Tailscale absent
    assert N.adresses() == [("Wifi de la maison", "http://192.168.1.20:5173")]


def test_commandes_du_remote_control(banc, monkeypatch, tmp_path):
    pytest.importorskip("cryptography")
    from core import remote_control as RC
    monkeypatch.setattr(RC, "FICHIER", str(tmp_path / "remote.json"))
    appels = []
    monkeypatch.setattr(RC, "lancer", lambda: appels.append("lancer") or True)
    monkeypatch.setattr(RC, "arreter", lambda: appels.append("arreter"))
    RC.ETAT.update(connecte=False, navigateurs=0, erreur="")
    assert "Indiquez d'abord l'adresse" in dire("active le remote control") and RC.actif() is False
    assert "n'ai pas compris" in dire("configure le relais")
    assert "n'ai pas compris" in dire("configure le relais http://exemple.com")
    assert "Relais enregistré" in dire("configure le relais https://jarvis-relais.moi.workers.dev") and RC.relais() == "https://jarvis-relais.moi.workers.dev"
    assert "Remote Control activé" in dire("active le Remote Control") and RC.actif() is True and appels == ["lancer"]
    assert "injoignable" in dire("état du remote control")
    RC.ETAT.update(connecte=True, navigateurs=2)
    assert "connecté au relais" in dire("où en est le remote control") and "2 navigateurs" in dire("où en est le remote control")
    assert "désactivé" in dire("désactive le contrôle à distance") and RC.actif() is False and appels[-1] == "arreter"
    assert "désactivé" in dire("état du remote control")
    assert dire("quelle heure est-il") is None


def test_appairage_par_le_remote_control(banc, monkeypatch, tmp_path):
    pytest.importorskip("segno")
    pytest.importorskip("cryptography")
    from core import remote_control as RC
    monkeypatch.setattr(RC, "FICHIER", str(tmp_path / "remote.json"))   # sinon l'identité du PC serait créée dans les vraies données
    envois, _ = banc
    RC.definir_relais("https://jarvis-relais.moi.workers.dev")
    RC.definir_actif(True)
    assert not A.acces_actif()   # le wifi n'est pas activé : le Remote Control suffit
    assert "Scannez le QR code" in dire("appaire mon téléphone")
    code = next(iter(A._codes))
    assert "Remote Control (partout)" in envois[-1]["prompt"] and f"&c={code}" in envois[-1]["prompt"] and "#r=" in envois[-1]["prompt"]
    RC.definir_actif(False)
    assert "désactivé" in dire("appaire mon téléphone")
