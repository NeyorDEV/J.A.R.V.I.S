"""agent_boucle.py — Briques communes aux trois agents à outils Gemini (agent_web, agent_pc, studio).

Les agents gardent chacun leur boucle, leurs outils et leurs règles ; ce module ne porte que ce qui était recopié trois fois :
la conversation envoyée au modèle, le décompte des jetons, la lecture des appels d'outils, l'appel avec repli de modèle et le résumé final.
"""
import asyncio
from datetime import datetime

VUES_COMPLETES = 2   # seules les 2 dernières vues restent entières dans la conversation (les anciennes sont résumées par une ligne)


def contenus_tours(libelle: str, demande: str, tours: list, image: bytes | None = None) -> list:
    """Conversation à envoyer : la date et la demande, puis chaque tour (réponse du modèle + résultats des outils).
    `libelle` : « Tâche » ou « Demande » (texte de l'en-tête) ; `image` : capture (JPEG) ou (octets, type MIME), jointe au dernier tour seulement."""
    from google.genai import types
    debut = f"Nous sommes le {datetime.now().strftime('%A %d/%m/%Y')}, il est {datetime.now().strftime('%H:%M')}.\n{libelle} de l'utilisateur : {demande}"
    contenus = [types.Content(role="user", parts=[types.Part(text=debut)])]
    for k, (reponse_modele, resultats) in enumerate(tours):
        contenus.append(reponse_modele)
        recent = k >= len(tours) - VUES_COMPLETES
        parts = [types.Part.from_function_response(name=n, response={"resultat": r, "vue": v if recent else "(vue supprimée : trop ancienne)"}) for n, r, v in resultats]
        if image and k == len(tours) - 1:   # la capture ne concerne que la dernière vue
            data, mime = image if isinstance(image, tuple) else (image, "image/jpeg")
            parts.append(types.Part.from_bytes(data=data, mime_type=mime))
        contenus.append(types.Content(role="user", parts=parts))
    return contenus


def jetons_de(reponse) -> int:
    """Jetons d'entrée comptés par le modèle pour cette réponse (0 si l'information manque)."""
    try:
        return int(getattr(reponse.usage_metadata, "prompt_token_count", 0) or 0)
    except (TypeError, ValueError):
        return 0


def appels_de(contenu) -> list:
    """Appels d'outils demandés dans le contenu d'une réponse du modèle."""
    return [p.function_call for p in (contenu.parts or []) if getattr(p, "function_call", None)]


async def appeler(client, modeles: list, contenus: list, config, delai: float = 90):
    """Essaie chaque modèle dans l'ordre ; relève la dernière erreur si tous échouent."""
    derniere = None
    for modele in modeles:
        try:
            return await asyncio.wait_for(client.aio.models.generate_content(model=modele, contents=contenus, config=config), delai)
        except Exception as e:  # noqa: BLE001
            derniere = e
    raise derniere or RuntimeError("aucun modèle disponible")


async def resumer(client, modeles: list, contenus: list, config, delai: float = 60) -> str:
    """Dernier appel sans outil : le texte du premier modèle qui répond, « » si aucun n'y parvient."""
    for modele in modeles:
        try:
            r = await asyncio.wait_for(client.aio.models.generate_content(model=modele, contents=contenus, config=config), delai)
            if (r.text or "").strip():
                return r.text.strip()
        except Exception:  # noqa: BLE001
            continue
    return ""


async def autorisation(confirmer, sur_attente, phrase: str) -> bool:
    """Pose la question OUI / NON à l'utilisateur ; `sur_attente(True, phrase)` puis `(False, "")` préviennent le HUD.
    Un délai ou une erreur d'affichage vaut refus."""
    if sur_attente:
        sur_attente(True, phrase)
    try:
        return bool(await confirmer(phrase))
    except Exception:  # noqa: BLE001
        return False
    finally:
        if sur_attente:
            sur_attente(False, "")
