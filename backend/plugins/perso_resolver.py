"""perso_resolver.py — « j'ai quel âge ? », « regarde-moi », « active la scène cinéma » : trois demandes que le routeur d'intentions
rangeait au hasard (l'explorateur de fichiers, le widget météo, la télé) faute de commande à elles.
- âge : la ligne « Age : N ans » de createur_infos (jarvis_config.json, recalculée chaque jour depuis la date de naissance), pour le créateur seulement ;
- « regarde-moi » : la webcam et Gemini (module/vision_module.vision_camera) ;
- scène domotique : l'ordre part à Home Assistant (core/ha_mcp_client), jamais à la télé.
"""
import builtins
import re
import unicodedata

from core.interlocuteur import nom_virgule

_AGE = re.compile(r"^(?:jarvis )?(?:j ai quel age|quel age ai je|quel age j ai|quel est mon age|c est quoi mon age|tu connais mon age|quel age ai-je)$")
_CAMERA = re.compile(r"^(?:jarvis )?(?:regarde moi|vois moi|filme moi|prends moi en photo|dis moi ce que tu vois de moi)(?: avec la camera| avec la webcam)?$")
_SCENE = re.compile(r"^(?:jarvis )?(?:active|lance|mets|applique|declenche|allume)\s+(?:la |l )?scene\s+(?P<nom>[a-z0-9 ]{2,30})$")


def _norm(texte: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", texte.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[-',]", " ", t)).strip(" .!?;:")


def _age_du_createur():
    from core.interlocuteur import infos_createur
    for ligne in infos_createur():
        m = re.match(r"(?i)^[aâ]ge\s*:\s*(\d{1,3})\b", ligne)
        if m:
            return int(m.group(1))
    return None


async def resoudre_perso(cmd: str):
    t = _norm(cmd)
    if _AGE.match(t):
        from core import shared
        from core.interlocuteur import CREATEUR
        nv = nom_virgule()
        if str(getattr(shared, "ACTIVE_SPEAKER", "guest")).lower() != CREATEUR.lower():
            return f"Je ne connais pas votre âge{nv}."
        age = _age_du_createur()
        if age is None:
            return (f"Je ne connais pas votre âge{nv}. Ajoutez « Date de naissance : 23 avril 2007 » à createur_infos dans jarvis_config.json, "
                    "et je le calculerai chaque jour.")
        return f"Vous avez {age} ans{nv}."
    if _CAMERA.match(t):
        from module.vision_module import vision_camera
        return await vision_camera(cmd)
    m = _SCENE.match(t)
    if m:
        from core.ha_mcp_client import executer_action_ha
        return await executer_action_ha(f"active la scène {m.group('nom').strip()}")
    return None


builtins.resoudre_perso = resoudre_perso
