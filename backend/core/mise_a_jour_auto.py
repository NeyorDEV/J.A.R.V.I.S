"""mise_a_jour_auto.py — mise à jour dans l'appli : télécharge l'installateur de la dernière release, vérifie son SHA-256 (publié par GitHub),
ferme JARVIS, lance l'installateur en silencieux sur le même dossier (réglages, clés et mémoire restent en place) puis relance JARVIS.

Message HUD -> backend : {"type": "install_update"}. Le backend n'utilise que l'installateur vu par sa propre vérification (mises_a_jour.verifier) :
aucune adresse venue du HUD. Pas d'installateur reconnu (JARVIS lancé depuis les sources, empreinte absente) : on ouvre la page de téléchargement.
Backend -> HUD : {"type": "update_progress", "etat": "telechargement" | "verification" | "installation" | "page" | "erreur", "pct": 0..100, "detail": "..."}.
"""
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import core.shared as shared
from core import mises_a_jour

PREFIXE_TELECHARGEMENT = f"https://github.com/{mises_a_jour.DEPOT}/releases/download/"
_SHA256 = re.compile(r"[0-9a-f]{64}")
_en_cours = False

# Lancé par le Python de base (pas celui du venv, que l'installateur et pip vont toucher) une fois JARVIS arrêté :
# attend la fin de JARVIS, lance l'installateur, nettoie, puis relance JARVIS (même si l'installation a échoué : l'ancienne version repart).
_RELANCEUR = (
    "import ctypes, os, shutil, subprocess, sys\n"
    "pid, dossier, n = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])\n"
    "installateur, relance = sys.argv[4:4 + n], sys.argv[4 + n:]\n"
    "k = ctypes.windll.kernel32\n"
    "h = k.OpenProcess(0x00100000, False, pid)\n"
    "if h:\n"
    "    k.WaitForSingleObject(h, 120000)\n"
    "    k.CloseHandle(h)\n"
    "subprocess.run(installateur)\n"
    "shutil.rmtree(dossier, ignore_errors=True)\n"
    "subprocess.Popen(relance, cwd=os.getcwd())\n"
)


class ErreurMaj(Exception):
    """Message destiné à l'utilisateur."""


def installe_par_installateur() -> bool:
    """Vrai si JARVIS a été posé par l'installateur Windows (son désinstalleur est dans le dossier)."""
    return sys.platform == "win32" and os.path.isfile(os.path.join(shared.RACINE_PROJET, "unins000.exe"))


def installateur_fiable(url, sha256) -> bool:
    return str(url).startswith(PREFIXE_TELECHARGEMENT) and bool(_SHA256.fullmatch(str(sha256 or "")))


def telecharger(url, sha256, dossier, progres=None, get=None) -> str:
    """Télécharge `url` dans `dossier` et vérifie le SHA-256. Bloquant. Fichier supprimé et ErreurMaj si l'empreinte diffère."""
    if get is None:
        import requests
        get = requests.get
    chemin = os.path.join(dossier, "JARVIS-Setup.exe")
    h = hashlib.sha256()
    try:
        with get(url, stream=True, timeout=30, headers={"User-Agent": "JARVIS-updater"}) as r:
            r.raise_for_status()
            total, lu, dernier = int(r.headers.get("Content-Length") or 0), 0, -1
            with open(chemin, "wb") as f:
                for morceau in r.iter_content(65536):
                    f.write(morceau)
                    h.update(morceau)
                    lu += len(morceau)
                    pct = lu * 100 // total if total else 0
                    if progres and pct != dernier and (pct - dernier >= 2 or pct == 100):
                        dernier = pct
                        progres("telechargement", pct)
    except ErreurMaj:
        raise
    except Exception as e:
        raise ErreurMaj("Téléchargement impossible (connexion ?).") from e
    if progres:
        progres("verification", 100)
    if h.hexdigest() != sha256.lower():
        os.remove(chemin)
        raise ErreurMaj("Le fichier téléchargé ne correspond pas à l'empreinte publiée : installation annulée.")
    return chemin


def commande_installateur(chemin, langue) -> list:
    """Installation silencieuse sur le dossier déjà installé (même identifiant d'application), sans redémarrage de Windows."""
    return [chemin, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", f"/LANG={'french' if langue == 'fr' else 'english'}"]


def lancer_installation(chemin, dossier, langue, commande_relance=None) -> None:
    """Démarre le relanceur détaché ; l'appelant arrête ensuite JARVIS (lancement.arreter_apres)."""
    inst = commande_installateur(chemin, langue)
    relance = list(commande_relance) if commande_relance else [sys.executable, *sys.argv]
    python = getattr(sys, "_base_executable", None) or sys.executable
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen([python, "-c", _RELANCEUR, str(os.getpid()), dossier, str(len(inst)), *inst, *relance],
                     cwd=os.getcwd(), creationflags=flags, close_fds=True)


async def ws_install_update(websocket, data):
    global _en_cours
    if _en_cours:
        return
    loop = asyncio.get_running_loop()

    async def dire(etat, pct=0, detail=""):
        await websocket.send(json.dumps({"type": "update_progress", "etat": etat, "pct": pct, "detail": detail}, ensure_ascii=False))

    def progres(etat, pct):
        asyncio.run_coroutine_threadsafe(dire(etat, pct), loop)

    inst = mises_a_jour.installateur_vu()
    if not installe_par_installateur() or not inst or not installateur_fiable(inst.get("url"), inst.get("sha256")):
        import webbrowser
        webbrowser.open(mises_a_jour.PAGE_TELECHARGEMENT)
        await dire("page")
        return
    _en_cours = True
    dossier = tempfile.mkdtemp(prefix="jarvis_maj_")
    try:
        chemin = await loop.run_in_executor(None, telecharger, inst["url"], inst["sha256"], dossier, progres)
        from core import audit_log, i18n, lancement
        audit_log.consigner("mise_a_jour", version=str(inst.get("version", "")), source="HUD")
        lancer_installation(chemin, dossier, i18n.langue())
        await dire("installation")
        await asyncio.sleep(0.5)   # laisse partir le message avant l'arrêt
        lancement.arreter_apres()
    except ErreurMaj as e:
        shutil.rmtree(dossier, ignore_errors=True)
        _en_cours = False
        await dire("erreur", detail=str(e))
    except Exception as e:  # noqa: BLE001 — ne jamais laisser le HUD sans réponse
        shutil.rmtree(dossier, ignore_errors=True)
        _en_cours = False
        print(f"[UPDATE] Installation impossible : {type(e).__name__}: {e}")
        await dire("erreur", detail="La mise à jour a échoué : rien n'a été modifié.")
