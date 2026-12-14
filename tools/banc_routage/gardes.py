"""Garde-fous du banc : toute action qui toucherait le vrai PC est remplacée par une note « GARDE: … ».

installer(note, racine) est appelé avant l'import de la moindre commande de JARVIS. On bloque :
réseau (hors boucle locale), processus (kill, popen, check_output), clavier / souris / fenêtres (ctypes, win32),
suppression de fichiers hors de la copie jetable, registre, presse-papiers, corbeille, confirmations (toujours « non »),
lancement des agents (PC, web, studio). Une phrase qui tente l'un de ces effets le laisse dans `effets` (préfixe GARDE:).
"""
import asyncio
import ctypes
import os
import shutil
import socket
import subprocess
import tempfile

_LOCAL = {"localhost", "127.0.0.1", "::1", "", None}


def _hote(adresse):
    return adresse[0] if isinstance(adresse, tuple) and adresse else adresse


def installer(note, racine, hotes_ok=()):
    permis = set(_LOCAL)   # hôtes (puis adresses IP résolues pour eux) ouverts : la boucle locale + hotes_ok
    permis.update(hotes_ok)
    dedans = (os.path.abspath(racine), os.path.abspath(tempfile.gettempdir()))

    def garde(nom, retour=None):
        def f(*a, **k):
            note("GARDE:" + nom, a[0] if a else "")
            return retour
        return f

    # ── réseau : seule la boucle locale reste ouverte (asyncio en a besoin) ──
    _connect, _connect_ex, _sendto = socket.socket.connect, socket.socket.connect_ex, socket.socket.sendto

    def connect(self, adresse):
        if _hote(adresse) in permis:
            return _connect(self, adresse)
        note("GARDE:reseau.connect", _hote(adresse))
        raise OSError("réseau coupé (banc)")

    def connect_ex(self, adresse):
        if _hote(adresse) in permis:
            return _connect_ex(self, adresse)
        note("GARDE:reseau.connect_ex", _hote(adresse))
        return 10061

    def sendto(self, donnees, *args):
        adresse = args[-1] if args else None
        if _hote(adresse) in permis:
            return _sendto(self, donnees, *args)
        note("GARDE:reseau.sendto", _hote(adresse))
        raise OSError("réseau coupé (banc)")

    _getaddrinfo = socket.getaddrinfo

    def getaddrinfo(hote, *a, **k):
        if hote in permis:
            infos = _getaddrinfo(hote, *a, **k)
            if hote not in _LOCAL:
                permis.update(i[4][0] for i in infos)
            return infos
        note("GARDE:reseau.dns", hote)
        raise socket.gaierror("réseau coupé (banc)")

    socket.socket.connect, socket.socket.connect_ex, socket.socket.sendto, socket.getaddrinfo = connect, connect_ex, sendto, getaddrinfo

    # ── processus ──
    for n in ("check_output", "check_call"):
        setattr(subprocess, n, garde("subprocess." + n, b""))
    asyncio.create_subprocess_exec = garde("asyncio.subprocess")
    asyncio.create_subprocess_shell = garde("asyncio.subprocess")
    for n in ("popen", "kill", "killpg", "startfile", "spawnl", "spawnv", "execv", "execl", "_exit"):
        if hasattr(os, n) and n != "startfile":
            setattr(os, n, garde("os." + n))
    try:
        import psutil
        for n in ("kill", "terminate", "suspend", "resume"):
            setattr(psutil.Process, n, garde("psutil." + n))
    except ImportError:
        pass

    # ── suppression de fichiers : permise seulement dans la copie jetable ──
    def hors_copie(chemin):
        try:
            return not os.path.abspath(os.fspath(chemin)).startswith(dedans)
        except TypeError:
            return True

    def proteger(module, nom):
        original = getattr(module, nom)

        def f(chemin, *a, **k):
            if hors_copie(chemin):
                note("GARDE:suppr." + nom, chemin)
                return None
            return original(chemin, *a, **k)
        setattr(module, nom, f)

    for n in ("remove", "unlink", "rmdir", "removedirs"):
        proteger(os, n)
    for n in ("rmtree", "move"):
        proteger(shutil, n)
    try:
        import send2trash
        send2trash.send2trash = garde("corbeille")
    except ImportError:
        pass

    # ── clavier, souris, fenêtres, arrêt de session ──
    if hasattr(ctypes, "windll"):
        for dll, noms in (("user32", ("keybd_event", "mouse_event", "SendInput", "PostMessageW", "PostMessageA", "SendMessageW", "SendMessageA",
                                       "SetForegroundWindow", "ShowWindow", "LockWorkStation", "SetCursorPos", "SetWindowPos", "ExitWindowsEx",
                                       "EnableWindow", "BlockInput", "SetWindowLongW")),
                          ("shell32", ("ShellExecuteW", "ShellExecuteA", "ShellExecuteExW")),
                          ("powrprof", ("SetSuspendState",)),
                          ("winmm", ("waveOutSetVolume",))):
            try:
                cible = getattr(ctypes.windll, dll)
            except OSError:
                continue
            for n in noms:
                try:
                    setattr(cible, n, garde(f"{dll}.{n}", 1))
                except Exception:
                    pass
    for mod, noms in (("win32gui", ("PostMessage", "SendMessage", "SetForegroundWindow", "ShowWindow", "CloseWindow", "DestroyWindow", "SetWindowPos", "BringWindowToTop")),
                      ("win32api", ("keybd_event", "mouse_event", "ShellExecute", "SetCursorPos", "ExitWindowsEx", "PostMessage", "SendMessage")),
                      ("win32process", ("TerminateProcess",)),
                      ("win32clipboard", ("SetClipboardData", "EmptyClipboard")),
                      ("pyperclip", ("copy",)),
                      ("winreg", ("SetValueEx", "SetValue", "CreateKey", "CreateKeyEx", "DeleteKey", "DeleteKeyEx", "DeleteValue"))):
        try:
            m = __import__(mod)
        except ImportError:
            continue
        for n in noms:
            if hasattr(m, n):
                setattr(m, n, garde(f"{mod}.{n}"))

    # ── confirmations toujours refusées, agents jamais lancés ──
    import core.confirmation as conf

    async def refus(*a, **k):
        note("GARDE:confirmation", (a[1] if len(a) > 1 else a[0] if a else "")[:50])
        return False
    for n in ("demander_confirmation", "demander_reponse"):
        if hasattr(conf, n):
            setattr(conf, n, refus)

    # caméra, vision d'écran : jamais la vraie webcam ni la vraie capture
    async def vision(*a, **k):
        note("GARDE:vision", str(a[0] if a else "")[:50])
        return "VISION (banc)"
    try:
        import module.vision_module as vm
        for n in ("vision_camera", "jarvis_vision_analyse_live", "vision_cliquer", "vision_sur_navigateur", "vision_recherche_site"):
            if hasattr(vm, n):
                setattr(vm, n, vision)
    except Exception as e:
        note("GARDE:vision_non_chargee", e)

    def agent(module):
        async def lancer(*a, **k):
            note("GARDE:agent." + module, str(a[0] if a else k)[:50])
            return None
        return lancer
    for module in ("agent_pc", "agent_web", "studio"):
        try:
            m = __import__("module." + module, fromlist=["lancer"])
            if hasattr(m, "lancer"):
                m.lancer = agent(module)
        except Exception as e:
            note("GARDE:agent_non_charge", module, e)
