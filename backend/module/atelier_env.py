"""atelier_env.py — venv isolé de l'atelier 3D (data/atelier/venv) : trimesh, manifold3d… hors du venv de JARVIS
(qui épingle onnxruntime-gpu et ne doit rien voir bouger). Créé seulement après accord de l'utilisateur."""
import asyncio
import os
import subprocess
import sys
import threading
import time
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


def _lancer(cmd: list[str], ligne, stop: "threading.Event | None" = None) -> int:
    """Lance la commande en donnant sa sortie ligne à ligne ; tuée si `stop` est levé ou après 15 minutes."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env={**os.environ, "PYTHONUNBUFFERED": "1"})
    fin = time.monotonic() + 900

    def veiller():
        while p.poll() is None:
            if (stop and stop.wait(0.3)) or time.monotonic() > fin:
                p.kill()
                return
            if not stop:
                time.sleep(0.3)
    threading.Thread(target=veiller, daemon=True).start()
    for texte in p.stdout:
        if texte.strip():
            ligne(texte.strip())
    return p.wait()


async def preparer(racine: Path, demander, lancer=None, suivi=lambda texte, pct, detail="": None) -> bool:
    """Demande l'accord, puis crée le venv en disant où il en est (`suivi(étape, %, détail)`).
    Refus ou échec : False (un échec laisse le venv à moitié fait, sans danger)."""
    if not await demander(f"L'atelier 3D a besoin d'un environnement séparé d'environ {TAILLE_MO} Mo (trimesh, scipy…). Je l'installe ?"):
        return False
    stop = threading.Event()
    lancer = lancer or (lambda cmd, ligne: _lancer(cmd, ligne, stop))
    lus: set[str] = set()
    pct = 10

    def ligne(texte: str) -> None:
        nonlocal pct
        if texte.startswith("Collecting "):
            nom = texte.split()[1].split("=")[0].split("<")[0].split(">")[0]
            lus.add(nom)
            pct = max(pct, 10 + min(65, 65 * len(lus) // len(PAQUETS)))
            suivi("Téléchargement des bibliothèques", pct, nom)
        elif texte.startswith("Downloading "):
            suivi("Téléchargement des bibliothèques", pct, texte[len("Downloading "):].split("/")[-1])
        elif texte.startswith("Installing collected packages"):
            pct = max(pct, 85)
            suivi("Installation des bibliothèques", pct, "")

    creer, installer = commande_installation(racine)
    try:
        suivi("Création de l'environnement", 3, "")
        if await asyncio.to_thread(lancer, creer, ligne) != 0:
            return False
        suivi("Téléchargement des bibliothèques", pct, "")
        if await asyncio.to_thread(lancer, installer, ligne) != 0:
            return False
    except asyncio.CancelledError:
        stop.set()   # « arrête l'atelier » : pip ne continue pas derrière
        raise
    suivi("Vérification de l'installation", 95, "")
    return True
