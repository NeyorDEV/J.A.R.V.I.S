"""atelier_scan.py — « scanne cet objet » : JARVIS prend lui-même 4 à 6 photos de l'objet montré à la webcam.
Image nette (variance du Laplacien) et immobile (écart avec l'image précédente), sous un angle nouveau (écart avec la dernière photo).
La caméra n'est ouverte que pendant le scan et toujours relâchée. Les tests passent une fausse webcam (aucune vraie caméra)."""
import asyncio
import time

import numpy as np

VUES_MIN, VUES_MAX = 4, 6
NETTETE_MIN = 60.0     # variance du Laplacien en dessous de laquelle l'image est floue (à mesurer sur la vraie webcam)
SEUIL_STABLE = 6.0     # écart moyen (0-255) entre deux images : en dessous, l'objet ne bouge plus
SEUIL_NOUVELLE = 12.0  # écart moyen avec la dernière photo : au-dessus, c'est un autre angle
RAPPEL_S = 15.0


class ScanImpossible(Exception):
    """Le scan ne peut pas se faire (caméra absente, flux coupé, délai) ; le message est dit à l'utilisateur."""


def _gris(img: np.ndarray) -> np.ndarray:
    return img.astype(np.float32).mean(axis=2) if img.ndim == 3 else img.astype(np.float32)


def nettete(img: np.ndarray) -> float:
    g = _gris(img)
    lap = 4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(lap.var())


def _ecart(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(_gris(a) - _gris(b)).mean()) if a.shape == b.shape else 255.0


def stable(a: np.ndarray, b: np.ndarray, seuil: float = SEUIL_STABLE) -> bool:
    return _ecart(a, b) < seuil


def vue_nouvelle(a: np.ndarray, b: np.ndarray, seuil: float = SEUIL_NOUVELLE) -> bool:
    return _ecart(a, b) > seuil


def en_jpeg(img: np.ndarray) -> bytes:
    import cv2
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise ScanImpossible("Je n'arrive pas à enregistrer la photo.")
    return bytes(buf)


class WebcamCV:
    """Vraie webcam (OpenCV, comme module/vision_module.py : index 0 puis 1, DirectShow)."""
    def __init__(self):
        self.cap = None

    def ouvrir(self) -> bool:
        try:
            import cv2
        except ImportError:
            raise ScanImpossible("Le scan demande OpenCV, qui n'est pas installé.")
        for idx in (0, 1):
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                self.cap = cap
                return True
            cap.release()
        return False

    def lire(self):
        ok, img = self.cap.read()
        return img if ok else None

    def fermer(self) -> None:
        if self.cap is not None:
            self.cap.release()
            self.cap = None


async def demander_echelle(effets) -> str:
    """L'échelle ne se devine pas sur une photo : on demande une cote réelle (« "" » = estimation, annoncée ensuite)."""
    q = "Donnez-moi une dimension réelle de l'objet, en millimètres, ou posez à côté un objet connu. Sinon je l'estimerai."
    return (await effets.demander(q) or "").strip()


async def scanner(cam, effets, vues: int = 5, delai_s: int = 120, encoder=en_jpeg, horloge=time.monotonic, dormir=asyncio.sleep, une_photo: bool = False) -> list[bytes]:
    """4 à 6 photos nettes, immobiles et d'angles différents. Au délai : celles déjà prises si 4 au moins, sinon ScanImpossible. `une_photo` : une seule (modèle organique)."""
    vues = 1 if une_photo else max(VUES_MIN, min(VUES_MAX, vues))
    minimum = 1 if une_photo else VUES_MIN
    if not cam.ouvrir():
        raise ScanImpossible("Je n'arrive pas à ouvrir la caméra : une autre application l'utilise peut-être.")
    effets.diffuser({"camera": True})
    photos: list[bytes] = []
    try:
        fin = horloge() + delai_s
        precedente = derniere_photo = None
        absentes, dernier_rappel = 0, horloge()
        effets.parler("Montrez-moi l'objet, bien en face, et tenez-le immobile.")
        while len(photos) < vues:
            if horloge() > fin:
                if len(photos) >= minimum:
                    break
                raise ScanImpossible("Délai écoulé : je n'ai pas pu prendre assez de photos nettes.")
            img = await asyncio.to_thread(cam.lire)
            if img is None:
                absentes += 1
                if absentes >= 5:
                    raise ScanImpossible("La caméra ne donne plus d'image.")
                await dormir(0.1)
                continue
            absentes = 0
            if (nettete(img) >= NETTETE_MIN and precedente is not None and stable(precedente, img)
                    and (derniere_photo is None or vue_nouvelle(derniere_photo, img))):
                photos.append(encoder(img))
                derniere_photo, dernier_rappel = img, horloge()
                if len(photos) < vues:
                    effets.parler(f"Photo {len(photos)} sur {vues}. Tournez l'objet d'environ 90 degrés.")
            elif photos and horloge() - dernier_rappel > RAPPEL_S:
                dernier_rappel = horloge()
                effets.parler("Je n'ai pas de nouvel angle : tournez l'objet et tenez-le immobile.")
            precedente = img
            await dormir(0.1)
        return photos
    finally:
        cam.fermer()
        effets.diffuser({"camera": False})
