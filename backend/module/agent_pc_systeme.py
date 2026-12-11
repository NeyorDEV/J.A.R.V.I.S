"""agent_pc_systeme.py — Agent PC : accès au système (fichiers, fenêtres, processus, presse-papiers, PowerShell).

`Systeme` est l'interface ; `SystemeReel` agit vraiment sur le PC, les tests utilisent `FauxSysteme` (tests/agent_pc_faux.py).
Ce module n'applique AUCUNE règle de sécurité : elles sont dans agent_pc_regles.py et appliquées par agent_pc_outils.py avant chaque appel.
"""
import fnmatch
import os
import shutil
import subprocess

MAX_SORTIE = 8000
MAX_ENTREES = 200


class Systeme:
    """Interface : chaque méthode lève NotImplementedError tant qu'elle n'est pas implémentée."""

    def lister(self, chemin: str) -> list: raise NotImplementedError
    def chercher(self, racine: str, motif: str, maximum: int = 50) -> list: raise NotImplementedError
    def lire(self, chemin: str, max_car: int = MAX_SORTIE) -> str: raise NotImplementedError
    def creer_dossier(self, chemin: str) -> None: raise NotImplementedError
    def deplacer(self, src: str, dst: str) -> None: raise NotImplementedError
    def copier(self, src: str, dst: str) -> None: raise NotImplementedError
    def renommer(self, chemin: str, nouveau_nom: str) -> None: raise NotImplementedError
    def corbeille(self, chemin: str) -> None: raise NotImplementedError
    def ecrire(self, chemin: str, texte: str) -> None: raise NotImplementedError
    def fenetres(self) -> list: raise NotImplementedError
    def processus(self) -> list: raise NotImplementedError
    def activer(self, titre: str) -> bool: raise NotImplementedError
    def ouvrir(self, nom: str) -> bool: raise NotImplementedError
    def fermer(self, nom: str) -> bool: raise NotImplementedError
    def presse_papiers_lire(self) -> str: raise NotImplementedError
    def presse_papiers_ecrire(self, texte: str) -> None: raise NotImplementedError
    def powershell(self, cmd: str, delai_s: int = 60, arret=lambda: False) -> str: raise NotImplementedError
    def python(self, code: str, externe: bool = False, arret=lambda: False) -> str: raise NotImplementedError
    def info(self) -> dict: raise NotImplementedError


def _appli_du_catalogue(nom: str):
    from controller.app_launcher import _APPS_CATALOGUE
    cle = (nom or "").lower().strip()
    if cle in _APPS_CATALOGUE:
        return _APPS_CATALOGUE[cle]
    for info in _APPS_CATALOGUE.values():
        if cle and cle == info.get("label", "").lower():
            return info
    return None


class SystemeReel(Systeme):
    def lister(self, chemin):
        with os.scandir(chemin) as it:
            entrees = [{"nom": e.name, "dossier": e.is_dir(), "taille": 0 if e.is_dir() else e.stat().st_size} for e in it]
        return sorted(entrees, key=lambda e: (not e["dossier"], e["nom"].lower()))[:MAX_ENTREES]

    def chercher(self, racine, motif, maximum=50):
        motif = f"*{motif.lower()}*" if "*" not in motif else motif.lower()
        trouves, vus = [], 0
        for dossier, sous, fichiers in os.walk(racine):
            sous[:] = [d for d in sous if not d.startswith(".")]
            for nom in fichiers + sous:
                vus += 1
                if fnmatch.fnmatch(nom.lower(), motif):
                    trouves.append(os.path.join(dossier, nom))
                    if len(trouves) >= maximum:
                        return trouves
            if vus > 50000:   # un disque entier ne doit pas bloquer la boucle
                break
        return trouves

    def lire(self, chemin, max_car=MAX_SORTIE):
        with open(chemin, "r", encoding="utf-8", errors="replace") as f:
            return f.read(max_car)

    def creer_dossier(self, chemin):
        os.makedirs(chemin, exist_ok=True)

    def deplacer(self, src, dst):
        from module.agent_pc_script import garder
        cible = os.path.join(dst, os.path.basename(src.rstrip("\\/"))) if os.path.isdir(dst) else dst
        if os.path.isfile(src):
            garder([src, cible])
        elif os.path.isdir(src) and not os.path.exists(cible):
            garder([], deplace=(src, cible))
        shutil.move(src, dst)

    def copier(self, src, dst):
        if os.path.isdir(src):
            shutil.copytree(src, dst)
        else:
            from module.agent_pc_script import garder
            garder([os.path.join(dst, os.path.basename(src)) if os.path.isdir(dst) else dst])
            shutil.copy2(src, dst)

    def renommer(self, chemin, nouveau_nom):
        if not nouveau_nom or os.path.basename(nouveau_nom) != nouveau_nom:
            raise OSError("le nouveau nom ne doit pas contenir de chemin")
        cible = os.path.join(os.path.dirname(chemin), nouveau_nom)
        if os.path.isfile(chemin) and not os.path.exists(cible):
            from module.agent_pc_script import garder
            garder([chemin, cible])
        os.rename(chemin, cible)

    def corbeille(self, chemin):
        from send2trash import send2trash
        send2trash(os.path.abspath(chemin))

    def ecrire(self, chemin, texte):
        if not os.path.isdir(os.path.dirname(os.path.abspath(chemin))):
            raise OSError("le dossier de destination n'existe pas")
        from module.agent_pc_script import garder
        garder([chemin])
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(texte)

    def fenetres(self):
        import psutil
        import win32gui
        import win32process
        from module.fenetres_pc import est_fenetre_jarvis
        premier = win32gui.GetForegroundWindow()
        sortie = []

        def cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd).strip() and not est_fenetre_jarvis(hwnd):
                try:
                    nom = psutil.Process(win32process.GetWindowThreadProcessId(hwnd)[1]).name()
                except Exception:
                    nom = "?"
                try:
                    g, h, d, b = win32gui.GetWindowRect(hwnd)
                    rect = (g, h, d - g, b - h)
                except Exception:
                    rect = None
                sortie.append({"titre": win32gui.GetWindowText(hwnd), "processus": nom, "premier_plan": hwnd == premier, "rect": rect})
            return True
        win32gui.EnumWindows(cb, None)
        return sortie

    def processus(self):
        import psutil
        vus = {}
        for p in psutil.process_iter(["name", "pid"]):
            vus.setdefault(p.info["name"], p.info["pid"])
        return [{"nom": n, "pid": pid} for n, pid in sorted(vus.items(), key=lambda x: str(x[0]).lower())][:100]

    def activer(self, titre):
        from module.fenetres_pc import activer_fenetre, trouver_fenetre_par_titre
        hwnd = trouver_fenetre_par_titre(titre)
        return bool(hwnd) and bool(activer_fenetre(hwnd) is not False)

    def ouvrir(self, nom):
        info = _appli_du_catalogue(nom)
        if info:
            from controller.app_launcher import _demarrer_appli_travail
            return bool(_demarrer_appli_travail(info.get("label", nom), info["noms"], info.get("hints"), info.get("env")))
        exe = shutil.which(nom)
        if not exe:
            return False
        subprocess.Popen([exe])
        return True

    def fermer(self, nom):
        info = _appli_du_catalogue(nom)
        if not info:
            return False
        from controller.app_launcher import _arreter_appli
        return _arreter_appli(info["noms"]) is not False

    def presse_papiers_lire(self):
        import win32clipboard
        win32clipboard.OpenClipboard()
        try:
            return str(win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT))[:MAX_SORTIE]
        except Exception:
            return ""
        finally:
            win32clipboard.CloseClipboard()

    def presse_papiers_ecrire(self, texte):
        from module.fenetres_pc import copier_dans_presse_papier
        copier_dans_presse_papier(texte)

    def python(self, code, externe=False, arret=lambda: False):
        from module.agent_pc_script import executer
        return executer(code, externe, delai_s=300, arret=arret)

    def powershell(self, cmd, delai_s=60, arret=lambda: False):
        p = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        from module.agent_pc_script import attendre
        sortie, erreurs, coupee = attendre(p, delai_s, arret)
        texte = (sortie.decode("utf-8", errors="replace") + erreurs.decode("utf-8", errors="replace")).strip()
        if coupee:
            return f"Erreur : commande arrêtée ({coupee}).\n{texte[-2000:]}"
        return texte[:MAX_SORTIE] if len(texte) <= MAX_SORTIE else texte[:2000] + "\n[…]\n" + texte[-(MAX_SORTIE - 2000):]

    def info(self):
        import platform
        import psutil
        disques = []
        for d in psutil.disk_partitions(all=False):
            try:
                disques.append({"lecteur": d.device, "libre_go": round(psutil.disk_usage(d.mountpoint).free / 1e9, 1)})
            except OSError:
                continue
        return {"systeme": f"{platform.system()} {platform.release()}", "memoire_go": round(psutil.virtual_memory().total / 1e9, 1), "disques": disques}
