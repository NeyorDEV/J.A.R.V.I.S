"""audio_cibles_resolver.py — le son d'une cible précise, et « silence ».

« Monte le volume de Spotify », « règle le volume du HomePod à 30 », « pause le HomePod », « volume à 50 % » (niveau exact du PC) :
chaque phrase agit sur l'appareil nommé. Avant, le routeur d'intentions ramenait tout à « monte le volume » (celui du PC) et « pause
le HomePod » arrivait dans Deezer. Le volume relatif du PC reste à system_resolver, celui de la télé à tv_resolver, celui de Deezer à
commandes_locales. « Silence » / « tais-toi » coupe la parole de JARVIS (comme à l'écoute), jamais la musique.
Les effets passent par `AUDIO` (pycaw pour le PC et les applis, pyatv pour le HomePod) : les tests le remplacent par un faux.
"""
import asyncio
import builtins
import re
from core import annulation
import unicodedata

from core.interlocuteur import nom_virgule
from core.trace_erreurs import noter

_NAVIGATEURS = ("chrome.exe", "opera.exe", "opera_gx.exe", "firefox.exe", "msedge.exe", "brave.exe")
_APPLIS = (
    (re.compile(r"\bspotify\b"), "Spotify", ("spotify.exe",)),
    (re.compile(r"\bdiscord\b"), "Discord", ("discord.exe",)),
    (re.compile(r"\b(navigateur|chrome|firefox|opera|edge|brave)\b"), "le navigateur", _NAVIGATEURS),
)
# Autres cibles : leur volume est réglé ailleurs (télé : tv_resolver, Deezer / musique : commandes_locales)
_AUTRES_CIBLES = re.compile(r"\b(tele|tv|television|deezer|musique|chanson|playlist|telephone|portable|casque|enceinte|youtube)\b")
_HOMEPOD = re.compile(r"\bhome ?pod\b")
_VOIX_HOMEPOD = re.compile(r"\b(voix|parle|parles|utilise|bascule|basculer|casque|active|desactive)\b")
_SILENCE = re.compile(r"^(?:jarvis )?(?:silence|tais ?toi|taisez ?vous|chut+e?|ca suffit)(?: s ?il te plait| stp| svp)?$")

_VOLUME = re.compile(r"\b(volume|son)\b")
_NIVEAU = re.compile(r"\b(?:a|sur)\s+(\d{1,3})\s*(?:%|pour ?cent)?(?!\w)")
_MONTER = re.compile(r"\b(monte|monter|augmente|augmenter|hausse|plus fort|plus haut)\b")
_BAISSER = re.compile(r"\b(baisse|baisser|diminue|diminuer|moins fort|plus bas)\b")
_REGLER = re.compile(r"\b(mets|met|mettre|regle|regler|fixe|place|passe|volume|son)\b")

_TRANSPORT = (
    ("next", re.compile(r"\b(suivant|suivante|prochain|prochaine|next)\b")),
    ("previous", re.compile(r"\b(precedent|precedente|previous)\b")),
    ("pause", re.compile(r"\b(pause|mets en pause|metre en pause)\b")),
    ("stop", re.compile(r"\b(stop|stoppe|arrete)\b")),
    ("play", re.compile(r"\b(reprends|reprend|reprendre|relance|joue|play|lecture)\b")),
)


def _norm(texte: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", texte.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[-',]", " ", t)).strip(" .!?,;:")


class _AudioReel:
    """pycaw (sessions audio Windows) et pyatv (HomePod). Chaque appel pycaw tourne dans un fil à lui : COM s'initialise par fil."""

    @staticmethod
    def _sessions():
        from pycaw.pycaw import AudioUtilities
        return AudioUtilities.GetAllSessions()

    def volume_pc(self, niveau: float, retenir: bool = True) -> bool:
        import comtypes
        comtypes.CoInitialize()
        try:
            from pycaw.pycaw import AudioUtilities
            sortie = AudioUtilities.GetSpeakers().EndpointVolume
            avant = sortie.GetMasterVolumeLevelScalar()
            sortie.SetMasterVolumeLevelScalar(max(0.0, min(1.0, niveau)), None)
            if retenir and abs(avant - niveau) > 0.005:
                annulation.noter("le volume du PC", lambda: self.volume_pc(avant, retenir=False))
            return True
        except Exception as e:
            noter("plugins/audio_cibles_resolver.py:volume_pc", e)
            return False
        finally:
            comtypes.CoUninitialize()

    def volume_appli(self, processus, niveau=None, delta=None) -> int:
        """Nombre de sessions réglées (0 : l'appli ne joue aucun son, Windows n'a pas de session pour elle)."""
        import comtypes
        comtypes.CoInitialize()
        regles = 0
        try:
            for s in self._sessions():
                if s.Process and s.Process.name().lower() in processus:
                    vol = s.SimpleAudioVolume
                    cible = niveau if niveau is not None else vol.GetMasterVolume() + (delta or 0.0)
                    vol.SetMasterVolume(max(0.0, min(1.0, cible)), None)
                    regles += 1
        except Exception as e:
            noter("plugins/audio_cibles_resolver.py:volume_appli", e)
        finally:
            comtypes.CoUninitialize()
        return regles

    async def homepod(self, commande: str, valeur=None, piece=None):
        from controller import homepod_controller
        return await homepod_controller.send_command(commande, valeur, identifier=piece)

    def faire_silence(self) -> None:
        from core import shared, speech
        from core.etat_parole import set_stop_parler
        shared.STOP_PARLER = True
        set_stop_parler(True)
        speech.vider_files()


AUDIO = _AudioReel()


def _piece(t: str):
    if re.search(r"\bsalle de jeux\b|\bjeux\b", t):
        return "salle de jeux"
    if re.search(r"\b(sejour|salon)\b", t):
        return "séjour"
    return None


async def _homepod(t: str):
    if _VOIX_HOMEPOD.search(t):
        return None   # « passe ta voix sur le HomePod », « utilise le HomePod » : dom_controller_resolver
    piece, nv = _piece(t), nom_virgule()
    if _VOLUME.search(t):
        niveau = _NIVEAU.search(t)
        if niveau:
            valeur = max(0, min(100, int(niveau.group(1))))
            commande, valeur, texte = "volume", valeur, f"Volume du HomePod réglé à {valeur} %"
        elif _MONTER.search(t):
            commande, valeur, texte = "volume_up", None, "Volume du HomePod augmenté"
        elif _BAISSER.search(t):
            commande, valeur, texte = "volume_down", None, "Volume du HomePod baissé"
        else:
            return None
    else:
        for commande, motif in _TRANSPORT:
            if motif.search(t):
                break
        else:
            return None
        valeur, texte = None, {"pause": "HomePod en pause", "stop": "HomePod arrêté", "play": "Lecture relancée sur le HomePod",
                               "next": "Morceau suivant sur le HomePod", "previous": "Morceau précédent sur le HomePod"}[commande]
    ok, detail = await AUDIO.homepod(commande, valeur, piece)
    return f"{texte}{nv}." if ok else f"Je n'ai pas pu joindre le HomePod{nv} : {detail}"


async def _appli(t: str, nom: str, processus: tuple):
    nv = nom_virgule()
    niveau = _NIVEAU.search(t)
    if niveau:
        cible = max(0, min(100, int(niveau.group(1)))) / 100
        regles = await asyncio.to_thread(AUDIO.volume_appli, processus, cible, None)
        texte = f"Volume de {nom} réglé à {round(cible * 100)} %"
    elif _MONTER.search(t) or _BAISSER.search(t):
        delta = 0.1 if _MONTER.search(t) else -0.1
        regles = await asyncio.to_thread(AUDIO.volume_appli, processus, None, delta)
        texte = f"Volume de {nom} {'augmenté' if delta > 0 else 'baissé'}"
    else:
        return None
    if not regles:
        return f"{nom[0].upper() + nom[1:]} ne joue aucun son en ce moment{nv}, je ne peux pas régler son volume."
    return f"{texte}{nv}."


async def resoudre_audio_cibles(cmd: str):
    t = _norm(cmd)
    if _SILENCE.match(t):
        AUDIO.faire_silence()
        return f"Très bien{nom_virgule()}."
    if _HOMEPOD.search(t):
        return await _homepod(t)
    for motif, nom, processus in _APPLIS:
        if motif.search(t) and (_VOLUME.search(t) or _NIVEAU.search(t)):
            return await _appli(t, nom, processus)
    # Niveau exact du PC : « volume à 50 % ». Le volume relatif (« monte le volume ») reste à system_resolver
    niveau = _NIVEAU.search(t)
    if niveau and _VOLUME.search(t) and _REGLER.search(t) and not _AUTRES_CIBLES.search(t) and not re.search(r"\bde la\b|\bdu\b|\bdes\b", t):
        cible = max(0, min(100, int(niveau.group(1)))) / 100
        if await asyncio.to_thread(AUDIO.volume_pc, cible):
            return f"Volume du PC réglé à {round(cible * 100)} %{nom_virgule()}."
        return f"Je n'ai pas pu régler le volume du PC{nom_virgule()}."
    return None


builtins.resoudre_audio_cibles = resoudre_audio_cibles
