"""quotidien_resolver.py — Pomodoro, cartes de révision, place sur le disque (module/quotidien.py)."""
import asyncio
import builtins
import re

from core import module_catalogue
from core.interlocuteur import nom_virgule
from module import quotidien

_DEBUT = r"^(?:jarvis[\s,]+)?"
_POMODORO = re.compile(_DEBUT + r"(?:lance|d[ée]marre|fais) un pomodoro(?: de (\d+) minutes)?[\s.!?]*$", re.IGNORECASE)
_CARTE = re.compile(_DEBUT + r"(?:ajoute une carte|apprends[- ]moi la carte)\s*:\s*(.+?)\s*(?:=|r[ée]ponse\s*:)\s*(.+?)[\s.]*$", re.IGNORECASE)
_INTERROGE = re.compile(_DEBUT + r"(?:interroge[- ]moi|fais[- ]moi r[ée]viser)[\s.!?]*$", re.IGNORECASE)
_REPONSE = re.compile(_DEBUT + r"(?:la )?r[ée]ponse (?:est|c'est)\s+(.+?)[\s.!?]*$", re.IGNORECASE)
_DISQUE = re.compile(_DEBUT + r"qu'est[- ]ce qui prend (?:de la|toute la) place(?: (?:dans|sur) (?:mes |mon |le )?(.+?))?[\s.!?]*$", re.IGNORECASE)
_question: dict | None = None


def _plat(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


async def resoudre_quotidien(cmd: str):
    global _question
    t = cmd.strip().replace("’", "'")
    if m := _POMODORO.match(t):
        module_catalogue.annoncer("ALARMES", "Pomodoro")
        from module.alarm_manager import ajouter_alarme
        return await asyncio.to_thread(quotidien.pomodoro, ajouter_alarme, int(m[1] or 25))
    if m := _CARTE.match(t):
        quotidien.ajouter_carte(m[1], m[2])
        return f"Carte ajoutée{nom_virgule()}."
    if _INTERROGE.match(t):
        _question = quotidien.carte_due()
        return f"{_question['q']} Répondez par « la réponse est … »." if _question else "Aucune carte à réviser pour l'instant."
    if _question and (m := _REPONSE.match(t)):
        su, attendu = _plat(m[1]) == _plat(_question["r"]), _question["r"]
        quotidien.noter_carte(_question["q"], su)
        _question = None
        return "Exact." if su else f"Non : la réponse était {attendu}."
    if m := _DISQUE.match(t):
        module_catalogue.annoncer("SYSTÈME", "Fichiers")
        from core.dossiers import dossier_connu
        racine = dossier_connu(m[1] or "telechargements")
        if not racine:
            return None
        return await asyncio.to_thread(quotidien.phrase_disque, racine)
    return None


builtins.resoudre_quotidien = resoudre_quotidien
