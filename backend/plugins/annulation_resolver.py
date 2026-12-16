"""annulation_resolver.py — « annule » / « annule ça » (core/annulation.py). Les annulations nommées (alarme, code, agent) restent ailleurs."""
import asyncio
import builtins
import re

from core import annulation

_DEMANDE = re.compile(r"^(?:jarvis[\s,]+)?(?:annule(?:[- ](?:ça|ca|cela|la derni[èe]re action))?|reviens en arri[èe]re|d[ée]fais (?:ça|ca))[\s.!?]*$", re.IGNORECASE)


async def resoudre_annulation(cmd: str):
    if not _DEMANDE.match(cmd.strip()) or not annulation.disponible():
        return None
    return await asyncio.to_thread(annulation.annuler)


builtins.resoudre_annulation = resoudre_annulation
