"""Volume et lecture d'un appareil précis (Spotify, HomePod, niveau exact du PC) et « silence » : chaque phrase agit sur la bonne cible."""
import asyncio

import pytest

from plugins import audio_cibles_resolver as ac


class FauxAudio:
    """Remplace pycaw et pyatv : note ce qui serait réglé, ne touche à aucun son."""
    def __init__(self, sessions=("spotify.exe",)):
        self.sessions, self.appels = set(sessions), []

    def volume_pc(self, niveau):
        self.appels.append(("pc", niveau))
        return True

    def volume_appli(self, processus, niveau=None, delta=None):
        self.appels.append(("appli", tuple(processus), niveau, delta))
        return sum(1 for p in processus if p in self.sessions)

    async def homepod(self, commande, valeur=None, piece=None):
        self.appels.append(("homepod", commande, valeur, piece))
        return True, "ok"

    def faire_silence(self):
        self.appels.append(("silence",))


@pytest.fixture
def audio(monkeypatch):
    faux = FauxAudio()
    monkeypatch.setattr(ac, "AUDIO", faux)
    return faux


def run(phrase):
    return asyncio.run(ac.resoudre_audio_cibles(phrase))


@pytest.mark.parametrize("phrase,attendu", [
    ("Monte le volume de Spotify", ("appli", ("spotify.exe",), None, 0.1)),
    ("Baisse le volume de Spotify", ("appli", ("spotify.exe",), None, -0.1)),
    ("Mets Spotify à 40 %", ("appli", ("spotify.exe",), 0.4, None)),
    ("Règle le volume de Discord à 25", ("appli", ("discord.exe",), 0.25, None)),
])
def test_volume_d_une_appli(audio, phrase, attendu):
    reponse = run(phrase)
    assert "Spotify" in reponse or "Discord" in reponse
    assert audio.appels == [attendu]


def test_appli_muette_ou_fermee(audio):
    audio.sessions = set()
    assert "ne joue aucun son" in run("Monte le volume de Spotify")


@pytest.mark.parametrize("phrase,attendu", [
    ("Règle le volume du HomePod à 30", ("homepod", "volume", 30, None)),
    ("Monte le volume du HomePod", ("homepod", "volume_up", None, None)),
    ("Baisse le son du HomePod du séjour", ("homepod", "volume_down", None, "séjour")),
    ("Pause le HomePod", ("homepod", "pause", None, None)),
    ("Reprends le HomePod", ("homepod", "play", None, None)),
    ("Musique suivante sur le HomePod", ("homepod", "next", None, None)),
    ("Musique précédente sur le HomePod", ("homepod", "previous", None, None)),
    ("Stop le HomePod de la salle de jeux", ("homepod", "stop", None, "salle de jeux")),
])
def test_homepod(audio, phrase, attendu):
    assert run(phrase)
    assert audio.appels == [attendu]


@pytest.mark.parametrize("phrase,niveau", [("Volume à 50 %", 0.5), ("Mets le volume à 30", 0.3), ("Règle le son à 80 pour cent", 0.8), ("Volume à 150", 1.0)])
def test_niveau_exact_du_pc(audio, phrase, niveau):
    assert "%" in run(phrase)
    assert audio.appels == [("pc", niveau)]


@pytest.mark.parametrize("phrase", ["Monte le volume", "Baisse le son", "Coupe le son", "Monte le son de la télé", "Baisse le volume de la télé à 20",
                                    "Mets la musique à 50", "Passe ta voix sur le HomePod", "Utilise le HomePod", "Repasse sur le casque",
                                    "Quelle heure est-il ?", "Mets de la musique", "Pause", "Volume de la planète"])
def test_laisse_les_autres_resolvers(audio, phrase):
    assert run(phrase) is None
    assert audio.appels == []


@pytest.mark.parametrize("phrase", ["Silence", "Tais-toi", "tais toi", "Jarvis, silence", "Chut", "Ça suffit"])
def test_silence_coupe_la_parole_pas_la_musique(audio, phrase):
    assert run(phrase)
    assert audio.appels == [("silence",)]


@pytest.mark.parametrize("phrase", ["silence dans la salle", "tais-toi un peu et dis-moi l'heure", "le silence est d'or"])
def test_silence_seulement_comme_ordre_bref(audio, phrase):
    assert run(phrase) is None
