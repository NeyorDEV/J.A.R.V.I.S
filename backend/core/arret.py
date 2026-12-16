"""Arrêt de tout ce qui agit : parole, agents, atelier. Bouton Stop du HUD et raccourci clavier global."""
import importlib

from core.trace_erreurs import noter

AGENTS = ("module.agent_web", "module.agent_pc", "module.studio", "module.atelier")


def couper_parole() -> None:
    import core.shared as shared
    from core import speech
    from core.web_bridge import set_stop_parler
    shared.STOP_PARLER = True
    set_stop_parler(True)
    speech.vider_files()


def arreter_tout(source: str) -> None:
    print(f"[ARRÊT] {source} : parole et agents arrêtés.")
    couper_parole()
    for nom in AGENTS:
        try:
            importlib.import_module(nom).arreter()
        except Exception as e:  # noqa: BLE001 — un agent en panne ne doit pas empêcher d'arrêter les autres
            noter(f"core/arret.py:{nom}", e)
