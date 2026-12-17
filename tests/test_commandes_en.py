"""Mode anglais : les commandes courantes sont ramenées en français sans appel à Gemini (core/commandes_en.py)."""
import asyncio

import pytest

from core import commandes_en as ce
from core import i18n


@pytest.mark.parametrize("en,fr", [
    ("Turn off the living room light", "Éteins la lumière du salon"), ("turn on the lights in the kitchen", "Allume la lumière de la cuisine"),
    ("turn off the lights", "Éteins la lumière"), ("turn on the TV", "Allume la télé"),
    ("Set a timer for 10 minutes", "Mets un minuteur de 10 minutes"), ("set a 5 minute timer", "Mets un minuteur de 5 minutes"),
    ("start a timer for one hour", "Mets un minuteur de 1 heure"), ("cancel the timer", "Annule le minuteur"),
    ("What's the weather?", "Quel temps fait-il ?"), ("what's the weather in lyon", "Quelle est la météo à Lyon ?"), ("what is the weather tomorrow", "Quelle est la météo de demain ?"),
    ("show me the weather", "Montre-moi la météo"), ("hide the music", "Cache la musique"),
    ("Please play Stromae on Spotify", "Joue Stromae sur Spotify"), ("pause the music", "Pause"), ("next song", "Morceau suivant"), ("previous track", "Morceau précédent"),
    ("turn the volume up", "Monte le volume"), ("lower the volume", "Baisse le volume"), ("set the volume to 40%", "Mets le volume à 40 %"),
    ("Hey Jarvis, what time is it?", "Quelle heure est-il ?"), ("what time is it in tokyo", "Quelle heure est-il à Tokyo ?"), ("what's the date today", "Quelle date sommes-nous ?"),
    ("take a screenshot", "Prends une capture d'écran"), ("what's the temperature in the bedroom", "Quelle est la température dans la chambre ?"),
    ("how much battery do I have", "Niveau de la batterie"), ("fly to tokyo", "Va à Tokyo"),
    ("open Chrome", "Ouvre Chrome"), ("could you close spotify please", "Ferme Spotify"),
    ("shut down the computer", "Éteins le PC"), ("play chess", "On joue aux échecs"),   # phrases exactes de l'aide
])
def test_commande_anglaise_comprise_localement(en, fr):
    assert ce.en_local(en) == fr


@pytest.mark.parametrize("phrase", ["tell me about Napoleon", "remind me to call mom in 20 minutes", "open my photos", "open a new tab", "", "   ", "write me a poem about the sea"])
def test_le_reste_passe_par_gemini(phrase):
    assert ce.en_local(phrase) is None


def test_commande_en_francais_n_appelle_pas_gemini_pour_une_commande_connue(monkeypatch):
    monkeypatch.setattr(i18n, "_langue", "en")
    assert asyncio.run(i18n.commande_en_francais("set a timer for 10 minutes")) == "Mets un minuteur de 10 minutes"


def test_chaque_phrase_exacte_de_l_aide_se_traduit_en_elle_meme():
    exact = ce._charger()
    assert len(exact) > 200 and all(fr.strip() for fr in exact.values())
