"""agent_pc_vision.py — Agent PC, étage 3 : la vision, dernier recours quand une fenêtre n'expose pas ses contrôles (UI Automation).

`capturer` photographie la fenêtre au premier plan (jamais une fenêtre sensible ni celle de JARVIS) ; le modèle repère un point DANS L'IMAGE ;
`convertir` le ramène à l'écran. La conversion est proportionnelle (région de la fenêtre / taille de l'image) : elle est exacte quelle que soit l'échelle
d'affichage de Windows, puisque la région et le clic sont dans le même repère que celui du processus. `VisionReelle` agit sur le PC, les tests utilisent `FauxVision`.
"""
import io

MAX_LARGEUR = 1280   # l'image donnée au modèle est réduite à cette largeur au plus (coût en jetons)


def convertir(x: int, y: int, region: tuple, taille_image: tuple) -> tuple:
    """(x, y) dans l'image -> (x, y) à l'écran. region = (gauche, haut, largeur, hauteur) de la fenêtre ; taille_image = (largeur, hauteur) de l'image."""
    iw, ih = taille_image
    if not (0 <= x < iw and 0 <= y < ih):
        raise ValueError(f"le point ({x}, {y}) est hors de l'image ({iw} x {ih})")
    g, h, w, ht = region
    return int(g + x * w / iw), int(h + y * ht / ih)


class Vision:
    def capturer(self, titre: str = "") -> "bytes | None": raise NotImplementedError   # JPEG de la fenêtre au premier plan, ou None si elle est sensible
    def cliquer_xy(self, x: int, y: int) -> str: raise NotImplementedError


class VisionReelle(Vision):
    def __init__(self):
        self.region = None
        self.taille = None

    def capturer(self, titre=""):
        import win32gui
        from PIL import ImageGrab

        from module.ecran_contexte import fenetre_sensible
        from module.os_autopilot_agent import est_fenetre_jarvis
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd or est_fenetre_jarvis(hwnd) or fenetre_sensible(titre or win32gui.GetWindowText(hwnd)):
            return None
        g, h, d, b = win32gui.GetWindowRect(hwnd)
        img = ImageGrab.grab(bbox=(g, h, d, b), all_screens=True).convert("RGB")
        if img.width > MAX_LARGEUR:
            img = img.resize((MAX_LARGEUR, max(1, round(img.height * MAX_LARGEUR / img.width))))
        self.region, self.taille = (g, h, d - g, b - h), img.size
        tampon = io.BytesIO()
        img.save(tampon, "JPEG", quality=70)
        return tampon.getvalue()

    def cliquer_xy(self, x, y):
        import pyautogui
        if self.region is None:
            raise ValueError("aucune capture : appelle voir_ecran d'abord")
        sx, sy = convertir(int(x), int(y), self.region, self.taille)
        pyautogui.click(sx, sy)
        return f"Cliqué à l'endroit indiqué ({int(x)}, {int(y)} dans l'image)."
