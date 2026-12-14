"""ecran_overlay.py — Fenêtre transparente qui dessine les cadres de « regarde mon écran » PAR-DESSUS le bureau (module/ecran_annote.py, ecran_session.py).

Une fenêtre tkinter sans bordure, toujours au premier plan, dont le fond est une couleur transparente ; styles étendus Windows : clics traversants, jamais le focus,
absente de la barre des tâches. Un seul fil possède tkinter : `afficher` / `effacer` lui passent des ordres par une file. Pixels = pixels physiques de l'écran
(le fil se met en « DPI par moniteur » : l'échelle 125 / 150 % ne décale rien). Sans tkinter ou si l'ouverture échoue : `afficher` rend False, JARVIS parle seulement.
Hors de ce fichier, seule la fonction `pixels_physiques` touche à Windows.
"""
import contextlib
import ctypes
import queue
import threading
import time
from dataclasses import dataclass

FOND = "#010101"          # couleur rendue transparente
COULEURS = {"info": "#00e5ff", "attention": "#ffb020", "erreur": "#ff4060"}
DUREE_TRACE = 0.5         # s : le cadre se déploie depuis son centre
DUREE_FONDU = 0.4         # s : fondu à l'effacement
_DPI_PAR_MONITEUR_V2 = -4


@dataclass(frozen=True)
class Trace:
    x0: int
    y0: int
    x1: int
    y1: int
    legende: str
    type: str
    en_tete: bool = False   # légende en haut au milieu du cadre, en gros (repère de l'agent)


def couleur(type_: str) -> str:
    return COULEURS.get(type_, COULEURS["info"])


def place_legende(trace: Trace, taille_texte: tuple, zone_ecran: tuple) -> tuple:
    """Coin haut-gauche de la pastille de légende : au-dessus du cadre, sinon en dessous, sinon dedans ; toujours dans l'écran."""
    w, h = taille_texte
    largeur, hauteur = zone_ecran
    x = max(0, min(trace.x0, largeur - w))
    if trace.y0 - h - 4 >= 0:
        return x, trace.y0 - h - 4
    if trace.y1 + 4 + h <= hauteur:
        return x, trace.y1 + 4
    return x, trace.y0 + 4


@contextlib.contextmanager
def pixels_physiques():
    """Dans ce bloc, Windows donne des pixels physiques, quelle que soit la conscience DPI du processus (échelle 125 / 150 %)."""
    u = ctypes.windll.user32
    ancien = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(_DPI_PAR_MONITEUR_V2))
    try:
        yield
    finally:
        if ancien:
            u.SetThreadDpiAwarenessContext(ctypes.c_void_p(ancien))


class Overlay:
    def __init__(self):
        self._file: queue.Queue = queue.Queue()
        self._fil: threading.Thread | None = None
        self._pret = threading.Event()
        self._ok = False
        self._affiche = False

    # ── API (appelable de n'importe quel fil) ──────────────────────────────────────────
    def afficher(self, traces: list) -> bool:
        """Dessine les cadres (remplace ceux déjà affichés). False si la fenêtre n'a pas pu s'ouvrir."""
        if not traces:
            self.effacer()
            return True
        if not self._ouvrir():
            return False
        self._file.put(("afficher", list(traces)))
        self._affiche = True
        return True

    def deplacer(self, traces: list) -> None:
        """Nouvelles places des cadres affichés, sans rejouer l'animation ; liste vide : cachés en attendant."""
        if self._affiche:
            self._file.put(("deplacer", list(traces)))

    def bandeau(self, texte: str | None) -> None:
        """Message en haut de l'écran principal, indépendant des cadres ; None : l'enlève."""
        if texte is None:
            if self._fil is not None and self._fil.is_alive():
                self._file.put(("bandeau", None))
        elif self._ouvrir():
            self._file.put(("bandeau", texte))

    def effacer(self) -> None:
        if self._affiche and self._fil is not None and self._fil.is_alive():
            self._file.put(("effacer", None))
        self._affiche = False

    def actif(self) -> bool:
        return self._affiche and self._ok

    # ── fil tkinter ────────────────────────────────────────────────────────────────────
    def _ouvrir(self) -> bool:
        if self._fil is not None and self._fil.is_alive():
            return self._ok
        self._pret.clear()
        self._ok = False
        self._fil = threading.Thread(target=self._boucle, name="ecran-overlay", daemon=True)
        self._fil.start()
        self._pret.wait(5)
        return self._ok

    def _boucle(self) -> None:
        try:
            import tkinter as tk
            u = ctypes.windll.user32
            u.SetThreadDpiAwarenessContext(ctypes.c_void_p(_DPI_PAR_MONITEUR_V2))
            ox, oy, lg, ht = u.GetSystemMetrics(76), u.GetSystemMetrics(77), u.GetSystemMetrics(78), u.GetSystemMetrics(79)
            racine = tk.Tk()
            racine.withdraw()
            racine.overrideredirect(True)
            racine.attributes("-topmost", True)
            racine.attributes("-transparentcolor", FOND)
            racine.configure(bg=FOND)
            racine.geometry(f"{lg}x{ht}+{ox}+{oy}")   # « +-1920 » : un moniteur à gauche donne une origine négative (« -1920 » seul se lirait depuis le bord droit)
            toile = tk.Canvas(racine, bg=FOND, highlightthickness=0, bd=0)
            toile.pack(fill="both", expand=True)
            racine.update_idletasks()
            _styles_traversants(racine)
        except Exception:  # noqa: BLE001  (tkinter absent, bureau verrouillé…)
            self._ok = False
            self._pret.set()
            return
        self._ok = True
        self._pret.set()
        etat = {"traces": [], "t0": 0.0, "fondu": 0.0, "bandeau": None}
        largeur = u.GetSystemMetrics(0)   # écran principal

        def dessiner(p: float) -> None:
            toile.delete("all")
            for t in etat["traces"]:
                _dessiner_trace(toile, t, p, ox, oy, lg, ht)
            if etat["bandeau"]:
                texte = toile.create_text(largeur // 2 - ox, 40 - oy, text=etat["bandeau"], anchor="n", justify="center", width=760,
                                          fill=couleur("attention"), font=("Consolas", 13, "bold"))
                x0, y0, x1, y1 = toile.bbox(texte)
                fond = toile.create_rectangle(x0 - 18, y0 - 12, x1 + 18, y1 + 12, fill="#06141c", outline=couleur("attention"), width=2)
                toile.tag_lower(fond, texte)

        def cacher() -> None:
            toile.delete("all")
            if not etat["bandeau"]:
                racine.withdraw()

        def pomper() -> None:
            try:
                while True:
                    ordre, donnee = self._file.get_nowait()
                    if ordre == "afficher":
                        etat.update(traces=donnee, t0=time.monotonic(), fondu=0.0)
                        racine.attributes("-alpha", 1.0)
                        racine.deiconify()
                        racine.attributes("-topmost", True)
                    elif ordre == "deplacer":
                        etat.update(traces=donnee, fondu=0.0)
                        if donnee:
                            racine.deiconify()
                        else:
                            cacher()
                    elif ordre == "bandeau":
                        etat["bandeau"] = donnee
                        if donnee:
                            racine.attributes("-alpha", 1.0)
                            racine.deiconify()
                            racine.attributes("-topmost", True)
                        elif not etat["traces"]:
                            cacher()
                    elif ordre == "effacer" and etat["traces"]:
                        etat["fondu"] = time.monotonic()
            except queue.Empty:
                pass
            maintenant = time.monotonic()
            if etat["traces"] and etat["fondu"] and etat["bandeau"]:   # pas de fondu : il emporterait le bandeau
                etat["traces"], etat["fondu"] = [], 0.0
            if etat["traces"] or etat["bandeau"]:
                dessiner(min(1.0, (maintenant - etat["t0"]) / DUREE_TRACE))
                if etat["fondu"]:
                    reste = 1 - (maintenant - etat["fondu"]) / DUREE_FONDU
                    if reste <= 0:
                        etat["traces"], etat["fondu"] = [], 0.0
                        cacher()
                    else:
                        racine.attributes("-alpha", reste)
            racine.after(30, pomper)

        racine.after(30, pomper)
        try:
            racine.mainloop()
        except Exception as _exc_silencieuse:  # noqa: BLE001
            from core.trace_erreurs import noter
            noter("module/ecran_overlay.py:199", _exc_silencieuse)
        self._ok = False


def _styles_traversants(racine) -> None:
    """Clics traversants, jamais le focus, hors barre des tâches (styles étendus de la fenêtre de plus haut niveau)."""
    u = ctypes.windll.user32
    hwnd = u.GetAncestor(racine.winfo_id(), 2) or racine.winfo_id()
    style = u.GetWindowLongW(hwnd, -20)
    u.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20 | 0x08000000 | 0x80)   # LAYERED | TRANSPARENT | NOACTIVATE | TOOLWINDOW


def _melange(hexa: str, part: float) -> str:
    r, g, b = (int(hexa[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (max(2, int(r * part)), max(2, int(g * part)), max(2, int(b * part)))


def _dessiner_trace(toile, t: Trace, p: float, ox: int, oy: int, lg: int, ht: int) -> None:
    e = 1 - (1 - p) ** 3                                   # ralentit en fin de déploiement
    cx, cy = (t.x0 + t.x1) / 2 - ox, (t.y0 + t.y1) / 2 - oy
    demi_l, demi_h = (t.x1 - t.x0) / 2 * e, (t.y1 - t.y0) / 2 * e
    c = couleur(t.type)
    toile.create_rectangle(cx - demi_l - 2, cy - demi_h - 2, cx + demi_l + 2, cy + demi_h + 2, outline=_melange(c, 0.35), width=6)   # halo
    toile.create_rectangle(cx - demi_l, cy - demi_h, cx + demi_l, cy + demi_h, outline=c, width=2)
    if p < 0.7 or not t.legende:
        return
    texte = toile.create_text(0, 0, text=t.legende, anchor="nw", fill=c, font=("Consolas", 14 if t.en_tete else 10, "bold"))
    x0, y0, x1, y1 = toile.bbox(texte)
    w, h = x1 - x0 + 12, y1 - y0 + 6
    x, y = (cx - w / 2, t.y0 - oy + 4) if t.en_tete else place_legende(Trace(int(t.x0 - ox), int(t.y0 - oy), int(t.x1 - ox), int(t.y1 - oy), t.legende, t.type), (w, h), (lg, ht))
    toile.coords(texte, x + 6, y + 3)
    fond = toile.create_rectangle(x, y, x + w, y + h, fill="#06141c", outline=c, width=1)
    toile.tag_lower(fond, texte)


_instance: Overlay | None = None


def get_overlay() -> Overlay:
    global _instance
    if _instance is None:
        _instance = Overlay()
    return _instance
