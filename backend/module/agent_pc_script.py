"""agent_pc_script.py — exécute un script Python écrit par l'agent PC, sans autorisation, avec un filet : tout fichier écrasé, déplacé ou supprimé
est d'abord copié (data/sauvegardes_agent/), et « annule la dernière modification » le remet. Programmes, réseau, DLL et registre sont refusés
sauf si l'utilisateur a accepté `externe`. Ce n'est PAS un bac à sable : le filet (sys.addaudithook) arrête les erreurs, pas un code fait pour le contourner.
Conception : docs/superpowers/specs/2026-12-08-agent-code-sur-pc-design.md"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAUVEGARDES = os.path.join(RACINE, "data", "sauvegardes_agent")
_ENV = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PATH", "PATHEXT", "COMSPEC")

# Exécuté dans le sous-processus (python -I -B) : argv[1] = fichier JSON de réglages
_LANCEUR = r'''
import json, os, shutil, sys, tempfile
reglages = json.load(open(sys.argv[1], encoding="utf-8"))
for m in ("docx", "openpyxl", "pypdf", "PIL.Image", "csv", "zipfile", "sqlite3", "ctypes"):   # importés avant le filet : ils chargent des DLL
    try:
        __import__(m)
    except ImportError:
        pass
norm = lambda p: os.path.normcase(os.path.abspath(os.fsdecode(p)))
sous = lambda p, d: p == d or p.startswith(d.rstrip("\\/") + os.sep)
dossier = reglages["dossier"]
proteges = [norm(p) for p in reglages["proteges"]]
temporaire = norm(tempfile.gettempdir())
travail = norm(reglages["travail"])
seulement = norm(reglages["seulement"]) if reglages.get("seulement") else None
vus, garde = set(), [False]

def secret(p):
    nom = os.path.basename(p)
    return (nom.startswith(".env") or nom in ("jarvis_config.json", "token.json", "credentials.json", "client_secret.json", "token.pickle")
            or os.path.splitext(nom)[1] in (".pem", ".key", ".pfx", ".p12", ".pickle", ".kdbx") or bool({"voiceprints", ".jarvis_vault"} & set(p.split(os.sep))))

def noter(**ligne):
    with open(os.path.join(dossier, "journal.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne) + "\n")

def garder(chemin):
    p = norm(chemin)
    if os.path.basename(p) == "nul":
        return
    if seulement and not (sous(p, seulement) or sous(p, temporaire)):
        raise PermissionError("Refusé : écriture hors du projet : " + p)
    if any(sous(p, d) for d in proteges):
        raise PermissionError("Refusé : emplacement protégé : " + p)
    if secret(p):
        raise PermissionError("Refusé : fichier secret")
    if p in vus or (sous(p, temporaire) and not sous(p, travail)):
        return
    vus.add(p)
    if os.path.isfile(p):
        copie = str(len(vus))
        shutil.copy2(p, os.path.join(dossier, copie))
        noter(chemin=p, copie=copie)
    elif not os.path.exists(p):
        noter(chemin=p, copie=None)

def filet(evt, args):
    if garde[0]:
        return
    garde[0] = True
    try:
        if evt == "open":
            chemin, mode, drapeaux = args
            if isinstance(chemin, int):
                return
            ecrit = any(c in mode for c in "wax+") if mode else bool(drapeaux & (os.O_WRONLY | os.O_RDWR | os.O_TRUNC | os.O_APPEND))
            if ecrit:
                garder(chemin)
            elif secret(norm(chemin)):
                raise PermissionError("Refusé : fichier secret")
        elif evt in ("os.remove", "os.truncate", "sqlite3.connect"):
            if not isinstance(args[0], int) and os.fsdecode(args[0]) != ":memory:":
                garder(args[0])
        elif evt in ("os.rename", "_winapi.CopyFile2", "shutil.move"):
            source, cible = args[0], args[1]
            if os.path.isdir(source):
                garder(source)   # contrôle des emplacements protégés
                if not os.path.exists(cible):
                    noter(deplace=norm(source), vers=norm(cible))
            else:
                if evt != "_winapi.CopyFile2":
                    garder(source)
                garder(cible)
        elif evt == "os.rmdir":
            garder(args[0])
        elif not reglages["externe"] and (evt.startswith(("subprocess.", "socket.connect", "socket.bind", "socket.getaddrinfo", "ctypes.", "os.exec", "os.spawn"))
                or evt in ("os.system", "os.startfile", "_winapi.CreateProcess", "winreg.CreateKey", "winreg.SetValue", "winreg.DeleteKey", "winreg.DeleteValue")):
            raise PermissionError("Refusé : programme, réseau ou système : rappelle l'outil avec externe=true (" + evt + ")")
    finally:
        garde[0] = False

code = compile(open(reglages["script"], encoding="utf-8").read(), "script", "exec")
os.chdir(travail)
sys.addaudithook(filet)
exec(code, {"__name__": "__main__"})
'''


def attendre(p, delai_s: float, arret=lambda: False) -> tuple:
    """(sortie, erreurs, raison de la coupure ou « ») d'un processus ; au délai ou à l'arrêt demandé, tout son arbre est tué."""
    fin = time.monotonic() + delai_s
    while True:
        try:
            return (*p.communicate(timeout=0.5), "")
        except subprocess.TimeoutExpired:
            raison = "arrêt demandé" if arret() else f"délai de {delai_s} s dépassé" if time.monotonic() > fin else ""
            if raison:   # tout l'arbre : sinon le programme lancé continue seul
                if os.name == "nt":
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                p.kill()
                return (*p.communicate(timeout=10), raison)


def _nouveau_lot(sauvegardes: str) -> str:
    """Dossier daté neuf. L'horloge de Windows avance par paliers : deux lots rapprochés peuvent tomber sur le même nom."""
    while True:
        dossier = os.path.join(sauvegardes, time.strftime("%Y%m%d-%H%M%S-") + f"{time.time_ns() % 1_000_000_000:09d}")
        try:
            os.makedirs(dossier)
            return dossier
        except FileExistsError:
            time.sleep(0.001)


def executer(code: str, externe: bool = False, sauvegardes: str | None = None, travail: str | None = None, proteges: list | None = None, delai_s: int = 60, seulement: str | None = None, arret=lambda: False) -> str:
    """Sortie du script (ou « Erreur : … »). Les anciennes versions des fichiers touchés vont dans un dossier daté de `sauvegardes`."""
    sauvegardes = sauvegardes or SAUVEGARDES
    if travail is None:
        from core.dossiers import dossier_connu
        travail = dossier_connu("documents")
    if proteges is None:
        proteges = [os.environ.get(v, d) for v, d in (("SystemRoot", r"C:\Windows"), ("ProgramFiles", r"C:\Program Files"),
                                                      ("ProgramFiles(x86)", r"C:\Program Files (x86)"), ("ProgramData", r"C:\ProgramData"))] + [RACINE]
    dossier = _nouveau_lot(sauvegardes)
    with tempfile.TemporaryDirectory() as t:
        lanceur, script, reglages = (os.path.join(t, n) for n in ("lanceur.py", "script.py", "reglages.json"))
        for chemin, texte in ((lanceur, _LANCEUR), (script, code)):
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(texte)
        with open(reglages, "w", encoding="utf-8") as f:
            json.dump({"script": script, "dossier": dossier, "travail": travail, "proteges": proteges, "externe": bool(externe), "seulement": seulement}, f)
        env = {k: v for k, v in os.environ.items() if k.upper() in _ENV} | {"PYTHONIOENCODING": "utf-8"}
        try:
            p = subprocess.Popen([sys.executable, "-I", "-B", "-X", "utf8", lanceur, reglages], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            brut, erreurs, coupe = attendre(p, delai_s, arret)
        finally:
            if not os.listdir(dossier):
                os.rmdir(dossier)
    sortie = brut.decode("utf-8", errors="replace").strip()
    if coupe:
        return f"Erreur : script arrêté ({coupe}).\n{sortie[-2000:]}"
    if p.returncode:
        return f"Erreur : {erreurs.decode('utf-8', errors='replace').strip()[-2000:]}\n{sortie[:2000]}"
    return sortie[:8000] or "Script exécuté."


def garder(chemins: list, sauvegardes: str | None = None, deplace: tuple | None = None) -> None:
    """Filet des outils fichiers (hors script) : copie les fichiers qui vont être écrasés ou déplacés, pour « annule la dernière modification »."""
    lignes = []
    sauvegardes = sauvegardes or SAUVEGARDES
    dossier = _nouveau_lot(sauvegardes)
    for i, chemin in enumerate(chemins):
        p = os.path.abspath(chemin)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(dossier, str(i)))
            lignes.append({"chemin": p, "copie": str(i)})
        elif not os.path.exists(p):
            lignes.append({"chemin": p, "copie": None})
    if deplace:
        lignes.append({"deplace": os.path.abspath(deplace[0]), "vers": os.path.abspath(deplace[1])})
    with open(os.path.join(dossier, "journal.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(ligne) + "\n" for ligne in lignes)


def _lots(sauvegardes: str) -> list:
    return sorted(n for n in os.listdir(sauvegardes) if os.path.isfile(os.path.join(sauvegardes, n, "journal.jsonl"))) if os.path.isdir(sauvegardes) else []


def dernier_lot_a(sauvegardes: str | None = None) -> float:
    """Heure de la dernière modification annulable (0 s'il n'y en a pas)."""
    sauvegardes = sauvegardes or SAUVEGARDES
    lots = _lots(sauvegardes)
    return os.path.getmtime(os.path.join(sauvegardes, lots[-1], "journal.jsonl")) if lots else 0.0


def annuler(sauvegardes: str | None = None) -> str:
    """Remet les fichiers du dernier script qui en a modifié."""
    sauvegardes = sauvegardes or SAUVEGARDES
    lots = _lots(sauvegardes)
    if not lots:
        return "Aucune modification à annuler."
    dossier = os.path.join(sauvegardes, lots[-1])
    with open(os.path.join(dossier, "journal.jsonl"), encoding="utf-8") as f:
        lignes = [json.loads(ligne) for ligne in f]
    remis = 0
    for i, ligne in reversed(list(enumerate(lignes))):
        try:
            if "deplace" in ligne:
                shutil.move(ligne["vers"], ligne["deplace"])
            elif ligne["copie"]:
                os.makedirs(os.path.dirname(ligne["chemin"]), exist_ok=True)
                shutil.copy2(os.path.join(dossier, ligne["copie"]), ligne["chemin"])
            elif os.path.isfile(ligne["chemin"]):   # fichier créé par le script : mis de côté, pas détruit
                shutil.move(ligne["chemin"], os.path.join(dossier, f"cree-{i}-{os.path.basename(ligne['chemin'])}"))
            else:
                continue
            remis += 1
        except OSError as e:
            print(f"[AGENT PC] Annulation impossible : {type(e).__name__}")
    os.replace(os.path.join(dossier, "journal.jsonl"), os.path.join(dossier, "journal.annule"))
    return f"Modification annulée : {remis} fichier(s) remis."
