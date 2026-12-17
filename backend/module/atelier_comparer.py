"""atelier_comparer.py — après un scan : le modèle compare les photos de l'objet à des rendus de la pièce générée et la corrige (3 tours au plus).
Chaque correction est une nouvelle version (rien n'est écrasé) ; un tour qui échoue laisse la version courante. Le rendu vient de effets.rendre(stl, n)."""
import asyncio

from module.atelier import _json, modifier
from module.atelier_projets import Projets

TOURS = 3
RENDUS = 3

CONSIGNE_COMPARAISON = """Les premières images sont des PHOTOS d'un objet réel, les dernières des RENDUS du modèle 3D généré (silhouettes de dessus, de face et de côté).
Compare la forme générale et les proportions ; les traits des rendus sont les arêtes de la pièce, les nuances de gris l'orientation des faces. Réponds par un JSON seul : {"conforme": true} si le modèle ressemble assez à l'objet,
sinon {"conforme": false, "corrections": "ce qu'il faut changer, en une ou deux phrases précises (proportions, trous, épaisseurs, pièces manquantes)"}."""


CONSIGNE_FORME = """Les images sont des RENDUS (dessus, face, côté) d'une pièce 3D générée pour une demande. Les traits sont les arêtes de la pièce, les nuances de gris l'orientation des faces.
Juge si la pièce correspond à la demande : forme, proportions, trous, pièces présentes. Réponds par un JSON seul : {"conforme": true} si oui,
sinon {"conforme": false, "corrections": "ce qu'il faut changer, en une ou deux phrases précises"}. Ne signale que ce qui est franchement faux ou absent."""


async def affiner(projet: str, photos: list[bytes], effets, projets: Projets, tours: int = TOURS, demande: str | None = None) -> dict:
    """Rend {"tours": nombre de comparaisons faites, "conforme": le modèle a jugé la pièce conforme}.
    Avec `demande` (et sans photos), le modèle juge les rendus d'après la demande écrite."""
    fait, conforme = 0, False
    for _ in range(tours):
        _, stl = projets.lire(projet)
        try:
            rendus = await asyncio.to_thread(effets.rendre, stl, RENDUS)
        except Exception:  # noqa: BLE001  rendu impossible (venv sans pillow…) : la pièce reste telle quelle
            break
        if not rendus:
            break
        try:   # la pièce existe déjà : une panne ici ne doit pas la faire annoncer comme ratée
            if demande:
                texte = await asyncio.to_thread(effets.modele, CONSIGNE_FORME, f"Demande : {demande}", list(rendus))
            else:
                texte = await asyncio.to_thread(effets.modele, CONSIGNE_COMPARAISON, f"{len(photos)} photos puis {len(rendus)} rendus.", list(photos) + list(rendus))
        except Exception as e:  # noqa: BLE001
            print(f"[ATELIER] Comparaison impossible : {e}")
            break
        fait += 1
        d = _json(texte) or {}
        conforme = d.get("conforme") is True
        corrections = str(d.get("corrections") or "").strip()
        if conforme or not corrections:
            break
        try:
            quoi = (f"Corrige le modèle pour qu'il corresponde à la demande « {demande} » : {corrections}" if demande else
                    f"Corrige le modèle pour qu'il ressemble davantage à l'objet photographié, sans changer l'échelle ni les cotes connues : {corrections}")
            r = await modifier(projet, quoi, effets, projets, images=photos)
        except Exception as e:  # noqa: BLE001
            print(f"[ATELIER] Correction impossible : {e}")
            break
        if not r["ok"]:
            break
    return {"tours": fait, "conforme": conforme}
