"""commandes_en.py — mode anglais : les commandes les plus courantes ramenées en français SANS appel à Gemini.

core/i18n.commande_en_francais essaie d'abord ici : phrase exacte de l'aide (commandes_fr_en.json + exemples prioritaires de i18n),
puis une vingtaine de modèles à paramètres (pièce, durée, ville, application…). Le résultat est la phrase française que comprennent
déjà les resolvers ; une phrase inconnue rend None et suit l'ancien chemin (traduction par Gemini). Aucun resolver n'est dupliqué."""
import json
import os
import re

_FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "commandes_fr_en.json")
_exact: dict[str, str] | None = None

_POLI = re.compile(r"^(?:(?:hey|ok|okay|hi)\s+)?(?:jarvis\s+)?(?:(?:please|can you|could you|would you|will you|i want you to|i'd like you to|i need you to)\s+)*", re.I)
_FIN = re.compile(r"\s+(?:please|for me|now|thanks|thank you)$", re.I)

PIECES = {"living room": "du salon", "lounge": "du salon", "bedroom": "de la chambre", "kitchen": "de la cuisine", "office": "du bureau", "bathroom": "de la salle de bain",
          "garage": "du garage", "hallway": "du couloir", "dining room": "de la salle à manger", "study": "du bureau"}
PIECES_DANS = {en: fr.replace("du ", "le ", 1).replace("de la ", "la ", 1).replace("de l'", "l'", 1) for en, fr in PIECES.items()}
_UNITES = {"second": "seconde", "minute": "minute", "hour": "heure"}
_NOMBRES = {"a": "1", "an": "1", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
            "fifteen": "15", "twenty": "20", "thirty": "30", "forty-five": "45", "sixty": "60"}
_N = r"(?P<n>\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty|forty-five|sixty)"
_U = r"(?P<u>seconds?|minutes?|hours?)"
_PIECE = "(?P<p>" + "|".join(sorted((re.escape(p) for p in PIECES), key=len, reverse=True)) + ")"


def _norm(texte: str) -> str:
    t = texte.lower().replace("’", "'").replace("‘", "'")
    t = re.sub(r"[^a-z0-9'’+%$ -]", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -")
    t = _POLI.sub("", t, count=1)
    return _FIN.sub("", t).strip()


def _charger() -> dict[str, str]:
    global _exact
    if _exact is None:
        _exact = {}
        try:
            with open(_FICHIER, encoding="utf-8") as f:
                paires = [(en, fr) for fr, en in json.load(f)]
        except (OSError, ValueError):
            paires = []
        from core import i18n
        for en, fr in paires + list(i18n._EXEMPLES_PLUS):
            _exact[_norm(en)] = fr
    return _exact


def _duree(m: re.Match) -> str:
    n = _NOMBRES.get(m.group("n"), m.group("n"))
    u = _UNITES[m.group("u").rstrip("s")]
    return f"{n} {u}{'s' if n != '1' else ''}"


def _app(nom: str) -> str:
    return nom.strip()


# (modèle anglais complet sur la phrase normalisée, fabrique de la phrase française)
_MODELES: list[tuple[re.Pattern, "callable"]] = [
    (re.compile(rf"^(?:turn|switch) (?P<e>on|off) the lights? (?:in|of) the {_PIECE}$"), lambda m: f"{'Allume' if m['e'] == 'on' else 'Éteins'} la lumière {PIECES[m['p']]}"),
    (re.compile(rf"^(?:turn|switch) (?P<e>on|off) the {_PIECE} lights?$"), lambda m: f"{'Allume' if m['e'] == 'on' else 'Éteins'} la lumière {PIECES[m['p']]}"),
    (re.compile(r"^(?:turn|switch) (?P<e>on|off) the lights?$"), lambda m: f"{'Allume' if m['e'] == 'on' else 'Éteins'} la lumière"),
    (re.compile(r"^(?:turn|switch) (?P<e>on|off) the (?:tv|television)$"), lambda m: f"{'Allume' if m['e'] == 'on' else 'Éteins'} la télé"),
    (re.compile(rf"^(?:set|start|put|make)(?: me)? (?:a |an )?timer (?:for|of) {_N} {_U}$"), lambda m: f"Mets un minuteur de {_duree(m)}"),
    (re.compile(rf"^(?:set|start) (?:a |an )?{_N}[- ]{_U} timer$"), lambda m: f"Mets un minuteur de {_duree(m)}"),
    (re.compile(r"^(?:cancel|stop|delete) the timer$"), lambda m: "Annule le minuteur"),
    (re.compile(r"^what(?:'s| is) the weather(?: like)?(?: today| right now)?$"), lambda m: "Quel temps fait-il ?"),
    (re.compile(r"^what(?:'s| is) the weather(?: like)? (?:in|at) (?P<v>.+?)(?: today| right now)?$"), lambda m: f"Quelle est la météo à {m['v'].title()} ?"),
    (re.compile(r"^what(?:'s| is) the weather(?: going to be like| forecast)? tomorrow$"), lambda m: "Quelle est la météo de demain ?"),
    (re.compile(r"^(?P<a>show|open|display)(?: me)? the (?P<o>weather|calendar|music)$"), lambda m: {"weather": "Montre-moi la météo", "calendar": "Montre le calendrier", "music": "Montre la musique"}[m["o"]]),
    (re.compile(r"^(?:hide|close) the (?P<o>weather|calendar|music)$"), lambda m: {"weather": "Cache la météo", "calendar": "Cache le calendrier", "music": "Cache la musique"}[m["o"]]),
    (re.compile(r"^play (?P<x>.+?) (?:on|with|using) (?P<s>spotify|deezer|youtube)$"), lambda m: f"Joue {m['x'].title()} sur {m['s'].capitalize() if m['s'] != 'youtube' else 'YouTube'}"),
    (re.compile(r"^(?:pause|stop)(?: the)?(?: music| song| track)$|^pause$"), lambda m: "Pause"),
    (re.compile(r"^(?:resume|continue|unpause)(?: the)?(?: music| song| track)?$"), lambda m: "Reprends la musique"),
    (re.compile(r"^(?:next|skip)(?: the)?(?: song| track| one)?$|^play the next (?:song|track)$"), lambda m: "Morceau suivant"),
    (re.compile(r"^(?:previous|go back)(?: the)?(?: song| track)?$|^play the previous (?:song|track)$"), lambda m: "Morceau précédent"),
    (re.compile(r"^(?:turn|make it|put)(?: the)?(?: volume)? up$|^(?:louder|raise the volume|volume up|increase the volume)$"), lambda m: "Monte le volume"),
    (re.compile(r"^(?:turn|make it|put)(?: the)?(?: volume)? down$|^(?:quieter|lower the volume|volume down|decrease the volume)$"), lambda m: "Baisse le volume"),
    (re.compile(r"^(?:set|put|change) the volume (?:to|at) (?P<n>\d{1,3})(?: ?%| percent)?$"), lambda m: f"Mets le volume à {m['n']} %"),
    (re.compile(r"^what time is it(?: now)?$|^what(?:'s| is) the time$|^tell me the time$"), lambda m: "Quelle heure est-il ?"),
    (re.compile(r"^what time is it in (?P<v>.+)$"), lambda m: f"Quelle heure est-il à {m['v'].title()} ?"),
    (re.compile(r"^what(?:'s| is) (?:the date|today's date)(?: today)?$|^what day is it(?: today)?$"), lambda m: "Quelle date sommes-nous ?"),
    (re.compile(r"^(?:take|grab|make) a screenshot$|^screenshot$"), lambda m: "Prends une capture d'écran"),
    (re.compile(rf"^what(?:'s| is) the temperature in the {_PIECE}$"), lambda m: f"Quelle est la température dans {PIECES_DANS[m['p']]} ?"),
    (re.compile(r"^(?:what(?:'s| is) )?(?:my )?battery(?: level| percentage)?$|^how much battery(?: do i have| is left)?$"), lambda m: "Niveau de la batterie"),
    (re.compile(r"^fly to (?P<v>.+)$"), lambda m: f"Va à {m['v'].title()}"),
    (re.compile(r"^(?:open|launch|start) (?:the )?(?!(?:my|a|an|some|this|that|new|me|it|up)\b)(?P<a>[a-z0-9+' .-]{2,30})$"), lambda m: f"Ouvre {_app(m['a']).title()}"),
    (re.compile(r"^(?:close|quit|exit) (?:the )?(?!(?:my|a|an|some|this|that|me|it)\b)(?P<a>[a-z0-9+' .-]{2,30})$"), lambda m: f"Ferme {_app(m['a']).title()}"),
]


def en_local(texte: str) -> str | None:
    """Phrase française équivalente d'une commande anglaise courante ; None si elle n'est pas dans la liste (Gemini la traduira)."""
    t = _norm(texte or "")
    if not t:
        return None
    if (fr := _charger().get(t)) is not None:
        return fr
    for motif, fabrique in _MODELES:
        if m := motif.match(t):
            return fabrique(m)
    return None
