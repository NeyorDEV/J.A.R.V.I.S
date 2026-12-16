"""Lot « confiance » : secrets masqués avant le modèle, anti-boucle, arrêt d'urgence, raccourcis, lancement vérifié."""
import json

import pytest

from core import masquage as secrets, raccourcis
from module.agent_boucle import GardeBoucle


@pytest.mark.parametrize("texte", [
    "clé sk-ant-abcdefghijklmnop1234", "AIza" + "A" * 35, "Authorization: Bearer abcdefghijklmnop123456",
    "carte 4111 1111 1111 1111", "IBAN FR76 3000 6000 0112 3456 7890 189", "votre code est 482913", "mot de passe : Chaton42!",
])
def test_secret_masque(texte):
    propre = secrets.masquer(texte)
    assert "[masqué]" in propre and propre != texte


@pytest.mark.parametrize("texte", [
    "il est 14 h 32 le 16/12/2026", "horodatage 1797432000000 ms", "le fichier fait 12345678 octets", "commit 2c468e7",
])
def test_texte_ordinaire_intact(texte):
    assert secrets.masquer(texte) == texte


def test_valeur_du_env_masquee(monkeypatch):
    monkeypatch.setenv("MON_SERVICE_TOKEN", "zz-valeur-tres-privee")
    assert "zz-valeur-tres-privee" not in secrets.masquer("sortie : zz-valeur-tres-privee")


def test_conversation_des_agents_masquee():
    pytest.importorskip("google.genai")
    from google.genai import types
    from module.agent_boucle import contenus_tours
    reponse = types.Content(role="model", parts=[types.Part(text="ok")])
    c = contenus_tours("Tâche", "lis", [(reponse, [("lire", "clé sk-abcdefghijklmnop1234", "vue ghp_" + "a" * 30)])])
    envoye = json.dumps([p.function_response.response for p in c[-1].parts if p.function_response])
    assert "sk-abcdef" not in envoye and "ghp_aaaa" not in envoye


def test_boucle_meme_appel_meme_resultat():
    g = GardeBoucle()
    for _ in range(2):
        assert g.refus("lire", {"c": "a"}) is None
        g.noter("lire", {"c": "a"}, "vide", "vue")
    assert "répèt" in g.refus("lire", {"c": "a"})
    assert g.refus("lire", {"c": "b"}) is None


def test_boucle_progres_autorise():
    g = GardeBoucle()
    for i in range(6):
        assert g.refus("defiler", {"sens": "bas"}) is None
        g.noter("defiler", {"sens": "bas"}, "Défilé", f"page {i}")


def test_boucle_va_et_vient():
    g = GardeBoucle()
    for nom in ("ouvrir", "fermer", "ouvrir", "fermer"):
        assert g.refus(nom, {}) is None
        g.noter(nom, {}, "ok", "v")
    assert g.refus("ouvrir", {}) is not None


def test_combinaison():
    assert raccourcis.analyser("Ctrl+Alt+Fin") == (0x11, 0x12, 0x23)
    assert raccourcis.analyser("f8") == (0x77,)
    assert raccourcis.analyser("") == () and raccourcis.analyser("ctrl+bidule") == ()


def test_surveillance_declenche_une_fois_par_appui():
    enfoncees, evenements = set(), []
    s = raccourcis.Surveillance(lambda vk: vk in enfoncees)
    s.ajouter("ctrl+fin", lambda: evenements.append("appui"), lambda: evenements.append("relache"))
    for etat in ({0x11}, {0x11, 0x23}, {0x11, 0x23}, {0x23}, set(), {0x11, 0x23}):
        enfoncees.clear()
        enfoncees.update(etat)
        s.tour()
    assert evenements == ["appui", "relache", "appui"]


def test_arret_coupe_tout(monkeypatch):
    from core import arret
    faits = []
    for nom in arret.AGENTS:
        monkeypatch.setitem(__import__("sys").modules, nom, type("M", (), {"arreter": staticmethod(lambda n=nom: faits.append(n))}))
    monkeypatch.setattr(arret, "couper_parole", lambda: faits.append("parole"))
    arret.arreter_tout("test")
    assert faits == ["parole", *arret.AGENTS]


def test_lancement_verifie():
    from controller.app_launcher import etat_lancement
    vus = iter([set(), {"notepad.exe"}])
    assert etat_lancement(["notepad.exe"], lambda: next(vus), delai=1, pause=0) == "fait"
    assert etat_lancement(["notepad.exe"], lambda: set(), delai=0, pause=0) == "non vérifié"


def test_echo_de_sa_propre_voix():
    from core import repeter
    repeter.oublier()
    repeter.noter("La météo à Lyon est ensoleillée aujourd'hui.", maintenant=1000)
    assert repeter.est_echo("la météo à lyon est ensoleillée", maintenant=1005)
    assert not repeter.est_echo("jarvis éteins la lumière du salon", maintenant=1005)
    assert not repeter.est_echo("la météo à lyon est ensoleillée", maintenant=1100)
    assert not repeter.est_echo("stop", maintenant=1001)


def test_touche_parole(monkeypatch):
    horloge = [100.0]
    monkeypatch.setattr(raccourcis.time, "monotonic", lambda: horloge[0])
    assert not raccourcis.parole_forcee()
    raccourcis._touche(True)
    assert raccourcis.parole_forcee()
    raccourcis._touche(False)
    horloge[0] += 3
    assert raccourcis.parole_forcee()   # la phrase se termine après le relâchement
    horloge[0] += 10
    assert not raccourcis.parole_forcee()
