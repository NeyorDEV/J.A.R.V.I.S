"""Raccourcis clavier globaux (hors de la fenêtre) : arrêt d'urgence et touche « maintenir pour parler ».

Sondage de GetAsyncKeyState : aucun crochet clavier, aucune dépendance, aucune frappe enregistrée.
Réglages `raccourci_arret` (défaut Ctrl+Alt+Fin) et `touche_parole` (vide = désactivée) de jarvis_config.json.
"""
import ctypes
import threading
import time

_TOUCHES = {"ctrl": 0x11, "alt": 0x12, "maj": 0x10, "shift": 0x10, "win": 0x5B, "fin": 0x23, "end": 0x23, "pause": 0x13,
            "echap": 0x1B, "espace": 0x20, "inser": 0x2D, "arretdefil": 0x91,
            **{f"f{i}": 0x6F + i for i in range(1, 25)}}


def analyser(texte: str) -> tuple:
    """« Ctrl+Alt+Fin » -> codes virtuels ; () si vide ou touche inconnue."""
    codes = [_TOUCHES.get(t.strip().lower()) for t in (texte or "").split("+")]
    return tuple(codes) if texte and all(codes) else ()


def touche_enfoncee(vk: int) -> bool:
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


class Surveillance:
    def __init__(self, enfoncee=touche_enfoncee):
        self._enfoncee, self._liens = enfoncee, []

    def ajouter(self, combinaison: str, appui, relache=None) -> bool:
        codes = analyser(combinaison)
        if codes:
            self._liens.append([codes, appui, relache, False])
        return bool(codes)

    def tour(self) -> None:
        for lien in self._liens:
            codes, appui, relache, actif = lien
            maintenant = all([self._enfoncee(vk) for vk in codes])
            if maintenant != actif:
                lien[3] = maintenant
                action = appui if maintenant else relache
                if action:
                    action()

    def demarrer(self, pause: float = 0.03) -> None:
        def boucle():
            while True:
                try:
                    self.tour()
                except Exception as e:  # noqa: BLE001 — le raccourci d'arrêt doit survivre à une action en échec
                    from core.trace_erreurs import noter
                    noter("core/raccourcis.py", e)
                time.sleep(pause)
        if self._liens:
            threading.Thread(target=boucle, daemon=True, name="raccourcis").start()


_APRES_S = 8.0   # la transcription arrive après le relâchement
_tenue = False
_relachee = float("-inf")


def _touche(enfoncee: bool) -> None:
    global _tenue, _relachee
    _tenue = enfoncee
    if not enfoncee:
        _relachee = time.monotonic()


def parole_forcee() -> bool:
    """La touche « maintenir pour parler » est (ou vient d'être) tenue : la phrase s'adresse à JARVIS sans son nom."""
    return _tenue or time.monotonic() - _relachee <= _APRES_S


def installer(config: dict) -> Surveillance:
    from core.arret import arreter_tout
    s = Surveillance()
    s.ajouter(config.get("raccourci_arret", "ctrl+alt+fin"), lambda: arreter_tout("raccourci clavier d'urgence"))
    def appui():
        from core.arret import couper_parole
        couper_parole()
        _touche(True)
    s.ajouter(config.get("touche_parole", ""), appui, lambda: _touche(False))
    s.demarrer()
    return s
