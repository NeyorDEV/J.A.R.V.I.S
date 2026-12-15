"""Atelier 3D : comparaison photos / rendus du modèle et corrections (3 tours au plus)."""
import asyncio
import json

import pytest

from module import atelier, atelier_comparer as cmp
from module.atelier_projets import Projets
from module.atelier_script import Resultat
from tests.atelier_faux import CUBE, FauxEffets, bloc, pret

PHOTOS = [b"jpg1", b"jpg2", b"jpg3", b"jpg4"]


def verdict(conforme, corrections=""):
    return json.dumps({"conforme": conforme, "corrections": corrections})


@pytest.fixture
def projets(tmp_path):
    p = Projets(tmp_path / "a")
    asyncio.run(atelier.modeliser("un cube", FauxEffets([pret("cube"), bloc()]), p))
    return p


def run(f, projets, **kw):
    return asyncio.run(cmp.affiner("cube", PHOTOS, f, projets, **kw))


def test_conforme_des_le_premier_tour_ne_change_rien(projets):
    f = FauxEffets([verdict(True)])
    r = run(f, projets)
    assert r == {"tours": 1, "conforme": True} and [v["n"] for v in projets.versions("cube")] == [1]
    consigne, demande, images = f.appels_modele[0]
    assert images[:4] == PHOTOS and len(images) == 7   # 4 photos puis 3 rendus


def test_s_arrete_a_trois_tours(projets):
    f = FauxEffets([verdict(False, "plus large"), bloc(), verdict(False, "plus haut"), bloc(), verdict(False, "arrondi"), bloc()])
    r = run(f, projets)
    assert r["tours"] == 3 and not r["conforme"]
    assert [v["n"] for v in projets.versions("cube")] == [1, 2, 3, 4]


def test_la_correction_recoit_les_photos_et_le_defaut(projets):
    f = FauxEffets([verdict(False, "plus large"), bloc(), verdict(True)])
    run(f, projets)
    consigne, demande, images = f.appels_modele[1]   # appel de génération du tour 1
    assert "plus large" in demande and images == PHOTOS


def test_tour_qui_echoue_garde_la_version_courante(projets):
    f = FauxEffets([verdict(False, "x"), bloc(), bloc()], [Resultat(False, erreur="a"), Resultat(False, erreur="b")])
    r = run(f, projets)
    assert r["tours"] == 1 and [v["n"] for v in projets.versions("cube")] == [1]


def test_pas_de_rendu_ne_bloque_pas(projets):
    f = FauxEffets([])
    f.sans_rendu = True
    assert run(f, projets) == {"tours": 0, "conforme": False} and f.appels_modele == []


def test_reponse_du_modele_illisible_arrete_sans_changer(projets):
    f = FauxEffets(["pas du json"])
    assert run(f, projets)["conforme"] is False and [v["n"] for v in projets.versions("cube")] == [1]


def test_scan_complet_passe_par_la_comparaison(tmp_path):
    projets = Projets(tmp_path / "b")
    f = FauxEffets([pret("objet"), bloc(), verdict(True)], reponses_user=["30 mm"])
    from tests.test_atelier_scan import FausseCam, _flux, vite
    r = asyncio.run(atelier.scanner_et_modeliser(f, FausseCam(_flux(0, 5, 10, 15)), projets, vues=4, encoder=lambda i: b"jpg", dormir=vite))
    assert r["ok"] and f.rendus_demandes == 1 and "photos" in r["message"]


def test_rendu_reel_png(tmp_path):
    """Vrai rendu dans le venv isolé (PY_CAO avec trimesh + manifold3d + pillow) ; ignoré sans lui."""
    import os
    import subprocess

    from module import atelier_script as sc
    from module.atelier_effets import EffetsReels
    py = os.environ.get("PY_CAO")
    if not py or subprocess.run([py, "-c", "import trimesh, manifold3d, PIL"], capture_output=True).returncode != 0:
        pytest.skip("pas de venv avec trimesh + pillow (définir PY_CAO)")
    r = sc.executer_script(CUBE, tmp_path / "w", py)
    assert r.ok, r.erreur
    vues = EffetsReels(py).rendre(r.stl, 3)
    assert len(vues) == 3 and all(v.startswith(b"\x89PNG") and len(v) > 500 for v in vues)
    (tmp_path / "vue.png").write_bytes(vues[0])


def test_rendu_sans_les_diagonales_des_triangles(tmp_path):
    """Les arêtes internes d'une face plate faisaient voir au modèle des branches qui n'existent pas."""
    import io
    import os

    from module import atelier_script as sc
    from module.atelier_effets import EffetsReels
    py = os.environ.get("PY_CAO")
    if not py:
        pytest.skip("définir PY_CAO")
    Image = pytest.importorskip("PIL.Image")
    r = sc.executer_script(CUBE, tmp_path / "w", py)
    img = Image.open(io.BytesIO(EffetsReels(py).rendre(r.stl, 1)[0])).convert("L")
    centre = img.crop((100, 100, 284, 284))
    assert max(centre.getdata()) == min(centre.getdata())   # face de dessus unie, sans diagonale
    assert min(img.getdata()) < 60                          # le contour reste dessiné
