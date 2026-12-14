"""studio_execution.py — Studio de création : exécution du code des projets, UNIQUEMENT dans un conteneur Docker confiné.

Jamais d'exécution sur le PC hôte. Sans Docker prêt, rien ne s'exécute (le studio écrit et versionne seulement).
- `etat_docker` / `preparer_docker` : état (absent, arrêté, prêt), installation et démarrage guidés, toujours après autorisation.
- `construire_commande` : la commande `docker run` (fonction pure, testée seule).
- `ExecuteurDocker` : exécute dans un conteneur jetable ; `arreter_tout` supprime les conteneurs du studio.
"""
import asyncio
import os
import re
import secrets
import shutil
import subprocess
import time
from dataclasses import dataclass

DOCKER_DESKTOP = r"C:\Program Files\Docker\Docker\Docker Desktop.exe"
DOCKER_EXE_INSTALLE = r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"
IMAGES = {"python": "python:3.12-slim", "node": "node:22-slim"}
MAX_SORTIE = 6000
PREFIXE = "jarvis-studio-"
_NOM_CONTENEUR = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,100}")
_ENV_PERMIS = ("HOME=/tmp", "PYTHONPATH=/work:/work/.deps")   # seules variables transmises : des constantes, jamais l'environnement de JARVIS


@dataclass
class Resultat:
    code: int
    sortie: str
    duree: float
    delai_depasse: bool = False


# ── commandes système (injectables) ────────────────────────────────────────────────────────────────────────────────────
def _exe_docker() -> str:
    return shutil.which("docker") or (DOCKER_EXE_INSTALLE if os.path.exists(DOCKER_EXE_INSTALLE) else "docker")


def _run(args: list, timeout: float = 30) -> tuple:
    """(code, sortie). Lève FileNotFoundError si la commande n'existe pas, subprocess.TimeoutExpired si trop long. Jamais de shell."""
    args = list(args)
    if args and args[0] == "docker":
        args[0] = _exe_docker()
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, shell=False,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def _demarrer_desktop() -> None:
    subprocess.Popen([DOCKER_DESKTOP], close_fds=True, creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))


# ── état de Docker ─────────────────────────────────────────────────────────────────────────────────────────────────────
def etat_docker(run=_run, existe=os.path.exists) -> str:
    """'absent' (ni commande ni Docker Desktop), 'arrete' (installé, moteur éteint) ou 'pret'."""
    try:
        code, _ = run(["docker", "info"], 20)
    except FileNotFoundError:
        return "arrete" if existe(DOCKER_DESKTOP) else "absent"
    except (subprocess.TimeoutExpired, OSError):
        return "arrete"
    return "pret" if code == 0 else "arrete"


_ARGS_WINGET = ["winget", "install", "-e", "--id", "Docker.DockerDesktop", "--accept-package-agreements", "--accept-source-agreements"]


async def preparer_docker(confirmer, run=_run, winget=None, attendre=asyncio.sleep, journal=None, existe=os.path.exists, demarrer=_demarrer_desktop) -> tuple:
    """Amène Docker à l'état prêt, après autorisation de l'utilisateur à chaque étape. Rend (état, phrase à dire). Ne lève jamais, ne réessaie pas en boucle."""
    if journal is None:
        from core import audit_log
        journal = audit_log.consigner
    winget = winget or (lambda args: _run(args, 1800))
    try:
        etat = await asyncio.to_thread(etat_docker, run, existe)
        if etat == "pret":
            return "pret", ""
        if etat == "absent":
            accepte = bool(await confirmer("Docker n'est pas installé : le studio en a besoin pour exécuter le code en sécurité. L'installer (Docker Desktop, via winget, environ 500 Mo) ?"))
            journal("studio_docker_autorisation", action="installer", accepte=accepte)
            if not accepte:
                return "absent", "Très bien, je n'installe pas Docker : le studio écrira vos projets, mais ne pourra pas les exécuter."
            code, _ = await asyncio.to_thread(winget, list(_ARGS_WINGET))
            journal("studio_docker_installation", code=code)
            if code != 0:
                return "absent", "L'installation de Docker a échoué. Vous pouvez l'installer à la main depuis docker.com, puis me le redire."
            etat = await asyncio.to_thread(etat_docker, run, existe)
            return etat, ("Docker Desktop est installé. Il reste à faire de votre côté : accepter ses conditions à la première ouverture, "
                          "et redémarrer le PC si Windows le demande (activation de WSL 2). Ouvrez Docker Desktop une fois, puis redemandez-moi.")
        accepte = bool(await confirmer("Docker est arrêté. Démarrer Docker Desktop ?"))
        journal("studio_docker_autorisation", action="demarrer", accepte=accepte)
        if not accepte:
            return "arrete", "Très bien, je ne démarre pas Docker : le studio écrira les projets sans les exécuter."
        await asyncio.to_thread(demarrer)
        for _ in range(30):
            await attendre(3)
            if await asyncio.to_thread(etat_docker, run, existe) == "pret":
                return "pret", "Docker est prêt."
        return "arrete", "Docker met du temps à démarrer. Réessayez dans un instant."
    except Exception as e:  # noqa: BLE001
        return "absent", f"Je n'ai pas pu préparer Docker ({type(e).__name__})."


# ── commande docker run (pure) ─────────────────────────────────────────────────────────────────────────────────────────
def choisir_image(commande: str) -> str:
    premier = (commande or "").strip().split(None, 1)[0].lower() if (commande or "").strip() else ""
    return IMAGES["node"] if premier in ("node", "npm", "npx", "yarn", "pnpm") else IMAGES["python"]


def construire_commande(dossier_projet: str, commande: str, *, nom_conteneur: str, image: str, reseau: bool = False, port: "int | None" = None,
                        detache: bool = False, memoire: str = "512m", cpus: str = "1", pids: int = 128) -> list:
    """La liste d'arguments de `docker run`. Un seul montage (le dossier du projet), réseau coupé sauf demande, rien de l'environnement de JARVIS."""
    if not _NOM_CONTENEUR.fullmatch(nom_conteneur):
        raise ValueError("nom de conteneur invalide")
    args = ["docker", "run", "--rm", "--name", nom_conteneur, "--read-only", "--tmpfs", "/tmp:rw,size=64m", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--user", "1000:1000", "--memory", memoire, "--cpus", cpus, "--pids-limit", str(int(pids))]
    for e in _ENV_PERMIS:
        args += ["-e", e]
    args += ["-v", f"{dossier_projet}:/work", "-w", "/work"]
    if not reseau:
        args += ["--network", "none"]
    if detache:
        args += ["-d"]
    if port:
        args += ["-p", f"127.0.0.1:{int(port)}:{int(port)}"]
    return args + [image, "sh", "-c", commande]


def _tronquer(texte: str) -> str:
    if len(texte) <= MAX_SORTIE:
        return texte
    m = MAX_SORTIE // 2
    return texte[:m] + "\n[… sortie tronquée …]\n" + texte[-m:]


class ExecuteurDocker:
    """Exécute des commandes dans des conteneurs jetables. `run` injectable (tests : aucun Docker)."""

    def __init__(self, run=_run):
        self._run = run
        self._images_pretes: set = set()

    def _nom(self, dossier_projet: str) -> str:
        base = re.sub(r"[^a-z0-9-]", "", os.path.basename(os.path.normpath(dossier_projet)).lower())[:30] or "projet"
        return f"{PREFIXE}{base}-{secrets.token_hex(3)}"

    def _image(self, image: str) -> None:
        if image in self._images_pretes:
            return
        if self._run(["docker", "image", "inspect", image], 20)[0] != 0:
            self._run(["docker", "pull", image], 900)   # l'image de base vient d'internet ; le code du projet, lui, n'a pas de réseau
        self._images_pretes.add(image)

    def executer(self, dossier_projet: str, commande: str, reseau: bool = False, delai: float = 120) -> Resultat:
        image = choisir_image(commande)
        nom = self._nom(dossier_projet)
        args = construire_commande(dossier_projet, commande, nom_conteneur=nom, image=image, reseau=reseau)
        debut = time.monotonic()
        try:
            self._image(image)
            code, sortie = self._run(args, delai)
        except subprocess.TimeoutExpired:
            self._run(["docker", "rm", "-f", nom], 20)
            return Resultat(124, "Délai dépassé : la commande a été arrêtée.", time.monotonic() - debut, True)
        return Resultat(code, _tronquer(sortie), time.monotonic() - debut)

    def lancer_serveur(self, dossier_projet: str, commande: str, port: int) -> str:
        """Lance un serveur en arrière-plan (réseau ouvert, port publié sur 127.0.0.1 seulement). Rend le nom du conteneur."""
        image = choisir_image(commande)
        nom = self._nom(dossier_projet)
        self._image(image)
        code, sortie = self._run(construire_commande(dossier_projet, commande, nom_conteneur=nom, image=image, reseau=True, port=port, detache=True), 60)
        if code != 0:
            raise RuntimeError(sortie[-300:])
        return nom

    def arreter_tout(self) -> None:
        try:
            code, sortie = self._run(["docker", "ps", "-aq", "--filter", f"name={PREFIXE}"], 20)
            ids = [i for i in sortie.split() if re.fullmatch(r"[0-9a-f]{6,64}", i)] if code == 0 else []
            if ids:
                self._run(["docker", "rm", "-f", *ids], 30)
        except Exception as _exc_silencieuse:  # noqa: BLE001
            from core.trace_erreurs import noter
            noter("module/studio_execution.py:183", _exc_silencieuse)
