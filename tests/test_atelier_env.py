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
    assert asyncio.run(env.preparer(tmp_path, non, lambda c, ligne: appels.append(c) or 0)) is False
    assert appels == []


def test_accord_lance_les_commandes_dans_l_ordre(tmp_path):
    appels = []

    async def oui(q):
        return True
    assert asyncio.run(env.preparer(tmp_path, oui, lambda c, ligne: appels.append(c) or 0)) is True
    assert appels == env.commande_installation(tmp_path)


def test_echec_d_une_commande_arrete_la_suite(tmp_path):
    appels = []

    async def oui(q):
        return True
    assert asyncio.run(env.preparer(tmp_path, oui, lambda c, ligne: appels.append(c) or 1)) is False
    assert len(appels) == 1


def test_python_absent_rend_none(tmp_path):
    assert env.python_atelier(tmp_path) is None


def test_question_dit_la_taille(tmp_path):
    vu = []

    async def non(q):
        vu.append(q)
        return False
    asyncio.run(env.preparer(tmp_path, non, lambda c, ligne: 0))
    assert "Mo" in vu[0] and sys.executable  # l'utilisateur sait ce qu'il accepte


def test_avancement_suivi_jusqu_au_bout(tmp_path):
    vus = []

    async def oui(q):
        return True

    def pip(cmd, ligne):
        if "install" in cmd:
            for x in ("Collecting trimesh==5.2.5", "  Downloading trimesh.whl (700 kB)", "Collecting scipy", "Installing collected packages: scipy, trimesh"):
                ligne(x)
        return 0
    assert asyncio.run(env.preparer(tmp_path, oui, pip, lambda *a: vus.append(a)))
    textes, pcts = [v[0] for v in vus], [v[1] for v in vus]
    assert textes[0] == "Création de l'environnement" and "Installation des bibliothèques" in textes
    assert any(v[2] == "scipy" for v in vus) and pcts == sorted(pcts) and pcts[-1] <= 100


def test_arret_tue_l_installation(tmp_path):
    import threading
    stop = threading.Event()
    stop.set()
    assert env._lancer([sys.executable, "-c", "import time; time.sleep(30)"], lambda t: None, stop) != 0


def test_vraie_commande_rend_ses_lignes():
    lues = []
    assert env._lancer([sys.executable, "-c", "print('Collecting x')"], lues.append) == 0
    assert lues == ["Collecting x"]
