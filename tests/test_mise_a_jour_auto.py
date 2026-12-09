"""mise_a_jour_auto : l'installateur n'est installé que si son SHA-256 correspond, et seulement s'il vient de la vérification du backend."""
import hashlib
import os

import pytest

try:   # la CI n'installe que pytest et requests : sans les dépendances de l'appli, ce fichier est ignoré
    from core import mise_a_jour_auto as maj
    from core import mises_a_jour
except (ModuleNotFoundError, AttributeError) as e:
    pytest.skip(f"dépendance absente : {e}", allow_module_level=True)

CONTENU = b"MZ" + b"installateur" * 5000
SHA = hashlib.sha256(CONTENU).hexdigest()
URL = maj.PREFIXE_TELECHARGEMENT + "v99.0.0/JARVIS-Setup-99.0.0.exe"


class FauxFlux:
    headers = {"Content-Length": str(len(CONTENU))}

    def __init__(self, contenu=CONTENU):
        self.contenu = contenu

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, n):
        for i in range(0, len(self.contenu), n):
            yield self.contenu[i:i + n]


def test_telecharge_et_verifie_l_empreinte(tmp_path):
    etapes = []
    chemin = maj.telecharger(URL, SHA, str(tmp_path), lambda e, p: etapes.append((e, p)), get=lambda *a, **k: FauxFlux())
    assert open(chemin, "rb").read() == CONTENU
    assert etapes[0][0] == "telechargement" and ("telechargement", 100) in etapes and etapes[-1] == ("verification", 100)


def test_empreinte_differente_supprime_le_fichier(tmp_path):
    with pytest.raises(maj.ErreurMaj, match="empreinte"):
        maj.telecharger(URL, SHA, str(tmp_path), get=lambda *a, **k: FauxFlux(CONTENU + b"x"))
    assert os.listdir(tmp_path) == []


def test_reseau_en_panne_donne_un_message_clair(tmp_path):
    def panne(*a, **k):
        raise ConnectionError("hors ligne")
    with pytest.raises(maj.ErreurMaj, match="Téléchargement impossible"):
        maj.telecharger(URL, SHA, str(tmp_path), get=panne)


@pytest.mark.parametrize("url,sha,attendu", [
    (URL, SHA, True),
    ("https://exemple.org/JARVIS-Setup.exe", SHA, False),                       # hors du dépôt
    (maj.PREFIXE_TELECHARGEMENT.replace("github.com", "github.com.evil.io") + "x.exe", SHA, False),
    (URL, "", False),                                                           # pas d'empreinte publiée : pas d'installation
    (URL, "pas-un-sha", False),
])
def test_installateur_fiable(url, sha, attendu):
    assert maj.installateur_fiable(url, sha) is attendu


def test_commande_silencieuse_dans_la_langue_de_l_utilisateur():
    c = maj.commande_installateur("C:/x/Setup.exe", "fr")
    assert c[0] == "C:/x/Setup.exe" and "/SILENT" in c and "/NORESTART" in c and c[-1] == "/LANG=french"
    assert maj.commande_installateur("C:/x/Setup.exe", "en")[-1] == "/LANG=english"


def test_la_verification_retient_l_installateur_et_son_empreinte(monkeypatch):
    class R:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"tag_name": "v99.0.0", "body": "", "assets": [{"name": "JARVIS-Setup-99.0.0.exe", "browser_download_url": URL, "digest": "sha256:" + SHA}]}
    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    r = mises_a_jour.verifier()
    assert r["etat"] == "disponible" and r["url"] == mises_a_jour.PAGE_TELECHARGEMENT
    assert mises_a_jour.installateur_vu() == {"url": URL, "sha256": SHA, "version": "99.0.0"}


def test_sans_installateur_reconnu_on_ouvre_la_page(monkeypatch):
    import asyncio
    import json
    import webbrowser
    ouvertes, envoyes = [], []
    monkeypatch.setattr(webbrowser, "open", ouvertes.append)
    monkeypatch.setattr(maj, "installe_par_installateur", lambda: False)

    class WS:
        async def send(self, m):
            envoyes.append(json.loads(m))
    asyncio.run(maj.ws_install_update(WS(), {"url": "https://evil.example/x.exe"}))   # l'adresse du HUD est ignorée
    assert ouvertes == [mises_a_jour.PAGE_TELECHARGEMENT] and envoyes[-1]["etat"] == "page"
