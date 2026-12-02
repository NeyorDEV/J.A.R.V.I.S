"""studio_apercu.py — Studio de création : aperçu d'un site statique (serveur local en lecture seule) et capture d'une page.

Le serveur statique est celui de la bibliothèque standard : il ne sert QUE les fichiers du projet, sur 127.0.0.1, et n'exécute aucun code du projet.
Les serveurs dynamiques tournent dans Docker (studio_execution.ExecuteurDocker.lancer_serveur), jamais ici.
"""
import functools
import http.server
import threading
import time

INACTIVITE_S = 1800   # un aperçu inutilisé pendant 30 minutes s'arrête seul


class ServeurStatique:
    def __init__(self, dossier_projet: str, inactivite: float = INACTIVITE_S):
        self.dossier, self.inactivite = dossier_projet, inactivite
        self._serveur = None
        self._derniere = time.monotonic()
        self._fin = threading.Event()
        self.port = 0

    def demarrer(self) -> int:
        parent = self

        class Gestionnaire(http.server.SimpleHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                parent._derniere = time.monotonic()
                super().do_GET()

            def log_message(self, *a, **k):
                pass
        self._serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Gestionnaire, directory=self.dossier))
        self.port = self._serveur.server_address[1]
        threading.Thread(target=self._serveur.serve_forever, daemon=True).start()
        threading.Thread(target=self._surveiller, daemon=True).start()
        return self.port

    def _surveiller(self) -> None:
        while not self._fin.wait(min(30.0, self.inactivite)):
            if time.monotonic() - self._derniere > self.inactivite:
                self.arreter()
                return

    @property
    def actif(self) -> bool:
        return self._serveur is not None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def arreter(self) -> None:
        self._fin.set()
        s, self._serveur = self._serveur, None
        if s is not None:
            s.shutdown()
            s.server_close()


def capturer_playwright(url: str, largeur: int = 1280) -> bytes:
    """Capture JPEG de la page ENTIÈRE (3000 px de haut au plus) à la largeur demandée (1280 : bureau, 390 : mobile). Chromium sans fenêtre, 127.0.0.1 seulement."""
    if not url.startswith("http://127.0.0.1:"):
        raise ValueError("capture limitée aux aperçus locaux")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        nav = p.chromium.launch(headless=True)
        try:
            page = nav.new_page(viewport={"width": max(320, min(int(largeur), 1920)), "height": 800})
            page.goto(url, timeout=15000, wait_until="load")
            hauteur = min(3000, int(page.evaluate("document.documentElement.scrollHeight")))
            return page.screenshot(type="jpeg", quality=72, timeout=15000, full_page=True, clip={"x": 0, "y": 0, "width": max(320, min(int(largeur), 1920)), "height": max(200, hauteur)})
        finally:
            nav.close()
