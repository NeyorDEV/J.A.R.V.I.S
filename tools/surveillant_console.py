"""Surveillant de la console de JARVIS : petit processus qui partage la console du backend et tue le backend (et tous ses fils : serveur de la vue, WebView2, navigateur de l'agent web)
dès que la console est fermée (croix de la fenêtre, déconnexion, arrêt de Windows).

Pourquoi un processus à part : le gestionnaire de fermeture du backend est du Python, il doit prendre le verrou de l'interpréteur (GIL) ; si un autre thread le garde plusieurs secondes
(bibliothèque native qui ne le rend pas), le HUD reste ouvert. Ce surveillant ne fait rien d'autre qu'attendre : sa réaction est immédiate.
Ordre à la fermeture : le backend d'abord (c'est lui qui porte la fenêtre du HUD : elle disparaît aussitôt), puis ses fils, retrouvés par un instantané des processus (millisecondes ;
`taskkill /T` tuait les fils d'abord, un par un, et le HUD restait ouvert plusieurs secondes).
Usage (lancé par main.py) : python -I -S surveillant_console.py <pid du backend> [fichier de trace] [--essai]
"""
import ctypes
import datetime
import os
import sys
import time
from ctypes import wintypes

CTRL_CLOSE, CTRL_LOGOFF, CTRL_SHUTDOWN = 2, 5, 6
PROCESS_TERMINATE, SYNCHRONIZE = 0x0001, 0x00100000
TH32CS_SNAPPROCESS = 0x00000002


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


def descendants(k32, racine: int) -> list:
    """Tous les processus issus de `racine` (fils, petits-fils…), d'après un instantané : fonctionne même si `racine` est déjà mort."""
    k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    instantane = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not instantane or instantane == ctypes.c_void_p(-1).value:
        return []
    parents = {}
    e = PROCESSENTRY32W()
    e.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    ok = k32.Process32FirstW(instantane, ctypes.byref(e))
    while ok:
        parents[e.th32ProcessID] = e.th32ParentProcessID
        ok = k32.Process32NextW(instantane, ctypes.byref(e))
    k32.CloseHandle(instantane)
    trouves, frontiere = [], {racine}
    while frontiere:
        suivants = {p for p, pp in parents.items() if pp in frontiere and p not in trouves and p != racine}
        trouves.extend(suivants)
        frontiere = suivants
    return trouves


def main() -> int:
    pid = int(sys.argv[1])
    trace = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else ""
    essai = "--essai" in sys.argv   # banc de test : réagit aussi à Ctrl+Pause (la fermeture réelle d'une console ne se simule pas)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_uint]
    k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    parent = k32.OpenProcess(PROCESS_TERMINATE | SYNCHRONIZE, 0, pid)
    if not parent:
        return 1
    moi = os.getpid()
    epargnes = {moi, os.getppid()}   # moi et le lanceur du venv (python.exe du venv = job qui tue son fils) : ne pas se tuer soi-même avant d'avoir fini
    en_cours = []   # rempli par le gestionnaire : le fil principal, réveillé par la mort du backend, doit attendre la fin du nettoyage

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)
    def gestionnaire(evenement):
        if evenement in (CTRL_CLOSE, CTRL_LOGOFF, CTRL_SHUTDOWN) or (essai and evenement == 1):
            en_cours.append(1)
            deja_mort = k32.WaitForSingleObject(parent, 0) == 0   # diagnostic : le backend était-il déjà arrêté quand la fermeture m'a été remise ?
            if trace:   # écrit AVANT d'agir : le lanceur du venv (python.exe) est un job qui tue tout ce qui en dépend dès que le backend meurt, surveillant compris
                try:
                    with open(trace, "a", encoding="utf-8") as f:
                        f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S.%f} surveillant : console fermée (evenement {evenement}) ; backend {'DÉJÀ MORT à la remise' if deja_mort else 'vivant à la remise'}\n")
                except OSError:
                    pass
            k32.TerminateProcess(parent, 0)   # 1. le backend : la fenêtre du HUD disparaît tout de suite
            try:   # 2. ses fils (serveur de la vue, WebView2, navigateur de l'agent web…)
                for fils in descendants(k32, pid):
                    if fils in epargnes:
                        continue
                    h = k32.OpenProcess(PROCESS_TERMINATE, 0, fils)
                    if h:
                        k32.TerminateProcess(h, 0)
                        k32.CloseHandle(h)
            except Exception:
                pass
            os._exit(0)
        return 0
    k32.SetConsoleCtrlHandler(gestionnaire, True)
    k32.WaitForSingleObject(parent, 0xFFFFFFFF)   # vit tant que le backend vit
    if en_cours:   # fermeture de console : le gestionnaire finit son travail (fils, trace) puis quitte lui-même
        time.sleep(5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
