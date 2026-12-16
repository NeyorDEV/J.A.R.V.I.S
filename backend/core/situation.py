"""Point de situation : ce que JARVIS fait ou affiche en ce moment, ajouté au prompt (« qu'est-ce que tu montres ? »)."""
import sys


def decrire() -> str:
    lignes = []
    for nom, lire in (
        ("module.agent_pc", lambda m: m.agent_actif() and f"L'agent PC travaille ({m.etat()})."),
        ("module.agent_web", lambda m: m.etat() and f"L'agent web travaille ({m.etat()})."),
        ("module.studio", lambda m: m.studio_actif() and "Le studio de création travaille."),
        ("module.video", lambda m: m.occupe() and "Une vidéo est en cours de génération."),
        ("core.annulation", lambda m: m.disponible() and "Une action récente peut être annulée (« annule »)."),
    ):
        module = sys.modules.get(nom)   # jamais d'import pour regarder : un module pas chargé ne fait rien
        if module is None:
            continue
        try:
            if ligne := lire(module):
                lignes.append(ligne)
        except Exception as e:  # noqa: BLE001
            from core.trace_erreurs import noter
            noter(f"core/situation.py:{nom}", e)
    return ("\n\nSITUATION EN COURS : " + " ".join(lignes)) if lignes else ""
