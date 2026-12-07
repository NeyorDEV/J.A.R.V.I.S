"""agent_pc_repere.py — Pendant que l'agent PC agit : un cadre autour de la fenêtre pilotée et un carré sur l'élément visé, dessinés sur l'écran
(la fenêtre transparente de « regarde mon écran », module/ecran_overlay.py). Le HUD a ses propres repères, invisibles quand une autre fenêtre est devant."""
from module.ecran_overlay import Trace, get_overlay

MARGE = 10   # une fenêtre agrandie déborde de l'écran : le cadre rentre dedans
CIBLE = 18


def traces(etat: dict) -> list:
    """Ce qu'il faut dessiner pour cet état du panneau de l'agent ([] : plus rien)."""
    f = etat.get("fenetre")
    if not etat.get("actif") or not f:
        return []
    legende = "" if etat.get("attente") else "JARVIS agit ici"   # en attente : le bandeau de la question occupe le haut
    sortie = [Trace(f["x"] + MARGE, f["y"] + MARGE, f["x"] + f["l"] - MARGE, f["y"] + f["h"] - MARGE, legende, "attention", en_tete=True)]
    r, c = etat.get("cible"), etat.get("curseur")
    if r and r["l"] > 0 and r["h"] > 0:   # tout l'élément visé ; à défaut un carré sur le point
        sortie.append(Trace(r["x"] - 4, r["y"] - 4, r["x"] + r["l"] + 4, r["y"] + r["h"] + 4, "ici", "info"))
    elif c:
        sortie.append(Trace(c["x"] - CIBLE, c["y"] - CIBLE, c["x"] + CIBLE, c["y"] + CIBLE, "ici", "info"))
    return sortie


def montrer(etat: dict, overlay=None) -> None:
    overlay = overlay or get_overlay()
    t = traces(etat)
    if not t:
        overlay.effacer()
    elif overlay.actif():
        overlay.deplacer(t)
    else:
        overlay.afficher(t)
