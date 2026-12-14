"""ecran_session.py — Cadres affichés par « regarde mon écran » : qui les montre, qui les surveille, qui les efface (module/ecran_annote.py : règles, ecran_overlay.py : fenêtre).

Une session = un jeu de cadres posés sur la fenêtre active. Toutes les 0,4 s, `verifier` retrouve ce que chaque cadre entourait (module/ecran_suivi.py) et le suit :
défilement, fenêtre déplacée. Un contenu qui n'est plus visible cache son cadre, qui revient avec lui. Autre titre, 90 s ou erreur : tout s'efface.
Page arrêtée sur du contenu jamais analysé : `relire` (injecté) y cherche de nouveaux cadres, RELECTURES fois au plus.
Les effets (overlay, fenêtre active, capture) sont injectés : les tests utilisent tests/ecran_faux.py, jamais le vrai PC.
"""
import asyncio
import time
from dataclasses import replace

from module import ecran_annote as A
from module import ecran_suivi
from module.ecran_overlay import Trace

INTERVALLE = 0.4   # s entre deux vérifications
IMMOBILE = 2       # tours sans changement avant de relire (environ 1 s)
RELECTURES = 5     # envois supplémentaires au plus par demande
MAX_SUIVIS = 20    # cadres gardés : au-delà, les plus anciens partent


def _recouvrement(a, b) -> float:
    commun = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return commun / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - commun)


class SessionCadres:
    def __init__(self, overlay, fenetre_active, miniature, maintenant=time.monotonic, zone_de=None):
        """overlay : afficher(traces) / effacer() ; fenetre_active() -> (rect, titre, est_jarvis) ; miniature(rect, est_jarvis) -> image PIL ; maintenant() -> secondes ; zone_de(rect, est_jarvis) -> zone écran."""
        self._overlay, self._fenetre_active, self._miniature, self._maintenant = overlay, fenetre_active, miniature, maintenant
        self._zone_de = zone_de
        self._etat: A.EtatCadres | None = None
        self._zone = None
        self._cible = self._relire = self._relecture = None
        self._tache: asyncio.Task | None = None

    def actif(self) -> bool:
        return self._etat is not None

    def hwnd(self):
        return getattr(self._cible, "hwnd", None)

    def _traces(self, cadres) -> list:
        return [Trace(*A.vers_ecran(c, self._zone), c.legende, c.type) for c in cadres]

    def demarrer(self, titre: str, rect, zone: tuple, cadres: list, image, cible=None, relire=None) -> bool:
        """Affiche les cadres (remplace ceux d'avant). False si la fenêtre transparente n'a pas pu s'ouvrir : on parle seulement."""
        self.effacer()
        self._zone = zone
        self._cible = cible   # ce qu'on a capturé : observer(), capturer(rect, est_jarvis) -> image ou None (cadres fixes), visible(x, y)
        traces = self._traces(cadres)
        self._a_relire = None
        if not self._overlay.afficher(traces):
            return False
        self._etat = A.EtatCadres(debut=self._maintenant(), titre=titre, rect=rect, cadres=list(cadres))
        self._affiches, self._rect = traces, rect
        self._refs = [image] * len(cadres)   # image dans laquelle chaque cadre a été trouvé
        self._relire, self._vues, self._avant, self._calme = relire, [image], image, 0
        self._positions = [c.boite for c in cadres]   # dernière position connue de chaque cadre
        return True

    def effacer(self) -> None:
        if self._etat is not None:
            self._overlay.effacer()
        self._etat = None
        relecture, self._relecture = self._relecture, None
        if relecture is not None:
            relecture.cancel()
        tache, self._tache = self._tache, None
        try:
            if tache is not None and tache is not asyncio.current_task():
                tache.cancel()
        except RuntimeError:
            pass

    async def verifier(self) -> None:
        """Un tour de surveillance. Toute erreur efface les cadres."""
        if self._etat is None:
            return
        try:
            rect, titre, est_jarvis = await asyncio.to_thread(self._cible.observer if self._cible else self._fenetre_active)
            etat, maintenant = self._etat, self._maintenant()
            if etat is None:
                return
            if A.doit_disparaitre(etat, maintenant, titre):
                print(f"[ECRAN] Cadres effacés ({'autre page ou fenêtre réduite' if titre != etat.titre else 'délai écoulé'})")
                self.effacer()
                return
            if rect != self._rect and self._zone_de:   # fenêtre déplacée ou redimensionnée
                self._zone = await asyncio.to_thread(self._zone_de, rect, est_jarvis)
                self._rect = rect
            visibles = A.cadres_visibles(etat, maintenant)
            trouves = await asyncio.to_thread(self._suivre, visibles, rect, est_jarvis)
            if self._etat is not etat:   # effacés ou remplacés pendant la recherche
                return
            if self._relire and self._a_relire is not None:
                self._relecture = asyncio.get_running_loop().create_task(self._ajouter(etat, self._a_relire))
                self._a_relire = None
            traces = self._traces(trouves)
            if traces != self._affiches:
                if len(traces) != len(self._affiches):
                    print(f"[ECRAN] {len(traces)} cadre(s) visible(s) sur {len(visibles)} (contenu retrouvé à l'image)")
                self._affiches = traces
                self._overlay.deplacer(traces)
        except Exception as e:  # noqa: BLE001
            print(f"[ECRAN] Suivi impossible, cadres effacés ({type(e).__name__})")
            self.effacer()

    def _suivre(self, visibles, rect, est_jarvis) -> list:
        """Les cadres dont le contenu est retrouvé, à leur place actuelle."""
        etat, refs, positions = self._etat, self._refs, self._positions
        cible = self._cible
        image = cible.capturer(rect, est_jarvis) if cible else self._miniature(rect, est_jarvis)
        if image is None:   # écran entier : pas de suivi, les cadres restent où ils sont
            return [replace(c, boite=positions[i]) for i, c in enumerate(etat.cadres) if c in visibles]
        if self._relire:
            self._voir(image, rect)
        trouves = []
        for i, cadre in enumerate(etat.cadres):
            if cadre in visibles:
                boite = ecran_suivi.retrouver(refs[i], image, cadre.boite, positions[i])
                if boite is not None:
                    positions[i] = boite
                    place = replace(cadre, boite=boite)
                    x0, y0, x1, y1 = A.vers_ecran(place, self._zone)
                    if cible is None or cible.visible((x0 + x1) // 2, (y0 + y1) // 2):   # recouvert par une autre fenêtre : caché
                        trouves.append(place)
        return trouves

    def _voir(self, image, rect) -> None:
        """Note si la page est arrêtée sur du contenu jamais analysé : `verifier` lancera alors la relecture."""
        self._calme = self._calme + 1 if ecran_suivi.immobile(self._avant, image) else 0
        self._avant, self._a_relire = image, None
        if (self._calme == IMMOBILE and len(self._vues) <= RELECTURES and (self._relecture is None or self._relecture.done())
                and self._cible.visible((rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2)
                and ecran_suivi.part_nouvelle(self._vues, image) >= ecran_suivi.NOUVEAU):
            self._vues.append(image)
            self._a_relire = image

    async def _ajouter(self, etat, image) -> None:
        try:
            cadres = await self._relire(image)
        except Exception as e:  # noqa: BLE001
            print(f"[ECRAN] Relecture impossible ({type(e).__name__})")
            return
        if self._etat is not etat:
            return
        affiches = [self._positions[i] for i, c in enumerate(etat.cadres)
                    if ecran_suivi.retrouver(self._refs[i], image, c.boite, self._positions[i]) is not None]
        ajoutes = 0
        for cadre in cadres:
            if any(_recouvrement(cadre.boite, boite) > 0.5 for boite in affiches):
                continue
            affiches.append(cadre.boite)
            etat.cadres.append(replace(cadre, garder="discussion"))   # « court » compte depuis la demande : il serait déjà expiré
            self._refs.append(image)
            self._positions.append(cadre.boite)
            ajoutes += 1
        for liste in (etat.cadres, self._refs, self._positions):
            del liste[:-MAX_SUIVIS]
        print(f"[ECRAN] Nouveau contenu relu : {ajoutes} cadre(s) ajouté(s)")

    async def surveiller(self) -> None:
        while self._etat is not None:
            await asyncio.sleep(INTERVALLE)
            await self.verifier()

    def lancer_surveillance(self) -> None:
        """Démarre la boucle de surveillance dans la boucle asyncio courante (référence gardée : une tâche sans référence peut être ramassée)."""
        if self._etat is not None and self._tache is None:
            self._tache = asyncio.get_running_loop().create_task(self.surveiller())


_session: SessionCadres | None = None


def session() -> SessionCadres:
    """Session partagée, créée à la première utilisation avec le vrai overlay et la vraie fenêtre active."""
    global _session
    if _session is None:
        from module import ecran_contexte as ec
        from module.ecran_overlay import get_overlay
        _session = SessionCadres(get_overlay(), ec._fenetre_active, lambda rect, est_jarvis: ec._capturer(rect, est_jarvis), zone_de=ec._zone)
    return _session


def fenetre_encadree():
    """Fenêtre qui porte les cadres affichés en ce moment, ou None."""
    s = _session
    return s.hwnd() if s is not None and s.actif() else None


def commande_locale() -> None:
    """Une commande locale (autre action que « regarde mon écran ») vient d'être résolue : les cadres n'ont plus lieu d'être. Jamais d'exception."""
    try:
        if _session is not None and _session.actif():
            _session.effacer()
    except Exception as _exc_silencieuse:  # noqa: BLE001
        from core.trace_erreurs import noter
        noter("module/ecran_session.py:198", _exc_silencieuse)
