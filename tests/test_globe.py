"""Demandes au globe : phrase -> commande envoyée au HUD (géocodage simulé, aucun accès réseau)."""
import asyncio

import pytest

import core.shared as shared
import module.globe_local as gl

LIEUX = {"tokyo": "boundary", "japon": "boundary", "paris": "boundary", "lyon": "boundary", "nantes": "boundary",
         "bordeaux": "boundary", "londres": "boundary", "berlin": "boundary", "rome": "boundary", "italie": "boundary",
         "tour eiffel": "man_made", "rouen": "boundary",
         # noms communs que Nominatim prend pour des lieux
         "musique": "amenity", "ça": "boundary", "menu": "boundary", "droite": "railway", "statistiques": "office"}


def _jouer(monkeypatch, phrase):
    envois = []

    async def envoyer(**kw):
        envois.append(kw)

    async def geocoder(nom):
        categorie = LIEUX.get(nom.lower())
        return {"lat": 1.0, "lon": 2.0, "nom": nom, "importance": 0.7, "rang": 16, "categorie": categorie} if categorie else None

    async def position():
        return (45.4, 4.4, 500)

    async def commune(lat, lon):
        return "Saint-Étienne"

    for nom, faux in (("envoyer_commande_globe", envoyer), ("geocode_lieu_detaille", geocoder),
                      ("_position_actuelle", position), ("nom_lieu_inverse", commune)):
        monkeypatch.setattr(gl, nom, faux)
    asyncio.run(gl.traiter_globe_local(phrase))
    return [(e["globe_action"], e.get("target") or e.get("to_name")) for e in envois]


@pytest.mark.parametrize("phrase,attendu", [
    ("affiche la terre", "show_earth"), ("ouvre le globe", "show_earth"), ("ouvre la carte du monde", "show_earth"),
    ("montre-moi la planète", "show_earth"), ("ferme le globe", "hide"), ("ferme la carte", "hide"),
    ("ferme la vue spatiale", "hide"), ("cache la terre", "hide"), ("retour à jarvis", "hide"),
    ("ma position", "my_location"), ("où suis-je", "my_location"),
])
def test_commandes_sans_lieu(monkeypatch, phrase, attendu):
    assert [a for a, _ in _jouer(monkeypatch, phrase)] == [attendu]


@pytest.mark.parametrize("phrase,lieu", [
    ("montre-moi Tokyo", "Tokyo"), ("emmène-moi à Tokyo", "Tokyo"), ("va à Londres", "Londres"),
    ("va en Italie", "Italie"), ("va au Japon", "Japon"), ("direction Berlin", "Berlin"), ("où est le Japon", "Japon"),
    ("où est située la ville de Rome", "Rome"), ("où se trouve la tour Eiffel", "Tour Eiffel"),
    ("survole Paris s'il te plaît", "Paris"), ("zoome sur Lyon", "Lyon"),
])
def test_survol(monkeypatch, phrase, lieu):
    assert _jouer(monkeypatch, phrase) == [("fly_to", lieu)]


@pytest.mark.parametrize("phrase,arrivee", [
    ("itinéraire de Lyon à Paris", "Paris"), ("trace un itinéraire entre Lyon et Paris", "Paris"),
    ("comment aller de Nantes à Bordeaux", "Bordeaux"), ("comment aller à Paris depuis Lyon", "Paris"),
    ("itinéraire pour aller à Paris", "Paris"), ("comment aller à Rouen", "Rouen"),
])
def test_itineraire(monkeypatch, phrase, arrivee):
    assert _jouer(monkeypatch, phrase) == [("route", arrivee)]


@pytest.mark.parametrize("phrase", [
    "montre-moi ça", "montre-moi le menu", "va vers la droite", "affiche la musique", "affiche les statistiques",
    "montre-moi la météo", "affiche mon agenda", "situe-moi la situation", "trouve une recette de crêpes",
    "comment aller mieux", "la direction de l'école",
])
def test_pas_le_globe(monkeypatch, phrase):
    monkeypatch.setattr(shared, "GLOBE_VISIBLE", False)
    assert [a for a, _ in _jouer(monkeypatch, phrase) if a != "hide"] == []


@pytest.mark.parametrize("phrase,attendu", [
    ("zoome", "zoom_in"), ("zoomer", "zoom_in"), ("rapproche-toi", "zoom_in"), ("encore plus près", "zoom_in"),
    ("dézoome", "zoom_out"), ("recule", "zoom_out"), ("prends de la hauteur", "zoom_out"),
])
def test_zoom_globe_ouvert(monkeypatch, phrase, attendu):
    monkeypatch.setattr(shared, "GLOBE_VISIBLE", True)
    assert [a for a, _ in _jouer(monkeypatch, phrase)] == [attendu]
