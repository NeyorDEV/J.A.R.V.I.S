"""Vidéos par Gemini Omni (« crée une vidéo de … », « modifie la vidéo : … »).

Toujours payant (aucune offre gratuite) : le prix est annoncé et confirmé avant chaque génération.
`analyser`, `cout_usd` sont purs ; `creer` reçoit ses effets (tests : faux effets, jamais d'appel réel).
"""
import asyncio
import base64
import os
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path

MODELE = "gemini-omni-1.2-flash"
# page tarifs Gemini (16/12/2026) : jetons de sortie par seconde de vidéo et dollars par seconde
JETONS_S = {"360p": 1931, "720p": 5792, "1080p": 8688, "4k": 17376}
PRIX_S = {"360p": 0.023, "720p": 0.07, "1080p": 0.104, "4k": 0.209}
DUREE_DEFAUT, DUREE_MIN, DUREE_MAX = 6, 3, 15

_occupe = False
_derniere = None   # identifiant de la dernière interaction : la retouche repart de cette vidéo


def occupe() -> bool:
    return _occupe


def oublier() -> None:
    global _derniere
    _derniere = None


def _sans_accent(t: str) -> str:
    # NFC d'abord : une lettre accentuée = un seul caractère, les positions restent celles du texte d'origine
    return "".join(unicodedata.normalize("NFD", c)[0] for c in t.lower())


_POLI = r"^(?:jarvis[\s,]+)?(?:s'il (?:te|vous) plait[\s,]+)?"
_CREER = re.compile(_POLI + r"(?:(?:cree|creer|genere|generer|fais|faire|fabrique|fabriquer|realise|realiser)(?:[\s-]+moi)?\s+(?:une\s+)?(?:petite\s+|courte\s+)?video\b|video\s*:)")
_MODIFIER = re.compile(_POLI + r"(?:modifie|modifier|change|retouche)\s+la\s+video(?:\s*[:,]\s*|\s+)")
_DUREE = re.compile(r"\s*\b(?:de |d'une duree de |qui dure |pendant )?(\d{1,3}) ?(?:secondes?|s)\b")
_RESOLUTION = re.compile(r"\s*\b(?:en |de qualite )?(360p|720p|1080p|4k)\b")
_PORTRAIT = re.compile(r"\s*\b(?:en |au )?(?:format )?(?:verticale?|portrait)\b")
_LIAISON = re.compile(r"^[\s,:]*(?:(?:de|sur|avec|montrant|qui montre|ou)\s+|d')?")
_POLITESSE = re.compile(r"(?:[\s,]+(?:s'il (?:te|vous) plait|stp))?[\s.!?]*$")
_PAS_NOUS = re.compile(r"\b(?:youtube|netflix|twitch)\b")


def analyser(phrase: str) -> "dict | None":
    """{demande, duree, resolution, format, modifier} ; None si la phrase ne demande pas de vidéo."""
    brut = unicodedata.normalize("NFC", phrase.strip().replace("’", "'"))
    t = _sans_accent(brut)
    modifier = _MODIFIER.match(t)
    m = modifier or _CREER.match(t)
    if not m or _PAS_NOUS.search(t):
        return None
    brut, t = brut[m.end():], t[m.end():]
    reglages = {"duree": DUREE_DEFAUT, "resolution": "720p", "format": "16:9"}
    for motif, cle in ((_DUREE, "duree"), (_RESOLUTION, "resolution"), (_PORTRAIT, "format")):
        if trouve := motif.search(t):
            reglages[cle] = max(DUREE_MIN, min(DUREE_MAX, int(trouve[1]))) if cle == "duree" else trouve[1] if cle == "resolution" else "9:16"
            brut, t = brut[:trouve.start()] + brut[trouve.end():], t[:trouve.start()] + t[trouve.end():]
    fin = _POLITESSE.search(t).start()
    debut = 0 if modifier else _LIAISON.match(t).end()
    demande = brut[debut:fin].strip(" ,:")
    return {"demande": demande, "modifier": bool(modifier), **reglages} if demande else None


def cout_usd(duree: int, resolution: str) -> float:
    return round(PRIX_S[resolution] * duree, 3)


def jetons(duree: int, resolution: str) -> int:
    return JETONS_S[resolution] * duree


async def creer(a: dict, f) -> None:
    """Vérifie, fait confirmer le prix, génère, enregistre, affiche. Une seule vidéo à la fois."""
    global _occupe, _derniere
    precedente = _derniere if a["modifier"] else None
    if a["modifier"] and precedente is None:
        f.parler("Je n'ai pas encore de vidéo à retoucher.")
        return
    if _occupe:
        f.parler("Une vidéo est déjà en cours.")
        return
    _occupe = True
    try:
        cout = cout_usd(a["duree"], a["resolution"])
        from core.usage_llm import USD_EN_EUR
        if (refus := f.refus(cout * USD_EN_EUR)) is not None:
            f.parler(refus)
            return
        prix = f"{cout:.2f} $".replace(".", ",")
        verbe = "Retoucher la" if a["modifier"] else "Créer une"
        if not await f.confirmer(f"{verbe} vidéo de {a['duree']} secondes en {a['resolution']} coûte environ {prix} sur votre clé Gemini. Je continue ?"):
            f.parler("Vidéo annulée.")
            return
        f.diffuser({"action": "video", "phase": "generation"})
        f.parler("Je génère la vidéo, cela prend une à deux minutes.")
        try:
            octets, identifiant = await asyncio.to_thread(f.generer, a["demande"], a["duree"], a["resolution"], a["format"], precedente)
            f.noter(a["duree"], a["resolution"])
            _derniere = identifiant
            chemin = f.enregistrer(octets, a["demande"])
        except Exception as e:  # noqa: BLE001 — réseau, quota, contenu refusé
            print(f"[VIDEO] Échec : {type(e).__name__} : {e}")
            f.diffuser({"action": "video", "phase": "ferme"})
            f.parler("La génération de la vidéo a échoué.")
            return
        f.diffuser({"action": "video", "phase": "prete", "b64": base64.b64encode(octets).decode(), "titre": a["demande"], "chemin": chemin})
        f.parler("Voici la vidéo. Elle est enregistrée dans votre dossier Vidéos.")
    finally:
        _occupe = False


class EffetsReels:
    def refus(self, cout_eur: float) -> "str | None":
        import core.shared as shared
        from core.usage_llm import compteur
        if not shared.client:
            return "Il me faut une clé Gemini avec facturation pour créer des vidéos."
        c = compteur()
        if c.plafond_eur > 0 and c.etat()["jour_eur"] + cout_eur > c.plafond_eur:
            return f"Cette vidéo dépasserait le plafond de dépense du jour, {c.plafond_eur:.0f} euros."
        return None

    async def confirmer(self, question: str) -> bool:
        from core.confirmation import demander_confirmation
        return await demander_confirmation(None, question, timeout=60, question=True)

    def generer(self, demande, duree, resolution, format_, precedente):
        import core.shared as shared
        suite = {"previous_interaction_id": precedente} if precedente else {}
        r = shared.client.interactions.create(
            model=MODELE, input=demande, timeout=600,
            response_format={"type": "video", "delivery": "uri", "duration": f"{duree}s", "resolution": resolution, "aspect_ratio": format_}, **suite)
        video = r.output_video
        if video is None:
            raise RuntimeError("aucune vidéo dans la réponse")
        if video.data:
            return base64.b64decode(video.data), r.id
        nom = "files/" + video.uri.split("/files/")[-1].split(":")[0].split("?")[0]
        for _ in range(120):
            if (etat := shared.client.files.get(name=nom).state) and etat.name == "ACTIVE":
                return shared.client.files.download(file=video.uri), r.id
            if etat and etat.name == "FAILED":
                break
            time.sleep(5)
        raise RuntimeError("vidéo jamais prête")

    def enregistrer(self, octets: bytes, demande: str) -> str:
        from core.dossiers import dossier_connu
        dossier = Path(dossier_connu("videos")) / "JARVIS"
        os.makedirs(dossier, exist_ok=True)
        nom = re.sub(r"[^a-z0-9]+", "-", _sans_accent(demande)).strip("-")[:40] or "video"
        chemin = dossier / f"{datetime.now():%Y%m%d-%H%M%S}-{nom}.mp4"
        chemin.write_bytes(octets)
        return str(chemin)

    def noter(self, duree: int, resolution: str) -> None:
        from core.usage_llm import compteur
        compteur().noter(MODELE, 0, jetons(duree, resolution))

    def diffuser(self, message: dict) -> None:
        from core.web_bridge import diffuser_web_sync
        diffuser_web_sync(message)

    def parler(self, texte: str) -> None:
        from core import parole
        parole.parler(texte)
