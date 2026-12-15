"""Atelier 3D : contrôle et exécution isolée des scripts écrits par le modèle."""
import os
import subprocess
import sys

import pytest

from module import atelier_script as sc

CUBE = """import trimesh
SIDE = 10.0
def build():
    return trimesh.creation.box(extents=[SIDE, SIDE, SIDE])
"""


def _python_avec_trimesh():
    """python qui sait importer trimesh : PY_CAO, sinon celui des tests ; None sinon."""
    for p in (os.environ.get("PY_CAO"), sys.executable):
        if p and subprocess.run([p, "-c", "import trimesh, manifold3d"], capture_output=True).returncode == 0:
            return p
    return None


def test_verifier_refuse_import_os():
    assert sc.verifier_code("import os\ndef build():\n    return 1\n")


@pytest.mark.parametrize("code", [
    "def build():\n    open('x')\n",
    "def build():\n    return getattr(__builtins__, 'ex' + 'ec')\n",
    "def build():\n    return __import__('os')\n",
    "def build():\n    return eval('1')\n",
])
def test_verifier_refuse_appels_caches(code):
    assert sc.verifier_code(code)


def test_verifier_accepte_cube():
    assert sc.verifier_code(CUBE) == []


def test_verifier_exige_build():
    assert sc.verifier_code("import math\nA = 1.0\n")


def test_verifier_syntaxe_invalide():
    assert sc.verifier_code("def build(:\n")


def test_lire_constantes():
    assert sc.lire_constantes("A = 10.0\nb = 3\nN = 4\nS = 'x'\n") == {"A": 10.0, "N": 4.0}


def test_remplacer_constantes():
    out = sc.remplacer_constantes("A = 10.0\nB = 2\n", {"A": 12.5})
    assert sc.lire_constantes(out) == {"A": 12.5, "B": 2.0}


@pytest.mark.parametrize("valeurs", [{"A": 0}, {"A": -3}, {"A": 10000}, {"INCONNUE": 5}])
def test_remplacer_constantes_refuse(valeurs):
    with pytest.raises(ValueError):
        sc.remplacer_constantes("A = 10.0\n", valeurs)


def test_executer_cube(tmp_path):
    py = _python_avec_trimesh()
    if not py:
        pytest.skip("pas de python avec trimesh (définir PY_CAO)")
    r = sc.executer_script(CUBE, tmp_path, py)
    assert r.ok, r.erreur
    assert r.stats["ferme"] and r.stats["pieces"] == 1
    assert all(abs(d - 10) < 1e-6 for d in r.stats["dims"])
    assert r.stl and r.stl.exists()


def test_executer_boucle_infinie_tuee(tmp_path):
    r = sc.executer_script("def build():\n    while True:\n        pass\n", tmp_path, sys.executable, delai_s=2)
    assert not r.ok and "délai" in r.erreur


def test_executer_erreur_du_script(tmp_path):
    r = sc.executer_script("def build():\n    raise ValueError('oups')\n", tmp_path, sys.executable)
    assert not r.ok and "oups" in r.erreur


def test_executer_code_refuse_n_est_pas_lance(tmp_path):
    r = sc.executer_script("import os\ndef build():\n    os.system('echo hi > pwned.txt')\n", tmp_path, sys.executable)
    assert not r.ok and not (tmp_path / "pwned.txt").exists()
