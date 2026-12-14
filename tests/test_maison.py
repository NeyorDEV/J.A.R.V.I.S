"""Maison 3D créée à la voix : rien n'est fourni d'avance, le plan vient de la description (faux modèle, fichier isolé)."""

import asyncio
import json

import pytest

import core.shared as shared
pytest.importorskip("pyatv")   # la CI n'installe pas l'appli

from module import domotique_sim, maison, meteo_domotique
from plugins import maison_resolver as r

REPONSE = {"pieces": [{"nom": "Salon", "niveau": 0, "x": 0, "z": 0, "largeur": 4, "profondeur": 3},
                      {"nom": "Chambre", "niveau": 1, "x": "n'importe quoi", "z": 0, "largeur": 99, "profondeur": 3}],
           "appareils": [{"nom": "Lampe", "type": "light", "piece": "Salon"}, {"nom": "Perdue", "type": "light", "piece": "Cave"}]}


@pytest.fixture(autouse=True)
def isole(tmp_path, monkeypatch):
    monkeypatch.setattr(maison, "FICHIER", str(tmp_path / "maison.json"))
    monkeypatch.setattr(shared, "SIMULATED_DOMOTIC_STATES", {})

    async def modele(invite):
        return json.dumps(REPONSE)
    monkeypatch.setattr(maison, "_gemini", modele)
    monkeypatch.setattr(meteo_domotique, "ha_tous_les_etats", lambda: [])   # jamais le vrai Home Assistant

    async def rien():
        pass
    monkeypatch.setattr(r, "_afficher", rien)


def run(phrase):
    return asyncio.run(r.resoudre_maison(phrase))


def test_sans_fichier_aucune_maison():
    assert maison.charger() == {"pieces": [], "appareils": []}
    assert "pas encore de maison" in run("corrige ma maison : ajoute un garage")


def test_creer_borne_les_valeurs_et_previent_des_corrections():
    assert "corrections seront à faire" in run("crée ma maison")
    assert maison.charger()["pieces"] == []
    reponse = run("Jarvis, crée ma maison 3D : un salon en bas, une chambre à l'étage")
    assert "2 pièces" in reponse and "corrections seront à faire" in reponse
    plan = maison.charger()
    assert plan["pieces"][1] == {"id": "chambre", "nom": "CHAMBRE", "niveau": 1, "x": 0.0, "z": 0, "largeur": 8, "profondeur": 3.0}
    assert [a["id"] for a in plan["appareils"]] == ["light.lampe", "temp.salon", "temp.chambre"]
    assert shared.SIMULATED_DOMOTIC_STATES == {"light.lampe": "off", "temp.salon": 20.0, "temp.chambre": 20.0}


def test_remplacer_demande_confirmation_et_corriger_garde_les_identifiants(monkeypatch):
    maison.enregistrer({"pieces": [{"id": "ma_piece", "nom": "SALON", "mots": ["sejour"], "niveau": 0, "x": 1, "z": 1, "largeur": 2, "profondeur": 2}],
                        "appareils": [{"id": "light.hue_salon", "nom": "Lampe", "type": "light", "piece": "ma_piece"}]})

    async def non(*a, **k):
        return False
    monkeypatch.setattr("core.confirmation.demander_confirmation", non)
    assert "je garde" in run("crée ma maison : un studio")
    assert len(maison.charger()["pieces"]) == 1
    assert "Plan corrigé" in run("ajoute une chambre à ma maison")
    plan = maison.charger()
    assert plan["pieces"][0]["id"] == "ma_piece" and plan["pieces"][0]["mots"] == ["sejour"]
    assert plan["appareils"][0]["id"] == "light.hue_salon"


def test_reponse_inutilisable_ne_touche_pas_au_fichier(monkeypatch):
    async def casse(invite):
        return "{}"
    monkeypatch.setattr(maison, "_gemini", casse)
    assert "n'a pas changé" in run("crée ma maison : un salon")
    assert maison.charger()["pieces"] == []


def test_les_autres_phrases_passent():
    for phrase in ("ouvre la maison 3D", "crée un site pour ma maison", "ajoute du lait à ma liste", "change la musique"):
        assert run(phrase) is None, phrase


HA = [{"entity_id": "light.hue_1", "state": "on", "attributes": {"friendly_name": "Hue salon"}},
      {"entity_id": "switch.tasmota_2", "state": "off", "attributes": {"friendly_name": "Cafetière"}},
      {"entity_id": "sensor.autre", "state": "3", "attributes": {}}]


def test_les_lampes_du_plan_prennent_l_identifiant_home_assistant(monkeypatch):
    invites = []

    async def modele(invite):
        invites.append(invite)
        return json.dumps({"pieces": [{"nom": "Salon"}], "appareils": [
            {"nom": "Lampe", "type": "light", "piece": "Salon", "ha": "light.hue_1"},
            {"nom": "Cafetière", "type": "light", "piece": "Salon", "ha": "switch.tasmota_2"},
            {"nom": "Doublon", "type": "light", "piece": "Salon", "ha": "light.hue_1"},
            {"nom": "Inventée", "type": "light", "piece": "Salon", "ha": "light.nexiste_pas"}]})
    monkeypatch.setattr(maison, "_gemini", modele)
    monkeypatch.setattr(meteo_domotique, "ha_tous_les_etats", lambda: HA)
    run("crée ma maison : un salon")
    assert "light.hue_1 (Hue salon)" in invites[0] and "sensor.autre" not in invites[0]
    appareils = {a["nom"]: a for a in maison.charger()["appareils"]}
    assert appareils["Lampe"]["id"] == "light.hue_1"
    assert appareils["Cafetière"]["id"] == "switch.tasmota_2" and appareils["Cafetière"]["type"] == "plug"
    assert appareils["Doublon"]["id"] == "light.doublon" and appareils["Inventée"]["id"] == "light.inventee"


def test_clic_3d_pilote_la_vraie_lampe(monkeypatch):
    appels = []
    monkeypatch.setattr(meteo_domotique, "ha_etat_detaille", lambda e: HA[0] if e == "light.hue_1" else None)
    monkeypatch.setattr(meteo_domotique, "ha_invoquer_service", lambda d, s, e: appels.append((d, s, e)) or True)
    shared.SIMULATED_DOMOTIC_STATES.update({"light.hue_1": "off", "light.locale": "off"})
    asyncio.run(domotique_sim.handle_domotic_sim_ws({"action": "domotic_toggle", "entity_id": "light.hue_1"}, None))
    asyncio.run(domotique_sim.handle_domotic_sim_ws({"action": "domotic_toggle", "entity_id": "light.locale"}, None))
    assert appels == [("light", "turn_off", "light.hue_1")]
    assert shared.SIMULATED_DOMOTIC_STATES == {"light.hue_1": "off", "light.locale": "on"}
