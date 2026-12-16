"""agent_boucle.py — Briques communes aux trois agents à outils Gemini (agent_web, agent_pc, studio).

Les agents gardent chacun leur boucle, leurs outils et leurs règles ; ce module ne porte que ce qui était recopié trois fois :
la conversation envoyée au modèle, le décompte des jetons, la lecture des appels d'outils, l'appel avec repli de modèle et le résumé final.
"""
import asyncio
import json
from datetime import datetime

from core.masquage import masquer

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
        parts = [types.Part.from_function_response(name=n, response={"resultat": masquer(r), "vue": masquer(v) if recent else "(vue supprimée : trop ancienne)"}) for n, r, v in resultats]
        if image and k == len(tours) - 1:   # la capture ne concerne que la dernière vue
            data, mime = image if isinstance(image, tuple) else (image, "image/jpeg")
            parts.append(types.Part.from_bytes(data=data, mime_type=mime))
        contenus.append(types.Content(role="user", parts=parts))
    return contenus


def modeles_pour(usage: str, defaut: list) -> list:
    """`modeles_usage` de jarvis_config.json ({"agent_pc": "…"}) passe en tête ; les autres restent en secours."""
    from core import reglages
    choisi = reglages.lire().get("modeles_usage", {}).get(usage)
    return [choisi, *(m for m in defaut if m != choisi)] if choisi else defaut


class GardeBoucle:
    """Refuse de rejouer un appel qui tourne en rond : deux fois le même appel avec le même résultat et la même vue,
    ou un va-et-vient A-B-A-B. Un résultat ou une vue qui change (défilement, attente) est un progrès."""

    def __init__(self):
        self._faits: list = []

    @staticmethod
    def _cle(nom, args) -> str:
        return nom + json.dumps(args, sort_keys=True, default=str)

    def noter(self, nom, args, resultat: str, vue: str) -> None:
        self._faits = (self._faits + [(self._cle(nom, args), resultat, vue)])[-4:]

    def refus(self, nom, args) -> str | None:
        cle, f = self._cle(nom, args), self._faits
        meme = len(f) >= 2 and f[-1] == f[-2] and f[-1][0] == cle
        va_et_vient = len(f) == 4 and f[0] == f[2] and f[1] == f[3] and f[0][0] == cle != f[1][0]
        if meme or va_et_vient:
            return "Refusé : tu répètes le même appel sans que rien ne change. Essaie une autre méthode, ou appelle terminer en disant ce qui bloque."
        return None


def jetons_de(reponse) -> int:
    """Jetons d'entrée comptés par le modèle pour cette réponse (0 si l'information manque)."""
    try:
        return int(getattr(reponse.usage_metadata, "prompt_token_count", 0) or 0)
    except (TypeError, ValueError):
        return 0


def appels_de(contenu) -> list:
    """Appels d'outils demandés dans le contenu d'une réponse du modèle."""
    return [p.function_call for p in (contenu.parts or []) if getattr(p, "function_call", None)]


ATTENTES_QUOTA = (20, 40, 60)   # secondes avant de réessayer quand tous les modèles sont en quota : la tâche attend au lieu d'échouer


async def appeler(client, modeles: list, contenus: list, config, delai: float = 90):
    """Essaie chaque modèle dans l'ordre ; si tous sont en quota, patiente et recommence ; relève la dernière erreur sinon."""
    derniere = None
    for attente in (*ATTENTES_QUOTA, None):
        for modele in modeles:
            try:
                return await asyncio.wait_for(client.aio.models.generate_content(model=modele, contents=contenus, config=config), delai)
            except Exception as e:  # noqa: BLE001
                derniere = e
        if attente is None or not any(m in str(derniere) for m in ("429", "RESOURCE_EXHAUSTED")):
            break
        print(f"[AGENT] Quota atteint : nouvel essai dans {attente} s.")
        await asyncio.sleep(attente)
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
