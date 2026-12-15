"""atelier_env.py — venv isolé de l'atelier 3D (data/atelier/venv) : trimesh, manifold3d… hors du venv de JARVIS
(qui épingle onnxruntime-gpu et ne doit rien voir bouger). Créé seulement après accord de l'utilisateur."""
import asyncio
import os
import subprocess
import sys
from pathlib import Path

PAQUETS = ["trimesh==5.2.5", "manifold3d", "networkx", "scipy", "numpy", "pillow", "shapely", "mapbox_earcut"]
TAILLE_MO = 260  # mesuré le 16/12/2026


def python_du_venv(racine: Path) -> Path:
    return Path(racine) / "venv" / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")


def python_atelier(racine: Path) -> Path | None:
    """Python du venv s'il sait importer trimesh et manifold3d, sinon None."""
    py = python_du_venv(racine)
    if not py.exists():
        return None
    try:
        ok = subprocess.run([str(py), "-I", "-c", "import trimesh, manifold3d, PIL, shapely, mapbox_earcut"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return None
    return py if ok else None


def commande_installation(racine: Path) -> list[list[str]]:
    racine = Path(racine)
    return [[sys.executable, "-m", "venv", str(racine / "venv")],
            [str(python_du_venv(racine)), "-m", "pip", "install", *PAQUETS]]


def _lancer(cmd: list[str]) -> int:
    return subprocess.run(cmd, capture_output=True, timeout=900).returncode


async def preparer(racine: Path, demander, lancer=_lancer) -> bool:
    """Demande l'accord, puis crée le venv. Refus ou échec : False (un échec laisse le venv à moitié fait, sans danger)."""
    if not await demander(f"L'atelier 3D a besoin d'un environnement séparé d'environ {TAILLE_MO} Mo (trimesh, scipy…). Je l'installe ?"):
        return False
    for cmd in commande_installation(racine):
        if await asyncio.to_thread(lancer, cmd) != 0:
            return False
    return True
