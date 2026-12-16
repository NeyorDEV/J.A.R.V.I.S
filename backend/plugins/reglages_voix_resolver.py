"""reglages_voix_resolver.py — corrections de mots, autorisations MCP, statistiques, contrôle du journal."""
import builtins
import re

from core import audit_log, autorisations, corrections, traces
from core import module_catalogue
from core.interlocuteur import nom_virgule

_DEBUT = r"^(?:jarvis[\s,]+)?"
_CORRIGE = re.compile(_DEBUT + r"quand tu entends (.+?),? (?:comprends|écris|ecris|c'est) (.+?)[\s.!?]*$", re.IGNORECASE)
_REGLE = re.compile(_DEBUT + r"(toujours oui|demande[- ]moi|jamais) pour (?:le serveur )?([\w-]+)[\s.!?]*$", re.IGNORECASE)
_STATS = re.compile(_DEBUT + r"(?:tes|mes|les) statistiques(?: de r[ée]ponse)?[\s.!?]*$", re.IGNORECASE)
_JOURNAL = re.compile(_DEBUT + r"v[ée]rifie (?:ton|le) journal[\s.!?]*$", re.IGNORECASE)


async def resoudre_reglages_voix(cmd: str):
    t = cmd.strip().replace("’", "'")
    if m := _CORRIGE.match(t):
        ok = corrections.apprendre(m[1], m[2])
        return f"Noté : « {m[1]} » voudra dire « {m[2]} »." if ok else "Je n'ai pas pu écrire la configuration."
    if (m := _REGLE.match(t)):
        module_catalogue.annoncer("JARVIS", "Paramètres")
        from core import mcp_client
        serveur = m[2].lower()
        if serveur not in mcp_client.MCP_SERVERS:
            return None
        choix = "toujours" if m[1].lower().startswith("toujours") else "jamais" if m[1].lower() == "jamais" else "demander"
        autorisations.regler(f"mcp:{serveur}", choix)
        return f"Pour {serveur} : {choix}{nom_virgule()}."
    if _STATS.match(t):
        module_catalogue.annoncer("JARVIS", "Statistiques")
        return traces.resume_parle()
    if _JOURNAL.match(t):
        module_catalogue.annoncer("SÉCURITÉ", "Journal")
        casse = audit_log.verifier_chaine()
        return "Le journal est intact." if casse is None else f"Attention : le journal a été modifié à la ligne {casse}."
    return None


builtins.resoudre_reglages_voix = resoudre_reglages_voix
