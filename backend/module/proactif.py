"""Cartes proactives : JARVIS propose UNE chose à la fois, avec « Fais-le » et « Ignorer », et apprend des refus.

Plafond par heure, heures calmes, retenue pendant l'absence (résumé au retour). `Moteur` est pur à ses effets près.
Sources : suivi des colis et factures, sujets surveillés, rendez-vous imminent.
"""
import json
import os
import threading
import time
import uuid
from datetime import datetime

from core.trace_erreurs import noter
from module import notifications_windows, quotidien
from module.notifications_windows import concerne

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FICHIER = os.path.join(RACINE, "data", "proactif.json")
PAR_HEURE = 4
REFUS_AVANT_SILENCE = 3
ABSENT_APRES_S = 600


class Moteur:
    def __init__(self, montrer, fichier: str = "", absent=None, heures_calmes=(22, 8), horloge=datetime.now):
        """montrer(carte: dict, resume: bool) affiche et dit la carte ; absent() -> secondes d'inactivité."""
        self._montrer, self._fichier, self._horloge = montrer, fichier or FICHIER, horloge
        self._absent = absent or (lambda: 0.0)
        self._calmes = heures_calmes
        self._verrou = threading.RLock()
        self._attente: list = []
        self._ouvertes: dict = {}
        self._montrees: list = []
        try:
            with open(self._fichier, encoding="utf-8") as f:
                self.donnees = json.load(f)
        except (OSError, ValueError):
            self.donnees = {}
        self.donnees.setdefault("refus", {})
        self.donnees.setdefault("vues", [])
        self.donnees.setdefault("sujets", {})
        self.donnees.setdefault("guets", {})   # qui -> identifiants de notifications déjà vus

    def sauver(self) -> None:
        with self._verrou:
            os.makedirs(os.path.dirname(self._fichier), exist_ok=True)
            with open(self._fichier + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.donnees, f, ensure_ascii=False)
            os.replace(self._fichier + ".tmp", self._fichier)

    def proposer(self, genre: str, cle: str, titre: str, texte: str, action: str = "") -> bool:
        """Met en file une carte jamais vue d'un genre non refusé ; l'affiche dès que c'est permis."""
        with self._verrou:
            if cle in self.donnees["vues"] or self.donnees["refus"].get(genre, 0) >= REFUS_AVANT_SILENCE:
                return False
            self.donnees["vues"] = (self.donnees["vues"] + [cle])[-500:]
            self._attente.append({"id": uuid.uuid4().hex[:8], "genre": genre, "titre": titre, "texte": texte, "action": action})
            self.sauver()
        self.distribuer()
        return True

    def distribuer(self) -> None:
        with self._verrou:
            t = self._horloge()
            debut, fin = self._calmes
            calme = (t.hour >= debut or t.hour < fin) if debut > fin else debut <= t.hour < fin
            if not self._attente or calme or self._absent() >= ABSENT_APRES_S:
                return
            self._montrees = [m for m in self._montrees if t.timestamp() - m < 3600]
            if len(self._montrees) >= PAR_HEURE:
                return
            carte = self._attente.pop(0)
            reste = len(self._attente)
            self._ouvertes[carte["id"]] = carte
            self._montrees.append(t.timestamp())
        self._montrer(carte, reste)

    def repondre(self, ident: str | None, accepte: bool) -> str | None:
        """Réponse à une carte (la dernière si `ident` est None) ; rend la phrase à exécuter si acceptée."""
        with self._verrou:
            if ident is None and self._ouvertes:
                ident = list(self._ouvertes)[-1]
            carte = self._ouvertes.pop(ident, None)
            if carte is None:
                return None
            genre = carte["genre"]
            self.donnees["refus"][genre] = 0 if accepte else self.donnees["refus"].get(genre, 0) + 1
            self.sauver()
        return carte["action"] if accepte else ""

    def en_attente(self) -> bool:
        return bool(self._ouvertes)

    def reactiver(self) -> None:
        with self._verrou:
            self.donnees["refus"] = {}
            self.sauver()

    # ── guets sur les notifications ──────────────────────────────────────
    def guetter(self, qui: str, deja_vus: list) -> None:
        with self._verrou:
            self.donnees["guets"][qui] = deja_vus
            self.sauver()

    def verifier_guets(self, notifs: list) -> None:
        for qui, vus in list(self.donnees["guets"].items()):
            trouve = next((n for n in notifs if n["id"] not in vus and concerne(n, qui)), None)
            if trouve and self.proposer("guet", f"guet:{trouve['id']}", f"{trouve['appli']}", f"{trouve['titre']} : {trouve['texte']}"[:200]):
                del self.donnees["guets"][qui]   # « préviens-moi » : une fois
                self.sauver()

    # ── sujets surveillés ────────────────────────────────────────────────
    def surveiller(self, sujet: str) -> None:
        with self._verrou:
            self.donnees["sujets"].setdefault(sujet, {"titres": [], "vu_le": ""})
            self.sauver()

    def oublier_sujet(self, sujet: str) -> str | None:
        with self._verrou:
            for s in list(self.donnees["sujets"]):
                if sujet.lower() in s.lower():
                    del self.donnees["sujets"][s]
                    self.sauver()
                    return s
        return None

    def verifier_sujets(self, chercher) -> None:
        """Une fois par jour et par sujet ; la première recherche ne sert que de point de départ."""
        jour = self._horloge().strftime("%Y-%m-%d")
        for sujet, etat in list(self.donnees["sujets"].items()):
            if etat["vu_le"] == jour:
                continue
            titres = chercher(sujet)
            if not titres:
                continue
            nouveaux = [t for t in titres if t not in etat["titres"]]
            premiere = not etat["titres"]
            etat.update(vu_le=jour, titres=(nouveaux + etat["titres"])[:60])
            self.sauver()
            if nouveaux and not premiere:
                self.proposer("veille", f"veille:{sujet}:{nouveaux[0]}", f"Veille : {sujet}", nouveaux[0], f"cherche sur internet {nouveaux[0]}")


def titres_actualite(sujet: str) -> list:
    from module.recherche_web import serpapi_donnees_brutes
    donnees = serpapi_donnees_brutes(f"{sujet} actualité") or {}
    resultats = (donnees.get("news_results") or []) + (donnees.get("organic_results") or [])
    return [r["title"] for r in resultats if r.get("title")][:10]


def _montrer(carte: dict, reste: int) -> None:
    import asyncio

    import core.shared as shared
    from core import notifier, parole
    from core.web_bridge import envoyer_carte_contextuelle
    if shared.WS_LOOP is not None:
        action = {"bouton": {"libelle": "Fais-le", "type": f"carte:ok:{carte['id']}"},
                  "bouton2": {"libelle": "Ignorer", "type": f"carte:non:{carte['id']}"}} if carte["action"] else {}
        asyncio.run_coroutine_threadsafe(envoyer_carte_contextuelle(carte["titre"], carte["texte"], "info", "◈", 15000, **action), shared.WS_LOOP)
    notifier.pousser(f"{carte['titre']} : {carte['texte']}")
    parole.parler(carte["texte"] + (f" {reste} autre{'s' if reste > 1 else ''} en attente." if reste else ""), role="alerte")


_moteur: Moteur | None = None


def moteur() -> Moteur:
    global _moteur
    if _moteur is None:
        from core.presence import inactif_depuis
        from core import reglages
        _moteur = Moteur(_montrer, absent=inactif_depuis, heures_calmes=tuple(reglages.lire().get("heures_calmes", (22, 8))))
    return _moteur


def _rendez_vous() -> None:
    from module.briefing import SOURCES
    maintenant = datetime.now().astimezone()
    for debut, titre in SOURCES["evenements"]() or []:
        if debut and 0 < (debut - maintenant).total_seconds() <= 1800:
            moteur().proposer("agenda", f"agenda:{titre}:{debut.isoformat()}", "Bientôt", f"{titre} à {debut.strftime('%H h %M')}.")


_en_pause = False


def pause_si_absent() -> None:
    """`pause_si_absent_min` de jarvis_config.json (0 ou absent = jamais) : quitter le bureau met les médias en pause, une fois."""
    global _en_pause
    from core.presence import inactif_depuis
    from core import reglages
    minutes = reglages.lire().get("pause_si_absent_min", 0)
    absent = bool(minutes) and inactif_depuis() >= minutes * 60
    if absent and not _en_pause:
        quotidien.mettre_en_pause()
    _en_pause = absent


def _habitudes() -> None:
    """Commandes qui s'enchaînent souvent : proposer d'en faire une macro (une fois par enchaînement)."""
    from module import habitudes
    for a, b, jours in habitudes.detecter_enchainements()[:1]:
        moteur().proposer("habitude", f"suite:{a}|{b}", "Habitude",
                          f"Vous enchaînez « {a} » puis « {b} » depuis {jours} jours. Dites « quand je dis …, {a} puis {b} » pour en faire une macro.")


def _boucle() -> None:
    time.sleep(120)
    tour = 0
    while True:
        try:
            moteur().distribuer()
            pause_si_absent()
            if moteur().donnees["guets"]:
                moteur().verifier_guets(notifications_windows.lire())
            if tour % 10 == 0:
                _rendez_vous()
                moteur().verifier_sujets(titres_actualite)
            if tour % 1440 == 0:
                _habitudes()
        except Exception as e:  # noqa: BLE001
            noter("module/proactif.py:_boucle", e)
        tour += 1
        time.sleep(60)


def demarrer() -> None:
    threading.Thread(target=_boucle, daemon=True, name="Proactif").start()
