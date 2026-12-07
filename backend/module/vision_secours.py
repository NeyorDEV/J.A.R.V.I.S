"""Analyse d'image par Groq (Qwen) quand Gemini ne répond pas : « regarde mon écran ».

Le modèle ne place juste ses cadres que sur une image carrée : on complète l'image en noir, puis on ramène les cadres (0-1000) à l'image d'origine."""
import asyncio
import base64
import io
import json
import re

from core import shared

MODELE = "qwen/qwen3.8-27b"


def recadrer(brut: str, largeur: int, hauteur: int) -> str:
    """Boîtes [y0, x0, y1, x1] du carré rapportées à l'image largeur x hauteur ; un texte sans JSON reste tel quel."""
    bloc = re.search(r"\{.*\}", brut, re.S)
    try:
        donnees = json.loads(bloc.group(0))
        cote = max(largeur, hauteur)
        ky, kx = cote / hauteur, cote / largeur
        for cadre in donnees["cadres"]:
            cadre["boite"] = [min(1000, round(v * k)) for v, k in zip(cadre["boite"], (ky, kx, ky, kx))]
        return json.dumps(donnees, ensure_ascii=False)
    except Exception:
        return brut


async def analyser(texte_prompt: str, image) -> str | None:
    client = shared.groq_client
    if not client:
        return None
    from PIL import Image
    cote = max(image.width, image.height)
    carre = Image.new("RGB", (cote, cote))
    carre.paste(image, (0, 0))
    carre.thumbnail((1600, 1600))
    tampon = io.BytesIO()
    carre.save(tampon, "JPEG", quality=85)
    url = "data:image/jpeg;base64," + base64.b64encode(tampon.getvalue()).decode()
    try:
        r = await asyncio.wait_for(asyncio.to_thread(client.chat.completions.create, model=MODELE, messages=[
            {"role": "user", "content": [{"type": "text", "text": texte_prompt}, {"type": "image_url", "image_url": {"url": url}}]}]), 30)
        brut = re.sub(r"<think>.*?</think>", "", r.choices[0].message.content or "", flags=re.S).strip()
    except Exception as e:
        print(f"[ECRAN] Secours Groq impossible ({type(e).__name__})")
        return None
    print("[ECRAN] Analyse faite par Groq (secours)")
    return recadrer(brut, image.width, image.height) or None
