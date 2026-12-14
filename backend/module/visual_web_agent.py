"""visual_web_agent.py : le navigateur de l'agent web (Playwright, profil Opera GX ou session de secours).
L'ancien agent par captures d'écran et vision a été supprimé : agent_web.py pilote ce navigateur par la structure des pages."""

import asyncio
import os
from dotenv import load_dotenv
from core.interlocuteur import nom_virgule


async def _demarrer_playwright_detache():
    """Lance le pilote Playwright (node.exe) détaché de la console de JARVIS.
    Sinon node, qui écoute SIGHUP, bloque la remise de la fermeture de la console ~5 s (le HUD reste ouvert tant que l'agent web a tourné)."""
    if os.name != "nt":
        return await async_playwright().start()
    vrai = asyncio.create_subprocess_exec

    def detache(*args, **kw):
        kw["creationflags"] = kw.get("creationflags", 0) | 0x00000008   # DETACHED_PROCESS
        return vrai(*args, **kw)
    asyncio.create_subprocess_exec = detache
    try:
        return await async_playwright().start()
    finally:
        asyncio.create_subprocess_exec = vrai

try:
    from playwright.async_api import async_playwright, Page, BrowserContext
except ImportError:
    async_playwright = None

load_dotenv()

# --- Chemin vers Opera GX ---
# (chemin construit pour le compte courant : il était écrit en dur pour un seul compte Windows)
OPERA_GX_PATH = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Opera GX", "opera.exe")
OPERA_GX_PROFILE_PATH = os.path.expandvars(r"%APPDATA%\Opera Software\Opera GX Stable")

# --- Constantes ---
MAX_STEPS     = 18   # Nombre max d'étapes avant de s'arrêter
MAX_RETRIES   = 3    # Retries par étape en cas d'échec vision
STEP_DELAY    = 1.2  # Secondes entre chaque étape
SCREENSHOT_W  = 1440
SCREENSHOT_H  = 900


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# VisualWebAgent
# ---------------------------------------------------------------------------

def _opera_ouvert() -> bool:
    """Opera GX tourne déjà : un second lancement sur le même profil passe la main à l'instance ouverte puis quitte, et Playwright échoue (« Target closed »)."""
    try:
        import psutil
        return any((p.info.get("name") or "").lower() == "opera.exe" for p in psutil.process_iter(["name"]))
    except Exception:
        return False


def _port_debug() -> int | None:
    """Port de débogage d'un navigateur déjà ouvert par l'utilisateur (lancé avec --remote-debugging-port), s'il répond : l'agent s'y attache et garde toutes ses connexions."""
    import socket
    try:
        port = int(os.environ.get("AGENT_CDP_PORT", "9222"))
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return port
    except (OSError, ValueError):
        return None


async def _fermer_opera_doucement(delai_s: float = 12.0) -> bool:
    """Demande à Opera GX de se fermer (comme la croix : il enregistre sa session, sans /F). Rend True si plus aucun opera.exe ne tourne."""
    import subprocess
    await asyncio.to_thread(subprocess.run, ["taskkill", "/IM", "opera.exe"], capture_output=True, creationflags=0x08000000)
    fin = asyncio.get_running_loop().time() + delai_s
    while asyncio.get_running_loop().time() < fin:
        if not _opera_ouvert():
            return True
        await asyncio.sleep(0.4)
    return False


class VisualWebAgent:
    """
    Agent web autonome et visuel.
    Lance Opera GX en mode visible, exécute des tâches complexes étape par étape
    en utilisant Gemini Vision pour analyser l'écran à chaque action.
    """

    def __init__(self):
        self.browser   = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None
        self._pw       = None
        self._running  = False
        self.slow_mo   = 60   # ms de pause Playwright entre deux actions (l'agent web met 0)
        self.proposer_connexions = False   # True (nouvel agent web) : si Opera GX est ouvert, proposer de le fermer pour utiliser ses connexions


    # -----------------------------------------------------------------------
    # Browser lifecycle
    # -----------------------------------------------------------------------

    async def _start_browser(self):
        """Démarre Opera GX en mode headful (visible) et maximisé avec l'extension J.A.R.V.I.S."""
        # Vérifier si le navigateur existant est toujours vivant et connecté
        is_alive = False
        if self.context:
            try:
                pages = self.context.pages
                if pages:
                    # Tenter d'obtenir l'URL pour s'assurer que la connexion websocket Playwright est vivante
                    _ = pages[0].url
                    is_alive = True
            except Exception as _exc_silencieuse:
                from core.trace_erreurs import noter
                noter("module/visual_web_agent.py:118", _exc_silencieuse)
                
        if is_alive:
            return
            
        # Si le navigateur précédent est mort ou déconnecté, réinitialiser proprement
        print("[VISUAL_AGENT] 🔄 Le navigateur précédent est fermé ou déconnecté. Réinitialisation complète...")
        await self._stop_browser()

        self._pw = await _demarrer_playwright_detache()

        opera_exists = os.path.exists(OPERA_GX_PATH)
        profile_exists = os.path.exists(OPERA_GX_PROFILE_PATH)
        
        # Chemin absolu vers l'extension Chrome de JARVIS
        # L'extension est dans interfaces/chrome_extension (le chemin visait backend/chrome_extension, inexistant)
        extension_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "interfaces", "chrome_extension"))

        launch_kwargs = dict(
            headless=False,
            args=[
                "--start-maximized",
                "--disable-blink-features=AutomationControlled",
                "--no-default-browser-check",
                f"--disable-extensions-except={extension_path}",
                f"--load-extension={extension_path}",
            ],
            slow_mo=self.slow_mo,
        )
        if opera_exists:
            launch_kwargs["executable_path"] = OPERA_GX_PATH
            print(f"[VISUAL_AGENT] 🌐 Lancement Opera GX : {OPERA_GX_PATH}")
        else:
            print("[VISUAL_AGENT] ⚠️  Opera GX introuvable, fallback Chromium")

        port = _port_debug()
        if port:   # le navigateur de l'utilisateur est ouvert avec un port de débogage : on s'y attache, onglet à part, avec toutes ses sessions
            try:
                self.browser = await self._pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
                self.context = self.browser.contexts[0] if self.browser.contexts else await self.browser.new_context()
                self.page = await self.context.new_page()
                print(f"[VISUAL_AGENT] ✅ Attaché à votre navigateur ouvert (port {port}) : vos connexions sont disponibles, onglet dédié.")
                return
            except Exception as e:
                print(f"[VISUAL_AGENT] Attache au port {port} impossible : {e}")
        if profile_exists and opera_exists and self.proposer_connexions and _opera_ouvert():
            # sans demande d'accord (choix de l'utilisateur, 08/12/2026) : fermeture douce, les onglets reviennent
            if not await _fermer_opera_doucement():
                print("[VISUAL_AGENT] Opera GX ne s'est pas fermé : session de secours.")
        if profile_exists and _opera_ouvert():
            print("[VISUAL_AGENT] Opera GX est déjà ouvert : session de secours sans vos sessions (fermez Opera GX avant la tâche pour utiliser votre profil connecté).")
            profile_exists = False
        if profile_exists:
            print(f"[VISUAL_AGENT] 🍪 Tentative d'utilisation du profil Opera GX d'origine : {OPERA_GX_PROFILE_PATH}")
            try:
                import faulthandler   # diagnostic : si l'ouverture du profil dépasse 50 s, la pile de chaque fil est écrite dans data/agent_blocage.log
                _fh = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "agent_blocage.log"), "w")
                faulthandler.dump_traceback_later(50, file=_fh)
                if self.proposer_connexions:
                    await asyncio.sleep(2.0)   # Opera vient de se fermer : on laisse finir l'enregistrement de sa session et la libération du profil
                self.context = await asyncio.wait_for(self._pw.chromium.launch_persistent_context(
                    user_data_dir=OPERA_GX_PROFILE_PATH,
                    no_viewport=True, # Permet au navigateur de maximiser à 100% de l'écran nativement
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                    ),
                    locale="fr-FR",
                    extra_http_headers={"Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"},
                    **launch_kwargs
                ), 45)
                faulthandler.cancel_dump_traceback_later(); _fh.close()
                restaures = list(self.context.pages)
                print(f"[VISUAL_AGENT] Profil ouvert ({len(restaures)} onglets restaurés) : " + " | ".join((q.url or "?")[:40] for q in restaures))
                # Toujours un onglet neuf : un about:blank restauré peut être un onglet de l'utilisateur ou une page qu'Opera ferme aussitôt (TargetClosedError)
                self.page = await asyncio.wait_for(self.context.new_page(), 20)
                for q in restaures:   # onglets vierges laissés par le lancement : sinon chaque tâche en ajoute un de plus
                    if q.url in ("about:blank", "chrome://newtab/", "") and q is not self.page:
                        try:
                            await q.close()
                        except Exception as _exc_silencieuse:
                            from core.trace_erreurs import noter
                            noter("module/visual_web_agent.py:199", _exc_silencieuse)

                print("[VISUAL_AGENT] ✅ Navigateur d'origine Opera GX prêt (avec cookies/paramètres de Neyor sur un onglet dédié).")
                return
            except BaseException as e:
                try:
                    faulthandler.cancel_dump_traceback_later(); _fh.close()
                except Exception as _exc_silencieuse:
                    from core.trace_erreurs import noter
                    noter("module/visual_web_agent.py:207", _exc_silencieuse)
                if not isinstance(e, Exception):
                    raise
                print(f"[VISUAL_AGENT] ⚠️ Profil principal verrouillé (Opera GX est probablement déjà ouvert) : {e}")
                print("[VISUAL_AGENT] 🔄 Fallback temporaire dans une session propre pour éviter le blocage...")

        # Fallback si le profil est verrouillé ou indisponible
        self.browser = await self._pw.chromium.launch(**launch_kwargs)
        self.context = await self.browser.new_context(
            no_viewport=True, # Laisse le navigateur maximiser
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="fr-FR",
            extra_http_headers={"Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"},
        )
        self.page = await self.context.new_page()
        print("[VISUAL_AGENT] ✅ Navigateur prêt (session de secours).")

    async def _stop_browser(self):
        """Ferme proprement le navigateur."""
        try:
            if self.browser:
                await self.browser.close()
        except Exception as _exc_silencieuse:
            from core.trace_erreurs import noter
            noter("module/visual_web_agent.py:233", _exc_silencieuse)
        try:
            if self._pw:
                await self._pw.stop()
        except Exception as _exc_silencieuse:
            from core.trace_erreurs import noter
            noter("module/visual_web_agent.py:238", _exc_silencieuse)
        self.browser = self.context = self.page = self._pw = None

    async def stop(self):
        """Arrête l'agent et ferme le navigateur."""
        self._running = False
        await self._stop_browser()
        print("[VISUAL_AGENT] 🛑 Agent arrêté.")


_visual_agent_instance: VisualWebAgent | None = None


def get_visual_agent() -> VisualWebAgent:
    global _visual_agent_instance
    if _visual_agent_instance is None:
        _visual_agent_instance = VisualWebAgent()
    return _visual_agent_instance


async def stop_visual_agent() -> str:
    """Arrête et ferme le navigateur de l'agent."""
    global _visual_agent_instance
    if _visual_agent_instance:
        await _visual_agent_instance.stop()
        _visual_agent_instance = None
        return f"Navigateur fermé{nom_virgule()}."
    return f"Aucun navigateur actif à fermer{nom_virgule()}."
