"""Double clap : détecté ; voix, frappe au clavier, bruit continu : ignorés."""
import pytest

pytest.importorskip("numpy")   # absent de la CI

import numpy as np

from core.claps import FS, Detecteur

_alea = np.random.default_rng(1)


def silence(s):
    return _alea.normal(0, 40, int(FS * s))


def clap(pic=12000, echo_ms=25):
    n = int(FS * 0.09)
    return _alea.normal(0, 1, n) * np.exp(-np.arange(n) / (FS * echo_ms / 1000 / 3)) * pic / 3


def voix(s=0.4, pic=15000):
    t = np.arange(int(FS * s)) / FS
    return (np.sin(2 * np.pi * 180 * t) + 0.4 * np.sin(2 * np.pi * 540 * t)) * pic / 1.4


def passer(*morceaux, pic_min=3000):
    d, evenements = Detecteur(pic_min), []
    x = np.clip(np.concatenate(morceaux), -32768, 32767).astype(np.int16)
    for i in range(0, len(x), 1024):   # les blocs tels que le micro les envoie
        evenements += d.alimenter(x[i:i + 1024].tobytes())
    return evenements


@pytest.mark.parametrize("ecart", [0.15, 0.25, 0.4, 0.5])
@pytest.mark.parametrize("pic, echo", [(6000, 15), (12000, 25), (32000, 60)])
def test_double_clap(ecart, pic, echo):
    ev = passer(silence(1), clap(pic, echo), silence(ecart), clap(pic, echo), silence(1.2))
    assert ev.count("clap") == 2 and ev.count("double") == 1


@pytest.mark.parametrize("decalage", range(0, 1024, 128))
def test_position_dans_le_bloc_indifferente(decalage):
    assert "double" in passer(silence(1 + decalage / FS), clap(), silence(0.25), clap(), silence(1.2))


def test_simple_clap_sans_reveil():
    assert passer(silence(1), clap(), silence(1.5)) == ["clap"]


def test_trop_espaces_ou_rafale():
    assert "double" not in passer(silence(1), clap(), silence(1.0), clap(), silence(1.2))
    frappe = [m for _ in range(8) for m in (clap(8000, 8), silence(0.12))]
    assert "double" not in passer(silence(1), *frappe, silence(1.2))


def test_voix_et_bruit_continu():
    assert passer(silence(1), voix(), silence(0.2), voix(), silence(1.2)) == []
    assert passer(silence(1), _alea.normal(0, 5000, FS * 3), silence(1)) == []


def test_clap_faible_sous_le_seuil():
    assert passer(silence(1), clap(1500), silence(0.25), clap(1500), silence(1.2)) == []
