"""J.A.R.V.I.S — point d'entrée.

Ce fichier ne fait qu'orchestrer le démarrage, dans un ordre précis :
  1. console + bannière (avant les imports lourds),
  2. moteur de parole, modèles audio (VAD, biométrie, wake word),
  3. modules du projet (dans l'ordre d'origine : certains lisent l'environnement
     ou `builtins` au moment de leur import),
  4. clés API et clients des moteurs IA,
  5. main() : frontend, serveur WebSocket + écoute vocale (demarrer_ia), fenêtre.

La logique vit dans backend/ (core/, module/, controller/, plugins/) ; l'état
partagé entre ces modules est dans backend/core/shared.py.
"""
import os
import sys

# Chronomètre des nettoyages de sortie (atexit) : la fermeture de JARVIS traînait ~8 s (journal du 17/11) sans qu'on sache qui. Le nom des nettoyages
# encore en cours est écrit dans le journal quand la sortie est forcée (voir le bas du fichier).
import atexit as _atexit
_nettoyages_en_cours = []
_atexit_register_origine = _atexit.register


def _atexit_register_chrono(fonction, *args, **kwargs):
    nom = f"{getattr(fonction, '__module__', '?')}.{getattr(fonction, '__qualname__', repr(fonction))}"

    def _suivi(*a, **k):
        _nettoyages_en_cours.append(nom)
        try:
            return fonction(*a, **k)
        finally:
            _nettoyages_en_cours.remove(nom)
    _atexit_register_origine(_suivi, *args, **kwargs)
    return fonction


_atexit.register = _atexit_register_chrono

# Injection des dossiers backend/ et tools/ dans le path pour conserver les imports existants
_backend_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backend')
_tools_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools')
if _backend_path not in sys.path:
    sys.path.insert(0, _backend_path)
if _tools_path not in sys.path:
    sys.path.insert(0, _tools_path)

# Lancement sans console (raccourci de l'installateur : pythonw.exe) : sys.stdout / sys.stderr valent
# None. On les remplace avant tout import (console_ui, bibliothèques qui impriment), et les
# processus lancés par JARVIS (taskkill, winget, ADB…) ne doivent pas ouvrir de fenêtre noire.
if sys.stdout is None or sys.__stdout__ is None:
    sys.stdout = sys.__stdout__ = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None or sys.__stderr__ is None:
    sys.stderr = sys.__stderr__ = open(os.devnull, "w", encoding="utf-8")
if sys.platform == "win32" and os.path.basename(sys.executable).lower() == "pythonw.exe":
    import subprocess as _subprocess

    class _PopenSansFenetre(_subprocess.Popen):
        def __init__(self, *args, **kwargs):
            kwargs["creationflags"] = kwargs.get("creationflags", 0) | 0x08000000  # CREATE_NO_WINDOW
            super().__init__(*args, **kwargs)

    _subprocess.Popen = _PopenSansFenetre

# Configuration de l'encodage standard en UTF-8 pour supporter les emojis et caractères spéciaux sur Windows
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

# Fermeture de la console (croix de la fenêtre, déconnexion, arrêt de Windows) : sortie immédiate. Sans ce gestionnaire, Windows termine le processus
# par la finalisation normale de Python, qui peut traîner (bibliothèques audio / GPU, navigateur de l'agent web) et laisse le HUD ouvert sans console.
if sys.platform == "win32":
    try:
        import ctypes as _ctypes

        @_ctypes.WINFUNCTYPE(_ctypes.c_int, _ctypes.c_uint)
        def _sortie_console(type_evenement):
            if type_evenement in (2, 5, 6):   # CTRL_CLOSE_EVENT, CTRL_LOGOFF_EVENT, CTRL_SHUTDOWN_EVENT
                try:   # trace de diagnostic : prouve que le gestionnaire a été appelé, et à quelle heure
                    import datetime as _dt
                    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "jarvis_arret.log"), "a", encoding="utf-8") as _f:
                        _f.write(f"{_dt.datetime.now():%Y-%m-%d %H:%M:%S.%f} console fermée (evenement {type_evenement})\n")
                except Exception:
                    pass
                try:   # le serveur de la vue (Vite) est un processus fils : on le fait arrêter sans attendre, avant de couper
                    import subprocess as _sp
                    _pid = getattr(sys.modules.get("core.shared"), "PID_FRONTEND", None)
                    if _pid:
                        _sp.Popen(["taskkill", "/F", "/T", "/PID", str(_pid)], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL, creationflags=0x08000000)
                except Exception:
                    pass
                # TerminateProcess : fin immédiate, sans la finalisation de Python / des DLL (WebView2, audio, GPU) que os._exit() subit encore (6 à 7 s de HUD ouvert)
                _k32 = _ctypes.WinDLL("kernel32")
                _k32.GetCurrentProcess.restype = _ctypes.c_void_p   # sans types explicites, le pseudo-handle -1 est tronqué sur 32 bits et l'appel échoue
                _k32.TerminateProcess.argtypes = [_ctypes.c_void_p, _ctypes.c_uint]
                _k32.TerminateProcess(_k32.GetCurrentProcess(), 0)
                os._exit(0)   # secours si TerminateProcess a échoué
            return 0   # Ctrl+C / Ctrl+Pause : comportement habituel
        _ctypes.windll.kernel32.SetConsoleCtrlHandler(_sortie_console, True)

        def _garder_en_tete():
            # Windows appelle les gestionnaires du dernier enregistré au premier. Une bibliothèque chargée après nous (audio, GPU, navigateur de l'agent web…)
            # peut en ajouter un qui passe devant le nôtre et qui prend plusieurs secondes : on se remet en tête de file toutes les 2 s.
            import time as _t
            while True:
                _t.sleep(2.0)
                try:
                    _ctypes.windll.kernel32.SetConsoleCtrlHandler(_sortie_console, False)
                    _ctypes.windll.kernel32.SetConsoleCtrlHandler(_sortie_console, True)
                except Exception:
                    return
        import threading as _th_console
        _th_console.Thread(target=_garder_en_tete, daemon=True, name="console-en-tete").start()

        # Surveillant : petit processus qui partage la console et tue JARVIS (et ses fils) dès qu'elle est fermée. Le gestionnaire ci-dessus est du Python : il doit prendre le verrou
        # de l'interpréteur, que d'autres threads peuvent garder plusieurs secondes (journal du 30/11 : ~5 s de HUD encore ouvert). Lui ne dépend de rien. Absent sans console (pythonw).
        if _ctypes.windll.kernel32.GetConsoleWindow():
            import subprocess as _sp_surveillant
            _sp_surveillant.Popen([sys.executable, "-I", "-S", os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "surveillant_console.py"),
                                   str(os.getpid()), os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "jarvis_arret.log")])
    except Exception:
        pass

os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "hide"
import threading
import asyncio
import warnings

import core.shared as shared
from core.console_ui import installer_console

# ── Banner affiché immédiatement avant les imports lourds ──────
installer_console()
import time as _time
_T0 = _time.monotonic()
# Sans ces lignes la console reste vide pendant tout le chargement (plusieurs secondes, davantage disque froid / antivirus) : les lignes de détail sont masquées.
print("[DEMARRAGE] Chargement des bibliothèques (plusieurs secondes, davantage au premier lancement de la journée)...")

# ── Démarrage en parallèle des imports : Vite (interface) et préchargement des bibliothèques lourdes ──
from core.lancement import preparer_frontend, attendre_frontend
from core.prechargement import lancer_prechargement
preparer_frontend()
lancer_prechargement()

# Masquer l'avertissement de dépréciation de pkg_resources (pygame/setuptools) avant tout import
warnings.filterwarnings("ignore", message="pkg_resources is deprecated")

# ── Imports lourds en parallèle via threads (gain ~0.6-0.8s) ───
import importlib, concurrent.futures as _cf
from core.interlocuteur import NOM_CREATEUR

def _import(name):
    return importlib.import_module(name)

with _cf.ThreadPoolExecutor(max_workers=4) as _pool:
    _f_genai   = _pool.submit(_import, "google.genai")
    _f_edge    = _pool.submit(_import, "edge_tts")
    _f_pygame  = _pool.submit(_import, "pygame")
    _f_sr      = _pool.submit(_import, "speech_recognition")
    genai      = _f_genai.result()
    edge_tts   = _f_edge.result()
    sr         = _f_sr.result()
    try:
        pygame = _f_pygame.result()
    except Exception:
        pygame = None
        print("[ATTENTION] pygame est absent : pas de voix de synthèse.")

# ── Modules du projet : ORDRE D'IMPORT D'ORIGINE CONSERVÉ ───────────────────
# Plusieurs modules figent des valeurs au moment de leur import (variables
# d'environnement lues avant/après un load_dotenv(), attributs de builtins
# présents ou non...). Les importer dans un autre ordre changerait leur config.
import controller.homepod_controller  # noqa: F401  (lit HOMEPOD_* avant le chargement du .env)
from dotenv import load_dotenv
import builtins

import core.config  # noqa: F401  (charge le .env, injecte builtins.cle_utilisable / CHOSEN_MODEL)
import core.speech as speech
from core import i18n
i18n.figer_langue_initiale()   # première exécution : la langue (anglais pour une nouvelle installation) est écrite dans jarvis_config.json
# Ancrage robuste du moteur de parole
from core.speech import parler  # noqa: F401

threading.Thread(target=speech.gestionnaire_parole_worker, daemon=True).start()

# --- INITIALISATION DE SILERO VAD, BIOMÉTRIE VOCALE ---
from core.voice_init import initialiser_vad_biometrie, charger_options_config
initialiser_vad_biometrie()
charger_options_config()
print(f"[DEMARRAGE] Reconnaissance vocale prête ({_time.monotonic() - _T0:.0f} s). Chargement des modules (mémoire, services, plugins)...")

import module.file_manager
builtins.interpreter_chemin = module.file_manager.interpreter_chemin
from module.alarm_manager import set_parler_callback, demarrer_daemon_alarmes
import plugins.list_manager  # noqa: F401
from module.memory_manager import _relire_historique_recent
from controller.spotify_controller import spotify_jouer_playlist
builtins.spotify_jouer_playlist = spotify_jouer_playlist
import controller.deezer_controller  # noqa: F401
from controller.app_launcher import _APPS_CATALOGUE
import module.image_generator  # noqa: F401
import module.chess_manager  # noqa: F401
import chess  # noqa: F401

# ── Plugins de résolution : importés en arrière-plan (gain ~1.4s) ─
from core.chargement_plugins import _charger_plugins
threading.Thread(target=_charger_plugins, daemon=True).start()

builtins._APPS_CATALOGUE = _APPS_CATALOGUE

import module.google_services  # noqa: F401
import module.vision_module  # noqa: F401  (avant builtins.client : voir module)
import module.image_search  # noqa: F401
import module.vector_memory  # noqa: F401
from module.browser_service import AutonomousBrowser
shared.browser_agent = AutonomousBrowser()
builtins.browser_agent = shared.browser_agent
import module.visual_web_agent  # noqa: F401
import antivirus_scanner  # noqa: F401
import pyautogui  # noqa: F401
import subprocess  # noqa: F401
import time

# --- Flux d'acquisition micro (extrait dans core/audio_stream.py) ---
import core.audio_stream  # noqa: F401  (avertit si pyaudio est absent)
import websockets

# ── Pont WebSocket vers le HUD (envoi depuis n'importe quel thread) ─────────
import core.web_bridge  # noqa: F401  (injecte send_web_*, envoyer_image_web... dans builtins)
import module.winget_manager  # noqa: F401
import module.competences  # noqa: F401
from openai import OpenAI  # noqa: F401

try:
    import cv2  # noqa: F401
except ImportError:
    cv2 = None

try:
    import psutil
except ImportError:
    psutil = None
shared.psutil = psutil

import core.ai_clients  # noqa: F401  (anthropic / mistralai optionnels ; injecte builtins.cle_utilisable)

# Google APIs (Gmail, Drive, Calendar) : optionnels
try:
    from google.oauth2.credentials import Credentials  # noqa: F401
    from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: F401
    from google.auth.transport.requests import Request  # noqa: F401
    from googleapiclient.discovery import build  # noqa: F401
except ImportError:
    print("[ATTENTION] google-auth-oauthlib est absent : Gmail, Drive et Agenda coupés.")
    print("  -> Installation : pip install google-auth-oauthlib google-api-python-client")

# --- pycaw (volume systeme Windows) et screen-brightness-control : optionnels ---
# (chargés au démarrage comme avant : initialisation COM dans le thread principal)
try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  # noqa: F401
    from comtypes import CLSCTX_ALL  # noqa: F401
except ImportError:
    pass
try:
    import screen_brightness_control  # noqa: F401
except ImportError:
    pass

# Chargement des variables d'environnement
load_dotenv()

# ── Clés API et clients des moteurs IA ──────────────────────────────────────
from core.ai_clients import initialiser_cles_et_clients
initialiser_cles_et_clients()

# Météo / Home Assistant / MCP : importés APRÈS la lecture des clés (ils rechargent
# le .env avec override=True, ce qui ne doit pas influencer les clés lues ci-dessus).
import module.meteo_domotique  # noqa: F401
import core.ha_mcp_client  # noqa: F401
import core.mcp_client  # noqa: F401
import core.api_quota  # noqa: F401
import core.prompt_builder  # noqa: F401
import core.confirmation  # noqa: F401
import core.llm_registry  # noqa: F401

# ── WebSocket / HUD ─────────────────────────────────────────────────────────
builtins.CONNECTED_CLIENTS = shared.CONNECTED_CLIENTS
builtins.FORCE_LOCAL_MODE = False

shared.historique = _relire_historique_recent()

# Resolver local du globe, injecté dans builtins (seul resolver du globe : l'ancien
# plugins/globe_resolver.py, qui écrasait ce nom selon l'ordre de chargement, a été supprimé).
import module.globe_local  # noqa: F401

# ── Mixer audio ─────────────────────────────────────────────────────────────
if pygame:
    pygame.init()
    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
else:
    print("[INFO] Sans pygame : JARVIS démarre sans synthèse vocale.")

# ── Météo/musique & cache webview ───────────────────────────────────────────
from module.weather_music_service import CLIENT_LOCATION, broadcast_weather_stats, broadcast_music_stats
shared.CLIENT_LOCATION = CLIENT_LOCATION
from core.webview_cache import purger_cache_webview_si_mise_a_jour

# ── Services du backend (après tout le reste, comme leur code dans l'ancien main.py)
from core import raccourcis, reglages
from core.ws_handler import gerer_connexion_ws
from core.ecoute import boucle_ecoute
from core.llm_chat import generer_salutation_demarrage
from core.micro import surveiller_claps
from core.lancement import afficher_statut_services, ouvrir_interface
from module.antivirus_live import boucle_surveillance_av
from module.domotique_sim import broadcast_ha_stats, update_homepods_metadata_loop
from module import maison
from module.system_stats import diffuser_stats_systeme
import module.cortex_service  # noqa: F401  (abonnement aux nouveaux souvenirs du cortex 3D)


def demarrer_ia():
    raccourcis.installer(reglages.lire())
    threading.Thread(target=surveiller_claps, daemon=True).start()

    # Légère attente pour s'assurer du bon ordonnancement avec les messages du thread claps
    time.sleep(0.15)
    nb_conv = len(shared.historique) // 2 if hasattr(shared, "historique") else 0
    print(f"[CONV] {nb_conv} conversations chargées en mémoire")

    # Fenêtre de Deezer laissée non activable / transparente par une opération interrompue :
    # de nouveau affichable depuis la barre des tâches
    def _reparer_deezer():
        try:
            from controller.deezer_controller import reparer_fenetres_deezer
            reparer_fenetres_deezer()
        except Exception as e:
            print(f"[DEEZER] Réparation au démarrage impossible : {e}")
    threading.Thread(target=_reparer_deezer, daemon=True).start()

    # Préchauffage hors du chemin d'une question : base vectorielle (ouverture + modèle d'embedding) et test internet.
    # Sans lui, la première question après le démarrage payait ~1,5 s de chargement + jusqu'à 1,6 s de test réseau.
    def _prechauffer():
        t0 = time.monotonic()
        try:
            from module.vector_memory import rechercher_souvenirs
            rechercher_souvenirs("bonjour")
            print(f"[PERF] Mémoire vectorielle préchauffée en {time.monotonic() - t0:.1f} s")
        except Exception as e:
            print(f"[PERF] Préchauffage de la mémoire vectorielle impossible : {e}")
        try:
            from core.web_bridge import preverifier_internet
            preverifier_internet()
        except Exception as e:
            print(f"[PERF] Test internet de démarrage impossible : {e}")
    threading.Thread(target=_prechauffer, daemon=True).start()

    def _prechauffer_stt():   # modèle de transcription local (core/stt_local.py) : Groq répond tant qu'il n'est pas prêt
        try:
            from core import stt_local
            stt_local.prechauffer()
        except Exception as e:
            print(f"[STT] Préchauffage local impossible : {e}")
    threading.Thread(target=_prechauffer_stt, daemon=True).start()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    async def start_ws():
        shared.WS_LOOP = asyncio.get_running_loop()
        print("[WEB] Serveur WebSocket de communication démarré.")

        # Lancer le monitoring système en arrière-plan
        asyncio.create_task(diffuser_stats_systeme())
        asyncio.create_task(broadcast_weather_stats())
        asyncio.create_task(broadcast_music_stats())
        maison.initialiser_etats()
        asyncio.create_task(broadcast_ha_stats())
        asyncio.create_task(update_homepods_metadata_loop())
        asyncio.create_task(boucle_surveillance_av())

        # Mémoire vivante : graphe SQLite, extraction en tâche de fond, rappel par entités (reprise de l'existant une seule fois)
        try:
            from module import mv_extraction, mv_reprise, mv_sources, vector_memory
            from core.web_bridge import diffuser_web_sync
            from module.mv_base import Base
            _base_mv = Base(os.path.join(shared.RACINE_PROJET, "data", "memoire_vivante.db"))
            vector_memory._base_vivante = _base_mv
            await asyncio.to_thread(mv_reprise.rejouer_existant, _base_mv)
            mv_extraction.travailleur = mv_extraction.Travailleur(_base_mv, envoyer=diffuser_web_sync)
            asyncio.create_task(mv_extraction.travailleur.boucle())

            async def _boucle_sources_mv():   # journal et habitudes (une fois par jour), agenda et mails (toutes les 6 h)
                await asyncio.sleep(60)
                while True:
                    try:
                        mv_sources.annoncer_une_fois(_base_mv, diffuser_web_sync, lambda: bool(getattr(builtins, "CONNECTED_CLIENTS", None)))
                        await asyncio.to_thread(mv_sources.apprendre_journal_et_habitudes, _base_mv)
                        await asyncio.to_thread(mv_sources.apprendre_google, _base_mv)
                    except Exception as e:
                        print(f"[MÉMOIRE VIVANTE] Sources ignorées : {type(e).__name__}")
                    await asyncio.sleep(6 * 3600)
            asyncio.create_task(_boucle_sources_mv())

            async def _boucle_nuit_mv():   # consolidation : une fois par jour, à partir de 3 h (ou au démarrage si elle a manqué)
                from datetime import datetime as _dt

                from module import mv_vie
                await asyncio.sleep(120)
                while True:
                    if _dt.now().hour >= 3:
                        await asyncio.to_thread(mv_vie.consolider, _base_mv)
                    await asyncio.sleep(3600)
            asyncio.create_task(_boucle_nuit_mv())
        except Exception as e:
            print(f"[MÉMOIRE VIVANTE] Démarrage impossible : {e}")

        async def _prechauffer_gemini():
            # Ouvre la connexion HTTPS (DNS + TLS + HTTP/2) de la boucle avant la 1re question, qui la payait (~1 s sur l'appel d'intention).
            # models.get ne génère rien : aucun coût, aucun quota de génération.
            if not shared.gemini_actif or shared.client is None:
                return
            _t = time.monotonic()
            try:
                await asyncio.wait_for(shared.client.aio.models.get(model=shared.MODELS_LIST[0]), 8)
                print(f"[PERF] Connexion Gemini préchauffée en {time.monotonic() - _t:.1f} s")
            except Exception as e:
                print(f"[PERF] Préchauffage Gemini impossible : {e}")
        asyncio.create_task(_prechauffer_gemini())

        # Le gestionnaire de parole est déjà lancé au démarrage du script


        # Écoute locale uniquement (HUD, PyWebView, extension Chrome), sauf si « l'accès téléphone » est activé (core/appareils.py) :
        # le port est alors ouvert au réseau local et à Tailscale, et chaque connexion distante doit présenter le jeton d'un appareil appairé.
        from core import appareils
        hote_ws = "0.0.0.0" if appareils.acces_actif() else "localhost"
        if hote_ws != "localhost":
            print("[WEB] Accès téléphone activé : WebSocket ouvert au réseau local (jeton d'appareil exigé).")
        async with websockets.serve(gerer_connexion_ws, hote_ws, 8765):
            from core import remote_control
            remote_control.lancer()   # Remote Control (relais Cloudflare) : seulement si activé et configuré, aucune connexion entrante
            await asyncio.Future()

    threading.Thread(target=lambda: asyncio.run(start_ws()), daemon=True).start()

    # On attend un tout petit peu que le thread WS soit prêt
    time.sleep(1.5)
    # Accueil vocal : phrase générée par l'IA (différente à chaque démarrage), dans un
    # thread pour ne pas retarder l'écoute ; phrase de secours si l'IA ne répond pas.
    def _accueil():
        texte = generer_salutation_demarrage()
        if not texte:
            salutation = "Bonjour" if 5 <= time.localtime().tm_hour < 18 else "Bonsoir"
            texte = f"{salutation} {NOM_CREATEUR}. Je suis prêt. Que puis-je faire pour vous ?"
        speech.parler(texte, cylindre=False)  # le cylindre reste en veille pendant l'accueil
    threading.Thread(target=_accueil, daemon=True).start()


    # On lance l'écoute (qui est bloquante dans ce thread)
    boucle_ecoute()


# ==========================================
# LANCEMENT — MODE CONSOLE + FRONTEND WEB
# ==========================================
# Ursina desactive : l'interface est maintenant le frontend Three.js
# dans le dossier frontend/ (npm run dev -> http://localhost:5173)
# Le WebSocket est deja demarre par demarrer_ia() sur ws://localhost:8765

def main():
    afficher_statut_services()

    # Initialisation Système d'Alarmes
    set_parler_callback(parler)
    demarrer_daemon_alarmes()
    from module import proactif
    proactif.demarrer()
    from module.routines import demarrer_daemon_routines
    demarrer_daemon_routines()
    try:
        from plugins.suivi_resolver import demarrer_veille
        demarrer_veille()   # ne fait rien tant que « suivi_mails » n'est pas activé dans jarvis_config.json
    except Exception as e:
        print(f"[SUIVI] Non démarré : {e}")
    try:
        from core.sauvegarde import sauvegarder
        sauvegarder()   # une copie par jour : mémoire, alarmes, routines, macros
    except Exception as e:
        print(f"[SAUVEGARDE] Non faite : {e}")
    try:
        from core.api_locale import demarrer as demarrer_api_locale
        demarrer_api_locale()   # désactivée sans réglage + jeton (core/api_locale.py)
    except Exception as e:
        print(f"[API] Non démarrée : {e}")

    # Lancement de la découverte TV en arrière-plan (non-bloquant)
    import threading
    # Plus besoin de découverte TV avec le mode ADB Direct

    # Vite a été lancé au tout début (preparer_frontend) : on récupère simplement son résultat
    frontend_process, FRONTEND_URL = attendre_frontend()
    shared.PID_FRONTEND = frontend_process.pid if frontend_process else None   # lu par le gestionnaire de fermeture de la console

    # Lancer les services en arriere-plan
    threading.Thread(target=demarrer_ia, daemon=True).start()

    # Nettoyage automatique du cache WebView2 si version changée
    purger_cache_webview_si_mise_a_jour(shared.CURRENT_VERSION)

    ouvrir_interface(frontend_process, FRONTEND_URL)


if __name__ == "__main__":
    try:
        main()
    finally:
        # Sortie immédiate : on lance les nettoyages enregistrés (console, serveur de la vue…) puis on quitte sans la finalisation de Python,
        # qui attendait les bibliothèques audio / GPU (PortAudio, CUDA, WebView2) et faisait traîner la fenêtre après la fermeture de la console.
        import threading as _th_arret
        import time as _t_arret
        _debut = _t_arret.monotonic()
        try:   # la console d'abord : elle rend le terminal (écran alternatif) et ne doit jamais être coupée par le plafond ci-dessous
            from core import console_ui as _cu
            if _cu._CONSOLE:
                _cu._CONSOLE.arreter()
        except Exception:
            pass
        _reste = _th_arret.Thread(target=_atexit._run_exitfuncs, daemon=True, name="nettoyages-sortie")
        _reste.start()
        _reste.join(2.0)   # plafond : au-delà, la sortie est forcée
        try:
            if _reste.is_alive():
                print(f"[ARRET] Nettoyage encore en cours après 2 s, sortie forcée : {_nettoyages_en_cours}")
            else:
                print(f"[ARRET] Nettoyages terminés en {_t_arret.monotonic() - _debut:.1f} s : sortie.")
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        os._exit(0)
