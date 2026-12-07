"""studio_projets.py — Studio de création : un dossier par projet sous backend/sandbox/<projet>/, avec historique de versions.

Historique par un dépôt git local à chaque projet ; repli sans git : copies datées dans <projet>/.versions/ (même API).
Tout dossier de la racine est un projet, y compris ceux de l'essaim : leur suivi démarre à la première ouverture.
"""
import datetime
import os
import re
import shutil
import stat
import subprocess

from module.studio_regles import nom_projet_valide, slugifier

_EXCLUS = {".git", ".versions", ".deps", "node_modules", "__pycache__"}
_IGNORER = ".deps/\nnode_modules/\n.versions/\n__pycache__/\n"
_ID_GIT = re.compile(r"[0-9a-f]{4,40}")
_ID_COPIE = re.compile(r"\d{8}-\d{6}(?:-\d+)?")
_NON_PROJETS = {"skills"}   # backend/sandbox/skills n'est pas un projet


def _git_reel(args: list, cwd: str) -> tuple:
    p = subprocess.run(["git", "-c", "user.name=JARVIS", "-c", "user.email=studio@jarvis.local", "-c", "core.autocrlf=false", *args], cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def _supprimer_arbre(chemin: str) -> None:
    def _force(fn, p, _exc):   # les objets git sont en lecture seule sous Windows
        os.chmod(p, stat.S_IWRITE)
        fn(p)
    shutil.rmtree(chemin, onerror=_force)


class Projets:
    def __init__(self, racine: str, git=None):
        self.racine = racine
        self._git_fn = git or _git_reel
        self._git_ok = None
        os.makedirs(racine, exist_ok=True)

    # ── git ou repli ─────────────────────────────────────────────────────────────
    def _avec_git(self) -> bool:
        if self._git_ok is None:
            try:
                self._git_ok = self._git_fn(["--version"], self.racine)[0] == 0
            except (FileNotFoundError, OSError):
                self._git_ok = False
        return self._git_ok

    def _g(self, nom: str, *args: str) -> tuple:
        return self._git_fn(list(args), self.dossier(nom))

    def dossier(self, nom: str) -> str:
        d = os.path.join(self.racine, nom_projet_valide(nom))
        if not os.path.isdir(d):
            raise FileNotFoundError(nom)
        return d

    def _suivi(self, nom: str) -> bool:
        d = self.dossier(nom)
        return os.path.isdir(os.path.join(d, ".git" if self._avec_git() else ".versions"))

    # ── cycle de vie ─────────────────────────────────────────────────────────────
    def creer(self, nom: str) -> str:
        base = slugifier(nom)
        n, k = base, 2
        while os.path.exists(os.path.join(self.racine, n)):
            suffixe = f"-{k}"
            n, k = base[:40 - len(suffixe)].rstrip("-") + suffixe, k + 1   # 40 caractères au plus, sans couper le nom plus que nécessaire
        os.makedirs(os.path.join(self.racine, n))
        self._demarrer_suivi(n, "création")
        return n

    def _demarrer_suivi(self, nom: str, message: str) -> None:
        d = self.dossier(nom)
        gi = os.path.join(d, ".gitignore")
        if not os.path.exists(gi):
            with open(gi, "w", encoding="utf-8", newline="\n") as f:
                f.write(_IGNORER)
        if self._avec_git():
            self._g(nom, "init", "-q")
            self._g(nom, "add", "-A")
            self._g(nom, "commit", "-q", "--allow-empty", "-m", message)
        else:
            os.makedirs(os.path.join(d, ".versions"), exist_ok=True)
            self._copier_version(nom, message)

    def ouvrir(self, nom: str) -> None:
        if not self._suivi(nom):
            self._demarrer_suivi(nom, "reprise")

    def lister(self) -> list:
        sortie = []
        for n in sorted(os.listdir(self.racine)):
            if n.startswith(".") or n in _NON_PROJETS or not os.path.isdir(os.path.join(self.racine, n)):
                continue
            try:
                nom_projet_valide(n)
            except ValueError:
                continue
            suivi = self._suivi(n)
            sortie.append({"nom": n, "versions": len(self.versions(n)) if suivi else 0, "modifie": self.modifie(n) if suivi else False})
        return sortie

    def supprimer(self, nom: str) -> None:
        _supprimer_arbre(self.dossier(nom))

    # ── versions ─────────────────────────────────────────────────────────────────
    def modifie(self, nom: str) -> bool:
        if not self._suivi(nom):
            return False
        if self._avec_git():
            return bool(self._g(nom, "status", "--porcelain")[1].strip())
        v = self.versions(nom)
        return not v or self._empreintes(self.dossier(nom)) != self._empreintes(os.path.join(self.dossier(nom), ".versions", v[0]["id"]))

    def figer(self, nom: str, message: str) -> str:
        self.ouvrir(nom)
        if not self.modifie(nom):
            return "rien"
        if self._avec_git():
            self._g(nom, "add", "-A")
            self._g(nom, "commit", "-q", "-m", (message or "version")[:200])
            return self._g(nom, "rev-parse", "--short", "HEAD")[1].strip()
        return self._copier_version(nom, message)

    def versions(self, nom: str) -> list:
        if not self._suivi(nom):
            return []
        if self._avec_git():
            code, out = self._g(nom, "log", "--format=%h%x09%aI%x09%s")
            lignes = [ligne.split("\t", 2) for ligne in out.splitlines() if ligne.count("\t") >= 2] if code == 0 else []
            return [{"id": a, "date": b, "message": c} for a, b, c in lignes]
        racine = os.path.join(self.dossier(nom), ".versions")
        sortie = []
        for v in sorted(os.listdir(racine), reverse=True):
            if _ID_COPIE.fullmatch(v):
                msg = ""
                try:
                    with open(os.path.join(racine, v + ".txt"), encoding="utf-8") as f:
                        msg = f.read().strip()
                except OSError:
                    pass
                sortie.append({"id": v, "date": v, "message": msg})
        return sortie

    def _verifier(self, nom: str, version: str) -> str:
        if not (isinstance(version, str) and (_ID_GIT.fullmatch(version) if self._avec_git() else _ID_COPIE.fullmatch(version))):
            raise ValueError(f"version invalide : {version!r}")
        if version not in [v["id"] for v in self.versions(nom)]:
            raise ValueError(f"version inconnue : {version}")
        return version

    def revenir(self, nom: str, version: str) -> None:
        version = self._verifier(nom, version)
        if self._avec_git():
            self._g(nom, "read-tree", "-u", "--reset", version)
            self._g(nom, "clean", "-fdq")
            self._g(nom, "add", "-A")
            self._g(nom, "commit", "-q", "--allow-empty", "-m", f"retour à {version}")
            return
        d = self.dossier(nom)
        for e in os.listdir(d):
            if e not in _EXCLUS:
                p = os.path.join(d, e)
                _supprimer_arbre(p) if os.path.isdir(p) else os.remove(p)
        src = os.path.join(d, ".versions", version)
        for e in os.listdir(src):
            p = os.path.join(src, e)
            shutil.copytree(p, os.path.join(d, e)) if os.path.isdir(p) else shutil.copy2(p, os.path.join(d, e))
        self._copier_version(nom, f"retour à {version}")

    def comparer(self, nom: str, a: str, b: str) -> str:
        a, b = self._verifier(nom, a), self._verifier(nom, b)
        if self._avec_git():
            code, out = self._g(nom, "diff", "--stat", "-p", a, b)
            return (out if code == 0 else "Erreur de comparaison.")[:4000]
        ea, eb = self._empreintes(os.path.join(self.dossier(nom), ".versions", a)), self._empreintes(os.path.join(self.dossier(nom), ".versions", b))
        lignes = [f"{'modifié' if p in ea and p in eb else 'ajouté' if p in eb else 'supprimé'} : {p}" for p in sorted(set(ea) | set(eb)) if ea.get(p) != eb.get(p)]
        return ("\n".join(lignes) or "Aucune différence.")[:4000]

    # ── repli copies ─────────────────────────────────────────────────────────────
    def _copier_version(self, nom: str, message: str) -> str:
        d = self.dossier(nom)
        base = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        vid, k = base, 1
        while os.path.exists(os.path.join(d, ".versions", vid)):
            vid, k = f"{base}-{k}", k + 1
        cible = os.path.join(d, ".versions", vid)
        os.makedirs(cible)
        for e in os.listdir(d):
            if e in _EXCLUS:
                continue
            p = os.path.join(d, e)
            shutil.copytree(p, os.path.join(cible, e), ignore=shutil.ignore_patterns(*_EXCLUS)) if os.path.isdir(p) else shutil.copy2(p, os.path.join(cible, e))
        with open(os.path.join(d, ".versions", vid + ".txt"), "w", encoding="utf-8") as f:
            f.write(message or "version")
        return vid

    @staticmethod
    def _empreintes(racine: str) -> dict:
        sortie = {}
        for dossier, sous, fichiers in os.walk(racine):
            sous[:] = [s for s in sous if s not in _EXCLUS]
            for f in fichiers:
                p = os.path.join(dossier, f)
                with open(p, "rb") as fh:
                    sortie[os.path.relpath(p, racine).replace(os.sep, "/")] = hash(fh.read())
        return sortie
