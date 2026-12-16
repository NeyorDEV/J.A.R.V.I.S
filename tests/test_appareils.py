"""Appareils appairés (core/appareils.py) : accès réseau désactivé par défaut, code à usage unique, jeton révocable, classement des connexions.
Fichiers temporaires, aucun réseau."""
import pytest

from core import appareils as A


@pytest.fixture
def stock(monkeypatch, tmp_path):
    monkeypatch.setattr(A, "FICHIER", str(tmp_path / "appareils.json"))
    A._codes.clear()
    A._echecs.clear()


def _appairer(nom="iPhone de Neyor"):
    return A.echanger_code(A.nouveau_code(), nom)


def test_code_a_usage_unique_et_jeton(stock):
    code = A.nouveau_code()
    assert len(code) == 8 and code.isdigit()
    appareil, jeton = A.echanger_code(code, "  iPhone   de Neyor ")
    assert appareil["nom"] == "iPhone de Neyor" and appareil["complet"] is False and "jeton_hash" not in appareil
    assert A.echanger_code(code, "x") is None   # déjà utilisé
    assert A.verifier_jeton(jeton)["id"] == appareil["id"]
    assert A.verifier_jeton(jeton + "x") is None and A.verifier_jeton("") is None and A.verifier_jeton(None) is None
    brut = open(A.FICHIER, encoding="utf-8").read()
    assert jeton not in brut   # seule l'empreinte est gardée


def test_code_expire(stock, monkeypatch):
    code = A.nouveau_code()
    t = A.time.monotonic()
    monkeypatch.setattr(A.time, "monotonic", lambda: t + A.VALIDITE_CODE_S + 1)
    assert A.echanger_code(code, "x") is None


def test_trop_d_essais_bloquent_meme_le_bon_code(stock):
    code = A.nouveau_code()
    for _ in range(A.MAX_ECHECS):
        assert A.echanger_code("00000000", "x") is None
    assert A.echanger_code(code, "x") is None


def test_revoquer_et_droits_complets(stock):
    appareil, jeton = _appairer("Tablette salon")
    assert A.definir_complet("tablette salon", True) == "Tablette salon"
    assert A.verifier_jeton(jeton)["complet"] is True
    assert A.revoquer(appareil["id"]) == "Tablette salon"
    assert A.verifier_jeton(jeton) is None and A.lister() == []
    assert A.revoquer("inconnu") is None


@pytest.mark.parametrize("origine,ip,entetes,acces,attendu", [
    (None, "127.0.0.1", {}, False, "local"),                                         # fenêtre native du HUD
    ("http://localhost:5173", "127.0.0.1", {}, False, "local"),                      # HUD dans le navigateur du PC
    ("http://127.0.0.1:5173", "::1", {}, False, "local"),
    ("chrome-extension://abcd", "127.0.0.1", {}, False, "local"),
    ("chrome-extension://abcd", "192.168.1.20", {}, True, "refuse"),                 # l'extension n'existe que sur ce PC
    ("http://localhost:4173", "127.0.0.1", {}, False, "refuse"),                     # autre serveur local (Vue de Dieu)
    ("https://site-quelconque.com", "127.0.0.1", {}, True, "refuse"),                # site web ouvert dans le navigateur du PC
    ("null", "127.0.0.1", {}, True, "refuse"),
    ("http://192.168.1.50:5173", "192.168.1.50", {}, False, "refuse"),               # accès téléphone désactivé
    ("http://192.168.1.50:5173", "192.168.1.50", {}, True, "distant"),
    ("http://100.101.102.103:5173", "100.101.102.103", {}, True, "distant"),         # Tailscale
    ("https://pc.tail1234.ts.net", "127.0.0.1", {"Tailscale-User-Login": "x"}, True, "distant"),   # tailscale serve : arrive de 127.0.0.1
    ("http://8.8.8.8:5173", "8.8.8.8", {}, True, "refuse"),                          # adresse publique
    ("http://192.168.1.50:6000", "192.168.1.50", {}, True, "refuse"),                # mauvais port
    (None, "192.168.1.50", {}, False, "refuse"),
    (None, "192.168.1.50", {}, True, "distant"),                                     # client natif sur le réseau : jeton exigé
    (None, "127.0.0.1", {"X-Forwarded-For": "1.2.3.4"}, True, "distant"),            # relais local qui masque l'origine réelle
    ("http://localhost:5173", "127.0.0.1", {"X-Forwarded-For": "1.2.3.4"}, False, "refuse"),
    ("http://localhost:5173", "192.168.1.50", {}, True, "refuse"),                   # « localhost » prétendu depuis le réseau
])
def test_classement_des_connexions(stock, monkeypatch, origine, ip, entetes, acces, attendu):
    monkeypatch.setattr(A, "acces_actif", lambda: acces)
    assert A.classer_connexion(origine, ip, entetes) == attendu


def test_reglage_acces_desactive_par_defaut(stock):
    assert A.acces_actif() is False
    A.definir_acces(True)
    assert A.acces_actif() is True


def test_un_appareil_distant_n_a_que_les_messages_de_commande():
    assert "user_input" in A.TYPES_DISTANTS and "confirm_response" in A.TYPES_DISTANTS
    for dangereux in ("update_settings", "read_file", "write_file", "logiciels_desinstaller", "restart", "vault_unlock", "ha_call_service", "toggle_mic"):
        assert dangereux not in A.TYPES_DISTANTS
