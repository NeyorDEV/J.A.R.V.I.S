"""alimentation_resolver.py — « éteins le PC », « redémarre le PC dans 10 minutes », « mets le PC en veille », « annule l'arrêt »,
« verrouille le PC », « vide la corbeille ».
Tout ce qui coupe ou efface demande une confirmation (voix ou HUD) ; l'arrêt et le redémarrage sont planifiés (30 s par défaut) et
restent annulables (« annule l'arrêt »). Les effets passent par SYSTEME : les tests injectent un faux, jamais le vrai PC.
"""
import builtins
import re
import subprocess
import unicodedata

from core import module_catalogue
from core.interlocuteur import nom_virgule

_CREATE_NO_WINDOW = 0x08000000
_PC = r"(?:le |mon |l )?(?:pc|ordinateur|ordi|machine)"
_DUREE = r"(?: dans (?P<n>\d{1,4}|une|un|deux|trois|quatre|cinq|dix|quinze|vingt|trente) (?P<u>secondes?|minutes?|heures?))?"
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "dix": 10, "quinze": 15, "vingt": 20, "trente": 30}
_ETEINDRE = re.compile(rf"^(?:jarvis )?(?:eteins|eteindre|arrete|arreter|shutdown) {_PC}{_DUREE}$")
_REDEMARRER = re.compile(rf"^(?:jarvis )?(?:redemarre|redemarrer|reboot|relance) {_PC}{_DUREE}$")
_VEILLE = re.compile(rf"^(?:jarvis )?(?:mets|mettre|passe|passer) {_PC} en veille$|^(?:jarvis )?veille$")
_ANNULER = re.compile(rf"^(?:jarvis )?annule (?:l )?(?:arret|extinction|redemarrage|shutdown)(?: du {_PC})?$")
_VERROUILLER = re.compile(rf"^(?:jarvis )?(?:verrouille|verrouiller|bloque) (?:{_PC}|ma session|l ecran)$")
_CORBEILLE = re.compile(r"^(?:jarvis )?(?:vide|vider|nettoie) la corbeille$")
_DEFAUT_S = 30
_MAX_S = 24 * 3600


def _norm(texte: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", texte.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[-',]", " ", t)).strip(" .!?;:")


class _SystemeReel:
    """Les vrais effets Windows : jamais appelés par les tests ni par le banc (qui les remplacent)."""

    @staticmethod
    def _lancer(*args) -> bool:
        return subprocess.run(args, capture_output=True, creationflags=_CREATE_NO_WINDOW).returncode == 0

    def veille(self) -> bool:
        return self._lancer("rundll32.exe", "powrprof.dll,SetSuspendState", "0", "1", "0")

    def arret(self, mode: str, secondes: int) -> bool:
        return self._lancer("shutdown", f"/{mode}", "/t", str(secondes))

    def annuler_arret(self) -> bool:
        return self._lancer("shutdown", "/a")

    def verrouiller(self) -> bool:
        import ctypes
        return bool(ctypes.windll.user32.LockWorkStation())

    def vider_corbeille(self) -> bool:
        import ctypes
        # 7 = sans confirmation, sans son, sans fenêtre de progression
        return ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7) in (0, -2147418113)


SYSTEME = _SystemeReel()


def _journaliser(action: str, detail: str = "") -> None:
    try:
        from core.audit_log import consigner
        consigner(action, detail=detail)
    except Exception as e:
        from core.trace_erreurs import noter
        noter("plugins/alimentation_resolver.py:journal", e)


def _secondes(m) -> int:
    if not m.group("n"):
        return _DEFAUT_S
    n = m.group("n")
    n = int(n) if n.isdigit() else _NOMBRES[n]
    return n * {"s": 1, "m": 60, "h": 3600}[m.group("u")[0]]


def _en_clair(s: int) -> str:
    for unite, taille in (("heure", 3600), ("minute", 60)):
        if s >= taille and s % taille == 0:
            n = s // taille
            return f"{n} {unite}{'s' if n > 1 else ''}"
    return f"{s} seconde{'s' if s > 1 else ''}"


async def _confirmer(question: str) -> bool:
    from core.confirmation import demander_confirmation
    return await demander_confirmation(None, question)


def est_commande_alimentation(cmd: str) -> bool:
    """Vrai pour « éteins le PC dans 5 minutes », « redémarre le PC »… : module/routines.py les laisse passer (il y voyait une routine interdite)."""
    t = _norm(cmd)
    return any(rx.match(t) for rx in (_ETEINDRE, _REDEMARRER, _VEILLE, _ANNULER, _VERROUILLER, _CORBEILLE))


async def resoudre_alimentation(cmd: str):
    t = _norm(cmd)
    nv = nom_virgule()
    for rx, mode, verbe, nom, sous in ((_ETEINDRE, "s", "Éteindre", "éteint", "Arrêt"), (_REDEMARRER, "r", "Redémarrer", "redémarre", "Redémarrage")):
        m = rx.match(t)
        if not m:
            continue
        module_catalogue.annoncer("SYSTÈME", sous)   # le HUD ne devine pas la sous-catégorie : ses mots-clés sont français
        s = _secondes(m)
        if s > _MAX_S:
            return f"Je ne programme pas un arrêt au-delà de 24 heures{nv}."
        if not await _confirmer(f"{verbe} le PC dans {_en_clair(s)} ?"):
            return f"D'accord{nv}, je laisse le PC allumé."
        if not SYSTEME.arret(mode, s):
            return f"Je n'ai pas pu programmer l'opération{nv}."
        _journaliser("alimentation", f"{mode} dans {s} s")
        return f"Le PC {nom} dans {_en_clair(s)}{nv}. Dites « annule l'arrêt » pour l'empêcher."
    if _VEILLE.match(t):
        module_catalogue.annoncer("SYSTÈME", "Veille")
        if not await _confirmer("Mettre le PC en veille ?"):
            return f"D'accord{nv}, je ne fais rien."
        _journaliser("alimentation", "veille")
        SYSTEME.veille()
        return f"Mise en veille{nv}."
    if _ANNULER.match(t):
        module_catalogue.annoncer("SYSTÈME", "Annuler")
        if SYSTEME.annuler_arret():
            _journaliser("alimentation", "annulation")
            return f"Arrêt annulé{nv}."
        return f"Aucun arrêt ni redémarrage n'est programmé{nv}."
    if _VERROUILLER.match(t):
        module_catalogue.annoncer("SYSTÈME", "Verrouiller")
        return f"Session verrouillée{nv}." if SYSTEME.verrouiller() else f"Je n'ai pas pu verrouiller la session{nv}."
    if _CORBEILLE.match(t):
        module_catalogue.annoncer("SYSTÈME", "Corbeille")
        if not await _confirmer("Vider définitivement la corbeille ?"):
            return f"D'accord{nv}, je la laisse telle quelle."
        _journaliser("alimentation", "corbeille")
        return f"Corbeille vidée{nv}." if SYSTEME.vider_corbeille() else f"Je n'ai pas pu vider la corbeille{nv}."
    return None


builtins.resoudre_alimentation = resoudre_alimentation
