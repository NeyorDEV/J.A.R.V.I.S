"""Studio, tâche 9 : aperçu statique (vrai serveur local sur 127.0.0.1), serveur Docker (faux), capture (fausse)."""
import asyncio
import shutil
import socket
import time
import urllib.error
import urllib.request

import pytest

from module.studio_apercu import ServeurStatique
from module.studio_outils import OutilsDev
from module.studio_projets import Projets
from studio_faux import FauxExecuteur

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def run(o, nom, **a):
    return asyncio.run(o.executer(nom, a))


def _faire(tmp_path, docker="absent", reponse=True, capturer=None):
    q = []

    async def confirmer(x):
        q.append(x)
        return reponse
    P = Projets(str(tmp_path / "sb"))
    n = P.creer("t")
    ex = FauxExecuteur()
    return OutilsDev(P, n, confirmer, lambda ev, **d: None, executeur=ex, ctx_docker=lambda: docker, capturer=capturer), ex, q, P, n


def _get(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.status, r.read()


def test_serveur_statique_sert_index_et_rien_d_autre(tmp_path):
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "index.html").write_text("<p>bonjour</p>")
    (tmp_path / "secret.txt").write_text("SECRET")
    s = ServeurStatique(str(proj))
    s.demarrer()
    try:
        assert s.url.startswith("http://127.0.0.1:") and _get(s.url) == (200, b"<p>bonjour</p>")
        for chemin in ("../secret.txt", "..%2fsecret.txt", "%2e%2e/secret.txt"):
            try:
                st, corps = _get(s.url + chemin)
            except urllib.error.HTTPError as e:
                st, corps = e.code, b""
            assert st != 200 or b"SECRET" not in corps
    finally:
        s.arreter()


def test_arret_ferme_le_port(tmp_path):
    s = ServeurStatique(str(tmp_path))
    port = s.demarrer()
    s.arreter()
    time.sleep(0.2)
    with pytest.raises(OSError), socket.create_connection(("127.0.0.1", port), timeout=1):
        pass


def test_inactivite_arrete_le_serveur(tmp_path):
    s = ServeurStatique(str(tmp_path), inactivite=0.1)
    s.demarrer()
    time.sleep(0.6)
    assert not s.actif


def test_apercu_site_ne_demande_pas_docker_ni_autorisation(tmp_path):
    o, ex, q, P, n = _faire(tmp_path, docker="absent")
    assert run(o, "apercu", type="site").startswith("Aucun index.html")
    run(o, "ecrire", chemin="index.html", texte="<h1>salut</h1>")
    r = run(o, "apercu", type="site")
    try:
        assert "127.0.0.1" in r and o.apercu["type"] == "site" and q == []
        assert _get(o.apercu["url"])[1] == b"<h1>salut</h1>"
    finally:
        run(o, "arreter_apercu")
    assert o.apercu is None


def test_apercu_serveur_demande_l_autorisation_reseau(tmp_path):
    o, ex, q, *_ = _faire(tmp_path, docker="pret")
    assert run(o, "apercu", type="serveur", commande="python -m http.server 8000", port=8000).startswith("Serveur lancé")
    assert len(q) == 1 and ex.serveurs[0][1:] == ("python -m http.server 8000", 8000) and o.apercu["url"] == "http://127.0.0.1:8000/"


def test_apercu_serveur_refuse(tmp_path):
    o, ex, q, *_ = _faire(tmp_path, docker="pret", reponse=False)
    assert run(o, "apercu", type="serveur", commande="x", port=8000).startswith("Refusé") and ex.serveurs == []


def test_apercu_serveur_port_invalide(tmp_path):
    o, ex, q, *_ = _faire(tmp_path, docker="pret")
    assert run(o, "apercu", type="serveur", commande="x", port=80).startswith("Refusé")


def test_arreter_apercu_coupe_les_conteneurs(tmp_path):
    o, ex, q, *_ = _faire(tmp_path, docker="pret")
    run(o, "apercu", type="serveur", commande="x", port=8000)
    assert run(o, "arreter_apercu") == "Aperçu arrêté." and ex.arretes == 1


def test_capture_jointe_a_la_vue_suivante(tmp_path):
    o, *_ = _faire(tmp_path, capturer=lambda url, largeur=1280: b"PNG:" + url.encode() + str(largeur).encode())
    assert run(o, "capture_apercu").startswith("Aucun aperçu")
    run(o, "ecrire", chemin="index.html", texte="x")
    run(o, "apercu", type="site")
    try:
        assert run(o, "capture_apercu", largeur=390).startswith("Capture de la page entière à 390")
        assert o.prendre_image().endswith(b"390") and o.prendre_image() is None
    finally:
        run(o, "arreter_apercu")


def test_apercu_sortie(tmp_path):
    o, *_ = _faire(tmp_path)
    assert run(o, "apercu", type="sortie").startswith("Aucune sortie")
    o.derniere_sortie = "résultat"
    assert run(o, "apercu", type="sortie") == "résultat"
