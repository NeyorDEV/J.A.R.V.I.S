"""protection_resolver.py — la protection antivirus en temps réel : « active la protection en temps réel », « désactive la protection
antivirus », « sécurité live » (état). Le réglage `av_live_protection` de jarvis_config.json est celui des Paramètres : la boucle
module/antivirus_live le relit. Désactiver la protection demande une confirmation.
"""
import builtins
import re
import unicodedata

from core.interlocuteur import nom_virgule

_CIBLE = r"(?:la )?(?:protection(?: antivirus| en temps reel| temps reel| en direct| live)*|antivirus(?: en temps reel| live| en direct)?|securite live|securite en direct|securite en temps reel)"
_ON = re.compile(rf"^(?:jarvis )?(?:active|activer|allume|allumer|lance|demarre|remets|rallume) {_CIBLE}$")
_OFF = re.compile(rf"^(?:jarvis )?(?:desactive|desactiver|eteins|eteindre|coupe|couper|arrete|arreter|stoppe) {_CIBLE}$")
_ETAT = re.compile(r"^(?:jarvis )?(?:securite live|securite en direct|etat de la protection|la protection est elle active|protection antivirus)$")


def _norm(texte: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", texte.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[-',]", " ", t)).strip(" .!?;:")


def _regler(actif: bool) -> None:
    from core import shared
    from core.micro import _ecrire_config
    shared.AV_LIVE_PROTECTION_ENABLED = actif
    _ecrire_config({"av_live_protection": actif})


def _actif() -> bool:
    from core import shared
    return bool(getattr(shared, "AV_LIVE_PROTECTION_ENABLED", False))


async def resoudre_protection(cmd: str):
    t = _norm(cmd)
    nv = nom_virgule()
    if _ON.match(t):
        if _actif():
            return f"La protection en temps réel est déjà active{nv}."
        _regler(True)
        return f"Protection en temps réel activée{nv}."
    if _OFF.match(t):
        if not _actif():
            return f"La protection en temps réel est déjà désactivée{nv}."
        from core.confirmation import demander_confirmation
        if not await demander_confirmation(None, "Désactiver la protection antivirus en temps réel ?"):
            return f"D'accord{nv}, je la laisse active."
        _regler(False)
        return f"Protection en temps réel désactivée{nv}."
    if _ETAT.match(t):
        return f"La protection en temps réel est {'active' if _actif() else 'désactivée'}{nv}."
    return None


builtins.resoudre_protection = resoudre_protection
