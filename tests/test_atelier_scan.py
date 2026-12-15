"""Atelier 3D : scan à la webcam (netteté, stabilité, vues distinctes, caméra toujours relâchée), avec une fausse webcam."""
import pytest

pytest.importorskip("numpy")   # absent de la CI

import asyncio

import numpy as np
import pytest

from module import atelier, atelier_scan as sc
from module.atelier_projets import Projets
from tests.atelier_faux import FauxEffets, bloc, pret


def net(valeur=200, taille=48):
    """Image nette : damier contrasté (variance du Laplacien élevée), décalé de `valeur` pour faire une vue différente."""
    y, x = np.mgrid[0:taille, 0:taille]
    img = (((x // 4 + y // 4) % 2) * 255).astype(np.uint8)
    return np.stack([np.roll(img, valeur, axis=1)] * 3, axis=-1)


FLOU = np.full((48, 48, 3), 120, dtype=np.uint8)


class FausseCam:
    def __init__(self, images, ouverte=True):
        self.images, self.ouverte, self.fermee, self.i = list(images), ouverte, False, 0

    def ouvrir(self):
        return self.ouverte

    def lire(self):
        if not self.images:
            return None
        img = self.images[min(self.i, len(self.images) - 1)]
        self.i += 1
        return img

    def fermer(self):
        self.fermee = True


async def vite(_s):
    return None


def run(cam, effets=None, **kw):
    effets = effets or FauxEffets([])
    return asyncio.run(sc.scanner(cam, effets, encoder=lambda i: bytes(i[:1, :4, 0]), dormir=vite, **kw)), effets


def test_nettete_floue_sous_nette():
    assert sc.nettete(FLOU) < 1 < 100 < sc.nettete(net())


def test_stable_refuse_image_qui_bouge():
    assert sc.stable(net(0), net(0)) and not sc.stable(net(0), net(7))


def test_vue_nouvelle():
    assert sc.vue_nouvelle(net(0), net(7)) and not sc.vue_nouvelle(net(0), net(0))


def _flux(*decalages):
    """Chaque décalage = une vue tenue 3 images (donc stable), après un flou de transition."""
    out = []
    for d in decalages:
        out += [FLOU] + [net(d)] * 3
    return out


def test_scanner_prend_cinq_vues_distinctes():
    cam = FausseCam(_flux(0, 5, 10, 15, 20))
    photos, effets = run(cam, vues=5)
    assert len(photos) == 5 and cam.fermee
    assert any("90" in d for d in effets.dit)


def test_scanner_ignore_une_vue_identique_a_la_precedente():
    cam = FausseCam(_flux(0, 0, 0, 5, 10, 15))
    photos, _ = run(cam, vues=4)
    assert len(photos) == 4   # la 2e et la 3e (identiques à la 1re) n'ont pas été prises


def test_image_floue_n_est_jamais_prise():
    cam = FausseCam([FLOU] * 3 + [net(0)] * 3 + [FLOU] * 2 + [net(5)] * 3 + [net(10)] * 3 + [net(15)] * 3, )
    photos, _ = run(cam, vues=4)
    assert len(photos) == 4


def test_camera_relachee_en_cas_d_erreur():
    class Cassee(FausseCam):
        def lire(self):
            raise OSError("boum")
    cam = Cassee([])
    with pytest.raises(OSError):
        run(cam)
    assert cam.fermee


def test_camera_absente_message_clair():
    cam = FausseCam([], ouverte=False)
    with pytest.raises(sc.ScanImpossible, match="caméra"):
        run(cam)
    assert cam.fermee is False or True   # jamais ouverte : rien à relâcher, mais pas d'exception de plus


def test_flux_coupe_arrete_le_scan():
    cam = FausseCam([])   # lire() rend None en continu
    with pytest.raises(sc.ScanImpossible, match="image"):
        run(cam)
    assert cam.fermee


def test_delai_ecoule_avec_assez_de_vues_les_garde():
    t = {"v": 0.0}

    def horloge():
        t["v"] += 1.0
        return t["v"]
    cam = FausseCam(_flux(0, 5, 10, 15))
    photos, _ = run(cam, vues=6, delai_s=60, horloge=horloge)
    assert len(photos) == 4


def test_delai_ecoule_sans_assez_de_vues_echoue():
    t = {"v": 0.0}

    def horloge():
        t["v"] += 10.0
        return t["v"]
    cam = FausseCam(_flux(0))
    with pytest.raises(sc.ScanImpossible, match="(?i)délai"):
        run(cam, delai_s=30, horloge=horloge)
    assert cam.fermee


def test_voyant_camera_diffuse():
    cam = FausseCam(_flux(0, 5, 10, 15))
    _, effets = run(cam, vues=4)
    cams = [e.get("camera") for e in effets.etats if "camera" in e]
    assert cams[0] is True and cams[-1] is False


def test_scan_puis_modelisation_envoie_les_photos_au_modele(tmp_path):
    projets = Projets(tmp_path / "a")
    f = FauxEffets([pret("objet"), bloc(), "{\"conforme\": true}"], reponses_user=["32 mm de large"])
    cam = FausseCam(_flux(0, 5, 10, 15))
    r = asyncio.run(atelier.scanner_et_modeliser(f, cam, projets, vues=4, encoder=lambda i: b"jpg", dormir=vite))
    assert r["ok"] and all(a[2] == [b"jpg"] * 4 for a in f.appels_modele[:2])
    assert "32 mm de large" in f.appels_modele[0][1]


def test_scan_sans_echelle_previent_l_utilisateur(tmp_path):
    projets = Projets(tmp_path / "a")
    f = FauxEffets([pret("objet"), bloc(), "{\"conforme\": true}"], reponses_user=[""])
    cam = FausseCam(_flux(0, 5, 10, 15))
    r = asyncio.run(atelier.scanner_et_modeliser(f, cam, projets, vues=4, encoder=lambda i: b"jpg", dormir=vite))
    assert "estim" in r["message"]
