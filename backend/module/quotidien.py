"""Petits services du quotidien : Pomodoro, cartes de révision espacée, place prise sur le disque, pause des médias."""
import asyncio
import json
import os
import time

from core.trace_erreurs import noter

FICHIER_CARTES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "revisions.json")
DELAIS_JOURS = (0, 1, 3, 7, 16, 35)   # boîte de Leitner : bien répondu, la carte revient plus tard


# ── Pomodoro (sur les alarmes existantes) ────────────────────────────
def pomodoro(ajouter, travail: int = 25, pause: int = 5) -> str:
    """`ajouter(heure_texte, libellé) -> (ok, message)` : module.alarm_manager.ajouter_alarme."""
    ok1, _ = ajouter(f"dans {travail} minutes", "Pomodoro : faites une pause")
    ok2, _ = ajouter(f"dans {travail + pause} minutes", "Pomodoro : on reprend")
    return f"C'est parti : {travail} minutes de travail, puis {pause} de pause." if ok1 and ok2 else "Je n'ai pas pu programmer le Pomodoro."


# ── Révisions ────────────────────────────────────────────────────────
def cartes() -> list:
    try:
        with open(FICHIER_CARTES, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _ecrire(liste: list) -> None:
    os.makedirs(os.path.dirname(FICHIER_CARTES), exist_ok=True)
    with open(FICHIER_CARTES + ".tmp", "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False)
    os.replace(FICHIER_CARTES + ".tmp", FICHIER_CARTES)


def ajouter_carte(question: str, reponse: str) -> None:
    liste = [c for c in cartes() if c["q"] != question]
    _ecrire(liste + [{"q": question, "r": reponse, "boite": 0, "du": 0}])


def carte_due(maintenant: float | None = None) -> dict | None:
    t = time.time() if maintenant is None else maintenant
    return min((c for c in cartes() if c["du"] <= t), key=lambda c: c["du"], default=None)


def noter_carte(question: str, su: bool, maintenant: float | None = None) -> None:
    t = time.time() if maintenant is None else maintenant
    liste = cartes()
    for c in liste:
        if c["q"] == question:
            c["boite"] = min(c["boite"] + 1, len(DELAIS_JOURS) - 1) if su else 0
            c["du"] = t + DELAIS_JOURS[c["boite"]] * 86400
    _ecrire(liste)


# ── Disque ───────────────────────────────────────────────────────────
def gros_dossiers(racine: str, delai_s: float = 20.0) -> tuple:
    """([(nom, octets)] des 5 plus gros éléments directs, complet ?). Lecture seule, bornée dans le temps."""
    fin, tailles, complet = time.monotonic() + delai_s, {}, True
    for entree in os.scandir(racine):
        total, pile = 0, [entree.path]
        while pile:
            if time.monotonic() > fin:
                complet = False
                break
            chemin = pile.pop()
            try:
                if os.path.islink(chemin) or os.path.isjunction(chemin):
                    continue
                if os.path.isdir(chemin):
                    pile.extend(e.path for e in os.scandir(chemin))
                else:
                    total += os.path.getsize(chemin)
            except OSError:
                continue
        tailles[entree.name] = total
    return sorted(tailles.items(), key=lambda kv: -kv[1])[:5], complet


def phrase_disque(racine: str) -> str:
    gros, complet = gros_dossiers(racine)
    if not gros:
        return "Ce dossier est vide."
    texte = ", ".join(f"{n} {o / 1e9:.1f} giga" if o >= 1e9 else f"{n} {o / 1e6:.0f} méga" for n, o in gros)
    return f"Le plus lourd : {texte}." + ("" if complet else " Analyse partielle, le temps a manqué.")


# ── Pause des médias (seulement ce qui joue : jamais de bascule à l'aveugle) ──
async def _pause() -> int:
    from winsdk.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Gestion
    n = 0
    for s in (await Gestion.request_async()).get_sessions():
        if int(s.get_playback_info().playback_status) == 4 and await s.try_pause_async():   # 4 = en lecture
            n += 1
    return n


def mettre_en_pause() -> int:
    try:
        return asyncio.run(_pause())
    except Exception as e:  # noqa: BLE001
        noter("module/quotidien.py:mettre_en_pause", e)
        return 0
