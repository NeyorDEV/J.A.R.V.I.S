"""Détection des applications installées et appel WhatsApp."""

import asyncio
import os

import pyautogui

from core.speech import parler
from module.vision_module import vision_cliquer
from core.interlocuteur import nom_espace, nom_virgule


def recenser_applications():
    """Recense les applications installées grâce aux raccourcis du menu Démarrer."""
    import win32com.client
    import pythoncom
    import os
    
    apps = []
    dossiers_start = [
        os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
        os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")
    ]
    
    pythoncom.CoInitialize()
    try:
        shell = win32com.client.Dispatch("WScript.Shell")
        seen_paths = set()
        
        for base_dir in dossiers_start:
            if not os.path.exists(base_dir):
                continue
                
            for root, dirs, files in os.walk(base_dir):
                for file in files:
                    if file.lower().endswith(".lnk"):
                        lnk_path = os.path.join(root, file)
                        try:
                            shortcut = shell.CreateShortcut(lnk_path)
                            target_path = shortcut.TargetPath
                            shortcut = None
                            if target_path and target_path.lower().endswith(".exe") and os.path.exists(target_path):
                                target_lower = target_path.lower()
                                if target_lower not in seen_paths:
                                    seen_paths.add(target_lower)
                                    name = file[:-4]
                                    apps.append({
                                        "nom": name,
                                        "chemin": target_path
                                    })
                        except Exception as _exc_silencieuse:
                            from core.trace_erreurs import noter
                            noter("controller/actions_pc.py:51", _exc_silencieuse)
        shell = None
        apps.sort(key=lambda x: x["nom"].lower())
    except Exception as e:
        print(f"[APPS SCAN] Analyse en échec : {e}")
    finally:
        try:
            pythoncom.CoUninitialize()
        except Exception as _exc_silencieuse:
            from core.trace_erreurs import noter
            noter("controller/actions_pc.py:60", _exc_silencieuse)
        
    return apps


def _titre_fenetre_active():
    """Titre de la fenêtre au premier plan (ctypes, sans dépendance)."""
    import ctypes
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    tampon = ctypes.create_unicode_buffer(256)
    ctypes.windll.user32.GetWindowTextW(hwnd, tampon, 256)
    return tampon.value


async def appeler_via_whatsapp(contact):
    try:
        parler(f"J'appelle {contact} sur WhatsApp{nom_virgule()}.")
        # Lancement de l'app via le protocole
        os.system("start whatsapp://")
        await asyncio.sleep(6) # On laisse le temps a l'app de s'ouvrir et se focuser
        # WhatsApp absent ou lent : le nom du contact (texte de l'IA) + Entrée était tapé dans l'éditeur ou le terminal qui avait le focus
        if "whatsapp" not in _titre_fenetre_active().lower():
            parler(f"WhatsApp n'a pas pris le focus{nom_virgule()}, j'annule l'appel.")
            return False
        
        # Recherche du contact (Ctrl+F)
        pyautogui.hotkey('ctrl', 'f')
        await asyncio.sleep(1)
        pyautogui.typewrite(contact)
        await asyncio.sleep(2)
        pyautogui.press('enter')
        await asyncio.sleep(3) # On attend que la conversation s'affiche bien
        
        # Utilisation du raccourci clavier officiel pour l'appel audio (plus fiable que la vision)
        print(f"[WHATSAPP] Raccourci d'appel envoyé (Ctrl+Maj+C)...")
        pyautogui.hotkey('ctrl', 'shift', 'c')
        
        # On ajoute quand meme un petit clic de vision en secours si le raccourci ne suffit pas
        await asyncio.sleep(2)
        print(f"[WHATSAPP] Contrôle visuel de sécurité...")
        await vision_cliquer("appuie sur le bouton 'Appel vocal' (icône de téléphone) apparu en haut à droite")
        
        return True
    except Exception as e:
        print(f"[WHATSAPP ERROR] {e}")
        parler(f"Desole{nom_espace()}, je n'ai pas pu lancer l'appel WhatsApp. {e}")
        return False
