"""Mémoire vivante : JARVIS retient seul, sans validation. Le bruit (connaissance générale, état passager) n'entre pas, les faits revus se confirment tout seuls."""
import time

import pytest

from module import mv_vie
from module.mv_base import Base
from module.mv_extraction import fait_durable, ranger


@pytest.mark.parametrize("texte,source", [
    ("Neyor écoute surtout du rap français.", "conversation"),
    ("Marc est le frère de Neyor.", "conversation"),
    ("Le projet PoliDecrypte analyse les votes des députés.", "studio"),
    ("L'utilisateur code en Python.", "ecran"),
    ("Neyor a 3 écrans.", "agent_pc"),
])
def test_faits_durables_retenus(texte, source):
    assert fait_durable(texte, source)


@pytest.mark.parametrize("texte,source", [
    ("Copenhague est la capitale du Danemark.", "conversation"),
    ("Le dossier Téléchargements contient 142 843 fichiers au total.", "agent_pc"),
    ("La version 0.4.0 du projet a été publiée le 9 décembre.", "mails"),
    ("Le dépôt GitHub comporte deux pull requests en attente.", "ecran"),
    ("GitHub a envoyé une alerte de sécurité.", "mails"),
    ("Le mot de passe du compte a été modifié.", "mails"),
    ("L'onglet Essai formulaire est situé dans Opera.", "agent_pc"),
    ("Claude est une application de conversation avec historique de messages.", "ecran"),   # écran : retenu seulement s'il parle de l'utilisateur
])
def test_bruit_refuse(texte, source):
    assert not fait_durable(texte, source)


def test_ranger_ignore_le_bruit_mais_garde_le_reste(tmp_path):
    b = Base(str(tmp_path / "m.db"))
    ranger(b, {"entites": [{"nom": "Neyor", "type": "personne"}, {"nom": "Rap", "type": "sujet"}],
               "faits": [{"texte": "Neyor écoute du rap.", "entites": ["Neyor", "Rap"]},
                         {"texte": "Paris est la capitale de la France.", "entites": ["Neyor"]}], "relations": []}, "conversation")
    assert [t for (t,) in b._tous("SELECT texte FROM faits")] == ["Neyor écoute du rap."]


def test_un_fait_revu_trois_fois_est_confirme_seul(tmp_path):
    b = Base(str(tmp_path / "m.db"))
    e = b.upsert_entite("Neyor", "personne")
    f = b.ajouter_fait("Neyor aime la grenadine.", [e], "conversation")
    b.ajouter_fait("Neyor aime la grenadine.", [e], "conversation")
    assert mv_vie.confirmer_les_repetes(b) == 0
    b.ajouter_fait("Neyor aime la grenadine.", [e], "conversation")
    assert mv_vie.confirmer_les_repetes(b) == 1
    assert b._un("SELECT confirme FROM faits WHERE id=?", (f,))[0] == 1


def test_archiver_le_bruit_epargne_le_profil_et_les_confirmes(tmp_path):
    b = Base(str(tmp_path / "m.db"))
    e = b.upsert_entite("Neyor", "personne")
    vieux = b.ajouter_fait("La version 1.2 est sortie.", [e], "mails")
    confirme = b.ajouter_fait("Le dossier contient 12 fichiers.", [e], "agent_pc")
    b.confirmer_fait(confirme)
    profil = b.ajouter_fait("Neyor a 2 HomePod mini, version 2 du modèle.", [e], "profil")
    bon = b.ajouter_fait("Neyor aime le rap.", [e], "conversation")
    assert mv_vie.archiver_le_bruit(b) == 1
    etat = lambda i: b._un("SELECT etat FROM faits WHERE id=?", (i,))[0]
    assert (etat(vieux), etat(confirme), etat(profil), etat(bon)) == ("archive", "actif", "actif", "actif")


def test_nettoyer_vides_supprime_les_boules_isolees_anciennes(tmp_path):
    b = Base(str(tmp_path / "m.db"))
    n = b.upsert_entite("Neyor", "personne")
    vide = b.upsert_entite("Zorglub", "sujet")
    lie = b.upsert_entite("Rap", "sujet")
    b.ajouter_relation(n, "écoute", lie, "conversation")
    assert mv_vie.nettoyer_vides(b) == 0   # trop récentes : laissées
    assert mv_vie.nettoyer_vides(b, time.time() + 5 * 86400) == 1
    assert b._un("SELECT id FROM entites WHERE id=?", (vide,)) is None and b._un("SELECT id FROM entites WHERE id=?", (lie,))


def test_un_fait_dicte_n_est_jamais_filtre_ni_archive(tmp_path):
    """« Retiens que … » (source « fait ») est un ordre de l'utilisateur : même s'il ressemble à du bruit, il est gardé."""
    b = Base(str(tmp_path / "m.db"))
    dicte = {"entites": [{"nom": "Neyor", "type": "personne"}],
             "faits": [{"texte": "Neyor veut visiter la capitale du Danemark.", "entites": ["Neyor"]}], "relations": []}
    ranger(b, dicte, "fait")
    assert [t for (t,) in b._tous("SELECT texte FROM faits")] == ["Neyor veut visiter la capitale du Danemark."]
    assert mv_vie.archiver_le_bruit(b) == 0
    ranger(b, dicte, "conversation")   # le même texte, dit au détour d'une conversation : filtré comme avant
    assert b._un("SELECT COUNT(*) FROM faits")[0] == 1


def test_seules_les_sources_de_l_utilisateur_confirment_un_fait(tmp_path):
    b = Base(str(tmp_path / "m.db"))
    e = b.upsert_entite("Neyor", "personne")
    for source in ("agenda", "conversation"):
        for _ in range(3):
            b.ajouter_fait(f"Neyor a un fait {source}.", [e], source)
    assert mv_vie.confirmer_les_repetes(b) == 1
    assert b._un("SELECT confirme FROM faits WHERE source='agenda'")[0] == 0
    assert b._un("SELECT confirme FROM faits WHERE source='conversation'")[0] == 1
