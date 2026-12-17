"""atelier_ws.py — messages du HUD vers l'atelier 3D : atelier_regler / atelier_version / atelier_export / atelier_stop.
Effets et projets sont injectables (tests) ; sans eux : vrais effets et vrai dossier data/atelier."""
import asyncio
from pathlib import Path

from module import atelier
from module.atelier_projets import Projets


def _cote(v) -> float | None:
    try:
        return float(v) if not isinstance(v, bool) else None
    except (TypeError, ValueError):
        return None


_verrous: dict = {}   # boucle asyncio -> verrou : deux curseurs lâchés coup sur coup ne s'écrasent pas


async def gerer(data: dict, effets=None, projets: Projets | None = None, dossier_export: Path | None = None) -> None:
    kind = data.get("type")
    if kind == "atelier_stop":
        atelier.arreter()
        return
    projet = data.get("projet")
    if not isinstance(projet, str):
        return
    from module import atelier_effets as ef
    projets = projets or Projets(ef.racine())
    if effets is None:   # les vrais effets ont besoin du python du venv ; sans lui, rien à régler
        from module import atelier_env
        py = await asyncio.to_thread(atelier_env.python_atelier, ef.racine())
        effets = ef.EffetsReels(py or "")
    try:
        projets.lire(projet)   # nom invalide ou projet inconnu : ValueError -> ignoré
    except ValueError:
        return
    if kind == "atelier_regler":
        brut = data.get("valeurs")
        valeurs = {str(k): c for k, v in brut.items() if (c := _cote(v)) is not None} if isinstance(brut, dict) else {}
        if not valeurs or len(valeurs) != len(brut):
            return
        if atelier.atelier_actif():
            effets.parler("L'atelier travaille déjà : réglage ignoré.")
            return
        async with _verrous.setdefault(asyncio.get_running_loop(), asyncio.Lock()):
            r = await asyncio.to_thread(atelier.regler, projet, valeurs, effets, projets)
        if r["ok"]:
            effets.diffuser(atelier.etat_atelier(projet, projets))
        else:
            effets.parler(r["message"])
            effets.diffuser(atelier.etat_atelier(projet, projets))   # le HUD remet les curseurs à la version courante
    elif kind == "atelier_ouvrir":
        effets.diffuser({**atelier.etat_atelier(projet, projets), "plein_ecran": True})
    elif kind == "atelier_version":
        try:
            projets.revenir(projet, int(data.get("n")))
        except (TypeError, ValueError):
            return
        effets.diffuser(atelier.etat_atelier(projet, projets))
    elif kind == "atelier_export":
        if dossier_export is None:
            from core.dossiers import dossier_connu
            dossier_export = Path(dossier_connu("téléchargements"))
        n = (projets.versions(projet) or [{"n": 1}])[-1]["n"]
        try:
            chemin = projets.exporter(projet, n, dossier_export, "3mf" if data.get("format") == "3mf" else "stl")
        except (OSError, ValueError) as e:
            effets.parler(f"L'export a échoué ({type(e).__name__}).")
            return
        effets.parler(f"Exporté : {chemin.name}, dans vos Téléchargements.")
