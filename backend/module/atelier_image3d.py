"""atelier_image3d.py — « scanne cet objet en organique » : UNE photo envoyée à un service externe qui en tire un maillage 3D (formes libres : figurine, plante, visage de jouet…).

Service : Space Hugging Face TripoSR (gratuit, file d'attente, quota par IP), appelé par l'API Gradio. ATTENTION : la photo quitte le PC. Le resolver demande donc
toujours l'accord avant, en nommant le service. Rien n'est envoyé sans ce oui. Le maillage reçu (GLB) est converti en STL par le venv de l'atelier (atelier_convert.py),
puis importé comme n'importe quel STL : tournable, éclatable, coupable, exportable, mais pas paramétrique (pas de cote réglable).
Jamais essayé en vrai : le Space peut changer de nom d'API ou être saturé ; toute erreur se dit clairement (Image3DImpossible)."""
import json

HOTE = "https://stabilityai-triposr.hf.space"
RESOLUTION = 128   # résolution du marching cubes : 128 donne quelques dizaines de milliers de triangles, 256 est trop lourd pour l'atelier


class Image3DImpossible(Exception):
    """Le service est indisponible, saturé ou a changé ; le message se dit tel quel."""


def _appeler(http, nom: str, data: list, timeout: int) -> list:
    """Un appel Gradio : POST /call/<nom> puis lecture du flux jusqu'à « complete »."""
    r = http.post(f"{HOTE}/gradio_api/call/{nom}", json={"data": data}, timeout=30)
    if r.status_code != 200:
        raise Image3DImpossible(f"Le service refuse la demande ({r.status_code}).")
    flux = http.get(f"{HOTE}/gradio_api/call/{nom}/{r.json()['event_id']}", stream=True, timeout=timeout)
    evenement = ""
    for ligne in flux.iter_lines(decode_unicode=True):
        if ligne.startswith("event:"):
            evenement = ligne[6:].strip()
        elif ligne.startswith("data:") and evenement == "complete":
            return json.loads(ligne[5:])
        elif ligne.startswith("data:") and evenement == "error":
            raise Image3DImpossible("Le service a échoué (file saturée ou quota atteint).")
    raise Image3DImpossible("Le service n'a pas répondu.")


def generer(photo: bytes, http=None, timeout: int = 240) -> bytes:
    """Octets d'un GLB modélisé d'après la photo (JPEG ou PNG). `http` : session requests (injectable pour les tests)."""
    if http is None:
        import requests
        http = requests.Session()
    try:
        envoi = http.post(f"{HOTE}/gradio_api/upload", files={"files": ("photo.jpg", photo)}, timeout=60)
        if envoi.status_code != 200:
            raise Image3DImpossible(f"Envoi de la photo refusé ({envoi.status_code}).")
        image = {"path": envoi.json()[0], "meta": {"_type": "gradio.FileData"}}
        propre = _appeler(http, "preprocess", [image, True, 0.85], 120)[0]   # fond retiré, objet recadré
        sortie = _appeler(http, "generate", [propre, RESOLUTION], timeout)
        fichier = next((f for f in sortie if isinstance(f, dict) and str(f.get("path", "")).lower().endswith(".glb")), None)
        if fichier is None or not fichier.get("url"):
            raise Image3DImpossible("Le service n'a pas rendu de modèle.")
        glb = http.get(fichier["url"], timeout=120)
        if glb.status_code != 200 or len(glb.content) < 100:
            raise Image3DImpossible("Le modèle n'a pas pu être récupéré.")
        return glb.content
    except Image3DImpossible:
        raise
    except Exception as e:  # noqa: BLE001  réseau coupé, délai, réponse inattendue : un message dit, jamais un plantage
        raise Image3DImpossible(f"Le service est injoignable ({type(e).__name__}).") from e
