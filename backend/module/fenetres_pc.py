"""Fenêtres Windows et presse-papiers partagés par l'agent PC, Discord, l'écran, la dictée : reconnaître les fenêtres de JARVIS, trouver une fenêtre par son titre, la mettre au premier plan.
(Sortis de l'ancien autopilote OS, supprimé.)"""
import os
import re

import pyautogui
import win32api
import win32clipboard
import win32con
import win32gui
import win32process

def copier_dans_presse_papier(texte):
    """Copie proprement du texte dans le presse-papier Windows (supporte AZERTY/Accents/Underscores)."""
    try:
        win32clipboard.OpenClipboard()
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardText(texte, win32clipboard.CF_UNICODETEXT)
        win32clipboard.CloseClipboard()
        return True
    except Exception as e:
        print(f"[OS AGENT] Erreur presse-papier : {e}")
        return False

def titre_de_jarvis(titre: str) -> bool:
    """Titre du HUD ou de la console (« J.A.R.V.I.S », « J.A.R.V.I.S - … »), pas toute page ou tout dossier qui porte le nom."""
    return bool(re.match(r"(?:administrat(?:eur|or) ?: )?j\.a\.r\.v\.i\.s(?:$| [-–—] )", titre.strip().lower()))


def _hote_console() -> int:
    """Fenêtre qui héberge notre console. Avec Windows Terminal, ni son processus ni son titre (« cmd.exe ») ne permettent de la reconnaître."""
    try:
        import ctypes
        console = ctypes.windll.kernel32.GetConsoleWindow()
        return ctypes.windll.user32.GetAncestor(console, 3) if console else 0   # 3 = GA_ROOTOWNER
    except Exception:
        return 0


def est_fenetre_jarvis(hwnd):
    """Détermine si la fenêtre appartient au processus JARVIS ou à sa console parente pour éviter de s'auto-cibler."""
    try:
        if hwnd and hwnd == _hote_console():
            return True
        # Récupérer le PID du processus de la fenêtre
        _, win_pid = win32process.GetWindowThreadProcessId(hwnd)
        this_pid = os.getpid()
        
        if win_pid == this_pid:
            return True
            
        # Vérifier le processus parent (la console cmd qui a lancé le .bat)
        try:
            import psutil
            this_proc = psutil.Process(this_pid)
            parent_proc = this_proc.parent()
            if parent_proc and win_pid == parent_proc.pid:
                return True
        except ImportError:
            pass
            
        # Vérifier par le titre de la console ou fenêtre JARVIS
        if titre_de_jarvis(win32gui.GetWindowText(hwnd)):
            return True
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("module/fenetres_pc.py:65", _exc_silencieuse)
    return False

def trouver_fenetre_par_titre(titre_partiel):
    """Recherche la poignée (hwnd) de la première fenêtre avec une gestion intelligente des alias de titres et l'exclusion des fenêtres de JARVIS."""
    tp = titre_partiel.lower().strip()
    
    def callback(hwnd, extra):
        if win32gui.IsWindowVisible(hwnd):
            # Ne jamais cibler la console ou l'interface de JARVIS lui-même !
            if est_fenetre_jarvis(hwnd):
                return True
                
            title = win32gui.GetWindowText(hwnd).lower()
            
            # Gestion intelligente des alias de terminaux/cmd sous Windows
            if tp in ["invite de commandes", "cmd", "terminal", "console"]:
                targets = ["invite de commandes", "cmd.exe", "cmd", "terminal", "powershell", "wt.exe"]
                if any(t in title for t in targets):
                    extra.append(hwnd)
            # Gestion intelligente du Bloc-notes sous Windows
            elif tp in ["bloc-notes", "notepad"]:
                targets = ["bloc-notes", "notepad", "sans titre", "txt"]
                if any(t in title for t in targets):
                    extra.append(hwnd)
            # Gestion intelligente de la Calculatrice sous Windows
            elif tp in ["calculatrice", "calc", "calculator"]:
                targets = ["calculatrice", "calculator", "calc"]
                if any(t in title for t in targets):
                    extra.append(hwnd)
            # Cas standard
            elif tp in title:
                extra.append(hwnd)
        return True
    
    hwnds = []
    win32gui.EnumWindows(callback, hwnds)
    return hwnds[0] if hwnds else None

def activer_fenetre(hwnd):
    """Met la fenêtre ciblée au premier plan de façon robuste (avec fallback ultime par clic de souris sur la barre de titre si SetForegroundWindow échoue)."""
    if win32gui.GetForegroundWindow() == hwnd:
        return True
    try:
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        else:
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
        
        # Activer directement la fenêtre
        win32gui.SetForegroundWindow(hwnd)
        return True
    except Exception as e:
        print(f"[OS AGENT] SetForegroundWindow direct a échoué : {e}")
        # Fallback 1 : Attachement de thread d'entrée
        try:
            import win32process
            fore_hwnd = win32gui.GetForegroundWindow()
            if fore_hwnd:
                fore_thread = win32process.GetWindowThreadProcessId(fore_hwnd)[0]
                this_thread = win32api.GetCurrentThreadId()
                if fore_thread != this_thread:
                    win32process.AttachThreadInput(this_thread, fore_thread, True)
                    win32gui.SetForegroundWindow(hwnd)
                    win32process.AttachThreadInput(this_thread, fore_thread, False)
                else:
                    win32gui.SetForegroundWindow(hwnd)
            else:
                win32gui.SetForegroundWindow(hwnd)
            return True
        except Exception as ex:
            print(f"[OS AGENT] Échec de l'activation par thread : {ex}")
            
            # Fallback 2 (ULTIME) : Clic physique sécurisé sur la barre de titre de la fenêtre cible
            try:
                rect = win32gui.GetWindowRect(hwnd)
                # Cliquer en haut à gauche de la fenêtre (barre de titre), typiquement x + 150 pour éviter le menu système, et y + 15
                click_x = rect[0] + 150
                click_y = rect[1] + 15
                
                # S'assurer que les coordonnées sont bien à l'intérieur de l'écran
                sw, sh = pyautogui.size()
                click_x = max(0, min(click_x, sw - 5))
                click_y = max(0, min(click_y, sh - 5))
                
                print(f"[OS AGENT] Fallback Ultime : Clic sur la barre de titre à ({click_x}, {click_y}) pour forcer le focus.")
                original_pos = pyautogui.position()
                pyautogui.moveTo(click_x, click_y)
                pyautogui.click()
                pyautogui.moveTo(original_pos[0], original_pos[1])
                return True
            except Exception as ex_click:
                print(f"[OS AGENT] Échec du clic fallback ultime : {ex_click}")
                return False
