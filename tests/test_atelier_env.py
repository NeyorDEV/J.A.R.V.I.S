"""Atelier 3D : venv isolé, créé seulement après accord, jamais dans celui de JARVIS."""
import asyncio
import sys

from module import atelier_env as env


def test_commandes_ciblent_le_venv_atelier_seulement(tmp_path):
    cmds = env.commande_installation(tmp_path)
    assert cmds[0][1:3] == ["-m", "venv"] and cmds[0][3] == str(tmp_path / "venv")
    pip = cmds[1]
    assert pip[0] == str(env.python_du_venv(tmp_path)) and pip[1:4] == ["-m", "pip", "install"]
    assert "trimesh==5.2.5" in pip and "manifold3d" in pip and "onnxruntime" not in " ".join(pip)


def test_refus_n_installe_rien(tmp_path):
    appels = []

    async def non(q):
        return False
    assert asyncio.run(env.preparer(tmp_path, non, lambda c: appels.append(c) or 0)) is False
    assert appels == []


def test_accord_lance_les_commandes_dans_l_ordre(tmp_path):
    appels = []

    async def oui(q):
        return True
    assert asyncio.run(env.preparer(tmp_path, oui, lambda c: appels.append(c) or 0)) is True
    assert appels == env.commande_installation(tmp_path)


def test_echec_d_une_commande_arrete_la_suite(tmp_path):
    appels = []

    async def oui(q):
        return True
    assert asyncio.run(env.preparer(tmp_path, oui, lambda c: appels.append(c) or 1)) is False
    assert len(appels) == 1


def test_python_absent_rend_none(tmp_path):
    assert env.python_atelier(tmp_path) is None


def test_question_dit_la_taille(tmp_path):
    vu = []

    async def non(q):
        vu.append(q)
        return False
    asyncio.run(env.preparer(tmp_path, non, lambda c: 0))
    assert "Mo" in vu[0] and sys.executable  # l'utilisateur sait ce qu'il accepte
